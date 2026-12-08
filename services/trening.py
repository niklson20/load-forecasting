"""Pravljenje i trening neuronske mreže (faza 4).

Odluke: 4 (seed), 7 (neuroni po sloju), 13 (skaliranje), 15 (trening u aplikaciji),
18 (nova verzija), 19 (konfiguracija modela), 28 (`info.json`), 32 (validacija).
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING

import pandas as pd

from services.konfiguracija import PODRAZUMEVANA_ZEMLJA, SEED
from services.priprema import Skaler
from services.tipovi import Hiperparametri, RezultatTreninga

if TYPE_CHECKING:
    import sqlite3


def postavi_seed(seed: int) -> None:
    """Postavlja početnu vrednost za Python `random`, numpy i TensorFlow (odluka 4)."""
    raise NotImplementedError


def treniraj(
    conn: sqlite3.Connection,
    radni_folder: Path,
    od: date,
    do: date,
    hp: Hiperparametri,
    zemlja: str = PODRAZUMEVANA_ZEMLJA,
    validacija_od: date | None = None,
    validacija_do: date | None = None,
    sacuvaj: bool = True,
    seed: int = SEED,
    konfiguracija: dict | None = None,
) -> RezultatTreninga:
    """Trenira MLP na periodu od `od` do `do` (ceo dan, uključivo) i po potrebi čuva verziju.

    Baca `NevazeciZahtev` ako se validacija preklapa sa treningom ili je pre njega (odluka 32).
    Sa validacijom vraća model sa najmanjim `val_mape` i tu epohu (1-indeksirano); bez nje
    trenira tačno `hp.epohe` epoha. `konfiguracija=None` znači `KONFIGURACIJA_MODELA`; funkcija
    gubitka uvek dolazi iz `hp` (odluke 19 i 36). Sa `sacuvaj=True` pravi novu verziju
    `model_vN` (odluka 18).
    """
    raise NotImplementedError


def predvidi(model, skaler: Skaler, X: pd.DataFrame) -> pd.Series:
    """Vraća prognozu modela u jedinicama potrošnje, sa indeksom iz `X` (odluka 13)."""
    raise NotImplementedError
