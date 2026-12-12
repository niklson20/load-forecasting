"""Analiza grešaka osnove na F0–F3; piše `docs/izvestaj/istrazivanje/analiza_gresaka.md`.

    .venv\\Scripts\\python istrazivanje\\analiza_gresaka.py [--kandidat osnova]

Greška = prognoza − stvarno. Svaka tabela računa se nad svim (seed, sat) parovima, pa je MAPE
grupe jednak proseku MAPE-a tri seeda na istim satima. Zaključci su u
`docs/izvestaj/istrazivanje.md`, odeljak 4. Grafik i tabela grešaka po satu
(`analiza_greske.pkl`) idu u radni folder.
"""

from __future__ import annotations

import argparse
from datetime import timedelta

import numpy as np
import pandas as pd

import okruzenje
import ocena
import ulazi
from services.kalendar import oznake_praznika
from services.konfiguracija import DOZVOLJENI_METEO_ULAZI

DANI = ["pon", "uto", "sre", "čet", "pet", "sub", "ned"]


def _b(x, d: int = 2) -> str:
    if x is None or not np.isfinite(x):
        return "—"
    return f"{x:.{d}f}".replace(".", ",")


def ucitaj_greske(kandidat: str, podaci) -> pd.DataFrame:
    """Jedan red po (fold, seed, sat) sa greškama i pomoćnim kolonama za grupisanje."""
    delovi = []
    for f in ocena.FOLDOVI:
        for s in okruzenje.SEEDOVI:
            t = ocena.ucitaj_prognozu(kandidat, f, s).reset_index()
            t["fold"], t["seed"] = f, s
            delovi.append(t)
    d = pd.concat(delovi, ignore_index=True)
    d["greska"] = d["prognoza"] - d["stvarno"]
    d["ape"] = d["greska"].abs() / d["stvarno"] * 100
    d["pe"] = d["greska"] / d["stvarno"] * 100

    v = pd.DatetimeIndex(d["vreme"])
    temp = podaci.meteo["temp"]
    d["temp"] = temp.reindex(v).to_numpy()
    d["temp_pre_7d"] = temp.reindex(v - pd.Timedelta(hours=168)).to_numpy()
    d["dtemp_7d"] = d["temp"] - d["temp_pre_7d"]
    sr24 = temp.rolling(24, min_periods=1).mean()
    sr72 = temp.rolling(72, min_periods=1).mean()
    d["temp_sr_24h"] = sr24.reindex(v).to_numpy()
    d["temp_sr_72h"] = sr72.reindex(v).to_numpy()
    d["cdh18"] = np.maximum(d["temp"] - 18, 0)
    for k in DOZVOLJENI_METEO_ULAZI:
        if k != "temp":
            d[k] = podaci.meteo[k].reindex(v).to_numpy()
    d["potrosnja_pre_14d"] = podaci.potrosnja.reindex(v - pd.Timedelta(hours=336)).to_numpy()
    d["odnos_7d_14d"] = d["potrosnja_pre_7d"] / d["potrosnja_pre_14d"]

    datum = v.normalize()
    praznici = oznake_praznika(datum, "US")
    d["praznik"] = praznici["praznik"].to_numpy()
    d["polupraznik"] = praznici["polupraznik"].to_numpy()

    def je_praznik(pomak_dana: int) -> np.ndarray:
        return oznake_praznika(datum + pd.Timedelta(days=pomak_dana), "US")["praznik"].to_numpy()

    d["dan_pre_praznika"] = je_praznik(1)
    d["dan_posle_praznika"] = je_praznik(-1)
    d["praznik_pre_7d"] = je_praznik(-7)
    d["datum"] = datum
    d["sat"] = v.hour
    d["dan"] = v.day_of_week
    d["vikend"] = (v.day_of_week >= 5).astype(int)
    return d


def grupe(d: pd.DataFrame, kljuc, redosled=None) -> pd.DataFrame:
    g = d.groupby(kljuc, observed=True).agg(
        mape=("ape", "mean"), pristr_pct=("pe", "mean"), pristr_mw=("greska", "mean"),
        sati=("ape", "size"))
    g["sati"] = g["sati"] // len(okruzenje.SEEDOVI)
    return g.reindex(redosled) if redosled is not None else g


def tabela(g_f0: pd.DataFrame, g_sve: pd.DataFrame, naziv: str, oznake=None) -> list[str]:
    linije = [f"| {naziv} | F0 MAPE | F0 pristr. % | F0 pristr. MW | F0 sati | "
              "F0–F3 MAPE | F0–F3 pristr. % | F0–F3 pristr. MW | F0–F3 sati |",
              "|---|---|---|---|---|---|---|---|---|"]
    for k in g_sve.index:
        a = g_f0.loc[k] if k in g_f0.index else None
        b = g_sve.loc[k]
        ime = oznake.get(k, k) if oznake else k
        prvi = ("— | — | — | 0" if a is None or pd.isna(a["mape"]) else
                f"{_b(a['mape'])} | {_b(a['pristr_pct'], 2)} | {_b(a['pristr_mw'], 1)} | "
                f"{int(a['sati'])}")
        linije.append(f"| {ime} | {prvi} | {_b(b['mape'])} | {_b(b['pristr_pct'])} | "
                      f"{_b(b['pristr_mw'], 1)} | {int(b['sati'])} |")
    return linije


def tip_dana(d: pd.DataFrame) -> pd.DataFrame:
    """Oznake se preklapaju (npr. praznik u ponedeljak je i „dan posle vikenda“)."""
    redovi = []
    ostale = (d["vikend"] == 0) & (d["praznik"] == 0) & (d["polupraznik"] == 0) & \
             (d["dan_pre_praznika"] == 0) & (d["dan_posle_praznika"] == 0) & \
             (d["praznik_pre_7d"] == 0)
    for ime, maska in [("radni (bez ostalih oznaka)", ostale),
                       ("vikend", d["vikend"] == 1), ("praznik", d["praznik"] == 1),
                       ("polupraznik", d["polupraznik"] == 1),
                       ("dan pre praznika", d["dan_pre_praznika"] == 1),
                       ("dan posle praznika", d["dan_posle_praznika"] == 1),
                       ("7 dana posle praznika", d["praznik_pre_7d"] == 1)]:
        g = d[maska]
        redovi.append({"tip": ime, "mape": g["ape"].mean(), "pristr_pct": g["pe"].mean(),
                       "pristr_mw": g["greska"].mean(),
                       "sati": len(g) // len(okruzenje.SEEDOVI)})
    return pd.DataFrame(redovi).set_index("tip")


def _grafik(dn: pd.DataFrame) -> None:
    """Altair HTML: dnevna pristrasnost prema dnevnoj razlici temperature, po foldu."""
    try:
        import altair as alt
    except ImportError:
        return
    dn = dn.assign(datum=dn["datum"].dt.strftime("%Y-%m-%d"))
    tacke = alt.Chart(dn).mark_circle(size=40, opacity=0.7).encode(
        x=alt.X("dt:Q", title="dnevni prosek temp(t) − temp(t − 168 h), °C"),
        y=alt.Y("pe:Q", title="dnevna pristrasnost prognoze, %"),
        color=alt.Color("fold:N", title="fold"),
        tooltip=["fold", "datum", alt.Tooltip("pe:Q", format=".2f"),
                 alt.Tooltip("dt:Q", format=".1f")],
    )
    prave = tacke.transform_regression("dt", "pe", groupby=["fold"]).mark_line()
    putanja = okruzenje.GRAFICI / "pristrasnost_dtemp.html"
    putanja.parent.mkdir(parents=True, exist_ok=True)
    (tacke + prave).properties(width=640, height=400).save(str(putanja))


def main(argv=None) -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--kandidat", default="osnova")
    a = p.parse_args(argv)
    conn = okruzenje.otvori()
    try:
        podaci = ulazi.ucitaj_podatke(conn)
    finally:
        conn.close()
    d = ucitaj_greske(a.kandidat, podaci)
    f0 = d[d["fold"] == "F0"]
    L = [f"# Analiza grešaka: `{a.kandidat}`", "",
         "Generisano skriptom `istrazivanje/analiza_gresaka.py`. Greška = prognoza − stvarno, pa "
         "pozitivna pristrasnost znači precenjivanje. Svaka grupa obuhvata sva tri seeda "
         "(42, 43, 44); „sati“ je broj sati u grupi (jedan seed). F0–F3 = sva četiri folda "
         "zajedno.", ""]

    L += ["## Po foldu", "", "| Fold | MAPE | pristr. % | pristr. MW | sati |", "|---|---|---|---|---|"]
    for f, r in grupe(d, "fold").iterrows():
        L.append(f"| {f} | {_b(r['mape'])} | {_b(r['pristr_pct'])} | {_b(r['pristr_mw'], 1)} | "
                 f"{int(r['sati'])} |")
    udeo = d.groupby("fold")["greska"].apply(lambda g: (g > 0).mean() * 100)
    L += ["", "Udeo sati sa precenjivanjem (%): "
          + ", ".join(f"{f} {_b(v, 1)}" for f, v in udeo.items()), ""]

    L += ["## Po satu dana", "", *tabela(grupe(f0, "sat"), grupe(d, "sat"), "sat"), ""]
    L += ["## Po danu u sedmici", "",
          *tabela(grupe(f0, "dan"), grupe(d, "dan"), "dan", dict(enumerate(DANI))), ""]
    L += ["## Po tipu dana", "", "Oznake se preklapaju; „radni“ su dani bez ijedne druge oznake.",
          "", *tabela(tip_dana(f0), tip_dana(d), "tip dana"), ""]

    L += ["## Po 7-dnevnom prozoru", "", "| Fold | prozor od | MAPE | pristr. % | pristr. MW |"
          " prosek temp | prosek temp − pre 7 dana |", "|---|---|---|---|---|---|---|"]
    for f, fold in ocena.FOLDOVI.items():
        for od, do in ocena.prozori(fold.od, fold.do):
            g = d[(d["fold"] == f) & (d["datum"] >= pd.Timestamp(od)) & (d["datum"] <= pd.Timestamp(do))]
            L.append(f"| {f} | {od:%d. %m. %Y} | {_b(g['ape'].mean())} | {_b(g['pe'].mean())} | "
                     f"{_b(g['greska'].mean(), 1)} | {_b(g['temp'].mean(), 1)} | "
                     f"{_b(g['dtemp_7d'].mean(), 1)} |")
    L.append("")

    q = d["temp"].quantile([0.0, 1.0]).to_numpy()
    granice_t = [-np.inf, 0, 10, 15, 20, 25, 30, np.inf]
    d["klasa_temp"] = pd.cut(d["temp"], granice_t, right=False)
    f0 = d[d["fold"] == "F0"]
    L += ["## Po klasi temperature (°C)", "",
          f"Temperatura u ocenjenim satima: min {_b(q[0], 1)}, max {_b(q[1], 1)} °C.", "",
          *tabela(grupe(f0, "klasa_temp"), grupe(d, "klasa_temp"), "temp"), ""]
    granice_dt = [-np.inf, -6, -2, 2, 6, np.inf]
    d["klasa_dtemp"] = pd.cut(d["dtemp_7d"], granice_dt, right=False)
    f0 = d[d["fold"] == "F0"]
    q = d["dtemp_7d"].quantile([0.0, 0.05, 0.95, 1.0]).to_numpy()
    L += ["## Po klasi razlike temperature `temp(t) − temp(t − 168 h)` (°C)", "",
          f"Razlika u ocenjenim satima: min {_b(q[0], 1)}, 5. percentil {_b(q[1], 1)}, "
          f"95. percentil {_b(q[2], 1)}, max {_b(q[3], 1)} °C.", "",
          *tabela(grupe(f0, "klasa_dtemp"), grupe(d, "klasa_dtemp"), "Δtemp"), ""]

    # 10 dana sa najvećom greškom (sve četiri folda)
    dnevno = d.groupby(["fold", "datum"]).agg(mape=("ape", "mean"), pristr=("pe", "mean"))
    temp = podaci.meteo["temp"]
    L += ["## 10 dana sa najvećom greškom (F0–F3)", "",
          "| Fold | datum | dan | MAPE | pristr. % | temp min/max | temp min/max pre 7 dana |",
          "|---|---|---|---|---|---|---|"]
    for (f, dat), r in dnevno.sort_values("mape", ascending=False).head(10).iterrows():
        dan = temp[dat:dat + timedelta(hours=23)]
        pre = temp[dat - timedelta(days=7):dat - timedelta(days=7) + timedelta(hours=23)]
        L.append(f"| {f} | {dat:%d. %m. %Y} | {DANI[dat.day_of_week]} | {_b(r['mape'])} | "
                 f"{_b(r['pristr'])} | {_b(dan.min(), 1)} / {_b(dan.max(), 1)} | "
                 f"{_b(pre.min(), 1)} / {_b(pre.max(), 1)} |")
    L.append("")

    promenljive = (list(DOZVOLJENI_METEO_ULAZI)
                   + ["temp_pre_7d", "dtemp_7d", "temp_sr_24h", "temp_sr_72h", "cdh18",
                      "potrosnja_pre_7d", "potrosnja_pre_14d", "odnos_7d_14d", "praznik_pre_7d"])
    L += ["## Korelacija greške sa promenljivama (Pearson)", "",
          "„greška %“ = (prognoza − stvarno) / stvarno; „|greška| %“ = apsolutna. "
          "`odnos_7d_14d` = potrošnja pre 7 dana / potrošnja pre 14 dana (dodatno).", "",
          "| promenljiva | F0 greška % | F0 \\|greška\\| % | F0–F3 greška % | F0–F3 \\|greška\\| % |",
          "|---|---|---|---|---|"]
    f0 = d[d["fold"] == "F0"]
    for k in promenljive:
        r = [x[k].corr(x[c]) for x in (f0, d) for c in ("pe", "ape")]
        L.append(f"| {k} | " + " | ".join(_b(v, 3) for v in r) + " |")
    L.append("")

    dn = d.groupby(["fold", "datum"]).agg(pe=("pe", "mean"), dt=("dtemp_7d", "mean"))
    L += ["## Dnevna pristrasnost prema dnevnoj razlici temperature", "",
          "Nagib prave (p. p. pristrasnosti po °C) i korelacija, po foldu, nad dnevnim "
          "prosecima. Grafik: `istrazivanje/radni/grafici/pristrasnost_dtemp.html`.", "",
          "| Fold | dana | korelacija | nagib %/°C |", "|---|---|---|---|"]
    for f, g in dn.groupby(level=0):
        L.append(f"| {f} | {len(g)} | {_b(g['pe'].corr(g['dt']), 3)} | "
                 f"{_b(np.polyfit(g['dt'], g['pe'], 1)[0], 3)} |")
    L.append("")
    _grafik(dn.reset_index())

    izlaz = okruzenje.izvestaj("analiza_gresaka.md")
    izlaz.write_text("\n".join(L), encoding="utf-8")
    print(f"Upisano: {izlaz}")
    okruzenje.ANALIZA_PKL.parent.mkdir(parents=True, exist_ok=True)
    d.to_pickle(okruzenje.ANALIZA_PKL)


if __name__ == "__main__":
    main()
