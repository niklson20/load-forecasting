"""Pravljenje baze radnog foldera iz foldera `Training/` jednom komandom (faza 12; odluke 24, 56 i 60).

Skript uvozi sve dnevne fajlove potrošnje iz `Training/Load Data` i sve meteo fajlove iz
`Training/Weather Data`, isključivo preko servisa za uvoz (`services.uvoz`), kao kartica „Uvoz“.
Baza zato prolazi isto čišćenje i ima isti dnevnik uvoza kao baza napravljena kroz aplikaciju.

- Ako baza (`data/potrosnja.db`) u ciljnom radnom folderu već postoji, skript ništa ne menja i
  završava se kodom različitim od nule (odluka 60). Sa `--zameni` pravi novu bazu umesto
  postojeće; `models/` i `exports/` ne dira.
- Nova baza se pravi u privremenom folderu pored stare i tek posle uspešnog uvoza zamenjuje
  staru. Ako uvoz ne uspe, postojeća baza ostaje kakva je bila, a nova se ne pravi.
- Ako folder `Training/` ne postoji ili u njemu nema očekivanih foldera i fajlova, skript se
  završava porukom, bez pravljenja baze.

Uvoz kroz karticu „Uvoz“ u aplikaciji ostaje ravnopravan način (odluka 56).

Pokretanje iz korena projekta:

    python alati/pripremi_bazu.py               # baza u korenu projekta, iz Training/
    python alati/pripremi_bazu.py --zameni      # nova baza umesto postojeće
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

KOREN = Path(__file__).resolve().parents[1]
if str(KOREN) not in sys.path:
    sys.path.insert(0, str(KOREN))

from services import uvoz  # noqa: E402
from services.konfiguracija import PODRAZUMEVANI_RADNI_FOLDER  # noqa: E402
from services.putanje import otvori, putanja_baze  # noqa: E402
from services.tipovi import IzvestajUvoza, NevazeciZahtev  # noqa: E402

PODRAZUMEVANI_TRAINING = KOREN / "Training"
FOLDER_POTROSNJE = "Load Data"
FOLDER_METEO = "Weather Data"


class PripremaOdbijena(Exception):
    """Baza nije napravljena; poruka kaže zašto. Ništa u ciljnom folderu nije promenjeno."""


@dataclass
class RezultatPripreme:
    baza: Path
    zamenjena: bool                          # postojala je baza koju je nova zamenila
    izvestaji_potrosnje: list[IzvestajUvoza]
    izvestaji_meteo: list[IzvestajUvoza]
    pregled: dict                            # uvoz.pregled_baze nove baze


def _ulazni_fajlovi(training: Path) -> tuple[list[Path], list[Path]]:
    """Dnevni fajlovi potrošnje i meteo fajlovi iz `training`; bez njih `PripremaOdbijena`."""
    if not training.is_dir():
        raise PripremaOdbijena(
            f"Folder sa podacima za trening ne postoji: {training}. "
            f"Navedite ga opcijom --training."
        )
    folder_potrosnje, folder_meteo = training / FOLDER_POTROSNJE, training / FOLDER_METEO
    nedostaju = [f.name for f in (folder_potrosnje, folder_meteo) if not f.is_dir()]
    if nedostaju:
        raise PripremaOdbijena(
            f"U folderu {training} nema očekivanih foldera: {', '.join(nedostaju)}. "
            f"Očekuju se „{FOLDER_POTROSNJE}“ i „{FOLDER_METEO}“."
        )
    fajlovi_potrosnje = uvoz.fajlovi_potrosnje_iz_foldera(folder_potrosnje)
    if not fajlovi_potrosnje:
        raise PripremaOdbijena(f"U folderu {folder_potrosnje} nema fajlova potrošnje (*_load.csv).")
    fajlovi_meteo = sorted(folder_meteo.glob("*.csv"))
    if not fajlovi_meteo:
        raise PripremaOdbijena(f"U folderu {folder_meteo} nema meteoroloških fajlova (*.csv).")
    return fajlovi_potrosnje, fajlovi_meteo


def pripremi(training: Path = PODRAZUMEVANI_TRAINING, cilj: Path = PODRAZUMEVANI_RADNI_FOLDER,
             zameni: bool = False) -> RezultatPripreme:
    """Pravi `data/potrosnja.db` radnog foldera `cilj` iz foldera `training` (videti opis modula).

    `PripremaOdbijena` ako baza postoji, a `zameni` nije zadato, ako `training` nema očekivane
    foldere i fajlove ili ako servis za uvoz odbije neki fajl. Tada se u `cilj` ništa ne menja.
    """
    training, cilj = Path(training), Path(cilj)
    baza = putanja_baze(cilj)
    postoji = baza.exists()
    if postoji and not zameni:
        raise PripremaOdbijena(
            f"Baza već postoji: {baza}. Ništa nije promenjeno. Za novu bazu umesto postojeće "
            f"pokrenite skript sa opcijom --zameni (briše se samo baza; models/ i exports/ ostaju)."
        )
    fajlovi_potrosnje, fajlovi_meteo = _ulazni_fajlovi(training)

    # nova baza u privremenom radnom folderu pored stare; stara se menja tek posle uspeha
    data_postoji = baza.parent.exists()
    baza.parent.mkdir(parents=True, exist_ok=True)
    privremeni = Path(tempfile.mkdtemp(prefix="nova_baza_", dir=baza.parent))
    try:
        conn = otvori(privremeni)
        try:
            izvestaji_potrosnje = uvoz.uvezi_potrosnju(conn, fajlovi_potrosnje)
            izvestaji_meteo = uvoz.uvezi_meteo(conn, fajlovi_meteo)
            pregled = uvoz.pregled_baze(conn)
        finally:
            conn.close()
        try:
            os.replace(putanja_baze(privremeni), baza)
        except PermissionError as e:
            raise PripremaOdbijena(
                f"Baza {baza} se ne može zameniti, verovatno je otvorena u aplikaciji. "
                f"Zatvorite aplikaciju i pokrenite skript ponovo."
            ) from e
    except NevazeciZahtev as e:
        raise PripremaOdbijena(f"Uvoz nije uspeo, baza nije napravljena: {e}") from e
    finally:
        shutil.rmtree(privremeni, ignore_errors=True)
        if not data_postoji and not baza.exists():
            shutil.rmtree(baza.parent, ignore_errors=True)   # data/ koji je napravio ovaj skript

    return RezultatPripreme(baza, postoji, izvestaji_potrosnje, izvestaji_meteo, pregled)


# --- komandna linija -----------------------------------------------------------------------


def _zbir(izvestaji: list[IzvestajUvoza]) -> tuple[int, int, int, int]:
    return (sum(i.broj_uvezenih for i in izvestaji), sum(i.broj_odbacenih for i in izvestaji),
            sum(i.broj_popunjenih for i in izvestaji), sum(i.broj_praznih for i in izvestaji))


def _ispis(r: RezultatPripreme) -> None:
    p = r.pregled
    print(f"Baza {'zamenjena' if r.zamenjena else 'napravljena'}: {r.baza}")
    upisano, odbaceno, popunjeno, prazno = _zbir(r.izvestaji_potrosnje)
    print(f"Potrošnja — broj fajlova: {len(r.izvestaji_potrosnje)}; upisano sati: {upisano}, "
          f"odbačenih tačaka: {odbaceno}, popunjenih sati: {popunjeno}, praznih sati: {prazno}")
    print(f"  sati sa vrednošću: od {p['potrosnja_od']} do {p['potrosnja_do']}")
    upisano, odbaceno, popunjeno, prazno = _zbir(r.izvestaji_meteo)
    print(f"Meteo — broj fajlova: {len(r.izvestaji_meteo)}; upisano sati: {upisano}, "
          f"odbačenih ćelija: {odbaceno}, popunjenih ćelija: {popunjeno}, praznih ćelija: {prazno}")
    for i in r.izvestaji_meteo:
        print(f"  {i.fajl}: {i.broj_uvezenih} sati, od {i.od} do {i.do}")
    print(f"  u bazi: od {p['meteo_od']} do {p['meteo_do']}")


def _izlaz_utf8() -> None:
    """Ispis u UTF-8 i kada izlaz nije UTF-8 (npr. preusmeren, cp1252)."""
    for tok in (sys.stdout, sys.stderr):
        if hasattr(tok, "reconfigure"):
            tok.reconfigure(encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Pravi bazu radnog foldera (data/potrosnja.db) uvozom svih fajlova iz Training/.")
    parser.add_argument("--training", type=Path, default=PODRAZUMEVANI_TRAINING,
                        help="folder sa 'Load Data' i 'Weather Data' "
                             "(podrazumevano Training/ u korenu projekta)")
    parser.add_argument("--cilj", type=Path, default=PODRAZUMEVANI_RADNI_FOLDER,
                        help="radni folder u kom se pravi data/potrosnja.db "
                             "(podrazumevano koren projekta)")
    parser.add_argument("--zameni", action="store_true",
                        help="ako baza postoji, napravi novu umesto nje "
                             "(briše se samo baza; models/ i exports/ ostaju)")
    args = parser.parse_args(argv)

    try:
        r = pripremi(args.training, args.cilj, zameni=args.zameni)
    except PripremaOdbijena as e:
        print(e, file=sys.stderr)
        return 1
    _ispis(r)
    return 0


if __name__ == "__main__":
    _izlaz_utf8()
    sys.exit(main())
