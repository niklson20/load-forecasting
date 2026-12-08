"""Testovi sloja za pristup bazi (faza 0; ugovor, odeljci 3–5; odluke 5, 21, 25, 33 i 34)."""

import math
import sqlite3

import numpy as np
import pandas as pd
import pytest

from data_access import repozitorijum as repo
from data_access.baza import otvori_bazu
from services.putanje import putanja_baze

TABELE = {"potrosnja", "meteo", "pokretanje_prognoze", "prognoza", "dnevnik_uvoza"}


def _sati(pocetak: str, broj: int) -> pd.DatetimeIndex:
    return pd.date_range(pocetak, periods=broj, freq="h")


def _potrosnju(vremena, vrednosti) -> pd.DataFrame:
    return pd.DataFrame({"vreme": pd.to_datetime(list(vremena)), "opterecenje": vrednosti})


def _prognoza(pocetak: str, vrednosti) -> pd.DataFrame:
    return pd.DataFrame({"vreme": _sati(pocetak, len(vrednosti)), "opterecenje": vrednosti})


def _zapis_dnevnika(**izmene) -> dict:
    zapis = {
        "fajl": "20210101_load.csv",
        "vrsta": "potrosnja",
        "vreme_uvoza": pd.Timestamp("2026-12-08 10:15:00"),
        "od": pd.Timestamp("2021-01-01 00:00:00"),
        "do": pd.Timestamp("2021-01-01 23:00:00"),
        "broj_uvezenih": 24,
        "broj_odbacenih": 3,
        "broj_popunjenih": 1,
        "broj_praznih": 0,
        "napomena": "",
    }
    zapis.update(izmene)
    return zapis


def _broj_redova(conn, tabela: str) -> int:
    return conn.execute(f"SELECT COUNT(*) FROM {tabela}").fetchone()[0]


# --- šema ---------------------------------------------------------------------


def test_sema_se_pravi_i_ponovno_otvaranje_je_ne_menja(radni_folder):
    putanja = putanja_baze(radni_folder)
    assert not putanja.parent.exists()

    conn = otvori_bazu(putanja)
    sema = conn.execute("SELECT name, sql FROM sqlite_master ORDER BY name").fetchall()
    assert TABELE <= {ime for ime, _ in sema}
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    repo.upisi_potrosnju(conn, _potrosnju(["2021-01-01 00:00"], [2000.0]))
    conn.close()

    conn = otvori_bazu(putanja)
    try:
        assert conn.execute("SELECT name, sql FROM sqlite_master ORDER BY name").fetchall() == sema
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert _broj_redova(conn, "potrosnja") == 1
    finally:
        conn.close()


def test_kolone_tabela_odgovaraju_ugovoru(prazna_baza):
    def kolone(tabela):
        return [red[1] for red in prazna_baza.execute(f"PRAGMA table_info({tabela})")]

    assert kolone("potrosnja") == ["vreme", "opterecenje"]
    assert kolone("meteo") == [
        "vreme", "temp", "feelslike", "dew", "humidity", "precip", "snow", "snowdepth",
        "windgust", "windspeed", "winddir", "sealevelpressure", "cloudcover", "visibility",
        "solarradiation", "solarenergy", "uvindex", "conditions",
    ]
    assert kolone("pokretanje_prognoze") == [
        "id", "vreme_izvrsavanja", "pocetak", "broj_dana", "verzija_modela", "csv_fajl",
    ]
    assert kolone("prognoza") == ["pokretanje_id", "vreme", "opterecenje"]
    assert kolone("dnevnik_uvoza") == [
        "id", "fajl", "vrsta", "vreme_uvoza", "od", "do", "broj_uvezenih", "broj_odbacenih",
        "broj_popunjenih", "broj_praznih", "napomena",
    ]


def test_strani_kljuc_prognoze_je_ukljucen(prazna_baza):
    with pytest.raises(sqlite3.IntegrityError):
        prazna_baza.execute(
            "INSERT INTO prognoza (pokretanje_id, vreme, opterecenje) "
            "VALUES (99, '2021-01-01 00:00:00', 1.0)"
        )
    prazna_baza.rollback()


def test_vreme_se_cuva_kao_tekst_i_cita_kao_timestamp(prazna_baza):
    repo.upisi_potrosnju(prazna_baza, _potrosnju(["2021-08-31 00:00", "2021-08-31 13:00"], [1.0, 2.0]))
    tekst = [r[0] for r in prazna_baza.execute("SELECT vreme FROM potrosnja ORDER BY vreme")]
    assert tekst == ["2021-08-31 00:00:00", "2021-08-31 13:00:00"]

    df = repo.citaj_potrosnju(prazna_baza)
    assert list(df.columns) == ["vreme", "opterecenje"]
    assert pd.api.types.is_datetime64_any_dtype(df["vreme"])
    assert df["vreme"].dt.tz is None
    assert df["vreme"].tolist() == [pd.Timestamp("2021-08-31 00:00"), pd.Timestamp("2021-08-31 13:00")]


# --- upis zamenom i NULL (odluke 5 i 33) ---------------------------------------


def test_dvostruki_upis_potrosnje_zamenjuje_vrednosti(prazna_baza):
    vremena = _sati("2021-01-01", 24)
    assert repo.upisi_potrosnju(prazna_baza, _potrosnju(vremena, np.full(24, 1000.0))) == 24
    assert repo.upisi_potrosnju(prazna_baza, _potrosnju(vremena, np.arange(24) + 2000.0)) == 24

    assert _broj_redova(prazna_baza, "potrosnja") == 24
    df = repo.citaj_potrosnju(prazna_baza)
    assert df["opterecenje"].tolist() == (np.arange(24) + 2000.0).tolist()


def test_dvostruki_upis_meteo_zamenjuje_vrednosti(prazna_baza):
    vremena = _sati("2021-01-01", 5)
    prvi = pd.DataFrame({"vreme": vremena, "temp": [1.0] * 5, "conditions": ["Clear"] * 5})
    drugi = pd.DataFrame({"vreme": vremena, "temp": [2.0] * 5, "conditions": ["Rain"] * 5})
    repo.upisi_meteo(prazna_baza, prvi)
    assert repo.upisi_meteo(prazna_baza, drugi) == 5

    assert _broj_redova(prazna_baza, "meteo") == 5
    df = repo.citaj_meteo(prazna_baza, kolone=["temp", "conditions"])
    assert df["temp"].tolist() == [2.0] * 5
    assert df["conditions"].tolist() == ["Rain"] * 5


def test_null_ne_brise_postojecu_potrosnju_a_za_novi_sat_pravi_red(prazna_baza):
    repo.upisi_potrosnju(prazna_baza, _potrosnju(["2021-01-01 00:00", "2021-01-01 01:00"], [1500.0, 1600.0]))
    repo.upisi_potrosnju(
        prazna_baza,
        _potrosnju(["2021-01-01 00:00", "2021-01-01 01:00", "2021-01-01 02:00"], [None, 1700.0, None]),
    )

    df = repo.citaj_potrosnju(prazna_baza)
    assert len(df) == 3
    assert df["opterecenje"].iloc[0] == 1500.0     # NULL nije obrisao postojeću vrednost
    assert df["opterecenje"].iloc[1] == 1700.0     # vrednost je i dalje zamenjena
    assert math.isnan(df["opterecenje"].iloc[2])   # novi sat sa NULL postoji kao red


def test_null_ne_brise_postojecu_meteo_vrednost_a_za_novi_sat_pravi_red(prazna_baza):
    repo.upisi_meteo(
        prazna_baza,
        pd.DataFrame({"vreme": _sati("2021-01-01", 2), "temp": [5.0, 6.0], "conditions": ["Clear", "Clear"]}),
    )
    repo.upisi_meteo(
        prazna_baza,
        pd.DataFrame(
            {"vreme": _sati("2021-01-01", 3), "temp": [np.nan, 7.0, np.nan], "conditions": [None, "Rain", None]}
        ),
    )

    df = repo.citaj_meteo(prazna_baza, kolone=["temp", "conditions"])
    assert len(df) == 3
    assert df["temp"].iloc[0] == 5.0
    assert df["conditions"].iloc[0] == "Clear"
    assert df["temp"].iloc[1] == 7.0
    assert df["conditions"].iloc[1] == "Rain"
    assert math.isnan(df["temp"].iloc[2])
    assert pd.isna(df["conditions"].iloc[2])


def test_upis_meteo_menja_samo_kolone_koje_ima(prazna_baza):
    vremena = _sati("2021-01-01", 3)
    repo.upisi_meteo(prazna_baza, pd.DataFrame({"vreme": vremena, "temp": [1.0, 2.0, 3.0], "dew": [-1.0, -2.0, -3.0]}))
    repo.upisi_meteo(prazna_baza, pd.DataFrame({"vreme": vremena, "dew": [-5.0, -6.0, -7.0]}))
    repo.upisi_meteo(prazna_baza, pd.DataFrame({"vreme": _sati("2021-01-01 03:00", 1)}))

    df = repo.citaj_meteo(prazna_baza, kolone=["temp", "dew", "humidity"])
    assert len(df) == 4
    assert df["temp"].tolist()[:3] == [1.0, 2.0, 3.0]
    assert df["dew"].tolist()[:3] == [-5.0, -6.0, -7.0]
    assert df["humidity"].isna().all()
    assert df.iloc[3, 1:].isna().all()


def test_upis_meteo_odbija_nepoznatu_kolonu(prazna_baza):
    df = pd.DataFrame({"vreme": _sati("2021-01-01", 1), "temp": [1.0], "precipprob": [0.0]})
    with pytest.raises(ValueError):
        repo.upisi_meteo(prazna_baza, df)
    assert _broj_redova(prazna_baza, "meteo") == 0


def test_nan_se_upisuje_kao_null_i_cita_kao_nan(prazna_baza):
    repo.upisi_potrosnju(prazna_baza, _potrosnju(["2021-01-01 00:00", "2021-01-01 01:00"], [np.nan, 1.0]))
    repo.upisi_meteo(prazna_baza, pd.DataFrame({"vreme": _sati("2021-01-01", 1), "temp": [np.nan], "humidity": [50]}))

    assert prazna_baza.execute(
        "SELECT COUNT(*) FROM potrosnja WHERE opterecenje IS NULL"
    ).fetchone()[0] == 1
    assert prazna_baza.execute("SELECT temp IS NULL, humidity FROM meteo").fetchone() == (1, 50.0)

    potrosnja = repo.citaj_potrosnju(prazna_baza)
    assert potrosnja["opterecenje"].dtype == np.float64
    assert math.isnan(potrosnja["opterecenje"].iloc[0])
    meteo = repo.citaj_meteo(prazna_baza)
    assert meteo["temp"].dtype == np.float64
    assert math.isnan(meteo["temp"].iloc[0])
    assert meteo["humidity"].iloc[0] == 50.0


# --- čitanje: granice i redosled -------------------------------------------------


def test_citaj_potrosnju_ukljucive_granice_i_redosled(prazna_baza):
    vremena = _sati("2021-01-01", 10)
    obrnuto = list(reversed(vremena))
    repo.upisi_potrosnju(prazna_baza, _potrosnju(obrnuto, [float(i) for i in range(10)]))

    sve = repo.citaj_potrosnju(prazna_baza)
    assert sve["vreme"].tolist() == list(vremena)

    deo = repo.citaj_potrosnju(prazna_baza, od=vremena[2], do=vremena[5])
    assert deo["vreme"].tolist() == list(vremena[2:6])
    assert len(repo.citaj_potrosnju(prazna_baza, od=vremena[7])) == 3
    assert len(repo.citaj_potrosnju(prazna_baza, do=vremena[0])) == 1
    prazno = repo.citaj_potrosnju(prazna_baza, od=pd.Timestamp("2030-01-01"))
    assert prazno.empty
    assert list(prazno.columns) == ["vreme", "opterecenje"]


def test_citaj_meteo_ukljucive_granice_redosled_i_kolone(prazna_baza):
    vremena = _sati("2021-01-01", 10)
    df = pd.DataFrame({"vreme": list(reversed(vremena)), "temp": np.arange(10.0), "dew": np.arange(10.0)})
    repo.upisi_meteo(prazna_baza, df)

    deo = repo.citaj_meteo(prazna_baza, od=vremena[3], do=vremena[4], kolone=["dew"])
    assert list(deo.columns) == ["vreme", "dew"]
    assert deo["vreme"].tolist() == list(vremena[3:5])

    sve = repo.citaj_meteo(prazna_baza)
    assert list(sve.columns) == [
        "vreme", "temp", "feelslike", "dew", "humidity", "precip", "snow", "snowdepth",
        "windgust", "windspeed", "winddir", "sealevelpressure", "cloudcover", "visibility",
        "solarradiation", "solarenergy", "uvindex", "conditions",
    ]
    assert sve["vreme"].is_monotonic_increasing
    with pytest.raises(ValueError):
        repo.citaj_meteo(prazna_baza, kolone=["nepostojeca"])


# --- opsezi -------------------------------------------------------------------------


def test_opseg_prazne_baze(prazna_baza):
    assert repo.opseg_potrosnje(prazna_baza) == (None, None)
    assert repo.opseg_meteo(prazna_baza) == (None, None)


def test_opseg_potrosnje_preskace_null_a_opseg_meteo_ne(prazna_baza):
    vremena = _sati("2021-01-01", 5)
    repo.upisi_potrosnju(prazna_baza, _potrosnju(vremena, [None, 1.0, 2.0, 3.0, None]))
    repo.upisi_meteo(prazna_baza, pd.DataFrame({"vreme": vremena, "temp": [None, 1.0, 2.0, 3.0, None]}))

    assert repo.opseg_potrosnje(prazna_baza) == (vremena[1], vremena[3])
    assert repo.opseg_meteo(prazna_baza) == (vremena[0], vremena[4])


# --- prognoze (odluke 5, 9 i 21) ---------------------------------------------------


def test_dva_pokretanja_za_iste_sate_vraca_drugo(prazna_baza):
    prvi = repo.upisi_pokretanje_prognoze(
        prazna_baza, pd.Timestamp("2026-12-08 10:00:00"), pd.Timestamp("2021-08-31"), 1,
        "model_v1", "exports/a.csv", _prognoza("2021-08-31", [100.0] * 24),
    )
    drugi = repo.upisi_pokretanje_prognoze(
        prazna_baza, pd.Timestamp("2026-12-08 10:00:00"), pd.Timestamp("2021-08-31"), 1,
        "model_v2", None, _prognoza("2021-08-31", [200.0] * 24),
    )
    assert drugi > prvi

    df = repo.citaj_najnovije_prognoze(prazna_baza, pd.Timestamp("2021-08-31 00:00"), pd.Timestamp("2021-08-31 23:00"))
    assert list(df.columns) == ["vreme", "opterecenje", "pokretanje_id", "vreme_izvrsavanja", "verzija_modela"]
    assert len(df) == 24
    assert df["vreme"].tolist() == list(_sati("2021-08-31", 24))
    assert (df["opterecenje"] == 200.0).all()
    assert (df["pokretanje_id"] == drugi).all()
    assert (df["verzija_modela"] == "model_v2").all()
    assert (df["vreme_izvrsavanja"] == pd.Timestamp("2026-12-08 10:00:00")).all()


def test_delimicno_preklapanje_vraca_mesavinu(prazna_baza):
    # prvo pokretanje: 31. 8. i 1. 9; drugo: 1. 9. i 2. 9.
    prvi = repo.upisi_pokretanje_prognoze(
        prazna_baza, pd.Timestamp("2026-12-08 10:00"), pd.Timestamp("2021-08-31"), 2,
        "model_v1", None, _prognoza("2021-08-31", [1.0] * 48),
    )
    drugi = repo.upisi_pokretanje_prognoze(
        prazna_baza, pd.Timestamp("2026-12-08 11:00"), pd.Timestamp("2021-09-01"), 2,
        "model_v1", None, _prognoza("2021-09-01", [2.0] * 48),
    )

    df = repo.citaj_najnovije_prognoze(prazna_baza, pd.Timestamp("2021-08-31"), pd.Timestamp("2021-09-02 23:00"))
    assert len(df) == 72
    assert df["vreme"].is_unique
    assert (df["opterecenje"].iloc[:24] == 1.0).all()
    assert (df["pokretanje_id"].iloc[:24] == prvi).all()
    assert (df["opterecenje"].iloc[24:] == 2.0).all()
    assert (df["pokretanje_id"].iloc[24:] == drugi).all()

    # uključive granice
    deo = repo.citaj_najnovije_prognoze(prazna_baza, pd.Timestamp("2021-08-31 23:00"), pd.Timestamp("2021-09-01 00:00"))
    assert deo["opterecenje"].tolist() == [1.0, 2.0]
    assert repo.citaj_najnovije_prognoze(prazna_baza, pd.Timestamp("2030-01-01"), pd.Timestamp("2030-01-02")).empty


def test_zaglavlje_pokretanja_se_upisuje(prazna_baza, tmp_path):
    csv = tmp_path / "exports" / "prognoza.csv"
    pid = repo.upisi_pokretanje_prognoze(
        prazna_baza, pd.Timestamp("2026-12-08 10:15:30"), pd.Timestamp("2021-08-31"), 7,
        "model_v3", csv, _prognoza("2021-08-31", [1.0] * 168),
    )
    red = prazna_baza.execute(
        "SELECT vreme_izvrsavanja, pocetak, broj_dana, verzija_modela, csv_fajl "
        "FROM pokretanje_prognoze WHERE id = ?", (pid,)
    ).fetchone()
    assert red == ("2026-12-08 10:15:30", "2021-08-31 00:00:00", 7, "model_v3", str(csv))
    assert _broj_redova(prazna_baza, "prognoza") == 168


@pytest.mark.parametrize(
    "vrednosti",
    [
        [1.0, np.nan, 3.0],          # opterecenje NULL
        [1.0, 2.0, None],            # opterecenje None
    ],
)
def test_neispravno_pokretanje_ne_ostavlja_trag(prazna_baza, vrednosti):
    with pytest.raises(sqlite3.IntegrityError):
        repo.upisi_pokretanje_prognoze(
            prazna_baza, pd.Timestamp("2026-12-08 10:00"), pd.Timestamp("2021-08-31"), 1,
            "model_v1", None, _prognoza("2021-08-31", vrednosti),
        )
    assert _broj_redova(prazna_baza, "pokretanje_prognoze") == 0
    assert _broj_redova(prazna_baza, "prognoza") == 0
    assert not prazna_baza.in_transaction

    # konekcija i dalje radi
    repo.upisi_pokretanje_prognoze(
        prazna_baza, pd.Timestamp("2026-12-08 10:00"), pd.Timestamp("2021-08-31"), 1,
        "model_v1", None, _prognoza("2021-08-31", [1.0, 2.0]),
    )
    assert _broj_redova(prazna_baza, "pokretanje_prognoze") == 1


def test_pokretanje_sa_duplim_satom_ne_ostavlja_trag(prazna_baza):
    df = pd.DataFrame({"vreme": pd.to_datetime(["2021-08-31 00:00", "2021-08-31 00:00"]), "opterecenje": [1.0, 2.0]})
    with pytest.raises(sqlite3.IntegrityError):
        repo.upisi_pokretanje_prognoze(
            prazna_baza, pd.Timestamp("2026-12-08 10:00"), pd.Timestamp("2021-08-31"), 1, "model_v1", None, df
        )
    assert _broj_redova(prazna_baza, "pokretanje_prognoze") == 0
    assert _broj_redova(prazna_baza, "prognoza") == 0


# --- dnevnik uvoza (odluke 21 i 34) --------------------------------------------------


def test_dnevnik_se_upisuje_i_cita(prazna_baza):
    repo.upisi_dnevnik_uvoza(prazna_baza, _zapis_dnevnika())
    repo.upisi_dnevnik_uvoza(
        prazna_baza,
        _zapis_dnevnika(
            fajl="weather_2021.csv", vrsta="meteo", od=None, do=None,
            broj_uvezenih=np.int64(0), napomena="preskočene kolone: precipprob, preciptype, severerisk",
        ),
    )

    df = repo.citaj_dnevnik_uvoza(prazna_baza)
    assert list(df.columns) == [
        "id", "fajl", "vrsta", "vreme_uvoza", "od", "do", "broj_uvezenih", "broj_odbacenih",
        "broj_popunjenih", "broj_praznih", "napomena",
    ]
    assert len(df) == 2
    prvi, drugi = df.iloc[0], df.iloc[1]
    assert prvi["fajl"] == "20210101_load.csv"
    assert prvi["vrsta"] == "potrosnja"
    assert prvi["vreme_uvoza"] == pd.Timestamp("2026-12-08 10:15:00")
    assert prvi["od"] == pd.Timestamp("2021-01-01 00:00:00")
    assert prvi["do"] == pd.Timestamp("2021-01-01 23:00:00")
    assert (prvi["broj_uvezenih"], prvi["broj_odbacenih"], prvi["broj_popunjenih"], prvi["broj_praznih"]) == (24, 3, 1, 0)
    assert drugi["vrsta"] == "meteo"
    assert pd.isna(drugi["od"]) and pd.isna(drugi["do"])
    assert drugi["broj_uvezenih"] == 0
    assert drugi["napomena"] == "preskočene kolone: precipprob, preciptype, severerisk"

    tekst = prazna_baza.execute("SELECT vreme_uvoza, od, do FROM dnevnik_uvoza WHERE id = 1").fetchone()
    assert tekst == ("2026-12-08 10:15:00", "2021-01-01 00:00:00", "2021-01-01 23:00:00")


@pytest.mark.parametrize(
    "zapis",
    [
        {k: v for k, v in _zapis_dnevnika().items() if k != "napomena"},   # nedostaje ključ
        _zapis_dnevnika(id=5),                                              # višak ključ
    ],
)
def test_dnevnik_odbija_pogresne_kljuceve(prazna_baza, zapis):
    with pytest.raises(ValueError):
        repo.upisi_dnevnik_uvoza(prazna_baza, zapis)
    assert _broj_redova(prazna_baza, "dnevnik_uvoza") == 0


def test_dnevnik_bez_vremena_uvoza_se_ne_upisuje(prazna_baza):
    with pytest.raises(sqlite3.IntegrityError):
        repo.upisi_dnevnik_uvoza(prazna_baza, _zapis_dnevnika(vreme_uvoza=None))
    assert _broj_redova(prazna_baza, "dnevnik_uvoza") == 0
    assert not prazna_baza.in_transaction


# --- transakcije i konekcija (odluka 25) -----------------------------------------------


def test_upis_je_vidljiv_drugoj_konekciji_i_konekcija_ostaje_otvorena(radni_folder, prazna_baza):
    repo.upisi_potrosnju(prazna_baza, _potrosnju(["2021-01-01 00:00"], [1.0]))
    repo.upisi_meteo(prazna_baza, pd.DataFrame({"vreme": _sati("2021-01-01", 1), "temp": [1.0]}))
    repo.upisi_dnevnik_uvoza(prazna_baza, _zapis_dnevnika())
    repo.upisi_pokretanje_prognoze(
        prazna_baza, pd.Timestamp("2026-12-08 10:00"), pd.Timestamp("2021-08-31"), 1,
        "model_v1", None, _prognoza("2021-08-31", [1.0]),
    )
    assert not prazna_baza.in_transaction

    druga = otvori_bazu(putanja_baze(radni_folder))
    try:
        for tabela in TABELE:
            assert _broj_redova(druga, tabela) == 1
    finally:
        druga.close()

    # nijedna funkcija nije zatvorila konekciju
    assert prazna_baza.execute("SELECT 1").fetchone() == (1,)
