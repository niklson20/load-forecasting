"""Popunjavanje obrasca za odbranu (faza 8; odluke 8, 12, 17 i 27).

Obrazac (`forecast_template.csv`) ima kolone `DateTime,Load`. Popunjava se samo kolona `Load`,
najnovijom prognozom iz baze za svaki sat (odluke 5 i 9). Sve ostalo ostaje kao u obrascu:
`DateTime` niske (čitaju se kao tekst, pa se ne preformatiraju), redosled i broj redova, BOM
i kraj reda. Ako obrazac sat označava krajem (`01:00` … `24:00`, odnosno do sledećeg dana
`00:00`), oznaka se pomera za jedan sat unazad samo pri spajanju sa prognozom (odluka 12).
"""

from __future__ import annotations

import csv
import io
import math
import os
import re
import tempfile
import warnings
from pathlib import Path
from typing import TYPE_CHECKING

import pandas as pd

from data_access import repozitorijum
from services.konfiguracija import KOLONE_OBRASCA
from services.putanje import folder_izvoza
from services.tipovi import NevazeciZahtev, PrognozaOdbijena

if TYPE_CHECKING:
    import sqlite3

_BOM = "﻿"
_NIJE_POPUNJEN = "Obrazac nije popunjen: "

# Oznaka „24:00“ (kraj poslednjeg sata dana), npr. `8/31/2021 24:00` ili `2021-08-31 24:00:00`
_OZNAKA_24 = re.compile(r"(?<!\d)24:00(?::00)?(?!\d)")

# Znakovi koji ne smeju biti u nazivu fajla (Windows)
_ZABRANJENI_ZNAKOVI = set('<>:"/\\|?*')


def _tekst_sata(t: pd.Timestamp) -> str:
    """Sat za poruku korisniku, npr. '31. 8. 2021. 00:00' (isto kao u prognozi)."""
    return f"{t.day}. {t.month}. {t.year}. {t:%H:%M}"


# --- naziv izlaza --------------------------------------------------------------------


def _proveri_naziv(naziv_izlaza) -> str:
    """Naziv izlaznog fajla koji unosi korisnik (odluka 27): samo ime fajla, sa `.csv`."""
    naziv = "" if naziv_izlaza is None else str(naziv_izlaza).strip()
    if not naziv:
        raise NevazeciZahtev("Upišite naziv izlaznog fajla, npr. Prezime_Ime_BrojIndeksa.csv.")
    if not naziv.lower().endswith(".csv") or len(naziv) == len(".csv"):
        raise NevazeciZahtev(f"Naziv izlaznog fajla „{naziv}“ mora da se završava na .csv.")
    zabranjeni = sorted(_ZABRANJENI_ZNAKOVI & set(naziv))
    if zabranjeni or naziv.startswith("."):
        raise NevazeciZahtev(
            f"Naziv izlaznog fajla „{naziv}“ nije ispravan: upišite samo ime fajla, bez "
            f"foldera i bez znakova {' '.join(sorted(_ZABRANJENI_ZNAKOVI))}."
        )
    return naziv


# --- čitanje obrasca -----------------------------------------------------------------


def _ime(obrazac) -> str:
    if isinstance(obrazac, (str, Path)):
        return Path(obrazac).name
    return Path(str(getattr(obrazac, "name", "obrazac"))).name


def _bajtovi(obrazac) -> bytes:
    """Sadržaj obrasca: putanja ili fajl-objekat (Streamlit `UploadedFile`)."""
    ime = _ime(obrazac)
    try:
        if isinstance(obrazac, (str, Path)):
            return Path(obrazac).read_bytes()
        if hasattr(obrazac, "getvalue"):
            sadrzaj = obrazac.getvalue()
        else:
            if hasattr(obrazac, "seek"):
                obrazac.seek(0)
            sadrzaj = obrazac.read()
    except OSError as e:
        raise NevazeciZahtev(f"Obrazac „{ime}“ nije moguće otvoriti.") from e
    return sadrzaj.encode("utf-8") if isinstance(sadrzaj, str) else bytes(sadrzaj)


def _procitaj_obrazac(obrazac) -> tuple[pd.DataFrame, dict]:
    """Čita obrazac kao tekst (`dtype=str`) i vraća ga uz zapis formata fajla.

    Format: `{'ime', 'bom', 'kraj_reda', 'zavrsni_red'}`; popunjeni fajl ga zadržava.
    """
    if obrazac is None:
        raise NevazeciZahtev("Izaberite obrazac (forecast_template.csv).")
    ime = _ime(obrazac)
    sadrzaj = _bajtovi(obrazac)
    try:
        tekst = sadrzaj.decode("utf-8")
    except UnicodeDecodeError as e:
        raise NevazeciZahtev(f"Obrazac „{ime}“ nije tekstualni CSV fajl.") from e
    bom = tekst.startswith(_BOM)
    if bom:
        tekst = tekst[len(_BOM):]
    format_fajla = {
        "ime": ime,
        "bom": bom,
        "kraj_reda": "\r\n" if "\r\n" in tekst else "\n",
        "zavrsni_red": tekst.endswith("\n"),
    }

    try:
        df = pd.read_csv(io.StringIO(tekst), dtype=str, keep_default_na=False)
    except (pd.errors.ParserError, pd.errors.EmptyDataError) as e:
        raise NevazeciZahtev(f"Obrazac „{ime}“ nije moguće pročitati kao CSV fajl.") from e
    kolone = [str(k).strip() for k in df.columns]
    if kolone != list(KOLONE_OBRASCA):
        raise NevazeciZahtev(
            f"Obrazac „{ime}“ mora imati kolone {','.join(KOLONE_OBRASCA)}; "
            f"ima {','.join(kolone)}."
        )
    df.columns = list(KOLONE_OBRASCA)
    if df.empty:
        raise NevazeciZahtev(f"Obrazac „{ime}“ nema nijedan red.")
    return df, format_fajla


# --- oznake sati -----------------------------------------------------------------------


def _uzastopni_sati(t: pd.DatetimeIndex) -> bool:
    return len(t) == 1 or bool((t[1:] - t[:-1] == pd.Timedelta(hours=1)).all())


def _parsiraj_oznake(oznake: pd.Series, ime: str) -> tuple[pd.DatetimeIndex, bool]:
    """Sati obrasca kao `Timestamp` i da li obrazac sat označava krajem (odluka 12).

    Format zapisa nije unapred poznat, pa se probaju ISO zapis, pa mesec ispred dana, pa dan
    ispred meseca. Prednost ima tumačenje u kome su oznake uzastopni sati (tako se razrešava
    npr. `01.09.2021`). Oznaka `24:00` je kraj dana: tumači se kao `00:00` sledećeg dana.

    Obrazac označava sat krajem ako ima oznaku `24:00` ili ako počinje u `01:00` i završava se
    u `00:00`; tada se vraćaju sati pomereni za jedan sat unazad (početak sata), kao u bazi.
    """
    tekst = oznake.str.strip()
    je_24 = tekst.str.contains(_OZNAKA_24).to_numpy()
    za_parsiranje = tekst.str.replace(_OZNAKA_24, "00:00", regex=True)

    nacini = (
        {"format": "ISO8601"},
        {"format": "mixed", "dayfirst": False},
        {"format": "mixed", "dayfirst": True},
    )
    ispravni = []
    for nacin in nacini:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            try:
                t = pd.to_datetime(za_parsiranje, errors="coerce", **nacin)
            except (ValueError, TypeError, OverflowError):
                continue
        if t.isna().any():
            continue
        t = pd.DatetimeIndex(t)
        if t.tz is not None:
            continue
        t = t + pd.to_timedelta(je_24.astype(int), unit="D")
        if (t != t.floor("h")).any() or t.has_duplicates:
            continue
        ispravni.append(t)
        if _uzastopni_sati(t):
            break

    if not ispravni:
        raise NevazeciZahtev(
            f"Obrazac „{ime}“ ima oznake DateTime koje nisu prepoznate kao različiti puni sati "
            f"(npr. „{oznake.iloc[0]}“)."
        )
    sati = next((t for t in ispravni if _uzastopni_sati(t)), ispravni[0])

    oznacen_krajem = bool(je_24.any()) or (
        len(sati) > 1 and sati[0].hour == 1 and sati[-1].hour == 0
    )
    if oznacen_krajem:
        sati = sati - pd.Timedelta(hours=1)
    return pd.DatetimeIndex(sati, name="vreme"), oznacen_krajem


# --- pisanje -----------------------------------------------------------------------------


def _tekst_vrednosti(x: float) -> str:
    """Vrednost `Load` sa decimalnom tačkom, punom preciznošću (kao automatski izvoz)."""
    return repr(float(x))


def _sadrzaj_izlaza(izlaz: pd.DataFrame, format_fajla: dict) -> bytes:
    """Bajtovi popunjenog obrasca: zaglavlje `DateTime,Load`, BOM i kraj reda kao u obrascu."""
    bafer = io.StringIO()
    pisac = csv.writer(bafer, lineterminator=format_fajla["kraj_reda"],
                       quoting=csv.QUOTE_MINIMAL)
    pisac.writerow(KOLONE_OBRASCA)
    for oznaka, vrednost in zip(izlaz[KOLONE_OBRASCA[0]], izlaz[KOLONE_OBRASCA[1]]):
        pisac.writerow([oznaka, _tekst_vrednosti(vrednost)])
    tekst = bafer.getvalue()
    if not format_fajla["zavrsni_red"]:
        tekst = tekst[: -len(format_fajla["kraj_reda"])]
    if format_fajla["bom"]:
        tekst = _BOM + tekst
    return tekst.encode("utf-8")


def _proveri_izlaz(sadrzaj: bytes, obrazac: pd.DataFrame, izlaz: pd.DataFrame) -> None:
    """Pre upisa: izlaz ima format obrasca (zadatak, odluka 8). Neuspeh je greška u programu."""
    procitano = pd.read_csv(io.BytesIO(sadrzaj), dtype=str, keep_default_na=False,
                            encoding="utf-8-sig")
    greske = []
    if list(procitano.columns) != list(KOLONE_OBRASCA):
        greske.append(f"kolone {list(procitano.columns)}")
    if len(procitano) != len(obrazac):
        greske.append(f"{len(procitano)} redova umesto {len(obrazac)}")
    elif not procitano[KOLONE_OBRASCA[0]].equals(obrazac[KOLONE_OBRASCA[0]]):
        greske.append("oznake DateTime nisu iste kao u obrascu")
    else:
        load = procitano[KOLONE_OBRASCA[1]]
        if (load.str.strip() == "").any() or load.str.contains(",").any():
            greske.append("prazna vrednost Load ili decimalni zarez")
        else:
            brojevi = pd.to_numeric(load, errors="coerce")
            if brojevi.isna().any() or not all(math.isfinite(v) for v in brojevi):
                greske.append("vrednost Load nije konačan broj")
            elif not (brojevi.to_numpy() == izlaz[KOLONE_OBRASCA[1]].to_numpy()).all():
                greske.append("vrednosti Load nisu iste kao prognoza")
    if greske:
        raise ValueError("Popunjeni obrazac nema format obrasca: " + "; ".join(greske) + ".")


def _upisi(putanja: Path, sadrzaj: bytes) -> None:
    """Upisuje fajl u celosti ili nikako (privremeni fajl u istom folderu, pa zamena)."""
    putanja.parent.mkdir(parents=True, exist_ok=True)
    fd, privremeni = tempfile.mkstemp(dir=putanja.parent, prefix=".obrazac_", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(sadrzaj)
        os.replace(privremeni, putanja)
    except BaseException:
        Path(privremeni).unlink(missing_ok=True)
        raise


# --- javna funkcija ----------------------------------------------------------------------


def popuni_obrazac(
    conn: sqlite3.Connection, radni_folder: Path, obrazac, naziv_izlaza: str
) -> tuple[pd.DataFrame, Path]:
    """Popunjava kolonu `Load` obrasca najnovijom prognozom i snima ga u `exports/`.

    `obrazac` je putanja ili fajl-objekat. Kolone, redosled i `DateTime` niske ostaju iste kao
    u obrascu; ako obrazac sat označava krajem, pomera se samo pri spajanju (odluka 12).
    `naziv_izlaza` unosi korisnik i mora da se završava na `.csv` (odluka 27). Vraća popunjeni
    obrazac i putanju fajla.

    - Za svaki red uzima se prognoza iz najnovijeg pokretanja (odluka 5). Ako za neki sat nema
      prognoze, baca `PrognozaOdbijena` i ne pravi fajl.
    - Pogrešan naziv ili obrazac daje `NevazeciZahtev` i ne pravi fajl.
    - Fajl sa istim nazivom u `exports/` se zamenjuje (naziv bira korisnik).
    - Vraćeni `DataFrame` ima kolone `DateTime` (tekst iz obrasca) i `Load` (broj). U
      `attrs['sat_oznacen_krajem']` je da li je primenjeno pomeranje iz odluke 12, a u
      `attrs['csv']` tačni bajtovi upisanog fajla (za dugme za preuzimanje, bez čitanja fajla).
    """
    naziv = _proveri_naziv(naziv_izlaza)
    sablon, format_fajla = _procitaj_obrazac(obrazac)
    sati, oznacen_krajem = _parsiraj_oznake(sablon[KOLONE_OBRASCA[0]], format_fajla["ime"])

    najnovije = repozitorijum.citaj_najnovije_prognoze(conn, sati.min(), sati.max())
    po_satu = najnovije.set_index("vreme")["opterecenje"]
    vrednosti = po_satu.reindex(sati)
    bez = vrednosti.isna().to_numpy()
    if bez.any():
        prvi = sati[bez][0]
        raise PrognozaOdbijena(
            f"{_NIJE_POPUNJEN}za {int(bez.sum())} od {len(sati)} sati obrasca nema prognoze "
            f"(prvi takav sat je {_tekst_sata(prvi)}). Pokrenite prognozu za cijeli period "
            f"obrasca, od {_tekst_sata(sati.min())} do {_tekst_sata(sati.max())}."
        )

    izlaz = pd.DataFrame({
        KOLONE_OBRASCA[0]: sablon[KOLONE_OBRASCA[0]].to_numpy(),
        KOLONE_OBRASCA[1]: vrednosti.to_numpy(dtype=float),
    })
    sadrzaj = _sadrzaj_izlaza(izlaz, format_fajla)
    _proveri_izlaz(sadrzaj, sablon, izlaz)

    putanja = folder_izvoza(radni_folder) / naziv
    _upisi(putanja, sadrzaj)
    izlaz.attrs["sat_oznacen_krajem"] = oznacen_krajem
    izlaz.attrs["csv"] = sadrzaj
    return izlaz, putanja
