"""Verzije modela `models/model_vN/`: čuvanje, lista i učitavanje (faza 4).

Odluke: 13 (skaler), 18 (nova verzija, ništa se ne prepisuje), 28 (sadržaj `info.json`).

Fajlovi verzije se pišu redom `model.keras`, `scaler.joblib`, `info.json`. `info.json` se piše
poslednji, pa folder bez njega znači prekinuto čuvanje: takav folder se ne nudi u listi verzija,
ali njegov broj ostaje zauzet (rupe u numeraciji se ne popunjavaju).
"""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING

from services.priprema import Skaler
from services.putanje import folder_modela
from services.tipovi import NevazeciZahtev, OpisVerzije

if TYPE_CHECKING:
    import keras

FAJL_MODELA = "model.keras"
FAJL_SKALERA = "scaler.joblib"
FAJL_INFO = "info.json"

_NAZIV_VERZIJE = re.compile(r"^model_v(\d+)$")


def _broj_verzije(naziv: str) -> int | None:
    """Broj N iz naziva `model_vN`, ili `None` ako naziv nije naziv verzije."""
    poklapanje = _NAZIV_VERZIJE.match(naziv)
    return int(poklapanje.group(1)) if poklapanje else None


def _folderi_verzija(radni_folder: Path) -> list[tuple[int, Path]]:
    """Svi folderi `model_vN` u `models/` (i nepotpuni), kao parovi (N, putanja)."""
    koren = folder_modela(radni_folder)
    if not koren.is_dir():
        return []
    folderi = []
    for putanja in koren.iterdir():
        broj = _broj_verzije(putanja.name)
        if broj is not None and putanja.is_dir():
            folderi.append((broj, putanja))
    return folderi


def _datum(tekst: str | None) -> date | None:
    return date.fromisoformat(str(tekst)[:10]) if tekst else None


def _datum_opisa(d: date | None) -> str:
    """Datum za opis verzije: `D.M.YYYY`, bez razmaka i vodećih nula (odluka 39)."""
    return "?" if d is None else f"{d.day}.{d.month}.{d.year}"


def _opis(broj: int, info: dict) -> str:
    """Kratak opis za izbor verzije, npr. 'v3 — 2018 — 30.8.2021' (odluka 39).

    Početak 1. 1. piše se samo kao godina kada period obuhvata više godina; kraj je uvek
    pun datum.
    """
    od, do = _datum(info.get("trening_od")), _datum(info.get("trening_do"))
    if od is not None and (od.month, od.day) == (1, 1) and do is not None and do.year > od.year:
        pocetak = str(od.year)
    else:
        pocetak = _datum_opisa(od)
    return f"v{broj} — {pocetak} — {_datum_opisa(do)}"


def lista_verzija(radni_folder: Path) -> list[OpisVerzije]:
    """Vraća sačuvane verzije modela iz `models/`, najnovija prva (odluka 18).

    Redosled je po broju verzije (v10 posle v9), a opis se čita iz `info.json`. Folder bez
    `info.json` (prekinuto čuvanje) se preskače.
    """
    verzije = []
    for broj, putanja in sorted(_folderi_verzija(radni_folder), key=lambda p: p[0], reverse=True):
        fajl_info = putanja / FAJL_INFO
        if not fajl_info.is_file():
            continue
        info = json.loads(fajl_info.read_text(encoding="utf-8"))
        opis = info.get("opis") or _opis(broj, info)
        verzije.append(OpisVerzije(naziv=putanja.name, opis=opis, info=info))
    return verzije


def ucitaj_verziju(radni_folder: Path, naziv: str) -> tuple[keras.Model, Skaler, dict]:
    """Učitava model, skaler i `info.json` iz istog foldera verzije (odluka 18).

    Baca `NevazeciZahtev` ako verzija ne postoji ili nije potpuna.
    """
    import keras

    if _broj_verzije(str(naziv)) is None:
        raise NevazeciZahtev(f"Neispravan naziv verzije modela: {naziv}.")
    folder = folder_modela(radni_folder) / naziv
    fajlovi = [folder / FAJL_MODELA, folder / FAJL_SKALERA, folder / FAJL_INFO]
    if not all(f.is_file() for f in fajlovi):
        raise NevazeciZahtev(f"Verzija modela {naziv} ne postoji ili nije potpuna.")

    model = keras.models.load_model(folder / FAJL_MODELA)
    skaler = Skaler.ucitaj(folder / FAJL_SKALERA)
    info = json.loads((folder / FAJL_INFO).read_text(encoding="utf-8"))
    return model, skaler, info


def sacuvaj_novu_verziju(radni_folder: Path, model, skaler, info: dict) -> str:
    """Čuva model, skaler i `info.json` u novi folder `model_vN` i vraća njegov naziv.

    N je za jedan veći od najvećeg postojećeg; rupe u numeraciji se ne popunjavaju, a nijedan
    postojeći folder se ne menja (odluka 18; ugovor, odeljak 9). Upisuje `verzija` i `opis`
    u prosleđeni rečnik `info`.
    """
    koren = folder_modela(radni_folder)
    koren.mkdir(parents=True, exist_ok=True)

    broj = max((b for b, _ in _folderi_verzija(radni_folder)), default=0) + 1
    while True:
        folder = koren / f"model_v{broj}"
        try:
            folder.mkdir(exist_ok=False)       # postojeći folder se nikad ne prepisuje
            break
        except FileExistsError:
            broj += 1

    info["verzija"] = folder.name
    info["opis"] = _opis(broj, info)

    model.save(folder / FAJL_MODELA)
    skaler.sacuvaj(folder / FAJL_SKALERA)
    (folder / FAJL_INFO).write_text(
        json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return folder.name
