"""Uvoz i čišćenje CSV fajlova potrošnje i meteo podataka (faza 2).

Odluke: 2 (pomeranje sata), 3 (čišćenje), 5 (zamena pri ponovnom uvozu), 10 (meteo kolone),
12 (oznaka sata), 21 (šema i dnevnik), 26 (neispravan fajl), 29 (`pregled_baze`), 33, 34 i 37.
Izvor je putanja ili fajl-objekat sa atributom `.name` (Streamlit `UploadedFile`).

Tok oba uvoza je isti: prvo se svi izvori pročitaju i provere (zaglavlje, kolone, format
vremena), pa se obrade; tek kad su svi ispravni, rezultat se upisuje u bazu, a zatim dnevnik.
Neispravan fajl zato odbija ceo uvoz i ne ostavlja ništa u bazi (odluka 26).
"""

from __future__ import annotations

import io
import warnings
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
import pandas as pd

from data_access import repozitorijum
from services.konfiguracija import (
    FIZICKE_GRANICE,
    MAKS_RUPA_ZA_INTERPOLACIJU,
    METEO_BEZ_POPUNJAVANJA,
    METEO_KOLONE,
    MIN_TACAKA_PO_SATU,
    NIZ_ISTIH_VREDNOSTI,
    OKOLINA_TACAKA,
    PRAG_ODSTUPANJA,
)
from services.tipovi import IzvestajUvoza, NevazeciZahtev

if TYPE_CHECKING:
    import sqlite3

# Izvorni formati (videti „Nalazi“ u planu i izveštaj profilisanja)
KOLONA_VREMENA_POTROSNJE = "Time Stamp"
KOLONA_POTROSNJE = "Load"
FORMAT_POTROSNJE = "%m/%d/%Y %H:%M:%S"
KOLONA_VREMENA_METEO = "datetime"

# Meteo oznake: ponoć samo kao datum (`01-13-18`), ostali sati `M/D/YY H:MM` (`1/13/18 7:00`).
# Godina sa četiri cifre i sekunde se takođe prihvataju, za slučaj da fajl za odbranu odstupa.
_FORMATI_METEO = (
    (r"\d{1,2}-\d{1,2}-\d{2}", "%m-%d-%y"),
    (r"\d{1,2}-\d{1,2}-\d{4}", "%m-%d-%Y"),
    (r"\d{1,2}/\d{1,2}/\d{2} \d{1,2}:\d{2}", "%m/%d/%y %H:%M"),
    (r"\d{1,2}/\d{1,2}/\d{4} \d{1,2}:\d{2}", "%m/%d/%Y %H:%M"),
    (r"\d{1,2}/\d{1,2}/\d{2} \d{1,2}:\d{2}:\d{2}", "%m/%d/%y %H:%M:%S"),
    (r"\d{1,2}/\d{1,2}/\d{4} \d{1,2}:\d{2}:\d{2}", "%m/%d/%Y %H:%M:%S"),
)

# Kolone koje se kod duplikata ne uprosečavaju, već uzimaju prvu vrednost (odluka 10)
_METEO_PRVA_VREDNOST = ("winddir", "conditions")
_METEO_TEKST = ("conditions",)


# --- čitanje izvora ------------------------------------------------------------


def _ime(izvor) -> str:
    """Naziv fajla za poruke i dnevnik (bez foldera)."""
    if isinstance(izvor, (str, Path)):
        return Path(izvor).name
    return Path(str(getattr(izvor, "name", "?"))).name


def _procitaj_csv(izvor) -> pd.DataFrame:
    """Čita CSV izvor kao tekst (sve kolone `str`, prazna ćelija je NaN).

    Prihvata putanju ili fajl-objekat; BOM na početku se uklanja. Fajl koji ne može da se
    pročita kao CSV odbija se kao `NevazeciZahtev` (odluka 26).
    """
    ime = _ime(izvor)
    try:
        if isinstance(izvor, (str, Path)):
            sadrzaj = Path(izvor).read_bytes()
        elif hasattr(izvor, "getvalue"):
            sadrzaj = izvor.getvalue()
        else:
            if hasattr(izvor, "seek"):
                izvor.seek(0)
            sadrzaj = izvor.read()
    except OSError as e:
        raise NevazeciZahtev(f"Fajl „{ime}“ nije moguće otvoriti.") from e
    try:
        tekst = sadrzaj.decode("utf-8-sig") if isinstance(sadrzaj, bytes) else str(sadrzaj)
    except UnicodeDecodeError as e:
        raise NevazeciZahtev(f"Fajl „{ime}“ nije tekstualni CSV fajl.") from e
    try:
        df = pd.read_csv(io.StringIO(tekst), dtype=str)
    except (pd.errors.ParserError, pd.errors.EmptyDataError) as e:
        raise NevazeciZahtev(f"Fajl „{ime}“ nije moguće pročitati kao CSV fajl.") from e
    df.columns = [str(k).strip() for k in df.columns]
    if df.empty:
        raise NevazeciZahtev(f"Fajl „{ime}“ nema nijedan red podataka.")
    return df


def _greska_oznake(ime: str, oznake: pd.Series, lose: pd.Series, ocekivano: str) -> NevazeciZahtev:
    """Poruka o prvoj neispravnoj vremenskoj oznaci (red se broji kao u fajlu, sa zaglavljem)."""
    i = int(np.flatnonzero(lose.to_numpy())[0])
    oznaka = oznake.iloc[i]
    oznaka = "" if pd.isna(oznaka) else str(oznaka)
    return NevazeciZahtev(
        f"Fajl „{ime}“ ima neispravnu vremensku oznaku „{oznaka}“ u redu {i + 2}; "
        f"očekivani format je {ocekivano}."
    )


# --- zajednička obrada ---------------------------------------------------------


def _nizovi(maska: np.ndarray) -> list[tuple[int, int]]:
    """(početak, dužina) svakog niza uzastopnih True vrednosti."""
    d = np.diff(np.concatenate([[0], np.asarray(maska, dtype=np.int8), [0]]))
    poceci = np.flatnonzero(d == 1)
    krajevi = np.flatnonzero(d == -1)
    return [(int(p), int(k - p)) for p, k in zip(poceci, krajevi)]


def _interpoliraj_kratke_rupe(s: pd.Series) -> tuple[pd.Series, np.ndarray]:
    """Linearno popunjava unutrašnje rupe do `MAKS_RUPA_ZA_INTERPOLACIJU` uzastopnih vrednosti.

    Duže rupe i rupe na početku ili kraju serije ostaju prazne (odluka 3). Dužina rupe se
    određuje pre interpolacije, jer `interpolate(limit=…)` popunjava i početak duže rupe.
    Vraća novu seriju i masku popunjenih mesta. Serija mora imati pravilan satni indeks.
    """
    prazno = s.isna().to_numpy()
    n = len(s)
    popuni = np.zeros(n, dtype=bool)
    for pocetak, duzina in _nizovi(prazno):
        unutrasnja = pocetak > 0 and pocetak + duzina < n
        if unutrasnja and duzina <= MAKS_RUPA_ZA_INTERPOLACIJU:
            popuni[pocetak:pocetak + duzina] = True
    if not popuni.any():
        return s, popuni
    interpolirano = s.interpolate(method="linear", limit_area="inside")
    return s.where(~popuni, interpolirano), popuni


def _pun_satni_opseg(od: pd.Timestamp, do: pd.Timestamp) -> pd.DatetimeIndex:
    return pd.date_range(od, do, freq="h", name="vreme")


# --- potrošnja -----------------------------------------------------------------


@dataclass
class _FajlPotrosnje:
    ime: str
    vreme: pd.Series        # parsirane oznake, redom iz fajla
    vrednost: np.ndarray    # brojevi (prazno i neparsirano = NaN)


def _ucitaj_fajl_potrosnje(izvor) -> _FajlPotrosnje:
    """Čita i proverava jedan dnevni fajl potrošnje (zaglavlje i format vremena)."""
    ime = _ime(izvor)
    df = _procitaj_csv(izvor)
    if KOLONA_VREMENA_POTROSNJE not in df.columns or KOLONA_POTROSNJE not in df.columns:
        raise NevazeciZahtev(
            f"Fajl „{ime}“ nije fajl potrošnje: očekivane su kolone "
            f"„{KOLONA_VREMENA_POTROSNJE}“ i „{KOLONA_POTROSNJE}“."
        )
    oznake = df[KOLONA_VREMENA_POTROSNJE]
    vreme = pd.to_datetime(oznake.str.strip(), format=FORMAT_POTROSNJE, errors="coerce")
    if vreme.isna().any():
        raise _greska_oznake(ime, oznake, vreme.isna(), "MM/DD/YYYY HH:MM:SS")
    vrednost = pd.to_numeric(df[KOLONA_POTROSNJE].str.strip(), errors="coerce").to_numpy(float)
    return _FajlPotrosnje(ime, vreme.reset_index(drop=True), vrednost)


def _nevazece_tacke(v: np.ndarray) -> np.ndarray:
    """Maska nevažećih 5-minutnih tačaka po pravilima odluke 3.

    Tačke su redom kao u fajlovima (bez sortiranja po oznaci, videti „Zamku“ u fazi 2).
    - prazna ili ≤ 0;
    - odstupa više od `PRAG_ODSTUPANJA` od medijane suseda u okolini ±`OKOLINA_TACAKA`;
      medijana ne uključuje samu tačku i koristi samo susede koji nisu prazni ni ≤ 0;
    - deo niza od `NIZ_ISTIH_VREDNOSTI` ili više istih vrednosti (prazna vrednost prekida niz).
    """
    n = len(v)
    osnovno = ~np.isnan(v) & (v > 0)
    if n == 0:
        return ~osnovno

    k = OKOLINA_TACAKA
    za_medijanu = np.where(osnovno, v, np.nan)
    prosireno = np.concatenate([np.full(k, np.nan), za_medijanu, np.full(k, np.nan)])
    prozori = np.lib.stride_tricks.sliding_window_view(prosireno, 2 * k + 1)
    susedi = np.delete(prozori, k, axis=1)          # bez same tačke
    with warnings.catch_warnings(), np.errstate(all="ignore"):
        warnings.simplefilter("ignore", RuntimeWarning)   # tačka bez ijednog važećeg suseda
        medijana = np.nanmedian(susedi, axis=1)
        odstupanje = np.abs(v - medijana) / medijana
    skok = osnovno & ~np.isnan(odstupanje) & (odstupanje > PRAG_ODSTUPANJA)

    novi_niz = np.ones(n, dtype=bool)
    novi_niz[1:] = ~(v[1:] == v[:-1])                 # NaN != NaN, pa prazno prekida niz
    id_niza = np.cumsum(novi_niz)
    duzina_niza = np.bincount(id_niza)[id_niza]
    zaglavljen = ~np.isnan(v) & (duzina_niza >= NIZ_ISTIH_VREDNOSTI)

    return ~osnovno | skok | zaglavljen


def _opis_dana(dani: list[pd.Timestamp]) -> str:
    """Napomena o danima bez fajla, npr. „uključeni dani bez fajla: 2021-04-01 – 2021-04-07“."""
    delovi, i = [], 0
    while i < len(dani):
        j = i
        while j + 1 < len(dani) and dani[j + 1] - dani[j] == pd.Timedelta(days=1):
            j += 1
        od, do = dani[i].strftime("%Y-%m-%d"), dani[j].strftime("%Y-%m-%d")
        delovi.append(od if i == j else f"{od} – {do}")
        i = j + 1
    if len(dani) == 1:
        return f"uključen dan bez fajla: {delovi[0]}"
    return f"uključeni dani bez fajla: {', '.join(delovi)}"


def _obradi_potrosnju(fajlovi: list[_FajlPotrosnje], vreme_uvoza: pd.Timestamp):
    """Jedna serija od svih fajlova → (satni DataFrame za upis, izveštaji po fajlu)."""
    # Fajlovi idu hronološki, po prvoj oznaci (stabilno), a redovi unutar fajla ostaju
    # redom iz fajla; tako je okolina tačke ista bez obzira na redosled izbora fajlova.
    redosled = sorted(range(len(fajlovi)), key=lambda i: fajlovi[i].vreme.min())
    fajlovi = [fajlovi[i] for i in redosled]

    vreme = pd.concat([f.vreme for f in fajlovi], ignore_index=True)
    v = np.concatenate([f.vrednost for f in fajlovi])
    poreklo = np.concatenate([np.full(len(f.vrednost), i) for i, f in enumerate(fajlovi)])
    nevazeca = _nevazece_tacke(v)

    # Satna vrednost: prosek važećih tačaka sata (oznaka = početak sata, odluka 12);
    # novembarski dupli sat 01:00 time postaje prosek oba bloka (odluka 2).
    sat = vreme.dt.floor("h")
    vazece = pd.Series(np.where(nevazeca, np.nan, v))
    po_satu = vazece.groupby(sat).agg(["mean", "count"])
    satna = po_satu["mean"].where(po_satu["count"] >= MIN_TACAKA_PO_SATU)

    # Pun satni opseg od prvog do poslednjeg dana: svaki dan 00:00–23:00 (odluke 2 i 12).
    dani_tacaka = vreme.dt.normalize()
    prvi_dan, poslednji_dan = dani_tacaka.min(), dani_tacaka.max()
    opseg = _pun_satni_opseg(prvi_dan, poslednji_dan + pd.Timedelta(hours=23))
    satna = satna.reindex(opseg)
    satna, popunjeno = _interpoliraj_kratke_rupe(satna)

    # Dan pripada prvom fajlu koji ima tačke tog dana; dan bez fajla poslednjem
    # prethodnom fajlu (odluka 37).
    svi_dani = pd.date_range(prvi_dan, poslednji_dan, freq="D")
    fajl_dana = pd.Series(np.nan, index=svi_dani)
    for i, f in enumerate(fajlovi):
        for d in f.vreme.dt.normalize().unique():
            if pd.isna(fajl_dana[d]):
                fajl_dana[d] = i
    bez_fajla = fajl_dana.index[fajl_dana.isna()]
    fajl_dana = fajl_dana.ffill().astype(int)
    fajl_sata = fajl_dana.reindex(opseg.normalize()).to_numpy()

    prazno = satna.isna().to_numpy()
    odbaceno_po_fajlu = np.bincount(poreklo, weights=nevazeca, minlength=len(fajlovi))
    izvestaji = []
    for i, f in enumerate(fajlovi):
        sati_fajla = fajl_sata == i
        sati = opseg[sati_fajla]
        dani = [d for d in bez_fajla if fajl_dana[d] == i]
        izvestaji.append(IzvestajUvoza(
            fajl=f.ime,
            vrsta="potrosnja",
            vreme_uvoza=vreme_uvoza,
            od=sati.min() if len(sati) else None,
            do=sati.max() if len(sati) else None,
            broj_uvezenih=int(sati_fajla.sum()),
            broj_odbacenih=int(odbaceno_po_fajlu[i]),
            broj_popunjenih=int((popunjeno & sati_fajla).sum()),
            broj_praznih=int((prazno & sati_fajla).sum()),
            napomena=_opis_dana(dani) if dani else "",
        ))

    df = pd.DataFrame({"vreme": opseg, "opterecenje": satna.to_numpy()})
    return df, izvestaji


# --- meteo ---------------------------------------------------------------------


def _parsiraj_meteo_oznake(oznake: pd.Series) -> pd.Series:
    """Parsira oba formata meteo oznaka; neprepoznata oznaka postaje NaT."""
    tekst = oznake.fillna("").str.strip()
    vreme = pd.Series(pd.NaT, index=oznake.index, dtype="datetime64[ns]")
    for obrazac, fmt in _FORMATI_METEO:
        maska = tekst.str.fullmatch(obrazac) & vreme.isna()
        if maska.any():
            vreme[maska] = pd.to_datetime(tekst[maska], format=fmt, errors="coerce")
    return vreme


def _obradi_meteo_fajl(izvor, vreme_uvoza: pd.Timestamp):
    """Čita, proverava i čisti jedan meteo fajl → (satni DataFrame za upis, izveštaj)."""
    ime = _ime(izvor)
    df = _procitaj_csv(izvor)
    if KOLONA_VREMENA_METEO not in df.columns:
        raise NevazeciZahtev(
            f"Fajl „{ime}“ nije meteorološki fajl: nedostaje kolona „{KOLONA_VREMENA_METEO}“."
        )
    kolone = [k for k in METEO_KOLONE if k in df.columns]
    preskocene = [k for k in df.columns if k != KOLONA_VREMENA_METEO and k not in METEO_KOLONE]
    if not kolone:
        raise NevazeciZahtev(f"Fajl „{ime}“ nema nijednu poznatu meteorološku kolonu.")

    oznake = df[KOLONA_VREMENA_METEO]
    vreme = _parsiraj_meteo_oznake(oznake)
    if vreme.isna().any():
        raise _greska_oznake(ime, oznake, vreme.isna(), "M/D/YY H:MM ili MM-DD-YY za ponoć")

    # Vrednosti: brojevi uz fizičke granice (odluke 3 i 10), tekst ostaje tekst.
    vrednosti = pd.DataFrame(index=df.index)
    odbaceno = 0
    for k in kolone:
        sirovo = df[k].str.strip().replace("", np.nan)
        if k in _METEO_TEKST:
            vrednosti[k] = sirovo
            continue
        broj = pd.to_numeric(sirovo, errors="coerce")
        granica = FIZICKE_GRANICE.get(k)
        if granica is not None:
            donja, gornja = granica
            if donja is not None:
                broj = broj.mask(broj < donja)
            if gornja is not None:
                broj = broj.mask(broj > gornja)
        odbaceno += int((sirovo.notna() & broj.isna()).sum())
        vrednosti[k] = broj

    # Zaokruživanje na najbliži sat, pa duplikati: brojevi prosek, winddir i conditions prva
    # vrednost (odluke 3 i 10).
    sat = vreme.dt.round("h")
    grupe = vrednosti.groupby(sat.to_numpy())
    satna = pd.DataFrame(index=grupe.size().index)
    for k in kolone:
        satna[k] = grupe[k].first() if k in _METEO_PRVA_VREDNOST else grupe[k].mean()

    # Pun satni opseg od prvog do poslednjeg sata fajla; kratke rupe se interpoliraju.
    opseg = _pun_satni_opseg(satna.index.min(), satna.index.max())
    satna = satna.reindex(opseg)
    popunjeno = 0
    for k in kolone:
        if k in METEO_BEZ_POPUNJAVANJA:
            continue
        satna[k], maska = _interpoliraj_kratke_rupe(satna[k])
        popunjeno += int(maska.sum())
    prazno = int(satna[kolone].isna().to_numpy().sum())

    izvestaj = IzvestajUvoza(
        fajl=ime,
        vrsta="meteo",
        vreme_uvoza=vreme_uvoza,
        od=opseg.min(),
        do=opseg.max(),
        broj_uvezenih=len(opseg),
        broj_odbacenih=odbaceno,
        broj_popunjenih=popunjeno,
        broj_praznih=prazno,
        napomena=f"preskočene kolone: {', '.join(preskocene)}" if preskocene else "",
    )
    satna = satna.reset_index()
    return satna[["vreme", *kolone]], izvestaj


# --- javne funkcije -------------------------------------------------------------


def _vreme_uvoza() -> pd.Timestamp:
    """Jedno vreme za sve fajlove istog uvoza (odluka 34)."""
    return pd.Timestamp.now().floor("s")


def _proveri_izbor(izvori: list) -> None:
    if not izvori:
        raise NevazeciZahtev("Nije izabran nijedan fajl.")


def fajlovi_potrosnje_iz_foldera(folder: Path) -> list[Path]:
    """Vraća sve `*_load.csv` fajlove iz foldera, rekurzivno, sortirano po imenu."""
    return sorted(Path(folder).rglob("*_load.csv"), key=lambda p: (p.name, str(p)))


def uvezi_potrosnju(conn: sqlite3.Connection, izvori: list) -> list[IzvestajUvoza]:
    """Uvozi 5-minutnu potrošnju iz svih izvora kao jednu seriju i upisuje satne vrednosti.

    Čisti nevažeće tačke, svodi na sate, svodi dane promene sata na 24 sata, interpolira
    kratke rupe, a duže ostavlja kao NULL (odluke 2, 3 i 12). Upisuje zamenom (odluke 5 i 33)
    i za svaki fajl jedan red dnevnika (odluke 21, 34 i 37). Neispravan fajl odbija ceo uvoz
    (`NevazeciZahtev`, odluka 26).
    """
    _proveri_izbor(izvori)
    vreme_uvoza = _vreme_uvoza()
    fajlovi = [_ucitaj_fajl_potrosnje(izvor) for izvor in izvori]
    df, izvestaji = _obradi_potrosnju(fajlovi, vreme_uvoza)
    repozitorijum.upisi_potrosnju(conn, df)
    for izvestaj in izvestaji:
        repozitorijum.upisi_dnevnik_uvoza(conn, asdict(izvestaj))
    return izvestaji


def uvezi_meteo(conn: sqlite3.Connection, izvori: list) -> list[IzvestajUvoza]:
    """Uvozi satne meteo podatke; svaki fajl je zasebna serija.

    Parsira oba formata oznaka, zaokružuje na sat, uprosečava duplikate, primenjuje fizičke
    granice, preskače kolone van šeme i interpolira kratke rupe (odluke 2, 3, 10 i 12).
    Upisuje zamenom (odluke 5, 21 i 33) i za svaki fajl jedan red dnevnika. Neispravan fajl
    odbija ceo uvoz (`NevazeciZahtev`, odluka 26).
    """
    _proveri_izbor(izvori)
    vreme_uvoza = _vreme_uvoza()
    rezultati = [_obradi_meteo_fajl(izvor, vreme_uvoza) for izvor in izvori]
    for df, _ in rezultati:
        repozitorijum.upisi_meteo(conn, df)
    for _, izvestaj in rezultati:
        repozitorijum.upisi_dnevnik_uvoza(conn, asdict(izvestaj))
    return [izvestaj for _, izvestaj in rezultati]


def dnevnik_uvoza(conn: sqlite3.Connection) -> pd.DataFrame:
    """Vraća dnevnik uvoza za prikaz u kartici „Uvoz“ (odluke 5 i 21)."""
    return repozitorijum.citaj_dnevnik_uvoza(conn)


def pregled_baze(conn: sqlite3.Connection) -> dict:
    """Opseg podataka u bazi za karticu „Uvoz“ i podrazumevane datume treninga (odluka 29).

    Vraća `{'potrosnja_od', 'potrosnja_do', 'meteo_od', 'meteo_do'}` (`pd.Timestamp` ili `None`):
    potrošnja samo sati sa vrednošću, meteo svi redovi (odluka 11).
    """
    potrosnja_od, potrosnja_do = repozitorijum.opseg_potrosnje(conn)
    meteo_od, meteo_do = repozitorijum.opseg_meteo(conn)
    return {
        "potrosnja_od": potrosnja_od,
        "potrosnja_do": potrosnja_do,
        "meteo_od": meteo_od,
        "meteo_do": meteo_do,
    }
