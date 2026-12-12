# Faza 9 — Izveštaj i završna provera

## Cilj

Napisati kratak izveštaj koji se predaje uz projekat, istrenirati finalni model i proveriti ceo tok pre odbrane.

## Preduslovi

- Faze 7 i 8 su završene, a korisnik je doneo odluke iz „Predaja“ faze 7.

## Odluke koje važe

Sve odluke; posebno 1, 2, 3, 4 (finalni model), 6, 10, 14, 16, 18, 31, 32; faza 8 plana.

## Fajlovi

Pravi: `docs/izvestaj/izvestaj.md` (i izvoz u format koji korisnik zatraži), `docs/izvestaj/kontrolna-lista-odbrane.md`.

Ne menja kod. Greške pronađene u završnoj proveri se upisuju u „Predaja“ i ispravljaju u fazi kojoj pripadaju.

## Zadaci

1. **Finalni model (odluka 4)** kroz karticu „Trening“, u radnom folderu = koren projekta: isti početak i hiperparametri kao pobednička kombinacija, kraj 30. 8. 2021, bez validacije, broj epoha = medijana najboljih epoha, seed `SEED`. **Zapisati broj verzije finalnog modela** (faza 8 plana) u izveštaj i kontrolnu listu.
2. **Završna provera celog toka** u čistom radnom folderu (npr. privremeni folder): uvoz → baza → trening → čuvanje modela → uvoz novih meteo podataka → prognoza → prikaz i izvoz → popunjavanje obrasca. Ishod svakog koraka u „Predaja“.
3. **Izveštaj** (kratak, ekavski, bez pominjanja alata kojima je pisan):
   - podaci i region (odluka 1, sa dokazima);
   - pronađeni problemi u podacima i način obrade (odeljak „Nalazi“, odluke 2, 3, 10, brojevi iz dnevnika uvoza i iz faze 1); veštački sati promene sata;
   - ulazne promenljive i zašto (odluke 14, 16, „Posledice za odbranu“), praznici sa izmerenim odnosima;
   - podela podataka, korona-period, eksperimenti i rezultati (faza 7), uključujući sva tri pokretanja, najbolje epohe i medijanu;
   - model i parametri finalnog treninga, seed, broj verzije;
   - rezultat na testu i simulaciji odbrane (uz napomenu da simulacija nije nezavisna ocena), uporedo sa naivnom prognozom „isti sat pre 7 dana“ (odluka 31);
   - arhitektura aplikacije (slojevi) i šema baze.
4. **Kontrolna lista za odbranu:** koraci na dan odbrane (radni folder, uvoz `weather_test.csv`, izbor verzije finalnog modela, prognoza od 31. 8. 2021. za 7 dana, popunjavanje obrasca, naziv fajla `Prezime_Ime_BrojIndeksa.csv`, provera 168 redova) i šta raditi ako profesor pokrene trening (odluka 18).

## Kriterijumi prihvatanja

- Svaki broj u izveštaju ima izvor (izveštaj profilisanja, dnevnik uvoza, `eksperimenti.csv`, `info.json`).
- Finalni model postoji u `models/`, a njegova verzija je zapisana.
- Završna provera prolazi bez ručnih izmena podataka ili koda.

## Van opsega

Nove funkcionalnosti.

## Predaja

*(popunjava agent)*

**Urađeno (11. 12. 2026).** Finalni model je istreniran, završna provera celog toka je prošla, a napisani su `docs/izvestaj/izvestaj.md` i `docs/izvestaj/kontrolna-lista-odbrane.md`. Kod, testovi, plan i ugovor nisu menjani. Izvoz izveštaja u drugi format nije rađen jer ga korisnik još nije zatražio; izveštaj je Markdown.

- **Verzija finalnog modela: `model_v3`**, opis „v3 — 2018 — 30.8.2021“. Zapisana je u izveštaju (sažetak i odeljak 5) i u kontrolnoj listi (prvi red).
  - Trening kroz karticu „Trening“ u `app.py`, radni folder = koren. Pokrenut je kroz `streamlit.testing.v1.AppTest`, sa istim kontrolama kao u pregledaču; kroz pregledač nisam klikao.
  - Pre klika je provereno da forma ima tačno podrazumevane vrednosti iz odluka 4 i 41, i ništa u njoj nije menjano: period 1. 1. 2018 – 30. 8. 2021, validacija prazna, slojevi [128, 64], 24 epohe, batch 256, stopa 0,001, `relu`, `mape`, zemlja `US`.
  - Ishod: „Trening uspješno izvršen“, 10 s. `info.json`: `trening_od` 2018-01-01, `trening_do` 2021-08-30, izuzet 15. 3 – 31. 5. 2020, `seed` 42, `broj_primera_treninga` **29.312**, `najbolja_epoha` i `metrike_validacije` null, `vreme_treninga` 2026-12-11 14:48:48. Delilac u `scaler.joblib` je 2.442,6.
  - Broj primera je proveren i nezavisno, kroz `priprema.skup_za_trening` nad korenskom bazom otvorenom samo za čitanje. Od 32.112 sati izuzeto je 1.872 sata korona-perioda, a od preostalih 30.240 preskočeno je 928: 284 bez cilja, 452 bez pomaka, 192 bez meteo ulaza.
  - `model_v1` i `model_v2` su ostali isti (sha256 svih fajlova pre i posle), a `data/potrosnja.db` nije menjana (sha256).
  - Provera `model_v3` u **kopiji** korenskog radnog foldera (scratchpad, ne koren):
    - `lista_verzija` ga daje prvog;
    - `podrazumevani_pocetak` je 31. 8. 2021;
    - prognoza od 31. 8. bez `weather_test.csv` daje „Prognoza nije pokrenuta: meteorološki podaci postoje do 30. 8. 2021. 23:00, izaberite raniji početni datum ili uvezite meteorološke podatke za period prognoze.“;
    - prognoza 24–30. 8. radi (MAPE 3,3 %, ali to je unutar perioda treninga i nije ocena).
- **Ishod završne provere: prolazi, bez ručnih izmena podataka ili koda.** Radni folder je bio nov, prazan folder u scratchpadu. Ulazni fajlovi su samo kopije i isečci sirovih fajlova iz `Training/`, bez čišćenja: potrošnja do 23. 8. 2021 (1.322 fajla), `weather_2018`–`2020` celi i `weather_2021` do poslednjeg reda pre `08-24-21`. „Novi“ meteo su originalni redovi `weather_2021.csv` od `08-24-21` do kraja (168 redova). Obrazac ima 168 redova `YYYY-MM-DD HH:MM:SS,`. Ceo tok je prošao kroz `app.py` (`AppTest`), bez ijedne greške ili izuzetka u interfejsu:
  1. **Uvoz potrošnje** (kartica „Uvoz“, „Folder“): 1.322 fajla, 31.944 sata, odbačeno 730 tačaka, popunjeno 24 i prazno 284 sata (10 s).
  2. **Uvoz meteo podataka → baza:** 4 fajla. Brojevi `weather_2018`–`2020` su isti kao u korenskom dnevniku (npr. 2018: odbačeno 20, popunjeno 502, prazno 24.085); `weather_2021` do 23. 8: 5.640 sati, odbačeno 10, popunjeno 234, prazno 8.929. „Podaci u bazi“: oba izvora od 1. 1. 2018. 00:00 do 23. 8. 2021. 23:00.
  3. **Trening → čuvanje modela:** podrazumevani period 1. 1. 2018 – 23. 8. 2021, podrazumevani hiperparametri → „Trening uspješno izvršen“, `v1 — 2018 — 23.8.2021`; `models/model_v1/` ima `info.json`, `model.keras` i `scaler.joblib` (10 s).
  4. **Uvoz novih meteo podataka:** 168 sati, 24. 8. 00:00 – 30. 8. 23:00, odbačeno 0, popunjeno 14 ćelija (sat 28. 8. 11:00 koji nedostaje), prazno 285, napomena o tri preskočene kolone.
  5. **Prognoza:** podrazumevani početak 24. 8. 2021 i podrazumevana verzija `model_v1`; 168 sati, bez poruka. Automatski izvoz u `exports/`: BOM, zaglavlje `Datum i vrijeme,Prognozirano opterećenje`, 168 redova, vreme `2021-08-24 00:00`, decimalna tačka. Prva vrednost `2738.242854748003` je ista kao u simulaciji faze 8 (ponovljivost).
  6. **Prikaz i izvoz:** „Prikazano 168 od 168 sati.“, dugmad „Preuzmi CSV“ i „Izvezi CSV“.
  7. **Popunjavanje obrasca:** `exports/Prezime_Ime_BrojIndeksa.csv`, zaglavlje `DateTime,Load`, 168 redova, `DateTime` isti kao u obrascu, nijedna prazna `Load`, decimalna tačka, svaka vrednost jednaka prognozi.
  8. **Poređenje sa ostvarenim:** posle uvoza 7 fajlova stvarne potrošnje (24–30. 8) kartica „Prikaz“ daje „Poređenje sa ostvarenom potrošnjom: MAPE 4,6 % (N = 168 od 168), MAE 136,1“, isto kao faza 8.
- **Brojevi za izveštaj koji nisu ranije zapisani:** naivna prognoza za sedmicu simulacije 24–30. 8. 2021 je **MAPE 8,79 %, MAE 271,4** (N = 168; iz tabele `potrosnja` korenske baze, pomak 168 h). Vrednosti po seedu za spojene kombinacije izveštaj uzima direktno iz `eksperimenti.csv`.
- **Testovi:** `pytest` 330 prošlo, i pre i posle finalnog treninga (157 s); `pytest -m spori` 19 prošlo (189 s, posle treninga).
- **Otvoreni problemi** (nijedan ne sprečava odbranu; kod nije menjan):
  - **Sličan opis `model_v2` i `model_v3`.** Oba imaju period „2018 — 30.8.2021“; razlikuju se samo po „v2“/„v3“. `model_v2` je probni trening sa početnim hiperparametrima i 23.885 primera (pre uvoza meteo podataka za 2021). Kontrolna lista to naglašava. Ako korisnik želi, `model_v2` se može ručno premestiti van `models/` (agent ne briše `models/model_vN/`).
  - **Posle treninga na odbrani** lista verzija podrazumevano bira najnoviju, a obrazac se popunjava najnovijom prognozom bez obzira na model. To je ponašanje iz odluka 5 i 18, a kontrolna lista opisuje šta raditi (izabrati v3, ponovo pokrenuti prognozu pa popuniti obrazac).
  - **Dnevnik korenske baze** ima tri uvoza celog `Load Data` (10. 12. u 18:36 i 18:40 i 11. 12. u 14:12; 3 × 1.329 redova), pa su zbirovi potrošnje po vrsti trostruki (96.336 sati, 2.211 tačaka). Zbog upisa zamenom stanje u bazi je ispravno (32.112 redova, 284 NULL). Svaki uvoz daje iste brojeve (32.112 / 737 / 24 / 284), a izveštaj navodi brojeve jednog uvoza.
  - Iz provere faze 8 ostaje otvoreno: ako stvarni `forecast_template.csv` piše `DateTime` u navodnicima i kada ne mora, izlaz ih ne zadržava (vrednost ista, bajtovi ne). Format stvarnog obrasca nije poznat.
  - U `exports/` korena ostaje stari izvoz probne prognoze od 10. 12. (`prognoza_2020-12-07_7d_…csv`); ne smeta.

## Provera

*(popunjava agent nezavisne provere u novoj sesiji, odluka 22; ne menja kod ni testove)*

*Provereno 11. 12. 2026. Sve provere sopstvenim skriptovima van projekta. Korenska baza je otvarana samo za čitanje. Trening i prognoza rađeni su samo u novom folderu i u kopiji korena. sha256 korenskih `data/`, `models/` i `exports/` isti je pre i posle svake provere.*

| Kriterijum | Kako je provereno | Ishod |
|---|---|---|
| Svaki broj u izveštaju ima izvor | Brojevi izveštaja i kontrolne liste preračunati su iz izvora, ne prepisani iz „Predaja“. **[P]:** odeljci 1.1–6.4 profilisanja: 386.249 redova, 6.029 i 116 (80 + 36) oznaka, 410 / 48 / 132 / 147 / 737 tačaka, 18 sati, 308 sati u 18 rupa, dani promene sata (286–296 redova na EU datume), korona (−18,9 / −20,6 %, 1,37 → 1,16–1,18), meteo duplikati i rupe, šifre, popunjenost, odnosi svih praznika (6.1–6.4). **[D]:** dnevnik korenske baze. Potrošnja daje 32.112 / 737 / 24 / 284 po uvozu, a meteo zbir 32.112 / 77 / 1.482 / 62.247. **[B]:** baza ima 32.112 redova, 284 NULL i 0 NULL za 24–30. 8. Naivna prognoza za 24–30. 8: MAPE 8,79 %, MAE 271,4, a za test 11,76 % i 16,40 / 15,87 / 8,31 / 7,56 / 7,87 % po prozorima. Labor Day je označen 3 puta (2018–2020), a 6. 9. 2021 ima `praznik` = 1. U junu, julu i avgustu 2021 i u sedmici odbrane nema polupraznika. **[E]:** iz `eksperimenti.csv` sam izračunao proseke, seedove, najbolje epohe i medijane svih navedenih kombinacija. Ima 35 kombinacija i 105 treninga. Test je 5,33 % (5,34 / 4,61 / 6,05), MAE 149,0, std 0,72 prema 0,10. Sve kombinacije su bolje od naivne u svakom prozoru validacije. Naivnih 17,07 % računato je nad 1.453 sata modela (`eksperimenti.md`). **[M]:** `info.json` i `scaler.joblib` (delilac 2.442,59). **[S]:** sopstvena završna provera daje MAPE 4,61 %, MAE 136,1 i po danima 5,49 … 6,45 %. **[V]:** 69,6 % sati, +61,2 (nad 1.453 sata sa prognozom), 14. 6: +15,8 %. Šema iz odeljka 7 ista je kao `pragma table_info` korenske baze. | prolazi (dve sitne nepreciznosti, ispod) |
| Finalni model postoji u `models/`, verzija zapisana | `models/model_v3/` ima `model.keras`, `scaler.joblib` i `info.json`. Period je 1. 1. 2018 – 30. 8. 2021, korona izuzeta, bez validacije. Hiperparametri su [128, 64], 24 epohe, batch 256, 0,001, `relu`, `mape`, `uvindex` i `polupraznik`, `US`, seed 42, 29.312 primera, kao u odlukama 4 i 41. Broj primera i razloge preskakanja (284 / 452 / 192 od 30.240) sam sam prebrojao direktno iz tabela, a `skup_za_trening` daje isto. **U kopiji korena** forma „Trening“ ima tačno te podrazumevane vrednosti, a klik na „Trening“ daje `model_v4` sa **bit po bit istim težinama** i skalerom kao `model_v3` (7 s). `model_v3` je dakle napravljen upravo tim postupkom. U kopiji `lista_verzija` daje v3 prvog, a `podrazumevani_pocetak` je 31. 8. 2021. Prognoza od 31. 8. odbija se porukom iz kontrolne liste, a v3 za 24–30. 8. daje 3,31 %. `model_v1` i `model_v2` imaju vreme izmene od 10. 12. Verzija je zapisana u izveštaju (sažetak, odeljak 5) i u prvom redu kontrolne liste. | prolazi |
| Završna provera prolazi bez ručnih izmena podataka ili koda | Sopstvenim skriptom, nezavisno od `alati/pripremi_simulaciju.py`, u novom praznom folderu, kroz `app.py` (`AppTest`). Ulazi su kopije sirovih fajlova: potrošnja do 23. 8, meteo 2018–2020 ceo, a 2021 do reda `08-24-21`. Novi meteo su originalnih 168 redova, a obrazac ima 168 redova. Tok: uvoz 1.322 fajla (31.944 / 730 / 24 / 284) → uvoz 4 meteo fajla (do 23. 8. 23:00) → trening sa podrazumevanim vrednostima formi (1. 1. 2018 – 23. 8. 2021, validacija prazna) → „Trening uspješno izvršen“, `model_v1` sa tri fajla → uvoz novih meteo podataka (24. 8. 00:00 – 30. 8. 23:00, 0 / 14 / 285) → prognoza sa podrazumevanim početkom 24. 8 i v1: 168 sati, izvoz sa BOM-om i kolonama `Datum i vrijeme`, `Prognozirano opterećenje` → „Prikazano 168 od 168 sati.“, „Preuzmi CSV“, „Izvezi CSV“ → obrazac `Prezime_Ime_BrojIndeksa.csv`: `DateTime,Load`, 168 redova, `DateTime` isti kao u obrascu, bez praznih, decimalna tačka, jednako prognozi → posle uvoza stvarne potrošnje: „MAPE 4,6 % (N = 168 od 168), MAE 136,1“. Nijedan izuzetak ni greška u interfejsu. Prva prognoza je `2738.242854748003`, ista kao u „Predaja“ i u fazi 8. | prolazi |
| Zadaci 3 i 4 (sadržaj izveštaja i kontrolne liste) | Izveštaj pokriva svih 7 tačaka zadatka 3, sa naivnom prognozom (odluka 31) i napomenom da simulacija nije nezavisna ocena. Kontrolna lista pokriva sve stavke zadatka 4 i odluku 18. Natpisi i poruke iz kontrolne liste postoje doslovno u `app.py` i `services/`. Nema pominjanja alata kojima je pisano. Tekst je ekavski; jedino ijekavsko je kolona `Datum i vrijeme`, koja je doslovni naziv iz aplikacije. | prolazi |

- Svi testovi (`pytest` i `pytest -m spori`): `pytest` **330 passed** (130 s), `pytest -m spori` **19 passed** (104 s).
- Potpisi iz ugovora nepromenjeni, menjani samo fajlovi faze (`git diff --stat`): `git diff --stat HEAD` (commit faze 8) je prazan i nijedan praćeni fajl nije menjan, pa su potpisi isti. `docs/` nije u gitu. Po vremenu izmene, `ugovor.md` (10. 12) i `plan-rada.md` (14:35, pre commita faze 8) nisu menjani u ovoj fazi. Menjani su samo `docs/izvestaj/izvestaj.md`, `docs/izvestaj/kontrolna-lista-odbrane.md` i ovaj fajl, a nastao je `models/model_v3/`.
- Primećeni problemi (sitni, ne utiču na prihvatanje). **Oba su ispravljena u izveštaju 11. 12. 2026, na zahtev korisnika:**
  - Izveštaj, odeljak 3: „U periodu finalnog treninga je 23 dana sa oznakom praznika“. Broj 23 uključuje Memorial Day 25. 5. 2020, koji je u izuzetom korona-periodu, pa trening uči na **22** praznična dana. Broj polupraznika (11) i Labor Day (3) su tačni.
  - Izveštaj, odeljak 3, red „Vreme za ciljani sat“: „kolone su popunjene 97,6–100 % svake godine [P 4.1]“. Za pet ulaznih kolona (`temp`, `feelslike`, `dew`, `humidity`, `uvindex`) opseg je **98,1–100 %**. Vrednost 97,6 % je `sealevelpressure` (opseg dozvoljenih kolona iz odluke 16).
  - Potvrđujem otvorene probleme iz „Predaja“: opis `model_v2` je skoro isti kao opis `model_v3`, a lista verzija posle treninga na odbrani podrazumevano bira najnoviju verziju (u kopiji je posle treninga izabran `model_v4`). Kontrolna lista oba slučaja opisuje ispravno.

## Ručna provera

*(korisnik lično; posle nje korisnik pravi commit faze)*

- [ ] Pročitati izveštaj u celini.
- [ ] U kartici „Prognoza“ proveriti da je verzija finalnog modela u listi i da je njen broj zapisan u kontrolnoj listi.
