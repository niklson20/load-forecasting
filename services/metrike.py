"""MAPE i MAE (faza 4; odluka 6)."""

import numpy as np
import pandas as pd

from services.tipovi import Metrike


def izracunaj_metrike(stvarno: pd.Series, prognoza: pd.Series) -> Metrike:
    """Računa MAPE (u procentima) i MAE nad satima sa stvarnom vrednošću > 0 i prognozom.

    Ostali sati se preskaču; `n` je broj sati nad kojima je računato, a `ukupno` broj sati
    u periodu. Bez ijednog takvog sata `mape` i `mae` su `None` (odluka 6).

    Serije se porede po indeksu (vremenu). Ako im se indeksi razlikuju, `ukupno` je broj sati
    u uniji oba indeksa.
    """
    if not stvarno.index.equals(prognoza.index):
        stvarno, prognoza = stvarno.align(prognoza, join="outer")
    s = pd.to_numeric(stvarno, errors="coerce").to_numpy(dtype=float)
    p = pd.to_numeric(prognoza, errors="coerce").to_numpy(dtype=float)
    ukupno = len(s)

    vazeci = np.isfinite(s) & np.isfinite(p) & (s > 0)
    n = int(vazeci.sum())
    if n == 0:
        return Metrike(mape=None, mae=None, n=0, ukupno=ukupno)

    greska = np.abs(s[vazeci] - p[vazeci])
    mape = float(np.mean(greska / s[vazeci]) * 100.0)
    mae = float(np.mean(greska))
    return Metrike(mape=mape, mae=mae, n=n, ukupno=ukupno)


def _broj(x: float) -> str:
    """Broj sa jednom decimalom i decimalnim zarezom (ugovor, odeljak 11)."""
    return f"{x:.1f}".replace(".", ",")


def tekst_metrika(m: Metrike) -> str:
    """Tekst za interfejs, npr. 'MAPE 4,2 % (N = 165 od 168), MAE 98,1'.

    Bez ostvarenih podataka vraća 'nema ostvarenih podataka' (odluka 6). Decimalni zarez.
    """
    if m.n == 0 or m.mape is None or m.mae is None:
        return "nema ostvarenih podataka"
    return f"MAPE {_broj(m.mape)} % (N = {m.n} od {m.ukupno}), MAE {_broj(m.mae)}"
