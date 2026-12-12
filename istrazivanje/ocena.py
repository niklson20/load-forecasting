"""Foldovi, metrike, 7-dnevni prozori, ansambl i pravilo „kandidat je bolji“."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np
import pandas as pd

import okruzenje
from services.metrike import izracunaj_metrike

POCETAK_TRENINGA = date(2018, 1, 1)
DANA_U_PROZORU = 7


@dataclass(frozen=True)
class Fold:
    """Trening od `POCETAK_TRENINGA` do `trening_do`; ocena od `od` do `do` (uključivo)."""

    ime: str
    trening_do: date
    od: date
    do: date
    skup: str = "validacija"    # "validacija": izbor najbolje epohe; "test": fiksne epohe


FOLDOVI = {
    "F0": Fold("F0", date(2021, 5, 31), date(2021, 6, 1), date(2021, 7, 31)),
    "F1": Fold("F1", date(2019, 7, 31), date(2019, 8, 1), date(2019, 9, 30)),
    "F2": Fold("F2", date(2020, 7, 31), date(2020, 8, 1), date(2020, 9, 30)),
    "F3": Fold("F3", date(2020, 11, 30), date(2020, 12, 1), date(2021, 1, 31)),
}
# Postupak testa iz odluke 40 (avgust 2021 je već viđen: samo dopunska ocena)
AVGUST = Fold("AVG", date(2021, 7, 31), date(2021, 8, 1), date(2021, 8, 30), skup="test")
SVI_FOLDOVI = {**FOLDOVI, "AVG": AVGUST}
GLAVNI = "F0"
DOPUNSKI = ("F1", "F2", "F3")


def sati(od: date, do: date) -> pd.DatetimeIndex:
    return pd.date_range(pd.Timestamp(od), pd.Timestamp(do) + pd.Timedelta(hours=23),
                         freq="h", name="vreme")


def prozori(od: date, do: date) -> list[tuple[date, date]]:
    """7-dnevni prozori od `od`; poslednji može biti kraći (kao `eksperimenti.prozori`)."""
    rezultat, pocetak = [], od
    while pocetak <= do:
        kraj = min(pocetak + timedelta(days=DANA_U_PROZORU - 1), do)
        rezultat.append((pocetak, kraj))
        pocetak = kraj + timedelta(days=1)
    return rezultat


def metrike_perioda(y: pd.Series, prognoza: pd.Series, od: date, do: date):
    """(Metrike za ceo period, {početak prozora: MAPE}); kao `eksperimenti.metrike_perioda`."""
    s = sati(od, do)
    stvarno, progn = y.reindex(s), prognoza.reindex(s)
    ukupno = izracunaj_metrike(stvarno, progn)
    po_prozorima = {}
    for p_od, p_do in prozori(od, do):
        sp = sati(p_od, p_do)
        m = izracunaj_metrike(stvarno.reindex(sp), progn.reindex(sp))
        po_prozorima[p_od.isoformat()] = None if m.mape is None else round(m.mape, 4)
    return ukupno, po_prozorima


# --- prognoze po satu i ansambl -------------------------------------------------------------


def putanja_prognoze(kandidat: str, fold: str, seed: int):
    return okruzenje.PROGNOZE / f"{kandidat}__{fold}__{seed}.csv"


def ucitaj_prognozu(kandidat: str, fold: str, seed: int) -> pd.DataFrame:
    """Kolone `stvarno`, `prognoza`, `potrosnja_pre_7d`; indeks `vreme`."""
    return pd.read_csv(putanja_prognoze(kandidat, fold, seed), parse_dates=["vreme"],
                       index_col="vreme")


def ansambl(kandidat: str, fold: str, seedovi) -> tuple[float | None, int]:
    """MAPE proseka prognoza datih seedova (nije isto što i prosek MAPE-a) i N."""
    tabele = []
    for s in seedovi:
        p = putanja_prognoze(kandidat, fold, s)
        if not p.exists():
            return None, 0
        tabele.append(ucitaj_prognozu(kandidat, fold, s))
    stvarno = tabele[0]["stvarno"]
    prosek = pd.concat([t["prognoza"] for t in tabele], axis=1).mean(axis=1)
    m = izracunaj_metrike(stvarno, prosek)
    return m.mape, m.n


# --- tabela rezultata i pravilo odluke ---------------------------------------------------------


def ucitaj_rezultate() -> pd.DataFrame:
    if not okruzenje.CSV_REZULTATA.exists():
        return pd.DataFrame()
    return pd.read_csv(okruzenje.CSV_REZULTATA)


def po_foldu(df: pd.DataFrame, kandidat: str, skup: str = "validacija",
             seedovi=okruzenje.SEEDOVI) -> pd.DataFrame:
    """Za kandidata: red po foldu sa MAPE po seedu, prosekom, std, MAE i N.

    Podrazumevano samo seedovi 42–44, da dodatni seedovi za K8 (45, 46) ne menjaju prosek
    kojim se primenjuje pravilo odluke.
    """
    t = df[(df["kandidat"] == kandidat) & (df["skup"] == skup) & df["seed"].isin(seedovi)]
    t = t.drop_duplicates(["fold", "seed"], keep="last")
    redovi = []
    for fold, g in t.groupby("fold"):
        g = g.sort_values("seed")
        redovi.append({
            "fold": fold,
            "mape_po_seedu": dict(zip(g["seed"].astype(int), g["mape"])),
            "epohe_po_seedu": dict(zip(g["seed"].astype(int), g["najbolja_epoha"])),
            "prosek": g["mape"].mean(),
            "std": g["mape"].std(ddof=1) if len(g) > 1 else np.nan,
            "mae": g["mae"].mean(),
            "n": sorted(set(g["n"].astype(int))),
            "ukupno": int(g["ukupno"].iloc[0]),
            "seedovi": len(g),
        })
    return pd.DataFrame(redovi).set_index("fold") if redovi else pd.DataFrame()


PRAVILO = """\
1. Prosečan MAPE (3 seeda) na **F0** manji je od osnove za **bar 0,3 p. p.** (isti prag kao odluka 4).
2. Prosečan MAPE preko **F1, F2, F3** nije veći od osnove, a bolji je na **bar 2 od 3** ta folda.
3. Kandidat je bolji kod **sva tri seeda** na F0 (upareno poređenje po seedu), ili mu je standardna devijacija preko seedova najviše 1,5 puta veća od osnovne.
4. MAPE kandidata i osnove računa se nad **istim skupom sati** u svakom foldu. Ako novi ulaz izbaci neke sate (NaN), popuni ga tako da ne izbacuje sate, ili računaj obe metrike nad presekom i to navedi.

Kandidat koji zadovolji uslove 1–3 je „**potvrđeno bolji**“. Kandidat koji zadovolji samo uslov 1 ili samo uslov 2 je „**obećavajući**“."""


def oceni(df: pd.DataFrame, kandidat: str, osnova: str = "osnova",
          seedovi=okruzenje.SEEDOVI) -> dict:
    """Primenjuje pravilo odluke; vraća uslove, razlike i status.

    Tumačenje: uslovi 1–3 → „potvrđeno bolji“; inače ako važi 1 ili 2 → „obećavajući“;
    inače „odbačen“. Bez punih 4 folda × 3 seeda za oba → „nepotpun“. Različit N
    kandidata i osnove u nekom foldu krši uslov 4 → „nepotpun (različit N)“.
    """
    k, o = po_foldu(df, kandidat), po_foldu(df, osnova)
    foldovi = [GLAVNI, *DOPUNSKI]
    if k.empty or o.empty or any(f not in k.index or f not in o.index for f in foldovi) or \
            any(k.loc[f, "seedovi"] < len(seedovi) or o.loc[f, "seedovi"] < len(seedovi)
                for f in foldovi):
        return {"status": "nepotpun"}
    if any(k.loc[f, "n"] != o.loc[f, "n"] for f in foldovi):
        return {"status": "nepotpun (različit N)"}

    d0 = k.loc[GLAVNI, "prosek"] - o.loc[GLAVNI, "prosek"]
    u1 = d0 <= -0.3
    pk = float(np.mean([k.loc[f, "prosek"] for f in DOPUNSKI]))
    po = float(np.mean([o.loc[f, "prosek"] for f in DOPUNSKI]))
    bolji = sum(k.loc[f, "prosek"] < o.loc[f, "prosek"] for f in DOPUNSKI)
    u2 = pk <= po and bolji >= 2
    ks, os_ = k.loc[GLAVNI, "mape_po_seedu"], o.loc[GLAVNI, "mape_po_seedu"]
    svi_seedovi = all(ks[s] < os_[s] for s in seedovi)
    u3 = svi_seedovi or k.loc[GLAVNI, "std"] <= 1.5 * o.loc[GLAVNI, "std"]
    if u1 and u2 and u3:
        status = "potvrđeno bolji"
    elif u1 or u2:
        status = "obećavajući"
    else:
        status = "odbačen"
    return {"status": status, "u1": u1, "u2": u2, "u3": u3, "delta_f0": d0,
            "prosek_f123": pk, "osnova_f123": po, "bolji_f123": bolji,
            "svi_seedovi_f0": svi_seedovi}


def json_kratko(x) -> str:
    return json.dumps(x, ensure_ascii=False)
