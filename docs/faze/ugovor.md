# Ugovor između faza

Ovaj dokument određuje sve što više faza mora da razume na isti način: strukturu projekta, šemu baze, imena modula, potpise funkcija, zajedničke tipove i konstante. Sve faze ga poštuju doslovno.

- **Izvor istine za odluke** je [plan-rada.md](../plan-rada.md) („Donete odluke“). Ovaj ugovor samo pretvara te odluke u imena i potpise.
- **Ugovor se ne menja prećutno.** Ako agent zaključi da ugovor mora da se promeni, staje, upisuje predlog u „Otvorena pitanja“ u planu i javlja korisniku. Tek kad korisnik potvrdi, menja se ovaj fajl, pa onda kod.
- Faza 0 pravi kostur prema ovom ugovoru. Ostale faze popunjavaju tela funkcija, ali ne menjaju njihove potpise.

**Status:** potvrđen 8. 12. 2026 (plan, odluke 21–32); dopunjen odlukama 33–36, 39, 41, 49–51, 62 i 64.

## 1. Struktura projekta

*Potvrđeno (plan, odluka 23).*

```
app.py                      ← Streamlit interfejs; samo poziva services/ (faza 6, odeljak odbrane faza 8)
eksperimenti.py             ← skript za eksperimente (faza 7); poziva services/, ne piše u models/
requirements.txt            ← faza 0
pytest.ini                  ← faza 0; marker `spori`, podrazumevano isključen (odeljak 12)
services/
  __init__.py
  konfiguracija.py          ← SVE konstante (pragovi, granice, tekstovi, praznici, SEED, konfiguracija modela)
  putanje.py                ← putanje unutar radnog foldera
  tipovi.py                 ← zajedničke dataclass klase i izuzeci
  uvoz.py                   ← uvoz i čišćenje (faza 2)
  kalendar.py               ← praznici i kalendarske karakteristike (faza 3)
  priprema.py               ← selekcija podataka, ulazi, skaliranje, podela (faza 3)
  metrike.py                ← MAPE i MAE (faza 4)
  verzije_modela.py         ← model_vN: čuvanje, lista, učitavanje (faza 4)
  trening.py                ← pravljenje i trening mreže (faza 4)
  prognoza.py               ← prognoza, nedostajući ulazi, izvoz, prikaz (faza 5)
  odbrana.py                ← popunjavanje obrasca (faza 8)
data_access/
  __init__.py
  baza.py                   ← otvaranje baze i šema (faza 0)
  repozitorijum.py          ← sve funkcije čitanja i pisanja (faza 0)
alati/
  profilisanje.py           ← profilisanje sirovih CSV fajlova (faza 1)
  pripremi_simulaciju.py    ← priprema foldera simulacija/ (faza 8)
  pripremi_bazu.py          ← baza radnog foldera iz Training/ (faza 12, odluke 56 i 60)
istrazivanje/               ← kod istraživanja za model_v4; pravila kao za alati/ (faza 11, odluke 53 i 59)
tests/                      ← pytest; svaka faza dodaje svoje testove
  conftest.py               ← zajednički fixture-i (faza 0, odeljak 12)
```

Radni folder (podrazumevano koren projekta, za simulaciju `simulacija/`) sadrži:

```
data/potrosnja.db
models/model_v1/ { model.keras, scaler.joblib, info.json }
exports/
```

Izveštaj i rezultati eksperimenata idu u `docs/izvestaj/`, koji je u repozitorijumu (odluka 54).

## 2. Pravila slojeva

*Potvrđeno (plan, odluka 24).*

- `app.py` i `eksperimenti.py` uvoze samo iz `services/`. Nikad ne uvoze `data_access/` ni `sqlite3` i ne otvaraju CSV fajlove ni bazu direktno.
- `services/` uvozi `data_access/`. Celu poslovnu logiku i selekciju podataka (plan, faza 2) radi servisni sloj.
- `data_access/` samo čita i piše u bazu. Ne filtrira po poslovnim pravilima, ne popunjava rupe i ne zna ništa o modelu.
- Fajlove van baze (uvezeni CSV, CSV izvoz, obrazac, fajlovi modela) obrađuje servisni sloj. Interfejs predaje izabrani fajl servisu kakav jeste i ne čita ga sam.
- Izuzetak: skriptovi u `alati/` smeju direktno da čitaju sirove CSV fajlove i prave njihove isečene kopije, ali u bazu upisuju samo preko servisa za uvoz.
- Servisi nemaju ugrađenu putanju do `Training/`; fajlove uvek bira korisnik.

## 3. Vreme

*Potvrđeno (plan, odluka 21).*

- Sve vremenske oznake su **lokalno vreme bez vremenske zone** (odluka 2), a sat se označava **svojim početkom** (odluka 12).
- U bazi je vreme `TEXT` u formatu `YYYY-MM-DD HH:MM:SS` (npr. `2021-08-31 00:00:00`). Tako je leksikografski poredak isti kao vremenski.
- U Pythonu je vreme `pandas.Timestamp` bez zone (`datetime64` bez zone). Jedinica (`ns` ili `us`, zavisno od verzije pandasa) nije deo ugovora i testovi je ne porede (odluka 36). `data_access` pretvara u tekst pri pisanju i nazad pri čitanju.
- Svaki dan ima tačno 24 sata, od `00:00` do `23:00`.

## 4. Šema baze

*Potvrđeno (plan, odluka 21): cela šema.*

```sql
CREATE TABLE IF NOT EXISTS potrosnja (
    vreme        TEXT PRIMARY KEY,
    opterecenje  REAL               -- NULL = duža rupa (odluka 3)
);

CREATE TABLE IF NOT EXISTS meteo (
    vreme            TEXT PRIMARY KEY,
    temp REAL, feelslike REAL, dew REAL, humidity REAL,
    precip REAL, snow REAL, snowdepth REAL,
    windgust REAL, windspeed REAL, winddir REAL,
    sealevelpressure REAL, cloudcover REAL, visibility REAL,
    solarradiation REAL, solarenergy REAL, uvindex REAL,
    conditions TEXT
);

-- Jedno pokretanje prognoze (u planu ranije „verzija prognoze“, odluka 5)
CREATE TABLE IF NOT EXISTS pokretanje_prognoze (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    vreme_izvrsavanja  TEXT NOT NULL,     -- 'YYYY-MM-DD HH:MM:SS'
    pocetak            TEXT NOT NULL,     -- prvi prognozirani sat
    broj_dana          INTEGER NOT NULL,  -- 1..7
    verzija_modela     TEXT NOT NULL,     -- npr. 'model_v3' (odluka 18)
    csv_fajl           TEXT               -- putanja automatskog izvoza
);

CREATE TABLE IF NOT EXISTS prognoza (
    pokretanje_id  INTEGER NOT NULL REFERENCES pokretanje_prognoze(id),
    vreme          TEXT NOT NULL,
    opterecenje    REAL NOT NULL,
    PRIMARY KEY (pokretanje_id, vreme)
);

CREATE TABLE IF NOT EXISTS dnevnik_uvoza (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    fajl             TEXT NOT NULL,
    vrsta            TEXT NOT NULL,      -- 'potrosnja' | 'meteo'
    vreme_uvoza      TEXT NOT NULL,
    od               TEXT,               -- prvi upisani sat
    do               TEXT,               -- poslednji upisani sat
    broj_uvezenih    INTEGER NOT NULL,   -- upisani satni redovi
    broj_odbacenih   INTEGER NOT NULL,   -- potrošnja: nevažeće 5-min tačke; meteo: nevažeće ćelije
    broj_popunjenih  INTEGER NOT NULL,   -- potrošnja: interpolirani sati; meteo: interpolirane ćelije
    broj_praznih     INTEGER NOT NULL,   -- potrošnja: sati ostavljeni NULL; meteo: ćelije ostavljene NULL
    napomena         TEXT                -- preskočene kolone (odluka 10)
);
```

Brojevi u dnevniku se sabiraju samo unutar iste `vrsta`, jer imaju različite jedinice.

- **Merenja se upisuju zamenom** (`INSERT … ON CONFLICT(vreme) DO UPDATE`), odluka 5. Uvoz meteo podataka menja samo kolone koje fajl ima; ostale kolone postojećeg reda zadržavaju vrednost (odluka 21).
- **NULL ne briše postojeću vrednost** (odluka 33): `DO UPDATE SET kolona = COALESCE(excluded.kolona, kolona)`, za potrošnju i za svaku meteo kolonu. NULL red se upisuje samo za sat koji još ne postoji.
- **Relevantna prognoza** za sat je ona iz pokretanja sa **najvećim `id`** (`id` raste sa vremenom izvršavanja).
- **Uvoz piše red za svaki sat** od prvog do poslednjeg sata obrađene serije, i kada su vrednosti NULL. Zato je „uvezeni meteorološki period“ (odluka 11) jednak `MIN(vreme)`–`MAX(vreme)` tabele `meteo`.

## 5. `data_access` (faza 0 ga implementira u celosti)

*Potvrđeno (plan, odluka 25).*

`data_access/baza.py`:

```python
def otvori_bazu(putanja_baze: Path) -> sqlite3.Connection
    # pravi folder i šemu ako ne postoje; foreign_keys ON
```

`data_access/repozitorijum.py`:

```python
def upisi_potrosnju(conn, df: pd.DataFrame) -> int              # kolone: vreme, opterecenje; vraća broj redova; NULL ne briše postojeću vrednost (odluka 33)
def upisi_meteo(conn, df: pd.DataFrame) -> int                  # kolone: vreme + bilo koji podskup meteo kolona; ažurira samo te kolone; NULL ne briše postojeću vrednost
def citaj_potrosnju(conn, od=None, do=None) -> pd.DataFrame     # [vreme, opterecenje], od/do uključivo, sortirano
def citaj_meteo(conn, od=None, do=None, kolone=None) -> pd.DataFrame
def opseg_potrosnje(conn) -> tuple[pd.Timestamp | None, pd.Timestamp | None]   # samo ne-NULL vrednosti
def opseg_meteo(conn) -> tuple[pd.Timestamp | None, pd.Timestamp | None]       # svi redovi
def upisi_pokretanje_prognoze(conn, vreme_izvrsavanja, pocetak, broj_dana,
                              verzija_modela, csv_fajl, df: pd.DataFrame) -> int  # jedna transakcija; vraća id
def citaj_najnovije_prognoze(conn, od, do) -> pd.DataFrame
    # [vreme, opterecenje, pokretanje_id, vreme_izvrsavanja, verzija_modela]; po jedan red po satu
def upisi_dnevnik_uvoza(conn, zapis: dict) -> None               # ključevi = kolone dnevnika bez id
def citaj_dnevnik_uvoza(conn) -> pd.DataFrame
```

- `od` i `do` su `pd.Timestamp` ili `None` (bez granice), uključivo.
- `data_access` ne uvozi ništa iz `services/`; radi samo sa `sqlite3`, `pandas` i standardnim tipovima. Servis pretvara `IzvestajUvoza` u rečnik (`dataclasses.asdict`); ključevi rečnika su tačno kolone dnevnika bez `id`, a `data_access` samo pretvara `Timestamp` u tekst (odluka 34).
- **Transakcije:** svaka funkcija koja upisuje sama završava svoju transakciju (`commit`, a kod greške `rollback`). Posle povratka podaci su u bazi ili nije upisano ništa. Pokretanje prognoze (zaglavlje i svi sati) je jedna transakcija.
- **Konekcija:** ko je otvori, taj je i zatvara. Funkcije u `data_access/` primaju otvorenu konekciju i ne zatvaraju je. Aplikacija otvara bazu za svaku akciju i zatvara je posle nje (`contextlib.closing`).

## 6. Zajednički tipovi (`services/tipovi.py`, faza 0)

*Potvrđeno (plan, odluka 26).*

```python
@dataclass
class IzvestajUvoza:
    fajl: str; vrsta: str
    vreme_uvoza: pd.Timestamp     # postavlja servis, isto za sve fajlove jednog uvoza (odluka 34)
    od: pd.Timestamp | None; do: pd.Timestamp | None
    broj_uvezenih: int; broj_odbacenih: int; broj_popunjenih: int; broj_praznih: int
    napomena: str = ""

@dataclass
class Hiperparametri:
    neuroni: list[int]            # dužina = broj skrivenih slojeva (odluka 7)
    epohe: int
    batch: int
    stopa_ucenja: float
    aktivacija: str               # 'relu' | 'tanh' | 'sigmoid' | 'elu'
    funkcija_gubitka: str         # 'mae' | 'mape'

@dataclass
class Metrike:
    mape: float | None; mae: float | None; n: int; ukupno: int   # odluka 6; mape u procentima (4.2 = 4,2 %)

@dataclass
class RezultatTreninga:
    verzija: str | None           # None ako se ne čuva (eksperimenti)
    model: object; skaler: object; info: dict
    istorija: dict                # keras History.history
    najbolja_epoha: int | None    # 1-indeksirano; None bez validacije
    metrike_validacije: Metrike | None

@dataclass
class OpisVerzije:
    naziv: str                    # 'model_v3'
    opis: str                     # npr. 'v3 — 2018 — 30.8.2021' (format: odluka 39)
    info: dict

@dataclass
class RezultatPrognoze:
    prognoza: pd.DataFrame        # [vreme, opterecenje]
    pokretanje_id: int
    csv_putanja: Path
    poruke: list[str]             # npr. o zameni potrošnje (odluka 11)

class NevazeciZahtev(Exception):   # pogrešan unos korisnika (npr. validacija se preklapa sa treningom, fajl u pogrešnom formatu)
class PrognozaOdbijena(Exception): # prognoza se ne pokreće (odluka 11); poruka je za korisnika
```

- **Greške za korisnika** su samo `NevazeciZahtev` i `PrognozaOdbijena`. Njihova poruka je na ijekavskom i razumljiva korisniku; interfejs je prikazuje kao `st.error`, bez tehničkih detalja.
- **Svaki drugi izuzetak je greška u programu.** Interfejs ga prikazuje ceo, sa tragom poziva (`st.exception`).
- **Neispravan fajl odbija ceo uvoz:** ako je u višestrukom uvozu jedan fajl u pogrešnom formatu, baca se `NevazeciZahtev` sa nazivom fajla i ništa se ne upisuje, ni u podatke ni u dnevnik.

## 7. Konstante (`services/konfiguracija.py`)

*Potvrđeno (plan, odluka 27).*

Faza 0 pravi fajl sa svim imenima ispod. Vrednosti koje još nisu poznate dobijaju `None` ili `TODO` komentar i popunjavaju se u navedenoj fazi.

| Ime | Vrednost | Odluka |
|---|---|---|
| `PRAG_ODSTUPANJA` | `0.20` | 3 |
| `OKOLINA_TACAKA` | `6` (±6 tačaka, ±30 min) | 3 |
| `NIZ_ISTIH_VREDNOSTI` | `6` | 3 |
| `MIN_TACAKA_PO_SATU` | `6` | 3 |
| `MAKS_RUPA_ZA_INTERPOLACIJU` | `6` (najduža rupa koja se interpolira pri uvozu) | 3 |
| `MAKS_SATI_VAN_METEO_PERIODA` | `6` (koliko sati van uvezenog meteo perioda prognoza sme da popuni) | 11 |
| `FIZICKE_GRANICE` | `{'temp': (-40, 45), 'feelslike': (-40, 45), 'humidity': (1, 100), …}`; par (min, max), krajevi uključeni, `None` = bez granice sa te strane; vrednosti za svih 16 brojnih kolona su u tabeli odluke 10 (potvrđeno posle faze 1, 10. 12. 2026) | 3, 10 |
| `METEO_KOLONE` | 16 numeričkih kolona iz šeme + `conditions` | 10 |
| `METEO_BEZ_POPUNJAVANJA` | `windgust`, `solarradiation`, `solarenergy`, `winddir`, `conditions` | 10 |
| `IZBACENE_KOLONE` | `precipprob`, `preciptype`, `severerisk` | 10 |
| `DOZVOLJENI_METEO_ULAZI` | 12 kolona iz prvog reda tabele u odluci 16 | 16 |
| `IZUZETI_PERIODI` | `[('2020-03-15', '2020-05-31')]` (uključivo, ceo dan) | 4 |
| `PODRAZUMEVANA_ZEMLJA` | `'US'` | 1 |
| `PRAZNICI_US`, `POLUPRAZNICI_US` | nazivi iz biblioteke `holidays` (faza 3 proverava tačne nazive) | 14 |
| `SEED` | `42`; `SEEDOVI_EKSPERIMENATA = (42, 43, 44)` | 4 |
| `KONFIGURACIJA_MODELA` | `{'meteo_ulazi': ['temp', 'feelslike', 'dew', 'humidity', 'uvindex'], 'polupraznik': True, 'dodatni_ulazi': ['temp_sr_24h', 'temp_sr_72h', 'temp_dan_pre_7d', 'razlika_temp_7d', 'potrosnja_pre_14d', 'prosek_4_sedmice'], 'funkcija_gubitka': 'mape'}` (odluke 41 i 49; početno bez `uvindex` i bez `dodatni_ulazi`, sa `'mae'`); jedino mesto podrazumevane funkcije gubitka. Ključ `dodatni_ulazi` nije obavezan (odeljak 8) | 19, 41, 44, 49 |
| `DOZVOLJENI_DODATNI_ULAZI` | `('temp_sr_24h', 'temp_sr_72h', 'temp_dan_pre_7d', 'razlika_temp_7d', 'potrosnja_pre_14d', 'prosek_4_sedmice')`; definicije su u odeljku 8 | 44, 49 |
| `PODRAZUMEVANI_HIPERPARAMETRI` | `Hiperparametri([256, 128], 18, 256, 0.001, 'relu', KONFIGURACIJA_MODELA['funkcija_gubitka'])` (odluke 44 i 49); pre toga `([128, 64], 24, 256, …)` iz faze 7 (odluka 41), a početne `([64, 32], 50, 64, 0.001, 'relu', …)` | 7, 27, 41, 44, 49 |
| `PODRAZUMEVANI_RADNI_FOLDER` | koren projekta, računat iz položaja fajla (`Path(__file__).resolve().parents[1]`) | 17 |
| `AKTIVACIJE`, `FUNKCIJE_GUBITKA` | liste dozvoljenih vrednosti | faza 5 plana |
| `ZAMENE_POTROSNJE_DANA` | `(14, 21, 28)` | 11 |
| `MAKS_DANA_PROGNOZE` | `7` | zadatak |
| `TEKSTOVI` | `{'dugme_trening': 'Trening', 'poruka_trening': 'Trening uspješno izvršen', 'dugme_prognoza': 'Pokreni prognozu'}` | 8 |
| `KOLONE_IZVOZA` | `('Datum i vrijeme', 'Prognozirano opterećenje')` | 8 |
| `ENKODING_IZVOZA` | `'utf-8-sig'` | 8 |
| `KOLONE_OBRASCA` | `('DateTime', 'Load')` | 8, faza 8 |

Naziv fajla za odbranu (`Prezime_Ime_BrojIndeksa.csv`) **nije konstanta**: unosi se u interfejsu, jer sadrži lične podatke, a repozitorijum je javan (odluka 27).

## 8. Ulazi modela (faza 3)

*Potvrđeno (plan, odluka 28); dodatni ulazi: odluka 49.*

Redosled kolona je fiksan i čuva se u `info.json` kao `ulazi`:

```
sat_sin, sat_cos, dan_sin, dan_cos, mesec_sin, mesec_cos,
vikend, praznik, [polupraznik], potrosnja_pre_7d, <meteo_ulazi redom iz konfiguracije>,
<dodatni_ulazi redom iz konfiguracije>
```

- Ugao je `2π · k / P`: za sat `k` = 0–23 i `P` = 24; za dan u sedmici `k` = 0–6 (0 = ponedeljak) i `P` = 7; za mesec `k` = mesec − 1 (0–11) i `P` = 12.
- `vikend`, `praznik` i `polupraznik` su 0 ili 1. Praznik koji pada u vikend ima i `vikend = 1` i `praznik = 1`; pomereni (*observed*) dan ima `praznik = 1` (odluka 14).
- `polupraznik` postoji samo ako je `konfiguracija['polupraznik']` tačno.
- `potrosnja_pre_7d` je potrošnja u istom satu tačno 168 sati ranije.
- `dodatni_ulazi` postoje samo ako konfiguracija ima taj ključ; bez njega (`model_v1`–`model_v3`) lista je ista kao pre odluke 49. Svako ime mora biti iz `DOZVOLJENI_DODATNI_ULAZI` i ne sme se ponavljati (inače `NevazeciZahtev`).
- Funkcija `lista_ulaza(konfiguracija: dict) -> list[str]` u `services/priprema.py` vraća ovu listu.

**Dodatni ulazi** (odluke 44 i 49; iste vrednosti kao `istrazivanje/ulazi.py`, odluka 62). Pomaci su po satnom vremenu, kao za `potrosnja_pre_7d`.

| Ulaz | Definicija |
|---|---|
| `temp_sr_24h` | prosek popunjene `temp` u satima `[t − 23 h, t]`; prazne vrednosti se preskaču |
| `temp_sr_72h` | isto za `[t − 71 h, t]` |
| `temp_dan_pre_7d` | prosek popunjene `temp` kalendarskog dana `datum(t) − 7` |
| `razlika_temp_7d` | `temp(t) − temp(t − 168 h)`, obe popunjene |
| `potrosnja_pre_14d` | potrošnja u `t − 336 h`; ako je nema, `t − 504 h`, `t − 672 h`, pa `t − 168 h` |
| `prosek_4_sedmice` | prosek potrošnje u `t − 168`, `−336`, `−504`, `−672 h`; nedostajuće se izostavljaju |

- **Popunjena `temp`** su vrednosti `temp` sa rupama popunjenim linearnom interpolacijom unutar podataka. U treningu se interpolira cela kolona `temp` iz baze, od prvog sata do kraja perioda, pa ivica pročitanog prozora ne menja vrednost. U prognozi se `temp` istorije i horizonta popunjava isto kao `temp` sata cilja (odluke 3 i 11), nad uvezenim meteo periodom.
- **Potrošnja** se u prognozi uzima samo iz sati pre prvog sata prognoze. Svi pomaci su ≥ 168 h, pa za horizont do 168 h ulaz ne zavisi od potrošnje u satu cilja ili kasnije. Ako je početak prognoze kasnije od dana posle poslednjih podataka, `prosek_4_sedmice` izostavlja nepoznate sedmice, a `potrosnja_pre_14d` ide lancem zamena.
- **Prazan dodatni ulaz:** u treningu se takav sat preskače, kao sat bez meteo ulaza (odluka 50). U prognozi `temp` istorije od `datum(početka) − 7 dana` 00:00 mora biti u uvezenom meteo periodu ili najviše `MAKS_SATI_VAN_METEO_PERIODA` sati pre njega; inače `PrognozaOdbijena` (odluka 51).

## 9. Verzija modela (faza 4)

*Potvrđeno (plan, odluka 28).*

Folder `models/model_vN/`, gde je N za jedan veći od najvećeg postojećeg (rupe u numeraciji se ne popunjavaju). Nijedan postojeći folder se ne menja (odluka 18).

- `model.keras`: `keras.Model.save`.
- `scaler.joblib`: `{'skaler_ulaza': StandardScaler, 'delilac': float}` (odluka 13).
- `info.json` (UTF-8, `ensure_ascii=False`):

```json
{
  "verzija": "model_v3",
  "opis": "v3 — 2018 — 30.8.2021",
  "vreme_treninga": "2026-12-10 14:03:22",
  "trening_od": "2018-01-01", "trening_do": "2021-08-30",
  "izuzeti_periodi": [["2020-03-15", "2020-05-31"]],
  "validacija_od": null, "validacija_do": null,
  "hiperparametri": {"neuroni": [64, 32], "epohe": 41, "batch": 64,
                     "stopa_ucenja": 0.001, "aktivacija": "relu", "funkcija_gubitka": "mae"},
  "konfiguracija_modela": {"meteo_ulazi": ["temp", "feelslike", "dew", "humidity"], "polupraznik": true},
  "ulazi": ["sat_sin", "...", "humidity"],
  "zemlja_praznika": "US",
  "seed": 42,
  "broj_primera_treninga": 27000,
  "najbolja_epoha": null,
  "metrike_validacije": null,
  "verzije_biblioteka": {"tensorflow": "2.x", "keras": "3.x", "scikit-learn": "1.x", "holidays": "0.x"}
}
```

- `konfiguracija_modela` sadrži `dodatni_ulazi` (lista imena, odeljak 8) samo kada ih konfiguracija treninga ima (odluka 49); verzija bez dodatnih ulaza ima isti `info.json` kao pre odluke 49. Za model iz odluke 44 `ulazi` ima 21 ime.
- `zemlja_praznika` se čuva uz model, a prognoza kodira praznike prema njoj, ne prema trenutnoj postavci (odluka 28).
- `trening_do` i `validacija_do` su uključivi (ceo dan).
- Sa validacijom: `najbolja_epoha` je 1-indeksirana epoha sa najmanjim `val_mape`, sačuvani model ima težine te epohe, a `metrike_validacije` je `{"mape", "mae", "n", "ukupno"}` za taj model (odluka 32).
- `verzije_biblioteka` beleži stvarne instalirane verzije u trenutku treninga, da bi se znalo sa čim je model napravljen ako ga kasnije ne bude moguće učitati.

## 10. Potpisi servisa

*Potvrđeno (plan, odluka 29).*

Faza 0 pravi ove funkcije sa docstringom i telom `raise NotImplementedError`. Faza u zagradi ih implementira.

**Datumi:** periodi koje bira korisnik (trening, validacija, početak prognoze, prikaz) su `datetime.date` i obuhvataju cele dane, uključivo: `do` znači do `do 23:00`. Servisi ih pretvaraju u satne `pd.Timestamp` pre poziva `data_access`.

```python
# services/putanje.py (faza 0)
def putanja_baze(radni_folder: Path) -> Path          # radni_folder / 'data' / 'potrosnja.db'
def folder_modela(radni_folder: Path) -> Path          # radni_folder / 'models'
def folder_izvoza(radni_folder: Path) -> Path          # radni_folder / 'exports'
def otvori(radni_folder: Path) -> sqlite3.Connection   # otvori_bazu(putanja_baze(...))

# services/uvoz.py (faza 2); izvor = putanja ili fajl-objekat sa atributom .name (Streamlit UploadedFile)
def fajlovi_potrosnje_iz_foldera(folder: Path) -> list[Path]       # rekurzivno *_load.csv, sortirano
def uvezi_potrosnju(conn, izvori: list) -> list[IzvestajUvoza]     # svi izvori se obrađuju kao JEDNA serija
def uvezi_meteo(conn, izvori: list) -> list[IzvestajUvoza]
def dnevnik_uvoza(conn) -> pd.DataFrame
def pregled_baze(conn) -> dict
    # {'potrosnja_od', 'potrosnja_do', 'meteo_od', 'meteo_do'} (Timestamp ili None); za karticu „Uvoz“
    # i podrazumevane datume u kartici „Trening“, jer interfejs ne sme da čita bazu sam (odluka 24)

# services/kalendar.py (faza 3)
def oznake_praznika(datumi: pd.DatetimeIndex, zemlja: str) -> pd.DataFrame   # [praznik, polupraznik], 0/1
def kalendarske_karakteristike(vremena: pd.DatetimeIndex, zemlja: str, sa_polupraznikom: bool) -> pd.DataFrame

# services/priprema.py (faza 3)
def lista_ulaza(konfiguracija: dict) -> list[str]
def napravi_ulaze(vremena: pd.DatetimeIndex, potrosnja_pre_7d: pd.Series, meteo: pd.DataFrame,
                  konfiguracija: dict, zemlja: str,
                  istorija: pd.DataFrame | None = None) -> pd.DataFrame
    # JEDINO mesto gde se prave ulazi modela (odluka 35); koriste ga skup_za_trening i pokreni_prognozu.
    # potrosnja_pre_7d i meteo su već pripremljeni (indeks = vremena); dodaje kalendar i vraća
    # kolone tačno redom iz lista_ulaza(konfiguracija), indeks = vremena
    # istorija (odluka 49): potrebna samo ako konfiguracija ima dodatne ulaze; kolone 'potrosnja' i 'temp',
    # indeks = pun satni opseg koji obuhvata bar [vremena[0] − 672 h, vremena[-1]].
    # 'potrosnja': samo potrošnja poznata u trenutku prognoze (NaN = nema podatka);
    # 'temp': popunjena temperatura (popunjava pozivalac, odeljak 8). Iz nje se računaju dodatni ulazi;
    # ako istorija nedostaje ili u ulazima ostane prazna vrednost: ValueError (greška u programu).
def skup_za_trening(conn, od: date, do: date, konfiguracija: dict, zemlja: str) -> tuple[pd.DataFrame, pd.Series]
    # X (kolone = lista_ulaza, indeks = vreme) i y (potrošnja); preskače sate po odlukama 3 i 4
class Skaler:                                          # odluka 13
    def fit(self, X, y) -> 'Skaler'
    def transformisi_X(self, X) -> np.ndarray
    def transformisi_y(self, y) -> np.ndarray
    def vrati_y(self, y_skalirano) -> np.ndarray
    def sacuvaj(self, putanja: Path) -> None
    @staticmethod
    def ucitaj(putanja: Path) -> 'Skaler'

# services/metrike.py (faza 4)
def izracunaj_metrike(stvarno: pd.Series, prognoza: pd.Series) -> Metrike    # odluka 6
def tekst_metrika(m: Metrike) -> str                    # 'MAPE 4,2 % (N = 165 od 168), MAE 98,1' ili 'nema ostvarenih podataka'

# services/verzije_modela.py (faza 4)
def lista_verzija(radni_folder: Path) -> list[OpisVerzije]     # najnovija prva
def ucitaj_verziju(radni_folder: Path, naziv: str) -> tuple[keras.Model, Skaler, dict]
def sacuvaj_novu_verziju(radni_folder: Path, model, skaler, info: dict) -> str   # vraća 'model_vN'

# services/trening.py (faza 4)
def postavi_seed(seed: int) -> None
def treniraj(conn, radni_folder: Path, od: date, do: date, hp: Hiperparametri, zemlja: str = PODRAZUMEVANA_ZEMLJA,
             validacija_od: date | None = None, validacija_do: date | None = None, sacuvaj: bool = True,
             seed: int = SEED, konfiguracija: dict | None = None) -> RezultatTreninga
    # baca NevazeciZahtev ako se validacija preklapa sa treningom ili je pre njega (odluka 32)
    # konfiguracija=None znači KONFIGURACIJA_MODELA
    # funkcija gubitka uvek dolazi iz hp; konfiguracija['funkcija_gubitka'] je samo podrazumevani izbor u interfejsu (odluka 36)
def predvidi(model, skaler: Skaler, X: pd.DataFrame) -> pd.Series   # u jedinicama potrošnje

# services/prognoza.py (faza 5)
def podrazumevani_pocetak(conn) -> date | None          # dan posle poslednjeg ne-NULL sata potrošnje
def pokreni_prognozu(conn, radni_folder: Path, pocetak: date, broj_dana: int, verzija: str) -> RezultatPrognoze
    # baca PrognozaOdbijena; odbijena prognoza ne ostavlja trag ni u bazi ni u exports/
    # ulaze pravi napravi_ulaze; pre modela proverava da su kolone tačno info['ulazi'] verzije (odluka 35)
def prognoze_za_prikaz(conn, od: date, do: date) -> tuple[pd.DataFrame, int, int]
    # najnovija prognoza po satu + kolona 'ostvareno' (NaN ako je nema); (df, sati_sa_prognozom, ukupno_sati)
    # uporedni prikaz i MAPE prema ostvarenom su u kartici „Prikaz“ (odluka 29)
def csv_izvoza(df: pd.DataFrame) -> bytes                # kolone i format iz odluke 8
    # koristi samo kolone vreme i opterecenje (ostale zanemaruje); vreme kao 'YYYY-MM-DD HH:MM';
    # isti format za automatski izvoz i izvoz iz kartice „Prikaz“ (odluka 36)

# services/odbrana.py (faza 8)
def popuni_obrazac(conn, radni_folder: Path, obrazac, naziv_izlaza: str) -> tuple[pd.DataFrame, Path]
    # obrazac = putanja ili fajl-objekat; naziv_izlaza unosi korisnik (odluka 27), mora da se završava na .csv;
    # izlaz se snima u folder_izvoza(radni_folder); vraća popunjeni obrazac i putanju fajla
```

## 11. Jezik i stil

*Potvrđeno (plan, odluka 30).*

- Identifikatori, komentari i docstringovi su na srpskom, latinicom, bez dijakritika u identifikatorima, ekavski.
- Svi tekstovi u interfejsu su **ijekavski**, kao u zadatku. Tekstovi koje zadatak navodi doslovno uzimaju se samo iz `TEKSTOVI` i `KOLONE_IZVOZA`.
- Poruke iz `NevazeciZahtev` i `PrognozaOdbijena` su takođe ijekavske, jer ih korisnik vidi u interfejsu (odluka 26).
- Brojevi u interfejsu imaju decimalni zarez; u CSV fajlovima decimalnu tačku.

## 12. Testovi

*Potvrđeno (plan, odluka 31).*

- **Brzi testovi** rade na malim veštačkim podacima u `tmp_path` i pokreću se običnim `pytest`.
- **Spori testovi** rade nad stvarnim podacima iz `Training/`, imaju marker `spori`, preskaču se ako folder ne postoji i pokreću se sa `pytest -m spori`. Konfiguracija pytest-a registruje marker i podrazumevano ih isključuje (`addopts = -m "not spori"`).
- Pre predaje faze moraju proći **obe grupe**.
- Faza 0 pravi `tests/conftest.py` sa zajedničkim fixture-ima: radni folder u `tmp_path`, prazna baza i generator malih CSV fajlova u originalnom formatu (BOM, mešoviti formati vremena, dan promene sata, nevažeće vrednosti).
- Agent **ne menja testove ranijih faza.** Ako smatra da je neki pogrešan, upisuje to u „Predaja“, a odluku donosi korisnik.
