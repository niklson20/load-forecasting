# Faza 8 — Odbrana i simulacija

## Cilj

Implementirati popunjavanje obrasca `forecast_template.csv` i lokalno simulirati ceo tok odbrane u zasebnom radnom folderu `simulacija/`.

## Preduslovi

- Faze 5, 6 i 7 su završene, a korisnik je izabrao pobedničku kombinaciju iz faze 7 (simulacija treba da koristi konačne hiperparametre).

## Odluke koje važe

5, 6, 8, 11, 12, 17, 18, 24, 27, 29; faza 7 plana.

## Fajlovi

Menja: `services/odbrana.py`, `app.py` (samo odeljak označen sa `# faza 8`).

Pravi: `alati/pripremi_simulaciju.py`, `tests/test_odbrana.py`.

## Zadaci

1. **`popuni_obrazac(conn, radni_folder, obrazac, naziv_izlaza)` (ugovor, odeljak 10):**
   - čita obrazac kao tekst (`dtype=str`), da se oznake `DateTime` ne bi preformatirale;
   - prepoznaje da li obrazac sat označava početkom (`00:00`–`23:00`) ili krajem (`01:00`–`24:00`, odnosno do sledećeg dana `00:00`); u drugom slučaju pomera za jedan sat samo pri spajanju sa prognozom (odluka 12);
   - za svaki red uzima **najnoviju prognozu** iz baze (`citaj_najnovije_prognoze` preko servisa); ako za neki sat nema prognoze, baca `PrognozaOdbijena` sa porukom „pokrenite prognozu za ceo period obrasca“;
   - upisuje samo kolonu `Load`: kolone `DateTime,Load`, isti redosled i iste `DateTime` niske kao u obrascu, decimalna tačka, tačno 168 redova (ili koliko obrazac ima), bez indeksa;
   - `naziv_izlaza` mora da se završava na `.csv` (inače `NevazeciZahtev`); fajl se snima u `exports/` radnog foldera;
   - pre upisa proverava sve ove uslove i vraća popunjeni `DataFrame` i putanju fajla.
2. **Interfejs:** u kartici „Prognoza“ odeljak „Popunjavanje obrasca“: izbor obrasca, polje za naziv izlaza (unosi ga korisnik, odluka 27; polje može da pokaže `Prezime_Ime_BrojIndeksa.csv` samo kao uzorak), dugme i dugme za preuzimanje rezultata.
3. **`alati/pripremi_simulaciju.py` (odluka 17):**
   - pravi `simulacija/` (briše samo `simulacija/data` i `simulacija/exports` iz prethodne simulacije; `simulacija/models/` ne briše, odluka 18);
   - u simulacionu bazu uvozi potrošnju i meteo podatke **do 23. 8. 2021**, isključivo preko servisa za uvoz (sirovi fajlovi se seku pre uvoza; odluka 24);
   - pravi `simulacija/Test/weather_sim.csv` sa originalnim, neočišćenim redovima `weather_2021.csv` za 24–30. 8. 2021, sa istim zaglavljem i BOM-om;
   - pravi `simulacija/Test/forecast_template.csv` sa 168 redova (`DateTime,Load`, prazna `Load`), u formatu stvarnog obrasca ako je poznat, inače `YYYY-MM-DD HH:MM:SS`.
4. **Tok simulacije** (ručno, kroz aplikaciju, sa radnim folderom `simulacija/`), opisati korake u „Predaja“:
   1. trening do 23. 8. 2021. sa trenutnim podrazumevanim hiperparametrima;
   2. uvoz `weather_sim.csv`;
   3. prognoza od podrazumevanog početka, koji mora biti 24. 8. 2021;
   4. popunjavanje obrasca;
   5. uvoz stvarne potrošnje za 24–30. 8. 2021. u simulacionu bazu i MAPE u kartici „Prikaz“ (odluka 29).

## Kriterijumi prihvatanja

- Testovi `popuni_obrazac`: obrazac sa oznakom početka i sa oznakom kraja sata; obrazac sa nestandardnim zapisom datuma ostaje bajt-za-bajt isti u koloni `DateTime`; nedostajuća prognoza za jedan sat baca grešku i ne pravi fajl.
- Izlaz: zaglavlje `DateTime,Load`, 168 redova, decimalna tačka, nijedna prazna `Load` vrednost.
- Simulacija prolazi od početka do kraja; podrazumevani početak je 24. 8. 2021; MAPE i N su upisani u „Predaja“ (okvirni cilj 3–6 %, odluka 17 i faza 7 plana).
- Glavna baza i `models/` u korenu projekta nisu izmenjeni (proveriti vreme izmene i sadržaj).

## Van opsega

Finalni model i izveštaj (faza 9).

## Predaja

*(popunjava agent)*

**Urađeno (11. 12. 2026).** `services/odbrana.py` (`popuni_obrazac`; potpis iz ugovora nepromenjen, ostale funkcije imaju donju crtu), odeljak „Popunjavanje obrasca“ u `app.py` (samo na mestu komentara `# faza 8`), `alati/pripremi_simulaciju.py` i `tests/test_odbrana.py` (41 brzi i 2 spora testa). Testovi: `pytest` 330 prošlo, `pytest -m spori` 19 prošlo (105 s). Testovi ranijih faza, ugovor i ostali servisi nisu menjani.

- **Kako radi `popuni_obrazac`:** provera naziva → čitanje obrasca kao tekst (`dtype=str`, `keep_default_na=False`) → prepoznavanje sati i oznake sata → najnovija prognoza (`repozitorijum.citaj_najnovije_prognoze`) za svaki sat → pravljenje bajtova izlaza → provera izlaza → upis. Do upisa se ništa ne piše na disk (ni folder `exports/`); fajl se upisuje preko privremenog fajla i zamene, pa nikad ne ostaje delimičan.
  - **Prepoznavanje sati:** format obrasca nije unapred poznat, pa se probaju ISO zapis, zatim mesec ispred dana, zatim dan ispred meseca; prednost ima tumačenje u kome su oznake uzastopni sati (tako je `01.09.2021` 1. 9, a ne 9. 1). Oznake moraju biti različiti puni sati, inače `NevazeciZahtev`.
  - **Oznaka kraja sata (odluka 12):** obrazac označava sat krajem ako ima oznaku `24:00` ili ako počinje u `01:00` i završava se u `00:00`. Tada se samo pri spajanju sa prognozom oznaka pomera za sat unazad; `DateTime` u izlazu ostaje kao u obrascu.
  - **Nedostajuća prognoza:** `PrognozaOdbijena`, npr. „Obrazac nije popunjen: za 1 od 168 sati obrasca nema prognoze (prvi takav sat je 3. 9. 2021. 17:00). Pokrenite prognozu za cijeli period obrasca, od 31. 8. 2021. 00:00 do 6. 9. 2021. 23:00.“ Fajl se ne pravi.
  - **Izlaz:** zaglavlje `DateTime,Load`; `DateTime` niske iz obrasca, istim redosledom i u istom broju redova; `Load` sa decimalnom tačkom. Zadržavaju se i BOM, kraj reda (LF ili CRLF) i završni prazan red obrasca, ako ih obrazac ima. Pre upisa se bajtovi izlaza ponovo pročitaju i proveri se: kolone, broj redova, `DateTime` jednak obrascu, nijedna prazna `Load`, nema zareza, svaka vrednost je konačan broj jednak prognozi (neuspeh je greška u programu).
- **Tumačenja koja plan ne navodi izričito** (nijedno ne menja ugovor):
  - **Broj decimala u `Load`:** puna preciznost (`repr(float)`, npr. `2738.242854748003`), isto kao automatski izvoz. Korisnik je potvrdio punu preciznost (pitanje 25, **odluka 43**).
  - **Naziv izlaza:** mora da se završava na `.csv` (bez obzira na velika i mala slova) i mora biti samo ime fajla: bez foldera, bez znakova `< > : " / \ | ? *` i ne sme počinjati tačkom; inače `NevazeciZahtev`. Fajl istog imena u `exports/` se zamenjuje, jer naziv bira korisnik (ponovno popunjavanje posle nove prognoze daje noviju verziju istog fajla).
  - **Kolone obrasca** moraju biti tačno `DateTime,Load` (razmaci oko imena se zanemaruju); drugačije kolone daju `NevazeciZahtev`. Postojeće vrednosti u koloni `Load` obrasca se zamenjuju.
  - **Bajtovi za preuzimanje** su u `df.attrs['csv']`, a `df.attrs['sat_oznacen_krajem']` kaže da li je primenjeno pomeranje. Tako `app.py` nudi preuzimanje bez čitanja fajla (odluka 24), a ugovor ostaje isti.
- **Interfejs:** u kartici „Prognoza“, ispod prognoze: izbor obrasca (`file_uploader`, ključ `obrazac_odbrane`), polje „Naziv izlaznog fajla“ (prazno, `Prezime_Ime_BrojIndeksa.csv` samo kao uzorak u polju, odluka 27), dugme „Popuni obrazac“, poruka sa putanjom, napomena ako obrazac sat označava krajem, tabela (decimalni zarez) i dugme „Preuzmi popunjeni obrazac“. Pošto faza sme da menja samo odeljak `# faza 8`, servis `odbrana` i `KOLONE_OBRASCA` se uvoze unutar funkcije `_odeljak_obrasca`, a rezultat se u `st.session_state['rez_obrasca']` pamti zajedno sa radnim folderom, pa se posle promene foldera ne prikazuje (ključ nije dodat u `REZULTATI`).
- **`alati/pripremi_simulaciju.py`:** `pripremi(folder_potrosnje, folder_meteo, cilj)`; iz komandne linije `--training` i `--cilj`. Sve provere i sečenje rade se pre brisanja stare simulacije. Briše samo `simulacija/data` i `simulacija/exports`; `simulacija/models/` ostaje. Odbija da radi nad glavnim radnim folderom. Potrošnja: dnevni fajlovi do 23. 8. 2021 (`fajlovi_potrosnje_iz_foldera`, po datumu iz naziva). Meteo: sat svakog reda određuje se istim parsiranjem i zaokruživanjem kao pri uvozu (`uvoz._parsiraj_meteo_oznake`, pa `round('h')`); fajlovi u celosti do 23. 8. idu kao putanja, a `weather_2021.csv` kao isečen fajl-objekat `weather_2021_do_2021-08-23.csv` (pod tim imenom je u dnevniku uvoza). `weather_sim.csv` ima originalne redove (bajt za bajt) za sate 24. 8. 00:00 – 30. 8. 23:00, sa zaglavljem i BOM-om. `forecast_template.csv`: `DateTime,Load`, 168 redova `YYYY-MM-DD HH:MM:SS,` (prazna `Load`), LF, bez BOM-a (format stvarnog obrasca nije poznat).

**Koraci simulacije i ishod (MAPE, N, verzija modela).** Tok je prođen kroz `app.py` pomoću `streamlit.testing.v1.AppTest` (iste kontrole, polja i dugmad kao u pregledaču, radni folder `simulacija/` u bočnoj traci); kroz pregledač nisam klikao, to ostaje za „Ručnu proveru“.

0. `.venv\Scripts\python alati/pripremi_simulaciju.py` (12 s): potrošnja 1.322 fajla, 31.944 sata (1. 1. 2018 00:00 – 23. 8. 2021 23:00); meteo `weather_2018`–`2020` celi i `weather_2021_do_2021-08-23.csv` (5.640 sati); podrazumevani početak prognoze 24. 8. 2021. `simulacija/Test/weather_sim.csv`: 168 redova, ali 167 različitih sati: 25. 8. 19:00 je u fajlu dvaput, a 28. 8. 11:00 nedostaje (stvarni podaci, neočišćeni).
1. `streamlit run app.py`, u bočnoj traci „Radni folder“ = `…\Prognoza_potrosnje\simulacija`. Kartica „Trening“: podrazumevani period 1. 1. 2018 – 23. 8. 2021, podrazumevani hiperparametri (128 i 64 neurona, 24 epohe, batch 256, stopa 0,001, `relu`, `mape`), validacija prazna → „Trening uspješno izvršen“, `v1 — 2018 — 23.8.2021` (`model_v1`, 29.144 primera, 11 s).
2. „Uvoz“ → „Meteorološki fajlovi“ → `simulacija/Test/weather_sim.csv`: 168 sati, 24. 8. 00:00 – 30. 8. 23:00, odbačeno 0, popunjeno 14 ćelija (sat koji nedostaje), prazno 285 (kolone bez popunjavanja), preskočene kolone `precipprob`, `preciptype`, `severerisk`.
3. „Prognoza“: podrazumevani početak **24. 8. 2021**, verzija `v1 — 2018 — 23.8.2021`, 7 dana → 168 sati, bez poruka o zameni i popunjavanju; automatski izvoz `simulacija/exports/prognoza_2021-08-24_7d_<vreme>.csv`.
4. „Popunjavanje obrasca“: obrazac `simulacija/Test/forecast_template.csv`, naziv `Prezime_Ime_BrojIndeksa.csv` → `simulacija/exports/Prezime_Ime_BrojIndeksa.csv`: 169 linija, zaglavlje `DateTime,Load`, `DateTime` identičan obrascu (`diff` prve kolone), decimalna tačka, nijedna prazna `Load`.
5. „Uvoz“ → „Potrošnja“ → „Izbor fajlova“: `Training/Load Data/202108/20210824_load.csv` … `20210830_load.csv` (7 fajlova). „Prikaz“ 24–30. 8: „Prikazano 168 od 168 sati.“, „Poređenje sa ostvarenom potrošnjom: **MAPE 4,6 % (N = 168 od 168), MAE 136,1**“.

- **Ishod:** MAPE **4,61 %**, N = 168 od 168, MAE 136,1; model `model_v1` simulacije (trening 1. 1. 2018 – 23. 8. 2021, konačni hiperparametri iz odluke 41, seed 42). U okviru okvirnog cilja 3–6 %. Nezavisno preračunato iz popunjenog fajla prema stvarnoj potrošnji iz **glavne** baze (otvorene samo za čitanje): 4,605 %, MAE 136,1, N = 168 (stvarne vrednosti u simulacionoj i glavnoj bazi su iste). Po danima: 24. 8. 5,49 %, 25. 8. 4,80 %, 26. 8. 4,85 %, 27. 8. 3,67 %, 28. 8. 2,11 %, 29. 8. 4,87 %, 30. 8. 6,45 %. MAPE simulacije nije nezavisna ocena (odluka 17): nezavisna ocena je test iz faze 7 (5,33 %).
- **Glavna baza i `models/` u korenu nisu izmenjeni:** sha256 i vreme izmene svih fajlova u `data/`, `models/` i `exports/` korena su isti pre i posle simulacije i svih testova (`data/potrosnja.db` 7.643.136 bajtova, izmenjen 11. 12. 2026. 14:12, pre početka ove faze).
- Isti tok bez interfejsa pokriva spori test `test_simulacija_odbrane_od_pocetka_do_kraja` (u `tmp_path`; proverava MAPE < 10 % i da je obrazac jednak prognozi).

**Problemi pronađeni u toku:**
- Sedmica 24–30. 8. u `weather_2021.csv` ima jedan dupli i jedan nedostajući sat. Uvoz ih rešava (prosek duplikata, interpolacija rupe od 1 sata), pa prognoza dobija svih 168 sati. `weather_test.csv` na odbrani verovatno ima slične greške; simulacija pokazuje da ih tok podnosi.
- U ranijim fazama nisu primećeni problemi.

**Napomene za fazu 9:**
- Finalni model se trenira kroz karticu „Trening“ u korenu projekta, od 1. 1. 2018. do 30. 8. 2021, sa podrazumevanim hiperparametrima, bez validacije (odluka 4). Biće to `model_v3` (postoje `model_v1` i `model_v2`); broj verzije zapisati (odluka 18). Korenska baza sada ima meteo podatke za 2021 (faza 7), pa finalni model treba da ima više primera od `model_v2` (23.885; za poređenje, simulacioni model do 23. 8. ima 29.144). Nisam proveravao na korenskoj bazi, da je ne bih otvarao.
- Tok na odbrani: „Uvoz“ `weather_test.csv` → „Prognoza“: proveriti da je početak 31. 8. 2021. i da je izabrana verzija finalnog modela → „Pokreni prognozu“ → „Popunjavanje obrasca“ sa `forecast_template.csv` i nazivom `Prezime_Ime_BrojIndeksa.csv` → fajl je u `exports/` i na dugmetu „Preuzmi popunjeni obrazac“. Ako obrazac sat označava krajem, aplikacija to prikazuje kao napomenu.
- Brojevi simulacije za izveštaj su gore (MAPE 4,61 %, N = 168, MAE 136,1, po danima).

## Provera

*(popunjava agent nezavisne provere u novoj sesiji, odluka 22; ne menja kod ni testove)*

*Provereno 11. 12. 2026, u novoj sesiji; kod i testovi nisu menjani.*

| Kriterijum | Kako je provereno | Ishod |
|---|---|---|
| Testovi `popuni_obrazac`: oznaka početka i oznaka kraja sata | Pročitani testovi u `tests/test_odbrana.py`: `test_obrazac_sa_oznakom_pocetka_sata`, `test_obrazac_sa_oznakom_kraja_sata` (`01:00` … 7. 9. `00:00`), `test_obrazac_sa_oznakom_24_00` (`8/31/2021 24:00`); proveravaju vrednosti po satu i `attrs['sat_oznacen_krajem']`. Prolaze. Dodatno sam, van testova, nad svojom simulacionom bazom popunio obrasce sa oznakom kraja u ISO zapisu i u AM/PM zapisu (`8/24/2021 1:00 AM` …): svaka vrednost je jednaka prognozi sata koji se u redu završava. | prolazi |
| Testovi: nestandardni zapis datuma ostaje bajt-za-bajt isti u koloni `DateTime` | Test `test_nestandardan_zapis_datuma_ostaje_bajt_za_bajt` (5 zapisa, sa BOM-om i CRLF) poredi bajtove svakog reda pre poslednjeg zareza. Prolazi. Sam sam proverio i AM/PM, `dd/mm/yyyy` i `"Aug 24, 2021 00:00"` (zarez u navodnicima): bajtovi `DateTime` isti, BOM i CRLF zadržani. Izuzetak: oznake u navodnicima bez potrebe (videti probleme). | prolazi |
| Testovi: nedostajuća prognoza za jedan sat baca grešku i ne pravi fajl | Test `test_nedostaje_prognoza_za_jedan_sat` (sat 3. 9. 17:00): `PrognozaOdbijena`, folder `exports/` se ne pravi. Prolazi. Sam sam proverio obrazac pomeren za jedan sat unazad (nedostaje 23. 8. 23:00) i za dan unapred (nedostaju 24 sata): `PrognozaOdbijena` sa ijekavskom porukom i periodom obrasca, nijedan novi fajl u `exports/`. | prolazi |
| Izlaz: zaglavlje `DateTime,Load`, 168 redova, decimalna tačka, nijedna prazna `Load` | Sam pročitao `simulacija/exports/Prezime_Ime_BrojIndeksa.csv` (`csv` modulom, bez servisa): zaglavlje `DateTime,Load`, 168 redova po 2 kolone, 168 vrednosti sa tačkom, 0 praznih, 0 zareza, sve konačne; `DateTime` jednak obrascu (niske i bajtovi); bez BOM-a i CRLF, kao obrazac; svaka vrednost tačno jednaka prognozi u simulacionoj bazi (puna preciznost, odluka 43). Fajl iz moje nezavisne simulacije je bajt-za-bajt isti. | prolazi |
| Simulacija prolazi od početka do kraja | Ponovio sam ceo tok u zasebnom folderu u scratchpadu (ne u `simulacija/`): `alati/pripremi_simulaciju.py --cilj …` iz komandne linije (12 s; 1.322 fajla potrošnje, meteo do 23. 8. 23:00, `weather_2021_do_2021-08-23.csv` 5.640 sati), pa kroz `app.py` pomoću `AppTest`: trening sa podrazumevanim periodom 1. 1. 2018 – 23. 8. 2021 i podrazumevanim hiperparametrima (128/64, 24, 256, 0,001, `relu`, `mape`, bez validacije) → „Trening uspješno izvršen“, `v1 — 2018 — 23.8.2021`; uvoz `weather_sim.csv`; prognoza 168 sati; popunjavanje obrasca; uvoz 7 fajlova 24–30. 8; kartica „Prikaz“. Nijedna greška ni izuzetak. `weather_sim.csv` sam proverio prema `weather_2021.csv`: isto zaglavlje i BOM, 168 uzastopnih originalnih redova (od `08-24-21` do kraja fajla), 167 različitih sati (duplikat 25. 8. 19:00, nedostaje 28. 8. 11:00), kako piše u „Predaja“. Obrazac: 168 redova `YYYY-MM-DD HH:MM:SS,`. | prolazi |
| Podrazumevani početak je 24. 8. 2021 | Ispis skripta („Podrazumevani početak prognoze: 2021-08-24“) i vrednost polja „Početni datum prognoze“ u aplikaciji posle uvoza `weather_sim.csv`: 24. 8. 2021. U simulacionoj bazi `simulacija/` (otvorenoj samo za čitanje): jedno pokretanje prognoze, početak `2021-08-24 00:00:00`, 7 dana, `model_v1`. | prolazi |
| MAPE i N upisani u „Predaja“ (okvirni cilj 3–6 %) | „Predaja“ navodi MAPE 4,61 %, N = 168, MAE 136,1. Moja simulacija kroz „Prikaz“: „MAPE 4,6 % (N = 168 od 168), MAE 136,1“. Sam preračunao iz popunjenog fajla prema stvarnoj potrošnji iz glavne baze (samo za čitanje): MAPE 4,6050 %, N = 168, MAE 136,07; po danima 5,49 / 4,80 / 4,85 / 3,67 / 2,11 / 4,87 / 6,45 %, isto kao u „Predaja“. Stvarne vrednosti u simulacionoj i glavnoj bazi su iste. `simulacija/models/model_v1/info.json`: trening 2018-01-01 – 2021-08-23, hiperparametri iz odluke 41, seed 42, 29.144 primera. | prolazi (4,61 %, u okviru 3–6 %) |
| Glavna baza i `models/` u korenu nisu izmenjeni | Pre pokretanja testova zabeležio sha256, veličinu i vreme izmene svih fajlova u `data/`, `models/` i `exports/` korena; posle oba skupa testova i moje simulacije isto (bez razlike). `data/potrosnja.db` je izmenjen 11. 12. 2026. 14:12:19, pre commita faze 7 (14:18:27); `model_v1` i `model_v2` od 10. 12; u korenu nema novog `model_v3`. | prolazi |
| Interfejs: odeljak „Popunjavanje obrasca“ (zadatak 2) | Pročitan `_odeljak_obrasca` i proveren kroz `AppTest`: izbor obrasca, polje „Naziv izlaznog fajla“ prazno sa `Prezime_Ime_BrojIndeksa.csv` samo kao uzorak (odluka 27), dugme „Popuni obrazac“, poruka sa putanjom, dugme „Preuzmi popunjeni obrazac“ (bajtovi iz servisa, `app.py` fajl ne čita). Tekstovi ijekavski; uvozi samo `services`. | prolazi |

- **Svi testovi:** `.venv\Scripts\python -m pytest`: 330 prošlo, 19 isključeno (110 s). `.venv\Scripts\python -m pytest -m spori`: 19 prošlo (106 s).
- **Potpisi iz ugovora nepromenjeni, menjani samo fajlovi faze:** `git diff --stat HEAD` (commit faze 7, `f028367`): izmenjeni samo `app.py` (54 reda, samo na mestu komentara `# faza 8` i nova funkcija `_odeljak_obrasca` označena sa `# faza 8`) i `services/odbrana.py`; novi samo `alati/pripremi_simulaciju.py` i `tests/test_odbrana.py`. Testovi ranijih faza, ostali servisi i `data_access/` nisu menjani. Potpis `popuni_obrazac(conn, radni_folder: Path, obrazac, naziv_izlaza: str) -> tuple[pd.DataFrame, Path]` je isti kao u ugovoru (odeljak 10). `docs/faze/ugovor.md` nije menjan od 10. 12. 2026. 20:39 (pre faze 8); u planu je dodata samo odluka 43, koju je korisnik potvrdio.
- **Primećeni problemi** (nijedan ne utiče na prihvatanje):
  - **Navodnici oko `DateTime` se gube.** Ako obrazac oznake piše u navodnicima i kad ne moraju (npr. `"2021-08-31 00:00:00",`), izlaz ih upisuje bez navodnika (`csv.writer`, `QUOTE_MINIMAL`). Vrednost pročitana kao CSV je ista, ali bajtovi reda nisu. Oznake koje navodnike zahtevaju (zarez u datumu) ostaju u navodnicima. Format stvarnog obrasca nije poznat; ako ga korisnik dobije pre odbrane, treba ga probati kroz aplikaciju. Ako se želi potpuna zaštita, popravka ide u novu sesiju implementacije (prepisati izvorni tekst polja `DateTime` umesto ponovnog navođenja).
  - **Oznaka kraja sata se prepoznaje samo po pravilu odluke 12** (`24:00` ili početak u `01:00` i kraj u `00:00`). Obrazac koji sat označava početkom, a počinje u `01:00`, tumačio bi se kao oznaka kraja. Na odbrani obrazac počinje 31. 8. u `00:00` ili `01:00`, pa ovo ne smeta; aplikacija u tom slučaju prikazuje napomenu.
  - `alati/pripremi_simulaciju.py` koristi internu funkciju faze 2 `uvoz._parsiraj_meteo_oznake` (da bi sečenje meteo fajla bilo isto kao pri uvozu). To je opravdano, ali ako se ta funkcija u fazi 2 preimenuje, skript prestaje da radi; spori test bi to otkrio.
  - Kao i agent implementacije, ni ja nisam prolazio simulaciju u pregledaču (`AppTest` izvršava iste kontrole, ali bez prikaza); to ostaje za „Ručnu proveru“.

## Ručna provera

*(korisnik lično; posle nje korisnik pravi commit faze)*

- [ ] Otvoriti popunjen obrazac u tekst editoru: zaglavlje `DateTime,Load`, 168 redova, decimalna tačka, `DateTime` isto kao u obrascu.
- [ ] Proći simulaciju odbrane sam, po koracima iz „Predaja“, i uporediti MAPE.
