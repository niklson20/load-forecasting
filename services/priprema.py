"""Selekcija podataka, ulazi modela, skaliranje i podela (faza 3).

Odluke: 3 i 4 (preskakanje sati, izuzeti periodi), 13 (skaliranje), 16 i 19 (izbor ulaza),
28 (redosled ulaza), 35 (ulazi se prave na jednom mestu).
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
import pandas as pd

if TYPE_CHECKING:
    import sqlite3


def lista_ulaza(konfiguracija: dict) -> list[str]:
    """Vraća imena ulaza modela fiksnim redosledom (ugovor, odeljak 8; odluka 28).

    `sat_sin, sat_cos, dan_sin, dan_cos, mesec_sin, mesec_cos, vikend, praznik, [polupraznik],
    potrosnja_pre_7d`, pa `konfiguracija['meteo_ulazi']` redom.
    """
    raise NotImplementedError


def napravi_ulaze(
    vremena: pd.DatetimeIndex,
    potrosnja_pre_7d: pd.Series,
    meteo: pd.DataFrame,
    konfiguracija: dict,
    zemlja: str,
) -> pd.DataFrame:
    """Pravi ulaze modela; jedino mesto gde se oni prave (odluka 35).

    `potrosnja_pre_7d` i `meteo` su već pripremljeni (indeks = `vremena`). Dodaje kalendar i
    vraća kolone tačno redom iz `lista_ulaza(konfiguracija)`, sa indeksom `vremena`.
    Koriste ga `skup_za_trening` i `pokreni_prognozu`.
    """
    raise NotImplementedError


def skup_za_trening(
    conn: sqlite3.Connection, od: date, do: date, konfiguracija: dict, zemlja: str
) -> tuple[pd.DataFrame, pd.Series]:
    """Vraća `X` (kolone = `lista_ulaza`, indeks = vreme) i `y` (potrošnja) za trening.

    Period je od `od` 00:00 do `do` 23:00, uključivo. Izuzima `IZUZETI_PERIODI` (odluka 4) i
    preskače sate bez potrošnje i sate bez ulaza „isti sat pre 7 dana“ (odluka 3).
    Ulaze pravi `napravi_ulaze` (odluka 35).
    """
    raise NotImplementedError


class Skaler:
    """Skaliranje ulaza `StandardScaler`-om i izlaza deljenjem prosekom (odluka 13).

    Čuva se u `scaler.joblib` kao `{'skaler_ulaza': StandardScaler, 'delilac': float}`
    (ugovor, odeljak 9).
    """

    def fit(self, X, y) -> Skaler:
        """Računa parametre skaliranja iz trening skupa; vraća sebe."""
        raise NotImplementedError

    def transformisi_X(self, X) -> np.ndarray:
        """Skalira ulaze `StandardScaler`-om."""
        raise NotImplementedError

    def transformisi_y(self, y) -> np.ndarray:
        """Deli potrošnju deliocem (prosek potrošnje trening skupa)."""
        raise NotImplementedError

    def vrati_y(self, y_skalirano) -> np.ndarray:
        """Vraća skalirani izlaz u jedinice potrošnje (množi deliocem)."""
        raise NotImplementedError

    def sacuvaj(self, putanja: Path) -> None:
        """Čuva skaler u `scaler.joblib`."""
        raise NotImplementedError

    @staticmethod
    def ucitaj(putanja: Path) -> Skaler:
        """Učitava skaler iz `scaler.joblib`."""
        raise NotImplementedError
