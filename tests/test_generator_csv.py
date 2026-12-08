"""Provera generatora CSV fajlova iz `conftest.py` (odluka 31).

Brzi testovi proveravaju format koji generator pravi; spori test ga poredi sa stvarnim
fajlovima iz `Training/`, da bi testovi faza 2–5 radili na verodostojnim fajlovima.
"""

import re
from datetime import date

import pytest

BOM = "﻿"
OZNAKA_POTROSNJE = re.compile(r"^\d{2}/\d{2}/\d{4} \d{2}:\d{2}:\d{2}$")
PONOC_METEO = re.compile(r"^\d{2}-\d{2}-\d{2}$")
SAT_METEO = re.compile(r"^\d{1,2}/\d{1,2}/\d{2} \d{1,2}:\d{2}$")


def _linije(putanja, encoding="utf-8"):
    return putanja.read_text(encoding=encoding).split("\n")[:-1]


def test_dani_promene_sata_u_sad(generator_csv):
    assert generator_csv.dani_promene_sata(2018) == (date(2018, 3, 11), date(2018, 11, 4))
    assert generator_csv.dani_promene_sata(2021) == (date(2021, 3, 14), date(2021, 11, 7))


def test_obican_dan_potrosnje(generator_csv):
    putanja = generator_csv.potrosnja("2021-01-05")
    assert putanja == generator_csv.folder_potrosnje / "202101" / "20210105_load.csv"

    sirovo = putanja.read_bytes()
    assert not sirovo.startswith(BOM.encode("utf-8"))
    assert b"\r" not in sirovo

    linije = _linije(putanja)
    assert linije[0] == "Time Stamp,Load"
    assert len(linije) == 1 + 288
    assert linije[1].startswith("01/05/2021 00:00:00,")
    assert linije[-1].startswith("01/05/2021 23:55:00,")
    oznake = [l.split(",")[0] for l in linije[1:]]
    assert all(OZNAKA_POTROSNJE.match(o) for o in oznake)
    vrednosti = [float(l.split(",")[1]) for l in linije[1:]]
    assert len(set(vrednosti)) == len(vrednosti)
    assert all(1000 < v < 3000 for v in vrednosti)


def test_dani_promene_sata_potrosnje(generator_csv):
    mart = _linije(generator_csv.potrosnja("2021-03-14"))[1:]
    assert len(mart) == 276
    assert not any(" 02:" in l for l in mart)

    novembar = _linije(generator_csv.potrosnja("2021-11-07"))[1:]
    assert len(novembar) == 300
    sat_1 = [l.split(",")[0][-8:] for l in novembar if " 01:" in l]
    assert sat_1[:4] == ["01:00:00", "01:00:00", "01:05:00", "01:05:00"]
    assert len(sat_1) == 24


def test_izmene_potrosnje(generator_csv):
    putanja = generator_csv.potrosnja(
        "2021-01-05",
        izmene={"10:05": 0, "10:10": -150, "10:15": None, "10:20": 14498.9},
        izostavi=["11:00"],
        dodaj=[("01:13:16", 1719.337)],
    )
    redovi = dict(l.split(",") for l in _linije(putanja)[1:])
    assert redovi["01/05/2021 10:05:00"] == "0"
    assert redovi["01/05/2021 10:10:00"] == "-150"
    assert redovi["01/05/2021 10:15:00"] == ""
    assert redovi["01/05/2021 10:20:00"] == "14498.9"
    assert "01/05/2021 11:00:00" not in redovi
    oznake = [l.split(",")[0] for l in _linije(putanja)[1:]]
    i = oznake.index("01/05/2021 01:13:16")
    assert oznake[i - 1] == "01/05/2021 01:10:00"
    assert oznake[i + 1] == "01/05/2021 01:15:00"


def test_period_potrosnje(generator_csv):
    putanje = generator_csv.potrosnja_period("2021-01-30", "2021-02-02")
    assert [p.name for p in putanje] == [
        "20210130_load.csv", "20210131_load.csv", "20210201_load.csv", "20210202_load.csv",
    ]
    assert putanje[2].parent.name == "202102"


def test_meteo_format(generator_csv):
    putanja = generator_csv.meteo("2021-01-05", "2021-01-06")
    assert putanja == generator_csv.folder_meteo / "weather_2021.csv"
    sirovo = putanja.read_bytes()
    assert sirovo.startswith(BOM.encode("utf-8"))
    assert b"\r" not in sirovo

    linije = _linije(putanja, encoding="utf-8-sig")
    zaglavlje = linije[0].split(",")
    assert len(zaglavlje) == 21
    assert zaglavlje[0] == "datetime"
    assert len(linije) == 1 + 48
    oznake = [l.split(",")[0] for l in linije[1:]]
    assert oznake[0] == "01-05-21"
    assert oznake[1] == "1/5/21 1:00"
    assert oznake[2] == "1/5/21 1:59"          # 2:00 zapisan minut ranije
    assert oznake[14] == "1/5/21 13:59"
    assert oznake[24] == "01-06-21"
    assert all(PONOC_METEO.match(o) or SAT_METEO.match(o) for o in oznake)
    red = dict(zip(zaglavlje, linije[1].split(",")))
    assert red["precipprob"] == red["preciptype"] == red["severerisk"] == ""
    assert red["temp"] != ""


def test_meteo_dani_promene_sata(generator_csv):
    mart = [l.split(",")[0] for l in _linije(generator_csv.meteo("2021-03-14", "2021-03-14"), "utf-8-sig")[1:]]
    assert len(mart) == 23
    assert mart[:3] == ["03-14-21", "3/14/21 1:00", "3/14/21 3:00"]

    novembar = [l.split(",") for l in _linije(generator_csv.meteo("2021-11-07", "2021-11-07"), "utf-8-sig")[1:]]
    assert len(novembar) == 25
    assert [r[0] for r in novembar[:4]] == ["11-07-21", "11/7/21 1:00", "11/7/21 1:00", "11/7/21 1:59"]
    assert novembar[1][1] != novembar[2][1]


def test_izmene_meteo(generator_csv):
    putanja = generator_csv.meteo(
        "2021-01-05",
        "2021-01-05",
        ime="weather_test.csv",
        izmene={("2021-01-05 07:00", "temp"): 999.0, ("2021-01-05 08:00", "humidity"): None},
        duplikati=["2021-01-05 09:00"],
        izostavi=["2021-01-05 10:00"],
        sati_sa_59=(),
        dodatne_kolone={"nova_kolona": 1.5},
    )
    linije = _linije(putanja, "utf-8-sig")
    zaglavlje = linije[0].split(",")
    assert zaglavlje[-1] == "nova_kolona"
    redovi = [dict(zip(zaglavlje, l.split(","))) for l in linije[1:]]
    assert len(redovi) == 24                    # 24 − 1 izostavljen + 1 duplikat
    po_oznaci = {}
    for r in redovi:
        po_oznaci.setdefault(r["datetime"], []).append(r)
    assert po_oznaci["1/5/21 7:00"][0]["temp"] == "999.0"
    assert po_oznaci["1/5/21 8:00"][0]["humidity"] == ""
    assert len(po_oznaci["1/5/21 9:00"]) == 2
    assert po_oznaci["1/5/21 9:00"][0] == po_oznaci["1/5/21 9:00"][1]
    assert "1/5/21 10:00" not in po_oznaci
    assert "1/5/21 2:00" in po_oznaci
    assert all(r["nova_kolona"] == "1.5" for r in redovi)


# --- poređenje sa stvarnim fajlovima ----------------------------------------------------


@pytest.mark.spori
def test_generator_odgovara_stvarnim_fajlovima(folder_training, generator_csv):
    # potrošnja: zaglavlje, bez BOM-a, LF, format oznake, broj redova u danima promene sata
    stvarni = folder_training / "Load Data" / "201811" / "20181104_load.csv"
    sirovo = stvarni.read_bytes()
    assert not sirovo.startswith(BOM.encode("utf-8"))
    assert b"\r" not in sirovo
    stvarne = _linije(stvarni)
    generisane = _linije(generator_csv.potrosnja("2018-11-04"))
    assert stvarne[0] == generisane[0]
    assert OZNAKA_POTROSNJE.match(stvarne[1].split(",")[0])
    # u novembru se dupli sat javlja naizmenično, u parovima
    sat_1 = [l.split(",")[0][-8:] for l in stvarne[1:] if " 01:" in l]
    assert sat_1[:4] == ["01:00:00", "01:00:00", "01:05:00", "01:05:00"]

    mart = _linije(folder_training / "Load Data" / "201803" / "20180311_load.csv")[1:]
    assert not any(" 02:" in l for l in mart)

    # meteo: BOM, LF, isto zaglavlje, format ponoći i sati, dani promene sata
    stvarni = folder_training / "Weather Data" / "weather_2018.csv"
    sirovo = stvarni.read_bytes()
    assert sirovo.startswith(BOM.encode("utf-8"))
    assert b"\r" not in sirovo
    stvarne = _linije(stvarni, "utf-8-sig")
    generisane = _linije(generator_csv.meteo("2018-01-01", "2018-01-01"), "utf-8-sig")
    assert stvarne[0] == generisane[0]
    assert stvarne[1].split(",")[0] == generisane[1].split(",")[0] == "01-01-18"
    assert all(PONOC_METEO.match(l.split(",")[0]) or SAT_METEO.match(l.split(",")[0]) for l in stvarne[1:])

    novembar = [l.split(",")[0] for l in stvarne if l.startswith(("11-04-18", "11/4/18 "))]
    assert novembar[1] == novembar[2] == "11/4/18 1:00"
    mart = [l.split(",")[0] for l in stvarne if l.startswith(("03-11-18", "3/11/18 "))]
    assert mart[:3] == ["03-11-18", "3/11/18 1:00", "3/11/18 3:00"]
