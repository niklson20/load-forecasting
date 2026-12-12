"""Zajedničko okruženje istraživanja: putanje, `sys.path`, kopija baze i stišavanje TF ispisa.

Uvozi se pre svega ostalog u svakom skriptu iz `istrazivanje/`. Pravila (odluka 59):

- baza projekta (`data/potrosnja.db`) se ne otvara; istraživanje radi nad njenom kopijom u
  radnom folderu `istrazivanje/radni/` (van gita), koja se pravi pri prvom otvaranju;
- piše se samo u radni folder, u `istrazivanje/spajanje.json` i u `docs/izvestaj/`
  (`IZLAZNE_PUTANJE`); nikad u `models/`, `exports/` ni `simulacija/`.

CSV rezultata je podrazumevano `docs/izvestaj/istrazivanje.csv`. Promenljiva okruženja
`ISTRAZIVANJE_CSV` zadaje drugi CSV (samo unutar radnog foldera), da bi pokretanja za proveru
ponovljivosti pisala u privremeni fajl i ne menjala rezultate; prognoze po satu tada idu u
folder `<ime CSV-a>_prognoze/` pored njega.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import sys
from pathlib import Path

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
for _tok in (sys.stdout, sys.stderr):
    if hasattr(_tok, "reconfigure"):
        _tok.reconfigure(encoding="utf-8", errors="replace")

ISTRAZIVANJE = Path(__file__).resolve().parent
KOREN = ISTRAZIVANJE.parent
RADNI = ISTRAZIVANJE / "radni"
BAZA_PROJEKTA = KOREN / "data" / "potrosnja.db"
BAZA_KOPIJA = RADNI / "data" / "potrosnja.db"
SPAJANJE_JSON = ISTRAZIVANJE / "spajanje.json"
IZVESTAJI = KOREN / "docs" / "izvestaj" / "istrazivanje"
MODELI = RADNI / "modeli"
GRAFICI = RADNI / "grafici"
ANALIZA_PKL = RADNI / "analiza_greske.pkl"
CSV_PODRAZUMEVANI = KOREN / "docs" / "izvestaj" / "istrazivanje.csv"
PROMENLJIVA_CSV = "ISTRAZIVANJE_CSV"


def _csv_rezultata() -> tuple[Path, Path]:
    """(CSV rezultata, folder prognoza po satu), prema `ISTRAZIVANJE_CSV` ako je zadata."""
    zadato = os.environ.get(PROMENLJIVA_CSV)
    if not zadato:
        return CSV_PODRAZUMEVANI, RADNI / "prognoze"
    csv = Path(zadato)
    csv = (csv if csv.is_absolute() else Path.cwd() / csv).resolve()
    if RADNI not in csv.parents or csv.suffix.lower() != ".csv":
        raise SystemExit(f"{PROMENLJIVA_CSV} mora biti .csv fajl unutar {RADNI}; zadato: {zadato}")
    return csv, csv.parent / f"{csv.stem}_prognoze"


CSV_REZULTATA, PROGNOZE = _csv_rezultata()

# Sve što istraživanje piše (test proverava da nijedna nije u models/, exports/ ni simulacija/)
IZLAZNE_PUTANJE = (CSV_REZULTATA, PROGNOZE, BAZA_KOPIJA, SPAJANJE_JSON, IZVESTAJI, MODELI,
                   GRAFICI, ANALIZA_PKL)

for p in (str(KOREN), str(ISTRAZIVANJE)):
    if p not in sys.path:
        sys.path.insert(0, p)

SEEDOVI = (42, 43, 44)


def _sha256(putanja: Path) -> str:
    h = hashlib.sha256()
    with open(putanja, "rb") as f:
        for blok in iter(lambda: f.read(1 << 20), b""):
            h.update(blok)
    return h.hexdigest()


def pripremi_kopiju_baze() -> Path:
    """Pravi kopiju baze projekta u radnom folderu ako je nema; postojeća mora biti ista.

    Kopija sa drugačijim SHA-256 od baze projekta prekida skript: rezultati se tada ne bi
    mogli porediti sa `istrazivanje.csv`.
    """
    if not BAZA_PROJEKTA.exists():
        raise SystemExit(f"Nema baze projekta {BAZA_PROJEKTA}; prvo uvesti podatke.")
    if not BAZA_KOPIJA.exists():
        BAZA_KOPIJA.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(BAZA_PROJEKTA, BAZA_KOPIJA)
        print(f"Napravljena kopija baze: {BAZA_KOPIJA}", flush=True)
    elif _sha256(BAZA_KOPIJA) != _sha256(BAZA_PROJEKTA):
        raise SystemExit(
            f"Kopija baze {BAZA_KOPIJA} se razlikuje od {BAZA_PROJEKTA} (SHA-256). "
            "Obrisati kopiju da bi se napravila nova, ili vratiti bazu projekta."
        )
    return BAZA_KOPIJA


def izvestaj(ime: str) -> Path:
    """Putanja generisanog izveštaja u `docs/izvestaj/istrazivanje/` (folder se pravi)."""
    IZVESTAJI.mkdir(parents=True, exist_ok=True)
    return IZVESTAJI / ime


def otvori():
    """Otvara KOPIJU baze (radni folder `istrazivanje/radni/`); zatvara pozivalac."""
    pripremi_kopiju_baze()
    from services import putanje

    return putanje.otvori(RADNI)
