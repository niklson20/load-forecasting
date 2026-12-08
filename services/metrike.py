"""MAPE i MAE (faza 4; odluka 6)."""

import pandas as pd

from services.tipovi import Metrike


def izracunaj_metrike(stvarno: pd.Series, prognoza: pd.Series) -> Metrike:
    """Računa MAPE (u procentima) i MAE nad satima sa stvarnom vrednošću > 0 i prognozom.

    Ostali sati se preskaču; `n` je broj sati nad kojima je računato, a `ukupno` broj sati
    u periodu. Bez ijednog takvog sata `mape` i `mae` su `None` (odluka 6).
    """
    raise NotImplementedError


def tekst_metrika(m: Metrike) -> str:
    """Tekst za interfejs, npr. 'MAPE 4,2 % (N = 165 od 168), MAE 98,1'.

    Bez ostvarenih podataka vraća 'nema ostvarenih podataka' (odluka 6). Decimalni zarez.
    """
    raise NotImplementedError
