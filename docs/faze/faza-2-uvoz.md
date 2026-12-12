# Faza 2 — Uvoz i čišćenje

## Cilj

Implementirati `services/uvoz.py`: uvoz CSV fajlova potrošnje i meteoroloških podataka, čišćenje prema odlukama 2, 3, 10 i 12 i upis satnih vrednosti u bazu, sa dnevnikom uvoza.

## Preduslovi

- Faza 0 je završena (baza, `data_access`, konstante).
- Faza 1 je završena, a korisnik je potvrdio granice za meteo kolone (videti „Predaja“ faze 1).

## Odluke koje važe

2, 3, 5, 10, 12, 21, 26, 29 i odeljak „Nalazi“.

## Fajlovi

Menja: `services/uvoz.py`, `services/konfiguracija.py` (samo `FIZICKE_GRANICE`, prema potvrđenom predlogu iz faze 1).

Pravi: `tests/test_uvoz.py`.

## Zadaci

### Potrošnja

1. `uvezi_potrosnju(conn, izvori)` spaja sve izvore u **jednu seriju** (redom fajlova i redova u fajlu), obradi je i upiše. Za svaki fajl upisuje jedan red u dnevnik; brojevi u dnevniku se odnose na taj fajl.
2. Parsiranje: `MM/DD/YYYY HH:MM:SS`. Oznake koje nisu na punih 5 minuta ostaju i ulaze u sat kome pripadaju (`floor` na sat).
3. Nevažeće 5-minutne vrednosti (odluka 3): prazne, ≤ 0, odstupanje > `PRAG_ODSTUPANJA` od medijane važećih suseda u okolini ±`OKOLINA_TACAKA`, niz od `NIZ_ISTIH_VREDNOSTI` ili više istih vrednosti.
   - **Zamka:** okolinu računati po **redosledu redova u fajlu**, bez ponovnog sortiranja po oznaci. U novembru se oznake `01:00`–`01:55` javljaju dvaput, naizmenično u parovima (odluka 2), pa bi sortiranje (podrazumevano u pandasu nije stabilno) moglo da zameni redove unutar para. Okolina tačaka tog sata zato sadrži oba niza, pre i posle pomeranja; razlika među njima je oko 4 %, ispod `PRAG_ODSTUPANJA`, pa ih pravilo ne proglašava nevažećim.
   - Medijana suseda ne uključuje samu tačku i koristi samo tačke koje nisu prazne ni ≤ 0.
4. Satna vrednost: prosek važećih tačaka sata; sat sa manje od `MIN_TACAKA_PO_SATU` važećih tačaka je nedostajući. Novembarski dupli sat `01:00` time automatski postaje prosek oba bloka (odluka 2).
5. Reindeksirati na pun satni opseg od prvog do poslednjeg dana serije (svaki dan `00:00`–`23:00`). Nedostajući dani (npr. 1–7. 4. 2021) postaju NULL sati.
6. Rupe do `MAKS_RUPA_ZA_INTERPOLACIJU` uzastopnih sati: linearna interpolacija (time se popunjava i martovski sat `02:00`). Duže rupe ostaju NULL.
   - **Zamka:** `pandas.interpolate(limit=6)` popunjava i prvih 6 sati duže rupe. Prvo odrediti dužinu svake rupe, pa interpolirati samo rupe dužine ≤ 6.
   - Rupe na samom početku ili kraju serije ostaju NULL.
7. `fajlovi_potrosnje_iz_foldera(folder)`: rekurzivno svi `*_load.csv`, sortirano po imenu.

### Vreme

8. `uvezi_meteo(conn, izvori)`: svaki fajl je zasebna serija (fajlovi pokrivaju različite godine). Čitati sa `encoding='utf-8-sig'` (BOM).
9. Parsirati oba formata oznaka (ponoć samo kao datum; ostali sati `M/D/YY H:MM`; format ponoći je utvrđen u fazi 1) i **zaokružiti na najbliži sat**.
10. Preskočiti kolone koje nisu u `METEO_KOLONE` (uključujući `IZBACENE_KOLONE`) i navesti ih u `napomena` dnevnika. Fajl sa dodatnom ili popunjenom izbačenom kolonom ne sme da obori uvoz.
11. Vrednosti van `FIZICKE_GRANICE` postaju nedostajuće.
12. Duplikati posle zaokruživanja: numeričke kolone prosek, `winddir` i `conditions` prva vrednost.
13. Reindeksirati na pun satni opseg od prvog do poslednjeg sata fajla. Rupe do 6 sati interpolirati u kolonama koje nisu u `METEO_BEZ_POPUNJAVANJA`; duže ostaju NULL. `winddir`, `conditions`, `windgust`, `solarradiation`, `solarenergy` se nikad ne popunjavaju.

### Zajedničko

14. Upis zamenom (`upisi_potrosnju`, `upisi_meteo`), pa dnevnik uvoza: jedan red po fajlu, sa brojevima tačno po značenju iz ugovora (odeljak 4) i odluke 21. Kod potrošnje se sati serije pripisuju fajlu svog dana. `dnevnik_uvoza(conn)` vraća dnevnik za prikaz.
15. Svi pragovi samo iz `services/konfiguracija.py`.
16. **`pregled_baze(conn)` (odluka 29):** opseg potrošnje (sati sa vrednošću) i opseg meteo podataka (svi redovi), preko `opseg_potrosnje` i `opseg_meteo`.
17. **Neispravan fajl (odluka 26):** pre upisa proveriti sve izvore (zaglavlje, kolone, format vremena). Ako je bilo koji neispravan, baciti `NevazeciZahtev` sa nazivom fajla; u bazu i dnevnik se ne upisuje ništa.

## Kriterijumi prihvatanja

- **Jedinični testovi** na malim veštačkim serijama: svako pravilo iz odluke 3 posebno (skok od 25 %, niz od 6 istih, vrednost 0 i −150, sat sa 5 važećih tačaka), interpolacija rupe od 6 sati i nepopunjavanje rupe od 7 sati, novembarski i martovski dan, oba formata meteo oznaka, zaokruživanje `1:59` → `2:00`, prosek duplikata, preskakanje nepoznate kolone, uvoz dva nesusedna dana preko postojećih podataka ne briše dane između (odluka 33).
- **Test na stvarnim podacima** (marker `spori`, preskače se ako nema `Training/`):
  - uvoz svih fajlova daje 32.112 satnih redova potrošnje (1. 1. 2018 – 30. 8. 2021) i isti broj redova meteo podataka, ako meteo fajl 2021. ide do 30. 8. 23:00 (proveriti);
  - broj NULL sati potrošnje i dužine preostalih rupa su u skladu sa fazom 1 (308 NULL sati pre interpolacije; rupe koje ostaju NULL: 8, 12, 24, 24, 48 i 168 h, ukupno 284 sata);
  - 24–30. 8. 2021. nema NULL sati potrošnje;
  - svaki dan ima tačno 24 sata, uključujući dane promene sata;
  - **ponovni uvoz istih fajlova ne menja broj redova ni vrednosti** (odluka 5).
- Uvoz cele `Training/Load Data` traje razumno (cilj: ispod jednog minuta).

## Van opsega

Popunjavanje meteo podataka za prognozu (odluka 11, faza 5), kalendar i ulazi modela.

## Predaja

*(popunjava agent)*

**Urađeno.** `services/uvoz.py` (svih pet funkcija iz ugovora; potpisi nepromenjeni), `FIZICKE_GRANICE` u `services/konfiguracija.py` prema tabeli odluke 10 (uključujući `humidity` 1 … 100) i `tests/test_uvoz.py` (39 brzih i 5 sporih testova). Testovi: `pytest` 88 prošlo, 2 preskočena (`app.py` i `eksperimenti.py` još ne postoje); `pytest -m spori` 6 prošlo; uz `-W error` nema upozorenja. Uvoz cele `Training/Load Data` traje oko 13 s, a meteo fajlova oko 2 s.

**Nova odluka 37** (pitanje 19, potvrdio korisnik 10. 12. 2026): sati dana za koje ne postoji nijedan fajl potrošnje pripisuju se u dnevniku poslednjem prethodnom fajlu, sa napomenom „uključeni dani bez fajla: …“. Agent provere neka je uzme u obzir uz odluke navedene gore.

- **Brojevi iz dnevnika za ceo trening skup** (1.329 redova potrošnje, 4 reda meteo):

  | Vrsta | Uvezeno | Odbačeno | Popunjeno | Prazno |
  |---|---:|---:|---:|---:|
  | potrošnja | 32.112 sati | 737 tačaka | 24 sata | 284 sata |
  | meteo | 32.112 sati | 77 ćelija | 1.482 ćelije | 62.247 ćelija |

  - Potrošnja, odbačene tačke: 410 praznih + 48 ≤ 0 + 132 skoka (pravilo 20 %) + 147 u nizovima istih vrednosti = 737, isto kao u fazi 1. Popunjeno + prazno = 308 sati pre interpolacije (18 rupa).
  - Meteo, odbačeno: `temp` 42, `humidity` 20, `windspeed` 15 (isto kao u odluci 10). Po fajlu (2018–2021): odbačeno 20 / 26 / 21 / 10, popunjeno 502 / 399 / 333 / 248, prazno 24.085 / 14.431 / 14.517 / 9.214. Prazne ćelije su najvećim delom `windgust` (22.741) i `solarradiation`/`solarenergy` (po 19.167), koje se ne popunjavaju (odluka 10).
  - Napomena kod svakog meteo fajla: „preskočene kolone: precipprob, preciptype, severerisk“. Napomene o danima bez fajla imaju `20180421_load.csv` (22. 4. 2018), `20201024_load.csv` (25. 10. 2020) i `20210331_load.csv` (1–7. 4. 2021; 192 sata, od toga 168 praznih).
- **Rupe koje ostaju NULL** (potrošnja): 13. 2. 2018 03:00 (24 h), 22. 4. 2018 00:00 (24 h), 23. 8. 2018 21:00 (8 h), 30. 11. 2018 16:00 (12 h), 24. 10. 2020 06:00 (48 h), 1. 4. 2021 00:00 (168 h); ukupno 284 sata. 24–30. 8. 2021. nema NULL sati. Svaki od 1.338 dana ima 24 sata u obe tabele; meteo fajl 2021. ide do 30. 8. 23:00 (oznaka `8/30/21 22:59`), pa i meteo ima 32.112 redova.
- **Odstupanja od plana i tumačenja** (nijedno ne menja ugovor):
  - Fajlovi potrošnje se pre spajanja u seriju ređaju hronološki, po prvoj oznaci u fajlu (stabilno); redovi unutar fajla ostaju redom iz fajla. Za uvoz iz foldera to je isto što i redosled imena, a za fajlove izabrane u interfejsu okolina tačke ne zavisi od redosleda izbora (test `test_redosled_izbora_fajlova_ne_menja_rezultat`).
  - Dan se pripisuje prvom fajlu koji ima tačke tog dana. Ako bi dva izvora imala isti dan, drugi dobija red dnevnika sa 0 uvezenih sati i `od`/`do` = NULL (u trening podacima se ne javlja).
  - Nebrojna vrednost u fajlu potrošnje računa se kao prazna (nevažeća tačka), a nebrojna vrednost u meteo koloni kao nevažeća ćelija (`broj_odbacenih`); fajl se zbog nje ne odbija. Odbija se (odluka 26) fajl koji ne može da se pročita kao CSV, nema redova podataka, nema kolone `Time Stamp` i `Load` (potrošnja), odnosno `datetime` i bar jednu kolonu iz `METEO_KOLONE` (meteo), ili ima bar jednu oznaku vremena van očekivanog formata. Prazan izbor fajlova je takođe `NevazeciZahtev`.
  - Meteo oznake: osim formata iz podataka (`MM-DD-YY` za ponoć, `M/D/YY H:MM`) prihvataju se i godina sa četiri cifre i oznake sa sekundama, za slučaj da `weather_test.csv` malo odstupa. Kod duplikata `winddir` i `conditions` dobijaju prvu **nepraznu** vrednost.
  - Napomena o danima bez fajla za jedan dan glasi „uključen dan bez fajla: …“, a za više dana „uključeni dani bez fajla: …“.
- **Napomene za fazu 3:**
  - U meteo kolonama koje model koristi posle uvoza ostaju rupe duže od 6 h: `temp` 2 rupe (24. 3. 2018 16:00, 30 h; 18. 4. 2021 09:00, 12 h), `feelslike` 6, `dew` 3, a `humidity` 18 rupa (207 sati, npr. 1. 1. 2018 07:00, 10 h). Trening ih preskače (odluka 3).
  - `dnevnik_uvoza` vraća tabelu iz `citaj_dnevnik_uvoza` bez preimenovanja kolona; interfejs (faza 6) bira kolone za prikaz.
  - Fixture `generator_csv` piše `:59` samo za sate iz `sati_sa_59`; testovi faze 2 koriste i `range(2, 24, 3)`, kao u stvarnim fajlovima (primedba iz provere faze 0).

## Provera

*(popunjava agent nezavisne provere u novoj sesiji, odluka 22; ne menja kod ni testove)*

*Provereno 10. 12. 2026.* Stvarni podaci su uvezeni preko servisa u novu bazu van projekta, a zatim upoređeni sa **nezavisnim proračunom** iz sirovih CSV fajlova (sopstvena implementacija pravila odluka 3 i 10, petljom, bez koda iz `services/uvoz.py`).

| Kriterijum | Kako je provereno | Ishod |
|---|---|---|
| Jedinični testovi: skok 25 %, niz od 6 istih, 0 i −150, sat sa 5 važećih tačaka | pročitani testovi u `tests/test_uvoz.py` (uz granične: skok 15 %, niz od 5, sat sa 6 tačaka, prazna vrednost); svi prolaze | prolazi |
| Jedinični testovi: rupa 6 h se interpolira, rupa 7 h ostaje NULL | testovi za potrošnju i meteo; proverena i linearnost vrednosti i rupa na početku serije | prolazi |
| Jedinični testovi: novembarski i martovski dan | generator iz faze 0 pravi naizmenične parove `01:MM` (proveren `conftest.py`); test traži 0 odbačenih i prosek oba bloka; mart: sat 02 je prosek 01 i 03 | prolazi |
| Jedinični testovi: oba formata meteo oznaka, `1:59` → `2:00`, prosek duplikata, preskakanje nepoznate kolone | testovi postoje i prolaze; dodatno ručno: meteo fajl sa popunjenim `precipprob`/`preciptype` i kolonom `nova_kolona` uvezen bez greške, napomena ih navodi | prolazi |
| Jedinični test: dva nesusedna dana preko postojećih podataka (odluka 33) | `test_uvoz_dva_nesusedna_dana_ne_brise_dane_izmedju`; ručno i za meteo: fajl samo sa `temp` ne briše `dew`, prazna ćelija ne briše postojeću vrednost | prolazi |
| 32.112 satnih redova potrošnje, 1. 1. 2018 – 30. 8. 2021 | `COUNT(*)` i poređenje sa punim satnim opsegom (nijedan sat ne fali ni ne viška) | prolazi |
| Isto toliko meteo redova; meteo 2021. ide do 30. 8. 23:00 | poslednja oznaka u `weather_2021.csv` je `8/30/21 22:59` → 23:00; baza ima 32.112 redova, pun opseg | prolazi |
| NULL sati u skladu sa fazom 1 (308 pre interpolacije; ostaju 8, 12, 24, 24, 48, 168 h = 284) | nezavisni proračun: 737 nevažećih tačaka (410 + 48 + 132 + 147), 308 NULL sati u 18 rupa (12 kratkih, 24 sata), duge 8, 12, 24, 24, 48, 168; u bazi 284 NULL sata u istim rupama; **sve satne vrednosti i NULL-ovi u bazi jednaki nezavisnom proračunu (najveća razlika 0,0)** | prolazi |
| 24–30. 8. 2021. nema NULL sati | 168 sati, 0 NULL | prolazi |
| Svaki dan tačno 24 sata, i dani promene sata | 1.338 dana × 24 u obe tabele; sedam dana promene sata 2018–2021 imaju 24 sata i glatke vrednosti 00–03 h (npr. 11. 3. 2018: 2.057, 1.969, 1.941, 1.913) | prolazi |
| Ponovni uvoz ne menja broj redova ni vrednosti (odluka 5) | ceo ponovni uvoz potrošnje i meteo, poređenje celih tabela pre i posle (`DataFrame.equals`) | prolazi |
| Uvoz cele `Load Data` ispod jednog minuta | izmereno 13,0 s (meteo 1,2 s) | prolazi |
| Meteo čišćenje (zadaci 9–13) | nezavisni proračun po fajlu i koloni (granice iz tabele odluke 10, prosek/prva vrednost, interpolacija ≤ 6 h osim `METEO_BEZ_POPUNJAVANJA`): isti NULL-ovi u svim kolonama, najveća razlika 9·10⁻¹⁶; odbačeno `temp` 42, `humidity` 20, `windspeed` 15 | prolazi |
| Dnevnik (zadatak 14, odluke 21, 34 i 37) | 1.329 + 4 reda, jedno `vreme_uvoza` po uvozu; zbirovi kao u „Predaja“ (potrošnja 32.112 / 737 / 24 / 284, meteo 32.112 / 77 / 1.482 / 62.247); `broj_odbacenih` po fajlu jednak nezavisnom; za svaki fajl `broj_uvezenih` = `do` − `od` + 1; dani bez fajla pripisani prethodnom fajlu sa napomenom (22. 4. 2018, 25. 10. 2020, 1–7. 4. 2021) | prolazi |
| Neispravan fajl odbija ceo uvoz (zadatak 17, odluka 26) | ručno, preko postojećih podataka: loša oznaka u poslednjem od 6 fajlova potrošnje, pogrešno zaglavlje, meteo fajl kao potrošnja, fajl potrošnje među meteo fajlovima, loša meteo oznaka u drugom fajlu; svaki put `NevazeciZahtev` sa nazivom fajla, a broj redova u `potrosnja`, `meteo` i `dnevnik_uvoza` nepromenjen | prolazi |
| `pregled_baze` (zadatak 16, odluka 29) | posle punog uvoza vraća 2018-01-01 00:00 – 2021-08-30 23:00 za oba opsega | prolazi |
| `fajlovi_potrosnje_iz_foldera` (zadatak 7) | 1.329 fajlova, sortirano po imenu | prolazi |
| Pragovi samo iz `konfiguracija.py` (zadatak 15) | pretraga brojnih literala u `uvoz.py`: nema ugrađenih pragova; `FIZICKE_GRANICE` se poklapa sa tabelom odluke 10 | prolazi |
| Poruke korisniku ijekavske (odluka 30) | pregledane sve poruke `NevazeciZahtev`; nema reči koje se razlikuju po izgovoru | prolazi |

- Svi testovi (`pytest` i `pytest -m spori`): `pytest` 88 prošlo, 2 preskočena (`app.py` i `eksperimenti.py` još ne postoje); `pytest -m spori` 6 prošlo.
- Potpisi iz ugovora nepromenjeni, menjani samo fajlovi faze (`git diff --stat`): u odnosu na `40e6ace` izmenjeni su samo `services/uvoz.py` i `services/konfiguracija.py` (samo `FIZICKE_GRANICE`), a nov je `tests/test_uvoz.py`. Testovi ranijih faza nisu menjani. Pet javnih funkcija ima iste potpise kao u kosturu faze 0 i u ugovoru (odeljak 10).
- Primećeni problemi:
  - *Sitno, ne traži popravku:* meteo oznake se zaokružuju sa `dt.round("h")`, koji izjednačenje rešava ka parnom satu (`1:30` → `2:00`, ali i `2:30` → `2:00`). Oznaka tačno na pola sata u trening podacima ne postoji (odstupanja su `:59`), pa na rezultat ne utiče; vredi znati ako `weather_test.csv` ima takve oznake.
  - Drugih problema nema.

## Ručna provera

*(korisnik lično; posle nje korisnik pravi commit faze)*

- [ ] U bazi pogledati dane promene sata (11. 3. i 4. 11. 2018): po 24 reda i razumne vrednosti u 01:00 i 02:00.
- [ ] Pogledati rupu 1–7. 4. 2021: sati postoje, a `opterecenje` je NULL.
- [ ] Pogledati dnevnik uvoza i zbirne brojeve po vrsti; da li izgledaju razumno u odnosu na fazu 1.
