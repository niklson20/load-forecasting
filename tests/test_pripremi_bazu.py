"""Testovi skripta `alati/pripremi_bazu.py` (faza 12; odluke 24, 56 i 60).

Brzi testovi rade na malom veštačkom folderu `Training/` (fixture `generator_csv`), a spori na
pravom `Training/` i proveravaju brojeve iz dnevnika korenske baze (faza 9).
"""

import hashlib
import importlib
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from services import uvoz
from services.putanje import folder_izvoza, folder_modela, otvori, putanja_baze

OD, DO = "2021-01-04", "2021-01-10"            # 7 dnevnih fajlova i jedan meteo fajl


def _oznake(sati) -> list[str]:
    """Sve 5-minutne oznake zadatih sati."""
    return [f"{s:02d}:{m:02d}" for s in sati for m in range(0, 60, 5)]


def _alat():
    """Modul `alati/pripremi_bazu.py` (`alati/` nema `__init__.py`, uvozi se kao paket)."""
    return importlib.import_module("alati.pripremi_bazu")


@pytest.fixture
def training(generator_csv, tmp_path) -> Path:
    """Mali `Training/` u originalnom formatu: 7 dana potrošnje (nevažeća tačka, rupa od 8 h,
    koja ostaje prazna, i rupa od 2 h, koja se popunjava) i meteo za istih 7 dana (jedna
    nevažeća ćelija)."""
    folder = tmp_path / "Training"
    generator_csv.folder_meteo = folder / "Weather Data"
    potrosnja = folder / "Load Data"
    generator_csv.potrosnja_period(OD, "2021-01-06", folder=potrosnja)
    generator_csv.potrosnja("2021-01-07", izmene={"10:05": -150}, folder=potrosnja)
    generator_csv.potrosnja("2021-01-08", folder=potrosnja, izostavi=_oznake(range(5, 13)))
    generator_csv.potrosnja("2021-01-09", folder=potrosnja, izostavi=_oznake((5, 6)))
    generator_csv.potrosnja(DO, folder=potrosnja)
    generator_csv.meteo(OD, DO, ime="weather_2021.csv",
                        izmene={("2021-01-05 07:00", "humidity"): 0})
    return folder


def _tabela(baza: Path, tabela: str) -> list:
    with closing(sqlite3.connect(f"file:{baza}?mode=ro", uri=True)) as conn:
        return conn.execute(f"SELECT * FROM {tabela} ORDER BY vreme").fetchall()


def _sha(putanja: Path) -> str:
    return hashlib.sha256(putanja.read_bytes()).hexdigest()


def _fajlovi(folder: Path) -> dict:
    return {str(p.relative_to(folder)): p.read_bytes() for p in folder.rglob("*") if p.is_file()}


def test_uvoz_kao_servis_za_uvoz(training, radni_folder, tmp_path, capsys):
    assert _alat().main(["--training", str(training), "--cilj", str(radni_folder)]) == 0
    baza = putanja_baze(radni_folder)

    # ista baza kao uvoz istih fajlova kroz servis (kartica „Uvoz“)
    rucno = tmp_path / "rucno"
    with closing(otvori(rucno)) as conn:
        potrosnja = uvoz.uvezi_potrosnju(
            conn, uvoz.fajlovi_potrosnje_iz_foldera(training / "Load Data"))
        meteo = uvoz.uvezi_meteo(conn, sorted((training / "Weather Data").glob("*.csv")))
    for tabela in ("potrosnja", "meteo"):
        assert _tabela(baza, tabela) == _tabela(putanja_baze(rucno), tabela)
    assert len(_tabela(baza, "potrosnja")) == 7 * 24

    with closing(otvori(radni_folder)) as conn:
        dnevnik = uvoz.dnevnik_uvoza(conn)
    assert sorted(dnevnik["vrsta"]) == ["meteo"] + ["potrosnja"] * 7
    # zbirovi iz ispisa su zbirovi dnevnika
    izlaz = capsys.readouterr().out
    assert sum(i.broj_odbacenih for i in potrosnja) >= 1
    assert sum(i.broj_praznih for i in potrosnja) == 8
    assert sum(i.broj_popunjenih for i in potrosnja) == 2
    assert (f"broj fajlova: 7; upisano sati: 168, odbačenih tačaka: "
            f"{sum(i.broj_odbacenih for i in potrosnja)}, popunjenih sati: "
            f"2, praznih sati: 8") in izlaz
    assert (f"broj fajlova: 1; upisano sati: 168, odbačenih ćelija: "
            f"{meteo[0].broj_odbacenih}, popunjenih ćelija: {meteo[0].broj_popunjenih}, "
            f"praznih ćelija: {meteo[0].broj_praznih}") in izlaz
    assert "od 2021-01-04 00:00:00 do 2021-01-10 23:00:00" in izlaz
    # u data/ ostaje samo baza (privremeni folder je obrisan)
    assert [p.name for p in baza.parent.iterdir()] == ["potrosnja.db"]


def test_postojeca_baza_se_bez_zameni_ne_menja(training, radni_folder, capsys):
    alat = _alat()
    assert alat.main(["--training", str(training), "--cilj", str(radni_folder)]) == 0
    baza = putanja_baze(radni_folder)
    pre = _sha(baza)
    capsys.readouterr()

    kod = alat.main(["--training", str(training), "--cilj", str(radni_folder)])
    assert kod != 0
    greska = capsys.readouterr().err
    assert "Baza već postoji" in greska and "--zameni" in greska
    assert _sha(baza) == pre
    assert [p.name for p in baza.parent.iterdir()] == ["potrosnja.db"]


def test_zameni_pravi_novu_bazu_i_ne_dira_models_i_exports(training, radni_folder):
    alat = _alat()
    assert alat.main(["--training", str(training), "--cilj", str(radni_folder)]) == 0
    # trag stare baze: prognoza i izmenjena potrošnja
    with closing(otvori(radni_folder)) as conn:
        conn.execute("UPDATE potrosnja SET opterecenje = 1 WHERE vreme = '2021-01-04 00:00:00'")
        conn.execute("INSERT INTO pokretanje_prognoze (vreme_izvrsavanja, pocetak, broj_dana, "
                     "verzija_modela) VALUES ('2026-12-12 10:00:00', '2021-01-11', 1, 'model_v1')")
        conn.commit()
    model = folder_modela(radni_folder) / "model_v1"
    model.mkdir(parents=True)
    (model / "info.json").write_text('{"verzija": "model_v1"}', encoding="utf-8")
    (model / "model.keras").write_bytes(b"\x00\x01model")
    folder_izvoza(radni_folder).mkdir()
    (folder_izvoza(radni_folder) / "prognoza.csv").write_text("DateTime,Load\n", encoding="utf-8")
    modeli, izvozi = _fajlovi(folder_modela(radni_folder)), _fajlovi(folder_izvoza(radni_folder))

    r = alat.pripremi(training, radni_folder, zameni=True)
    assert r.zamenjena
    with closing(otvori(radni_folder)) as conn:
        assert conn.execute("SELECT COUNT(*) FROM pokretanje_prognoze").fetchone()[0] == 0
        assert conn.execute("SELECT opterecenje FROM potrosnja "
                            "WHERE vreme = '2021-01-04 00:00:00'").fetchone()[0] != 1
        assert len(uvoz.dnevnik_uvoza(conn)) == 8        # samo nov uvoz, bez duplih redova
    assert _fajlovi(folder_modela(radni_folder)) == modeli
    assert _fajlovi(folder_izvoza(radni_folder)) == izvozi


def test_neuspeo_uvoz_sa_zameni_ostavlja_staru_bazu(training, radni_folder, capsys):
    alat = _alat()
    assert alat.main(["--training", str(training), "--cilj", str(radni_folder)]) == 0
    baza = putanja_baze(radni_folder)
    pre = _sha(baza)
    los = training / "Load Data" / "202101" / "20210111_load.csv"
    los.write_text("Time Stamp,Load\n2021-01-11 00:00,1700.5\n", encoding="utf-8")
    capsys.readouterr()

    assert alat.main(["--training", str(training), "--cilj", str(radni_folder), "--zameni"]) != 0
    greska = capsys.readouterr().err
    assert "Uvoz nije uspeo" in greska and "20210111_load.csv" in greska
    assert _sha(baza) == pre
    assert [p.name for p in baza.parent.iterdir()] == ["potrosnja.db"]


def test_training_ne_postoji(tmp_path, radni_folder, capsys):
    nema = tmp_path / "nema_Training"
    assert _alat().main(["--training", str(nema), "--cilj", str(radni_folder)]) != 0
    greska = capsys.readouterr().err
    assert "ne postoji" in greska and str(nema) in greska
    assert not (radni_folder / "data").exists()


def test_training_bez_ocekivanih_foldera(training, radni_folder, tmp_path, capsys):
    bez_meteo = tmp_path / "bez_meteo"
    (bez_meteo / "Load Data").mkdir(parents=True)
    assert _alat().main(["--training", str(bez_meteo), "--cilj", str(radni_folder)]) != 0
    assert "Weather Data" in capsys.readouterr().err
    assert not (radni_folder / "data").exists()

    with pytest.raises(_alat().PripremaOdbijena, match="nema fajlova potrošnje"):
        prazan = tmp_path / "prazan"
        (prazan / "Load Data").mkdir(parents=True)
        (prazan / "Weather Data").mkdir()
        _alat().pripremi(prazan, radni_folder)
    assert not (radni_folder / "data").exists()


@pytest.mark.spori
def test_spori_ceo_training(folder_training, tmp_path, capsys):
    """Brojevi iz dnevnika korenske baze (faza 9)."""
    r = _alat().pripremi(folder_training, tmp_path / "radni")
    p, m = r.izvestaji_potrosnje, r.izvestaji_meteo
    assert len(p) == 1329 and len(m) == 4
    assert (sum(i.broj_uvezenih for i in p), sum(i.broj_odbacenih for i in p),
            sum(i.broj_popunjenih for i in p), sum(i.broj_praznih for i in p)) == (32112, 737, 24, 284)
    assert (sum(i.broj_uvezenih for i in m), sum(i.broj_odbacenih for i in m),
            sum(i.broj_popunjenih for i in m), sum(i.broj_praznih for i in m)) == (32112, 77, 1482, 62247)
    assert {k: str(v) for k, v in r.pregled.items()} == {
        "potrosnja_od": "2018-01-01 00:00:00", "potrosnja_do": "2021-08-30 23:00:00",
        "meteo_od": "2018-01-01 00:00:00", "meteo_do": "2021-08-30 23:00:00"}
    assert not r.zamenjena
