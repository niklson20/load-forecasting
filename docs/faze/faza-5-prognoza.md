# Faza 5 — Prognoza, izvoz i prikaz

## Cilj

Implementirati `services/prognoza.py`: pravljenje ulaza za prognozu sa pravilima za nedostajuće ulaze, pokretanje prognoze izabranom verzijom modela, upis u bazu, automatski CSV izvoz i servis za karticu „Prikaz“.

## Preduslovi

- Faza 4 je završena i postoji bar jedna verzija modela (za testove se pravi u `tmp_path`).

## Odluke koje važe

3 (meteo pri prognozi), 5, 6, 8, 9, 11, 12, 16, 18, 21, 28, 29, 31; faza 6 plana.

## Fajlovi

Menja: `services/prognoza.py`.

Pravi: `tests/test_prognoza.py`.

## Zadaci

1. **`podrazumevani_pocetak(conn)`:** dan posle poslednjeg ne-NULL sata potrošnje; `None` ako nema potrošnje.
2. **`pokreni_prognozu(conn, radni_folder, pocetak, broj_dana, verzija)`:**
   - `1 ≤ broj_dana ≤ MAKS_DANA_PROGNOZE`, inače `PrognozaOdbijena`;
   - sati: od `pocetak 00:00` do `pocetak + broj_dana − 1 23:00` (24 · `broj_dana` sati);
   - učitava verziju i iz njenog `info.json` uzima `ulazi`, `konfiguracija_modela` i `zemlja_praznika`, ne iz trenutne konstante (odluka 19);
   - **potrošnja pre 7 dana (odluka 11):** za svaki sat vrednost tačno 168 h ranije; ako nedostaje, ista vremenska oznaka pre 14, 21, pa 28 dana. Ako ni to ne postoji za neki sat, `PrognozaOdbijena` sa porukom koja navodi prvi takav sat. Broj zamena po pomaku ide u `poruke`, npr. „za 24 od 168 sati korišćena je potrošnja od prije 14 dana“;
   - **meteo ulazi (odluke 3, 11, 16):** samo kolone iz `konfiguracija_modela['meteo_ulazi']`. Uvezeni period je `opseg_meteo`. Unutar njega se popunjava svaka rupa bez obzira na dužinu (linearna interpolacija, na krajevima najbliža važeća vrednost). Van njega najviše `MAKS_SATI_VAN_METEO_PERIODA` sati najbližom vrednošću; ako horizont izlazi dalje, `PrognozaOdbijena` sa porukom „meteorološki podaci postoje do <datum i sat>, izaberite manji broj dana“;
   - **ulazi (odluka 35):** posle zamena i popunjavanja pozvati `priprema.napravi_ulaze` (ne praviti kalendar ni redosled kolona ovde); kolone moraju biti tačno `info['ulazi']` verzije, inače greška u programu;
   - sve provere **pre** pokretanja modela; odbijena prognoza ne upisuje ništa u bazu ni u `exports/`;
   - `predvidi`, pa upis jednog pokretanja (`upisi_pokretanje_prognoze`, sa `verzija_modela`), pa CSV u `exports/` (odluka 9). Naziv fajla sadrži početni datum, broj dana i vreme izvršavanja, npr. `prognoza_2021-08-31_7d_20261210-140322.csv`. Putanja CSV-a se računa pre upisa i čuva u `pokretanje_prognoze.csv_fajl`.
3. **`csv_izvoza(df)` (odluka 8):** kolone `KOLONE_IZVOZA`, enkoding `ENKODING_IZVOZA`, separator zarez, decimalna tačka, vreme kao `YYYY-MM-DD HH:MM`. Isti format se koristi za automatski izvoz i za izvoz iz „Prikaza“.
4. **`prognoze_za_prikaz(conn, od, do)` (odluka 9):** najnovija prognoza po satu u opsegu dana `od`–`do` (uključivo), plus kolona `ostvareno` iz tabele `potrosnja` (NaN ako je nema), plus broj sati sa prognozom i ukupan broj sati. Kolona `ostvareno` služi za uporedni prikaz i MAPE u kartici „Prikaz“ (odluka 29).
5. U kodu i porukama koristiti izraz „pokretanje prognoze“, ne „verzija prognoze“ (odluka 21); „verzija“ se odnosi samo na model.

## Kriterijumi prihvatanja

- Prognoza od 31. 8. 2021. za 7 dana, uz meteo podatke do 6. 9. 2021. 23:00, daje tačno 168 redova od `2021-08-31 00:00` do `2021-09-06 23:00`, bez zamena.
- Prognoza od 8. 4. 2021. koristi zamenu od 14 dana za sate 8–14. 4. i to navodi u `poruke`.
- Prognoza čiji horizont prelazi meteo period za više od 6 sati se odbija sa porukom, a broj redova u `pokretanje_prognoze` i broj fajlova u `exports/` se ne menjaju.
- Meteo rupa od 30 sati unutar uvezenog perioda se popunjava; vrednost `-99.9` iz neočišćenog fajla ne stiže do modela (već je NULL posle uvoza).
- Dva pokretanja za isti period: „Prikaz“ vraća vrednosti drugog; delimično preklapanje daje mešavinu i tačan broj sati sa prognozom.
- CSV: prvi red je `Datum i vrijeme,Prognozirano opterećenje`, fajl počinje BOM-om, decimalna tačka, 24 · `broj_dana` redova podataka.
- **Brzi test celog toka (odluka 31):** veštački fajlovi iz `conftest.py` → uvoz → trening od 2 epohe → prognoza → CSV izvoz, sve u `tmp_path`.
- Nijedan ulaz ne zavisi od potrošnje u satu cilja ili kasnije (test: obrisati potrošnju od početka prognoze nadalje; rezultat isti).
- **Isti ulazi kao u treningu (odluka 35):** za prošlu sedmicu bez rupa i bez zamena, prognoza iz `pokreni_prognozu` je jednaka `predvidi(model, skaler, X)` gde je `X` iz `skup_za_trening` za iste sate.

## Van opsega

Interfejs (faza 6), popunjavanje obrasca za odbranu (faza 8).

## Predaja

*(popunjava agent)*

**Urađeno.** `services/prognoza.py` (sve četiri funkcije iz ugovora; potpisi nepromenjeni, dodate su samo funkcije sa donjom crtom) i `tests/test_prognoza.py` (45 brzih i 4 spora testa). Testovi: `pytest` 249 prošlo, 2 preskočena (`app.py` i `eksperimenti.py` još ne postoje); `pytest -m spori` 16 prošlo (oko 2 min, sa uvozom `Training/`); testovi faze uz `-W error` bez upozorenja. Testovi ranijih faza nisu menjani.

- **Kako radi `pokreni_prognozu`:** provera broja dana → učitavanje verzije (`ucitaj_verziju`) → potrošnja pre 7 dana sa zamenama → meteo ulazi → `priprema.napravi_ulaze` → provera kolona prema `info['ulazi']` (`ValueError`) → `trening.predvidi` → upis pokretanja → CSV. Do poziva modela ništa se ne piše ni u bazu ni u `exports/` (folder `exports/` se pravi tek posle modela).
  - Ulazi se prave iz `info['konfiguracija_modela']` i `info['zemlja_praznika']`; konstanta `KONFIGURACIJA_MODELA` se ne čita (test menja konstantu i dobija istu prognozu; `model_v2` u testovima ima drugačije ulaze).
  - Potrošnja za pomak čita se samo do sata pre početka prognoze, pa nijedan ulaz ne zavisi od potrošnje u satu cilja ili kasnije.
  - Meteo: popunjavanje se radi nad celim uvezenim periodom (`opseg_meteo`), jer najbliža važeća vrednost može biti daleko od horizonta: linearna interpolacija unutar perioda, najbliža vrednost na krajevima, a van perioda najviše 6 sati najbližom vrednošću. Kolona modela bez ijedne vrednosti u bazi daje `PrognozaOdbijena`.
  - `vreme_izvrsavanja` je trenutno vreme zaokruženo na sekundu. Naziv izvoza je `prognoza_<početak>_<N>d_<YYYYMMDD-HHMMSS>.csv`; ako fajl tog imena već postoji (dva pokretanja u istoj sekundi), dobija nastavak `_2`, `_3`…, pa se nijedan izvoz ne prepisuje.
  - Trajanje na stvarnim podacima: prva prognoza u procesu oko 3 s (učitavanje TensorFlow-a i modela), sledeće oko 0,2 s.
- **Tumačenja koja plan ne navodi izričito** (nijedno ne menja ugovor):
  - Poruke odbijanja počinju sa „Prognoza nije pokrenuta: “, pa slede tekstovi iz plana malim slovom (npr. „… meteorološki podaci postoje do 6. 9. 2021. 23:00, izaberite manji broj dana.“). Sat se piše `D. M. YYYY. HH:MM`.
  - Ako ni prvi dan horizonta nije pokriven meteo podacima (npr. početak 31. 8, a meteo do 30. 8. 23:00), poruka umesto „izaberite manji broj dana“ kaže „izaberite raniji početni datum ili uvezite meteorološke podatke za period prognoze“, jer manji broj dana tu ne pomaže. Na odbrani je to poruka ako se zaboravi uvoz `weather_test.csv`.
  - Pravilo „najviše 6 sati van perioda“ važi simetrično i za početak meteo perioda (poruka „meteorološki podaci postoje tek od …, izaberite kasniji početni datum“).
  - Pored poruka o zameni potrošnje, `poruke` navode i popunjene meteo sate (samo kada ih ima); vidi primere ispod. U bazi se ne čuvaju (odluka 21).
  - Početni datum `None` i broj dana koji nije cio broj od 1 do 7 (uključujući `True`, `2.5`, `"3"`) daju `PrognozaOdbijena`; nepostojeća verzija daje `NevazeciZahtev` iz `ucitaj_verziju`. Ostali početni datumi se ne proveravaju, jer ugovor propisuje `date`, a interfejs ga daje iz `st.date_input`: tekst koji nije datum (npr. `'abc'`, `'2021-13-45'`, `''`) daje grešku u programu (`DateParseError` ili `ValueError`), bez traga u bazi i u `exports/`.
  - `csv_izvoza`: separator zarez, kraj reda `\n`, vrednosti punom preciznošću (`float` bez zaokruživanja, npr. `1754.764170571409`); prazan `df` daje samo zaglavlje.
  - `prognoze_za_prikaz` vraća **samo sate koji imaju prognozu**, sa kolonama `[vreme, opterecenje, pokretanje_id, vreme_izvrsavanja, verzija_modela, ostvareno]`; `od` posle `do` daje `NevazeciZahtev`.
  - Redosled je kao u fazi: upis u bazu, pa CSV. Ako bi pisanje CSV-a palo posle upisa (npr. disk pun), pokretanje ostaje u bazi sa putanjom fajla koji ne postoji; folder `exports/` se zato pravi pre upisa.
- **Provereno na stvarnim podacima** (privremena baza iz celog `Training/`): 1–7. 4. 2021. ima 168 praznih sati, a 25–31. 3. 2021. nijedan; sedmice 2–8, 9–15, 16–22. i 23–29. 8. 2021. imaju svih 168 sati u `skup_za_trening`; meteo 8–14. 4. 2021. nema praznih vrednosti u četiri kolone modela. `podrazumevani_pocetak` je 31. 8. 2021.
- **Primer poruka korisniku (zamena, odbijanje)** (stvarni podaci, kopija probnog `model_v1`):
  - prognoza od 8. 4. 2021, 7 dana: „Za 168 od 168 sati korišćena je potrošnja od prije 14 dana.“
  - prognoza od 31. 8. 2021. kada meteo podaci idu do 30. 8. 23:00: „Prognoza nije pokrenuta: meteorološki podaci postoje do 30. 8. 2021. 23:00, izaberite raniji početni datum ili uvezite meteorološke podatke za period prognoze.“
  - prognoza od 28. 8. 2021, 7 dana: „Prognoza nije pokrenuta: meteorološki podaci postoje do 30. 8. 2021. 23:00, izaberite manji broj dana.“
  - prognoza od 30. 12. 2017, 3 dana: „Prognoza nije pokrenuta: za 72 od 72 sati nema potrošnje ni prije 7, 14, 21 ni 28 dana (prvi takav sat je 30. 12. 2017. 00:00). Uvezite potrošnju ili izaberite drugi početni datum.“
  - meteo rupa od 30 sati u horizontu (veštački podaci): „Za 30 od 168 sati nedostajući meteorološki podaci popunjeni su iz susjednih sati.“
  - meteo do 6. 9. 17:00, prognoza do 6. 9. 23:00: „Za 6 sati poslije 6. 9. 2021. 17:00 (kraj meteoroloških podataka) korišćena je posljednja poznata vrijednost.“
- **Napomene za fazu 6:**
  - `pokreni_prognozu` baca `PrognozaOdbijena` (poruka za `st.error`) i `NevazeciZahtev` (verzija); sve ostalo je greška u programu.
  - `RezultatPrognoze.poruke` prikazati posle uspešne prognoze (npr. `st.info` za svaku); lista je prazna kada zamena i popunjavanja nema.
  - Dugme za preuzimanje: `data=prognoza.csv_izvoza(r.prognoza)` (isti bajtovi kao automatski izvoz), `file_name=r.csv_putanja.name`. Tako `app.py` ne čita fajl sam (odluka 24).
  - `podrazumevani_pocetak` vraća `None` za bazu bez potrošnje; tada interfejs treba da ponudi neki datum ili da ne nudi prognozu. Podrazumevana verzija je `lista_verzija(...)[0]`.
  - „Prikaz“: `df, n, ukupno = prognoze_za_prikaz(conn, od, do)`; `n == 0` znači „nema prognoza u izabranom opsegu“, inače „prikazano n od ukupno sati“. MAPE/MAE: `izracunaj_metrike(df.set_index('vreme')['ostvareno'], df.set_index('vreme')['opterecenje'])`; njen `ukupno` je broj sati sa prognozom, a ne svih sati opsega. Izvoz prikazanih redova: `csv_izvoza(df)` (ostale kolone se zanemaruju).
- **Napomene za fazu 8:**
  - Tok odbrane: `uvezi_meteo([weather_test.csv])` → `podrazumevani_pocetak` (31. 8. 2021) → `pokreni_prognozu(..., 7, <finalna verzija>)`. Rupe i nevažeće vrednosti u `weather_test.csv` prognoza popunjava i navodi u `poruke`; `-99.9` i slične šifre uvoz pretvara u NULL ili interpolira.
  - Za popunjavanje obrasca može se koristiti `RezultatPrognoze.prognoza` ili `prognoze_za_prikaz(conn, 31. 8, 6. 9.)` (najnovije pokretanje po satu). Vrednosti nisu zaokružene; ako obrazac traži određen broj decimala, to odlučuje faza 8.
- Faze 0–4: nisu primećeni problemi.

## Provera

*(popunjava agent nezavisne provere u novoj sesiji, odluka 22; ne menja kod ni testove)*

Provera 10. 12. 2026, na stvarnim podacima, u zasebnom radnom folderu van projekta: ceo `Training/` uvezen kroz `uvoz`, kopija `models/model_v1`. Meteo za 31. 8 – 6. 9. 2021. je veštački `weather_test`: redovi 24–30. 8. iz `weather_2021.csv` u originalnom formatu, pomereni za 7 dana, sa `-99.9` u `temp` za 30 uzastopnih sati (2. 9. 10:00 – 3. 9. 15:00), uvezen preko `uvezi_meteo`. Ulazi koji stižu do modela su uhvaćeni omotačem oko `trening.predvidi`. Glavna baza i `models/` nisu dirani.

| Kriterijum | Kako je provereno | Ishod |
|---|---|---|
| 31. 8. 2021, 7 dana: 168 redova od `2021-08-31 00:00` do `2021-09-06 23:00`, bez zamena | `podrazumevani_pocetak` = 31. 8. 2021. Prognoza: 168 uzastopnih sati, prvi i poslednji kao u kriterijumu. `poruke` nemaju nijednu zamenu potrošnje (jedina poruka je o 30 popunjenih meteo sati iz veštačke rupe). `potrosnja_pre_7d` u ulazima je za svih 168 sati jednaka potrošnji iz baze tačno 168 h ranije. Zaglavlje u bazi: `pocetak` 2021-08-31 00:00:00, `broj_dana` 7, `verzija_modela` model_v1, `csv_fajl` je putanja postojećeg fajla. | prolazi |
| 8. 4. 2021: zamena od 14 dana za 8–14. 4. i poruka | U bazi je 168 NULL sati za 1–7. 4. 2021. `poruke` = „Za 168 od 168 sati korišćena je potrošnja od prije 14 dana.“ `potrosnja_pre_7d` za svih 168 sati jednaka je potrošnji iz baze tačno 14 dana ranije. | prolazi |
| Horizont van meteo perioda > 6 h se odbija, bez traga | Meteo do 6. 9. 23:00: početak 1. 9. sa 7 dana, 6. 9. sa 2 dana i 7. 9. sa 1 danom su odbijeni („… meteorološki podaci postoje do 6. 9. 2021. 23:00, izaberite manji broj dana.“; za 7. 9. poruka predlaže raniji datum ili uvoz). Broj redova u `pokretanje_prognoze` (2) i `prognoza` (336) i spisak fajlova u `exports/` su isti pre i posle. Granica u kopiji baze: meteo do 6. 9. 17:00 (6 h van) prolazi, 168 redova, sati posle kraja dobijaju poslednju vrednost, uz poruku o 6 sati; meteo do 6. 9. 16:00 (7 h van) je odbijen bez traga. | prolazi |
| Meteo rupa od 30 h se popunjava; `-99.9` ne stiže do modela | Posle uvoza u bazi nema nijedne vrednosti `temp` < −50, a `temp` je NULL u tačno 30 sati rupe. Ulazi modela nemaju NaN; `temp` u rupi je tačno linearna interpolacija između 2. 9. 09:00 (28,4) i 3. 9. 16:00 (29,3); najmanja `temp` u ulazima je 19,8. | prolazi |
| Dva pokretanja za isti period; delimično preklapanje | Druga verzija (`model_v2`, 1 sloj, 2 epohe) istrenirana u kopiji. Pokretanja 1 (v1) i 2 (v2) za 31. 8, 7 dana: prikaz 31. 8 – 6. 9. vraća samo pokretanje 2 i njegove vrednosti (različite od prvog), `(168, 168)`. Pokretanje 3 od 2. 9. za 2 dana: prikaz 30. 8 – 7. 9. daje `(168, 216)`, 48 sati iz pokretanja 3 i 120 iz pokretanja 2, vrednosti tačno po pokretanju. Prikaz 23–25. 8. posle prognoze 23. 8. za 3 dana daje `(72, 96)`, a `ostvareno` je jednako potrošnji iz baze; posle 30. 8. `ostvareno` je NaN. | prolazi |
| CSV: zaglavlje, BOM, decimalna tačka, 24 · `broj_dana` redova | Automatski izvoz otvoren kao bajtovi: počinje BOM-om, prvi red `Datum i vrijeme,Prognozirano opterećenje`, 168 redova podataka (`2021-08-31 00:00,2729.23…` … `2021-09-06 23:00,3007.70…`), u svakom tačno jedan zarez i decimalna tačka. Vrednosti iz fajla su jednake prognozi; bajtovi su isti kao `csv_izvoza(r.prognoza)`. Naziv `prognoza_2021-08-31_7d_<YYYYMMDD-HHMMSS>.csv`. Izvoz prikaza (23–25. 8.) ima isto zaglavlje i 72 reda. | prolazi |
| Brzi test celog toka (odluka 31) | Pročitan `test_ceo_tok_na_malim_podacima`: fajlovi iz `generator_csv` (sa `-99.9` i `999` u meteo) → `uvezi_potrosnju` i `uvezi_meteo` → `treniraj` sa 2 epohe → `podrazumevani_pocetak` → `pokreni_prognozu` za 7 dana → CSV (169 redova) i prikaz `(168, 168)`, sve u `tmp_path`. Test prolazi u brzoj grupi. | prolazi |
| Nijedan ulaz ne zavisi od potrošnje u satu cilja ili kasnije | Prognoza od 16. 8. 2021, 7 dana (potrošnja postoji za ceo horizont), pa ista prognoza u kopiji baze iz koje su **obrisani** svi redovi potrošnje od 16. 8. 00:00 nadalje: prognoze su bit po bit jednake, `poruke` prazne u oba slučaja. | prolazi |
| Isti ulazi kao u treningu (odluka 35) | Za sedmice od 23. 8, 2. 8. i 25. 3. 2021: `skup_za_trening` sa konfiguracijom i zemljom iz `info.json` daje 168 redova; ulazi koje `pokreni_prognozu` predaje modelu su jednaki tom `X`, a najveća razlika između `pokreni_prognozu` i `predvidi(model, skaler, X)` je 0,0. `poruke` prazne. | prolazi |

- Svi testovi (`pytest` i `pytest -m spori`): `pytest` 249 prošlo, 2 preskočena (`app.py` i `eksperimenti.py` još ne postoje); `pytest -m spori` 16 prošlo (2 min 19 s).
- Potpisi iz ugovora nepromenjeni, menjani samo fajlovi faze (`git diff --stat`): u odnosu na 073e828 promenjen je samo `services/prognoza.py`, a nov je samo `tests/test_prognoza.py`. Četiri javne funkcije imaju iste potpise kao u kosturu; dodate su samo funkcije sa donjom crtom. Testovi ranijih faza nisu menjani.
- Primećeni problemi (nijedan ne utiče na kriterijume):
  1. **Tvrdnja iz „Predaja“ nije tačna za pogrešan početni datum.** `pokreni_prognozu` sa `pocetak='abc'` ili `'2021-13-45'` baca `DateParseError`, a sa `pocetak=''` baca `ValueError` („Neither `start` nor `end` can be NaT“), umesto `PrognozaOdbijena`. Interfejs bi to prikazao kao grešku u programu. U bazi i `exports/` ne ostaje trag. Ugovor propisuje `pocetak: date`, a interfejs datum daje iz `st.date_input`, pa u aplikaciji do ovoga ne bi trebalo da dođe. `None` se ispravno odbija. Predlog: ili ispraviti tekst u „Predaja“, ili u `_proveri_zahtev` pretvoriti neispravan datum (i `NaT`) u `PrognozaOdbijena`. *Rešeno 10. 12. 2026: korisnik je izabrao ispravku teksta u „Predaja“; kod je ostao isti.*
  2. **Zavisnost od privatnih funkcija druge faze.** `prognoza.py` koristi `priprema._sati_perioda`, `_potrosnja_po_satu`, `_meteo_po_satu` i `_pomeri` (faza 3). Ugovor to ne zabranjuje, a ponašanje je isto kao u treningu (kriterijum odluke 35 prolazi), ali promena tih funkcija u fazi 3 sada menja i prognozu bez promene ugovora. Samo napomena.

## Ručna provera

*(korisnik lično; posle nje korisnik pravi commit faze)*

- [x] Otvoriti automatski izvezen CSV u Excelu: kolone `Datum i vrijeme` i `Prognozirano opterećenje` se ispravno prikazuju (ć), 24 · broj dana redova.
- [x] Pročitati poruke za prognozu od 8. 4. 2021. (zamena potrošnje) i poruku odbijene prognoze; da li su jasne.
