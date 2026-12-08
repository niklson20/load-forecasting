"""Popunjavanje obrasca za odbranu (faza 8; odluke 8, 12, 17 i 27)."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pandas as pd

if TYPE_CHECKING:
    import sqlite3


def popuni_obrazac(
    conn: sqlite3.Connection, radni_folder: Path, obrazac, naziv_izlaza: str
) -> tuple[pd.DataFrame, Path]:
    """Popunjava kolonu `Load` obrasca najnovijom prognozom i snima ga u `exports/`.

    `obrazac` je putanja ili fajl-objekat. Kolone, redosled i `DateTime` niske ostaju iste kao
    u obrascu; ako obrazac sat označava krajem, pomera se samo pri spajanju (odluka 12).
    `naziv_izlaza` unosi korisnik i mora da se završava na `.csv` (odluka 27). Vraća popunjeni
    obrazac i putanju fajla.
    """
    raise NotImplementedError
