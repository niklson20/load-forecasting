# Faza 12 — Priprema repozitorijuma (odluke 52 i 54–61)

## Cilj

Projekat preuzet sa GitHuba radi na drugom računaru bez dodatnih fajlova: instalacija iz `requirements.txt`, baza jednom komandom iz `Training/` (`alati/pripremi_bazu.py`), prognoza sa `model_v4`, trening i oba skupa testova. Repozitorijum sadrži kod, podatke za trening, finalni model i ceo `docs/`, a ne sadrži ništa lično ni generisano.

## Preduslovi

- Faza 11 je završena i commitovana (odluka 58).
- Python 3.13 je dostupan van `.venv` (za novo okruženje u zadatku 8), kao i pristup internetu za `pip install`.

## Odluke koje važe

4, 17, 18, 20, 22, 23, 24, 25, 31, 33, 37, 52–61 i 63–65; ugovor, odeljci 1, 2 i 12.

## Fajlovi

Pravi:

- `alati/pripremi_bazu.py`;
- `tests/test_pripremi_bazu.py`.

Menja:

- `.gitignore`, `requirements.txt`, `README.md`;
- `tests/test_dodatni_ulazi.py`: samo tri spora testa i fixture `kopija_baze` (odluka 61);
- `docs/plan-rada.md`: samo rečenica o uputstvu za agente u odluci 20 (odluka 54); `docs/faze/README.md`: korak „Agent prvo čita …“ (odluka 54);
- ovaj fajl.

Ostali kod, ostali testovi (i `tests/conftest.py`), `models/`, `data/potrosnja.db`, `Nikola/` i `istrazivanje/` se ne menjaju. `models/model_vN/` se nikad ne briše.

## Zadaci

1. **Početno stanje:** `git status --porcelain`, SHA-256 svih fajlova u `models/` i `data/potrosnja.db`.
2. **`alati/pripremi_bazu.py`** (odluke 56 i 60), po obrascu `alati/pripremi_simulaciju.py`:
   - argumenti: `--training` (podrazumevano `Training/` u korenu), `--cilj` (radni folder, podrazumevano `PODRAZUMEVANI_RADNI_FOLDER`), `--zameni`;
   - uvozi sve dnevne fajlove iz `Load Data` i sva četiri fajla iz `Weather Data`, isključivo preko `services.uvoz.uvezi_potrosnju` i `uvezi_meteo`, sa konekcijom iz `services.putanje.otvori` (odluka 24);
   - ako baza postoji, a nema `--zameni`: ništa se ne menja, ispis kaže da baza postoji i kako se zamenjuje, a izlazni kod nije nula. Sa `--zameni` briše se samo `data/potrosnja.db`; `models/` i `exports/` se ne diraju (odluka 60);
   - ako `--training` ne postoji ili u njemu nema očekivanih foldera: jasna poruka, bez pravljenja baze;
   - na kraju kratak ispis: broj fajlova, upisani sati, odbačene tačke ili ćelije, popunjeni i prazni sati ili ćelije, opseg potrošnje i meteo podataka. Očekivano za ceo `Training/`: potrošnja 32.112 / 737 / 24 / 284, meteo zbir 32.112 / 77 / 1.482 / 62.247 (dnevnik korenske baze, faza 9);
   - tekstovi su ekavski (pomoćni skript van interfejsa, kao `pripremi_simulaciju.py`).
3. **`requirements.txt`** po odluci 57 (devet paketa sa `==`).
4. **`.gitignore`** (odluke 52, 54, 55 i 56):
   - uklanjaju se redovi `docs/` i `Training/`;
   - `models/` postaje `models/*` sa izuzetkom `!models/model_v4/`;
   - ostaju `data/`, `exports/`, `simulacija/`, `Nikola/`, `istrazivanje/radni/`, `.venv/`, `__pycache__/` i ostalo;
   - lokalno uputstvo za rad ostaje isključeno preko `.git/info/exclude` (ne dodaje se u `.gitignore`).
5. **Pregled onoga što ide na GitHub** (odluka 54):
   - spisak fajlova koji bi ušli u commit: `git ls-files --cached --others --exclude-standard`. Nijedan fajl nije iz `data/`, `exports/`, `simulacija/`, `Nikola/`, `istrazivanje/radni/`, `models/model_v1`–`v3`, `.venv/`, niti je lokalno uputstvo za rad;
   - nijedan fajl nije veći od 50 MB; ukupna veličina se navodi u „Predaja“;
   - u `docs/`, README-u i kodu nema ličnih podataka (putanje sa korisničkim imenom, e-adrese) ni pominjanja alata ili asistenata kojima je rađeno. Rečenica o lokalnom uputstvu za rad u odluci 20 plana, korak „Agent prvo čita …“ u `docs/faze/README.md`, odluke 54 i 58 i ovaj fajl preformulišu se bez imena tog fajla, npr. „lokalno uputstvo za rad, koje nije u repozitorijumu“ (odluka 63). Reč „agent“ ostaje (odluka 54);
   - `Projektni zadatak ISIS 2026.md` ostaje u repozitorijumu.
6. **README** (ekavski, bez pominjanja alata kojima je rađeno), napisan iznova za projekat preuzet sa GitHuba:
   - šta projekat radi i šta je u repozitorijumu (struktura foldera, uključujući `istrazivanje/` i `docs/`: izveštaj, plan, faze);
   - zahtevi: Python 3.13, `pip install -r requirements.txt`;
   - prvo pokretanje: `python alati/pripremi_bazu.py`, pa `streamlit run app.py`; kao drugi način uvoz kroz karticu „Uvoz“;
   - prognoza sa `model_v4` i tok odbrane (uvoz `weather_test.csv`, prognoza od 31. 8. 2021, popunjavanje obrasca), uz upućivanje na `docs/izvestaj/kontrolna-lista-odbrane.md`;
   - model: 21 ulaz (15 osnovnih i 6 dodatnih), mreža, glavni rezultati sa upućivanjem na izveštaj (bez novih brojeva koji nisu u izveštaju);
   - trening (nova verzija `model_v5` …), eksperimenti (`eksperimenti.py`), istraživanje (`istrazivanje/`, `docs/izvestaj/istrazivanje.md`), simulacija odbrane (`alati/pripremi_simulaciju.py`);
   - testovi: brzi i spori (`Training/` je u repozitorijumu, pa spori ne bi trebalo da se preskaču);
   - šta nije u repozitorijumu i zašto: `data/`, `exports/`, `simulacija/`, ranije verzije modela.
7. **Spori testovi faze 10** (odluka 61): u `tests/test_dodatni_ulazi.py` fixture `kopija_baze` pravi bazu u `tmp_path` uvozom iz `Training/` (preskače se ako `Training/` ne postoji, kao `folder_training` u `conftest.py`). `test_spori_model_v3_isti_ulazi_kao_trening` umesto `models/model_v3` trenira mali model sa 15 ulaza (konfiguracija bez `dodatni_ulazi`) u `tmp_path`. Provere i očekivani brojevi ostaju isti.
8. **Provera „preuzmi i pokreni“** (odluka 58). Commit se ne pravi, pa se preuzimanje simulira kopijom:
   - u nov, prazan folder van projekta kopiraju se tačno fajlovi iz zadatka 5 (spisak za commit), sa istim relativnim putanjama;
   - novo virtuelno okruženje samo iz `requirements.txt` (sistemski Python 3.13, ne `.venv` projekta);
   - u kopiji: `python alati/pripremi_bazu.py` → brojevi iz zadatka 2; tabele `potrosnja` i `meteo` iste kao u `data/potrosnja.db` korena (razlika se objašnjava);
   - prognoza od 24. 8. 2021, 7 dana, sa `model_v4` (kroz `app.py` sa `AppTest` ili kroz servise): 168 sati, prva vrednost 2.566,72 (faza 10); prognoza od 31. 8. bez `weather_test.csv` se odbija porukom o kraju meteo podataka;
   - trening sa podrazumevanim vrednostima kartice „Trening“ daje `model_v5` sa težinama bit po bit istim kao `models/model_v4` (odluke 4 i 57); razlika se objašnjava;
   - `python alati/pripremi_simulaciju.py` i simulacija odbrane kao u fazi 10: MAPE 2,7195 %, MAE 79,76, N = 168;
   - `python -m pytest` i `python -m pytest -m spori` u kopiji, sa novim okruženjem: sve prolazi, a nijedan spori test se ne preskače.

## Kriterijumi prihvatanja

1. **Skript za bazu:** `tests/test_pripremi_bazu.py` (brzi testovi na malom veštačkom `Training/`, napravljenom fixture-om `generator_csv` iz `conftest.py`) proverava uvoz, odbijanje postojeće baze bez `--zameni`, zamenu sa `--zameni` bez diranja `models/` i `exports/`, i poruku kada `Training/` ne postoji. Na pravom `Training/` daje brojeve iz zadatka 2.
2. **Sadržaj repozitorijuma:** spisak iz zadatka 5 ispunjava sve uslove tog zadatka; `git check-ignore` potvrđuje da su `data/`, `exports/`, `simulacija/`, `Nikola/`, `istrazivanje/radni/` i `models/model_v1`–`v3` isključeni, a `Training/`, `docs/` i `models/model_v4/` nisu.
3. **Verzije:** `requirements.txt` je tačno po odluci 57; README navodi Python 3.13.
4. **Preuzmi i pokreni:** svi koraci zadatka 8 prolaze bez ručnih izmena koda ili podataka u kopiji.
5. **Spori testovi faze 10** se u kopiji ne preskaču i prolaze; izmenjeni su samo testovi i fixture iz odluke 61.
6. **Testovi u projektu:** `.venv\Scripts\python -m pytest` i `.venv\Scripts\python -m pytest -m spori` prolaze u celosti.
7. **Netaknuto:** SHA-256 svih fajlova u `models/` i `data/potrosnja.db` isti je kao na početku; `git diff --stat` i spisak novih fajlova pokazuju samo fajlove iz odeljka „Fajlovi“ i fajlove koji postaju praćeni zbog `.gitignore` (`Training/`, `docs/`, `models/model_v4/`).

## Van opsega

- Commit i push na GitHub (radi korisnik ili agent na njegov izričit zahtev, posle provere i ručne provere).
- Promena vidljivosti repozitorijuma i bilo šta na samom GitHubu.
- Folder `Test/` sa odbrane (dobija se na odbrani, odluka 52).
- Brisanje `models/model_v1`–`v3`, `Nikola/` ili bilo čega u `models/`.
- Izmene servisa, `app.py`, `eksperimenti.py`, `istrazivanje/` i testova osim onih iz odluke 61.

## Predaja

*(popunjava agent)*

**Urađeno (12. 12. 2026).** Nov skript `alati/pripremi_bazu.py` sa testovima `tests/test_pripremi_bazu.py` (6 brzih, 1 spori); `requirements.txt` po odluci 57; `.gitignore` (bez `docs/` i `Training/`, `models/*` uz `!models/model_v4/`); nov README; spori testovi faze 10 rade nad bazom iz `Training/` (odluka 61); pominjanja lokalnog uputstva za rad su preformulisana (odluke 54 i 63). Provera „preuzmi i pokreni“ u čistoj kopiji prolazi bez ručnih izmena. Testovi u projektu: `pytest` 401 prošlo, `pytest -m spori` 25 prošlo. U kopiji sa novim okruženjem isto: 401 i 25 prošlo, nijedan preskočen. SHA-256 svih 13 fajlova u `models/` i `data/potrosnja.db` isti je kao na početku.

**Odluka 63 (pitanje 48).** Zadatak 5 je tražio preformulisanje samo odluke 20 i koraka u `docs/faze/README.md`, a ime lokalnog uputstva bilo je i u odlukama 54 i 58 i u zadacima 4 i 5 ovog fajla. Korisnik je izabrao da se i ta mesta preformulišu (izbor A). U `docs/` posle toga nema imena tog fajla.

**`alati/pripremi_bazu.py`:**
- `pripremi(training, cilj, zameni=False)`; iz komandne linije `--training`, `--cilj`, `--zameni`. Uvoz samo preko `uvoz.uvezi_potrosnju` (svi `*_load.csv` iz `Load Data`, `fajlovi_potrosnje_iz_foldera`) i `uvoz.uvezi_meteo` (svi `*.csv` iz `Weather Data`), sa konekcijom iz `services.putanje.otvori`.
- Redosled provera: prvo postojeća baza (bez `--zameni` poruka „Baza već postoji: … Ništa nije promenjeno. Za novu bazu … --zameni …“, izlazni kod 1), pa `Training/`, njegovi folderi i fajlovi (poruka sa putanjom, izlazni kod 1, bez pravljenja `data/`).
- **Tumačenje „briše se samo baza“:** nova baza se pravi u privremenom folderu `data/nova_baza_*/` i tek posle uspešnog uvoza zamenjuje staru (`os.replace`). Ako servis za uvoz odbije neki fajl (`NevazeciZahtev`), stara baza ostaje netaknuta, privremeni folder se briše i ispisuje se „Uvoz nije uspeo, baza nije napravljena: …“. Ako je baza otvorena u aplikaciji (Windows, `PermissionError`), poruka kaže da se aplikacija zatvori. `models/` i `exports/` se ne diraju.
- Ispis na kraju: broj fajlova, upisani sati, odbačene tačke ili ćelije, popunjeni i prazni sati ili ćelije, opseg potrošnje (sati sa vrednošću) i meteo podataka, i svaki meteo fajl posebno. Na pravom `Training/` (~10 s): potrošnja 1.329 fajlova, **32.112 / 737 / 24 / 284**; meteo 4 fajla, **32.112 / 77 / 1.482 / 62.247**; oba od 1. 1. 2018. 00:00 do 30. 8. 2021. 23:00. Isto proverava spori test `test_spori_ceo_training`.
- Tabele `potrosnja` i `meteo` nove baze su red po red iste kao u `data/potrosnja.db` korena (i u kopiji). Razlikuje se samo dnevnik uvoza: u korenu je potrošnja uvezena tri puta (3.987 redova, zbir 96.336 sati; faze 2–9), a nova baza ima 1.329 redova sa zbirom 32.112. Tabele prognoza su u novoj bazi prazne.
- Brzi testovi (mali `Training/` iz `generator_csv`: 7 dana potrošnje sa nevažećom tačkom, rupom od 8 h i rupom od 2 h, meteo sa nevažećom ćelijom): baza je ista kao uvoz istih fajlova kroz servis, ispis sadrži zbirove dnevnika; odbijanje bez `--zameni` (SHA-256 baze isti); `--zameni` pravi novu bazu (nema stare prognoze ni izmenjene vrednosti, 8 redova dnevnika), a `models/` i `exports/` su bajt po bajt isti; neuspeo uvoz sa `--zameni` ostavlja staru bazu; poruke kada `Training/` ne postoji, kada nema `Weather Data` i kada nema fajlova potrošnje (bez `data/`).

**Spori testovi faze 10 (odluka 61).** Fixture `kopija_baze` pravi bazu u `tmp_path` uvozom svih fajlova iz `Training/` i preskače test ako folder ne postoji. `test_spori_model_v3_isti_ulazi_kao_trening` trenira mali model (`HP` iz istog fajla: `[8, 4]`, 2 epohe) sa konfiguracijom bez `dodatni_ulazi` (`OSNOVNA`), 1. 1 – 23. 8. 2021, u `tmp_path`; provere su iste (15 ulaza, 168 × 15, bit po bit isto kao `predvidi`). Ostala dva testa su nepromenjena; menja se samo baza na kojoj rade (29.312 primera i ostale provere prolaze). Uz to su, jer opisuju upravo ove testove, izmenjeni opis sporih testova u docstringu modula i komentar iznad njih, a dodat je uvoz `uvoz` iz `services`. Ostali testovi i `conftest.py` nisu menjani. Svaki od tri testa sada uvozi ceo `Training/` (~10 s).

**Šta ide na GitHub (zadatak 5).** `git ls-files --cached --others --exclude-standard`: **1.429 fajlova, 16.755.659 bajtova (~16,0 MiB)**; najveći je `Training/Weather Data/weather_2019.csv` (865.561 bajt), pa nijedan nije blizu 50 MB. Po folderima: `Training/` 1.333 (1.329 + 4), `docs/` 32, `istrazivanje/` 18, `tests/` 17, `services/` 12, `alati/` 4, `models/model_v4/` 3, `data_access/` 3 i sedam fajlova u korenu (`.gitignore`, `README.md`, `Projektni zadatak ISIS 2026.md`, `app.py`, `eksperimenti.py`, `pytest.ini`, `requirements.txt`). Nijedan nije iz `data/`, `exports/`, `simulacija/`, `Nikola/`, `istrazivanje/radni/`, `models/model_v1`–`v3`, `.venv/`, `__pycache__/`, niti je lokalno uputstvo za rad. `git check-ignore` potvrđuje isključenje tih putanja (lokalno uputstvo preko `.git/info/exclude`), a `Training/`, `docs/` i `models/model_v4/` nisu isključeni.
- **Lični podaci i alati:** pretraga svih fajlova sa spiska osim `Training/` (e-adrese, korisničko ime, putanje `X:\`, `/Users/`, `AppData`, imena alata i asistenata) ne nalazi ništa osim dve rečenice koje navode samo pravilo („ne navode alate ni asistente“, odluke 54 i 63). Metapodaci `izvestaj.docx` (autor prazan), `models/model_v4/info.json`, `model.keras` i `scaler.joblib` nemaju putanje ni ime.
- **Nije menjano, za odluku korisnika:** folder `Nikola/` se po imenu pominje u istorijskim tekstovima plana i faza 10–12 (ime lokalne arhive, kao u `.gitignore`), a reč „scratchpad“ (privremeni folder sesije) u „Predaja“ i „Provera“ faza 1, 8, 9 i 10. Nijedno ne otkriva alat ni ličnu putanju; fajlovi tih faza nisu fajlovi ove faze.

**README** je napisan iznova (bio je nepraćen, nikad commitovan): sadržaj repozitorijuma, Python 3.13 i instalacija, prvo pokretanje (`python alati/pripremi_bazu.py`, `streamlit run app.py`, kartica „Uvoz“ kao drugi način), prognoza sa `model_v4` i tok odbrane uz upućivanje na kontrolnu listu, model (21 ulaz, mreža, rezultati samo iz izveštaja: 2,71 / 2,64 / 5,33 / 2,72 %, naivna 17,07 / 11,76 / 8,79 %), trening (`model_v5`), eksperimenti, istraživanje, simulacija, testovi i šta nije u repozitorijumu.

**Provera „preuzmi i pokreni“ (zadatak 8).** Kopija: nov prazan folder u privremenom folderu sesije, van projekta; kopirano tačno 1.429 fajlova sa spiska, sa istim relativnim putanjama. Okruženje: `C:\Python313\python.exe -m venv .venv` (sistemski Python 3.13.2), `pip install -r requirements.txt`; instalirane verzije su tačno one iz odluke 57. U kopiji, bez ikakve izmene koda ili podataka:
1. `python alati/pripremi_bazu.py`: brojevi iz zadatka 2; tabele `potrosnja` i `meteo` iste kao u korenu (razlika samo u dnevniku uvoza, gore).
2. Prognoza kroz `app.py` (`streamlit.testing.v1.AppTest`, radni folder koren kopije): jedina verzija je „v4 — 2018 — 30.8.2021“, podrazumevani početak 31. 8. 2021; od 24. 8. 2021, 7 dana: **168 sati, prva vrednost 2.566,7237**, bez poruka. Od 31. 8. bez `weather_test.csv`: „Prognoza nije pokrenuta: meteorološki podaci postoje do 30. 8. 2021. 23:00, izaberite raniji početni datum ili uvezite meteorološke podatke za period prognoze.“
3. Trening kroz karticu „Trening“ sa podrazumevanim vrednostima (1. 1. 2018 – 30. 8. 2021, bez validacije, `[256, 128]`, 18, 256, 0,001, `relu`, `mape`, `US`): „Trening uspješno izvršen“, **`model_v5`** („v5 — 2018 — 30.8.2021“), 29.312 primera, 21 ulaz. **Težine (6 nizova) bit po bit iste kao `models/model_v4`**, a `mean_`, `scale_` i delilac (2.442,5911954891253) potpuno isti; `info.json` se razlikuje samo u `verzija`, `opis` i `vreme_treninga`. Razlike nema, jer su verzije biblioteka i računar isti (odluke 4 i 57).
4. `python alati/pripremi_simulaciju.py` (1.322 fajla, 31.944 sata, `weather_sim.csv` sa 167 različitih sati), pa u `simulacija/` kroz `app.py`: trening sa podrazumevanim vrednostima („v1 — 2018 — 23.8.2021“, 29.144 primera), uvoz `weather_sim.csv` servisom za uvoz (168 sati; `AppTest` ne podržava izbor fajla), prognoza od podrazumevanog početka 24. 8, 7 dana, popunjen obrazac (168 redova). Prema stvarnoj potrošnji iz glavne baze kopije: **MAPE 2,7195 %, MAE 79,76, N = 168 od 168**, po danima 1,34 / 2,46 / 3,19 / 2,06 / 4,31 / 4,66 / 1,02 %, isto kao u fazi 10.
5. Testovi u kopiji sa novim okruženjem: `python -m pytest` **401 prošlo** (2 min), `python -m pytest -m spori` **25 prošlo** (3 min); `-rs` ne prijavljuje nijedan preskočen test.

**Napomene:**
- **Pitanje 49, odluka 64 (ugovor, odeljak 1):** ugovor je govorio da je `docs/izvestaj/` „samo lokalni i nije u gitu (odluka 23)“, a struktura projekta nije imala `alati/pripremi_bazu.py` ni `istrazivanje/`. Posle potvrde korisnika (izbor A) odeljak 1 je dopunjen tim stavkama, rečenica o izveštaju sada kaže da je u repozitorijumu (odluka 54), a status ugovora navodi odluku 64. Ostali tekst ugovora nije menjan.
- `requirements.txt` je ostao sa LF krajem reda, kao ranije; git na Windowsu upozorava da će ga pretvoriti u CRLF.
- Kopija i njeno okruženje su u privremenom folderu sesije i nisu deo projekta.
- **Odluka 65 (pitanje 50), posle provere:** korisnik je odlučio da `Training/` ne ide na GitHub. `Training/` je vraćen u `.gitignore`, a README kaže da se folder dodaje posle preuzimanja i da se bez njega spori testovi preskaču. Time se menja ono što zadaci 4 i 5 i kriterijum 2 traže za `Training/`: spisak za commit sada ima **96 fajlova** bez `Training/`, a `git check-ignore` potvrđuje da je `Training/` isključen. Provera iz zadatka 8 rađena je sa `Training/` u kopiji, pa odgovara preuzetom projektu uz dodat `Training/`; bez njega baza ne može da se napravi. Kod i testovi nisu menjani, pa testovi nisu ponovo pokretani.

## Provera

*(popunjava agent nezavisne provere u novoj sesiji, odluka 22; ne menja kod ni testove)*

## Ručna provera

*(korisnik lično; posle nje korisnik pravi commit faze i, kada odluči, push)*

- [ ] Pogledati spisak fajlova koji ulaze u commit (`git status` posle izmene `.gitignore`).
- [ ] Pročitati README kao neko ko projekat vidi prvi put.
- [ ] Po želji: preuzeti projekat na drugom računaru i proći korake iz README-a.
