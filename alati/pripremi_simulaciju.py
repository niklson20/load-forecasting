"""Priprema foldera `simulacija/` za lokalnu simulaciju odbrane (faza 8; odluke 17, 18 i 24).

Simulacija ponavlja tok odbrane nad sedmicom 24–30. 8. 2021, kao da su podaci poznati samo do
23. 8. 2021. Skript:

1. pravi `simulacija/` i briše samo `simulacija/data` i `simulacija/exports` iz prethodne
   simulacije; `simulacija/models/` se ne briše (odluka 18);
2. u simulacionu bazu uvozi potrošnju i meteo podatke do 23. 8. 2021, isključivo preko servisa
   za uvoz (`services.uvoz`), pa i ova baza prolazi isto čišćenje kao glavna (odluka 24).
   Sirovi fajlovi se seku pre uvoza: uvoze se dnevni fajlovi potrošnje do tog dana i redovi
   meteo fajlova čiji je sat (posle zaokruživanja, kao pri uvozu) najkasnije 23. 8. 23:00;
3. pravi `simulacija/Test/weather_sim.csv`: originalne, neočišćene redove meteo fajla za
   24–30. 8. 2021, sa istim zaglavljem, BOM-om i krajem reda (zamena za `weather_test.csv`);
4. pravi `simulacija/Test/forecast_template.csv`: 168 redova `DateTime,Load` sa praznom
   kolonom `Load`. Format stvarnog obrasca nije poznat, pa je `DateTime` `YYYY-MM-DD HH:MM:SS`.

Skript sirove CSV fajlove čita direktno, što je dozvoljeno samo skriptovima u `alati/`
(odluka 24). Glavnu bazu i `models/` u korenu projekta ne dira.

Pokretanje iz korena projekta:

    .venv\\Scripts\\python alati/pripremi_simulaciju.py

Dalji tok (kroz aplikaciju, radni folder `simulacija/`) opisan je u „Predaja“ faze 8.
"""

from __future__ import annotations

import argparse
import io
import shutil
import sys
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

KOREN = Path(__file__).resolve().parents[1]
if str(KOREN) not in sys.path:
    sys.path.insert(0, str(KOREN))

from services import prognoza, uvoz  # noqa: E402
from services.konfiguracija import KOLONE_OBRASCA, PODRAZUMEVANI_RADNI_FOLDER  # noqa: E402
from services.putanje import folder_izvoza, otvori, putanja_baze  # noqa: E402

PODRAZUMEVANI_TRAINING = KOREN / "Training"
PODRAZUMEVANI_CILJ = KOREN / "simulacija"

KRAJ_PODATAKA = date(2021, 8, 23)       # poslednji dan podataka u simulacionoj bazi
BROJ_DANA = 7                           # „sedmica odbrane“ 24–30. 8. 2021 (odluka 17)

FOLDER_TEST = "Test"
NAZIV_METEO = "weather_sim.csv"
NAZIV_OBRASCA = "forecast_template.csv"
FORMAT_OBRASCA = "%Y-%m-%d %H:%M:%S"

_BOM = b"\xef\xbb\xbf"


@dataclass
class RezultatPripreme:
    cilj: Path
    izvestaji_potrosnje: list
    izvestaji_meteo: list
    meteo_sim: Path
    obrazac: Path
    sati_meteo_sim: int
    pregled: dict
    podrazumevani_pocetak: date | None


# --- sečenje sirovih fajlova -------------------------------------------------------------


def _dan_fajla_potrosnje(putanja: Path) -> date:
    """Dan iz naziva dnevnog fajla, npr. `20210823_load.csv` → 23. 8. 2021."""
    return pd.Timestamp(putanja.name.split("_")[0]).date()


@dataclass
class _IsecenMeteo:
    do_kraja: bytes          # deo za bazu; b"" ako nema nijednog reda
    sedmica: bytes           # deo sedmice; b"" ako nema nijednog reda
    ceo_fajl: bool           # svi redovi su u delu za bazu
    sati_sedmice: int        # broj različitih sati u delu sedmice


def _iseci_meteo(putanja: Path, kraj_podataka: date,
                 sedmica_od: pd.Timestamp, sedmica_do: pd.Timestamp) -> _IsecenMeteo:
    """Deli redove meteo fajla na deo za bazu (do `kraj_podataka` 23:00) i deo sedmice.

    Redovi ostaju bajt-za-bajt isti, a BOM i zaglavlje idu u oba dela. Sat reda određuje se
    istim parsiranjem i zaokruživanjem na sat kao pri uvozu (odluke 3 i 12).
    """
    sadrzaj = putanja.read_bytes()
    bom = sadrzaj.startswith(_BOM)
    linije = sadrzaj[len(_BOM) if bom else 0:].splitlines(keepends=True)
    zaglavlje, redovi = linije[0], [r for r in linije[1:] if r.strip()]
    kraj_reda = zaglavlje[len(zaglavlje.rstrip(b"\r\n")):] or b"\n"
    if redovi and not redovi[-1].endswith((b"\n", b"\r")):
        redovi[-1] += kraj_reda          # poslednji red fajla bez kraja reda

    oznake = pd.Series([r.decode("utf-8").split(",", 1)[0] for r in redovi], dtype=object)
    vreme = uvoz._parsiraj_meteo_oznake(oznake)
    if vreme.isna().any():
        los = oznake[vreme.isna()].iloc[0]
        raise ValueError(f"{putanja.name}: neprepoznata vremenska oznaka „{los}“.")
    sat = vreme.dt.round("h")

    granica = pd.Timestamp(kraj_podataka) + pd.Timedelta(hours=23)
    do_kraja = (sat <= granica).to_numpy()
    sedmica = ((sat >= sedmica_od) & (sat <= sedmica_do)).to_numpy()
    pocetak = (_BOM if bom else b"") + zaglavlje

    def _deo(maska) -> bytes:
        izabrani = [r for r, m in zip(redovi, maska) if m]
        return pocetak + b"".join(izabrani) if izabrani else b""

    return _IsecenMeteo(
        do_kraja=_deo(do_kraja),
        sedmica=_deo(sedmica),
        ceo_fajl=bool(do_kraja.all()),
        sati_sedmice=int(sat[sedmica].nunique()),
    )


def _izvor(sadrzaj: bytes, ime: str) -> io.BytesIO:
    """Isečeni fajl kao fajl-objekat sa nazivom, kakav prima servis za uvoz."""
    f = io.BytesIO(sadrzaj)
    f.name = ime
    return f


def _sadrzaj_obrasca(sedmica_od: pd.Timestamp, broj_sati: int) -> bytes:
    sati = pd.date_range(sedmica_od, periods=broj_sati, freq="h")
    linije = [",".join(KOLONE_OBRASCA)] + [f"{t.strftime(FORMAT_OBRASCA)}," for t in sati]
    return ("\n".join(linije) + "\n").encode("utf-8")


# --- priprema ------------------------------------------------------------------------------


def pripremi(folder_potrosnje: Path, folder_meteo: Path, cilj: Path,
             kraj_podataka: date = KRAJ_PODATAKA, broj_dana: int = BROJ_DANA) -> RezultatPripreme:
    """Pravi radni folder simulacije `cilj` (videti opis modula)."""
    folder_potrosnje, folder_meteo, cilj = Path(folder_potrosnje), Path(folder_meteo), Path(cilj)
    if cilj.resolve() == PODRAZUMEVANI_RADNI_FOLDER.resolve():
        # brisanje data/ i exports/ bi obrisalo glavnu bazu (odluka 17)
        raise ValueError("Radni folder simulacije ne sme biti glavni radni folder projekta.")
    sedmica_od = pd.Timestamp(kraj_podataka + timedelta(days=1))
    sedmica_do = sedmica_od + pd.Timedelta(days=broj_dana) - pd.Timedelta(hours=1)

    # sve provere i sečenje pre brisanja stare simulacije
    fajlovi_potrosnje = [p for p in uvoz.fajlovi_potrosnje_iz_foldera(folder_potrosnje)
                         if _dan_fajla_potrosnje(p) <= kraj_podataka]
    if not fajlovi_potrosnje:
        raise ValueError(f"U folderu {folder_potrosnje} nema fajlova potrošnje do {kraj_podataka}.")
    fajlovi_meteo = sorted(Path(folder_meteo).glob("*.csv"))
    if not fajlovi_meteo:
        raise ValueError(f"U folderu {folder_meteo} nema meteoroloških fajlova.")

    izvori_meteo = []
    delovi_sedmice = []
    for putanja in fajlovi_meteo:
        isecen = _iseci_meteo(putanja, kraj_podataka, sedmica_od, sedmica_do)
        if isecen.ceo_fajl:
            izvori_meteo.append(putanja)
        elif isecen.do_kraja:
            izvori_meteo.append(_izvor(isecen.do_kraja,
                                       f"{putanja.stem}_do_{kraj_podataka:%Y-%m-%d}.csv"))
        if isecen.sedmica:
            delovi_sedmice.append((putanja, isecen))
    if len(delovi_sedmice) != 1:
        raise ValueError(
            f"Redovi za {sedmica_od:%Y-%m-%d} – {sedmica_do:%Y-%m-%d} treba da budu u tačno "
            f"jednom meteorološkom fajlu; nađeno: {[p.name for p, _ in delovi_sedmice]}."
        )
    meteo_sim_isecen = delovi_sedmice[0][1]

    # stara simulacija: brišu se samo baza i izvozi; models/ ostaje (odluka 18)
    cilj.mkdir(parents=True, exist_ok=True)
    for folder in (putanja_baze(cilj).parent, folder_izvoza(cilj)):
        if folder.exists():
            shutil.rmtree(folder)

    conn = otvori(cilj)
    try:
        izvestaji_potrosnje = uvoz.uvezi_potrosnju(conn, fajlovi_potrosnje)
        izvestaji_meteo = uvoz.uvezi_meteo(conn, izvori_meteo)
        pregled = uvoz.pregled_baze(conn)
        pocetak = prognoza.podrazumevani_pocetak(conn)
    finally:
        conn.close()

    test = cilj / FOLDER_TEST
    test.mkdir(parents=True, exist_ok=True)
    meteo_sim = test / NAZIV_METEO
    meteo_sim.write_bytes(meteo_sim_isecen.sedmica)
    broj_sati = int((sedmica_do - sedmica_od) / pd.Timedelta(hours=1)) + 1
    obrazac = test / NAZIV_OBRASCA
    obrazac.write_bytes(_sadrzaj_obrasca(sedmica_od, broj_sati))

    return RezultatPripreme(
        cilj=cilj,
        izvestaji_potrosnje=izvestaji_potrosnje,
        izvestaji_meteo=izvestaji_meteo,
        meteo_sim=meteo_sim,
        obrazac=obrazac,
        sati_meteo_sim=meteo_sim_isecen.sati_sedmice,
        pregled=pregled,
        podrazumevani_pocetak=pocetak,
    )


# --- komandna linija -----------------------------------------------------------------------


def _ispis(r: RezultatPripreme) -> None:
    potrosnja = r.izvestaji_potrosnje
    print(f"Radni folder simulacije: {r.cilj}")
    print(f"Potrošnja: {len(potrosnja)} fajlova, "
          f"{sum(i.broj_uvezenih for i in potrosnja)} sati, "
          f"od {r.pregled['potrosnja_od']} do {r.pregled['potrosnja_do']}")
    for i in r.izvestaji_meteo:
        print(f"Meteo: {i.fajl}: {i.broj_uvezenih} sati, od {i.od} do {i.do}")
    print(f"Meteo u bazi: od {r.pregled['meteo_od']} do {r.pregled['meteo_do']}")
    print(f"{r.meteo_sim} ({r.sati_meteo_sim} sati)")
    print(f"{r.obrazac}")
    print(f"Podrazumevani početak prognoze: {r.podrazumevani_pocetak}")


def _izlaz_utf8() -> None:
    """Ispis u UTF-8 i kada izlaz nije UTF-8 (npr. preusmeren, cp1252)."""
    for tok in (sys.stdout, sys.stderr):
        if hasattr(tok, "reconfigure"):
            tok.reconfigure(encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Priprema foldera simulacija/ za simulaciju odbrane (faza 8).")
    parser.add_argument("--training", type=Path, default=PODRAZUMEVANI_TRAINING,
                        help="folder sa 'Load Data' i 'Weather Data' "
                             "(podrazumevano Training/ u korenu)")
    parser.add_argument("--cilj", type=Path, default=PODRAZUMEVANI_CILJ,
                        help="radni folder simulacije (podrazumevano simulacija/ u korenu)")
    args = parser.parse_args(argv)

    r = pripremi(args.training / "Load Data", args.training / "Weather Data", args.cilj)
    _ispis(r)
    return 0


if __name__ == "__main__":
    _izlaz_utf8()
    sys.exit(main())
