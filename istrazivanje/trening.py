"""Trening i predikcija u istraživanju: kopija logike `services.trening.treniraj` sa opcijama.

Sa podrazumevanim `Opcije()` redosled poziva je isti kao u projektu: skaler na trening skupu,
`postavi_seed(seed)` neposredno pre pravljenja mreže, isti `compile`, `fit(shuffle=True)` i
`EarlyStopping` sa `restore_best_weights` kada ima validacije. Dodatne opcije su podrazumevano
isključene i tada ne menjaju ni mrežu ni redosled slučajnih brojeva.
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass
from typing import Callable

import numpy as np
import pandas as pd

import okruzenje  # noqa: F401  (sys.path)
from services.priprema import Skaler
from services.trening import postavi_seed

CILJEVI = ("y", "relativni")


@dataclass(frozen=True)
class Opcije:
    """Hiperparametri osnove (model_v3) i dodatne opcije za kandidate (isključene)."""

    neuroni: tuple[int, ...] = (128, 64)
    epohe: int = 50
    batch: int = 256
    stopa_ucenja: float = 0.001
    aktivacija: str = "relu"
    funkcija_gubitka: str = "mape"
    dropout: float = 0.0            # posle svakog skrivenog sloja
    l2: float = 0.0                 # kernel_regularizer svih Dense slojeva
    smanji_stopu: bool = False      # ReduceLROnPlateau(val_mape, factor=0.5, patience=5)
    tezine: str | None = None       # ime iz TEZINE
    cilj: str = "y"                 # "y" ili "relativni" (y / potrosnja_pre_7d)

    def kao_dict(self) -> dict:
        d = dataclasses.asdict(self)
        d["neuroni"] = list(self.neuroni)
        return d


OSNOVNE_OPCIJE = Opcije()


def _novije_12m_x2(indeks: pd.DatetimeIndex) -> np.ndarray:
    """Težina 2 za sate u poslednjih 365 dana trening skupa, inače 1."""
    granica = indeks.max() - pd.Timedelta(days=365)
    return np.where(indeks > granica, 2.0, 1.0)


# Ime -> funkcija koja za indeks trening skupa vraća težine (normalizuju se na prosek 1)
TEZINE: dict[str, Callable[[pd.DatetimeIndex], np.ndarray]] = {
    "novije_12m_x2": _novije_12m_x2,
}


@dataclass
class Rezultat:
    model: object
    skaler: Skaler
    opcije: Opcije
    istorija: dict
    najbolja_epoha: int | None


def _cilj(X: pd.DataFrame, y: pd.Series, cilj: str) -> np.ndarray:
    if cilj == "y":
        return np.asarray(y, dtype=float)
    if cilj == "relativni":
        return np.asarray(y, dtype=float) / X["potrosnja_pre_7d"].to_numpy(dtype=float)
    raise ValueError(f"Nepoznat cilj: {cilj}. Dozvoljeni: {CILJEVI}.")


def _napravi_mrezu(broj_ulaza: int, o: Opcije):
    """Isti MLP kao `services.trening._napravi_mrezu`; dropout i L2 samo ako su zadati."""
    import keras

    regularizator = keras.regularizers.L2(o.l2) if o.l2 > 0 else None
    slojevi = [keras.Input(shape=(broj_ulaza,))]
    for n in o.neuroni:
        slojevi.append(keras.layers.Dense(int(n), activation=o.aktivacija,
                                          kernel_regularizer=regularizator))
        if o.dropout > 0:
            slojevi.append(keras.layers.Dropout(o.dropout))
    slojevi.append(keras.layers.Dense(1, kernel_regularizer=regularizator))
    model = keras.Sequential(slojevi)
    model.compile(
        optimizer=keras.optimizers.Adam(learning_rate=float(o.stopa_ucenja)),
        loss=o.funkcija_gubitka,
        metrics=["mae", "mape"],
    )
    return model


def treniraj(X: pd.DataFrame, y: pd.Series, opcije: Opcije = OSNOVNE_OPCIJE, seed: int = 42,
             Xv: pd.DataFrame | None = None, yv: pd.Series | None = None) -> Rezultat:
    """Trenira MLP; sa validacijom vraća težine epohe sa najmanjim `val_mape`."""
    import keras

    o = opcije
    t = _cilj(X, y, o.cilj)
    skaler = Skaler().fit(X, t)
    Xs, ys = skaler.transformisi_X(X), skaler.transformisi_y(t)

    postavi_seed(seed)
    model = _napravi_mrezu(X.shape[1], o)

    argumenti = dict(epochs=int(o.epohe), batch_size=int(o.batch), shuffle=True, verbose=0)
    callbacks = []
    ima_validaciju = Xv is not None
    if ima_validaciju:
        tv = _cilj(Xv, yv, o.cilj)
        argumenti["validation_data"] = (skaler.transformisi_X(Xv), skaler.transformisi_y(tv))
        callbacks.append(keras.callbacks.EarlyStopping(
            monitor="val_mape", mode="min", patience=int(o.epohe), restore_best_weights=True,
        ))
    if o.smanji_stopu:
        callbacks.append(keras.callbacks.ReduceLROnPlateau(
            monitor="val_mape" if ima_validaciju else "mape", mode="min", factor=0.5,
            patience=5,
        ))
    if callbacks:
        argumenti["callbacks"] = callbacks
    if o.tezine is not None:
        w = np.asarray(TEZINE[o.tezine](pd.DatetimeIndex(X.index)), dtype=float)
        argumenti["sample_weight"] = w / w.mean()

    istorija = model.fit(Xs, ys, **argumenti).history
    istorija = {k: [float(v) for v in vrednosti] for k, vrednosti in istorija.items()}
    najbolja = int(np.argmin(istorija["val_mape"])) + 1 if ima_validaciju else None
    return Rezultat(model=model, skaler=skaler, opcije=o, istorija=istorija,
                    najbolja_epoha=najbolja)


def predvidi(rezultat: Rezultat, X: pd.DataFrame) -> pd.Series:
    """Prognoza potrošnje za redove `X` (u jedinicama potrošnje)."""
    if len(X) == 0:
        return pd.Series([], index=X.index, dtype=float, name="prognoza")
    Xs = rezultat.skaler.transformisi_X(X)
    izlaz = np.asarray(rezultat.model.predict(Xs, batch_size=1024, verbose=0),
                       dtype=float).reshape(-1)
    p = rezultat.skaler.vrati_y(izlaz)
    if rezultat.opcije.cilj == "relativni":
        p = p * X["potrosnja_pre_7d"].to_numpy(dtype=float)
    return pd.Series(p, index=X.index, name="prognoza")
