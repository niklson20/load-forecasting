"""Zajedničke klase rezultata i izuzeci (ugovor, odeljak 6; odluka 26)."""

from dataclasses import dataclass
from pathlib import Path

import pandas as pd


@dataclass
class IzvestajUvoza:
    """Rezultat uvoza jednog fajla; jedan red dnevnika uvoza (odluke 5, 21 i 34)."""

    fajl: str
    vrsta: str                      # 'potrosnja' | 'meteo'
    vreme_uvoza: pd.Timestamp       # postavlja servis, isto za sve fajlove jednog uvoza (odluka 34)
    od: pd.Timestamp | None
    do: pd.Timestamp | None
    broj_uvezenih: int
    broj_odbacenih: int
    broj_popunjenih: int
    broj_praznih: int
    napomena: str = ""


@dataclass
class Hiperparametri:
    """Hiperparametri mreže koje bira korisnik (odluka 7, faza 5 plana)."""

    neuroni: list[int]              # dužina = broj skrivenih slojeva (odluka 7)
    epohe: int
    batch: int
    stopa_ucenja: float
    aktivacija: str                 # 'relu' | 'tanh' | 'sigmoid' | 'elu'
    funkcija_gubitka: str           # 'mae' | 'mape'


@dataclass
class Metrike:
    """MAPE i MAE nad satima sa stvarnom vrednošću i prognozom (odluka 6)."""

    mape: float | None              # u procentima: 4.2 = 4,2 %
    mae: float | None
    n: int                          # broj sati nad kojima je računato
    ukupno: int                     # ukupan broj sati u periodu


@dataclass
class RezultatTreninga:
    """Rezultat jednog treninga (odluke 18 i 32)."""

    verzija: str | None             # None ako se ne čuva (eksperimenti)
    model: object
    skaler: object
    info: dict
    istorija: dict                  # keras History.history
    najbolja_epoha: int | None      # 1-indeksirano; None bez validacije
    metrike_validacije: Metrike | None


@dataclass
class OpisVerzije:
    """Jedna sačuvana verzija modela za izbor u interfejsu (odluka 18)."""

    naziv: str                      # 'model_v3'
    opis: str                       # npr. 'v3 — 2018 — 30.8.2021' (format: odluka 39)
    info: dict


@dataclass
class RezultatPrognoze:
    """Rezultat jednog pokretanja prognoze (odluke 5, 9 i 11)."""

    prognoza: pd.DataFrame          # [vreme, opterecenje]
    pokretanje_id: int
    csv_putanja: Path
    poruke: list[str]               # npr. o zameni potrošnje (odluka 11)


class NevazeciZahtev(Exception):
    """Pogrešan unos korisnika (npr. validacija se preklapa sa treningom, fajl u pogrešnom formatu).

    Poruka je ijekavska i namenjena korisniku (odluke 26 i 30).
    """


class PrognozaOdbijena(Exception):
    """Prognoza se ne pokreće (odluka 11). Poruka je ijekavska i namenjena korisniku."""
