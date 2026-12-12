# Profilisanje sirovih podataka

*Fajl pravi skript `alati/profilisanje.py` (faza 1); ne menjati ručno. Ponovno pokretanje daje isti fajl.*

Skript čita sirove CSV fajlove iz `Training/` i ništa ne upisuje u bazu. Vreme je lokalno, a sat se označava svojim početkom (odluka 12). Brojevi su zapisani sa tačkom za hiljade i zarezom za decimale; izvorne vrednosti iz fajlova (npr. šifre) su prepisane bez zaokruživanja.

## 1. Potrošnja (`Training/Load Data`)

### 1.1 Fajlovi i opseg datuma

| Stavka | Vrednost |
|---|---:|
| Broj fajlova (`*_load.csv`) | 1.329 |
| Prvi i poslednji dan (po nazivu fajla) | 1. 1. 2018 – 30. 8. 2021 |
| Dana u opsegu | 1.338 |
| Nedostajući dani | 9 |
| Zaglavlja | `Time Stamp,Load` (1.329 fajlova) |
| Ukupno redova | 386.249 |
| Oznake koje ne odgovaraju formatu `MM/DD/YYYY HH:MM:SS` | 0 |
| Redovi čiji datum nije dan iz naziva fajla | 0 |
| Satni opseg (od prvog do poslednjeg dana, 24 sata dnevno) | 32.112 sati = 1.338 dana × 24 |

Nedostajući dani: 22. 4. 2018, 25. 10. 2020, 1. 4. 2021 – 7. 4. 2021 (7 dana).

### 1.2 Broj redova po fajlu

Najmanje redova: 39 (13. 2. 2018); najviše: 331 (2. 7. 2019). Medijana je 290. Normalan dan ima 288 tačaka na mreži od 5 minuta; dan prelaska na letnje vreme 276, a dan povratka 300. Kolona „Tačaka na mreži“ broji različite oznake na punih 5 minuta. Brojevi su redovi podataka, bez zaglavlja; fajl ima jednu liniju više.

| Redova u fajlu | Fajlova |
|---|---:|
| manje od 270 | 10 |
| 270–287 | 243 |
| tačno 288 | 166 |
| 289–310 | 905 |
| više od 310 | 5 |

Najkraći fajlovi:

| Dan | Redova | Tačaka na mreži |
|---|---:|---:|
| 13. 2. 2018 | 39 | 39 |
| 24. 10. 2020 | 74 | 74 |
| 30. 11. 2018 | 197 | 197 |
| 26. 10. 2020 | 219 | 217 |
| 24. 8. 2018 | 232 | 224 |
| 28. 9. 2018 | 233 | 230 |
| 1. 12. 2018 | 237 | 235 |
| 14. 2. 2018 | 251 | 249 |
| 23. 8. 2018 | 255 | 255 |
| 10. 3. 2018 | 265 | 263 |
| 10. 8. 2018 | 270 | 266 |
| 9. 8. 2018 | 272 | 272 |

Najduži fajlovi:

| Dan | Redova | Tačaka na mreži |
|---|---:|---:|
| 2. 7. 2019 | 331 | 285 |
| 1. 7. 2019 | 322 | 286 |
| 29. 8. 2020 | 315 | 286 |
| 18. 7. 2019 | 312 | 288 |
| 29. 4. 2021 | 312 | 288 |
| 28. 6. 2019 | 310 | 285 |
| 9. 9. 2019 | 310 | 287 |
| 21. 5. 2021 | 310 | 287 |

### 1.3 Dani promene sata

Za svaku godinu: broj redova na američke datume promene sata (druga nedelja u martu, prva nedelja u novembru) i na evropske (poslednja nedelja u martu i u oktobru). „Sat 02“ je broj redova sa oznakom `02:MM`, „sat 01“ broj redova sa oznakom `01:MM`.

| Godina | Pravilo | Mart | Redova | Sat 02 | Sat 01 | Jesen | Redova | Sat 02 | Sat 01 |
|---|---|---:|---:|---:|---:|---|---:|---:|---:|
| 2018 | SAD | 11. 3. 2018 | 278 | 0 | 12 | 4. 11. 2018 | 303 | 14 | 26 |
| 2018 | EU | 25. 3. 2018 | 287 | 12 | 12 | 28. 10. 2018 | 286 | 12 | 12 |
| 2019 | SAD | 10. 3. 2019 | 281 | 0 | 12 | 3. 11. 2019 | 300 | 12 | 24 |
| 2019 | EU | 31. 3. 2019 | 292 | 11 | 12 | 27. 10. 2019 | 292 | 12 | 12 |
| 2020 | SAD | 8. 3. 2020 | 273 | 0 | 12 | 1. 11. 2020 | 304 | 12 | 26 |
| 2020 | EU | 29. 3. 2020 | 296 | 12 | 12 | 25. 10. 2020 | nema fajla |  |  |
| 2021 | SAD | 14. 3. 2021 | 279 | 0 | 12 | 7. 11. 2021 | van opsega |  |  |
| 2021 | EU | 28. 3. 2021 | 291 | 12 | 12 | 31. 10. 2021 | van opsega |  |  |

Redosled oznaka sata 01 na dan povratka sata (SAD): oznake `01:00`–`01:55` javljaju se dvaput; tabela pokazuje da li su redovi istog para jedan do drugog u fajlu.

| Dan | Redova sa sat 01 | Ponovljenih oznaka | Parova jedan do drugog | Prva četiri reda sata 01 |
|---|---:|---:|---:|---|
| 4. 11. 2018 | 26 | 24 | 12 | `01:00` 1.815,3, `01:00` 1.741,5, `01:05` 1.802,0, `01:05` 1.738,0 |
| 3. 11. 2019 | 24 | 24 | 12 | `01:00` 1.787,4, `01:00` 1.719,2, `01:05` 1.792,5, `01:05` 1.714,1 |
| 1. 11. 2020 | 26 | 24 | 12 | `01:00` 1.774,1, `01:00` 1.701,7, `01:05` 1.761,9, `01:05` 1.697,9 |

### 1.4 Vremenske oznake

| Stavka | Vrednost |
|---|---:|
| Oznake koje nisu na punih 5 minuta | 6.029 |
| … u koliko fajlova | 1.028 od 1.329 |
| … pomak od prethodne oznake na mreži (s): min / medijana / max | 1 / 156 / 299 |
| … od toga bi zaokruživanje na 5 min promenilo sat (u odnosu na `floor` na sat) | 198 |
| Redovi čija se oznaka javlja više puta (svi redovi grupe) | 232 |
| Ponovljene oznake (redovi posle prvog) | 116 |
| … od toga sat 01 na dan povratka sata u SAD | 36 |
| … ostale | 80 |

Ponovljene oznake van dana promene sata: 80 različitih oznaka u 78 dana. Grupa sa istim vrednostima: 80 od 80; grupa čiji su redovi jedan do drugog: 80; oznaka van mreže od 5 minuta: 0. Ponovljeni red je, dakle, uvek tačna kopija prethodnog.

Oznake van mreže su pojedinačna merenja sa pomakom unutar 5-minutnog intervala (npr. `07:39:27`), uz redovna merenja na mreži; u sat ulaze po svojoj oznaci (`floor` na sat).

### 1.5 Vrednosti (sirove 5-minutne tačke)

| Stavka | Vrednost |
|---|---:|
| Prazne vrednosti | 410 |
| Vrednosti koje nisu broj | 0 |
| Vrednosti ≤ 0 | 48 (−150: 17, −5: 10, 0: 21) |
| Vrednosti < 500 | 60 (od toga > 0: 1: 12) |
| Vrednosti > 6.000 | 88 |
| Percentil 0,1 / medijana / percentil 99,9 (sve neprazne) | 1.526,8 / 2.355,3 / 4.399,8 |
| Percentil 0,1 / percentil 99,9 (samo važeće po odluci 3) | 1.528,8 / 4.371,5 |
| Maksimum | 14.498,9 (10. 8. 2020 11:55:00) |

### 1.6 Korona i promena nivoa

Satna serija posle pravila iz odluke 3, pre interpolacije. Radni dan je ponedeljak–petak koji nije američki praznik (biblioteka `holidays`, sa pomerenim danima) ni dan posle Thanksgivinga. Jutarnji odnos je prosek sati 07–09 prema proseku sati 03–04, po danu, pa prosek dana.

| Mesec (radni dani) | Sati | 2019 prosek | 2019 jutarnji odnos | 2020 prosek | 2020 jutarnji odnos | 2020 prema 2019 |
|---|---|---:|---:|---:|---:|---:|
| april | svi sati | 2.181 | 1,37 | 1.861 | 1,16 | −14,7 % |
| april | sati 08–17 | 2.426 | 1,37 | 1.966 | 1,16 | −18,9 % |
| maj | svi sati | 2.258 | 1,37 | 1.876 | 1,18 | −16,9 % |
| maj | sati 08–17 | 2.533 | 1,37 | 2.011 | 1,18 | −20,6 % |

Prosečna potrošnja po mesecu (svi dani) i razlika 2020. i 2021. prema proseku istog meseca 2018. i 2019:

| Mesec | 2018 | 2019 | 2020 | 2021 | 2020 / (2018–19) | 2021 / (2018–19) |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 2.514 | 2.433 | 2.315 | 2.223 | −6,4 % | −10,1 % |
| 2 | 2.332 | 2.374 | 2.271 | 2.278 | −3,5 % | −3,2 % |
| 3 | 2.308 | 2.280 | 2.065 | 2.077 | −10,0 % | −9,5 % |
| 4 | 2.190 | 2.122 | 1.838 | 1.938 | −14,7 % | −10,1 % |
| 5 | 2.328 | 2.191 | 1.852 | 2.030 | −18,0 % | −10,1 % |
| 6 | 2.626 | 2.588 | 2.411 | 2.595 | −7,5 % | −0,5 % |
| 7 | 3.114 | 3.273 | 3.021 | 2.831 | −5,4 % | −11,3 % |
| 8 | 3.253 | 2.942 | 2.837 | 2.885 | −8,4 % | −6,8 % |
| 9 | 2.709 | 2.544 | 2.343 | — | −10,8 % | — |
| 10 | 2.297 | 2.171 | 2.009 | — | −10,1 % | — |
| 11 | 2.250 | 2.202 | 2.015 | — | −9,5 % | — |
| 12 | 2.309 | 2.331 | 2.179 | — | −6,1 % | — |

## 2. Pravila iz odluke 3 na sirovim podacima

Svi fajlovi su spojeni u jednu seriju, redom fajlova i redova u fajlu (bez ponovnog sortiranja, kao u fazi 2). Okolina tačke je ±6 redova; medijana suseda ne uključuje samu tačku i koristi samo susede koji nisu prazni ni ≤ 0.

### 2.1 Odstupanje od medijane suseda (prag 20 %)

| Stavka | Vrednost |
|---|---:|
| Tačke koje nisu prazne ni ≤ 0 | 385.791 |
| … sa bar jednim važećim susedom | 385.791 |
| … odstupanje < 2 % | 385.473 (99,92 %) |
| … odstupanje 2–15 % | 184 |
| … odstupanje 15–20 % (blizu praga, nisu odbačene) | 2 |
| **Odbačene pravilom 20 %** | **132** |
| … od toga odstupanje > 30 % | 132 |
| … najmanje odstupanje među odbačenim | 99,9 % |
| … vrednosti > 6.000 (od ukupno) | 88 od 88 |
| … vrednosti u (0, 500) (od ukupno) | 12 od 12 |
| … vrednosti u opsegu 500–6.000 („skokovi“ koje fiksne granice ne bi uhvatile) | 32 |
| Sve neprazne tačke (i ≤ 0) sa odstupanjem > 15 % | 182, od toga > 30 %: 180 |
| Pri pragu 15 % umesto 20 %: odbačenih / od toga u opsegu 500–6.000 | 134 / 34 |

Najveći skokovi u opsegu 500–6.000:

| Oznaka | Vrednost | Medijana suseda | Odstupanje |
|---|---:|---:|---:|
| 22. 10. 2018 04:30:00 | 5.407,1 | 1.717,7 | 214,8 % |
| 21. 4. 2019 07:08:49 | 5.231,9 | 1.674,5 | 212,4 % |
| 21. 9. 2019 04:35:00 | 5.941,1 | 1.789,8 | 231,9 % |
| 3. 5. 2020 09:30:00 | 5.200,4 | 1.664,9 | 212,4 % |
| 14. 5. 2020 12:25:00 | 5.809,4 | 1.926,6 | 201,5 % |

### 2.2 Nizovi istih vrednosti (6 ili više zaredom)

Nizova: 7, tačaka u njima: 147; od toga 147 tačaka hvata samo ovo pravilo (nisu prazne, ≤ 0 ni odbačene pravilom 20 %).

| Od | Do | Tačaka | Trajanje (h) | Vrednost |
|---|---|---:|---:|---:|
| 11. 1. 2019 20:15:00 | 12. 1. 2019 01:35:00 | 71 | 5,3 | 2.722,891 |
| 21. 4. 2020 14:20:00 | 21. 4. 2020 15:30:00 | 15 | 1,2 | 1.981,871 |
| 22. 7. 2020 12:19:24 | 22. 7. 2020 12:45:00 | 7 | 0,4 | 3.932,147 |
| 29. 7. 2020 16:45:00 | 29. 7. 2020 18:10:00 | 18 | 1,4 | 4.014,967 |
| 4. 8. 2020 03:25:00 | 4. 8. 2020 03:55:00 | 7 | 0,5 | 2.585,879 |
| 21. 11. 2020 13:35:00 | 21. 11. 2020 14:15:00 | 9 | 0,7 | 1.980,897 |
| 19. 7. 2021 15:05:00 | 19. 7. 2021 16:15:00 | 20 | 1,2 | 3.162,296 |

### 2.3 Ukupno nevažećih tačaka

| Razlog | Tačaka |
|---|---:|
| prazna | 410 |
| ≤ 0 | 48 |
| odstupanje > 20 % | 132 |
| niz istih vrednosti | 147 |
| **ukupno nevažećih (bez dvostrukog brojanja)** | **737** |
| važećih | 385.512 |

### 2.4 Sati sa manje od 6 važećih tačaka

Sati koji imaju bar jedan red u fajlu, a manje od 6 važećih tačaka: **18**. Od toga 7 ima manje od 6 redova uopšte, a 11 je izgubilo tačke zbog pravila. Normalan sat ima 12 tačaka; broj sati po broju važećih tačaka: 0: 5, 1: 2, 2: 3, 3: 2, 4: 3, 5: 3, 6: 1, 7: 5, 8: 4, 9: 10, 10: 52, 11: 1.827, 12: 29.905 (12 znači 12 ili više).

| Sat | Redova | Važećih |
|---|---:|---:|
| 13. 2. 2018 03:00 | 3 | 3 |
| 10. 3. 2018 00:00 | 1 | 1 |
| 10. 8. 2018 01:00 | 2 | 2 |
| 23. 8. 2018 21:00 | 4 | 4 |
| 30. 11. 2018 16:00 | 5 | 5 |
| 11. 1. 2019 20:00 | 14 | 3 |
| 11. 1. 2019 21:00 | 14 | 0 |
| 11. 1. 2019 22:00 | 15 | 0 |
| 11. 1. 2019 23:00 | 11 | 0 |
| 12. 1. 2019 00:00 | 12 | 0 |
| 12. 1. 2019 01:00 | 12 | 4 |
| 21. 4. 2020 14:00 | 12 | 4 |
| 21. 4. 2020 15:00 | 12 | 5 |
| 29. 7. 2020 17:00 | 12 | 0 |
| 4. 8. 2020 03:00 | 12 | 5 |
| 24. 10. 2020 06:00 | 2 | 2 |
| 26. 10. 2020 05:00 | 2 | 2 |
| 19. 7. 2021 15:00 | 17 | 1 |

### 2.5 Rupe u satnoj seriji pre interpolacije

Satni opseg ima 32.112 sati. Nedostaje **308 sati u 18 rupa**: 12 rupa do 6 h (24 sata, interpoliraju se) i 6 dužih rupa (284 sata, ostaju NULL; dužine 8, 12, 24, 24, 48, 168 h).

| Od | Do | Sati | Obrada | Razlog |
|---|---|---:|---|---|
| 13. 2. 2018 03:00 | 14. 2. 2018 02:00 | 24 | ostaje NULL | manje od 6 važećih tačaka; nema redova u fajlu |
| 10. 3. 2018 00:00 | 10. 3. 2018 01:00 | 2 | interpolira se | manje od 6 važećih tačaka; nema redova u fajlu |
| 11. 3. 2018 02:00 | 11. 3. 2018 02:00 | 1 | interpolira se | sat 02 na dan prelaska na letnje vreme |
| 22. 4. 2018 00:00 | 22. 4. 2018 23:00 | 24 | ostaje NULL | nema fajla |
| 9. 8. 2018 23:00 | 10. 8. 2018 01:00 | 3 | interpolira se | nema redova u fajlu; manje od 6 važećih tačaka |
| 23. 8. 2018 21:00 | 24. 8. 2018 04:00 | 8 | ostaje NULL | manje od 6 važećih tačaka; nema redova u fajlu |
| 28. 9. 2018 03:00 | 28. 9. 2018 06:00 | 4 | interpolira se | nema redova u fajlu |
| 30. 11. 2018 16:00 | 1. 12. 2018 03:00 | 12 | ostaje NULL | manje od 6 važećih tačaka; nema redova u fajlu |
| 11. 1. 2019 20:00 | 12. 1. 2019 01:00 | 6 | interpolira se | manje od 6 važećih tačaka |
| 10. 3. 2019 02:00 | 10. 3. 2019 02:00 | 1 | interpolira se | sat 02 na dan prelaska na letnje vreme |
| 8. 3. 2020 02:00 | 8. 3. 2020 02:00 | 1 | interpolira se | sat 02 na dan prelaska na letnje vreme |
| 21. 4. 2020 14:00 | 21. 4. 2020 15:00 | 2 | interpolira se | manje od 6 važećih tačaka |
| 29. 7. 2020 17:00 | 29. 7. 2020 17:00 | 1 | interpolira se | manje od 6 važećih tačaka |
| 4. 8. 2020 03:00 | 4. 8. 2020 03:00 | 1 | interpolira se | manje od 6 važećih tačaka |
| 24. 10. 2020 06:00 | 26. 10. 2020 05:00 | 48 | ostaje NULL | manje od 6 važećih tačaka; nema redova u fajlu; nema fajla |
| 14. 3. 2021 02:00 | 14. 3. 2021 02:00 | 1 | interpolira se | sat 02 na dan prelaska na letnje vreme |
| 1. 4. 2021 00:00 | 7. 4. 2021 23:00 | 168 | ostaje NULL | nema fajla |
| 19. 7. 2021 15:00 | 19. 7. 2021 15:00 | 1 | interpolira se | manje od 6 važećih tačaka |

Ista serija kad se pojedina pravila izostave (sat postoji ako ima bar jednu, odnosno bar šest tačaka koje prođu navedena pravila):

| Pravila | Sati bez vrednosti | Rupa | Rupa do 6 h | Duže rupe (h) |
|---|---:|---:|---:|---|
| sva pravila (kao gore) | 308 | 18 | 12 | 8, 12, 24, 24, 48, 168 |
| sva pravila, bez praga od 6 tačaka | 295 | 15 | 9 | 7, 11, 23, 24, 46, 168 |
| samo prazne i ≤ 0, bez praga od 6 tačaka | 290 | 13 | 7 | 7, 11, 23, 24, 46, 168 |

Poslednjih 7 dana serije (24. 8. 2021 – 30. 8. 2021): nedostaje 0 sati.

## 3. Vreme: fajlovi i vremenske oznake (`Training/Weather Data`)

### 3.1 Fajlovi

| Fajl | Redova | Kolona | BOM | Prva oznaka | Poslednja oznaka | Opseg posle zaokruživanja | Sati u opsegu |
|---|---:|---:|---|---|---|---|---|
| `weather_2018.csv` | 8.744 | 21 | da | `01-01-18` | `12/31/18 22:59` | 1. 1. 2018 00:00 – 31. 12. 2018 23:00 | 8.760 |
| `weather_2019.csv` | 8.753 | 21 | da | `01-01-19` | `12/31/19 22:59` | 1. 1. 2019 00:00 – 31. 12. 2019 23:00 | 8.760 |
| `weather_2020.csv` | 8.779 | 21 | da | `01-01-20` | `12/31/20 22:59` | 1. 1. 2020 00:00 – 31. 12. 2020 23:00 | 8.784 |
| `weather_2021.csv` | 5.800 | 21 | da | `01-01-21` | `8/30/21 22:59` | 1. 1. 2021 00:00 – 30. 8. 2021 23:00 | 5.808 |

Svi fajlovi imaju iste kolone, istim redom: `datetime`, `temp`, `feelslike`, `dew`, `humidity`, `precip`, `precipprob`, `preciptype`, `snow`, `snowdepth`, `windgust`, `windspeed`, `winddir`, `sealevelpressure`, `cloudcover`, `visibility`, `solarradiation`, `solarenergy`, `uvindex`, `severerisk`, `conditions`.

Zbir sati u opsezima svih fajlova: 32.112.

### 3.2 Formati oznaka

| Fajl | Samo datum `DD-DD-DD` | Datum i vreme `M/D/YY H:MM` | Ostalo | Obrasci (9 = cifra) |
|---|---:|---:|---:|---|
| `weather_2018.csv` | 366 | 8.378 | 0 | `9/9/99 99:99`, `9/9/99 9:99`, `9/99/99 99:99`, `9/99/99 9:99`, `99-99-99`, `99/9/99 99:99`, `99/9/99 9:99`, `99/99/99 99:99`, `99/99/99 9:99` |
| `weather_2019.csv` | 364 | 8.389 | 0 | `9/9/99 99:99`, `9/9/99 9:99`, `9/99/99 99:99`, `9/99/99 9:99`, `99-99-99`, `99/9/99 99:99`, `99/9/99 9:99`, `99/99/99 99:99`, `99/99/99 9:99` |
| `weather_2020.csv` | 365 | 8.414 | 0 | `9/9/99 99:99`, `9/9/99 9:99`, `9/99/99 99:99`, `9/99/99 9:99`, `99-99-99`, `99/9/99 99:99`, `99/9/99 9:99`, `99/99/99 99:99`, `99/99/99 9:99` |
| `weather_2021.csv` | 243 | 5.557 | 0 | `9/9/99 99:99`, `9/9/99 9:99`, `9/99/99 99:99`, `9/99/99 9:99`, `99-99-99` |

### 3.3 Ponoć zapisana samo kao datum

Ako je prvi broj > 12, format ne može biti `MM-DD-YY`; ako je drugi broj > 12, ne može biti `DD-MM-YY`. Uz to je datum ponoći upoređen sa datumom sledećeg reda koji ima vreme.

| Fajl | Oznaka samo sa datumom | Prvi broj > 12 | Drugi broj > 12 | `MM-DD-YY` = dan sledećeg reda | `DD-MM-YY` = dan sledećeg reda | Sve su ponoć |
|---|---:|---:|---:|---:|---:|---|
| `weather_2018.csv` | 366 | 0 | 221 | 366 od 366 | 12 od 366 | da |
| `weather_2019.csv` | 364 | 0 | 221 | 364 od 364 | 12 od 364 | da |
| `weather_2020.csv` | 365 | 0 | 221 | 365 od 365 | 12 od 365 | da |
| `weather_2021.csv` | 243 | 0 | 146 | 243 od 243 | 8 od 243 | da |

**Zaključak: format ponoći je `MM-DD-YY`** (mesec, dan, godina, kao i ostale oznake). U 809 oznaka je drugi broj veći od 12, što isključuje `DD-MM-YY`, a prvi broj nikad nije veći od 12.

### 3.4 Oznake koje nisu na pun sat

| Fajl | Oznaka van punog sata | Udeo | Najveća udaljenost od punog sata |
|---|---:|---:|---:|
| `weather_2018.csv` | 2.914 | 33,3 % | 1 min |
| `weather_2019.csv` | 2.915 | 33,3 % | 1 min |
| `weather_2020.csv` | 2.926 | 33,3 % | 1 min |
| `weather_2021.csv` | 1.935 | 33,4 % | 1 min |

Minuti u tim oznakama: `:59` (10.690). Sat posle zaokruživanja: 02 (1.334), 05 (1.337), 08 (1.336), 11 (1.338), 14 (1.338), 17 (1.333), 20 (1.336), 23 (1.338).

### 3.5 Duplikati

„Ista oznaka“ broji redove posle prvog sa istim tekstom oznake; „posle zaokruživanja“ broji redove posle prvog u istom zaokruženom satu. Vrste: tačna kopija (ceo red isti), sat 01 na dan povratka sata u SAD, sudar (različite oznake daju isti sat posle zaokruživanja).

| Fajl | Ista oznaka | Posle zaokruživanja | Vrste |
|---|---:|---:|---|
| `weather_2018.csv` | 5 | 5 | sat 01, povratak sata: 1, tačna kopija: 4 |
| `weather_2019.csv` | 8 | 8 | sat 01, povratak sata: 1, tačna kopija: 7 |
| `weather_2020.csv` | 9 | 9 | sat 01, povratak sata: 1, tačna kopija: 8 |
| `weather_2021.csv` | 6 | 6 | tačna kopija: 6 |

Svi duplikati posle zaokruživanja:

| Fajl | Sat | Vrsta | Redova | Razlika `temp` (°C) |
|---|---|---|---:|---:|
| `weather_2018.csv` | 7. 2. 2018 00:00 | tačna kopija | 2 | 0,0 |
| `weather_2018.csv` | 18. 3. 2018 01:00 | tačna kopija | 2 | 0,0 |
| `weather_2018.csv` | 3. 10. 2018 19:00 | tačna kopija | 2 | 0,0 |
| `weather_2018.csv` | 22. 10. 2018 10:00 | tačna kopija | 2 | 0,0 |
| `weather_2018.csv` | 4. 11. 2018 01:00 | sat 01, povratak sata | 2 | 0,3 |
| `weather_2019.csv` | 12. 1. 2019 14:00 | tačna kopija | 2 | 0,0 |
| `weather_2019.csv` | 14. 2. 2019 04:00 | tačna kopija | 2 | 0,0 |
| `weather_2019.csv` | 10. 3. 2019 22:00 | tačna kopija | 2 | 0,0 |
| `weather_2019.csv` | 27. 3. 2019 07:00 | tačna kopija | 2 | 0,0 |
| `weather_2019.csv` | 11. 4. 2019 11:00 | tačna kopija | 2 | 0,0 |
| `weather_2019.csv` | 29. 6. 2019 19:00 | tačna kopija | 2 | 0,0 |
| `weather_2019.csv` | 22. 7. 2019 22:00 | tačna kopija | 2 | 0,0 |
| `weather_2019.csv` | 3. 11. 2019 01:00 | sat 01, povratak sata | 2 | 0,4 |
| `weather_2020.csv` | 30. 1. 2020 19:00 | tačna kopija | 2 | 0,0 |
| `weather_2020.csv` | 23. 3. 2020 07:00 | tačna kopija | 2 | 0,0 |
| `weather_2020.csv` | 29. 3. 2020 02:00 | tačna kopija | 2 | 0,0 |
| `weather_2020.csv` | 19. 6. 2020 11:00 | tačna kopija | 2 | 0,0 |
| `weather_2020.csv` | 9. 7. 2020 05:00 | tačna kopija | 2 | 0,0 |
| `weather_2020.csv` | 5. 8. 2020 13:00 | tačna kopija | 2 | 0,0 |
| `weather_2020.csv` | 25. 8. 2020 21:00 | tačna kopija | 2 | 0,0 |
| `weather_2020.csv` | 1. 11. 2020 01:00 | sat 01, povratak sata | 2 | — |
| `weather_2020.csv` | 19. 11. 2020 13:00 | tačna kopija | 2 | 0,0 |
| `weather_2021.csv` | 14. 1. 2021 04:00 | tačna kopija | 2 | 0,0 |
| `weather_2021.csv` | 16. 3. 2021 23:00 | tačna kopija | 2 | 0,0 |
| `weather_2021.csv` | 24. 3. 2021 14:00 | tačna kopija | 2 | 0,0 |
| `weather_2021.csv` | 12. 7. 2021 07:00 | tačna kopija | 2 | 0,0 |
| `weather_2021.csv` | 4. 8. 2021 00:00 | tačna kopija | 2 | 0,0 |
| `weather_2021.csv` | 25. 8. 2021 19:00 | tačna kopija | 2 | 0,0 |

### 3.6 Nedostajući sati posle zaokruživanja

| Fajl | Nedostaje sati | Od toga sat 02 u martu (SAD) | Ostali |
|---|---:|---:|---|
| `weather_2018.csv` | 21 | 1 | 14. 1. 2018 17:00, 14. 1. 2018 21:00, 17. 2. 2018 12:00, 22. 2. 2018 06:00, 9. 3. 2018 05:00, 15. 3. 2018 06:00, 30. 3. 2018 12:00, 5. 4. 2018 17:00, 17. 4. 2018 19:00, 3. 5. 2018 16:00, 6. 5. 2018 11:00, 19. 5. 2018 09:00, 27. 7. 2018 20:00, 14. 8. 2018 10:00, 25. 8. 2018 22:00, 3. 9. 2018 07:00, 19. 9. 2018 13:00, 4. 10. 2018 01:00, 10. 11. 2018 18:00, 8. 12. 2018 21:00 |
| `weather_2019.csv` | 15 | 1 | 5. 1. 2019 16:00, 3. 3. 2019 02:00, 3. 3. 2019 08:00, 23. 3. 2019 12:00, 4. 4. 2019 16:00, 19. 4. 2019 17:00, 12. 6. 2019 22:00, 27. 6. 2019 10:00, 6. 7. 2019 06:00, 6. 7. 2019 13:00, 4. 8. 2019 00:00, 24. 9. 2019 14:00, 25. 9. 2019 05:00, 29. 12. 2019 17:00 |
| `weather_2020.csv` | 14 | 1 | 1. 1. 2020 04:00, 27. 2. 2020 19:00, 20. 4. 2020 08:00, 25. 6. 2020 01:00, 8. 7. 2020 04:00, 8. 7. 2020 22:00, 9. 7. 2020 22:00, 22. 7. 2020 01:00, 20. 8. 2020 00:00, 25. 8. 2020 16:00, 27. 8. 2020 14:00, 9. 11. 2020 23:00, 25. 12. 2020 17:00 |
| `weather_2021.csv` | 14 | 1 | 6. 1. 2021 06:00, 6. 1. 2021 18:00, 21. 1. 2021 13:00, 21. 1. 2021 21:00, 26. 1. 2021 01:00, 28. 1. 2021 22:00, 14. 3. 2021 15:00, 24. 5. 2021 03:00, 13. 6. 2021 04:00, 22. 6. 2021 04:00, 27. 6. 2021 03:00, 14. 8. 2021 20:00, 28. 8. 2021 11:00 |

## 4. Meteorološke kolone

### 4.1 Popunjenost po godini (udeo nepraznih ćelija u redovima fajla)

| Kolona | 2018 | 2019 | 2020 | 2021 | Nepraznih ukupno |
|---|---:|---:|---:|---:|---:|
| `temp` | 99,3 % | 99,5 % | 99,5 % | 99,3 % | 31.879 |
| `feelslike` | 99,2 % | 99,7 % | 99,7 % | 99,8 % | 31.938 |
| `dew` | 99,2 % | 99,6 % | 99,6 % | 99,6 % | 31.917 |
| `humidity` | 98,1 % | 99,1 % | 99,1 % | 98,9 % | 31.688 |
| `precip` | 99,9 % | 99,9 % | 100,0 % | 99,6 % | 32.030 |
| `precipprob` | 0,0 % | 0,0 % | 0,0 % | 0,0 % | 0 |
| `preciptype` | 0,0 % | 0,0 % | 0,0 % | 0,0 % | 0 |
| `snow` | 100,0 % | 100,0 % | 100,0 % | 100,0 % | 32.076 |
| `snowdepth` | 100,0 % | 100,0 % | 100,0 % | 100,0 % | 32.076 |
| `windgust` | 30,3 % | 28,4 % | 29,3 % | 28,7 % | 9.376 |
| `windspeed` | 99,7 % | 99,7 % | 99,5 % | 99,8 % | 31.957 |
| `winddir` | 99,7 % | 99,9 % | 99,9 % | 100,0 % | 32.038 |
| `sealevelpressure` | 98,6 % | 99,5 % | 99,2 % | 97,6 % | 31.695 |
| `cloudcover` | 100,0 % | 99,9 % | 100,0 % | 100,0 % | 32.063 |
| `visibility` | 99,7 % | 99,8 % | 99,9 % | 99,4 % | 31.988 |
| `solarradiation` | 0,0 % | 54,5 % | 54,1 % | 59,2 % | 12.956 |
| `solarenergy` | 0,0 % | 54,5 % | 54,1 % | 59,2 % | 12.956 |
| `uvindex` | 100,0 % | 100,0 % | 100,0 % | 100,0 % | 32.076 |
| `severerisk` | 0,0 % | 0,0 % | 0,0 % | 0,0 % | 0 |
| `conditions` | 99,3 % | 99,7 % | 99,8 % | 99,7 % | 31.960 |

Sve neprazne ćelije brojnih kolona su brojevi. Kolona `conditions` ima 9 različitih tekstova.

### 4.2 Raspodela vrednosti (sve neprazne ćelije)

| Kolona | N | Min | Percentil 0,1 | Medijana | Percentil 99,9 | Max | Jedinica |
|---|---:|---:|---:|---:|---:|---:|---|
| `temp` | 31.879 | −99,9 | −14,21 | 13,60 | 35,82 | 55555537,2 | °C |
| `feelslike` | 31.938 | −27,8 | −22,71 | 13,70 | 38,41 | 41,3 | °C |
| `dew` | 31.917 | −27,2 | −23,11 | 6,40 | 23,80 | 25,2 | °C |
| `humidity` | 31.688 | −1 | 13,73 | 61,03 | 98,09 | 999 | % |
| `precip` | 32.030 | 0 | 0,00 | 0,00 | 11,68 | 34,29 | mm (za sat) |
| `precipprob` | 0 | — | — | — | — | — | — |
| `preciptype` | 0 | — | — | — | — | — | — |
| `snow` | 32.076 | 0 | 0,00 | 0,00 | 3,35 | 10,67 | cm (za sat) |
| `snowdepth` | 32.076 | 0 | 0,00 | 0,00 | 83,21 | 251,99 | cm |
| `windgust` | 9.376 | 25,9 | 25,90 | 37,00 | 83,29 | 96,9 | km/h |
| `windspeed` | 31.957 | −1 | 0,00 | 11,30 | 44,41 | 52,3 | km/h |
| `winddir` | 32.038 | 0 | 0,00 | 220,00 | 360,00 | 360 | ° |
| `sealevelpressure` | 31.695 | 975,4 | 989,70 | 1.017,00 | 1.040,20 | 1044,1 | hPa |
| `cloudcover` | 32.063 | 0 | 0,00 | 38,20 | 100,00 | 100 | % |
| `visibility` | 31.988 | 0 | 0,20 | 15,90 | 15,90 | 15,9 | km |
| `solarradiation` | 12.956 | 1 | 1,00 | 193,00 | 1.012,05 | 1090 | W/m² |
| `solarenergy` | 12.956 | 0 | 0,00 | 0,70 | 3,60 | 3,9 | MJ/m² (za sat) |
| `uvindex` | 32.076 | 0 | 0,00 | 0,00 | 10,00 | 10 | indeks |
| `severerisk` | 0 | — | — | — | — | — | — |

Jedinice su metričke. Nazivi i redosled kolona odgovaraju satnim podacima servisa Visual Crossing; jedinice su potvrđene iz samih vrednosti:

- `temp`, `feelslike`, `dew`: medijana temperature 13,6, a 99,9. percentil 35,8 odgovara °C (u °F bi to bilo hladno leto).
- `sealevelpressure`: medijana 1.017,0 je u hPa (mb).
- `solarenergy` / `solarradiation` = 0,00360 (medijana, za zračenje ≥ 100 W/m²), a 3.600 s · 10⁻⁶ = 0,0036: `solarradiation` je u W/m², a `solarenergy` u MJ/m² za jedan sat.
- `precip` do 34,29 za sat i `snow` do 10,67: u inčima bi to bile nemoguće vrednosti, pa su mm i cm.
- `visibility`: najveća vrednost 15,9 se javlja u 77,4 % popunjenih redova; to je gornja granica izvora (oko 10 milja), izražena u km.
- `windspeed`, `windgust`: medijane 11,3 i 37,0 odgovaraju km/h.

### 4.3 Lažne vrednosti (šifre)

Za svaku vrednost koja se ponavlja i liči na šifru: koliko puta se javlja u koloni i koliko odstupa od proseka prethodnog i sledećeg reda. Za poređenje je data medijana tog odstupanja za celu kolonu. Šifra se jako razlikuje od suseda; stvarno merenje ne.

| Kolona | Vrednost | Puta | Medijana odstupanja od suseda | Tipično za kolonu | Prema granicama iz odeljka 5 |
|---|---:|---:|---:|---:|---|
| `temp` | −99,9 | 5 | 101,20 | 0,20 | van granica |
| `temp` | −60 | 8 | 72,53 | 0,20 | van granica |
| `temp` | −1 | 17 | 0,15 | 0,20 | u granicama |
| `temp` | 65 | 7 | 49,95 | 0,20 | van granica |
| `temp` | 99,9 | 9 | 91,10 | 0,20 | van granica |
| `temp` | 999 | 11 | 976,40 | 0,20 | van granica |
| `temp` | 55555537,2 | 2 | 55.555.543,75 | 0,20 | van granica |
| `feelslike` | −1 | 51 | 0,55 | 0,30 | u granicama |
| `dew` | −1 | 25 | 0,25 | 0,25 | u granicama |
| `humidity` | −1 | 4 | 39,58 | 1,19 | van granica |
| `humidity` | 65 | 4 | 0,73 | 1,19 | u granicama |
| `humidity` | 150 | 6 | 69,85 | 1,19 | van granica |
| `humidity` | 999 | 3 | 945,03 | 1,19 | van granica |
| `windspeed` | −1 | 15 | 15,70 | 2,15 | van granica |
| `winddir` | 65 | 117 | 13,50 | 13,00 | u granicama |
| `winddir` | 150 | 46 | 14,00 | 13,00 | u granicama |
| `sealevelpressure` | 999 | 14 | 0,10 | 0,15 | u granicama |
| `cloudcover` | 65 | 215 | 14,15 | 3,40 | u granicama |
| `solarradiation` | 65 | 36 | 27,50 | 34,00 | u granicama |
| `solarradiation` | 150 | 19 | 38,50 | 34,00 | u granicama |
| `solarradiation` | 999 | 2 | 31,75 | 34,00 | u granicama |

Vrednosti van granica (odluka 3 za `temp`, `feelslike`, `humidity`; predlog iz odeljka 5 za ostale), po koloni i vrednosti:

| Kolona | Granice | Van granica | Vrednosti (puta) |
|---|---|---:|---|
| `temp` | −40 … 45 | 42 | −99,9 (5), −60 (8), 65 (7), 99,9 (9), 999 (11), 55555537,2 (2) |
| `humidity` | 0 … 100 | 13 | −1 (4), 150 (6), 999 (3) |
| `windspeed` | 0 … 250 | 15 | −1 (15) |

Temperatura po godini (odluka 3):

| Godina | Redova | Prazno | Van −40 … 45 °C | Opseg ostalih vrednosti (°C) |
|---|---:|---:|---:|---:|
| 2018 | 8.744 | 63 | 10 | −14,8 … 35,1 |
| 2019 | 8.753 | 48 | 13 | −16,4 … 35,7 |
| 2020 | 8.779 | 47 | 13 | −9,6 … 34,9 |
| 2021 | 5.800 | 39 | 6 | −8,9 … 36,6 |

**Izolovani skokovi unutar granica** (da li neka šifra ostaje posle granica): vrednost odstupa od proseka prethodnog i sledećeg reda više od praga, a prethodni i sledeći red se međusobno razlikuju manje od pola praga.

| Kolona | Prag | Skokova | Primeri (prethodni → vrednost → sledeći) |
|---|---:|---:|---|
| `temp` | 8 | 0 | — |
| `feelslike` | 8 | 1 | 14. 3. 2018 13:00: −0,3 → **−17,3** → −0,6 |
| `dew` | 8 | 0 | — |
| `humidity` | 40 | 6 | 5. 1. 2018 09:00: 50,99 → **0** → 46,77; 10. 5. 2018 06:00: 87,39 → **0** → 87,39; 10. 12. 2018 22:00: 48,05 → **0** → 53,3; 4. 9. 2019 16:00: 55,49 → **0** → 58,41; 19. 5. 2020 08:00: 44,56 → **0** → 39,04; 30. 7. 2020 04:00: 53,17 → **0** → 55,1 |
| `windspeed` | 25 | 0 | — |
| `sealevelpressure` | 8 | 0 | — |
| `visibility` | 10 | 22 | 12. 5. 2018 11:00: 15,9 → **4,3** → 14,2; 23. 6. 2018 00:00: 15,9 → **5,3** → 15,9; 2. 8. 2018 22:00: 15,9 → **5,3** → 14,8; 11. 10. 2018 12:00: 15,9 → **3,4** → 13,5; 11. 10. 2018 17:00: 15 → **3,5** → 12,7; 30. 1. 2019 16:00: 15,9 → **0,8** → 14,6; 8. 2. 2019 02:00: 13,5 → **3,2** → 15,8; 15. 3. 2019 22:00: 14 → **4,5** → 15,9; 26. 5. 2019 18:00: 15,9 → **3,1** → 15,9; 2. 6. 2019 22:00: 15,9 → **3,2** → 15,9; 21. 6. 2019 09:00: 12,9 → **4** → 15,9; 23. 7. 2019 05:00: 15,9 → **5,5** → 15,9; 23. 7. 2019 06:00: 5,5 → **15,9** → 4,3; 23. 7. 2019 07:00: 15,9 → **4,3** → 14,3; 21. 8. 2019 18:00: 15,9 → **4,3** → 15,9; 18. 11. 2019 11:00: 15 → **2,4** → 10,6; 11. 12. 2019 09:00: 15,3 → **1,3** → 15,9; 18. 12. 2019 22:00: 14,8 → **4,8** → 15,9; 18. 1. 2020 15:00: 0,8 → **14,8** → 1,4; 9. 4. 2020 14:00: 15,3 → **2,6** → 14,2; 21. 4. 2020 14:00: 6,6 → **15,9** → 3,5; 21. 4. 2020 15:00: 15,9 → **3,5** → 15,9 |
| `cloudcover` | 80 | 2 | 28. 9. 2019 12:00: 17 → **95,7** → 12; 22. 1. 2021 02:00: 95,7 → **10,5** → 87 |

Kod `visibility` i `cloudcover` nagli pad i povratak su mogući (pljusak, magla, prolazan oblak), pa se ne smatraju šiframa. Kod `humidity` je izolovana vrednost uvek tačno 0, što relativna vlažnost vazduha u prirodi nema (predlog izmene granice u odeljku 5).

### 4.4 `solarradiation` i `solarenergy` po satu dana (odluka 16)

Redovi od 2019. nadalje (u 2018. su obe kolone prazne). Sat je sat posle zaokruživanja.

| Sat | Redova | `solarradiation` popunjeno | `solarenergy` popunjeno | `uvindex` = 0 | `uvindex` = 0 kad je `solarradiation` prazan |
|---|---:|---:|---:|---:|---:|
| 00 | 972 | 0,0 % | 0,0 % | 100,0 % | 100,0 % |
| 01 | 972 | 0,0 % | 0,0 % | 100,0 % | 100,0 % |
| 02 | 970 | 0,0 % | 0,0 % | 100,0 % | 100,0 % |
| 03 | 971 | 0,0 % | 0,0 % | 100,0 % | 100,0 % |
| 04 | 971 | 0,0 % | 0,0 % | 100,0 % | 100,0 % |
| 05 | 973 | 1,7 % | 1,7 % | 100,0 % | 100,0 % |
| 06 | 971 | 39,1 % | 39,1 % | 100,0 % | 100,0 % |
| 07 | 976 | 87,5 % | 87,5 % | 82,7 % | 100,0 % |
| 08 | 971 | 99,6 % | 99,6 % | 44,0 % | 100,0 % |
| 09 | 973 | 99,5 % | 99,5 % | 11,4 % | 100,0 % |
| 10 | 972 | 99,4 % | 99,4 % | 6,3 % | 100,0 % |
| 11 | 974 | 99,5 % | 99,5 % | 3,8 % | 100,0 % |
| 12 | 972 | 99,5 % | 99,5 % | 2,7 % | 100,0 % |
| 13 | 973 | 99,6 % | 99,6 % | 3,4 % | 100,0 % |
| 14 | 973 | 99,4 % | 99,4 % | 4,2 % | 100,0 % |
| 15 | 972 | 99,6 % | 99,6 % | 6,0 % | 100,0 % |
| 16 | 970 | 99,5 % | 99,5 % | 12,2 % | 100,0 % |
| 17 | 970 | 98,2 % | 98,2 % | 30,8 % | 100,0 % |
| 18 | 972 | 79,2 % | 79,2 % | 45,4 % | 100,0 % |
| 19 | 975 | 62,4 % | 62,4 % | 63,1 % | 100,0 % |
| 20 | 972 | 49,7 % | 49,7 % | 95,0 % | 100,0 % |
| 21 | 973 | 19,0 % | 19,0 % | 100,0 % | 100,0 % |
| 22 | 971 | 0,0 % | 0,0 % | 100,0 % | 100,0 % |
| 23 | 973 | 0,0 % | 0,0 % | 100,0 % | 100,0 % |

Kada je `solarradiation` prazan (od 2019), `uvindex` je 0 u 100,0 % slučajeva; `solarradiation` i `solarenergy` su prazni u istim redovima: da. Najmanja upisana vrednost `solarradiation` je 1, pa nula nikad nije zapisana kao broj.

### 4.5 Posebni nalazi

**`snow` i `snowdepth`:** od 847 redova sa `snow` > 0, 780 je u 33 niza iste vrednosti dužine 6 ili više redova. Nizovi počinju u 09 h (22), 10 h (11) i završavaju se u 08 h (33). Izvor, dakle, dnevnu količinu snega (dan osmatranja od 09 do 08 h) raspoređuje ravnomerno po satima, a `snowdepth` u tim satima raste za isti iznos. Vrednost `snow` jeste satna (cm za sat), ali je zbir niza dnevna količina snega. Nizovi sa najvećim dnevnim zbirom:

| Od | Do | Redova | `snow` (cm/h) | Zbir (cm) | `snowdepth` pre → najveći (cm) | `temp` (°C) | `conditions` |
|---|---|---:|---:|---:|---|---|---|
| 9. 2. 2020 09:00 | 10. 2. 2020 08:00 | 24 | 10,49 | 251,8 | 0 → 251,99 | 0,5 … 6,1 | „Overcast“, „Partially cloudy“, „Snow, Overcast“ |
| 21. 3. 2018 10:00 | 22. 3. 2018 08:00 | 23 | 0,84 | 19,3 | 0,97 → 20,47 | −0,5 … 1,3 | „Partially cloudy“, „Snow, Overcast“, „Snow, Partially cloudy“ |
| 7. 2. 2021 10:00 | 8. 2. 2021 08:00 | 23 | 0,81 | 18,6 | 17,42 → 36,3 | −8,1 … 0,4 | „Clear“, „Overcast“, „Snow“, „Snow, Overcast“, „Snow, Partially cloudy“ |
| 16. 12. 2020 09:00 | 17. 12. 2020 08:00 | 24 | 0,74 | 17,8 | 0 → 17,48 | −4,1 … −0,3 | „Overcast“, „Partially cloudy“, „Snow, Overcast“, „Snow, Partially cloudy“ |
| 4. 1. 2018 10:00 | 5. 1. 2018 08:00 | 23 | 0,69 | 15,9 | 2,69 → 18,36 | −12,6 … −3,4 | „Clear“, „Overcast“, „Partially cloudy“, „Snow“, „Snow, Overcast“, „Snow, Partially cloudy“ |

Niz od 9. 2. 2020 09:00 daje 252 cm snega za 24 sata, više od rekorda za 24 sata u SAD (oko 193 cm), pri temperaturi 0,5 … 6,1 °C, uz `conditions` „Overcast“, „Partially cloudy“, „Snow, Overcast“. `snowdepth` za to vreme raste do 251,99 cm, pa opada istim korakom. To je gotovo sigurno greška u podacima. Fizičke granice je ne hvataju, jer je svaka satna vrednost za sebe moguća. `snow` i `snowdepth` nisu u osnovnom skupu ulaza modela (odluka 16).

**`windgust`:** najmanja upisana vrednost je 25,9 km/h (250 puta), a medijana `windspeed` je 18,7 km/h u redovima sa udarom i 9,2 km/h u redovima bez njega. Udar se upisuje samo kad ga ima, pa prazno polje uglavnom znači „nema udara“, a ne nepoznatu vrednost.

**`cloudcover`:** 725 različitih vrednosti; najčešće su 100 (14 %), 10,5 (10 %), 34,2 (6 %), 0 (4 %), 95,7 (3 %), 19,2 (3 %), 20,8 (2 %), 14,1 (2 %). Vrednosti su uglavnom stepenaste (oblačnost iz izveštaja stanica), pa se 65 ponavlja kao stvarna vrednost, a ne kao šifra.

### 4.6 Temperatura posle granica i duplikata (odluka 3)

Satna serija svakog fajla (zaokruživanje, granice −40 … 45 °C, prosek duplikata, pun satni opseg fajla). Nedostaje **302 sata u 255 rupa**; dužine rupa: 1 h × 249, 2 h × 3, 5 h × 1, 12 h × 1, 30 h × 1.

| Početak rupe | Sati |
|---|---:|
| 24. 3. 2018 16:00 | 30 |
| 3. 4. 2019 06:00 | 5 |
| 13. 8. 2019 04:00 | 2 |
| 4. 10. 2020 04:00 | 2 |
| 28. 1. 2021 21:00 | 2 |
| 18. 4. 2021 09:00 | 12 |

Promene temperature veće od 8 °C između dva uzastopna sata: pad 7, porast 0.

| Sat | Prethodni sat (°C) | Sat (°C) | Promena |
|---|---:|---:|---:|
| 3. 5. 2018 20:00 | 31,4 | 22,4 | −9,0 |
| 15. 5. 2018 18:00 | 30,7 | 19,6 | −11,1 |
| 17. 7. 2018 15:00 | 30,4 | 22,2 | −8,2 |
| 6. 9. 2018 19:00 | 32,7 | 24,3 | −8,4 |
| 17. 7. 2019 21:00 | 32,4 | 23,3 | −9,1 |
| 29. 6. 2020 19:00 | 30,5 | 21,6 | −8,9 |
| 6. 7. 2021 19:00 | 33,3 | 22,5 | −10,8 |

## 5. Predlog fizičkih granica (odluka 10)

Granice su par (min, max) sa uključenim krajevima. Donja granica sledi iz fizike (nenegativna veličina, ugao, procenat), a gornja je fizički ili klimatski maksimum sa velikom rezervom iznad zabeleženih vrednosti, tako da odbacuje šifre (999, 55555537,2), a ne dira stvarne ekstreme. Broj nevažećih je broj ćelija u svim fajlovima koje bi granica proglasila nedostajućim. Za poređenje su dodate i granice koje su već odlučene (odluka 3), a za `humidity` i predlog izmene odlučene granice.

| Kolona | Status | Min | Max | Jedinica | Opseg u podacima | Nevažećih | Po godini (2018 / 2019 / 2020 / 2021) | Obrazloženje |
|---|---|---|---:|---:|---|---:|---:|---|
| `temp` | odlučeno | −40 | 45 | °C | −99,9 … 55555537,2 | **42** | 10 / 13 / 13 / 6 | odluka 3 |
| `feelslike` | odlučeno | −40 | 45 | °C | −27,8 … 41,3 | **0** | 0 / 0 / 0 / 0 | odluka 3 |
| `humidity` | odlučeno | 0 | 100 | % | −1 … 999 | **13** | 2 / 5 / 3 / 3 | odluka 3 |
| `humidity` | predlog izmene | 1 | 100 | % | −1 … 999 | **20** | 5 / 7 / 5 / 3 | relativna vlažnost od 0 % se u prirodi ne javlja (najniže izmerene vrednosti su oko 1 %); nule u podacima su izolovani skokovi (odeljak 4.3) |
| `dew` | predlog | −40 | 45 | °C | −27,2 … 25,2 | **0** | 0 / 0 / 0 / 0 | tačka rose nije viša od temperature vazduha, pa važi isti opseg kao za `temp` |
| `precip` | predlog | 0 | 305 | mm (za sat) | 0 … 34,29 | **0** | 0 / 0 / 0 / 0 | padavine nisu negativne; svetski rekord za jedan sat je oko 305 mm |
| `snow` | predlog | 0 | 30 | cm (za sat) | 0 … 10,67 | **0** | 0 / 0 / 0 / 0 | sneg nije negativan; 30 cm za jedan sat je višestruko iznad najjačih snežnih padavina (izvor dnevni zbir deli na 24 sata, odeljak 4.5) |
| `snowdepth` | predlog | 0 | 500 | cm | 0 … 251,99 | **0** | 0 / 0 / 0 / 0 | visina snega nije negativna; 5 m je daleko iznad snežnog pokrivača u nizijskom delu SAD |
| `windspeed` | predlog | 0 | 250 | km/h | −1 … 52,3 | **15** | 5 / 6 / 3 / 1 | brzina nije negativna; 250 km/h je iznad srednje brzine vetra najjačih uragana |
| `windgust` | predlog | 0 | 410 | km/h | 25,9 … 96,9 | **0** | 0 / 0 / 0 / 0 | brzina nije negativna; svetski rekord udara vetra je 408 km/h |
| `winddir` | predlog | 0 | 360 | ° | 0 … 360 | **0** | 0 / 0 / 0 / 0 | pravac vetra je ugao od 0 do 360° |
| `sealevelpressure` | predlog | 870 | 1.085 | hPa | 975,4 … 1044,1 | **0** | 0 / 0 / 0 / 0 | svetski rekordi pritiska svedenog na nivo mora su oko 870 i 1084 hPa |
| `cloudcover` | predlog | 0 | 100 | % | 0 … 100 | **0** | 0 / 0 / 0 / 0 | oblačnost je udeo neba u procentima |
| `visibility` | predlog | 0 | 300 | km | 0 … 15,9 | **0** | 0 / 0 / 0 / 0 | vidljivost nije negativna; ni u najčistijem vazduhu ne prelazi nekoliko stotina km |
| `solarradiation` | predlog | 0 | 1.400 | W/m² | 1 … 1090 | **0** | 0 / 0 / 0 / 0 | zračenje nije negativno; solarna konstanta na vrhu atmosfere je 1361 W/m² |
| `solarenergy` | predlog | 0 | 5 | MJ/m² (za sat) | 0 … 3,9 | **0** | 0 / 0 / 0 / 0 | energija nije negativna; solarna konstanta za jedan sat daje 1361 · 3600 J ≈ 4,9 MJ/m² |
| `uvindex` | predlog | 0 | 15 | indeks | 0 … 10 | **0** | 0 / 0 / 0 / 0 | UV indeks nije negativan; na geografskoj širini podataka ne prelazi oko 12 |

## 6. Praznici: odnos jutarnje i noćne potrošnje (odluke 1 i 14)

Odnos za dan = prosek sati 07, 08, 09 (interval [07:00, 10:00)) / prosek sati 03, 04 (interval [03:00, 05:00)), iz satne serije posle pravila iz odluke 3, pre interpolacije. Dan kome nedostaje neki od tih sati se preskače. „Radni dan“ je ponedeljak–petak koji nije ni jedan od dana iz tabele 6.2.

### 6.1 Radni dani, subote i nedelje

| Period | Radni: prosek | medijana | dana | Subota: prosek | medijana | dana | Nedelja: prosek | medijana | dana |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2018 | 1,336 | 1,345 | 245 | 1,137 | 1,146 | 51 | 1,104 | 1,112 | 50 |
| 2019 | 1,330 | 1,341 | 248 | 1,142 | 1,145 | 52 | 1,106 | 1,109 | 52 |
| 2020 | 1,259 | 1,257 | 247 | 1,106 | 1,116 | 50 | 1,076 | 1,084 | 51 |
| 2021 | 1,271 | 1,277 | 161 | 1,108 | 1,113 | 33 | 1,079 | 1,083 | 33 |
| sve bez korona-perioda | 1,309 | 1,314 | 847 | 1,128 | 1,131 | 175 | 1,095 | 1,099 | 174 |

### 6.2 Svaki američki praznik u podacima

Biblioteka `holidays` (SAD, sa pomerenim danima, *observed*), uz dan posle Thanksgivinga, 24. 12. i 31. 12. iz odluke 14. „Susedni radni dani“ je prosek odnosa radnih dana u ±7 dana.

| Dan | Dan u sedm. | Naziv | Odnos | Susedni radni dani | Korona |
|---|---|---|---:|---:|---|
| 1. 1. 2018 | pon | New Year's Day | 1,06 | 1,27 |  |
| 15. 1. 2018 | pon | Martin Luther King Jr. Day | 1,21 | 1,32 |  |
| 19. 2. 2018 | pon | Washington's Birthday | 1,19 | 1,36 |  |
| 28. 5. 2018 | pon | Memorial Day | 1,14 | 1,39 |  |
| 4. 7. 2018 | sre | Independence Day | 1,11 | 1,27 |  |
| 3. 9. 2018 | pon | Labor Day | 1,14 | 1,24 |  |
| 8. 10. 2018 | pon | Columbus Day | 1,25 | 1,37 |  |
| 11. 11. 2018 | ned | Veterans Day | 1,12 | 1,38 |  |
| 12. 11. 2018 | pon | Veterans Day (observed) | 1,33 | 1,37 |  |
| 22. 11. 2018 | čet | Thanksgiving Day | 1,15 | 1,36 |  |
| 23. 11. 2018 | pet | dan posle Thanksgivinga | 1,21 | 1,35 |  |
| 24. 12. 2018 | pon | 24. 12. | 1,27 | 1,32 |  |
| 25. 12. 2018 | uto | Christmas Day | 1,10 | 1,32 |  |
| 31. 12. 2018 | pon | 31. 12. | 1,26 | 1,32 |  |
| 1. 1. 2019 | uto | New Year's Day | 1,06 | 1,32 |  |
| 21. 1. 2019 | pon | Martin Luther King Jr. Day | 1,23 | 1,33 |  |
| 18. 2. 2019 | pon | Washington's Birthday | 1,21 | 1,32 |  |
| 27. 5. 2019 | pon | Memorial Day | 1,13 | 1,35 |  |
| 4. 7. 2019 | čet | Independence Day | 1,12 | 1,27 |  |
| 2. 9. 2019 | pon | Labor Day | 1,13 | 1,30 |  |
| 14. 10. 2019 | pon | Columbus Day | 1,32 | 1,38 |  |
| 11. 11. 2019 | pon | Veterans Day | 1,32 | 1,36 |  |
| 28. 11. 2019 | čet | Thanksgiving Day | 1,15 | 1,35 |  |
| 29. 11. 2019 | pet | dan posle Thanksgivinga | 1,25 | 1,35 |  |
| 24. 12. 2019 | uto | 24. 12. | 1,27 | 1,30 |  |
| 25. 12. 2019 | sre | Christmas Day | 1,10 | 1,30 |  |
| 31. 12. 2019 | uto | 31. 12. | 1,27 | 1,32 |  |
| 1. 1. 2020 | sre | New Year's Day | 1,08 | 1,32 |  |
| 20. 1. 2020 | pon | Martin Luther King Jr. Day | 1,24 | 1,35 |  |
| 17. 2. 2020 | pon | Washington's Birthday | 1,20 | 1,34 |  |
| 25. 5. 2020 | pon | Memorial Day | 1,10 | 1,20 | da |
| 3. 7. 2020 | pet | Independence Day (observed) | 1,12 | 1,23 |  |
| 4. 7. 2020 | sub | Independence Day | 1,03 | 1,23 |  |
| 7. 9. 2020 | pon | Labor Day | 1,11 | 1,23 |  |
| 12. 10. 2020 | pon | Columbus Day | 1,26 | 1,31 |  |
| 11. 11. 2020 | sre | Veterans Day | 1,30 | 1,31 |  |
| 26. 11. 2020 | čet | Thanksgiving Day | 1,14 | 1,29 |  |
| 27. 11. 2020 | pet | dan posle Thanksgivinga | 1,19 | 1,30 |  |
| 24. 12. 2020 | čet | 24. 12. | 1,21 | 1,25 |  |
| 25. 12. 2020 | pet | Christmas Day | 1,09 | 1,25 |  |
| 31. 12. 2020 | čet | 31. 12. | 1,23 | 1,26 |  |
| 1. 1. 2021 | pet | New Year's Day | 1,07 | 1,26 |  |
| 18. 1. 2021 | pon | Martin Luther King Jr. Day | 1,22 | 1,29 |  |
| 15. 2. 2021 | pon | Washington's Birthday | 1,17 | 1,26 |  |
| 31. 5. 2021 | pon | Memorial Day | 1,12 | 1,29 |  |
| 18. 6. 2021 | pet | Juneteenth National Independence Day (observed) | 1,30 | 1,28 |  |
| 19. 6. 2021 | sub | Juneteenth National Independence Day | 1,13 | 1,29 |  |
| 4. 7. 2021 | ned | Independence Day | 1,09 | 1,22 |  |
| 5. 7. 2021 | pon | Independence Day (observed) | 1,14 | 1,23 |  |

### 6.3 Pregled po nazivu (samo dani ponedeljak–petak, bez korona-perioda)

| Praznik | Dana | Prosek | Opseg |
|---|---:|---:|---:|
| New Year's Day | 4 | 1,07 | 1,06 … 1,08 |
| Christmas Day | 3 | 1,10 | 1,09 … 1,10 |
| Labor Day | 3 | 1,13 | 1,11 … 1,14 |
| Independence Day | 4 | 1,13 | 1,11 … 1,14 |
| Memorial Day | 3 | 1,13 | 1,12 … 1,14 |
| Thanksgiving Day | 3 | 1,15 | 1,14 … 1,15 |
| Washington's Birthday | 4 | 1,19 | 1,17 … 1,21 |
| dan posle Thanksgivinga | 3 | 1,22 | 1,19 … 1,25 |
| Martin Luther King Jr. Day | 4 | 1,23 | 1,21 … 1,24 |
| 24. 12. | 3 | 1,25 | 1,21 … 1,27 |
| 31. 12. | 3 | 1,25 | 1,23 … 1,27 |
| Columbus Day | 3 | 1,28 | 1,25 … 1,32 |
| Juneteenth National Independence Day | 1 | 1,30 | 1,30 … 1,30 |
| Veterans Day | 3 | 1,32 | 1,30 … 1,33 |

### 6.4 Praznici drugih zemalja (dokaz za region, odluka 1)

Praznici Srbije i provincije Ontario (Kanada) koji nisu i američki praznici, samo radni dani (ponedeljak–petak) van korona-perioda:

| Zemlja | Praznik | Dana | Prosek | Opseg | Susedni radni dani |
|---|---|---:|---:|---:|---:|
| Srbija | Statehood Day | 4 | 1,31 | 1,23 … 1,35 | 1,32 |
| Srbija | Labor Day (observed) | 1 | 1,31 | 1,31 … 1,31 | 1,30 |
| Srbija | Good Friday | 3 | 1,31 | 1,26 … 1,36 | 1,34 |
| Srbija | New Year's Day | 3 | 1,32 | 1,28 … 1,36 | 1,31 |
| Srbija | Orthodox Christmas Day | 3 | 1,33 | 1,28 … 1,35 | 1,32 |
| Srbija | Easter Monday | 3 | 1,34 | 1,30 … 1,38 | 1,34 |
| Srbija | Labor Day | 4 | 1,39 | 1,37 … 1,41 | 1,38 |
| Kanada (ON) | Boxing Day (observed) | 1 | 1,22 | 1,22 … 1,22 | 1,25 |
| Kanada (ON) | Canada Day | 3 | 1,24 | 1,20 … 1,29 | 1,25 |
| Kanada (ON) | Boxing Day | 2 | 1,28 | 1,28 … 1,29 | 1,31 |
| Kanada (ON) | Good Friday | 2 | 1,32 | 1,31 … 1,33 | 1,35 |
| Kanada (ON) | Victoria Day | 3 | 1,33 | 1,21 … 1,42 | 1,35 |
