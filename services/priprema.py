"""Selekcija podataka, ulazi modela, skaliranje i podela (faza 3).

Odluke: 3 i 4 (preskakanje sati, izuzeti periodi), 13 (skaliranje), 16 i 19 (izbor ulaza),
28 (redosled ulaza), 35 (ulazi se prave na jednom mestu).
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
from services.konfiguracija import DOZVOLJENI_METEO_ULAZI, IZUZETI_PERIODI
from services.tipovi import NevazeciZahtev

if TYPE_CHECKING:
    import sqlite3

# Pomak ulaza „isti sat pre 7 dana“ (ugovor, odeljak 8)
POMAK_SATI = 168

_KALENDAR = ("sat_sin", "sat_cos", "dan_sin", "dan_cos", "mesec_sin", "mesec_cos",
             "vikend", "praznik")


def lista_ulaza(konfiguracija: dict) -> list[str]:
    """Vraća imena ulaza modela fiksnim redosledom (ugovor, odeljak 8; odluka 28).

    `sat_sin, sat_cos, dan_sin, dan_cos, mesec_sin, mesec_cos, vikend, praznik, [polupraznik],
    potrosnja_pre_7d`, pa `konfiguracija['meteo_ulazi']` redom.

    Baca `NevazeciZahtev` ako meteo ulaz nije u `DOZVOLJENI_METEO_ULAZI` ili se ponavlja
    (odluka 16).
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

    ulazi = list(_KALENDAR)
    if konfiguracija["polupraznik"]:
        ulazi.append("polupraznik")
    ulazi.append("potrosnja_pre_7d")
    return ulazi + meteo


def napravi_ulaze(
    vremena: pd.DatetimeIndex,
    potrosnja_pre_7d: pd.Series,
    meteo: pd.DataFrame,
    konfiguracija: dict,
    zemlja: str,
) -> pd.DataFrame:
    """Pravi ulaze modela; jedino mesto gde se oni prave (odluka 35).

    `potrosnja_pre_7d` i `meteo` su već pripremljeni (indeks = `vremena`). Dodaje kalendar i
    vraća kolone tačno redom iz `lista_ulaza(konfiguracija)`, sa indeksom `vremena`.
    Koriste ga `skup_za_trening` i `pokreni_prognozu`.

    `meteo` sme imati i druge kolone; uzimaju se samo `konfiguracija['meteo_ulazi']`.
    Drugačiji indeks, kolona koja nedostaje ili prazna vrednost u ulazima su greška u
    programu (`ValueError`): pozivalac mora pre poziva da preskoči ili popuni nepotpune sate.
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

    X = kalendarske_karakteristike(vremena, zemlja, bool(konfiguracija["polupraznik"]))
    X["potrosnja_pre_7d"] = potrosnja_pre_7d.to_numpy(dtype=float)
    for k in meteo_ulazi:
        X[k] = meteo[k].to_numpy(dtype=float)
    X = X[ulazi]
    X.index.name = "vreme"

    prazne = X.columns[X.isna().any()].tolist()
    if prazne:
        raise ValueError(f"Ulazi modela imaju prazne vrednosti u kolonama: {prazne}")
    return X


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


def _sati_za_trening(conn: sqlite3.Connection, od: date, do: date,
                     konfiguracija: dict) -> pd.DataFrame:
    """Svi sati perioda sa ciljem, pomakom, meteo ulazima i razlozima preskakanja.

    Kolone: `opterecenje`, `potrosnja_pre_7d`, meteo ulazi, pa logičke kolone `izuzet`,
    `bez_cilja`, `bez_pomaka`, `bez_meteo` i `koristi` (sat ulazi u trening). Razlozi se
    preklapaju; `koristi` je tačno kada nijedan ne važi.
    """
    if od > do:
        raise NevazeciZahtev("Početni datum perioda je poslije krajnjeg datuma.")
    meteo_ulazi = list(konfiguracija["meteo_ulazi"])
    sati = _sati_perioda(od, do)
    potrosnja = _potrosnja_po_satu(conn, sati[0] - pd.Timedelta(hours=POMAK_SATI), sati[-1])

    df = pd.DataFrame(index=sati)
    df["opterecenje"] = potrosnja.reindex(sati)
    df["potrosnja_pre_7d"] = _pomeri(potrosnja, sati, POMAK_SATI)
    meteo = _meteo_po_satu(conn, sati, meteo_ulazi)
    for k in meteo_ulazi:
        df[k] = meteo[k]

    df["izuzet"] = _maska_izuzetih(sati)
    df["bez_cilja"] = df["opterecenje"].isna()
    df["bez_pomaka"] = df["potrosnja_pre_7d"].isna()
    df["bez_meteo"] = df[meteo_ulazi].isna().any(axis=1) if meteo_ulazi else False
    df["koristi"] = ~(df["izuzet"] | df["bez_cilja"] | df["bez_pomaka"] | df["bez_meteo"])
    return df


def skup_za_trening(
    conn: sqlite3.Connection, od: date, do: date, konfiguracija: dict, zemlja: str
) -> tuple[pd.DataFrame, pd.Series]:
    """Vraća `X` (kolone = `lista_ulaza`, indeks = vreme) i `y` (potrošnja) za trening.

    Period je od `od` 00:00 do `do` 23:00, uključivo. Izuzima `IZUZETI_PERIODI` (odluka 4) i
    preskače sate bez potrošnje i sate bez ulaza „isti sat pre 7 dana“ (odluka 3).
    Ulaze pravi `napravi_ulaze` (odluka 35).

    Preskaču se i sati kojima nedostaje neki meteo ulaz; meteo rupe se ovde ne popunjavaju
    (to radi samo prognoza, odluka 11). Ako nijedan sat ne ostane, `X` i `y` su prazni.
    """
    lista_ulaza(konfiguracija)          # NevazeciZahtev pre čitanja baze
    sati = _sati_za_trening(conn, od, do, konfiguracija)
    izabrani = sati[sati["koristi"]]
    X = napravi_ulaze(izabrani.index, izabrani["potrosnja_pre_7d"], izabrani,
                      konfiguracija, zemlja)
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
