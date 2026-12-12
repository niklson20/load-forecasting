"""Eksperimenti za izbor modela (faza 7; odluke 4, 14, 15, 16, 19, 31, 32 i 40).

Skript poziva iste servise kao aplikacija i uvek trenira sa `sacuvaj=False`, pa ništa ne piše
u `models/` (odluka 15). Svaka komanda dodaje redove u `docs/izvestaj/eksperimenti.csv`, a
`sazetak` iz njega pravi `docs/izvestaj/eksperimenti.md`.

Podela (odluka 4): trening od početka kombinacije do 31. 5. 2021 (bez korona-perioda),
validacija 1. 6 – 31. 7. 2021, test 1 – 30. 8. 2021. Svaka kombinacija se pokreće sa sva tri
seeda iz `SEEDOVI_EKSPERIMENATA`.

Komande:

    pocetak          trening od 2018 prema treningu od 2019, podrazumevani hiperparametri
    hiperparametri   mala mreža izbora oko podrazumevanih hiperparametara
    gubitak          funkcija gubitka mae prema mape
    ulazi            bez polupraznika i osnovni skup + po jedna dozvoljena meteo kolona
    kombinacija      jedna proizvoljna kombinacija (npr. spoj pobednika pre testa)
    test --id <id>   jednokratna ocena izabrane kombinacije na testu (odluka 40)
    sazetak          eksperimenti.md iz CSV-a

Primer: `.venv\\Scripts\\python eksperimenti.py pocetak`
"""

from __future__ import annotations

import argparse
import contextlib
import csv
import dataclasses
import json
import math
import statistics
import sys
import time
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from services import priprema
from services.konfiguracija import (
    DOZVOLJENI_METEO_ULAZI,
    PODRAZUMEVANA_ZEMLJA,
    PODRAZUMEVANI_RADNI_FOLDER,
    SEEDOVI_EKSPERIMENATA,
)
from services.metrike import izracunaj_metrike
from services.putanje import otvori, putanja_baze
from services.tipovi import Hiperparametri
from services.trening import predvidi, treniraj
from services.uvoz import pregled_baze

KOREN = Path(__file__).resolve().parent
FOLDER_IZVESTAJA = KOREN / "docs" / "izvestaj"
PODRAZUMEVANI_CSV = FOLDER_IZVESTAJA / "eksperimenti.csv"
PODRAZUMEVANI_MD = FOLDER_IZVESTAJA / "eksperimenti.md"

# Kolone CSV-a (faza 7, zadatak 6) i, na kraju, MAPE po 7-dnevnim prozorima kao JSON
KOLONE_CSV = (
    "id_eksperimenta", "komanda", "pocetak", "konfiguracija", "hiperparametri", "seed", "skup",
    "mape", "mae", "n", "najbolja_epoha", "trajanje_s", "vreme", "prozori",
)

# Prag odluke 4: 2019 pobeđuje samo ako je prosečan MAPE manji za bar 0,3 p. p.
PRAG_POCETKA_PP = 0.3

DANA_U_PROZORU = 7

# Pogrešna epizoda snega (odluka 10, pitanje 17): izuzima se iz treninga samo kada je
# `snow` ili `snowdepth` ulaz modela.
EPIZODA_SNEGA = ("2020-02-09", "2020-02-10")
KOLONE_SA_EPIZODOM_SNEGA = ("snow", "snowdepth")

# Polazna tačka eksperimenata (odluka 27): početni podrazumevani hiperparametri i osnovni skup
# ulaza (odluka 16). Zamrznuta je ovde, jer eksperimenti menjaju konstante u
# services/konfiguracija.py (odluka 41), a ponovljena komanda mora da poredi isto.
OSNOVNI_HIPERPARAMETRI = Hiperparametri([64, 32], 50, 64, 0.001, "relu", "mae")
OSNOVNI_METEO_ULAZI = ("temp", "feelslike", "dew", "humidity")

# Mala mreža izbora hiperparametara: po jedna promena u odnosu na podrazumevane (osnova).
# Ukupno 12 kombinacija × 3 seeda; na CPU-u oko 21 minut.
VARIJANTE_HIPERPARAMETARA = (
    ("osnova", {}),
    ("n32", {"neuroni": [32]}),
    ("n128_64", {"neuroni": [128, 64]}),
    ("n64_32_16", {"neuroni": [64, 32, 16]}),
    ("n128_64_32", {"neuroni": [128, 64, 32]}),
    ("lr0.0003", {"stopa_ucenja": 0.0003}),
    ("lr0.003", {"stopa_ucenja": 0.003}),
    ("b32", {"batch": 32}),
    ("b128", {"batch": 128}),
    ("b256", {"batch": 256}),
    ("tanh", {"aktivacija": "tanh"}),
    ("elu", {"aktivacija": "elu"}),
)


@dataclass(frozen=True)
class Podela:
    """Hronološka podela iz odluke 4; datumi su celi dani, uključivo."""

    pocetak: date = date(2018, 1, 1)             # podrazumevani početak treninga
    drugi_pocetak: date = date(2019, 1, 1)       # početak koji se poredi (odluka 4)
    trening_do: date = date(2021, 5, 31)
    validacija_od: date = date(2021, 6, 1)
    validacija_do: date = date(2021, 7, 31)
    test_od: date = date(2021, 8, 1)
    test_do: date = date(2021, 8, 30)

    @property
    def test_trening_do(self) -> date:
        """Kraj treninga za ocenu na testu: dan pre testa (odluka 40)."""
        return self.test_od - timedelta(days=1)


PODELA = Podela()


@dataclass
class Kombinacija:
    """Jedan eksperiment: početak, konfiguracija ulaza i hiperparametri (sa gubitkom)."""

    id: str
    pocetak: date
    konfiguracija: dict          # meteo_ulazi, polupraznik i, po potrebi, dodatno_izuzeti
    hp: Hiperparametri

    def konfiguracija_json(self) -> str:
        return json.dumps(self.konfiguracija, ensure_ascii=False)

    def hiperparametri_json(self) -> str:
        return json.dumps(dataclasses.asdict(self.hp), ensure_ascii=False)


# --- pravljenje kombinacija ------------------------------------------------------


def osnovna_konfiguracija() -> dict:
    """Osnovni skup ulaza (odluke 14 i 16), bez funkcije gubitka (ona je u `hp`)."""
    return {"meteo_ulazi": list(OSNOVNI_METEO_ULAZI), "polupraznik": True}


def _sa_izuzetkom_snega(konfiguracija: dict) -> dict:
    """Dodaje epizodu snega u izuzete periode ako je `snow` ili `snowdepth` ulaz (odluka 10)."""
    if any(k in KOLONE_SA_EPIZODOM_SNEGA for k in konfiguracija["meteo_ulazi"]):
        konfiguracija = dict(konfiguracija, dodatno_izuzeti=[list(EPIZODA_SNEGA)])
    return konfiguracija


def id_pocetka(pocetak: date) -> str:
    """Id eksperimenta početka: `pocetak-2018` za 1. 1, inače `pocetak-YYYY-MM-DD`."""
    if (pocetak.month, pocetak.day) == (1, 1):
        return f"pocetak-{pocetak.year}"
    return f"pocetak-{pocetak.isoformat()}"


def kombinacije_pocetka(podela: Podela = PODELA, hp: Hiperparametri | None = None,
                        konfiguracija: dict | None = None) -> list[Kombinacija]:
    """Trening od `podela.pocetak` prema treningu od `podela.drugi_pocetak` (odluka 4)."""
    hp = hp or OSNOVNI_HIPERPARAMETRI
    konfiguracija = konfiguracija or osnovna_konfiguracija()
    return [
        Kombinacija(id_pocetka(p), p, dict(konfiguracija), dataclasses.replace(hp))
        for p in (podela.pocetak, podela.drugi_pocetak)
    ]


def kombinacije_hiperparametara(podela: Podela = PODELA, hp: Hiperparametri | None = None,
                                konfiguracija: dict | None = None,
                                varijante=VARIJANTE_HIPERPARAMETARA) -> list[Kombinacija]:
    """Po jedna promena hiperparametara u odnosu na `hp` (podrazumevano osnovne)."""
    hp = hp or OSNOVNI_HIPERPARAMETRI
    konfiguracija = konfiguracija or osnovna_konfiguracija()
    return [
        Kombinacija(f"hiperparametri-{naziv}", podela.pocetak, dict(konfiguracija),
                    dataclasses.replace(hp, **promena))
        for naziv, promena in varijante
    ]


def kombinacije_gubitka(podela: Podela = PODELA, hp: Hiperparametri | None = None,
                        konfiguracija: dict | None = None) -> list[Kombinacija]:
    """Funkcija gubitka `mae` prema `mape` (odluka 19)."""
    hp = hp or OSNOVNI_HIPERPARAMETRI
    konfiguracija = konfiguracija or osnovna_konfiguracija()
    return [
        Kombinacija(f"gubitak-{g}", podela.pocetak, dict(konfiguracija),
                    dataclasses.replace(hp, funkcija_gubitka=g))
        for g in ("mae", "mape")
    ]


def kombinacije_ulaza(podela: Podela = PODELA, hp: Hiperparametri | None = None,
                      konfiguracija: dict | None = None,
                      kolone: list[str] | None = None) -> list[Kombinacija]:
    """Osnovni skup, bez `polupraznik` (odluka 14) i + po jedna meteo kolona (odluka 16)."""
    hp = hp or OSNOVNI_HIPERPARAMETRI
    konfiguracija = konfiguracija or osnovna_konfiguracija()
    if kolone is None:
        kolone = [k for k in DOZVOLJENI_METEO_ULAZI if k not in konfiguracija["meteo_ulazi"]]
    kombinacije = [
        Kombinacija("ulazi-osnova", podela.pocetak, dict(konfiguracija), dataclasses.replace(hp)),
        Kombinacija("ulazi-bez_polupraznika", podela.pocetak,
                    dict(konfiguracija, polupraznik=False), dataclasses.replace(hp)),
    ]
    for k in kolone:
        konf = _sa_izuzetkom_snega(
            dict(konfiguracija, meteo_ulazi=list(konfiguracija["meteo_ulazi"]) + [k]))
        kombinacije.append(
            Kombinacija(f"ulazi-+{k}", podela.pocetak, konf, dataclasses.replace(hp)))
    return kombinacije


# --- izvođenje ---------------------------------------------------------------------


@contextlib.contextmanager
def _dodatno_izuzeti(periodi):
    """Privremeno dodaje periode izuzetim periodima selekcije podataka (epizoda snega).

    Konfiguracija ulaza se i dalje prosleđuje kao `konfiguracija=` (odluka 19); ovde se samo
    za trajanje jednog treninga proširuje lista izuzetih perioda, pa se vraća.
    """
    if not periodi:
        yield
        return
    staro = priprema.IZUZETI_PERIODI
    priprema.IZUZETI_PERIODI = list(staro) + [tuple(p) for p in periodi]
    try:
        yield
    finally:
        priprema.IZUZETI_PERIODI = staro


def _konfiguracija_za_trening(konfiguracija: dict) -> dict:
    return {"meteo_ulazi": list(konfiguracija["meteo_ulazi"]),
            "polupraznik": bool(konfiguracija["polupraznik"])}


def _sati(od: date, do: date) -> pd.DatetimeIndex:
    return pd.date_range(pd.Timestamp(od), pd.Timestamp(do) + pd.Timedelta(hours=23),
                         freq="h", name="vreme")


def prozori(od: date, do: date) -> list[tuple[date, date]]:
    """7-dnevni prozori od `od`; poslednji može biti kraći (odluka 4)."""
    rezultat = []
    pocetak = od
    while pocetak <= do:
        kraj = min(pocetak + timedelta(days=DANA_U_PROZORU - 1), do)
        rezultat.append((pocetak, kraj))
        pocetak = kraj + timedelta(days=1)
    return rezultat


def metrike_perioda(y: pd.Series, prognoza: pd.Series, od: date, do: date):
    """MAPE i MAE za ceo period i MAPE po 7-dnevnim prozorima (odluka 6).

    `ukupno` su svi sati perioda; računa se samo nad satima sa stvarnom vrednošću i prognozom.
    """
    sati = _sati(od, do)
    stvarno, progn = y.reindex(sati), prognoza.reindex(sati)
    ukupno = izracunaj_metrike(stvarno, progn)
    po_prozorima = {}
    for p_od, p_do in prozori(od, do):
        s = _sati(p_od, p_do)
        m = izracunaj_metrike(stvarno.reindex(s), progn.reindex(s))
        po_prozorima[p_od.isoformat()] = None if m.mape is None else round(m.mape, 4)
    return ukupno, po_prozorima


def _red(kombinacija: Kombinacija, komanda: str, seed: int, skup: str, metrike,
         po_prozorima: dict, najbolja_epoha, trajanje: float,
         hp: Hiperparametri | None = None) -> dict:
    hp_json = (kombinacija.hiperparametri_json() if hp is None
               else json.dumps(dataclasses.asdict(hp), ensure_ascii=False))
    return {
        "id_eksperimenta": kombinacija.id,
        "komanda": komanda,
        "pocetak": kombinacija.pocetak.isoformat(),
        "konfiguracija": kombinacija.konfiguracija_json(),
        "hiperparametri": hp_json,
        "seed": int(seed),
        "skup": skup,
        "mape": None if metrike.mape is None else round(metrike.mape, 4),
        "mae": None if metrike.mae is None else round(metrike.mae, 3),
        "n": int(metrike.n),
        "najbolja_epoha": najbolja_epoha,
        "trajanje_s": round(trajanje, 1),
        "vreme": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S"),
        "prozori": json.dumps(po_prozorima),
    }


def dodaj_red(csv_putanja: Path, red: dict) -> None:
    """Dodaje jedan red u CSV (sa zaglavljem ako fajl još ne postoji); ne briše stare redove."""
    csv_putanja = Path(csv_putanja)
    csv_putanja.parent.mkdir(parents=True, exist_ok=True)
    novi = not csv_putanja.exists() or csv_putanja.stat().st_size == 0
    with open(csv_putanja, "a", newline="", encoding="utf-8") as f:
        pisac = csv.DictWriter(f, fieldnames=KOLONE_CSV)
        if novi:
            pisac.writeheader()
        pisac.writerow({k: ("" if red[k] is None else red[k]) for k in KOLONE_CSV})


def pokreni_validaciju(conn, radni_folder: Path, kombinacija: Kombinacija, seed: int,
                       podela: Podela = PODELA, zemlja: str = PODRAZUMEVANA_ZEMLJA,
                       komanda: str = "") -> dict:
    """Jedno pokretanje: trening do `podela.trening_do` sa validacijom, bez čuvanja modela."""
    konf = _konfiguracija_za_trening(kombinacija.konfiguracija)
    t0 = time.perf_counter()
    with _dodatno_izuzeti(kombinacija.konfiguracija.get("dodatno_izuzeti")):
        rezultat = treniraj(
            conn, radni_folder, kombinacija.pocetak, podela.trening_do, kombinacija.hp,
            zemlja=zemlja, validacija_od=podela.validacija_od,
            validacija_do=podela.validacija_do, sacuvaj=False, seed=seed, konfiguracija=konf,
        )
    trajanje = time.perf_counter() - t0
    Xv, yv = priprema.skup_za_trening(conn, podela.validacija_od, podela.validacija_do, konf,
                                      zemlja)
    prognoza = predvidi(rezultat.model, rezultat.skaler, Xv)
    _, po_prozorima = metrike_perioda(yv, prognoza, podela.validacija_od, podela.validacija_do)
    return _red(kombinacija, komanda, seed, "validacija", rezultat.metrike_validacije,
                po_prozorima, rezultat.najbolja_epoha, trajanje)


def izvedi(conn, radni_folder: Path, kombinacije: list[Kombinacija], komanda: str,
           csv_putanja: Path, podela: Podela = PODELA, seedovi=SEEDOVI_EKSPERIMENATA,
           zemlja: str = PODRAZUMEVANA_ZEMLJA, ispis=print) -> list[dict]:
    """Pokreće svaku kombinaciju sa svim seedovima i odmah upisuje svaki red u CSV."""
    redovi = []
    ukupno = len(kombinacije) * len(seedovi)
    for kombinacija in kombinacije:
        for seed in seedovi:
            red = pokreni_validaciju(conn, radni_folder, kombinacija, seed, podela, zemlja,
                                     komanda)
            dodaj_red(csv_putanja, red)
            redovi.append(red)
            ispis(f"[{len(redovi)}/{ukupno}] {kombinacija.id}, seed {seed}: "
                  f"MAPE {_broj(red['mape'], 2)} %, najbolja epoha {red['najbolja_epoha']}, "
                  f"{red['trajanje_s']:.0f} s")
    return redovi


# --- čitanje CSV-a -------------------------------------------------------------------


def ucitaj_csv(csv_putanja: Path) -> pd.DataFrame:
    """Svi redovi CSV-a; prazan okvir ako fajl ne postoji."""
    csv_putanja = Path(csv_putanja)
    if not csv_putanja.exists() or csv_putanja.stat().st_size == 0:
        return pd.DataFrame(columns=list(KOLONE_CSV))
    return pd.read_csv(csv_putanja, encoding="utf-8", dtype={"id_eksperimenta": str})


def poslednji_redovi(df: pd.DataFrame) -> pd.DataFrame:
    """Za svaki (id, seed, skup) samo poslednji upisani red (ponovljena komanda ga zamenjuje)."""
    if df.empty:
        return df
    return (df.reset_index(drop=True)
              .drop_duplicates(["id_eksperimenta", "seed", "skup"], keep="last"))


def kombinacija_iz_csv(df: pd.DataFrame, id_eksperimenta: str) -> tuple[Kombinacija, list[int]]:
    """Kombinacija i najbolje epohe po seedu iz validacionih redova datog eksperimenta."""
    redovi = poslednji_redovi(df)
    redovi = redovi[(redovi["id_eksperimenta"] == id_eksperimenta)
                    & (redovi["skup"] == "validacija")]
    if redovi.empty:
        raise KeyError(f"U CSV-u nema validacionih rezultata za eksperiment '{id_eksperimenta}'.")
    prvi = redovi.iloc[-1]
    kombinacija = Kombinacija(
        id_eksperimenta,
        date.fromisoformat(str(prvi["pocetak"])),
        json.loads(prvi["konfiguracija"]),
        Hiperparametri(**json.loads(prvi["hiperparametri"])),
    )
    epohe = [int(e) for e in redovi["najbolja_epoha"].dropna()]
    return kombinacija, epohe


def medijana_epoha(epohe: list[int]) -> int:
    """Broj epoha za finalni model: medijana najboljih epoha (odluka 4), zaokružena naviše."""
    if not epohe:
        raise ValueError("Nema najboljih epoha.")
    return int(math.ceil(statistics.median(epohe)))


# --- test ----------------------------------------------------------------------------


def postojeci_testovi(df: pd.DataFrame) -> list[str]:
    """Id-jevi eksperimenata koji već imaju rezultat na testu."""
    if df.empty:
        return []
    return sorted(df.loc[df["skup"] == "test", "id_eksperimenta"].unique())


def pokreni_test(conn, radni_folder: Path, id_eksperimenta: str, csv_putanja: Path,
                 podela: Podela = PODELA, seedovi=SEEDOVI_EKSPERIMENATA,
                 zemlja: str = PODRAZUMEVANA_ZEMLJA, ispis=print) -> list[dict]:
    """Jednokratna ocena kombinacije na testu (odluka 40).

    Trening od početka kombinacije do dana pre testa, bez validacije, sa medijanom najboljih
    epoha; prognoza za test; MAPE ukupno i po 7-dnevnim prozorima, za svaki seed.
    """
    kombinacija, epohe = kombinacija_iz_csv(ucitaj_csv(csv_putanja), id_eksperimenta)
    if len(epohe) != len(seedovi):
        ispis(f"Upozorenje: eksperiment '{id_eksperimenta}' ima {len(epohe)} najboljih epoha "
              f"umesto {len(seedovi)}.")
    hp = dataclasses.replace(kombinacija.hp, epohe=medijana_epoha(epohe))
    konf = _konfiguracija_za_trening(kombinacija.konfiguracija)
    ispis(f"Test: {id_eksperimenta}, najbolje epohe {epohe}, trening sa {hp.epohe} epoha "
          f"od {kombinacija.pocetak} do {podela.test_trening_do}.")

    Xt, yt = priprema.skup_za_trening(conn, podela.test_od, podela.test_do, konf, zemlja)
    redovi = []
    for seed in seedovi:
        t0 = time.perf_counter()
        with _dodatno_izuzeti(kombinacija.konfiguracija.get("dodatno_izuzeti")):
            rezultat = treniraj(conn, radni_folder, kombinacija.pocetak, podela.test_trening_do,
                                hp, zemlja=zemlja, sacuvaj=False, seed=seed, konfiguracija=konf)
        trajanje = time.perf_counter() - t0
        prognoza = predvidi(rezultat.model, rezultat.skaler, Xt)
        metrike, po_prozorima = metrike_perioda(yt, prognoza, podela.test_od, podela.test_do)
        red = _red(kombinacija, "test", seed, "test", metrike, po_prozorima, None, trajanje, hp)
        dodaj_red(csv_putanja, red)
        redovi.append(red)
        ispis(f"[{len(redovi)}/{len(seedovi)}] seed {seed}: MAPE na testu "
              f"{_broj(red['mape'], 2)} % (N = {red['n']}), {trajanje:.0f} s")
    return redovi


# --- sažetak ------------------------------------------------------------------------


def _broj(x, decimale: int = 2) -> str:
    """Broj sa decimalnim zarezom; prazno polje kao „—“."""
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "—"
    tekst = f"{float(x):.{decimale}f}"
    if tekst.startswith("-") and float(tekst) == 0:
        tekst = tekst[1:]                      # bez „-0,00“
    return tekst.replace(".", ",")


def proseci(df: pd.DataFrame, skup: str = "validacija") -> pd.DataFrame:
    """Proseci po kombinaciji: MAPE (prosek, std, min, max), MAE, epohe i trajanje."""
    redovi = poslednji_redovi(df)
    redovi = redovi[redovi["skup"] == skup]
    if redovi.empty:
        return pd.DataFrame()
    grupe = []
    for (komanda, id_), g in redovi.groupby(["komanda", "id_eksperimenta"], sort=False):
        epohe = [int(e) for e in g["najbolja_epoha"].dropna()]
        grupe.append({
            "komanda": komanda,
            "id_eksperimenta": id_,
            "pokretanja": len(g),
            "mape": g["mape"].mean(),
            "std": g["mape"].std(ddof=1) if len(g) > 1 else float("nan"),
            "min": g["mape"].min(),
            "max": g["mape"].max(),
            "mae": g["mae"].mean(),
            "epohe": epohe,
            "medijana_epoha": medijana_epoha(epohe) if epohe else None,
            "trajanje_s": g["trajanje_s"].mean(),
            "prozori": _prosek_prozora(g["prozori"]),
        })
    return pd.DataFrame(grupe)


def _prosek_prozora(kolona: pd.Series) -> dict:
    """Prosečan MAPE po prozoru preko pokretanja."""
    zbir: dict[str, list[float]] = {}
    for tekst in kolona.dropna():
        for k, v in json.loads(tekst).items():
            if v is not None:
                zbir.setdefault(k, []).append(float(v))
    return {k: sum(v) / len(v) for k, v in sorted(zbir.items())}


def pobednik_pocetka(tabela: pd.DataFrame, podela: Podela = PODELA) -> dict | None:
    """Pravilo odluke 4: drugi početak (2019) pobeđuje samo ako je bolji za ≥ 0,3 p. p."""
    t = tabela[tabela["komanda"] == "pocetak"].set_index("id_eksperimenta")
    prvi, drugi = id_pocetka(podela.pocetak), id_pocetka(podela.drugi_pocetak)
    if prvi not in t.index or drugi not in t.index:
        return None
    razlika = float(t.loc[prvi, "mape"] - t.loc[drugi, "mape"])
    pobednik = drugi if razlika >= PRAG_POCETKA_PP - 1e-9 else prvi
    return {"pobednik": pobednik, "razlika_pp": razlika,
            "medijana_epoha": t.loc[pobednik, "medijana_epoha"],
            "epohe": t.loc[pobednik, "epohe"]}


def pobednik_komande(tabela: pd.DataFrame, komanda: str) -> pd.Series | None:
    """Kombinacija sa najmanjim prosečnim MAPE-om na validaciji (odluke 4, 14, 16 i 19)."""
    t = tabela[tabela["komanda"] == komanda]
    if t.empty:
        return None
    return t.loc[t["mape"].idxmin()]


def naivna_prognoza(conn, od: date, do: date, zemlja: str = PODRAZUMEVANA_ZEMLJA):
    """MAPE naivne prognoze „isti sat pre 7 dana“ (odluka 31) na satima osnovnog skupa."""
    X, y = priprema.skup_za_trening(conn, od, do, osnovna_konfiguracija(), zemlja)
    return metrike_perioda(y, X["potrosnja_pre_7d"], od, do)


def _ponovljivost(df: pd.DataFrame) -> tuple[int, int, float]:
    """Ponovljena pokretanja iste kombinacije sa istim seedom (i pod drugim id-jem).

    Vraća broj takvih grupa, ukupan broj pokretanja u njima i najveću razliku MAPE-a.
    """
    if df.empty:
        return 0, 0, 0.0
    kljuc = ["pocetak", "konfiguracija", "hiperparametri", "seed", "skup"]
    grupe = [g for _, g in df.groupby(kljuc) if len(g) > 1]
    if not grupe:
        return 0, 0, 0.0
    return (len(grupe), sum(len(g) for g in grupe),
            max(float(g["mape"].max() - g["mape"].min()) for g in grupe))


_NASLOVI = {
    "pocetak": "Početak treninga (odluka 4)",
    "hiperparametri": "Hiperparametri",
    "gubitak": "Funkcija gubitka (odluka 19)",
    "ulazi": "Ulazi (odluke 14 i 16)",
    "kombinacija": "Pojedinačne kombinacije",
}


def _osnova_komande(komanda: str) -> str | None:
    return {"pocetak": id_pocetka(PODELA.pocetak), "hiperparametri": "hiperparametri-osnova",
            "gubitak": "gubitak-mae", "ulazi": "ulazi-osnova"}.get(komanda)


def _tabela_kombinacija(t: pd.DataFrame, osnova: str | None, pobednik: str | None) -> list[str]:
    linije = [
        "| Kombinacija | MAPE prosek | Δ prema osnovi (p. p.) | std | min – max | MAE | "
        "najbolje epohe | medijana | trajanje (s) |",
        "|---|---:|---:|---:|---|---:|---|---:|---:|",
    ]
    mape_osnove = (t.loc[t["id_eksperimenta"] == osnova, "mape"].iloc[0]
                   if osnova is not None and (t["id_eksperimenta"] == osnova).any() else None)
    for _, r in t.sort_values("mape").iterrows():
        ime = f"`{r['id_eksperimenta']}`"
        if r["id_eksperimenta"] == pobednik:
            ime = f"**{ime}** (pobednik)"
        elif r["id_eksperimenta"] == osnova:
            ime += " (osnova)"
        delta = "—" if mape_osnove is None else _broj(r["mape"] - mape_osnove, 2)
        linije.append(
            f"| {ime} | {_broj(r['mape'], 2)} % | {delta} | {_broj(r['std'], 2)} | "
            f"{_broj(r['min'], 2)} – {_broj(r['max'], 2)} | {_broj(r['mae'], 1)} | "
            f"{', '.join(map(str, r['epohe']))} | {r['medijana_epoha']} | "
            f"{_broj(r['trajanje_s'], 0)} |"
        )
    return linije


def _datum(d: date) -> str:
    """Datum kao u planu: '31. 5. 2021' (bez vodećih nula)."""
    return f"{d.day}. {d.month}. {d.year}"


def _tabela_prozora(t: pd.DataFrame, naivni: dict) -> list[str]:
    kljucevi = list(naivni)
    zaglavlje = " | ".join(f"od {date.fromisoformat(k).day}. {date.fromisoformat(k).month}."
                           for k in kljucevi)
    linije = [f"| Kombinacija | {zaglavlje} |", "|---|" + "---:|" * len(kljucevi)]
    for _, r in t.sort_values("mape").iterrows():
        vrednosti = " | ".join(_broj(r["prozori"].get(k), 2) for k in kljucevi)
        linije.append(f"| `{r['id_eksperimenta']}` | {vrednosti} |")
    linije.append("| *naivna* | " + " | ".join(_broj(naivni[k], 2) for k in kljucevi) + " |")
    return linije


def napravi_sazetak(conn, csv_putanja: Path, podela: Podela = PODELA,
                    zemlja: str = PODRAZUMEVANA_ZEMLJA) -> str:
    """Tekst `eksperimenti.md`: proseci, odstupanja, epohe, pobednici i naivna prognoza."""
    df = ucitaj_csv(csv_putanja)
    tabela = proseci(df, "validacija")
    naivna_val, naivni_prozori_val = naivna_prognoza(conn, podela.validacija_od,
                                                     podela.validacija_do, zemlja)
    linije = [
        "# Eksperimenti (faza 7)",
        "",
        f"Napravljeno {_datum(pd.Timestamp.now().date())} u "
        f"{pd.Timestamp.now():%H:%M} iz `{Path(csv_putanja).name}` komandom "
        "`eksperimenti.py sazetak`.",
        "",
        f"- Podela (odluka 4): trening od početka kombinacije do {_datum(podela.trening_do)}, "
        f"bez korona-perioda; validacija {_datum(podela.validacija_od)} – "
        f"{_datum(podela.validacija_do)}; test {_datum(podela.test_od)} – "
        f"{_datum(podela.test_do)}.",
        f"- Svaka kombinacija je pokrenuta sa seedovima {', '.join(map(str, SEEDOVI_EKSPERIMENATA))}; "
        "MAPE je MAPE najbolje epohe na validaciji (odluka 32). „std“ je standardna devijacija "
        "MAPE-a preko seedova.",
        "- Ako je ista kombinacija pokrenuta više puta, uzima se poslednje pokretanje za svaki seed.",
        "",
        "## Naivna prognoza (osnovna linija, odluka 31)",
        "",
        "„Isti sat pre 7 dana“, na satima osnovnog skupa ulaza.",
        "",
        f"- Validacija: MAPE **{_broj(naivna_val.mape, 2)} %** (N = {naivna_val.n} od "
        f"{naivna_val.ukupno}), MAE {_broj(naivna_val.mae, 1)}.",
    ]
    testovi = postojeci_testovi(df)
    if testovi:
        naivna_test, naivni_prozori_test = naivna_prognoza(conn, podela.test_od, podela.test_do,
                                                           zemlja)
        linije.append(f"- Test: MAPE **{_broj(naivna_test.mape, 2)} %** (N = {naivna_test.n} od "
                      f"{naivna_test.ukupno}), MAE {_broj(naivna_test.mae, 1)}.")
    else:
        linije.append("- Test: računa se tek kada postoji rezultat modela na testu.")

    if tabela.empty:
        linije += ["", "U CSV-u još nema rezultata na validaciji."]
    else:
        gore_od_naivne = tabela[tabela["mape"] >= naivna_val.mape]
        linije += ["", "Sve kombinacije su bolje od naivne prognoze na validaciji."
                   if gore_od_naivne.empty else
                   "**Kombinacije koje nisu bolje od naivne prognoze:** "
                   + ", ".join(f"`{i}`" for i in gore_od_naivne["id_eksperimenta"]) + "."]

    pobednici = []
    for komanda in ["pocetak", "hiperparametri", "gubitak", "ulazi", "kombinacija"]:
        t = tabela[tabela["komanda"] == komanda] if not tabela.empty else tabela
        if t.empty:
            continue
        osnova = _osnova_komande(komanda)
        linije += ["", f"## {_NASLOVI[komanda]}", ""]
        if komanda == "pocetak":
            p = pobednik_pocetka(tabela, podela)
            pobednik = p["pobednik"] if p else None
            if p:
                linije.append(
                    f"Pravilo odluke 4: {podela.drugi_pocetak.year} pobeđuje samo ako je prosečan "
                    f"MAPE manji za bar {_broj(PRAG_POCETKA_PP, 1)} p. p. Razlika "
                    f"({podela.pocetak.year} − {podela.drugi_pocetak.year}) je "
                    f"**{_broj(p['razlika_pp'], 2)} p. p.**, pa je pobednik **`{pobednik}`**.")
                linije.append("")
        else:
            r = pobednik_komande(tabela, komanda)
            pobednik = None if r is None or komanda == "kombinacija" else r["id_eksperimenta"]
            if pobednik is not None:
                linije.append(f"Najmanji prosečan MAPE: **`{pobednik}`**.")
                if komanda == "ulazi":
                    bolje = t[t["mape"] < t.loc[t["id_eksperimenta"] == osnova, "mape"].min()]
                    linije.append(
                        "Bolje od osnovnog skupa (odluka 16 zadržava kolonu samo ako smanji "
                        "MAPE): " + (", ".join(f"`{i}`" for i in bolje["id_eksperimenta"])
                                     if not bolje.empty else "nijedna kombinacija") + ".")
                linije.append("")
        if pobednik is not None:
            red = t[t["id_eksperimenta"] == pobednik].iloc[0]
            pobednici.append((komanda, pobednik, red))
        linije += _tabela_kombinacija(t, osnova, pobednik)
        linije += ["", "MAPE po 7-dnevnim prozorima validacije (prosek seedova, %):", ""]
        linije += _tabela_prozora(t, naivni_prozori_val)

    if pobednici:
        linije += ["", "## Pobednici po komandama", "",
                   "| Komanda | Pobednik | MAPE | std | najbolje epohe | medijana (epohe za "
                   "finalni model) |", "|---|---|---:|---:|---|---:|"]
        for komanda, pobednik, r in pobednici:
            linije.append(f"| {komanda} | `{pobednik}` | {_broj(r['mape'], 2)} % | "
                          f"{_broj(r['std'], 2)} | {', '.join(map(str, r['epohe']))} | "
                          f"{r['medijana_epoha']} |")
        linije += ["", "Epohe za finalni model su medijana tri najbolje epohe pobedničke "
                   "kombinacije (odluka 4). Konačan izbor donosi korisnik i upisuje ga u plan."]

    test = proseci(df, "test")
    if not test.empty:
        linije += ["", "## Test (jednokratna ocena, odluka 40)", "",
                   "Trening od početka kombinacije do dana pre testa, bez validacije, sa "
                   "medijanom najboljih epoha.", "",
                   "| Kombinacija | MAPE prosek | std | min – max | MAE |",
                   "|---|---:|---:|---|---:|"]
        for _, r in test.iterrows():
            linije.append(f"| `{r['id_eksperimenta']}` | {_broj(r['mape'], 2)} % | "
                          f"{_broj(r['std'], 2)} | {_broj(r['min'], 2)} – {_broj(r['max'], 2)} | "
                          f"{_broj(r['mae'], 1)} |")
        linije += ["", "MAPE po 7-dnevnim prozorima testa (prosek seedova, %):", ""]
        linije += _tabela_prozora(test, naivni_prozori_test)
        if len(testovi) > 1:
            linije += ["", f"**Upozorenje:** test je pokrenut za više kombinacija "
                       f"({', '.join(testovi)}); test tada više nije nezavisna ocena (odluka 4)."]

    grupa, pokretanja, razlika = _ponovljivost(df)
    linije += ["", "## Ponovljivost", ""]
    if grupa:
        linije.append(
            f"Iste kombinacije sa istim seedom (i pod različitim id-jevima, npr. osnova u "
            f"svakoj komandi) pokrenute su više puta: {grupa} grupa, ukupno {pokretanja} "
            f"pokretanja. Najveća razlika MAPE-a unutar grupe je {_broj(razlika, 4)} p. p.")
    else:
        linije.append("Nijedna kombinacija sa istim seedom nije pokrenuta više puta.")
    return "\n".join(linije) + "\n"


# --- komandna linija ---------------------------------------------------------------


def _proveri_bazu(conn, podela: Podela) -> None:
    """Baza mora da ima potrošnju i meteo podatke do kraja testa (preduslov faze 7)."""
    pregled = pregled_baze(conn)
    kraj = pd.Timestamp(podela.test_do) + pd.Timedelta(hours=23)
    nedostaje = [ime for ime, kljuc in (("potrošnja", "potrosnja_do"), ("meteo", "meteo_do"))
                 if pregled[kljuc] is None or pregled[kljuc] < kraj]
    if nedostaje:
        raise SystemExit(
            f"Baza nema podatke do {kraj:%Y-%m-%d %H:%M} ({', '.join(nedostaje)}): "
            f"{pregled}. Uvezite ceo trening skup (npr. weather_2021.csv) ili zadajte "
            f"--radni-folder.")


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--radni-folder", type=Path, default=PODRAZUMEVANI_RADNI_FOLDER,
                   help="radni folder sa data/potrosnja.db (podrazumevano koren projekta)")
    p.add_argument("--csv", type=Path, default=PODRAZUMEVANI_CSV, help="CSV sa rezultatima")
    p.add_argument("--md", type=Path, default=PODRAZUMEVANI_MD, help="izlaz komande sazetak")
    komande = p.add_subparsers(dest="komanda", required=True)
    komande.add_parser("pocetak", help="trening od 2018 prema treningu od 2019")
    komande.add_parser("hiperparametri", help="mala mreža izbora hiperparametara")
    komande.add_parser("gubitak", help="mae prema mape")
    komande.add_parser("ulazi", help="bez polupraznika i + po jedna meteo kolona")
    k = komande.add_parser("kombinacija", help="jedna proizvoljna kombinacija")
    hp, konf = OSNOVNI_HIPERPARAMETRI, osnovna_konfiguracija()
    k.add_argument("--naziv", required=True, help="id eksperimenta postaje kombinacija-<naziv>")
    k.add_argument("--pocetak", type=date.fromisoformat, default=PODELA.pocetak)
    k.add_argument("--neuroni", type=int, nargs="+", default=list(hp.neuroni))
    k.add_argument("--epohe", type=int, default=hp.epohe)
    k.add_argument("--batch", type=int, default=hp.batch)
    k.add_argument("--stopa", type=float, default=hp.stopa_ucenja)
    k.add_argument("--aktivacija", default=hp.aktivacija)
    k.add_argument("--gubitak", default=hp.funkcija_gubitka)
    k.add_argument("--meteo", nargs="+", default=konf["meteo_ulazi"])
    k.add_argument("--bez-polupraznika", action="store_true")
    t = komande.add_parser("test", help="jednokratna ocena izabrane kombinacije na testu")
    t.add_argument("--id", required=True, dest="id_eksperimenta")
    t.add_argument("--ponovo", action="store_true",
                   help="pokreni iako u CSV-u već postoji test rezultat")
    komande.add_parser("sazetak", help="eksperimenti.md iz CSV-a")
    return p


def _kombinacija_iz_argumenata(a) -> Kombinacija:
    konf = _sa_izuzetkom_snega({"meteo_ulazi": list(a.meteo),
                                "polupraznik": not a.bez_polupraznika})
    hp = Hiperparametri(list(a.neuroni), a.epohe, a.batch, a.stopa, a.aktivacija, a.gubitak)
    return Kombinacija(f"kombinacija-{a.naziv}", a.pocetak, konf, hp)


def main(argv: list[str] | None = None) -> int:
    a = _parser().parse_args(argv)
    if not putanja_baze(a.radni_folder).exists():
        raise SystemExit(f"Baza ne postoji: {putanja_baze(a.radni_folder)}")

    with contextlib.closing(otvori(a.radni_folder)) as conn:
        if a.komanda == "sazetak":
            tekst = napravi_sazetak(conn, a.csv)
            a.md.parent.mkdir(parents=True, exist_ok=True)
            a.md.write_text(tekst, encoding="utf-8")
            print(f"Sažetak je u {a.md}")
            return 0

        if a.komanda == "test":
            vec = postojeci_testovi(ucitaj_csv(a.csv))
            if vec:
                print(f"UPOZORENJE: u {a.csv} već postoji rezultat na testu za: "
                      f"{', '.join(vec)}. Test se radi samo jednom (odluka 4); ako se posle "
                      f"njega nešto menja, test više nije nezavisan.")
                if not a.ponovo:
                    print("Test nije pokrenut. Za ponovno pokretanje dodajte --ponovo.")
                    return 2
            _proveri_bazu(conn, PODELA)
            pokreni_test(conn, a.radni_folder, a.id_eksperimenta, a.csv)
            return 0

        _proveri_bazu(conn, PODELA)

        kombinacije = {
            "pocetak": kombinacije_pocetka,
            "hiperparametri": kombinacije_hiperparametara,
            "gubitak": kombinacije_gubitka,
            "ulazi": kombinacije_ulaza,
            "kombinacija": lambda: [_kombinacija_iz_argumenata(a)],
        }[a.komanda]()
        izvedi(conn, a.radni_folder, kombinacije, a.komanda, a.csv)
    return 0


def _izlaz_utf8() -> None:
    """Ispis u UTF-8 i kada izlaz nije UTF-8 (npr. preusmeren u Git Bash-u, cp1252).

    Bez ovoga ispis sa č, ć, š, ž pada sa `UnicodeEncodeError` (npr. upozorenje komande `test`).
    """
    for tok in (sys.stdout, sys.stderr):
        if hasattr(tok, "reconfigure"):
            tok.reconfigure(encoding="utf-8")


if __name__ == "__main__":
    _izlaz_utf8()
    sys.exit(main())
