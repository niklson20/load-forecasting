"""Profilisanje sirovih CSV fajlova potrošnje i vremena (faza 1).

Skript čita `Training/Load Data` i `Training/Weather Data` direktno, što je dozvoljeno samo
skriptovima u `alati/` (odluke 23 i 24). Ne koristi `services/` ni bazu i ništa ne menja u
podacima; rezultat je izveštaj u Markdown-u, `docs/izvestaj/profilisanje.md`.

Pokretanje iz korena projekta:

    .venv\\Scripts\\python alati/profilisanje.py

Izveštaj ne sadrži vreme pokretanja ni slučajne vrednosti, pa ponovno pokretanje daje isti fajl.

Pragovi iz odluke 3 su ovde ponovljeni kao lokalne konstante, jer faza 1 ne koristi servisni sloj;
vrednosti su iste kao u `services/konfiguracija.py`. Brojevi iz plana se namerno ne upisuju u ovaj
fajl (repozitorijum je javan, odluka 23); poređenje sa planom je u „Predaja“ fajla faze 1.
"""

from __future__ import annotations

import argparse
import re
import sys
import warnings
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import holidays
import numpy as np
import pandas as pd

KOREN = Path(__file__).resolve().parents[1]
PODRAZUMEVANI_TRAINING = KOREN / "Training"
PODRAZUMEVANI_IZLAZ = KOREN / "docs" / "izvestaj" / "profilisanje.md"

# Pravila iz odluke 3 (iste vrednosti kao u services/konfiguracija.py).
PRAG_ODSTUPANJA = 0.20
OKOLINA_TACAKA = 6
NIZ_ISTIH_VREDNOSTI = 6
MIN_TACAKA_PO_SATU = 6
MAKS_RUPA_ZA_INTERPOLACIJU = 6

KORONA_OD = pd.Timestamp("2020-03-15")
KORONA_DO = pd.Timestamp("2020-05-31")

# Odnos iz odluka 1 i 14: prosek sati [07:00, 10:00) prema proseku sati [03:00, 05:00).
# Sati su označeni svojim početkom (odluka 12), pa su to sati 07, 08, 09 i 03, 04.
JUTARNJI_SATI = (7, 8, 9)
NOCNI_SATI = (3, 4)

# Granice koje su već odlučene (odluka 3).
ODLUCENE_GRANICE = {"temp": (-40, 45), "feelslike": (-40, 45), "humidity": (0, 100)}


@dataclass(frozen=True)
class PredlogGranice:
    """Predlog fizičke granice za jednu meteo kolonu (odluka 10)."""

    donja: float | None
    gornja: float | None
    jedinica: str
    obrazlozenje: str


# Predlog granica za kolone čije granice još nisu određene. Donja granica sledi iz fizike
# (nenegativne veličine, ugao, procenat), a gornja je fizički ili klimatski maksimum sa velikom
# rezervom iznad zabeleženih vrednosti, izabran tako da odbacuje poznate šifre (999, 55555537.2).
PREDLOG_GRANICA: dict[str, PredlogGranice] = {
    "dew": PredlogGranice(
        -40, 45, "°C",
        "tačka rose nije viša od temperature vazduha, pa važi isti opseg kao za `temp`"),
    "precip": PredlogGranice(
        0, 305, "mm (za sat)",
        "padavine nisu negativne; svetski rekord za jedan sat je oko 305 mm"),
    "snow": PredlogGranice(
        0, 30, "cm (za sat)",
        "sneg nije negativan; 30 cm za jedan sat je višestruko iznad najjačih snežnih padavina "
        "(izvor dnevni zbir deli na 24 sata, odeljak 4.5)"),
    "snowdepth": PredlogGranice(
        0, 500, "cm",
        "visina snega nije negativna; 5 m je daleko iznad snežnog pokrivača u nizijskom delu SAD"),
    "windspeed": PredlogGranice(
        0, 250, "km/h",
        "brzina nije negativna; 250 km/h je iznad srednje brzine vetra najjačih uragana"),
    "windgust": PredlogGranice(
        0, 410, "km/h",
        "brzina nije negativna; svetski rekord udara vetra je 408 km/h"),
    "winddir": PredlogGranice(
        0, 360, "°",
        "pravac vetra je ugao od 0 do 360°"),
    "sealevelpressure": PredlogGranice(
        870, 1085, "hPa",
        "svetski rekordi pritiska svedenog na nivo mora su oko 870 i 1084 hPa"),
    "cloudcover": PredlogGranice(
        0, 100, "%",
        "oblačnost je udeo neba u procentima"),
    "visibility": PredlogGranice(
        0, 300, "km",
        "vidljivost nije negativna; ni u najčistijem vazduhu ne prelazi nekoliko stotina km"),
    "solarradiation": PredlogGranice(
        0, 1400, "W/m²",
        "zračenje nije negativno; solarna konstanta na vrhu atmosfere je 1361 W/m²"),
    "solarenergy": PredlogGranice(
        0, 5, "MJ/m² (za sat)",
        "energija nije negativna; solarna konstanta za jedan sat daje 1361 · 3600 J ≈ 4,9 MJ/m²"),
    "uvindex": PredlogGranice(
        0, 15, "indeks",
        "UV indeks nije negativan; na geografskoj širini podataka ne prelazi oko 12"),
}

# Predlog izmene već odlučene granice (odluka 3); odlučuje korisnik.
PREDLOG_IZMENE: dict[str, PredlogGranice] = {
    "humidity": PredlogGranice(
        1, 100, "%",
        "relativna vlažnost od 0 % se u prirodi ne javlja (najniže izmerene vrednosti su oko 1 %); "
        "nule u podacima su izolovani skokovi (odeljak 4.3)"),
}

# Granice za proveru u odeljku 4: odlučene (odluka 3) i predložene za nove kolone.
SVE_GRANICE = {**ODLUCENE_GRANICE,
               **{k: (p.donja, p.gornja) for k, p in PREDLOG_GRANICA.items()}}

# Rekord 24-časovnih snežnih padavina u SAD (Silver Lake, Kolorado, 1921): oko 193 cm.
REKORD_SNEGA_24H_CM = 193

METEO_JEDINICE = {"temp": "°C", "feelslike": "°C", "humidity": "%",
                  **{k: p.jedinica for k, p in PREDLOG_GRANICA.items()}}

# Prag za izolovani skok unutar granica (odeljak 4.3), u jedinicama kolone.
PRAGOVI_SKOKA = {"temp": 8, "feelslike": 8, "dew": 8, "humidity": 40, "windspeed": 25,
                 "sealevelpressure": 8, "visibility": 10, "cloudcover": 80}

# Vrednosti koje se u fajlovima ponavljaju i liče na šifre (provera da li su šifre ili merenja).
KANDIDATI_SIFRI = (-99.9, -60.0, -1.0, 65.0, 99.9, 150.0, 999.0, 55555537.2)

DANI_U_SEDMICI = ("pon", "uto", "sre", "čet", "pet", "sub", "ned")

# Posebni dani iz odluke 14 koje biblioteka `holidays` nema.
NAZIV_DAN_POSLE_THANKSGIVINGA = "dan posle Thanksgivinga"
NAZIV_BADNJI_DAN = "24. 12."
NAZIV_STARA_GODINA = "31. 12."


# ---------------------------------------------------------------------------
# Formatiranje
# ---------------------------------------------------------------------------

def br(x, dec: int = 0) -> str:
    """Broj u srpskom zapisu: tačka za hiljade, zarez za decimale (npr. 14.498,9)."""
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "—"
    tekst = f"{float(x):,.{dec}f}"
    if float(tekst.replace(",", "")) == 0:
        tekst = tekst.lstrip("-")          # bez „−0,0“
    return tekst.replace(",", "\u0000").replace(".", ",").replace("\u0000", ".").replace("-", "−")


def mn(n: int, jedan: str, dva: str, pet: str) -> str:
    """Broj sa imenicom u pravom obliku: 1 sat, 2 sata, 5 sati (21 sat, 12 sati …)."""
    n = int(n)
    if n % 10 == 1 and n % 100 != 11:
        oblik = jedan
    elif n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
        oblik = dva
    else:
        oblik = pet
    return f"{br(n)} {oblik}"


def sati(n: int) -> str:
    return mn(n, "sat", "sata", "sati")


def rupa(n: int) -> str:
    return mn(n, "rupa", "rupe", "rupa")


def broj_vrednosti(x) -> str:
    """Izvorna vrednost iz fajla, bez zaokruživanja (npr. -99.9 → −99,9)."""
    tekst = repr(float(x))
    if tekst.endswith(".0"):
        tekst = tekst[:-2]
    return tekst.replace(".", ",").replace("-", "−")


def pct(deo, ukupno, dec: int = 1) -> str:
    if not ukupno:
        return "—"
    return br(100.0 * deo / ukupno, dec) + " %"


def datum(t) -> str:
    t = pd.Timestamp(t)
    return f"{t.day}. {t.month}. {t.year}"


def vreme(t) -> str:
    t = pd.Timestamp(t)
    return f"{t.day}. {t.month}. {t.year} {t.hour:02d}:{t.minute:02d}"


def vreme_sek(t) -> str:
    t = pd.Timestamp(t)
    return f"{datum(t)} {t.strftime('%H:%M:%S')}"


def granica_tekst(g) -> str:
    donja, gornja = g
    return f"{br(donja, 0) if donja is not None else '—'} … {br(gornja, 0) if gornja is not None else '—'}"


def tabela(zaglavlje: list[str], redovi: list[list], poravnanje: str | None = None) -> list[str]:
    """Markdown tabela; `poravnanje` je niz 'l'/'r' po koloni (podrazumevano: prva levo, ostale desno)."""
    if poravnanje is None:
        poravnanje = "l" + "r" * (len(zaglavlje) - 1)
    linije = ["| " + " | ".join(zaglavlje) + " |",
              "|" + "|".join("---:" if p == "r" else "---" for p in poravnanje) + "|"]
    for red in redovi:
        linije.append("| " + " | ".join(str(c) for c in red) + " |")
    return linije + [""]


# ---------------------------------------------------------------------------
# Pomoćne funkcije
# ---------------------------------------------------------------------------

def nizovi(maska: np.ndarray) -> list[tuple[int, int]]:
    """(početak, dužina) svakog niza uzastopnih True vrednosti."""
    maska = np.asarray(maska, dtype=bool)
    if not maska.any():
        return []
    d = np.diff(np.concatenate([[0], maska.astype(np.int8), [0]]))
    poceci = np.flatnonzero(d == 1)
    krajevi = np.flatnonzero(d == -1)
    return [(int(p), int(k - p)) for p, k in zip(poceci, krajevi)]


def nedelja_u_mesecu(godina: int, mesec: int, redni: int) -> pd.Timestamp:
    """`redni`-ta nedelja u mesecu (1 = prva, −1 = poslednja)."""
    dani = pd.date_range(f"{godina}-{mesec:02d}-01", periods=pd.Timestamp(godina, mesec, 1).days_in_month)
    nedelje = dani[dani.day_of_week == 6]
    return nedelje[redni - 1] if redni > 0 else nedelje[redni]


def dani_promene_sata_sad(godina: int) -> tuple[pd.Timestamp, pd.Timestamp]:
    """Druga nedelja u martu i prva nedelja u novembru (pravilo u SAD od 2007)."""
    return nedelja_u_mesecu(godina, 3, 2), nedelja_u_mesecu(godina, 11, 1)


def dani_promene_sata_eu(godina: int) -> tuple[pd.Timestamp, pd.Timestamp]:
    """Poslednja nedelja u martu i u oktobru (pravilo u EU i Srbiji)."""
    return nedelja_u_mesecu(godina, 3, -1), nedelja_u_mesecu(godina, 10, -1)


def susedni_prosek(s: pd.Series) -> pd.Series:
    """Prosek prethodnog i sledećeg reda (po redosledu u fajlu)."""
    return (s.shift(1) + s.shift(-1)) / 2


# ---------------------------------------------------------------------------
# Učitavanje
# ---------------------------------------------------------------------------

@dataclass
class Potrosnja:
    redovi: pd.DataFrame          # jedan red po redu iz fajlova, redom fajlova i redova
    fajlovi: list[Path]
    zaglavlja: Counter
    datumi_fajlova: pd.DatetimeIndex


def ucitaj_potrosnju(folder: Path) -> Potrosnja:
    fajlovi = sorted(folder.rglob("*_load.csv"), key=lambda p: p.name)
    if not fajlovi:
        raise SystemExit(f"Nema fajlova *_load.csv u {folder}")
    delovi, zaglavlja = [], Counter()
    for f in fajlovi:
        with f.open("rb") as fh:
            zaglavlja[fh.readline().decode("utf-8").rstrip("\r\n")] += 1
        d = pd.read_csv(f, dtype=str)
        d.columns = ["oznaka", "tekst"]
        d["fajl"] = pd.Timestamp(f.name[:8])
        delovi.append(d)
    p = pd.concat(delovi, ignore_index=True)
    p["t"] = pd.to_datetime(p["oznaka"], format="%m/%d/%Y %H:%M:%S", errors="coerce")
    p["v"] = pd.to_numeric(p["tekst"], errors="coerce")
    datumi = pd.DatetimeIndex([pd.Timestamp(f.name[:8]) for f in fajlovi])
    return Potrosnja(p, fajlovi, zaglavlja, datumi)


@dataclass
class MeteoFajl:
    ime: str
    sirovo: pd.DataFrame          # tekstualne vrednosti kakve su u fajlu
    brojevi: pd.DataFrame         # brojne kolone (prazno i neparsirano = NaN)
    t: pd.Series                  # parsirano vreme (pre zaokruživanja)
    t_sat: pd.Series              # zaokruženo na najbliži sat
    vrsta_oznake: pd.Series       # 'samo datum' | 'datum i vreme' | 'ostalo'
    bom: bool


RE_SAMO_DATUM = r"\d{2}-\d{2}-\d{2}"
RE_DATUM_VREME = r"\d{1,2}/\d{1,2}/\d{2} \d{1,2}:\d{2}"


def ucitaj_meteo(folder: Path) -> list[MeteoFajl]:
    rezultat = []
    for f in sorted(folder.glob("*.csv")):
        with f.open("rb") as fh:
            bom = fh.read(3) == b"\xef\xbb\xbf"
        s = pd.read_csv(f, dtype=str, encoding="utf-8-sig")
        oznake = s["datetime"]
        samo_datum = oznake.str.fullmatch(RE_SAMO_DATUM).fillna(False).astype(bool)
        datum_vreme = oznake.str.fullmatch(RE_DATUM_VREME).fillna(False).astype(bool)
        t = pd.Series(pd.NaT, index=s.index, dtype="datetime64[ns]")
        t[samo_datum] = pd.to_datetime(oznake[samo_datum], format="%m-%d-%y")
        t[datum_vreme] = pd.to_datetime(oznake[datum_vreme], format="%m/%d/%y %H:%M")
        vrsta = pd.Series("ostalo", index=s.index)
        vrsta[samo_datum] = "samo datum"
        vrsta[datum_vreme] = "datum i vreme"
        brojevi = pd.DataFrame({k: pd.to_numeric(s[k], errors="coerce")
                                for k in s.columns if k not in ("datetime", "conditions")})
        rezultat.append(MeteoFajl(f.name, s, brojevi, t, t.dt.round("h"), vrsta, bom))
    if not rezultat:
        raise SystemExit(f"Nema CSV fajlova u {folder}")
    return rezultat


# ---------------------------------------------------------------------------
# Potrošnja: pravila iz odluke 3
# ---------------------------------------------------------------------------

@dataclass
class Ciscenje:
    baza_vazeca: np.ndarray       # nije prazna i > 0
    medijana: np.ndarray          # medijana važećih suseda (±6 redova)
    odstupanje: np.ndarray        # |v − medijana| / medijana
    pravilo_20: np.ndarray
    pravilo_niz: np.ndarray
    nizovi_istih: list[tuple[int, int]]
    nevazeca: np.ndarray
    sati: pd.DataFrame            # po satu: redova, važećih, prosek važećih
    serija: pd.Series             # satna serija na punom opsegu (NaN = nedostaje), pre interpolacije


def primeni_pravila(pot: Potrosnja) -> Ciscenje:
    p = pot.redovi
    v = p["v"].to_numpy(dtype=float)
    n = len(v)
    baza = ~np.isnan(v) & (v > 0)
    vb = np.where(baza, v, np.nan)

    k = OKOLINA_TACAKA
    prosireno = np.concatenate([np.full(k, np.nan), vb, np.full(k, np.nan)])
    susedi = np.stack([prosireno[k + j: k + j + n] for j in range(-k, k + 1) if j != 0], axis=1)
    with warnings.catch_warnings(), np.errstate(all="ignore"):
        warnings.simplefilter("ignore", RuntimeWarning)   # red bez ijednog važećeg suseda
        medijana = np.nanmedian(susedi, axis=1)
        odstupanje = np.abs(v - medijana) / medijana
    pravilo_20 = baza & ~np.isnan(odstupanje) & (odstupanje > PRAG_ODSTUPANJA)

    # Niz istih vrednosti po redosledu redova; prazna vrednost prekida niz.
    novi = np.ones(n, dtype=bool)
    novi[1:] = ~(v[1:] == v[:-1])
    id_niza = np.cumsum(novi)
    duzine = np.bincount(id_niza)[id_niza]
    pravilo_niz = ~np.isnan(v) & (duzine >= NIZ_ISTIH_VREDNOSTI)
    # nizovi() bi spojio dva susedna niza različitih vrednosti; zato se razdvajaju po id_niza.
    nizovi_istih = []
    for start, duz in nizovi(pravilo_niz):
        ids = id_niza[start:start + duz]
        for i in np.unique(ids):
            pozicije = np.flatnonzero(ids == i)
            nizovi_istih.append((start + int(pozicije[0]), int(len(pozicije))))

    nevazeca = ~baza | pravilo_20 | pravilo_niz

    sat = p["t"].dt.floor("h")
    vazece = pd.Series(np.where(nevazeca, np.nan, v), index=p.index)
    po_satu = pd.DataFrame({
        "redova": sat.groupby(sat).size(),
        "vazecih": vazece.notna().groupby(sat).sum(),
        "prosek": vazece.groupby(sat).mean(),
    })
    po_satu.index.name = "sat"
    opseg = pd.date_range(pot.datumi_fajlova.min(),
                          pot.datumi_fajlova.max() + pd.Timedelta(hours=23), freq="h")
    serija = po_satu["prosek"].where(po_satu["vazecih"] >= MIN_TACAKA_PO_SATU).reindex(opseg)
    return Ciscenje(baza, medijana, odstupanje, pravilo_20, pravilo_niz, nizovi_istih,
                    nevazeca, po_satu, serija)


# ---------------------------------------------------------------------------
# Odeljci izveštaja: potrošnja
# ---------------------------------------------------------------------------

def odeljak_potrosnja(pot: Potrosnja, c: Ciscenje, us_praznici: set) -> list[str]:
    p = pot.redovi
    L = ["## 1. Potrošnja (`Training/Load Data`)", ""]

    # 1.1 Fajlovi i opseg
    sve = pd.date_range(pot.datumi_fajlova.min(), pot.datumi_fajlova.max(), freq="D")
    nedostaju = sve.difference(pot.datumi_fajlova)
    tudji_dan = (p["t"].dt.normalize() != p["fajl"]).sum()
    neparsirano = p["t"].isna().sum()
    L += ["### 1.1 Fajlovi i opseg datuma", ""]
    L += tabela(["Stavka", "Vrednost"], [
        ["Broj fajlova (`*_load.csv`)", br(len(pot.fajlovi))],
        ["Prvi i poslednji dan (po nazivu fajla)",
         f"{datum(pot.datumi_fajlova.min())} – {datum(pot.datumi_fajlova.max())}"],
        ["Dana u opsegu", br(len(sve))],
        ["Nedostajući dani", br(len(nedostaju))],
        ["Zaglavlja", "; ".join(f"`{z}` ({br(n)} fajlova)" for z, n in pot.zaglavlja.items())],
        ["Ukupno redova", br(len(p))],
        ["Oznake koje ne odgovaraju formatu `MM/DD/YYYY HH:MM:SS`", br(neparsirano)],
        ["Redovi čiji datum nije dan iz naziva fajla", br(tudji_dan)],
        ["Satni opseg (od prvog do poslednjeg dana, 24 sata dnevno)",
         f"{sati(len(c.serija))} = {br(len(sve))} dana × 24"],
    ])
    grupe_nedostajucih = nizovi(np.isin(sve, nedostaju))
    L += ["Nedostajući dani: " + ", ".join(
        datum(sve[s]) if d == 1 else f"{datum(sve[s])} – {datum(sve[s + d - 1])} ({d} dana)"
        for s, d in grupe_nedostajucih) + ".", ""]

    # 1.2 Redova po fajlu
    po_fajlu = p.groupby("fajl").size()
    na_mrezi = (p["t"].dt.second == 0) & (p["t"].dt.minute % 5 == 0)
    tacke_mreze = p[na_mrezi].groupby("fajl")["t"].nunique().reindex(po_fajlu.index, fill_value=0)
    L += ["### 1.2 Broj redova po fajlu", ""]
    L += [f"Najmanje redova: {br(po_fajlu.min())} ({datum(po_fajlu.idxmin())}); najviše: "
          f"{br(po_fajlu.max())} ({datum(po_fajlu.idxmax())}). Medijana je {br(po_fajlu.median())}. "
          f"Normalan dan ima 288 tačaka na mreži od 5 minuta; dan prelaska na letnje vreme 276, "
          f"a dan povratka 300. Kolona „Tačaka na mreži“ broji različite oznake na punih 5 minuta. "
          f"Brojevi su redovi podataka, bez zaglavlja; fajl ima jednu liniju više.", ""]
    raspodela = [
        ["manje od 270", (po_fajlu < 270).sum()],
        ["270–287", ((po_fajlu >= 270) & (po_fajlu < 288)).sum()],
        ["tačno 288", (po_fajlu == 288).sum()],
        ["289–310", ((po_fajlu > 288) & (po_fajlu <= 310)).sum()],
        ["više od 310", (po_fajlu > 310).sum()],
    ]
    L += tabela(["Redova u fajlu", "Fajlova"], [[a, br(b)] for a, b in raspodela])
    najkraci = po_fajlu.nsmallest(12, keep="all").sort_values(kind="stable")
    najduzi = po_fajlu.nlargest(8, keep="all").sort_values(ascending=False, kind="stable")
    L += ["Najkraći fajlovi:", ""]
    L += tabela(["Dan", "Redova", "Tačaka na mreži"],
                [[datum(d), br(n), br(tacke_mreze[d])] for d, n in najkraci.items()])
    L += ["Najduži fajlovi:", ""]
    L += tabela(["Dan", "Redova", "Tačaka na mreži"],
                [[datum(d), br(n), br(tacke_mreze[d])] for d, n in najduzi.items()])

    # 1.3 Dani promene sata
    L += ["### 1.3 Dani promene sata", ""]
    L += ["Za svaku godinu: broj redova na američke datume promene sata (druga nedelja u martu, "
          "prva nedelja u novembru) i na evropske (poslednja nedelja u martu i u oktobru). "
          "„Sat 02“ je broj redova sa oznakom `02:MM`, „sat 01“ broj redova sa oznakom `01:MM`.", ""]
    redovi = []
    godine = sorted(set(pot.datumi_fajlova.year))
    for g in godine:
        for oznaka, (mart, jesen) in (("SAD", dani_promene_sata_sad(g)), ("EU", dani_promene_sata_eu(g))):
            red = [str(g), oznaka]
            for d in (mart, jesen):
                deo = p[p["fajl"] == d]
                if d in pot.datumi_fajlova:
                    red += [datum(d), br(len(deo)), br((deo["t"].dt.hour == 2).sum()),
                            br((deo["t"].dt.hour == 1).sum())]
                else:
                    red += [datum(d), "nema fajla" if d <= pot.datumi_fajlova.max() else "van opsega", "", ""]
            redovi.append(red)
    L += tabela(["Godina", "Pravilo", "Mart", "Redova", "Sat 02", "Sat 01",
                 "Jesen", "Redova", "Sat 02", "Sat 01"], redovi, "llrrrrlrrr")

    # Redosled oznaka 01:MM u novembru (zamka iz faze 2)
    L += ["Redosled oznaka sata 01 na dan povratka sata (SAD): oznake `01:00`–`01:55` javljaju se "
          "dvaput; tabela pokazuje da li su redovi istog para jedan do drugog u fajlu.", ""]
    redovi = []
    for g in godine:
        d = dani_promene_sata_sad(g)[1]
        deo = p[p["fajl"] == d]
        if deo.empty:
            continue
        sat1 = deo[deo["t"].dt.hour == 1]
        ponovljene = sat1["oznaka"].duplicated(keep=False)
        uzastopni = (sat1["oznaka"].to_numpy()[1:] == sat1["oznaka"].to_numpy()[:-1]).sum()
        prvi = sat1.head(4)
        redovi.append([datum(d), br(len(sat1)), br(ponovljene.sum()), br(uzastopni),
                       ", ".join(f"`{o[11:16]}` {br(x, 1)}" for o, x in zip(prvi["oznaka"], prvi["v"]))])
    L += tabela(["Dan", "Redova sa sat 01", "Ponovljenih oznaka", "Parova jedan do drugog",
                 "Prva četiri reda sata 01"], redovi, "lrrrl")

    # 1.4 Oznake
    L += ["### 1.4 Vremenske oznake", ""]
    van_mreze = ~na_mrezi & p["t"].notna()
    pomak = (p.loc[van_mreze, "t"] - p.loc[van_mreze, "t"].dt.floor("5min")).dt.total_seconds()
    sat_van = p.loc[van_mreze, "t"].dt.floor("h")
    # Da li bi zaokruživanje na najbližih 5 minuta promenilo sat (u odnosu na floor na sat)?
    menja_sat = (p.loc[van_mreze, "t"].dt.round("5min").dt.floor("h") != sat_van).sum()
    dup_sve = p["oznaka"].duplicated(keep=False)
    dup_visak = p["oznaka"].duplicated(keep="first")
    nov_dani = {dani_promene_sata_sad(g)[1] for g in godine}
    u_novembru = p["fajl"].isin(nov_dani) & (p["t"].dt.hour == 1)
    van_mreze_po_fajlu = van_mreze.groupby(p["fajl"]).sum()
    L += tabela(["Stavka", "Vrednost"], [
        ["Oznake koje nisu na punih 5 minuta", br(van_mreze.sum())],
        ["… u koliko fajlova", f"{br((van_mreze_po_fajlu > 0).sum())} od {br(len(pot.fajlovi))}"],
        ["… pomak od prethodne oznake na mreži (s): min / medijana / max",
         f"{br(pomak.min())} / {br(pomak.median())} / {br(pomak.max())}"],
        ["… od toga bi zaokruživanje na 5 min promenilo sat (u odnosu na `floor` na sat)", br(menja_sat)],
        ["Redovi čija se oznaka javlja više puta (svi redovi grupe)", br(dup_sve.sum())],
        ["Ponovljene oznake (redovi posle prvog)", br(dup_visak.sum())],
        ["… od toga sat 01 na dan povratka sata u SAD", br((dup_visak & u_novembru).sum())],
        ["… ostale", br((dup_visak & ~u_novembru).sum())],
    ])
    ostale = p[dup_sve & ~u_novembru]
    if not ostale.empty:
        grupe = ostale.groupby("oznaka", sort=False)
        razlicite = int((grupe["tekst"].nunique(dropna=False) > 1).sum())
        uzastopne = int(sum(np.diff(g.index.to_numpy()).max() == 1 for _, g in grupe))
        van_mreze_grupe = int(sum(not na_mrezi[g.index[0]] for _, g in grupe))
        L += [f"Ponovljene oznake van dana promene sata: {br(grupe.ngroups)} različitih oznaka u "
              f"{br(ostale['fajl'].nunique())} dana. Grupa sa istim vrednostima: "
              f"{br(grupe.ngroups - razlicite)} od {br(grupe.ngroups)}; grupa čiji su redovi jedan do drugog: "
              f"{br(uzastopne)}; oznaka van mreže od 5 minuta: {br(van_mreze_grupe)}. Ponovljeni red je, "
              f"dakle, " + ("uvek tačna kopija prethodnog." if razlicite == 0 and uzastopne == grupe.ngroups
                            else "ponekad različit od prvog; videti podatke.") + "", ""]
    L += ["Oznake van mreže su pojedinačna merenja sa pomakom unutar 5-minutnog intervala "
          "(npr. `07:39:27`), uz redovna merenja na mreži; u sat ulaze po svojoj oznaci (`floor` na sat).", ""]

    # 1.5 Vrednosti
    v = p["v"]
    prazne = p["tekst"].isna().sum()
    neparsirane = (p["tekst"].notna() & v.isna()).sum()
    ispod = v[v <= 0].value_counts().sort_index()
    mala = v[(v > 0) & (v < 500)].value_counts().sort_index()
    pun = v.dropna()
    imax = v.idxmax()
    L += ["### 1.5 Vrednosti (sirove 5-minutne tačke)", ""]
    L += tabela(["Stavka", "Vrednost"], [
        ["Prazne vrednosti", br(prazne)],
        ["Vrednosti koje nisu broj", br(neparsirane)],
        ["Vrednosti ≤ 0", br((v <= 0).sum()) + " (" + ", ".join(
            f"{broj_vrednosti(x)}: {br(n)}" for x, n in ispod.items()) + ")"],
        ["Vrednosti < 500", br((v < 500).sum()) + " (od toga > 0: " + ", ".join(
            f"{broj_vrednosti(x)}: {br(n)}" for x, n in mala.items()) + ")"],
        ["Vrednosti > 6.000", br((v > 6000).sum())],
        ["Percentil 0,1 / medijana / percentil 99,9 (sve neprazne)",
         f"{br(np.percentile(pun, 0.1), 1)} / {br(pun.median(), 1)} / {br(np.percentile(pun, 99.9), 1)}"],
        ["Percentil 0,1 / percentil 99,9 (samo važeće po odluci 3)",
         f"{br(np.percentile(v[~c.nevazeca].dropna(), 0.1), 1)} / "
         f"{br(np.percentile(v[~c.nevazeca].dropna(), 99.9), 1)}"],
        ["Maksimum", f"{br(v.max(), 1)} ({vreme_sek(p.loc[imax, 't'])})"],
    ])

    # 1.6 Korona i nivo
    L += ["### 1.6 Korona i promena nivoa", ""]
    s = c.serija
    dani = s.index.normalize()
    radni = (s.index.day_of_week < 5) & ~dani.isin(us_praznici)
    L += [f"Satna serija posle pravila iz odluke 3, pre interpolacije. Radni dan je ponedeljak–petak "
          f"koji nije američki praznik (biblioteka `holidays`, sa pomerenim danima) ni dan posle "
          f"Thanksgivinga. Jutarnji odnos je prosek sati {'–'.join(f'{h:02d}' for h in (JUTARNJI_SATI[0], JUTARNJI_SATI[-1]))} "
          f"prema proseku sati {'–'.join(f'{h:02d}' for h in (NOCNI_SATI[0], NOCNI_SATI[-1]))}, po danu, pa prosek dana.", ""]
    odnosi = dnevni_odnos(s)
    dnevni_sati = s.index.hour.isin(range(8, 18))
    redovi = []
    for mesec in (4, 5):
        for naziv_sati, sati_maska in (("svi sati", np.ones(len(s), dtype=bool)), ("sati 08–17", dnevni_sati)):
            red = [["april", "maj"][mesec - 4], naziv_sati]
            vrednosti = {}
            for g in (2019, 2020):
                m = radni & sati_maska & (s.index.year == g) & (s.index.month == mesec)
                vrednosti[g] = s[m].mean()
                d_m = (odnosi.index.year == g) & (odnosi.index.month == mesec) & odnosi.index.isin(dani[radni])
                red += [br(vrednosti[g]), br(odnosi[d_m].mean(), 2)]
            red.append(br(100 * (vrednosti[2020] / vrednosti[2019] - 1), 1) + " %")
            redovi.append(red)
    L += tabela(["Mesec (radni dani)", "Sati", "2019 prosek", "2019 jutarnji odnos", "2020 prosek",
                 "2020 jutarnji odnos", "2020 prema 2019"], redovi, "llrrrrr")

    L += ["Prosečna potrošnja po mesecu (svi dani) i razlika 2020. i 2021. prema proseku "
          "istog meseca 2018. i 2019:", ""]
    mesecni = s.groupby([s.index.year, s.index.month]).mean()
    redovi = []
    for mesec in range(1, 13):
        red = [str(mesec)]
        for g in (2018, 2019, 2020, 2021):
            red.append(br(mesecni.get((g, mesec), np.nan)))
        osnova = np.nanmean([mesecni.get((2018, mesec), np.nan), mesecni.get((2019, mesec), np.nan)])
        for g in (2020, 2021):
            x = mesecni.get((g, mesec), np.nan)
            red.append(br(100 * (x / osnova - 1), 1) + " %" if not np.isnan(x) else "—")
        redovi.append(red)
    L += tabela(["Mesec", "2018", "2019", "2020", "2021", "2020 / (2018–19)", "2021 / (2018–19)"], redovi)
    return L


def dnevni_odnos(s: pd.Series) -> pd.Series:
    """Odnos proseka jutarnjih i noćnih sati po danu; dan bez nekog od tih sati se preskače."""
    df = pd.DataFrame({"v": s, "dan": s.index.normalize(), "sat": s.index.hour})
    jutro = df[df["sat"].isin(JUTARNJI_SATI)].groupby("dan")["v"].agg(["mean", "count"])
    noc = df[df["sat"].isin(NOCNI_SATI)].groupby("dan")["v"].agg(["mean", "count"])
    pun = (jutro["count"] == len(JUTARNJI_SATI)) & (noc["count"] == len(NOCNI_SATI))
    return (jutro["mean"] / noc["mean"])[pun]


def odeljak_pravila(pot: Potrosnja, c: Ciscenje) -> list[str]:
    p = pot.redovi
    v = p["v"].to_numpy(dtype=float)
    L = ["## 2. Pravila iz odluke 3 na sirovim podacima", ""]
    L += [f"Svi fajlovi su spojeni u jednu seriju, redom fajlova i redova u fajlu (bez ponovnog "
          f"sortiranja, kao u fazi 2). Okolina tačke je ±{OKOLINA_TACAKA} redova; medijana suseda "
          f"ne uključuje samu tačku i koristi samo susede koji nisu prazni ni ≤ 0.", ""]

    baza = c.baza_vazeca
    imaju_medijanu = baza & ~np.isnan(c.odstupanje)
    o = c.odstupanje
    oznacene = c.pravilo_20
    u_opsegu = oznacene & (v >= 500) & (v <= 6000)
    L += ["### 2.1 Odstupanje od medijane suseda (prag 20 %)", ""]
    L += tabela(["Stavka", "Vrednost"], [
        ["Tačke koje nisu prazne ni ≤ 0", br(baza.sum())],
        ["… sa bar jednim važećim susedom", br(imaju_medijanu.sum())],
        ["… odstupanje < 2 %", f"{br((imaju_medijanu & (o < 0.02)).sum())} "
                               f"({pct((imaju_medijanu & (o < 0.02)).sum(), imaju_medijanu.sum(), 2)})"],
        ["… odstupanje 2–15 %", br((imaju_medijanu & (o >= 0.02) & (o <= 0.15)).sum())],
        ["… odstupanje 15–20 % (blizu praga, nisu odbačene)", br((imaju_medijanu & (o > 0.15) & (o <= 0.20)).sum())],
        ["**Odbačene pravilom 20 %**", f"**{br(oznacene.sum())}**"],
        ["… od toga odstupanje > 30 %", br((oznacene & (o > 0.30)).sum())],
        ["… najmanje odstupanje među odbačenim", pct(np.nanmin(o[oznacene]), 1) if oznacene.any() else "—"],
        ["… vrednosti > 6.000 (od ukupno)", f"{br((oznacene & (v > 6000)).sum())} od {br((v > 6000).sum())}"],
        ["… vrednosti u (0, 500) (od ukupno)",
         f"{br((oznacene & (v > 0) & (v < 500)).sum())} od {br(((v > 0) & (v < 500)).sum())}"],
        ["… vrednosti u opsegu 500–6.000 („skokovi“ koje fiksne granice ne bi uhvatile)", br(u_opsegu.sum())],
        ["Sve neprazne tačke (i ≤ 0) sa odstupanjem > 15 %",
         f"{br((~np.isnan(o) & (o > 0.15)).sum())}, od toga > 30 %: {br((~np.isnan(o) & (o > 0.30)).sum())}"],
        ["Pri pragu 15 % umesto 20 %: odbačenih / od toga u opsegu 500–6.000",
         f"{br((baza & (o > 0.15)).sum())} / {br((baza & (o > 0.15) & (v >= 500) & (v <= 6000)).sum())}"],
    ])
    if u_opsegu.any():
        primeri = np.flatnonzero(u_opsegu)
        primeri = primeri[np.argsort(-o[primeri], kind="stable")][:5]
        L += ["Najveći skokovi u opsegu 500–6.000:", ""]
        L += tabela(["Oznaka", "Vrednost", "Medijana suseda", "Odstupanje"],
                    [[vreme_sek(p["t"].iat[i]), br(v[i], 1), br(c.medijana[i], 1), pct(o[i], 1)]
                     for i in sorted(primeri)])

    L += ["### 2.2 Nizovi istih vrednosti (6 ili više zaredom)", ""]
    redovi = []
    for start, duz in c.nizovi_istih:
        trajanje = p["t"].iat[start + duz - 1] - p["t"].iat[start]
        redovi.append([vreme_sek(p["t"].iat[start]), vreme_sek(p["t"].iat[start + duz - 1]),
                       br(duz), br(trajanje.total_seconds() / 3600, 1), br(v[start], 3)])
    L += [f"Nizova: {br(len(c.nizovi_istih))}, tačaka u njima: {br(c.pravilo_niz.sum())}; "
          f"od toga {br((c.pravilo_niz & baza & ~c.pravilo_20).sum())} tačaka hvata samo ovo pravilo "
          f"(nisu prazne, ≤ 0 ni odbačene pravilom 20 %).", ""]
    L += tabela(["Od", "Do", "Tačaka", "Trajanje (h)", "Vrednost"], redovi, "llrrr")

    L += ["### 2.3 Ukupno nevažećih tačaka", ""]
    L += tabela(["Razlog", "Tačaka"], [
        ["prazna", br(np.isnan(v).sum())],
        ["≤ 0", br((v <= 0).sum())],
        ["odstupanje > 20 %", br(c.pravilo_20.sum())],
        ["niz istih vrednosti", br(c.pravilo_niz.sum())],
        ["**ukupno nevažećih (bez dvostrukog brojanja)**", f"**{br(c.nevazeca.sum())}**"],
        ["važećih", br((~c.nevazeca).sum())],
    ])

    L += ["### 2.4 Sati sa manje od 6 važećih tačaka", ""]
    po_satu = c.sati
    malo = po_satu[po_satu["vazecih"] < MIN_TACAKA_PO_SATU]
    L += [f"Sati koji imaju bar jedan red u fajlu, a manje od {MIN_TACAKA_PO_SATU} važećih tačaka: "
          f"**{br(len(malo))}**. Od toga {br((malo['redova'] < MIN_TACAKA_PO_SATU).sum())} ima manje od "
          f"{MIN_TACAKA_PO_SATU} redova uopšte, a {br((malo['redova'] >= MIN_TACAKA_PO_SATU).sum())} je "
          f"izgubilo tačke zbog pravila. Normalan sat ima 12 tačaka; broj sati po broju važećih tačaka: "
          + ", ".join(f"{k}: {br(n)}" for k, n in
                      po_satu["vazecih"].clip(upper=12).value_counts().sort_index().items())
          + " (12 znači 12 ili više).", ""]
    L += tabela(["Sat", "Redova", "Važećih"],
                [[vreme(s), br(r.redova), br(r.vazecih)] for s, r in malo.iterrows()])

    L += ["### 2.5 Rupe u satnoj seriji pre interpolacije", ""]
    serija = c.serija
    rupe = nizovi(serija.isna().to_numpy())
    fajlovi = set(pot.datumi_fajlova)
    mart_dani = {dani_promene_sata_sad(g)[0] for g in set(serija.index.year)}
    redovi = []
    for start, duz in rupe:
        sati_rupe = serija.index[start:start + duz]
        razlozi = []
        for t in sati_rupe:
            if t.normalize() not in fajlovi:
                r = "nema fajla"
            elif t.normalize() in mart_dani and t.hour == 2:
                r = "sat 02 na dan prelaska na letnje vreme"
            elif t not in po_satu.index:
                r = "nema redova u fajlu"
            else:
                r = f"manje od {MIN_TACAKA_PO_SATU} važećih tačaka"
            if r not in razlozi:
                razlozi.append(r)
        redovi.append([vreme(sati_rupe[0]), vreme(sati_rupe[-1]), br(duz),
                       "interpolira se" if duz <= MAKS_RUPA_ZA_INTERPOLACIJU else "ostaje NULL",
                       "; ".join(razlozi)])
    ukupno = sum(d for _, d in rupe)
    kratke = [d for _, d in rupe if d <= MAKS_RUPA_ZA_INTERPOLACIJU]
    duge = [d for _, d in rupe if d > MAKS_RUPA_ZA_INTERPOLACIJU]
    L += [f"Satni opseg ima {sati(len(serija))}. Nedostaje **{sati(ukupno)} u {rupa(len(rupe))}**: "
          f"{rupa(len(kratke))} do {MAKS_RUPA_ZA_INTERPOLACIJU} h ({sati(sum(kratke))}, interpoliraju se) i "
          f"{mn(len(duge), 'duža rupa', 'duže rupe', 'dužih rupa')} ({sati(sum(duge))}, ostaju NULL; dužine "
          f"{', '.join(br(d) for d in sorted(duge))} h).", ""]
    L += tabela(["Od", "Do", "Sati", "Obrada", "Razlog"], redovi, "llrll")

    # Varijante bez pojedinih pravila, da bi se videlo odakle dolaze rupe.
    L += ["Ista serija kad se pojedina pravila izostave (sat postoji ako ima bar jednu, odnosno "
          "bar šest tačaka koje prođu navedena pravila):", ""]
    sat = p["t"].dt.floor("h")
    redovi = []
    for naziv, vazece, min_tacaka in (
            ("sva pravila (kao gore)", ~c.nevazeca, MIN_TACAKA_PO_SATU),
            ("sva pravila, bez praga od 6 tačaka", ~c.nevazeca, 1),
            ("samo prazne i ≤ 0, bez praga od 6 tačaka", c.baza_vazeca, 1)):
        broj = pd.Series(vazece, index=p.index).groupby(sat).sum()
        s = broj.reindex(serija.index, fill_value=0) >= min_tacaka
        r = nizovi(~s.to_numpy())
        duge_v = sorted(d for _, d in r if d > MAKS_RUPA_ZA_INTERPOLACIJU)
        redovi.append([naziv, br(sum(d for _, d in r)), br(len(r)),
                       br(sum(1 for _, d in r if d <= MAKS_RUPA_ZA_INTERPOLACIJU)),
                       ", ".join(br(d) for d in duge_v)])
    L += tabela(["Pravila", "Sati bez vrednosti", "Rupa", "Rupa do 6 h", "Duže rupe (h)"], redovi, "lrrrl")
    poslednja = serija[serija.index >= serija.index.max().normalize() - pd.Timedelta(days=6)]
    L += [f"Poslednjih 7 dana serije ({datum(poslednja.index.min())} – {datum(poslednja.index.max())}): "
          f"nedostaje {sati(poslednja.isna().sum())}.", ""]
    return L


# ---------------------------------------------------------------------------
# Odeljci izveštaja: vreme
# ---------------------------------------------------------------------------

def satna_meteo(mf: MeteoFajl) -> pd.DataFrame:
    """Satna tabela jednog fajla: granice, prosek duplikata, pun satni opseg (za proveru rupa)."""
    b = mf.brojevi.copy()
    for kol, (donja, gornja) in SVE_GRANICE.items():
        if kol in b:
            van = pd.Series(False, index=b.index)
            if donja is not None:
                van |= b[kol] < donja
            if gornja is not None:
                van |= b[kol] > gornja
            b.loc[van, kol] = np.nan
    b["sat"] = mf.t_sat
    sat = b.groupby("sat").mean()
    opseg = pd.date_range(sat.index.min(), sat.index.max(), freq="h")
    return sat.reindex(opseg)


def odeljak_meteo_oznake(fajlovi: list[MeteoFajl]) -> list[str]:
    L = ["## 3. Vreme: fajlovi i vremenske oznake (`Training/Weather Data`)", ""]

    L += ["### 3.1 Fajlovi", ""]
    redovi = []
    for mf in fajlovi:
        od, do = mf.t_sat.min(), mf.t_sat.max()
        ocekivano = int((do - od) / pd.Timedelta(hours=1)) + 1
        redovi.append([f"`{mf.ime}`", br(len(mf.sirovo)), br(len(mf.sirovo.columns)),
                       "da" if mf.bom else "ne", f"`{mf.sirovo['datetime'].iat[0]}`",
                       f"`{mf.sirovo['datetime'].iat[-1]}`", f"{vreme(od)} – {vreme(do)}", br(ocekivano)])
    L += tabela(["Fajl", "Redova", "Kolona", "BOM", "Prva oznaka", "Poslednja oznaka",
                 "Opseg posle zaokruživanja", "Sati u opsegu"], redovi, "lrrlllll")
    kolone = [tuple(mf.sirovo.columns) for mf in fajlovi]
    L += [("Svi fajlovi imaju iste kolone, istim redom: " if len(set(kolone)) == 1 else
           "Fajlovi NEMAJU iste kolone. Kolone prvog fajla: ")
          + ", ".join(f"`{k}`" for k in kolone[0]) + ".", ""]
    ukupno_sati = sum(len(satna_meteo(mf)) for mf in fajlovi)
    L += [f"Zbir sati u opsezima svih fajlova: {br(ukupno_sati)}.", ""]

    L += ["### 3.2 Formati oznaka", ""]
    redovi = []
    for mf in fajlovi:
        obrasci = Counter(re.sub(r"\d", "9", x) for x in mf.sirovo["datetime"].astype(str))
        vrste = mf.vrsta_oznake.value_counts()
        redovi.append([f"`{mf.ime}`", br(vrste.get("samo datum", 0)), br(vrste.get("datum i vreme", 0)),
                       br(vrste.get("ostalo", 0)),
                       ", ".join(f"`{o}`" for o in sorted(obrasci))])
    L += tabela(["Fajl", "Samo datum `DD-DD-DD`", "Datum i vreme `M/D/YY H:MM`", "Ostalo",
                 "Obrasci (9 = cifra)"], redovi, "lrrrl")

    L += ["### 3.3 Ponoć zapisana samo kao datum", ""]
    redovi = []
    for mf in fajlovi:
        m = mf.vrsta_oznake == "samo datum"
        delovi = mf.sirovo.loc[m, "datetime"].str.split("-", expand=True).astype(int)
        prvi_veci = (delovi[0] > 12).sum()
        drugi_veci = (delovi[1] > 12).sum()
        # Datum ponoći (MM-DD-YY) poredi se sa datumom sledećeg reda koji ima i vreme.
        sledeci = mf.t.where(mf.vrsta_oznake == "datum i vreme").bfill()
        sledeci_dan = sledeci[m].dt.normalize()
        mm_dd = mf.t[m]
        dd_mm = pd.to_datetime(mf.sirovo.loc[m, "datetime"], format="%d-%m-%y", errors="coerce")
        slaze_mm = (mm_dd == sledeci_dan).sum()
        slaze_dd = (dd_mm == sledeci_dan).sum()
        ima_sledeci = sledeci_dan.notna().sum()
        sati_ponoci = mf.t[m].dt.hour.eq(0).all()
        redovi.append([f"`{mf.ime}`", br(m.sum()), br(prvi_veci), br(drugi_veci),
                       f"{br(slaze_mm)} od {br(ima_sledeci)}", f"{br(slaze_dd)} od {br(ima_sledeci)}",
                       "da" if sati_ponoci else "ne"])
    L += ["Ako je prvi broj > 12, format ne može biti `MM-DD-YY`; ako je drugi broj > 12, ne može biti "
          "`DD-MM-YY`. Uz to je datum ponoći upoređen sa datumom sledećeg reda koji ima vreme.", ""]
    L += tabela(["Fajl", "Oznaka samo sa datumom", "Prvi broj > 12", "Drugi broj > 12",
                 "`MM-DD-YY` = dan sledećeg reda", "`DD-MM-YY` = dan sledećeg reda", "Sve su ponoć"], redovi,
                "lrrrrrl")
    ukupno_drugi = sum(int(r[3].replace(".", "")) for r in redovi)
    ukupno_prvi = sum(int(r[2].replace(".", "")) for r in redovi)
    if ukupno_prvi == 0 and ukupno_drugi > 0:
        L += [f"**Zaključak: format ponoći je `MM-DD-YY`** (mesec, dan, godina, kao i ostale oznake). "
              f"U {br(ukupno_drugi)} oznaka je drugi broj veći od 12, što isključuje `DD-MM-YY`, a prvi broj "
              f"nikad nije veći od 12.", ""]
    else:
        L += ["**Zaključak:** format ponoći nije jednoznačan; videti tabelu.", ""]

    L += ["### 3.4 Oznake koje nisu na pun sat", ""]
    redovi, minuti, sati_59 = [], Counter(), Counter()
    for mf in fajlovi:
        t = mf.t.dropna()
        van = t[t.dt.minute != 0]
        minuti.update(van.dt.minute.tolist())
        sati_59.update(van.dt.round("h").dt.hour.tolist())
        razlika = (van.dt.round("h") - van).abs().dt.total_seconds() / 60
        redovi.append([f"`{mf.ime}`", br(len(van)), pct(len(van), len(t)),
                       br(razlika.max()) + " min" if len(van) else "—"])
    L += tabela(["Fajl", "Oznaka van punog sata", "Udeo", "Najveća udaljenost od punog sata"], redovi)
    L += ["Minuti u tim oznakama: " + ", ".join(f"`:{m:02d}` ({br(n)})" for m, n in sorted(minuti.items()))
          + ". Sat posle zaokruživanja: " + ", ".join(f"{h:02d} ({br(n)})" for h, n in sorted(sati_59.items()))
          + ".", ""]

    L += ["### 3.5 Duplikati", ""]
    L += ["„Ista oznaka“ broji redove posle prvog sa istim tekstom oznake; „posle zaokruživanja“ broji "
          "redove posle prvog u istom zaokruženom satu. Vrste: tačna kopija (ceo red isti), sat 01 na dan "
          "povratka sata u SAD, sudar (različite oznake daju isti sat posle zaokruživanja).", ""]
    redovi, detalji = [], []
    for mf in fajlovi:
        ista_oznaka = mf.sirovo["datetime"].duplicated().sum()
        grupe = mf.sirovo.assign(_sat=mf.t_sat).groupby("_sat")
        visak = 0
        vrste = Counter()
        for sat, g in grupe:
            if len(g) < 2:
                continue
            visak += len(g) - 1
            kopija = len(g.drop(columns="_sat").drop_duplicates()) == 1
            oznake_iste = g["datetime"].nunique() == 1
            nov = sat.normalize() == dani_promene_sata_sad(sat.year)[1] and sat.hour == 1
            if not oznake_iste:
                vrsta = "sudar"
            elif kopija:
                vrsta = "tačna kopija"
            elif nov:
                vrsta = "sat 01, povratak sata"
            else:
                vrsta = "ista oznaka, različite vrednosti"
            vrste[vrsta] += len(g) - 1
            temp = pd.to_numeric(g["temp"], errors="coerce")
            detalji.append([f"`{mf.ime}`", vreme(sat), vrsta, br(len(g)),
                            br(temp.max() - temp.min(), 1) if temp.notna().sum() > 1 else "—"])
        redovi.append([f"`{mf.ime}`", br(ista_oznaka), br(visak),
                       ", ".join(f"{k}: {br(n)}" for k, n in sorted(vrste.items()))])
    L += tabela(["Fajl", "Ista oznaka", "Posle zaokruživanja", "Vrste"], redovi, "lrrl")
    L += ["Svi duplikati posle zaokruživanja:", ""]
    L += tabela(["Fajl", "Sat", "Vrsta", "Redova", "Razlika `temp` (°C)"], detalji, "lllrr")

    L += ["### 3.6 Nedostajući sati posle zaokruživanja", ""]
    redovi = []
    for mf in fajlovi:
        prisutni = pd.DatetimeIndex(mf.t_sat.dropna().unique())
        opseg = pd.date_range(prisutni.min(), prisutni.max(), freq="h")
        nedostaju = opseg.difference(prisutni)
        mart = dani_promene_sata_sad(opseg[0].year)[0]
        dst = [t for t in nedostaju if t.normalize() == mart and t.hour == 2]
        ostali = [t for t in nedostaju if t not in dst]
        redovi.append([f"`{mf.ime}`", br(len(nedostaju)), br(len(dst)),
                       ", ".join(vreme(t) for t in ostali) if ostali else "—"])
    L += tabela(["Fajl", "Nedostaje sati", "Od toga sat 02 u martu (SAD)", "Ostali"], redovi, "lrrl")
    return L


def odeljak_meteo_kolone(fajlovi: list[MeteoFajl]) -> list[str]:
    L = ["## 4. Meteorološke kolone", ""]
    sve_kolone = [k for k in fajlovi[0].sirovo.columns if k != "datetime"]
    brojne = [k for k in sve_kolone if k != "conditions"]
    godine = [int(mf.t_sat.dt.year.mode().iat[0]) for mf in fajlovi]

    L += ["### 4.1 Popunjenost po godini (udeo nepraznih ćelija u redovima fajla)", ""]
    redovi = []
    for k in sve_kolone:
        red = [f"`{k}`"]
        for mf in fajlovi:
            red.append(pct(mf.sirovo[k].notna().sum(), len(mf.sirovo)))
        ukupno = sum(mf.sirovo[k].notna().sum() for mf in fajlovi)
        red.append(br(ukupno))
        redovi.append(red)
    L += tabela(["Kolona"] + [str(g) for g in godine] + ["Nepraznih ukupno"], redovi)
    neparsirane = {k: sum(int((mf.sirovo[k].notna() & mf.brojevi[k].isna()).sum()) for mf in fajlovi)
                   for k in brojne}
    L += [("Sve neprazne ćelije brojnih kolona su brojevi."
           if not any(neparsirane.values()) else
           "Neprazne ćelije koje nisu broj: " + ", ".join(f"`{k}`: {n}" for k, n in neparsirane.items() if n))
          + f" Kolona `conditions` ima {br(pd.concat([mf.sirovo['conditions'] for mf in fajlovi]).nunique())} "
            f"različitih tekstova.", ""]

    sve = pd.concat([mf.brojevi.assign(_godina=g, _sat=mf.t_sat.dt.hour)
                     for mf, g in zip(fajlovi, godine)], ignore_index=True)

    L += ["### 4.2 Raspodela vrednosti (sve neprazne ćelije)", ""]
    redovi = []
    for k in brojne:
        s = sve[k].dropna()
        if s.empty:
            redovi.append([f"`{k}`", "0", "—", "—", "—", "—", "—", "—"])
            continue
        redovi.append([f"`{k}`", br(len(s)), broj_vrednosti(s.min()), br(np.percentile(s, 0.1), 2),
                       br(s.median(), 2), br(np.percentile(s, 99.9), 2), broj_vrednosti(s.max()),
                       METEO_JEDINICE.get(k, "")])
    L += tabela(["Kolona", "N", "Min", "Percentil 0,1", "Medijana", "Percentil 99,9", "Max", "Jedinica"],
                redovi, "lrrrrrrl")
    L += odeljak_jedinice(sve)

    L += ["### 4.3 Lažne vrednosti (šifre)", ""]
    L += ["Za svaku vrednost koja se ponavlja i liči na šifru: koliko puta se javlja u koloni i koliko "
          "odstupa od proseka prethodnog i sledećeg reda. Za poređenje je data medijana tog odstupanja "
          "za celu kolonu. Šifra se jako razlikuje od suseda; stvarno merenje ne.", ""]
    redovi = []
    for k in brojne:
        if sve[k].notna().sum() == 0:
            continue
        odst_sve = pd.concat([(mf.brojevi[k] - susedni_prosek(mf.brojevi[k])).abs() for mf in fajlovi])
        tipicno = odst_sve.median()
        for x in KANDIDATI_SIFRI:
            maska = pd.concat([mf.brojevi[k] == x for mf in fajlovi])
            if maska.sum() < 2:
                continue
            odst = odst_sve[maska.to_numpy()]
            g = SVE_GRANICE.get(k)
            van = g is not None and ((g[0] is not None and x < g[0]) or (g[1] is not None and x > g[1]))
            redovi.append([f"`{k}`", broj_vrednosti(x), br(maska.sum()), br(odst.median(), 2), br(tipicno, 2),
                           "van granica" if van else "u granicama"])
    L += tabela(["Kolona", "Vrednost", "Puta", "Medijana odstupanja od suseda", "Tipično za kolonu",
                 "Prema granicama iz odeljka 5"], redovi, "lrrrrl")

    L += ["Vrednosti van granica (odluka 3 za `temp`, `feelslike`, `humidity`; predlog iz odeljka 5 "
          "za ostale), po koloni i vrednosti:", ""]
    redovi = []
    for k in brojne:
        g = SVE_GRANICE.get(k)
        if g is None:
            continue
        s = sve[k]
        van = pd.Series(False, index=s.index)
        if g[0] is not None:
            van |= s < g[0]
        if g[1] is not None:
            van |= s > g[1]
        if van.any():
            vc = s[van].value_counts().sort_index()
            redovi.append([f"`{k}`", granica_tekst(g), br(van.sum()),
                           ", ".join(f"{broj_vrednosti(x)} ({br(n)})" for x, n in vc.items())])
    L += tabela(["Kolona", "Granice", "Van granica", "Vrednosti (puta)"], redovi, "llrl")

    L += ["Temperatura po godini (odluka 3):", ""]
    redovi = []
    for mf, g in zip(fajlovi, godine):
        t = mf.brojevi["temp"]
        donja, gornja = ODLUCENE_GRANICE["temp"]
        van = (t < donja) | (t > gornja)
        validne = t[~van & t.notna()]
        redovi.append([str(g), br(len(t)), br(t.isna().sum()), br(van.sum()),
                       f"{broj_vrednosti(validne.min())} … {broj_vrednosti(validne.max())}"])
    L += tabela(["Godina", "Redova", "Prazno", "Van −40 … 45 °C", "Opseg ostalih vrednosti (°C)"], redovi)

    L += ["**Izolovani skokovi unutar granica** (da li neka šifra ostaje posle granica): vrednost "
          "odstupa od proseka prethodnog i sledećeg reda više od praga, a prethodni i sledeći red se "
          "međusobno razlikuju manje od pola praga.", ""]
    redovi = []
    for k, prag in PRAGOVI_SKOKA.items():
        primeri = []
        for mf in fajlovi:
            s = mf.brojevi[k].copy()
            g = SVE_GRANICE[k]
            s[(s < g[0]) | (s > g[1])] = np.nan
            skok = ((s - susedni_prosek(s)).abs() > prag) & ((s.shift(1) - s.shift(-1)).abs() < prag / 2)
            primeri += [f"{vreme(mf.t_sat[i])}: {broj_vrednosti(s[i - 1])} → **{broj_vrednosti(s[i])}** → "
                        f"{broj_vrednosti(s[i + 1])}" for i in s.index[skok]]
        redovi.append([f"`{k}`", br(prag), br(len(primeri)), "; ".join(primeri) if primeri else "—"])
    L += tabela(["Kolona", "Prag", "Skokova", "Primeri (prethodni → vrednost → sledeći)"], redovi, "lrrl")
    L += ["Kod `visibility` i `cloudcover` nagli pad i povratak su mogući (pljusak, magla, prolazan "
          "oblak), pa se ne smatraju šiframa. Kod `humidity` je izolovana vrednost uvek tačno 0, što "
          "relativna vlažnost vazduha u prirodi nema (predlog izmene granice u odeljku 5).", ""]

    L += ["### 4.4 `solarradiation` i `solarenergy` po satu dana (odluka 16)", ""]
    od_2019 = sve[sve["_godina"] >= 2019]
    redovi = []
    for h in range(24):
        deo = od_2019[od_2019["_sat"] == h]
        red = [f"{h:02d}", br(len(deo)), pct(deo["solarradiation"].notna().sum(), len(deo)),
               pct(deo["solarenergy"].notna().sum(), len(deo)),
               pct((deo["uvindex"] == 0).sum(), len(deo))]
        prazno = deo[deo["solarradiation"].isna()]
        red.append(pct((prazno["uvindex"] == 0).sum(), len(prazno)) if len(prazno) else "—")
        redovi.append(red)
    L += [f"Redovi od 2019. nadalje (u 2018. su obe kolone prazne). Sat je sat posle zaokruživanja.", ""]
    L += tabela(["Sat", "Redova", "`solarradiation` popunjeno", "`solarenergy` popunjeno",
                 "`uvindex` = 0", "`uvindex` = 0 kad je `solarradiation` prazan"], redovi)
    prazno = od_2019[od_2019["solarradiation"].isna()]
    L += [f"Kada je `solarradiation` prazan (od 2019), `uvindex` je 0 u {pct((prazno['uvindex'] == 0).sum(), len(prazno))} "
          f"slučajeva; `solarradiation` i `solarenergy` su prazni u istim redovima: "
          f"{'da' if (od_2019['solarradiation'].isna() == od_2019['solarenergy'].isna()).all() else 'ne'}. "
          f"Najmanja upisana vrednost `solarradiation` je {broj_vrednosti(sve['solarradiation'].min())}, "
          f"pa nula nikad nije zapisana kao broj.", ""]

    L += odeljak_posebni_nalazi(fajlovi, sve)
    L += odeljak_temperatura(fajlovi)
    return L


def odeljak_jedinice(sve: pd.DataFrame) -> list[str]:
    """Provere iz podataka koje potvrđuju jedinice."""
    obe = sve[["solarradiation", "solarenergy"]].dropna()
    obe = obe[obe["solarradiation"] >= 100]
    kolicnik = (obe["solarenergy"] / obe["solarradiation"]).median()
    return [
        "Jedinice su metričke. Nazivi i redosled kolona odgovaraju satnim podacima servisa "
        "Visual Crossing; jedinice su potvrđene iz samih vrednosti:", "",
        f"- `temp`, `feelslike`, `dew`: medijana temperature {br(sve['temp'].median(), 1)}, a 99,9. percentil "
        f"{br(np.percentile(sve['temp'].dropna(), 99.9), 1)} odgovara °C (u °F bi to bilo hladno leto).",
        f"- `sealevelpressure`: medijana {br(sve['sealevelpressure'].median(), 1)} je u hPa (mb).",
        f"- `solarenergy` / `solarradiation` = {br(kolicnik, 5)} (medijana, za zračenje ≥ 100 W/m²), "
        f"a 3.600 s · 10⁻⁶ = 0,0036: `solarradiation` je u W/m², a `solarenergy` u MJ/m² za jedan sat.",
        f"- `precip` do {broj_vrednosti(sve['precip'].max())} za sat i `snow` do {broj_vrednosti(sve['snow'].max())}: "
        f"u inčima bi to bile nemoguće vrednosti, pa su mm i cm.",
        f"- `visibility`: najveća vrednost {broj_vrednosti(sve['visibility'].max())} se javlja u "
        f"{pct((sve['visibility'] == sve['visibility'].max()).sum(), sve['visibility'].notna().sum())} "
        f"popunjenih redova; to je gornja granica izvora (oko 10 milja), izražena u km.",
        f"- `windspeed`, `windgust`: medijane {br(sve['windspeed'].median(), 1)} i {br(sve['windgust'].median(), 1)} "
        f"odgovaraju km/h.",
        "",
    ]


def odeljak_posebni_nalazi(fajlovi: list[MeteoFajl], sve: pd.DataFrame) -> list[str]:
    L = ["### 4.5 Posebni nalazi", ""]

    # Nizovi iste pozitivne vrednosti `snow`: izvor dnevni zbir raspoređuje ravnomerno po satima.
    nizovi_snega = []
    ukupno_pozitivnih = 0
    for mf in fajlovi:
        sneg = mf.brojevi["snow"].to_numpy()
        ukupno_pozitivnih += int((sneg > 0).sum())
        novi = np.ones(len(sneg), dtype=bool)
        novi[1:] = sneg[1:] != sneg[:-1]
        ids = np.cumsum(novi)
        duz = np.bincount(ids)[ids]
        for i in np.unique(ids[(sneg > 0) & (duz >= 6)]):
            poz = np.flatnonzero(ids == i)
            a, b = int(poz[0]), int(poz[-1])
            nizovi_snega.append({
                "od": mf.t_sat[a], "do": mf.t_sat[b], "redova": len(poz), "snow": sneg[a],
                "zbir": sneg[a] * len(poz),
                "dubina_pre": mf.brojevi["snowdepth"].iat[a - 1] if a > 0 else np.nan,
                "dubina_max": mf.brojevi["snowdepth"].iloc[a:b + 1].max(),
                "temp": (mf.brojevi["temp"].iloc[a:b + 1].min(), mf.brojevi["temp"].iloc[a:b + 1].max()),
                "uslovi": ", ".join(f"„{u}“" for u in
                                    sorted(mf.sirovo["conditions"].iloc[a:b + 1].dropna().unique())),
            })
    u_nizovima = sum(n["redova"] for n in nizovi_snega)
    pocetni_sati = Counter(n["od"].hour for n in nizovi_snega)
    krajnji_sati = Counter(n["do"].hour for n in nizovi_snega)
    L += [f"**`snow` i `snowdepth`:** od {br(ukupno_pozitivnih)} redova sa `snow` > 0, {br(u_nizovima)} je u "
          f"{mn(len(nizovi_snega), 'niz', 'niza', 'nizova')} iste vrednosti dužine 6 ili više redova. Nizovi počinju u "
          + ", ".join(f"{h:02d} h ({br(n)})" for h, n in sorted(pocetni_sati.items()))
          + " i završavaju se u " + ", ".join(f"{h:02d} h ({br(n)})" for h, n in sorted(krajnji_sati.items()))
          + ". Izvor, dakle, dnevnu količinu snega (dan osmatranja od 09 do 08 h) raspoređuje ravnomerno "
            "po satima, a `snowdepth` u tim satima raste za isti iznos. Vrednost `snow` jeste satna (cm za "
            "sat), ali je zbir niza dnevna količina snega. Nizovi sa najvećim dnevnim zbirom:", ""]
    najveci = sorted(nizovi_snega, key=lambda n: -n["zbir"])[:5]
    L += tabela(["Od", "Do", "Redova", "`snow` (cm/h)", "Zbir (cm)", "`snowdepth` pre → najveći (cm)",
                 "`temp` (°C)", "`conditions`"],
                [[vreme(n["od"]), vreme(n["do"]), br(n["redova"]), broj_vrednosti(n["snow"]), br(n["zbir"], 1),
                  f"{broj_vrednosti(n['dubina_pre'])} → {broj_vrednosti(n['dubina_max'])}",
                  f"{broj_vrednosti(n['temp'][0])} … {broj_vrednosti(n['temp'][1])}", n["uslovi"]]
                 for n in najveci], "llrrrlll")
    sumnjivi = [n for n in nizovi_snega if n["zbir"] > REKORD_SNEGA_24H_CM]
    for n in sumnjivi:
        L += [f"Niz od {vreme(n['od'])} daje {br(n['zbir'], 0)} cm snega za {sati(n['redova'])}, više od "
              f"rekorda za 24 sata u SAD (oko {REKORD_SNEGA_24H_CM} cm), pri temperaturi "
              f"{broj_vrednosti(n['temp'][0])} … {broj_vrednosti(n['temp'][1])} °C, uz `conditions` {n['uslovi']}. "
              f"`snowdepth` za to vreme raste do {broj_vrednosti(n['dubina_max'])} cm, pa opada istim korakom. "
              f"To je gotovo sigurno greška u podacima. Fizičke granice je ne hvataju, jer je svaka satna "
              f"vrednost za sebe moguća. `snow` i `snowdepth` nisu u osnovnom skupu ulaza modela (odluka 16).", ""]

    gust = sve["windgust"].dropna()
    sa_udarom = sve["windgust"].notna()
    L += [f"**`windgust`:** najmanja upisana vrednost je {broj_vrednosti(gust.min())} km/h "
          f"({br((gust == gust.min()).sum())} puta), a medijana `windspeed` je "
          f"{br(sve.loc[sa_udarom, 'windspeed'].median(), 1)} km/h u redovima sa udarom i "
          f"{br(sve.loc[~sa_udarom, 'windspeed'].median(), 1)} km/h u redovima bez njega. Udar se upisuje "
          f"samo kad ga ima, pa prazno polje uglavnom znači „nema udara“, a ne nepoznatu vrednost.", ""]

    cc = sve["cloudcover"].dropna()
    vrh = cc.value_counts().head(8)
    L += [f"**`cloudcover`:** {br(cc.nunique())} različitih vrednosti; najčešće su "
          + ", ".join(f"{broj_vrednosti(x)} ({pct(n, len(cc), 0)})" for x, n in vrh.items())
          + ". Vrednosti su uglavnom stepenaste (oblačnost iz izveštaja stanica), pa se 65 ponavlja "
            "kao stvarna vrednost, a ne kao šifra.", ""]
    return L


def odeljak_temperatura(fajlovi: list[MeteoFajl]) -> list[str]:
    L = ["### 4.6 Temperatura posle granica i duplikata (odluka 3)", ""]
    serije = [satna_meteo(mf)["temp"] for mf in fajlovi]
    rupe = []
    for s in serije:
        for start, d in nizovi(s.isna().to_numpy()):
            rupe.append((s.index[start], d))
    duzine = Counter(d for _, d in rupe)
    L += [f"Satna serija svakog fajla (zaokruživanje, granice −40 … 45 °C, prosek duplikata, pun satni "
          f"opseg fajla). Nedostaje **{sati(sum(d for _, d in rupe))} u {rupa(len(rupe))}**; dužine rupa: "
          + ", ".join(f"{br(d)} h × {br(n)}" for d, n in sorted(duzine.items())) + ".", ""]
    duge = [(t, d) for t, d in rupe if d > 1]
    if duge:
        L += tabela(["Početak rupe", "Sati"], [[vreme(t), br(d)] for t, d in duge])
    padovi = []
    for s in serije:
        razlika = s.diff()
        for t in razlika.index[razlika < -8]:
            padovi.append([vreme(t), broj_vrednosti(s[t - pd.Timedelta(hours=1)]), broj_vrednosti(s[t]),
                           br(razlika[t], 1)])
    skokovi = sum(int((s.diff() > 8).sum()) for s in serije)
    L += [f"Promene temperature veće od 8 °C između dva uzastopna sata: pad {br(len(padovi))}, "
          f"porast {br(skokovi)}.", ""]
    L += tabela(["Sat", "Prethodni sat (°C)", "Sat (°C)", "Promena"], padovi, "lrrr")
    return L


# ---------------------------------------------------------------------------
# Predlog granica
# ---------------------------------------------------------------------------

def odeljak_granice(fajlovi: list[MeteoFajl]) -> list[str]:
    godine = [int(mf.t_sat.dt.year.mode().iat[0]) for mf in fajlovi]
    L = ["## 5. Predlog fizičkih granica (odluka 10)", ""]
    L += ["Granice su par (min, max) sa uključenim krajevima. Donja granica sledi iz fizike "
          "(nenegativna veličina, ugao, procenat), a gornja je fizički ili klimatski maksimum sa "
          "velikom rezervom iznad zabeleženih vrednosti, tako da odbacuje šifre (999, 55555537,2), a "
          "ne dira stvarne ekstreme. Broj nevažećih je broj ćelija u svim fajlovima koje bi granica "
          "proglasila nedostajućim. Za poređenje su dodate i granice koje su već odlučene (odluka 3), "
          "a za `humidity` i predlog izmene odlučene granice.", ""]
    redovi = []
    stavke = ([(k, "odlučeno", ODLUCENE_GRANICE[k], METEO_JEDINICE[k], "odluka 3") for k in ODLUCENE_GRANICE]
              + [(k, "predlog izmene", (p.donja, p.gornja), p.jedinica, p.obrazlozenje)
                 for k, p in PREDLOG_IZMENE.items()]
              + [(k, "predlog", (p.donja, p.gornja), p.jedinica, p.obrazlozenje)
                 for k, p in PREDLOG_GRANICA.items()])
    for k, status, (donja, gornja), jedinica, razlog in stavke:
        po_godini = []
        for mf in fajlovi:
            s = mf.brojevi[k]
            van = pd.Series(False, index=s.index)
            if donja is not None:
                van |= s < donja
            if gornja is not None:
                van |= s > gornja
            po_godini.append(int(van.sum()))
        sve = pd.concat([mf.brojevi[k] for mf in fajlovi]).dropna()
        redovi.append([f"`{k}`", status, br(donja) if donja is not None else "—",
                       br(gornja) if gornja is not None else "—", jedinica,
                       f"{broj_vrednosti(sve.min())} … {broj_vrednosti(sve.max())}" if len(sve) else "—",
                       f"**{br(sum(po_godini))}**", " / ".join(br(x) for x in po_godini), razlog])
    L += tabela(["Kolona", "Status", "Min", "Max", "Jedinica", "Opseg u podacima", "Nevažećih",
                 "Po godini (" + " / ".join(str(g) for g in godine) + ")", "Obrazloženje"],
                redovi, "lllrrlrrl")
    return L


# ---------------------------------------------------------------------------
# Praznici
# ---------------------------------------------------------------------------

def posebni_dani_sad(godine: list[int]) -> dict[pd.Timestamp, str]:
    """Američki praznici iz biblioteke `holidays` (sa pomerenim danima) i posebni dani iz odluke 14."""
    dani = {pd.Timestamp(d): n for d, n in holidays.US(years=godine, observed=True).items()}
    for g in godine:
        thx = [d for d, n in dani.items() if d.year == g and n == "Thanksgiving Day"]
        for d in thx:
            dani.setdefault(d + pd.Timedelta(days=1), NAZIV_DAN_POSLE_THANKSGIVINGA)
        dani.setdefault(pd.Timestamp(g, 12, 24), NAZIV_BADNJI_DAN)
        dani.setdefault(pd.Timestamp(g, 12, 31), NAZIV_STARA_GODINA)
    return dani


def odeljak_praznici(c: Ciscenje) -> list[str]:
    s = c.serija
    odnosi = dnevni_odnos(s)
    godine = sorted(set(s.index.year))
    posebni = posebni_dani_sad(godine)
    us_svi = {d for d, n in posebni.items() if n not in (NAZIV_BADNJI_DAN, NAZIV_STARA_GODINA)}
    dani = odnosi.index
    korona = (dani >= KORONA_OD) & (dani <= KORONA_DO)
    obican = ~dani.isin(list(posebni))
    radni = obican & (dani.day_of_week < 5)

    L = ["## 6. Praznici: odnos jutarnje i noćne potrošnje (odluke 1 i 14)", ""]
    L += [f"Odnos za dan = prosek sati {', '.join(f'{h:02d}' for h in JUTARNJI_SATI)} (interval "
          f"[07:00, 10:00)) / prosek sati {', '.join(f'{h:02d}' for h in NOCNI_SATI)} (interval [03:00, 05:00)), "
          f"iz satne serije posle pravila iz odluke 3, pre interpolacije. Dan kome nedostaje neki od tih "
          f"sati se preskače. „Radni dan“ je ponedeljak–petak koji nije ni jedan od dana iz tabele 6.2.", ""]

    L += ["### 6.1 Radni dani, subote i nedelje", ""]
    redovi = []
    for naziv, filter_g in [(str(g), dani.year == g) for g in godine] + [("sve bez korona-perioda", ~korona)]:
        red = [naziv]
        for maska in (radni, obican & (dani.day_of_week == 5), obican & (dani.day_of_week == 6)):
            x = odnosi[maska & filter_g]
            red += [br(x.mean(), 3), br(x.median(), 3), br(len(x))]
        redovi.append(red)
    L += tabela(["Period", "Radni: prosek", "medijana", "dana", "Subota: prosek", "medijana", "dana",
                 "Nedelja: prosek", "medijana", "dana"], redovi)

    L += ["### 6.2 Svaki američki praznik u podacima", ""]
    L += ["Biblioteka `holidays` (SAD, sa pomerenim danima, *observed*), uz dan posle Thanksgivinga, "
          "24. 12. i 31. 12. iz odluke 14. „Susedni radni dani“ je prosek odnosa radnih dana u ±7 dana.", ""]
    redovi = []
    po_nazivu: dict[str, list[float]] = {}
    for d in sorted(posebni):
        if d < s.index.min() or d > s.index.max():
            continue
        naziv = posebni[d]
        x = odnosi.get(d, np.nan)
        okolina = (dani >= d - pd.Timedelta(days=7)) & (dani <= d + pd.Timedelta(days=7)) & radni
        sused = odnosi[okolina].mean()
        u_koroni = KORONA_OD <= d <= KORONA_DO
        redovi.append([datum(d), DANI_U_SEDMICI[d.day_of_week], naziv, br(x, 2), br(sused, 2),
                       "da" if u_koroni else ""])
        if d.day_of_week < 5 and not np.isnan(x) and not u_koroni:
            po_nazivu.setdefault(osnovni_naziv(naziv), []).append(x)
    L += tabela(["Dan", "Dan u sedm.", "Naziv", "Odnos", "Susedni radni dani", "Korona"],
                redovi, "lllrrl")

    L += ["### 6.3 Pregled po nazivu (samo dani ponedeljak–petak, bez korona-perioda)", ""]
    redovi = [[n, br(len(x)), br(np.mean(x), 2), f"{br(min(x), 2)} … {br(max(x), 2)}"]
              for n, x in sorted(po_nazivu.items(), key=lambda kv: np.mean(kv[1]))]
    L += tabela(["Praznik", "Dana", "Prosek", "Opseg"], redovi, "lrrr")

    L += ["### 6.4 Praznici drugih zemalja (dokaz za region, odluka 1)", ""]
    L += ["Praznici Srbije i provincije Ontario (Kanada) koji nisu i američki praznici, samo radni dani "
          "(ponedeljak–petak) van korona-perioda:", ""]
    redovi = []
    for zemlja, kalendar in (("Srbija", holidays.RS(years=godine, language="en_US")),
                             ("Kanada (ON)", holidays.CA(years=godine, subdiv="ON", language="en_US"))):
        po, susedi = {}, {}
        for d, n in kalendar.items():
            d = pd.Timestamp(d)
            if d in us_svi or d.day_of_week >= 5 or KORONA_OD <= d <= KORONA_DO:
                continue
            x = odnosi.get(d, np.nan)
            if not np.isnan(x):
                okolina = (dani >= d - pd.Timedelta(days=7)) & (dani <= d + pd.Timedelta(days=7)) & radni
                po.setdefault(n, []).append(x)
                susedi.setdefault(n, []).append(odnosi[okolina].mean())
        for n, x in sorted(po.items(), key=lambda kv: np.mean(kv[1])):
            redovi.append([zemlja, n, br(len(x)), br(np.mean(x), 2), f"{br(min(x), 2)} … {br(max(x), 2)}",
                           br(np.mean(susedi[n]), 2)])
    L += tabela(["Zemlja", "Praznik", "Dana", "Prosek", "Opseg", "Susedni radni dani"], redovi, "llrrrr")
    return L


def osnovni_naziv(naziv: str) -> str:
    return naziv.replace(" (observed)", "")


# ---------------------------------------------------------------------------
# Glavni tok
# ---------------------------------------------------------------------------

def napravi_izvestaj(training: Path) -> str:
    pot = ucitaj_potrosnju(training / "Load Data")
    meteo = ucitaj_meteo(training / "Weather Data")
    c = primeni_pravila(pot)
    godine = sorted(set(pot.datumi_fajlova.year))
    us_praznici = {d for d, n in posebni_dani_sad(godine).items()
                   if n not in (NAZIV_BADNJI_DAN, NAZIV_STARA_GODINA)}

    L = ["# Profilisanje sirovih podataka", "",
         "*Fajl pravi skript `alati/profilisanje.py` (faza 1); ne menjati ručno. Ponovno pokretanje "
         "daje isti fajl.*", "",
         "Skript čita sirove CSV fajlove iz `Training/` i ništa ne upisuje u bazu. Vreme je lokalno, "
         "a sat se označava svojim početkom (odluka 12). Brojevi su zapisani sa tačkom za hiljade i "
         "zarezom za decimale; izvorne vrednosti iz fajlova (npr. šifre) su prepisane bez zaokruživanja.", ""]
    L += odeljak_potrosnja(pot, c, us_praznici)
    L += odeljak_pravila(pot, c)
    L += odeljak_meteo_oznake(meteo)
    L += odeljak_meteo_kolone(meteo)
    L += odeljak_granice(meteo)
    L += odeljak_praznici(c)
    while L and L[-1] == "":
        L.pop()
    return "\n".join(L) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Profilisanje sirovih CSV fajlova (faza 1).")
    parser.add_argument("--training", type=Path, default=PODRAZUMEVANI_TRAINING,
                        help="folder sa 'Load Data' i 'Weather Data' (podrazumevano Training/ u korenu)")
    parser.add_argument("--izlaz", type=Path, default=PODRAZUMEVANI_IZLAZ,
                        help="putanja izveštaja (podrazumevano docs/izvestaj/profilisanje.md)")
    args = parser.parse_args(argv)
    tekst = napravi_izvestaj(args.training)
    args.izlaz.parent.mkdir(parents=True, exist_ok=True)
    args.izlaz.write_text(tekst, encoding="utf-8", newline="\n")
    print(f"Izvestaj je upisan u {args.izlaz}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
