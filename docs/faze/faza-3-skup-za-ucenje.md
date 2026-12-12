# Faza 3 — Skup za učenje

## Cilj

Implementirati `services/kalendar.py` i `services/priprema.py`: kalendarske karakteristike sa praznicima, pravljenje ulaza i cilja iz baze, selekciju sati za trening i skaliranje.

## Preduslovi

- Faza 2 je završena, a baza u korenu projekta sadrži uvezen ceo trening skup.

## Odluke koje važe

1, 3, 4, 13, 14, 16, 19, 28; faza 4 plana; odeljak „Posledice za odbranu i izbor ulaza“; ugovor, odeljak 8.

## Fajlovi

Menja: `services/kalendar.py`, `services/priprema.py`, `services/konfiguracija.py` (samo `PRAZNICI_US` i `POLUPRAZNICI_US`).

Pravi: `tests/test_kalendar.py`, `tests/test_priprema.py`.

## Zadaci

1. **Praznici (odluka 14).** `PRAZNICI_US` i `POLUPRAZNICI_US` kao nazive iz biblioteke `holidays`. Pre upisa proveriti tačne nazive u instaliranoj verziji, uključujući pomerene dane (npr. `"Independence Day (observed)"`). Dan posle Thanksgivinga računati u kodu.
   - Za zemlju različitu od `US`: svi praznici te zemlje su `praznik`, `polupraznik` je uvek 0.
2. **`kalendarske_karakteristike`:** kolone iz ugovora (odeljak 8), sin/cos sa periodom 24 (sat), 7 (dan u sedmici, 0 = ponedeljak) i 12 (mesec). `vikend` = subota ili nedelja.
3. **`lista_ulaza(konfiguracija)`** tačno po ugovoru. Baca `NevazeciZahtev` ako meteo ulaz nije u `DOZVOLJENI_METEO_ULAZI` (odluka 16).
4. **`skup_za_trening(conn, od, do, konfiguracija, zemlja)`:**
   - čita potrošnju od `od − 7 dana` do `do` (zbog pomaka od 168 h) i meteo kolone iz konfiguracije;
   - `potrosnja_pre_7d` = potrošnja u istom satu pre tačno 168 sati (pomak po satnom indeksu posle reindeksiranja, ne po broju redova);
   - izbacuje sate iz `IZUZETI_PERIODI` (odluka 4);
   - preskače sate bez potrošnje, bez `potrosnja_pre_7d` ili bez nekog meteo ulaza (odluka 3). Meteo rupe se ovde **ne** popunjavaju; to radi samo prognoza (odluka 11);
   - vraća `X` (kolone u redosledu `lista_ulaza`, indeks `vreme`) i `y`.
5. **`Skaler` (odluka 13):** `StandardScaler` za sve kolone `X`; `y` se samo deli prosekom `y` iz trening skupa. `sacuvaj`/`ucitaj` preko `joblib` u formatu iz ugovora (odeljak 9).
6. **`napravi_ulaze` (odluka 35):** jedino mesto gde se prave ulazi modela. Prima vremena, već pripremljen `potrosnja_pre_7d` i meteo kolone, dodaje kalendar i vraća kolone tačno redom iz `lista_ulaza`. `skup_za_trening` je poziva posle računanja pomaka i preskakanja sati; faza 5 je poziva posle zamena i popunjavanja. Ostale pomoćne funkcije počinju donjom crtom.

## Kriterijumi prihvatanja

- **Praznici:** `praznik = 1` za 6. 9. 2021. (Labor Day), 5. 7. 2021. (pomereni 4. jul), 3. 7. 2020, 25. 12. 2020, 26. 11. 2020. (Thanksgiving); `polupraznik = 1` za 27. 11. 2020, 18. 1. 2021. (MLK), 15. 2. 2021. (Presidents' Day); oba 0 za 11. 11. 2020. (Veterans Day), 18. 6. 2021. (Juneteenth, pomereni), 24. 12. 2020, 31. 12. 2020, 12. 10. 2020. (Columbus Day).
- **Bez curenja iz budućnosti:** za nasumično izabrane sate `potrosnja_pre_7d` je jednaka potrošnji iz baze tačno 168 sati ranije; nijedna kolona `X` ne zavisi od potrošnje u satu cilja ili kasnije.
- (marker `spori`) `skup_za_trening` za 2018 – 31. 5. 2021. ne sadrži nijedan sat iz 15. 3 – 31. 5. 2020. niti sate kojima nedostaje cilj ili pomak; broj preskočenih sati je naveden u „Predaja“ (plan očekuje gubitak od oko 2–3 %).
- `Skaler`: `vrati_y(transformisi_y(y)) == y`; posle `sacuvaj`/`ucitaj` daje iste rezultate; skalirani `y` je otprilike 0,6–1,9.
- Promena `KONFIGURACIJA_MODELA` (npr. dodat `cloudcover`, bez `polupraznik`) menja kolone `X` bez izmene koda.

## Van opsega

Model, trening, popunjavanje ulaza za prognozu (faza 5).

## Predaja

*(popunjava agent)*

**Urađeno.** `services/kalendar.py` (obe funkcije), `services/priprema.py` (`lista_ulaza`, `napravi_ulaze`, `skup_za_trening`, `Skaler`), `PRAZNICI_US` i `POLUPRAZNICI_US` u `services/konfiguracija.py`, `tests/test_kalendar.py` (25 brzih testova) i `tests/test_priprema.py` (30 brzih, 5 sporih). Potpisi iz ugovora su nepromenjeni. Testovi: `pytest` 143 prošlo, 2 preskočena (`app.py` i `eksperimenti.py` još ne postoje); `pytest -m spori` 11 prošlo; uz `-W error` nema upozorenja. `skup_za_trening` za 2018 – 31. 5. 2021. traje oko 0,15 s (bez uvoza).

- **Tačni nazivi praznika iz biblioteke i verzija biblioteke:** `holidays` **0.110**, jezik `en_US` (zadaje se izričito, da nazivi ne zavise od podešavanja sistema).
  - `PRAZNICI_US`: `New Year's Day`, `New Year's Day (observed)`, `Memorial Day`, `Independence Day`, `Independence Day (observed)`, `Labor Day`, `Thanksgiving Day`, `Christmas Day`, `Christmas Day (observed)`.
  - `POLUPRAZNICI_US`: `Martin Luther King Jr. Day`, `Washington's Birthday` (Presidents' Day nosi ovaj naziv); dan posle `Thanksgiving Day` računa se u kodu.
  - Nazivi koji ostaju običan dan: `Columbus Day`, `Veterans Day`, `Veterans Day (observed)`, `Juneteenth National Independence Day`, `Juneteenth National Independence Day (observed)`. To je ceo spisak naziva za 2017–2030.
  - Memorial Day, Labor Day, MLK i Washington's Birthday su uvek ponedeljkom, a Thanksgiving četvrtkom, pa pomerenih verzija nemaju.
  - Test `test_nazivi_iz_konstanti_postoje_u_biblioteci` pada ako nova verzija biblioteke promeni neki naziv, umesto da praznik tiho nestane.
- **Broj primera za trening (2018 – 31. 5. 2021) i broj preskočenih sati po razlogu:** od 29.928 sati perioda u trening ulazi **27.139**.
  - izuzeti korona-period: 1.872 sata (78 dana);
  - od preostalih 28.056 sati preskočeno je **917 (3,27 %)**: bez potrošnje 284 (sve duže rupe iz faze 2), bez potrošnje pre 7 dana 452 (iste rupe pomerene za 168 h, plus 168 sati prve sedmice 2018, jer pre 1. 1. 2018. nema podataka), bez nekog meteo ulaza 198 (od toga 17 nema ni cilj ili pomak). Razlozi se preklapaju samo kod meteo: po prvom razlogu je 284 + 452 + 181 = 917. U celom periodu, sa korona-periodom, sati bez meteo ulaza ima 221;
  - bez prve sedmice 2018. gubitak je 749 od 27.888 sati (2,69 %), u okviru očekivanja plana (2–3 %);
  - meteo po koloni (sati koji imaju cilj i pomak): `temp` 42, `feelslike` 77, `dew` 42, `humidity` 163 (rupe duže od 6 h iz faze 2);
  - delilac (prosek `y`) je 2.416,2; skalirani `y` je od 0,625 do 1,896.
- **Pomoćne funkcije za fazu 5** (u `services/priprema.py`):
  - `_sati_perioda(od, do)`: svi sati od `od` 00:00 do `do` 23:00, sa imenom indeksa `vreme`;
  - `_potrosnja_po_satu(conn, od, do)`: potrošnja reindeksirana na pun satni opseg (`od`/`do` su `Timestamp`), sat bez reda ili sa NULL je NaN;
  - `_meteo_po_satu(conn, sati, kolone)`: meteo kolone reindeksirane na date sate, **bez popunjavanja**;
  - `_pomeri(potrosnja, sati, sati_pomaka)`: potrošnja tačno `sati_pomaka` sati ranije, po vremenu; za zamene iz odluke 11 pozvati sa 336, 504 i 672;
  - `_maska_izuzetih(sati)`: sati u `IZUZETI_PERIODI` (prognozi ne treba, ali je tu);
  - `_sati_za_trening(conn, od, do, konfiguracija)`: svi sati perioda sa razlozima preskakanja (`izuzet`, `bez_cilja`, `bez_pomaka`, `bez_meteo`, `koristi`); korisno za fazu 4/7 i izveštaj;
  - konstanta `POMAK_SATI = 168`.
- **Napomene:**
  - `napravi_ulaze` baca `ValueError` (greška u programu) ako indeks `potrosnja_pre_7d` ili `meteo` nije tačno `vremena`, ako nedostaje meteo kolona ili ako u ulazima ostane prazna vrednost. Faza 5 zato mora da popuni sve sate (ili baci `PrognozaOdbijena`) **pre** poziva. Višak kolona u `meteo` se zanemaruje.
  - `lista_ulaza` baca `NevazeciZahtev` i za ponovljen meteo ulaz, ne samo za nedozvoljen; `skup_za_trening` baca `NevazeciZahtev` ako je `od` posle `do`, a `oznake_praznika` za nepoznatu zemlju (biblioteka tada baca `NotImplementedError`). Prazan skup (npr. prazna baza) vraća prazne `X` i `y` sa ispravnim kolonama; odbijanje treninga bez primera je posao faze 4.
  - **Odluka 38** (pitanje 20, potvrdio korisnik 10. 12. 2026): izuzima se samo **cilj** iz korona-perioda. Sati 1–7. 6. 2020. (168) dobijaju `potrosnja_pre_7d` iz kraja maja 2020. i ostaju u treningu; to proverava `test_izuzeti_period_korone`. Agent provere neka uzme u obzir i ovu odluku.
  - `Skaler.fit` prima `X` kao `DataFrame`, pa `StandardScaler` pamti nazive kolona i odbija `X` sa drugačijim redosledom kolona (`ValueError`), što je dodatna zaštita za fazu 5. Ako se `transformisi_X` pozove sa `numpy` nizom, sklearn daje upozorenje; faza 4 neka prosleđuje `DataFrame`. `vrati_y(transformisi_y(y))` je jednako `y` do greške zaokruživanja (`rtol=1e-12`), ne bit po bit.
  - Zastavice `vikend`, `praznik` i `polupraznik` su `int64`, ostale kolone `float64`.
  - Van trening podataka: 24. 12. 2021. (`Christmas Day (observed)`) i 31. 12. 2021. (`New Year's Day (observed)`) imaju `praznik = 1`, jer su to pomereni dani (odluka 14). U podacima 2018–2021. 24. i 31. 12. su obični dani.
  - Baza u korenu projekta (`data/potrosnja.db`) ne postoji; spori testovi uvoze `Training/` u privremenu bazu (oko 15 s), kao u fazi 2. Za ručnu proveru bazu treba napraviti uvozom.

## Provera

*(popunjava agent nezavisne provere u novoj sesiji, odluka 22; ne menja kod ni testove)*

Provereno 10. 12. 2026. nad privremenom bazom napravljenom uvozom celog `Training/` (`uvezi_potrosnju` + `uvezi_meteo`; potrošnja i meteo 1. 1. 2018 – 30. 8. 2021). Očekivane vrednosti su računate posebnim skriptom direktno iz SQLite-a (`pandas.read_sql` + `reindex`), bez pomoćnih funkcija faze.

| Kriterijum | Kako je provereno | Ishod |
|---|---|---|
| Praznici | `oznake_praznika(..., "US")` za svih 13 datuma iz kriterijuma, svaki u 00, 13 i 23 h, plus 4. 7. 2021, 19. 6. 2021, 23. 11. 2018, 27. 5. 2019, 1. 1. 2018: sve vrednosti tačne. Svi nazivi iz `holidays` 0.110 (`en_US`) za 2017–2030. pobrojani: svaki naziv iz konstanti postoji u biblioteci, a van konstanti ostaju samo Columbus Day, Veterans Day i Juneteenth (sa *observed*), kao u odluci 14. 4. 7. 2021. (nedelja) ima `vikend = 1` i `praznik = 1`. Za `RS` su 7. 1. i 11. 11. `praznik = 1`, `polupraznik` 0; nepoznata zemlja `XX` daje `NevazeciZahtev`. | prolazi |
| Kalendarske karakteristike (zadatak 2) | Za 14 dana od ponedeljka 1. 3. 2021. sin/cos sata, dana u sedmici i meseca upoređeni sa `2π·k/P` iz ugovora (`assert_allclose`); ponedeljak ima `dan_sin = 0`, `dan_cos = 1`; `vikend` = subota ili nedelja; redosled kolona po ugovoru. | prolazi |
| Bez curenja iz budućnosti | (1) 500 nasumičnih sati iz `X` (2018 – 31. 5. 2021): `potrosnja_pre_7d` upoređen sa `SELECT opterecenje` za `vreme − 168 h`: 0 neslaganja. (2) Perturbacija: u kopiji baze potrošnja od 10. 3. 2021. 00:00 nadalje promenjena (`×3 + 17`); `X` za 1. 2 – 31. 5. 2021. je za sve sate pre 17. 3. 2021. 00:00 (uključujući 168 sati kojima je cilj promenjen) identičan originalu, a menja se tek od 17. 3. Kod: jedini ulaz iz potrošnje je `potrosnja_pre_7d`. | prolazi |
| (`spori`) Skup 2018 – 31. 5. 2021. | `X` 27.139 × 14, `y` 27.139, isti indeks `vreme`, bez NaN; 0 sati iz 15. 3 – 31. 5. 2020; sati 1–7. 6. 2020. su u skupu (168, odluka 38). Nezavisno računanje daje isti skup sati (`index.equals`), `y` i meteo kolone jednaki bazi. Od 29.928 sati izuzeto 1.872, od preostalih 28.056 preskočeno 917 (3,27 %): bez cilja 284, bez pomaka 452, bez meteo 181 kao prvi razlog; bez prve sedmice 2018. 749 od 27.888 (2,69 %). Brojevi po meteo koloni (42, 77, 42, 163) se slažu sa „Predaja“. | prolazi (videti problem 1) |
| `Skaler` | Na stvarnom skupu: delilac 2.416,2, skalirani `y` 0,625–1,896; `vrati_y(transformisi_y(y))` odstupa od `y` najviše 1,9·10⁻¹⁶ relativno (nije bit po bit, greška zaokruživanja). `scaler.joblib` je `{'skaler_ulaza': StandardScaler, 'delilac': float}`; posle `sacuvaj`/`ucitaj` `transformisi_X`, `transformisi_y` i `vrati_y` daju bit po bit iste rezultate. Skalirani `X` ima proseke 0 i std 1. | prolazi |
| Promena konfiguracije menja kolone | `skup_za_trening` sa `{'meteo_ulazi': [..., 'cloudcover'], 'polupraznik': False}`: kolone bez `polupraznik`, sa `cloudcover` na kraju (27.126 sati). Isto i kad se sama konstanta `KONFIGURACIJA_MODELA` promeni u memoriji. U `services/priprema.py` nema ugrađenih naziva meteo kolona. | prolazi |
| `lista_ulaza` i odluka 16 | Podrazumevana lista tačno po ugovoru (odeljak 8); `windgust`, `conditions` i `solarradiation` daju `NevazeciZahtev`. | prolazi |

- Svi testovi (`pytest` i `pytest -m spori`): `pytest` 143 prošlo, 2 preskočena (`app.py` i `eksperimenti.py` još ne postoje); `pytest -m spori` 11 prošlo.
- Potpisi iz ugovora nepromenjeni, menjani samo fajlovi faze (`git diff --stat`): prolazi. U odnosu na commit faze 2 (`cdd3ac7`) menjani su samo `services/kalendar.py`, `services/priprema.py` i `services/konfiguracija.py` (samo `PRAZNICI_US` i `POLUPRAZNICI_US`), a novi su `tests/test_kalendar.py` i `tests/test_priprema.py`. Javni potpisi u `kalendar.py` i `priprema.py` su isti kao u kosturu; dodate su samo funkcije sa donjom crtom, `POMAK_SATI` i `Skaler.__init__`. Testovi ranijih faza nisu menjani. (`docs/` nije u gitu, pa ga `git diff` ne pokazuje.)
- Primećeni problemi:
  1. **Netačan opis u „Predaja“ (samo dokument, kod je ispravan):** „bez nekog meteo ulaza 221“ stoji među razlozima za 28.056 sati van izuzetog perioda, ali 221 su svi sati perioda bez meteo ulaza, uključujući 23 sata iz korona-perioda. Van izuzetog perioda ih je 198 (sa preklapanjem), odnosno 181 kao prvi razlog; zbir 917 je tačan. Za izveštaj koristiti 198 / 181. *Ispravljeno u „Predaja“ 10. 12. 2026, na zahtev korisnika.*
  2. Gubitak od 3,27 % je malo iznad očekivanja plana (2–3 %); razlika je 168 sati prve sedmice 2018, koji nemaju pomak jer pre 1. 1. 2018. nema podataka. Bez njih je 2,69 %. Nije greška, ali vredi navesti u izveštaju.
  3. Kriterijum `vrati_y(transformisi_y(y)) == y` važi do greške zaokruživanja (≤ 2·10⁻¹⁶ relativno), ne bit po bit; to je posledica deljenja i množenja u pokretnom zarezu i navedeno je u „Predaja“.

## Ručna provera

*(korisnik lično; posle nje korisnik pravi commit faze)*

- [ ] Pogledati kolone `praznik` i `polupraznik` za nekoliko dana oko Labor Day 2020, 4. jula 2021. i Thanksgivinga 2020.
- [ ] Za jedan izabrani sat ručno proveriti u bazi da je `potrosnja_pre_7d` potrošnja tačno sedam dana ranije.
