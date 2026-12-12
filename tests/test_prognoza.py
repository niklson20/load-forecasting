"""Testovi prognoze, izvoza i prikaza (faza 5).

Odluke 3, 5, 6, 8, 9, 11, 16, 18, 19, 21, 29, 31 i 35. Brzi testovi rade na veštačkoj bazi
(potrošnja 1. 7 – 30. 8. 2021, meteo 1. 7 – 6. 9. 2021) i na dve verzije modela istreniranim
jednom za ceo modul; svaki test dobija svoju kopiju verzija i svoju bazu u `tmp_path`.
"""

import json
import re
import shutil
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from conftest import GeneratorCsv
from data_access import repozitorijum
from services import priprema, prognoza, trening, uvoz
from services.konfiguracija import ENKODING_IZVOZA, KOLONE_IZVOZA, KONFIGURACIJA_MODELA
from services.metrike import izracunaj_metrike
from services.putanje import folder_izvoza, folder_modela, otvori
from services.tipovi import Hiperparametri, NevazeciZahtev, PrognozaOdbijena
from services.verzije_modela import lista_verzija, ucitaj_verziju

HP = Hiperparametri([8, 4], 2, 64, 0.01, "relu", "mae")
PODACI_OD = "2021-07-01"
POTROSNJA_DO = "2021-08-30 23:00"
METEO_DO = "2021-09-06 23:00"
TRENING_OD, TRENING_DO = date(2021, 7, 1), date(2021, 8, 15)
# druga verzija ima drugačije ulaze, da se vidi da prognoza čita info.json (odluka 19)
KONFIG_V2 = {"meteo_ulazi": ["temp", "humidity"], "polupraznik": False}
ODBRANA = date(2021, 8, 31)
BOM = b"\xef\xbb\xbf"


# --- veštački podaci ----------------------------------------------------------------


def _temp(sati: pd.DatetimeIndex) -> np.ndarray:
    dan = (sati - pd.Timestamp(PODACI_OD)) / pd.Timedelta(days=1)
    return 22 + 6 * np.sin(2 * np.pi * (sati.hour - 9) / 24) + 2 * np.sin(np.asarray(dan) / 5)


def _upisi_potrosnju(conn, od, do):
    sati = pd.date_range(od, do, freq="h")
    vikend = (sati.day_of_week >= 5).astype(float)
    opterecenje = (2200 + 400 * np.sin(2 * np.pi * (sati.hour - 6) / 24)
                   - 250 * vikend + 12 * _temp(sati))
    repozitorijum.upisi_potrosnju(conn, pd.DataFrame({"vreme": sati, "opterecenje": opterecenje}))


def _upisi_meteo(conn, od, do):
    sati = pd.date_range(od, do, freq="h")
    temp = _temp(sati)
    repozitorijum.upisi_meteo(conn, pd.DataFrame({
        "vreme": sati, "temp": temp, "feelslike": temp + 1, "dew": temp - 8,
        "humidity": 60 + 15 * np.cos(2 * np.pi * sati.hour / 24), "cloudcover": 40.0,
        "uvindex": np.clip(6 - np.abs(sati.hour - 13), 0, None),   # ulaz po odluci 41
    }))


def _upisi_podatke(conn):
    _upisi_potrosnju(conn, PODACI_OD, POTROSNJA_DO)
    _upisi_meteo(conn, PODACI_OD, METEO_DO)


def _sql(conn, sql, *parametri):
    conn.execute(sql, [str(pd.Timestamp(p)) for p in parametri])
    conn.commit()


def _obrisi_potrosnju(conn, od, do):
    """Pravi rupu u potrošnji (NULL, kao duža rupa posle uvoza)."""
    _sql(conn, "UPDATE potrosnja SET opterecenje = NULL WHERE vreme BETWEEN ? AND ?", od, do)


def _broj_redova(conn) -> tuple[int, int]:
    return (conn.execute("SELECT COUNT(*) FROM pokretanje_prognoze").fetchone()[0],
            conn.execute("SELECT COUNT(*) FROM prognoza").fetchone()[0])


def _izvozi(radni) -> list[str]:
    folder = folder_izvoza(radni)
    return sorted(p.name for p in folder.iterdir()) if folder.exists() else []


def _sati(od, do) -> pd.DatetimeIndex:
    return pd.date_range(od, do, freq="h", name="vreme")


def _info(radni, verzija="model_v1") -> dict:
    return json.loads((folder_modela(radni) / verzija / "info.json").read_text(encoding="utf-8"))


# --- fixture-i ----------------------------------------------------------------------


@pytest.fixture(scope="module")
def sablon(tmp_path_factory) -> Path:
    """Radni folder sa dve istrenirane verzije: `model_v1` (konstanta) i `model_v2` (KONFIG_V2)."""
    folder = tmp_path_factory.mktemp("sablon")
    conn = otvori(folder)
    _upisi_podatke(conn)
    assert trening.treniraj(conn, folder, TRENING_OD, TRENING_DO, HP).verzija == "model_v1"
    assert trening.treniraj(conn, folder, TRENING_OD, TRENING_DO, HP, seed=43,
                            konfiguracija=KONFIG_V2).verzija == "model_v2"
    conn.close()
    return folder


@pytest.fixture
def radni(sablon, tmp_path) -> Path:
    """Novi radni folder sa kopijom verzija modela iz šablona (bez baze i exports/)."""
    folder = tmp_path / "radni"
    shutil.copytree(folder_modela(sablon), folder_modela(folder))
    return folder


@pytest.fixture
def baza(radni):
    conn = otvori(radni)
    _upisi_podatke(conn)
    yield conn
    conn.close()


# --- podrazumevani početak ------------------------------------------------------------


def test_podrazumevani_pocetak_prazna_baza(prazna_baza):
    assert prognoza.podrazumevani_pocetak(prazna_baza) is None


def test_podrazumevani_pocetak_dan_posle_poslednjeg_sata(baza):
    assert prognoza.podrazumevani_pocetak(baza) == ODBRANA
    # NULL sati posle poslednjeg podatka se ne računaju
    repozitorijum.upisi_potrosnju(baza, pd.DataFrame(
        {"vreme": _sati("2021-08-31", "2021-08-31 23:00"), "opterecenje": np.nan}))
    assert prognoza.podrazumevani_pocetak(baza) == ODBRANA
    # poslednji ne-NULL sat usred dana: početak je i dalje sledeći dan
    _obrisi_potrosnju(baza, "2021-08-30 11:00", "2021-08-30 23:00")
    assert prognoza.podrazumevani_pocetak(baza) == ODBRANA
    _obrisi_potrosnju(baza, "2021-08-30 00:00", "2021-08-30 10:00")
    assert prognoza.podrazumevani_pocetak(baza) == date(2021, 8, 30)


# --- pokretanje prognoze ---------------------------------------------------------------


def test_prognoza_sedmice_odbrane(baza, radni):
    """Kriterijum: 31. 8. 2021, 7 dana, meteo do 6. 9. 23:00 → 168 redova, bez zamena."""
    r = prognoza.pokreni_prognozu(baza, radni, ODBRANA, 7, "model_v1")

    assert list(r.prognoza.columns) == ["vreme", "opterecenje"]
    assert len(r.prognoza) == 168
    assert pd.DatetimeIndex(r.prognoza["vreme"]).equals(
        _sati("2021-08-31 00:00", "2021-09-06 23:00"))
    assert np.isfinite(r.prognoza["opterecenje"]).all()
    assert r.poruke == []
    assert r.pokretanje_id == 1

    zaglavlje = baza.execute(
        "SELECT pocetak, broj_dana, verzija_modela, csv_fajl, vreme_izvrsavanja "
        "FROM pokretanje_prognoze").fetchall()
    assert len(zaglavlje) == 1
    pocetak, broj_dana, verzija, csv_fajl, vreme_izvrsavanja = zaglavlje[0]
    assert (pocetak, broj_dana, verzija) == ("2021-08-31 00:00:00", 7, "model_v1")
    assert csv_fajl == str(r.csv_putanja)
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", vreme_izvrsavanja)

    u_bazi = repozitorijum.citaj_najnovije_prognoze(baza, None, None)
    assert len(u_bazi) == 168
    np.testing.assert_array_equal(u_bazi["opterecenje"], r.prognoza["opterecenje"])

    assert r.csv_putanja.parent == folder_izvoza(radni)
    assert r.csv_putanja.is_file()
    stamp = pd.Timestamp(vreme_izvrsavanja).strftime("%Y%m%d-%H%M%S")
    assert r.csv_putanja.name == f"prognoza_2021-08-31_7d_{stamp}.csv"


@pytest.mark.parametrize("broj_dana", [1, 3])
def test_broj_dana_odredjuje_sate(baza, radni, broj_dana):
    r = prognoza.pokreni_prognozu(baza, radni, date(2021, 9, 2), broj_dana, "model_v1")
    sati = pd.DatetimeIndex(r.prognoza["vreme"])
    assert len(sati) == 24 * broj_dana
    assert sati[0] == pd.Timestamp("2021-09-02 00:00")
    assert sati[-1] == pd.Timestamp("2021-09-02 23:00") + pd.Timedelta(days=broj_dana - 1)
    assert f"_{broj_dana}d_" in r.csv_putanja.name


@pytest.mark.parametrize("broj_dana", [0, 8, -1, 2.5, True, "3", None])
def test_nedozvoljen_broj_dana(baza, radni, broj_dana):
    with pytest.raises(PrognozaOdbijena, match="od 1 do 7"):
        prognoza.pokreni_prognozu(baza, radni, ODBRANA, broj_dana, "model_v1")
    assert _broj_redova(baza) == (0, 0)
    assert not folder_izvoza(radni).exists()


def test_bez_pocetnog_datuma(baza, radni):
    with pytest.raises(PrognozaOdbijena, match="početni datum"):
        prognoza.pokreni_prognozu(baza, radni, None, 7, "model_v1")


def test_nepostojeca_verzija(baza, radni):
    with pytest.raises(NevazeciZahtev):
        prognoza.pokreni_prognozu(baza, radni, ODBRANA, 7, "model_v9")
    assert _broj_redova(baza) == (0, 0)
    assert not folder_izvoza(radni).exists()


# --- potrošnja pre 7 dana i zamene (odluka 11) ------------------------------------------


def test_zamena_od_14_dana_posle_sedmice_bez_podataka(baza, radni):
    """Kao 8. 4. 2021: sedmica bez podataka pre početka → svih 168 sati iz 14 dana ranije."""
    _obrisi_potrosnju(baza, "2021-08-01 00:00", "2021-08-07 23:00")
    sati = _sati("2021-08-08 00:00", "2021-08-14 23:00")
    X, poruke = prognoza._ulazi_prognoze(baza, sati, _info(radni))
    potrosnja = priprema._potrosnja_po_satu(baza, sati[0] - pd.Timedelta(days=14), sati[-1])
    np.testing.assert_array_equal(X["potrosnja_pre_7d"],
                                  potrosnja.reindex(sati - pd.Timedelta(days=14)))
    assert poruke == ["Za 168 od 168 sati korišćena je potrošnja od prije 14 dana."]

    r = prognoza.pokreni_prognozu(baza, radni, date(2021, 8, 8), 7, "model_v1")
    assert r.poruke == poruke
    assert len(r.prognoza) == 168


def test_zamena_samo_za_sate_bez_podatka(baza, radni):
    _obrisi_potrosnju(baza, "2021-08-03 00:00", "2021-08-03 23:00")
    sati = _sati("2021-08-08 00:00", "2021-08-14 23:00")
    X, poruke = prognoza._ulazi_prognoze(baza, sati, _info(radni))
    potrosnja = priprema._potrosnja_po_satu(baza, sati[0] - pd.Timedelta(days=14), sati[-1])
    zamenjeni = (sati >= "2021-08-10") & (sati < "2021-08-11")
    np.testing.assert_array_equal(X["potrosnja_pre_7d"][zamenjeni],
                                  potrosnja.reindex(sati[zamenjeni] - pd.Timedelta(days=14)))
    np.testing.assert_array_equal(X["potrosnja_pre_7d"][~zamenjeni],
                                  potrosnja.reindex(sati[~zamenjeni] - pd.Timedelta(days=7)))
    assert poruke == ["Za 24 od 168 sati korišćena je potrošnja od prije 14 dana."]


@pytest.mark.parametrize("od, dani", [("2021-07-25", 21), ("2021-07-18", 28)])
def test_zamena_21_i_28_dana(baza, radni, od, dani):
    _obrisi_potrosnju(baza, od, "2021-08-07 23:00")
    sati = _sati("2021-08-08 00:00", "2021-08-14 23:00")
    X, poruke = prognoza._ulazi_prognoze(baza, sati, _info(radni))
    potrosnja = priprema._potrosnja_po_satu(baza, sati[0] - pd.Timedelta(days=28), sati[-1])
    np.testing.assert_array_equal(X["potrosnja_pre_7d"],
                                  potrosnja.reindex(sati - pd.Timedelta(days=dani)))
    assert poruke == [f"Za 168 od 168 sati korišćena je potrošnja od prije {dani} dana."]


def test_zamene_redom_14_pa_21(baza, radni):
    """Sat bez podatka pre 7 i pre 14 dana dobija vrednost od pre 21 dan; ostali pravi ulaz."""
    _obrisi_potrosnju(baza, "2021-08-01 00:00", "2021-08-01 23:00")
    _obrisi_potrosnju(baza, "2021-07-25 00:00", "2021-07-25 23:00")
    _, poruke = prognoza._ulazi_prognoze(baza, _sati("2021-08-08", "2021-08-14 23:00"),
                                         _info(radni))
    assert poruke == ["Za 24 od 168 sati korišćena je potrošnja od prije 21 dana."]


def test_bez_potrosnje_ni_pre_28_dana_odbija(baza, radni):
    prognoza.pokreni_prognozu(baza, radni, ODBRANA, 1, "model_v1")
    pre = (_broj_redova(baza), _izvozi(radni))
    for dan in ("2021-08-03", "2021-07-27", "2021-07-20", "2021-07-13"):
        _obrisi_potrosnju(baza, f"{dan} 10:00", f"{dan} 10:00")
    with pytest.raises(PrognozaOdbijena) as greska:
        prognoza.pokreni_prognozu(baza, radni, date(2021, 8, 8), 7, "model_v1")
    poruka = str(greska.value)
    assert "10. 8. 2021. 10:00" in poruka
    assert "za 1 od 168 sati nema potrošnje" in poruka
    assert (_broj_redova(baza), _izvozi(radni)) == pre


def test_pocetak_vise_od_dan_posle_podataka(baza, radni):
    """Za kasnije dane horizonta potrošnja pre 7 dana još ne postoji → zamena od 14 dana."""
    _upisi_meteo(baza, "2021-09-07", "2021-09-10 23:00")
    r = prognoza.pokreni_prognozu(baza, radni, date(2021, 9, 1), 7, "model_v1")
    assert r.poruke == ["Za 24 od 168 sati korišćena je potrošnja od prije 14 dana."]


def test_ulazi_ne_zavise_od_potrosnje_od_pocetka_nadalje(baza, radni):
    """Kriterijum: obrisana potrošnja od početka prognoze nadalje ne menja rezultat."""
    pocetak = date(2021, 8, 20)
    r1 = prognoza.pokreni_prognozu(baza, radni, pocetak, 7, "model_v1")
    _sql(baza, "DELETE FROM potrosnja WHERE vreme >= ?", pocetak)
    assert repozitorijum.opseg_potrosnje(baza)[1] == pd.Timestamp("2021-08-19 23:00")
    r2 = prognoza.pokreni_prognozu(baza, radni, pocetak, 7, "model_v1")
    np.testing.assert_array_equal(r1.prognoza["opterecenje"], r2.prognoza["opterecenje"])
    assert r1.poruke == r2.poruke == []


# --- meteo ulazi (odluke 3, 11 i 16) ------------------------------------------------------


def test_meteo_rupa_od_30_sati_se_popunjava_interpolacijom(baza, radni):
    od, do = pd.Timestamp("2021-09-02 05:00"), pd.Timestamp("2021-09-03 10:00")
    _sql(baza, "UPDATE meteo SET temp = NULL, humidity = NULL WHERE vreme BETWEEN ? AND ?",
         od, do)
    sati = _sati("2021-08-31", "2021-09-06 23:00")
    X, poruke = prognoza._ulazi_prognoze(baza, sati, _info(radni))

    meteo = priprema._meteo_po_satu(baza, sati, ["temp", "humidity"])
    rupa = (sati >= od) & (sati <= do)
    assert rupa.sum() == 30 and meteo[rupa].isna().all().all()
    pre, posle = od - pd.Timedelta(hours=1), do + pd.Timedelta(hours=1)
    for k in ("temp", "humidity"):
        udeo = np.asarray((sati[rupa] - pre) / (posle - pre))
        ocekivano = meteo.loc[pre, k] + udeo * (meteo.loc[posle, k] - meteo.loc[pre, k])
        np.testing.assert_allclose(X.loc[rupa, k], ocekivano, rtol=1e-12)
        np.testing.assert_array_equal(X.loc[~rupa, k], meteo.loc[~rupa, k])
    assert poruke == ["Za 30 od 168 sati nedostajući meteorološki podaci popunjeni su iz "
                      "susjednih sati."]
    assert len(prognoza.pokreni_prognozu(baza, radni, ODBRANA, 7, "model_v1").prognoza) == 168


def test_meteo_prazno_na_kraju_perioda_najbliza_vrednost(baza, radni):
    """Red postoji, ali je prazan: unutar perioda je, pa se popunjava najbližom vrednošću."""
    _sql(baza, "UPDATE meteo SET temp = NULL WHERE vreme >= ?", "2021-09-06 12:00")
    sati = _sati("2021-08-31", "2021-09-06 23:00")
    X, _ = prognoza._ulazi_prognoze(baza, sati, _info(radni))
    poslednja = priprema._meteo_po_satu(baza, sati, ["temp"]).loc["2021-09-06 11:00", "temp"]
    assert (X.loc["2021-09-06 12:00":, "temp"] == poslednja).all()


def test_meteo_do_6_sati_van_perioda_najbliza_vrednost(baza, radni):
    _sql(baza, "DELETE FROM meteo WHERE vreme > ?", "2021-09-06 17:00")
    sati = _sati("2021-08-31", "2021-09-06 23:00")
    X, poruke = prognoza._ulazi_prognoze(baza, sati, _info(radni))
    poslednji = priprema._meteo_po_satu(baza, sati, ["temp", "dew"]).loc["2021-09-06 17:00"]
    for k in ("temp", "dew"):
        assert (X.loc["2021-09-06 18:00":, k] == poslednji[k]).all()
    assert poruke == ["Za 6 sati poslije 6. 9. 2021. 17:00 (kraj meteoroloških podataka) "
                      "korišćena je posljednja poznata vrijednost."]
    assert len(prognoza.pokreni_prognozu(baza, radni, ODBRANA, 7, "model_v1").prognoza) == 168


def test_meteo_vise_od_6_sati_van_perioda_odbija(baza, radni):
    """Kriterijum: odbijena prognoza ne menja `pokretanje_prognoze` ni `exports/`."""
    prognoza.pokreni_prognozu(baza, radni, ODBRANA, 2, "model_v1")
    pre = (_broj_redova(baza), _izvozi(radni))
    assert pre[0] == (1, 48) and len(pre[1]) == 1

    _sql(baza, "DELETE FROM meteo WHERE vreme > ?", "2021-09-06 16:00")
    with pytest.raises(PrognozaOdbijena) as greska:
        prognoza.pokreni_prognozu(baza, radni, ODBRANA, 7, "model_v1")
    assert ("meteorološki podaci postoje do 6. 9. 2021. 16:00, izaberite manji broj dana"
            in str(greska.value))
    assert (_broj_redova(baza), _izvozi(radni)) == pre

    # manji broj dana prolazi
    assert len(prognoza.pokreni_prognozu(baza, radni, ODBRANA, 6, "model_v1").prognoza) == 144


@pytest.mark.parametrize("pocetak", [date(2021, 9, 7), date(2021, 9, 8)])
def test_pocetak_posle_meteo_perioda(baza, radni, pocetak):
    """Ni prvi dan nije pokriven: poruka traži raniji datum ili uvoz, ne manji broj dana."""
    with pytest.raises(PrognozaOdbijena) as greska:
        prognoza.pokreni_prognozu(baza, radni, pocetak, 1, "model_v1")
    assert str(greska.value) == (
        "Prognoza nije pokrenuta: meteorološki podaci postoje do 6. 9. 2021. 23:00, izaberite "
        "raniji početni datum ili uvezite meteorološke podatke za period prognoze.")
    assert _broj_redova(baza) == (0, 0)


def test_pocetak_pre_meteo_perioda(baza, radni):
    _sql(baza, "DELETE FROM meteo WHERE vreme < ?", "2021-07-20")
    with pytest.raises(PrognozaOdbijena, match="postoje tek od 20. 7. 2021. 00:00"):
        prognoza.pokreni_prognozu(baza, radni, date(2021, 7, 15), 1, "model_v1")
    # do 6 sati pre početka perioda se popunjava; model_v2 nema dodatne ulaze, kojima bi trebali
    # i meteo podaci 7 dana pre prognoze (odluka 51, tests/test_dodatni_ulazi.py)
    X, poruke = prognoza._ulazi_prognoze(baza, _sati("2021-07-19 18:00", "2021-07-20 23:00"),
                                         _info(radni, "model_v2"))
    assert not X.isna().any().any()
    assert poruke[-1].startswith("Za 6 sati prije 20. 7. 2021. 00:00")


def test_bez_meteo_podataka_odbija(baza, radni):
    _sql(baza, "DELETE FROM meteo")
    with pytest.raises(PrognozaOdbijena, match="nema meteoroloških podataka"):
        prognoza.pokreni_prognozu(baza, radni, ODBRANA, 7, "model_v1")
    assert _broj_redova(baza) == (0, 0)
    assert not folder_izvoza(radni).exists()


def test_kolona_bez_ijedne_vrednosti_odbija(baza, radni):
    _sql(baza, "UPDATE meteo SET dew = NULL")
    with pytest.raises(PrognozaOdbijena, match="dew"):
        prognoza.pokreni_prognozu(baza, radni, ODBRANA, 7, "model_v1")
    # model_v2 ne koristi dew (odluka 16: popunjavaju se samo kolone modela)
    assert len(prognoza.pokreni_prognozu(baza, radni, ODBRANA, 7, "model_v2").prognoza) == 168


def test_neocisceni_meteo_fajl_preko_uvoza(radni, generator_csv):
    """Kriterijum: rupa od 30 sati i `-99.9` iz neočišćenog fajla ne stižu do modela."""
    conn = otvori(radni)
    try:
        _upisi_potrosnju(conn, PODACI_OD, POTROSNJA_DO)
        rupa = _sati("2021-09-02 05:00", "2021-09-03 10:00")      # 30 sati
        # od 23. 8: model_v1 ima dodatne ulaze, kojima treba i temp 7 dana pre prognoze (odluka 51)
        fajl = generator_csv.meteo(
            "2021-08-23", "2021-09-06", ime="weather_test.csv",
            izostavi=[str(t) for t in rupa[:-1]],
            izmene={(str(rupa[-1]), "temp"): -99.9, ("2021-09-04 15:00", "temp"): -99.9},
        )
        uvoz.uvezi_meteo(conn, [fajl])

        sati = _sati("2021-08-31", "2021-09-06 23:00")
        meteo = priprema._meteo_po_satu(conn, sati, ["temp", "feelslike", "dew", "humidity"])
        assert meteo.loc[rupa, "temp"].isna().all()           # duža rupa ostaje NULL posle uvoza
        assert meteo["temp"].notna().sum() == 168 - 30         # -99.9 van rupe je interpoliran

        X, poruke = prognoza._ulazi_prognoze(conn, sati, _info(radni))
        assert not X.isna().any().any()
        assert X["temp"].min() > -40
        assert poruke == ["Za 30 od 168 sati nedostajući meteorološki podaci popunjeni su iz "
                          "susjednih sati."]
        r = prognoza.pokreni_prognozu(conn, radni, ODBRANA, 7, "model_v1")
        assert len(r.prognoza) == 168
    finally:
        conn.close()


# --- isti ulazi kao u treningu (odluke 19 i 35) -------------------------------------------


@pytest.mark.parametrize("verzija", ["model_v1", "model_v2"])
def test_isti_ulazi_kao_u_treningu(baza, radni, verzija):
    """Kriterijum: za prošlu sedmicu bez rupa prognoza = `predvidi` nad `skup_za_trening`."""
    od, do = date(2021, 8, 16), date(2021, 8, 22)
    model, skaler, info = ucitaj_verziju(radni, verzija)
    X_tr, _ = priprema.skup_za_trening(baza, od, do, info["konfiguracija_modela"],
                                       info["zemlja_praznika"])
    assert len(X_tr) == 168

    X, poruke = prognoza._ulazi_prognoze(baza, priprema._sati_perioda(od, do), info)
    pd.testing.assert_frame_equal(X, X_tr)
    assert list(X.columns) == info["ulazi"]

    r = prognoza.pokreni_prognozu(baza, radni, od, 7, verzija)
    assert r.poruke == poruke == []
    np.testing.assert_allclose(r.prognoza["opterecenje"],
                               trening.predvidi(model, skaler, X_tr).to_numpy(), rtol=1e-6)


def test_konfiguracija_iz_info_a_ne_iz_konstante(baza, radni, monkeypatch):
    """Promena konstante posle treninga ne menja ulaze prognoze (odluka 19)."""
    pre = prognoza.pokreni_prognozu(baza, radni, ODBRANA, 1, "model_v1").prognoza
    monkeypatch.setitem(KONFIGURACIJA_MODELA, "meteo_ulazi", ["temp", "cloudcover"])
    monkeypatch.setitem(KONFIGURACIJA_MODELA, "polupraznik", False)
    posle = prognoza.pokreni_prognozu(baza, radni, ODBRANA, 1, "model_v1").prognoza
    np.testing.assert_array_equal(pre["opterecenje"], posle["opterecenje"])

    X, _ = prognoza._ulazi_prognoze(baza, _sati("2021-08-31", "2021-08-31 23:00"),
                                    _info(radni, "model_v2"))
    assert list(X.columns) == priprema.lista_ulaza(KONFIG_V2)
    assert "polupraznik" not in X.columns and "dew" not in X.columns


def test_kolone_razlicite_od_info_ulazi_greska_u_programu(baza, radni):
    """Kolone ulaza moraju biti tačno `info['ulazi']` (odluka 35); inače greška u programu."""
    kopija = folder_modela(radni) / "model_v3"
    shutil.copytree(folder_modela(radni) / "model_v1", kopija)
    info = _info(radni, "model_v3")
    info["ulazi"] = list(reversed(info["ulazi"]))
    (kopija / "info.json").write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")

    with pytest.raises(ValueError, match="nisu lista ulaza"):
        prognoza.pokreni_prognozu(baza, radni, ODBRANA, 7, "model_v3")
    assert _broj_redova(baza) == (0, 0)
    assert not folder_izvoza(radni).exists()


# --- CSV izvoz (odluka 8) ------------------------------------------------------------


@pytest.mark.parametrize("broj_dana", [1, 7])
def test_csv_automatskog_izvoza(baza, radni, broj_dana):
    r = prognoza.pokreni_prognozu(baza, radni, ODBRANA, broj_dana, "model_v1")
    sadrzaj = r.csv_putanja.read_bytes()
    assert sadrzaj.startswith(BOM)
    assert sadrzaj == prognoza.csv_izvoza(r.prognoza)

    linije = sadrzaj.decode(ENKODING_IZVOZA).splitlines()
    assert linije[0] == "Datum i vrijeme,Prognozirano opterećenje"
    assert linije[0] == ",".join(KOLONE_IZVOZA)
    assert len(linije) == 1 + 24 * broj_dana
    assert linije[1].startswith("2021-08-31 00:00,")
    for linija in linije[1:]:
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2},\d+\.\d+(e[+-]\d+)?", linija)

    procitano = pd.read_csv(r.csv_putanja, encoding=ENKODING_IZVOZA)
    assert list(procitano.columns) == list(KOLONE_IZVOZA)
    np.testing.assert_array_equal(procitano[KOLONE_IZVOZA[1]], r.prognoza["opterecenje"])
    assert (pd.to_datetime(procitano[KOLONE_IZVOZA[0]]) == r.prognoza["vreme"]).all()


def test_csv_izvoza_zanemaruje_ostale_kolone():
    df = pd.DataFrame({
        "vreme": pd.to_datetime(["2021-08-31 00:00", "2021-08-31 01:00"]),
        "opterecenje": [2345.5, 2210.25],
        "pokretanje_id": [3, 4],
        "ostvareno": [np.nan, 2200.0],
    })
    ocekivano = ("Datum i vrijeme,Prognozirano opterećenje\n"
                 "2021-08-31 00:00,2345.5\n"
                 "2021-08-31 01:00,2210.25\n").encode("utf-8-sig")
    assert prognoza.csv_izvoza(df) == ocekivano
    assert prognoza.csv_izvoza(df[["opterecenje", "vreme"]]) == ocekivano

    prazno = prognoza.csv_izvoza(df.iloc[:0])
    assert prazno == "Datum i vrijeme,Prognozirano opterećenje\n".encode("utf-8-sig")


def test_putanja_izvoza_ne_prepisuje_postojeci_fajl(radni):
    vreme = pd.Timestamp("2026-12-10 14:03:22")
    folder_izvoza(radni).mkdir(parents=True)
    prva = prognoza._putanja_izvoza(radni, ODBRANA, 7, vreme)
    assert prva.name == "prognoza_2021-08-31_7d_20261210-140322.csv"
    prva.write_text("x")
    druga = prognoza._putanja_izvoza(radni, ODBRANA, 7, vreme)
    assert druga.name == "prognoza_2021-08-31_7d_20261210-140322_2.csv"


# --- prikaz (odluke 5, 9 i 29) ----------------------------------------------------------


def test_prikaz_dva_pokretanja_za_isti_period(baza, radni):
    r1 = prognoza.pokreni_prognozu(baza, radni, ODBRANA, 7, "model_v1")
    r2 = prognoza.pokreni_prognozu(baza, radni, ODBRANA, 7, "model_v2")
    assert r2.pokretanje_id > r1.pokretanje_id
    assert r2.csv_putanja != r1.csv_putanja and r1.csv_putanja.is_file()
    assert not np.allclose(r1.prognoza["opterecenje"], r2.prognoza["opterecenje"])

    df, sa_prognozom, ukupno = prognoza.prognoze_za_prikaz(baza, ODBRANA, date(2021, 9, 6))
    assert (sa_prognozom, ukupno) == (168, 168)
    assert list(df.columns) == ["vreme", "opterecenje", "pokretanje_id", "vreme_izvrsavanja",
                                "verzija_modela", "ostvareno"]
    np.testing.assert_array_equal(df["opterecenje"], r2.prognoza["opterecenje"])
    assert (df["pokretanje_id"] == r2.pokretanje_id).all()
    assert (df["verzija_modela"] == "model_v2").all()
    assert df["ostvareno"].isna().all()


def test_prikaz_delimicno_preklapanje(baza, radni):
    r1 = prognoza.pokreni_prognozu(baza, radni, ODBRANA, 7, "model_v1")
    r2 = prognoza.pokreni_prognozu(baza, radni, date(2021, 9, 3), 2, "model_v2")

    df, sa_prognozom, ukupno = prognoza.prognoze_za_prikaz(baza, date(2021, 8, 30),
                                                          date(2021, 9, 7))
    assert (sa_prognozom, ukupno) == (168, 9 * 24)
    assert len(df) == 168
    assert list(df["vreme"]) == list(r1.prognoza["vreme"])

    iz_drugog = (df["vreme"] >= "2021-09-03") & (df["vreme"] < "2021-09-05")
    assert iz_drugog.sum() == 48
    assert (df.loc[iz_drugog, "pokretanje_id"] == r2.pokretanje_id).all()
    assert (df.loc[~iz_drugog, "pokretanje_id"] == r1.pokretanje_id).all()
    np.testing.assert_array_equal(df.loc[iz_drugog, "opterecenje"], r2.prognoza["opterecenje"])
    np.testing.assert_array_equal(df.loc[~iz_drugog, "opterecenje"],
                                  r1.prognoza["opterecenje"][~iz_drugog.to_numpy()])

    # deo opsega: samo sati drugog pokretanja
    df, sa_prognozom, ukupno = prognoza.prognoze_za_prikaz(baza, date(2021, 9, 4),
                                                          date(2021, 9, 10))
    assert (sa_prognozom, ukupno) == (72, 168)


def test_prikaz_sa_ostvarenim(baza, radni):
    r = prognoza.pokreni_prognozu(baza, radni, date(2021, 8, 20), 2, "model_v1")
    _obrisi_potrosnju(baza, "2021-08-21 05:00", "2021-08-21 05:00")
    df, sa_prognozom, ukupno = prognoza.prognoze_za_prikaz(baza, date(2021, 8, 20),
                                                          date(2021, 8, 21))
    assert (sa_prognozom, ukupno) == (48, 48)
    stvarno = priprema._potrosnja_po_satu(baza, pd.Timestamp("2021-08-20"),
                                          pd.Timestamp("2021-08-21 23:00"))
    np.testing.assert_array_equal(df["ostvareno"], stvarno.to_numpy())
    assert df["ostvareno"].isna().sum() == 1

    m = izracunaj_metrike(df.set_index("vreme")["ostvareno"],
                          df.set_index("vreme")["opterecenje"])
    assert (m.n, m.ukupno) == (47, 48)
    assert prognoza.csv_izvoza(df) == prognoza.csv_izvoza(r.prognoza)


def test_prikaz_bez_prognoza(baza):
    df, sa_prognozom, ukupno = prognoza.prognoze_za_prikaz(baza, ODBRANA, date(2021, 9, 6))
    assert (len(df), sa_prognozom, ukupno) == (0, 0, 168)
    assert "ostvareno" in df.columns
    with pytest.raises(NevazeciZahtev):
        prognoza.prognoze_za_prikaz(baza, date(2021, 9, 6), ODBRANA)


# --- ceo tok na malim podacima (odluka 31) ------------------------------------------------


def test_ceo_tok_na_malim_podacima(radni_folder, generator_csv):
    """Veštački fajlovi → uvoz → trening od 2 epohe → prognoza → CSV izvoz, sve u `tmp_path`."""
    generator_csv.potrosnja_period("2021-03-01", "2021-04-10")
    meteo = generator_csv.meteo("2021-03-01", "2021-04-17", izmene={
        ("2021-04-13 07:00", "temp"): -99.9, ("2021-04-14 12:00", "humidity"): 999.0})

    conn = otvori(radni_folder)
    try:
        uvoz.uvezi_potrosnju(conn, uvoz.fajlovi_potrosnje_iz_foldera(
            generator_csv.folder_potrosnje))
        uvoz.uvezi_meteo(conn, [meteo])

        rt = trening.treniraj(conn, radni_folder, date(2021, 3, 1), date(2021, 4, 10), HP)
        assert rt.verzija == "model_v1" and len(rt.istorija["loss"]) == 2

        pocetak = prognoza.podrazumevani_pocetak(conn)
        assert pocetak == date(2021, 4, 11)
        verzija = lista_verzija(radni_folder)[0].naziv
        r = prognoza.pokreni_prognozu(conn, radni_folder, pocetak, 7, verzija)

        assert len(r.prognoza) == 168 and r.poruke == []
        assert r.csv_putanja.parent == folder_izvoza(radni_folder)
        assert str(r.csv_putanja).startswith(str(radni_folder))
        linije = r.csv_putanja.read_bytes().decode(ENKODING_IZVOZA).splitlines()
        assert linije[0] == ",".join(KOLONE_IZVOZA) and len(linije) == 169
        assert linije[1].startswith("2021-04-11 00:00,")
        assert linije[-1].startswith("2021-04-17 23:00,")
        # prognoza je u realnom opsegu veštačke potrošnje (oko 1.500–2.500)
        assert r.prognoza["opterecenje"].between(500, 5000).all()

        df, sa_prognozom, ukupno = prognoza.prognoze_za_prikaz(conn, pocetak, date(2021, 4, 17))
        assert (sa_prognozom, ukupno) == (168, 168)
    finally:
        conn.close()


# --- stvarni podaci (marker spori) ------------------------------------------------------


@pytest.fixture(scope="module")
def stvarno(tmp_path_factory):
    """Ceo `Training/`, plus neočišćen meteo fajl za 31. 8 – 6. 9. 2021. (kao `weather_test.csv`),
    i model od 2 epohe treniran na 2018 – 31. 5. 2021. Vraća (konekcija, radni folder)."""
    training = Path(__file__).resolve().parents[1] / "Training"
    if not training.is_dir():
        pytest.skip("Folder Training/ ne postoji.")
    radni = tmp_path_factory.mktemp("stvarni_radni")
    conn = otvori(radni)
    uvoz.uvezi_potrosnju(conn, uvoz.fajlovi_potrosnje_iz_foldera(training / "Load Data"))
    uvoz.uvezi_meteo(conn, sorted((training / "Weather Data").glob("*.csv")))
    assert repozitorijum.opseg_meteo(conn)[1] == pd.Timestamp("2021-08-30 23:00")
    test_fajl = GeneratorCsv(tmp_path_factory.mktemp("stvarni_ulaz")).meteo(
        "2021-08-31", "2021-09-06", ime="weather_test.csv",
        izmene={("2021-09-02 10:00", "temp"): -99.9})
    uvoz.uvezi_meteo(conn, [test_fajl])
    trening.treniraj(conn, radni, date(2018, 1, 1), date(2021, 5, 31), HP)
    yield conn, radni
    conn.close()


@pytest.mark.spori
def test_spori_sedmica_odbrane(stvarno):
    conn, radni = stvarno
    assert prognoza.podrazumevani_pocetak(conn) == ODBRANA
    r = prognoza.pokreni_prognozu(conn, radni, ODBRANA, 7, "model_v1")
    assert len(r.prognoza) == 168
    assert pd.DatetimeIndex(r.prognoza["vreme"]).equals(
        _sati("2021-08-31 00:00", "2021-09-06 23:00"))
    assert r.poruke == []
    linije = r.csv_putanja.read_bytes().decode(ENKODING_IZVOZA).splitlines()
    assert len(linije) == 169


@pytest.mark.spori
def test_spori_8_4_2021_zamena_od_14_dana(stvarno):
    """Kriterijum: 1–7. 4. 2021. nema potrošnje, pa 8–14. 4. koristi potrošnju od pre 14 dana."""
    conn, radni = stvarno
    r = prognoza.pokreni_prognozu(conn, radni, date(2021, 4, 8), 7, "model_v1")
    assert "Za 168 od 168 sati korišćena je potrošnja od prije 14 dana." in r.poruke
    sati = _sati("2021-04-08", "2021-04-14 23:00")
    X, _ = prognoza._ulazi_prognoze(conn, sati, _info(radni))
    stvarna = priprema._potrosnja_po_satu(conn, pd.Timestamp("2021-03-25"), sati[-1])
    np.testing.assert_array_equal(X["potrosnja_pre_7d"],
                                  stvarna.reindex(sati - pd.Timedelta(days=14)))


@pytest.mark.spori
def test_spori_odbijanje_van_meteo_perioda(stvarno):
    conn, radni = stvarno
    pre = (_broj_redova(conn), _izvozi(radni))
    with pytest.raises(PrognozaOdbijena) as greska:
        prognoza.pokreni_prognozu(conn, radni, date(2021, 9, 5), 7, "model_v1")
    assert ("meteorološki podaci postoje do 6. 9. 2021. 23:00, izaberite manji broj dana"
            in str(greska.value))
    assert (_broj_redova(conn), _izvozi(radni)) == pre


@pytest.mark.spori
def test_spori_isti_ulazi_kao_u_treningu(stvarno):
    conn, radni = stvarno
    od, do = date(2021, 8, 16), date(2021, 8, 22)
    model, skaler, info = ucitaj_verziju(radni, "model_v1")
    X_tr, _ = priprema.skup_za_trening(conn, od, do, info["konfiguracija_modela"],
                                       info["zemlja_praznika"])
    assert len(X_tr) == 168
    r = prognoza.pokreni_prognozu(conn, radni, od, 7, "model_v1")
    assert r.poruke == []
    np.testing.assert_allclose(r.prognoza["opterecenje"],
                               trening.predvidi(model, skaler, X_tr).to_numpy(), rtol=1e-6)
