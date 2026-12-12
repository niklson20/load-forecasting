# Satna prognoza potrošnje električne energije neuronskom mrežom

*Izveštaj uz projektni zadatak iz predmeta ISIS (2026), 12. 12. 2026.*

## Sažetak

Aplikacija uvozi sirove podatke o potrošnji i vremenu, čisti ih i upisuje u SQLite bazu na satnom nivou, trenira višeslojni perceptron (MLP) i pravi satnu prognozu za 1–7 dana. Prognoza se upisuje u bazu, izvozi u CSV i prikazuje tabelom i grafikom. Arhitektura je višeslojna: interfejs, servisni sloj, sloj za pristup bazi i baza.

Model je razvijan u dva koraka. Prvi finalni model, `model_v3`, izabran je eksperimentima i ocenjen na testu. Analiza njegovih grešaka pokazala je da model ne zna koliko se vreme promenilo od sedmice iz koje uzima potrošnju. Zato je napravljen `model_v4`, sa šest dodatnih ulaza iz prethodnih sati i dana. On je model za odbranu.

| Stavka | Vrednost | Izvor |
|---|---|---|
| Model za odbranu | **`model_v4`** („v4 — 2018 — 30.8.2021“) | [M] |
| Trening finalnog modela | 1. 1. 2018 – 30. 8. 2021, bez korona-perioda; 29.312 satnih primera; 21 ulaz; slojevi 256 i 128; 18 epoha; seed 42 | [M] |
| MAPE na validaciji (1. 6 – 31. 7. 2021) | **2,71 %** (`model_v3`: 5,41 %; naivna prognoza 17,07 %) | [I], [E] |
| MAPE na tri dodatna perioda validacije (F1–F3) | 2,71 % (`model_v3`: 4,89 %) | [I] |
| MAPE na testu (1–30. 8. 2021) | `model_v3`: **5,33 %**, nezavisna ocena; `model_v4`: 2,64 %, dopunska ocena (test je viđen pre izrade novog modela); naivna prognoza 11,76 % | [E], [I] |
| MAPE simulacije odbrane (24–30. 8. 2021) | 2,72 % (`model_v3`: 4,61 %; naivna prognoza 8,79 %); nije nezavisna ocena | [S], [B] |

„Naivna prognoza“ je potrošnja u istom satu pre 7 dana. To je osnovna linija sa kojom se model poredi. Svi rezultati važe pod pretpostavkom da meteorološki podaci za sate prognoze sadrže izmerene vrednosti, a ne vremensku prognozu (odeljak 6.5).

**Izvori brojeva.** Oznaka u uglastoj zagradi kaže odakle je broj:

- **[P x]**: izveštaj profilisanja sirovih fajlova (`profilisanje.md`, odeljak x). Pravi ga skript `alati/profilisanje.py`, koji čita sirove CSV fajlove bez čišćenja;
- **[D]**: dnevnik uvoza u bazi (tabela `dnevnik_uvoza`), jedan red po uvezenom fajlu;
- **[E]**: rezultati eksperimenata (`eksperimenti.csv`, sažetak `eksperimenti.md`), skript `eksperimenti.py`;
- **[I]**: istraživanje za novi model: izveštaj `istrazivanje.md`, rezultati svih treninga `istrazivanje.csv` i izveštaji koje kod pravi iz njih, u folderu `istrazivanje/` pored njih (tabele kandidata, analiza grešaka, provera curenja, spajanje, ansambli, dani oko praznika). Kod je u folderu `istrazivanje/` u korenu projekta. Istraživanje pravi trening skupove istim funkcijama servisnog sloja kao aplikacija i tačno ponavlja brojeve iz [E];
- **[M]**: verzija finalnog modela (`models/model_v4/info.json` i `scaler.joblib`; za raniji model `models/model_v3/`);
- **[B]**: baza `data/potrosnja.db`, prebrojano kroz servisni sloj (iste funkcije koje koristi trening);
- **[S]**: simulacija odbrane u zasebnom radnom folderu `simulacija/` (kartica „Prikaz“). Za `model_v3` je ponovljena u završnoj proveri u čistom folderu, a za `model_v4` u nezavisnoj proveri izmene;
- **[V]**: prognoze probnog modela na validaciji, sat po sat (`faza4_validacija.csv`).

## 1. Podaci i region

**Potrošnja:** 1.329 dnevnih CSV fajlova (`Time Stamp,Load`) sa merenjem na 5 minuta, od 1. 1. 2018. do 30. 8. 2021, ukupno 386.249 redova [P 1.1]. **Vreme:** četiri godišnja fajla sa satnim podacima i 21 kolonom [P 3.1]. Satni opseg je 1.338 dana × 24 = 32.112 sati, i za potrošnju i za vreme [P 1.1, 3.1].

**Podaci su iz SAD-a, a ne iz Srbije.** Zaključak se zasniva na tri nezavisna dokaza:

1. **Pomeranje sata:** skraćeni i produženi dani padaju na američke datume. Fajl potrošnje ima 273–281 red na drugu nedelju u martu i 300–304 reda na prvu nedelju u novembru, a na evropske datume dani su obične dužine (286–296 redova) [P 1.3]. U martu ne postoji nijedna oznaka `02:MM`, a u novembru se sat `01:MM` javlja dvaput [P 1.3].
2. **Ponašanje na praznicima:** mera je odnos prosečne potrošnje u 07–09 h i u 03–04 h (izražen jutarnji porast radnim danom). Radnim danom je 1,309, subotom 1,128, a nedeljom 1,095 [P 6.1]. Na glavne američke praznike odnos je 1,07–1,15, kao nedeljom [P 6.3]. Na srpske praznike (Nova godina, Božić, Sretenje, Veliki petak, Uskršnji ponedeljak, 1. maj) je 1,31–1,39, kao susednim radnim danima (1,30–1,38) [P 6.4]. Kanadski praznici (Ontario) se takođe ponašaju kao radni dani (1,22–1,33) [P 6.4].
3. **Format datuma i klima:** datumi su `MM/DD/YYYY` (mesec ispred dana) [P 1.1, 3.3]. Realne temperature od −16,4 do 36,6 °C [P 4.3] odgovaraju kontinentalnoj klimi severoistoka SAD.

**Posledice:** kalendar praznika je američki (biblioteka `holidays`, zemlja je podesiva postavka). Sedmica odbrane (31. 8 – 6. 9. 2021) sadrži **Labor Day** (6. 9), američki državni praznik [B]. Bez oznake praznika model bi taj dan prognozirao kao radni. Rizik za taj dan je opisan u odeljku 6.4.

## 2. Problemi u podacima i način obrade

### 2.1 Potrošnja

| Problem | Obim | Obrada |
|---|---|---|
| Nedostajući dani (nema fajla) | 9: 22. 4. 2018, 25. 10. 2020, 1–7. 4. 2021 [P 1.1] | ostaju prazni (NULL) |
| Nepotpuni i predugi dani | od 39 redova (13. 2. 2018) do 331 (2. 7. 2019) [P 1.2] | prosek po satu, prag od 6 tačaka (ispod) |
| Oznake van mreže od 5 minuta | 6.029 [P 1.4] | sat se određuje po oznaci (`floor` na sat) |
| Ponovljene oznake | 116: 80 tačnih kopija prethodnog reda i 36 u novembarskom satu 01 [P 1.4] | sat je prosek svih važećih tačaka |
| Prazne vrednosti | 410 [P 1.5] | nevažeća tačka |
| Vrednosti ≤ 0 | 48 (−150: 17, −5: 10, 0: 21) [P 1.5] | nevažeća tačka |
| Izolovani skokovi | 132 tačke, sve sa odstupanjem od suseda većim od 99 %; među njima svih 88 vrednosti iznad 6.000 (najveća 14.498,9) i 32 skoka unutar opsega 500–6.000 [P 1.5, 2.1] | nevažeća tačka ako odstupa više od 20 % od medijane važećih suseda u okolini ±30 min (±6 tačaka) |
| „Zaglavljen“ merač | 7 nizova od 6 ili više istih vrednosti zaredom, 147 tačaka; najduži 5,3 h (11. 1. 2019) [P 2.2] | nevažeće tačke |

- **Prag od 20 %** je izabran jer normalna tačka odstupa od suseda manje od 2 % (99,92 % tačaka), a odbačene tačke odstupaju više od 99 % [P 2.1]. Fiksne granice (npr. 500–6.000) ne bi uhvatile 32 skoka unutar opsega.
- Ukupno je nevažeće **737** od 386.249 tačaka [P 2.3, D].
- **Satna vrednost** je prosek važećih 5-minutnih tačaka sata, a sat ima oznaku svog početka (`14:00` = 14:00–14:59). Sat sa manje od 6 važećih tačaka (od 12) smatra se nedostajućim. Takvih sati je 18 [P 2.4].
- **Rupe:** posle čišćenja nedostaje 308 sati u 18 rupa [P 2.5]:
  - 12 rupa do 6 sati (ukupno 24 sata) popunjava se linearnom interpolacijom [P 2.5, D];
  - 6 dužih rupa (8, 12, 24, 24, 48 i 168 h, ukupno 284 sata) ostaje NULL u bazi [P 2.5, D]. Trening te sate preskače, a model ne uči na izmišljenim vrednostima.
- Dnevnik uvoza celog skupa: **32.112** upisanih sati, 737 odbačenih tačaka, 24 popunjena i 284 prazna sata [D].
- Poslednje četiri sedmice (3–30. 8. 2021) nemaju nijedan nedostajući sat potrošnje ni temperature [B]. Iz njih model na odbrani uzima potrošnju pre 7, 14, 21 i 28 dana i temperaturu pre 7 dana.

**Promena sata.** Podaci su u lokalnom vremenu sa pomeranjem sata. Svaki dan se svodi na tačno 24 sata, pa je vremenska oznaka jedinstven ključ u bazi:

- novembar (25 sati): oba sata 01:00 spajaju se u jedan, kao prosek. U fajlu potrošnje oznake `01:00`–`01:55` ne dolaze u dva bloka, već naizmenično u parovima (`01:00`, `01:00`, `01:05`, `01:05` …) [P 1.3]. Za prosek redosled nije bitan;
- mart (23 sata): nedostajući sat 02:00 dobija se interpolacijom između 01:00 i 03:00.

**Veštački dobijeni sati:** u potrošnji su interpolirani sati 02:00 dana 11. 3. 2018, 10. 3. 2019, 8. 3. 2020. i 14. 3. 2021, a spojeni (uprosečeni) sati 01:00 dana 4. 11. 2018, 3. 11. 2019. i 1. 11. 2020 [P 1.3, 2.5]. Isto važi i za meteorološke podatke: u martu svake godine nedostaje sat 02:00 i interpolira se, a u novembru se dva reda 01:00 uprosečuju [P 3.5, 3.6]. Sedmica odbrane nema promenu sata.

**Korona-period.** U aprilu i maju 2020. potrošnja radnim danom u satima 08–17 bila je 18,9 % i 20,6 % niža nego 2019 (april 1.966 prema 2.426), a jutarnji odnos je pao sa 1,37 na 1,16–1,18, tj. nestao je jutarnji porast [P 1.6]. Period **15. 3 – 31. 5. 2020.** se zato izuzima iz treninga kao cilj; podaci ostaju u bazi. Sati odmah posle njega smeju da koriste potrošnju iz njega kao ulaz (npr. „pre 7 dana“), jer je to stvarna potrošnja u trenutku prognoze. Od druge polovine 2020. nivo ostaje 0,5–11,3 % niži nego 2018–2019 (mesečni proseci, zavisno i od temperature) [P 1.6]. Taj pad se ne obrađuje posebno, jer ulazi iz potrošnje prethodnih sedmica modelu daju trenutni nivo.

### 2.2 Meteorološki podaci

| Problem | Obim | Obrada |
|---|---|---|
| Mešoviti formati vremena | ponoć je samo datum (`01-13-18`, `MM-DD-YY`), ostali sati `M/D/YY H:MM` [P 3.2, 3.3] | oba formata; ponoć je `MM-DD-YY` (u 809 oznaka drugi broj je veći od 12) [P 3.3] |
| Oznake van punog sata | 2.914–2.926 godišnje, 1.935 u 2021, sve `:59` [P 3.4] | zaokruživanje na najbliži sat |
| Duplikati | 5, 8, 9 i 6 po fajlu: tačne kopije reda i dva sata 01:00 na dan povratka sata [P 3.5] | prosek brojnih kolona; za `winddir` i `conditions` prva vrednost |
| Nedostajući sati | 21, 15, 14 i 14 po fajlu (po 1 je martovski sat 02:00) [P 3.6] | red za svaki sat; rupe do 6 h se interpoliraju |
| Potpuno prazne kolone | `precipprob`, `preciptype`, `severerisk`: 0 vrednosti od 32.076 redova [P 4.1] | ne upisuju se; navode se u dnevniku [D] |
| Delimično prazne kolone | `solarradiation` i `solarenergy` prazne cele 2018, kasnije 54,1–59,2 % popunjene; `windgust` 28,4–30,3 % [P 4.1] | upisuju se, rupe se ne popunjavaju, nisu ulaz modela |
| Lažne vrednosti temperature (šifre) | −99,9 (5), −60 (8), 65 (7), 99,9 (9), 999 (11), 55.555.537,2 (2): 42 vrednosti [P 4.3] | fizičke granice −40 … 45 °C, pa interpolacija |
| `humidity` van opsega | −1 (4), 150 (6), 999 (3) i 7 izolovanih nula: 20 vrednosti [P 4.3, 5] | granice 1 … 100 % (vlažnost od 0 % u prirodi ne postoji) |
| `windspeed` = −1 | 15 [P 4.3] | granica 0 … 250 km/h |
| Pogrešna epizoda snega | 9–10. 2. 2020: `snow` 24 sata po 10,49 cm (251,8 cm za dan, pri +0,5 … +6,1 °C), `snowdepth` do 251,99 cm [P 4.5] | ne dira se; `snow` i `snowdepth` nisu ulaz modela |

- **Fizičke granice** su zadate za svih 16 brojnih kolona [P 5]. Donja granica je fizička (nenegativna veličina, ugao, procenat), a gornja je fizički ili klimatski maksimum sa velikom rezervom. Granice tako odbacuju šifre, a ne diraju stvarne ekstreme. Za trening podatke odbacuju 42 vrednosti `temp`, 20 `humidity` i 15 `windspeed`, a u ostalim kolonama nijednu [P 5, D].
- Vrednosti koje liče na šifre, a jesu stvarna merenja, ostaju: npr. `temp` = −1 je blizu susednih sati, a `cloudcover` = 65 je stepenasta vrednost izvora [P 4.3, 4.5]. Svih 7 padova temperature većih od 8 °C za jedan sat su letnje večeri, dakle oluje [P 4.6].
- `solarradiation` i `solarenergy` su od 2019. prazni samo noću, kada je `uvindex` uvek 0 [P 4.4]. Kolone se ipak ne koriste, jer je cela 2018. prazna; istu informaciju nosi potpuno popunjen `uvindex`.
- Dnevnik uvoza za sva četiri fajla: 32.112 sati, 77 odbačenih, 1.482 interpolirane i 62.247 praznih ćelija [D]. Prazne ćelije su najvećim delom kolone koje se namerno ne popunjavaju (`windgust`, `solarradiation`, `solarenergy`).

**Ponovni uvoz** zamenjuje vrednosti po satu (u bazi je uvek jedan red po satu), ali prazna vrednost iz uvoza ne briše postojeću. Dvostruki uvoz istog fajla zato ništa ne kvari.

**Pri prognozi**, pa i na odbrani, svaki sat u periodu uvezenih meteoroloških podataka popunjava se u kolonama koje model koristi, bez obzira na dužinu rupe: interpolacijom, a na krajevima najbližom vrednošću. Van tog perioda popunjava se najviše 6 sati. Tako aplikacija daje svih 168 vrednosti i kada `weather_test.csv` ima iste greške kao trening fajlovi. Simulacioni fajl za 24–30. 8. 2021, isečen iz originalnog `weather_2021.csv`, ima jedan dupli i jedan nedostajući sat (25. 8. 19:00 i 28. 8. 11:00) [P 3.5, 3.6]; uvoz ih je rešio, a prognoza je dobila svih 168 sati [S].

## 3. Ulazne promenljive

Model `model_v4` za svaki ciljani sat dobija 21 ulaz: osnovnih 15, istih kao `model_v3`, i šest dodatnih [M].

| Grupa | Ulazi | Zašto |
|---|---|---|
| Kalendar | sinus i kosinus sata (period 24), dana u sedmici (7) i meseca (12) | ciklične karakteristike; 23 h i 0 h su susedi |
| Tip dana | `vikend`, `praznik`, `polupraznik` (0 ili 1) | različit dnevni obrazac; izmereni odnosi ispod |
| Potrošnja | `potrosnja_pre_7d`: potrošnja u istom satu tačno 168 sati ranije | daje trenutni nivo potrošnje i poznata je za svih 168 sati prognoze |
| Vreme za ciljani sat | `temp`, `feelslike`, `dew`, `humidity`, `uvindex` | glavni uzrok promene potrošnje; kolone su popunjene 98,1–100 % svake godine [P 4.1] |
| Vreme prethodnih sati *(dodatni)* | `temp_sr_24h`, `temp_sr_72h` | zgrade se zagrevaju i hlade sporo: potrošnja zavisi i od toga koliko dugo traje toplota ili hladnoća |
| Vreme pre 7 dana *(dodatni)* | `temp_dan_pre_7d`, `razlika_temp_7d` | model zna koliko se vreme promenilo od sedmice iz koje uzima `potrosnja_pre_7d` |
| Potrošnja ranijih sedmica *(dodatni)* | `potrosnja_pre_14d`, `prosek_4_sedmice` | prognoza manje zavisi od slučajnosti jedne sedmice |

**Definicije dodatnih ulaza** (`t` je ciljani sat; pomaci su u satima):

| Ulaz | Definicija |
|---|---|
| `temp_sr_24h` | prosek temperature u satima od `t − 23 h` do `t` |
| `temp_sr_72h` | prosek temperature u satima od `t − 71 h` do `t` |
| `temp_dan_pre_7d` | prosečna temperatura kalendarskog dana 7 dana pre dana sata `t` |
| `razlika_temp_7d` | `temp(t) − temp(t − 168 h)` |
| `potrosnja_pre_14d` | potrošnja u `t − 336 h`; ako je nema, u `t − 504 h`, `t − 672 h`, pa `t − 168 h` |
| `prosek_4_sedmice` | prosek potrošnje u `t − 168`, `t − 336`, `t − 504` i `t − 672 h`; nedostajuće sedmice se izostavljaju |

Temperatura za ove ulaze ima rupe popunjene linearnom interpolacijom. U prognozi se popunjava po istom pravilu kao temperatura ciljanog sata.

**Zašto su dodati.** Analiza grešaka modela `model_v3` na četiri perioda validacije (odeljak 4.2) pokazala je da model ne koriguje „potrošnju pre 7 dana“ za promenu vremena. Na validaciji 1. 6 – 31. 7. 2021, kada je sat za više od 6 °C hladniji nego pre 7 dana, model u proseku precenjuje za 5,85 %. Kada je za više od 6 °C topliji, potcenjuje za 6,76 % [I]. Svih 6 dana te validacije među 10 najgorih su potcenjeni topli dani posle hladnije sedmice, na primer 7. 6. 2021: najviše 33,1 °C, a pre 7 dana 21,3 °C [I]. Prosek temperature za 72 h unazad bio je najjače povezan sa greškom [I].

**Samo podaci dostupni u trenutku prognoze.** Potrošnja prethodnog sata ili dana poznata je samo za prvi dan horizonta. Za ostale dane bila bi potrebna rekurzivna prognoza (sopstvene prognoze kao ulaz), pa se kraći pomaci od 168 h ne koriste. Prognoza čita potrošnju samo iz sati pre početka prognoze. Za sedmicu 31. 8 – 6. 9. pomaci od 168 do 672 h padaju u 3–30. 8, koja postoji bez rupa [B]. Ako početak padne posle duže rupe, umesto potrošnje pre 7 dana uzima se isti sat pre 14, 21 ili 28 dana, i to se prijavljuje korisniku. Temperatura prethodnih sati i dana je izmerena i već je u bazi, a temperatura sati horizonta dolazi iz uvezenog fajla (`weather_test.csv` na odbrani). Svaki dodatni ulaz je prošao proveru curenja: na 550 početaka prognoze ulazi su isti kada se potrošnja od početka prognoze i meteo posle horizonta obrišu [I]. Aplikacija istu proveru ima u automatskim testovima: prognoza je bit po bit ista sa obrisanom potrošnjom od početka prognoze i bez brisanja.

**Praznici i polupraznici.** Nisu svi američki savezni praznici neradni dani. Podela je izvedena iz istog odnosa jutarnje i noćne potrošnje kao u dokazu za region (radni dan 1,309, nedelja 1,095 [P 6.1]); u zagradi je prosek odnosa po prazniku [P 6.3]:

| Grupa | Dani i izmereni odnos | Ulaz |
|---|---|---|
| Praznik | Nova godina (1,07), Božić (1,10), Labor Day (1,13), 4. jul (1,13), Memorial Day (1,13), Thanksgiving (1,15), uključujući pomerene dane (npr. petak 3. 7. 2020: 1,12 [P 6.2]) | `praznik` = 1 |
| Polupraznik | Presidents' Day (1,19), dan posle Thanksgivinga (1,22), MLK Day (1,23) | `polupraznik` = 1 |
| Običan dan | 24. 12. (1,25), 31. 12. (1,25), Columbus Day (1,28), Juneteenth (1,30), Veterans Day (1,32) | oba 0 |

Trening finalnog modela uči na 22 dana sa oznakom praznika (bez Memorial Day 2020, koji pada u izuzeti korona-period) i 11 polupraznika; Labor Day se javlja tri puta (2018, 2019, 2020) [B].

**Meteorološke kolone.** Kao ulaz dolaze u obzir samo kolone koje se pri prognozi uvek mogu popuniti. Delimično prazne kolone (`windgust`, `solarradiation`, `solarenergy`), ugao `winddir` i tekst `conditions` nikad nisu ulaz. Od dozvoljenih kolona eksperimenti su zadržali samo `uvindex` (odeljak 4.1). Dodatni ulazi koriste samo temperaturu, koja je uvek popunjena.

## 4. Podela podataka i eksperimenti

| Skup | Period | Upotreba |
|---|---|---|
| Trening | od 1. 1. 2018 (ili 2019) do 31. 5. 2021, bez korona-perioda | učenje |
| Validacija | 1. 6 – 31. 7. 2021 | izbor kombinacije i broja epoha |
| Test | 1–30. 8. 2021 | jedna konačna ocena izabrane kombinacije |

Podela je hronološka, da model ne bi video budućnost. Validacija sadrži leto i ponašanje posle korone, kao i 4. jul (2021. pada u nedelju, pa je neradni dan ponedeljak 5. jul) [B]. Test je najbliži sedmici odbrane. MAPE se računa za ceo period i po 7-dnevnim prozorima (9 u validaciji, 5 u testu), jer je svaki prozor proba odbrane [E].

### 4.1 Eksperimenti za `model_v3`

**Postupak.** Skript `eksperimenti.py` koristi iste servise kao aplikacija i ne čuva modele. Svaka kombinacija je pokrenuta tri puta, sa seedovima 42, 43 i 44. Poredi se prosečan MAPE na validaciji, a MAPE pokretanja je MAPE epohe sa najmanjom greškom validacije. Pokrenuto je 35 kombinacija, odnosno 105 treninga na validaciji [E]. Ista kombinacija sa istim seedom daje isti MAPE: 12 ponovljenih pokretanja, razlika 0,0000 p. p. [E].

**Polazna kombinacija:** trening od 2018, slojevi 64 i 32, batch 64, stopa učenja 0,001, `relu`, gubitak `mae`, ulazi bez `uvindex`. Prosečan MAPE je 6,09 % [E]. Svaki eksperiment menja jednu stvar u odnosu na nju:

| Eksperiment | Najbolja varijanta | MAPE | Ostalo |
|---|---|---:|---|
| Početak treninga | 2019 | 5,69 % | 2018: 6,09 % |
| Hiperparametri | batch 256 | 5,52 % | slojevi 128 i 64: 5,84 %; batch 128: 5,88 %; ostalo 5,95–6,15 %; `elu` 6,52 %, `tanh` 6,90 % |
| Funkcija gubitka | `mape` | 5,89 % | `mae`: 6,09 % |
| Ulazi | + `uvindex` | 5,77 % | bez `polupraznik` 5,90 %; + `precip` 6,09 %; ostale kolone 6,13–6,56 % |

Sve vrednosti su iz [E].

**Početak treninga, sva tri pokretanja** [E]:

| Početak | Seed 42 | Seed 43 | Seed 44 | Prosek | Najbolje epohe | Medijana |
|---|---:|---:|---:|---:|---|---:|
| 2018 | 6,38 % | 5,67 % | 6,22 % | 6,09 % | 35, 2, 50 | 35 |
| 2019 | 5,50 % | 5,81 % | 5,77 % | 5,69 % | 8, 8, 14 | 8 |

Unapred zadato pravilo bira 2019. samo ako je bolja za bar 0,3 p. p., jer trening od 2019. ima oko 30 % manje primera i manje primera svakog praznika (Labor Day dva puta umesto tri). Sa polaznim hiperparametrima 2019. je bolja za 0,40 p. p. [E]. **Spojeni izbor je, međutim, pokazao suprotno:** uz batch 256 trening od 2019. je lošiji od treninga od 2018. za 0,5–0,7 p. p. (6,01–6,18 % prema 5,46–5,54 %) [E]. Izbor je zato donet za ceo spoj, a ne za svaki izbor posebno, i ostaje **2018**.

**Spojene kombinacije** (trening od 2018, batch 256, `mape`, + `uvindex`) [E]:

| Slojevi | Seed 42 | Seed 43 | Seed 44 | Prosek | Najbolje epohe | Medijana |
|---|---:|---:|---:|---:|---|---:|
| 64, 32 | 5,59 % | 5,43 % | 5,35 % | 5,46 % | 49, 12, 49 | 49 |
| **128, 64 (izabrano)** | **5,30 %** | **5,43 %** | **5,50 %** | **5,41 %** | **33, 24, 18** | **24** |
| 128, 64, 32 | 5,17 % | 5,24 % | 5,57 % | 5,33 % | 10, 6, 30 | 10 |
| 32 | 5,83 % | 6,36 % | 5,26 % | 5,81 % | 47, 45, 42 | 45 |

- **Dva sloja (128 i 64)** su izabrana umesto tri: razlika od 0,08 p. p. je manja od rasipanja po seedovima, a najbolje epohe tri sloja (6, 10, 30) previše variraju za finalni trening sa fiksnim brojem epoha [E].
- **Broj epoha za `model_v3` je 24**, medijana najboljih epoha 33, 24 i 18 [E]. Medijana se ne pomera zbog jednog neobičnog pokretanja.
- **`polupraznik` ostaje** iako ga validacija ne može oceniti: u junu i julu 2021. nema nijednog polupraznika, a nema ga ni u testu ni u sedmici odbrane [B].
- Sve kombinacije su u proseku bolje od naivne prognoze (17,07 %), i ukupno i u svakom 7-dnevnom prozoru validacije [E].

Izabrana kombinacija je jednom ocenjena na testu (odeljak 6.2) i istrenirana kao `model_v3`.

### 4.2 Istraživanje za `model_v4`

Istraživanje je rađeno posle testa, nad kopijom baze; kod je u folderu `istrazivanje/`, a rezultati u `istrazivanje.csv` i `istrazivanje.md`. Pravila su zapisana pre prvog rezultata i nisu menjana [I]:

- **Četiri perioda validacije (foldovi).** Jedna validacija od dva meseca je premalo: MAPE po sedmicama šeta od 2,5 do 9 %. Zato se svaki kandidat ocenjuje na četiri vremenska perioda. Trening uvek počinje 1. 1. 2018, bez korona-perioda, i traje do dana pre validacije:

  | Fold | Validacija | Zašto |
  |---|---|---|
  | F0 (glavni) | 1. 6 – 31. 7. 2021 | ista validacija kao u odeljku 4.1 |
  | F1 | 1. 8 – 30. 9. 2019 | kraj leta i Labor Day |
  | F2 | 1. 8 – 30. 9. 2020 | kraj leta i Labor Day, posle korone |
  | F3 | 1. 12. 2020 – 31. 1. 2021 | zima i praznici |

- **Pravilo „kandidat je bolji“:** na F0 bolji za bar 0,3 p. p. (isti prag kao za početak treninga u odeljku 4.1); na F1–F3 u proseku ne lošiji i bolji na bar dva od tri folda; bolji kod sva tri seeda na F0.
- **Provera curenja** za svaki novi ulaz, u scenariju odbrane: potrošnja je poznata samo pre početka prognoze, a meteo samo do kraja horizonta. Provera je ispitana i u suprotnom smeru: namerno pogrešan ulaz „potrošnja pre 24 h“ pada u svakom prozoru.
- Svaki kandidat je treniran sa seedovima 42, 43 i 44, do 50 epoha, sa izborom najbolje epohe po MAPE-u validacije, kao u odeljku 4.1.

Kandidati koji su ispunili pravilo ili bar jedan njegov deo (18) spajani su jedan po jedan, od najboljeg. Dodatak je zadržan ako prosek F0–F3 padne za bar 0,1 p. p., a F0 se ne pogorša. Zadržani su proseci temperature za 24 i 72 h, temperatura pre 7 dana i razlika prema njoj, i potrošnja ranijih sedmica. Na tom spoju mreža sa slojevima 256 i 128 (batch 256) dala je najmanji prosek F0–F3: 2,71 % prema 3,24 % sa slojevima 128 i 64 [I]. Promene treninga (L2 regularizacija, veća težina poslednjih 12 meseci, potrošnja relativno prema potrošnji pre 7 dana kao cilj) nisu zadržane [I].

**Konačni kandidat na foldovima** (MAPE) [I]:

| Fold | Seed 42 | Seed 43 | Seed 44 | Prosek | Najbolje epohe | `model_v3` (prosek) | Naivna |
|---|---:|---:|---:|---:|---|---:|---:|
| **F0** | **2,73 %** | **2,72 %** | **2,69 %** | **2,71 %** | **15, 18, 29** | 5,41 % | 17,07 % |
| F1 | 2,17 % | 2,32 % | 2,29 % | 2,26 % | 46, 46, 38 | 3,77 % | 11,96 % |
| F2 | 4,40 % | 3,19 % | 3,20 % | 3,60 % | 34, 13, 27 | 6,31 % | 13,76 % |
| F3 | 2,45 % | 2,26 % | 2,09 % | 2,27 % | 43, 14, 18 | 4,57 % | 5,46 % |

- Novi model je bolji od `model_v3` na svakom foldu i kod svakog seeda; prosek F1–F3 je 2,71 % prema 4,89 % [I]. Na F0 MAE je 74,2 prema 148,0 [I].
- Na F0 je bolji u 8 od 9 sedmičnih prozora. Najveći dobitak je u sedmicama sa naglom promenom vremena: od 8. 6. 2021 8,46 → 3,38 %, a od 29. 6. 2021 8,73 → 2,63 % [I].
- **Broj epoha finalnog modela je 18**, medijana najboljih epoha na F0 (15, 18, 29) [I], po istom pravilu kao za `model_v3`.

## 5. Model i finalni trening

**Mreža:** višeslojni perceptron (Keras `Sequential`): ulaz od 21 promenljive, dva skrivena `Dense` sloja sa 256 i 128 neurona i aktivacijom `relu`, linearan izlaz sa jednom vrednošću (potrošnja u ciljanom satu). Optimizator je Adam. Nema dropouta ni L2 regularizacije.

**Skaliranje:** ulazi se skaliraju `StandardScaler`-om sa parametrima iz trening skupa. Izlaz se samo deli prosekom potrošnje u trening skupu, 2.442,6 za finalni model [M], bez oduzimanja proseka. Skalirani izlaz tako ostaje pozitivan i daleko od nule, pa je gubitak `mape` u treningu tačno MAPE kojim se ocenjuje odbrana. Skaler i delilac čuvaju se uz model.

**Finalni trening** je pokrenut kroz karticu „Trening“ aplikacije, sa podrazumevanim vrednostima [M]:

| Parametar | Vrednost |
|---|---|
| Period | 1. 1. 2018 – 30. 8. 2021, korona-period 15. 3 – 31. 5. 2020. izuzet |
| Validacija | nema (validacija i test su poslužili za izbor i ocenu; poslednji meseci su najvažniji za model) |
| Slojevi i neuroni | 2 sloja: 256 i 128 |
| Epohe / batch / stopa učenja | 18 / 256 / 0,001 |
| Aktivacija / funkcija gubitka | `relu` / `mape` |
| Ulazi | 21 (odeljak 3), zemlja praznika `US` |
| Seed | 42 (Python `random`, numpy i TensorFlow) |
| Broj primera | 29.312 |
| Verzija | **`model_v4`**, opis „v4 — 2018 — 30.8.2021“, sačuvan 12. 12. 2026. u 19:05:02 |
| Biblioteke | TensorFlow 2.22.0, Keras 3.16.0, scikit-learn 1.9.1, holidays 0.110 |

Težine finalnog modela su bit po bit iste kao kod modela sačuvanog istim postupkom u istraživanju, a parametri skaliranja se razlikuju najviše 2·10⁻¹⁵ (redosled sabiranja pri računanju proseka temperature) [M, I].

**Broj primera.** Od 32.112 sati perioda izuzeto je 1.872 sata korona-perioda. Od preostalih 30.240 sati preskočeno je 928 (3,1 %) [B]:

- 284 sata bez potrošnje (duže rupe);
- 452 sata bez potrošnje pre 7 dana (iste rupe pomerene za sedmicu i prva sedmica 2018);
- 192 sata bez nekog meteorološkog ulaza (rupe duže od 6 h).

Dodatni ulazi ne izbacuju nijedan sat: svaki od 168 sati sa praznim dodatnim ulazom već je preskočen iz nekog od tri razloga [B]. Broj primera je zato isti kao za `model_v3`.

**Ranije verzije.** Svaki trening pravi novu verziju u `models/model_vN/` (model, skaler i opis) i nikad ne prepisuje postojeću. `model_v3` (15 ulaza, slojevi 128 i 64, 24 epohe) ostaje dostupan i daje iste prognoze kao pre uvođenja dodatnih ulaza. Finalni model ostaje netaknut i ako se na odbrani pokrene novi trening.

## 6. Rezultati

### 6.1 Validacija

Na validaciji 1. 6 – 31. 7. 2021 `model_v4` ima MAPE **2,71 %**, `model_v3` 5,41 %, a naivna prognoza 17,07 % [I, E]. Rezultati na sva četiri folda su u odeljku 4.2.

### 6.2 Test

**`model_v3` (nezavisna ocena).** Izabrana kombinacija je trenirana istim postupkom kao finalni model, samo sa krajem pre testa: od 1. 1. 2018. do 31. 7. 2021, bez validacije, 24 epohe, sa sva tri seeda. Prognoza za 1–30. 8. 2021 [E]:

- MAPE **5,33 %** (seedovi 42, 43, 44: 5,34, 4,61 i 6,05 %), MAE 149,0, N = 720 od 720;
- naivna prognoza: MAPE **11,76 %**, MAE 343,7.

Test je pokrenut jednom, posle izbora kombinacije, i posle njega `model_v3` nije menjan, pa je ta ocena nezavisna. Rasipanje po seedu je na testu veće nego na validaciji (std 0,72 prema 0,10 p. p.) [E], jer se trenira fiksan broj epoha bez izbora najbolje.

**`model_v4` (dopunska ocena).** Istim postupkom (do 31. 7. 2021, 18 epoha, tri seeda): MAPE **2,64 %** (seedovi 42, 43, 44: 2,08, 2,93 i 2,91 %), MAE 73,7, N = 720 od 720 [I]. **Ova ocena nije nezavisna:** avgust 2021. je viđen pre izrade novog modela, a i analiza grešaka koja je dovela do novih ulaza rađena je posle testa. Nezavisna ocena projekta ostaje 5,33 % za `model_v3`.

| Prozor | 1–7. 8. | 8–14. 8. | 15–21. 8. | 22–28. 8. | 29–30. 8. (2 dana) |
|---|---:|---:|---:|---:|---:|
| `model_v4` (prosek seedova) [I] | 2,60 % | 2,65 % | 2,07 % | 2,94 % | 3,72 % |
| `model_v3` (prosek seedova) [E] | 6,46 % | 3,50 % | 6,13 % | 4,50 % | 7,95 % |
| Naivna prognoza [E] | 16,40 % | 15,87 % | 8,31 % | 7,56 % | 7,87 % |

`model_v3` je bolji od naivne prognoze u svim prozorima osim poslednja dva dana (7,95 prema 7,87 %) [E]. `model_v4` je bolji od oba u svakom prozoru [I, E].

### 6.3 Simulacija odbrane

Ceo tok odbrane je proveren u zasebnom radnom folderu, sa sedmicom 24–30. 8. 2021. kao „sedmicom odbrane“ [S]:

1. uvoz potrošnje i vremena do 23. 8. 2021;
2. trening kroz aplikaciju sa podrazumevanim (finalnim) hiperparametrima, 29.144 primera;
3. uvoz neočišćenih meteoroloških redova za 24–30. 8;
4. prognoza od podrazumevanog početka (24. 8), popunjavanje obrasca od 168 redova;
5. poređenje sa stvarnom potrošnjom.

| Model | MAPE | MAE | Po danima (24–30. 8) |
|---|---:|---:|---|
| `model_v4` hiperparametri, seed 42 [S] | **2,72 %** | 79,8 | 1,34 / 2,46 / 3,19 / 2,06 / 4,31 / 4,66 / 1,02 % |
| `model_v3` hiperparametri, seed 42 [S] | 4,61 % | 136,1 | 5,49 / 4,80 / 4,85 / 3,67 / 2,11 / 4,87 / 6,45 % |
| Naivna prognoza [B] | 8,79 % | 271,4 | — |

N = 168 od 168 u oba slučaja [S].

- Sa seedovima 43 i 44 razlika je manja: prosek tri seeda je 3,23 % za novi i 3,88 % za stari model, a sa seedom 44 novi model je lošiji (3,84 prema 3,26 %) [I]. Ova sedmica ima malo promena vremena, pa je `model_v3` na njoj već dobar.
- **Simulacija nije nezavisna ocena modela:** model u njoj vidi 1–23. 8. 2021, deo testnog skupa. Ona proverava tok, od uvoza do predatog fajla.

### 6.4 Rizik za Labor Day

Sedmica odbrane se završava Labor Day-om (ponedeljak 6. 9. 2021). Na Labor Day 2019, u foldu F1 sa samo jednim Labor Day-om u treningu, novi model je precenio potrošnju: MAPE tog dana 8,9 / 12,1 / 11,2 % po seedu, prema 4,6 / 2,5 / 6,8 % za `model_v3` [I]. Ulazi `potrosnja_pre_14d` i `prosek_4_sedmice` taj dan nose nivo vrelih avgustovskih ponedeljaka, a na praznik je potrošnja niža nego radnim danom iste temperature. Na Labor Day 2020. (F2, dva Labor Day-a u treningu) greška je mala: 2,9 / 2,3 / 2,5 % (`model_v3`: 1,6 / 1,9 / 2,0 %) [I].

Rizik je prihvaćen. Finalni trening ima tri Labor Day-a (odeljak 3). Ni u najgorem slučaju, sa 11 % na Labor Day i oko 2,7 % ostalih dana, sedmični MAPE (oko 3,9 %) ne bi bio lošiji od `model_v3`.

### 6.5 Pretpostavka o meteorološkim podacima

Sve ocene (validacija, foldovi, test, simulacija) koriste **izmerene** meteorološke podatke za sate prognoze, a ne vremensku prognozu. Pretpostavlja se da i `weather_test.csv` sadrži izmerene vrednosti, jer ga zadatak opisuje kao podatke za narednih 7 dana „u istom obliku kao trening meteorološki podaci“. Brojevi važe pod tim uslovom. Kada bi fajl sadržao vremensku prognozu, greška bi bila veća za oba modela, a novi model bi mogao biti osetljiviji, jer četiri od šest dodatnih ulaza zavise od temperature. Deo tih ulaza (`temp_dan_pre_7d` i temperatura pre 168 h u `razlika_temp_7d`) dolazi iz izmerenih podataka koji su već u bazi.

### 6.6 Moguća poboljšanja

- **Ansambl:** prosek prognoza tri modela sa različitim seedom smanjuje MAPE za 0,2–0,3 p. p. na svakom foldu (F0: 2,39 prema 2,71 %) [I]. Nije uveden, jer aplikacija čuva i koristi jedan model po verziji, a dobitak je mali prema dobitku novih ulaza.
- **Dropout:** uz proseke temperature dropout 0,1 je znatno smanjio grešku na F1–F3, ali je F0 bio malo lošiji, pa ga je unapred zadato pravilo spajanja odbacilo [I]. Na konačnom modelu nije proban.
- **Praznici:** ulaz „praznik pre 7 ili 14 dana“ mogao bi da smanji rizik iz odeljka 6.4; nije proban.

## 7. Arhitektura aplikacije

| Sloj | Sadržaj |
|---|---|
| Korisnički interfejs (`app.py`, Streamlit) | Kartice „Uvoz“, „Trening“, „Prognoza“ (sa popunjavanjem obrasca) i „Prikaz“. Samo poziva servisni sloj; ne čita bazu ni fajlove. Izabrani CSV fajl predaje servisu kakav jeste. |
| Servisni sloj (`services/`) | Uvoz i čišćenje (`uvoz`), kalendar i praznici (`kalendar`), selekcija podataka, ulazi i skaliranje (`priprema`), trening (`trening`), verzije modela (`verzije_modela`), prognoza, izvoz i prikaz (`prognoza`), metrike (`metrike`), popunjavanje obrasca (`odbrana`); sve konstante i tekstovi su na jednom mestu (`konfiguracija`). |
| Pristup bazi (`data_access/`) | Otvaranje baze i šema (`baza`); sve funkcije čitanja i pisanja (`repozitorijum`). Ne zna ništa o modelu i ne primenjuje poslovna pravila. |
| Baza (`data/potrosnja.db`, SQLite) | Šema ispod. |

- **Selekcija podataka je u servisnom sloju:** izbor perioda, izuzimanje korona-perioda, preskakanje sati bez cilja ili ulaza, izbor ulaznih kolona i izbor relevantne (najnovije) prognoze.
- **Ulazi modela se prave na jednom mestu**, istom funkcijom za trening i za prognozu, uključujući i dodatne ulaze. Testovi proveravaju da prognoza za prošlu sedmicu daje isto što i model nad ulazima iz trening skupa, za model sa dodatnim ulazima i bez njih.
- **Svaka verzija modela pamti svoje ulaze** u `info.json`. Prognoza po njima pravi ulaze, pa ranije verzije sa 15 ulaza i `model_v4` sa 21 ulazom rade u istoj aplikaciji. Za model sa dodatnim ulazima prognoza čita i istoriju: potrošnju do 28 dana pre početka (samo sati pre početka prognoze) i temperaturu od 7 dana pre početka.
- Skript `eksperimenti.py` takođe poziva samo servisni sloj.
- Svaki uvoz, trening i prognoza otvara bazu za jednu akciju i zatvara je posle nje. Svaki upis je jedna transakcija, pa delimična prognoza ne može ostati u bazi.

**Šema baze.** Vreme je tekst `YYYY-MM-DD HH:MM:SS` u lokalnom vremenu, a sat se označava svojim početkom.

| Tabela | Kolone | Napomena |
|---|---|---|
| `potrosnja` | `vreme` (ključ), `opterecenje` | red za svaki sat; NULL = duža rupa |
| `meteo` | `vreme` (ključ), 16 brojnih kolona (`temp`, `feelslike`, `dew`, `humidity`, `precip`, `snow`, `snowdepth`, `windgust`, `windspeed`, `winddir`, `sealevelpressure`, `cloudcover`, `visibility`, `solarradiation`, `solarenergy`, `uvindex`) i `conditions` | sve kolone sa podacima, ne samo ulazi modela |
| `pokretanje_prognoze` | `id`, `vreme_izvrsavanja`, `pocetak`, `broj_dana`, `verzija_modela`, `csv_fajl` | jedno pokretanje prognoze |
| `prognoza` | `pokretanje_id`, `vreme`, `opterecenje` | ključ (`pokretanje_id`, `vreme`); relevantna je prognoza iz pokretanja sa najvećim `id` |
| `dnevnik_uvoza` | `id`, `fajl`, `vrsta`, `vreme_uvoza`, `od`, `do`, `broj_uvezenih`, `broj_odbacenih`, `broj_popunjenih`, `broj_praznih`, `napomena` | jedan red po fajlu; brojevi čišćenja |

Prognoze se nikad ne brišu: prikaz, izvoz i obrazac za svaki sat uzimaju najnoviju. Posle svake prognoze CSV se automatski snima u `exports/`, sa kolonama `Datum i vrijeme` i `Prognozirano opterećenje`. Kartica „Prikaz“ ima sopstveni izbor opsega, tabelu, grafik, izvoz prikazanih redova i, kada postoji stvarna potrošnja, uporedni prikaz sa MAPE i MAE.
