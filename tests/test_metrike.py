"""Testovi MAPE i MAE (faza 4; odluka 6)."""

import numpy as np
import pandas as pd
import pytest

from services.metrike import izracunaj_metrike, tekst_metrika
from services.tipovi import Metrike


def _sati(n: int) -> pd.DatetimeIndex:
    return pd.date_range("2021-08-31 00:00", periods=n, freq="h", name="vreme")


def test_preskace_nan_i_nulu():
    sati = _sati(6)
    stvarno = pd.Series([100.0, np.nan, 0.0, 200.0, 400.0, -5.0], index=sati)
    prognoza = pd.Series([110.0, 50.0, 10.0, 180.0, np.nan, 7.0], index=sati)
    m = izracunaj_metrike(stvarno, prognoza)
    # važe samo sati 0 (greška 10, 10 %) i 3 (greška 20, 10 %)
    assert m.n == 2
    assert m.ukupno == 6
    assert m.mape == pytest.approx(10.0)
    assert m.mae == pytest.approx(15.0)


def test_mape_u_procentima_i_mae_u_jedinicama():
    sati = _sati(3)
    stvarno = pd.Series([1000.0, 2000.0, 4000.0], index=sati)
    prognoza = pd.Series([1020.0, 1900.0, 4000.0], index=sati)
    m = izracunaj_metrike(stvarno, prognoza)
    assert m.n == m.ukupno == 3
    assert m.mape == pytest.approx((2.0 + 5.0 + 0.0) / 3)
    assert m.mae == pytest.approx((20 + 100 + 0) / 3)
    assert isinstance(m.mape, float) and isinstance(m.mae, float)


def test_bez_ostvarenih_podataka():
    sati = _sati(168)
    m = izracunaj_metrike(pd.Series(np.nan, index=sati), pd.Series(2000.0, index=sati))
    assert m == Metrike(mape=None, mae=None, n=0, ukupno=168)
    assert tekst_metrika(m) == "nema ostvarenih podataka"


def test_prazne_serije():
    m = izracunaj_metrike(pd.Series([], dtype=float), pd.Series([], dtype=float))
    assert m == Metrike(mape=None, mae=None, n=0, ukupno=0)
    assert tekst_metrika(m) == "nema ostvarenih podataka"


def test_poravnava_po_vremenu():
    sati = _sati(4)
    stvarno = pd.Series([100.0, 100.0, 100.0, 100.0], index=sati)
    prognoza = pd.Series([90.0, 110.0], index=sati[[3, 1]])   # drugi redosled i manje sati
    m = izracunaj_metrike(stvarno, prognoza)
    assert m.n == 2 and m.ukupno == 4
    assert m.mape == pytest.approx(10.0)


def test_tekst_metrika_decimalni_zarez():
    assert tekst_metrika(Metrike(4.2, 98.1, 165, 168)) == "MAPE 4,2 % (N = 165 od 168), MAE 98,1"
    assert tekst_metrika(Metrike(3.04, 1234.56, 1464, 1464)) == \
        "MAPE 3,0 % (N = 1464 od 1464), MAE 1234,6"
