"""Pravljenje ulaza modela u istraživanju: osnovni ulazi projekta plus registar dodatnih.

Osnovni ulazi i izbor sati poklapaju se sa `services.priprema.skup_za_trening` (to proverava
`provere.py`). Dodatni ulaz je funkcija `(podaci, sati) -> pd.Series` (indeks = `sati`)
registrovana dekoratorom `@dodatni_ulaz("ime")`; kolone dodatnih ulaza idu posle osnovnih,
redom iz `Spec.dodatni`.

Pravila za dodatni ulaz (dostupnost u trenutku prognoze):
- potrošnja sme samo iz sati `<= t - 168 h` (ili celih dana `datum(t) - 7`, ...);
- meteo sme iz bilo kog sata do kraja kalendarskog dana sata `t`; klizni proseci unazad;
- za sate koje osnova koristi ulaz ne sme biti NaN (popuniti ga, npr. `popuni_sedmicama`),
  da kandidat i osnova budu ocenjeni nad istim satima.
Svaki novi ulaz mora proći `proveri_curenje`.
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field
from datetime import date
from typing import Callable

import numpy as np
import pandas as pd

import okruzenje  # noqa: F401  (sys.path)
from services import priprema
from services.kalendar import kalendarske_karakteristike
from services.konfiguracija import (
    DOZVOLJENI_METEO_ULAZI,
    KONFIGURACIJA_MODELA,
    PODRAZUMEVANA_ZEMLJA,
)

POMAK_SATI = priprema.POMAK_SATI
# Koliko se potrošnje i meteo podataka čita pre prvog sata baze (pomaci do 672 h, proseci do 72 h)
REZERVA_SATI = 672


@dataclass(frozen=True)
class Podaci:
    """Sva potrošnja i svi dozvoljeni meteo podaci baze, po satu (NaN = nema vrednosti)."""

    potrosnja: pd.Series
    meteo: pd.DataFrame


@dataclass(frozen=True)
class Spec:
    """Specifikacija ulaza: osnovna konfiguracija projekta plus imena dodatnih ulaza."""

    meteo_ulazi: tuple[str, ...] = tuple(KONFIGURACIJA_MODELA["meteo_ulazi"])
    polupraznik: bool = bool(KONFIGURACIJA_MODELA["polupraznik"])
    dodatni: tuple[str, ...] = field(default_factory=tuple)

    def konfiguracija(self) -> dict:
        """Konfiguracija u obliku koji primaju servisi projekta."""
        return {"meteo_ulazi": list(self.meteo_ulazi), "polupraznik": self.polupraznik}

    def lista_ulaza(self) -> list[str]:
        return priprema.lista_ulaza(self.konfiguracija()) + list(self.dodatni)


OSNOVNA_SPEC = Spec()

# --- registar dodatnih ulaza --------------------------------------------------------------

REGISTAR: dict[str, Callable[[Podaci, pd.DatetimeIndex], pd.Series]] = {}


def dodatni_ulaz(ime: str):
    """Dekorator: registruje funkciju `(podaci, sati) -> pd.Series` pod imenom `ime`."""

    def registruj(funkcija):
        if ime in REGISTAR:
            raise ValueError(f"Ulaz '{ime}' je već registrovan.")
        REGISTAR[ime] = funkcija
        return funkcija

    return registruj


def pomeri(serija: pd.Series, sati: pd.DatetimeIndex, sati_pomaka: int) -> pd.Series:
    """Vrednost serije tačno `sati_pomaka` sati pre svakog sata iz `sati` (NaN ako je nema)."""
    izvor = sati - pd.Timedelta(hours=sati_pomaka)
    return pd.Series(serija.reindex(izvor).to_numpy(dtype=float), index=sati)


def popuni_sedmicama(serija: pd.Series, sati: pd.DatetimeIndex, sedmice=(1, 2, 3, 4)) -> pd.Series:
    """Vrednost pre 7 dana, a ako je nema, pre 14, 21, pa 28 dana (kao odluka 11 u prognozi)."""
    rezultat = pd.Series(np.nan, index=sati)
    for s in sedmice:
        kandidat = pomeri(serija, sati, 168 * s)
        rezultat = rezultat.where(rezultat.notna(), kandidat)
    return rezultat


def meteo_popunjen(podaci: Podaci, kolona: str) -> pd.Series:
    """Meteo kolona sa rupama popunjenim linearnom interpolacijom unutar podataka.

    Interpolacija gleda i sledeću važeću vrednost, pa ulaz napravljen od ovoga mora proći
    `proveri_curenje` (prolazi ako rupa ne seže preko kraja horizonta).
    """
    return podaci.meteo[kolona].interpolate(limit_area="inside")


def po_danu(serija: pd.Series, sati: pd.DatetimeIndex, pomak_dana: int, agregat: str) -> pd.Series:
    """Agregat (`mean`, `max`, `min`) serije po kalendarskom danu `datum(t) - pomak_dana`.

    NaN se preskaču; dan bez ijedne vrednosti daje NaN.
    """
    dnevno = serija.groupby(serija.index.normalize()).agg(agregat)
    dani = sati.normalize() - pd.Timedelta(days=pomak_dana)
    return pd.Series(dnevno.reindex(dani).to_numpy(dtype=float), index=sati)


def unazad(serija: pd.Series, sati: pd.DatetimeIndex, prozor_sati: int) -> pd.Series:
    """Prosek serije u prozoru `[t - prozor_sati + 1 h, t]` (unazad, NaN se preskaču)."""
    return serija.rolling(prozor_sati, min_periods=1).mean().reindex(sati)


# --- dodatni ulazi kandidata ------------------------------------------------------------

# K1: meteo u satu pomaka
@dodatni_ulaz("temp_pre_7d")
def _temp_pre_7d(podaci: Podaci, sati: pd.DatetimeIndex) -> pd.Series:
    """temp(t - 168 h)."""
    return pomeri(meteo_popunjen(podaci, "temp"), sati, 168)


@dodatni_ulaz("razlika_temp_7d")
def _razlika_temp_7d(podaci: Podaci, sati: pd.DatetimeIndex) -> pd.Series:
    """temp(t) - temp(t - 168 h)."""
    temp = meteo_popunjen(podaci, "temp")
    return temp.reindex(sati) - pomeri(temp, sati, 168)


@dodatni_ulaz("feelslike_pre_7d")
def _feelslike_pre_7d(podaci: Podaci, sati: pd.DatetimeIndex) -> pd.Series:
    """feelslike(t - 168 h)."""
    return pomeri(meteo_popunjen(podaci, "feelslike"), sati, 168)


@dodatni_ulaz("temp_dan_pre_7d")
def _temp_dan_pre_7d(podaci: Podaci, sati: pd.DatetimeIndex) -> pd.Series:
    """Dnevni prosek temperature dana `datum(t) - 7`."""
    return po_danu(meteo_popunjen(podaci, "temp"), sati, 7, "mean")


# K2: toplotna inercija
@dodatni_ulaz("temp_sr_24h")
def _temp_sr_24h(podaci: Podaci, sati: pd.DatetimeIndex) -> pd.Series:
    """Prosek temperature u `[t - 23 h, t]`."""
    return unazad(meteo_popunjen(podaci, "temp"), sati, 24)


@dodatni_ulaz("temp_sr_72h")
def _temp_sr_72h(podaci: Podaci, sati: pd.DatetimeIndex) -> pd.Series:
    """Prosek temperature u `[t - 71 h, t]`."""
    return unazad(meteo_popunjen(podaci, "temp"), sati, 72)


@dodatni_ulaz("temp_max_dan")
def _temp_max_dan(podaci: Podaci, sati: pd.DatetimeIndex) -> pd.Series:
    """Najviša temperatura kalendarskog dana sata `t` (ceo dan je u horizontu poznat)."""
    return po_danu(meteo_popunjen(podaci, "temp"), sati, 0, "max")


@dodatni_ulaz("temp_min_dan")
def _temp_min_dan(podaci: Podaci, sati: pd.DatetimeIndex) -> pd.Series:
    """Najniža temperatura kalendarskog dana sata `t`."""
    return po_danu(meteo_popunjen(podaci, "temp"), sati, 0, "min")


# K3: stepen-sati (temperatura je u °C: −8,9 … 36,6 u ocenjenim satima)
@dodatni_ulaz("cdh18")
def _cdh18(podaci: Podaci, sati: pd.DatetimeIndex) -> pd.Series:
    """max(temp - 18, 0)."""
    return (meteo_popunjen(podaci, "temp").reindex(sati) - 18).clip(lower=0)


@dodatni_ulaz("cdh21")
def _cdh21(podaci: Podaci, sati: pd.DatetimeIndex) -> pd.Series:
    """max(temp - 21, 0)."""
    return (meteo_popunjen(podaci, "temp").reindex(sati) - 21).clip(lower=0)


@dodatni_ulaz("hdh18")
def _hdh18(podaci: Podaci, sati: pd.DatetimeIndex) -> pd.Series:
    """max(18 - temp, 0)."""
    return (18 - meteo_popunjen(podaci, "temp").reindex(sati)).clip(lower=0)


# K4: više sedmica unazad
@dodatni_ulaz("potrosnja_pre_14d")
def _potrosnja_pre_14d(podaci: Podaci, sati: pd.DatetimeIndex) -> pd.Series:
    """potrošnja(t - 336 h); ako je nema, pre 21 pa 28 dana, pa pre 7 dana (odluka 11)."""
    p = popuni_sedmicama(podaci.potrosnja, sati, sedmice=(2, 3, 4))
    return p.where(p.notna(), pomeri(podaci.potrosnja, sati, 168))


@dodatni_ulaz("prosek_4_sedmice")
def _prosek_4_sedmice(podaci: Podaci, sati: pd.DatetimeIndex) -> pd.Series:
    """Prosek potrošnje u `t - 168, -336, -504, -672 h`; nedostajuće se izostavljaju."""
    vrednosti = pd.concat([pomeri(podaci.potrosnja, sati, 168 * s) for s in (1, 2, 3, 4)], axis=1)
    return vrednosti.mean(axis=1, skipna=True)


# K5: nivo prošlonedeljnog dana
@dodatni_ulaz("potrosnja_dan_pre_7d_prosek")
def _potrosnja_dan_pre_7d_prosek(podaci: Podaci, sati: pd.DatetimeIndex) -> pd.Series:
    """Prosek potrošnje celog kalendarskog dana `datum(t) - 7`."""
    return po_danu(podaci.potrosnja, sati, 7, "mean")


@dodatni_ulaz("potrosnja_dan_pre_7d_max")
def _potrosnja_dan_pre_7d_max(podaci: Podaci, sati: pd.DatetimeIndex) -> pd.Series:
    """Maksimum potrošnje celog kalendarskog dana `datum(t) - 7`."""
    return po_danu(podaci.potrosnja, sati, 7, "max")


# K6: praznici u okolini
def _praznik(sati: pd.DatetimeIndex, pomak_sati: int) -> pd.Series:
    from services.kalendar import oznake_praznika

    izvor = pd.DatetimeIndex(sati - pd.Timedelta(hours=pomak_sati))
    oznake = oznake_praznika(izvor, PODRAZUMEVANA_ZEMLJA)["praznik"]
    return pd.Series(oznake.to_numpy(dtype=float), index=sati)


@dodatni_ulaz("praznik_pre_7d")
def _praznik_pre_7d(podaci: Podaci, sati: pd.DatetimeIndex) -> pd.Series:
    """1 ako je sat `t - 168 h` bio praznik (tada je `potrosnja_pre_7d` neobično niska)."""
    return _praznik(sati, 168)


@dodatni_ulaz("dan_pre_praznika")
def _dan_pre_praznika(podaci: Podaci, sati: pd.DatetimeIndex) -> pd.Series:
    """1 ako je sledeći dan praznik."""
    return _praznik(sati, -24)


@dodatni_ulaz("dan_posle_praznika")
def _dan_posle_praznika(podaci: Podaci, sati: pd.DatetimeIndex) -> pd.Series:
    """1 ako je prethodni dan bio praznik."""
    return _praznik(sati, 24)


@dodatni_ulaz("NAMERNO_LOSE_potrosnja_pre_24h")
def _potrosnja_pre_24h(podaci: Podaci, sati: pd.DatetimeIndex) -> pd.Series:
    """Namerno nedozvoljen ulaz (`t - 24 h`); služi samo da provera curenja pokaže da radi."""
    return pomeri(podaci.potrosnja, sati, 24)


# --- podaci ------------------------------------------------------------------------------


def ucitaj_podatke(conn) -> Podaci:
    """Čita svu potrošnju i sve dozvoljene meteo kolone iz (kopije) baze."""
    from data_access import repozitorijum

    od_p, do_p = repozitorijum.opseg_potrosnje(conn)
    od_m, do_m = repozitorijum.opseg_meteo(conn)
    pocetak = min(od_p, od_m) - pd.Timedelta(hours=REZERVA_SATI)
    kraj = max(do_p, do_m)
    sati = pd.date_range(pocetak, kraj, freq="h", name="vreme")
    potrosnja = priprema._potrosnja_po_satu(conn, sati[0], sati[-1])
    meteo = priprema._meteo_po_satu(conn, sati, list(DOZVOLJENI_METEO_ULAZI))
    return Podaci(potrosnja=potrosnja, meteo=meteo)


def odseci(podaci: Podaci, t0: pd.Timestamp, horizont_sati: int = 168) -> Podaci:
    """Podaci kakvi su poznati u trenutku prognoze `t0`: potrošnja od `t0` i meteo posle
    `t0 + horizont - 1 h` postaju NaN."""
    t0 = pd.Timestamp(t0)
    potrosnja = podaci.potrosnja.copy()
    potrosnja[potrosnja.index >= t0] = np.nan
    meteo = podaci.meteo.copy()
    meteo.loc[meteo.index > t0 + pd.Timedelta(hours=horizont_sati - 1)] = np.nan
    return Podaci(potrosnja=potrosnja, meteo=meteo)


# --- ulazi -------------------------------------------------------------------------------


def ulazi_za_sate(podaci: Podaci, sati: pd.DatetimeIndex, spec: Spec = OSNOVNA_SPEC,
                  zemlja: str = PODRAZUMEVANA_ZEMLJA) -> pd.DataFrame:
    """Svi ulazi za date sate, bez preskakanja (NaN gde podatak ne postoji)."""
    sati = pd.DatetimeIndex(sati, name="vreme")
    X = kalendarske_karakteristike(sati, zemlja, spec.polupraznik)
    X["potrosnja_pre_7d"] = pomeri(podaci.potrosnja, sati, POMAK_SATI).to_numpy()
    meteo = podaci.meteo.reindex(sati)
    for k in spec.meteo_ulazi:
        X[k] = meteo[k].to_numpy(dtype=float)
    for ime in spec.dodatni:
        if ime not in REGISTAR:
            raise KeyError(f"Dodatni ulaz '{ime}' nije registrovan u ulazi.REGISTAR.")
        vrednost = REGISTAR[ime](podaci, sati)
        if not vrednost.index.equals(sati):
            raise ValueError(f"Ulaz '{ime}' mora imati indeks jednak `sati`.")
        X[ime] = vrednost.to_numpy(dtype=float)
    X = X[spec.lista_ulaza()]
    X.index.name = "vreme"
    return X


def skup(podaci: Podaci, od: date, do: date, spec: Spec = OSNOVNA_SPEC,
         zemlja: str = PODRAZUMEVANA_ZEMLJA) -> tuple[pd.DataFrame, pd.Series]:
    """`X, y` za period od `od` 00:00 do `do` 23:00, sa izborom sati kao `skup_za_trening`.

    Preskaču se sati u izuzetim periodima (samo kao cilj, odluka 38), bez potrošnje, bez
    pomaka od 168 h i bez osnovnih meteo ulaza. Dodatni ulazi ne smeju izbaciti sat: ako je
    neki NaN na satu koji osnova koristi, to je greška (`ValueError`).
    """
    sati = priprema._sati_perioda(od, do)
    X = ulazi_za_sate(podaci, sati, spec, zemlja)
    y = podaci.potrosnja.reindex(sati)
    osnovni_meteo = list(spec.meteo_ulazi)
    koristi = (
        ~priprema._maska_izuzetih(sati)
        & y.notna().to_numpy()
        & X["potrosnja_pre_7d"].notna().to_numpy()
        & (X[osnovni_meteo].notna().all(axis=1).to_numpy() if osnovni_meteo else True)
    )
    X, y = X[koristi], y[koristi]
    if spec.dodatni:
        prazni = X[list(spec.dodatni)].isna().sum()
        prazni = prazni[prazni > 0]
        if len(prazni):
            raise ValueError(f"Dodatni ulazi imaju NaN na satima osnove ({od} – {do}): "
                             f"{prazni.to_dict()}. Popuniti ih (npr. popuni_sedmicama).")
    y = y.astype(float).rename("opterecenje")
    y.index.name = "vreme"
    return X, y


# --- provera curenja ----------------------------------------------------------------------


def proveri_curenje(podaci: Podaci, spec: Spec, pocetci: list[pd.Timestamp],
                    zemlja: str = PODRAZUMEVANA_ZEMLJA) -> list[str]:
    """Za svaki početak prognoze `t0` poredi ulaze 168 sati iz punih i iz odsečenih podataka.

    Vraća listu opisa razlika (prazna lista = prošao). Porede se svi sati prozora, i oni koje
    trening preskače.
    """
    greske = []
    for t0 in pocetci:
        t0 = pd.Timestamp(t0)
        sati = pd.date_range(t0, t0 + pd.Timedelta(hours=167), freq="h", name="vreme")
        puni = ulazi_za_sate(podaci, sati, spec, zemlja)
        odseceni = ulazi_za_sate(odseci(podaci, t0), sati, spec, zemlja)
        try:
            pd.testing.assert_frame_equal(puni, odseceni)
        except AssertionError:
            razlika = ~((puni == odseceni) | (puni.isna() & odseceni.isna()))
            kolone = razlika.any()
            opis = ", ".join(f"{k} ({int(razlika[k].sum())} sati)" for k in kolone[kolone].index)
            greske.append(f"{t0:%Y-%m-%d %H:%M}: {opis}")
    return greske


def zameni(spec: Spec, **izmene) -> Spec:
    """Kopija specifikacije sa izmenama (npr. `zameni(OSNOVNA_SPEC, dodatni=("x",))`)."""
    return dataclasses.replace(spec, **izmene)
