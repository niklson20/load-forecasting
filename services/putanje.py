"""Putanje unutar radnog foldera (ugovor, odeljci 1 i 10; odluka 17).

Radni folder sadrži `data/potrosnja.db`, `models/` i `exports/`. Podrazumevano je to koren
projekta, a za simulaciju odbrane `simulacija/`.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from data_access.baza import otvori_bazu

if TYPE_CHECKING:
    import sqlite3


def putanja_baze(radni_folder: Path) -> Path:
    """Putanja baze: `radni_folder / 'data' / 'potrosnja.db'`."""
    return Path(radni_folder) / "data" / "potrosnja.db"


def folder_modela(radni_folder: Path) -> Path:
    """Folder verzija modela: `radni_folder / 'models'` (odluka 18)."""
    return Path(radni_folder) / "models"


def folder_izvoza(radni_folder: Path) -> Path:
    """Folder CSV izvoza: `radni_folder / 'exports'` (odluka 9)."""
    return Path(radni_folder) / "exports"


def otvori(radni_folder: Path) -> sqlite3.Connection:
    """Otvara bazu radnog foldera (pravi je ako ne postoji). Zatvara je pozivalac (odluka 25)."""
    return otvori_bazu(putanja_baze(radni_folder))
