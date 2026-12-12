"""Pokretanje kandidata na foldovima i seedovima; rezultati se dodaju u CSV rezultata
(`docs/izvestaj/istrazivanje.csv`, ili `ISTRAZIVANJE_CSV`, videti `okruzenje.py`).

Primeri (iz korena projekta):
    .venv\\Scripts\\python istrazivanje\\pokreni.py osnova
    .venv\\Scripts\\python istrazivanje\\pokreni.py osnova --foldovi F0 --seedovi 42
    .venv\\Scripts\\python istrazivanje\\pokreni.py osnova --avgust          # postupak odluke 40
    .venv\\Scripts\\python istrazivanje\\pokreni.py osnova --kao osnova_ponovo --foldovi F0

Kombinacija (kandidat, fold, seed, skup) koja već postoji u CSV-u se preskače.
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
import math
import time

import pandas as pd

import okruzenje
import ocena
import ulazi
from kandidati import KANDIDATI
from trening import predvidi, treniraj

KOLONE_CSV = ["kandidat", "opis", "fold", "seed", "skup", "mape", "mae", "n", "ukupno",
              "najbolja_epoha", "epohe", "trajanje_s", "vreme", "ulazi", "hiperparametri",
              "prozori"]


def dodaj_red(red: dict) -> None:
    """Dodaje jedan red u CSV rezultata (zaglavlje ako fajl ne postoji)."""
    putanja = okruzenje.CSV_REZULTATA
    putanja.parent.mkdir(parents=True, exist_ok=True)
    novi = not putanja.exists() or putanja.stat().st_size == 0
    with open(putanja, "a", newline="", encoding="utf-8") as f:
        pisac = csv.DictWriter(f, fieldnames=KOLONE_CSV)
        if novi:
            pisac.writeheader()
        pisac.writerow({k: ("" if red.get(k) is None else red[k]) for k in KOLONE_CSV})


def postoji(df: pd.DataFrame, kandidat: str, fold: str, seed: int, skup: str) -> bool:
    if df.empty:
        return False
    return bool(((df["kandidat"] == kandidat) & (df["fold"] == fold) & (df["seed"] == seed)
                 & (df["skup"] == skup)).any())


def medijana_epoha_f0(df: pd.DataFrame, kandidat: str) -> int:
    """Medijana najboljih epoha kandidata na F0, zaokružena naviše (odluka 4)."""
    t = df[(df["kandidat"] == kandidat) & (df["fold"] == "F0") & (df["skup"] == "validacija")
           & df["seed"].isin(okruzenje.SEEDOVI)]   # samo 42–44, bez dodatnih seedova za K8
    epohe = [int(e) for e in t.drop_duplicates("seed", keep="last")["najbolja_epoha"].dropna()]
    if not epohe:
        raise SystemExit(f"Kandidat '{kandidat}' nema najbolje epohe na F0; zadati --epohe.")
    return int(math.ceil(statistics.median(epohe)))


def pokreni_jedno(podaci, kandidat, fold: ocena.Fold, seed: int, epohe: int | None,
                  ime: str, skupovi_cache: dict) -> dict:
    """Jedan trening i ocena; vraća red za CSV i čuva prognoze po satu."""
    import dataclasses

    opcije = kandidat.opcije if epohe is None else dataclasses.replace(kandidat.opcije,
                                                                       epohe=epohe)
    kljuc = fold.ime
    if kljuc not in skupovi_cache:
        Xt, yt = ulazi.skup(podaci, ocena.POCETAK_TRENINGA, fold.trening_do, kandidat.spec)
        Xv, yv = ulazi.skup(podaci, fold.od, fold.do, kandidat.spec)
        skupovi_cache[kljuc] = (Xt, yt, Xv, yv)
    Xt, yt, Xv, yv = skupovi_cache[kljuc]

    t0 = time.perf_counter()
    if fold.skup == "validacija":
        rez = treniraj(Xt, yt, opcije, seed, Xv, yv)
    else:
        rez = treniraj(Xt, yt, opcije, seed)
    trajanje = time.perf_counter() - t0
    prognoza = predvidi(rez, Xv)
    m, po_prozorima = ocena.metrike_perioda(yv, prognoza, fold.od, fold.do)

    okruzenje.PROGNOZE.mkdir(parents=True, exist_ok=True)
    pd.DataFrame({"stvarno": yv, "prognoza": prognoza,
                  "potrosnja_pre_7d": Xv["potrosnja_pre_7d"]}).to_csv(
        ocena.putanja_prognoze(ime, fold.ime, seed), float_format="%.4f")

    return {
        "kandidat": ime, "opis": kandidat.opis, "fold": fold.ime, "seed": seed,
        "skup": fold.skup,
        "mape": None if m.mape is None else round(m.mape, 4),
        "mae": None if m.mae is None else round(m.mae, 3),
        "n": m.n, "ukupno": m.ukupno, "najbolja_epoha": rez.najbolja_epoha,
        "epohe": opcije.epohe, "trajanje_s": round(trajanje, 1),
        "vreme": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S"),
        "ulazi": json.dumps(list(Xt.columns)),
        "hiperparametri": json.dumps(opcije.kao_dict()),
        "prozori": json.dumps(po_prozorima),
    }


def main(argv=None) -> None:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("kandidat", choices=sorted(KANDIDATI))
    p.add_argument("--foldovi", default="F0,F1,F2,F3")
    p.add_argument("--seedovi", default=",".join(map(str, okruzenje.SEEDOVI)))
    p.add_argument("--epohe", type=int, default=None,
                   help="broj epoha (podrazumevano iz kandidata; za --avgust medijana F0)")
    p.add_argument("--avgust", action="store_true",
                   help="postupak odluke 40: trening do 31. 7. 2021, ocena 1–30. 8. 2021")
    p.add_argument("--kao", default=None, help="ime pod kojim se rezultati upisuju")
    a = p.parse_args(argv)

    kandidat = KANDIDATI[a.kandidat]
    ime = a.kao or kandidat.ime
    seedovi = [int(s) for s in a.seedovi.split(",")]
    df = ocena.ucitaj_rezultate()
    if a.avgust:
        foldovi = [ocena.AVGUST]
        epohe = a.epohe or medijana_epoha_f0(df, ime)
    else:
        foldovi = [ocena.FOLDOVI[f] for f in a.foldovi.split(",")]
        epohe = a.epohe

    poslovi = [(f, s) for f in foldovi for s in seedovi if not postoji(df, ime, f.ime, s, f.skup)]
    print(f"Kandidat '{ime}': {len(poslovi)} pokretanja (preskočeno "
          f"{len(foldovi) * len(seedovi) - len(poslovi)}), epohe "
          f"{epohe or kandidat.opcije.epohe}.", flush=True)
    if not poslovi:
        return

    with okruzenje.otvori() as conn:
        podaci = ulazi.ucitaj_podatke(conn)
    conn.close()

    cache: dict = {}
    pocetak = time.perf_counter()
    for i, (fold, seed) in enumerate(poslovi, 1):
        red = pokreni_jedno(podaci, kandidat, fold, seed, epohe, ime, cache)
        dodaj_red(red)
        print(f"[{i}/{len(poslovi)}] {ime} {fold.ime} seed {seed}: MAPE {red['mape']:.4f} % "
              f"(N = {red['n']} od {red['ukupno']}), najbolja epoha {red['najbolja_epoha']}, "
              f"{red['trajanje_s']:.0f} s; ukupno {time.perf_counter() - pocetak:.0f} s",
              flush=True)


if __name__ == "__main__":
    main()
