"""Praznici i kalendarske karakteristike (faza 3).

Odluke: 1 (zemlja praznika je postavka), 14 (praznici i polupraznici), 28 (kodiranje ulaza).
"""

from datetime import timedelta

import holidays
import numpy as np
import pandas as pd

from services.konfiguracija import POLUPRAZNICI_US, PRAZNICI_US
from services.tipovi import NevazeciZahtev

# Naziv Thanksgivinga u biblioteci; dan posle njega je polupraznik (odluka 14).
_THANKSGIVING = "Thanksgiving Day"


def _kalendar_zemlje(zemlja: str, godine: range) -> holidays.HolidayBase:
    """Praznici zemlje za date godine; za SAD na engleskom, da bi nazivi bili kao u konstantama."""
    try:
        if zemlja == "US":
            return holidays.country_holidays("US", years=godine, language="en_US")
        return holidays.country_holidays(zemlja, years=godine)
    except NotImplementedError:
        raise NevazeciZahtev(f"Nepoznata zemlja za kalendar praznika: {zemlja!r}.") from None


def oznake_praznika(datumi: pd.DatetimeIndex, zemlja: str) -> pd.DataFrame:
    """Vraća kolone `[praznik, polupraznik]` (0 ili 1) za svaki datum.

    Za SAD se praznici i polupraznici biraju po nazivu iz `PRAZNICI_US` i `POLUPRAZNICI_US`,
    uključujući pomerene (*observed*) dane; dan posle Thanksgivinga se računa u kodu. Za drugu
    zemlju svi njeni praznici idu u `praznik`, a `polupraznik` je 0 (odluka 14).

    `datumi` mogu biti i satna vremena; gleda se samo datum. Indeks rezultata je `datumi`.
    """
    datumi = pd.DatetimeIndex(datumi)
    dani = datumi.normalize()
    praznik = np.zeros(len(datumi), dtype="int64")
    polupraznik = np.zeros(len(datumi), dtype="int64")

    if len(datumi):
        # Godina više sa obe strane: pomereni dan može da pređe u susednu godinu (npr. 31. 12.).
        godine = range(dani.min().year - 1, dani.max().year + 2)
        kalendar = _kalendar_zemlje(zemlja, godine)

        dani_praznika, dani_polupraznika = set(), set()
        for d in kalendar:
            nazivi = kalendar.get_list(d)
            if zemlja != "US":
                dani_praznika.add(d)
                continue
            if any(n in PRAZNICI_US for n in nazivi):
                dani_praznika.add(d)
            if any(n in POLUPRAZNICI_US for n in nazivi):
                dani_polupraznika.add(d)
            if _THANKSGIVING in nazivi:
                dani_polupraznika.add(d + timedelta(days=1))

        samo_datum = dani.date
        praznik = np.fromiter((d in dani_praznika for d in samo_datum), dtype="int64",
                              count=len(datumi))
        polupraznik = np.fromiter((d in dani_polupraznika for d in samo_datum), dtype="int64",
                                  count=len(datumi))

    return pd.DataFrame({"praznik": praznik, "polupraznik": polupraznik}, index=datumi)


def _ciklus(k: np.ndarray, period: int) -> tuple[np.ndarray, np.ndarray]:
    """Sinus i kosinus ugla `2π · k / period` (odluka 28)."""
    ugao = 2 * np.pi * np.asarray(k, dtype=float) / period
    return np.sin(ugao), np.cos(ugao)


def kalendarske_karakteristike(
    vremena: pd.DatetimeIndex, zemlja: str, sa_polupraznikom: bool
) -> pd.DataFrame:
    """Vraća kalendarske ulaze za svaki sat (ugovor, odeljak 8; odluka 28).

    Kolone: `sat_sin`, `sat_cos`, `dan_sin`, `dan_cos`, `mesec_sin`, `mesec_cos`, `vikend`,
    `praznik` i, ako je `sa_polupraznikom`, `polupraznik`. Ugao je `2π · k / P`.

    Sat `k` = 0–23, `P` = 24; dan u sedmici `k` = 0–6 (0 = ponedeljak), `P` = 7; mesec
    `k` = mesec − 1, `P` = 12. `vikend` = subota ili nedelja. Indeks rezultata je `vremena`.
    """
    vremena = pd.DatetimeIndex(vremena)
    sat_sin, sat_cos = _ciklus(vremena.hour, 24)
    dan_sin, dan_cos = _ciklus(vremena.day_of_week, 7)
    mesec_sin, mesec_cos = _ciklus(vremena.month - 1, 12)
    praznici = oznake_praznika(vremena, zemlja)

    kolone = {
        "sat_sin": sat_sin, "sat_cos": sat_cos,
        "dan_sin": dan_sin, "dan_cos": dan_cos,
        "mesec_sin": mesec_sin, "mesec_cos": mesec_cos,
        "vikend": (vremena.day_of_week >= 5).astype("int64"),
        "praznik": praznici["praznik"].to_numpy(),
    }
    if sa_polupraznikom:
        kolone["polupraznik"] = praznici["polupraznik"].to_numpy()
    return pd.DataFrame(kolone, index=vremena)
