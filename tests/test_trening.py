"""Testovi treninga mreže (faza 4; odluke 4, 6, 7, 13, 18, 19, 28 i 32)."""

import dataclasses
import hashlib
import json
import random
import time
from datetime import date
from pathlib import Path

import keras
import numpy as np
import pandas as pd
import pytest

from data_access import repozitorijum
from services import priprema, trening, uvoz
from services.konfiguracija import (
    KONFIGURACIJA_MODELA,
    PODRAZUMEVANI_HIPERPARAMETRI,
    SEED,
)
from services.metrike import izracunaj_metrike
from services.putanje import folder_modela, otvori
from services.tipovi import Hiperparametri, NevazeciZahtev
from services.verzije_modela import lista_verzija, ucitaj_verziju

# Polja info.json iz ugovora (odeljak 9)
POLJA_INFO = {
    "verzija", "opis", "vreme_treninga", "trening_od", "trening_do", "izuzeti_periodi",
    "validacija_od", "validacija_do", "hiperparametri", "konfiguracija_modela", "ulazi",
    "zemlja_praznika", "seed", "broj_primera_treninga", "najbolja_epoha", "metrike_validacije",
    "verzije_biblioteka",
}

HP = Hiperparametri([8, 4], 2, 64, 0.01, "relu", "mae")
OD, DO = date(2021, 3, 1), date(2021, 4, 15)
VAL_OD, VAL_DO = date(2021, 4, 16), date(2021, 4, 30)


def _upisi(conn, od, do):
    """Veštačka potrošnja i meteo podaci za svaki sat od `od` 00:00 do `do` 23:00.

    Potrošnja zavisi od sata, dana u sedmici i temperature, pa mreža ima šta da nauči.
    """
    sati = pd.date_range(pd.Timestamp(od), pd.Timestamp(do) + pd.Timedelta(hours=23), freq="h")
    dan = np.arange(len(sati)) / 24
    temp = 8 + 6 * np.sin(2 * np.pi * (sati.hour - 9) / 24) + 0.1 * dan
    vikend = (sati.day_of_week >= 5).astype(float)
    opterecenje = (2200 + 400 * np.sin(2 * np.pi * (sati.hour - 6) / 24)
                   - 250 * vikend - 15 * temp)
    repozitorijum.upisi_potrosnju(conn, pd.DataFrame({"vreme": sati, "opterecenje": opterecenje}))
    repozitorijum.upisi_meteo(conn, pd.DataFrame({
        "vreme": sati, "temp": temp, "feelslike": temp - 2, "dew": temp - 6,
        "humidity": 60 + 10 * np.cos(2 * np.pi * sati.hour / 24), "cloudcover": 40.0,
        "uvindex": np.clip(6 - np.abs(sati.hour - 13), 0, None),   # ulaz po odluci 41
    }))


@pytest.fixture(scope="module")
def baza(tmp_path_factory):
    """Veštačka baza od 1. 3. do 30. 4. 2021, zajednička za brze testove ovog modula."""
    conn = otvori(tmp_path_factory.mktemp("baza_treninga"))
    _upisi(conn, "2021-03-01", "2021-04-30")
    yield conn
    conn.close()


@pytest.fixture(scope="module")
def sa_validacijom(baza, tmp_path_factory):
    """Jedan trening sa validacijom (6 epoha) i čuvanjem verzije."""
    folder = tmp_path_factory.mktemp("radni_val")
    hp = dataclasses.replace(HP, epohe=6)
    return folder, trening.treniraj(baza, folder, OD, DO, hp, validacija_od=VAL_OD,
                                    validacija_do=VAL_DO)


def _otisak(folder: Path) -> dict:
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(folder.iterdir())}


# --- postavi_seed -----------------------------------------------------------------


def test_postavi_seed_ponovljiv():
    trening.postavi_seed(7)
    a = (random.random(), np.random.rand(), float(keras.random.uniform((1,))[0]))
    trening.postavi_seed(7)
    b = (random.random(), np.random.rand(), float(keras.random.uniform((1,))[0]))
    assert a == b


# --- čuvanje verzija -----------------------------------------------------------------


def test_dva_treninga_prave_v1_i_v2_bez_prepisivanja(baza, radni_folder):
    r1 = trening.treniraj(baza, radni_folder, OD, DO, HP)
    assert r1.verzija == "model_v1"
    v1 = folder_modela(radni_folder) / "model_v1"
    assert sorted(p.name for p in v1.iterdir()) == ["info.json", "model.keras", "scaler.joblib"]
    pre = _otisak(v1)

    r2 = trening.treniraj(baza, radni_folder, OD, DO, HP, seed=43)
    assert r2.verzija == "model_v2"
    assert _otisak(v1) == pre
    assert [v.naziv for v in lista_verzija(radni_folder)] == ["model_v2", "model_v1"]


def test_bez_cuvanja_nema_verzije(baza, radni_folder):
    r = trening.treniraj(baza, radni_folder, OD, DO, HP, sacuvaj=False)
    assert r.verzija is None
    assert r.info["verzija"] is None and r.info["opis"] is None
    assert not folder_modela(radni_folder).exists()


# --- info.json ---------------------------------------------------------------------


def test_info_po_ugovoru_bez_validacije(baza, radni_folder):
    r = trening.treniraj(baza, radni_folder, OD, DO, HP)
    info = r.info
    assert set(info) == POLJA_INFO
    assert info["verzija"] == "model_v1"
    assert info["opis"] == "v1 — 1.3.2021 — 15.4.2021"
    assert info["trening_od"] == "2021-03-01" and info["trening_do"] == "2021-04-15"
    assert info["izuzeti_periodi"] == [["2020-03-15", "2020-05-31"]]
    assert info["validacija_od"] is None and info["validacija_do"] is None
    assert info["hiperparametri"] == dataclasses.asdict(HP)
    assert info["konfiguracija_modela"] == {"meteo_ulazi": KONFIGURACIJA_MODELA["meteo_ulazi"],
                                            "polupraznik": KONFIGURACIJA_MODELA["polupraznik"],
                                            "dodatni_ulazi": KONFIGURACIJA_MODELA["dodatni_ulazi"]}
    assert info["ulazi"] == priprema.lista_ulaza(KONFIGURACIJA_MODELA)
    assert info["zemlja_praznika"] == "US"
    assert info["seed"] == SEED
    X, _ = priprema.skup_za_trening(baza, OD, DO, KONFIGURACIJA_MODELA, "US")
    assert info["broj_primera_treninga"] == len(X)
    assert info["najbolja_epoha"] is None and info["metrike_validacije"] is None
    assert set(info["verzije_biblioteka"]) == {"tensorflow", "keras", "scikit-learn", "holidays"}
    assert info["verzije_biblioteka"]["keras"] == keras.__version__
    pd.Timestamp(info["vreme_treninga"])

    na_disku = json.loads((folder_modela(radni_folder) / "model_v1" / "info.json")
                          .read_text(encoding="utf-8"))
    assert na_disku == info


def test_konfiguracija_menja_ulaze(baza, radni_folder):
    konf = {"meteo_ulazi": ["temp", "cloudcover"], "polupraznik": False,
            "funkcija_gubitka": "mape"}
    r = trening.treniraj(baza, radni_folder, OD, DO, HP, konfiguracija=konf, zemlja="US")
    assert r.info["ulazi"] == priprema.lista_ulaza(konf)
    assert "polupraznik" not in r.info["ulazi"] and r.info["ulazi"][-1] == "cloudcover"
    assert r.info["konfiguracija_modela"] == {"meteo_ulazi": ["temp", "cloudcover"],
                                              "polupraznik": False}
    assert r.info["hiperparametri"]["funkcija_gubitka"] == "mae"   # gubitak uvek iz hp
    assert r.model.input_shape == (None, len(r.info["ulazi"]))


# --- mreža i skaliranje --------------------------------------------------------------


def test_mreza_po_hiperparametrima(baza, radni_folder):
    hp = Hiperparametri([16, 8, 4], 1, 32, 0.005, "tanh", "mape")
    r = trening.treniraj(baza, radni_folder, OD, DO, hp, sacuvaj=False)
    gusti = [s for s in r.model.layers if isinstance(s, keras.layers.Dense)]
    assert [s.units for s in gusti] == [16, 8, 4, 1]
    assert [s.activation.__name__ for s in gusti] == ["tanh", "tanh", "tanh", "linear"]
    assert r.model.input_shape == (None, len(r.info["ulazi"]))
    assert float(r.model.optimizer.learning_rate) == pytest.approx(0.005)
    assert r.model.loss == "mape"
    assert {"loss", "mae", "mape"} <= set(r.istorija)


def test_skaler_samo_na_treningu(baza, radni_folder):
    r = trening.treniraj(baza, radni_folder, OD, DO, HP, validacija_od=VAL_OD,
                         validacija_do=VAL_DO, sacuvaj=False)
    X, y = priprema.skup_za_trening(baza, OD, DO, KONFIGURACIJA_MODELA, "US")
    assert r.skaler.delilac == pytest.approx(float(y.mean()), rel=1e-12)
    np.testing.assert_allclose(r.skaler.skaler_ulaza.mean_, X.mean().to_numpy(), rtol=1e-10)


def test_gubitak_mape_jednak_mape_metrici(baza, radni_folder):
    hp = dataclasses.replace(HP, funkcija_gubitka="mape")
    r = trening.treniraj(baza, radni_folder, OD, DO, hp, sacuvaj=False)
    assert all(np.isfinite(r.istorija["loss"]))
    np.testing.assert_allclose(r.istorija["loss"], r.istorija["mape"], rtol=1e-3)
    assert r.istorija["loss"][-1] < 100


# --- epohe i validacija ---------------------------------------------------------------


def test_bez_validacije_tacno_zadate_epohe(baza, radni_folder):
    hp = dataclasses.replace(HP, epohe=3)
    r = trening.treniraj(baza, radni_folder, OD, DO, hp, sacuvaj=False)
    assert len(r.istorija["loss"]) == 3
    assert not any(k.startswith("val_") for k in r.istorija)
    assert r.najbolja_epoha is None and r.metrike_validacije is None


def test_validacija_najbolja_epoha_i_metrike(baza, sa_validacijom):
    folder, r = sa_validacijom
    val_mape = r.istorija["val_mape"]
    assert len(val_mape) == 6                         # patience = sve epohe, nema ranog prekida
    assert r.najbolja_epoha == int(np.argmin(val_mape)) + 1
    assert 1 <= r.najbolja_epoha <= 6

    m = r.metrike_validacije
    sati = priprema._sati_perioda(VAL_OD, VAL_DO)
    assert m.ukupno == len(sati) == 15 * 24
    Xv, yv = priprema.skup_za_trening(baza, VAL_OD, VAL_DO, KONFIGURACIJA_MODELA, "US")
    assert m.n == len(Xv)
    # sačuvane su težine najbolje epohe: MAPE modela = najmanji val_mape (float32 u Kerasu)
    assert m.mape == pytest.approx(min(val_mape), rel=1e-3)
    assert m.mape == pytest.approx(
        izracunaj_metrike(yv, trening.predvidi(r.model, r.skaler, Xv)).mape, rel=1e-9)
    assert m.mae > 0

    info = r.info
    assert info["validacija_od"] == "2021-04-16" and info["validacija_do"] == "2021-04-30"
    assert info["najbolja_epoha"] == r.najbolja_epoha
    assert info["metrike_validacije"] == dataclasses.asdict(m)
    assert set(info["metrike_validacije"]) == {"mape", "mae", "n", "ukupno"}


def test_sacuvan_model_najbolje_epohe(baza, sa_validacijom):
    folder, r = sa_validacijom
    model, skaler, info = ucitaj_verziju(folder, r.verzija)
    Xv, yv = priprema.skup_za_trening(baza, VAL_OD, VAL_DO, KONFIGURACIJA_MODELA, "US")
    m = izracunaj_metrike(yv, trening.predvidi(model, skaler, Xv))
    assert m.mape == pytest.approx(info["metrike_validacije"]["mape"], rel=1e-9)


# --- predvidi i ponovljivost ----------------------------------------------------------


def test_ucitana_verzija_daje_iste_prognoze(baza, sa_validacijom):
    folder, r = sa_validacijom
    model, skaler, info = ucitaj_verziju(folder, r.verzija)
    assert info == r.info
    X, _ = priprema.skup_za_trening(baza, OD, VAL_DO, KONFIGURACIJA_MODELA, "US")
    np.testing.assert_array_equal(trening.predvidi(model, skaler, X).to_numpy(),
                                  trening.predvidi(r.model, r.skaler, X).to_numpy())


def test_predvidi_jedinice_indeks_i_redosled_kolona(baza, sa_validacijom):
    _, r = sa_validacijom
    X, y = priprema.skup_za_trening(baza, VAL_OD, VAL_DO, KONFIGURACIJA_MODELA, "US")
    p = trening.predvidi(r.model, r.skaler, X)
    assert isinstance(p, pd.Series)
    assert p.index.equals(X.index)
    rucno = r.model.predict(r.skaler.transformisi_X(X), verbose=0).ravel() * r.skaler.delilac
    np.testing.assert_allclose(p.to_numpy(), rucno, rtol=1e-6)
    obrnuto = X[list(reversed(X.columns))]
    np.testing.assert_array_equal(trening.predvidi(r.model, r.skaler, obrnuto).to_numpy(),
                                  p.to_numpy())
    assert trening.predvidi(r.model, r.skaler, X.iloc[:0]).empty


def test_isti_seed_iste_prognoze(baza, radni_folder):
    X, _ = priprema.skup_za_trening(baza, VAL_OD, VAL_DO, KONFIGURACIJA_MODELA, "US")
    rezultati = [trening.treniraj(baza, radni_folder, OD, DO, HP, sacuvaj=False, seed=s)
                 for s in (5, 5, 6)]
    p = [trening.predvidi(r.model, r.skaler, X).to_numpy() for r in rezultati]
    np.testing.assert_allclose(p[0], p[1], rtol=1e-5)
    assert not np.allclose(p[0], p[2], rtol=1e-3)


# --- provere zahteva -------------------------------------------------------------------


@pytest.mark.parametrize("od, do, vod, vdo", [
    (OD, DO, date(2021, 4, 15), VAL_DO),            # validacija počinje poslednjeg dana treninga
    (OD, DO, date(2021, 4, 1), date(2021, 4, 10)),  # validacija unutar treninga
    (OD, DO, date(2021, 2, 1), date(2021, 2, 20)),  # validacija pre treninga
    (OD, DO, date(2021, 2, 20), date(2021, 3, 5)),  # validacija preklapa početak treninga
    (OD, DO, date(2021, 4, 25), date(2021, 4, 20)), # validacija od posle do
    (OD, DO, VAL_OD, None),                         # samo jedan datum validacije
    (OD, DO, None, VAL_DO),
    (DO, OD, None, None),                           # trening od posle do
    (OD, OD, None, None),                           # od == do
])
def test_nevazeci_periodi(baza, radni_folder, od, do, vod, vdo):
    with pytest.raises(NevazeciZahtev):
        trening.treniraj(baza, radni_folder, od, do, HP, validacija_od=vod, validacija_do=vdo)
    assert not folder_modela(radni_folder).exists()


@pytest.mark.parametrize("izmena", [
    {"neuroni": []}, {"neuroni": [0]}, {"neuroni": [8, -1]}, {"neuroni": [8.5]},
    {"epohe": 0}, {"epohe": 2.0}, {"batch": 0}, {"stopa_ucenja": 0.0},
    {"stopa_ucenja": float("nan")}, {"aktivacija": "softmax"}, {"funkcija_gubitka": "mse"},
])
def test_nevazeci_hiperparametri(baza, radni_folder, izmena):
    hp = dataclasses.replace(HP, **izmena)
    with pytest.raises(NevazeciZahtev):
        trening.treniraj(baza, radni_folder, OD, DO, hp)
    assert not folder_modela(radni_folder).exists()


def test_nepoznata_zemlja_i_nedozvoljen_ulaz(baza, radni_folder):
    with pytest.raises(NevazeciZahtev):
        trening.treniraj(baza, radni_folder, OD, DO, HP, zemlja="XX")
    with pytest.raises(NevazeciZahtev):
        trening.treniraj(baza, radni_folder, OD, DO, HP,
                         konfiguracija={"meteo_ulazi": ["windgust"], "polupraznik": True})


def test_prazan_skup(baza, radni_folder):
    with pytest.raises(NevazeciZahtev):
        trening.treniraj(baza, radni_folder, date(2019, 1, 1), date(2019, 2, 1), HP)
    with pytest.raises(NevazeciZahtev):
        trening.treniraj(baza, radni_folder, OD, DO, HP, validacija_od=date(2021, 6, 1),
                         validacija_do=date(2021, 6, 30))
    assert not folder_modela(radni_folder).exists()


# --- stvarni podaci (marker spori) ------------------------------------------------------


@pytest.fixture(scope="module")
def stvarna_baza(tmp_path_factory):
    """Baza sa celim `Training/` skupom, uvezenim jednom za spore testove ovog modula."""
    folder = Path(__file__).resolve().parents[1] / "Training"
    if not folder.is_dir():
        pytest.skip("Folder Training/ ne postoji.")
    conn = otvori(tmp_path_factory.mktemp("stvarna"))
    uvoz.uvezi_potrosnju(conn, uvoz.fajlovi_potrosnje_iz_foldera(folder / "Load Data"))
    uvoz.uvezi_meteo(conn, sorted((folder / "Weather Data").glob("*.csv")))
    yield conn
    conn.close()


@pytest.mark.spori
def test_probni_trening_bolji_od_naivne_prognoze(stvarna_baza, tmp_path):
    """Odluka 31: model sa podrazumevanim hiperparametrima je bolji od „isti sat pre 7 dana“."""
    vod, vdo = date(2021, 6, 1), date(2021, 7, 31)
    pocetak = time.perf_counter()
    r = trening.treniraj(stvarna_baza, tmp_path, date(2018, 1, 1), date(2021, 5, 31),
                         PODRAZUMEVANI_HIPERPARAMETRI, validacija_od=vod, validacija_do=vdo,
                         sacuvaj=False)
    trajanje = time.perf_counter() - pocetak

    Xv, yv = priprema.skup_za_trening(stvarna_baza, vod, vdo, KONFIGURACIJA_MODELA, "US")
    naivna = izracunaj_metrike(yv, Xv["potrosnja_pre_7d"])
    model = izracunaj_metrike(yv, trening.predvidi(r.model, r.skaler, Xv))
    print(f"\nMAPE modela {model.mape:.2f} % (N = {model.n}), naivne {naivna.mape:.2f} %, "
          f"najbolja epoha {r.najbolja_epoha}, trajanje {trajanje:.0f} s")

    assert r.info["broj_primera_treninga"] == 27_139
    assert model.n == naivna.n == r.metrike_validacije.n
    assert r.metrike_validacije.ukupno == 61 * 24
    assert model.mape == pytest.approx(r.metrike_validacije.mape, rel=1e-9)
    assert model.mape < naivna.mape
    assert model.mape < 10
