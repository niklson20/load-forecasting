# Faza 10 — Poboljšanje modela: `model_v4` (odluka 44)

## Cilj

Uvesti u projekat model iz odluka 44–48: šest novih ulaza (`temp_sr_24h`, `temp_sr_72h`, `temp_dan_pre_7d`, `razlika_temp_7d`, `potrosnja_pre_14d`, `prosek_4_sedmice`) i nove podrazumevane hiperparametre (`[256, 128]`, 18 epoha, batch 256, stopa 0,001, `relu`, `mape`). Posle faze korisnik kroz karticu „Trening“ trenira `model_v4`, a prognoza i odbrana rade sa njim. `model_v1`–`model_v3` i dalje rade kao do sada.

## Preduslovi

- Faze 0–9 su završene i commitovane.
- Istraživanje u `Nikola/` je završeno (`Nikola/IZVESTAJ.md`), a korisnik je doneo odluke 44–48.
- `Nikola/data/potrosnja.db` je ista kao `data/potrosnja.db` (SHA-256).

## Odluke koje važe

3, 4, 11, 13, 16, 17, 18, 19, 20, 22, 28, 31, 35, 38, 41 i 44–48; ugovor, odeljci 7–10. Izmena ugovora se upisuje tek posle potvrde korisnika, kao nova odluka.

## Fajlovi

Menja:

- `services/konfiguracija.py`, `services/priprema.py`, `services/prognoza.py`;
- `services/trening.py` i `services/verzije_modela.py` samo ako je neophodno za `info.json` (svaka izmena se obrazlaže u „Predaja“);
- testove faza 3, 5 i 6 (`tests/test_priprema.py`, `tests/test_prognoza.py`, `tests/test_app.py`), koje odluka 44 dozvoljava da se prilagode;
- u `tests/test_trening.py` (faza 4) samo očekivanje `konfiguracija_modela` u `test_info_po_ugovoru_bez_validacije`, uz dozvolu korisnika (pitanje 35);
- `docs/faze/ugovor.md` i `docs/plan-rada.md` (samo posle potvrde korisnika), ovaj fajl i `docs/faze/README.md`.

Pravi: `tests/test_dodatni_ulazi.py`.

`app.py` samo ako je neophodno. Testovi drugih faza (`test_trening.py`, `test_eksperimenti.py`, `test_odbrana.py` …) se ne menjaju bez dozvole korisnika. `Nikola/` se samo čita. `models/model_vN/` u korenu se ne dira.

## Zadaci

1. **Početno stanje:** `git status --porcelain` i SHA-256 svih fajlova u `models/` i `data/potrosnja.db`.
2. **Referentni snimak ulaza, pre izmene koda:** iz `Nikola/lab/ulazi.py`, `Spec` sa osnovnom konfiguracijom i šest dodatnih ulaza (redom iz cilja), nad kopijom `Nikola/data/potrosnja.db` otvorenom samo za čitanje, `skup(...)` za 1. 1. 2018 – 31. 5. 2021, 1. 6 – 31. 7. 2021 i 1. 1. 2018 – 30. 8. 2021. Uz to snimak prognoze `model_v3` (kopija baze i modela) za kriterijum 5.
3. **Izmena ugovora:** predlog za odeljke 7–10 kao otvoreno pitanje u planu; posle potvrde upis u ugovor i odluku u plan. Nezavisni izbori se pitaju jedan po jedan.
4. **Novi ulazi** u `services/priprema.py`, u `napravi_ulaze` (odluka 35 ostaje: jedino mesto gde se ulazi prave). Definicije i zamke:
   - **popunjena `temp`:** rupe popunjene linearnom interpolacijom unutar podataka; u treningu tako da ivica pročitanog prozora ne menja vrednost, u prognozi po odlukama 3 i 11, istim pravilima kao `temp` sata cilja;
   - novi ulazi ne smeju da izbace sate: broj primera i sati ocene isti su kao kod `model_v3`; ako prazna vrednost ipak može da ostane, pitanje korisniku;
   - potrošnja samo iz sati pre početka prognoze; `prosek_4_sedmice` izostavlja nepoznate sedmice, a `potrosnja_pre_14d` ide lancem zamena (kao `odseci` u `Nikola/lab/ulazi.py`).
5. **Konstante:** `KONFIGURACIJA_MODELA` sa dodatnim ulazima i novi `PODRAZUMEVANI_HIPERPARAMETRI` (odluka 44).
6. **Prognoza:** istorija potrošnje i `temp` za nove ulaze; verzije bez dodatnih ulaza rade kao do sada.
7. **Testovi:** prilagoditi testove faza 3, 5 i 6; nove testove u `tests/test_dodatni_ulazi.py`. Veštački podaci u brzim testovima imaju bar 4 sedmice i 72 h istorije pre prvog sata za koji se prave ulazi.
8. **Simulacija odbrane** (faza 8, odluka 17) sa novim podrazumevanim hiperparametrima u `simulacija/`.

## Kriterijumi prihvatanja

1. **Isti ulazi kao u istraživanju:** `skup_za_trening` za tri perioda iz zadatka 2 daje `X` i `y` jednake referentnom snimku (`assert_frame_equal`: isti sati, iste kolone istim redom, iste vrednosti).
2. **Isti rezultat treninga:** `treniraj` sa periodom 1. 1. 2018 – 31. 5. 2021, validacijom 1. 6 – 31. 7. 2021, `[256, 128]`, 50 epoha, batch 256, stopa 0,001, `relu`, `mape`, seed 42, `sacuvaj=False` daje MAPE validacije 2,7271 % i najbolju epohu 15 (red `M_S05_256_128_b256`, F0, seed 42 u `Nikola/rezultati/rezultati.csv`); seed 43: 2,7185 %, epoha 18; seed 44: 2,6921 %, epoha 29. Razlika se objašnjava, ništa se ne podešava da bi se poklopilo.
3. **Odluka 35:** za prošlu sedmicu bez rupa prognoza iz `pokreni_prognozu` jednaka je `predvidi` nad ulazima iz `skup_za_trening`, i za model sa novim ulazima.
4. **Bez curenja:** prognoza od `t0` je ista kada se iz baze obriše sva potrošnja od `t0` nadalje i kada se ne obriše (brzi test na veštačkim podacima i spori test na kopiji prave baze u `tmp_path`).
5. **Stare verzije rade:** prognoza sa `model_v3` posle izmene daje iste brojeve kao pre izmene, za istu sedmicu, na kopiji baze i kopiji modela.
6. **Simulacija odbrane** u `simulacija/`: `alati/pripremi_simulaciju.py` briše samo `simulacija/data` i `simulacija/exports`, postojeće verzije u `simulacija/models/` ostaju, novi model dobija sledeći slobodan broj; trening 1. 1. 2018 – 23. 8. 2021 bez validacije (očekivano 29.144 primera), uvoz `weather_sim.csv`, prognoza od 24. 8. 2021, popunjavanje obrasca. U istraživanju je ista simulacija sa seedom 42 dala 2,72 % (2,7195 %, MAE 79,8). Navode se MAPE, MAE, N i MAPE po danima; razlika od 2,72 % se objašnjava.
7. **Testovi:** `.venv\Scripts\python -m pytest` i `.venv\Scripts\python -m pytest -m spori` prolaze u celosti.
8. **Netaknuto:** SHA-256 svih fajlova u `models/` i `data/potrosnja.db` isti su kao na početku; `git diff --stat` pokazuje samo fajlove iz odeljka „Fajlovi“; potpisi ugovora koji nisu menjani uz potvrdu korisnika su isti.

## Van opsega

- **Trening `model_v4` u `models/` u korenu** radi korisnik kroz karticu „Trening“ (odluke 4, 15 i 44); uputstvo je u „Predaja“.
- Izmene izveštaja projekta (`docs/izvestaj/izvestaj.md`, `kontrolna-lista-odbrane.md`, `izvestaj.docx`); rade se posebno, kada `model_v4` postoji. Spisak izmena je u „Predaja“.
- `eksperimenti.py`, dropout (odluka 46), ansambl (odluka 47) i sve u `Nikola/`.
- Commit.

## Predaja

*(popunjava agent)*

**Urađeno (12. 12. 2026).** Novi ulazi su u `services/priprema.py`, prognoza ih dobija kroz istoriju, konstante su po odluci 44, a `info.json` beleži dodatne ulaze. Svih 8 kriterijuma prolazi; kriterijum 1 do greške zaokruživanja reda 1e-14 (ispod). Testovi: `pytest` 353 prošlo, `pytest -m spori` 22 prošlo. `models/` i `data/potrosnja.db` nisu dirani (SHA-256 isti kao na početku).

**Potvrđene izmene ugovora i odluke** (pitanja 32–35 u planu):

- **Odluka 49** (pitanje 32): ugovor, odeljci 7–10. `KONFIGURACIJA_MODELA['dodatni_ulazi']` sa šest imena, `DOZVOLJENI_DODATNI_ULAZI`, `PODRAZUMEVANI_HIPERPARAMETRI = ([256, 128], 18, 256, 0.001, 'relu', 'mape')`. Lista ulaza je 15 + dodatni redom, a bez ključa ostaje 15. Definicije i „popunjena `temp`“ su u odeljku 8, `info.json` u odeljku 9. `napravi_ulaze(..., istorija=None)` (odeljak 10) je jedina izmena potpisa.
- **Odluka 50** (pitanje 33): sat sa praznim dodatnim ulazom se u treningu preskače (razlog `bez_dodatnih`).
- **Odluka 51** (pitanje 34): ako je `temp` istorije (od `datum(početka) − 7 dana`) pre uvezenog meteo perioda za više od 6 h, prognoza se odbija.
- **Pitanje 35:** korisnik je dozvolio izmenu jednog očekivanja u `tests/test_trening.py` (faza 4).
- Ugovor: status „dopunjen odlukama 33–36, 39, 41 i 49–51“.

**Po fajlu:**

- `services/konfiguracija.py`: `DOZVOLJENI_DODATNI_ULAZI`, `dodatni_ulazi` u `KONFIGURACIJA_MODELA` i novi `PODRAZUMEVANI_HIPERPARAMETRI`.
- `services/priprema.py`:
  - `lista_ulaza` proverava dodatne ulaze (nedozvoljen ili ponovljen: `NevazeciZahtev`);
  - `napravi_ulaze` dobija `istorija` i iz nje računa dodatne ulaze. Formule su samo u `_dodatni_ulazi`, a poziva ga samo `priprema`;
  - `skup_za_trening` čita potrošnju 672 h unazad i celu kolonu `temp` od prvog meteo sata do kraja perioda, pa je interpolira (`_istorija_treninga`);
  - `_sati_za_trening` ima kolone dodatnih ulaza i razlog `bez_dodatnih`, a potpis mu je isti;
  - nove konstante `ISTORIJA_SATI = 672` i `DODATNI_IZ_TEMP`.
- `services/prognoza.py`:
  - `_istorija_prognoze` daje potrošnju samo pre početka prognoze (kasniji sati su NaN) i `temp` od `datum(početka) − 7 dana` do kraja horizonta. `temp` se popunjava istim kodom kao meteo ulazi (`_popunjen_meteo`, izdvojen iz `_meteo_ulazi` bez promene ponašanja);
  - odluka 51 je poruka „Prognoza nije pokrenuta: meteorološki podaci postoje tek od …, a model koristi i meteorološke podatke iz 7 dana prije prognoze; izaberite početni datum … ili kasniji.“;
  - verzija bez dodatnih ulaza ne čita istoriju i radi kao ranije.
- `services/trening.py`: jedina izmena je upis `dodatni_ulazi` u `info['konfiguracija_modela']`, samo kada ih konfiguracija ima. Bez nje prognoza ne bi znala ulaze `model_v4` (odluka 19), a `info.json` verzija bez dodatnih ulaza ostaje kao ranije. `services/verzije_modela.py` i `app.py` nisu menjani.
- Testovi:
  - `tests/test_priprema.py` (faza 3): očekivane liste dopunjene dodatnim ulazima. Testovi `napravi_ulaze` rade sa konfiguracijom bez dodatnih ulaza (`OSNOVNA`), a jedan test dobija istoriju iz baze. Provera curenja dozvoljava promenu i dva nova ulaza iz potrošnje posle T + 168 h. U testu skalera prag za konstantnu kolonu je `> 1e-9`: proseci veštačke `temp` su konstantni do greške zaokruživanja;
  - `tests/test_prognoza.py` (faza 5): popunjavanje 6 h pre perioda proverava `model_v2` (bez dodatnih ulaza), a neočišćeni meteo fajl počinje 23. 8. umesto 25. 8.;
  - `tests/test_trening.py` (faza 4, pitanje 35): u očekivanom rečniku je dodat `dodatni_ulazi`;
  - `tests/test_app.py` nije menjan i prolazi, jer očekivane vrednosti računa iz konstanti;
  - nov `tests/test_dodatni_ulazi.py` (23 brza i 3 spora testa). Veštačka baza ima 4 sedmice i 72 h istorije pre 1. 6. 2021, uz rupe od 30 h u potrošnji i u `temp`. Očekivane vrednosti računa sat po sat iz baze, nezavisno od `priprema`. Pokriva i odluke 50 i 51 i `info.json`.

**Kriterijumi:**

| # | Ishod |
|---|---|
| 1 | **Prolazi.** `skup_za_trening` prema snimku iz `Nikola/lab/ulazi.py` (`assert_frame_equal`): trening 27.139 × 21, validacija 1.453 × 21, finalni 29.312 × 21. Indeks, `y`, kolone i redosled su isti, a 18 kolona je isto bit po bit. `temp_sr_24h`, `temp_sr_72h` i `temp_dan_pre_7d` se razlikuju najviše 1,4·10⁻¹⁴ (relativno ~10⁻¹⁵), zbog redosleda sabiranja: istraživanje koristi `rolling().mean()` i `groupby().mean()`, a projekat računa svaki prozor posebno. Razlog je ispod, pod „Odstupanja“. |
| 2 | **Prolazi, tačno.** seed 42: MAPE 2,7271 %, epoha 15, MAE 75,98; seed 43: 2,7185 %, 18, 73,09; seed 44: 2,6921 %, 29, 73,68. N = 1.453 od 1.464, 27.139 primera, 21 ulaz. Sve je isto kao u `rezultati.csv` (MAE 75,976 / 73,093 / 73,677). |
| 3 | **Prolazi.** Brzi testovi `test_odluka_35_*` (za model sa dodatnim ulazima i bez njih, i za sedmicu čija istorija prolazi kroz rupu `temp`): ulazi iz prognoze su bit po bit `X` iz `skup_za_trening`, a prognoza je bit po bit `predvidi`. Spori test na kopiji prave baze daje isto za 24–30. 8. 2021. |
| 4 | **Prolazi.** Brzi test (veštački podaci) i spori test (kopija `data/potrosnja.db` u `tmp_path`, model sa dodatnim ulazima, početak 24. 8. 2021): posle brisanja potrošnje od `t0` ulazi i prognoza su bit po bit isti. |
| 5 | **Prolazi, bit po bit.** `model_v3` na kopiji baze i modela, pre i posle izmene: 24. 8. 2021 (7 dana, prva vrednost 2.679,945…), 8. 4. 2021 (7 dana, ista poruka o zameni od 14 dana) i 2. 8. 2021 (3 dana). Najveća razlika je 0,0. |
| 6 | **Prolazi.** Simulacija je ispod. |
| 7 | **Prolazi.** `.venv\Scripts\python -m pytest`: 353 prošlo (oko 2 min); `.venv\Scripts\python -m pytest -m spori`: 22 prošlo (oko 2,5 min). |
| 8 | **Prolazi.** SHA-256 svih fajlova u `models/` i `data/potrosnja.db` isti je kao na početku. `git diff --stat` pokazuje samo `services/konfiguracija.py`, `priprema.py`, `prognoza.py`, `trening.py` i `tests/test_priprema.py`, `test_prognoza.py`, `test_trening.py`; nov je `tests/test_dodatni_ulazi.py`. `.gitignore` i `README.md` su bili izmenjeni pre faze i nisu dirani. Od potpisa se menja samo `napravi_ulaze`, uz potvrdu (odluka 49). |

**Simulacija odbrane** (kroz `app.py` sa `streamlit.testing.v1.AppTest`, radni folder `simulacija/`; kroz pregledač nisam klikao):

0. `.venv\Scripts\python alati/pripremi_simulaciju.py`: obrisani su samo `simulacija/data` i `simulacija/exports`. `simulacija/models/model_v1` i `model_v2` su ostali, SHA-256 isti. Potrošnja: 1.322 fajla, 31.944 sata; meteo do 23. 8. 2021. 23:00; podrazumevani početak 24. 8. 2021.
1. Forma „Trening“ je bez izmena: 1. 1. 2018 – 23. 8. 2021, validacija prazna, 2 sloja `[256, 128]`, 18 epoha, batch 256, 0,001, `relu`, `mape`. Rezultat: „Trening uspješno izvršen“, **`model_v3`** simulacije, „v3 — 2018 — 23.8.2021“, **29.144 primera**, 21 ulaz, seed 42.
2. Uvoz `weather_sim.csv`: 168 sati (24. 8. 00:00 – 30. 8. 23:00), odbačeno 0, popunjeno 14, prazno 285.
3. Prognoza od podrazumevanog 24. 8. 2021, verzija `model_v3`, 7 dana: 168 sati, bez poruka.
4. Obrazac `Prezime_Ime_BrojIndeksa.csv`: 168 redova, `DateTime,Load`, u `simulacija/exports/`.
5. Uvoz stvarne potrošnje 24–30. 8. Kartica „Prikaz“ daje „Poređenje sa ostvarenom potrošnjom: MAPE 2,7 % (N = 168 od 168), MAE 79,8“.

- **Ishod:** MAPE **2,7195 %**, MAE **79,76**, N = 168 od 168. Nezavisno je preračunato iz popunjenog obrasca prema glavnoj bazi, otvorenoj samo za čitanje. Po danima, 24–30. 8: **1,34 / 2,46 / 3,19 / 2,06 / 4,31 / 4,66 / 1,02 %**.
- Brojevi su jednaki istraživanju (2,7195 %, MAE 79,8, isti brojevi po danima), pa razlike nema. Istraživanje je meteo horizonta uzimalo iz baze, a ovde je uvezen neočišćeni `weather_sim.csv` (jedan dupli i jedan nedostajući sat). Uvoz ih rešava kao i pri uvozu `weather_2021.csv` (prosek duplikata, interpolacija jednog sata), pa su ulazi isti. Ranije (`model_v3`, faza 8): 4,61 %. MAPE simulacije nije nezavisna ocena (odluka 17).

**Uputstvo za trening `model_v4`** (korisnik, odluke 4, 15 i 44):

1. `.venv\Scripts\streamlit run app.py`; radni folder je koren projekta (podrazumevano).
2. Kartica „Trening“: ne menjati ništa. Proveriti: period 1. 1. 2018 – 30. 8. 2021, validacija prazna, 2 skrivena sloja sa 256 i 128 neurona, 18 epoha, batch 256, stopa 0,001, `relu`, `mape`, zemlja `US`. Kliknuti „Trening“ (oko 20–30 s).
3. Očekivano: „Trening uspješno izvršen“ i „Nova verzija modela: v4 — 2018 — 30.8.2021 (folder models/model_v4)“.
4. Proveriti `models/model_v4/info.json`:
   - `verzija` je `model_v4`, `trening_od` 2018-01-01, `trening_do` 2021-08-30;
   - `hiperparametri`: `[256, 128]`, 18 epoha, 256, 0,001, `relu`, `mape`; `seed` 42;
   - `konfiguracija_modela.dodatni_ulazi` ima šest imena, a `ulazi` **21 ime**;
   - `broj_primera_treninga` **29.312**; `najbolja_epoha` i `metrike_validacije` su `null`.
5. Referenca: isti postupak u kopiji korena (scratchpad) dao je bit po bit iste težine i skaler kao `Nikola/modeli/kandidat_K2_K1d_K1b_K4c_256_128` (delilac 2.442,59). Prognoza od 24. 8. 2021 počinje sa 2.566,72. `model_v4` bi trebalo da daje isto; ako ne daje, uzrok je verovatno drugačija verzija biblioteka ili drugi računar (odluka 4).
6. `model_v1`–`model_v3` ostaju; proveriti da prognoza sa `model_v3` i dalje radi (ručna provera). Na odbrani u kartici „Prognoza“ izabrati **v4** (podrazumevano je najnovija).

**Šta treba promeniti u izveštaju projekta** (posebno, kada `model_v4` postoji):

- finalni model je `model_v4` (broj verzije u sažetku, odeljku 5 i u prvom redu kontrolne liste); hiperparametri `[256, 128]`, 18 epoha (medijana 15, 18 i 29), 21 ulaz sa definicijama šest novih (odluka 44, ugovor odeljak 8);
- **test više nije nezavisna ocena novog modela** (odluka 44): nezavisna ocena ostaje 5,33 % za `model_v3`, a 2,64 % za novi model je dopunska ocena (avgust je pogledan pre izmene). Uz to navesti validaciju (2,71 prema 5,41 %) i foldove F1–F3 iz `Nikola/IZVESTAJ.md`;
- simulacija odbrane: 2,72 % (MAE 79,8, po danima gore), uz napomenu da nije nezavisna ocena;
- **rizik za Labor Day** 6. 9. 2021 (odluka 45);
- **ansambl** kao moguće poboljšanje (odluka 47) i dropout koji nije proban (odluka 46);
- **pretpostavka o izmerenim meteo podacima** (odluka 48): brojevi važe pod tim uslovom;
- odluka 42 je preinačena; ulazi iz prethodnih dana se sada koriste (odeljak o ulazima i „moguća poboljšanja“);
- kontrolna lista: izabrati `v4`; nova poruka odluke 51 se na odbrani ne javlja (baza ima meteo od 2018).

**Odstupanja i otvoreni problemi:**

- **Kriterijum 1 nije bit po bit u tri kolone** (najviše 1,4·10⁻¹⁴). Projekat svaki prozor proseka (24 h, 72 h i ceo dan) računa posebno (`_prosek_unazad`), pa rezultat ne zavisi od toga odakle serija počinje. Zato su ulazi treninga i prognoze za isti sat isti bit po bit (kriterijum 3). Istraživanje koristi `rolling().mean()`, čiji rezultat zavisi od celog prethodnog niza. Uz to `groupby().mean()` daje drugi poslednji bit kada drugi dani imaju prazne vrednosti; to je nađeno testom (prognoza prema treningu) i ispravljeno pre predaje. Na trening ova razlika ne utiče (kriterijum 2 je tačan, a i finalni model je isti kao kandidat).
- `prognoza.py` i dalje koristi privatne funkcije faze 3 (`priprema._dodatni`, `ISTORIJA_SATI`, `DODATNI_IZ_TEMP` i ranije `_pomeri`, `_potrosnja_po_satu` …), kao što je provera faze 5 već navela.
- Poruke o popunjenim meteo satima (`poruke`) i dalje broje samo sate horizonta. Popunjavanje `temp` istorije se ne prijavljuje, jer su ti sati u prošlosti i popunjavaju se po istom pravilu.
- `eksperimenti.py` koristi svoju osnovnu konfiguraciju bez dodatnih ulaza (`osnovna_konfiguracija()`), pa ga izmena ne dira (testovi faze 7 prolaze); ponovljeni eksperimenti faze 7 daju iste brojeve.
- `simulacija/` sada sadrži novu bazu i izvoz ove simulacije i novi `simulacija/models/model_v3`. Raniji `model_v1` (faza 8) i `model_v2` su ostali.
- `Nikola/lab/` uvozi `services/`. Njegov `Spec.konfiguracija()` pravi konfiguraciju bez `dodatni_ulazi`, a pomoćne funkcije koje koristi (`_potrosnja_po_satu`, `_meteo_po_satu`, `_sati_perioda`, `_maska_izuzetih`) nisu menjane, pa bi njegovi skupovi trebalo da ostanu isti. Ništa u `Nikola/` nije pokretano osim uvoza `ulazi.py` za snimak (bez pisanja).
- **Kako je napravljen referentni snimak** (zadatak 2, pre izmene koda): skript `snimak_ulaza.py` u scratchpadu, pokrenut iz korena projekta. Dodaje `Nikola/lab` u `sys.path` (bez `.pyc`), otvara `Nikola/data/potrosnja.db` sa `mode=ro` (SHA-256 isti kao `data/potrosnja.db`) i koristi `ulazi.zameni(OSNOVNA_SPEC, dodatni=(šest imena))`, `ucitaj_podatke` i `skup(...)` za tri perioda; `X` i `y` su sačuvani u pickle. Snimak prognoze `model_v3` pre izmene (`snimak_v3.py`) je napravljen na kopiji baze i modela.

**Trening `model_v4` (12. 12. 2026, posle nezavisne provere, na zahtev korisnika).** Ovo je bilo van opsega faze, a uradio sam ga kada je korisnik to zatražio.

- Trening je rađen kroz karticu „Trening“ u `app.py` (`streamlit.testing.v1.AppTest`; kroz pregledač nisam klikao), radni folder = koren. Pre klika je provereno da forma ima tačno podrazumevane vrednosti i ništa nije menjano: 1. 1. 2018 – 30. 8. 2021, validacija prazna, `[256, 128]`, 18 epoha, batch 256, 0,001, `relu`, `mape`, `US`.
- Ishod: „Trening uspješno izvršen“, **`model_v4`**, „v4 — 2018 — 30.8.2021“. `info.json`: 21 ulaz, `dodatni_ulazi` sa šest imena, seed 42, **29.312 primera**, `najbolja_epoha` i `metrike_validacije` `null`, `vreme_treninga` 2026-12-12 19:05:02; biblioteke: tensorflow 2.22.0, keras 3.16.0, scikit-learn 1.9.1, holidays 0.110.
- Težine i skaler (delilac 2.442,59) su bit po bit isti kao `Nikola/modeli/kandidat_K2_K1d_K1b_K4c_256_128`.
- `lista_verzija` daje v4 prvu. Provereno u kopiji korena (prognoza piše u bazu):
  - prognoza 24–30. 8. 2021 sa `model_v4` ima 168 sati i počinje sa 2.566,72;
  - `model_v3` i dalje daje 2.679,945…;
  - prognoza od 31. 8. bez `weather_test.csv` se odbija porukom o kraju meteo podataka;
  - `podrazumevani_pocetak` je 31. 8. 2021.
- **Netaknuto:** SHA-256 svih fajlova `model_v1`–`model_v3` i `data/potrosnja.db` isti je kao na početku faze; u `models/` su novi samo `model_v4/info.json`, `model.keras` i `scaler.joblib`. `exports/` u korenu nije menjan.
- **Verzija finalnog modela za odbranu: `model_v4`.** Treba je upisati u izveštaj i kontrolnu listu (spisak izmena je gore).

## Provera

*(popunjava agent nezavisne provere u novoj sesiji, odluka 22; ne menja kod ni testove)*

**Provereno 12. 12. 2026.** Kod i testovi nisu menjani. Pomoćni skriptovi i kopije su samo u scratchpadu sesije. Baza projekta je otvarana samo za čitanje (`mode=ro`) ili kao kopija.

| # | Kako je provereno | Ishod |
|---|---|---|
| 1 | Sopstveni referentni snimak: `Nikola/lab/ulazi.py` (`zameni(OSNOVNA_SPEC, dodatni=šest imena)`, `ucitaj_podatke`, `skup`) nad kodom iz poslednjeg commita (`git archive HEAD services data_access`, ispred u `sys.path`), na kopiji `Nikola/data/potrosnja.db` (SHA-256 isti kao `data/potrosnja.db`), otvorenoj sa `mode=ro`. Zatim `skup_za_trening` iz izmenjenog koda, sa `KONFIGURACIJA_MODELA`, za tri perioda; poređenje sa `assert_frame_equal` i dodatno sa `rtol = atol = 1e-12`. | **Prolazi.** 27.139 × 21, 1.453 × 21 i 29.312 × 21. Indeks, kolone, redosled i `y` su isti bit po bit, a 18 od 21 kolone takođe. `temp_sr_24h`, `temp_sr_72h` i `temp_dan_pre_7d` se razlikuju najviše 1,4·10⁻¹⁴ (redosled sabiranja, kao u „Predaja“). Nijedan NaN. |
| 2 | `treniraj(…, 1. 1. 2018 – 31. 5. 2021, validacija 1. 6 – 31. 7. 2021, [256, 128], 50, 256, 0,001, relu, mape, sacuvaj=False)` za seedove 42, 43 i 44, na kopiji baze (`mode=ro`). Poređenje sa redovima `M_S05_256_128_b256`, F0 u `Nikola/rezultati/rezultati.csv`. | **Prolazi, tačno.** 42: 2,7271 %, epoha 15, MAE 75,976; 43: 2,7185 %, 18, 73,093; 44: 2,6921 %, 29, 73,677. N = 1.453 od 1.464, 27.139 primera, 21 ulaz. Sve je isto kao u `rezultati.csv`; nikakav folder modela nije napravljen. |
| 3 | Testovi `test_odluka_35_*` (brzi, za model sa dodatnim ulazima i bez njih i za istoriju kroz rupu `temp`) i spori test. Sopstvena provera na kopiji prave baze: model sa dodatnim ulazima ([32, 16], 3 epohe, 1. 6. 2020 – 31. 7. 2021). Za sedmice 2–8. 8. i 24–30. 8. 2021 `_ulazi_prognoze` je `DataFrame.equals` sa `skup_za_trening`, a `pokreni_prognozu` je `np.array_equal` sa `predvidi`. | **Prolazi.** Obe sedmice su bit po bit iste. Sedmica 15–21. 4. 2021 ima meteo rupu (156 od 168 sati u treningu), pa nije sedmica bez rupa i nije poređena. |
| 4 | Brzi `test_bez_curenja_obrisana_potrosnja_od_pocetka` i spori test (24. 8. 2021). Sopstveno, na kopijama prave baze sa istim modelom: `t0` = 14. 7. 2021 (sreda), 9. 8. 2021 i 15. 4. 2021 (istorija prolazi kroz rupu 1–7. 4). Ulazi i prognoza pre i posle `DELETE FROM potrosnja WHERE vreme >= t0`. | **Prolazi.** Za sva tri `t0` ulazi i prognoza su bit po bit isti, a poruke su iste. Obrisano je 1.152, 528 i 3.312 sati. |
| 5 | `model_v3` na dve kopije baze i modela. „Pre“ je kod iz poslednjeg commita (`git archive`), „posle“ je trenutni kod. Početci: 24. 8. 2021 (7 dana), 8. 4. 2021 (7), 2. 8. 2021 (3), a uz to 3. 6. 2020 (7) i 1. 1. 2019 (7). | **Prolazi, bit po bit.** Najveća razlika je 0,0 za svih pet početaka, a poruke su iste (zamena od 14 dana za 8. 4.; popunjeno 14 meteo sati za 1. 1. 2019). Prva vrednost za 24. 8. 2021 je 2.679,945…, kao u „Predaja“. |
| 6 | (a) Postojeći rezultat: `simulacija/models/model_v3/info.json`, popunjeni obrazac i baza simulacije. MAPE, MAE i MAPE po danima izračunati nezavisno, iz obrasca prema glavnoj bazi (`mode=ro`). (b) Cela simulacija ponovljena u scratchpadu: kopija `simulacija/models` (v1–v3) i lažni fajlovi u `data/` i `exports/`, pa `alati/pripremi_simulaciju.py --cilj <scratch>`. Zatim `treniraj` sa `PODRAZUMEVANI_HIPERPARAMETRI` (1. 1. 2018 – 23. 8. 2021), `uvezi_meteo(weather_sim.csv)`, `pokreni_prognozu` od `podrazumevani_pocetak` i `popuni_obrazac`, kroz servise (ne kroz `app.py`). | **Prolazi.** (a) `[256, 128]`, 18 epoha, batch 256, 0,001, `relu`, `mape`, seed 42, **29.144 primera**, 21 ulaz. Obrazac ima 168 redova `DateTime,Load`, bez praznih, i jednak je prognozi u bazi simulacije. **MAPE 2,7195 %, MAE 79,76, N = 168 od 168**; po danima 24–30. 8: 1,34 / 2,46 / 3,19 / 2,06 / 4,31 / 4,66 / 1,02 %. Dnevnik: `weather_sim.csv` 168 uvezeno, 0 odbačeno, 14 popunjeno, 285 praznih. (b) Priprema je obrisala samo `data/` i `exports/`; SHA-256 modela v1–v3 je isti, a novi model je dobio sledeći slobodan broj (`model_v4` u kopiji). Podrazumevani početak je 24. 8. 2021, prognoza ima 168 sati bez poruka, a **obrazac je bit po bit isti kao `simulacija/exports/Prezime_Ime_BrojIndeksa.csv`**. Razlike prema istraživanju (2,7195 %) nema. |
| 7 | `.venv\Scripts\python -m pytest` i `.venv\Scripts\python -m pytest -m spori`. | **Prolazi.** Brzi: 353 prošlo (3 min 13 s); spori: 22 prošlo (2 min 18 s). |
| 8 | SHA-256 svih fajlova u `models/` i `data/potrosnja.db` na početku i na kraju provere; vreme izmene tih fajlova je pre 12. 12. 2026 (najkasnije 11. 12. 14:48). `git status` i `git diff --stat`. `inspect.signature` svih javnih funkcija i metoda servisa, u kodu iz commita i u trenutnom. | **Prolazi.** SHA-256 je isti, a fajlovi nisu menjani tokom faze. `git diff --stat`: `services/konfiguracija.py`, `priprema.py`, `prognoza.py`, `trening.py`, `tests/test_priprema.py`, `test_prognoza.py`, `test_trening.py` (samo očekivanje iz pitanja 35); nov je `tests/test_dodatni_ulazi.py`. `.gitignore` i `README.md` su izmenjeni 11. 12, pre faze. `app.py`, `eksperimenti.py`, `data_access/`, `alati/`, `services/verzije_modela.py` i testovi faza 6–8 nisu menjani. Od 41 potpisa promenio se samo `priprema.napravi_ulaze` (neobavezan `istorija=None` na kraju, odluka 49). |

**Primećeni problemi i napomene** (nijedan ne obara kriterijum):

- **`docs/` nije u gitu**, pa se izmene ugovora i plana ne vide u `git diff`. Ugovor je pročitan: odeljci 7–10 i status odgovaraju odlukama 49–51, a ostali potpisi u odeljku 10 su isti kao u kodu iz commita. Raniji tekst ugovora nije moguće uporediti red po red.
- **Kriterijum 1 je ispunjen sa `assert_frame_equal`, ali ne bit po bit** u tri kolone (≤ 1,4·10⁻¹⁴). Obrazloženje u „Predaja“ stoji: projekat računa svaki prozor posebno, pa su ulazi treninga i prognoze isti bit po bit (kriterijum 3). Na trening razlika ne utiče (kriterijum 2 je tačan).
- `services/konfiguracija.py`, `trening.py` i `tests/test_trening.py` imaju vreme izmene 18:48, minut posle treninga modela simulacije (18:47). Ponovljena simulacija trenutnim kodom daje bit po bit isti obrazac, pa to ne utiče na rezultat.
- Simulacija u „Predaja“ je rađena kroz `AppTest`, a ova provera kroz servise. Prolazak kroz pregledač ostaje za ručnu proveru.
- Spori testovi u `tests/test_dodatni_ulazi.py` rade nad kopijom `data/potrosnja.db` i `models/model_v3`, a ne nad `Training/` (ugovor, odeljak 12). Preskaču se ako tih fajlova nema, pa na drugom računaru mogu biti preskočeni bez upozorenja.
- U `tests/test_priprema.py` je prag za konstantnu kolonu u testu skalera labaviji (`> 1e-9` umesto `> 0`). Obrazloženje (veštački proseci `temp` su konstantni do greške zaokruživanja) je tačno, a faza 10 sme da menja testove faze 3.
- Već poznato („Predaja“ faza 5 i 10): `prognoza.py` koristi privatne funkcije i konstante iz `priprema` (`_dodatni`, `ISTORIJA_SATI`, `DODATNI_IZ_TEMP`, `_potrosnja_po_satu` …).

## Ručna provera

*(korisnik lično; posle nje korisnik pravi commit faze)*

- [ ] Kartica „Trening“ predlaže `[256, 128]`, 18 epoha i batch 256.
- [ ] Simulacija: u kartici „Prikaz“ grafik prognoze i stvarne potrošnje za 24–30. 8. 2021, sa MAPE-om.
- [ ] Prognoza sa `model_v3` u aplikaciji i dalje radi.
