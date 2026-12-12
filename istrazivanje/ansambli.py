"""K8: ansambl seedova. Poredi MAPE ansambla 3 i 5 modela sa pojedinačnim modelima.

    .venv\\Scripts\\python istrazivanje\\ansambli.py osnova <kandidat> ...

Za svakog kandidata i fold F0–F3 (i AVG ako postoji) računa:
- prosek MAPE-a pojedinačnih modela, seedovi 42–44 i 42–46;
- MAPE ansambla (prosek prognoza) seedova 42–44 i 42–46.
Ansambl se poredi samo sa ansamblom osnove sa istim brojem modela. Upisuje
`docs/izvestaj/istrazivanje/ansambli.md`.
"""

from __future__ import annotations

import sys

import numpy as np
import pandas as pd

import okruzenje
import ocena

TRI = (42, 43, 44)
PET = (42, 43, 44, 45, 46)


def _b(x) -> str:
    return "—" if x is None or not np.isfinite(x) else f"{x:.2f}".replace(".", ",")


def red(df: pd.DataFrame, kandidat: str, fold: str) -> dict:
    skup = "test" if fold == "AVG" else "validacija"
    t = df[(df["kandidat"] == kandidat) & (df["fold"] == fold) & (df["skup"] == skup)]
    t = t.drop_duplicates("seed", keep="last").set_index("seed")["mape"]
    pojedinacno = {n: (t.reindex(s).mean() if t.reindex(s).notna().all() else np.nan)
                   for n, s in (("3", TRI), ("5", PET))}
    ans = {n: (ocena.ansambl(kandidat, fold, s)[0] or np.nan) for n, s in (("3", TRI), ("5", PET))}
    return {"kandidat": kandidat, "fold": fold, "poj3": pojedinacno["3"], "ans3": ans["3"],
            "poj5": pojedinacno["5"], "ans5": ans["5"]}


def main(imena: list[str]) -> None:
    df = ocena.ucitaj_rezultate()
    redovi = [red(df, k, f) for k in imena for f in ("F0", "F1", "F2", "F3", "AVG")]
    linije = ["# K8: ansambl seedova", "",
              "Generisano skriptom `istrazivanje/ansambli.py`. MAPE u %. „pojedinačno“ = prosek MAPE-a "
              "modela; „ansambl“ = MAPE proseka prognoza. AVG = avgust 2021 (test je ranije "
              "viđen; ocena nije nezavisna).", "",
              "| Kandidat | Fold | pojedinačno (3) | ansambl 3 | pojedinačno (5) | ansambl 5 |",
              "|---|---|---|---|---|---|"]
    for r in redovi:
        if all(not np.isfinite(r[k]) for k in ("poj3", "ans3", "poj5", "ans5")):
            continue
        linije.append(f"| {r['kandidat']} | {r['fold']} | {_b(r['poj3'])} | {_b(r['ans3'])} | "
                      f"{_b(r['poj5'])} | {_b(r['ans5'])} |")
    okruzenje.izvestaj("ansambli.md").write_text("\n".join(linije) + "\n", encoding="utf-8")
    print("\n".join(linije))


if __name__ == "__main__":
    main(sys.argv[1:] or ["osnova"])
