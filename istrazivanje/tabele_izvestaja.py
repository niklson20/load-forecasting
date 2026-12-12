"""Tabele za `docs/izvestaj/istrazivanje.md`, odeljci 5 i 6, iz CSV-a rezultata.

    .venv\\Scripts\\python istrazivanje\\tabele_izvestaja.py [--prozori osnova,K1,...]

Upisuje `docs/izvestaj/istrazivanje/tabele_izvestaja.md`:
- tabela svih kandidata: F0 prosek ± std i Δ, F1–F3 sa Δ, prosek F1–F3, ansambl F0, status,
  trajanje (zbir trajanja 12 treninga);
- MAPE po 7-dnevnim prozorima za zadate kandidate (prosek 3 seeda) na F0 i na avgustu.
"""

from __future__ import annotations

import argparse
import json

import numpy as np
import pandas as pd

import okruzenje
import ocena

POMOCNI = {"osnova", "proba_opcija", "osnova_ponovo", "osnova_paralelno"}


def _b(x, d: int = 2, znak: bool = False) -> str:
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "—"
    s = f"{x:+.{d}f}" if znak else f"{x:.{d}f}"
    return s.replace(".", ",").replace("-", "−")


def tabela_kandidata(df: pd.DataFrame, osnova: str = "osnova") -> list[str]:
    o = ocena.po_foldu(df, osnova)
    linije = ["| Kandidat | F0 (± std) | Δ F0 | F1 | Δ | F2 | Δ | F3 | Δ | prosek F1–F3 (Δ) | "
              "ansambl F0 | status | trajanje |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    o123 = np.mean([o.loc[f, "prosek"] for f in ocena.DOPUNSKI])
    linije.append(
        f"| *{osnova}* | {_b(o.loc['F0', 'prosek'])} ± {_b(o.loc['F0', 'std'])} | — | "
        + " | ".join(f"{_b(o.loc[f, 'prosek'])} | —" for f in ocena.DOPUNSKI)
        + f" | {_b(o123)} | {_b(ocena.ansambl(osnova, 'F0', okruzenje.SEEDOVI)[0])} | — | "
        f"{_trajanje(df, osnova)} |")
    for k in dict.fromkeys(df["kandidat"]):
        if k in POMOCNI or k.startswith("osnova") or k.startswith("M_") or \
                (k[:1] == "S" and k[1:3].isdigit()):   # spojevi su u spajanje.md
            continue
        t = ocena.po_foldu(df, k)
        if t.empty or "F0" not in t.index:
            continue
        s = ocena.oceni(df, k, osnova)
        delta = {f: (t.loc[f, "prosek"] - o.loc[f, "prosek"]) if f in t.index else np.nan
                 for f in ("F0", *ocena.DOPUNSKI)}
        p123 = (np.mean([t.loc[f, "prosek"] for f in ocena.DOPUNSKI])
                if all(f in t.index for f in ocena.DOPUNSKI) else np.nan)
        linije.append(
            f"| {k} | {_b(t.loc['F0', 'prosek'])} ± {_b(t.loc['F0', 'std'])} | "
            f"{_b(delta['F0'], znak=True)} | "
            + " | ".join(f"{_b(t.loc[f, 'prosek']) if f in t.index else '—'} | "
                         f"{_b(delta[f], znak=True)}" for f in ocena.DOPUNSKI)
            + f" | {_b(p123)} ({_b(p123 - o123, znak=True)}) | "
            f"{_b(ocena.ansambl(k, 'F0', okruzenje.SEEDOVI)[0])} | {s['status']} | "
            f"{_trajanje(df, k)} |")
    return linije


def _trajanje(df: pd.DataFrame, k: str) -> str:
    t = df[(df["kandidat"] == k) & (df["fold"].isin(["F0", "F1", "F2", "F3"]))
           & (df["seed"].isin(okruzenje.SEEDOVI))]
    return f"{t['trajanje_s'].sum() / 60:.1f} min".replace(".", ",")


def prozori(df: pd.DataFrame, kandidati: list[str], fold: str) -> list[str]:
    skup = "test" if fold == "AVG" else "validacija"
    po_k = {}
    for k in kandidati:
        t = df[(df["kandidat"] == k) & (df["fold"] == fold) & (df["skup"] == skup)
               & (df["seed"].isin(okruzenje.SEEDOVI))].drop_duplicates("seed", keep="last")
        if len(t) == 0:
            continue
        p = pd.DataFrame([json.loads(x) for x in t["prozori"]]).astype(float)
        po_k[k] = p.mean()
    if not po_k:
        return []
    pocetci = list(next(iter(po_k.values())).index)
    linije = ["| Kandidat | " + " | ".join(pd.Timestamp(d).strftime("%d. %m.").lstrip("0")
                                          for d in pocetci) + " |",
              "|---|" + "---|" * len(pocetci)]
    for k, v in po_k.items():
        linije.append(f"| {k} | " + " | ".join(_b(v.get(d)) for d in pocetci) + " |")
    return linije


def main(argv=None) -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--prozori", default="osnova")
    a = p.parse_args(argv)
    df = ocena.ucitaj_rezultate()
    linije = ["# Tabele za izveštaj", "", "Generisano skriptom `istrazivanje/tabele_izvestaja.py`. "
              "MAPE u %; Δ = kandidat − osnova u p. p.", "", "## Svi kandidati", "",
              *tabela_kandidata(df), ""]
    k = a.prozori.split(",")
    for fold, naslov in (("F0", "F0 (1. 6 – 31. 7. 2021), prosek 3 seeda"),
                         ("AVG", "avgust 2021, prosek 3 seeda (test je ranije viđen; ocena nije "
                                 "nezavisna)")):
        linije += [f"## MAPE po 7-dnevnim prozorima: {naslov}", "", *prozori(df, k, fold), ""]
    okruzenje.izvestaj("tabele_izvestaja.md").write_text("\n".join(linije), encoding="utf-8")
    print("\n".join(linije))


if __name__ == "__main__":
    main()
