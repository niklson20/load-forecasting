"""Pravljenje i trening neuronske mreže (faza 4).

Odluke: 4 (seed), 7 (neuroni po sloju), 13 (skaliranje), 15 (trening u aplikaciji),
18 (nova verzija), 19 (konfiguracija modela), 28 (`info.json`), 32 (validacija).
"""

from __future__ import annotations

import copy
import dataclasses
import math
import random
from datetime import date
from importlib import metadata
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
import pandas as pd

from services import priprema
from services.konfiguracija import (
    AKTIVACIJE,
    FUNKCIJE_GUBITKA,
    IZUZETI_PERIODI,
    KONFIGURACIJA_MODELA,
    PODRAZUMEVANA_ZEMLJA,
    SEED,
)
from services.metrike import izracunaj_metrike
from services.priprema import Skaler
from services.tipovi import Hiperparametri, Metrike, NevazeciZahtev, RezultatTreninga
from services.verzije_modela import sacuvaj_novu_verziju

if TYPE_CHECKING:
    import sqlite3

    import keras

# Biblioteke čije se verzije upisuju u info.json (odluka 28)
_BIBLIOTEKE = ("tensorflow", "keras", "scikit-learn", "holidays")


def postavi_seed(seed: int) -> None:
    """Postavlja početnu vrednost za Python `random`, numpy i TensorFlow (odluka 4)."""
    import keras

    random.seed(seed)
    np.random.seed(seed)
    keras.utils.set_random_seed(seed)      # postavlja i random, numpy i TensorFlow


# --- provere zahteva ------------------------------------------------------------


def _ceo_pozitivan(x) -> bool:
    return isinstance(x, (int, np.integer)) and not isinstance(x, bool) and x > 0


def _proveri_hiperparametre(hp: Hiperparametri) -> None:
    """Baca `NevazeciZahtev` ako neki hiperparametar nije iz dozvoljenih vrednosti."""
    neuroni = list(hp.neuroni) if isinstance(hp.neuroni, (list, tuple)) else None
    if not neuroni:
        raise NevazeciZahtev("Mreža mora imati bar jedan skriveni sloj.")
    if not all(_ceo_pozitivan(n) for n in neuroni):
        raise NevazeciZahtev("Broj neurona u svakom sloju mora biti cio broj veći od nule.")
    if not _ceo_pozitivan(hp.epohe):
        raise NevazeciZahtev("Broj epoha mora biti cio broj veći od nule.")
    if not _ceo_pozitivan(hp.batch):
        raise NevazeciZahtev("Veličina batch-a mora biti cio broj veći od nule.")
    stopa = hp.stopa_ucenja
    if (isinstance(stopa, bool) or not isinstance(stopa, (int, float, np.number))
            or not math.isfinite(stopa) or stopa <= 0):
        raise NevazeciZahtev("Stopa učenja mora biti broj veći od nule.")
    if hp.aktivacija not in AKTIVACIJE:
        raise NevazeciZahtev(
            f"Aktivaciona funkcija nije dozvoljena: {hp.aktivacija}. "
            f"Dozvoljene su: {', '.join(AKTIVACIJE)}."
        )
    if hp.funkcija_gubitka not in FUNKCIJE_GUBITKA:
        raise NevazeciZahtev(
            f"Funkcija gubitka nije dozvoljena: {hp.funkcija_gubitka}. "
            f"Dozvoljene su: {', '.join(FUNKCIJE_GUBITKA)}."
        )


def _proveri_periode(od: date, do: date, validacija_od: date | None,
                     validacija_do: date | None) -> bool:
    """Proverava periode treninga i validacije (odluka 32); vraća da li je validacija zadata."""
    if od >= do:
        raise NevazeciZahtev("Početni datum treninga mora biti prije krajnjeg datuma.")
    if (validacija_od is None) != (validacija_do is None):
        raise NevazeciZahtev("Za validaciju zadajte oba datuma ili nijedan.")
    if validacija_od is None:
        return False
    if validacija_od > validacija_do:
        raise NevazeciZahtev("Početni datum validacije mora biti prije krajnjeg datuma.")
    if validacija_od <= do:
        raise NevazeciZahtev(
            "Period validacije mora početi poslije kraja perioda treninga i ne smije se "
            "preklapati sa njim."
        )
    return True


# --- mreža ----------------------------------------------------------------------


def _napravi_mrezu(broj_ulaza: int, hp: Hiperparametri) -> keras.Sequential:
    """MLP: po jedan `Dense` sloj za svaki element `hp.neuroni` i linearan izlaz (odluka 7)."""
    import keras

    slojevi = [keras.Input(shape=(broj_ulaza,))]
    slojevi += [keras.layers.Dense(int(n), activation=hp.aktivacija) for n in hp.neuroni]
    slojevi.append(keras.layers.Dense(1))
    model = keras.Sequential(slojevi)
    model.compile(
        optimizer=keras.optimizers.Adam(learning_rate=float(hp.stopa_ucenja)),
        loss=hp.funkcija_gubitka,
        metrics=["mae", "mape"],     # mape na y podeljenom prosekom je tačno MAPE (odluka 13)
    )
    return model


def _iso(d: date) -> str:
    """Datum kao 'YYYY-MM-DD' (ugovor, odeljak 9)."""
    return pd.Timestamp(d).strftime("%Y-%m-%d")


def _verzije_biblioteka() -> dict:
    verzije = {}
    for ime in _BIBLIOTEKE:
        try:
            verzije[ime] = metadata.version(ime)
        except metadata.PackageNotFoundError:
            verzije[ime] = None
    return verzije


def _metrike_validacije(conn, model, skaler: Skaler, Xv: pd.DataFrame,
                        validacija_od: date, validacija_do: date) -> Metrike:
    """MAPE i MAE modela na periodu validacije, u jedinicama potrošnje (odluke 6 i 32).

    `ukupno` su svi sati perioda, a `n` sati koji imaju i stvarnu potrošnju i prognozu.
    """
    sati = priprema._sati_perioda(validacija_od, validacija_do)
    stvarno = priprema._potrosnja_po_satu(conn, sati[0], sati[-1])
    prognoza = predvidi(model, skaler, Xv).reindex(sati)
    return izracunaj_metrike(stvarno, prognoza)


# --- trening --------------------------------------------------------------------


def treniraj(
    conn: sqlite3.Connection,
    radni_folder: Path,
    od: date,
    do: date,
    hp: Hiperparametri,
    zemlja: str = PODRAZUMEVANA_ZEMLJA,
    validacija_od: date | None = None,
    validacija_do: date | None = None,
    sacuvaj: bool = True,
    seed: int = SEED,
    konfiguracija: dict | None = None,
) -> RezultatTreninga:
    """Trenira MLP na periodu od `od` do `do` (ceo dan, uključivo) i po potrebi čuva verziju.

    Baca `NevazeciZahtev` ako se validacija preklapa sa treningom ili je pre njega (odluka 32).
    Sa validacijom vraća model sa najmanjim `val_mape` i tu epohu (1-indeksirano); bez nje
    trenira tačno `hp.epohe` epoha. `konfiguracija=None` znači `KONFIGURACIJA_MODELA`; funkcija
    gubitka uvek dolazi iz `hp` (odluke 19 i 36). Sa `sacuvaj=True` pravi novu verziju
    `model_vN` (odluka 18).
    """
    import keras

    konfiguracija = copy.deepcopy(KONFIGURACIJA_MODELA if konfiguracija is None else konfiguracija)

    # provere pre treninga: greške za korisnika (odluka 26)
    ima_validaciju = _proveri_periode(od, do, validacija_od, validacija_do)
    _proveri_hiperparametre(hp)
    ulazi = priprema.lista_ulaza(konfiguracija)

    X, y = priprema.skup_za_trening(conn, od, do, konfiguracija, zemlja)
    if len(X) == 0:
        raise NevazeciZahtev("U izabranom periodu treninga nema podataka za trening.")
    if ima_validaciju:
        Xv, yv = priprema.skup_za_trening(conn, validacija_od, validacija_do, konfiguracija,
                                          zemlja)
        if len(Xv) == 0:
            raise NevazeciZahtev("U izabranom periodu validacije nema podataka.")
    if list(X.columns) != ulazi:
        raise ValueError(f"Kolone skupa za trening nisu lista ulaza: {list(X.columns)}")

    # skaler se uči samo na trening skupu (odluka 13)
    skaler = Skaler().fit(X, y)
    Xs, ys = skaler.transformisi_X(X), skaler.transformisi_y(y)

    postavi_seed(seed)
    model = _napravi_mrezu(len(ulazi), hp)

    argumenti = dict(epochs=int(hp.epohe), batch_size=int(hp.batch), shuffle=True, verbose=0)
    if ima_validaciju:
        # najbolja epoha po val_mape i vraćanje njenih težina (odluka 32); patience = sve epohe,
        # pa trening uvek traje hp.epohe epoha
        argumenti["validation_data"] = (skaler.transformisi_X(Xv), skaler.transformisi_y(yv))
        argumenti["callbacks"] = [keras.callbacks.EarlyStopping(
            monitor="val_mape", mode="min", patience=int(hp.epohe), restore_best_weights=True,
        )]
    istorija = model.fit(Xs, ys, **argumenti).history
    istorija = {k: [float(v) for v in vrednosti] for k, vrednosti in istorija.items()}

    najbolja_epoha = None
    metrike_validacije = None
    if ima_validaciju:
        najbolja_epoha = int(np.argmin(istorija["val_mape"])) + 1
        metrike_validacije = _metrike_validacije(conn, model, skaler, Xv, validacija_od,
                                                 validacija_do)

    info = {
        "verzija": None,
        "opis": None,
        "vreme_treninga": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S"),
        "trening_od": _iso(od),
        "trening_do": _iso(do),
        "izuzeti_periodi": [[str(a), str(b)] for a, b in IZUZETI_PERIODI],
        "validacija_od": _iso(validacija_od) if ima_validaciju else None,
        "validacija_do": _iso(validacija_do) if ima_validaciju else None,
        "hiperparametri": {
            "neuroni": [int(n) for n in hp.neuroni],
            "epohe": int(hp.epohe),
            "batch": int(hp.batch),
            "stopa_ucenja": float(hp.stopa_ucenja),
            "aktivacija": hp.aktivacija,
            "funkcija_gubitka": hp.funkcija_gubitka,
        },
        "konfiguracija_modela": {
            "meteo_ulazi": list(konfiguracija["meteo_ulazi"]),
            "polupraznik": bool(konfiguracija["polupraznik"]),
        },
        "ulazi": ulazi,
        "zemlja_praznika": zemlja,
        "seed": int(seed),
        "broj_primera_treninga": int(len(X)),
        "najbolja_epoha": najbolja_epoha,
        "metrike_validacije": (dataclasses.asdict(metrike_validacije)
                               if metrike_validacije is not None else None),
        "verzije_biblioteka": _verzije_biblioteka(),
    }

    # dodatni ulazi se beleže samo kada ih konfiguracija ima, pa verzija bez njih ima isti
    # info.json kao pre odluke 49 (ugovor, odeljak 9); prognoza ih čita odavde (odluka 19)
    dodatni = priprema._dodatni(konfiguracija)
    if dodatni:
        info["konfiguracija_modela"]["dodatni_ulazi"] = dodatni

    verzija = sacuvaj_novu_verziju(radni_folder, model, skaler, info) if sacuvaj else None

    return RezultatTreninga(
        verzija=verzija,
        model=model,
        skaler=skaler,
        info=info,
        istorija=istorija,
        najbolja_epoha=najbolja_epoha,
        metrike_validacije=metrike_validacije,
    )


def predvidi(model, skaler: Skaler, X: pd.DataFrame) -> pd.Series:
    """Vraća prognozu modela u jedinicama potrošnje, sa indeksom iz `X` (odluka 13).

    Kolone se uzimaju redom kojim je skaler učen (to je `info['ulazi']`); kolona koja
    nedostaje je greška u programu.
    """
    imena = getattr(skaler.skaler_ulaza, "feature_names_in_", None)
    if imena is not None:
        X = X[list(imena)]
    if len(X) == 0:
        return pd.Series([], index=X.index, dtype=float, name="opterecenje")
    Xs = skaler.transformisi_X(X)
    izlaz = np.asarray(model.predict(Xs, batch_size=1024, verbose=0), dtype=float).reshape(-1)
    return pd.Series(skaler.vrati_y(izlaz), index=X.index, name="opterecenje")
