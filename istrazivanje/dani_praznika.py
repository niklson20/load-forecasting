"""MAPE po danima oko praznika za date kandidate (K6).

    .venv\\Scripts\\python istrazivanje\\dani_praznika.py osnova K6_praznici_okolina ...

Dani: 4–6. 7. i 11–13. 7. 2021 (F0), Labor Day 2019 (2. 9, F1) i 2020 (7. 9, F2) sa danom pre,
danom posle i danom 7 dana posle. MAPE je prosek 3 seeda (42–44), iz prognoza po satu.
Za Labor Day 2019. i 2020. dodaje se MAPE i pristrasnost dana (prognoza − stvarno) po seedu.
Upisuje `docs/izvestaj/istrazivanje/dani_praznika.md`.
"""

from __future__ import annotations

import sys

import pandas as pd

import okruzenje
import ocena

DANI = {
    "F0": ["2021-07-03", "2021-07-04", "2021-07-05", "2021-07-06", "2021-07-11", "2021-07-12",
           "2021-07-13"],
    "F1": ["2019-08-31", "2019-09-01", "2019-09-02", "2019-09-03", "2019-09-09"],
    "F2": ["2020-09-05", "2020-09-06", "2020-09-07", "2020-09-08", "2020-09-14"],
}


LABOR_DAY = {"F1": "2019-09-02", "F2": "2020-09-07"}


def _dan(kandidat: str, fold: str, dan: str, seed: int) -> pd.DataFrame:
    p = ocena.ucitaj_prognozu(kandidat, fold, seed)
    return p[p.index.normalize() == pd.Timestamp(dan)]


def mape_dana(kandidat: str, fold: str, dan: str) -> float:
    vrednosti = []
    for s in okruzenje.SEEDOVI:
        d = _dan(kandidat, fold, dan, s)
        vrednosti.append(((d["prognoza"] - d["stvarno"]).abs() / d["stvarno"]).mean() * 100)
    return float(sum(vrednosti) / len(vrednosti))


def po_seedu(kandidat: str, fold: str, dan: str) -> tuple[list[float], list[float]]:
    """MAPE i pristrasnost dana (u %) za svaki seed 42–44."""
    mape, pristr = [], []
    for s in okruzenje.SEEDOVI:
        d = _dan(kandidat, fold, dan, s)
        rel = (d["prognoza"] - d["stvarno"]) / d["stvarno"] * 100
        mape.append(float(rel.abs().mean()))
        pristr.append(float(rel.mean()))
    return mape, pristr


def _b1(x: float, znak: bool = False) -> str:
    """Jedna decimala (zaokruživanje tačne vrednosti, ne već zaokružene na dve)."""
    return (f"{x:+.1f}" if znak else f"{x:.1f}").replace(".", ",").replace("-", "−")


def main(imena: list[str]) -> None:
    linije = ["# MAPE po danima oko praznika", "",
              "Generisano skriptom `istrazivanje/dani_praznika.py`. MAPE u %, prosek seedova 42–44.", "",
              "| Fold | Dan | " + " | ".join(imena) + " |", "|---|---|" + "---|" * len(imena)]
    for fold, dani in DANI.items():
        for dan in dani:
            t = pd.Timestamp(dan)
            vr = [f"{mape_dana(k, fold, dan):.2f}".replace(".", ",") for k in imena]
            linije.append(f"| {fold} | {t:%d. %m. %Y} ({t.day_name()[:3]}) | " + " | ".join(vr) + " |")
    linije += ["", "## Labor Day po seedu", "",
               "MAPE dana i pristrasnost dana (prosek (prognoza − stvarno) / stvarno), u %, za "
               "seedove " + ", ".join(map(str, okruzenje.SEEDOVI)) + "; jedna decimala.", "",
               "| Fold | Dan | Kandidat | MAPE po seedu | pristrasnost po seedu |",
               "|---|---|---|---|---|"]
    for fold, dan in LABOR_DAY.items():
        t = pd.Timestamp(dan)
        for k in imena:
            mape, pristr = po_seedu(k, fold, dan)
            linije.append(f"| {fold} | {t:%d. %m. %Y} | {k} | "
                          + " / ".join(_b1(v) for v in mape) + " | "
                          + " / ".join(_b1(v, znak=True) for v in pristr) + " |")
    okruzenje.izvestaj("dani_praznika.md").write_text("\n".join(linije) + "\n",
                                                          encoding="utf-8")
    print("\n".join(linije))


if __name__ == "__main__":
    main(sys.argv[1:] or ["osnova"])
