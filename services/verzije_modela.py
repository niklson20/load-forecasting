"""Verzije modela `models/model_vN/`: čuvanje, lista i učitavanje (faza 4).

Odluke: 13 (skaler), 18 (nova verzija, ništa se ne prepisuje), 28 (sadržaj `info.json`).
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from services.priprema import Skaler
from services.tipovi import OpisVerzije

if TYPE_CHECKING:
    import keras


def lista_verzija(radni_folder: Path) -> list[OpisVerzije]:
    """Vraća sačuvane verzije modela iz `models/`, najnovija prva (odluka 18)."""
    raise NotImplementedError


def ucitaj_verziju(radni_folder: Path, naziv: str) -> tuple[keras.Model, Skaler, dict]:
    """Učitava model, skaler i `info.json` iz istog foldera verzije (odluka 18)."""
    raise NotImplementedError


def sacuvaj_novu_verziju(radni_folder: Path, model, skaler, info: dict) -> str:
    """Čuva model, skaler i `info.json` u novi folder `model_vN` i vraća njegov naziv.

    N je za jedan veći od najvećeg postojećeg; rupe u numeraciji se ne popunjavaju, a nijedan
    postojeći folder se ne menja (odluka 18; ugovor, odeljak 9).
    """
    raise NotImplementedError
