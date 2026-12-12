"""Serija kandidata: provera curenja, pokretanje na F0–F3 × 3 seeda i osvežavanje sažetka.

    .venv\\Scripts\\python istrazivanje\\serija.py K1b_razlika_temp_7d K1_temp_pre_7d ...

Za svakog kandidata redom:
1. provera curenja na 36 prozora F0–F3; rezultat se dodaje u
   `docs/izvestaj/istrazivanje/curenje.csv`;
   kandidat koji padne se ne pokreće;
2. `pokreni.py <kandidat>` (već urađene kombinacije se preskaču);
3. `sazetak.py` (osvežava `docs/izvestaj/istrazivanje/rezultati.md`).
"""

from __future__ import annotations

import csv
import sys
import time

import pandas as pd

import okruzenje
import pokreni
import provere
import sazetak
import ulazi
from kandidati import KANDIDATI

CSV_CURENJA = okruzenje.izvestaj("curenje.csv")


def zapisi_curenje(kandidat: str, greske: list[str]) -> None:
    novi = not CSV_CURENJA.exists()
    with open(CSV_CURENJA, "a", newline="", encoding="utf-8") as f:
        pisac = csv.writer(f)
        if novi:
            pisac.writerow(["kandidat", "rezultat", "prozora", "palih_prozora", "primer", "vreme"])
        pisac.writerow([kandidat, "prošao" if not greske else "pao",
                        len(provere.pocetci_prozora()), len(greske),
                        greske[0] if greske else "",
                        pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S")])


def main(imena: list[str]) -> int:
    nepoznati = [k for k in imena if k not in KANDIDATI]
    if nepoznati:
        print(f"Nepoznati kandidati: {nepoznati}")
        return 2
    conn = okruzenje.otvori()
    try:
        podaci = ulazi.ucitaj_podatke(conn)
    finally:
        conn.close()

    pocetak = time.perf_counter()
    for i, ime in enumerate(imena, 1):
        print(f"=== [{i}/{len(imena)}] {ime}: {KANDIDATI[ime].opis}", flush=True)
        greske = provere.proveri_kandidata(podaci, ime)
        zapisi_curenje(ime, greske)
        if greske:
            print(f"  provera curenja: PAO u {len(greske)} prozora, npr. {greske[0]}; "
                  "kandidat se ne pokreće", flush=True)
            continue
        print("  provera curenja: PROŠAO", flush=True)
        pokreni.main([ime])
        sazetak.main()
        print(f"  ukupno {time.perf_counter() - pocetak:.0f} s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
