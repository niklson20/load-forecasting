# Plan rada — prognoza potrošnje električne energije

Ovaj plan je izveden iz [projektnog zadatka](../Projektni%20zadatak%20ISIS%202026.md) i iz prvog pregleda sadržaja foldera `Training` (7. 12. 2026). Tehnologija je izabrana (odeljak „Izabrana tehnologija“), sve odluke potrebne za početak implementacije su donete (odeljak „Donete odluke“), a implementacija je podeljena na faze u folderu [docs/faze](faze/README.md) (odluka 20). Pitanja koja se pojave tokom implementacije beleže se u odeljku „Otvorena pitanja“.

## Cilj

Napraviti višeslojnu aplikaciju koja uvozi podatke o potrošnji i vremenu, čuva ih u bazi i koristi neuronsku mrežu za satnu prognozu potrošnje u rasponu od jednog do sedam dana. Aplikacija treba da podrži treniranje, prognozu, prikaz rezultata i CSV izvoz. Na odbrani treba da obradi sedam dana meteoroloških podataka, popuni dostavljeni obrazac sa 168 prognoziranih vrednosti i sačuva ga u zahtevanom formatu.

## Nalazi prvog pregleda podataka

Brojevi ispod su dobijeni brzim prebrojavanjem iz komandne linije. Pre pisanja izveštaja treba ih ponovo izračunati u kodu za uvoz.

### Potrošnja (`Training/Load Data`)

- **Struktura:** 1.329 dnevnih fajlova (`YYYYMM/YYYYMMDD_load.csv`) za period od 1. 1. 2018. do 30. 8. 2021. Svi fajlovi imaju isto zaglavlje `Time Stamp,Load`.
- **Rezolucija:** jedno merenje na 5 minuta, odnosno oko 288 redova po danu. Podaci se moraju agregirati na satni nivo (npr. prosek po satu).
- **Format vremena:** `MM/DD/YYYY HH:MM:SS` (američki redosled meseca i dana).
- **Nedostajući dani (9):** 22. 4. 2018, 25. 10. 2020 i 1–7. 4. 2021.
- **Nepotpuni ili predugi dani:** broj redova podataka po fajlu (bez zaglavlja) se kreće od 39 (13. 2. 2018) do 331 (2. 7. 2019). Primeri sa malo podataka su 24. 10. 2020 (74 reda), 26. 10. 2020 (219) i 30. 11. 2018 (197).
- **Letnje/zimsko računanje vremena:** dani promene imaju 273–281 red u martu i 300–304 reda u novembru. Datumi promene (npr. 11. 3. i 4. 11. 2018) odgovaraju pravilima u SAD, a ne u Srbiji/EU (25. 3. i 28. 10. 2018 su dani obične dužine). Oznake su u lokalnom vremenu sa pomeranjem sata: u martu sat 02:00 ne postoji, a u novembru se sat 01:00 javlja dvaput. Isto važi i za vremenske podatke.
- **Nepravilne oznake:** oko 6.000 oznaka nije na punih 5 minuta, a 116 oznaka se ponavlja.
- **Nedostajuće i nerealne vrednosti:** 410 praznih vrednosti i 48 vrednosti ≤ 0 (pojavljuju se 0, −5 i −150). Tipičan opseg je otprilike 1.500–4.400 (0,1. i 99,9. percentil), a medijana je oko 2.350. Ima 60 vrednosti ispod 500 (48 vrednosti ≤ 0 i 12 puta vrednost 1) i 88 vrednosti iznad 6.000 (maksimum je 14.498,9); to su izolovani skokovi.
- **Korona i promena nivoa:** u aprilu i maju 2020. potrošnja radnim danom je oko 15–17 % niža nego 2019, a u dnevnim satima 08–17 oko 20 % (april: 1.966 prema 2.426), bez izraženog jutarnjeg skoka. Od druge polovine 2020. i tokom 2021. mesečni prosek ostaje uglavnom 5–11 % niži nego 2018–2019 (zavisi i od temperature). Obrada je opisana u odluci 4.

### Vreme (`Training/Weather Data`)

- **Struktura:** četiri godišnja fajla (`weather_2018.csv` … `weather_2021.csv`, poslednji ide do 30. 8. 2021). Svaki ima 21 kolonu: `datetime, temp, feelslike, dew, humidity, precip, precipprob, preciptype, snow, snowdepth, windgust, windspeed, winddir, sealevelpressure, cloudcover, visibility, solarradiation, solarenergy, uvindex, severerisk, conditions`. Fajlovi počinju UTF-8 BOM oznakom.
- **Rezolucija:** satna, ali nepravilna. Godišnji fajlovi imaju 8.744–8.779 redova, umesto 8.760, odnosno 8.784 za prestupnu 2020.
- **Mešoviti formati vremena:** ponoć je zapisana samo kao datum (`01-01-18`), a ostali sati kao `M/D/YY H:MM` (`1/1/18 1:00`). Godišnje oko 2.900 oznaka nije na pun sat (npr. `1:59`, `22:59`) i mora se zaokružiti na najbliži sat. Ima i 5–9 dupliranih oznaka po godini.
- **Prazne kolone:** `precipprob`, `preciptype` i `severerisk` su potpuno prazne, pa ih treba izbaciti (provereno: 0 vrednosti u svih 32.076 redova sva četiri fajla). Kolone `solarradiation` i `solarenergy` su prazne za celu 2018. i za oko 45 % redova kasnije. `windgust` je popunjen samo u oko 30 % redova.
- **Lažne vrednosti temperature:** pojavljuju se `-99.9`, `-60.0`, `65.0`, `99.9`, `999.0` i `55555537.2` (oko 10–13 po godini), uz 39–63 prazne vrednosti po godini. Takve vrednosti treba proglasiti nedostajućim i popuniti interpolacijom. U ostalim kolonama treba proveriti slično; na primer, `humidity` je 13 puta van opsega 0–100.
- Opseg realnih temperatura (od −16,4 °C zimi do 36,6 °C leti; 0,1. i 99,9. percentil −13,3 i 34,4 °C, bez šifri) ukazuje na kontinentalnu klimu.

### Posledice za odbranu i izbor ulaza

- **Sedmica odbrane** je 168 sati odmah posle 30. 8. 2021, dakle verovatno **31. 8. – 6. 9. 2021**. (U planu se reč „test“ koristi samo za testni skup iz odluke 4, avgust 2021.) Podaci su iz SAD-a (videti „Donete odluke“), pa je 6. 9. 2021. **Labor Day**, državni praznik. Bez oznake praznika model bi za taj dan prognozirao radni dan i promašio za oko 10 %.
- Za sedmicu odbrane stvarna potrošnja nije dostupna. Potrošnja prethodnog sata ili prethodnog dana poznata je samo za prvi dan horizonta. **Potrošnja u istom satu prethodne sedmice (pomak od 168 h) poznata je za svih 168 sati**, jer pada u već postojeće podatke.
- Odatle sledi preporučen skup ulaza:
  - meteorološki podaci za ciljani sat: `temp`, `feelslike`, `dew` i `humidity` (odluka 16);
  - kalendarske karakteristike: sat, dan u sedmici, mesec, vikend, praznik i polupraznik (odluka 14);
  - potrošnja sa pomakom od 168 h.

  Rekurzivna prognoza (gde se sopstvene prognoze vraćaju kao ulaz) nije neophodna.

## Izabrana tehnologija

Kriterijum je najjednostavnije rešenje koje i dalje ispunjava sve zahteve zadatka.

| Sloj | Alat | Razlog |
|---|---|---|
| Jezik | **Python 3.13** (postojeći `.venv`) | Rađen na vežbama, sve potrebne biblioteke su dostupne |
| Baza podataka | **SQLite** (standardni modul `sqlite3`) | Bez servera i instalacije, cela baza je jedan fajl |
| Pristup bazi | `sqlite3` + **pandas** (`read_sql`, `to_sql`) | Nije potreban ORM |
| Servisni sloj | **pandas**, **numpy**, **scikit-learn** (`StandardScaler`, MAPE), **holidays** (kalendar praznika, podrazumevano SAD) | Čišćenje, satna agregacija, ulazi modela, ocena greške |
| Neuronska mreža | **Keras** (TensorFlow) | Rađen na vežbama. Jednostavniji od PyTorch-a: nema ručne petlje treninga, a čuvanje i učitavanje modela su po jedna linija |
| Korisnički interfejs | **Streamlit** | Ima gotov izbor fajlova, izbor datuma, polja za hiperparametre, tabelu, grafik i dugme za preuzimanje CSV-a; sve u čistom Pythonu |

Instalacija:

```
pip install tensorflow pandas numpy scikit-learn streamlit holidays joblib
```

Struktura projekta, u kojoj se vidi višeslojna arhitektura:

```
app.py              ← korisnički interfejs (Streamlit), samo poziva servise
eksperimenti.py     ← skript za eksperimente iz odluke 4; poziva iste servise, ne menja models/ (odluka 15)
services/           ← uvoz i čišćenje, selekcija podataka, trening, prognoza (sva poslovna logika)
data_access/        ← funkcije za čitanje i pisanje u SQLite
data/potrosnja.db   ← baza
models/             ← verzije modela: model_v1/, model_v2/ … (model.keras, scaler.joblib, info.json); ništa se ne prepisuje (odluka 18)
exports/            ← CSV fajlovi prognoza, snimljeni automatski posle svakog pokretanja
simulacija/         ← zaseban radni folder za simulaciju odbrane, sa sopstvenim data/, models/ i exports/ (odluka 17)
```

`data/`, `models/` i `exports/` su u **radnom folderu**, koji je postavka aplikacije (podrazumevano koren projekta).

## Faze rada

Faze ispod opisuju tok rada. Implementacija je podeljena drugačije, na 10 faza za zasebne agente (odluka 20, [docs/faze](faze/README.md)).

### 1. Razumevanje i profilisanje podataka

- Ponoviti prebrojavanja iz odeljka „Nalazi“ u kodu i dopuniti ih proverom svih kolona vremenskih podataka.
- Zapisati nalaze i obrazložiti odluku za svaki korak čišćenja; ove odluke uključiti u kratak izveštaj.

**Rezultat:** dokumentovan pregled podataka i obrazložena pravila čišćenja, bez prećutnog popunjavanja ili izbacivanja podataka.

### 2. Projektovanje višeslojne aplikacije i baze

- Razdvojiti korisnički interfejs, servisni sloj, sloj za pristup podacima i bazu.
- U servisni sloj smestiti selekciju i pripremu podataka, obuku, prognozu i poslovna pravila, kako zahteva specifikacija.
- **Selekcija podataka** u ovom projektu obuhvata sledeće korake, i svi se rade u servisnom sloju:
  - izbor perioda: podaci za izabrani datumski opseg treninga ili prognoze;
  - izuzimanje perioda: izbacivanje korona-perioda iz treninga (odluka 4);
  - izbor sati: preskakanje sati sa NULL vrednošću i sati čiji ulaz „isti sat pre 7 dana“ nedostaje (odluka 3);
  - izbor ulaza modela: koje kolone iz baze ulaze u model (faza 4, odluke 16 i 19);
  - izbor relevantne prognoze: najnovija prognoza za svaki sat (odluke 5 i 9).
- Sloj za pristup podacima samo čita i piše u bazu (npr. „svi redovi između dva datuma“). Odluku o tome šta od pročitanog ide u model ili u prikaz donosi servisni sloj.
- Definisati šemu baze. Predlog:
  - tabela satne potrošnje;
  - tabela satnih meteoroloških podataka;
  - tabela prognoza sa vremenom izvršavanja i verzijom modela (odluka 18), tako da se poslednja prognoza za dati sat može izdvojiti kao relevantna;
  - dnevnik uvoza (naziv fajla, vreme uvoza, broj uvezenih, odbačenih i popunjenih vrednosti).
- Definisati uvoz tako da se nakon njega podaci za trening i prognozu čitaju iz baze, a ne neposredno iz izvornih CSV fajlova.

**Rezultat:** dogovorena arhitektura i šema baze pre implementacije funkcionalnosti.

### 3. Uvoz i priprema podataka

- Implementirati izbor i uvoz CSV fajlova za potrošnju (više dnevnih fajlova ili ceo folder) i za vremenske podatke.
- Parsirati sve formate vremenskih oznaka, zaokružiti ih na sat, ukloniti duplikate i svesti dane promene sata na 24 sata (odluka 2). Satne vrednosti označiti početkom sata (odluka 12).
- Primeniti pravila čišćenja iz odluke 3: odbacivanje nerealnih 5-minutnih vrednosti, svođenje na sate, interpolacija rupa do 6 sati i fizičke granice za vremenske podatke. Tri potpuno prazne kolone ne uvoziti (odluka 10).
- Duže rupe ostaviti prazne u bazi. Trening ih preskače, a prognoza ih popunjava prema pravilima iz odluke 11.
- Zapisati u bazu satne vrednosti potrošnje i **svih meteoroloških kolona koje imaju podatke**, a ne samo onih koje koristi model (odluka 10). Izbor ulaza modela pravi se u fazi 4.
- Proveriti uvoz opsega podataka i broj zapisa. Proveriti i da ponovni uvoz istih fajlova ne pravi duplikate (odluka 5).

**Rezultat:** ponovljiv uvoz koji omogućava da trening i prognoza koriste podatke iz baze.

### 4. Formiranje skupa za učenje i provera

- Ulazi: vremenski podaci za ciljani sat (osnovni skup `temp`, `feelslike`, `dew`, `humidity`; dozvoljene kolone prema odluci 16), kalendar (sat, dan u sedmici, mesec, vikend, praznik i polupraznik prema odluci 14) i potrošnja sa pomakom od 168 h (videti „Posledice za odbranu“). Ciklične karakteristike kodirati sinusom i kosinusom.
- Proseci potrošnje (npr. prosek prethodne poznate sedmice) **ne ulaze** u osnovni skup ulaza. Pomak od 168 h već daje modelu trenutni nivo potrošnje. Prosek se može probati kasnije kao eksperiment, samo ako MAPE na validaciji ne bude zadovoljavajući; tada ga treba precizno definisati i proveriti da je dostupan u trenutku prognoze.
- Ulazi potrošnje sa kraćim pomakom (24 h i manje) **ne koriste se**. Poznati su samo za prvi dan horizonta, a za ostale dane bi trebala rekurzivna prognoza ili zamena, koje plan ne predviđa. Pomak od 168 h pokriva svih 168 sati, a bez kratkih pomaka nema ni rizika od korišćenja podataka koji nisu dostupni u trenutku prognoze.
- Normalizovati ulaze `StandardScaler`-om, a izlaz samo deljenjem prosekom potrošnje iz trening skupa (odluka 13). Parametre skaliranja sačuvati uz model.
- Podeliti podatke hronološki prema odluci 4: trening do 31. 5. 2021, bez korona-perioda; validacija od 1. 6. do 31. 7. 2021; test od 1. 8. do 30. 8. 2021.
- Nedostajuće vrednosti tretirati prema odlukama 3 i 11: u treningu se preskaču sati bez potrošnje i sati bez ulaza „isti sat pre 7 dana“, a u prognozi se ulazi popunjavaju zamenom iz ranijih sedmica i popunjavanjem meteoroloških podataka.

**Rezultat:** reproduktibilan postupak pravljenja ulaza i ciljeva, sa proverom protiv curenja informacija iz budućnosti.

### 5. Neuronska mreža i trening

- Početi sa višeslojnim perceptronom (MLP) u Kerasu (`Sequential` sa `Dense` slojevima) koji za svaki sat daje jednu vrednost. Taj pristup se dobro uklapa u traženi izbor broja slojeva i neurona. Složeniju arhitekturu (npr. LSTM) razmatrati tek ako MLP ne zadovolji.
- Omogućiti korisniku izbor hiperparametara navedenih u zadatku: broj skrivenih slojeva, broj neurona za svaki sloj posebno (odluka 7), broj epoha, batch veličina, stopa učenja i aktivaciona funkcija.
- Ponuditi i izbor funkcije gubitka: `mae` ili `mape`, koja odgovara grešci kojom se ocenjuje odbrana. Obe rade ispravno zahvaljujući skaliranju izlaza deljenjem (odluka 13). Zadržati onu koja daje manji MAPE na validaciji. Podrazumevana je ona koja pobedi u eksperimentima (odluka 19); dok eksperimenti ne odluče, početna vrednost je `mae`.
- Omogućiti izbor vremenskog opsega za trening, opcionog perioda validacije i pokretanje treninga kroz interfejs, dugmetom „Trening“ (odluke 8 i 15).
- Eksperimente iz odluke 4 (više pokretanja, poređenje početka treninga, ocena na testu) izvoditi skriptom `eksperimenti.py`, ne kroz interfejs (odluka 15).
- Sačuvati istrenirani model kao **novu verziju** u `models/model_vN/` (odluka 18), bez prepisivanja postojećih. U istom folderu sačuvati i sve artefakte pripreme (`model.keras`, skaler ulaza i delilac izlaza u `scaler.joblib`, opis i listu ulaza u `info.json`) koji su neophodni da bi prognoza koristila isti postupak kao trening.
- Prikazati poruku „Trening uspješno izvršen“ (doslovno, odluka 8) tek nakon što je čuvanje modela završeno.

**Rezultat:** istrenirani model i pripadajući artefakti spremni za kasniju prognozu, bez treninga na odbrani.

### 6. Prognoza, skladištenje i izvoz

- Omogućiti izbor početnog datuma i trajanja prognoze od jednog do sedam dana. Prognoza se pokreće dugmetom „Pokreni prognozu“ (odluka 8). Podrazumevani početni datum je prvi dan posle poslednjih podataka o potrošnji (odluka 11).
- Učitati ulaze za prognozu iz baze, a model iz izabrane verzije (podrazumevano najnovija, odluka 18).
- Proveriti da se prognoza odnosi na tražene sate i da koristi samo ulaze dostupne u trenutku prognoze.
- Pre pokretanja modela proveriti da li postoje svi ulazi i primeniti pravila za nedostajuće ulaze iz odluke 11: zamenu potrošnje ranijim sedmicama i ograničenje horizonta na raspoložive meteorološke podatke.
- Upisati rezultate u bazu i omogućiti da se za isti datum izvrši nova prognoza; poslednja izvršena prognoza treba da bude tretirana kao relevantna.
- Posle svakog pokretanja prognozu automatski izvesti u CSV u folder `exports/`, sa kolonama `Datum i vrijeme` i `Prognozirano opterećenje` (odluka 8). Ponuditi i dugme za preuzimanje tog fajla.
- Napraviti posebnu karticu „Prikaz“ sa sopstvenim izborom opsega, tabelom, grafikom i izvozom prikazanih podataka u CSV (odluka 9).

**Rezultat:** prognoze su sačuvane, pregledne i izvozive.

### 7. Provera odbrambenog scenarija

- Pripremiti postupak za uvoz `weather_test.csv` (isti format i iste nepravilnosti kao trening fajlovi) i korišćenje već istreniranog modela.
- Učitati `forecast_template.csv` i popuniti samo vrednosti u koloni `Load`.
- Sačuvati izlaz kao `Prezime_Ime_BrojIndeksa.csv`, bez menjanja kolona `DateTime,Load`, redosleda sati, decimalne tačke ili broja od 168 redova.
- Proveriti da izlaz sadrži tačno 168 predikcija i da se vremenske oznake poklapaju sa obrascem. Ako obrazac sat označava krajem, primeniti pomeranje iz odluke 12.
- Lokalno simulirati ceo tok odbrane u zasebnom radnom folderu `simulacija/`, sa sedmicom 24–30. 8. 2021. kao „sedmicom odbrane“, i izračunati MAPE prema odluci 6 (odluka 17). Okvirni cilj je MAPE od oko 3–6 %.

**Rezultat:** unapred proverljiv postupak predaje prognoze u traženom formatu.

### 8. Izveštaj i završna provera

- Sažeti probleme pronađene u podacima (odeljak „Nalazi“) i način njihove obrade.
- Dokumentovati izabrane ulazne promenljive, način podele podataka, model i parametre korišćene za finalni trening.
- Proći ceo tok: uvoz → baza → trening → čuvanje modela → uvoz novih vremenskih podataka → prognoza → prikaz/izvoz.
- Pre odbrane istrenirati finalni model prema odluci 4 (od početka pobedničkog eksperimenta do 30. 8. 2021, bez korona-perioda) i zapisati broj verzije finalnog modela (odluka 18), da bi se na odbrani izabrala upravo ta verzija.

## Donete odluke

### 1. Region podataka: SAD

Podaci su iz SAD-a, a ne iz Srbije. Zaključak se zasniva na tri nezavisna dokaza:

- **Pomeranje sata:** dani od 23 i 25 sati padaju na američke datume (druga nedelja u martu, prva nedelja u novembru). Na evropske datume (poslednja nedelja u martu i oktobru) dani su obične dužine.
- **Ponašanje na praznicima:** meren je odnos prosečne potrošnje od 07 do 10 h i od 03 do 05 h; radnim danom je oko 1,30, a nedeljom oko 1,10. Na američke praznike (Thanksgiving, Labor Day, Memorial Day, 4. jul, 25. 12.) odnos pada na 1,09–1,15, kao nedeljom. Na srpske praznike (7. 1, Sretenje, Uskrs, 2. 5, 11. 11.) je u proseku 1,31–1,39 (pojedinačni dani 1,23–1,41), kao susednim radnim danima. Izuzetak je Uskrs 2020, koji pada u period korona-zatvaranja. Kanadski praznici se takođe ponašaju kao radni dani, pa Kanada otpada.
- **Format datuma:** `MM/DD/YYYY`, a temperature od oko −16 °C do 37 °C odgovaraju severoistoku SAD-a.

**Posledice:**

- Praznici se uzimaju iz američkog kalendara (biblioteka `holidays`). Koji se dani računaju kao praznici, a koji kao polupraznici, određuje odluka 14.
- Zemlja za kalendar praznika je **podesiva postavka** (podrazumevano `US`), a ne fiksna vrednost u kodu. Promena zahteva samo novo treniranje.
- Podaci za odbranu su po zadatku nastavak iste serije (7 dana posle poslednjeg dana trening skupa), pa se odnose na isti sistem i isti region.
- U izveštaju navesti dokaze za region.

### 2. Pomeranje sata: lokalno vreme, svaki dan tačno 24 sata

Svi podaci ostaju u lokalnom vremenu, a svaki dan se svodi na tačno 24 sata:

- **novembar (25 sati):** dva sata 01:00 spajaju se u jedan, kao prosek oba. U fajlu potrošnje oznake `01:00`–`01:55` ne čine dva uzastopna bloka, već se javljaju **naizmenično, u parovima** (`01:00`, `01:00`, `01:05`, `01:05` … `01:55`, `01:55`). Prvi red svakog para je pre pomeranja i nastavlja niz od `00:55`, a drugi je posle pomeranja i nastavlja se u `02:00` (npr. 2018: `00:55` 1.823, par `01:00` 1.815 i 1.742, `02:00` 1.679). Provereno za 4. 11. 2018, 3. 11. 2019. i 1. 11. 2020. Za prosek sata redosled nije bitan. U vremenskim podacima postoje dva reda `1:00`.
- **mart (23 sata):** nedostajući sat 02:00 popunjava se linearnom interpolacijom između 01:00 i 03:00.

**Razlog:** ovo je najjednostavnije rešenje, a ljudi se ponašaju po lokalnom satu, pa je dnevni obrazac potrošnje stabilniji nego u UTC-u. Baza, interfejs i CSV izvoz prikazuju lokalno vreme. Sedmica odbrane (31. 8. – 6. 9. 2021) nema promenu sata, pa odluka ne utiče na format predaje. Ova dva sata godišnje treba navesti u izveštaju kao veštački dobijene vrednosti.

### 3. Čišćenje podataka: pragovi i rupe

**Nerealne 5-minutne vrednosti potrošnje.** Vrednost je nevažeća ako važi bilo šta od sledećeg:

- prazna je ili je ≤ 0;
- odstupa više od **20 %** od medijane važećih susednih tačaka u okolini od ±30 minuta (±6 tačaka);
- deo je niza od **6 ili više istih vrednosti** zaredom („zaglavljen“ merač, 30+ minuta).

*Obrazloženje:* normalna tačka odstupa od suseda manje od 2 % (99,9 % tačaka), a sve greške više od 15 % (180 od 182 više od 30 %). Pravilo hvata svih 88 vrednosti iznad 6.000 i svih 60 ispod 500. Hvata i 32 skoka unutar „normalnog“ opsega koje fiksne granice ne bi uhvatile (npr. 5.941 u 4:35, uz okolinu od 1.790). Nizova istih vrednosti ima 7; najduži traje oko 6 sati (11. 1. 2019).

**Svođenje na sate.** Satna vrednost je prosek važećih 5-minutnih tačaka tog sata. Sat se smatra nedostajućim ako ima manje od **6** važećih tačaka. Normalan sat ima 12 tačaka; sati sa manje od 6 važećih tačaka su retki (18: 7 ima manje od 6 redova u fajlu, a 11 gubi tačke zbog pravila iznad).

**Rupe u satnoj potrošnji.** Posle čišćenja nedostaje 308 sati u 18 rupa: 12 rupa do 6 h (24 sata) i 6 dužih (284 sata).

- **Rupe do 6 sati:** linearna interpolacija.
- **Duže rupe** (8, 12, 24, 24, 48 i 168 h): ne popunjavaju se. Ti sati ostaju prazni (NULL) u bazi i preskaču se u treningu. Preskače se i svaki sat kome bi oni trebali kao ulaz „isti sat pre 7 dana“. Gubitak je oko 2–3 % podataka, ali model ne uči na izmišljenim vrednostima.
- Poslednja sedmica trening podataka (24–30. 8. 2021), koja je izvor ulaza za odbranu, nema rupa.

**Vremenski podaci.**

- **Fizičke granice:** temperatura i `feelslike` od −40 do 45 °C, `humidity` od 1 do 100 % (donja granica promenjena sa 0 posle faze 1, odluka 10). Granice za ostale uvezene numeričke kolone su u odluci 10. Vrednosti van granica, uključujući šifre `-99.9`, `-60`, `65`, `99.9`, `999` i `55555537.2`, proglasiti nedostajućim.
- **Duplikati:** ako se posle zaokruživanja na sat isti sat javi više puta, numeričke kolone dobijaju **prosek** duplikata, a `winddir` i `conditions` prvu vrednost (odluka 10). Provereno: duplikata je 5–9 godišnje i svi su ili tačne kopije reda (prosek daje istu vrednost) ili dva sata 01:00 na dan promene sata u novembru (razlika najviše 0,4 °C; prosek kao za potrošnju u odluci 2). Zaokruživanje ne pravi nove sudare (npr. `1:59` i `2:00`).
- **Nagle promene se ne diraju:** svih 7 padova temperature većih od 8 °C u jednom satu su letnje večeri (oluje), dakle realne promene.
- **Rupe u temperaturi:** 302 sata, od toga 249 rupa od jednog sata, plus rupe od 2, 5, 12 i 30 sati. Za trening važi isto pravilo kao za potrošnju (do 6 h interpolacija, duže rupe se preskaču).
- **Kod prognoze, pa i na odbrani,** svaki sat **unutar uvezenog meteorološkog perioda** mora se popuniti u kolonama koje model koristi (odluka 16), bez obzira na dužinu rupe: interpolacijom, a na krajevima najbližom važećom vrednošću. Uvezeni period traje od prvog do poslednjeg sata koji ima red u bazi, čak i ako su vrednosti u tom redu proglašene nevažećim. Van tog perioda popunjava se najviše 6 sati; duže od toga se ne popunjava (odluka 11). Tako aplikacija uvek daje svih 168 vrednosti, čak i ako `weather_test.csv` ima iste greške kao trening fajlovi.

**Implementacija:** svi pragovi (20 %, 6 tačaka, 6 istih vrednosti, 6 sati, fizičke granice) su konstante na jednom mestu u kodu. Broj odbačenih i popunjenih vrednosti se beleži pri uvozu i navodi u izveštaju.

### 4. Raspon podataka za trening i validaciju

**Podela tokom rada na projektu (hronološka, tri skupa):**

| Skup | Period | Upotreba |
|---|---|---|
| **Trening** | od 1. 1. 2018. do 31. 5. 2021, bez korona-perioda | učenje modela |
| **Validacija** | od 1. 6. do 31. 7. 2021. | izbor hiperparametara i funkcije gubitka, poređenje treninga od 2018. i od 2019. |
| **Test** | od 1. 8. do 30. 8. 2021. | jedna konačna ocena izabranog modela; ovaj MAPE ide u izveštaj |

- **Validacija** sadrži najnovije podatke pre testa, leto i ponašanje posle korone. U njoj je i 4. jul, koji 2021. pada u nedelju, pa je neradni dan ponedeljak 5. jul. Tako se proverava i oznaka praznika, uključujući pomerene (*observed*) praznike.
- **Test** je najbliži sedmici odbrane (kraj leta, odmah pre 31. 8). Koristi se tek kada su svi izbori završeni i ne služi za podešavanje. Ako se posle pogleda na test nešto menja u modelu, test više nije nezavisan, i to se mora navesti u izveštaju.
- **Razlog za poseban test:** parametri se biraju po rezultatu na validaciji, pa je MAPE validacije pomalo optimističan. Test daje nepristrasnu ocenu.
- MAPE se računa za ceo period i **po 7-dnevnim prozorima** (oko 8 prozora u validaciji i 4 u testu). Svaki prozor je proba odbrane: prognoza samo iz vremenskih podataka, kalendara i potrošnje pre 7 dana. Lokalna simulacija odbrane (faza 7, odluka 17) koristi sedmicu 24–30. 8. 2021, ali služi za proveru toka, a ne kao ocena modela.

**Korona-period od 15. 3. do 31. 5. 2020. isključuje se iz treninga.** To je oko 11 sedmica netipičnog ponašanja (potrošnja radnim danom oko 20 % niža, bez jutarnjeg skoka), koje se ne očekuje u sedmici odbrane. Period se vodi kao lista „izuzetih perioda“ u kodu, a podaci ostaju u bazi.

**Trajni pad nivoa od 2020. ne rešava se posebno.** Ulaz „potrošnja pre 7 dana“ modelu daje trenutni nivo.

**Početak treninga: 2018. ili 2019.** Kao eksperiment uporediti trening od 1. 1. 2018. i trening od 1. 1. 2019. (kraj je u oba slučaja 31. 5. 2021, bez korona-perioda):

- Svaki eksperiment pokrenuti **3 puta**, sa različitim početnim vrednostima (*seed*), i porediti **prosečan MAPE na validaciji**. Rezultat Keras modela varira od pokretanja do pokretanja, pa jedno pokretanje nije dovoljno.
- 2019. se bira samo ako je **jasno i dosledno bolja**, za bar **0,3 procentna poena** prosečnog MAPE-a. U suprotnom ostaje 2018.
- **Prednosti 2019:** svežiji obrasci ponašanja i manje loših podataka (najgori dani i prazan `solarradiation` su u 2018).
- **Mane 2019:** oko 30 % manje primera za trening i manje primera svakog praznika. Za Labor Day, koji pada u sedmicu odbrane, model bi imao 2 primera umesto 3. Zato 2018. ostaje podrazumevani izbor, osim ako 2019. nije jasno bolja.
- Rezultate svih pokretanja i izbor navesti u izveštaju. Eksperimenti se izvode skriptom `eksperimenti.py` (odluka 15).

**Finalni model za odbranu:** isti hiperparametri i **isti početak kao pobednički eksperiment** (1. 1. 2018. ili 1. 1. 2019), a kraj je **30. 8. 2021**, bez korona-perioda. Tako se predaje upravo onaj izbor podataka koji je proveren na validaciji i testu. Validacija i test služe samo za izbor i ocenu modela; poslednji meseci su najvažniji za finalni model, pa se u finalnom treningu ne izostavljaju.

**Broj epoha i početna vrednost (seed) za finalni model:**

- Za pobedničku kombinaciju zabeležiti epohu sa najmanjom greškom validacije u svakom od 3 pokretanja. Finalni trening koristi **medijanu** te tri epohe (npr. za 35, 48 i 41 uzima se 41). Medijana se ne pomera zbog jednog neobičnog pokretanja.
- Početna vrednost je **konstanta u servisnom sloju** (npr. `SEED = 42`) i postavlja se za numpy, TensorFlow i Python `random`. Isti podaci i isti hiperparametri tada daju isti model, pa se finalni trening može ponoviti. Eksperimenti koriste 3 različite početne vrednosti (npr. 42, 43 i 44).
- TensorFlow na nekim računarima ni uz fiksnu početnu vrednost ne daje bit po bit isti rezultat, ali su razlike zanemarljive.
- U izveštaju navesti najbolje epohe sva 3 pokretanja, medijanu i početnu vrednost finalnog modela.

### 5. Ponovni uvoz i verzionisanje

- **Merenja (potrošnja i vreme): zamena.** Ključ je satna vremenska oznaka. Ako sat već postoji, nova vrednost zamenjuje staru (`INSERT … ON CONFLICT DO UPDATE`), pa u bazi uvek postoji tačno jedan red po satu. Ovo je bezbedno jer svaki dnevni fajl potrošnje sadrži samo svoj dan (provereno za svih 1.329 fajlova), pa ponovni uvoz jednog dana ne utiče na susedne dane. Dvostruki uvoz `weather_test.csv` na odbrani ništa ne kvari. NULL iz uvoza ne briše postojeću vrednost (odluka 33).
- **Prognoze: čuvaju se sve verzije.** Svako pokretanje prognoze dobija vreme izvršavanja, a prikaz i izvoz uzimaju najnoviju prognozu za svaki sat, kako zadatak zahteva.
- **Dnevnik uvoza:** za svaki uvoz se beleže naziv fajla, vreme i broj uvezenih, odbačenih i popunjenih vrednosti. Ti brojevi se koriste u izveštaju o čišćenju.
- Pravila čišćenja rade nad 5-minutnim podacima tokom uvoza, a u bazu se upisuje samo satni rezultat, kako zadatak traži.

### 6. Računanje MAPE-a

- MAPE se računa **samo nad satima u kojima postoje i stvarna vrednost i prognoza**, a stvarna vrednost je veća od nule. Ostali sati se preskaču. U praksi nula ne postoji u satnim podacima: nule i negativne vrednosti su 5-minutne greške koje se odbacuju pri uvozu (odluka 3). Nedostaju samo sati iz dužih rupa.
- Uz MAPE se uvek prikazuje **broj sati N** nad kojima je izračunat, npr. „MAPE 4,2 % (N = 165 od 168)“.
- Ako nijedan sat nema stvarnu vrednost, prikazuje se poruka „nema ostvarenih podataka“. To je slučaj na odbrani, gde MAPE računa profesor.
- Uz MAPE se prikazuje i **MAE** (prosečna apsolutna greška u jedinicama potrošnje).
- MAPE se koristi na validacionom i testnom skupu posle treninga i u uporednom prikazu prognoziranih i ostvarenih vrednosti. Obe funkcionalnosti su opcione u zadatku, ali su potrebne za izbor modela.

### 7. Broj neurona: bira se za svaki sloj posebno

- Korisnik prvo bira broj skrivenih slojeva. Ispod se zatim pojavi isto toliko polja, po jedno za broj neurona u svakom sloju.
- Podrazumevane vrednosti se sužavaju (npr. 64 → 32). Ko želi isti broj u svim slojevima, upiše isti broj u svako polje.

**Razlog:**

- Ovaj izbor pokriva oba tumačenja zahteva „broj neurona po sloju“ iz zadatka.
- Omogućava mrežu koja se sužava, a takva mreža obično radi bolje kada ulaza ima mnogo.
- U Streamlitu traži samo nekoliko linija koda.

### 8. Tekstovi iz zadatka prepisuju se doslovno

Svaki tekst koji zadatak doslovno navodi koristi se u aplikaciji tačno onako kako piše u zadatku (ijekavski), iako je ovaj plan pisan ekavski:

| Mesto | Tekst |
|---|---|
| Dugme za pokretanje treninga | „Trening“ |
| Poruka posle treninga | „Trening uspješno izvršen“ |
| Dugme za pokretanje prognoze | „Pokreni prognozu“ |
| Kolone CSV izvoza prognoze | `Datum i vrijeme`, `Prognozirano opterećenje` |
| Fajl za odbranu | kolone `DateTime,Load` iz obrasca, naziv `Prezime_Ime_BrojIndeksa.csv` |

- Svi ovi tekstovi su konstante na jednom mestu u kodu.
- CSV izvoz prognoze se čuva kao UTF-8 sa BOM oznakom (`encoding="utf-8-sig"`), da bi Excel ispravno prikazao „ć“. Separator je zarez, a decimalni znak tačka, isto kao u obrascu za odbranu.
- Fajl za odbranu zadržava tačan format obrasca (faza 7). Ovo pravilo ga ne menja.

**Razlog:** zadatak propisuje ove tekstove, a profesor ih može proveriti. Razlika od jednog slova („vreme“ i „vrijeme“) nije vredna rizika.

### 9. Izvoz posle prognoze i poseban prikaz

Zadatak traži dve odvojene stvari: izvoz u CSV odmah posle prognoze i posebnu opciju za prikaz izabranog opsega, čiji se prikazani podaci mogu izvesti. Interfejs zato ima zasebne kartice „Uvoz“, „Trening“, „Prognoza“ i „Prikaz“.

**Kartica „Prognoza“:**

- Posle dugmeta „Pokreni prognozu“ rezultat se upisuje u bazu i **automatski** snima u CSV u folder `exports/`. Naziv fajla sadrži početni datum, broj dana i vreme izvršavanja.
- Uz to se nudi i dugme za preuzimanje istog fajla.

**Kartica „Prikaz“:**

- Ima sopstveni izbor opsega (od–do), nezavisan od poslednje pokrenute prognoze.
- Za svaki sat u opsegu iz baze se uzima **najnovija** prognoza (odluka 5). Prikaz zato može da kombinuje više pokretanja.
- Prikazuju se tabela i linijski grafik.
- Dugme „Izvezi CSV“ izvozi tačno prikazane redove, sa kolonama i formatom iz odluke 8.
- Ako u opsegu nema prognoza, prikazuje se poruka o tome. Ako ih ima samo za deo opsega, prikazuju se postojeći sati i broj sati sa prognozom (npr. „prikazano 72 od 168 sati“).

**Podela po slojevima:** obe kartice samo pozivaju servise. Servisni sloj vraća najnoviju prognozu za opseg i pravi CSV, a sloj za pristup podacima čita iz baze.

**Razlog:**

- Zadatak kaže da se prognoza izvozi „nakon izvršene prognoze“, a ne tek na klik, pa je potrebno automatsko snimanje. Aplikacija radi lokalno, pa je `exports/` na disku korisnika.
- Prikaz je u zadatku posebna funkcionalnost sa sopstvenim izborom opsega, pa ima i posebnu karticu.

### 10. Meteorološke kolone u bazi: sve koje imaju podatke

U bazu se upisuju sve meteorološke kolone koje imaju podatke. Model koristi samo neke od njih, ali se taj izbor pravi pri formiranju ulaza (faza 4, odluka 16), a ne pri uvozu.

| Kolone | Obrada pri uvozu |
|---|---|
| `temp`, `feelslike`, `dew`, `humidity`, `precip`, `snow`, `snowdepth`, `windspeed`, `sealevelpressure`, `cloudcover`, `visibility`, `uvindex` | Upisuju se. Primenjuju se fizičke granice i interpolacija rupa do 6 h (odluka 3). |
| `windgust`, `solarradiation`, `solarenergy` (delimično prazne) | Upisuju se, a prazni sati ostaju NULL i ne popunjavaju se (npr. `windgust` nedostaje u oko 70 % redova). |
| `winddir` (ugao 0–360°) | Upisuje se, ali se ne uprosečava i ne interpolira, jer bi prosek 350° i 10° dao pogrešnih 180°. Kod duplikata se uzima prva vrednost. |
| `conditions` (tekst) | Upisuje se kao tekst. Kod duplikata se uzima prva vrednost. |
| `precipprob`, `preciptype`, `severerisk` | Ne upisuju se jer su potpuno prazne u svim trening fajlovima. Navode se u izveštaju i dnevniku uvoza kao pronađene i izbačene kolone. |

- Uvoz preskače kolone koje nisu u šemi. Tako uvoz `weather_test.csv` ne pada ni ako su u njemu ove tri kolone popunjene ili ako ima neku dodatnu kolonu.
- **Fizičke granice** (potvrđeno 10. 12. 2026, posle faze 1; obrazloženje i broj odbačenih vrednosti su u odeljku 5 izveštaja profilisanja). Par (min, max), krajevi uključeni:

  | Kolona | Min | Max | Jedinica |
  |---|---:|---:|---|
  | `temp`, `feelslike` | −40 | 45 | °C |
  | `humidity` | 1 | 100 | % |
  | `dew` | −40 | 45 | °C |
  | `precip` | 0 | 305 | mm za sat |
  | `snow` | 0 | 30 | cm za sat |
  | `snowdepth` | 0 | 500 | cm |
  | `windspeed` | 0 | 250 | km/h |
  | `windgust` | 0 | 410 | km/h |
  | `winddir` | 0 | 360 | ° |
  | `sealevelpressure` | 870 | 1.085 | hPa |
  | `cloudcover` | 0 | 100 | % |
  | `visibility` | 0 | 300 | km |
  | `solarradiation` | 0 | 1.400 | W/m² |
  | `solarenergy` | 0 | 5 | MJ/m² za sat |
  | `uvindex` | 0 | 15 | indeks |

  Donja granica je fizička (nenegativna veličina, ugao, procenat), a gornja je fizički ili klimatski maksimum sa velikom rezervom, tako da odbacuje šifre (999, 55555537,2, −99,9, −1), a ne dira stvarne ekstreme. Za `humidity` je donja granica 1, jer u podacima ima 7 izolovanih nula, a relativna vlažnost od 0 % se u prirodi ne javlja (najmanja stvarna vrednost u podacima je 8,12 %). U trening podacima granice odbacuju 42 vrednosti `temp`, 20 vrednosti `humidity` i 15 vrednosti `windspeed` (sve −1); ostale kolone nemaju vrednosti van granica.
- **Pogrešna epizoda snega 9–10. 2. 2020** (potvrđeno 10. 12. 2026): `snow` je 24 sata po 10,49 cm, a `snowdepth` raste do 251,99 cm (van epizode najviše 36,3 cm), pri +0,5 … +6,1 °C. Granice je ne hvataju, jer je svaka vrednost sama po sebi moguća. **Uvoz je ne dira:** `snow` i `snowdepth` nisu ulazi modela (odluka 16). Nalaz se navodi u izveštaju. Ako se u eksperimentima (faza 7) te kolone probaju kao ulaz, ova dva dana se izuzimaju.

**Razlog:**

- Zadatak traži da se u bazu upiše „svaki pojedinačan nezavisan i zavisan podatak“. Izostavljanje potpuno praznih kolona je lako obrazložiti, a izostavljanje kolona sa podacima nije.
- Ako se kasnije pokaže da neka kolona pomaže modelu, ona je već u bazi i ponovni uvoz nije potreban.
- Prazne kolone modelu ne znače ništa. Model iz njih ne može ništa naučiti, a vrednosti koje bi se pojavile samo u podacima za odbranu ne bi mogao da koristi, jer ulazi na prognozi moraju biti isti kao na treningu.

### 11. Nedostajući ulazi pri prognozi

Model za svaki sat traži meteorološke podatke za taj sat i potrošnju u istom satu pre 7 dana. Zadatak dozvoljava prognozu od bilo kog početnog datuma, pa neki od ovih ulaza ponekad nedostaju.

**Potrošnja pre 7 dana:**

- Ova vrednost nedostaje u dva slučaja:
  - početni datum pada odmah posle duže rupe, npr. prognoza od 8. 4. 2021, posle sedmice 1–7. 4. bez podataka;
  - početni datum je više od jednog dana posle poslednjih podataka o potrošnji, pa se za kasnije dane horizonta potrošnja pre 7 dana još ne zna.
- Tada se uzima isti sat istog dana u sedmici iz ranijih sedmica: pre 14 dana, pa pre 21, i najdalje pre 28 dana. Zamena ima isto značenje kao pravi ulaz, samo je manje sveža.
- Posle prognoze prikazuje se koliko sati je dobilo zamenu, npr. „za 24 od 168 sati korišćena je potrošnja od pre 14 dana“.
- Ako ni u poslednje 4 sedmice nema podatka za neki sat, prognoza se ne pokreće i prikazuje se poruka sa razlogom.

**Meteorološki podaci:**

- Uvezeni meteorološki period traje od prvog do poslednjeg sata koji ima red u bazi, čak i ako su vrednosti u tom redu proglašene nevažećim.
- Unutar tog perioda svaki sat se popunjava kao u odluci 3, bez obzira na dužinu rupe. Popunjavaju se samo kolone koje model koristi (lista ulaza sačuvana uz model, odluka 16); ostale mogu ostati prazne. Tako odbrana daje svih 168 vrednosti i ako `weather_test.csv` ima pogrešne ili prazne vrednosti.
- Van tog perioda popunjava se najbližom vrednošću najviše 6 sati.
- Ako horizont izlazi iz uvezenog perioda za više od 6 sati, prognoza se ne pokreće. Prikazuje se poruka, npr. „meteorološki podaci postoje do 6. 9. 2021. 23:00, izaberite manji broj dana“.
- Razlog za ovo ograničenje: inače bi se ista temperatura prepisala na više celih dana, a takva prognoza nema smisla.

**Zajedničko:**

- Sve provere radi servisni sloj **pre** pokretanja modela. Odbijena prognoza ne ostavlja trag u bazi ni u `exports/`.
- Podrazumevani početni datum u kartici „Prognoza“ je prvi dan posle poslednjih podataka o potrošnji. Na odbrani je to 31. 8. 2021.
- Na odbranu ova pravila ne utiču: potrošnja za 24–30. 8. 2021. postoji bez rupa, a `weather_test.csv` pokriva svih 168 sati.

### 12. Oznaka sata: sat se označava svojim početkom

Dan traje od 00:00 do 23:59:59. Svaki satni podatak dobija oznaku sata u kome počinje:

- `00:00` je sat od 00:00 do 00:59, a `23:00` je poslednji sat dana (23:00–23:59).
- **Potrošnja:** satna vrednost sa oznakom `HH:00` je prosek važećih 5-minutnih tačaka od `HH:00` do `HH:55` (odluka 3).
- **Vreme:** meteorološki podaci su trenutna očitavanja. Očitavanje zaokruženo na `HH:00` ide u isti red kao potrošnja sa oznakom `HH:00`.
- Svaki dan u bazi, interfejsu i CSV izvozu ima tačno 24 oznake, od `00:00` do `23:00`, i nijedna ne prelazi u sledeći dan.

**Razlog:** oba izvora već dele dan ovako. Dnevni fajl potrošnje ide od `00:00:00` do `23:55:00`, a meteorološki podaci za dan počinju u ponoć i završavaju se oko `23:00` istog dana. Zato nije potrebno pomeranje.

**Odbrana:** pre popunjavanja proveriti da oznake u `forecast_template.csv` idu od 31. 8. 2021. 00:00 do 6. 9. 2021. 23:00. Ako obrazac sat označava krajem (od 01:00 do 24:00, odnosno do 7. 9. 00:00), oznake se pomeraju za jedan sat samo pri popunjavanju obrasca. Model i baza se ne menjaju.

### 13. Skaliranje: ulazi `StandardScaler`-om, izlaz samo deljenjem

- **Ulazi** se skaliraju `StandardScaler`-om (oduzimanje proseka i deljenje standardnom devijacijom), sa parametrima iz trening skupa.
- **Izlaz** (potrošnja) se samo **deli prosekom potrošnje iz trening skupa**, bez oduzimanja. Vrednost od oko 2.350 postaje oko 1,0, a cela serija je otprilike 0,6–1,9: sve vrednosti su pozitivne i daleko od nule.
- Delilac se čuva uz skaler ulaza u `scaler.joblib`, u folderu verzije modela (odluka 18). Prognoza se pre upisa u bazu i prikaza množi njime.

**Razlog:** `StandardScaler` bi izlaz pomerio oko nule, a neke vrednosti bi postale negativne. Funkcija gubitka `mape` deli grešku stvarnom vrednošću, pa bi se u treningu delilo brojevima bliskim nuli; gubitak bi skakao u ogromne vrednosti i ne bi imao veze sa stvarnim MAPE-om. Procentualna greška se ne menja kada se sve vrednosti podele istim brojem, pa je `mape` u treningu tačno MAPE kojim se ocenjuje odbrana. `mae` i dalje radi normalno, samo je greška izražena u delovima proseka.

### 14. Praznici i polupraznici

Ne računaju se svi američki savezni praznici kao neradni dani. Izbor je zasnovan na istom odnosu potrošnje kao u odluci 1 (prosek 07–10 h prema proseku 03–05 h): radni dan oko 1,30–1,40, nedelja oko 1,10.

| Grupa | Dani | Izmereni odnos | Ulaz modela |
|---|---|---|---|
| **Praznik** | Nova godina, Memorial Day, 4. jul, Labor Day, Thanksgiving, Božić (25. 12), uključujući pomerene (*observed*) dane, npr. petak 3. 7. 2020. | 1,06–1,15, kao nedelja | `praznik` = 1 |
| **Polupraznik** | MLK Day, Presidents' Day, dan posle Thanksgivinga | 1,17–1,25 | `polupraznik` = 1 |
| **Običan dan** | Columbus Day, Veterans Day, Juneteenth, 24. 12, 31. 12. | 1,21–1,33, blizu ili jednako susednom radnom danu | oba ulaza 0 |

- Spiskovi se biraju **po nazivu** iz biblioteke `holidays` i drže se kao konstante na jednom mestu u kodu. Dan posle Thanksgivinga se računa u kodu, jer ga biblioteka nema.
- Ulaz `polupraznik` je jedna kolona više. Ako se ne pokaže korisnim na validaciji, izbacuje se.
- Ova podela važi za SAD. Ako se u postavci zemlje (odluka 1) izabere druga zemlja, ceo spisak njenih praznika ide u `praznik`, a `polupraznik` je uvek 0.
- Na odbrani je važan samo Labor Day (6. 9. 2021), koji je u grupi „Praznik“.

**Razlog:** ceo spisak iz biblioteke označio bi kao praznike i dane koji se ponašaju kao radni (npr. Veterans Day i Juneteenth 2021, koji pada u validaciju), pa bi model naučio pogrešan obrazac. Polupraznici su između radnog dana i nedelje, pa ih ne treba svrstati ni u jednu od te dve grupe. Izmerene odnose navesti u izveštaju.

### 15. Trening u aplikaciji i eksperimenti u posebnom skriptu

**Kartica „Trening“ u aplikaciji** pokriva ono što zadatak propisuje, uz jedan opcioni dodatak:

- izbor perioda treninga (od–do) i hiperparametara (odluka 7, faza 5), pa dugme „Trening“;
- korona-period se uvek izuzima (odluka 4);
- **opcioni period validacije**: ako je zadat, posle treninga se prikazuju MAPE i MAE na njemu (odluka 6) i epoha sa najmanjom greškom validacije. Za finalni trening validacija se ostavlja praznom;
- jedno pokretanje daje jedan model, koji se čuva kao nova verzija u `models/model_vN/` (odluka 18), i tek tada se prikazuje „Trening uspješno izvršen“ (odluka 8).

**Skript `eksperimenti.py`** izvodi istraživanje iz odluke 4: podelu na trening, validaciju i test, 3 pokretanja po eksperimentu, poređenje početka treninga od 2018. i od 2019, izbor hiperparametara i funkcije gubitka i jednu konačnu ocenu na testu.

- Poziva **iste funkcije servisnog sloja** kao aplikacija, pa su priprema podataka, trening i ocena isti.
- **Ne čuva model u `models/`**, pa ne može slučajno da prepiše finalni model. Rezultate svih pokretanja upisuje u CSV tabelu za izveštaj.

**Razlog:** zadatak u interfejsu traži samo izbor opsega, hiperparametre, dugme „Trening“, čuvanje modela i poruku. Greška na validacionom skupu je opciona dodatna funkcionalnost, a podela na validaciju i test je „po želji, za potrebe istraživanja“. Ne traži se da ide kroz interfejs. Ponavljanje 3 × 2 treninga i ocenu na testu ne treba raditi ručno, kroz dugmad. Skript ih radi ponovljivo, a pošto koristi servisni sloj, poštuje i višeslojnu arhitekturu.

### 16. Meteorološki ulazi modela: samo potpuno popunjene kolone

Popunjenost kolona po godinama (provereno na sva četiri fajla):

| Kolone | Popunjenost | Može biti ulaz modela |
|---|---|---|
| `temp`, `feelslike`, `dew`, `humidity`, `precip`, `snow`, `snowdepth`, `windspeed`, `sealevelpressure`, `cloudcover`, `visibility`, `uvindex` | 97,6–100 % svake godine | da |
| `windgust` | 28–30 % | ne |
| `solarradiation`, `solarenergy` | 0 % u 2018, 54–59 % kasnije | ne |
| `winddir` (ugao), `conditions` (tekst) | pune, ali se ne popunjavaju niti uprosečavaju (odluka 10) | ne |

- **Osnovni skup ulaza:** `temp`, `feelslike`, `dew` i `humidity`.
- **Eksperiment:** ostale kolone iz prvog reda (npr. `cloudcover`, `precip`, `windspeed`, `uvindex`) mogu se probati u `eksperimenti.py` (odluka 15). Zadržavaju se samo ako smanje MAPE na validaciji.
- Kolone koje nisu dozvoljene **nikad nisu ulaz modela**: čuvaju se u bazi (odluka 10), ali ih model ne koristi.
- **Popunjavanje pri prognozi** (odluke 3 i 11) važi samo za kolone koje model koristi, prema listi ulaza sačuvanoj uz model. Ostale kolone mogu ostati prazne, a prognoza i dalje radi.

**Nalaz za izveštaj:** od 2019. `solarradiation` i `solarenergy` su prazni **samo noću** (00–04 h i 22–23 h popunjeno 0 %, 05 h 1,7 %, usred dana 99 %), a tada je `uvindex` uvek 0. Prazno polje tu, dakle, znači nulu. Kolone se ipak ne koriste, jer je cela 2018. prazna. Istu informaciju o sunčevom zračenju nosi potpuno popunjeni `uvindex`.

**Razlog:** odluke 3 i 11 traže da se pri prognozi svaki sat ulaza popuni, a odluka 10 kaže da se delimično prazne kolone i `winddir` ne popunjavaju. Kada model koristi samo kolone koje se uvek mogu popuniti, ta dva pravila se ne sudaraju i prognoza uvek dobija sve ulaze.

### 17. Simulacija odbrane u zasebnom radnom folderu

Glavna baza već ima stvarnu potrošnju za poslednju sedmicu, pa bi u njoj podrazumevani početni datum, provere iz odluke 11 i uvoz zasebnog meteo fajla radili drugačije nego na odbrani. Zato se simulacija radi odvojeno:

- **Radni folder** je postavka aplikacije i sadrži bazu, `models/` i `exports/`. Podrazumevano je to koren projekta; za simulaciju se postavlja na `simulacija/`.
- **Priprema:**
  - uvesti potrošnju i meteorološke podatke samo do 23. 8. 2021;
  - napraviti `weather_sim.csv` sa 24–30. 8. 2021. u **originalnom, neočišćenom formatu** (redovi iz `weather_2021.csv`);
  - napraviti obrazac sa 168 redova u formatu `forecast_template.csv` (kolone `DateTime,Load`).
- **Tok, isti kao na odbrani:**
  1. trening kroz aplikaciju do 23. 8. 2021, sa finalnim hiperparametrima (odluka 4);
  2. uvoz `weather_sim.csv`;
  3. prognoza od podrazumevanog početnog datuma, koji mora biti 24. 8. 2021;
  4. popunjavanje obrasca;
  5. MAPE i MAE prema stvarnoj potrošnji iz glavne baze (odluka 6).
- **Svrha:** provera celog toka odbrane, od uvoza do predatog fajla. MAPE simulacije **nije nezavisna ocena**, jer model vidi 1–23. 8. iz testnog skupa. Nezavisnu ocenu daje testni skup u `eksperimenti.py` (odluka 4).
- Glavna baza i finalni model se pritom ne diraju.

### 18. Verzije modela: trening nikad ne prepisuje postojeći model

Profesor je naglasio da finalni model ne sme da se izgubi ako on na odbrani pokrene trening. Zato:

- **Svaki trening pravi novu verziju** u sledećem slobodnom folderu: `models/model_v1/`, `models/model_v2/` itd. Postojeća verzija se nikad ne prepisuje. U folderu verzije su:
  - `model.keras`: istrenirana mreža;
  - `scaler.joblib`: skaler ulaza i delilac izlaza (odluka 13);
  - `info.json`: vreme treninga, period treninga, hiperparametri, lista ulaza (odluka 16), seed i MAPE na validaciji, ako je zadata.
- Model i njegov skaler su uvek u istom folderu. Ako bi se pomešali model jedne verzije i skaler druge, prognoza bi bila pogrešna, a da se greška ne vidi.
- **Kartica „Prognoza“ ima izbor verzije modela**, sa kratkim opisom iz `info.json` (npr. „v3 — 2018 — 30.8.2021“; format je u odluci 39). Podrazumevano je izabrana **najnovija** verzija.
- U tabeli prognoza beleži se i **verzija modela** kojom je prognoza napravljena.
- Aplikacija **nema opciju brisanja** modela, pa se nijedna verzija ne može slučajno izgubiti.
- **Na odbrani:** ako profesor istrenira novu verziju, naš finalni model ostaje netaknut. Pre prognoze za predaju proveriti da je u listi izabrana verzija finalnog modela. Broj te verzije zapisati unapred.

### 19. Izbor ulaza i funkcije gubitka: jedna konstanta u servisnom sloju

Eksperimenti odlučuju o ulazima (`polupraznik` iz odluke 14 i dodatne meteo kolone iz odluke 16) i o funkciji gubitka (faza 5). Finalni model se, međutim, trenira kroz karticu „Trening“ (odluka 15), u kojoj se ulazi ne biraju. Zato:

- U servisnom sloju postoji **jedna konstanta sa konfiguracijom modela**: lista ulaza i podrazumevana funkcija gubitka.
- `eksperimenti.py` je za pojedina pokretanja može privremeno promeniti (npr. dodati `cloudcover`). Posle eksperimenata se u konstantu ručno upisuje pobednički izbor, i to se navodi u izveštaju.
- Kartica „Trening“ uvek koristi tu konstantu. Funkcija gubitka se i dalje može promeniti u interfejsu (faza 5), ali je podrazumevano izabrana pobednička.
- Lista ulaza i funkcija gubitka se upisuju u `info.json` svake verzije modela (odluka 18), pa prognoza uvek koristi iste ulaze kao trening te verzije, čak i ako se konstanta kasnije promeni.

### 20. Implementacija po fazama za zasebne agente

Implementacija je podeljena na 10 faza u folderu [docs/faze](faze/README.md), tako da svaku fazu može da uradi zaseban agent, samo na osnovu fajlova u projektu:

| # | Faza | Zavisi od |
|---|---|---|
| 0 | Kostur i pristup bazi | potvrđen ugovor |
| 1 | Profilisanje podataka | — |
| 2 | Uvoz i čišćenje | 0, 1 |
| 3 | Skup za učenje | 2 |
| 4 | Trening i verzije modela | 3 |
| 5 | Prognoza, izvoz i prikaz | 4 |
| 6 | Korisnički interfejs | 0 (završna provera posle 5) |
| 7 | Eksperimenti | 4 |
| 8 | Odbrana i simulacija | 5, 6, 7 |
| 9 | Izveštaj i završna provera | 7, 8 |

- [docs/faze/ugovor.md](faze/ugovor.md) određuje ono što faze dele: strukturu projekta, šemu baze, potpise funkcija, tipove i konstante. Menja se samo uz potvrdu korisnika.
- Svaki fajl faze ima iste odeljke: cilj, preduslovi, odluke koje važe, fajlovi, zadaci, kriterijumi prihvatanja, van opsega i „Predaja“, koju agent popunjava na kraju.
- Ovaj plan ostaje izvor istine; fajlovi faza upućuju na odluke, a ne prepisuju ih.
- Uputstvo za agente je lokalno uputstvo za rad u korenu projekta, koje nije u repozitorijumu: isključeno je iz gita lokalno (`.git/info/exclude`).

**Razlog:** faze rada iznad su faze razmišljanja (profilisanje, projektovanje, izveštaj), a ne podela koda. Agent koji radi odvojeno treba jasno ograničen deo koda, proverljiv rezultat i zajednički ugovor, da bi delovi koje prave različiti agenti mogli da se spoje.

### 21. Šema baze

Šema iz [ugovora](faze/ugovor.md) (odeljak 4) potvrđuje se deo po deo.

**Ključ vremena (potvrđeno 8. 12. 2026):** svaki sat je tekst `YYYY-MM-DD HH:MM:SS` (npr. `2021-08-31 00:00:00`), u lokalnom vremenu bez vremenske zone, a sat se označava svojim početkom (odluka 12). To je primarni ključ tabela `potrosnja` i `meteo`.

- Ključ je jedinstven jer odluka 2 svaki dan svodi na tačno 24 sata: novembarski dupli sat 01:00 se spaja, a martovski sat 02:00 se interpolira.
- Tekst je izabran umesto Unix vremena (vezano za UTC, nečitljivo) i umesto dve kolone `datum` i `sat` (složen ključ i upiti za opseg). Leksikografski poredak teksta je isti kao vremenski, pa `BETWEEN` i `ORDER BY` rade ispravno.

**Tabela `potrosnja` (potvrđeno 8. 12. 2026):** dve kolone, `vreme` (ključ) i `opterecenje` (`REAL`).

- Uvoz upisuje **red za svaki sat** od prvog do poslednjeg dana obrađene serije. Sati iz dužih rupa (odluka 3) imaju `opterecenje = NULL`, umesto da red izostane. Za ceo trening skup to je 32.112 redova (1.338 dana × 24 sata).
- Razlog: rupe se vide u samoj bazi (`WHERE opterecenje IS NULL`), a isto pravilo važi i za `meteo`, gde je red bez vrednosti potreban za određivanje uvezenog perioda (odluka 11). Za trening i prognozu razlike nema, jer servisni sloj ionako reindeksira na pun satni opseg.
- Nema kolone koja označava interpolirane sate. Broj popunjenih sati se beleži u dnevniku uvoza (odluka 5), i to je dovoljno za izveštaj.
- Sinus i kosinus sata, dana i meseca i ostali ulazi modela se ne čuvaju u bazi; servisni sloj ih računa iz oznake vremena (faza 3).

**Tabela `meteo` (potvrđeno 8. 12. 2026):** ključ `vreme` i jedna kolona po meteorološkoj veličini: 16 numeričkih (`REAL`) i `conditions` (`TEXT`). Tri potpuno prazne kolone se ne upisuju (odluka 10).

- **Široka tabela**, a ne „dugačka“ (`vreme, velicina, vrednost`): odgovara izvornim fajlovima i načinu na koji model čita podatke, bez pretvaranja oblika i sa oko 17 puta manje redova.
- **Imena kolona su originalna** iz CSV fajlova (`temp`, `dew`, `sealevelpressure` …), da bi se svaka kolona direktno vezala za izvor. Tabela `potrosnja` ima srpska imena jer izvorni nazivi (`Time Stamp`, `Load`) nisu pogodni za kolone.
- **Red za svaki sat** od prvog do poslednjeg sata fajla, i kada su sve vrednosti NULL. Ovo je neophodno jer odluka 11 uvezeni meteorološki period određuje kao opseg redova u bazi.
- **Ponovni uvoz menja samo kolone koje fajl ima.** Kolone koje fajl nema zadržavaju staru vrednost, jer fajl bez neke kolone ne treba da briše podatke koje nije doneo. Na odbrani razlike nema, jer su sati iz `weather_test.csv` novi.

**Prognoze u dve tabele (potvrđeno 8. 12. 2026):**

- `pokretanje_prognoze` (zaglavlje): `id`, `vreme_izvrsavanja`, `pocetak` (prvi prognozirani sat), `broj_dana`, `verzija_modela` i `csv_fajl` (putanja automatskog izvoza). Jedno pokretanje je jedan klik na „Pokreni prognozu“.
- `prognoza` (stavke): `pokretanje_id`, `vreme`, `opterecenje` (`NOT NULL`), sa ključem (`pokretanje_id`, `vreme`).
- **Naziv:** prognoze imaju „pokretanja“, a reč „verzija“ ostaje samo za modele (odluka 18). Time je rešeno ranije otvoreno pitanje o dva značenja reči „verzija“.
- **Relevantna prognoza** za sat je ona iz pokretanja sa najvećim `id`. `id` raste sa svakim pokretanjem, a poređenje po vremenu izvršavanja ne bi razlikovalo dva pokretanja u istoj sekundi.
- **Ništa se ne briše:** stara pokretanja ostaju u bazi (odluka 5), a prikaz za svaki sat uzima najnovije (odluka 9).
- `opterecenje` nikad nije NULL, jer se pokretanje upisuje samo kada je prognoza napravljena za sve sate (odluka 11).
- Poruke o zameni potrošnje (odluka 11) se prikazuju posle prognoze, ali se ne čuvaju u bazi.
- Razlog za dve tabele: podaci o pokretanju se ne ponavljaju u svakom satu, a istorija pokretanja (kada i kojim modelom) vidi se na jednom mestu.

**Dnevnik uvoza (potvrđeno 8. 12. 2026):** tabela `dnevnik_uvoza`, **jedan red po fajlu** (odluka 5), sa kolonama `id`, `fajl`, `vrsta` (`potrosnja` ili `meteo`), `vreme_uvoza`, `od` i `do` (prvi i poslednji upisani sat), `broj_uvezenih`, `broj_odbacenih`, `broj_popunjenih`, `broj_praznih` i `napomena`.

| Kolona | Potrošnja | Meteo |
|---|---|---|
| `broj_uvezenih` | upisani satni redovi | upisani satni redovi |
| `broj_odbacenih` | nevažeće 5-minutne tačke (odluka 3) | ćelije proglašene nevažećim (van fizičkih granica) |
| `broj_popunjenih` | interpolirani sati | interpolirane ćelije |
| `broj_praznih` | sati ostavljeni kao NULL (duže rupe) | ćelije ostavljene kao NULL |

- Brojevi dve vrste imaju različite jedinice (tačke, sati, ćelije), pa se sabiraju samo unutar iste vrste (`GROUP BY vrsta`).
- `od` i `do` omogućavaju da se na odbrani iz dnevnika proveri da `weather_test.csv` pokriva 31. 8. 00:00 – 6. 9. 23:00.
- `broj_praznih` daje izveštaju gubitak podataka zbog dužih rupa bez posebnog računanja.
- `napomena` navodi preskočene kolone (odluka 10). Pregled po svakoj meteo koloni je u izveštaju profilisanja (faza 1), ne u dnevniku.

### 22. Provera faza: nezavisna provera i ručna provera korisnika

*Potvrđeno 8. 12. 2026.*

Agent koji implementira fazu piše i njene testove, pa ti testovi potvrđuju samo njegovo razumevanje odluka: ako je odluku pogrešno shvatio, pogrešni su i kod i test. Zato faza nije završena dok ne prođe dve provere.

**1. Nezavisna provera u novoj sesiji.** Posle predaje faze pokreće se nova sesija naredbom „Proveri fazu N“. Agent provere nije pisao kod te faze i:

- pokreće sve testove, uključujući testove ranijih faza;
- proverava svaki kriterijum prihvatanja posebno i sam, ne oslanjajući se samo na testove i „Predaja“ (npr. ponovo prebroji redove u bazi, otvori izlazni CSV, uporedi broj sa planom);
- proverava da su potpisi iz ugovora nepromenjeni i da su menjani samo fajlovi koje faza navodi (`git diff --stat` u odnosu na commit prethodne faze);
- upisuje rezultat u odeljak „Provera“ fajla faze: tabelu *kriterijum | kako je provereno | ishod* (prolazi, ne prolazi, nije moguće proveriti) i spisak primećenih problema;
- ne popravlja kod ni testove. Ako nešto ne prolazi, popravka se radi u novoj sesiji implementacije, a provera se zatim ponavlja.

**2. Ručna provera korisnika.** Svaka faza ima kratku listu od 2–3 stvari koje korisnik lično pogleda (npr. posle faze 2 dan promene sata u bazi, posle faze 4 grafik prognoze i stvarne potrošnje na validaciji). Tek posle obe provere korisnik pravi commit faze, pa je izmena sledeće faze jasno odvojena od prethodne.

**Razlog:** odvojena sesija hvata greške u razumevanju odluka, a ne samo greške u kodu. Ručna provera je kratka, ali korisnik tako vidi rezultat svake faze i može da ga obrazloži na odbrani. Cena je jedna dodatna sesija po fazi.

Odeljci „Provera“ i „Ručna provera“ dodati su u šablon i u fajlove faza (odluka 31).

### 23. Struktura projekta: moduli i pomoćni folderi

Potvrđeno 8. 12. 2026. Dopunjuje strukturu iz odeljka „Izabrana tehnologija“; potpuna struktura je u [ugovoru](faze/ugovor.md), odeljak 1.

- **Servisni sloj** ima po jedan modul za svaku celinu posla: `konfiguracija.py` (sve konstante, odluke 3, 8 i 19), `putanje.py`, `tipovi.py` (zajedničke klase rezultata i izuzeci), `uvoz.py`, `kalendar.py`, `priprema.py`, `metrike.py`, `verzije_modela.py`, `trening.py`, `prognoza.py` i `odbrana.py`.
- **Sloj za pristup podacima** ima dva fajla: `baza.py` (otvaranje baze i šema) i `repozitorijum.py` (sve funkcije čitanja i pisanja).
- **`alati/`** sadrži pomoćne skriptove koji nisu deo aplikacije: profilisanje i pripremu simulacije. Profilisanje čita CSV fajlove direktno, što aplikacija ne sme, jer se po zadatku podaci čitaju isključivo iz baze. `eksperimenti.py` ostaje u korenu (odluka 15).
- **`tests/`** sadrži pytest testove; svaka faza dodaje svoje.
- **Izveštaj ostaje lokalno u `docs/izvestaj/`**, zajedno sa izveštajem profilisanja i rezultatima eksperimenata, i nije u gitu (`docs/` je u `.gitignore`). Repozitorijum na GitHubu je javan, a izveštaj citira brojeve iz podataka sa predmeta, koji se ne dele javno. Profesoru se predaje kao poseban fajl.
  > **Preinačeno 12. 12. 2026. odlukom 52:** podaci sa predmeta (`Training/`) idu u javni repozitorijum. Gde ide izveštaj, odlučuje se posebno.

**Razlog:** svaka faza implementacije (odluka 20) piše svoje module, pa dva agenta koji rade paralelno ne menjaju isti fajl.

### 24. Pravila slojeva

Potvrđeno 8. 12. 2026. Detalji su u [ugovoru](faze/ugovor.md), odeljak 2.

- `app.py` i `eksperimenti.py` pozivaju samo `services/` (uključujući konstante iz `services/konfiguracija.py`). Ne uvoze `data_access/` ni `sqlite3` i ne otvaraju sami CSV fajlove ni bazu.
- `services/` sadrži svu poslovnu logiku i selekciju podataka i jedini poziva `data_access/`.
- `data_access/` samo čita i piše u bazu: ne filtrira po poslovnim pravilima, ne popunjava rupe i ne zna ništa o modelu.
- **Fajlove van baze obrađuje servisni sloj:** uvezene CSV fajlove, CSV izvoz, obrazac za odbranu i fajlove modela. Zadatak kao poseban sloj izdvaja samo pristup bazi. Interfejs servisu predaje izabrani fajl kakav jeste (Streamlit `UploadedFile`) i ne čita ga sam.
- **Izuzetak za `alati/`:** skriptovi smeju direktno da čitaju sirove CSV fajlove i prave njihove isečene kopije, ali u bazu upisuju samo preko servisa za uvoz, da bi i simulaciona baza prošla kroz isto čišćenje.
- Servisi nemaju ugrađenu putanju do `Training/`: koje fajlove čitaju, uvek bira korisnik.
- Faza 0 pravi test koji proverava da `app.py` i `eksperimenti.py` ne uvoze `data_access` ni `sqlite3` i da servisi nemaju ugrađenu putanju do `Training/`.

### 25. Pristup bazi: funkcije, transakcije i konekcije

Potvrđeno 8. 12. 2026. Lista funkcija i potpisi su u [ugovoru](faze/ugovor.md), odeljak 5.

- **Funkcije:** otvaranje baze (sa pravljenjem šeme), upis i čitanje potrošnje i meteo podataka, opseg potrošnje (prvi i poslednji sat sa vrednošću) i opseg meteo podataka (prvi i poslednji red, odluka 11), upis pokretanja prognoze, čitanje najnovije prognoze po satu, upis i čitanje dnevnika uvoza. Granice opsega su uključive.
- **Zavisnost ide samo naniže:** `data_access` ne uvozi ništa iz `services/`. Zato dnevnik uvoza prima običan rečnik, a ne klasu iz servisnog sloja.
- **Svaka funkcija koja upisuje sama završava svoju transakciju:** posle povratka podaci su u bazi ili, kod greške, nije upisano ništa. Zaglavlje pokretanja prognoze i svi njegovi sati su jedna transakcija, pa delimična prognoza ne može ostati u bazi.
- **Ko otvori konekciju, taj je i zatvara.** Aplikacija otvara bazu za svaku akciju (klik na dugme) i zatvara je posle nje; funkcije u `data_access/` primaju otvorenu konekciju i ne zatvaraju je. Ovo odgovara Streamlitu, koji posle svakog klika ponovo izvršava ceo `app.py`.

### 26. Zajednički tipovi i greške

Potvrđeno 8. 12. 2026. Polja klasa su u [ugovoru](faze/ugovor.md), odeljak 6.

- Servisi vraćaju rezultate kao male klase sa imenovanim poljima (`dataclass`): `IzvestajUvoza`, `Hiperparametri`, `Metrike`, `RezultatTreninga`, `OpisVerzije` i `RezultatPrognoze`. Razlog: svaki agent dobija tačno zadata imena polja; kod rečnika bi se razlika u imenu otkrila tek pri radu aplikacije.
- **MAPE je u procentima:** `mape = 4.2` znači 4,2 %. Isto daje i Keras metrika `mape`.
- **Dve vrste grešaka:** `NevazeciZahtev` (pogrešan unos ili fajl u pogrešnom formatu) i `PrognozaOdbijena` (odluka 11) su greške za korisnika i interfejs prikazuje samo njihovu poruku. Svaki drugi izuzetak je greška u programu i prikazuje se ceo, sa tragom poziva.
- **Neispravan fajl odbija ceo uvoz:** ako je u višestrukom uvozu jedan fajl u pogrešnom formatu, ništa se ne upisuje, a poruka navodi taj fajl. Uvoz potrošnje ionako obrađuje sve fajlove kao jednu seriju, a isto važi i za odbijenu prognozu, koja ne ostavlja trag.

### 27. Konstante

Potvrđeno 8. 12. 2026. Sve konstante su u `services/konfiguracija.py`; spisak je u [ugovoru](faze/ugovor.md), odeljak 7. Uz vrednosti prepisane iz plana važi:

- **Podrazumevana funkcija gubitka je zapisana samo u `KONFIGURACIJA_MODELA`** (odluka 19); podrazumevani hiperparametri je čitaju odatle, da se posle eksperimenata ne bi promenilo samo jedno od dva mesta.
- **Dva pravila, dve konstante:** najduža rupa koja se interpolira pri uvozu (`MAKS_RUPA_ZA_INTERPOLACIJU`, odluka 3) i broj sati van uvezenog meteo perioda koje prognoza sme da popuni (`MAKS_SATI_VAN_METEO_PERIODA`, odluka 11). Oba su sada 6, ali promena jednog ne sme da promeni drugo.
- **Fizičke granice** su par (min, max) sa uključenim krajevima; `None` znači da sa te strane nema granice (npr. padavine `(0, None)`).
- **Podrazumevani radni folder** je koren projekta, računat iz položaja fajla, pa aplikacija radi iz bilo kog foldera iz kog se pokrene.
- **Početni hiperparametri su privremeni:** dva sloja (64 i 32 neurona), 50 epoha, batch 64, stopa učenja 0,001, `relu`. To su uobičajene početne vrednosti za MLP; konačne bira faza 7 (odluka 19).
- **Naziv fajla za odbranu nije konstanta:** unosi se u interfejsu, jer sadrži ime i broj indeksa, a repozitorijum je javan.

### 28. Ulazi modela i sadržaj verzije modela

Potvrđeno 8. 12. 2026. Detalji su u [ugovoru](faze/ugovor.md), odeljci 8 i 9.

- **Ulazi, fiksnim redosledom:** `sat_sin`, `sat_cos`, `dan_sin`, `dan_cos`, `mesec_sin`, `mesec_cos`, `vikend`, `praznik`, [`polupraznik`], `potrosnja_pre_7d`, pa meteo ulazi iz konfiguracije (odluka 19). Ugao ciklične karakteristike je `2π · k / P` (sat 0–23 / 24, dan u sedmici 0–6 / 7, mesec 0–11 / 12). Praznik koji pada u vikend ima i `vikend` i `praznik` jednako 1.
- **Verzija modela** (odluka 18): `model.keras`, `scaler.joblib` (skaler ulaza i delilac izlaza) i `info.json` sa periodom treninga i validacije, izuzetim periodima, hiperparametrima, konfiguracijom i listom ulaza, seedom, brojem primera, najboljom epohom i metrikama validacije.
- **Zemlja praznika se čuva u `info.json`** i prognoza kodira praznike prema njoj, ne prema trenutnoj postavci; zemlja se bira u kartici „Trening“ (odluka 1).
- **`info.json` beleži i verzije biblioteka** (TensorFlow, Keras, scikit-learn, holidays), da bi se znalo sa čim je model napravljen ako ga kasnije ne bude moguće učitati.

### 29. Potpisi servisa i uporedni prikaz

Potvrđeno 8. 12. 2026. Potpisi su u [ugovoru](faze/ugovor.md), odeljak 10.

- **Periodi koje bira korisnik** (trening, validacija, početak prognoze, prikaz) su datumi i obuhvataju cele dane, uključivo. Servisi ih pretvaraju u sate.
- **Uporedni prikaz prognoze i ostvarene potrošnje** je u kartici „Prikaz“: kada za prikazane sate postoji stvarna potrošnja, ona se crta na istom grafiku i uz nju se prikazuju MAPE i MAE (odluka 6). U simulaciji odbrane (odluka 17, korak 5) se posle prognoze u simulacionu bazu uvozi stvarna potrošnja za 24–30. 8. 2021. i MAPE se čita u kartici „Prikaz“.
- **Dodat je servis `pregled_baze`** (opseg potrošnje i meteo podataka u bazi), za karticu „Uvoz“ i podrazumevane datume u kartici „Trening“, jer interfejs ne sme sam da čita bazu (odluka 24).
- **Popunjavanje obrasca** prima radni folder i naziv izlaznog fajla koji korisnik unosi (odluka 27), snima fajl u `exports/` i vraća popunjeni obrazac i putanju.

### 30. Jezik interfejsa: ijekavski

Potvrđeno 8. 12. 2026. Svi tekstovi u interfejsu su ijekavski, kao u zadatku, a ne samo tekstovi koje zadatak navodi doslovno (odluka 8). Isto važi i za poruke grešaka koje korisnik vidi (odluka 26). Dokumenti, komentari i identifikatori ostaju ekavski.

**Razlog:** mešavina u istom ekranu („Trening uspješno izvršen“ pored „Izaberite vreme“) izgleda kao greška.

### 31. Pravila testiranja

Potvrđeno 8. 12. 2026. Dopunjuje odluku 22; detalji su u [ugovoru](faze/ugovor.md), odeljak 12.

- **Brzi testovi** rade na malim veštačkim podacima u `tmp_path` i pokreću se običnim `pytest`. **Spori testovi** rade nad stvarnim podacima iz `Training/`, imaju marker `spori`, preskaču se ako folder ne postoji i pokreću se sa `pytest -m spori`. Pre predaje faze moraju proći obe grupe.
- Faza 0 pravi zajedničke fixture-e (`tests/conftest.py`): radni folder u `tmp_path`, praznu bazu i generator malih CSV fajlova u originalnom formatu (BOM, mešoviti formati vremena, dan promene sata, nevažeće vrednosti).
- **Agent ne menja testove ranijih faza.** Ako smatra da je neki pogrešan, upisuje to u „Predaja“, a odluku donosi korisnik.
- **Poređenje sa naivnom prognozom:** kriterijum prihvatanja faze 4 je da model ima manji MAPE na validaciji od prognoze „isti sat pre 7 dana“. Oba broja se navode u „Predaja“, u eksperimentima i u izveštaju.
- **Test celog toka na malim podacima** (faza 5): jedan brzi test prolazi uvoz veštačkih fajlova → trening od 2 epohe → prognozu → CSV izvoz u `tmp_path`. Pravi test celog toka ostaje simulacija odbrane (faza 8).
- Svaki fajl faze dobija odeljke „Provera“ (popunjava ga agent nezavisne provere) i „Ručna provera“ (2–3 stvari koje korisnik lično pogleda), kako predviđa odluka 22.

### 32. Validacija u treningu

Potvrđeno 8. 12. 2026.

- **Period validacije** u kartici „Trening“ mora da počne posle kraja perioda treninga i ne sme da se preklapa sa njim; inače trening odbija zahtev sa porukom (odluka 15).
- **Najbolja epoha:** kada je validacija zadata, najbolja epoha je ona sa najmanjim MAPE-om na validaciji. Model se vraća na težine te epohe (`restore_best_weights`), pa se čuva i ocenjuje upravo taj model, a MAPE koji se prijavljuje i poredi u eksperimentima je MAPE te epohe. Ta epoha se beleži za izbor broja epoha finalnog modela (odluka 4).
- Bez validacije (finalni trening) model trenira tačno zadati broj epoha.

### 33. NULL iz uvoza ne briše postojeću vrednost

*Potvrđeno 8. 12. 2026.* Dopunjuje odluke 5 i 21.

- Upis merenja (potrošnja i meteo) je i dalje zamena po satu, ali **prazna (NULL) vrednost iz uvoza nikad ne briše postojeću vrednost** u bazi: `ON CONFLICT(vreme) DO UPDATE SET kolona = COALESCE(excluded.kolona, kolona)`.
- Ako sat još ne postoji, NULL red se upisuje kao i do sada, pa rupe ostaju vidljive u bazi, a uvezeni meteo period (odluka 11) se određuje isto.
- Za meteo važi po koloni: kolone koje fajl nema se ne diraju (odluka 21), a prazne ćelije kolona koje fajl ima takođe ne brišu postojeću vrednost.

**Razlog:** uvoz potrošnje piše red za svaki sat od prvog do poslednjeg dana izabranih fajlova. Bez ovog pravila bi uvoz dva nesusedna dnevna fajla (npr. 1. 1. i 10. 1. 2019) dane između pretvorio u NULL i obrisao postojeće podatke. Slično bi ponovni uvoz jednog dana obrisao sat na ivici dana koji je u punom uvozu bio interpoliran preko susednog dana, a meteo fajl sa nevažećim vrednostima obrisao bi ispravne. Na odbrani profesor može da isproba upravo takav uvoz.

**Posledica:** ponovni uvoz ne može da izbriše vrednost koja je ranije prošla čišćenje, čak i ako se pravila čišćenja kasnije postrože. Pravila su konstante (odluka 3) i ne očekuje se njihova promena, pa je to prihvatljivo.

### 34. Vreme uvoza postavlja servis

*Potvrđeno 8. 12. 2026.* Dopunjuje odluke 21 i 26.

- `IzvestajUvoza` ima polje `vreme_uvoza` (`pd.Timestamp`). Servis za uvoz ga postavlja jednom na početku uvoza, pa svi fajlovi istog uvoza imaju isto vreme.
- Rečnik koji `data_access` dobija (`dataclasses.asdict`) ima tačno kolone dnevnika bez `id`. `data_access` samo pretvara vremena u tekst i ne dodaje nijednu vrednost sam.

**Razlog:** kolona `vreme_uvoza` je obavezna, a klasa ranije nije imala to polje, pa bi upis dnevnika pao pri prvom uvozu. Isto je rešeno i kod prognoze, gde servis prosleđuje `vreme_izvrsavanja`; sloj za pristup podacima tako ostaje bez ikakve logike.

### 35. Ulazi modela se prave na jednom mestu

*Potvrđeno 8. 12. 2026.* Dopunjuje odluke 19 i 28.

- Javna funkcija `priprema.napravi_ulaze(vremena, potrosnja_pre_7d, meteo, konfiguracija, zemlja)` je **jedino mesto** gde se prave ulazi modela: dodaje kalendar i slaže kolone redom iz `lista_ulaza`.
- Pomak i meteo podatke svaka strana priprema na svoj način: `skup_za_trening` (faza 3) računa pomak i preskače nepotpune sate, a `pokreni_prognozu` (faza 5) radi zamene potrošnje i popunjavanje meteo podataka (odluka 11). Obe zatim pozivaju `napravi_ulaze`.
- Pre pokretanja modela prognoza proverava da su kolone tačno lista `ulazi` iz `info.json` izabrane verzije; razlika je greška u programu.
- **Test (faza 5):** za prošlu sedmicu bez rupa prognoza iz `pokreni_prognozu` jednaka je `predvidi` nad ulazima iz `skup_za_trening` za iste sate.

**Razlog:** ako se ulazi za trening i prognozu prave na dva mesta i makar malo razlikuju (redosled kolona, kalendar, zemlja praznika), model daje pogrešne prognoze bez ikakve greške. Test poredi samo rezultat, pa hvata svaku takvu razliku.

### 36. Pojašnjenja ugovora

*Potvrđeno 8. 12. 2026.* Ne menjaju ponašanje, samo uklanjaju dvosmislenosti u [ugovoru](faze/ugovor.md):

- status ugovora navodi sve odluke koje pokriva (21–36);
- struktura projekta navodi `pytest.ini` i `tests/conftest.py` (faza 0, odluka 31);
- vreme u Pythonu je `datetime64` bez zone; jedinica (`ns` ili `us`, zavisno od verzije pandasa) nije deo ugovora i testovi je ne porede;
- `csv_izvoza` koristi samo kolone `vreme` i `opterecenje`, a vreme piše kao `YYYY-MM-DD HH:MM`, isto za automatski izvoz i za izvoz iz kartice „Prikaz“;
- u `treniraj` funkcija gubitka uvek dolazi iz hiperparametara; vrednost u `KONFIGURACIJA_MODELA` je samo podrazumevani izbor u interfejsu (odluka 19).

### 37. Sati dana bez fajla u dnevniku uvoza potrošnje

*Potvrđeno 10. 12. 2026* (pitanje 19). Dopunjuje odluke 5 i 21.

- Uvoz potrošnje piše red za svaki sat od prvog do poslednjeg dana serije, pa i za dane za koje nijedan fajl ne postoji (u trening podacima 22. 4. 2018, 25. 10. 2020 i 1–7. 4. 2021, ukupno 216 NULL sati).
- Sati takvog dana se u dnevniku pripisuju **poslednjem prethodnom fajlu** (fajlu posle koga rupa počinje): ulaze u njegove `broj_uvezenih` i `broj_praznih`, njegov `do` je poslednji sat rupe, a `napomena` navodi dane, npr. „uključeni dani bez fajla: 2021-04-01 – 2021-04-07“.
- Sati dana koji ima fajl pripisuju se tom fajlu, kao do sada (faza 2).

**Razlog:** zbirovi dnevnika su tada jednaki stanju u bazi (32.112 sati za ceo trening skup), a najveća rupa se vidi u dnevniku.

### 38. Izuzeti period se izbacuje samo kao cilj, ne i kao pomak

*Potvrđeno 10. 12. 2026* (pitanje 20). Dopunjuje odluke 3 i 4.

- Iz treninga se izbacuju sati čiji je **cilj** u izuzetom periodu (15. 3 – 31. 5. 2020).
- Sati posle tog perioda koriste potrošnju iz njega kao ulaz `potrosnja_pre_7d`, i ne preskaču se. U trening skupu 2018 – 31. 5. 2021. to su 168 sati od 1. do 7. 6. 2020.

**Razlog:** podaci izuzetog perioda ostaju u bazi (odluka 4) i predstavljaju stvarnu potrošnju u trenutku prognoze. Pomak modelu daje trenutni nivo potrošnje, a upravo to se dešava i u prognozi.

### 39. Format opisa verzije modela

*Potvrđeno 10. 12. 2026* (pitanje 21). Menja primer opisa iz odluke 18 i iz [ugovora](faze/ugovor.md) (odeljci 6 i 9).

- Opis verzije je `vN — <početak> — <kraj>`: delove odvaja crta „—“ sa razmakom sa obe strane.
- Datum se piše `D.M.YYYY`, bez razmaka, bez vodećih nula i bez tačke na kraju.
- Početak 1. 1. piše se samo kao godina kada period treninga obuhvata više godina. U okviru jedne godine piše se pun datum. Kraj je uvek pun datum.

| Period treninga | Opis |
|---|---|
| 1. 1. 2018 – 31. 5. 2021 | `v1 — 2018 — 31.5.2021` |
| 1. 1. 2018 – 30. 8. 2021 | `v3 — 2018 — 30.8.2021` |
| 15. 3. 2019 – 31. 5. 2021 | `v4 — 15.3.2019 — 31.5.2021` |
| 1. 1. 2021 – 28. 2. 2021 | `v5 — 1.1.2021 — 28.2.2021` |

**Razlog:** korisniku je ovaj format pregledniji u izboru verzije. Pravilo za početak uklanja opis oblika „2021–28. 2. 2021“ (od godine do datuma iste godine), koji je primetila provera faze 4.

### 40. Trening za ocenu na testu

*Potvrđeno 10. 12. 2026* (pitanje 22). Dopunjuje odluke 4 i 32.

- Za jednokratnu ocenu na testu (`eksperimenti.py test`) izabrana kombinacija se trenira **od svog početka do 31. 7. 2021, bez validacije**, sa brojem epoha jednakim **medijani tri najbolje epohe** te kombinacije na validaciji.
- Trening se ponavlja sa sva tri seeda iz `SEEDOVI_EKSPERIMENATA`; ocena na testu (1–30. 8. 2021) je prosek MAPE-a, ukupno i po 7-dnevnim prozorima.
- Test se ne zadaje kao validacija u `treniraj`, jer bi se tada najbolja epoha birala po testu.

**Razlog:** test tako ocenjuje isti postupak kojim se pravi finalni model (od početka do 30. 8. 2021, bez validacije, medijana epoha; odluka 4), samo sa krajem pre testa. Model, kao i na odbrani, vidi potrošnju do dana pre prognoze. Validacija je svoj posao (izbor kombinacije i broja epoha) obavila u eksperimentima.

### 41. Konačni model iz eksperimenata faze 7

*Potvrđeno 10. 12. 2026.* Pobednička kombinacija (odluke 4, 14, 16 i 19); rezultati su u `docs/izvestaj/eksperimenti.md` i u „Predaja“ faze 7.

| Stavka | Izbor |
|---|---|
| Početak treninga | 1. 1. 2018 |
| Meteo ulazi | `temp`, `feelslike`, `dew`, `humidity`, **`uvindex`** |
| `polupraznik` | zadržava se |
| Funkcija gubitka | **`mape`** |
| Skriveni slojevi | **128 i 64** neurona |
| Batch | **256** |
| Stopa učenja | 0,001 |
| Aktivacija | `relu` |
| Epohe za finalni model | **24** (medijana najboljih epoha 33, 24 i 18) |

- MAPE na validaciji: **5,41 %** (seedovi 42, 43, 44: 5,30, 5,43 i 5,50 %), prema 6,09 % za početne podrazumevane vrednosti i 17,07 % za naivnu prognozu.
- **Početak 2018. umesto 2019:** pravilo odluke 4 je sa početnim hiperparametrima izabralo 2019 (bolja za 0,40 p. p.), ali uz batch 256 je 2019. lošija od 2018. za 0,5–0,7 p. p. Odluka se zato donosi za ceo spoj izbora, a ne za svaki izbor posebno.
- **`polupraznik` ostaje** iako ga validacija ne može oceniti: u junu i julu 2021. nema nijednog polupraznika (nema ga ni u testu ni u sedmici odbrane).
- **128 i 64 umesto 128, 64 i 32** (5,33 %): razlika je manja od rasipanja seedova, a najbolje epohe tri sloja (6, 10, 30) su nepouzdane za finalni trening sa fiksnim brojem epoha.
- Upisano u `services/konfiguracija.py` (`KONFIGURACIJA_MODELA`, `PODRAZUMEVANI_HIPERPARAMETRI`) i u [ugovor](faze/ugovor.md), odeljak 7. Testovi ranijih faza su uz dozvolu korisnika prilagođeni novim podrazumevanim vrednostima (pitanje 23).
- Jednokratna ocena na testu (odluka 40): **MAPE 5,33 %** (seedovi 5,34, 4,61 i 6,05 %), naivna prognoza 11,76 %.

### 42. Bez ulaza „temperatura pre 7 dana“

> **Preinačeno 12. 12. 2026. odlukom 44:** ulazi iz meteo podataka prethodnih sati i dana se dodaju u novi model `model_v4`. Tekst ispod važi samo za `model_v3`.

*Potvrđeno 10. 12. 2026* (pitanje 24). Zatvara ideju iz „Predaja“ faze 4 (analiza grešaka probnog modela).

- Model iz odluke 41 se ne menja: ulaz „temperatura u istom satu pre 7 dana“ se ne dodaje i ne proba.
- Rezultat na testu (5,33 %) ostaje nezavisna ocena, jer se posle testa ništa u modelu ne menja (odluka 4).

**Razlog:** model je u okviru cilja plana (3–6 %), test je već iskorišćen, a izmena bi zahtevala promenu ugovora (odeljak 8), koda faza 3 i 5 i njihovih testova, bez sigurnog poboljšanja. Ideja i očekivani efekat (precenjivanje posle toplih sedmica) navode se u izveštaju kao moguće poboljšanje.

### 43. Puna preciznost u koloni `Load` predatog obrasca

*Potvrđeno 11. 12. 2026* (pitanje 25). Dopunjuje odluke 8 i 36.

- Vrednosti u koloni `Load` popunjenog obrasca se **ne zaokružuju**: upisuju se punom preciznošću, sa decimalnom tačkom (npr. `2738.242854748003`), isto kao u automatskom CSV izvozu.
- Fajl za odbranu tako sadrži tačno prognozu iz baze.

**Razlog:** zadatak traži samo decimalnu tačku. Zaokruživanje ne donosi ništa, a na podacima simulacije (faza 8) zaokruživanje na 3, 1 ili 0 decimala menja MAPE za najviše 0,0003 procentna poena.

### 44. Novi model `model_v4` sa ulazima iz prethodnih sati i dana

*Potvrđeno 12. 12. 2026* (pitanje 26). Preinačuje odluku 42; na osnovu istraživanja u `Nikola/` (`Nikola/IZVESTAJ.md`).

- Projekat se menja: uvodi se konačni kandidat iz izveštaja, odeljak 7 (`M_S05_256_128_b256`).
  - Ulazi: osnovnih 15 iz odluke 41 i šest novih: `temp_sr_24h`, `temp_sr_72h`, `temp_dan_pre_7d`, `razlika_temp_7d`, `potrosnja_pre_14d` i `prosek_4_sedmice`. Definicije su u odeljku 7 izveštaja, a referentna implementacija u `Nikola/lab/ulazi.py`.
  - Mreža `[256, 128]`, batch 256, stopa 0,001, `relu`, gubitak `mape`; 18 epoha za finalni model (medijana najboljih epoha 15, 18 i 29).
- Finalni model se trenira kroz karticu „Trening“ kao **nova verzija `model_v4`**; `model_v3` se ne dira i ostaje dostupan za prognozu (odluka 18). Simulacija odbrane (faza 8) se ponavlja sa novim modelom.
- Izmene koje to traži navedene su u odeljku 8 izveštaja: ugovor (odeljci 7–9), kod i testovi faza 3, 5 i 6, i odluke 4, 11, 28, 35, 40 i 41. Rade se tek kada korisnik to izričito zatraži.
- **Test više nije nezavisna ocena novog modela**, jer je avgust 2021. pogledan pre izmene (odluka 4). U izveštaju se to navodi: nezavisna ocena ostaje 5,33 % za `model_v3`, a 2,64 % za novi model je dopunska ocena.

**Razlog:** dobitak je velik i dosledan: na validaciji (F0) 2,71 prema 5,41 %, na foldovima F1–F3 2,71 prema 4,89 %, bolji na svakom foldu i kod svakog seeda. Dobitak ima objašnjenje u analizi grešaka (model nije korigovao potrošnju pre 7 dana za promenu vremena), a svi novi ulazi su prošli proveru curenja.

### 45. Rizik za Labor Day se prihvata

*Potvrđeno 12. 12. 2026* (pitanje 27). Dopunjuje odluke 14 i 44.

- Model iz odluke 44 se ne menja zbog Labor Day-a, a dodatni ulaz „praznik pre 7/14 dana“ se ne proba.
- U izveštaju projekta se navodi rizik za 6. 9. 2021. (poslednji dan sedmice odbrane).

**Nalaz:** na Labor Day 2019. (fold F1, samo jedan Labor Day u treningu) novi model precenjuje za 8,9 / 12,1 / 11,2 % (seedovi 42–44), a osnova greši −4,6 / −0,3 / +6,8 %. Ulazi `potrosnja_pre_14d` i `prosek_4_sedmice` tog dana nose nivo vrelih avgustovskih ponedeljaka (3.000–3.400 pri 24–27 °C), a stvarna potrošnja je 2.510. Na praznik je potrošnja niža nego radnim danom iste temperature (odnos 07–10 h prema 03–05 h je 1,15, kao nedeljom, prema 1,29 prethodnog ponedeljka), a sa jednim primerom praznika u treningu model to nije dovoljno naučio.

**Razlog:** kada trening ima dva ili tri primera praznika, novi model je jednak osnovi ili bolji: Labor Day 2020. −2,9 / −2,1 / +2,3 %, Božić 2020, Nova godina 2021. i 5. 7. 2021. U finalnom treningu su tri Labor Day-a (2018–2020). Ni u najgorem slučaju (11 % na Labor Day, oko 2,7 % ostalih dana) sedmični MAPE, oko 3,9 %, nije lošiji od `model_v3`.

### 46. Bez dropouta u novom modelu

*Potvrđeno 12. 12. 2026* (pitanje 28). Dopunjuje odluku 44.

- Model iz odluke 44 nema dropout. Pravilo spajanja iz istraživanja (prosek F0–F3 pada za bar 0,1 p. p. i F0 se ne pogoršava) ne menja se posle rezultata, a dropout na konačnom modelu se ne proba.

**Nalaz:** uz K2 je dropout 0,1 smanjio prosek F1–F3 sa 3,82 na 2,49 %, ali je F0 bio lošiji (3,81 prema 3,79 %), pa je pri spajanju odbačen.

**Razlog:** konačni model je veći deo tog dobitka već postigao novim ulazima i većom mrežom (F1–F3 2,71 %, F2 3,60 %, F3 2,27 %). Preostali mogući dobitak je oko 0,2 p. p., i to ne na F0, koji je najbliži sedmici odbrane. Još jedan izbor nad istim foldovima učinio bi brojeve još optimističnijim.

### 47. Bez ansambla: jedan model po verziji

*Potvrđeno 12. 12. 2026* (pitanje 29). Dopunjuje odluke 18 i 44.

- `model_v4` je jedan model, kao i ranije verzije. Ansambl (prosek prognoza više modela sa različitim seedom) se ne uvodi; u izveštaju se navodi kao moguće poboljšanje.

**Nalaz:** ansambl tri modela novog modela smanjuje MAPE za 0,2–0,3 p. p. na svakom foldu (F0 2,39 prema 2,71 %), a ansambl pet modela ne donosi više od tri.

**Razlog:** ansambl bi menjao ono što odluka 44 ne dira: sadržaj verzije modela (odluke 18 i 28), servise za trening, verzije i prognozu, ugovor i njihove testove, a trening bi trajao tri puta duže. Dobitak je mali u odnosu na dobitak odluke 44 (oko 2,7 p. p.).

### 48. Meteo podaci za odbranu: pretpostavka o izmerenim vrednostima

*Potvrđeno 12. 12. 2026* (pitanje 31). Dopunjuje odluke 4 i 44.

- Sve ocene modela (validacija, foldovi istraživanja, test, simulacija odbrane) koriste **izmerene** meteo podatke za sate prognoze, ne vremensku prognozu.
- Pretpostavlja se da i `weather_test.csv` sadrži izmerene vrednosti: zadatak ga opisuje kao podatke za narednih 7 dana posle trening skupa, „u istom obliku kao trening meteorološki podaci“. Osetljivost modela na grešku vremenske prognoze se ne ispituje.
- U izveštaju projekta se navodi da brojevi važe pod tim uslovom. Ako bi fajl sadržao vremensku prognozu, greška bi bila veća za oba modela, a novi model bi mogao biti osetljiviji, jer četiri od šest novih ulaza zavise od temperature. Deo tih ulaza (`temp_dan_pre_7d`, `temp` u `razlika_temp_7d` pre 168 h) dolazi iz već izmerenih podataka u bazi.

**Razlog:** pretpostavka odgovara opisu fajla u zadatku, a pravi uslovi se mogu videti tek na odbrani. Ispitivanje osetljivosti ne bi promenilo odluku 44, a odnelo bi vreme pred implementaciju.

### 49. Ugovor za novi model: dodatni ulazi i istorija u `napravi_ulaze`

*Potvrđeno 12. 12. 2026* (pitanje 32). Dopunjuje odluke 19, 28 i 35; menja [ugovor](faze/ugovor.md), odeljke 7–10 (faza 10).

- **Konstante:** `KONFIGURACIJA_MODELA` dobija ključ `dodatni_ulazi` sa šest ulaza iz odluke 44, a nova konstanta `DOZVOLJENI_DODATNI_ULAZI` navodi dozvoljena imena. `PODRAZUMEVANI_HIPERPARAMETRI` su `[256, 128]`, 18 epoha, batch 256, stopa 0,001, `relu`, `mape`.
- **Lista ulaza:** dosadašnjih 15, pa `dodatni_ulazi` redom iz konfiguracije. Konfiguracija bez tog ključa (`model_v1`–`model_v3`) daje dosadašnju listu. Definicije su u ugovoru (odeljak 8) i jednake su `Nikola/lab/ulazi.py`.
- **Popunjena `temp`:** u treningu linearna interpolacija cele kolone `temp` iz baze do kraja perioda (unutar podataka), u prognozi isto popunjavanje kao za `temp` sata cilja (odluke 3 i 11).
- **`info.json`:** `konfiguracija_modela` sadrži `dodatni_ulazi` samo kada ih konfiguracija ima.
- **`napravi_ulaze`** dobija neobavezan poslednji parametar `istorija` (kolone `potrosnja` i `temp`, satni indeks od `vremena[0] − 672 h` do `vremena[-1]`). Formule novih ulaza su samo tu (odluka 35), a istoriju priprema pozivalac, kao i `potrosnja_pre_7d` i `meteo`. Ostali potpisi su isti.

**Razlog:** odluka 35 ostaje: ulazi se prave na jednom mestu. Pravila popunjavanja i odbijanja ostaju kod pozivaoca, gde se već razlikuju za trening i prognozu. Stare verzije modela i postojeći pozivi rade bez izmene.


### 50. Prazan dodatni ulaz u treningu: sat se preskače

*Potvrđeno 12. 12. 2026* (pitanje 33). Dopunjuje odluke 3 i 49.

- Ako sat koji bi ušao u trening ima prazan dodatni ulaz, sat se preskače, kao sat bez meteo ulaza (odluka 3). U `_sati_za_trening` to je razlog `bez_dodatnih`.
- To je moguće samo za `temp_dan_pre_7d` i `razlika_temp_7d`, i to samo kada je ceo dan `datum(t) − 7`, odnosno sat `t − 168 h`, pre prve važeće `temp` u bazi, a potrošnja pre 7 dana postoji (potrošnja počinje bar 7 dana pre meteo podataka). Ostali dodatni ulazi ne mogu biti prazni na satu koji ima `potrosnja_pre_7d` i `temp`.
- U stvarnim podacima takvog sata nema, pa broj primera ostaje isti kao za `model_v3`.

**Razlog:** isto pravilo kao za ostale ulaze; trening ne pada zbog nekoliko sati na početku nepotpuno uvezenih podataka.


### 51. Meteo istorija pre uvezenog perioda: prognoza se ne pokreće

*Potvrđeno 12. 12. 2026* (pitanje 34). Dopunjuje odluke 11 i 49.

- Model sa dodatnim ulazima iz `temp` pri prognozi traži popunjenu `temp` od `datum(početka) − 7 dana` 00:00. Ako je taj sat pre početka uvezenog meteo perioda za više od `MAKS_SATI_VAN_METEO_PERIODA` sati, prognoza se ne pokreće (`PrognozaOdbijena`), bez traga u bazi i u `exports/`.
- Poruka navodi početak meteo podataka i najraniji mogući početni datum, npr. „Prognoza nije pokrenuta: meteorološki podaci postoje tek od 5. 1. 2018. 00:00, a model koristi i meteorološke podatke iz 7 dana prije prognoze; izaberite početni datum 12. 1. 2018. ili kasniji.“
- Unutar tog ograničenja `temp` istorije se popunjava isto kao `temp` sata cilja (odluke 3 i 11). Verzije bez dodatnih ulaza se ne menjaju.

**Razlog:** isto kao postojeće pravilo odluke 11 za početak pre meteo perioda: van uvezenog perioda se ne izmišlja više od 6 sati.

### 52. Podaci za trening su u javnom repozitorijumu

*Potvrđeno 12. 12. 2026* (pitanje 36, izbor C). Menja odluku 23 u delu o podacima sa predmeta.

- Folder `Training/` (`Load Data` i `Weather Data`, oko 19 MB) postaje deo javnog repozitorijuma na GitHubu i uklanja se iz `.gitignore`. Korisnik je izabrao objavljivanje podataka uz uslov da predmet to dozvoljava.
- Cilj: posle preuzimanja sa GitHuba projekat radi na drugom računaru bez dodatnih fajlova. Uvoz, trening (isti model kao `model_v4`, uz iste verzije biblioteka, odluka 4), prognoza i spori testovi (`pytest -m spori`) imaju sve što im treba.
- Folder `Test/` sa odbrane (`weather_test.csv`, `forecast_template.csv`) nije deo ove odluke, jer se dobija tek na odbrani.
- Šta se još objavljuje (izveštaj, istraživanje iz `Nikola/`, verzije modela, plan i faze) i kako se fajlovi raspoređuju odlučuje se posebno, pitanje po pitanje. Izmena `.gitignore`, commit i push rade se tek kada korisnik to zatraži, posle commita faze 10.

**Razlog:** bez podataka repozitorijum sadrži samo kod. Aplikacija ne može ni da trenira ni da napravi prognozu, jer i model sa dodatnim ulazima traži potrošnju iz 28 dana pre prognoze i temperaturu iz 7 dana pre nje iz baze.

### 53. Istraživanje za `model_v4` postaje deo projekta

*Potvrđeno 12. 12. 2026* (pitanje 37, izbor A). Dopunjuje odluke 23 i 44.

- Kod istraživanja iz `Nikola/lab/` prelazi u novi folder `istrazivanje/` u korenu projekta. Prilagođava se da radi sa bazom projekta (`data/potrosnja.db`) umesto sa sopstvenom kopijom, a rezultate piše u projekat, ne u `Nikola/`.
- Rezultati prelaze u `docs/izvestaj/`: `istrazivanje.csv` (sadašnji `Nikola/rezultati/rezultati.csv`) i `istrazivanje.md` (sređen `Nikola/IZVESTAJ.md`, bez promptova, zapisa o izolaciji i drugih zapisa procesa rada).
- Izveštaj projekta citira samo fajlove projekta. Oznaka [N] (`Nikola/`) zamenjuje se izvorom iz `docs/izvestaj/istrazivanje.*`, a svaki broj mora moći ponovo da se dobije iz koda u `istrazivanje/`.
- Velike međurezultate (prognoze po satu, oko 46 MB, i `analiza_greske.pkl`) kod pravi ponovo i oni nisu u repozitorijumu. Gde se pišu, određuje faza.
- `Nikola/` ostaje lokalna lična arhiva, ostaje u `.gitignore` i ne menja se.
- Posao je nova faza implementacije (odluka 20), sa nezavisnom proverom (odluka 22). Faza počinje posle commita faze 10. U njoj se rešava i otvoreno pitanje kako se pravila slojeva (odluka 24) primenjuju na `istrazivanje/`: kod istraživanja sada direktno koristi `data_access.repozitorijum`, privatne funkcije `services/priprema.py` i sopstveni trening u Kerasu.

**Razlog:** brojevi o novom modelu u izveštaju (foldovi F1–F3, test 2,64 %, Labor Day, ansambl) moraju imati izvor u projektu, a projekat preuzet sa GitHuba mora moći da ih ponovi.

### 54. Ceo folder `docs/` je u repozitorijumu

*Potvrđeno 12. 12. 2026* (pitanje 38, izbor B). Menja odluku 23 u delu o izveštaju.

- `docs/` se uklanja iz `.gitignore`. Na GitHub idu izveštaj i njegovi izvori (`docs/izvestaj/`, uključujući `istrazivanje.*` iz odluke 53), ali i plan rada (`docs/plan-rada.md`) i faze sa ugovorom (`docs/faze/`). Ceo tok rada je javno vidljiv.
- Izveštaj se više ne predaje samo kao poseban fajl: `izvestaj.md` i `izvestaj.docx` su u repozitorijumu.
- Pravilo da dokumenti ne navode alate ni asistente kojima je rađeno i dalje važi. Pre objavljivanja se zato preformulišu mesta koja imenuju lokalno uputstvo za rad (sada odluka 20 u planu i `docs/faze/README.md`, korak „Agent prvo čita …“). Samo uputstvo ostaje isključeno iz gita (`.git/info/exclude`). Reč „agent“, u smislu zasebne sesije koja radi jednu fazu, ostaje, jer je korisnik izabrao objavljivanje celog toka rada.
- Ostala lična mesta u dokumentima (npr. putanje sa korisničkim imenom) proveravaju se pre prvog pusha.

**Razlog:** projekat na GitHubu treba da bude kompletan: kod, podaci (odluka 52), izveštaj sa izvorima brojeva i dokumentacija o tome kako je nastao.

### 55. U repozitorijumu je samo finalni model `model_v4`

*Potvrđeno 12. 12. 2026* (pitanje 39, izbor A). Dopunjuje odluke 18 i 44.

- Na GitHub ide samo `models/model_v4/` (`model.keras`, `scaler.joblib`, `info.json`, oko 0,5 MB). `models/model_v1`–`model_v3` ostaju lokalno; u `.gitignore` je `models/*` sa izuzetkom `!models/model_v4/`.
- Posle preuzimanja i uvoza podataka prognoza radi odmah, bez treninga, sa modelom opisanim u izveštaju. Trening u preuzetom projektu pravi `model_v5` (sledeći slobodan broj, odluka 18).
- Spori testovi koji sada koriste `models/model_v3` (`tests/test_dodatni_ulazi.py`) u preuzetom projektu bi se preskočili. Faza iz odluke 53 ih prevezuje na fajlove koji su u repozitorijumu (`Training/` ili `models/model_v4`), uz dozvolu korisnika za izmenu testova faze 10.

**Razlog:** projekat preuzet sa GitHuba daje tačno model iz izveštaja, i kada se biblioteke ili računar razlikuju. Probni i raniji modeli bi samo zbunjivali, jer imaju skoro iste opise.

### 56. Baza se pravi skriptom iz `Training/`; nije u repozitorijumu

*Potvrđeno 12. 12. 2026* (pitanje 40, izbor C). Dopunjuje odluke 23, 24 i 52.

- `data/potrosnja.db` ostaje van gita (`data/` ostaje u `.gitignore`), kao i `exports/` i `simulacija/`.
- Nov skript `alati/pripremi_bazu.py` jednom komandom pravi bazu radnog foldera iz `Training/`: uvozi sve dnevne fajlove potrošnje i sva četiri meteo fajla, isključivo preko servisa za uvoz (`services.uvoz`), kao kartica „Uvoz“. Baza zato prolazi isto čišćenje i ima isti dnevnik uvoza kao baza napravljena kroz aplikaciju. Obrazac je isti kao kod `alati/pripremi_simulaciju.py` (argumenti za folder `Training/` i ciljni radni folder, podrazumevano koren projekta).
- Skript ne dira `models/` ni `exports/`. Ponašanje kada baza već postoji određuje faza (pitanje korisniku).
- Uvoz kroz karticu „Uvoz“ ostaje ravnopravan način; README navodi oba.
- Skript se radi u fazi iz odluke 53 ili u posebnoj fazi, sa testovima i nezavisnom proverom (odluka 22).

**Razlog:** baza nastaje iz koda i sirovih podataka, kako zadatak traži, a podaci nisu dvaput u repozitorijumu. U gitu nema binarnog fajla koji se menja posle svake prognoze, a priprema posle preuzimanja je jedna komanda.

### 57. Tačne verzije biblioteka u `requirements.txt`

*Potvrđeno 12. 12. 2026* (pitanje 41, izbor A). Dopunjuje odluku 4 (ponovljivost finalnog treninga).

- `requirements.txt` navodi tačne verzije (`==`) devet paketa koje projekat direktno koristi, iste kao u `.venv` u kom je istreniran `model_v4`:

  ```
  tensorflow==2.22.0
  keras==3.16.0
  numpy==2.5.5
  pandas==3.1.2
  scikit-learn==1.9.1
  streamlit==1.68.0
  holidays==0.110
  joblib==1.6.0
  pytest==9.2.0
  ```

- `keras` se navodi posebno, jer ga projekat uvozi direktno. Ostale (posredne) zavisnosti bira pip, pa instalacija radi i van Windowsa.
- README navodi Python 3.13 (projekat je rađen sa 3.13.2).
- Izmena se radi u fazi pripreme repozitorijuma, posle koje se brzi i spori testovi pokreću u novom okruženju napravljenom samo iz `requirements.txt`.

**Razlog:** isti trening sa istim verzijama daje isti model (odluka 4), a nova verzija `holidays` može drugačije da označi praznike. Pun spisak (`pip freeze`) bi vezao instalaciju za Windows.

### 58. Odluke 52–57 se rade u dve faze: 11 i 12

*Potvrđeno 12. 12. 2026* (pitanje 42, izbor A). Dopunjuje odluku 20.

- **Faza 11 „Istraživanje u projektu“** (odluka 53): kod iz `Nikola/lab/` prelazi u `istrazivanje/` i radi sa bazom projekta; rezultati prelaze u `docs/izvestaj/istrazivanje.csv` i `istrazivanje.md`; izveštaj umesto [N] citira te fajlove. U fazi se rešava kako pravila slojeva (odluka 24) važe za `istrazivanje/`.
- **Faza 12 „Priprema repozitorijuma“** (odluke 52 i 54–57): `alati/pripremi_bazu.py` sa testovima; `requirements.txt`; `.gitignore` (`Training/`, `docs/`, `models/model_v4/`); README; preformulisana pominjanja lokalnog uputstva za rad; spori testovi vezani za fajlove iz repozitorijuma. Faza se završava proverom „preuzmi i pokreni“: `git clone` u prazan folder, novo okruženje samo iz `requirements.txt`, `pripremi_bazu.py`, prognoza sa `model_v4` i oba skupa testova.
- Redosled: commit faze 10 (posle ručne provere korisnika), pa faza 11, pa faza 12. Svaka faza se završava nezavisnom proverom (odluka 22) i commitom. Push na GitHub radi korisnik ili se radi na njegov izričit zahtev, posle faze 12.

**Razlog:** svaka faza je dovoljno mala za jednu sesiju i nezavisnu proveru, a izmene istraživanja i pripreme repozitorijuma se ne mešaju u istom `git diff`. Provera u čistom folderu na kraju faze 12 proverava i rezultat faze 11.

### 59. Pravila slojeva za `istrazivanje/`: kao za `alati/`

*Potvrđeno 12. 12. 2026* (pitanje 43, izbor A). Dopunjuje odluke 24 i 53.

- `istrazivanje/` je pomoćni kod van aplikacije, kao `alati/`. Sme da koristi `data_access`, privatne funkcije servisa (npr. `priprema._potrosnja_po_satu`, `_meteo_po_satu`, `_sati_perioda`, `_maska_izuzetih`) i sopstveni trening u Kerasu (dropout, L2, težine, relativni cilj).
- Ne menja bazu projekta: radi nad kopijom `data/potrosnja.db` u svom radnom folderu ili je otvara samo za čitanje (faza 11 bira i obrazlaže). Ne piše u `models/`, `exports/` ni `simulacija/`; sačuvani kandidat (korak 8 istraživanja) ide u radni folder istraživanja, van gita.
- `app.py`, `eksperimenti.py` i `services/` ne uvoze ništa iz `istrazivanje/`. Test slojeva to proverava.

**Razlog:** kod istraživanja se menja što manje, pa brojevi u `istrazivanje.csv` ostaju isti i lako se ponavljaju. Proširenje servisa i ugovora samo za istraživanje bilo bi veće od koristi.

### 60. `alati/pripremi_bazu.py` odbija postojeću bazu; `--zameni` je pravi ponovo

*Potvrđeno 12. 12. 2026* (pitanje 44, izbor A). Dopunjuje odluku 56.

- Ako `data/potrosnja.db` u ciljnom radnom folderu postoji, skript ništa ne menja: ispisuje da baza postoji i kako se zamenjuje, i završava se sa kodom različitim od nule.
- Sa opcijom `--zameni` briše samo `data/potrosnja.db` i pravi novu bazu. `models/` i `exports/` ne dira.

**Razlog:** prognoze i dnevnik uvoza u postojećoj bazi se ne gube slučajno, a ponovni uvoz preko postojeće baze bi duplirao redove dnevnika uvoza (kao u korenskoj bazi posle faze 9).

### 61. Spori testovi faze 10 rade nad fajlovima iz repozitorijuma

*Potvrđeno 12. 12. 2026* (pitanje 45, izbor A). Dopunjuje odluke 31 i 55; izuzetak od pravila da se testovi ranijih faza ne menjaju.

- Faza 12 sme da izmeni tri spora testa u `tests/test_dodatni_ulazi.py` (`test_spori_definicije_na_pravoj_bazi`, `test_spori_bez_curenja_i_odluka_35_na_kopiji_prave_baze`, `test_spori_model_v3_isti_ulazi_kao_trening`) i njihov fixture `kopija_baze`.
- Baza za njih se pravi u `tmp_path` uvozom iz `Training/`, kao u ostalim sporim testovima. Umesto `models/model_v3`, test o verzijama bez dodatnih ulaza koristi mali model sa 15 ulaza istreniran u `tmp_path`.
- Provere i očekivani brojevi ostaju isti (npr. 29.312 primera, bit po bit jednaka prognoza i `predvidi`, ista prognoza posle brisanja potrošnje od početka).

**Razlog:** u projektu preuzetom sa GitHuba nema `data/potrosnja.db` ni `models/model_v3` (odluke 55 i 56), pa bi se ti testovi preskočili bez upozorenja.

### 62. Ugovor upućuje na `istrazivanje/ulazi.py`

*Potvrđeno 12. 12. 2026* (pitanje 46). Dopunjuje odluke 49 i 53; menja [ugovor](faze/ugovor.md), odeljak 8 (faza 11).

- U odeljku 8 ugovora referentna implementacija dodatnih ulaza je `istrazivanje/ulazi.py` umesto `Nikola/lab/ulazi.py`. Ostali tekst ugovora se ne menja.
- Jednakost proverava spori test `tests/test_istrazivanje.py`: skup iz `istrazivanje/ulazi.py` sa šest dodatnih ulaza jednak je `skup_za_trening` sa `KONFIGURACIJA_MODELA` za F0.

**Razlog:** `Nikola/` ostaje lokalna arhiva van repozitorijuma (odluka 53), pa ugovor treba da upućuje na kod koji je u projektu.

### 63. Lokalno uputstvo za rad se u `docs/` ne navodi po imenu

*Potvrđeno 12. 12. 2026* (pitanje 48, izbor A). Dopunjuje odluku 54.

- Osim odluke 20 i koraka u `docs/faze/README.md`, bez imena fajla se preformulišu i pominjanja lokalnog uputstva za rad u odlukama 54 i 58 i u fajlu faze 12 (zadaci 4 i 5), npr. „lokalno uputstvo za rad, koje nije u repozitorijumu“. Smisao odluka se ne menja.
- Uputstvo ostaje isključeno iz gita preko `.git/info/exclude`.

**Razlog:** pravilo da dokumenti ne navode alate ni asistente kojima je rađeno (odluka 54) važi za ceo `docs/`, koji ide u javni repozitorijum.

### 64. Ugovor, odeljak 1, usklađen sa fazama 11 i 12

*Potvrđeno 12. 12. 2026* (pitanje 49, izbor A). Dopunjuje odluke 53, 54 i 56; menja [ugovor](faze/ugovor.md), odeljak 1.

- Struktura projekta u odeljku 1 ugovora navodi i `alati/pripremi_bazu.py` (odluke 56 i 60) i folder `istrazivanje/` (odluke 53 i 59).
- Rečenica da je `docs/izvestaj/` „samo lokalni i nije u gitu (odluka 23)“ zamenjena je rečenicom da je u repozitorijumu (odluka 54).
- U statusu ugovora je dodata ova odluka. Ostali tekst ugovora se ne menja.

**Razlog:** ugovor opisuje strukturu projekta kakva je u repozitorijumu, a odeljak 1 je posle faza 11 i 12 bio zastareo.

### 65. Podaci za trening ipak nisu u repozitorijumu

*Potvrđeno 12. 12. 2026* (pitanje 50). Preinačuje odluku 52; dopunjuje odluke 56 i 61.

- `Training/` se vraća u `.gitignore` i ne ide na GitHub. Ostale odluke o sadržaju repozitorijuma (53–57) važe.
- Posle preuzimanja korisnik sam stavlja `Training/` u koren projekta (ili ga navodi opcijom `--training`), pa pravi bazu skriptom `alati/pripremi_bazu.py` ili kroz karticu „Uvoz“. README to opisuje.
- Bez `Training/` preuzeti projekat nema bazu, pa ni prognozu, trening ni istraživanje, a spori testovi se preskaču (kao do odluke 52).
- Provera „preuzmi i pokreni“ iz faze 12 rađena je sa `Training/` u kopiji; posle ove odluke ona odgovara projektu preuzetom sa GitHuba uz dodat folder `Training/`.

**Razlog:** korisnik smatra da podaci sa predmeta nisu potrebni u repozitorijumu.

## Otvorena pitanja

Sva ranija otvorena pitanja su rešena:

| Pitanje | Rešenje |
|---|---|
| 1. Uporedni prikaz prognoze i ostvarene potrošnje | odluka 29 |
| 2. Dva značenja reči „verzija“ | odluka 21 |
| 3. Broj verzije finalnog modela | faza 8 plana ispravljena; faza implementacije 9 |
| 4. Period validacije u kartici „Trening“ | odluka 32 |
| 5. Zemlja za praznike u `info.json` | odluka 28 |
| 6. Najbolja epoha pri validaciji | odluka 32 |
| 7. Jezik interfejsa | odluka 30 |
| 8–11. Pravila testiranja | odluka 31 |

Pitanja iz pregleda ugovora (8. 12. 2026), pre faze 0:

12. ~~**NULL iz uvoza briše postojeću potrošnju.**~~ *Rešeno odlukom 33.*
13. ~~**`vreme_uvoza` nema ko da popuni.**~~ *Rešeno odlukom 34.*
14. ~~**Ulazi za trening i za prognozu prave se na dva mesta.**~~ *Rešeno odlukom 35.*
15. ~~**Sitna pojašnjenja ugovora.**~~ *Rešeno odlukom 36.*

Pitanja koja se rešavaju tokom implementacije, kada budu poznati rezultati: granice meteo kolona (posle faze 1; rešeno, pitanje 16) i pobednički eksperiment (posle faze 7).

Nova pitanja koja se pojave tokom implementacije beležiti ovde.

Pitanja iz faze 1 (10. 12. 2026); nalazi su u `docs/izvestaj/profilisanje.md`, a poređenje sa planom u „Predaja“ faze 1:

16. ~~**Fizičke granice meteo kolona (odluka 10).**~~ *Rešeno 10. 12. 2026: predlog prihvaćen u celini, upisan u odluke 3 i 10.* *Predlog je bio:* prihvatiti tabelu iz odeljka 5 izveštaja (`dew` −40 … 45, `precip` 0 … 305, `snow` 0 … 30, `snowdepth` 0 … 500, `windspeed` 0 … 250, `windgust` 0 … 410, `winddir` 0 … 360, `sealevelpressure` 870 … 1.085, `cloudcover` 0 … 100, `visibility` 0 … 300, `solarradiation` 0 … 1.400, `solarenergy` 0 … 5, `uvindex` 0 … 15) i promeniti donju granicu za `humidity` sa 0 na 1, jer je u podacima 7 izolovanih nula, a stvarna vlažnost ne pada ispod 8 %. U trening podacima nove granice odbacuju samo 15 vrednosti `windspeed` = −1 i 7 nula u `humidity`.
17. ~~**Epizoda snega 9–10. 2. 2020.**~~ *Rešeno 10. 12. 2026: ne dirati, upisano u odluku 10.* `snow` je 24 sata po 10,49 cm (252 cm za dan, pri +0,5 … +6,1 °C), a `snowdepth` raste do 251,99 cm. Granice je ne hvataju. *Predlog:* ništa ne menjati u uvozu, jer `snow` i `snowdepth` nisu ulazi modela (odluka 16), a nalaz navesti u izveštaju. Ako se u fazi 7 te kolone probaju kao ulaz, ovaj period izuzeti.
18. ~~**Rupe u satnoj potrošnji (odluka 3, kriterijum faze 2).**~~ *Rešeno 10. 12. 2026: predlog prihvaćen; brojevi ispravljeni u „Nalazima“, odlukama 1 i 3 i u fazi 2.* Plan navodi 290 sati u 14 rupa, duže rupe 7, 11, 23, 24, 46 i 168 h i 7 sati sa manje od 6 važećih tačaka. To je izbrojano bez pravila 20 %, niza istih vrednosti i praga od 6 tačaka. Uz sva pravila odluke 3 dobija se 308 sati u 18 rupa, duže rupe 8, 12, 24, 24, 48 i 168 h i 18 sati sa manje od 6 važećih tačaka. *Predlog:* pravila ostaju ista; u odluci 3 i u kriterijumu faze 2 ispraviti brojeve prema fazi 1, a ostale razlike iz „Predaja“ faze 1 ispraviti u „Nalazima“.

Pitanja iz faze 2 (10. 12. 2026):

19. ~~**Sati dana bez fajla u dnevniku uvoza potrošnje.**~~ *Rešeno 10. 12. 2026: predlog prihvaćen, odluka 37.* Uvoz piše red za svaki sat od prvog do poslednjeg dana serije, pa i za dane bez fajla (22. 4. 2018, 25. 10. 2020, 1–7. 4. 2021: 216 NULL sati). Faza 2 kaže da se sati pripisuju „fajlu svog dana“, a ovi dani nemaju fajl, pa ne bi bili ni u jednom redu dnevnika: zbir `broj_uvezenih` bi bio 31.896 umesto 32.112 upisanih redova, a `broj_praznih` ne bi sadržao najveću rupu (168 h). *Predlog:* sate dana bez fajla pripisati **poslednjem prethodnom fajlu** (fajlu posle koga rupa počinje); njegov `do` tada pokazuje kraj rupe, a `napomena` navodi „uključeni dani bez fajla: 2021-04-01 – 2021-04-07“. Zbirovi dnevnika su tada jednaki stanju u bazi.

Pitanja iz faze 3 (10. 12. 2026):

20. ~~**Pomak iz izuzetog perioda.**~~ *Rešeno 10. 12. 2026: predlog prihvaćen, odluka 38.* Sati 1–7. 6. 2020. kao `potrosnja_pre_7d` dobijaju potrošnju iz kraja maja 2020, koji je u korona-periodu. *Predlog:* izbacivati samo sate čiji je cilj u izuzetom periodu, a pomak iz njega dozvoliti, jer je to stvarna potrošnja u tom trenutku.

Pitanja iz provere faze 4 (10. 12. 2026):

21. ~~**Format opisa verzije modela.**~~ *Rešeno 10. 12. 2026: odluka 39.* Faza 4 piše opis kao `v1 — 2018–31. 5. 2021`, a trening od 1. 1. do datuma iste godine dobija opis `2021–28. 2. 2021`. Korisnik je izabrao format `v1 — 2018 — 31.5.2021`, bez tačke na kraju. *Predlog je bio:* datum `D.M.YYYY`; početak 1. 1. kao godina samo kada period obuhvata više godina; kraj uvek pun datum. Opis u `models/model_v1/info.json` probnog treninga korisnik je ručno uskladio sa novim formatom.

Pitanja iz faze 7 (10. 12. 2026):

22. ~~**Trening za jednokratnu ocenu na testu (odluka 4).**~~ *Rešeno 10. 12. 2026: varijanta B, odluka 40.* Plan kaže da test daje „jednu konačnu ocenu izabranog modela“, ali ne kaže kako se model za tu ocenu trenira. Ako se trenira sa validacijom, `treniraj` bira najbolju epohu po validacionom skupu koji mu se zada, pa test ne sme biti zadat kao validacija. Dve mogućnosti:
    - **A:** isti trening kao u eksperimentu (od početka do 31. 5. 2021, validacija jun–jul, težine najbolje epohe), pa prognoza za avgust. Ocenjuje se tačno model izabran na validaciji, ali između kraja treninga i testa su dva meseca.
    - **B:** trening od početka pobedničke kombinacije do 31. 7. 2021, bez validacije, sa brojem epoha jednakim medijani tri najbolje epohe, pa prognoza za avgust. To je isti postupak kao za finalni model (od početka do 30. 8, medijana epoha), samo sa krajem pre testa.

    U oba slučaja tri seeda iz `SEEDOVI_EKSPERIMENATA`, a ocena je prosek MAPE-a. *Predlog je bio:* **B**, jer test tada ocenjuje upravo postupak kojim se pravi predati model, a model kao i na odbrani vidi potrošnju do dana pre prognoze.

23. ~~**Upis odluke 41 u konstante ruši testove ranijih faza.**~~ *Rešeno 10. 12. 2026: korisnik je dozvolio izmenu testova; konstante i ugovor su usklađeni sa odlukom 41.* Sa `uvindex` u `KONFIGURACIJA_MODELA` pada 71 brzi test faza 3–5 (`test_priprema.py` 17, `test_trening.py` 12, `test_prognoza.py` 42): njihove veštačke baze nemaju kolonu `uvindex`, pa sa podrazumevanom konfiguracijom nijedan sat ne ulazi u trening („nema podataka za trening“). Sa `[128, 64]` pada i `test_app.py::test_broj_polja_za_neurone_prati_broj_slojeva` (faza 6), koji ima upisano `[64, 32, 16, 8]`; aplikacija ispravno predlaže 128, 64, 32, 16. Kod servisa je ispravan; testovi zavise od početnih podrazumevanih vrednosti, koje je faza 7 trebalo da promeni (ugovor, odeljak 7). Konstante su zato bile vraćene na početne vrednosti dok korisnik ne odluči. *Predlog je bio:* dozvoliti male izmene testova ranijih faza: dodati kolonu `uvindex` u generatore veštačkih meteo podataka u ta tri fajla (po jedan red) i u `test_app.py` očekivane vrednosti računati iz `PODRAZUMEVANI_HIPERPARAMETRI` (sužavanje na pola, odluka 7), pa upisati konstante. Usput uskladiti vrednosti ovih dveju konstanti u ugovoru (odeljak 7).
24. ~~**Ulaz „temperatura pre 7 dana“.**~~ *Rešeno 10. 12. 2026: ne dodaje se (izbor A), odluka 42.* Model precenjuje posle toplih sedmica jer ne zna vreme u satu `potrosnja_pre_7d` (faza 4). *Mogućnosti su bile:* A) model ostaje kakav je, sa nezavisnim rezultatom testa od 5,33 %; B) dodati ulaz (izmena ugovora, odeljak 8, i faza 3 i 5), proveriti ga na validaciji i u izveštaju navesti da je test pogledan pre izmene. *Predlog je bio:* A.

Pitanja iz faze 8 (11. 12. 2026):

25. ~~**Broj decimala u koloni `Load` predatog obrasca.**~~ *Rešeno 11. 12. 2026: izbor A, odluka 43.* Zadatak traži samo decimalnu tačku, a plan ne kaže koliko decimala; faza 5 je to ostavila fazi 8. Prognoza u bazi ima punu preciznost (npr. `2738.242854748003`), a stvarna 5-minutna potrošnja u fajlovima ima 3 decimale. *Mogućnosti:* A) puna preciznost, isto kao automatski CSV izvoz (odluka 36); B) zaokruživanje na 3 decimale, kao u izvornim podacima; C) na 1 decimalu. Uticaj na MAPE je zanemarljiv u sva tri slučaja (u simulaciji ispod 0,001 p. p.). *Predlog je bio:* **A**, jer se ništa ne gubi i fajl je isti kao prognoza u bazi i u izvozu.

Pitanja iz istraživanja u `Nikola/` (12. 12. 2026); nalazi su u `Nikola/IZVESTAJ.md`, odeljak 9:

26. ~~**Da li menjati projekat novim modelom.**~~ *Rešeno 12. 12. 2026: da, odluka 44.* Konačni kandidat je „potvrđeno bolji“ od `model_v3` (F0 −2,69 p. p., F1–F3 −2,18 p. p.), ali promena preinačuje odluku 42, menja ugovor i faze 3, 5 i 6, a test za novi model više nije nezavisan. *Predlog je bio:* menjati, kao nova verzija `model_v4`, uz zadržan `model_v3`.
27. ~~**Rizik za Labor Day.**~~ *Rešeno 12. 12. 2026: rizik se prihvata (izbor A), odluka 45.* Novi model na Labor Day 2019. (jedan Labor Day u treningu) precenjuje za oko 11 %, a osnova greši 4,7 %. *Mogućnosti su bile:* A) prihvatiti i navesti u izveštaju; B) pre implementacije isprobati ulaz „praznik pre 7/14 dana“ uz ulaze K4. *Predlog je bio:* A, jer finalni model ima tri Labor Day-a u treningu, a sa dva ili tri primera praznika greška je mala.
28. ~~**Dropout (K10a).**~~ *Rešeno 12. 12. 2026: ne dodaje se (izbor A), odluka 46.* Uz K2 je dropout znatno smanjio grešku na F1–F3, ali je odbačen pri spajanju jer je F0 bio lošiji za 0,02 p. p. *Mogućnosti su bile:* A) ne dodavati i ne menjati pravilo posle rezultata; B) unapred najavljen pokušaj „konačni model + dropout 0,1“ sa istim pravilom. *Predlog je bio:* A.
29. ~~**Ansambl (K8).**~~ *Rešeno 12. 12. 2026: ne uvodi se (izbor A), odluka 47.* Prosek prognoza tri modela daje još 0,2–0,3 p. p., ali projekat čuva jedan model po verziji (odluka 18). *Mogućnosti su bile:* A) jedan model po verziji; B) ansambl tri modela u jednoj verziji. *Predlog je bio:* A.
30. ~~**`poredjenje_gb.py` u `Nikola/`.**~~ *Rešeno 12. 12. 2026: fajl nije potreban.* Fajl, koji nije napravio nijedan prompt i otvarao je bazu projekta, više ne postoji. Poređenje sa gradient boostingom se ne radi; za odbranu je dovoljno poređenje sa naivnom prognozom. Ne menja nijednu odluku.
31. ~~**Meteo podaci u oceni.**~~ *Rešeno 12. 12. 2026: pretpostavka prihvaćena (izbor A), odluka 48.* Ocene koriste izmerene meteo podatke, a zadatak ne kaže da li `weather_test.csv` sadrži izmerene ili prognozirane vrednosti. *Mogućnosti su bile:* A) pretpostaviti izmerene vrednosti i to navesti u izveštaju; B) pre implementacije ispitati osetljivost na veštačku grešku temperature. *Predlog je bio:* A.

Pitanja iz faze 10 (12. 12. 2026, [faza-10-model-v4.md](faze/faza-10-model-v4.md)):

32. ~~**Izmena ugovora za novi model (odluka 44).**~~ *Rešeno 12. 12. 2026: predlog prihvaćen, odluka 49.* Odluka 44 dozvoljava izmenu ugovora (odeljci 7–9), ali tekst nije odlučen. Novi ulazi traže istoriju: potrošnju do 672 h unazad i `temp` do 168 h unazad (i ceo kalendarski dan pre 7 dana), a `napravi_ulaze` sada dobija samo vrednosti za sate cilja. *Predlog:*
    - **Odeljak 7:** `KONFIGURACIJA_MODELA` dobija ključ `dodatni_ulazi` = `['temp_sr_24h', 'temp_sr_72h', 'temp_dan_pre_7d', 'razlika_temp_7d', 'potrosnja_pre_14d', 'prosek_4_sedmice']`. Nova konstanta `DOZVOLJENI_DODATNI_ULAZI` sa istih šest imena, tim redom. `PODRAZUMEVANI_HIPERPARAMETRI = Hiperparametri([256, 128], 18, 256, 0.001, 'relu', KONFIGURACIJA_MODELA['funkcija_gubitka'])`.
    - **Odeljak 8:** lista ulaza je dosadašnjih 15 pa `dodatni_ulazi` redom iz konfiguracije. Ključ nije obavezan: konfiguracija bez njega (`model_v1`–`model_v3`) daje dosadašnju listu. `lista_ulaza` baca `NevazeciZahtev` za ime van `DOZVOLJENI_DODATNI_ULAZI` ili ponovljeno ime. Definicije, kao u `Nikola/lab/ulazi.py`:

      | Ulaz | Definicija |
      |---|---|
      | `temp_sr_24h` | prosek popunjene `temp` u satima `[t − 23 h, t]`; prazne vrednosti se preskaču |
      | `temp_sr_72h` | isto za `[t − 71 h, t]` |
      | `temp_dan_pre_7d` | prosek popunjene `temp` kalendarskog dana `datum(t) − 7` |
      | `razlika_temp_7d` | `temp(t) − temp(t − 168 h)`, obe popunjene |
      | `potrosnja_pre_14d` | potrošnja u `t − 336 h`; ako je nema, `t − 504 h`, `t − 672 h`, pa `t − 168 h` |
      | `prosek_4_sedmice` | prosek potrošnje u `t − 168`, `−336`, `−504`, `−672 h`; nedostajuće se izostavljaju |

      **Popunjena `temp`** su vrednosti `temp` sa rupama popunjenim linearnom interpolacijom unutar podataka. U treningu se interpolira cela kolona `temp` iz baze, od prvog sata do kraja perioda, pa ivica pročitanog prozora ne menja vrednost (kao u istraživanju). U prognozi se `temp` istorije i horizonta popunjava isto kao `temp` sata cilja (odluke 3 i 11), nad uvezenim meteo periodom.
    - **Odeljak 9:** `konfiguracija_modela` u `info.json` dobija `dodatni_ulazi` samo kada ih konfiguracija ima; verzija bez dodatnih ulaza ima isti `info.json` kao do sada. Za `model_v4` `ulazi` ima 21 ime.
    - **Odeljak 10:** jedan nov, neobavezan parametar na kraju:

      ```python
      def napravi_ulaze(vremena, potrosnja_pre_7d, meteo, konfiguracija, zemlja,
                        istorija: pd.DataFrame | None = None) -> pd.DataFrame
          # istorija: potrebna samo ako konfiguracija ima dodatne ulaze; kolone 'potrosnja' i 'temp',
          # indeks = pun satni opseg koji obuhvata bar [vremena[0] − 672 h, vremena[-1]].
          # 'potrosnja': samo potrošnja poznata u trenutku prognoze (NaN = nema podatka);
          # 'temp': popunjena temperatura (popunjava pozivalac, odluke 3 i 11).
          # Iz nje računa dodatne ulaze; nedostaje li istorija ili ostane prazna vrednost: ValueError.
      ```

      *Obrazloženje:* formule novih ulaza su samo u `napravi_ulaze`, pa odluka 35 važi i za njih. Istoriju priprema pozivalac, kao i sada `potrosnja_pre_7d` i `meteo`, jer se pravila razlikuju: trening ne popunjava meteo ulaze sata cilja i preskače sate, a prognoza popunjava po odluci 11 i odbija zahtev porukom korisniku. Parametar je neobavezan i poslednji, pa postojeći pozivi i verzije bez dodatnih ulaza rade bez izmene. Jedna tabela, a ne dva parametra, jer obe serije imaju isti satni indeks i isto pravilo pokrivanja. Potpisi `skup_za_trening`, `pokreni_prognozu` i `treniraj` ostaju isti; `trening.py` samo upisuje `dodatni_ulazi` u `info.json`.
33. ~~**Prazan novi ulaz u treningu.**~~ *Rešeno 12. 12. 2026: izbor A, odluka 50.* Novi ulazi iz potrošnje ne mogu biti prazni kada sat ima `potrosnja_pre_7d`, jer koriste iste pomake (168–672 h, a potrošnja se čita 672 h unazad). `temp_sr_24h` i `temp_sr_72h` ne mogu biti prazni kada sat ima `temp`. `temp_dan_pre_7d` i `razlika_temp_7d` su prazni samo ako su ceo dan `datum(t) − 7`, odnosno sat `t − 168 h`, pre prve važeće `temp` u bazi, a potrošnja pre 7 dana postoji: dakle samo kada potrošnja u bazi počinje bar 7 dana pre meteo podataka. U stvarnim podacima takvog sata nema: potrošnja i meteo počinju 1. 1. 2018. 00:00, a `temp` je važeća od prvog sata (provereno na bazi). *Mogućnosti:* A) takav sat se preskače, kao sat bez meteo ulaza (odluka 3), sa novim razlogom `bez_dodatnih` u `_sati_za_trening`; B) trening se odbija (`NevazeciZahtev`) sa porukom. *Predlog:* **A**, isto pravilo kao za ostale ulaze; u stvarnim podacima broj primera ostaje isti (29.312 za finalni trening).
34. ~~**Meteo istorija pre uvezenog perioda u prognozi.**~~ *Rešeno 12. 12. 2026: izbor A, odluka 51.* Pri prognozi novi model traži popunjenu `temp` od `datum(početka) − 7 dana` 00:00 (za `temp_dan_pre_7d`; `razlika_temp_7d` i proseci traže manje). Odluka 11 van uvezenog meteo perioda dozvoljava popunjavanje najviše 6 sati. Ako je taj sat pre početka uvezenog perioda za više od 6 sati (prognoza u prvoj sedmici meteo podataka), `temp` istorije ne sme da se popuni, pa bi ulaz ostao prazan. Na odbrani se to ne dešava (baza ima meteo od 1. 1. 2018). Ulazi iz potrošnje ne mogu biti prazni kad postoji `potrosnja_pre_7d` (isti pomaci i iste zamene). *Mogućnosti:* A) prognoza se ne pokreće (`PrognozaOdbijena`), sa porukom kao za početak pre meteo perioda, npr. „Prognoza nije pokrenuta: meteorološki podaci postoje tek od 5. 1. 2018. 00:00, a model koristi i meteorološke podatke iz 7 dana prije prognoze; izaberite početni datum 12. 1. 2018. ili kasniji.“; B) `temp` istorije se popunjava prvom poznatom vrednošću bez ograničenja od 6 sati. *Predlog:* **A**, isto kao postojeće pravilo odluke 11 za početak pre meteo perioda; verzije bez dodatnih ulaza se ne menjaju.
35. ~~**Test faze 4 pada zbog odluke 49.**~~ *Rešeno 12. 12. 2026: izbor A, korisnik je dozvolio izmenu tog očekivanja u `tests/test_trening.py` (faza 10).* `tests/test_trening.py::test_info_po_ugovoru_bez_validacije` (red 129) trenira sa podrazumevanom konfiguracijom i očekuje `info['konfiguracija_modela'] == {'meteo_ulazi': …, 'polupraznik': …}`. Po odluci 49 `info.json` sada beleži i `dodatni_ulazi` kada ih konfiguracija ima, a podrazumevana konfiguracija ih ima, pa test pada (`Left contains 1 more item: dodatni_ulazi`). Kod je po ugovoru; test zavisi od stare podrazumevane konfiguracije, kao u pitanju 23. Ostali testovi faze 4, 7 i 8 prolaze (brzi i spori). *Mogućnosti:* A) dozvoliti izmenu samo tog očekivanja: rečnik se dopunjuje sa `'dodatni_ulazi': KONFIGURACIJA_MODELA['dodatni_ulazi']` (jedan red); B) test ostaje kakav jeste i pada. *Predlog:* **A**; test i dalje proverava ceo `info.json` po ugovoru (odeljak 9).

Pitanja o sadržaju repozitorijuma na GitHubu (12. 12. 2026):

36. ~~**Podaci za trening u repozitorijumu.**~~ *Rešeno 12. 12. 2026: izbor C, odluka 52.* Repozitorijum je javan, a `Training/`, `data/` i `models/` nisu u njemu, pa projekat preuzet sa GitHuba ne može ni da trenira ni da napravi prognozu. *Mogućnosti su bile:* A) repozitorijum postaje privatan, a `Training/` ide u njega; B) repozitorijum ostaje javan, bez podataka, sa uputstvom gde se stavlja `Training/`; C) javni repozitorijum sa podacima, ako predmet to dozvoljava. *Predlog je bio:* A.
37. ~~**Istraživanje iz `Nikola/`.**~~ *Rešeno 12. 12. 2026: izbor A, odluka 53.* Izveštaj uzima brojeve o `model_v4` iz `Nikola/`, a taj folder je lično testno okruženje i ne treba da bude izvor. *Mogućnosti su bile:* A) kod prelazi u `istrazivanje/`, a rezultati u `docs/izvestaj/istrazivanje.*`; B) prelaze samo rezultati, a kod ostaje u `Nikola/`; C) iz istraživanja ništa ne prelazi, a brojevi bez izvora u projektu ispadaju iz izveštaja. *Predlog je bio:* A.
38. ~~**Šta iz `docs/` ide na GitHub.**~~ *Rešeno 12. 12. 2026: izbor B, odluka 54.* Ceo `docs/` je bio u `.gitignore`, a izveštaj se predavao posebno jer je citirao podatke koji se nisu delili (odluka 23); po odluci 52 taj razlog više ne važi. *Mogućnosti su bile:* A) samo `docs/izvestaj/`, a plan i faze ostaju lokalno; B) ceo `docs/`, sa planom i fazama; C) ništa iz `docs/`, izveštaj se predaje posebno. *Predlog je bio:* A, jer plan i faze opisuju rad sa agentima.
39. ~~**Koje verzije modela idu na GitHub.**~~ *Rešeno 12. 12. 2026: izbor A, odluka 55.* `models/` je bio u `.gitignore`, pa preuzeti projekat nije imao nijedan model. *Mogućnosti su bile:* A) samo `model_v4`; B) `model_v3` i `model_v4`; C) sve verzije `v1`–`v4`; D) nijedna, model se trenira posle preuzimanja. *Predlog je bio:* A.
40. ~~**Baza `data/potrosnja.db` i GitHub.**~~ *Rešeno 12. 12. 2026: izbor C, odluka 56.* Prognoza čita podatke iz baze, a baza nije u repozitorijumu. *Mogućnosti su bile:* A) baza ne ide na GitHub, pravi se uvozom kroz karticu „Uvoz“; B) baza ide na GitHub; C) kao A, uz skript koji jednom komandom pravi bazu iz `Training/`. *Predlog je bio:* A.
41. ~~**Verzije biblioteka u `requirements.txt`.**~~ *Rešeno 12. 12. 2026: izbor A, odluka 57.* `requirements.txt` je navodio samo imena paketa (bez `keras`), pa bi preuzeti projekat dobio novije verzije. *Mogućnosti su bile:* A) tačne verzije devet direktnih paketa i Python 3.13 u README; B) pun `pip freeze`; C) najmanje verzije (`>=`). *Predlog je bio:* A.
42. ~~**Podela posla za odluke 52–57 na faze.**~~ *Rešeno 12. 12. 2026: izbor A, odluka 58.* *Mogućnosti su bile:* A) dve faze, 11 (istraživanje u projektu) i 12 (priprema repozitorijuma sa proverom „preuzmi i pokreni“); B) jedna faza; C) tri faze, sa zasebnom fazom za `alati/pripremi_bazu.py`. *Predlog je bio:* A.

Pitanja za fajlove faza 11 i 12 (12. 12. 2026):

43. ~~**Pravila slojeva za `istrazivanje/`.**~~ *Rešeno 12. 12. 2026: izbor A, odluka 59.* Kod istraživanja direktno koristi `data_access.repozitorijum`, privatne funkcije `services/priprema.py` i sopstveni trening u Kerasu. *Mogućnosti su bile:* A) kao `alati/`: sme sve to, ali ne menja bazu i ne piše u `models/`; B) kao `eksperimenti.py`: samo javni servisi, uz proširenje servisa i ugovora. *Predlog je bio:* A.
44. ~~**`alati/pripremi_bazu.py` kada baza već postoji.**~~ *Rešeno 12. 12. 2026: izbor A, odluka 60.* *Mogućnosti su bile:* A) odbija, a sa `--zameni` briše samo bazu i pravi novu; B) uvozi preko postojeće (dnevnik uvoza dobija duple redove); C) uvek pravi novu. *Predlog je bio:* A.
45. ~~**Spori testovi faze 10 bez `data/potrosnja.db` i `models/model_v3`.**~~ *Rešeno 12. 12. 2026: izbor A, odluka 61.* *Mogućnosti su bile:* A) faza 12 sme da ih izmeni: baza iz `Training/` u `tmp_path`, mali model sa 15 ulaza umesto `model_v3`, iste provere; B) bez izmene, u preuzetom projektu se preskaču. *Predlog je bio:* A.

Pitanja iz faze 11 (12. 12. 2026, [faza-11-istrazivanje.md](faze/faza-11-istrazivanje.md)):

46. ~~**Referenca na istraživanje u ugovoru (odeljak 8).**~~ *Rešeno 12. 12. 2026: predlog prihvaćen, odluka 62.* Ugovor kaže da dodatni ulazi imaju „iste vrednosti kao `Nikola/lab/ulazi.py`“, a kod istraživanja je sada u `istrazivanje/ulazi.py` (odluka 53); `Nikola/` ostaje lokalna arhiva van repozitorijuma. Jednakost je proverena: spori test `tests/test_istrazivanje.py` pokazuje da `istrazivanje/ulazi.py` sa šest dodatnih ulaza daje isti skup kao `skup_za_trening` za F0 (razlika najviše ~1e-14, redosled sabiranja). *Predlog je bio:* u odeljku 8 zameniti `Nikola/lab/ulazi.py` sa `istrazivanje/ulazi.py`, a u statusu ugovora dodati novu odluku; ostali tekst ugovora se ne menja.
47. ~~**Broj početaka u proveri curenja u izveštaju projekta.**~~ *Rešeno 12. 12. 2026: izbor A; ispravka broja, ne menja nijednu odluku.* `izvestaj.md`, odeljak 3, kaže da je svaki dodatni ulaz prošao proveru curenja „na 551 početku prognoze“ [N]. Stari izveštaj istraživanja ima 550 u odeljku 5 i 551 u odeljku 7, a kod za tu proveru nije postojao. Faza 11 ju je dodala (`istrazivanje/provere.py --curenje <kandidat> --svi-dani`): svaki dan F0–F3 i avgusta 2021, u 00:00 i 13:00, daje 275 dana × 2 = **550** početaka; K1d, K2, K4b, K4c i konačni kandidat prolaze. `istrazivanje.md` zato navodi 550. Zadatak 6 faze dozvoljava u izveštaju projekta samo izmenu izvora. *Mogućnosti:* A) u `izvestaj.md` (i `izvestaj.docx`) promeniti „551“ u „550“; B) ostaviti 551, uz napomenu u „Predaja“. *Predlog je bio:* **A**, jer broj mora da se nađe u novom izvoru (kriterijum 3).

Pitanja iz faze 12 (12. 12. 2026, [faza-12-repozitorijum.md](faze/faza-12-repozitorijum.md)):

48. ~~**Ime lokalnog uputstva u odlukama 54 i 58 i u fajlu faze 12.**~~ *Rešeno 12. 12. 2026: izbor A, odluka 63.* Zadatak 5 faze 12 traži da u `docs/` nema pominjanja alata kojima je rađeno i preformuliše samo odluku 20 i korak u `docs/faze/README.md`. Ime lokalnog uputstva (koje otkriva alat) ostaje još u odluci 54 (dva puta), u odluci 58 („preformulisana pominjanja …“) i u fajlu faze 12 (zadaci 4 i 5). *Mogućnosti:* A) i ta mesta preformulisati bez imena fajla (npr. „lokalno uputstvo za rad, koje nije u repozitorijumu“), bez promene smisla odluka; B) ostaviti ih, jer su zapis odluka, pa ime fajla ostaje vidljivo na GitHubu. *Predlog je bio:* **A**.

49. ~~**Ugovor, odeljak 1, posle faze 12.**~~ *Rešeno 12. 12. 2026: izbor A, odluka 64.* Odeljak 1 ugovora još kaže da izveštaj i rezultati eksperimenata idu u `docs/izvestaj/`, „koji je samo lokalni i nije u gitu (odluka 23)“, što je preinačeno odlukom 54, a u strukturi projekta nema `alati/pripremi_bazu.py` (odluka 56) ni foldera `istrazivanje/` (odluka 53). Faza 12 ne sme da menja ugovor, pa je tekst ostao. *Mogućnosti:* A) u odeljku 1 dopisati `alati/pripremi_bazu.py` i `istrazivanje/` i rečenicu o izveštaju zameniti sa „`docs/izvestaj/` je u repozitorijumu (odluka 54)“, a u statusu ugovora navesti novu odluku; B) ostaviti, jer se odeljak 1 odnosi na kostur faze 0. *Predlog je bio:* **A**; ostali tekst ugovora se ne menja.
50. ~~**`Training/` u repozitorijumu.**~~ *Rešeno 12. 12. 2026: odluka 65.* Posle faze 12 u commit bi ušlo 1.333 fajla iz `Training/` (odluka 52). Korisnik je odlučio da `Training/` ipak ne ide na GitHub. *Predlog je bio:* `Training/` ostaje u repozitorijumu, jer bez njega preuzeti projekat ne može da napravi bazu.
