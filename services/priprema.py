"""Selekcija podataka, ulazi modela, skaliranje i podela (faza 3; dodatni ulazi faza 10).

Odluke: 3 i 4 (preskakanje sati, izuzeti periodi), 13 (skaliranje), 16 i 19 (izbor ulaza),
28 (redosled ulaza), 35 (ulazi se prave na jednom mestu), 44, 49 i 50 (dodatni ulazi).
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING

import joblib
import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler

from data_access import repozitorijum
from services.kalendar import kalendarske_karakteristike
from services.konfiguracija import (
    DOZVOLJENI_DODATNI_ULAZI,
    DOZVOLJENI_METEO_ULAZI,
    IZUZETI_PERIODI,
)
from services.tipovi import NevazeciZahtev

if TYPE_CHECKING:
    import sqlite3

# Pomak ulaza „isti sat pre 7 dana“ (ugovor, odeljak 8)
POMAK_SATI = 168
# Koliko sati pre prvog sata ulaza seže istorija dodatnih ulaza: pomaci do 4 sedmice (odluka 49)
ISTORIJA_SATI = 4 * POMAK_SATI

# Dodatni ulazi koji zavise od temperature; ostali zavise samo od potrošnje (ugovor, odeljak 8)
DODATNI_IZ_TEMP = ("temp_sr_24h", "temp_sr_72h", "temp_dan_pre_7d", "razlika_temp_7d")

_KALENDAR = ("sat_sin", "sat_cos", "dan_sin", "dan_cos", "mesec_sin", "mesec_cos",
             "vikend", "praznik")


def _dodatni(konfiguracija: dict) -> list[str]:
    """Dodatni ulazi konfiguracije (odluka 49); bez ključa `dodatni_ulazi` prazna lista."""
    return list(konfiguracija.get("dodatni_ulazi") or [])


def lista_ulaza(konfiguracija: dict) -> list[str]:
    """Vraća imena ulaza modela fiksnim redosledom (ugovor, odeljak 8; odluke 28 i 49).

    `sat_sin, sat_cos, dan_sin, dan_cos, mesec_sin, mesec_cos, vikend, praznik, [polupraznik],
    potrosnja_pre_7d`, pa `konfiguracija['meteo_ulazi']` redom, pa
    `konfiguracija['dodatni_ulazi']` redom (ključ nije obavezan).

    Baca `NevazeciZahtev` ako meteo ulaz nije u `DOZVOLJENI_METEO_ULAZI` (odluka 16), dodatni
    ulaz nije u `DOZVOLJENI_DODATNI_ULAZI` ili se neki ulaz ponavlja.
    """
    meteo = list(konfiguracija["meteo_ulazi"])
    nedozvoljeni = [k for k in meteo if k not in DOZVOLJENI_METEO_ULAZI]
    if nedozvoljeni:
        raise NevazeciZahtev(
            f"Meteorološki ulaz nije dozvoljen: {', '.join(map(str, nedozvoljeni))}. "
            f"Dozvoljeni su: {', '.join(DOZVOLJENI_METEO_ULAZI)}."
        )
    if len(set(meteo)) != len(meteo):
        raise NevazeciZahtev("Meteorološki ulazi se ne smiju ponavljati.")
    dodatni = _dodatni(konfiguracija)
    nedozvoljeni = [k for k in dodatni if k not in DOZVOLJENI_DODATNI_ULAZI]
    if nedozvoljeni:
        raise NevazeciZahtev(
            f"Dodatni ulaz nije dozvoljen: {', '.join(map(str, nedozvoljeni))}. "
            f"Dozvoljeni su: {', '.join(DOZVOLJENI_DODATNI_ULAZI)}."
        )
    if len(set(dodatni)) != len(dodatni):
        raise NevazeciZahtev("Dodatni ulazi se ne smiju ponavljati.")

    ulazi = list(_KALENDAR)
    if konfiguracija["polupraznik"]:
        ulazi.append("polupraznik")
    ulazi.append("potrosnja_pre_7d")
    return ulazi + meteo + dodatni


def napravi_ulaze(
    vremena: pd.DatetimeIndex,
    potrosnja_pre_7d: pd.Series,
    meteo: pd.DataFrame,
    konfiguracija: dict,
    zemlja: str,
    istorija: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Pravi ulaze modela; jedino mesto gde se oni prave (odluke 35 i 49).

    `potrosnja_pre_7d` i `meteo` su već pripremljeni (indeks = `vremena`). Dodaje kalendar i
    dodatne ulaze i vraća kolone tačno redom iz `lista_ulaza(konfiguracija)`, sa indeksom
    `vremena`. Koriste ga `skup_za_trening` i `pokreni_prognozu`.

    `meteo` sme imati i druge kolone; uzimaju se samo `konfiguracija['meteo_ulazi']`.
    `istorija` je potrebna samo ako konfiguracija ima dodatne ulaze: kolone `potrosnja` (samo
    potrošnja poznata u trenutku prognoze, NaN = nema podatka) i `temp` (popunjena
    temperatura, popunjava je pozivalac), indeks = pun satni opseg koji obuhvata bar
    `[vremena[0] − ISTORIJA_SATI, vremena[-1]]` (ugovor, odeljci 8 i 10).
    Drugačiji indeks, kolona koja nedostaje, istorija koja nedostaje ili prazna vrednost u
    ulazima su greška u programu (`ValueError`): pozivalac mora pre poziva da preskoči ili
    popuni nepotpune sate.
    """
    ulazi = lista_ulaza(konfiguracija)
    vremena = pd.DatetimeIndex(vremena, name="vreme")
    if not potrosnja_pre_7d.index.equals(vremena):
        raise ValueError("Indeks potrosnja_pre_7d mora biti jednak vremenima.")
    if not meteo.index.equals(vremena):
        raise ValueError("Indeks meteo podataka mora biti jednak vremenima.")
    meteo_ulazi = list(konfiguracija["meteo_ulazi"])
    nedostaju = [k for k in meteo_ulazi if k not in meteo.columns]
    if nedostaju:
        raise ValueError(f"Nedostaju meteo kolone: {nedostaju}")

    dodatni = _dodatni(konfiguracija)
    vrednosti_dodatnih = _dodatni_ulazi(vremena, istorija, dodatni) if dodatni else {}

    X = kalendarske_karakteristike(vremena, zemlja, bool(konfiguracija["polupraznik"]))
    X["potrosnja_pre_7d"] = potrosnja_pre_7d.to_numpy(dtype=float)
    for k in meteo_ulazi:
        X[k] = meteo[k].to_numpy(dtype=float)
    for k in dodatni:
        X[k] = vrednosti_dodatnih[k]
    X = X[ulazi]
    X.index.name = "vreme"

    prazne = X.columns[X.isna().any()].tolist()
    if prazne:
        raise ValueError(f"Ulazi modela imaju prazne vrednosti u kolonama: {prazne}")
    return X


# --- dodatni ulazi (odluke 44 i 49; definicije: ugovor, odeljak 8) --------------


def _vrednost_pre(serija: pd.Series, vremena: pd.DatetimeIndex, sati: int) -> np.ndarray:
    """Vrednost serije tačno `sati` sati pre svakog sata iz `vremena` (NaN ako je nema)."""
    return serija.reindex(vremena - pd.Timedelta(hours=sati)).to_numpy(dtype=float)


def _prosek_unazad(serija: pd.Series, vremena: pd.DatetimeIndex, prozor: int) -> np.ndarray:
    """Prosek serije u satima `[t − prozor + 1 h, t]`; prazne vrednosti se preskaču.

    Svaki prozor se računa posebno, pa rezultat ne zavisi od toga gde serija počinje (isti je
    u treningu i u prognozi). `serija` ima pun satni indeks koji obuhvata sve prozore.
    """
    vrednosti = serija.to_numpy(dtype=float)
    proseci = np.full(len(vrednosti), np.nan)
    if len(vrednosti) >= prozor:
        prozori = np.lib.stride_tricks.sliding_window_view(vrednosti, prozor)
        vazece = ~np.isnan(prozori)
        zbir = np.where(vazece, prozori, 0.0).sum(axis=1)
        broj = vazece.sum(axis=1)
        with np.errstate(invalid="ignore"):
            proseci[prozor - 1:] = np.where(broj > 0, zbir / np.maximum(broj, 1), np.nan)
    return pd.Series(proseci, index=serija.index).reindex(vremena).to_numpy(dtype=float)


def _dodatni_ulazi(vremena: pd.DatetimeIndex, istorija: pd.DataFrame | None,
                   imena: list[str]) -> dict[str, np.ndarray]:
    """Vrednosti dodatnih ulaza `imena` za sate `vremena`, iz istorije (ugovor, odeljak 8).

    Jedino mesto sa formulama dodatnih ulaza; poziva ga `napravi_ulaze`, a `skup_za_trening`
    i da bi preskočio sate sa praznim dodatnim ulazom (odluka 50). Prazna vrednost ostaje NaN.
    """
    if istorija is None:
        raise ValueError("Za dodatne ulaze potrebna je istorija potrošnje i temperature.")
    nedostaju = [k for k in ("potrosnja", "temp") if k not in istorija.columns]
    if nedostaju:
        raise ValueError(f"Istoriji nedostaju kolone: {nedostaju}")
    indeks = pd.DatetimeIndex(istorija.index)
    if len(indeks) == 0 or not indeks.equals(pd.date_range(indeks[0], indeks[-1], freq="h")):
        raise ValueError("Indeks istorije mora biti pun satni opseg.")
    if len(vremena) and (indeks[0] > vremena.min() - pd.Timedelta(hours=ISTORIJA_SATI)
                         or indeks[-1] < vremena.max()):
        raise ValueError(
            f"Istorija mora obuhvatiti bar {ISTORIJA_SATI} sati pre prvog sata ulaza i sve "
            "sate ulaza."
        )
    potrosnja = pd.Series(istorija["potrosnja"].to_numpy(dtype=float), index=indeks)
    temp = pd.Series(istorija["temp"].to_numpy(dtype=float), index=indeks)
    nedelja = POMAK_SATI

    rezultat = {}
    for ime in imena:
        if ime == "temp_sr_24h":
            v = _prosek_unazad(temp, vremena, 24)
        elif ime == "temp_sr_72h":
            v = _prosek_unazad(temp, vremena, 72)
        elif ime == "temp_dan_pre_7d":
            # prosek kalendarskog dana datum(t) − 7 = prosek 24 sata do 23:00 tog dana; prazne
            # vrednosti se preskaču (groupby().mean() bi zavisio od praznih vrednosti drugih dana)
            kraj_dana = vremena.normalize() - pd.Timedelta(days=7) + pd.Timedelta(hours=23)
            v = _prosek_unazad(temp, kraj_dana, 24)
        elif ime == "razlika_temp_7d":
            v = temp.reindex(vremena).to_numpy(dtype=float) - _vrednost_pre(temp, vremena, nedelja)
        elif ime == "potrosnja_pre_14d":
            # t − 336 h, pa t − 504 h, t − 672 h i na kraju t − 168 h
            v = np.full(len(vremena), np.nan)
            for sedmice in (2, 3, 4, 1):
                kandidat = _vrednost_pre(potrosnja, vremena, sedmice * nedelja)
                v = np.where(np.isnan(v), kandidat, v)
        elif ime == "prosek_4_sedmice":
            # prosek potrošnje pre 1–4 sedmice; nedostajuće se izostavljaju
            sedmice = pd.DataFrame(
                {s: _vrednost_pre(potrosnja, vremena, s * nedelja) for s in (1, 2, 3, 4)}
            )
            v = sedmice.mean(axis=1, skipna=True).to_numpy(dtype=float)
        else:
            raise ValueError(f"Nepoznat dodatni ulaz: {ime}")
        rezultat[ime] = v
    return rezultat


# --- pomoćne funkcije (koristi ih i prognoza, faza 5) ---------------------------


def _sati_perioda(od: date, do: date) -> pd.DatetimeIndex:
    """Svi sati od `od` 00:00 do `do` 23:00, uključivo (ugovor, odeljak 10)."""
    pocetak = pd.Timestamp(od)
    kraj = pd.Timestamp(do) + pd.Timedelta(hours=23)
    return pd.date_range(pocetak, kraj, freq="h", name="vreme")


def _potrosnja_po_satu(conn: sqlite3.Connection, od: pd.Timestamp,
                       do: pd.Timestamp) -> pd.Series:
    """Potrošnja za svaki sat od `od` do `do` (uključivo); sat bez reda ili sa NULL je NaN."""
    df = repozitorijum.citaj_potrosnju(conn, od, do)
    sati = pd.date_range(od, do, freq="h", name="vreme")
    return df.set_index("vreme")["opterecenje"].reindex(sati)


def _meteo_po_satu(conn: sqlite3.Connection, sati: pd.DatetimeIndex,
                   kolone: list[str]) -> pd.DataFrame:
    """Meteo kolone za date sate; sat bez reda ili sa NULL je NaN. Rupe se ne popunjavaju."""
    df = repozitorijum.citaj_meteo(conn, sati.min(), sati.max(), kolone=kolone)
    return df.set_index("vreme")[kolone].reindex(sati)


def _pomeri(potrosnja: pd.Series, sati: pd.DatetimeIndex, sati_pomaka: int) -> pd.Series:
    """Potrošnja tačno `sati_pomaka` sati pre svakog sata iz `sati` (indeks rezultata = `sati`).

    Pomak ide po satnom vremenu, ne po broju redova; sat koji nije u `potrosnja` je NaN.
    """
    izvor = sati - pd.Timedelta(hours=sati_pomaka)
    return pd.Series(potrosnja.reindex(izvor).to_numpy(dtype=float), index=sati,
                     name="potrosnja_pre_7d")


def _maska_izuzetih(sati: pd.DatetimeIndex, periodi=None) -> np.ndarray:
    """Tačno za sate unutar izuzetih perioda (odluka 4); periodi su celi dani, uključivo."""
    periodi = IZUZETI_PERIODI if periodi is None else periodi
    maska = np.zeros(len(sati), dtype=bool)
    for od, do in periodi:
        pocetak = pd.Timestamp(od)
        kraj = pd.Timestamp(do) + pd.Timedelta(hours=23)
        maska |= (sati >= pocetak) & (sati <= kraj)
    return maska


def _istorija_treninga(conn: sqlite3.Connection, sati: pd.DatetimeIndex,
                       potrosnja: pd.Series) -> pd.DataFrame:
    """Istorija za dodatne ulaze u treningu (odluka 49; ugovor, odeljak 8).

    Indeks je od `sati[0] − ISTORIJA_SATI` do `sati[-1]`. `potrosnja` je potrošnja iz baze.
    `temp` je popunjena temperatura: linearna interpolacija unutar podataka nad celom kolonom
    `temp` iz baze, od prvog meteo sata do kraja perioda, pa ivica pročitanog prozora ne
    menja vrednost. Ostale rupe (pre prve ili posle poslednje važeće vrednosti) ostaju NaN.
    """
    indeks = pd.date_range(sati[0] - pd.Timedelta(hours=ISTORIJA_SATI), sati[-1], freq="h",
                           name="vreme")
    temp = pd.Series(np.nan, index=indeks)
    m_od, _ = repozitorijum.opseg_meteo(conn)
    if m_od is not None and m_od <= sati[-1]:
        sve = pd.date_range(m_od, sati[-1], freq="h", name="vreme")
        temp = _meteo_po_satu(conn, sve, ["temp"])["temp"].astype(float)
        temp = temp.interpolate(limit_area="inside")
    return pd.DataFrame({"potrosnja": potrosnja.reindex(indeks).to_numpy(dtype=float),
                         "temp": temp.reindex(indeks).to_numpy(dtype=float)}, index=indeks)


def _pripremi_sate(conn: sqlite3.Connection, od: date, do: date,
                   konfiguracija: dict) -> tuple[pd.DataFrame, pd.DataFrame | None]:
    """Sati perioda sa razlozima preskakanja (`_sati_za_trening`) i istorija dodatnih ulaza.

    Istorija je `None` ako konfiguracija nema dodatne ulaze.
    """
    if od > do:
        raise NevazeciZahtev("Početni datum perioda je poslije krajnjeg datuma.")
    meteo_ulazi = list(konfiguracija["meteo_ulazi"])
    dodatni = _dodatni(konfiguracija)
    sati = _sati_perioda(od, do)
    unazad = ISTORIJA_SATI if dodatni else POMAK_SATI
    potrosnja = _potrosnja_po_satu(conn, sati[0] - pd.Timedelta(hours=unazad), sati[-1])

    df = pd.DataFrame(index=sati)
    df["opterecenje"] = potrosnja.reindex(sati)
    df["potrosnja_pre_7d"] = _pomeri(potrosnja, sati, POMAK_SATI)
    meteo = _meteo_po_satu(conn, sati, meteo_ulazi)
    for k in meteo_ulazi:
        df[k] = meteo[k]
    istorija = None
    if dodatni:
        istorija = _istorija_treninga(conn, sati, potrosnja)
        vrednosti = _dodatni_ulazi(sati, istorija, dodatni)
        for k in dodatni:
            df[k] = vrednosti[k]

    df["izuzet"] = _maska_izuzetih(sati)
    df["bez_cilja"] = df["opterecenje"].isna()
    df["bez_pomaka"] = df["potrosnja_pre_7d"].isna()
    df["bez_meteo"] = df[meteo_ulazi].isna().any(axis=1) if meteo_ulazi else False
    df["bez_dodatnih"] = df[dodatni].isna().any(axis=1) if dodatni else False
    df["koristi"] = ~(df["izuzet"] | df["bez_cilja"] | df["bez_pomaka"] | df["bez_meteo"]
                      | df["bez_dodatnih"])
    return df, istorija


def _sati_za_trening(conn: sqlite3.Connection, od: date, do: date,
                     konfiguracija: dict) -> pd.DataFrame:
    """Svi sati perioda sa ciljem, pomakom, meteo i dodatnim ulazima i razlozima preskakanja.

    Kolone: `opterecenje`, `potrosnja_pre_7d`, meteo ulazi, dodatni ulazi (ako ih konfiguracija
    ima), pa logičke kolone `izuzet`, `bez_cilja`, `bez_pomaka`, `bez_meteo`, `bez_dodatnih`
    (odluka 50) i `koristi` (sat ulazi u trening). Razlozi se preklapaju; `koristi` je tačno
    kada nijedan ne važi.
    """
    return _pripremi_sate(conn, od, do, konfiguracija)[0]


def skup_za_trening(
    conn: sqlite3.Connection, od: date, do: date, konfiguracija: dict, zemlja: str
) -> tuple[pd.DataFrame, pd.Series]:
    """Vraća `X` (kolone = `lista_ulaza`, indeks = vreme) i `y` (potrošnja) za trening.

    Period je od `od` 00:00 do `do` 23:00, uključivo. Izuzima `IZUZETI_PERIODI` (odluka 4) i
    preskače sate bez potrošnje i sate bez ulaza „isti sat pre 7 dana“ (odluka 3).
    Ulaze pravi `napravi_ulaze` (odluka 35).

    Preskaču se i sati kojima nedostaje neki meteo ulaz; meteo rupe se ovde ne popunjavaju
    (to radi samo prognoza, odluka 11). Dodatni ulazi se računaju iz istorije potrošnje
    (`ISTORIJA_SATI` unazad) i popunjene temperature (odluka 49); sat sa praznim dodatnim
    ulazom se preskače (odluka 50). Ako nijedan sat ne ostane, `X` i `y` su prazni.
    """
    lista_ulaza(konfiguracija)          # NevazeciZahtev pre čitanja baze
    sati, istorija = _pripremi_sate(conn, od, do, konfiguracija)
    izabrani = sati[sati["koristi"]]
    X = napravi_ulaze(izabrani.index, izabrani["potrosnja_pre_7d"], izabrani,
                      konfiguracija, zemlja, istorija)
    y = izabrani["opterecenje"].astype(float).rename("opterecenje")
    y.index.name = "vreme"
    return X, y


class Skaler:
    """Skaliranje ulaza `StandardScaler`-om i izlaza deljenjem prosekom (odluka 13).

    Čuva se u `scaler.joblib` kao `{'skaler_ulaza': StandardScaler, 'delilac': float}`
    (ugovor, odeljak 9).
    """

    def __init__(self, skaler_ulaza: StandardScaler | None = None,
                 delilac: float | None = None):
        self.skaler_ulaza = skaler_ulaza
        self.delilac = delilac

    def _proveri(self) -> None:
        if self.skaler_ulaza is None or self.delilac is None:
            raise ValueError("Skaler nije podešen: prvo pozvati fit ili ucitaj.")

    def fit(self, X, y) -> Skaler:
        """Računa parametre skaliranja iz trening skupa; vraća sebe."""
        y = np.asarray(y, dtype=float)
        if y.size == 0 or np.isnan(y).any():
            raise ValueError("y za skaliranje mora biti neprazan i bez praznih vrednosti.")
        delilac = float(y.mean())
        if not delilac > 0:
            raise ValueError(f"Prosek potrošnje mora biti pozitivan, a jeste {delilac}.")
        self.skaler_ulaza = StandardScaler().fit(X)
        self.delilac = delilac
        return self

    def transformisi_X(self, X) -> np.ndarray:
        """Skalira ulaze `StandardScaler`-om."""
        self._proveri()
        return self.skaler_ulaza.transform(X)

    def transformisi_y(self, y) -> np.ndarray:
        """Deli potrošnju deliocem (prosek potrošnje trening skupa)."""
        self._proveri()
        return np.asarray(y, dtype=float) / self.delilac

    def vrati_y(self, y_skalirano) -> np.ndarray:
        """Vraća skalirani izlaz u jedinice potrošnje (množi deliocem)."""
        self._proveri()
        return np.asarray(y_skalirano, dtype=float) * self.delilac

    def sacuvaj(self, putanja: Path) -> None:
        """Čuva skaler u `scaler.joblib`."""
        self._proveri()
        joblib.dump({"skaler_ulaza": self.skaler_ulaza, "delilac": float(self.delilac)},
                    Path(putanja))

    @staticmethod
    def ucitaj(putanja: Path) -> Skaler:
        """Učitava skaler iz `scaler.joblib`."""
        sadrzaj = joblib.load(Path(putanja))
        if not isinstance(sadrzaj, dict) or set(sadrzaj) != {"skaler_ulaza", "delilac"}:
            raise ValueError(f"Neispravan sadržaj fajla skalera: {putanja}")
        return Skaler(sadrzaj["skaler_ulaza"], float(sadrzaj["delilac"]))
