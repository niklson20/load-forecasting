"""Testovi dodatnih ulaza novog modela (faza 10; odluke 35, 44, 49, 50 i 51).

Brzi testovi rade na veštačkoj bazi u kojoj potrošnja i meteo počinju 4 sedmice i 72 h pre
prvog sata za koji se prave ulazi (1. 6. 2021), a imaju i rupe u potrošnji i u `temp`.
Očekivane vrednosti računaju se ovde, nezavisno od `services/priprema.py`, direktno iz baze
i definicija iz ugovora (odeljak 8).

Spori testovi rade na bazi napravljenoj u `tmp_path` uvozom svih fajlova iz `Training/`, a
umesto `models/model_v3` koriste mali model sa 15 ulaza istreniran u `tmp_path` (odluka 61);
preskaču se ako `Training/` ne postoji.
"""

import json
import shutil
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from data_access import repozitorijum
from services import priprema, prognoza, trening, uvoz
from services.konfiguracija import DOZVOLJENI_DODATNI_ULAZI, KONFIGURACIJA_MODELA
from services.putanje import folder_izvoza, folder_modela, otvori
from services.tipovi import Hiperparametri, NevazeciZahtev, PrognozaOdbijena
from services.verzije_modela import ucitaj_verziju

H = pd.Timedelta(hours=1)
NEDELJA = pd.Timedelta(hours=168)
KOREN = Path(__file__).resolve().parents[1]

HP = Hiperparametri([8, 4], 2, 64, 0.01, "relu", "mape")
PODACI_OD = pd.Timestamp("2021-05-01 00:00")   # 4 sedmice i 72 h pre 1. 6. 2021.
POTROSNJA_DO = pd.Timestamp("2021-08-30 23:00")
METEO_DO = pd.Timestamp("2021-09-06 23:00")
TRENING_OD, TRENING_DO = date(2021, 6, 1), date(2021, 7, 31)
# rupe: potrošnja (NULL, kao duža rupa) i temp (NULL, kao duža meteo rupa)
RUPA_POTROSNJE = pd.date_range("2021-06-20 05:00", periods=30, freq="h")
RUPA_TEMP = pd.date_range("2021-07-05 10:00", periods=30, freq="h")

DODATNI = list(DOZVOLJENI_DODATNI_ULAZI)
OSNOVNA = {k: v for k, v in KONFIGURACIJA_MODELA.items() if k != "dodatni_ulazi"}


# --- veštački podaci ----------------------------------------------------------------


def _temp(sati: pd.DatetimeIndex) -> np.ndarray:
    """Dnevni hod, sporija promena po danima i šum, pa su proseci i razlike različiti od nule."""
    dan = np.asarray((sati - PODACI_OD) / pd.Timedelta(days=1))
    sum = np.random.default_rng(7).normal(0, 0.7, len(sati))
    return 20 + 6 * np.sin(2 * np.pi * (sati.hour - 9) / 24) + 4 * np.sin(dan / 4) + sum


def _upisi_potrosnju(conn, od=PODACI_OD, do=POTROSNJA_DO):
    sati = pd.date_range(od, do, freq="h")
    vikend = (sati.day_of_week >= 5).astype(float)
    opterecenje = (2200 + 400 * np.sin(2 * np.pi * (sati.hour - 6) / 24) - 250 * vikend
                   + 15 * _temp(sati) + 0.01 * np.arange(len(sati)))
    df = pd.DataFrame({"vreme": sati, "opterecenje": opterecenje})
    df.loc[df["vreme"].isin(RUPA_POTROSNJE), "opterecenje"] = np.nan
    repozitorijum.upisi_potrosnju(conn, df)


def _upisi_meteo(conn, od=PODACI_OD, do=METEO_DO):
    sati = pd.date_range(od, do, freq="h")
    temp = _temp(sati)
    df = pd.DataFrame({
        "vreme": sati, "temp": temp, "feelslike": temp + 1, "dew": temp - 8,
        "humidity": 60 + 15 * np.cos(2 * np.pi * sati.hour / 24),
        "uvindex": np.clip(6 - np.abs(sati.hour - 13), 0, None),
    })
    df.loc[df["vreme"].isin(RUPA_TEMP), "temp"] = np.nan
    repozitorijum.upisi_meteo(conn, df)


def _upisi_podatke(conn):
    _upisi_potrosnju(conn)
    _upisi_meteo(conn)


def _sql(conn, sql, *parametri):
    conn.execute(sql, [str(pd.Timestamp(p)) for p in parametri])
    conn.commit()


def _sati(od, do) -> pd.DatetimeIndex:
    return pd.date_range(od, do, freq="h", name="vreme")


# --- nezavisno računanje očekivanih vrednosti (ugovor, odeljak 8) ----------------------


def _ocekivani_dodatni(conn, vremena, *, poznata_do=None, popuni_krajeve=False) -> pd.DataFrame:
    """Dodatni ulazi računati sat po sat iz baze, bez pomoćnih funkcija `priprema`.

    `poznata_do`: potrošnja od tog sata nadalje se smatra nepoznatom (prognoza).
    `popuni_krajeve`: temp van prve/poslednje važeće vrednosti dobija najbližu, a i do 6 sati
    van uvezenog meteo perioda (prognoza, odluka 11).
    """
    p = pd.read_sql("SELECT vreme, opterecenje FROM potrosnja", conn, parse_dates=["vreme"])
    potrosnja = dict(zip(p["vreme"], p["opterecenje"]))
    if poznata_do is not None:
        potrosnja = {t: v for t, v in potrosnja.items() if t < poznata_do}
    m = pd.read_sql("SELECT vreme, temp FROM meteo ORDER BY vreme", conn, parse_dates=["vreme"])
    x = np.asarray((m["vreme"] - m["vreme"].iloc[0]) / H, dtype=float)
    vazece = m["temp"].notna().to_numpy()
    popunjena = np.interp(x, x[vazece], m["temp"].to_numpy()[vazece])
    if not popuni_krajeve:
        popunjena[(x < x[vazece][0]) | (x > x[vazece][-1])] = np.nan
    temp = dict(zip(m["vreme"], popunjena))
    if popuni_krajeve:
        for k in range(1, 7):
            temp[m["vreme"].iloc[0] - k * H] = popunjena[0]
            temp[m["vreme"].iloc[-1] + k * H] = popunjena[-1]

    def vrednost(recnik, t):
        v = recnik.get(t)
        return np.nan if v is None or pd.isna(v) else float(v)

    redovi = []
    for t in vremena:
        dan = [vrednost(temp, t.normalize() - pd.Timedelta(days=7) + k * H) for k in range(24)]
        sedmice = [vrednost(potrosnja, t - s * NEDELJA) for s in (1, 2, 3, 4)]
        lanac = [vrednost(potrosnja, t - s * NEDELJA) for s in (2, 3, 4, 1)]
        redovi.append({
            "temp_sr_24h": np.nanmean([vrednost(temp, t - k * H) for k in range(24)]),
            "temp_sr_72h": np.nanmean([vrednost(temp, t - k * H) for k in range(72)]),
            "temp_dan_pre_7d": np.nanmean(dan) if not np.isnan(dan).all() else np.nan,
            "razlika_temp_7d": vrednost(temp, t) - vrednost(temp, t - NEDELJA),
            "potrosnja_pre_14d": next((v for v in lanac if not np.isnan(v)), np.nan),
            "prosek_4_sedmice": (np.nanmean(sedmice) if not np.isnan(sedmice).all()
                                 else np.nan),
        })
    return pd.DataFrame(redovi, index=vremena)


# --- fixture-i ----------------------------------------------------------------------


@pytest.fixture
def baza(prazna_baza):
    _upisi_podatke(prazna_baza)
    return prazna_baza


@pytest.fixture(scope="module")
def sablon(tmp_path_factory) -> Path:
    """Radni folder sa `model_v1` (podrazumevana konfiguracija, sa dodatnim ulazima) i
    `model_v2` (bez dodatnih ulaza, kao model_v1–model_v3 u korenu)."""
    folder = tmp_path_factory.mktemp("sablon_dodatni")
    with closing(otvori(folder)) as conn:
        _upisi_podatke(conn)
        assert trening.treniraj(conn, folder, TRENING_OD, TRENING_DO, HP).verzija == "model_v1"
        assert trening.treniraj(conn, folder, TRENING_OD, TRENING_DO, HP,
                                konfiguracija=OSNOVNA).verzija == "model_v2"
    return folder


@pytest.fixture
def radni(sablon, tmp_path) -> Path:
    folder = tmp_path / "radni"
    shutil.copytree(folder_modela(sablon), folder_modela(folder))
    return folder


@pytest.fixture
def baza_radnog(radni):
    conn = otvori(radni)
    _upisi_podatke(conn)
    yield conn
    conn.close()


def _info(radni, verzija) -> dict:
    return json.loads((folder_modela(radni) / verzija / "info.json").read_text(encoding="utf-8"))


def _trag(conn, radni) -> tuple:
    redovi = conn.execute("SELECT COUNT(*) FROM pokretanje_prognoze").fetchone()[0]
    folder = folder_izvoza(radni)
    return redovi, sorted(p.name for p in folder.iterdir()) if folder.exists() else []


# --- lista ulaza i konstante ------------------------------------------------------------


def test_podrazumevana_konfiguracija_ima_sest_dodatnih_ulaza():
    assert KONFIGURACIJA_MODELA["dodatni_ulazi"] == DODATNI == [
        "temp_sr_24h", "temp_sr_72h", "temp_dan_pre_7d", "razlika_temp_7d",
        "potrosnja_pre_14d", "prosek_4_sedmice",
    ]
    ulazi = priprema.lista_ulaza(KONFIGURACIJA_MODELA)
    assert len(ulazi) == 21 and ulazi[15:] == DODATNI
    assert ulazi[:15] == priprema.lista_ulaza(OSNOVNA)


def test_konfiguracija_bez_kljuca_daje_dosadasnju_listu():
    assert priprema.lista_ulaza(OSNOVNA) == priprema.lista_ulaza({**OSNOVNA, "dodatni_ulazi": []})
    assert len(priprema.lista_ulaza(OSNOVNA)) == 15


def test_dodatni_ulazi_redom_iz_konfiguracije():
    k = {**OSNOVNA, "dodatni_ulazi": ["prosek_4_sedmice", "temp_sr_72h"]}
    assert priprema.lista_ulaza(k)[-2:] == ["prosek_4_sedmice", "temp_sr_72h"]


@pytest.mark.parametrize("dodatni", [["temp_pre_7d"], ["temp_sr_24h", "temp_sr_24h"]])
def test_nedozvoljen_ili_ponovljen_dodatni_ulaz(dodatni):
    with pytest.raises(NevazeciZahtev):
        priprema.lista_ulaza({**OSNOVNA, "dodatni_ulazi": dodatni})


# --- napravi_ulaze sa istorijom ----------------------------------------------------------


def _istorija(vremena, potrosnja=None, temp=None, pocetak=None):
    pocetak = vremena[0] - 4 * NEDELJA if pocetak is None else pocetak
    indeks = pd.date_range(pocetak, vremena[-1], freq="h")
    n = len(indeks)
    return pd.DataFrame({
        "potrosnja": np.linspace(2000, 2600, n) if potrosnja is None else potrosnja,
        "temp": 15 + 5 * np.sin(np.arange(n) / 7) if temp is None else temp,
    }, index=indeks)


def _ulaz_za_sate(n=48):
    vremena = pd.date_range("2021-08-31", periods=n, freq="h")
    pomak = pd.Series(2300.0, index=vremena)
    meteo = pd.DataFrame({k: 10.0 for k in ("temp", "feelslike", "dew", "humidity", "uvindex")},
                         index=vremena)
    return vremena, pomak, meteo


def test_napravi_ulaze_racuna_dodatne_iz_istorije():
    vremena, pomak, meteo = _ulaz_za_sate()
    istorija = _istorija(vremena)
    X = priprema.napravi_ulaze(vremena, pomak, meteo, KONFIGURACIJA_MODELA, "US", istorija)
    assert list(X.columns) == priprema.lista_ulaza(KONFIGURACIJA_MODELA)
    t = vremena[5]
    temp, p = istorija["temp"], istorija["potrosnja"]
    assert X.loc[t, "temp_sr_24h"] == pytest.approx(temp[t - 23 * H:t].mean(), rel=1e-12)
    assert X.loc[t, "temp_sr_72h"] == pytest.approx(temp[t - 71 * H:t].mean(), rel=1e-12)
    dan = t.normalize() - pd.Timedelta(days=7)
    assert X.loc[t, "temp_dan_pre_7d"] == pytest.approx(temp[dan:dan + 23 * H].mean(), rel=1e-12)
    assert X.loc[t, "razlika_temp_7d"] == pytest.approx(temp[t] - temp[t - NEDELJA], rel=1e-12)
    assert X.loc[t, "potrosnja_pre_14d"] == p[t - 2 * NEDELJA]
    assert X.loc[t, "prosek_4_sedmice"] == pytest.approx(
        np.mean([p[t - s * NEDELJA] for s in (1, 2, 3, 4)]), rel=1e-12)


def test_napravi_ulaze_istorija_sire_ne_menja_vrednosti():
    """Prozori se računaju posebno, pa početak istorije ne menja ni jedan bit (trening = prognoza)."""
    vremena, pomak, meteo = _ulaz_za_sate()
    siroka = _istorija(vremena, pocetak=vremena[0] - 10 * NEDELJA)
    uska = siroka.loc[vremena[0] - 4 * NEDELJA:]
    X1 = priprema.napravi_ulaze(vremena, pomak, meteo, KONFIGURACIJA_MODELA, "US", siroka)
    X2 = priprema.napravi_ulaze(vremena, pomak, meteo, KONFIGURACIJA_MODELA, "US", uska)
    pd.testing.assert_frame_equal(X1, X2, check_exact=True)


def test_napravi_ulaze_lanac_i_izostavljanje_nedostajucih_sedmica():
    vremena, pomak, meteo = _ulaz_za_sate(24)
    istorija = _istorija(vremena)
    t = vremena[0]
    p = istorija["potrosnja"].copy()
    istorija.loc[[t - 2 * NEDELJA, t - 3 * NEDELJA], "potrosnja"] = np.nan
    X = priprema.napravi_ulaze(vremena, pomak, meteo, KONFIGURACIJA_MODELA, "US", istorija)
    assert X.loc[t, "potrosnja_pre_14d"] == p[t - 4 * NEDELJA]         # pre 28 dana
    assert X.loc[t, "prosek_4_sedmice"] == pytest.approx(
        (p[t - NEDELJA] + p[t - 4 * NEDELJA]) / 2, rel=1e-12)
    # ni 14, ni 21, ni 28 dana: potrošnja pre 7 dana
    istorija.loc[t - 4 * NEDELJA, "potrosnja"] = np.nan
    X = priprema.napravi_ulaze(vremena, pomak, meteo, KONFIGURACIJA_MODELA, "US", istorija)
    assert X.loc[t, "potrosnja_pre_14d"] == X.loc[t, "prosek_4_sedmice"] == p[t - NEDELJA]


def test_napravi_ulaze_neispravna_istorija_je_greska_u_programu():
    vremena, pomak, meteo = _ulaz_za_sate()
    k = KONFIGURACIJA_MODELA
    istorija = _istorija(vremena)
    with pytest.raises(ValueError, match="istorija"):
        priprema.napravi_ulaze(vremena, pomak, meteo, k, "US")
    with pytest.raises(ValueError, match="kolone"):
        priprema.napravi_ulaze(vremena, pomak, meteo, k, "US", istorija.drop(columns="temp"))
    with pytest.raises(ValueError, match="pun satni"):
        priprema.napravi_ulaze(vremena, pomak, meteo, k, "US", istorija.drop(istorija.index[3]))
    with pytest.raises(ValueError, match="672"):
        priprema.napravi_ulaze(vremena, pomak, meteo, k, "US", istorija.iloc[1:])
    with pytest.raises(ValueError, match="672"):
        priprema.napravi_ulaze(vremena, pomak, meteo, k, "US", istorija.iloc[:-1])
    prazna = istorija.copy()
    prazna.loc[vremena[0] - NEDELJA, "temp"] = np.nan        # razlika_temp_7d za prvi sat
    with pytest.raises(ValueError, match="razlika_temp_7d"):
        priprema.napravi_ulaze(vremena, pomak, meteo, k, "US", prazna)


# --- skup za trening ------------------------------------------------------------------


def test_skup_za_trening_dodatni_ulazi_po_definiciji(baza):
    X, y = priprema.skup_za_trening(baza, TRENING_OD, TRENING_DO, KONFIGURACIJA_MODELA, "US")
    ocekivano = _ocekivani_dodatni(baza, X.index)
    pd.testing.assert_frame_equal(X[DODATNI], ocekivano, rtol=1e-10, check_names=False)
    assert not X.isna().any().any()
    # sati u rupi temp (30 h) nemaju ulaz temp, pa se preskaču; ostali sati imaju temp iz
    # rupe kao istoriju, popunjenu interpolacijom
    assert not X.index.isin(RUPA_TEMP).any()
    assert (RUPA_TEMP + NEDELJA).isin(X.index).all()


def test_novi_ulazi_ne_izbacuju_sate(baza):
    """Isti sati i isti y kao bez dodatnih ulaza (kao model_v3)."""
    X, y = priprema.skup_za_trening(baza, TRENING_OD, TRENING_DO, KONFIGURACIJA_MODELA, "US")
    X0, y0 = priprema.skup_za_trening(baza, TRENING_OD, TRENING_DO, OSNOVNA, "US")
    assert X.index.equals(X0.index)
    pd.testing.assert_series_equal(y, y0)
    pd.testing.assert_frame_equal(X[list(X0.columns)], X0)
    s = priprema._sati_za_trening(baza, TRENING_OD, TRENING_DO, KONFIGURACIJA_MODELA)
    assert int(s["bez_dodatnih"].sum()) == 0


def test_interpolacija_ne_zavisi_od_pocetka_perioda(baza):
    """Ivica pročitanog prozora ne menja popunjenu temp: isti sati, isti ulazi."""
    X1, _ = priprema.skup_za_trening(baza, date(2021, 7, 1), date(2021, 7, 20),
                                     KONFIGURACIJA_MODELA, "US")
    X2, _ = priprema.skup_za_trening(baza, date(2021, 7, 9), date(2021, 7, 20),
                                     KONFIGURACIJA_MODELA, "US")
    pd.testing.assert_frame_equal(X1.loc[X2.index], X2, check_exact=True, check_freq=False)


def test_odluka_50_sat_bez_temp_istorije_se_preskace(prazna_baza):
    """Meteo počinje 5 dana posle potrošnje: satima bez temp pre 168 h dodatni ulaz je prazan."""
    _upisi_potrosnju(prazna_baza)
    _upisi_meteo(prazna_baza, od=PODACI_OD + pd.Timedelta(days=5))
    od, do = date(2021, 5, 8), date(2021, 5, 20)
    s = priprema._sati_za_trening(prazna_baza, od, do, KONFIGURACIJA_MODELA)
    X, _ = priprema.skup_za_trening(prazna_baza, od, do, KONFIGURACIJA_MODELA, "US")
    X0, _ = priprema.skup_za_trening(prazna_baza, od, do, OSNOVNA, "US")
    # 6–11. 5. imaju temp i pomak, ali temp pre 168 h nema (meteo od 6. 5.)
    bez = s.index[s["bez_dodatnih"].to_numpy()]
    assert bez.min() == pd.Timestamp("2021-05-08 00:00")
    assert bez.max() == pd.Timestamp("2021-05-12 23:00")
    assert len(X) == len(X0) - len(bez) and not X.index.isin(bez).any()
    assert X.index.min() == pd.Timestamp("2021-05-13 00:00")
    assert not X.isna().any().any()


# --- info.json ------------------------------------------------------------------------


def test_info_belezi_dodatne_ulaze_samo_kada_ih_ima(sablon):
    novi, stari = _info(sablon, "model_v1"), _info(sablon, "model_v2")
    assert novi["konfiguracija_modela"] == {
        "meteo_ulazi": KONFIGURACIJA_MODELA["meteo_ulazi"], "polupraznik": True,
        "dodatni_ulazi": DODATNI,
    }
    assert len(novi["ulazi"]) == 21 and novi["ulazi"][15:] == DODATNI
    assert stari["konfiguracija_modela"] == {
        "meteo_ulazi": KONFIGURACIJA_MODELA["meteo_ulazi"], "polupraznik": True}
    assert len(stari["ulazi"]) == 15
    model, _, _ = ucitaj_verziju(sablon, "model_v1")
    assert model.input_shape == (None, 21)


# --- prognoza -------------------------------------------------------------------------


@pytest.mark.parametrize("verzija", ["model_v1", "model_v2"])
def test_odluka_35_prognoza_jednaka_predvidi_nad_skupom_za_trening(baza_radnog, radni, verzija):
    od, do = date(2021, 8, 16), date(2021, 8, 22)
    model, skaler, info = ucitaj_verziju(radni, verzija)
    X_tr, _ = priprema.skup_za_trening(baza_radnog, od, do, info["konfiguracija_modela"],
                                       info["zemlja_praznika"])
    assert len(X_tr) == 168
    X, poruke = prognoza._ulazi_prognoze(baza_radnog, priprema._sati_perioda(od, do), info)
    pd.testing.assert_frame_equal(X, X_tr, check_exact=True)
    r = prognoza.pokreni_prognozu(baza_radnog, radni, od, 7, verzija)
    assert r.poruke == poruke == []
    np.testing.assert_array_equal(r.prognoza["opterecenje"],
                                  trening.predvidi(model, skaler, X_tr).to_numpy())


def test_odluka_35_sa_istorijom_kroz_rupu_temp(baza_radnog, radni):
    """Sedmica čija istorija (pre 7 dana) prolazi kroz rupu temp od 30 h."""
    od, do = date(2021, 7, 12), date(2021, 7, 18)
    model, skaler, info = ucitaj_verziju(radni, "model_v1")
    X_tr, _ = priprema.skup_za_trening(baza_radnog, od, do, info["konfiguracija_modela"], "US")
    X, _ = prognoza._ulazi_prognoze(baza_radnog, priprema._sati_perioda(od, do), info)
    pd.testing.assert_frame_equal(X, X_tr, check_exact=True)


def test_bez_curenja_obrisana_potrosnja_od_pocetka(baza_radnog, radni):
    pocetak = date(2021, 8, 20)
    r1 = prognoza.pokreni_prognozu(baza_radnog, radni, pocetak, 7, "model_v1")
    X1, _ = prognoza._ulazi_prognoze(baza_radnog, _sati("2021-08-20", "2021-08-26 23:00"),
                                     _info(radni, "model_v1"))
    _sql(baza_radnog, "DELETE FROM potrosnja WHERE vreme >= ?", pocetak)
    r2 = prognoza.pokreni_prognozu(baza_radnog, radni, pocetak, 7, "model_v1")
    X2, _ = prognoza._ulazi_prognoze(baza_radnog, _sati("2021-08-20", "2021-08-26 23:00"),
                                     _info(radni, "model_v1"))
    pd.testing.assert_frame_equal(X1, X2, check_exact=True)
    np.testing.assert_array_equal(r1.prognoza["opterecenje"], r2.prognoza["opterecenje"])


def test_dodatni_ulazi_prognoze_po_definiciji(baza_radnog, radni):
    """Prognoza 31. 8 – 6. 9: potrošnja samo pre početka, temp istorije i horizonta popunjena."""
    sati = _sati("2021-08-31", "2021-09-06 23:00")
    _sql(baza_radnog, "UPDATE meteo SET temp = NULL WHERE vreme BETWEEN ? AND ?",
         "2021-08-26 03:00", "2021-08-27 08:00")              # rupa u istoriji
    X, _ = prognoza._ulazi_prognoze(baza_radnog, sati, _info(radni, "model_v1"))
    ocekivano = _ocekivani_dodatni(baza_radnog, sati, poznata_do=sati[0], popuni_krajeve=True)
    pd.testing.assert_frame_equal(X[DODATNI], ocekivano, rtol=1e-10, check_names=False)


def test_pocetak_kasnije_od_dana_posle_podataka(baza_radnog, radni):
    """Nepoznate sedmice se izostavljaju, a potrosnja_pre_14d ide lancem zamena."""
    _upisi_meteo(baza_radnog, od=pd.Timestamp("2021-09-07"), do=pd.Timestamp("2021-09-15 23:00"))
    sati = _sati("2021-09-08", "2021-09-14 23:00")
    X, poruke = prognoza._ulazi_prognoze(baza_radnog, sati, _info(radni, "model_v1"))
    ocekivano = _ocekivani_dodatni(baza_radnog, sati, poznata_do=sati[0], popuni_krajeve=True)
    pd.testing.assert_frame_equal(X[DODATNI], ocekivano, rtol=1e-10, check_names=False)
    # 13. 9. 00:00: pre 7 dana (6. 9.) nema potrošnje, pre 14 dana (30. 8.) ima
    t = pd.Timestamp("2021-09-13 00:00")
    p = priprema._potrosnja_po_satu(baza_radnog, t - 4 * NEDELJA, t)
    assert X.loc[t, "prosek_4_sedmice"] == pytest.approx(
        np.mean([p[t - s * NEDELJA] for s in (2, 3, 4)]), rel=1e-12)
    assert X.loc[t, "potrosnja_pre_14d"] == p[t - 2 * NEDELJA]
    assert any("prije 14 dana" in poruka for poruka in poruke)


def test_odluka_51_meteo_istorija_pre_uvezenog_perioda(radni):
    with closing(otvori(radni)) as conn:
        _upisi_potrosnju(conn)
        _upisi_meteo(conn, od=pd.Timestamp("2021-08-05"))
        pre = _trag(conn, radni)
        with pytest.raises(PrognozaOdbijena) as greska:
            prognoza.pokreni_prognozu(conn, radni, date(2021, 8, 8), 7, "model_v1")
        assert str(greska.value) == (
            "Prognoza nije pokrenuta: meteorološki podaci postoje tek od 5. 8. 2021. 00:00, a "
            "model koristi i meteorološke podatke iz 7 dana prije prognoze; izaberite početni "
            "datum 12. 8. 2021. ili kasniji.")
        assert _trag(conn, radni) == pre
        # najraniji predloženi datum prolazi, a verzija bez dodatnih ulaza radi i ranije
        assert len(prognoza.pokreni_prognozu(conn, radni, date(2021, 8, 12), 7,
                                             "model_v1").prognoza) == 168
        assert len(prognoza.pokreni_prognozu(conn, radni, date(2021, 8, 8), 7,
                                             "model_v2").prognoza) == 168


def test_odluka_51_do_6_sati_pre_perioda_se_popunjava(radni):
    """Istorija sme najviše 6 sati pre uvezenog perioda (odluka 11), popunjena prvom vrednošću."""
    with closing(otvori(radni)) as conn:
        _upisi_potrosnju(conn)
        _upisi_meteo(conn, od=pd.Timestamp("2021-08-04 06:00"))
        sati = _sati("2021-08-11", "2021-08-17 23:00")
        X, _ = prognoza._ulazi_prognoze(conn, sati, _info(radni, "model_v1"))
        assert not X.isna().any().any()
        prva = repozitorijum.citaj_meteo(conn, kolone=["temp"])["temp"].iloc[0]
        # 11. 8. 00:00 − 168 h = 4. 8. 00:00, a meteo počinje 4. 8. 06:00: šest sati dana pre
        # 7 dana popunjeno je prvom vrednošću
        ocekivano = _ocekivani_dodatni(conn, sati, poznata_do=sati[0], popuni_krajeve=True)
        assert X.loc[sati[0], "razlika_temp_7d"] == pytest.approx(X.loc[sati[0], "temp"] - prva)
        pd.testing.assert_frame_equal(X[DODATNI], ocekivano, rtol=1e-10, check_names=False)
        _sql(conn, "DELETE FROM meteo WHERE vreme < ?", "2021-08-04 07:00")   # sada 7 sati
        with pytest.raises(PrognozaOdbijena, match="izaberite početni datum 12. 8. 2021."):
            prognoza._ulazi_prognoze(conn, sati, _info(radni, "model_v1"))


def test_stara_verzija_ne_cita_istoriju(baza_radnog, radni, monkeypatch):
    """Verzija bez dodatnih ulaza ne poziva istoriju i radi kao pre odluke 49."""
    def ne_sme(*args, **kwargs):
        raise AssertionError("istorija se ne čita za verziju bez dodatnih ulaza")
    monkeypatch.setattr(prognoza, "_istorija_prognoze", ne_sme)
    r = prognoza.pokreni_prognozu(baza_radnog, radni, date(2021, 8, 31), 7, "model_v2")
    assert len(r.prognoza) == 168


# --- spori testovi: baza iz Training/ i model bez dodatnih ulaza (odluka 61) ---------------


@pytest.fixture
def kopija_baze(tmp_path) -> Path:
    """Radni folder u `tmp_path` sa bazom napravljenom uvozom svih fajlova iz `Training/`,
    kao baza projekta (odluka 61); test se preskače ako `Training/` ne postoji."""
    training = KOREN / "Training"
    if not training.is_dir():
        pytest.skip("Folder Training/ ne postoji.")
    radni = tmp_path / "radni"
    with closing(otvori(radni)) as conn:
        uvoz.uvezi_potrosnju(conn, uvoz.fajlovi_potrosnje_iz_foldera(training / "Load Data"))
        uvoz.uvezi_meteo(conn, sorted((training / "Weather Data").glob("*.csv")))
    return radni


@pytest.mark.spori
def test_spori_definicije_na_pravoj_bazi(kopija_baze):
    with closing(otvori(kopija_baze)) as conn:
        X, y = priprema.skup_za_trening(conn, date(2018, 1, 1), date(2021, 8, 30),
                                        KONFIGURACIJA_MODELA, "US")
        assert len(X) == 29_312 and list(X.columns)[15:] == DODATNI
        sati = pd.DatetimeIndex(np.random.default_rng(2026).choice(X.index, 300, replace=False))
        ocekivano = _ocekivani_dodatni(conn, sati)
        pd.testing.assert_frame_equal(X.loc[sati, DODATNI], ocekivano, rtol=1e-10,
                                      check_names=False)


@pytest.mark.spori
def test_spori_bez_curenja_i_odluka_35_na_kopiji_prave_baze(kopija_baze):
    pocetak = date(2021, 8, 24)
    with closing(otvori(kopija_baze)) as conn:
        r = trening.treniraj(conn, kopija_baze, date(2021, 1, 1), date(2021, 8, 23), HP)
        model, skaler, info = ucitaj_verziju(kopija_baze, r.verzija)
        assert info["konfiguracija_modela"]["dodatni_ulazi"] == DODATNI
        X_tr, _ = priprema.skup_za_trening(conn, pocetak, date(2021, 8, 30),
                                           info["konfiguracija_modela"], "US")
        r1 = prognoza.pokreni_prognozu(conn, kopija_baze, pocetak, 7, r.verzija)
        np.testing.assert_array_equal(r1.prognoza["opterecenje"],
                                      trening.predvidi(model, skaler, X_tr).to_numpy())
        conn.execute("DELETE FROM potrosnja WHERE vreme >= '2021-08-24 00:00:00'")
        conn.commit()
        r2 = prognoza.pokreni_prognozu(conn, kopija_baze, pocetak, 7, r.verzija)
        np.testing.assert_array_equal(r1.prognoza["opterecenje"], r2.prognoza["opterecenje"])
        assert r1.poruke == r2.poruke == []


@pytest.mark.spori
def test_spori_model_v3_isti_ulazi_kao_trening(kopija_baze):
    """Verzija bez dodatnih ulaza (kao model_v1–model_v3): 15 ulaza, isto kao skup_za_trening.

    Umesto `models/model_v3` mali model sa 15 ulaza (konfiguracija bez `dodatni_ulazi`) se
    trenira u `tmp_path` (odluka 61)."""
    with closing(otvori(kopija_baze)) as conn:
        r = trening.treniraj(conn, kopija_baze, date(2021, 1, 1), date(2021, 8, 23), HP,
                             konfiguracija=OSNOVNA)
        model, skaler, info = ucitaj_verziju(kopija_baze, r.verzija)
        assert "dodatni_ulazi" not in info["konfiguracija_modela"]
        X_tr, _ = priprema.skup_za_trening(conn, date(2021, 8, 24), date(2021, 8, 30),
                                           info["konfiguracija_modela"], "US")
        assert X_tr.shape == (168, 15)
        r = prognoza.pokreni_prognozu(conn, kopija_baze, date(2021, 8, 24), 7, r.verzija)
        np.testing.assert_array_equal(r.prognoza["opterecenje"],
                                      trening.predvidi(model, skaler, X_tr).to_numpy())
