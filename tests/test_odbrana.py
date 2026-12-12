"""Testovi faze 8: popunjavanje obrasca, odeljak odbrane u interfejsu i priprema simulacije.

Brzi testovi ne treniraju model: prognoze se upisuju u bazu direktno, kao pokretanja prognoze.
Spori testovi rade nad `Training/` u `tmp_path`, pa ne diraju glavnu bazu ni `models/`.
"""

import importlib
import io
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from data_access import repozitorijum
from services import metrike, prognoza, trening, uvoz
from services.konfiguracija import KOLONE_OBRASCA, PODRAZUMEVANI_HIPERPARAMETRI
from services.odbrana import popuni_obrazac
from services.putanje import folder_izvoza, otvori
from services.tipovi import NevazeciZahtev, PrognozaOdbijena

KOREN = Path(__file__).resolve().parents[1]
APP = KOREN / "app.py"

POCETAK = pd.Timestamp("2021-08-31 00:00")
SATI = pd.date_range(POCETAK, periods=168, freq="h")


def _alat():
    """Modul `alati/pripremi_simulaciju.py` (`alati/` nema `__init__.py`, uvozi se kao paket)."""
    return importlib.import_module("alati.pripremi_simulaciju")


def _vrednost(t: pd.Timestamp, osnova: float = 1000.0) -> float:
    """Prognoza za sat `t` u testovima: različita za svaki sat, sa decimalama."""
    return osnova + (t - POCETAK) / pd.Timedelta(hours=1) + 0.125


def _upisi_prognozu(conn, sati=SATI, osnova: float = 1000.0, bez=()) -> int:
    bez = {pd.Timestamp(t) for t in bez}
    izabrani = [t for t in sati if t not in bez]
    df = pd.DataFrame({"vreme": izabrani, "opterecenje": [_vrednost(t, osnova) for t in izabrani]})
    return repozitorijum.upisi_pokretanje_prognoze(
        conn, pd.Timestamp.now().floor("s"), sati[0], 7, "model_v1", None, df)


def _obrazac(folder: Path, oznake, *, ime="forecast_template.csv", bom=False, kraj="\n",
             load="", zaglavlje="DateTime,Load") -> Path:
    tekst = kraj.join([zaglavlje] + [f"{o},{load}" for o in oznake]) + kraj
    sadrzaj = ("﻿" + tekst if bom else tekst).encode("utf-8")
    putanja = Path(folder) / ime
    putanja.write_bytes(sadrzaj)
    return putanja


def _iso(sati=SATI) -> list[str]:
    return [t.strftime("%Y-%m-%d %H:%M:%S") for t in sati]


def _linije(putanja: Path) -> list[str]:
    return putanja.read_bytes().decode("utf-8-sig").splitlines()


@pytest.fixture
def baza(radni_folder):
    conn = otvori(radni_folder)
    _upisi_prognozu(conn)
    yield conn
    conn.close()


# --- popunjavanje: oznaka sata (odluka 12) ---------------------------------------------------


def test_obrazac_sa_oznakom_pocetka_sata(baza, radni_folder, tmp_path):
    obrazac = _obrazac(tmp_path, _iso())
    df, putanja = popuni_obrazac(baza, radni_folder, obrazac, "Prezime_Ime_123.csv")

    assert putanja == folder_izvoza(radni_folder) / "Prezime_Ime_123.csv"
    assert putanja.exists()
    assert list(df.columns) == list(KOLONE_OBRASCA) and len(df) == 168
    assert df["DateTime"].tolist() == _iso()
    assert df["Load"].tolist() == [_vrednost(t) for t in SATI]
    assert df.attrs["sat_oznacen_krajem"] is False


def test_obrazac_sa_oznakom_kraja_sata(baza, radni_folder, tmp_path):
    """Red `01:00` je sat 00:00–01:00, pa dobija prognozu sata sa oznakom 00:00 (odluka 12)."""
    kraj = _iso(SATI + pd.Timedelta(hours=1))
    assert kraj[0] == "2021-08-31 01:00:00" and kraj[-1] == "2021-09-07 00:00:00"
    df, putanja = popuni_obrazac(baza, radni_folder, _obrazac(tmp_path, kraj), "izlaz.csv")

    assert df["DateTime"].tolist() == kraj
    assert df["Load"].tolist() == [_vrednost(t) for t in SATI]
    assert df.attrs["sat_oznacen_krajem"] is True
    assert _linije(putanja)[1] == f"2021-08-31 01:00:00,{_vrednost(SATI[0])!r}"


def test_obrazac_sa_oznakom_24_00(baza, radni_folder, tmp_path):
    """Kraj sata zapisan kao `24:00` istog dana, a ne `00:00` sledećeg."""
    oznake = [f"{t.month}/{t.day}/{t.year} {t.hour + 1}:00" for t in SATI]
    assert oznake[23] == "8/31/2021 24:00" and oznake[24] == "9/1/2021 1:00"
    df, _ = popuni_obrazac(baza, radni_folder, _obrazac(tmp_path, oznake), "izlaz.csv")

    assert df["DateTime"].tolist() == oznake
    assert df["Load"].tolist() == [_vrednost(t) for t in SATI]
    assert df.attrs["sat_oznacen_krajem"] is True


@pytest.mark.parametrize("zapis", [
    lambda t: f"{t.month}/{t.day}/{t.year} {t.hour}:00",          # M/D/YYYY H:MM
    lambda t: t.strftime("%d.%m.%Y %H:%M"),                        # dan ispred meseca
    lambda t: t.strftime("%d.%m.%Y. %H:%M"),                       # sa tačkom posle godine
    lambda t: t.strftime("%Y-%m-%dT%H:%M"),                        # ISO sa T, bez sekundi
    lambda t: t.strftime(" %Y-%m-%d %H:%M:%S "),                   # razmaci oko oznake
], ids=["m_d_yyyy", "dd_mm_yyyy", "dd_mm_yyyy_tacka", "iso_t", "razmaci"])
def test_nestandardan_zapis_datuma_ostaje_bajt_za_bajt(baza, radni_folder, tmp_path, zapis):
    oznake = [zapis(t) for t in SATI]
    obrazac = _obrazac(tmp_path, oznake, bom=True, kraj="\r\n")
    df, putanja = popuni_obrazac(baza, radni_folder, obrazac, "izlaz.csv")

    assert df["Load"].tolist() == [_vrednost(t) for t in SATI]
    sadrzaj = putanja.read_bytes()
    original = obrazac.read_bytes()
    assert sadrzaj.startswith(b"\xef\xbb\xbf")                     # BOM kao u obrascu
    redovi = sadrzaj[3:].split(b"\r\n")
    redovi_obrasca = original[3:].split(b"\r\n")
    assert len(redovi) == len(redovi_obrasca) == 170               # zaglavlje, 168, prazno
    assert redovi[0] == b"DateTime,Load" and redovi[-1] == b""
    for novi, stari in zip(redovi[1:-1], redovi_obrasca[1:-1]):
        assert novi.rsplit(b",", 1)[0] == stari.rsplit(b",", 1)[0]
    assert sadrzaj == df.attrs["csv"]


def test_dan_ispred_meseca_bira_tumacenje_sa_uzastopnim_satima(baza, radni_folder, tmp_path):
    """`01.09.2021` je 1. 9, a ne 9. 1, jer su samo tako oznake uzastopni sati."""
    oznake = [t.strftime("%d.%m.%Y %H:%M") for t in SATI]
    df, _ = popuni_obrazac(baza, radni_folder, _obrazac(tmp_path, oznake), "izlaz.csv")
    assert df.loc[24, "DateTime"] == "01.09.2021 00:00"
    assert df.loc[24, "Load"] == _vrednost(pd.Timestamp("2021-09-01 00:00"))


# --- popunjavanje: izlaz -------------------------------------------------------------------


def test_izlaz_ima_format_obrasca(baza, radni_folder, tmp_path):
    obrazac = _obrazac(tmp_path, _iso())
    _, putanja = popuni_obrazac(baza, radni_folder, obrazac, "Prezime_Ime_BrojIndeksa.csv")

    linije = _linije(putanja)
    assert linije[0] == "DateTime,Load"
    assert len(linije) == 169
    assert not putanja.read_bytes().startswith(b"\xef\xbb\xbf")    # obrazac nema BOM
    assert b"\r\n" not in putanja.read_bytes()                      # ni CRLF
    for linija in linije[1:]:
        datum, load = linija.split(",")
        assert load and "." in load and float(load) > 0
    procitano = pd.read_csv(putanja, dtype=str)
    assert list(procitano.columns) == ["DateTime", "Load"]
    assert procitano["Load"].notna().all() and len(procitano) == 168


def test_postojeca_vrednost_load_u_obrascu_se_zamenjuje(baza, radni_folder, tmp_path):
    obrazac = _obrazac(tmp_path, _iso(), load="0")
    df, _ = popuni_obrazac(baza, radni_folder, obrazac, "izlaz.csv")
    assert df["Load"].tolist() == [_vrednost(t) for t in SATI]


def test_uzima_najnoviju_prognozu(baza, radni_folder, tmp_path):
    # drugo pokretanje samo za drugi dan: prvi dan ostaje iz prvog pokretanja
    _upisi_prognozu(baza, sati=SATI[24:48], osnova=5000.0)
    df, _ = popuni_obrazac(baza, radni_folder, _obrazac(tmp_path, _iso()), "izlaz.csv")
    assert df.loc[0, "Load"] == _vrednost(SATI[0])
    assert df.loc[24, "Load"] == _vrednost(SATI[24], 5000.0)
    assert df.loc[48, "Load"] == _vrednost(SATI[48])


def test_obrazac_drugacije_duzine(baza, radni_folder, tmp_path):
    """Izlaz ima onoliko redova koliko obrazac (npr. 24), istim redosledom."""
    oznake = _iso(SATI[:24])[::-1]
    df, putanja = popuni_obrazac(baza, radni_folder, _obrazac(tmp_path, oznake), "izlaz.csv")
    assert df["DateTime"].tolist() == oznake and len(_linije(putanja)) == 25
    assert df.loc[0, "Load"] == _vrednost(SATI[23])


def test_obrazac_kao_fajl_objekat(baza, radni_folder, tmp_path):
    """Interfejs predaje `UploadedFile`; ovde fajl-objekat sa nazivom."""
    obrazac = _obrazac(tmp_path, _iso())
    f = io.BytesIO(obrazac.read_bytes())
    f.name = "forecast_template.csv"
    df, putanja = popuni_obrazac(baza, radni_folder, f, "izlaz.csv")
    assert len(df) == 168 and putanja.exists()


def test_isti_naziv_zamenjuje_raniji_fajl(baza, radni_folder, tmp_path):
    obrazac = _obrazac(tmp_path, _iso())
    popuni_obrazac(baza, radni_folder, obrazac, "izlaz.csv")
    _upisi_prognozu(baza, osnova=3000.0)
    df, putanja = popuni_obrazac(baza, radni_folder, obrazac, "izlaz.csv")
    assert df.loc[0, "Load"] == _vrednost(SATI[0], 3000.0)
    assert sorted(p.name for p in folder_izvoza(radni_folder).iterdir()) == ["izlaz.csv"]
    assert _linije(putanja)[1].endswith(repr(_vrednost(SATI[0], 3000.0)))


# --- popunjavanje: greške ne prave fajl -------------------------------------------------------


def test_nedostaje_prognoza_za_jedan_sat(radni_folder, tmp_path):
    conn = otvori(radni_folder)
    try:
        _upisi_prognozu(conn, bez=["2021-09-03 17:00"])
        with pytest.raises(PrognozaOdbijena) as greska:
            popuni_obrazac(conn, radni_folder, _obrazac(tmp_path, _iso()), "izlaz.csv")
    finally:
        conn.close()
    poruka = str(greska.value)
    assert "za 1 od 168 sati" in poruka and "3. 9. 2021. 17:00" in poruka
    assert "Pokrenite prognozu za cijeli period obrasca" in poruka
    assert not folder_izvoza(radni_folder).exists()


def test_obrazac_van_perioda_prognoze(baza, radni_folder, tmp_path):
    """Oznaka kraja sata: poslednji red (7. 9. 00:00) je sat 6. 9. 23:00, za koji prognoza
    postoji; obrazac koji ide dan dalje nema prognozu za poslednji dan."""
    sati = SATI + pd.Timedelta(days=1)
    with pytest.raises(PrognozaOdbijena, match="za 24 od 168 sati"):
        popuni_obrazac(baza, radni_folder, _obrazac(tmp_path, _iso(sati)), "izlaz.csv")
    assert not folder_izvoza(radni_folder).exists()


@pytest.mark.parametrize("naziv", ["", "   ", None, "izlaz", "izlaz.txt", "izlaz.csv.bak",
                                   ".csv", "folder/izlaz.csv", "..\\izlaz.csv", "a:b.csv"])
def test_neispravan_naziv_izlaza(baza, radni_folder, tmp_path, naziv):
    with pytest.raises(NevazeciZahtev):
        popuni_obrazac(baza, radni_folder, _obrazac(tmp_path, _iso()), naziv)
    assert not folder_izvoza(radni_folder).exists()


def test_naziv_sa_velikim_slovima_csv(baza, radni_folder, tmp_path):
    _, putanja = popuni_obrazac(baza, radni_folder, _obrazac(tmp_path, _iso()), "Izlaz.CSV")
    assert putanja.name == "Izlaz.CSV"


@pytest.mark.parametrize("zaglavlje", ["DateTime,Load,Extra", "Datum,Load", "DateTime"])
def test_obrazac_sa_pogresnim_kolonama(baza, radni_folder, tmp_path, zaglavlje):
    obrazac = _obrazac(tmp_path, _iso(), zaglavlje=zaglavlje)
    with pytest.raises(NevazeciZahtev, match="DateTime,Load"):
        popuni_obrazac(baza, radni_folder, obrazac, "izlaz.csv")
    assert not folder_izvoza(radni_folder).exists()


@pytest.mark.parametrize("oznake", [
    ["nije datum"] * 3,
    ["2021-08-31 00:00:00", "2021-08-31 00:00:00"],                 # duplikat
    ["2021-08-31 00:30:00", "2021-08-31 01:30:00"],                 # nije pun sat
], ids=["tekst", "duplikat", "pola_sata"])
def test_neispravne_oznake(baza, radni_folder, tmp_path, oznake):
    with pytest.raises(NevazeciZahtev):
        popuni_obrazac(baza, radni_folder, _obrazac(tmp_path, oznake), "izlaz.csv")
    assert not folder_izvoza(radni_folder).exists()


def test_bez_obrasca_i_prazan_obrazac(baza, radni_folder, tmp_path):
    with pytest.raises(NevazeciZahtev, match="Izaberite obrazac"):
        popuni_obrazac(baza, radni_folder, None, "izlaz.csv")
    with pytest.raises(NevazeciZahtev, match="nema nijedan red"):
        popuni_obrazac(baza, radni_folder, _obrazac(tmp_path, []), "izlaz.csv")
    assert not folder_izvoza(radni_folder).exists()


# --- interfejs: odeljak „Popunjavanje obrasca“ ------------------------------------------------


def _app(radni_folder: Path) -> AppTest:
    at = AppTest.from_file(str(APP), default_timeout=120)
    at.session_state["radni_folder"] = str(radni_folder)
    return at.run()


def test_interfejs_popunjava_obrazac(baza, radni_folder, tmp_path):
    obrazac = _obrazac(tmp_path, _iso(SATI + pd.Timedelta(hours=1)))
    at = _app(radni_folder)
    assert at.text_input(key="naziv_izlaza").value == ""           # naziv unosi korisnik
    assert at.text_input(key="naziv_izlaza").placeholder == "Prezime_Ime_BrojIndeksa.csv"

    at.file_uploader(key="obrazac_odbrane").set_value(
        (obrazac.name, obrazac.read_bytes(), "text/csv"))
    at.text_input(key="naziv_izlaza").set_value("Prezime_Ime_123.csv")
    at.button(key="dugme_obrazac").click().run()

    assert not at.exception, [e.value for e in at.exception]
    assert not at.error, [e.value for e in at.error]
    izlaz = folder_izvoza(radni_folder) / "Prezime_Ime_123.csv"
    assert izlaz.exists()
    assert any("Obrazac je popunjen: 168 redova" in s.value and str(izlaz) in s.value
               for s in at.success)
    assert any("krajem" in i.value for i in at.info)
    tabela = at.dataframe[-1].value
    assert list(tabela.columns) == list(KOLONE_OBRASCA) and len(tabela) == 168
    assert tabela.iloc[0, 1] == "1000,1"                           # decimalni zarez u prikazu
    assert "Preuzmi popunjeni obrazac" in [b.label for b in at.download_button]


def test_interfejs_greske_obrasca(baza, radni_folder, tmp_path):
    at = _app(radni_folder)
    at.button(key="dugme_obrazac").click().run()                    # bez obrasca i naziva
    assert not at.exception
    assert len(at.error) == 1

    obrazac = _obrazac(tmp_path, _iso(SATI + pd.Timedelta(days=1)))
    at.file_uploader(key="obrazac_odbrane").set_value(
        (obrazac.name, obrazac.read_bytes(), "text/csv"))
    at.text_input(key="naziv_izlaza").set_value("izlaz.csv")
    at.button(key="dugme_obrazac").click().run()
    assert not at.exception
    assert [e.value for e in at.error][0].startswith("Obrazac nije popunjen")
    assert not folder_izvoza(radni_folder).exists()


# --- priprema simulacije (alati/pripremi_simulaciju.py) ---------------------------------------


@pytest.fixture
def ulaz_simulacije(generator_csv):
    """Mali „Training“: potrošnja i meteo 1. 7 – 30. 8. 2021, meteo sa `1:59` oznakama."""
    generator_csv.potrosnja_period("2021-07-01", "2021-08-30")
    meteo = generator_csv.meteo("2021-07-01", "2021-08-30", ime="weather_2021.csv",
                                izmene={("2021-08-26 05:00", "temp"): -99.9})
    generator_csv.meteo("2020-12-01", "2020-12-31", ime="weather_2020.csv")
    return generator_csv, meteo


def test_priprema_simulacije(ulaz_simulacije, tmp_path):
    gen, meteo = ulaz_simulacije
    cilj = tmp_path / "simulacija"
    (cilj / "models" / "model_v1").mkdir(parents=True)
    (cilj / "models" / "model_v1" / "info.json").write_text("{}", encoding="utf-8")
    (cilj / "exports").mkdir()
    (cilj / "exports" / "stari.csv").write_text("x", encoding="utf-8")

    r = _alat().pripremi(gen.folder_potrosnje, gen.folder_meteo, cilj)

    # models/ ostaje, exports/ iz prethodne simulacije je obrisan (odluka 18)
    assert (cilj / "models" / "model_v1" / "info.json").exists()
    assert not (cilj / "exports").exists()

    # baza: potrošnja i meteo do 23. 8. 23:00; podrazumevani početak 24. 8.
    assert str(r.pregled["potrosnja_do"]) == "2021-08-23 23:00:00"
    assert str(r.pregled["meteo_do"]) == "2021-08-23 23:00:00"
    assert str(r.pregled["meteo_od"]) == "2020-12-01 00:00:00"
    assert r.podrazumevani_pocetak == date(2021, 8, 24)
    assert len(r.izvestaji_potrosnje) == 54                         # 1. 7 – 23. 8.
    assert [i.fajl for i in r.izvestaji_meteo] == ["weather_2020.csv",
                                                   "weather_2021_do_2021-08-23.csv"]

    # weather_sim.csv: originalni redovi 24–30. 8, isto zaglavlje i BOM
    sadrzaj = r.meteo_sim.read_bytes()
    original = meteo.read_bytes()
    assert sadrzaj.startswith(b"\xef\xbb\xbf")
    linije, linije_originala = sadrzaj[3:].splitlines(), original[3:].splitlines()
    assert linije[0] == linije_originala[0]
    prvi = next(i for i, l in enumerate(linije_originala) if l.startswith(b"08-24-21,"))
    assert linije[1:] == linije_originala[prvi:prvi + 168]
    assert linije[-1] == linije_originala[-1]
    assert b"-99.9" in sadrzaj                                     # neočišćeno
    assert r.sati_meteo_sim == 168

    # obrazac: 168 redova, prazna Load
    obrazac = r.obrazac.read_text(encoding="utf-8").splitlines()
    assert obrazac[0] == "DateTime,Load" and len(obrazac) == 169
    assert obrazac[1] == "2021-08-24 00:00:00," and obrazac[-1] == "2021-08-30 23:00:00,"


def test_priprema_simulacije_red_sa_59_ide_u_sat_posle_zaokruzivanja(ulaz_simulacije, tmp_path):
    """`8/23/21 23:59` zaokruživanjem postaje 24. 8. 00:00, pa ide u weather_sim.csv."""
    gen, _ = ulaz_simulacije
    meteo = gen.meteo("2021-07-01", "2021-08-30", ime="weather_2021.csv", sati_sa_59=(0, 2))
    tekst = meteo.read_bytes().decode("utf-8-sig")
    assert "8/23/21 23:59" in tekst
    r = _alat().pripremi(gen.folder_potrosnje, gen.folder_meteo, tmp_path / "sim")
    sim = r.meteo_sim.read_bytes().decode("utf-8-sig").splitlines()
    assert sim[1].startswith("8/23/21 23:59,")
    assert str(r.pregled["meteo_do"]) == "2021-08-23 23:00:00"
    assert r.sati_meteo_sim == 168


def test_priprema_simulacije_ponovo_cuva_modele(ulaz_simulacije, tmp_path):
    gen, _ = ulaz_simulacije
    cilj = tmp_path / "simulacija"
    alat = _alat()
    alat.pripremi(gen.folder_potrosnje, gen.folder_meteo, cilj)
    (cilj / "models" / "model_v1").mkdir(parents=True)
    conn = otvori(cilj)
    _upisi_prognozu(conn)
    conn.close()

    r = alat.pripremi(gen.folder_potrosnje, gen.folder_meteo, cilj)
    assert (cilj / "models" / "model_v1").is_dir()
    conn = otvori(cilj)
    try:
        assert repozitorijum.citaj_najnovije_prognoze(conn, None, None).empty  # nova baza
        assert len(uvoz.dnevnik_uvoza(conn)) == len(r.izvestaji_potrosnje) + 2
    finally:
        conn.close()


def test_priprema_ne_dozvoljava_glavni_radni_folder(ulaz_simulacije):
    gen, _ = ulaz_simulacije
    with pytest.raises(ValueError, match="glavni radni folder"):
        _alat().pripremi(gen.folder_potrosnje, gen.folder_meteo, KOREN)


# --- spori testovi: stvarni podaci ------------------------------------------------------------


@pytest.mark.spori
def test_priprema_simulacije_na_stvarnim_podacima(folder_training, tmp_path):
    r = _alat().pripremi(folder_training / "Load Data", folder_training / "Weather Data",
                         tmp_path / "simulacija")
    assert str(r.pregled["potrosnja_do"]) == "2021-08-23 23:00:00"
    assert str(r.pregled["meteo_do"]) == "2021-08-23 23:00:00"
    assert str(r.pregled["potrosnja_od"]) == "2018-01-01 00:00:00"
    assert r.podrazumevani_pocetak == date(2021, 8, 24)
    # 168 redova, ali neočišćenih: jedan sat je dupliran, a jedan nedostaje
    assert r.sati_meteo_sim == 167

    original = (folder_training / "Weather Data" / "weather_2021.csv").read_bytes()
    sim = r.meteo_sim.read_bytes()
    assert sim.startswith(b"\xef\xbb\xbf")
    linije = sim.splitlines(keepends=True)
    assert len(linije) == 169
    assert linije[0] == original.splitlines(keepends=True)[0]
    telo = b"".join(linije[1:])
    assert telo in original                                         # uzastopni originalni redovi
    assert linije[1].startswith(b"08-24-21,")
    assert original.endswith(linije[-1])                            # do kraja fajla (30. 8.)


@pytest.mark.spori
def test_simulacija_odbrane_od_pocetka_do_kraja(folder_training, tmp_path):
    """Ceo tok odbrane u privremenom folderu: priprema, trening do 23. 8. sa podrazumevanim
    hiperparametrima, uvoz weather_sim.csv, prognoza od podrazumevanog početka, obrazac,
    uvoz stvarne potrošnje i MAPE."""
    cilj = tmp_path / "simulacija"
    r = _alat().pripremi(folder_training / "Load Data", folder_training / "Weather Data", cilj)

    conn = otvori(cilj)
    try:
        rez = trening.treniraj(conn, cilj, date(2018, 1, 1), date(2021, 8, 23),
                               PODRAZUMEVANI_HIPERPARAMETRI)
        uvoz.uvezi_meteo(conn, [r.meteo_sim])
        pocetak = prognoza.podrazumevani_pocetak(conn)
        assert pocetak == date(2021, 8, 24)
        p = prognoza.pokreni_prognozu(conn, cilj, pocetak, 7, rez.verzija)
        df, putanja = popuni_obrazac(conn, cilj, r.obrazac, "Prezime_Ime_BrojIndeksa.csv")
        assert len(df) == 168 and df["Load"].notna().all()
        assert np.allclose(df["Load"].to_numpy(), p.prognoza["opterecenje"].to_numpy())

        dani = [folder_training / "Load Data" / "202108" / f"202108{d}_load.csv"
                for d in range(24, 31)]
        uvoz.uvezi_potrosnju(conn, dani)
        prikaz, n, ukupno = prognoza.prognoze_za_prikaz(conn, date(2021, 8, 24),
                                                         date(2021, 8, 30))
        m = metrike.izracunaj_metrike(prikaz.set_index("vreme")["ostvareno"],
                                      prikaz.set_index("vreme")["opterecenje"])
    finally:
        conn.close()
    assert n == ukupno == 168 and m.n == 168
    assert m.mape < 10                                              # okvirni cilj 3–6 %
