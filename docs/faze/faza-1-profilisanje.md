# Faza 1 — Profilisanje podataka

## Cilj

Ponoviti u kodu sva prebrojavanja iz odeljka „Nalazi prvog pregleda podataka“, dopuniti ih proverom svih meteoroloških kolona i predložiti fizičke granice za kolone za koje one još nisu određene (odluke 3 i 10).

## Preduslovi

- Postoje `Training/Load Data` i `Training/Weather Data`.
- Faza 0 nije uslov; ova faza ne koristi `services/` ni bazu. Ako `.venv` još nema pandas, instalirati samo `pandas` i `numpy`.

## Odluke koje važe

Odeljak „Nalazi“ i odluke 1, 2, 3, 10, 14, 16 u planu.

## Fajlovi

Pravi: `alati/profilisanje.py`, `docs/izvestaj/profilisanje.md`.

Ne menja ništa drugo. Posebno ne menja `services/konfiguracija.py`; granice upisuje faza 2 posle potvrde korisnika.

## Zadaci

1. `alati/profilisanje.py` čita sirove CSV fajlove i ispisuje rezultate u `docs/izvestaj/profilisanje.md` (tabele u Markdown-u). Pokreće se sa `.venv\Scripts\python alati/profilisanje.py`.
2. **Potrošnja:** broj fajlova i opseg datuma; nedostajući dani; redova po fajlu (min, max, dani promene sata); oznake koje nisu na punih 5 minuta; ponovljene oznake; prazne vrednosti; vrednosti ≤ 0; percentili 0,1 i 99,9; broj vrednosti < 500 i > 6.000; maksimum; poređenje aprila i maja 2019. i 2020. radnim danom.
3. **Pravila iz odluke 3 na sirovim podacima:** koliko 5-minutnih tačaka hvata pravilo 20 % od medijane suseda, koliko pravilo niza od 6 istih vrednosti, koliko sati ima manje od 6 važećih tačaka, broj i dužine rupa u satnoj seriji pre interpolacije. Plan očekuje 290 sati u 14 rupa; svako odstupanje objasniti.
4. **Vreme:** za svaki fajl broj redova, svi formati vremenskih oznaka (posebno ponoć zapisana samo kao datum: proveriti da li je `MM-DD-YY` ili `DD-MM-YY`, na datumima gde je dan > 12), oznake koje nisu na pun sat, duplikati posle zaokruživanja.
5. **Sve meteorološke kolone:** popunjenost po godini; min, max, percentili 0,1 i 99,9; lažne vrednosti (šifre kao `-99.9`, `999`, `55555537.2`); vrednosti van očekivanog fizičkog opsega. Za `solarradiation` i `solarenergy` i popunjenost po satu dana (nalaz iz odluke 16).
6. **Predlog granica** za `dew`, `precip`, `snow`, `snowdepth`, `windspeed`, `windgust`, `winddir`, `sealevelpressure`, `cloudcover`, `visibility`, `solarradiation`, `solarenergy`, `uvindex`: za svaku kolonu granica, jedinica i koliko bi vrednosti granica proglasila nevažećim. Granice se zasnivaju na fizici i jedinicama, ne samo na percentilima (odluka 10).
7. **Praznici (za odluke 1 i 14):** ponoviti odnos proseka 07–10 h i 03–05 h za radne dane, nedelje i svaki američki praznik u podacima.

## Kriterijumi prihvatanja

- Skript radi od početka do kraja bez ručnih koraka i daje isti izveštaj pri ponovnom pokretanju.
- Svaki broj iz „Nalaza“ u planu je ili potvrđen ili je navedena nova vrednost i razlog razlike.
- Predlog granica je u izveštaju u jednoj tabeli.

## Van opsega

Upis u bazu, čišćenje podataka za aplikaciju, izmene plana. Ako se nalazi razlikuju od plana, agent ih navodi u „Predaja“, a korisnik odlučuje da li se plan menja.

## Predaja

*(popunjava agent)*

**Urađeno.** `alati/profilisanje.py` čita sirove CSV fajlove (bez `services/` i baze) i piše [docs/izvestaj/profilisanje.md](../izvestaj/profilisanje.md); radi oko 25 s. Dva uzastopna pokretanja daju bajt po bajt isti fajl (provereno sa `cmp`), a pokretanje sa `-W error` ne daje nijedno upozorenje. Brojevi iz plana nisu upisani u skript, jer je repozitorijum javan (odluka 23); poređenje je samo ovde. Testovi: `pytest` 49 prošlo, 2 preskočena; `pytest -m spori` 1 prošao (faza 1 ne dodaje testove, jer ih „Fajlovi“ ne navode).

Odnos iz odluka 1 i 14 („07–10 h prema 03–05 h“) računat je kao prosek sati 07, 08, 09 prema proseku sati 03, 04 (intervali [07:00, 10:00) i [03:00, 05:00)). Od četiri proverena tumačenja (sa satom 10 ili bez njega, sa satom 05 ili bez njega) ovo se najbolje slaže sa planom: radni dan 1,30, nedelja 1,09, Thanksgiving i Labor Day 1,11–1,15. Ostala daju radni dan 1,29–1,32, nedelju 1,09–1,12 i ove praznike do 1,18.

- **Brojevi koji se razlikuju od plana.** Svi brojevi iz „Nalaza“ i brojevi iz odluka koje se oslanjaju na podatke upoređeni su sa izveštajem (u zagradi je odeljak izveštaja).

  | Tvrdnja u planu | Plan | Izmereno | Ishod |
  |---|---|---|---|
  | Fajlovi, period, zaglavlje (1.1) | 1.329; 1. 1. 2018 – 30. 8. 2021; `Time Stamp,Load` | isto | potvrđeno |
  | Redova po danu (1.2) | oko 288 | medijana 290 (288 tačaka na mreži + oznake van mreže) | potvrđeno |
  | Format oznake (1.1) | `MM/DD/YYYY HH:MM:SS` | 0 oznaka drugačijeg formata | potvrđeno |
  | Nedostajući dani (1.1) | 9: 22. 4. 2018, 25. 10. 2020, 1–7. 4. 2021 | isto | potvrđeno |
  | Najkraći i najduži dan (1.2) | 40 (13. 2. 2018), 332 (2. 7. 2019); 75, 220, 198 | 39, 331; 74, 219, 197 | **razlika od 1:** plan je brojao linije fajla sa zaglavljem; dani su isti |
  | Dani promene sata (1.3) | mart 276–282, novembar 301–305 redova | mart 273–281, novembar 300–304 redova podataka (sa zaglavljem 274–282 i 301–305) | **razlika:** isto brojanje sa zaglavljem; uz to 2020. ima 273 reda, ispod donje granice iz plana |
  | Datumi promene sata (1.3) | SAD; 25. 3. i 28. 10. 2018. obični dani; u martu nema sata 02, u novembru sat 01 dvaput | isto (287 i 286 redova; 0 redova sa sat 02; 12 parova `01:MM` jedan do drugog) | potvrđeno |
  | Oznake van 5 minuta (1.4) | oko 6.000 | 6.029 | potvrđeno |
  | Ponovljene oznake (1.4) | 116 | 116 (36 u novembarskom satu 01, 80 tačnih kopija prethodnog reda) | potvrđeno |
  | Prazne vrednosti (1.5) | 410 | 410 | potvrđeno |
  | Vrednosti ≤ 0 (1.5) | 48; „0, 1 i −150“ | 48: 0 (21), −5 (10), −150 (17) | **broj potvrđen, vrednosti ne:** nema 1 među ≤ 0, a postoji −5. Vrednost 1 se javlja 12 puta i ulazi u 60 vrednosti < 500 |
  | Percentili i medijana (1.5) | oko 1.500–4.400; oko 2.350 | 1.526,8–4.399,8; 2.355,3 | potvrđeno |
  | < 500, > 6.000, maksimum (1.5) | 60, 88, 14.498,9 | 60, 88, 14.498,9 (10. 8. 2020 11:55) | potvrđeno |
  | Korona, radni dan (1.6) | oko 20 % niže; april 1.967 prema 2.426 | samo za sate 08–17: april 1.966 prema 2.426 (−18,9 %), maj −20,6 %. Za ceo dan: april 1.861 prema 2.181 (−14,7 %), maj −16,9 % | **potvrđeno uz pojašnjenje:** plan je poredio dnevne sate 08–17, ne ceo dan. Jutarnji odnos pada sa 1,37 na 1,16–1,18 (nema jutarnjeg skoka), potvrđeno |
  | Nivo od druge polovine 2020. (1.6) | 5–8 % niži nego 2018–2019 | mesečno: jul–dec 2020. od −5,4 do −10,8 %; jan–avg 2021. od −0,5 do −11,3 % (većina −7 do −11 %) | **razlika:** pad je 5–11 %, a mesečni prosek zavisi i od temperature (jun 2021. −0,5 %, jul 2021. −11,3 %) |
  | Meteo fajlovi (3.1) | 4 fajla, 21 kolona, BOM, 2021. do 30. 8. | isto; poslednja oznaka `8/30/21 22:59` → 30. 8. 2021 23:00; zbir satnih opsega 32.112 | potvrđeno |
  | Redova po meteo fajlu (3.1) | 8.744–8.779 | 8.744, 8.753, 8.779 (2021: 5.800 za 8 meseci) | potvrđeno |
  | Formati oznaka (3.2, 3.3) | ponoć samo datum, ostalo `M/D/YY H:MM` | isto; ponoć je `MM-DD-YY` | potvrđeno |
  | Oznake van punog sata (3.4) | oko 2.900 godišnje | 2.914–2.926 (2021: 1.935); sve su `:59`, u satima 02, 05, 08 … 23 | potvrđeno |
  | Duplikati po godini (3.5) | 5–9 | 5, 8, 9, 6 | potvrđeno |
  | Prazne kolone (4.1) | `precipprob`, `preciptype`, `severerisk`: 0 od 32.076 | 0 od 32.076 | potvrđeno |
  | Solarne kolone, `windgust` (4.1) | 2018. prazno, kasnije oko 45 % prazno; `windgust` oko 30 % | 2018. 0 %, kasnije 54,1–59,2 % popunjeno; `windgust` 28,4–30,3 % | potvrđeno |
  | Lažne vrednosti `temp` (4.3) | šest šifri, oko 10–13 godišnje | iste šifre; 10, 13, 13 (2021: 6); `−1` je stvarna vrednost | potvrđeno |
  | Prazne vrednosti `temp` (4.3) | 40–60 godišnje | 63, 48, 47 (2021: 39) | **mala razlika:** 2018. ima 63 |
  | `humidity` van 0–100 (4.3) | 13 | 13 (−1 ×4, 150 ×6, 999 ×3) | potvrđeno; **novo:** još 7 nula, sve izolovani skokovi (predlog izmene granice) |
  | Opseg realnih temperatura (4.3) | oko −13 do 28 °C | od −16,4 do 36,6 °C (percentili 0,1 i 99,9: −14,2 i 35,8) | **razlika:** plan je potcenio opseg; zaključak o kontinentalnoj klimi ostaje |
  | Odluka 1: odnos radni dan / nedelja (6.1) | oko 1,30 / 1,10 | 1,309 / 1,095 (bez korona-perioda) | potvrđeno |
  | Odluka 1: američki, srpski i kanadski praznici (6.2–6.4) | SAD 1,10–1,15; Srbija 1,30–1,41; Kanada kao radni dani | SAD 1,09–1,15; Srbija pojedinačni dani 1,23–1,41, prosek po prazniku 1,31–1,39, kao susedni radni dani; Ontario kao susedni radni dani | potvrđeno (sitne razlike u krajevima opsega) |
  | Odluka 3: odstupanje od suseda (2.1) | 99,9 % < 2 %; 180 od 182 grešaka > 30 % | 99,92 %; 182 neprazne tačke (sa ≤ 0) > 15 %, od toga 180 > 30 % | potvrđeno (182 uključuje 48 tačaka ≤ 0) |
  | Odluka 3: šta pravilo hvata (2.1) | svih 88 > 6.000 i 60 < 500; 34 skoka u normalnom opsegu | 88 od 88; 12 od 12 pozitivnih < 500 (ostalih 48 su ≤ 0); **32** skoka | **razlika 34 → 32:** 34 se dobija pri pragu 15 %; pri pragu 20 % iz odluke 3 ih je 32. Pravilom 20 % odbačene su 132 tačke, sve sa odstupanjem > 99 % |
  | Odluka 3: nizovi istih vrednosti (2.2) | 7; najduži oko 6 h (11. 1. 2019) | 7, 147 tačaka; najduži 71 tačka, 5,3 h, 11. 1. 2019 | potvrđeno |
  | Odluka 3: sati sa < 6 važećih tačaka (2.4) | 7 | **18** | **razlika:** 7 sati ima manje od 6 redova u fajlu (to je broj iz plana); još 11 sati gubi tačke zbog pravila 20 % i niza (6 od njih 11–12. 1. 2019) |
  | Odluka 3: rupe pre interpolacije (2.5) | 290 sati u 14 rupa; duže rupe 7, 11, 23, 24, 46, 168 h | **308 sati u 18 rupa**: 12 kratkih (24 sata) i 6 dužih: 8, 12, 24, 24, 48, 168 h (284 sata) | **razlika:** plan nije primenio prag od 6 tačaka ni pravila 20 % i niza. Bez njih se dobija tačno 290 sati i iste dužine, ali u 13 rupa. Sa pravilima: 4 duže rupe su duže za 1–2 sata (krajnji sati sa 2–5 tačaka), a nastaje i rupa od 6 sati 11–12. 1. 2019 (niz istih vrednosti), koja se interpolira |
  | Odluka 3: poslednja sedmica (2.5) | 24–30. 8. 2021. bez rupa | 0 nedostajućih sati | potvrđeno |
  | Odluka 3: meteo duplikati i zaokruživanje (3.5) | kopije ili novembarski sat 01 (do 0,4 °C); bez sudara | 25 kopija, 3 novembarska sata 01 (0,3 i 0,4 °C; 2020. jedan red bez `temp`); 0 sudara | potvrđeno |
  | Odluka 3: nagli padovi temperature (4.6) | 7 padova > 8 °C, letnje večeri | 7 padova, maj–septembar, 15–21 h; porasta > 8 °C nema | potvrđeno |
  | Odluka 3: rupe u temperaturi (4.6) | 302 sata; 249 rupa od 1 h + 2, 5, 12, 30 h | 302 sata u 255 rupa: 249 × 1 h, 3 × 2 h, 5, 12 i 30 h | potvrđeno (rupa od 2 h ima tri) |
  | Odluka 5: fajl sadrži samo svoj dan (1.1) | svih 1.329 | 0 redova sa tuđim datumom | potvrđeno |
  | Odluka 14: grupe praznika (6.3) | praznik 1,06–1,15; polupraznik 1,17–1,25; običan 1,21–1,32 | 1,06–1,15; 1,17–1,25; 1,21–1,33 | potvrđeno (Veterans Day 12. 11. 2018: 1,33) |
  | Odluka 16: popunjenost (4.1) | prvi red 98–100 % svake godine | sve ≥ 98,1 %, osim `sealevelpressure` 2021: 97,6 % | **mala razlika** |
  | Odluka 16: solarne kolone noću (4.4) | 00–05 h i 22–23 h 0 %, danju 99 %; tada `uvindex` 0 | 00–04 h i 22–23 h 0 %, 05 h 1,7 %, 08–16 h 99,4–99,6 %; kad su prazne, `uvindex` je uvek 0 | potvrđeno |
  | Odluka 21: broj satnih redova | 32.112 = 1.338 × 24 | isto, i za potrošnju i za meteo | potvrđeno |

- **Novi nalazi** (nisu u planu):
  - **Epizoda snega 9–10. 2. 2020 (4.5).** `snow` je 10,49 cm/h u 24 uzastopna sata, što je 252 cm za dan, više od američkog rekorda (oko 193 cm), pri +0,5 … +6,1 °C. `snowdepth` raste do 251,99 cm i zatim opada istim korakom. Gotovo sigurno greška; granice je ne hvataju. Odluka (pitanje 17): uvoz je ne dira.
  - **`snow` je dnevni zbir raspoređen po satima (4.5).** Vrednost je ista od 09 (ili 10) h do 08 h sledećeg dana, a `snowdepth` u tim satima raste za isti iznos. Jedinica je i dalje cm za sat.
  - **`humidity` = 0 (4.3):** 7 izolovanih nula (najmanja stvarna vrednost je 8,12 %). Granica 0–100 iz odluke 3 ih ne hvata; predlog izmene je 1–100.
  - **`windgust` (4.5):** najmanja vrednost je 25,9 km/h; udar se upisuje samo kad ga ima.
  - **`cloudcover` 65, `sealevelpressure` 999, `winddir` 65, `temp`/`feelslike`/`dew` −1** su stvarne vrednosti, a ne šifre: bliske su susednim satima (4.3).
  - **Za fazu 2:** 198 od 6.029 oznaka van mreže pripalo bi drugom satu kad bi se zaokružile na 5 minuta umesto `floor` na sat (1.4). Faza 2 koristi `floor`, što odgovara odluci 12; samo napomena.
  - **Za fazu 2 (problem u drugoj fazi):** kriterijum prihvatanja faze 2 i odluka 3 navode duže rupe 7, 11, 23, 24, 46 i 168 h i „290 sati u 14 rupa“. Uz sva pravila iz odluke 3 dobija se 8, 12, 24, 24, 48 i 168 h (308 sati u 18 rupa). Spori test faze 2 napisan prema planu ne bi prošao. Rešeno (pitanje 18): brojevi su ispravljeni u odluci 3 i u kriterijumu faze 2.
- **Predlog granica:** [odeljak 5 izveštaja](../izvestaj/profilisanje.md#5-predlog-fizičkih-granica-odluka-10); ukratko:

  | Kolona | Min | Max | Jedinica | Nevažećih u trening podacima |
  |---|---:|---:|---|---:|
  | `dew` | −40 | 45 | °C | 0 |
  | `precip` | 0 | 305 | mm za sat | 0 |
  | `snow` | 0 | 30 | cm za sat | 0 |
  | `snowdepth` | 0 | 500 | cm | 0 |
  | `windspeed` | 0 | 250 | km/h | 15 (sve −1) |
  | `windgust` | 0 | 410 | km/h | 0 |
  | `winddir` | 0 | 360 | ° | 0 |
  | `sealevelpressure` | 870 | 1.085 | hPa | 0 |
  | `cloudcover` | 0 | 100 | % | 0 |
  | `visibility` | 0 | 300 | km | 0 |
  | `solarradiation` | 0 | 1.400 | W/m² | 0 |
  | `solarenergy` | 0 | 5 | MJ/m² za sat | 0 |
  | `uvindex` | 0 | 15 | indeks | 0 |
  | `humidity` (predlog izmene odluke 3) | 1 | 100 | % | 20 (umesto 13; dodatnih 7 nula) |

  U trening podacima, osim `temp` i `humidity`, šifre ima samo u `windspeed` (−1). Ostale granice ne odbacuju nijednu vrednost, ali odbacuju šifre (999, 55555537,2, −99,9, −1) ako se pojave u `weather_test.csv`.
- **Format ponoći u meteo fajlovima:** `MM-DD-YY` (npr. `01-13-18`). U 809 oznaka ponoći drugi broj je veći od 12, što isključuje `DD-MM-YY`, a prvi broj nikad nije veći od 12. Datum ponoći je uvek isti kao datum sledećeg reda.
- **Odluka korisnika o granicama** (upisuje se u plan, odluka 10, pre faze 2): *10. 12. 2026: predlog prihvaćen u celini, uključujući `humidity` 1 … 100. Upisano u odluke 3 i 10 (pitanje 16) i u tabelu konstanti ugovora (odeljak 7). Faza 2 prepisuje granice u `FIZICKE_GRANICE`.* Pitanje 17 (epizoda snega) rešeno istog dana: uvoz je ne dira, upisano u odluku 10. Pitanje 18 rešeno istog dana: pravila ostaju ista, a brojevi iz tabele iznad ispravljeni su u „Nalazima“, odlukama 1, 3, 14 i 16 i u kriterijumu prihvatanja faze 2. Kolona „Plan“ u tabeli iznad prikazuje stanje pre ispravke.

## Provera

*(popunjava agent nezavisne provere u novoj sesiji, odluka 22; ne menja kod ni testove)*

*Provera 10. 12. 2026, nova sesija; kod i testovi nisu menjani.*

| Kriterijum | Kako je provereno | Ishod |
|---|---|---|
| Skript radi od početka do kraja bez ručnih koraka | `.venv\Scripts\python -W error alati/profilisanje.py --izlaz <scratchpad>` (izlaz van `docs/`, da se izveštaj faze ne dira): izlazni kod 0, nijedno upozorenje, oko 17 s | prolazi |
| Isti izveštaj pri ponovnom pokretanju | dva pokretanja u scratchpad i postojeći `docs/izvestaj/profilisanje.md`: isti SHA-256 sva tri fajla | prolazi |
| Svaki broj iz „Nalaza“ potvrđen ili data nova vrednost sa razlogom | sopstveni skript (ne uvozi `alati/profilisanje.py`) nad `Training/` ponovo je izračunao: 1.329 fajlova, 1. 1. 2018 – 30. 8. 2021, jedno zaglavlje, 9 nedostajućih dana, 0 redova sa tuđim datumom; redova po fajlu 39 (13. 2. 2018) – 331 (2. 7. 2019), 74/219/197; mart 273–281, novembar 300–304, sat 02 u martu 0, EU datumi obični; 6.029 oznaka van 5 min; 116 ponovljenih; 410 praznih; 48 ≤ 0 (0 ×21, −5 ×10, −150 ×17); 60 < 500 (12 puta 1); 88 > 6.000; maksimum 14.498,9; percentili 1.526,8 / 2.355,3 / 4.399,8; korona april 08–17 h 2.426 → 1.966 (−18,9 %), ceo dan −14,7 %, maj −20,6 / −16,9 %; meteo 8.744 / 8.753 / 8.779 / 5.800 redova, 21 kolona, BOM, ponoć `MM-DD-YY` (drugi broj > 12 u 809 oznaka, prvi nikad), oznake van punog sata 2.914 / 2.915 / 2.926 / 1.935, duplikati 5 / 8 / 9 / 6, tri prazne kolone 0 od 32.076, popunjenost solarnih kolona 0 / 54,5 / 54,1 / 59,2 %, `windgust` 28,4–30,3 %, `sealevelpressure` 2021. 97,6 %, `temp` prazno 63 / 48 / 47 / 39 i van granica 10 / 13 / 13 / 6, opseg realnih −16,4 … 36,6 °C. Sve se slaže sa izveštajem i sa ispravljenim „Nalazima“, osim jedne oznake (problem 1 ispod) | prolazi, uz napomenu 1 |
| Brojevi iz odluka koje se oslanjaju na podatke (Predaja, tabela) | isti skript: pravilo 20 % odbacuje 132 tačke, od toga 32 u opsegu 500–6.000, 88 od 88 > 6.000, 12 od 12 u (0, 500); 99,92 % tačaka < 2 %; 182 neprazne tačke > 15 %, 180 > 30 %; pri pragu 15 % 134 / 34; 7 nizova, 147 tačaka, najduži 71; 18 sati sa < 6 važećih (7 sa < 6 redova); **308 sati u 18 rupa**, 12 kratkih (24 sata), duže 8, 12, 24, 24, 48, 168 h; 24–30. 8. 2021. bez rupa; odnos radni dan 1,309, nedelja 1,095 (bez korone); Labor Day 1,11–1,14, Thanksgiving 1,14–1,15; rupe u `temp` 302 sata u 255 (249 × 1, 3 × 2, 5, 12, 30 h), 7 padova > 8 °C, 0 porasta; granice odbacuju `temp` 42, `humidity` 20 (od toga 7 nula, najmanja pozitivna 8,12), `windspeed` 15 (−1), ostalo 0; solarne kolone po satu (00–04 i 22–23 h 0 %, 05 h 1,7 %, 08–16 h 99,4–99,6 %), `uvindex` = 0 kad su prazne u 100 % | prolazi |
| Predlog granica u izveštaju u jednoj tabeli | odeljak 5 izveštaja: jedna tabela sa svih 13 kolona iz zadatka 6 (granica, jedinica, broj nevažećih, po godini, obrazloženje), uz odlučene granice i predlog izmene za `humidity`; vrednosti iste kao u odluci 10 i u ugovoru (odeljak 7, `FIZICKE_GRANICE`) | prolazi |
| Zadaci 2–7 pokriveni | izveštaj ima odeljke 1 (potrošnja), 2 (pravila odluke 3), 3 (meteo oznake, ponoć, duplikati), 4 (sve meteo kolone, šifre, solarne kolone po satu), 5 (granice), 6 (praznici, uključujući Srbiju i Ontario) | prolazi |
| Faza ne koristi `services/` ni bazu | `alati/profilisanje.py` uvozi samo standardnu biblioteku, `holidays`, `numpy`, `pandas`; pragovi su lokalne konstante, iste kao u `services/konfiguracija.py` (0,20; 6; 6; 6) | prolazi |

- Svi testovi (`pytest` i `pytest -m spori`): `pytest` 49 prošlo, 2 preskočena (`test_slojevi.py`: `app.py` i `eksperimenti.py` još ne postoje, očekivano); `pytest -m spori` 1 prošao. Faza 1 ne dodaje testove, jer ih „Fajlovi“ ne navode.
- Potpisi iz ugovora nepromenjeni, menjani samo fajlovi faze (`git diff --stat`): `git diff --stat HEAD` je prazan (nijedan praćen fajl nije menjan, dakle ni `services/`, `data_access/` ni `tests/`); `git status` pokazuje samo novi `alati/profilisanje.py`. `docs/` je u `.gitignore`, pa se izmene u `docs/` ne vide u gitu; izmene plana i ugovora navedene u „Predaja“ su upis odluka koje je korisnik potvrdio (pitanja 16–18), a tabela granica u ugovoru (odeljak 7) i u odluci 10 je ista kao u izveštaju.
- Primećeni problemi:
  1. **Pogrešna oznaka percentila temperature (plan, „Nalazi“, i tabela u „Predaja“).** Plan piše „Opseg realnih temperatura (… 0,1. i 99,9. percentil −14,2 i 35,8 °C)“. To su percentili **svih nepraznih ćelija** `temp`, uključujući šifre (izveštaj, odeljak 4.2, to ispravno navodi). Percentili samo realnih vrednosti (u granicama −40 … 45 °C, 31.837 vrednosti) su **−13,3 i 34,4 °C**. Min i max (−16,4 i 36,6) su tačni. Predlog: u „Nalazima“ ispraviti na „0,1. i 99,9. percentil −13,3 i 34,4 °C“; odlučuje korisnik. Na kod i odluke ne utiče. *Rešeno 10. 12. 2026: korisnik je potvrdio, ispravljeno u „Nalazima“.*
  2. **Izveštaj posle odluke o `humidity` više nije usklađen sa planom.** U skriptu je `ODLUCENE_GRANICE["humidity"] = (0, 100)` sa oznakom „odlučeno“, a 1 … 100 kao „predlog izmene“; odeljak 4.3 zato broji 13 vrednosti `humidity` van granica „odluke 3“, a odluka 3 sada kaže 1 … 100 (20 vrednosti). Izveštaj tačno opisuje stanje u trenutku predloga, ali ponovno pokretanje i dalje daje staro stanje. Nije uslov prihvatanja; ako korisnik želi da se uskladi, to je mala izmena u novoj sesiji implementacije (granica 1 … 100 kao odlučena, red „predlog izmene“ izbaciti).
  3. Sitno: „Predaja“ navodi oko 25 s rada, ovde je izmereno oko 17 s (zavisi od računara).

## Ručna provera

*(korisnik lično; posle nje korisnik pravi commit faze)*

- [ ] Pročitati `docs/izvestaj/profilisanje.md` i uporediti glavne brojeve sa odeljkom „Nalazi“ u planu.
- [ ] Pregledati predlog fizičkih granica i odlučiti o njemu (upisuje se u odluku 10).
