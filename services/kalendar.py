"""Praznici i kalendarske karakteristike (faza 3).

Odluke: 1 (zemlja praznika je postavka), 14 (praznici i polupraznici), 28 (kodiranje ulaza).
"""

import pandas as pd


def oznake_praznika(datumi: pd.DatetimeIndex, zemlja: str) -> pd.DataFrame:
    """Vraća kolone `[praznik, polupraznik]` (0 ili 1) za svaki datum.

    Za SAD se praznici i polupraznici biraju po nazivu iz `PRAZNICI_US` i `POLUPRAZNICI_US`,
    uključujući pomerene (*observed*) dane; dan posle Thanksgivinga se računa u kodu. Za drugu
    zemlju svi njeni praznici idu u `praznik`, a `polupraznik` je 0 (odluka 14).
    """
    raise NotImplementedError


def kalendarske_karakteristike(
    vremena: pd.DatetimeIndex, zemlja: str, sa_polupraznikom: bool
) -> pd.DataFrame:
    """Vraća kalendarske ulaze za svaki sat (ugovor, odeljak 8; odluka 28).

    Kolone: `sat_sin`, `sat_cos`, `dan_sin`, `dan_cos`, `mesec_sin`, `mesec_cos`, `vikend`,
    `praznik` i, ako je `sa_polupraznikom`, `polupraznik`. Ugao je `2π · k / P`.
    """
    raise NotImplementedError
