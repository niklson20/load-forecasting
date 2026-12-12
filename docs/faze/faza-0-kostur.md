# Faza 0 — Kostur projekta i pristup bazi

## Cilj

Napraviti strukturu projekta iz [ugovora](ugovor.md), instalirati biblioteke, potpuno implementirati sloj za pristup bazi i napraviti kostur servisa sa potpisima, tako da ostale faze samo popunjavaju tela funkcija.

## Preduslovi

- Korisnik je potvrdio [ugovor](ugovor.md).
- `.venv` postoji (Python 3.13), ali je prazan.

## Odluke koje važe

2, 5, 8, 12, 13, 18, 19, 21, 23–27, 31 i odeljak „Izabrana tehnologija“ u planu.

## Fajlovi

Pravi: `requirements.txt`, `services/` (svi moduli iz ugovora), `data_access/`, `alati/` (prazan folder), `tests/` (sa `conftest.py`), `pytest.ini`.

Menja: `.gitignore` samo ako je potrebno (npr. `.pytest_cache/`).

Ne pravi: `app.py` (faza 6) i `eksperimenti.py` (faza 7).

## Zadaci

1. **Zavisnosti.** `requirements.txt` sa `tensorflow`, `pandas`, `numpy`, `scikit-learn`, `streamlit`, `holidays`, `joblib`, `pytest`, bez fiksiranih verzija osim ako instalacija to zahteva. Instalirati u `.venv` i proveriti da `import tensorflow` radi na Python 3.13. Zapisati instalirane verzije u „Predaja“.
2. **`data_access/baza.py`:** `otvori_bazu` prema ugovoru (odeljak 5). Šema iz odeljka 4 tačno, sa `CREATE TABLE IF NOT EXISTS`. Uključiti `PRAGMA foreign_keys = ON`.
3. **`data_access/repozitorijum.py`:** sve funkcije iz odeljka 5, potpuno implementirane.
   - Upis merenja: `executemany` sa `INSERT … ON CONFLICT(vreme) DO UPDATE SET …`. `NaN` se upisuje kao `NULL`.
   - `upisi_meteo` prima podskup kolona i ažurira samo njih.
   - `citaj_najnovije_prognoze`: za svaki sat red iz pokretanja sa najvećim `id`.
   - `upisi_pokretanje_prognoze`: zaglavlje i svi redovi u jednoj transakciji.
   - Svaka funkcija upisa sama radi `commit`, a kod greške `rollback`; nijedna ne zatvara konekciju (odluka 25).
   - Pretvaranje vremena: `Timestamp` ↔ `'YYYY-MM-DD HH:MM:SS'` (ugovor, odeljak 3).
4. **`services/konfiguracija.py`:** sve konstante iz odeljka 7 ugovora. Granice za meteo kolone osim `temp`, `feelslike` i `humidity` ostaju `None` sa komentarom `# faza 1`. `PRAZNICI_US` i `POLUPRAZNICI_US` ostaju prazni sa komentarom `# faza 3`.
5. **`services/tipovi.py`:** klase i izuzeci iz odeljka 6.
6. **`services/putanje.py`:** potpuno implementiran (odeljak 10).
7. **Kostur ostalih servisa:** svaki modul i funkcija iz odeljka 10 sa tačnim potpisom, docstringom (šta radi i na koje odluke se oslanja) i telom `raise NotImplementedError`. Klasa `Skaler` sa istim metodama.
8. **Testovi** u `tests/test_data_access.py` (baza u `tmp_path`):
   - šema se pravi i ponovno otvaranje je ne menja;
   - dvostruki upis istih sati daje isti broj redova, a druga vrednost zamenjuje prvu;
   - upis NULL preko postojeće vrednosti je ne menja, a NULL za novi sat pravi red (odluka 33), i za `potrosnja` i za meteo kolonu;
   - `NaN` postaje `NULL` i čita se nazad kao `NaN`;
   - `citaj_*` poštuje uključive granice i redosled;
   - `opseg_potrosnje` preskače NULL, a `opseg_meteo` ne;
   - dva pokretanja prognoze za iste sate: `citaj_najnovije_prognoze` vraća vrednosti drugog; delimično preklapanje vraća mešavinu;
   - dnevnik se upisuje i čita;
   - pokretanje prognoze sa neispravnim redom (npr. `opterecenje` NULL) ne ostavlja ni zaglavlje ni sate u bazi.
9. **Pytest (ugovor, odeljak 12; odluka 31):** `pytest.ini` registruje marker `spori` i podrazumevano ga isključuje (`addopts = -m "not spori"`). `tests/conftest.py` daje fixture-e: radni folder u `tmp_path`, otvorenu praznu bazu i generator malih CSV fajlova potrošnje i vremena u originalnom formatu (BOM kod vremena, ponoć samo kao datum, oznake kao `1:59`, dupli sat u novembru, nedostajući sat u martu, nevažeće vrednosti). Generator koriste testovi faza 2–5.
10. **Test slojeva** u `tests/test_slojevi.py` (odluka 24): nijedan fajl u `services/` nema ugrađenu putanju do `Training/`, nijedan fajl u `data_access/` ne uvozi `services` (odluka 25), a `app.py` i `eksperimenti.py` (kada postoje) ne uvoze `data_access` ni `sqlite3`. Test se preskače za fajlove koji još ne postoje.

## Kriterijumi prihvatanja

- `.venv\Scripts\python -m pytest` i `.venv\Scripts\python -m pytest -m spori` prolaze (spori mogu biti prazni).
- `python -c "import services.uvoz, services.prognoza, services.trening"` radi (kostur se učitava bez grešaka).
- Svaka funkcija iz odeljka 10 ugovora postoji sa tačnim imenom i parametrima.

## Van opsega

Bilo kakva logika uvoza, čišćenja, modela ili interfejsa.

## Predaja

*(popunjava agent)*

- **Instalirane verzije biblioteka** (Python 3.13.2, SQLite 3.45.3; `requirements.txt` bez fiksiranih verzija, instalacija ih nije zahtevala): tensorflow 2.22.0, keras 3.16.0, pandas 3.1.2, numpy 2.5.5, scikit-learn 1.9.1, streamlit 1.68.0, holidays 0.110, joblib 1.6.0, pytest 9.2.0. `import tensorflow` radi (ispisuje samo uobičajena upozorenja o oneDNN-u).
- **Odstupanja od ugovora (sa razlogom i potvrdom korisnika):** nema. Potpisi iz odeljaka 5 i 10 provereni su programski (`inspect.signature`) i poklapaju se. Tumačenja tamo gde ugovor nije bio određen:
  - `FIZICKE_GRANICE` ima ključ za svih 16 brojnih meteo kolona; za kolone čije granice još nisu određene vrednost je `None` (cela vrednost, ne par) sa komentarom `# faza 1`. Faza 2 ih zamenjuje parovima.
  - Kolekcije konstanti su torke (`METEO_KOLONE`, `DOZVOLJENI_METEO_ULAZI`, `AKTIVACIJE`, `PRAZNICI_US` …), osim gde ugovor piše listu (`IZUZETI_PERIODI`, `KONFIGURACIJA_MODELA['meteo_ulazi']`, `Hiperparametri.neuroni`).
  - Dodati su `tests/test_generator_csv.py` (provera generatora; jedini spori test faze, pa `pytest -m spori` nije prazan) i `alati/.gitkeep` (da bi prazan folder ušao u git). `.gitignore` je dopunjen sa `.pytest_cache/`.
- **Testovi:** `pytest`: 49 prošlo, 2 preskočena (`app.py` i `eksperimenti.py` još ne postoje); `pytest -m spori`: 1 prošao.
- **Napomene za sledeće faze:**
  - **Faze 1 i 2 — nalaz o podacima:** u novembru se dupli sat u fajlovima potrošnje **ne javlja kao dva bloka** (kako piše u odluci 2 i u „Zamci“ faze 2), već **naizmenično, u parovima**: `01:00`, `01:00`, `01:05`, `01:05` … `01:55`, `01:55` (provereno za 4. 11. 2018, 3. 11. 2019 i 1. 11. 2020). Prvi red para nastavlja niz pre pomeranja, drugi niz posle (npr. 1.815 i 1.742). Prosek sata se time ne menja, ali okolina od ±6 redova po redosledu u fajlu meša oba niza; razlika je oko 4 %, ispod praga od 20 %. Odluka 2 u planu i „Zamka“ u zadatku 3 faze 2 su na zahtev korisnika ispravljene prema ovom nalazu.
  - **Fixture-i (`tests/conftest.py`):** `radni_folder` (prazan folder u `tmp_path`), `prazna_baza` (otvorena konekcija, zatvara se posle testa), `generator_csv` (klasa `GeneratorCsv`) i `folder_training` (preskače test ako nema `Training/`). Generator ima `potrosnja(dan, izmene=, izostavi=, dodaj=, profil=, folder=)`, `potrosnja_period(od, do, **kwargs)`, `meteo(od, do, ime=, izmene=, duplikati=, izostavi=, sati_sa_59=(2, 14), dodatne_kolone=, profil_temperature=)` i pomoćne `dani_promene_sata(godina)`, `profil_potrosnje(t)`, `profil_temperature(t)`, `oznaka_meteo(t)`; detalji su u docstringu klase. Dani promene sata u SAD prave se automatski, u istom rasporedu kao u stvarnim fajlovima (spori test to poredi). Podrazumevane vrednosti ne aktiviraju nijedno pravilo čišćenja; greške se dodaju parametrima.
  - **pandas 3:** vreme se čita kao `datetime64[us]` (kolona u kojoj su sve vrednosti NULL može dobiti `[s]`); tekstualni NULL (`conditions`, `napomena`) čita se kao NaN u `str` koloni, pa proveravati sa `pd.isna`, a ne `is None`. Koristiti `Timestamp.day_of_week`/`day_of_year` (`dayofweek` je zastareo).
  - **`data_access` (faza 2):** `upisi_meteo` baca `ValueError` za kolonu koje nema u šemi, pa servis mora prvo da izbaci nepoznate i izbačene kolone. Kolona `vreme` ne sme imati NaT. `upisi_dnevnik_uvoza` baca `ValueError` ako ključevi nisu tačno kolone dnevnika bez `id` (`dataclasses.asdict(IzvestajUvoza)` ih daje tačno).
  - **Transakcije:** funkcije upisa izvršavaju `commit` i za eventualnu nezavršenu transakciju pozivaoca; servisi ne treba da drže otvorene sopstvene transakcije između poziva.
  - **`PODRAZUMEVANI_HIPERPARAMETRI`** je zajednički objekat; ko ga menja, pravi kopiju (`dataclasses.replace`).
  - Kostur servisa uvozi `keras` i `sqlite3` samo za anotacije (`TYPE_CHECKING`), pa se `services.trening` učitava bez TensorFlow-a; faza 4 uvozi TensorFlow unutar funkcija ili na vrhu modula, po izboru.

## Provera

*(popunjava agent nezavisne provere u novoj sesiji, odluka 22; ne menja kod ni testove)*

*Provereno 8. 12. 2026.*

| Kriterijum | Kako je provereno | Ishod |
|---|---|---|
| `pytest` i `pytest -m spori` prolaze | pokrenuto `.venv\Scripts\python -m pytest -rs` i `-m spori` | prolazi: 49 prošlo, 2 preskočena (`app.py`, `eksperimenti.py` ne postoje); spori: 1 prošao |
| `import services.uvoz, services.prognoza, services.trening` radi | pokrenuto iz komandne linije; posle uvoza `tensorflow` nije u `sys.modules` | prolazi |
| Svaka funkcija iz odeljaka 5 i 10 postoji sa tačnim imenom i parametrima | sopstveni skript: sva `def` imena izvučena iz `ugovor.md` upoređena sa spiskom, pa `inspect.signature` (imena, redosled, podrazumevane vrednosti) za svih 38 funkcija i 6 metoda klase `Skaler`; `ucitaj` je `staticmethod`; nema javnih funkcija van ugovora | prolazi |
| Kostur: docstring i telo `raise NotImplementedError` | AST provera svih funkcija u 8 modula kostura | prolazi |
| Zavisnosti (zadatak 1) | `requirements.txt` ima 8 traženih paketa bez verzija; `import tensorflow` radi; verzije ponovo očitane i jednake onima u „Predaja“ (Python 3.13.2, TF 2.22.0, keras 3.16.0, pandas 3.1.2 …) | prolazi |
| Šema (zadatak 2) | `SEMA` iz `baza.py` upoređena sa SQL blokom odeljka 4 ugovora posle sažimanja razmaka: identična; `PRAGMA foreign_keys` = 1 | prolazi |
| `data_access` (zadatak 3) | sopstveni scenariji u privremenoj bazi: zamena i NULL preko postojeće vrednosti (potrošnja i meteo), NaN → NULL, NULL red za novi sat, `upisi_meteo` menja samo svoje kolone i odbija nepoznatu kolonu, uključive granice, `opseg_potrosnje` bez NULL i `opseg_meteo` sa njima, dva pokretanja **sa istim `vreme_izvrsavanja`** (pobeđuje veći `id`), delimično preklapanje, NaN i dupli sat u prognozi ostavljaju bazu nepromenjenu i konekciju van transakcije, dnevnik sa `np.int64` i `do=None`, ponovno otvaranje ne menja podatke | prolazi |
| Konstante (zadatak 4) | sve vrednosti iz odeljka 7 upoređene programski; `METEO_KOLONE` = kolone tabele `meteo` redom; ključevi `FIZICKE_GRANICE` = 16 brojnih kolona, granice samo za `temp`, `feelslike`, `humidity`, ostalo `None  # faza 1`; `DOZVOLJENI_METEO_ULAZI` = prvi red tabele odluke 16; `PRAZNICI_US`/`POLUPRAZNICI_US` prazni sa `# faza 3`; `PODRAZUMEVANI_RADNI_FOLDER` = koren; tekstovi doslovno kao u odluci 8 | prolazi |
| `tipovi.py`, `putanje.py` (zadaci 5 i 6) | polja i podrazumevane vrednosti upoređeni sa odeljkom 6; putanje sa odeljkom 10 | prolazi |
| Testovi `test_data_access.py` (zadatak 8) | svaka od 9 stavki zadatka ima bar jedan test (pročitani testovi za šemu, NULL, prognoze i neispravno pokretanje) | prolazi |
| `pytest.ini` i `conftest.py` (zadatak 9) | marker `spori` registrovan, `addopts = -m "not spori"`; fixture-i `radni_folder`, `prazna_baza`, `generator_csv`, `folder_training`. Tvrdnje generatora proverene na stvarnim fajlovima: BOM i LF u meteo, bez BOM-a u potrošnji, ponoć kao `MM-DD-YY`, oznake `H:59`, dupli `1:00` i bez `2:00` u meteo, naizmenični parovi `01:MM` 4. 11. 2018 (1.815,316 i 1.741,512) i bez `02:` 10. 3. 2019 u potrošnji | prolazi |
| Test slojeva (zadatak 10) | pomoćne funkcije testa pozvane nad tri namerno neispravna fajla van projekta (`app.py` sa `sqlite3` i `data_access`, `data_access` sa `services`, servis sa putanjom `Training/`): sva tri prekršaja uhvaćena | prolazi |

- **Svi testovi (`pytest` i `pytest -m spori`):** prolaze, 49 + 2 preskočena, odnosno 1.
- **Potpisi iz ugovora nepromenjeni, menjani samo fajlovi faze (`git diff --stat`):** potpisi se poklapaju sa ugovorom. `git status` pokazuje samo `.gitignore` (dodat `.pytest_cache/`) i nove `alati/.gitkeep`, `data_access/`, `services/`, `tests/`, `pytest.ini`, `requirements.txt`; nema `app.py` ni `eksperimenti.py`. `docs/` nije u gitu, pa je proveren po vremenu izmene: `ugovor.md` nije menjan posle 11:37, pre koda faze (15:26); `plan-rada.md` i `faza-2-uvoz.md` menjani su u 15:56–15:57, što odgovara ispravci odluke 2 i „Zamke“ faze 2 iz „Predaja“. Sam nalaz o naizmeničnim parovima potvrđen je na podacima; da je ispravka rađena na zahtev korisnika, nije moguće proveriti iz repozitorijuma.
- **Primećeni problemi** (nijedan ne blokira fazu):
  - Generator po podrazumevanoj vrednosti piše `:59` samo za sate 2 i 14 (`sati_sa_59=(2, 14)`), a u stvarnim fajlovima se to javlja za svaki treći sat: 2, 5, 8, 11, 14, 17, 20 i 23 (`1:59`, `4:59` … `22:59`), oko 363 puta godišnje za svaki. Faza 2 može za verodostojniji test da prosledi `sati_sa_59=range(2, 24, 3)`.
  - Funkcije upisa izvršavaju `commit` i za nezavršenu transakciju pozivaoca (navedeno u „Predaja“). Za sada nije problem, ali servisi ne smeju da računaju na sopstveni `rollback` posle poziva funkcije upisa.

## Ručna provera

*(korisnik lično; posle nje korisnik pravi commit faze)*

- [ ] Otvoriti `services/konfiguracija.py` i uporediti pragove i doslovne tekstove sa planom (odluke 3 i 8).
- [ ] Otvoriti praznu bazu u nekom pregledaču SQLite baza (npr. DB Browser for SQLite) i pogledati tabele i kolone.
- [ ] Sam pokrenuti `.venv\Scripts\python -m pytest` i videti da testovi prolaze.
