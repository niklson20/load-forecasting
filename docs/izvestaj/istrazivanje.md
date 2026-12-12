# Može li se dobiti tačnija prognoza od modela `model_v3`?

Istraživanje iz kog je nastao `model_v4` (odluke 44 i 53). Rađeno je posle testa projekta, nad kopijom baze, a pravila su zapisana pre prvog rezultata. Kod je u `istrazivanje/`, rezultati svih treninga u `docs/izvestaj/istrazivanje.csv`, a izveštaji koje kod pravi iz njih u `docs/izvestaj/istrazivanje/`. Kako se brojevi ponavljaju, piše u odeljku 10.

## 1. Sažetak

- **Nađen je bolji model.** Konačni kandidat ima osnovne ulaze, šest novih ulaza i mrežu `[256, 128]`. Novi ulazi su: proseci temperature za 24 h i 72 h unazad, dnevni prosek temperature pre 7 dana, razlika temperature prema pre 7 dana, potrošnja pre 14 dana i prosek potrošnje 4 sedmice unazad. Kandidat je „**potvrđeno bolji**“ po pravilu određenom pre rezultata (uslovi 1, 2 i 3 važe).
- **F0:** 2,71 % prema 5,41 % osnove (**−2,69 p. p.**); bolji kod sva tri seeda.
- **F1–F3:** prosek 2,71 % prema 4,89 % (**−2,18 p. p.**); bolji na sva tri folda (F1 −1,51, F2 −2,71, F3 −2,30 p. p.).
- **Avgust 2021:** 2,64 % prema 5,33 % (−2,69 p. p.); simulacija sedmice 24–30. 8: 3,23 % prema 3,88 %. **Test je ranije viđen; ocena nije nezavisna.**
- Svi kandidati su prošli proveru curenja. Dobitak dolazi od **meteo podataka iz prethodnih sati i dana** (toplotna inercija i promena vremena prema sedmici pomaka). Promene treninga (K10, K11) i relativni cilj (K7) ne pomažu na F0; dropout (K10a) pomaže samo na F1–F3.
- **Rizik:** na Labor Day 2019 (F1, jedan Labor Day u treningu) kandidat precenjuje za oko 11 % (osnova 4,66 %). Na Labor Day 2020. greška je mala (2,56 %). Sedmica odbrane se završava Labor Day-om.
- **Preporuka je bila: menjati projekat**, kao novu verziju modela (`model_v4`; `model_v3` ostaje), uz preinačenje odluke 42 i napomenu da test više nije nezavisna ocena novog modela. Preporuka je prihvaćena (odluka 44), a izmena je urađena u fazi 10 (odeljak 8).

## 2. Postupak

**Polazni model (osnova)** je `models/model_v3` (odluka 41):

- 15 ulaza: kalendar, praznik, polupraznik, `potrosnja_pre_7d`, `temp`, `feelslike`, `dew`, `humidity` i `uvindex`;
- MLP `[128, 64]` sa `relu`, Adam, stopa 0,001, batch 256, gubitak `mape`;
- ulazi skalirani `StandardScaler`-om, izlaz deljen prosekom potrošnje.

Kandidati se porede sa osnovom u sopstvenom okviru (`istrazivanje/`). Okvir pravi iste skupove kao `services.priprema.skup_za_trening`: provereno `assert_frame_equal` na trening i ocena periodima svih foldova i testa, 10 perioda. Okvir ponavlja i rezultate faze 7 (odeljak 3).

**Foldovi.** Jedna validacija od dva meseca je premalo: MAPE po sedmicama šeta od 2,5 do 9 %. Zato se svaki kandidat ocenjuje na četiri vremenska folda. Trening uvek počinje 1. 1. 2018, bez korona-perioda 15. 3 – 31. 5. 2020 (samo kao cilj, odluka 38), i traje do dana pre validacije.

| Fold | Validacija | Trening do | Sati ocene (N od ukupno) | Zašto |
|---|---|---|---|---|
| **F0** (glavni) | 1. 6 – 31. 7. 2021 | 31. 5. 2021 | 1453 od 1464 | isto kao faza 7 |
| **F1** | 1. 8 – 30. 9. 2019 | 31. 7. 2019 | 1442 od 1464 | kraj leta i Labor Day |
| **F2** | 1. 8 – 30. 9. 2020 | 31. 7. 2020 | 1464 od 1464 | kraj leta i Labor Day, posle korone |
| **F3** | 1. 12. 2020 – 31. 1. 2021 | 30. 11. 2020 | 1478 od 1488 | zima i praznici |

U periodima ocene nema rupa u potrošnji ni u pomaku od 168 h. Ispadaju samo sati bez meteo ulaza: 19–20. 7. 2021, 30. 8. i 17. 9. 2019, 1. 1. 2021.

**Seedovi i epohe.** Svaki kandidat se trenira sa seedovima 42, 43 i 44, 50 epoha, sa izborom najbolje epohe po `val_mape` (kao faza 7). Isti seed daje isti rezultat na istom računaru (izmereno, odeljak 3).

**Metrike.**

- MAPE (glavna) i MAE nad ceo fold;
- MAPE po 7-dnevnim prozorima;
- MAPE ansambla, tj. MAPE proseka prognoza tri seeda. To nije isto što i prosek MAPE-a.

**Pravilo „kandidat je bolji“.** Određeno je i zapisano **pre ijednog rezultata kandidata** i ne menja se:

1. Prosečan MAPE (3 seeda) na **F0** manji je od osnove za **bar 0,3 p. p.** (isti prag kao odluka 4).
2. Prosečan MAPE preko **F1, F2, F3** nije veći od osnove, a bolji je na **bar 2 od 3** ta folda.
3. Kandidat je bolji kod **sva tri seeda** na F0 (upareno poređenje po seedu), ili mu je standardna devijacija preko seedova najviše 1,5 puta veća od osnovne.
4. MAPE kandidata i osnove računa se nad **istim skupom sati** u svakom foldu. Ako novi ulaz izbaci neke sate (NaN), popuni ga tako da ne izbacuje sate, ili računaj obe metrike nad presekom i to navedi.

Kandidat koji zadovolji uslove 1–3 je „**potvrđeno bolji**“. Kandidat koji zadovolji samo uslov 1 ili samo uslov 2 je „**obećavajući**“. Kada važe 1 i 2, ali ne i 3, kandidat se vodi kao „obećavajući“ (konzervativno tumačenje).

**Provera curenja.** Scenario odbrane:

- prognoza za 168 sati od trenutka `t0`;
- potrošnja je poznata samo pre `t0`;
- meteo je poznat do `t0 + 167 h`.

Za svaki 7-dnevni prozor F0–F3 (36 prozora) ulazi se prave dva puta: iz punih podataka i iz podataka u kojima je potrošnja od `t0` i meteo posle `t0 + 167 h` postavljen na NaN. Ulazi za sate prozora moraju biti identični. Provera je ispitana u oba smera:

- osnovni ulazi **prolaze**;
- namerno pogrešan ulaz `potrosnja(t − 24 h)` **pada** u svakom prozoru (144 od 168 sati, tj. dani 2–7).

Kandidat koji ne prođe se odbacuje.

**Avgust 2021 (test projekta) je već viđen.** Svaki rezultat na njemu je samo dopunska ocena, nikad nezavisna.

## 3. Ponavljanje osnove

Okvir ponavlja brojeve iz `docs/izvestaj/eksperimenti.csv` **tačno**, na 4 decimale, sa istim najboljim epohama:

| Skup | Seed | faza 7 | okvir | najbolja epoha (faza 7 / okvir) |
|---|---|---|---|---|
| validacija F0 | 42 | 5,2951 | 5,2951 | 33 / 33 |
| validacija F0 | 43 | 5,4262 | 5,4262 | 24 / 24 |
| validacija F0 | 44 | 5,4976 | 5,4976 | 18 / 18 |
| test avgust (24 epohe, bez validacije) | 42 | 5,3375 | 5,3375 | — |
| test avgust | 43 | 4,6136 | 4,6136 | — |
| test avgust | 44 | 6,0524 | 6,0524 | — |

Ponovno pokretanje F0 sa seedom 42 dalo je opet 5,2951 % i epohu 33, pa je rasipanje istog seeda 0.

**Osnova na svim foldovima** (MAPE u %; `docs/izvestaj/istrazivanje/rezultati.md`):

| Fold | seed 42 | seed 43 | seed 44 | prosek | std | ansambl | MAE | najbolje epohe | naivna |
|---|---|---|---|---|---|---|---|---|---|
| F0 | 5,30 | 5,43 | 5,50 | **5,41** | 0,10 | 5,23 | 148,0 | 33, 24, 18 | 17,07 |
| F1 | 3,58 | 3,61 | 4,12 | **3,77** | 0,30 | 3,30 | 102,8 | 42, 27, 41 | 11,96 |
| F2 | 5,71 | 6,81 | 6,42 | **6,31** | 0,56 | 6,15 | 160,1 | 16, 4, 7 | 13,76 |
| F3 | 4,89 | 4,62 | 4,21 | **4,57** | 0,34 | 4,30 | 101,4 | 15, 3, 49 | 5,46 |
| avgust (viđen) | 5,34 | 4,61 | 6,05 | 5,33 | 0,72 | 5,22 | 149,0 | 24 epohe | 11,76 |

Prosek osnove preko F1–F3 je 4,88 %. Osnova je bolja od naivne prognoze na svim foldovima. Na F3 (zima) razlika je najmanja: 4,57 prema 5,46 %.

## 4. Analiza grešaka

Na prognozama osnove, sva tri seeda, F0–F3. Sve tabele su u `docs/izvestaj/istrazivanje/analiza_gresaka.md`, a grafik dnevne pristrasnosti prema Δtemp kod pravi u `istrazivanje/radni/grafici/pristrasnost_dtemp.html`. Greška = prognoza − stvarno.

| Fold | MAPE | pristrasnost | sati sa precenjivanjem |
|---|---|---|---|
| F0 | 5,41 | −0,86 % | 46,2 % |
| F1 | 3,77 | −0,20 % | 47,3 % |
| F2 | 6,31 | +5,79 % | 88,3 % |
| F3 | 4,57 | +4,05 % | 89,5 % |

**Pristrasnost po razlici temperature `temp(t) − temp(t − 168 h)` na F0:**

| Δtemp | < −6 °C | −6…−2 | −2…2 | 2…6 | > 6 °C |
|---|---|---|---|---|---|
| MAPE | 6,42 | 4,98 | 4,19 | 5,30 | 7,24 |
| pristrasnost | +5,85 % | +2,32 % | −0,70 % | −3,30 % | −6,76 % |
| sati | 162 | 354 | 373 | 307 | 257 |

**Zaključci:**

1. **Model ne koriguje „potrošnju pre 7 dana“ za promenu vremena, i greška ide u oba smera.**
   - Na F0 dnevna pristrasnost pada za 0,67 p. p. po °C razlike prema prošloj sedmici (korelacija −0,67). Na F2 pada za 0,30 p. p. (−0,34).
   - Na F1 efekta nema. Na F3 (zima) znak je obrnut, kako se i očekuje kod grejanja.
   - Svih 6 dana F0 među 10 najgorih su potcenjeni topli dani posle hladnije sedmice, od −11,3 do −14,7 %. Na primer, 7. 6. 2021: max 33,1 °C, a pre 7 dana 21,3 °C.
   - Prosek temperature za 72 h unazad najjače je povezan sa greškom (−0,62 na F0).
   - Hipoteza iz faze 4 (precenjivanje posle tople sedmice) je tačna, ali je samo polovina slike.
2. **Na F2 i F3 model precenjuje nivo.**
   - Prognoza je u proseku 1,025 i 1,064 puta pomak od 168 h, a stvarna potrošnja 0,971 i 1,023 puta.
   - Greška raste sa odnosom „potrošnja pre 7 / pre 14 dana“ (korelacija 0,17–0,44 u svim foldovima): šum jedne sedmice prelazi u prognozu.
3. **Praznici:**
   - 4–5. 7. 2021. je precenjen za oko 8,2 %, a dan posle za 6,0 %. 11. 7, 7 dana posle praznika, potcenjen je za 4,3 %, jer je pomak praznično nizak.
   - Labor Day 2019. i 2020. je dobar (MAPE 4,66 i 1,82 %).
   - Mogući dobitak je mali: praznici su 2,3 % sati, a sa okolnim danima 9,7 %.
4. **Rasipanje po seedu je veliko, a izbor najbolje epohe nestabilan.**
   - Najbolje epohe na F3 su 15, 3 i 49.
   - Ansambl tri seeda je bolji od proseka MAPE-a na svakom foldu, za 0,11–0,47 p. p.
5. **Sat dana i dan u sedmici nisu izvor greške** (F0: 4,97–5,77 % po satu).

**Predlog redosleda kandidata** (na osnovu analize, pre pokretanja kandidata):

| Redosled | Kandidati | Na osnovu |
|---|---|---|
| 1 | K1 (meteo pre 7 dana; prvo razlika temperature) | zaključak 1 |
| 2 | K2 (toplotna inercija, prosek 72 h) | zaključak 1 |
| 3 | K7 (relativni cilj) | zaključak 2 |
| 4 | K4 (više sedmica unazad) | zaključci 2 i 3 |
| 5 | K8 (ansambl) | zaključak 4 |
| 6 | K11 (težine) | zaključak 2 |
| 7 | K10 (regularizacija i učenje) | zaključak 4 |
| 8 | K6 (praznici) | zaključak 3 |
| 9 | K3, K5 | slabija veza |
| 10 | K9 | na kraju |

## 5. Tabela svih kandidata

Svaki kandidat je **jedna promena** u odnosu na osnovu i pokrenut je na F0–F3 × 3 seeda (42, 43, 44), sa 50 epoha i izborom najbolje epohe po `val_mape`. Kandidati su pokretani približno redom iz predloga u odeljku 4, u dva paralelna toka (spisak serija je u odeljku 10).

**Provera curenja.** Pre treninga svaki kandidat je prošao proveru na 36 prozora F0–F3 (`docs/izvestaj/istrazivanje/curenje.csv`, 23 od 23 „prošao“, uključujući konačnog kandidata). Najbolji kandidati (K1d, K2, K4b, K4c i konačni) provereni su i na 550 početaka: svaki dan F0–F3 i avgusta, u ponoć i u 13:00 (`provere.py --curenje <kandidat> --svi-dani`). Svi su prošli. Nijedan novi ulaz ne izbacuje sat: N je u svakom foldu isti kao kod osnove (uslov 4).

**Ponovljivost.** Osnova (F0, seed 42) ponovljena uz paralelno opterećenje daje opet 5,2951 % i epohu 33. Varijante mreže ponovljene pod drugim imenom daju identične brojeve (razlika 0,0).

MAPE u %, prosek 3 seeda; Δ = kandidat − osnova u p. p. (negativno = bolje). Trajanje je zbir 12 treninga. Tabela je iz `docs/izvestaj/istrazivanje/tabele_izvestaja.md`.

| Kandidat | Promena | F0 (± std) | Δ F0 | F1 | Δ | F2 | Δ | F3 | Δ | prosek F1–F3 (Δ) | ansambl F0 | status | trajanje |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| *osnova* | model_v3 | 5,41 ± 0,10 | — | 3,77 | — | 6,31 | — | 4,57 | — | 4,89 | 5,23 | — | 2,9 min |
| K1 | `temp(t − 168 h)` | 5,01 ± 0,18 | −0,40 | 3,71 | −0,06 | 5,58 | −0,74 | 4,37 | −0,21 | 4,55 (−0,33) | 4,83 | potvrđeno bolji | 3,3 min |
| K1b | `temp(t) − temp(t − 168 h)` | 5,06 ± 0,14 | −0,34 | 3,74 | −0,03 | 5,32 | −0,99 | 4,04 | −0,53 | 4,37 (−0,52) | 4,89 | potvrđeno bolji | 3,8 min |
| K1c | K1 i `feelslike(t − 168 h)` | 4,93 ± 0,21 | −0,48 | 3,85 | +0,08 | 5,24 | −1,08 | 4,23 | −0,34 | 4,44 (−0,45) | 4,80 | potvrđeno bolji | 3,7 min |
| K1d | dnevni prosek temp. dana `datum(t) − 7` | 4,96 ± 0,29 | −0,45 | 3,68 | −0,09 | 5,56 | −0,76 | 3,75 | −0,82 | 4,33 (−0,56) | 4,74 | potvrđeno bolji | 3,3 min |
| K2 (24 h i 72 h) | `temp_sr_24h`, `temp_sr_72h` | **3,79 ± 0,10** | **−1,62** | 2,23 | −1,54 | 5,51 | −0,81 | 3,73 | −0,85 | 3,82 (−1,06) | 3,52 | potvrđeno bolji | 3,1 min |
| K2 (72 h) | `temp_sr_72h` | 4,00 ± 0,16 | −1,40 | 2,57 | −1,20 | 5,10 | −1,22 | 4,50 | −0,08 | 4,05 (−0,83) | 3,68 | potvrđeno bolji | 3,4 min |
| K2b | max i min temp. dana sata `t` | 5,41 ± 0,22 | +0,00 | 3,31 | −0,46 | 6,55 | +0,23 | 4,18 | −0,39 | 4,68 (−0,21) | 5,22 | obećavajući | 4,2 min |
| K3 | `cdh18`, `hdh18` | 5,46 ± 0,16 | +0,05 | 3,77 | +0,00 | 5,88 | −0,43 | 4,46 | −0,12 | 4,70 (−0,18) | 5,26 | obećavajući | 3,0 min |
| K3b | `cdh21`, `hdh18` | 5,43 ± 0,22 | +0,03 | 3,80 | +0,03 | 5,90 | −0,41 | 4,42 | −0,16 | 4,71 (−0,18) | 5,21 | obećavajući | 2,6 min |
| K4a | `potrosnja_pre_14d` | 5,10 ± 0,12 | −0,31 | 4,04 | +0,27 | 5,75 | −0,57 | 3,88 | −0,69 | 4,55 (−0,33) | 4,88 | potvrđeno bolji | 3,9 min |
| K4b | `prosek_4_sedmice` | 4,94 ± 0,21 | −0,47 | 3,80 | +0,03 | 5,82 | −0,49 | 4,02 | −0,55 | 4,55 (−0,34) | 4,74 | potvrđeno bolji | 3,9 min |
| K4c | K4a i K4b | 4,68 ± 0,27 | −0,73 | 4,27 | +0,50 | 5,69 | −0,63 | 3,89 | −0,68 | 4,62 (−0,27) | 4,41 | potvrđeno bolji | 3,9 min |
| K5 | prosek i max potrošnje dana `datum(t) − 7` | 5,19 ± 0,34 | −0,22 | 3,99 | +0,22 | 5,78 | −0,54 | 4,17 | −0,40 | 4,65 (−0,24) | 4,95 | obećavajući | 2,4 min |
| K6 | praznik pre 7 dana, dan pre/posle praznika | 5,70 ± 0,32 | +0,29 | 3,98 | +0,21 | 6,05 | −0,27 | 5,22 | +0,64 | 5,08 (+0,19) | 5,58 | odbačen | 4,1 min |
| K7 | cilj `y / potrosnja_pre_7d` | 5,47 ± 0,17 | +0,06 | 4,18 | +0,41 | 6,24 | −0,08 | 4,02 | −0,55 | 4,81 (−0,07) | 5,26 | obećavajući | 3,9 min |
| K10a | dropout 0,1 | 5,44 ± 0,21 | +0,03 | 3,19 | −0,58 | 4,05 | −2,26 | 2,60 | −1,98 | 3,28 (−1,61) | 5,27 | obećavajući | 4,2 min |
| K10b | L2 1e-5 | 5,44 ± 0,03 | +0,04 | 3,85 | +0,08 | 6,10 | −0,21 | 4,50 | −0,08 | 4,82 (−0,07) | 5,24 | obećavajući | 3,8 min |
| K10b | L2 1e-4 | 5,34 ± 0,10 | −0,07 | 3,83 | +0,06 | 6,17 | −0,14 | 4,13 | −0,45 | 4,71 (−0,18) | 5,11 | obećavajući | 3,9 min |
| K10c | `ReduceLROnPlateau` | 5,57 ± 0,15 | +0,17 | 3,97 | +0,20 | 6,44 | +0,12 | 4,67 | +0,10 | 5,03 (+0,14) | 5,25 | odbačen | 3,5 min |
| K10d | stopa 0,0005, 100 epoha* | 5,44 ± 0,13 | +0,04 | 4,01 | +0,24 | 6,53 | +0,22 | 3,86 | −0,71 | 4,80 (−0,08) | 5,33 | odbačen | 6,6 min |
| K10e | batch 512 | 5,28 ± 0,16 | −0,13 | 4,09 | +0,32 | 6,56 | +0,24 | 4,55 | −0,03 | 5,06 (+0,18) | 5,13 | odbačen | 2,9 min |
| K11 | poslednjih 12 meseci ×2 | 5,38 ± 0,06 | −0,02 | 3,83 | +0,06 | 5,84 | −0,47 | 4,32 | −0,26 | 4,66 (−0,22) | 5,20 | obećavajući | 3,8 min |
| **konačni** | odeljak 7 | **2,71 ± 0,02** | **−2,69** | 2,26 | −1,51 | 3,60 | −2,71 | 2,27 | −2,30 | **2,71 (−2,18)** | 2,39 | **potvrđeno bolji** | 2,9 min |

\* K10d je poređen i sa osnovom treniranom 100 epoha (`osnova_e100`: F0 5,41, F1–F3 4,78): i tada je „odbačen“.

Imena u `istrazivanje.csv`: K1 = `K1_temp_pre_7d`, K1b = `K1b_razlika_temp_7d`, K1c = `K1c_temp_feels_pre_7d`, K1d = `K1d_temp_dan_pre_7d`, K2 (24 h i 72 h) = `K2_temp_sr_24h_72h`, K2 (72 h) = `K2_temp_sr_72h`, K2b = `K2b_temp_max_min_dan`, K3 = `K3_stepen_sati_18`, K3b = `K3b_stepen_sati_21`, K4a–c = `K4a_pre_14d`, `K4b_prosek_4_sedmice`, `K4c_pre_14d_i_prosek`, K5 = `K5_dan_pre_7d`, K6 = `K6_praznici_okolina`, K7 = `K7_relativni`, K10a–e = `K10a_dropout`, `K10b_l2_1e-5`, `K10b_l2_1e-4`, `K10c_smanji_stopu`, `K10d_lr0005_e100`, `K10e_b512`, K11 = `K11_tezine`, konačni = `M_S05_256_128_b256`.

**K8: ansambl seedova** (`docs/izvestaj/istrazivanje/ansambli.md`). Ansambl nije jedan model, pa se ne ocenjuje pravilom po seedu. Poredi se samo sa ansamblom osnove sa istim brojem modela.

| Fold | osnova: pojedinačno / ansambl 3 / ansambl 5 | K2 (24 h i 72 h): pojedinačno / ansambl 3 / ansambl 5 | konačni: pojedinačno / ansambl 3 |
|---|---|---|---|
| F0 | 5,41 / 5,23 / 5,29 | 3,79 / 3,52 / 3,55 | 2,71 / 2,39 |
| F1 | 3,77 / 3,30 / 3,24 | 2,23 / 1,81 / 1,79 | 2,26 / 1,96 |
| F2 | 6,31 / 6,15 / 5,88 | 5,51 / 5,38 / 5,37 | 3,60 / 3,38 |
| F3 | 4,57 / 4,30 / 4,32 | 3,73 / 3,51 / 3,54 | 2,27 / 1,99 |

- Ansambl 3 modela je bolji od pojedinačnih za 0,2–0,5 p. p. na svakom foldu.
- Ansambl 5 modela ne donosi skoro ništa preko ansambla 3 (F0 čak 5,29 prema 5,23). Bolji je samo na F2 osnove (5,88 prema 6,15).
- Smanjenje varijanse je manje od dobitka novih ulaza: ansambl osnove 5,23 prema pojedinačnom K2 3,79 na F0.

**K6 i dani oko praznika** (`docs/izvestaj/istrazivanje/dani_praznika.md`, MAPE dana, prosek 3 seeda):

| Dan | osnova | K6 | K4c | konačni |
|---|---|---|---|---|
| 5. 7. 2021 (*observed*) | 8,16 | 6,63 | 8,23 | 3,37 |
| 12. 7. 2021 (7 dana posle) | 1,89 | 6,22 | 2,58 | 4,92 |
| Labor Day 2. 9. 2019 (F1) | 4,66 | 7,39 | 16,61 | **10,74** |
| 9. 9. 2019 (7 dana posle) | 3,94 | 7,21 | 3,20 | 2,67 |
| Labor Day 7. 9. 2020 (F2) | 1,82 | 2,76 | 2,75 | 2,56 |
| 14. 9. 2020 (7 dana posle) | 6,03 | 3,19 | 4,27 | 1,73 |

- K6 ne pomaže ni na 5. 7. ni na Labor Day, a dan 7 dana posle praznika je kod njega lošiji (12. 7: 6,22 prema 1,89).
- Ulazi K4 jako greše na Labor Day 2019. Konačni kandidat tada precenjuje za 8,9 / 12,1 / 11,2 % (seedovi 42–44); osnova ima −4,6 / −0,3 / +6,8 %. Trening F1 ima samo jedan Labor Day (2018). Trening F2 ima dva, i tada je greška mala (−2,9 / −2,1 / +2,3 %). Vrednosti po seedu su u istom fajlu, odeljak „Labor Day po seedu“.

**K9 nije pokrenut.** K9 (svežiji nivo potrošnje: prosek poslednjeg celog dana pre početka prognoze i dan horizonta 1–7) bio je predviđen samo ako grupe A–D (meteo, potrošnja, kalendar, cilj i trening) ne daju jasan rezultat, a dale su ga (K2 −1,62 p. p. na F0). K9 bi tražio proširenje okvira: dodatni ulaz u `ulazi.REGISTAR` ne zna početak prognoze `t0`, a K9 zavisi od njega.

**Gradient boosting** kao dopunska referenca nije pokretan; zadatak traži neuronsku mrežu, a za poređenje je dovoljna naivna prognoza.

### Spajanje

Pohlepno spajanje (`istrazivanje/spajanje.py`, tok u `docs/izvestaj/istrazivanje/spajanje.md`):

- delovi su svi „potvrđeno bolji“ i „obećavajući“ kandidati (18), poređani po proseku F0–F3;
- početak je najbolji deo, K2 (24 h i 72 h), sa prosekom F0–F3 3,81;
- dodatak se zadržava ako prosek F0–F3 padne za bar 0,1 p. p. i F0 se ne pogorša.

| Korak | Dodato | F0 | F1 | F2 | F3 | F0–F3 | Δ prema trenutnom | odluka |
|---|---|---|---|---|---|---|---|---|
| 0 | K2 (24 h i 72 h) | 3,79 | 2,23 | 5,51 | 3,73 | 3,81 | — | početak |
| 1 | K10a dropout | 3,81 | 1,90 | 3,24 | 2,33 | 2,82 | −1,00 | odbačen (F0 +0,02) |
| — | K2 (72 h) | | | | | | | preskočen (već u spoju) |
| 2 | K1d | 3,33 | 2,25 | 4,84 | 3,84 | 3,57 | −0,25 | **zadržan** |
| 3 | K1b | 3,24 | 2,28 | 4,50 | 3,34 | 3,34 | −0,23 | **zadržan** |
| 4 | K1c | 3,23 | 2,30 | 4,47 | 3,69 | 3,42 | +0,08 | odbačen |
| 5 | K4c | 2,83 | 2,58 | 4,48 | 3,06 | 3,24 | −0,10 | **zadržan** |
| — | K4b, K4a | | | | | | | preskočeni (već u spoju) |
| 6 | K1 | 2,79 | 2,59 | 4,77 | 3,09 | 3,31 | +0,08 | odbačen |
| 7 | K5 | 2,78 | 2,61 | 4,57 | 3,02 | 3,24 | +0,01 | odbačen |
| 8 | K11 | 2,93 | 2,44 | 4,49 | 2,94 | 3,20 | −0,04 | odbačen |
| 9 | K2b | 2,73 | 2,66 | 4,39 | 3,34 | 3,28 | +0,04 | odbačen |
| 10 | K10b L2 1e-4 | 2,86 | 2,56 | 4,55 | 3,09 | 3,27 | +0,03 | odbačen |
| 11 | K3b | 2,94 | 2,58 | 4,40 | 2,76 | 3,17 | −0,07 | odbačen |
| 12 | K3 | 2,80 | 2,61 | 4,67 | 2,77 | 3,21 | −0,02 | odbačen |
| 13 | K10b L2 1e-5 | 2,84 | 2,52 | 4,34 | 3,07 | 3,19 | −0,04 | odbačen |
| 14 | K7 | 3,19 | 2,62 | 4,48 | 2,76 | 3,26 | +0,03 | odbačen |

Spoj posle dodavanja: K2 (24 h i 72 h) + K1d + K1b + K4c, F0 2,83, F0–F3 3,24. Zatim izbor mreže na tom spoju:

| Mreža | batch | F0 | F1 | F2 | F3 | F0–F3 | Δ prema spoju | pravilo |
|---|---|---|---|---|---|---|---|---|
| [128, 64] | 256 | 2,83 | 2,58 | 4,48 | 3,06 | 3,24 | — | spoj |
| [128, 64] | 512 | 2,88 | 2,88 | 4,39 | 2,71 | 3,22 | −0,02 | ne |
| [128, 64, 32] | 256 | 2,77 | 2,40 | 4,43 | 2,74 | 3,09 | −0,15 | da |
| [128, 64, 32] | 512 | 2,73 | 2,59 | 5,09 | 2,93 | 3,34 | +0,10 | ne |
| **[256, 128]** | **256** | **2,71** | **2,26** | **3,60** | **2,27** | **2,71** | **−0,53** | **da, najbolja** |
| [256, 128] | 512 | 2,88 | 2,36 | 3,59 | 2,44 | 2,82 | −0,42 | ne (F0 gori) |

Konačni kandidat i dalje zadovoljava pravilo prema osnovi: uslovi 1, 2 i 3 važe, status „potvrđeno bolji“.

## 6. MAPE po 7-dnevnim prozorima

Prosek 3 seeda, MAPE u % (`docs/izvestaj/istrazivanje/tabele_izvestaja.md`). Najbolja 3 kandidata po F0 su K2 (24 h i 72 h), K2 (72 h) i K4c.

**F0** (početak prozora):

| Model | 1. 6. | 8. 6. | 15. 6. | 22. 6. | 29. 6. | 6. 7. | 13. 7. | 20. 7. | 27. 7. |
|---|---|---|---|---|---|---|---|---|---|
| osnova | 7,00 | 8,46 | 5,08 | 2,99 | 8,73 | 4,73 | 4,77 | 2,95 | 3,16 |
| K2 (24 h i 72 h) | 5,68 | 5,68 | 4,17 | 2,29 | 4,42 | 3,83 | 2,72 | 2,68 | 2,07 |
| K2 (72 h) | 5,62 | 5,54 | 4,84 | 2,76 | 4,84 | 3,33 | 3,24 | 3,14 | 2,10 |
| K4c | 4,68 | 7,03 | 3,32 | 2,84 | 7,46 | 4,94 | 5,07 | 2,89 | 3,42 |
| **konačni** | **3,39** | **3,38** | **2,44** | 3,15 | **2,63** | **3,52** | **1,76** | **1,81** | **2,09** |

Konačni je bolji od osnove u 8 od 9 prozora; lošiji je samo u prozoru od 22. 6. (3,15 prema 2,99). Najveći dobitak je u prozorima sa naglom promenom vremena (8. 6: 8,46 → 3,38; 29. 6: 8,73 → 2,63), koje je analiza grešaka označila kao glavni izvor greške.

**Avgust 2021** (postupak odluke 40). **Test je ranije viđen; ocena nije nezavisna.** Ostali kandidati nisu ocenjivani na avgustu; dopunska ocena (odeljak 7) radi se samo za osnovu i konačnog kandidata.

| Model | 1. 8. | 8. 8. | 15. 8. | 22. 8. | 29–30. 8. |
|---|---|---|---|---|---|
| osnova | 6,46 | 3,50 | 6,13 | 4,50 | 7,95 |
| konačni | 2,60 | 2,65 | 2,07 | 2,94 | 3,72 |

## 7. Konačni kandidat

Ime u `istrazivanje.csv`: `M_S05_256_128_b256`. Sačuvan model: `istrazivanje/radni/modeli/kandidat_K2_K1d_K1b_K4c_256_128/` (pravi ga `sacuvaj.py`; radni folder nije u gitu).

**Ulazi (21), ovim redom:**

1. osnovnih 15, isti kao `model_v3`: `sat_sin, sat_cos, dan_sin, dan_cos, mesec_sin, mesec_cos, vikend, praznik, polupraznik, potrosnja_pre_7d, temp, feelslike, dew, humidity, uvindex`;
2. novih 6:

| Ulaz | Definicija | Dostupnost u trenutku `t0` |
|---|---|---|
| `temp_sr_24h` | prosek `temp` u satima `[t − 23 h, t]` | meteo do `t` (prošli sati iz baze, sati horizonta iz meteo fajla) |
| `temp_sr_72h` | prosek `temp` u satima `[t − 71 h, t]` | isto |
| `temp_dan_pre_7d` | prosek `temp` kalendarskog dana `datum(t) − 7` | prošlost |
| `razlika_temp_7d` | `temp(t) − temp(t − 168 h)` | meteo u `t` i pre 168 h |
| `potrosnja_pre_14d` | potrošnja u `t − 336 h`; ako je nema, `t − 504 h`, `t − 672 h`, pa `t − 168 h` (odluka 11) | samo potrošnja `< t0` |
| `prosek_4_sedmice` | prosek potrošnje u `t − 168, −336, −504, −672 h`; nedostajuće se izostavljaju | samo potrošnja `< t0` |

- Rupe u meteo podacima se pre računanja popunjavaju linearnom interpolacijom unutar podataka (`meteo_popunjen` u `istrazivanje/ulazi.py`), kao pri prognozi u projektu (odluka 11).
- Svi novi ulazi prolaze proveru curenja na 550 početaka prognoze (odeljak 5).

**Hiperparametri:**

- MLP `Dense(256, relu) → Dense(128, relu) → Dense(1)`;
- Adam, stopa 0,001, batch 256, gubitak `mape`, `shuffle=True`;
- bez dropouta i L2; cilj je `y`;
- skaliranje kao u projektu: `StandardScaler` za ulaze, izlaz podeljen prosekom;
- trening od 1. 1. 2018, bez korona-perioda (samo kao cilj);
- za finalni trening **18 epoha**: medijana najboljih epoha 15, 18 i 29 na F0.

**Rezultati na foldovima** (MAPE u %; `docs/izvestaj/istrazivanje/rezultati.md`):

| Fold | seed 42 | seed 43 | seed 44 | prosek | std | ansambl | MAE | N od ukupno | najbolje epohe | osnova (prosek) |
|---|---|---|---|---|---|---|---|---|---|---|
| F0 | 2,73 | 2,72 | 2,69 | **2,71** | 0,02 | 2,39 | 74,2 | 1453 od 1464 | 15, 18, 29 | 5,41 |
| F1 | 2,17 | 2,32 | 2,29 | **2,26** | 0,08 | 1,96 | 62,1 | 1442 od 1464 | 46, 46, 38 | 3,77 |
| F2 | 4,40 | 3,19 | 3,20 | **3,60** | 0,70 | 3,38 | 91,8 | 1464 od 1464 | 34, 13, 27 | 6,31 |
| F3 | 2,45 | 2,26 | 2,09 | **2,27** | 0,18 | 1,99 | 50,5 | 1478 od 1488 | 43, 14, 18 | 4,57 |

Osnova na F0 ima MAE 148,0, a konačni 74,2.

**Dopunska ocena (pokrenuta jednom, posle izbora kandidata).** **Test je ranije viđen; ocena nije nezavisna.**

*Avgust 2021* (odluka 40: trening do 31. 7. 2021. bez validacije; epohe = medijana na F0, za osnovu 24, za kandidata 18; seedovi 42–44; prognoza za 1–30. 8. 2021, N = 720 od 720):

| Model | seed 42 | seed 43 | seed 44 | prosek | MAE | ansambl |
|---|---|---|---|---|---|---|
| osnova | 5,34 | 4,61 | 6,05 | 5,33 | 149,0 | 5,22 |
| konačni | 2,08 | 2,93 | 2,91 | **2,64** | 73,7 | **2,47** |

MAPE po prozorima je u odeljku 6. **Test je ranije viđen; ocena nije nezavisna.**

*Simulacija stvarne 7-dnevne prognoze za 24–30. 8. 2021* (`istrazivanje/simulacija.py`; redovi `SIM` u `istrazivanje.csv`):

- svi podaci se odsecaju u `t0` = 24. 8. 2021. 00:00: potrošnja je poznata do 23. 8. 23:00, meteo za horizont je iz baze;
- trening se radi od 1. 1. 2018. do 23. 8. 2021, bez validacije (29.144 primera, kao simulacija faze 8);
- ulazi horizonta se prave iz odsečenih podataka.

| Model | seed 42 | seed 43 | seed 44 | prosek | MAE | ansambl |
|---|---|---|---|---|---|---|
| osnova (24 epohe) | 4,61 | 3,79 | 3,26 | 3,88 | 115,2 | 3,73 |
| konačni (18 epoha) | 2,72 | 3,13 | 3,84 | **3,23** | 97,0 | **3,12** |

- **Kontrola:** osnova sa seedom 42 daje 4,6050 % i MAE 136,1, po danima 5,49 / 4,80 / 4,85 / 3,67 / 2,11 / 4,87 / 6,45 %. To je tačno rezultat simulacije faze 8 projekta.
- Po danima, za konačni sa seedom 42: 1,34 / 2,46 / 3,19 / 2,06 / 4,31 / 4,66 / 1,02 %.
- Na ovoj sedmici dobitak je manji nego na foldovima (−0,65 p. p. u proseku). Sa seedom 44 kandidat je lošiji od osnove (3,84 prema 3,26). Sedmica ima malo promena vremena, pa je osnova tu već dobra.

**Test je ranije viđen; ocena nije nezavisna.**

**Čuvanje konačnog kandidata:** model je istreniran postupkom finalnog modela i sačuvan u `istrazivanje/radni/modeli/kandidat_K2_K1d_K1b_K4c_256_128/`:

- trening od 1. 1. 2018. do 30. 8. 2021, bez korona-perioda i bez validacije;
- 18 epoha, seed 42, 29.312 primera (isto kao `model_v3`);
- fajlovi `model.keras`, `scaler.joblib` i `info.json`, istog oblika kao `model_v3`, plus `novi_ulazi` sa definicijama i `dodatne_opcije_treninga`.

Aplikacija ga u ovom obliku ne koristi; isti model je u fazi 10 istreniran kroz karticu „Trening“ kao `models/model_v4` (odeljak 8). Težine sačuvanog kandidata su bit po bit iste kao težine `model_v4`, a parametri skaliranja (`mean_`, `scale_`) se razlikuju najviše 2·10⁻¹⁵, zbog redosleda sabiranja pri računanju proseka temperature. Delilac izlaza je isti (2.442,59).

## 8. Izmena projekta

Izmena je urađena u fazi 10 (`docs/faze/faza-10-poboljsanje-modela.md`), posle odluke 44: novi ulazi su u `services/priprema.py` (definicije u ugovoru, odeljak 8, odluka 49), prognoza ih dobija iz istorije potrošnje i temperature, sat sa praznim dodatnim ulazom se u treningu preskače (odluka 50), a prognoza čija meteo istorija počinje pre uvezenog perioda se ne pokreće (odluka 51). `model_v4` je istreniran kroz karticu „Trening“; `model_v3` je ostao.

## 9. Pretpostavke, greške okvira i odluke

**Pretpostavke (rešene konzervativno, bez pitanja):**

1. **Varijante kandidata:**
   - K2 je pokrenut kao par `temp_sr_24h` + `temp_sr_72h` i posebno kao `temp_sr_72h`, jer je u analizi grešaka 72 h imao najjaču vezu sa greškom;
   - K3b koristi `cdh21` uz `hdh18` (prag 21 °C samo za hlađenje);
   - K4c je spoj K4a i K4b.
2. **Popunjavanje novih ulaza:**
   - `potrosnja_pre_14d` bez vrednosti uzima 21 dan, 28 dana, pa 7 dana (redosled odluke 11);
   - `prosek_4_sedmice` izostavlja nedostajuće sedmice;
   - meteo rupe se interpoliraju kao u prognozi projekta.
3. **Početak spajanja** je deo sa najmanjim prosekom F0–F3 (K2, 3,81). K10a ima skoro isti prosek (3,82), ali na F0 nije bolji od osnove.
4. **Delovi koji se preskaču pri spajanju:**
   - delovi čiji su ulazi već u spoju (K2 72 h, K4a, K4b);
   - delovi koji menjaju opciju koju spoj već menja (nije se desilo, jer nijedna opcija nije zadržana).
5. **Izbor mreže:** od varijanti koje ispunjavaju pravilo spajanja bira se ona sa najmanjim prosekom F0–F3.
6. **K10d** je poređen i sa osnovom od 100 epoha (`osnova_e100`).
7. **Paralelni tokovi:** kandidati su pokretani u dva paralelna toka. Ponovljivost je proverena: isti seed daje isti rezultat i uz paralelno opterećenje.

**Greške u okviru nađene i ispravljene tokom rada** (dopuna odeljka 2):

1. **Seedovi 45 i 46 su menjali proseke.** Posle dodavanja seedova za K8, `ocena.po_foldu` je uprosečavao svih 5 seedova. To je u prvom pokušaju spajanja promenilo prosek osnove (5,50 umesto 5,41) i izbacilo K10b i K7 sa spiska delova.
   - Ispravka: `po_foldu` i medijana epoha sada uzimaju samo seedove 42–44.
   - Spajanje je ponovljeno; tok prvog pokušaja nije deo projekta.
   - Konačni spoj i mreža su isti u oba pokušaja.
   - U `istrazivanje.csv` su ostali redovi prvog pokušaja: `S10_K3b_stepen_sati_21`, `S11_K3_stepen_sati_18` i `M_128_64_*`, `M_128_64_32_*`, `M_256_128_*`. Oni su identični odgovarajućim redovima drugog pokušaja. Njihovi spojevi su i dalje u `istrazivanje/spajanje.json`, da bi se redovi mogli ponoviti.
2. **Simulacija osnove sa 26 epoha.** Ista greška je prvu simulaciju osnove pokrenula sa 26 umesto 24 epohe (red `osnova`, fold `SIM`).
   - Ispravljeno pokretanjem `osnova_sim_e24` sa 24 epohe; u izveštaju su samo ti brojevi.
   - Ovo nije biranje: osnova je fiksna, a simulacija ne utiče na izbor kandidata.

**Odluke korisnika o nalazima** (plan rada, odluke 44–48):

1. **Menjati projekat** (odluka 44): da, kao nova verzija `model_v4`, uz zadržan `model_v3`. Odluka 42 je preinačena. U izveštaju projekta se navodi da test (avgust) za novi model nije nezavisan; nezavisna ocena ostaje 5,33 % za `model_v3`, a 2,64 % je dopunska ocena.
2. **Labor Day** (odluka 45): rizik se prihvata, jer finalni model ima tri Labor Day-a u treningu, a sa dva (F2) greška je mala (2,6 %). Ulaz „praznik pre 7/14 dana“ se ne proba; rizik za 6. 9. 2021. se navodi u izveštaju projekta.
3. **Dropout** (odluka 46): ne dodaje se. Pravilo spajanja se ne menja posle rezultata, a dropout na konačnom modelu se ne proba.
4. **Ansambl** (odluka 47): ne uvodi se; `model_v4` je jedan model, kao i ranije verzije. U izveštaju projekta se navodi kao moguće poboljšanje.
5. **Meteo podaci u oceni** (odluka 48): sve ocene koriste izmerene meteo podatke za sate prognoze, i pretpostavlja se da ih sadrži i `weather_test.csv`. Brojevi važe pod tim uslovom; osetljivost na grešku vremenske prognoze se ne ispituje.

## 10. Kako ponoviti

Sve komande se pokreću iz korena projekta. Istraživanje radi nad kopijom baze projekta u `istrazivanje/radni/data/` (pravi se pri prvom pokretanju, a ako se razlikuje od `data/potrosnja.db`, skript se prekida) i piše samo u `istrazivanje/radni/`, `istrazivanje/spajanje.json` i `docs/izvestaj/` (odluka 59).

**Pun redosled istraživanja** (oko 2 h računanja na CPU sa 8 jezgara):

```
# 1. provere okvira
.venv\Scripts\python istrazivanje\provere.py

# 2. osnova (F0–F3 × 3 seeda; avgust po odluci 40; ponovljivost)
.venv\Scripts\python istrazivanje\pokreni.py osnova
.venv\Scripts\python istrazivanje\pokreni.py osnova --avgust
.venv\Scripts\python istrazivanje\pokreni.py osnova --foldovi F0 --seedovi 42 --kao osnova_ponovo
.venv\Scripts\python istrazivanje\sazetak.py
.venv\Scripts\python istrazivanje\analiza_gresaka.py

# 3. kandidati (provera curenja + F0–F3 × 3 seeda + sažetak), dva toka
.venv\Scripts\python istrazivanje\serija.py K1b_razlika_temp_7d K1_temp_pre_7d K1d_temp_dan_pre_7d K1c_temp_feels_pre_7d K2_temp_sr_72h K2_temp_sr_24h_72h K2b_temp_max_min_dan K7_relativni K4b_prosek_4_sedmice K4a_pre_14d K4c_pre_14d_i_prosek
.venv\Scripts\python istrazivanje\pokreni.py osnova --foldovi F0 --seedovi 42 --kao osnova_paralelno
.venv\Scripts\python istrazivanje\serija.py K11_tezine K10c_smanji_stopu K10d_lr0005_e100
.venv\Scripts\python istrazivanje\pokreni.py osnova --epohe 100 --kao osnova_e100
.venv\Scripts\python istrazivanje\serija.py K10a_dropout K10b_l2_1e-5 K10b_l2_1e-4 K10e_b512 K6_praznici_okolina K3_stepen_sati_18 K3b_stepen_sati_21 K5_dan_pre_7d

# 4. K8: dodatni seedovi
.venv\Scripts\python istrazivanje\pokreni.py osnova --seedovi 45,46
.venv\Scripts\python istrazivanje\pokreni.py K2_temp_sr_24h_72h --seedovi 45,46

# 5. spajanje i izbor mreže (piše istrazivanje/spajanje.json i spajanje.md)
.venv\Scripts\python istrazivanje\spajanje.py
.venv\Scripts\python istrazivanje\provere.py --curenje M_S05_256_128_b256
.venv\Scripts\python istrazivanje\provere.py --curenje M_S05_256_128_b256 --svi-dani

# 6. dopunska ocena (jednom): avgust i simulacija 24–30. 8. 2021
.venv\Scripts\python istrazivanje\pokreni.py osnova --avgust
.venv\Scripts\python istrazivanje\pokreni.py M_S05_256_128_b256 --avgust
.venv\Scripts\python istrazivanje\simulacija.py osnova --epohe 24 --kao osnova_sim_e24
.venv\Scripts\python istrazivanje\simulacija.py M_S05_256_128_b256

# 7. čuvanje konačnog kandidata (u istrazivanje/radni/modeli/, nikad u models/)
.venv\Scripts\python istrazivanje\sacuvaj.py M_S05_256_128_b256 --naziv K2_K1d_K1b_K4c_256_128

# 8. izveštaji u docs/izvestaj/istrazivanje/
.venv\Scripts\python istrazivanje\sazetak.py
.venv\Scripts\python istrazivanje\ansambli.py osnova K2_temp_sr_24h_72h M_S05_256_128_b256
.venv\Scripts\python istrazivanje\tabele_izvestaja.py --prozori osnova,K2_temp_sr_24h_72h,K2_temp_sr_72h,K4c_pre_14d_i_prosek,M_S05_256_128_b256
.venv\Scripts\python istrazivanje\dani_praznika.py osnova K6_praznici_okolina K4c_pre_14d_i_prosek M_S05_256_128_b256
```

- Kombinacije koje već postoje u CSV-u rezultata se preskaču, pa ponovno pokretanje dopunjuje samo ono što nedostaje. Uz pun `istrazivanje.csv` korak 8, kao i `spajanje.py` i `serija.py`, samo ponovo prave izveštaje, bez treninga. `analiza_gresaka.py` i izveštaji iz koraka 8 čitaju prognoze po satu iz `istrazivanje/radni/prognoze/`; prave ih `pokreni.py` i `simulacija.py`.
- Isti seed na istom računaru daje isti rezultat.
- Za ponavljanje od nule: CSV rezultata zadati promenljivom `ISTRAZIVANJE_CSV` (ispod) ili obrisati, a obrisati i `istrazivanje/spajanje.json`.

**Provera ponovljivosti bez izmene `istrazivanje.csv`.** Promenljiva okruženja `ISTRAZIVANJE_CSV` zadaje drugi CSV rezultata, samo unutar `istrazivanje/radni/`; prognoze po satu tada idu u `<ime>_prognoze/` pored njega. Pošto je taj CSV prazan, broj epoha za avgust i simulaciju se zadaje (`--epohe 18`, medijana na F0). U PowerShellu:

```
$env:ISTRAZIVANJE_CSV = "istrazivanje\radni\provera.csv"
.venv\Scripts\python istrazivanje\pokreni.py osnova --foldovi F0 --seedovi 42
.venv\Scripts\python istrazivanje\pokreni.py M_S05_256_128_b256 --foldovi F0 --seedovi 42
.venv\Scripts\python istrazivanje\pokreni.py M_S05_256_128_b256 --avgust --seedovi 42 --epohe 18
.venv\Scripts\python istrazivanje\simulacija.py M_S05_256_128_b256 --seedovi 42 --epohe 18
Remove-Item Env:ISTRAZIVANJE_CSV
```

Očekivano (isto kao u `istrazivanje.csv`): osnova F0 5,2951 %, epoha 33; konačni F0 2,7271 %, epoha 15; avgust 2,0754 %; simulacija 2,7195 %, MAE 79,759. U `cmd` se promenljiva zadaje sa `set ISTRAZIVANJE_CSV=istrazivanje\radni\provera.csv`.
