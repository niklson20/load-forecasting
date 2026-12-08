"""Uvoz i čišćenje CSV fajlova potrošnje i meteo podataka (faza 2).

Odluke: 2 (pomeranje sata), 3 (čišćenje), 5 (zamena pri ponovnom uvozu), 10 (meteo kolone),
12 (oznaka sata), 21 (šema i dnevnik), 26 (neispravan fajl), 29 (`pregled_baze`), 33 i 34.
Izvor je putanja ili fajl-objekat sa atributom `.name` (Streamlit `UploadedFile`).
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pandas as pd

from services.tipovi import IzvestajUvoza

if TYPE_CHECKING:
    import sqlite3


def fajlovi_potrosnje_iz_foldera(folder: Path) -> list[Path]:
    """Vraća sve `*_load.csv` fajlove iz foldera, rekurzivno, sortirano po imenu."""
    raise NotImplementedError


def uvezi_potrosnju(conn: sqlite3.Connection, izvori: list) -> list[IzvestajUvoza]:
    """Uvozi 5-minutnu potrošnju iz svih izvora kao jednu seriju i upisuje satne vrednosti.

    Čisti nevažeće tačke, svodi na sate, svodi dane promene sata na 24 sata, interpolira
    kratke rupe, a duže ostavlja kao NULL (odluke 2, 3 i 12). Upisuje zamenom (odluke 5 i 33)
    i za svaki fajl jedan red dnevnika (odluke 21 i 34). Neispravan fajl odbija ceo uvoz
    (`NevazeciZahtev`, odluka 26).
    """
    raise NotImplementedError


def uvezi_meteo(conn: sqlite3.Connection, izvori: list) -> list[IzvestajUvoza]:
    """Uvozi satne meteo podatke; svaki fajl je zasebna serija.

    Parsira oba formata oznaka, zaokružuje na sat, uprosečava duplikate, primenjuje fizičke
    granice, preskače kolone van šeme i interpolira kratke rupe (odluke 2, 3, 10 i 12).
    Upisuje zamenom (odluke 5, 21 i 33) i za svaki fajl jedan red dnevnika. Neispravan fajl
    odbija ceo uvoz (`NevazeciZahtev`, odluka 26).
    """
    raise NotImplementedError


def dnevnik_uvoza(conn: sqlite3.Connection) -> pd.DataFrame:
    """Vraća dnevnik uvoza za prikaz u kartici „Uvoz“ (odluke 5 i 21)."""
    raise NotImplementedError


def pregled_baze(conn: sqlite3.Connection) -> dict:
    """Opseg podataka u bazi za karticu „Uvoz“ i podrazumevane datume treninga (odluka 29).

    Vraća `{'potrosnja_od', 'potrosnja_do', 'meteo_od', 'meteo_do'}` (`pd.Timestamp` ili `None`):
    potrošnja samo sati sa vrednošću, meteo svi redovi (odluka 11).
    """
    raise NotImplementedError
