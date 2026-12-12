# Pohlepno spajanje

Generisano skriptom `istrazivanje/spajanje.py`. MAPE u %, prosek 3 seeda; „F0–F3“ = prosek četiri proseka foldova. Dodatak se zadržava ako F0–F3 padne za bar 0,1 p. p. i F0 se ne pogorša.

Osnova: F0 5,41, F0–F3 5,02.

Redosled delova (po F0–F3): K2_temp_sr_24h_72h (3,81), K10a_dropout (3,82), K2_temp_sr_72h (4,04), K1d_temp_dan_pre_7d (4,49), K1b_razlika_temp_7d (4,54), K1c_temp_feels_pre_7d (4,56), K4c_pre_14d_i_prosek (4,63), K4b_prosek_4_sedmice (4,65), K1_temp_pre_7d (4,67), K4a_pre_14d (4,69), K5_dan_pre_7d (4,78), K11_tezine (4,84), K2b_temp_max_min_dan (4,86), K10b_l2_1e-4 (4,87), K3b_stepen_sati_21 (4,89), K3_stepen_sati_18 (4,89), K10b_l2_1e-5 (4,97), K7_relativni (4,98)

| Korak | Spoj | F0 | F1 | F2 | F3 | F0–F3 | Δ F0–F3 prema trenutnom | odluka |
|---|---|---|---|---|---|---|---|---|
| 0 | K2_temp_sr_24h_72h | 3,79 | 2,23 | 5,51 | 3,73 | 3,81 | — | početak |
| 1 | S01_K10a_dropout = K2_temp_sr_24h_72h + K10a_dropout | 3,81 | 1,90 | 3,24 | 2,33 | 2,82 | −1,00 | odbačen |
| — | + K2_temp_sr_72h | | | | | | | preskočen (ulazi već u spoju) |
| 2 | S02_K1d_temp_dan_pre_7d = K2_temp_sr_24h_72h + K1d_temp_dan_pre_7d | 3,33 | 2,25 | 4,84 | 3,84 | 3,57 | −0,25 | **zadržan** |
| 3 | S03_K1b_razlika_temp_7d = K2_temp_sr_24h_72h + K1d_temp_dan_pre_7d + K1b_razlika_temp_7d | 3,24 | 2,28 | 4,50 | 3,34 | 3,34 | −0,23 | **zadržan** |
| 4 | S04_K1c_temp_feels_pre_7d = K2_temp_sr_24h_72h + K1d_temp_dan_pre_7d + K1b_razlika_temp_7d + K1c_temp_feels_pre_7d | 3,23 | 2,30 | 4,47 | 3,69 | 3,42 | +0,08 | odbačen |
| 5 | S05_K4c_pre_14d_i_prosek = K2_temp_sr_24h_72h + K1d_temp_dan_pre_7d + K1b_razlika_temp_7d + K4c_pre_14d_i_prosek | 2,83 | 2,58 | 4,48 | 3,06 | 3,24 | −0,10 | **zadržan** |
| — | + K4b_prosek_4_sedmice | | | | | | | preskočen (ulazi već u spoju) |
| 6 | S06_K1_temp_pre_7d = K2_temp_sr_24h_72h + K1d_temp_dan_pre_7d + K1b_razlika_temp_7d + K4c_pre_14d_i_prosek + K1_temp_pre_7d | 2,79 | 2,59 | 4,77 | 3,09 | 3,31 | +0,08 | odbačen |
| — | + K4a_pre_14d | | | | | | | preskočen (ulazi već u spoju) |
| 7 | S07_K5_dan_pre_7d = K2_temp_sr_24h_72h + K1d_temp_dan_pre_7d + K1b_razlika_temp_7d + K4c_pre_14d_i_prosek + K5_dan_pre_7d | 2,78 | 2,61 | 4,57 | 3,02 | 3,24 | +0,01 | odbačen |
| 8 | S08_K11_tezine = K2_temp_sr_24h_72h + K1d_temp_dan_pre_7d + K1b_razlika_temp_7d + K4c_pre_14d_i_prosek + K11_tezine | 2,93 | 2,44 | 4,49 | 2,94 | 3,20 | −0,04 | odbačen |
| 9 | S09_K2b_temp_max_min_dan = K2_temp_sr_24h_72h + K1d_temp_dan_pre_7d + K1b_razlika_temp_7d + K4c_pre_14d_i_prosek + K2b_temp_max_min_dan | 2,73 | 2,66 | 4,39 | 3,34 | 3,28 | +0,04 | odbačen |
| 10 | S10_K10b_l2_1e-4 = K2_temp_sr_24h_72h + K1d_temp_dan_pre_7d + K1b_razlika_temp_7d + K4c_pre_14d_i_prosek + K10b_l2_1e-4 | 2,86 | 2,56 | 4,55 | 3,09 | 3,27 | +0,03 | odbačen |
| 11 | S11_K3b_stepen_sati_21 = K2_temp_sr_24h_72h + K1d_temp_dan_pre_7d + K1b_razlika_temp_7d + K4c_pre_14d_i_prosek + K3b_stepen_sati_21 | 2,94 | 2,58 | 4,40 | 2,76 | 3,17 | −0,07 | odbačen |
| 12 | S12_K3_stepen_sati_18 = K2_temp_sr_24h_72h + K1d_temp_dan_pre_7d + K1b_razlika_temp_7d + K4c_pre_14d_i_prosek + K3_stepen_sati_18 | 2,80 | 2,61 | 4,67 | 2,77 | 3,21 | −0,02 | odbačen |
| 13 | S13_K10b_l2_1e-5 = K2_temp_sr_24h_72h + K1d_temp_dan_pre_7d + K1b_razlika_temp_7d + K4c_pre_14d_i_prosek + K10b_l2_1e-5 | 2,84 | 2,52 | 4,34 | 3,07 | 3,19 | −0,04 | odbačen |
| 14 | S14_K7_relativni = K2_temp_sr_24h_72h + K1d_temp_dan_pre_7d + K1b_razlika_temp_7d + K4c_pre_14d_i_prosek + K7_relativni | 3,19 | 2,62 | 4,48 | 2,76 | 3,26 | +0,03 | odbačen |

**Spoj posle dodavanja:** S05_K4c_pre_14d_i_prosek = K2_temp_sr_24h_72h + K1d_temp_dan_pre_7d + K1b_razlika_temp_7d + K4c_pre_14d_i_prosek; F0 2,83, F0–F3 3,24.

## Izbor mreže na spoju

| Varijanta | F0 | F1 | F2 | F3 | F0–F3 | Δ F0–F3 prema spoju | odluka |
|---|---|---|---|---|---|---|---|
| S05_K4c_pre_14d_i_prosek ([128, 64], batch 256) | 2,83 | 2,58 | 4,48 | 3,06 | 3,24 | — | spoj |
| M_S05_128_64_b512 ([128, 64], batch 512) | 2,88 | 2,88 | 4,39 | 2,71 | 3,22 | −0,02 | ne ispunjava |
| M_S05_128_64_32_b256 ([128, 64, 32], batch 256) | 2,77 | 2,40 | 4,43 | 2,74 | 3,09 | −0,15 | ispunjava pravilo |
| M_S05_128_64_32_b512 ([128, 64, 32], batch 512) | 2,73 | 2,59 | 5,09 | 2,93 | 3,34 | +0,10 | ne ispunjava |
| M_S05_256_128_b256 ([256, 128], batch 256) | 2,71 | 2,26 | 3,60 | 2,27 | 2,71 | −0,53 | ispunjava pravilo |
| M_S05_256_128_b512 ([256, 128], batch 512) | 2,88 | 2,36 | 3,59 | 2,44 | 2,82 | −0,42 | ne ispunjava |

**Konačni kandidat:** M_S05_256_128_b256 (K2_temp_sr_24h_72h + K1d_temp_dan_pre_7d + K1b_razlika_temp_7d + K4c_pre_14d_i_prosek; neuroni = (256, 128); batch = 256); F0 2,71, F0–F3 2,71; status prema osnovi: **potvrđeno bolji** (uslovi 1/2/3: da/da/da).
