"""Prognoza, nedostajući ulazi, izvoz i prikaz (faza 5).

Odluke: 5 i 9 (najnovija prognoza, izvoz i prikaz), 6 (metrike), 8 (tekstovi i format
izvoza), 11 (nedostajući ulazi), 18 (verzija modela), 29, 35 i 36.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING

import pandas as pd

from services.tipovi import RezultatPrognoze

if TYPE_CHECKING:
    import sqlite3


def podrazumevani_pocetak(conn: sqlite3.Connection) -> date | None:
    """Dan posle poslednjeg sata sa vrednošću potrošnje; `None` ako potrošnje nema (odluka 11)."""
    raise NotImplementedError


def pokreni_prognozu(
    conn: sqlite3.Connection, radni_folder: Path, pocetak: date, broj_dana: int, verzija: str
) -> RezultatPrognoze:
    """Pravi prognozu za `broj_dana` dana od `pocetak` 00:00 izabranom verzijom modela.

    Pre modela proverava i popunjava ulaze (odluka 11) i baca `PrognozaOdbijena` ako to nije
    moguće; odbijena prognoza ne ostavlja trag ni u bazi ni u `exports/`. Ulaze pravi
    `napravi_ulaze`, a kolone moraju biti tačno `info['ulazi']` verzije (odluka 35). Rezultat
    upisuje u bazu i automatski izvozi u CSV u `exports/` (odluka 9).
    """
    raise NotImplementedError


def prognoze_za_prikaz(
    conn: sqlite3.Connection, od: date, do: date
) -> tuple[pd.DataFrame, int, int]:
    """Najnovija prognoza po satu za period od `od` do `do` (ceo dan, uključivo), sa ostvarenim.

    Vraća `(df, sati_sa_prognozom, ukupno_sati)`; `df` ima i kolonu `ostvareno` (NaN ako
    stvarne potrošnje nema). Odluke 5, 9 i 29.
    """
    raise NotImplementedError


def csv_izvoza(df: pd.DataFrame) -> bytes:
    """CSV izvoz prognoze sa kolonama i enkodingom iz odluke 8.

    Koristi samo kolone `vreme` i `opterecenje` (ostale zanemaruje); vreme kao
    'YYYY-MM-DD HH:MM', decimalna tačka. Isti format za automatski izvoz i za izvoz iz kartice
    „Prikaz“ (odluka 36).
    """
    raise NotImplementedError
