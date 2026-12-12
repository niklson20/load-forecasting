# Faza 4 — Trening, metrike i verzije modela

## Cilj

Implementirati `services/trening.py`, `services/metrike.py` i `services/verzije_modela.py`: MLP u Kerasu, trening sa izborom hiperparametara, opcionu validaciju, MAPE i MAE i čuvanje svakog modela kao nove verzije.

## Preduslovi

- Faza 3 je završena.

## Odluke koje važe

4 (seed, epohe), 6, 7, 13, 15, 18, 19, 28, 31, 32, 39; faza 5 plana; ugovor, odeljci 9 i 10.

## Fajlovi

Menja: `services/trening.py`, `services/metrike.py`, `services/verzije_modela.py`.

Pravi: `tests/test_metrike.py`, `tests/test_trening.py`, `tests/test_verzije_modela.py`, `docs/izvestaj/faza4_validacija.csv` (za ručnu proveru).

## Zadaci

1. **`izracunaj_metrike` (odluka 6):** samo sati gde postoje i stvarna vrednost i prognoza, a stvarna je > 0. `n` = broj takvih sati, `ukupno` = dužina ulaza. Bez takvih sati `mape` i `mae` su `None`. `tekst_metrika` daje npr. `MAPE 4,2 % (N = 165 od 168), MAE 98,1` (decimalni zarez) ili `nema ostvarenih podataka`.
2. **Mreža:** `keras.Sequential`: `Input(broj_ulaza)`, po jedan `Dense(n, activation=aktivacija)` za svaki element `hp.neuroni`, izlaz `Dense(1)` linearan. Optimizator `Adam(learning_rate=hp.stopa_ucenja)`, gubitak `hp.funkcija_gubitka`, metrike `mae` i `mape`. Zbog skaliranja izlaza deljenjem, Keras `mape` na skaliranom `y` je tačno MAPE (odluka 13).
3. **`postavi_seed`:** `random`, `numpy`, `tensorflow` (`keras.utils.set_random_seed`).
4. **`treniraj`:**
   - provere pre treninga (baca `NevazeciZahtev` sa porukom za korisnika): `od < do`; hiperparametri iz dozvoljenih vrednosti; validacija zadata u celosti ili nikako; validacija počinje posle `do` i ne preklapa se sa treningom (odluka 32); skup nije prazan;
   - `skup_za_trening` za trening i (ako je zadata) za validaciju, sa istom konfiguracijom; `Skaler` se uči samo na trening skupu;
   - `model.fit` sa `shuffle=True`, bez Kerasovog `validation_split` (podela je samo hronološka);
   - sa validacijom (odluka 32): `validation_data`, najbolja epoha po `val_mape` (1-indeksirano), vraćanje težina te epohe (`EarlyStopping(monitor="val_mape", patience=hp.epohe, restore_best_weights=True)` ili ekvivalentno) i metrike validacije za taj model, u jedinicama potrošnje; bez validacije tačno `hp.epohe` epoha;
   - pravi `info` tačno po ugovoru (odeljak 9), uključujući `zemlja_praznika`, `konfiguracija_modela` i `verzije_biblioteka` (odluka 28);
   - ako je `sacuvaj=True`, čuva novu verziju i tek onda vraća rezultat (poruku „Trening uspješno izvršen“ prikazuje interfejs tek posle povratka).
5. **`predvidi`:** skalira `X` (kolone u redosledu iz `info['ulazi']`), predviđa i vraća vrednosti pomnožene deliocem, sa istim indeksom kao `X`.
6. **Verzije (odluka 18):**
   - `sacuvaj_novu_verziju`: sledeći slobodan broj; ako folder već postoji, nikad ga ne prepisuje (koristiti `mkdir(exist_ok=False)`); upisuje `model.keras`, `scaler.joblib`, `info.json`; popunjava `verzija` i `opis` u `info` (format opisa: odluka 39, npr. `v1 — 2018 — 31.5.2021`);
   - `lista_verzija`: najnovija prva, sortirano po broju (v10 posle v9), opis iz `info.json`;
   - `ucitaj_verziju`: model, skaler i info iz istog foldera;
   - nema funkcije za brisanje.

## Kriterijumi prihvatanja

- Testovi metrika: primer sa NaN stvarnim vrednostima i nulom daje tačan `n`; prazan slučaj daje „nema ostvarenih podataka“.
- Kratak trening (npr. 2 epohe, mali period) u `tmp_path` radnom folderu pravi `model_v1`; drugi trening pravi `model_v2`, a fajlovi `model_v1` su bajt-za-bajt isti kao pre.
- `info.json` ima sva polja iz ugovora; `ulazi` odgovara `lista_ulaza`.
- Učitana verzija daje iste prognoze kao model u memoriji.
- Isti podaci, hiperparametri i seed daju (gotovo) iste prognoze u dva pokretanja.
- Validacija koja se preklapa sa treningom baca `NevazeciZahtev`.
- Probni trening 2018 – 31. 5. 2021. sa podrazumevanim hiperparametrima i validacijom 1. 6 – 31. 7. 2021: MAPE na validaciji je naveden u „Predaja“ (orijentacija; plan očekuje reda 3–6 %). Uz to se izvozi `docs/izvestaj/faza4_validacija.csv` sa kolonama `vreme, stvarno, prognoza` za validaciju.
- **Bolji od naivne prognoze (odluka 31):** MAPE probnog modela na validaciji je manji od MAPE-a prognoze „isti sat pre 7 dana“ (`potrosnja_pre_7d` kao prognoza) na istim satima. Oba broja u „Predaja“.

## Van opsega

Interfejs, eksperimenti sa više seedova, prognoza.

## Predaja

*(popunjava agent)*

**Urađeno.** `services/metrike.py`, `services/verzije_modela.py` i `services/trening.py` (sve funkcije iz ugovora, odeljak 10), `tests/test_metrike.py` (6 brzih), `tests/test_verzije_modela.py` (19 brzih) i `tests/test_trening.py` (36 brzih, 1 spori). Potpisi iz ugovora su nepromenjeni; dodate su samo funkcije sa donjom crtom i konstante `FAJL_MODELA`, `FAJL_SKALERA`, `FAJL_INFO`. Testovi posle popravke opisa (odluka 39): `pytest` 204 prošlo, 2 preskočena (`app.py` i `eksperimenti.py` još ne postoje); `pytest -m spori` 12 prošlo (90 s, sa uvozom `Training/`).

**Probni trening** (2018 – 31. 5. 2021, podrazumevani hiperparametri, seed 42, validacija 1. 6 – 31. 7. 2021) sačuvan je kao `models/model_v1` u korenu projekta. Baza za njega je napravljena uvozom celog `Training/` u privremeni folder, pa `data/potrosnja.db` u korenu i dalje ne postoji (`treniraj` prima bazu i radni folder odvojeno). Izvoz je `docs/izvestaj/faza4_validacija.csv`: 1.464 reda (svi sati validacije), kolone `vreme, stvarno, prognoza`, vreme `YYYY-MM-DD HH:MM`, decimalna tačka; sati bez ulaza imaju praznu prognozu.

- MAPE naivne prognoze na validaciji: **17,1 %** (MAE 467,4), na istih 1.453 sata kao model. Računato i nezavisno, direktno iz tabele `potrosnja` (pomak 168 h): isti rezultat. Na svih 1.464 sata 17,0 %.
- MAPE probnog treninga i trajanje treninga: **MAPE 6,4 % (N = 1453 od 1464), MAE 171,9**; najbolja epoha 35 od 50; 27.139 primera; trening 38 s (CPU, bez uvoza). Model je bolji od naivne prognoze u svakom 7-dnevnom prozoru:

  | Prozor | Model | Naivna |
  |---|---:|---:|
  | 1–7. 6. | 8,87 % | 20,80 % |
  | 8–14. 6. | 9,52 % | 26,18 % |
  | 15–21. 6. | 5,99 % | 22,70 % |
  | 22–28. 6. | 3,62 % | 5,60 % |
  | 29. 6 – 5. 7. | 9,33 % | 28,34 % |
  | 6–12. 7. | 5,48 % | 14,03 % |
  | 13–19. 7. | 5,67 % | 11,21 % |
  | 20–26. 7. | 5,05 % | 16,13 % |
  | 27–31. 7. (5 dana) | 2,74 % | 5,16 % |

  6,4 % je malo iznad očekivanja plana (3–6 %). Naivna prognoza je leti slaba (17 %) jer se toplotni talasi menjaju iz sedmice u sedmicu.
- **Kako radi:**
  - `izracunaj_metrike` poredi serije po indeksu (vremenu); ako se indeksi razlikuju, `ukupno` je broj sati u uniji. Sati sa stvarnom vrednošću ≤ 0 ili NaN i sati bez prognoze se preskaču (odluka 6).
  - Metrike validacije (`RezultatTreninga.metrike_validacije` i `info.json`): `ukupno` su **svi sati perioda validacije**, a `n` sati sa stvarnom potrošnjom i prognozom (prognoza postoji samo za sate iz `skup_za_trening`), npr. „N = 1453 od 1464“.
  - Validacija: `EarlyStopping(monitor="val_mape", mode="min", patience=hp.epohe, restore_best_weights=True)`. Provereno u izvoru Keras 3.16: težine najbolje epohe vraćaju se na kraju treninga i kada trening ne stane rano. Test potvrđuje da je MAPE sačuvanog modela jednak najmanjem `val_mape`.
  - Provere pre treninga (`NevazeciZahtev`, ijekavske poruke): `od < do`; oba datuma validacije ili nijedan; `validacija_od ≤ validacija_do`; `validacija_od > do`; `neuroni` neprazna lista celih brojeva > 0; `epohe` i `batch` celi brojevi > 0; `stopa_ucenja` konačan broj > 0; aktivacija i gubitak iz `AKTIVACIJE` i `FUNKCIJE_GUBITKA`; prazan skup treninga ili validacije. Nepoznata zemlja i nedozvoljen meteo ulaz daju `NevazeciZahtev` iz faze 3. Odbijeni trening ne pravi `models/`.
  - `info.json` ima tačno polja iz ugovora (odeljak 9); `konfiguracija_modela` ima samo `meteo_ulazi` i `polupraznik` (gubitak je u `hiperparametri`, kao u primeru ugovora). `vreme_treninga` je vreme kraja treninga, pre čuvanja.
  - Opis verzije (odluka 39, popravljeno 10. 12. 2026): `v1 — 2018 — 31.5.2021`. Datum je `D.M.YYYY`; početak 1. 1. piše se samo kao godina kada se kraj nalazi u kasnijoj godini, a kraj je uvek pun datum (npr. `v5 — 1.1.2021 — 28.2.2021`, `v6 — 4.3.2019 — 31.12.2021`). Test `test_opis_verzije` pokriva sva četiri primera iz odluke 39 i kraj 31. 12. Ručno usklađen opis u `models/model_v1/info.json` jednak je onom koji daje kod. `lista_verzija` i dalje čita opis iz `info.json`, pa verzije sačuvane pre popravke zadržavaju stari opis dok se ne usklade ručno.
  - Čuvanje: `mkdir(exist_ok=False)`, a ako folder ipak postoji, uzima se sledeći broj. `info.json` se piše **poslednji**: folder bez njega (prekinuto čuvanje) `lista_verzija` preskače, ali mu broj ostaje zauzet.
  - `postavi_seed` postavlja `random`, `numpy` i `keras.utils.set_random_seed`. Dva treninga sa istim seedom u istom procesu daju iste prognoze do `rtol=1e-5` (test); `enable_op_determinism` nije uključen, jer menja stanje celog procesa.
- **Napomene za fazu 5:**
  - `ucitaj_verziju` baca `NevazeciZahtev` za nepostojeću ili nepotpunu verziju i za naziv koji nije `model_vN` (npr. `../x`).
  - `predvidi` uzima kolone redom kojim je skaler učen (`feature_names_in_`, isto što i `info['ulazi']`), pa preuređene kolone daju istu prognozu; kolona koja nedostaje je `KeyError`. Proveru da su kolone tačno `info['ulazi']` (odluka 35) i dalje radi `pokreni_prognozu`. Prazan `X` daje praznu seriju. Rezultat je `pd.Series` imena `opterecenje`, sa indeksom iz `X`.
  - Za ulaze prognoze koristiti `info['konfiguracija_modela']` i `info['zemlja_praznika']` (dovoljni su za `napravi_ulaze`).
  - `services/trening.py` i `services/verzije_modela.py` uvoze `keras` tek unutar funkcija, pa uvoz modula ne učitava TensorFlow.
- **Napomene za fazu 7:**
  - `val_mape` probnog treninga jako šeta po epohama (6,4–8,9 %, bez jasnog trenda posle 1. epohe: 6,86 %). Najbolja epoha je zato delom slučajna, a MAPE najbolje epohe je optimističan. Vredi probati manju stopu učenja ili veći batch, i porediti prosek 3 seeda (odluka 4).
  - Najveće greške modela su u prvoj polovini juna i oko 4. jula (8,9–9,5 %).
  - Analiza grešaka probnog modela na validaciji: model sistematski precenjuje (prosek +61, prognoza veća u 70 % sati), najviše na hladnijim danima posle toplih sedmica (dani sa najvišom temperaturom do 26 °C: greška 7,8 %, precenjivanje +6,5 %). Primeri: 14. 6. +15,8 % posle vrućeg 7. 6, a 7. 6. −14,1 % posle svežije sedmice. Verovatan uzrok: model ne zna vreme u satu `potrosnja_pre_7d`, pa prošlonedeljnu vrućinu prenosi na hladniji dan. **Nije odluka:** korisnik je 10. 12. 2026. tražio da se ideja o novom ulazu „temperatura pre 7 dana“ (promena ugovora, odeljak 8) razmotri tek **posle faze 7**, kad se vidi koliko pomognu hiperparametri, trening od 2019. i dodatne meteo kolone.
  - `treniraj(..., sacuvaj=False)` ne pravi ništa u `models/`; za naivnu prognozu na istim satima: `izracunaj_metrike(yv, Xv['potrosnja_pre_7d'])` sa `Xv, yv` iz `skup_za_trening` za period validacije.
- Faze 0–3: nisu primećeni problemi; testovi ranijih faza nisu menjani. Prvo pokretanje `pytest -m spori` u ovoj sesiji je prekinuto spolja (kod 137) bez ikakvog izlaza; ponovljeno pokretanje je prošlo u celosti za 81 s, a uzrok nije utvrđen.

## Provera

*(popunjava agent nezavisne provere u novoj sesiji, odluka 22; ne menja kod ni testove)*

Provereno 10. 12. 2026. Sopstveni skriptovi su van repozitorijuma. Baza je napravljena uvozom celog `Training/` u privremeni radni folder (podaci 1. 1. 2018 – 30. 8. 2021); `data/` i `models/` u korenu nisu menjani.

| Kriterijum | Kako je provereno | Ishod |
|---|---|---|
| Metrike: NaN i nula daju tačan `n`; prazan slučaj daje „nema ostvarenih podataka“ | Ručni primer od 6 sati (NaN stvarno, nula, negativno, NaN prognoza): `n` = 2, `ukupno` = 6, MAPE 17,5 % i MAE 55,0 jednaki ručnom računu; tekst `MAPE 17,5 % (N = 2 od 6), MAE 55,0`. Bez važećih sati i za praznu seriju: `mape`/`mae` = `None`, tekst „nema ostvarenih podataka“. Primer iz ugovora daje tačno `MAPE 4,2 % (N = 165 od 168), MAE 98,1`. | prolazi |
| Dva kratka treninga: `model_v1`, pa `model_v2`; `model_v1` bajt-za-bajt isti | Dva treninga po 2 epohe (1. 1 – 28. 2. 2021) u novom radnom folderu: `model_v1` (`info.json`, `model.keras`, `scaler.joblib`), pa `model_v2` sa drugim seedom. SHA-256 sva tri fajla `model_v1` isti pre i posle drugog treninga. `lista_verzija`: `model_v2` pa `model_v1`. U kodu je `mkdir(exist_ok=False)`, nema funkcije za brisanje. | prolazi |
| `info.json` ima sva polja iz ugovora; `ulazi` = `lista_ulaza` | Ključevi su tačno polja iz ugovora (odeljak 9), istim redom. `ulazi` == `lista_ulaza(KONFIGURACIJA_MODELA)` (14 ulaza), `broj_primera_treninga` == `len(X)`, `zemlja_praznika` `US`, `seed` 42, stvarne `verzije_biblioteka` (TF 2.22.0, Keras 3.16.0, scikit-learn 1.9.1, holidays 0.110), UTF-8 sa „—“. Sa validacijom su popunjeni datumi, `najbolja_epoha` i `metrike_validacije` {`mape`, `mae`, `n`, `ukupno`}. | prolazi |
| Učitana verzija daje iste prognoze kao model u memoriji | `ucitaj_verziju` + `predvidi` naspram modela iz `RezultatTreninga`: najveća razlika 0,0; indeks isti kao `X`. `predvidi` je jednak ručnom `vrati_y(model.predict(transformisi_X(X[info['ulazi']])))`. | prolazi |
| Isti podaci, hiperparametri i seed daju iste prognoze | Isti trening (5 epoha, 1. 6. 2020 – 28. 2. 2021, seed 42) u **dva odvojena procesa**, prognoza za mart 2021 (744 sata): identične (razlika 0,0). Ponovljeni probni trening dao je model identičan `models/model_v1` iz „Predaja“ (razlika prognoza 0,0). | prolazi |
| Validacija koja se preklapa sa treningom baca `NevazeciZahtev` | Odbijeni (`NevazeciZahtev`, ijekavske poruke): preklapanje, `validacija_od == do`, validacija pre treninga, samo jedan datum validacije, `od == do`, `od > do`, aktivacija `softmax`, gubitak `mse`, `neuroni` `[]` i `[0]`, `epohe` 0, period bez podataka. Posle odbijenih zahteva `models/` ne postoji. | prolazi |
| Probni trening sa validacijom 1. 6 – 31. 7. 2021: MAPE u „Predaja“ i `faza4_validacija.csv` | Ponovljen trening (2018 – 31. 5. 2021, podrazumevani hiperparametri, seed 42): 27.139 primera, najbolja epoha 35, **MAPE 6,4 % (N = 1453 od 1464), MAE 171,9**, isto kao u „Predaja“. Mreža: Dense 64 relu, Dense 32 relu, Dense 1 linear; Adam 0,001; gubitak `mae`. Izvor Keras 3.16 (`EarlyStopping.on_train_end`) vraća najbolje težine i bez ranog zaustavljanja; u kratkom treningu sa validacijom (najbolja epoha 1 od 6) MAPE sačuvanog modela jednak je njenom `val_mape`. CSV: 1.464 reda (svi sati validacije), kolone `vreme, stvarno, prognoza`; `stvarno` jednako bazi, `prognoza` jednaka `models/model_v1` na mojoj bazi, 11 praznih prognoza; MAPE iz CSV-a 6,4 % (N = 1453 od 1464). 6,4 % je malo iznad orijentacije plana (3–6 %), kako „Predaja“ i navodi. | prolazi |
| Bolji od naivne prognoze (odluka 31), oba broja u „Predaja“ | Naivna prognoza izračunata nezavisno, direktno iz tabele `potrosnja` (pomak 168 h): **17,07 %** na istih 1.453 sata (16,97 % na svih 1.464), preko servisa MAE 467,4. Model 6,4 % < 17,1 %. Svih 9 sedmičnih prozora ponovo izračunato: brojevi isti kao u tabeli u „Predaja“, model bolji u svakom. | prolazi |

- Svi testovi (`pytest` i `pytest -m spori`): `pytest` 199 prošlo, 2 preskočena (`app.py` i `eksperimenti.py` još ne postoje); `pytest -m spori` 12 prošlo (94 s). Testovi faze 4: 56 brzih i 1 spori (6 + 14 + 36, kao u „Predaja“).
- Potpisi iz ugovora nepromenjeni, menjani samo fajlovi faze (`git diff --stat`): `git diff --stat dfced28` pokazuje samo `services/metrike.py`, `services/trening.py` i `services/verzije_modela.py`; nepraćeni su samo `tests/test_metrike.py`, `tests/test_trening.py` i `tests/test_verzije_modela.py`. `docs/` i `models/` su u `.gitignore` (odluka 23), pa se ne vide u diffu. Javni potpisi u sva tri modula (AST, poređenje sa `dfced28`) su isti kao pre faze i kao u ugovoru (odeljak 10). Testovi ranijih faza nisu menjani. Slojevi: moduli faze 4 ne uvoze `data_access`; bazu čitaju preko `services.priprema`.
- Primećeni problemi: nijedan koji obara kriterijum. Sitnice, bez potrebe za popravkom:
  - Opis verzije za trening koji počinje 1. 1. i završava se iste godine glasi npr. `v1 — 2021–28. 2. 2021`, što izgleda kao raspon od godine do iste godine. Pravilo je dosledno sa primerom iz ugovora i opisano u „Predaja“.
  - `treniraj` za metrike validacije koristi `priprema._sati_perioda` i `priprema._potrosnja_po_satu`. To su funkcije sa donjom crtom iz faze 3, ali su u njoj označene kao pomoćne funkcije i za druge module („koristi ih i prognoza, faza 5“).
  - Ponovljeni probni trening trajao je 49 s (u „Predaja“ 38 s). Trajanje zavisi od opterećenja računara; rezultat je isti.
- **Posle provere, nova odluka 39** (pitanje 21, potvrdio korisnik 10. 12. 2026): menja se format opisa verzije u `v1 — 2018 — 31.5.2021` (tabela primera je u odluci 39). Zato faza 4 **još nije završena**: potrebna je popravka `_opis`/`_datum_opisa` u `services/verzije_modela.py` i testa opisa u `tests/test_verzije_modela.py` u novoj sesiji implementacije, pa ponovna provera. Ostali kriterijumi su prošli i ne treba ih ponavljati, osim testova. `models/model_v1/info.json` probnog treninga korisnik je ručno uskladio sa novim formatom (`v1 — 2018 — 31.5.2021`). Fajl je i dalje ispravan JSON, verzija se učitava, a `ulazi`, `najbolja_epoha`, `broj_primera_treninga` i `metrike_validacije` su isti kao pri proveri.

### Ponovna provera posle odluke 39

Provereno 10. 12. 2026, u novoj sesiji. Prema prethodnoj proveri ponovljeni su samo testovi i provera opisa verzije; ostali kriterijumi su prošli i nisu ponavljani. Sopstveni skript je van repozitorijuma. Baza je napravljena uvozom potrošnje 2020–2021 i meteo fajlova 2020 i 2021 iz `Training/` u privremeni radni folder; `data/` i `models/` u korenu nisu menjani.

| Kriterijum | Kako je provereno | Ishod |
|---|---|---|
| Opis verzije po odluci 39 | Četiri treninga kroz `treniraj` (1 epoha) u novom radnom folderu; opis u sačuvanom `info.json` i u `RezultatTreninga.info`: 1. 1 – 28. 2. 2021 → `v1 — 1.1.2021 — 28.2.2021`; 1. 1. 2020 – 28. 2. 2021 → `v2 — 2020 — 28.2.2021`; 4. 6 – 31. 12. 2020 → `v3 — 4.6.2020 — 31.12.2020`; 1. 1 – 31. 12. 2020 → `v4 — 1.1.2020 — 31.12.2020`. `_opis` za sva četiri primera iz tabele odluke 39 daje tačno navedeni opis, a za 1. 10. 2019 – 1. 1. 2020 `v12 — 1.10.2019 — 1.1.2020`. `lista_verzija` vraća `model_v4` … `model_v1` sa opisima iz `info.json`. | prolazi |
| `model_v1` se ne prepisuje (ponovljeno uz nove treninge) | SHA-256 fajlova `model_v1` u privremenom folderu isti posle treninga v2–v4. SHA-256 fajlova `models/model_v1` u korenu isti pre i posle cele provere. | prolazi |
| Ručno usklađen `models/model_v1/info.json` | Ispravan JSON; opis `v1 — 2018 — 31.5.2021` jednak onom koji daje kod za njegov period; `ucitaj_verziju` ga učitava; `najbolja_epoha` 35, `broj_primera_treninga` 27.139, `metrike_validacije` MAPE 6,38 %, MAE 171,9, N = 1453 od 1464, isto kao pri prvoj proveri. | prolazi |

- Svi testovi: `pytest` 204 prošlo, 2 preskočena (`app.py` i `eksperimenti.py` još ne postoje); `pytest -m spori` 12 prošlo (93 s). Testovi faze 4: 61 brzi (6 + 19 + 36) i 1 spori, kao u „Predaja“; `test_opis_verzije` pokriva četiri primera iz odluke 39 i dva slučaja sa krajem 31. 12.
- Menjani samo fajlovi faze: `git diff --stat dfced28` i dalje pokazuje samo `services/metrike.py`, `services/trening.py` i `services/verzije_modela.py`; nepraćeni su samo tri test fajla faze 4; testovi ranijih faza nisu menjani.
- Primećeni problemi: nijedan koji obara kriterijum. Sitnica van faze 4: komentar polja `opis` u `services/tipovi.py` (faza 0) i dalje navodi stari primer `'v3 — 2018–30. 8. 2021'`, dok ugovor (odeljak 6) i odluka 39 navode `'v3 — 2018 — 30.8.2021'`. Ne utiče na rad. Na zahtev korisnika komentar je posle provere usklađen sa ugovorom (`'v3 — 2018 — 30.8.2021' (format: odluka 39)`); izmenjen je samo komentar.
- `docs/izvestaj/faza4_validacija.csv` je posle provere sačuvan iz Excela, pa je kolona `vreme` izgubila format `YYYY-MM-DD HH:MM` (npr. `6/1/21 22:59`). Na zahtev korisnika fajl je ponovo napravljen iz `models/model_v1` i baze uvezene iz celog `Training/`: 1.464 reda, vreme `YYYY-MM-DD HH:MM`, vrednosti na 3 decimale, 11 praznih prognoza, MAPE 6,38 % (N = 1453 od 1464). Brojevi su isti kao u prepisanom fajlu. Fajl ne čuvati iz Excela; radnu verziju sa formulama sačuvati kao poseban `.xlsx`.
- **Zaključak:** svi kriterijumi prihvatanja faze 4 prolaze. Ostaje ručna provera korisnika.

## Ručna provera

*(korisnik lično; posle nje korisnik pravi commit faze)*

- [ ] Otvoriti `docs/izvestaj/faza4_validacija.csv` u Excelu i nacrtati prognozu i stvarnu potrošnju za jednu sedmicu validacije.
- [ ] Pogledati `models/model_v1/info.json` probnog treninga: period, hiperparametri, lista ulaza, zemlja, najbolja epoha.
- [ ] Uporediti MAPE modela i naivne prognoze iz „Predaja“.
