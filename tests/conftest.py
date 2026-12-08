"""Zajednički fixture-i za sve faze (ugovor, odeljak 12; odluka 31).

- `radni_folder`: prazan radni folder u `tmp_path`;
- `prazna_baza`: otvorena prazna baza tog radnog foldera (zatvara se posle testa);
- `generator_csv`: pravi male CSV fajlove potrošnje i meteo podataka u originalnom formatu;
- `folder_training`: putanja do `Training/`, a test se preskače ako folder ne postoji.
"""

import math
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pytest

from services.putanje import otvori

KOREN_PROJEKTA = Path(__file__).resolve().parents[1]


def _datum(d) -> date:
    return pd.Timestamp(d).date()


def _sat(t) -> pd.Timestamp:
    """Ključ sata za izmene: 'YYYY-MM-DD HH:MM' ili Timestamp, zaokruženo na početak sata."""
    return pd.Timestamp(t).floor("h")


def _oznaka_5min(oznaka: str) -> str:
    """'HH:MM' ili 'HH:MM:SS' u 'HH:MM:SS'."""
    return oznaka if oznaka.count(":") == 2 else oznaka + ":00"


def _broj(v) -> str:
    """Zapis broja kao u izvornim fajlovima (npr. 2564.113); None je prazna ćelija."""
    if v is None:
        return ""
    if isinstance(v, str):
        return v
    if isinstance(v, int):
        return str(v)
    return repr(round(float(v), 3))


class GeneratorCsv:
    """Pravi male CSV fajlove u formatu fajlova iz `Training/` (videti „Nalazi“ u planu).

    **Potrošnja** (`potrosnja`, `potrosnja_period`): jedan fajl po danu,
    `<folder_potrosnje>/YYYYMM/YYYYMMDD_load.csv`, zaglavlje `Time Stamp,Load`, oznake
    `MM/DD/YYYY HH:MM:SS` na svakih 5 minuta, bez BOM-a, kraj reda LF. Dani promene sata u SAD
    prave se automatski kao u izvornim fajlovima:
    - mart (druga nedelja): nema oznaka `02:00:00`–`02:55:00` (276 redova);
    - novembar (prva nedelja): oznake `01:00:00`–`01:55:00` javljaju se dvaput, **naizmenično u
      parovima** (`01:00`, `01:00`, `01:05`, `01:05` …), kao u izvornim fajlovima; prvi red para
      je pre pomeranja sata (vrednost profila u `01:MM`), drugi posle (vrednost profila u
      `02:MM`), ukupno 300 redova.

    **Meteo** (`meteo`): jedan fajl za period, sa UTF-8 BOM-om, 21 kolonom originalnog zaglavlja
    i jednim redom po satu. Ponoć je zapisana samo kao datum (`MM-DD-YY`, npr. `01-05-21`),
    ostali sati kao `M/D/YY H:MM` (npr. `1/5/21 7:00`). Sati iz `sati_sa_59` zapisani su minut
    ranije (npr. `2:00` kao `1:59`). Mart: nema reda za 2:00; novembar: dva reda `1:00`
    (drugi ima `temp` niži za 0,3). Kolone `precipprob`, `preciptype` i `severerisk` su prazne.

    Vrednosti su glatke i bez ponavljanja (`profil_potrosnje`, `profil_temperature`), pa same
    ne aktiviraju nijedno pravilo čišćenja iz odluke 3; greške se dodaju parametrima `izmene`,
    `izostavi`, `dodaj` i `duplikati`.
    """

    ZAGLAVLJE_POTROSNJE = "Time Stamp,Load"
    KOLONE_METEO = (
        "datetime", "temp", "feelslike", "dew", "humidity", "precip", "precipprob",
        "preciptype", "snow", "snowdepth", "windgust", "windspeed", "winddir",
        "sealevelpressure", "cloudcover", "visibility", "solarradiation", "solarenergy",
        "uvindex", "severerisk", "conditions",
    )

    def __init__(self, folder: Path):
        self.folder = Path(folder)
        self.folder_potrosnje = self.folder / "potrosnja"
        self.folder_meteo = self.folder / "meteo"

    # --- kalendar i profili ----------------------------------------------------

    @staticmethod
    def dani_promene_sata(godina: int) -> tuple[date, date]:
        """Dani promene sata u SAD: (druga nedelja u martu, prva nedelja u novembru)."""
        prvi_mart = date(godina, 3, 1)
        mart = prvi_mart + timedelta(days=(6 - prvi_mart.weekday()) % 7 + 7)
        prvi_nov = date(godina, 11, 1)
        novembar = prvi_nov + timedelta(days=(6 - prvi_nov.weekday()) % 7)
        return mart, novembar

    @staticmethod
    def profil_potrosnje(t) -> float:
        """Podrazumevana 5-minutna potrošnja u trenutku `t` (lokalno vreme).

        Dnevni oblik oko 2.000 (noću ~1.700, danju ~2.400), vikendom 10 % niže, uz mali rast
        unutar dana (0,01 po 5 minuta), da se nijedna vrednost u danu ne ponovi.
        """
        t = pd.Timestamp(t)
        sat = t.hour + t.minute / 60
        dnevni = 2050 - 350 * math.cos(2 * math.pi * (sat - 3) / 24)
        if t.day_of_week >= 5:
            dnevni *= 0.9
        rast = 0.01 * (t.hour * 12 + t.minute / 5)
        return dnevni + rast

    @staticmethod
    def profil_temperature(t) -> float:
        """Podrazumevana temperatura (°C) u satu `t`: godišnji i dnevni ciklus."""
        t = pd.Timestamp(t)
        godisnji = 10 - 12 * math.cos(2 * math.pi * (t.day_of_year - 15) / 365)
        dnevni = 5 * math.sin(2 * math.pi * (t.hour - 9) / 24)
        return round(godisnji + dnevni, 1)

    # --- potrošnja -------------------------------------------------------------

    def potrosnja(
        self,
        dan,
        *,
        izmene: dict | None = None,
        izostavi=(),
        dodaj=(),
        profil=None,
        folder: Path | None = None,
    ) -> Path:
        """Pravi dnevni fajl potrošnje za `dan` i vraća njegovu putanju.

        - `izmene`: `{'HH:MM' ili 'HH:MM:SS': vrednost}`; `None` je prazna ćelija, broj se upisuje
          kao broj, tekst doslovno (npr. `{'10:05': 0, '10:10': -150, '10:15': None}`). Na dan
          promene sata u novembru menja oba reda sa tom oznakom.
        - `izostavi`: oznake čiji se redovi brišu.
        - `dodaj`: `[(oznaka 'HH:MM:SS', vrednost)]`, redovi umetnuti po redosledu oznaka
          (npr. nepravilna oznaka `('01:13:16', 1719.3)`).
        - `profil`: funkcija `Timestamp -> float` umesto `profil_potrosnje`.
        - `folder`: koren foldera potrošnje umesto `folder_potrosnje`.
        """
        d = _datum(dan)
        profil = profil or self.profil_potrosnje
        mart, novembar = self.dani_promene_sata(d.year)
        pocetak = pd.Timestamp(d)

        redovi: list[tuple[str, object]] = []
        for minut in range(0, 24 * 60, 5):
            t = pocetak + pd.Timedelta(minutes=minut)
            oznaka = t.strftime("%H:%M:%S")
            if d == mart and t.hour == 2:
                continue
            redovi.append((oznaka, profil(t)))
            if d == novembar and t.hour == 1:
                redovi.append((oznaka, profil(t + pd.Timedelta(hours=1))))

        izmene = {_oznaka_5min(k): v for k, v in (izmene or {}).items()}
        izostavi = {_oznaka_5min(k) for k in izostavi}
        redovi = [(o, izmene.get(o, v)) for o, v in redovi if o not in izostavi]
        for oznaka, vrednost in dodaj:
            oznaka = _oznaka_5min(oznaka)
            mesto = sum(1 for o, _ in redovi if o <= oznaka)
            redovi.insert(mesto, (oznaka, vrednost))

        datum_tekst = d.strftime("%m/%d/%Y")
        linije = [self.ZAGLAVLJE_POTROSNJE]
        linije += [f"{datum_tekst} {o},{_broj(v)}" for o, v in redovi]

        koren = Path(folder) if folder is not None else self.folder_potrosnje
        putanja = koren / d.strftime("%Y%m") / d.strftime("%Y%m%d_load.csv")
        putanja.parent.mkdir(parents=True, exist_ok=True)
        with open(putanja, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(linije) + "\n")
        return putanja

    def potrosnja_period(self, od, do, **kwargs) -> list[Path]:
        """Pravi dnevne fajlove potrošnje za svaki dan od `od` do `do` (uključivo).

        Ostali argumenti idu u `potrosnja` za svaki dan.
        """
        dani = pd.date_range(_datum(od), _datum(do), freq="D")
        return [self.potrosnja(d, **kwargs) for d in dani]

    # --- meteo -----------------------------------------------------------------

    @staticmethod
    def oznaka_meteo(t, sa_59: bool = False) -> str:
        """Oznaka sata kao u meteo fajlovima: ponoć `MM-DD-YY`, ostalo `M/D/YY H:MM`."""
        t = pd.Timestamp(t)
        if t.hour == 0 and not sa_59:
            return t.strftime("%m-%d-%y")
        if sa_59:
            t = t - pd.Timedelta(minutes=1)
        return f"{t.month}/{t.day}/{t:%y} {t.hour}:{t.minute:02d}"

    def _meteo_red(self, t: pd.Timestamp) -> dict:
        temp = self.profil_temperature(t)
        dan = 6 <= t.hour <= 21
        talas = math.sin(2 * math.pi * (t.hour - 9) / 24)
        return {
            "temp": temp,
            "feelslike": round(temp - 2, 1),
            "dew": round(temp - 6, 1),
            "humidity": round(70 - 20 * talas, 2),
            "precip": 0.0,
            "precipprob": None,
            "preciptype": None,
            "snow": 0.0,
            "snowdepth": 0.0,
            "windgust": 30.0 if t.hour % 3 == 0 else None,
            "windspeed": round(12 + 0.1 * t.hour, 1),
            "winddir": 180.0,
            "sealevelpressure": 1015.0,
            "cloudcover": 50.0,
            "visibility": 15.9,
            "solarradiation": 300.0 if dan else None,
            "solarenergy": 1.1 if dan else None,
            "uvindex": 3 if dan else 0,
            "severerisk": None,
            "conditions": "Partially cloudy" if t.hour % 2 else "Clear",
        }

    def meteo(
        self,
        od,
        do,
        *,
        ime: str | None = None,
        izmene: dict | None = None,
        duplikati=(),
        izostavi=(),
        sati_sa_59=(2, 14),
        dodatne_kolone: dict | None = None,
        profil_temperature=None,
    ) -> Path:
        """Pravi meteo fajl za sve sate od `od` 00:00 do `do` 23:00 i vraća njegovu putanju.

        - `ime`: naziv fajla (podrazumevano `weather_<godina od>.csv`), u `folder_meteo`.
        - `izmene`: `{('YYYY-MM-DD HH:MM', kolona): vrednost}`; `None` je prazna ćelija
          (npr. `{('2021-01-05 07:00', 'temp'): 999.0}`). Na novembarski dupli sat menja oba reda.
        - `duplikati`: sati (`'YYYY-MM-DD HH:MM'`) čiji se red ponavlja odmah ispod, kao tačna kopija.
        - `izostavi`: sati čiji se red briše.
        - `sati_sa_59`: sati u danu zapisani minut ranije (`2:00` kao `1:59`); `()` isključuje.
        - `dodatne_kolone`: `{naziv: vrednost}`, kolone dodate na kraj, ista vrednost u svakom redu.
        - `profil_temperature`: funkcija `Timestamp -> float` umesto `profil_temperature`.
        """
        od_d, do_d = _datum(od), _datum(do)
        profil = profil_temperature or self.profil_temperature
        izmene = {(_sat(k[0]), k[1]): v for k, v in (izmene or {}).items()}
        duplikati = {_sat(t) for t in duplikati}
        izostavi = {_sat(t) for t in izostavi}
        sati_sa_59 = set(sati_sa_59)
        dodatne_kolone = dodatne_kolone or {}

        redovi: list[tuple[str, dict]] = []
        for t in pd.date_range(od_d, pd.Timestamp(do_d) + pd.Timedelta(hours=23), freq="h"):
            mart, novembar = self.dani_promene_sata(t.year)
            if t.date() == mart and t.hour == 2:
                continue
            if t in izostavi:
                continue
            vrednosti = self._meteo_red(t)
            vrednosti["temp"] = profil(t)
            for (sat, kolona), v in izmene.items():
                if sat == t:
                    vrednosti[kolona] = v
            vrednosti.update(dodatne_kolone)
            oznaka = self.oznaka_meteo(t, sa_59=t.hour in sati_sa_59)
            redovi.append((oznaka, vrednosti))
            if t.date() == novembar and t.hour == 1:
                drugi = dict(vrednosti)
                if isinstance(drugi["temp"], (int, float)):
                    drugi["temp"] = round(drugi["temp"] - 0.3, 1)
                redovi.append((oznaka, drugi))
            if t in duplikati:
                redovi.append((oznaka, dict(vrednosti)))

        kolone = list(self.KOLONE_METEO) + list(dodatne_kolone)
        linije = [",".join(kolone)]
        for oznaka, vrednosti in redovi:
            celije = [oznaka] + [_broj(vrednosti[k]) for k in kolone[1:]]
            linije.append(",".join(celije))

        putanja = self.folder_meteo / (ime or f"weather_{od_d.year}.csv")
        putanja.parent.mkdir(parents=True, exist_ok=True)
        with open(putanja, "w", encoding="utf-8-sig", newline="\n") as f:
            f.write("\n".join(linije) + "\n")
        return putanja


@pytest.fixture
def radni_folder(tmp_path) -> Path:
    """Prazan radni folder u `tmp_path` (odluka 17)."""
    folder = tmp_path / "radni"
    folder.mkdir()
    return folder


@pytest.fixture
def prazna_baza(radni_folder):
    """Otvorena prazna baza radnog foldera; zatvara se posle testa."""
    conn = otvori(radni_folder)
    yield conn
    conn.close()


@pytest.fixture
def generator_csv(tmp_path) -> GeneratorCsv:
    """Generator malih CSV fajlova u originalnom formatu, u `tmp_path / 'ulaz'`."""
    return GeneratorCsv(tmp_path / "ulaz")


@pytest.fixture
def folder_training() -> Path:
    """Putanja do `Training/` u korenu projekta; test se preskače ako folder ne postoji."""
    folder = KOREN_PROJEKTA / "Training"
    if not folder.is_dir():
        pytest.skip("Folder Training/ ne postoji.")
    return folder
