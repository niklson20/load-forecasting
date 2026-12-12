# Faza 6 — Korisnički interfejs (Streamlit)

## Cilj

Napraviti `app.py` sa karticama „Uvoz“, „Trening“, „Prognoza“ i „Prikaz“. Interfejs samo prikazuje kontrole i poziva servise iz ugovora.

## Preduslovi

- Faza 0 je završena. Interfejs se može praviti paralelno sa fazama 2–5 jer koristi samo potpise iz ugovora; dok servis nije gotov, kartica prikazuje grešku `NotImplementedError` kao poruku, a ne pada.
- Završna provera (kriterijumi sa stvarnim podacima) radi se tek posle faze 5.

## Odluke koje važe

7, 8, 9, 11, 15, 17, 18, 24, 26, 29, 30, 32; faze 3, 5 i 6 plana; ugovor, odeljci 2 i 11.

## Fajlovi

Pravi: `app.py`, `tests/test_app.py`.

Ne menja `services/`. Ako servisu nešto nedostaje, upisati u „Predaja“.

## Zadaci

1. **Bočna traka:** polje „Radni folder“ (podrazumevano koren projekta; za simulaciju `simulacija/`, odluka 17). Sve kartice koriste izabrani folder. Konekcija se otvara po akciji preko `services.putanje.otvori`.
2. **„Uvoz“:**
   - potrošnja: izbor više CSV fajlova (`st.file_uploader(accept_multiple_files=True)`) ili putanja foldera (`fajlovi_potrosnje_iz_foldera`);
   - meteo: izbor jednog ili više CSV fajlova;
   - posle uvoza tabela iz dnevnika za upravo uvezene fajlove i ceo dnevnik ispod (`dnevnik_uvoza`).
3. **„Trening“ (odluke 7, 15):**
   - period treninga od–do (podrazumevano ceo opseg potrošnje iz `pregled_baze`); opcioni period validacije (prazno = bez validacije);
   - broj skrivenih slojeva, pa isto toliko polja za broj neurona, sa sužavajućim podrazumevanim vrednostima (npr. 64 → 32 → 16);
   - epohe, batch, stopa učenja, aktivacija (`AKTIVACIJE`), funkcija gubitka (`FUNKCIJE_GUBITKA`, podrazumevana iz `KONFIGURACIJA_MODELA`), zemlja praznika (podrazumevano `PODRAZUMEVANA_ZEMLJA`);
   - dugme `TEKSTOVI['dugme_trening']`; posle uspešnog povratka iz `treniraj` poruka `TEKSTOVI['poruka_trening']` (`st.success`), naziv nove verzije, a uz validaciju i `tekst_metrika` i najbolja epoha;
   - `NevazeciZahtev` se prikazuje kao `st.error` sa porukom.
4. **„Prognoza“ (odluke 9, 11, 18):**
   - izbor verzije modela (`lista_verzija`, prikaz `opis`, podrazumevano najnovija);
   - početni datum (podrazumevano `podrazumevani_pocetak`), broj dana 1–7;
   - dugme `TEKSTOVI['dugme_prognoza']`; `PrognozaOdbijena` kao `st.error`;
   - posle uspeha: `poruke`, tabela, linijski grafik, putanja automatskog CSV-a i dugme za preuzimanje istog fajla.
5. **„Prikaz“ (odluka 9):**
   - sopstveni izbor od–do;
   - tabela i linijski grafik najnovijih prognoza; ako postoji `ostvareno`, i ono na istom grafiku i `tekst_metrika` za prikazane sate (odluka 29);
   - poruka ako nema prognoza, odnosno „prikazano X od Y sati“ za delimičan opseg;
   - dugme „Izvezi CSV“ (`st.download_button` sa `csv_izvoza` prikazanih redova).
6. **Greške (odluka 26):** `NevazeciZahtev` i `PrognozaOdbijena` kao `st.error` sa porukom; svaki drugi izuzetak kao `st.exception`.
7. Svi tekstovi u interfejsu ijekavski (ugovor, odeljak 11); propisani tekstovi samo iz konstanti.
8. Mesto za odeljak odbrane (popunjavanje obrasca) ostaviti u kartici „Prognoza“ ispod prognoze, kao komentar `# faza 8`.

## Kriterijumi prihvatanja

- `tests/test_app.py` sa `streamlit.testing.v1.AppTest`: aplikacija se pokreće bez izuzetka; postoje četiri kartice sa tačnim nazivima; dugmad imaju tačne natpise iz `TEKSTOVI`; broj polja za neurone prati broj slojeva.
- `tests/test_slojevi.py` iz faze 0 prolazi i za `app.py` (nema `data_access` ni `sqlite3`).
- Posle faze 5, ručna provera sa `streamlit run app.py`: uvoz jednog dana potrošnje i jednog meteo fajla, kratak trening, prognoza, prikaz i izvoz. Ishod upisati u „Predaja“.

## Van opsega

Poslovna logika (sve je u servisima), popunjavanje obrasca za odbranu (faza 8).

## Predaja

*(popunjava agent)*

**Urađeno.** Napravljeni su `app.py` i `tests/test_app.py` (11 brzih testova sa `AppTest`); `services/` nije menjan. Testovi: `pytest` 261 prošlo, 1 preskočen (`eksperimenti.py` još ne postoji; `test_slojevi` sada proverava i `app.py` i prolazi); `pytest -m spori` 16 prošlo. Testovi ranijih faza nisu menjani.

- **Kako radi:**
  - Bočna traka: polje „Radni folder“ (ključ `radni_folder`, podrazumevano `PODRAZUMEVANI_RADNI_FOLDER`). Ako folder ne postoji, prikazuje se greška, kartice se ne crtaju i ništa se ne pravi na disku. Navodnici oko putanje se uklanjaju (Windows „Copy as path“).
  - Konekcija se otvara preko `putanje.otvori` i zatvara u istom `with` bloku (`contextlib.closing`). To važi za svaku akciju, ali i za čitanja potrebna za crtanje kartica (`pregled_baze`, `dnevnik_uvoza`, `podrazumevani_pocetak`, `prognoze_za_prikaz`), jer Streamlit posle svakog klika ponovo izvršava ceo skript. Posledica: prvo otvaranje aplikacije nad radnim folderom pravi `data/potrosnja.db` sa praznom šemom.
  - Greške (odluka 26) obrađuje jedan omotač `_akcija()`: `NevazeciZahtev` i `PrognozaOdbijena` daju `st.error` sa porukom, a svaki drugi izuzetak `st.exception`. Kartica sa greškom ne prekida ostale kartice (proverava test).
  - Rezultati poslednjeg uvoza, treninga i prognoze čuvaju se u `st.session_state`, pa ostaju vidljivi posle sledećeg klika (npr. na „Preuzmi CSV“). Brišu se pre novog pokušaja iste akcije i pri promeni radnog foldera. Dugmad za preuzimanje imaju `on_click="ignore"`.
  - Polja čija podrazumevana vrednost zavisi od baze (period treninga, verzija modela, početak prognoze, opseg prikaza) nemaju ključ. Zato se posle uvoza, treninga ili prognoze sama pomere na novu podrazumevanu vrednost (npr. posle novog treninga izabrana je najnovija verzija).
  - „Uvoz“: potrošnja se uvozi izborom fajlova (`file_uploader`) ili iz foldera (`fajlovi_potrosnje_iz_foldera`). Prazna putanja, nepostojeći folder i folder bez `*_load.csv` daju poruku u interfejsu. Meteo se uvozi izborom fajlova. Ispod su tabela upravo uvezenih fajlova (iz vraćenih `IzvestajUvoza`), opseg podataka iz `pregled_baze` i ceo dnevnik, sa najnovijim uvozom na vrhu.
  - „Trening“: podrazumevani period je ceo opseg potrošnje iz `pregled_baze`, a validacija je prazna. Broj slojeva ide od 1 do 10, a podrazumevani broj neurona se sužava (64 → 32 → 16 → 8 …). Posle uspeha se prikazuju `TEKSTOVI['poruka_trening']`, opis i naziv nove verzije, a uz validaciju i `tekst_metrika` i najbolja epoha.
  - „Prognoza“: izbor verzije (`opis`, najnovija prva). Ako verzija nema, dugme je onemogućeno i prikazuje se poruka. Posle uspeha se prikazuju `poruke` (`st.info`), tabela sa kolonama iz `KOLONE_IZVOZA`, grafik, putanja automatskog CSV-a i dugme „Preuzmi CSV“ (`csv_izvoza(r.prognoza)`, isti naziv fajla). Mesto za odbranu je komentar `# faza 8` ispod prognoze.
  - „Prikaz“: podrazumevani opseg je opseg poslednje pokrenute prognoze, a ako je nema, sedmica od `podrazumevani_pocetak`. Opseg se prikazuje odmah, bez posebnog dugmeta. Poruke: „U izabranom periodu nema prognoza.“ i „Prikazano X od Y sati.“ (kao `st.info` za delimičan opseg, inače kao natpis). Ako postoji `ostvareno`, ono je na istom grafiku i u tabeli, uz `tekst_metrika`. Dugme „Izvezi CSV“ izvozi `csv_izvoza` prikazanih redova.
  - Brojevi u tabelama imaju decimalni zarez i jednu decimalu, a vreme je u obliku `31. 8. 2021. 00:00`, kao u porukama servisa. **Ograničenje Streamlita:** polje „Stopa učenja“ i ose grafika prikazuju decimalnu tačku, jer `number_input` i grafici ne podržavaju decimalni zarez.
- **Šta je ručno provereno i ishod:**
  - `streamlit run app.py --server.headless true`: server se podiže, `/_stcore/health` vraća 200 i početna strana se učitava. Kroz pregledač nisam klikao (nemam pregledač); to ostaje za „Ručnu proveru“ korisnika.
  - Isti `app.py` je kroz `AppTest` prošao ceo tok nad stvarnim podacima, u privremenom radnom folderu (koren projekta nije diran; `data/` u korenu i dalje ne postoji):
    - uvoz jednog dana (`20210830_load.csv`) kroz izbor fajlova (24 sata), zatim folderi `202107` i `202108` (31 i 30 fajlova) i `weather_2021.csv` (5.808 sati, odbačeno 10, popunjeno 248, prazno 9.214, napomena o preskočenim kolonama);
    - trening 1. 7 – 15. 8. 2021, 5 epoha, validacija 16–23. 8. (5 s): „Trening uspješno izvršen“, `v1 — 1.7.2021 — 15.8.2021`, „MAPE 13,2 % (N = 192 od 192), MAE 376,5“, najbolja epoha 5;
    - prognoza od podrazumevanog početka (31. 8. 2021): `st.error` „Prognoza nije pokrenuta: meteorološki podaci postoje do 30. 8. 2021. 23:00, izaberite raniji početni datum …“; prognoza od 24. 8. za 7 dana daje 168 sati i CSV u `exports/` (BOM, zaglavlje `Datum i vrijeme,Prognozirano opterećenje`, 169 redova, vreme `2021-08-24 00:00`, decimalna tačka);
    - „Prikaz“ 24–30. 8: „Prikazano 168 od 168 sati.“, ostvareno u tabeli i na grafiku, „MAPE 9,2 % (N = 168 od 168), MAE 267,6“, dugmad „Preuzmi CSV“ i „Izvezi CSV“.
- **Šta nedostaje u servisima:** ništa što je potrebno interfejsu. Sitnica: `prognoze_za_prikaz` računa `ukupno` za ceo opseg, a `izracunaj_metrike` nad satima sa prognozom, pa u delimičnom opsegu „N = … od …“ u MAPE tekstu ima drugi imenilac nego „Prikazano X od Y sati“. Tako i treba (faza 5, napomene za fazu 6), ali ga korisnik na prvi pogled može pomešati.
- **Napomene za fazu 8:**
  - Odeljak odbrane ide na mesto komentara `# faza 8` u `kartica_prognoza` (`app.py`), ispod prognoze. Za njega postoje pomoćne funkcije `_akcija()` (prikaz grešaka po odluci 26) i `_baza(radni_folder)` (konekcija za jednu akciju).
  - Obrazac se može izabrati kroz `st.file_uploader` i predati servisu kakav jeste (`UploadedFile`). `AppTest` podržava `file_uploader(...).set_value((ime, bajtovi, "text/csv"))`, pa se i odbrana može testirati kao uvoz u `tests/test_app.py`.
  - Pri simulaciji se radni folder menja u bočnoj traci (`simulacija/`). Rezultati prethodnog foldera se tada brišu iz prikaza.
- Faze 0–5: nisu primećeni problemi.

## Provera

*(popunjava agent nezavisne provere u novoj sesiji, odluka 22; ne menja kod ni testove)*

Provera 10. 12. 2026, u novoj sesiji. Pored testova faze napisan je sopstveni skript sa `AppTest` (46 provera), pokrenut nad stvarnim podacima u privremenom radnom folderu; koren projekta nije diran.

| Kriterijum | Kako je provereno | Ishod |
|---|---|---|
| `tests/test_app.py` sa `AppTest` postoji i prolazi | 11 testova, svi prolaze u `pytest`; pročitan sadržaj: pokretanje, kartice, natpisi dugmadi, polja za neurone, greške, ceo tok na veštačkim podacima | prolazi |
| Aplikacija se pokreće bez izuzetka | sopstveni `AppTest` nad praznim radnim folderom: nema `exception` ni `error`; `streamlit run app.py --server.headless true` (port 8599): `/_stcore/health` vraća 200 „ok“, početna strana 200 | prolazi |
| Četiri kartice sa tačnim nazivima | `at.tabs` = „Uvoz“, „Trening“, „Prognoza“, „Prikaz“, tim redom | prolazi |
| Dugmad sa tačnim natpisima iz `TEKSTOVI` | „Trening“ je u kartici „Trening“, „Pokreni prognozu“ u kartici „Prognoza“; AST pregled `app.py`: „Trening uspješno izvršen“, „Pokreni prognozu“, „Datum i vrijeme“ i „Prognozirano opterećenje“ nisu zapisani u kodu, uzimaju se iz `TEKSTOVI` i `KOLONE_IZVOZA` | prolazi |
| Broj polja za neurone prati broj slojeva | za svaki broj slojeva od 1 do 10 broj polja je isti; podrazumevano 64, 32, pa za 10 slojeva 64 → 32 → 16 → 8 → 4 → 2 → 1 → 1 → 1 → 1 (sužavanje, odluka 7) | prolazi |
| `tests/test_slojevi.py` prolazi i za `app.py` | test se izvršava za `app.py` (više nije preskočen; preskočen je samo `eksperimenti.py`, koji još ne postoji); `app.py` uvozi samo `services`, `streamlit`, `pandas` i standardne module, bez `data_access` i `sqlite3` | prolazi |
| Ručna provera posle faze 5 (uvoz jednog dana i meteo fajla, kratak trening, prognoza, prikaz, izvoz) | kroz pregledač nije klikano (agent provere nema pregledač). Isti tok je prođen kroz `AppTest` nad stvarnim podacima: `20210830_load.csv` izborom fajla (24 sata), `weather_2021.csv` (5.808 sati, odbačeno 10, popunjeno 248, prazno 9.214, isto kao u „Predaja“), folderi `202107` (sa navodnicima oko putanje) i `202108`; trening 1. 7 – 15. 8, validacija 16–23. 8, 3 epohe: „Trening uspješno izvršen“, `v1 — 1.7.2021 — 15.8.2021`, „MAPE 16,1 % (N = 192 od 192), MAE 468,8“, najbolja epoha 3; prognoza od podrazumevanih 31. 8. odbijena kao `st.error`, bez fajla u `exports/`; prognoza od 24. 8: 168 sati, tabela, grafik, putanja fajla; „Preuzmi CSV“ daje iste bajtove i isti naziv kao fajl u `exports/`; „Prikaz“ 24–30. 8: 168 sati sa ostvarenim, grafik, „MAPE 13,0 % (N = 168 od 168), MAE 383,8“; „Izvezi CSV“ = `csv_izvoza` prikazanih redova (zaglavlje `Datum i vrijeme,Prognozirano opterećenje`, 169 redova). Ishod je upisan u „Predaja“ | prolazi (kroz `AppTest`); klikanje kroz pregledač ostaje za „Ručnu proveru“ |
| Bočna traka, radni folder, konekcija po akciji (zadatak 1) | nepostojeći folder: greška u bočnoj traci, bez kartica, folder se ne pravi; promena foldera briše prikazane rezultate; sve konekcije idu kroz `_baza()` = `closing(putanje.otvori(...))` | prolazi |
| „Uvoz“ (zadatak 2) | izbor više fajlova i folder (`fajlovi_potrosnje_iz_foldera`); meteo kroz izbor fajlova; posle uvoza tabela upravo uvezenih fajlova i ceo dnevnik, najnoviji na vrhu; klik bez izabranih fajlova daje `st.error` „Nije izabran nijedan fajl.“ | prolazi |
| „Trening“ (zadatak 3) | podrazumevani period = opseg potrošnje iz `pregled_baze` (1. 7 – 30. 8. 2021); validacija prazna; aktivacije iz `AKTIVACIJE`, gubitak `mae` iz `KONFIGURACIJA_MODELA`, zemlja `US`; samo početak validacije, obrnut period validacije i zemlja „XX“ daju `st.error` sa porukom servisa i ne prave model | prolazi |
| „Prognoza“ (zadatak 4) | najnovija verzija izabrana podrazumevano, prikaz `opis`; početak = `podrazumevani_pocetak` (31. 8. 2021); broj dana 1–7; `PrognozaOdbijena` kao `st.error`; rezultat ostaje vidljiv posle drugog klika; komentar `# faza 8` ispod prognoze | prolazi |
| „Prikaz“ (zadatak 5) | sopstveni izbor od–do; delimičan opseg 20–30. 8: „Prikazano 168 od 264 sati.“; opseg bez prognoza: „U izabranom periodu nema prognoza.“; `od` posle `do`: `st.error` | prolazi |
| Greške (zadatak 6, odluka 26) | `NevazeciZahtev` i `PrognozaOdbijena` kao `st.error` (više slučajeva iznad); `RuntimeError` kao `st.exception`, a ostale kartice se i dalje crtaju (test faze) | prolazi |
| Tekstovi ijekavski (zadatak 7, odluka 30) | pregled svih tekstualnih konstanti u `app.py`: ekavski oblici („vreme“, „pre“, „posle“ …) postoje samo u ključevima i imenima kolona, ne u tekstu interfejsa; u interfejsu „Vrijeme uvoza“, „Najprije“, „Podrazumijevano“, „poslije“, „posljednjih“, „uvijek“ | prolazi |

- Svi testovi (`pytest` i `pytest -m spori`): `pytest` 261 prošlo, 1 preskočen (`eksperimenti.py` još ne postoji), 16 izostavljeno (spori); `pytest -m spori`: 16 prošlo (3 min).
- Potpisi iz ugovora nepromenjeni, menjani samo fajlovi faze (`git diff --stat`): u odnosu na commit faze 5 (`1b86466`) nema izmena praćenih fajlova; novi su samo `app.py` i `tests/test_app.py`. `services/`, `data_access/` i testovi ranijih faza nisu menjani. `ugovor.md` i plan nisu menjani posle commita faze 5 (poslednja izmena 17:25, commit 18:13).
- Primećeni problemi (nijedan ne sprečava prihvatanje):
  - „Predaja“ kaže da `data/` u korenu i dalje ne postoji. Sada postoji `data/potrosnja.db` sa praznom šemom (sve tabele 0 redova), napravljen u 18:24:59, posle upisa „Predaja“ (18:23:51), verovatno pri otvaranju aplikacije nad korenom. To je ponašanje koje „Predaja“ i opisuje; fajl je u `.gitignore` i nije štetan.
  - Naziv kartice „Trening“ je zapisan u `app.py` (`KARTICE`), a ne uzet iz `TEKSTOVI`. Nazivi kartica dolaze iz odluke 9, a doslovni tekst zadatka je natpis dugmeta, koji se uzima iz `TEKSTOVI`, pa ovo nije odstupanje od pravila; navodi se samo radi potpunosti.
  - Polja datuma u karticama „Trening“, „Prognoza“ i „Prikaz“ nemaju ključ, pa se korisnikov izbor vraća na podrazumevanu vrednost kad se ona promeni (posle uvoza, treninga ili prognoze). To je namerno i opisano u „Predaja“; korisnik to može primetiti u „Ručnoj proveri“.
  - Polje „Zemlja praznika“ je slobodan tekst: pogrešna oznaka daje jasnu poruku servisa (`st.error`), ali tek posle klika na „Trening“.

## Ručna provera

*(korisnik lično; posle nje korisnik pravi commit faze)*

- [ ] Pokrenuti `streamlit run app.py` i proći sve četiri kartice: uvoz, kratak trening, prognoza, prikaz, izvoz.
- [ ] Proveriti doslovne tekstove: „Trening“, „Trening uspješno izvršen“, „Pokreni prognozu“.
- [ ] Namerno izazvati grešku (npr. validacija pre perioda treninga) i pogledati poruku.
