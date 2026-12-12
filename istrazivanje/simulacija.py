"""Simulacija stvarne 7-dnevne prognoze za 24–30. 8. 2021, kao na odbrani.

    .venv\\Scripts\\python istrazivanje\\simulacija.py <kandidat> [--epohe N] [--seedovi 42,43,44]

- Svi podaci se najpre odsecaju u `t0 = 24. 8. 2021. 00:00` (`ulazi.odseci`): potrošnja je
  poznata samo do 23. 8. 2021. 23:00, a meteo do kraja horizonta (30. 8. 23:00).
- Trening: od 1. 1. 2018. do 23. 8. 2021, bez korona-perioda i bez validacije (kao
  simulacija iz faze 8), sa brojem epoha = medijana najboljih epoha kandidata na F0.
- Ulazi za 168 sati horizonta prave se iz odsečenih podataka; prognoza se poredi sa stvarnom
  potrošnjom iz punih podataka.
- Rezultat ide u CSV rezultata kao fold `SIM`, skup `simulacija`.

Test (avgust 2021) je ranije viđen; ova ocena nije nezavisna.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import time
from datetime import date

import pandas as pd

import okruzenje
import ocena
import pokreni
import ulazi
from kandidati import KANDIDATI
from trening import predvidi, treniraj

T0 = pd.Timestamp("2021-08-24 00:00")
TRENING_DO = date(2021, 8, 23)
OD, DO = date(2021, 8, 24), date(2021, 8, 30)


def main(argv=None) -> None:
    p = argparse.ArgumentParser()
    p.add_argument("kandidat", choices=sorted(KANDIDATI))
    p.add_argument("--epohe", type=int, default=None)
    p.add_argument("--seedovi", default="42,43,44")
    p.add_argument("--kao", default=None)
    a = p.parse_args(argv)

    kandidat = KANDIDATI[a.kandidat]
    ime = a.kao or kandidat.ime
    df = ocena.ucitaj_rezultate()
    epohe = a.epohe or pokreni.medijana_epoha_f0(df, ime)
    opcije = dataclasses.replace(kandidat.opcije, epohe=epohe)

    conn = okruzenje.otvori()
    try:
        puni = ulazi.ucitaj_podatke(conn)
    finally:
        conn.close()
    poznato = ulazi.odseci(puni, T0)

    Xt, yt = ulazi.skup(poznato, ocena.POCETAK_TRENINGA, TRENING_DO, kandidat.spec)
    sati = pd.date_range(T0, T0 + pd.Timedelta(hours=167), freq="h", name="vreme")
    Xh = ulazi.ulazi_za_sate(poznato, sati, kandidat.spec)
    if Xh.isna().any().any():
        raise SystemExit(f"Ulazi horizonta imaju NaN: {Xh.isna().sum()[Xh.isna().sum() > 0]}")
    stvarno = puni.potrosnja.reindex(sati).rename("opterecenje")
    assert yt.index.max() < T0 and stvarno.notna().all()
    print(f"{ime}: trening {len(Xt)} sati (do {yt.index.max()}), {epohe} epoha; "
          f"horizont {len(Xh)} sati", flush=True)

    for seed in [int(s) for s in a.seedovi.split(",")]:
        if pokreni.postoji(df, ime, "SIM", seed, "simulacija"):
            print(f"  seed {seed}: već postoji, preskačem")
            continue
        t = time.perf_counter()
        rez = treniraj(Xt, yt, opcije, seed)
        trajanje = time.perf_counter() - t
        prognoza = predvidi(rez, Xh)
        m, po_danima = ocena.metrike_perioda(stvarno, prognoza, OD, DO)
        pd.DataFrame({"stvarno": stvarno, "prognoza": prognoza,
                      "potrosnja_pre_7d": Xh["potrosnja_pre_7d"]}).to_csv(
            ocena.putanja_prognoze(ime, "SIM", seed), float_format="%.4f")
        pokreni.dodaj_red({
            "kandidat": ime, "opis": kandidat.opis, "fold": "SIM", "seed": seed,
            "skup": "simulacija", "mape": round(m.mape, 4), "mae": round(m.mae, 3),
            "n": m.n, "ukupno": m.ukupno, "najbolja_epoha": None, "epohe": epohe,
            "trajanje_s": round(trajanje, 1),
            "vreme": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S"),
            "ulazi": json.dumps(list(Xt.columns)),
            "hiperparametri": json.dumps(opcije.kao_dict()),
            "prozori": json.dumps(po_danima),
        })
        dnevno = (prognoza - stvarno).abs().div(stvarno).groupby(sati.normalize()).mean() * 100
        print(f"  seed {seed}: MAPE {m.mape:.4f} %, MAE {m.mae:.1f}, N = {m.n}; po danima "
              + " / ".join(f"{v:.2f}" for v in dnevno), flush=True)


if __name__ == "__main__":
    main()
