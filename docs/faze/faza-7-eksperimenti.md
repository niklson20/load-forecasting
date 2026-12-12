# Faza 7 — Eksperimenti

## Cilj

Napraviti `eksperimenti.py`, koji ponovljivo izvodi eksperimente iz odluka 4, 14, 16 i 19 i upisuje rezultate za izveštaj. Na osnovu rezultata korisnik bira konačne ulaze, funkciju gubitka, hiperparametre i početak treninga.

## Preduslovi

- Faza 4 je završena; baza u korenu projekta sadrži ceo trening skup.

## Odluke koje važe

4 (podela, 3 pokretanja, 2018 prema 2019, prag 0,3 p. p., medijana epoha, test samo jednom), 6, 14, 15, 16, 19, 31, 32.

## Fajlovi

Pravi: `eksperimenti.py`, `docs/izvestaj/eksperimenti.csv` (rezultati), `docs/izvestaj/eksperimenti.md` (sažetak).

Ne menja `services/`. Posle odluke korisnika menja se samo `KONFIGURACIJA_MODELA` i `PODRAZUMEVANI_HIPERPARAMETRI` u `services/konfiguracija.py`.

## Zadaci

1. Skript poziva samo `services/` (iste funkcije kao aplikacija) i uvek `treniraj(..., sacuvaj=False)`. **Ništa ne piše u `models/`** (odluka 15).
2. Podela (odluka 4): trening od početka do 31. 5. 2021, validacija 1. 6 – 31. 7. 2021, test 1 – 30. 8. 2021. Korona-period izuzet.
3. Svaki eksperiment = jedna kombinacija (početak, hiperparametri, konfiguracija ulaza, funkcija gubitka) pokrenuta sa sva tri `SEEDOVI_EKSPERIMENATA`. Za svako pokretanje se beleže MAPE i MAE na validaciji, najbolja epoha, trajanje i MAPE po 7-dnevnim prozorima validacije.
4. Komande (preko `argparse`), svaka dodaje redove u `eksperimenti.csv`, ne briše stare:
   - `pocetak`: 2018 prema 2019, sa podrazumevanim hiperparametrima;
   - `hiperparametri`: mala mreža izbora (broj i širina slojeva, stopa učenja, batch, aktivacija); listu kombinacija držati u skriptu, a broj kombinacija razuman (cilj: ispod sat vremena ukupno na CPU);
   - `gubitak`: `mae` prema `mape`;
   - `ulazi`: sa i bez `polupraznik`, i dodavanje po jedne kolone iz `DOZVOLJENI_METEO_ULAZI` osnovnom skupu;
   - `test --id <eksperiment>`: **jednokratna** ocena izabrane kombinacije na testu (MAPE ukupno i po 7-dnevnim prozorima). Skript pre pokretanja upozorava ako u CSV-u već postoji test rezultat.
   - `sazetak`: iz CSV-a pravi `eksperimenti.md` (proseci po kombinaciji, odstupanja, medijana najboljih epoha, pobednik po pravilima odluke 4, i MAPE naivne prognoze „isti sat pre 7 dana“ na validaciji i testu kao osnovna linija, odluka 31).
5. Konfiguracija ulaza za pojedino pokretanje se prosleđuje kao `konfiguracija=` u `treniraj`, ne menjanjem konstante (odluka 19).
6. Kolone CSV-a: `id_eksperimenta, komanda, pocetak, konfiguracija (JSON), hiperparametri (JSON), seed, skup ('validacija'|'test'), mape, mae, n, najbolja_epoha, trajanje_s, vreme`.

## Kriterijumi prihvatanja

- Skript ne pravi niti menja nijedan fajl u `models/` (test: broj i sadržaj foldera pre i posle isti).
- Isto pokretanje sa istim seedom daje (gotovo) isti MAPE.
- `sazetak` primenjuje pravila odluke 4: 2019 pobeđuje samo za ≥ 0,3 p. p. prosečnog MAPE-a; epohe za finalni model su medijana tri najbolje epohe pobedničke kombinacije.

## Van opsega

Finalni trening (faza 9, kroz aplikaciju). Odluke o pobedniku donosi korisnik, ne agent.

## Predaja

*(popunjava agent)*

**Urađeno (10. 12. 2026).** `eksperimenti.py` (komande `pocetak`, `hiperparametri`, `gubitak`, `ulazi`, `kombinacija`, `test --id`, `sazetak`) i `tests/test_eksperimenti.py` (27 brzih, 1 spori; posle popravke iz provere). `services/`, ugovor i testovi ranijih faza nisu menjani. Testovi: `pytest` 288 prošlo (sada se izvršava i provera slojeva za `eksperimenti.py`), `pytest -m spori` 17 prošlo (123 s). Rezultati: `docs/izvestaj/eksperimenti.csv` (105 pokretanja na validaciji i 3 na testu) i `docs/izvestaj/eksperimenti.md` (sažetak).

- **Kako radi:**
  - Svaka kombinacija se pokreće sa seedovima 42, 43 i 44, kroz `treniraj(..., sacuvaj=False, konfiguracija=...)` sa validacijom 1. 6 – 31. 7. 2021; MAPE je MAPE najbolje epohe (odluka 32). Svaki red se upisuje u CSV odmah posle pokretanja; stari redovi se ne brišu, a `sazetak` za isti (id, seed, skup) uzima poslednji red.
  - Kolone CSV-a su tačno one iz zadatka 6, plus **14. kolona `prozori`** (JSON: početak prozora → MAPE), jer zadatak 3 traži MAPE po 7-dnevnim prozorima, a zadatak 6 ne navodi kolonu za njih. Validacija ima 9 prozora (poslednji 27–31. 7, 5 dana), test 5 (poslednji 29–30. 8).
  - Svaka komanda menja jednu stvar u odnosu na osnovu (2018, podrazumevani hiperparametri, osnovni ulazi, `mae`). Osnova je u svakoj komandi pokrenuta ponovo; sva 4 pokretanja istog seeda dala su **identičan MAPE** (razlika 0,0000 p. p.), što pokriva kriterijum ponovljivosti i na stvarnim podacima.
  - **Dodata komanda `kombinacija`** (nije u zadatku 4): jedna proizvoljna kombinacija (početak, slojevi, epohe, batch, stopa, aktivacija, gubitak, meteo ulazi, `--bez-polupraznika`), za proveru spoja pobednika pre testa. `test --id` radi i nad njenim id-jem.
  - **`test`** (odluka 40): trening od početka kombinacije do 31. 7. 2021, bez validacije, sa medijanom najboljih epoha, za svaki seed; MAPE ukupno i po prozorima. Ako u CSV-u već postoji test rezultat, skript ispisuje upozorenje i **ne pokreće test** bez `--ponovo` (izlazni kod 2).
  - **Epizoda snega** (odluka 10): kada je `snow` ili `snowdepth` ulaz, 9–10. 2. 2020. se izuzima iz treninga. Pošto se `services/` ne menja, skript za trajanje tog treninga privremeno proširuje `priprema.IZUZETI_PERIODI` i vraća ga posle (i kod greške); konfiguracija u CSV-u tada ima ključ `dodatno_izuzeti`.
  - Pre svake komande osim `sazetak` skript proverava da baza ima potrošnju i meteo podatke do 30. 8. 2021. 23:00; inače staje sa porukom.
  - Naivna prognoza (odluka 31) računa se u `sazetak` na satima osnovnog skupa ulaza; na validaciji **17,07 % (N = 1453 od 1464), MAE 467,4**, isto kao u fazi 4.
- **Baza:** `data/potrosnja.db` u korenu **nema meteo podatke za 2021** (`meteo_do` = 31. 12. 2020; dnevnik: 26.304 meteo sata = 2018–2020), pa preduslov faze nije bio ispunjen. Korenska baza nije menjana; eksperimenti su pokrenuti sa `--radni-folder` nad zasebnom bazom napravljenom uvozom celog `Training/` kroz `services.uvoz` (podaci 1. 1. 2018 – 30. 8. 2021). **Posle eksperimenata, na zahtev korisnika, `weather_2021.csv` je uvezen u korensku bazu** kroz `services.uvoz.uvezi_meteo` (5.808 sati, 1. 1 – 30. 8. 2021; odbačeno 10, popunjeno 248, prazno 9.214 ćelija; preskočene kolone precipprob, preciptype, severerisk). Korenska baza sada daje iste brojeve kao baza eksperimenata: 27.139 primera za 2018 – 31. 5. 2021 i naivna prognoza 17,07 % (N = 1453 od 1464), pa `test` može da radi nad korenom bez `--radni-folder`. Posledica van faze 7: `models/model_v2` (trening do 30. 8. 2021) ima 23.885 primera, manje od `model_v1` (27.139 primera, do 31. 5. 2021), jer su sati 2021. bez meteo podataka preskočeni.
- **Trajanje:** 105 pokretanja na validaciji (35 kombinacija × 3 seeda), ukupno 57,3 min treninga, a sa 3 pokretanja na testu 57,7 min (CPU AMD Ryzen 7 4700U; zbir kolone `trajanje_s` u CSV-u); `hiperparametri` 21 min (36 pokretanja), `ulazi` 18 min (30), `kombinacija` 8 min (27). Trajanja dela pokretanja `pocetak` i `gubitak` su uvećana jer su istovremeno rađeni testovi.

**Tabela rezultata po komandi** (prosek 3 seeda, MAPE na validaciji; detalji, prozori i MAE u `eksperimenti.md`):

| Komanda | Kombinacija | MAPE | std | najbolje epohe | medijana |
|---|---|---:|---:|---|---:|
| osnova (sve komande) | 2018, [64, 32], batch 64, lr 0,001, relu, mae, osnovni ulazi | 6,09 % | 0,37 | 35, 2, 50 | 35 |
| pocetak | **2019** | **5,69 %** | 0,17 | 8, 8, 14 | 8 |
| hiperparametri | **batch 256** | **5,52 %** | 0,35 | 42, 16, 29 | 29 |
| hiperparametri | [128, 64] | 5,84 % | 0,19 | 28, 44, 23 | 28 |
| hiperparametri | batch 128 | 5,88 % | 0,32 | 36, 45, 40 | 40 |
| hiperparametri | ostalo (n32, n64_32_16, n128_64_32, batch 32, lr 0,0003 i 0,003) | 5,95–6,15 % | | | |
| hiperparametri | elu / tanh | 6,52 % / 6,90 % | 0,68 / 0,35 | | |
| gubitak | **mape** | **5,89 %** | 0,20 | 33, 29, 16 | 29 |
| ulazi | **+uvindex** | **5,77 %** | 0,01 | 21, 33, 4 | 21 |
| ulazi | bez polupraznika | 5,90 % | 0,54 | 47, 49, 30 | 47 |
| ulazi | +precip / +snowdepth / +windspeed | 6,09 / 6,13 / 6,15 % | | | |
| ulazi | +cloudcover / +snow / +sealevelpressure / +visibility | 6,31 / 6,38 / 6,54 / 6,56 % | | | |
| kombinacija | **2018, batch 256, mape, +uvindex** | **5,46 %** | 0,12 | 49, 12, 49 | 49 |
| kombinacija | 2018, batch 256, mae, +uvindex | 5,52 % | 0,21 | 44, 8, 46 | 44 |
| kombinacija | 2018, batch 256, mape | 5,54 % | 0,37 | 12, 44, 28 | 28 |
| kombinacija | 2019, batch 256, mape | 6,01 % | 0,07 | 26, 45, 47 | 45 |
| kombinacija | 2019, batch 256, mae, +uvindex | 6,10 % | 0,04 | 48, 24, 28 | 28 |
| kombinacija | 2019, batch 256, mape, +uvindex (svi pobednici) | 6,18 % | 0,33 | 38, 48, 16 | 38 |
| kombinacija | 2018, batch 256, mape, +uvindex, **[128, 64]** (izabrana, odluka 41) | **5,41 %** | 0,10 | 33, 24, 18 | **24** |
| kombinacija | 2018, batch 256, mape, +uvindex, [128, 64, 32] | 5,33 % | 0,21 | 10, 6, 30 | 10 |
| kombinacija | 2018, batch 256, mape, +uvindex, [32] | 5,82 % | 0,55 | 47, 45, 42 | 45 |

Sve kombinacije su u proseku bolje od naivne prognoze (17,07 %), i ukupno i u svakom 7-dnevnom prozoru validacije (tabele prozora u `eksperimenti.md`). Pojedinačno su lošija od naivne samo 3 od 105 pokretanja, i to samo u sedmici 22–28. 6, kada je naivna prognoza najbolja (5,60 %): `ulazi-+sealevelpressure` seed 42 (5,69 %) i 44 (5,78 %) i `hiperparametri-elu` seed 42 (6,22 %).

**Nalazi za odluku korisnika:**
- Pravilo odluke 4 (sa podrazumevanim hiperparametrima) bira **2019** (bolja za 0,40 p. p. ≥ 0,3). Ali uz batch 256 početak 2019. je **lošiji** od 2018. za oko 0,5–0,7 p. p. (6,01–6,18 % prema 5,46–5,54 %), pa izbor početka zavisi od hiperparametara. Verovatan razlog: sa 2019. ima oko 30 % manje primera, a sa batch-om 256 i oko 4 puta manje koraka po epohi. Spoj pojedinačnih pobednika nije najbolja kombinacija.
- Rasipanje preko seedova je 0,1–0,4 p. p., pa su razlike manje od oko 0,3 p. p. na granici šuma (npr. `mae`/`mape` i `uvindex` u spoju sa batch 256: 5,46–5,54 %).
- **`polupraznik` se na validaciji ne može oceniti:** u periodu 1. 6 – 31. 7. 2021. nema nijednog polupraznika (provereno `oznake_praznika`: samo praznici 4. i 5. 7), pa je razlika „bez polupraznika“ (5,90 %, std 0,54) samo šum različitog modela. Ni test ni sedmica odbrane nemaju polupraznik (odbrana ima samo Labor Day 6. 9). Odluka 14 kaže „ako se ne pokaže korisnim na validaciji, izbacuje se“; validacija to ne može da pokaže ni u jednom smeru.
- **Najbolje epohe jako variraju** kod osnove (2, 35, 50) i manjeg batch-a (batch 32: 1, 3, 3), pa medijana nije pouzdana. Kod najbolje kombinacije su 49, 12, 49 (medijana 49, blizu granice od 50 epoha), što ukazuje da bi više epoha moglo malo da pomogne; to nije provereno.
- `tanh` i `elu` su jasno lošiji; manja stopa učenja i dublje mreže ne pomažu.

- **Odluke korisnika** (upisuju se u plan): **odluka 41** (10. 12. 2026): početak 1. 1. 2018, meteo ulazi `temp`, `feelslike`, `dew`, `humidity`, `uvindex`, `polupraznik` ostaje, gubitak `mape`, slojevi [128, 64], batch 256, stopa 0,001, `relu`, **24 epohe** za finalni model (medijana 33, 24, 18). Id u CSV-u: `kombinacija-2018_b256_mape_uvindex_n128_64`. Korisnik je pre toga tražio i proveru veličine mreže uz izabrane stavke (tri poslednja reda tabele).
- **Konstante (odluka 41)** su upisane u `services/konfiguracija.py`: `KONFIGURACIJA_MODELA` = osnovni ulazi + `uvindex`, `polupraznik` True, gubitak `mape`; `PODRAZUMEVANI_HIPERPARAMETRI` = `([128, 64], 24, 256, 0.001, 'relu', 'mape')`. Usklađen je i ugovor (odeljak 7, status).
- **Izmenjeni testovi ranijih faza, uz izričitu dozvolu korisnika (pitanje 23, 10. 12. 2026).** Sa novim konstantama je padao 71 brzi test faza 3–5 (veštačke baze nisu imale `uvindex`, pa trening nije imao nijedan sat) i 1 test faze 6 (upisano `[64, 32, 16, 8]`). Nijedna provera nije uklonjena ni olakšana:
  - `tests/test_priprema.py`: kolona `uvindex` u `_upisi_podatke` i u podrazumevanim kolonama `_ulazni_podaci`; `test_lista_ulaza_podrazumevana` očekuje i `uvindex`; u `test_promena_konfiguracije_menja_kolone_bez_izmene_koda` kolona koje nema u bazi je sada `visibility` umesto `uvindex` (ista provera: nepostojeća kolona daje 0 sati);
  - `tests/test_trening.py` i `tests/test_prognoza.py`: kolona `uvindex` u generatoru veštačkih meteo podataka;
  - `tests/test_app.py`: sužavanje neurona se računa iz `PODRAZUMEVANI_HIPERPARAMETRI` (`n[0] // 2**i`, odluka 7) umesto upisanog `[64, 32, 16, 8]`.
  Posle izmena: `pytest` 288 prošlo, `pytest -m spori` 17 prošlo (spori probni trening faze 4 sada koristi nove podrazumevane vrednosti i i dalje je bolji od naivne prognoze).
- **Popravka posle provere (11. 12. 2026), problemi 1 i 2 iz „Provera“:**
  1. `eksperimenti.py` pri pokretanju iz komandne linije prebacuje `stdout` i `stderr` na UTF-8 (`_izlaz_utf8`, u bloku `if __name__ == "__main__"`, pa ne utiče na pozive `main()` iz testova). Provereno sa `PYTHONIOENCODING=cp1252` nad kopijom CSV-a: pre popravke `test --id` pada sa `UnicodeEncodeError` (izlazni kod 1), posle ispisuje upozorenje i vraća 2, CSV ostaje isti; `sazetak` ispisuje „Sažetak je u …“ i daje fajl identičan `eksperimenti.md` osim reda sa vremenom; `--help` radi. Novi brzi test `test_ispis_radi_i_kada_izlaz_nije_utf8` pokreće skript kao zaseban proces sa izlazom cp1252.
  2. Zastareli brojevi u ovom odeljku ispravljeni prema CSV-u: 105 pokretanja na validaciji, 57,3 min (sa testom 57,7 min; u „Provera“ piše 57,6, ali zbir je 3.460,9 s = 57,68 min); „3 od 105 pokretanja“ lošija od naivne u nekom prozoru (ponovo prebrojano: ista 3 pokretanja, nijedno od tri nove kombinacije; nijedna kombinacija nije lošija u proseku ni u jednom prozoru).

  Testovi posle popravke: `pytest` 289 prošlo, `pytest -m spori` 17 prošlo. `services/` i testovi ranijih faza nisu menjani.
- **Osnova eksperimenata je zamrznuta u skriptu** (`OSNOVNI_HIPERPARAMETRI`, `OSNOVNI_METEO_ULAZI` = početne vrednosti iz odluke 27), jer bi se posle promene konstanti komande `hiperparametri`, `gubitak` i `ulazi` vrtele oko nove osnove i ponavljale izabranu kombinaciju.
- **Rezultat na testu (jednom)**, odluka 40 (trening 1. 1. 2018 – 31. 7. 2021, 24 epohe, bez validacije), pokrenuto 10. 12. 2026. nad korenskom bazom: **MAPE 5,33 %** (seedovi 42, 43, 44: 5,34, 4,61 i 6,05 %; std 0,72), MAE 149,0, N = 720 od 720. Naivna prognoza na testu: **11,76 %** (MAE 343,7).

  | Prozor | 1–7. 8. | 8–14. 8. | 15–21. 8. | 22–28. 8. | 29–30. 8. (2 dana) |
  |---|---:|---:|---:|---:|---:|
  | Model (prosek seedova) | 6,46 % | 3,50 % | 6,13 % | 4,50 % | 7,95 % |
  | Naivna | 16,40 % | 15,87 % | 8,31 % | 7,56 % | 7,87 % |

  Model je bolji od naivne u svim prozorima osim poslednja dva dana (29–30. 8: 7,95 prema 7,87 %). Rasipanje po seedu je na testu veće nego na validaciji (0,72 prema 0,10), jer se trenira fiksan broj epoha bez izbora najbolje. Finalni model koristi `SEED` = 42 (na testu 5,34 %). Test je rađen jednom; posle njega u modelu ništa nije menjano. Ideja „temperatura pre 7 dana“ iz faze 4 je zatvorena odlukom 42 (ne dodaje se).

## Provera

*(popunjava agent nezavisne provere u novoj sesiji, odluka 22; ne menja kod ni testove)*

*Ponovljena provera 11. 12. 2026, posle popravke problema 1 i 2 iz prve provere (11. 12. 2026). Sve je provereno iznova, nad trenutnim stanjem.*

| Kriterijum | Kako je provereno | Ishod |
|---|---|---|
| Skript ne pravi niti menja nijedan fajl u `models/` | U kodu: oba poziva `treniraj` (`pokreni_validaciju`, `pokreni_test`) imaju `sacuvaj=False`, a `trening.py` zove `sacuvaj_novu_verziju` samo uz `sacuvaj=True`. Pre pokretanja napravljen SHA-256 otisak svih fajlova i spisak foldera u `models/` (`model_v1`, `model_v2`, po 3 fajla). Nad korenskom bazom, sa `--csv` u privremenom folderu, pokrenute su komanda `kombinacija` (3 seeda, 50 epoha, sa validacijom) i zatim `test --id` nad tom kombinacijom (3 seeda, trening bez validacije). Otisak i spisak foldera posle su isti. `docs/izvestaj/eksperimenti.csv` i `.md` u projektu takođe nisu promenjeni. Prolaze i `test_skript_ne_menja_models`, `test_skript_ne_pravi_models` i spori test. | prolazi |
| Isto pokretanje sa istim seedom daje (gotovo) isti MAPE | Komandom `kombinacija --pocetak 2019-01-01` ponovo je pokrenuta kombinacija jednaka `pocetak-2019` (isti `pocetak`, `konfiguracija` i `hiperparametri` u CSV-u). Taj eksperiment je prvobitno rađen nad zasebnom bazom (`--radni-folder`), a sada nad korenskom bazom. Za sva tri seeda dobijeni su isti MAPE na 4 decimale (5,5025, 5,8068 i 5,7724), isti MAE, iste najbolje epohe (8, 8 i 14), isti N (1453) i isti MAPE u svih 9 prozora. Prva provera je isto pokazala za izabranu kombinaciju. U CSV-u je osnova pokrenuta 4 puta po seedu: razlika 0,0000 p. p. Prolazi i `test_isto_pokretanje_isti_seed_isti_mape`. | prolazi |
| `sazetak` primenjuje pravila odluke 4 (prag 0,3 p. p., medijana tri najbolje epohe pobednika) | U kodu `pobednik_pocetka` bira 2019 samo za razliku ≥ 0,3 p. p., a `medijana_epoha` je medijana (za 3 vrednosti uvek ceo broj). Proseke i medijane sam ponovo izračunao iz CSV-a posebnim skriptom (pandas), za svih 35 kombinacija. 2018 ima 6,0898 %, a 2019 5,6939 %. Razlika je 0,40 p. p. ≥ 0,3, pa je pobednik `pocetak-2019`, sa medijanom epoha 8 (8, 8, 14). Brojevi se poklapaju sa `eksperimenti.md` i sa tabelom u „Predaja“. Prolazi i parametrizovani test praga (0,29 / 0,30 / bolja / lošija). Komanda `sazetak`, pokrenuta nad kopijom CSV-a, daje fajl identičan `eksperimenti.md` osim reda sa vremenom nastanka. | prolazi |

Dodatno proveren ostatak faze:

- **Popravka problema 1 (ispis kada izlaz nije UTF-8)** je proverena u Git Bash-u, sa `PYTHONIOENCODING=cp1252` i preusmerenim izlazom:
  - `test --id` nad kopijom CSV-a koji već ima test rezultat ispisuje upozorenje sa „već“ i „Test nije pokrenut …“, vraća kod 2, a kopija CSV-a ostaje ista;
  - `sazetak` ispisuje „Sažetak je u …“ i vraća kod 0;
  - `--help` radi (kod 0).

  Preusmeravanje izlaza je samo u bloku `if __name__ == "__main__"`, pa ne utiče na testove koji zovu `main()`. Novi test `test_ispis_radi_i_kada_izlaz_nije_utf8` pokreće skript kao zaseban proces i prolazi.
- **Popravka problema 2 (brojevi u „Predaja“)** je proverena na CSV-u:
  - CSV ima 108 redova: 105 na validaciji (35 kombinacija × seedovi 42, 43 i 44) i 3 na testu;
  - zbir `trajanje_s` je 57,33 min za validaciju i 57,68 min ukupno;
  - lošija od naivne u nekom prozoru su tačno 3 pokretanja, samo u sedmici 22–28. 6: `ulazi-+sealevelpressure` sa seedovima 42 i 44 i `hiperparametri-elu` sa seedom 42. Naivna je u tim prozorima 5,60 %.
- **Podela, prozori i test:** `Podela` odgovara odlukama 4 i 40. Validacija ima 9 prozora, a test 5. Test (3 reda) je poslednji upis u CSV (20:27, posle poslednje validacije u 20:15). Na testu je model treniran 24 epohe (medijana 33, 24 i 18), bez validacije. Prosek je 5,33 % (std 0,72), MAE 149,0, N = 720, kao u „Predaja“ i odluci 41.
- **Kolone CSV-a:** 13 kolona iz zadatka 6 i kolona `prozori` (odstupanje je navedeno u „Predaja“). Svaka komanda dodaje redove (`open(..., "a")`).
- **Slojevi:** `eksperimenti.py` uvozi samo iz `services/` (nema `data_access` ni `sqlite3`), a `tests/test_slojevi.py` to proverava i za ovaj skript. Konfiguracija ulaza se prosleđuje kao `konfiguracija=` u `treniraj` (odluka 19).
- **Tvrdnje o podacima** (provereno kroz servise nad korenskom bazom):
  - potrošnja i meteo pokrivaju 1. 1. 2018 – 30. 8. 2021. 23:00;
  - za 2018 – 31. 5. 2021. ima 27.139 primera;
  - naivna prognoza na validaciji je 17,07 % (N = 1453 od 1464);
  - u validaciji, testu i sedmici odbrane nema nijednog polupraznika; praznici su samo 4. i 5. 7. i 6. 9. 2021.
- **Testovi:** 25 test funkcija u `tests/test_eksperimenti.py`, od kojih je jedna sa 4 slučaja, daju 27 brzih i 1 spori test, kao u „Predaja“.

- Svi testovi (`pytest` i `pytest -m spori`): `pytest` **289 prošlo** (17 isključenih, 121 s); `pytest -m spori` **17 prošlo** (84 s).
- **Potpisi iz ugovora i spisak menjanih fajlova** (`git diff --stat c11e097`, faza 6):
  - `services/konfiguracija.py` menja samo `KONFIGURACIJA_MODELA` i `PODRAZUMEVANI_HIPERPARAMETRI`, kako faza dozvoljava. Vrednosti odgovaraju odluci 41 i ugovoru (odeljak 7);
  - testovi `test_app.py`, `test_priprema.py`, `test_prognoza.py` i `test_trening.py` su menjani uz dozvolu korisnika (pitanje 23). Pregledan je `git diff`: dodata je samo kolona `uvindex` u generatore i u očekivanu listu ulaza, `visibility` je stavljena umesto `uvindex` kao nepostojeća kolona, a očekivani neuroni se računaju iz `PODRAZUMEVANI_HIPERPARAMETRI`. Nijedna provera nije uklonjena ni olakšana;
  - novi fajlovi su `eksperimenti.py` i `tests/test_eksperimenti.py`;
  - ostali kod u `services/`, `data_access/` i `app.py` nije menjan, pa su potpisi isti.
- Primećeni problemi:
  1. Problemi 1 i 2 iz prve provere su rešeni (videti gore). Novih grešaka nema.
  2. **Napomena o proveri `models/`:** da bi se proverio i trening bez validacije, ova provera je jednom pokrenula `test --id` nad kombinacijom jednakom `pocetak-2019`, u privremenom CSV-u van projekta. Taj rezultat nije upisan u `docs/izvestaj/`, ne prijavljuje se i ne služi ni za kakav izbor. Model iz odluka 41 i 42 se ne menja, pa test ostaje nezavisna ocena. U ponovnoj proveri sledećih faza `models/` je bolje proveravati samo komandom `kombinacija` i sporim testovima.
  3. **Napomena, ne greška** (kao u prvoj proveri):
     - tabela „Pobednici po komandama“ u `eksperimenti.md` ne sadrži izabranu kombinaciju, jer komanda `kombinacija` po zamisli nema pobednika; izbor je u odluci 41 i u odeljku „Test“ sažetka;
     - red „Bolje od osnovnog skupa“ u odeljku „Ulazi“ navodi i `ulazi-+precip` (6,085 prema 6,090 %, razlika 0,005 p. p.), što je ispod rasipanja seedova. Za izveštaj je bolje to tako i navesti.

## Ručna provera

*(korisnik lično; posle nje korisnik pravi commit faze)*

- [ ] Pročitati `docs/izvestaj/eksperimenti.md` i odlučiti o pobedničkoj kombinaciji (upisuje se u plan pre faze 9).
- [ ] Proveriti da je model bolji od naivne prognoze u svim kombinacijama koje ulaze u izbor.
