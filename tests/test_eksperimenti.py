"""Testovi skripta za eksperimente (faza 7; odluke 4, 10, 14, 15, 16, 19, 31 i 40)."""

import dataclasses
import hashlib
import json
import os
import subprocess
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import eksperimenti as e
from data_access import repozitorijum
from services import priprema, uvoz
from services.konfiguracija import (
    AKTIVACIJE,
    DOZVOLJENI_METEO_ULAZI,
    IZUZETI_PERIODI,
    SEEDOVI_EKSPERIMENATA,
)
from services.metrike import izracunaj_metrike
from services.putanje import folder_modela, otvori
from services.tipovi import Hiperparametri

HP = Hiperparametri([8, 4], 3, 128, 0.01, "relu", "mae")
PODELA = e.Podela(
    pocetak=date(2021, 1, 1), drugi_pocetak=date(2021, 2, 1), trening_do=date(2021, 3, 31),
    validacija_od=date(2021, 4, 1), validacija_do=date(2021, 4, 15),
    test_od=date(2021, 4, 16), test_do=date(2021, 4, 30),
)


def _upisi(conn, od, do):
    """Veštačka potrošnja i meteo podaci za svaki sat (isto kao u testovima faze 4)."""
    sati = pd.date_range(pd.Timestamp(od), pd.Timestamp(do) + pd.Timedelta(hours=23), freq="h")
    dan = np.arange(len(sati)) / 24
    temp = 8 + 6 * np.sin(2 * np.pi * (sati.hour - 9) / 24) + 0.1 * dan
    vikend = (sati.day_of_week >= 5).astype(float)
    opterecenje = (2200 + 400 * np.sin(2 * np.pi * (sati.hour - 6) / 24)
                   - 250 * vikend - 15 * temp)
    repozitorijum.upisi_potrosnju(conn, pd.DataFrame({"vreme": sati, "opterecenje": opterecenje}))
    repozitorijum.upisi_meteo(conn, pd.DataFrame({
        "vreme": sati, "temp": temp, "feelslike": temp - 2, "dew": temp - 6,
        "humidity": 60 + 10 * np.cos(2 * np.pi * sati.hour / 24), "cloudcover": 40.0 + dan % 7,
    }))


@pytest.fixture(scope="module")
def radna_baza(tmp_path_factory):
    """Radni folder sa veštačkom bazom od 1. 1. do 30. 4. 2021; (folder, konekcija)."""
    folder = tmp_path_factory.mktemp("radni_eksp")
    conn = otvori(folder)
    _upisi(conn, "2021-01-01", "2021-04-30")
    yield folder, conn
    conn.close()


def _otisak(folder: Path) -> dict:
    """Putanja → SHA-256 za sve fajlove u folderu (rekurzivno)."""
    if not folder.exists():
        return {}
    return {str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder.rglob("*")) if p.is_file()}


def _bez_ispisa(*_):
    pass


# --- podela i prozori ---------------------------------------------------------------


def test_podela_po_odluci_4():
    p = e.PODELA
    assert (p.pocetak, p.drugi_pocetak) == (date(2018, 1, 1), date(2019, 1, 1))
    assert p.trening_do == date(2021, 5, 31)
    assert (p.validacija_od, p.validacija_do) == (date(2021, 6, 1), date(2021, 7, 31))
    assert (p.test_od, p.test_do) == (date(2021, 8, 1), date(2021, 8, 30))
    assert p.test_trening_do == date(2021, 7, 31)          # odluka 40


def test_prozori_validacije_i_testa():
    val = e.prozori(date(2021, 6, 1), date(2021, 7, 31))
    assert len(val) == 9
    assert val[0] == (date(2021, 6, 1), date(2021, 6, 7))
    assert val[-1] == (date(2021, 7, 27), date(2021, 7, 31))     # poslednji kraći, 5 dana
    test = e.prozori(date(2021, 8, 1), date(2021, 8, 30))
    assert [p[0].day for p in test] == [1, 8, 15, 22, 29]
    assert test[-1] == (date(2021, 8, 29), date(2021, 8, 30))
    # prozori pokrivaju period bez preklapanja
    dani = sum((b - a).days + 1 for a, b in val)
    assert dani == 61


def test_metrike_perioda_ukupno_i_po_prozorima():
    sati = pd.date_range("2021-06-01", "2021-06-14 23:00", freq="h")
    y = pd.Series(100.0, index=sati)
    prognoza = pd.Series(np.where(sati < pd.Timestamp("2021-06-08"), 110.0, 95.0), index=sati)
    y = y.drop(sati[:3])                                   # sati bez stvarne vrednosti
    m, po = e.metrike_perioda(y, prognoza, date(2021, 6, 1), date(2021, 6, 14))
    assert m.ukupno == 14 * 24 and m.n == 14 * 24 - 3
    assert po == {"2021-06-01": pytest.approx(10.0), "2021-06-08": pytest.approx(5.0)}


# --- kombinacije --------------------------------------------------------------------


def test_osnovna_konfiguracija_bez_gubitka():
    k = e.osnovna_konfiguracija()
    assert k == {"meteo_ulazi": ["temp", "feelslike", "dew", "humidity"], "polupraznik": True}
    k["meteo_ulazi"].append("x")                          # kopija, ne konstanta
    assert "x" not in e.osnovna_konfiguracija()["meteo_ulazi"]
    # polazna tačka faze 7 (odluka 27), nezavisna od konstanti koje eksperimenti menjaju
    assert e.OSNOVNI_HIPERPARAMETRI == Hiperparametri([64, 32], 50, 64, 0.001, "relu", "mae")


def test_kombinacije_pocetka_i_gubitka():
    p = e.kombinacije_pocetka()
    assert [k.id for k in p] == ["pocetak-2018", "pocetak-2019"]
    assert [k.pocetak for k in p] == [date(2018, 1, 1), date(2019, 1, 1)]
    assert all(k.hp == e.OSNOVNI_HIPERPARAMETRI for k in p)
    g = e.kombinacije_gubitka()
    assert [k.hp.funkcija_gubitka for k in g] == ["mae", "mape"]
    assert all(dataclasses.replace(k.hp, funkcija_gubitka="mae") == e.OSNOVNI_HIPERPARAMETRI
               for k in g)


def test_mreza_hiperparametara_po_jedna_promena():
    kombinacije = e.kombinacije_hiperparametara()
    ids = [k.id for k in kombinacije]
    assert len(ids) == len(set(ids)) == len(e.VARIJANTE_HIPERPARAMETARA)
    assert kombinacije[0].id == "hiperparametri-osnova"
    assert kombinacije[0].hp == e.OSNOVNI_HIPERPARAMETRI
    osnova = dataclasses.asdict(e.OSNOVNI_HIPERPARAMETRI)
    for k in kombinacije[1:]:
        razlike = [polje for polje, v in dataclasses.asdict(k.hp).items() if v != osnova[polje]]
        assert len(razlike) == 1, k.id
        assert k.hp.aktivacija in AKTIVACIJE
    # razuman broj: 12 kombinacija × 3 seeda (cilj: ispod sat vremena na CPU-u)
    assert len(kombinacije) * len(SEEDOVI_EKSPERIMENATA) <= 40


def test_kombinacije_ulaza():
    kombinacije = {k.id: k for k in e.kombinacije_ulaza()}
    dodatne = [c for c in DOZVOLJENI_METEO_ULAZI if c not in list(e.OSNOVNI_METEO_ULAZI)]
    assert list(kombinacije) == (["ulazi-osnova", "ulazi-bez_polupraznika"]
                                 + [f"ulazi-+{c}" for c in dodatne])
    assert kombinacije["ulazi-bez_polupraznika"].konfiguracija["polupraznik"] is False
    assert kombinacije["ulazi-+cloudcover"].konfiguracija["meteo_ulazi"] == (
        list(e.OSNOVNI_METEO_ULAZI) + ["cloudcover"])
    # epizoda snega se izuzima samo kada su snow ili snowdepth ulaz (odluka 10)
    for c in dodatne:
        konf = kombinacije[f"ulazi-+{c}"].konfiguracija
        if c in ("snow", "snowdepth"):
            assert konf["dodatno_izuzeti"] == [["2020-02-09", "2020-02-10"]]
        else:
            assert "dodatno_izuzeti" not in konf
    assert "dodatno_izuzeti" not in kombinacije["ulazi-osnova"].konfiguracija


def test_dodatno_izuzeti_vraca_izuzete_periode():
    pre = priprema.IZUZETI_PERIODI
    with e._dodatno_izuzeti([["2020-02-09", "2020-02-10"]]):
        assert priprema.IZUZETI_PERIODI == list(pre) + [("2020-02-09", "2020-02-10")]
    assert priprema.IZUZETI_PERIODI is pre
    with pytest.raises(RuntimeError):
        with e._dodatno_izuzeti([["2020-02-09", "2020-02-10"]]):
            raise RuntimeError("prekid")
    assert priprema.IZUZETI_PERIODI is pre
    assert pre == IZUZETI_PERIODI


def test_epizoda_snega_izbacuje_sate_iz_treninga(radna_baza):
    _, conn = radna_baza
    konf = {"meteo_ulazi": ["temp"], "polupraznik": True}
    X, _ = priprema.skup_za_trening(conn, date(2021, 1, 1), date(2021, 3, 31), konf, "US")
    with e._dodatno_izuzeti([["2021-02-09", "2021-02-10"]]):
        Xi, _ = priprema.skup_za_trening(conn, date(2021, 1, 1), date(2021, 3, 31), konf, "US")
    assert len(X) - len(Xi) == 48
    assert not ((Xi.index >= "2021-02-09") & (Xi.index < "2021-02-11")).any()


# --- izvođenje: models/, CSV i ponovljivost -----------------------------------------------


def test_skript_ne_menja_models(radna_baza, tmp_path):
    """Kriterijum: broj i sadržaj foldera u models/ pre i posle isti (odluka 15)."""
    folder, conn = radna_baza
    v1 = folder_modela(folder) / "model_v1"
    v1.mkdir(parents=True, exist_ok=True)
    (v1 / "info.json").write_text('{"verzija": "model_v1"}', encoding="utf-8")
    (v1 / "model.keras").write_bytes(b"model")
    pre = _otisak(folder_modela(folder))
    csv_putanja = tmp_path / "eksperimenti.csv"

    e.izvedi(conn, folder, e.kombinacije_pocetka(PODELA, HP), "pocetak", csv_putanja,
             PODELA, ispis=_bez_ispisa)
    e.pokreni_test(conn, folder, "pocetak-2021", csv_putanja, PODELA, ispis=_bez_ispisa)

    assert _otisak(folder_modela(folder)) == pre
    assert sorted(p.name for p in folder_modela(folder).iterdir()) == ["model_v1"]


def test_skript_ne_pravi_models(tmp_path):
    folder = tmp_path / "radni"
    conn = otvori(folder)
    try:
        _upisi(conn, "2021-01-01", "2021-04-30")
        k = e.kombinacije_gubitka(PODELA, HP)[:1]
        e.izvedi(conn, folder, k, "gubitak", tmp_path / "e.csv", PODELA, seedovi=(42,),
                 ispis=_bez_ispisa)
    finally:
        conn.close()
    assert not folder_modela(folder).exists()


def test_csv_kolone_i_dodavanje(radna_baza, tmp_path):
    folder, conn = radna_baza
    csv_putanja = tmp_path / "izvestaj" / "eksperimenti.csv"
    k = e.kombinacije_ulaza(PODELA, HP, kolone=["cloudcover"])
    prvi = e.izvedi(conn, folder, k, "ulazi", csv_putanja, PODELA, ispis=_bez_ispisa)
    assert len(prvi) == 3 * len(SEEDOVI_EKSPERIMENATA)
    e.izvedi(conn, folder, k[:1], "ulazi", csv_putanja, PODELA, seedovi=(42,),
             ispis=_bez_ispisa)

    df = pd.read_csv(csv_putanja)
    assert tuple(df.columns) == e.KOLONE_CSV
    assert len(df) == len(prvi) + 1                       # stari redovi ostaju
    assert set(df["skup"]) == {"validacija"}
    assert set(df["seed"]) == set(SEEDOVI_EKSPERIMENATA)
    assert (df["n"] > 0).all() and (df["mape"] > 0).all() and (df["mae"] > 0).all()
    assert df["najbolja_epoha"].between(1, HP.epohe).all()
    red = df[df["id_eksperimenta"] == "ulazi-+cloudcover"].iloc[0]
    assert json.loads(red["konfiguracija"])["meteo_ulazi"][-1] == "cloudcover"
    assert json.loads(red["hiperparametri"]) == dataclasses.asdict(HP)
    prozori = json.loads(red["prozori"])
    assert list(prozori) == ["2021-04-01", "2021-04-08", "2021-04-15"]
    assert pd.Timestamp(red["vreme"]) <= pd.Timestamp.now()
    # bez polupraznika: model zaista dobija konfiguraciju bez te kolone (odluka 19)
    assert json.loads(df[df["id_eksperimenta"] == "ulazi-bez_polupraznika"]
                      .iloc[0]["konfiguracija"])["polupraznik"] is False
    # poslednji red po (id, seed, skup) zamenjuje raniji
    assert len(e.poslednji_redovi(df)) == len(prvi)


def test_mape_jednak_metrikama_validacije(radna_baza):
    """MAPE u CSV-u je MAPE modela najbolje epohe na celom periodu validacije (odluke 6, 32)."""
    folder, conn = radna_baza
    k = e.kombinacije_pocetka(PODELA, HP)[0]
    red = e.pokreni_validaciju(conn, folder, k, 42, PODELA)
    sati = pd.date_range("2021-04-01", "2021-04-15 23:00", freq="h")
    assert red["n"] <= len(sati)
    prozori = json.loads(red["prozori"])
    assert min(prozori.values()) <= red["mape"] <= max(prozori.values())


def test_isto_pokretanje_isti_seed_isti_mape(radna_baza):
    """Kriterijum: isto pokretanje sa istim seedom daje (gotovo) isti MAPE."""
    folder, conn = radna_baza
    k = e.kombinacije_hiperparametara(PODELA, HP, varijante=(("osnova", {}),))[0]
    a = e.pokreni_validaciju(conn, folder, k, 43, PODELA)
    b = e.pokreni_validaciju(conn, folder, k, 43, PODELA)
    assert a["mape"] == pytest.approx(b["mape"], abs=1e-3)
    assert a["najbolja_epoha"] == b["najbolja_epoha"]
    assert json.loads(a["prozori"]) == pytest.approx(json.loads(b["prozori"]), abs=1e-3)


# --- test (odluka 40) --------------------------------------------------------------------


def test_test_trenira_do_dana_pre_testa_sa_medijanom_epoha(radna_baza, tmp_path,
                                                           monkeypatch):
    folder, conn = radna_baza
    csv_putanja = tmp_path / "e.csv"
    k = e.kombinacije_pocetka(PODELA, HP)[0]
    for seed, epoha in zip(SEEDOVI_EKSPERIMENATA, (3, 1, 2)):
        red = e._red(k, "pocetak", seed, "validacija",
                     izracunaj_metrike(pd.Series([1.0]), pd.Series([1.0])), {}, epoha, 1.0)
        e.dodaj_red(csv_putanja, red)

    pozivi = []
    pravi = e.treniraj

    def treniraj_spy(*args, **kwargs):
        pozivi.append((args, kwargs))
        return pravi(*args, **kwargs)

    monkeypatch.setattr(e, "treniraj", treniraj_spy)
    redovi = e.pokreni_test(conn, folder, k.id, csv_putanja, PODELA, ispis=_bez_ispisa)

    assert len(pozivi) == len(SEEDOVI_EKSPERIMENATA)
    for (args, kwargs), seed in zip(pozivi, SEEDOVI_EKSPERIMENATA):
        assert args[2:4] == (PODELA.pocetak, date(2021, 4, 15))     # do dana pre testa
        assert args[4].epohe == 2                                    # medijana od 3, 1, 2
        assert kwargs.get("validacija_od") is None and kwargs["sacuvaj"] is False
        assert kwargs["seed"] == seed
    df = pd.read_csv(csv_putanja)
    test = df[df["skup"] == "test"]
    assert len(test) == len(redovi) == 3
    assert test["najbolja_epoha"].isna().all()
    assert all(json.loads(h)["epohe"] == 2 for h in test["hiperparametri"])
    assert (test["n"] > 0).all()
    assert list(json.loads(test.iloc[0]["prozori"])) == ["2021-04-16", "2021-04-23",
                                                         "2021-04-30"]
    assert e.postojeci_testovi(df) == ["pocetak-2021"]


def test_test_upozorava_i_ne_pokrece_ako_rezultat_postoji(radna_baza, tmp_path, capsys):
    folder, _ = radna_baza
    csv_putanja = tmp_path / "e.csv"
    k = e.kombinacije_pocetka(PODELA, HP)[0]
    m = izracunaj_metrike(pd.Series([1.0]), pd.Series([1.1]))
    e.dodaj_red(csv_putanja, e._red(k, "pocetak", 42, "validacija", m, {}, 2, 1.0))
    e.dodaj_red(csv_putanja, e._red(k, "test", 42, "test", m, {}, None, 1.0))
    pre = csv_putanja.read_bytes()

    kod = e.main(["--radni-folder", str(folder), "--csv", str(csv_putanja),
                  "test", "--id", k.id])
    assert kod == 2
    assert "UPOZORENJE" in capsys.readouterr().out
    assert csv_putanja.read_bytes() == pre


def test_ispis_radi_i_kada_izlaz_nije_utf8(radna_baza, tmp_path):
    """Upozorenje komande `test` (sa ć) se ispisuje u UTF-8 i kada je izlaz cp1252."""
    folder, _ = radna_baza
    csv_putanja = tmp_path / "e.csv"
    k = e.kombinacije_pocetka(PODELA, HP)[0]
    m = izracunaj_metrike(pd.Series([1.0]), pd.Series([1.1]))
    e.dodaj_red(csv_putanja, e._red(k, "test", 42, "test", m, {}, None, 1.0))
    pre = csv_putanja.read_bytes()
    koren = Path(__file__).resolve().parents[1]
    okruzenje = {kljuc: v for kljuc, v in os.environ.items() if kljuc != "PYTHONUTF8"}
    okruzenje["PYTHONIOENCODING"] = "cp1252"

    rezultat = subprocess.run(
        [sys.executable, str(koren / "eksperimenti.py"), "--radni-folder", str(folder),
         "--csv", str(csv_putanja), "test", "--id", k.id],
        cwd=koren, env=okruzenje, capture_output=True, timeout=300,
    )
    assert rezultat.returncode == 2, rezultat.stderr.decode("utf-8", "replace")
    assert "već postoji rezultat na testu" in rezultat.stdout.decode("utf-8")
    assert csv_putanja.read_bytes() == pre


def test_kombinacija_iz_csv_nepostojeci_id(tmp_path):
    with pytest.raises(KeyError):
        e.kombinacija_iz_csv(e.ucitaj_csv(tmp_path / "nema.csv"), "pocetak-2018")


# --- sažetak: pravila odluke 4 ----------------------------------------------------------


def _tabela_pocetka(mape_2018: float, mape_2019: float) -> pd.DataFrame:
    return pd.DataFrame([
        {"komanda": "pocetak", "id_eksperimenta": "pocetak-2018", "mape": mape_2018,
         "epohe": [35, 48, 41], "medijana_epoha": 41},
        {"komanda": "pocetak", "id_eksperimenta": "pocetak-2019", "mape": mape_2019,
         "epohe": [20, 30, 25], "medijana_epoha": 25},
    ])


@pytest.mark.parametrize("mape_2019, pobednik", [
    (6.11, "pocetak-2018"),       # bolja za 0,29 p. p.: nije dovoljno
    (6.10, "pocetak-2019"),       # tačno 0,3 p. p.
    (5.90, "pocetak-2019"),
    (6.50, "pocetak-2018"),       # lošija
])
def test_pravilo_pocetka_prag_0_3(mape_2019, pobednik):
    p = e.pobednik_pocetka(_tabela_pocetka(6.40, mape_2019))
    assert p["pobednik"] == pobednik
    assert p["medijana_epoha"] == (41 if pobednik == "pocetak-2018" else 25)


def test_medijana_epoha():
    assert e.medijana_epoha([35, 48, 41]) == 41
    assert e.medijana_epoha([10, 10, 50]) == 10
    with pytest.raises(ValueError):
        e.medijana_epoha([])


def _red_csv(id_, komanda, pocetak, seed, mape, epoha, skup="validacija", prozori=None):
    return {
        "id_eksperimenta": id_, "komanda": komanda, "pocetak": pocetak,
        "konfiguracija": json.dumps(e.osnovna_konfiguracija()),
        "hiperparametri": json.dumps(dataclasses.asdict(HP)), "seed": seed, "skup": skup,
        "mape": mape, "mae": mape * 25, "n": 300, "najbolja_epoha": epoha, "trajanje_s": 1.0,
        "vreme": "2026-12-10 12:00:00",
        "prozori": json.dumps(prozori or {"2021-04-01": mape, "2021-04-08": mape}),
    }


def test_sazetak_proseci_pobednik_epohe_i_naivna(radna_baza, tmp_path):
    folder, conn = radna_baza
    csv_putanja = tmp_path / "e.csv"
    redovi = []
    for seed, (m18, m19, e18, e19) in zip(SEEDOVI_EKSPERIMENATA,
                                          [(6.4, 6.2, 35, 20), (6.5, 6.3, 48, 30),
                                           (6.3, 6.1, 41, 25)]):
        redovi.append(_red_csv("pocetak-2018", "pocetak", "2021-01-01", seed, m18, e18))
        redovi.append(_red_csv("pocetak-2019", "pocetak", "2021-02-01", seed, m19, e19))
    for r in redovi:
        e.dodaj_red(csv_putanja, r)

    tabela = e.proseci(e.ucitaj_csv(csv_putanja))
    t = tabela.set_index("id_eksperimenta")
    assert t.loc["pocetak-2018", "mape"] == pytest.approx(6.4)
    assert t.loc["pocetak-2018", "std"] == pytest.approx(0.1)
    assert t.loc["pocetak-2018", "medijana_epoha"] == 41

    podela = dataclasses.replace(PODELA, pocetak=date(2018, 1, 1),
                                 drugi_pocetak=date(2019, 1, 1))
    tekst = e.napravi_sazetak(conn, csv_putanja, podela)
    # razlika 0,2 p. p. < 0,3: ostaje 2018, epohe za finalni model 41 (odluka 4)
    assert "**0,20 p. p.**" in tekst and "je pobednik **`pocetak-2018`**" in tekst
    assert "| pocetak | `pocetak-2018` | 6,40 % | 0,10 | 35, 48, 41 | 41 |" in tekst

    X, y = priprema.skup_za_trening(conn, PODELA.validacija_od, PODELA.validacija_do,
                                    e.osnovna_konfiguracija(), "US")
    naivna = izracunaj_metrike(y, X["potrosnja_pre_7d"])
    assert f"MAPE **{e._broj(naivna.mape, 2)} %** (N = {naivna.n} od 360)" in tekst


def test_naivna_prognoza_na_satima_osnovnog_skupa(radna_baza):
    _, conn = radna_baza
    m, po = e.naivna_prognoza(conn, PODELA.validacija_od, PODELA.validacija_do)
    X, y = priprema.skup_za_trening(conn, PODELA.validacija_od, PODELA.validacija_do,
                                    e.osnovna_konfiguracija(), "US")
    direktno = izracunaj_metrike(y, X["potrosnja_pre_7d"])
    assert m.mape == pytest.approx(direktno.mape) and m.n == direktno.n
    assert m.ukupno == 15 * 24
    assert list(po) == ["2021-04-01", "2021-04-08", "2021-04-15"]


def test_sazetak_iz_komandne_linije(radna_baza, tmp_path):
    folder, _ = radna_baza
    csv_putanja, md = tmp_path / "e.csv", tmp_path / "izvestaj" / "e.md"
    e.dodaj_red(csv_putanja, _red_csv("gubitak-mae", "gubitak", "2018-01-01", 42, 6.4, 35))
    e.dodaj_red(csv_putanja, _red_csv("gubitak-mape", "gubitak", "2018-01-01", 42, 6.1, 30))
    assert e.main(["--radni-folder", str(folder), "--csv", str(csv_putanja), "--md", str(md),
                   "sazetak"]) == 0
    tekst = md.read_text(encoding="utf-8")
    assert "Najmanji prosečan MAPE: **`gubitak-mape`**" in tekst
    assert "## Naivna prognoza" in tekst


def test_komanda_odbija_bazu_bez_podataka_do_kraja_testa(radna_baza, tmp_path):
    folder, _ = radna_baza          # veštačka baza ide samo do 30. 4. 2021
    with pytest.raises(SystemExit, match="nema podatke"):
        e.main(["--radni-folder", str(folder), "--csv", str(tmp_path / "e.csv"), "pocetak"])
    assert not (tmp_path / "e.csv").exists()


# --- stvarni podaci ---------------------------------------------------------------------


@pytest.fixture(scope="module")
def stvarni_radni_folder(tmp_path_factory, folder_training_modul):
    folder = tmp_path_factory.mktemp("stvarni_eksp")
    conn = otvori(folder)
    uvoz.uvezi_potrosnju(conn, uvoz.fajlovi_potrosnje_iz_foldera(
        folder_training_modul / "Load Data"))
    uvoz.uvezi_meteo(conn, sorted((folder_training_modul / "Weather Data").glob("*.csv")))
    conn.close()
    return folder


@pytest.fixture(scope="module")
def folder_training_modul():
    folder = Path(__file__).resolve().parents[1] / "Training"
    if not folder.is_dir():
        pytest.skip("Folder Training/ ne postoji.")
    return folder


@pytest.mark.spori
def test_stvarni_podaci_naivna_i_kratka_kombinacija(stvarni_radni_folder, tmp_path):
    """Naivna prognoza na validaciji kao u fazi 4 (17,1 %); komanda ne dira models/."""
    folder = stvarni_radni_folder
    conn = otvori(folder)
    try:
        m, po = e.naivna_prognoza(conn, e.PODELA.validacija_od, e.PODELA.validacija_do)
        assert m.n == 1453 and m.ukupno == 1464
        assert m.mape == pytest.approx(17.07, abs=0.01)
        assert len(po) == 9
    finally:
        conn.close()

    csv_putanja = tmp_path / "e.csv"
    assert e.main(["--radni-folder", str(folder), "--csv", str(csv_putanja), "kombinacija",
                   "--naziv", "kratka", "--pocetak", "2021-01-01", "--epohe", "2"]) == 0
    df = pd.read_csv(csv_putanja)
    assert len(df) == len(SEEDOVI_EKSPERIMENATA)
    assert set(df["id_eksperimenta"]) == {"kombinacija-kratka"}
    assert (df["n"] == 1453).all()
    assert not folder_modela(folder).exists()
