# Eksperimenti (faza 7)

Napravljeno 10. 12. 2026 u 20:27 iz `eksperimenti.csv` komandom `eksperimenti.py sazetak`.

- Podela (odluka 4): trening od početka kombinacije do 31. 5. 2021, bez korona-perioda; validacija 1. 6. 2021 – 31. 7. 2021; test 1. 8. 2021 – 30. 8. 2021.
- Svaka kombinacija je pokrenuta sa seedovima 42, 43, 44; MAPE je MAPE najbolje epohe na validaciji (odluka 32). „std“ je standardna devijacija MAPE-a preko seedova.
- Ako je ista kombinacija pokrenuta više puta, uzima se poslednje pokretanje za svaki seed.

## Naivna prognoza (osnovna linija, odluka 31)

„Isti sat pre 7 dana“, na satima osnovnog skupa ulaza.

- Validacija: MAPE **17,07 %** (N = 1453 od 1464), MAE 467,4.
- Test: MAPE **11,76 %** (N = 720 od 720), MAE 343,7.

Sve kombinacije su bolje od naivne prognoze na validaciji.

## Početak treninga (odluka 4)

Pravilo odluke 4: 2019 pobeđuje samo ako je prosečan MAPE manji za bar 0,3 p. p. Razlika (2018 − 2019) je **0,40 p. p.**, pa je pobednik **`pocetak-2019`**.

| Kombinacija | MAPE prosek | Δ prema osnovi (p. p.) | std | min – max | MAE | najbolje epohe | medijana | trajanje (s) |
|---|---:|---:|---:|---|---:|---|---:|---:|
| **`pocetak-2019`** (pobednik) | 5,69 % | -0,40 | 0,17 | 5,50 – 5,81 | 153,3 | 8, 8, 14 | 8 | 49 |
| `pocetak-2018` (osnova) | 6,09 % | 0,00 | 0,37 | 5,67 – 6,38 | 162,8 | 35, 2, 50 | 35 | 48 |

MAPE po 7-dnevnim prozorima validacije (prosek seedova, %):

| Kombinacija | od 1. 6. | od 8. 6. | od 15. 6. | od 22. 6. | od 29. 6. | od 6. 7. | od 13. 7. | od 20. 7. | od 27. 7. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `pocetak-2019` | 8,56 | 8,75 | 6,15 | 3,23 | 7,15 | 4,90 | 4,90 | 4,05 | 2,57 |
| `pocetak-2018` | 8,04 | 8,96 | 5,59 | 3,76 | 9,55 | 5,11 | 4,99 | 4,94 | 2,88 |
| *naivna* | 20,80 | 26,18 | 22,70 | 5,60 | 28,34 | 14,03 | 11,21 | 16,13 | 5,16 |

## Hiperparametri

Najmanji prosečan MAPE: **`hiperparametri-b256`**.

| Kombinacija | MAPE prosek | Δ prema osnovi (p. p.) | std | min – max | MAE | najbolje epohe | medijana | trajanje (s) |
|---|---:|---:|---:|---|---:|---|---:|---:|
| **`hiperparametri-b256`** (pobednik) | 5,52 % | -0,57 | 0,35 | 5,30 – 5,92 | 150,0 | 42, 16, 29 | 29 | 13 |
| `hiperparametri-n128_64` | 5,84 % | -0,25 | 0,19 | 5,62 – 5,99 | 158,2 | 28, 44, 23 | 28 | 37 |
| `hiperparametri-b128` | 5,88 % | -0,21 | 0,32 | 5,52 – 6,12 | 159,4 | 36, 45, 40 | 40 | 20 |
| `hiperparametri-n128_64_32` | 5,95 % | -0,14 | 0,17 | 5,77 – 6,10 | 160,5 | 27, 36, 24 | 27 | 38 |
| `hiperparametri-n32` | 6,00 % | -0,09 | 0,25 | 5,72 – 6,18 | 159,3 | 6, 37, 46 | 37 | 33 |
| `hiperparametri-osnova` (osnova) | 6,09 % | 0,00 | 0,37 | 5,67 – 6,38 | 162,8 | 35, 2, 50 | 35 | 40 |
| `hiperparametri-b32` | 6,10 % | 0,01 | 0,17 | 5,97 – 6,29 | 162,8 | 1, 3, 3 | 3 | 66 |
| `hiperparametri-n64_32_16` | 6,12 % | 0,03 | 0,20 | 5,90 – 6,28 | 163,8 | 25, 41, 43 | 41 | 38 |
| `hiperparametri-lr0.003` | 6,13 % | 0,04 | 0,34 | 5,83 – 6,50 | 163,4 | 48, 2, 33 | 33 | 34 |
| `hiperparametri-lr0.0003` | 6,15 % | 0,06 | 0,16 | 5,99 – 6,31 | 164,7 | 15, 45, 8 | 15 | 34 |
| `hiperparametri-elu` | 6,52 % | 0,43 | 0,68 | 5,76 – 7,09 | 173,4 | 2, 13, 45 | 13 | 36 |
| `hiperparametri-tanh` | 6,90 % | 0,81 | 0,35 | 6,63 – 7,30 | 185,0 | 39, 42, 48 | 42 | 35 |

MAPE po 7-dnevnim prozorima validacije (prosek seedova, %):

| Kombinacija | od 1. 6. | od 8. 6. | od 15. 6. | od 22. 6. | od 29. 6. | od 6. 7. | od 13. 7. | od 20. 7. | od 27. 7. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `hiperparametri-b256` | 8,00 | 8,57 | 5,02 | 3,19 | 7,65 | 4,78 | 4,73 | 4,33 | 2,47 |
| `hiperparametri-n128_64` | 7,14 | 9,19 | 5,16 | 2,98 | 9,64 | 4,91 | 5,43 | 4,45 | 2,70 |
| `hiperparametri-b128` | 8,06 | 8,77 | 4,96 | 2,95 | 10,27 | 5,02 | 5,14 | 4,27 | 2,36 |
| `hiperparametri-n128_64_32` | 7,40 | 9,49 | 5,51 | 2,60 | 10,27 | 5,08 | 5,05 | 4,24 | 2,99 |
| `hiperparametri-n32` | 8,45 | 9,42 | 5,59 | 4,44 | 7,76 | 4,74 | 4,83 | 5,19 | 2,54 |
| `hiperparametri-osnova` | 8,04 | 8,96 | 5,59 | 3,76 | 9,55 | 5,11 | 4,99 | 4,94 | 2,88 |
| `hiperparametri-b32` | 7,92 | 9,76 | 5,43 | 4,34 | 8,96 | 4,82 | 4,62 | 5,28 | 2,73 |
| `hiperparametri-n64_32_16` | 8,43 | 8,87 | 5,75 | 3,42 | 9,57 | 5,25 | 5,25 | 4,85 | 2,63 |
| `hiperparametri-lr0.003` | 8,17 | 9,73 | 5,31 | 3,66 | 8,17 | 5,22 | 5,51 | 5,55 | 2,85 |
| `hiperparametri-lr0.0003` | 8,29 | 8,96 | 5,93 | 4,29 | 8,81 | 5,02 | 4,83 | 5,42 | 2,81 |
| `hiperparametri-elu` | 8,91 | 10,68 | 5,79 | 5,31 | 8,11 | 4,95 | 4,77 | 5,92 | 3,20 |
| `hiperparametri-tanh` | 9,01 | 9,77 | 5,11 | 3,78 | 11,95 | 5,78 | 5,89 | 6,46 | 3,24 |
| *naivna* | 20,80 | 26,18 | 22,70 | 5,60 | 28,34 | 14,03 | 11,21 | 16,13 | 5,16 |

## Funkcija gubitka (odluka 19)

Najmanji prosečan MAPE: **`gubitak-mape`**.

| Kombinacija | MAPE prosek | Δ prema osnovi (p. p.) | std | min – max | MAE | najbolje epohe | medijana | trajanje (s) |
|---|---:|---:|---:|---|---:|---|---:|---:|
| **`gubitak-mape`** (pobednik) | 5,89 % | -0,20 | 0,20 | 5,74 – 6,11 | 158,0 | 33, 29, 16 | 29 | 43 |
| `gubitak-mae` (osnova) | 6,09 % | 0,00 | 0,37 | 5,67 – 6,38 | 162,8 | 35, 2, 50 | 35 | 51 |

MAPE po 7-dnevnim prozorima validacije (prosek seedova, %):

| Kombinacija | od 1. 6. | od 8. 6. | od 15. 6. | od 22. 6. | od 29. 6. | od 6. 7. | od 13. 7. | od 20. 7. | od 27. 7. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `gubitak-mape` | 8,26 | 8,54 | 5,13 | 3,36 | 9,74 | 4,92 | 4,75 | 4,63 | 2,66 |
| `gubitak-mae` | 8,04 | 8,96 | 5,59 | 3,76 | 9,55 | 5,11 | 4,99 | 4,94 | 2,88 |
| *naivna* | 20,80 | 26,18 | 22,70 | 5,60 | 28,34 | 14,03 | 11,21 | 16,13 | 5,16 |

## Ulazi (odluke 14 i 16)

Najmanji prosečan MAPE: **`ulazi-+uvindex`**.
Bolje od osnovnog skupa (odluka 16 zadržava kolonu samo ako smanji MAPE): `ulazi-bez_polupraznika`, `ulazi-+precip`, `ulazi-+uvindex`.

| Kombinacija | MAPE prosek | Δ prema osnovi (p. p.) | std | min – max | MAE | najbolje epohe | medijana | trajanje (s) |
|---|---:|---:|---:|---|---:|---|---:|---:|
| **`ulazi-+uvindex`** (pobednik) | 5,77 % | -0,32 | 0,01 | 5,75 – 5,78 | 154,7 | 21, 33, 4 | 21 | 35 |
| `ulazi-bez_polupraznika` | 5,90 % | -0,19 | 0,54 | 5,32 – 6,38 | 159,6 | 47, 49, 30 | 47 | 43 |
| `ulazi-+precip` | 6,09 % | 0,00 | 0,40 | 5,68 – 6,49 | 162,2 | 11, 3, 25 | 11 | 39 |
| `ulazi-osnova` (osnova) | 6,09 % | 0,00 | 0,37 | 5,67 – 6,38 | 162,8 | 35, 2, 50 | 35 | 36 |
| `ulazi-+snowdepth` | 6,13 % | 0,04 | 0,23 | 5,87 – 6,31 | 163,0 | 12, 2, 1 | 2 | 38 |
| `ulazi-+windspeed` | 6,15 % | 0,06 | 0,20 | 5,96 – 6,37 | 165,1 | 35, 11, 11 | 11 | 34 |
| `ulazi-+cloudcover` | 6,31 % | 0,22 | 0,11 | 6,22 – 6,44 | 168,4 | 29, 47, 16 | 29 | 34 |
| `ulazi-+snow` | 6,38 % | 0,29 | 0,13 | 6,24 – 6,50 | 168,8 | 2, 2, 3 | 2 | 39 |
| `ulazi-+sealevelpressure` | 6,54 % | 0,45 | 0,15 | 6,40 – 6,69 | 175,5 | 15, 47, 17 | 17 | 34 |
| `ulazi-+visibility` | 6,56 % | 0,47 | 0,26 | 6,28 – 6,79 | 175,7 | 6, 36, 5 | 6 | 34 |

MAPE po 7-dnevnim prozorima validacije (prosek seedova, %):

| Kombinacija | od 1. 6. | od 8. 6. | od 15. 6. | od 22. 6. | od 29. 6. | od 6. 7. | od 13. 7. | od 20. 7. | od 27. 7. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `ulazi-+uvindex` | 7,52 | 8,78 | 5,42 | 3,26 | 8,65 | 4,99 | 4,50 | 4,94 | 2,97 |
| `ulazi-bez_polupraznika` | 7,91 | 9,36 | 5,34 | 3,26 | 9,05 | 5,00 | 5,19 | 4,40 | 2,50 |
| `ulazi-+precip` | 8,33 | 8,69 | 5,54 | 4,34 | 8,21 | 5,54 | 4,73 | 5,48 | 2,95 |
| `ulazi-osnova` | 8,04 | 8,96 | 5,59 | 3,76 | 9,55 | 5,11 | 4,99 | 4,94 | 2,88 |
| `ulazi-+snowdepth` | 8,14 | 9,14 | 6,04 | 5,00 | 7,38 | 5,10 | 4,79 | 5,59 | 3,08 |
| `ulazi-+windspeed` | 8,76 | 7,87 | 6,47 | 3,69 | 8,60 | 5,44 | 5,46 | 5,24 | 2,83 |
| `ulazi-+cloudcover` | 8,69 | 8,58 | 5,94 | 3,83 | 10,33 | 5,15 | 4,85 | 5,02 | 3,54 |
| `ulazi-+snow` | 8,80 | 8,67 | 6,60 | 4,95 | 7,41 | 5,59 | 5,45 | 5,80 | 3,17 |
| `ulazi-+sealevelpressure` | 7,95 | 9,36 | 6,34 | 5,30 | 9,56 | 5,58 | 5,11 | 5,81 | 2,68 |
| `ulazi-+visibility` | 8,82 | 9,04 | 6,41 | 4,08 | 8,78 | 5,68 | 5,41 | 6,43 | 3,40 |
| *naivna* | 20,80 | 26,18 | 22,70 | 5,60 | 28,34 | 14,03 | 11,21 | 16,13 | 5,16 |

## Pojedinačne kombinacije

| Kombinacija | MAPE prosek | Δ prema osnovi (p. p.) | std | min – max | MAE | najbolje epohe | medijana | trajanje (s) |
|---|---:|---:|---:|---|---:|---|---:|---:|
| `kombinacija-2018_b256_mape_uvindex_n128_64_32` | 5,33 % | — | 0,21 | 5,17 – 5,57 | 144,7 | 10, 6, 30 | 10 | 32 |
| `kombinacija-2018_b256_mape_uvindex_n128_64` | 5,41 % | — | 0,10 | 5,30 – 5,50 | 148,0 | 33, 24, 18 | 24 | 21 |
| `kombinacija-2018_b256_mape_uvindex` | 5,46 % | — | 0,12 | 5,35 – 5,59 | 147,9 | 49, 12, 49 | 49 | 17 |
| `kombinacija-2018_b256_mae_uvindex` | 5,52 % | — | 0,21 | 5,34 – 5,74 | 148,9 | 44, 8, 46 | 44 | 21 |
| `kombinacija-2018_b256_mape` | 5,54 % | — | 0,37 | 5,28 – 5,96 | 150,1 | 12, 44, 28 | 28 | 21 |
| `kombinacija-2018_b256_mape_uvindex_n32` | 5,81 % | — | 0,55 | 5,26 – 6,36 | 153,5 | 47, 45, 42 | 45 | 13 |
| `kombinacija-2019_b256_mape` | 6,01 % | — | 0,07 | 5,96 – 6,09 | 160,9 | 26, 45, 47 | 45 | 14 |
| `kombinacija-2019_b256_mae_uvindex` | 6,10 % | — | 0,04 | 6,06 – 6,12 | 163,4 | 48, 24, 28 | 28 | 14 |
| `kombinacija-2019_b256_mape_uvindex` | 6,18 % | — | 0,33 | 5,81 – 6,44 | 165,3 | 38, 48, 16 | 38 | 15 |

MAPE po 7-dnevnim prozorima validacije (prosek seedova, %):

| Kombinacija | od 1. 6. | od 8. 6. | od 15. 6. | od 22. 6. | od 29. 6. | od 6. 7. | od 13. 7. | od 20. 7. | od 27. 7. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `kombinacija-2018_b256_mape_uvindex_n128_64_32` | 6,95 | 8,75 | 4,91 | 2,88 | 7,78 | 4,68 | 4,70 | 3,74 | 2,73 |
| `kombinacija-2018_b256_mape_uvindex_n128_64` | 7,00 | 8,46 | 5,08 | 2,99 | 8,73 | 4,73 | 4,77 | 2,95 | 3,16 |
| `kombinacija-2018_b256_mape_uvindex` | 7,59 | 8,26 | 5,52 | 2,89 | 7,90 | 4,99 | 4,58 | 3,79 | 2,71 |
| `kombinacija-2018_b256_mae_uvindex` | 7,65 | 8,30 | 5,58 | 2,77 | 8,24 | 4,99 | 4,73 | 4,00 | 2,41 |
| `kombinacija-2018_b256_mape` | 7,95 | 8,66 | 4,74 | 3,35 | 8,85 | 4,51 | 4,33 | 3,97 | 2,61 |
| `kombinacija-2018_b256_mape_uvindex_n32` | 8,66 | 9,07 | 4,95 | 3,75 | 8,32 | 4,36 | 4,57 | 5,12 | 2,54 |
| `kombinacija-2019_b256_mape` | 7,85 | 9,50 | 6,61 | 3,54 | 7,75 | 4,98 | 4,81 | 5,05 | 3,15 |
| `kombinacija-2019_b256_mae_uvindex` | 7,73 | 9,71 | 6,87 | 3,58 | 8,56 | 5,09 | 4,59 | 5,07 | 2,62 |
| `kombinacija-2019_b256_mape_uvindex` | 7,66 | 9,70 | 6,98 | 3,66 | 8,77 | 4,96 | 4,64 | 5,16 | 3,14 |
| *naivna* | 20,80 | 26,18 | 22,70 | 5,60 | 28,34 | 14,03 | 11,21 | 16,13 | 5,16 |

## Pobednici po komandama

| Komanda | Pobednik | MAPE | std | najbolje epohe | medijana (epohe za finalni model) |
|---|---|---:|---:|---|---:|
| pocetak | `pocetak-2019` | 5,69 % | 0,17 | 8, 8, 14 | 8 |
| hiperparametri | `hiperparametri-b256` | 5,52 % | 0,35 | 42, 16, 29 | 29 |
| gubitak | `gubitak-mape` | 5,89 % | 0,20 | 33, 29, 16 | 29 |
| ulazi | `ulazi-+uvindex` | 5,77 % | 0,01 | 21, 33, 4 | 21 |

Epohe za finalni model su medijana tri najbolje epohe pobedničke kombinacije (odluka 4). Konačan izbor donosi korisnik i upisuje ga u plan.

## Test (jednokratna ocena, odluka 40)

Trening od početka kombinacije do dana pre testa, bez validacije, sa medijanom najboljih epoha.

| Kombinacija | MAPE prosek | std | min – max | MAE |
|---|---:|---:|---|---:|
| `kombinacija-2018_b256_mape_uvindex_n128_64` | 5,33 % | 0,72 | 4,61 – 6,05 | 149,0 |

MAPE po 7-dnevnim prozorima testa (prosek seedova, %):

| Kombinacija | od 1. 8. | od 8. 8. | od 15. 8. | od 22. 8. | od 29. 8. |
|---|---:|---:|---:|---:|---:|
| `kombinacija-2018_b256_mape_uvindex_n128_64` | 6,46 | 3,50 | 6,13 | 4,50 | 7,95 |
| *naivna* | 16,40 | 15,87 | 8,31 | 7,56 | 7,87 |

## Ponovljivost

Iste kombinacije sa istim seedom (i pod različitim id-jevima, npr. osnova u svakoj komandi) pokrenute su više puta: 3 grupa, ukupno 12 pokretanja. Najveća razlika MAPE-a unutar grupe je 0,0000 p. p.
