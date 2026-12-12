"""Iz CSV-a rezultata pravi `docs/izvestaj/istrazivanje/rezultati.md` (tabele po kandidatu i
status).

    .venv\\Scripts\\python istrazivanje\\sazetak.py
"""

from __future__ import annotations

import numpy as np
import pandas as pd

import okruzenje
import ocena
import ulazi

POMOCNI = {"proba_opcija"}      # nisu kandidati za poređenje


def _b(x, d: int = 2) -> str:
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "—"
    return f"{x:.{d}f}".replace(".", ",")


def naivna_po_foldu(podaci) -> dict[str, float]:
    """MAPE naivne prognoze („isti sat pre 7 dana“) na satima osnovnog skupa svakog folda."""
    rezultat = {}
    for f in ocena.SVI_FOLDOVI.values():
        X, y = ulazi.skup(podaci, f.od, f.do)
        rezultat[f.ime] = ocena.metrike_perioda(y, X["potrosnja_pre_7d"], f.od, f.do)[0].mape
    return rezultat


def tabela_kandidata(df: pd.DataFrame, kandidat: str, skup: str, naivna: dict) -> list[str]:
    t = ocena.po_foldu(df, kandidat, skup)
    if t.empty:
        return []
    seedovi = sorted({s for m in t["mape_po_seedu"] for s in m})
    zaglavlje = ("| Fold | " + " | ".join(f"seed {s}" for s in seedovi)
                 + " | prosek | std | ansambl | MAE | N od ukupno | najbolje epohe | naivna |")
    linije = [zaglavlje, "|" + "---|" * (len(seedovi) + 8)]
    redosled = [f for f in ("F0", "F1", "F2", "F3", "AVG") if f in t.index]
    for f in redosled:
        r = t.loc[f]
        ans, _ = ocena.ansambl(kandidat, f, seedovi) if r["seedovi"] > 1 else (None, 0)
        epohe = ", ".join("—" if pd.isna(e) else str(int(e)) for e in r["epohe_po_seedu"].values())
        linije.append(
            f"| {f} | " + " | ".join(_b(r["mape_po_seedu"].get(s)) for s in seedovi)
            + f" | **{_b(r['prosek'])}** | {_b(r['std'])} | {_b(ans)} | {_b(r['mae'], 1)} | "
            f"{'/'.join(map(str, r['n']))} od {r['ukupno']} | {epohe} | {_b(naivna.get(f))} |"
        )
    return linije


def main() -> None:
    df = ocena.ucitaj_rezultate()
    if df.empty:
        print("Nema rezultata.")
        return
    conn = okruzenje.otvori()
    try:
        naivna = naivna_po_foldu(ulazi.ucitaj_podatke(conn))
    finally:
        conn.close()

    kandidati = [k for k in dict.fromkeys(df["kandidat"]) if k not in POMOCNI]
    linije = ["# Rezultati kandidata", "",
              "Generisano iz `istrazivanje.csv` skriptom `istrazivanje/sazetak.py`; ne menjati ručno.",
              "MAPE u %. „ansambl“ = MAPE proseka prognoza seedova; „naivna“ = isti sat pre "
              "7 dana, na istim satima. AVG = avgust 2021 (test je ranije viđen; ocena nije "
              "nezavisna).", ""]

    linije += ["## Status prema osnovi", "",
               "| Kandidat | Δ F0 | Δ F1 | Δ F2 | Δ F3 | prosek F1–F3 (osnova) | uslovi 1/2/3 | status |",
               "|---|---|---|---|---|---|---|---|"]
    o = ocena.po_foldu(df, "osnova")
    for k in kandidati:
        if k == "osnova":
            continue
        t = ocena.po_foldu(df, k)
        delte = [(_b(t.loc[f, "prosek"] - o.loc[f, "prosek"]) if f in t.index and f in o.index
                  else "—") for f in ("F0", "F1", "F2", "F3")]
        s = ocena.oceni(df, k)
        uslovi = ("/".join("da" if s[u] else "ne" for u in ("u1", "u2", "u3"))
                  if "u1" in s else "—")
        f123 = (f"{_b(s['prosek_f123'])} ({_b(s['osnova_f123'])})" if "prosek_f123" in s else "—")
        linije.append(f"| {k} | " + " | ".join(delte) + f" | {f123} | {uslovi} | {s['status']} |")
    linije.append("")

    for k in kandidati:
        opis = df.loc[df["kandidat"] == k, "opis"].iloc[-1]
        linije += [f"## {k}", "", f"{opis}", ""]
        for skup in ("validacija", "test"):
            tab = tabela_kandidata(df, k, skup, naivna)
            if tab:
                linije += [f"*{skup}*", "", *tab, ""]
    izlaz = okruzenje.izvestaj("rezultati.md")
    izlaz.write_text("\n".join(linije), encoding="utf-8")
    print(f"Upisano: {izlaz}")


if __name__ == "__main__":
    main()
