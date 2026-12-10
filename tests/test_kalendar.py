"""Testovi kalendara i praznika (faza 3; odluke 1, 14 i 28)."""

import math

import holidays
import numpy as np
import pandas as pd
import pytest

from services import kalendar
from services.konfiguracija import POLUPRAZNICI_US, PRAZNICI_US
from services.tipovi import NevazeciZahtev


def _oznake(dani, zemlja="US") -> pd.DataFrame:
    return kalendar.oznake_praznika(pd.DatetimeIndex(pd.to_datetime(dani)), zemlja)


# --- praznici (kriterijum prihvatanja) -------------------------------------------

PRAZNICI = ["2021-09-06", "2021-07-05", "2020-07-03", "2020-12-25", "2020-11-26"]
POLUPRAZNICI = ["2020-11-27", "2021-01-18", "2021-02-15"]
OBICNI = ["2020-11-11", "2021-06-18", "2020-12-24", "2020-12-31", "2020-10-12"]


@pytest.mark.parametrize("dan", PRAZNICI)
def test_praznik(dan):
    o = _oznake([dan]).iloc[0]
    assert (o["praznik"], o["polupraznik"]) == (1, 0)


@pytest.mark.parametrize("dan", POLUPRAZNICI)
def test_polupraznik(dan):
    o = _oznake([dan]).iloc[0]
    assert (o["praznik"], o["polupraznik"]) == (0, 1)


@pytest.mark.parametrize("dan", OBICNI)
def test_obican_dan(dan):
    o = _oznake([dan]).iloc[0]
    assert (o["praznik"], o["polupraznik"]) == (0, 0)


def test_praznik_u_vikendu_i_pomereni_dan():
    # 4. 7. 2021. je nedelja, a pomereni dan je ponedeljak 5. 7; 4. 7. 2020. je subota.
    o = _oznake(["2021-07-04", "2021-07-05", "2021-07-06", "2020-07-04"])
    assert o["praznik"].tolist() == [1, 1, 0, 1]


def test_dan_posle_thanksgivinga_svake_godine():
    dani = ["2018-11-23", "2019-11-29", "2020-11-27", "2021-11-26"]
    o = _oznake(dani)
    assert o["polupraznik"].tolist() == [1, 1, 1, 1]
    assert o["praznik"].tolist() == [0, 0, 0, 0]
    # subota posle njega nije polupraznik
    assert _oznake(["2020-11-28"])["polupraznik"].iloc[0] == 0


def test_satna_vremena_i_indeks():
    vremena = pd.date_range("2021-09-05 22:00", "2021-09-07 01:00", freq="h")
    o = kalendar.oznake_praznika(vremena, "US")
    assert o.index.equals(vremena)
    assert list(o.columns) == ["praznik", "polupraznik"]
    ocekivano = [1 if t.date() == pd.Timestamp("2021-09-06").date() else 0 for t in vremena]
    assert o["praznik"].tolist() == ocekivano


def test_prazan_ulaz():
    o = kalendar.oznake_praznika(pd.DatetimeIndex([]), "US")
    assert len(o) == 0 and list(o.columns) == ["praznik", "polupraznik"]


def test_nazivi_iz_konstanti_postoje_u_biblioteci():
    """Ako nova verzija biblioteke promeni naziv, test pada umesto da praznik tiho nestane."""
    kal = holidays.country_holidays("US", years=range(2017, 2031), language="en_US")
    nazivi = {n for d in kal for n in kal.get_list(d)}
    assert set(PRAZNICI_US) <= nazivi
    assert set(POLUPRAZNICI_US) <= nazivi
    assert "Thanksgiving Day" in nazivi
    assert not set(PRAZNICI_US) & set(POLUPRAZNICI_US)


def test_druga_zemlja_svi_praznici_bez_polupraznika():
    # Srbija: 7. 1. (Božić) i 15. 2. (Sretenje) su praznici; 18. 1. 2021. (MLK u SAD) nije.
    o = _oznake(["2021-01-07", "2021-02-15", "2021-01-18", "2021-11-26"], "RS")
    assert o["praznik"].tolist() == [1, 1, 0, 0]
    assert o["polupraznik"].tolist() == [0, 0, 0, 0]


def test_nepoznata_zemlja():
    with pytest.raises(NevazeciZahtev):
        _oznake(["2021-01-01"], "XX")


# --- kalendarske karakteristike --------------------------------------------------


def test_kolone_i_redosled():
    vremena = pd.date_range("2021-01-01", periods=48, freq="h")
    k = kalendar.kalendarske_karakteristike(vremena, "US", True)
    assert list(k.columns) == ["sat_sin", "sat_cos", "dan_sin", "dan_cos", "mesec_sin",
                               "mesec_cos", "vikend", "praznik", "polupraznik"]
    assert k.index.equals(vremena)
    k2 = kalendar.kalendarske_karakteristike(vremena, "US", False)
    assert list(k2.columns) == list(k.columns)[:-1]


def test_vrednosti_ciklicnih_karakteristika():
    # ponedeljak 4. 1. 2021. u 06:00: sat 6/24, dan 0/7, mesec 0/12
    # subota 3. 7. 2021. u 18:00: sat 18/24, dan 5/7, mesec 6/12
    vremena = pd.DatetimeIndex(["2021-01-04 06:00", "2021-07-03 18:00"])
    k = kalendar.kalendarske_karakteristike(vremena, "US", True)
    a, b = k.iloc[0], k.iloc[1]
    assert a["sat_sin"] == pytest.approx(1) and a["sat_cos"] == pytest.approx(0, abs=1e-12)
    assert a["dan_sin"] == pytest.approx(0) and a["dan_cos"] == pytest.approx(1)
    assert a["mesec_sin"] == pytest.approx(0) and a["mesec_cos"] == pytest.approx(1)
    assert b["sat_sin"] == pytest.approx(-1)
    assert b["dan_sin"] == pytest.approx(math.sin(2 * math.pi * 5 / 7))
    assert b["dan_cos"] == pytest.approx(math.cos(2 * math.pi * 5 / 7))
    assert b["mesec_sin"] == pytest.approx(0, abs=1e-12) and b["mesec_cos"] == pytest.approx(-1)
    assert (a["vikend"], b["vikend"]) == (0, 1)


def test_vikend_samo_subota_i_nedelja():
    vremena = pd.date_range("2021-08-23 12:00", periods=7, freq="D")   # pon … ned
    k = kalendar.kalendarske_karakteristike(vremena, "US", True)
    assert k["vikend"].tolist() == [0, 0, 0, 0, 0, 1, 1]


def test_praznik_u_vikendu_ima_oba():
    vremena = pd.DatetimeIndex(["2020-07-04 10:00"])                    # subota, 4. jul
    k = kalendar.kalendarske_karakteristike(vremena, "US", True).iloc[0]
    assert (k["vikend"], k["praznik"]) == (1, 1)


def test_sedmica_odbrane_labor_day():
    vremena = pd.date_range("2021-08-31", periods=168, freq="h")
    k = kalendar.kalendarske_karakteristike(vremena, "US", True)
    po_danu = k.groupby(k.index.date)[["praznik", "vikend"]].max()
    assert po_danu["praznik"].tolist() == [0, 0, 0, 0, 0, 0, 1]         # 6. 9. Labor Day
    assert po_danu["vikend"].tolist() == [0, 0, 0, 0, 1, 1, 0]
    assert np.isfinite(k.to_numpy(dtype=float)).all()
