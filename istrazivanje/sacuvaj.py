"""Trening konačnog kandidata postupkom finalnog modela i čuvanje u radni folder.

    .venv\\Scripts\\python istrazivanje\\sacuvaj.py <kandidat> --naziv <naziv> [--epohe N]

Trening od 1. 1. 2018. do 30. 8. 2021, bez korona-perioda i bez validacije, seed 42, broj
epoha = medijana najboljih epoha kandidata na F0. Čuva `model.keras`, `scaler.joblib` i
`info.json` (isti oblik kao `models/model_v3/info.json`, plus `novi_ulazi` sa definicijama)
u `istrazivanje/radni/modeli/kandidat_<naziv>/` (odluka 59). Nikad ne piše u `models/`
projekta; postojeći folder se ne prepisuje.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
from datetime import date

import pandas as pd

import okruzenje
import ocena
import pokreni
import ulazi
from kandidati import KANDIDATI
from services.konfiguracija import IZUZETI_PERIODI
from trening import treniraj

TRENING_DO = date(2021, 8, 30)
SEED = 42


def _verzije() -> dict:
    import holidays
    import keras
    import sklearn
    import tensorflow as tf

    return {"tensorflow": tf.__version__, "keras": keras.__version__,
            "scikit-learn": sklearn.__version__, "holidays": holidays.__version__}


def main(argv=None) -> None:
    p = argparse.ArgumentParser()
    p.add_argument("kandidat", choices=sorted(KANDIDATI))
    p.add_argument("--naziv", required=True)
    p.add_argument("--epohe", type=int, default=None)
    a = p.parse_args(argv)

    kandidat = KANDIDATI[a.kandidat]
    folder = okruzenje.MODELI / f"kandidat_{a.naziv}"
    assert okruzenje.RADNI in folder.parents
    if folder.exists():
        raise SystemExit(f"{folder} već postoji; ne prepisuje se.")
    epohe = a.epohe or pokreni.medijana_epoha_f0(ocena.ucitaj_rezultate(), kandidat.ime)
    opcije = dataclasses.replace(kandidat.opcije, epohe=epohe)

    conn = okruzenje.otvori()
    try:
        podaci = ulazi.ucitaj_podatke(conn)
    finally:
        conn.close()
    X, y = ulazi.skup(podaci, ocena.POCETAK_TRENINGA, TRENING_DO, kandidat.spec)
    rez = treniraj(X, y, opcije, SEED)

    folder.mkdir(parents=True)
    rez.model.save(folder / "model.keras")
    rez.skaler.sacuvaj(folder / "scaler.joblib")
    o = opcije.kao_dict()
    info = {
        "verzija": f"kandidat_{a.naziv}",
        "opis": f"kandidat {a.naziv} — 2018 — 30.8.2021",
        "vreme_treninga": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S"),
        "trening_od": ocena.POCETAK_TRENINGA.isoformat(),
        "trening_do": TRENING_DO.isoformat(),
        "izuzeti_periodi": [[str(od), str(do)] for od, do in IZUZETI_PERIODI],
        "validacija_od": None,
        "validacija_do": None,
        "hiperparametri": {k: o[k] for k in ("neuroni", "epohe", "batch", "stopa_ucenja",
                                             "aktivacija", "funkcija_gubitka")},
        "konfiguracija_modela": kandidat.spec.konfiguracija(),
        "ulazi": list(X.columns),
        "zemlja_praznika": "US",
        "seed": SEED,
        "broj_primera_treninga": int(len(X)),
        "najbolja_epoha": None,
        "metrike_validacije": None,
        "verzije_biblioteka": _verzije(),
        "kandidat": kandidat.ime,
        "opis_kandidata": kandidat.opis,
        "dodatne_opcije_treninga": {k: o[k] for k in ("dropout", "l2", "smanji_stopu",
                                                      "tezine", "cilj")},
        "novi_ulazi": {ime: (ulazi.REGISTAR[ime].__doc__ or "").strip()
                       for ime in kandidat.spec.dodatni},
    }
    (folder / "info.json").write_text(json.dumps(info, ensure_ascii=False, indent=2),
                                      encoding="utf-8")
    print(f"Sačuvano: {folder} ({len(X)} primera, {epohe} epoha, seed {SEED})")


if __name__ == "__main__":
    main()
