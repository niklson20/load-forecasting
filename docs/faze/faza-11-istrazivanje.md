# Faza 11 — Istraživanje u projektu (odluke 53 i 59)

## Cilj

Istraživanje iz kog je nastao `model_v4` postaje deo projekta. Kod iz `Nikola/lab/` prelazi u `istrazivanje/` i radi sa bazom projekta. Rezultati prelaze u `docs/izvestaj/istrazivanje.csv` i `docs/izvestaj/istrazivanje.md`, a izveštaj projekta umesto `Nikola/` citira te fajlove. Brojevi ostaju isti, a svaki broj o novom modelu može ponovo da se dobije iz koda u projektu. `Nikola/` ostaje lokalna arhiva i ne menja se.

## Preduslovi

- Faze 0–10 su završene i commitovane (odluka 58).
- `models/model_v4/` postoji (trening iz faze 10).
- `Nikola/data/potrosnja.db` ima isti SHA-256 kao `data/potrosnja.db`. Ako nema, stani i pitaj korisnika, jer se brojevi tada ne mogu porediti.

## Odluke koje važe

4, 17, 20, 22, 24, 31, 38, 40, 44–48, 53, 58 i 59; ugovor, odeljak 8. Izmena ugovora se upisuje tek posle potvrde korisnika, kao nova odluka.

## Fajlovi

Pravi:

- `istrazivanje/`: Python moduli prebačeni iz `Nikola/lab/` (spisak u zadatku 2) i `istrazivanje/README.md` (kratko: šta je, kako se pokreće, gde piše);
- `docs/izvestaj/istrazivanje.csv` (sadašnji `Nikola/rezultati/rezultati.csv`);
- `docs/izvestaj/istrazivanje.md` (sređen `Nikola/IZVESTAJ.md`);
- `docs/izvestaj/istrazivanje/`: mali generisani izveštaji istraživanja (`analiza_gresaka.md`, `curenje.csv`, `spajanje.md`, `ansambli.md`, `dani_praznika.md`, `tabele_izvestaja.md`, `rezultati.md`);
- `tests/test_istrazivanje.py`.

Menja:

- `docs/izvestaj/izvestaj.md` i `docs/izvestaj/izvestaj.docx`: samo izvori i pominjanja `Nikola/` (zadatak 6);
- `.gitignore`: samo jedan nov red za radni folder istraživanja (`istrazivanje/radni/`);
- `docs/faze/ugovor.md` (odeljak 8, referenca na `Nikola/lab/ulazi.py`) i `docs/plan-rada.md`, samo posle potvrde korisnika;
- ovaj fajl.

`Nikola/` se samo čita. `services/`, `data_access/`, `app.py`, `eksperimenti.py`, `alati/`, postojeći testovi, `models/` i `data/potrosnja.db` se ne menjaju.

## Zadaci

1. **Početno stanje:** `git status --porcelain`, SHA-256 svih fajlova u `models/`, `data/potrosnja.db` i svih fajlova u `Nikola/`.
2. **Prebacivanje koda.** Iz `Nikola/lab/` se **kopiraju** (ne premeštaju) svi moduli: `okruzenje`, `ulazi`, `trening`, `ocena`, `kandidati`, `pokreni`, `provere`, `sazetak`, `analiza_gresaka`, `serija`, `ansambli`, `spajanje`, `simulacija`, `sacuvaj`, `tabele_izvestaja`, `dani_praznika`.
   - Sve putanje su u `okruzenje.py`. Nove vrednosti:
     - koren projekta: roditelj foldera `istrazivanje/`;
     - CSV rezultata: `docs/izvestaj/istrazivanje.csv`;
     - generisani `.md` i `curenje.csv`: `docs/izvestaj/istrazivanje/`;
     - radni folder: `istrazivanje/radni/` (van gita): kopija baze, prognoze po satu, `analiza_greske.pkl`, grafici, logovi i sačuvani kandidat (korak 8 istraživanja). Ništa se ne piše u `models/`, `exports/` ni `simulacija/` (odluka 59).
   - **Baza (odluka 59):** predlog je da istraživanje radi nad kopijom `data/potrosnja.db` u `istrazivanje/radni/data/`, kao `Nikola/`. Ako kopije nema, pravi se iz `data/potrosnja.db`. Ako postoji, a SHA-256 se razlikuje od `data/potrosnja.db`, skript se prekida sa porukom. Ako izabereš otvaranje samo za čitanje, obrazloži zašto u „Predaja“. Pazi da `data_access.baza.otvori_bazu` izvršava `CREATE TABLE IF NOT EXISTS`.
   - `spajanje.json` je registar spojenih kandidata koji `kandidati.py` čita, pa je deo koda. Ide u `istrazivanje/spajanje.json`.
   - Iz koda i docstringova se uklanja ono što je samo zapis procesa rada: pominjanja promptova („prompt 1“, „PROMPT-2“, „korak N“ kao korak prompta), `stanje/`, heševi i provera izolacije. Imena kandidata, kolone CSV-a i logika se ne menjaju, da bi `istrazivanje.csv` ostao isti i da bi se brojevi ponavljali.
   - `sys.dont_write_bytecode` i ostalo što je služilo samo izolaciji `Nikola/` može da se ukloni, uz obrazloženje.
3. **Rezultati.**
   - `docs/izvestaj/istrazivanje.csv` je bajt po bajt kopija `Nikola/rezultati/rezultati.csv`. Redovi prvog, pogrešnog pokušaja spajanja ostaju, a `istrazivanje.md` ih objašnjava kao do sada.
   - Generisani izveštaji u `docs/izvestaj/istrazivanje/` prave se **novim kodom** iz `istrazivanje.csv` (i iz prognoza po satu, kopiranih iz `Nikola/rezultati/prognoze/` u radni folder, bez ponovnog treninga). Razlike prema fajlovima u `Nikola/rezultati/` se objašnjavaju.
   - `spajanje_prvi_pokusaj_greska_5_seedova.md` i logovi ne prelaze u `docs/`.
4. **`docs/izvestaj/istrazivanje.md`**, nastao od `Nikola/IZVESTAJ.md`, ekavski i bez pominjanja alata kojima je rađeno:
   - odeljci 1–7 ostaju sadržinski isti, sa putanjama projekta (`istrazivanje/…`, `docs/izvestaj/istrazivanje…`);
   - odeljak 8 („Šta bi trebalo promeniti u projektu“) postaje kratka napomena da je izmena urađena u fazi 10 (odluke 44 i 49–51);
   - odeljak 9: pretpostavke ostaju, greške okvira ostaju, a „otvorena pitanja“ postaju odluke 44–48 sa ishodom; `poredjenje_gb.py` se izostavlja (pitanje 30);
   - odeljak 10 (provera izolacije) se uklanja;
   - odeljak 11 („Kako ponoviti“) dobija nove komande (`.venv\Scripts\python istrazivanje\…`), bez koraka sa heševima i `git status`.
5. **Ponovljivost.** Nov kod se proverava tako da se ne menja `docs/izvestaj/istrazivanje.csv`: pokretanja za proveru pišu u privremeni CSV (opcija komandne linije ili promenljiva okruženja, uz obrazloženje).
   - `provere.py`: skupovi okvira jednaki `skup_za_trening`, provera curenja u oba smera i provera opcija treninga prolaze.
   - Isti rezultati kao u CSV-u, na 4 decimale i sa istom najboljom epohom: `osnova` F0 seed 42 (5,2951 %, epoha 33), `M_S05_256_128_b256` F0 seed 42 (2,7271 %, epoha 15), `M_S05_256_128_b256` avgust seed 42 (2,0754 %) i simulacija seed 42 (2,7195 %, MAE 79,759).
   - `sacuvaj.py` u radni folder: težine bit po bit iste kao `models/model_v4`, a skaler isti do 2·10⁻¹⁵ (kao u izveštaju, odeljak 5).
   - Razlika se objašnjava; ništa se ne podešava da bi se poklopilo.
6. **Izveštaj projekta** (`docs/izvestaj/izvestaj.md`):
   - oznaka [N] i njen opis zamenjuju se novom oznakom za `docs/izvestaj/istrazivanje.csv`, `istrazivanje.md` i `docs/izvestaj/istrazivanje/`, sa kodom u `istrazivanje/`;
   - rečenice koje pominju folder `Nikola/` (sažetak izvora, odeljci 3, 4.2 i 5) prepravljaju se na nove putanje;
   - svaki broj koji je imao oznaku [N] proverava se u novom izvoru;
   - `izvestaj.docx` se pravi ponovo iz `.md` (pandoc, `--shift-heading-level-by=-1`, postojeći `izvestaj.docx` kao `--reference-doc`), tako da ostanu A4, fontovi i broj strane u podnožju.
7. **Ugovor, odeljak 8:** rečenica „iste vrednosti kao `Nikola/lab/ulazi.py`“ treba da upućuje na `istrazivanje/ulazi.py`. Predlog ide u „Otvorena pitanja“ u planu; upis tek posle potvrde korisnika.
8. **Testovi** (`tests/test_istrazivanje.py`):
   - brzi: `app.py`, `eksperimenti.py` i moduli u `services/` i `data_access/` ne uvoze ništa iz `istrazivanje/` (odluka 59); sve izlazne putanje iz `istrazivanje/okruzenje.py` su u `istrazivanje/radni/`, `istrazivanje/spajanje.json` ili `docs/izvestaj/`, a nijedna nije u `models/`, `exports/` ni `simulacija/`;
   - spori: baza se pravi u `tmp_path` uvozom iz `Training/` (kao u ostalim sporim testovima, odluka 61), pa je skup iz `istrazivanje/ulazi.py` sa šest dodatnih ulaza jednak `skup_za_trening` sa `KONFIGURACIJA_MODELA` za F0 (`assert_frame_equal`). Ako `Training/` ne postoji, test se preskače, kao ostali.

## Kriterijumi prihvatanja

1. **Kod je u projektu:** `istrazivanje/` ima sve module iz zadatka 2 i `spajanje.json`; nijedan modul ne uvozi ništa iz `Nikola/` niti čita ili piše u `Nikola/`.
2. **Isti rezultati:** `docs/izvestaj/istrazivanje.csv` je bajt po bajt isti kao `Nikola/rezultati/rezultati.csv`. Provere iz zadatka 5 daju iste brojeve, a sačuvani kandidat ima iste težine kao `models/model_v4`.
3. **Izveštaj bez `Nikola/`:** u `izvestaj.md` i `izvestaj.docx` nema reči „Nikola“. Svaki broj koji je imao oznaku [N] nalazi se u novom izvoru.
4. **`istrazivanje.md`:** nema promptova, provere izolacije ni pominjanja alata; „Kako ponoviti“ radi sa novim putanjama (bar provere i jedno pokretanje iz zadatka 5 su pokrenuti tim komandama).
5. **Odluka 59:** testovi iz zadatka 8 prolaze. Baza projekta i `models/` su posle svih pokretanja isti kao na početku (SHA-256).
6. **Testovi:** `.venv\Scripts\python -m pytest` i `.venv\Scripts\python -m pytest -m spori` prolaze u celosti.
7. **Netaknuto:** SHA-256 svih fajlova u `Nikola/`, `models/` i `data/potrosnja.db` isti je kao na početku; `git diff --stat` pokazuje samo fajlove iz odeljka „Fajlovi“ (`docs/` još nije u gitu, pa se izmene u njemu navode po vremenu izmene).

## Van opsega

- Ponovno pokretanje celog istraživanja (oko 2 h); dovoljne su provere iz zadatka 5.
- Novi kandidati, dropout (odluka 46) i ansambl (odluka 47).
- Izmene `services/`, `app.py`, `eksperimenti.py`, `alati/` i postojećih testova.
- `.gitignore` osim reda za `istrazivanje/radni/`; `requirements.txt`, README, `Training/` u gitu i sve ostalo iz faze 12.
- Brisanje ili menjanje `Nikola/`.
- Commit.

## Predaja

*(popunjava agent)*

**Urađeno (12. 12. 2026).** Kod istraživanja je u `istrazivanje/` (16 modula, `spajanje.json`, `README.md`) i radi nad kopijom baze projekta u `istrazivanje/radni/`. `docs/izvestaj/istrazivanje.csv` je bajt po bajt kopija `Nikola/rezultati/rezultati.csv`. Sedam izveštaja u `docs/izvestaj/istrazivanje/` napravio je nov kod, bez treninga. `istrazivanje.md` je sređen `IZVESTAJ.md`, a izveštaj projekta citira `[I]` umesto `[N]`. Provere iz zadatka 5 daju iste brojeve, a sačuvani kandidat ima težine bit po bit iste kao `models/model_v4`. Testovi: `pytest` 395 prošlo, `pytest -m spori` 24 prošlo. `Nikola/`, `models/` i `data/potrosnja.db` imaju isti SHA-256 kao na početku (704 fajla).

**Potvrđeno sa korisnikom** (pitanja 46 i 47 u planu):

- **Odluka 62** (pitanje 46): ugovor, odeljak 8, upućuje na `istrazivanje/ulazi.py` umesto na `Nikola/lab/ulazi.py`. Status ugovora sada glasi „dopunjen odlukama 33–36, 39, 41, 49–51 i 62“.
- **Pitanje 47** (izbor A): u `izvestaj.md` i `izvestaj.docx` „551 početku“ je ispravljeno u „550 početaka“ (275 dana F0–F3 i avgusta × 2 sata; videti ispod). Ne menja nijednu odluku.

**Kod (`istrazivanje/`), po izboru:**

- **Putanje** su samo u `okruzenje.py`. Koren je roditelj foldera `istrazivanje/`, a radni folder `istrazivanje/radni/` (u `.gitignore`). Izveštaji idu u `docs/izvestaj/istrazivanje/` (pomoćna funkcija `izvestaj(ime)`), registar spojeva u `istrazivanje/spajanje.json`, a sačuvani kandidat u `radni/modeli/`. Sve izlazne putanje su u `IZLAZNE_PUTANJE`, i test proverava da nijedna nije u `models/`, `exports/` ni `simulacija/`.
- **Baza: kopija, ne otvaranje samo za čitanje.** `pripremi_kopiju_baze()` pravi `radni/data/potrosnja.db` iz `data/potrosnja.db` ako kopije nema. Ako se SHA-256 razlikuje, skript se prekida porukom. Razlozi: `services.putanje.otvori` (pa i `otvori_bazu` sa `CREATE TABLE IF NOT EXISTS`) radi bez izmene, aplikacija ne može da promeni bazu dok istraživanje radi, a obrazac je isti kao u `Nikola/`. Bazu projekta istraživanje samo kopira i hešira, ne otvara je. Posle svih pokretanja kopija ima isti SHA-256 kao baza projekta.
- **Privremeni CSV: promenljiva okruženja `ISTRAZIVANJE_CSV`**, a ne opcija komandne linije. Razlog: CSV čitaju i pišu `pokreni`, `simulacija`, `sacuvaj`, `sazetak`, `spajanje` i ostali. Jedna promenljiva važi za sve, bez nove opcije u svakom skriptu, a logika skriptova ostaje ista. Promenljiva se prihvata samo za `.csv` unutar `istrazivanje/radni/`, inače `SystemExit`. Prognoze po satu tada idu u `<ime>_prognoze/` pored tog CSV-a, pa se kopirane prognoze ne prepisuju, a nove se mogu porediti sa njima. Uz prazan CSV broj epoha za avgust i simulaciju se zadaje (`--epohe 18`).
- **Uklonjeno:** `sys.dont_write_bytecode`, `PYTHONDONTWRITEBYTECODE` i `-B` u komandama. Služili su samo tome da `Nikola/` ne piše `__pycache__` u `services/` i `data_access/`; sada je istraživanje deo projekta, a `__pycache__/` je u `.gitignore`. Iz docstringova su uklonjeni promptovi, „korak N“ (naslov `spajanje.md` je sada „Pohlepno spajanje“; kolona „Korak“ i imena `S01_…` označavaju korak spajanja i ostaju) i putanje `Nikola/`. Imena kandidata, kolone CSV-a i logika treninga i ocene nisu menjani.
- **Dodato (nije menjalo CSV):**
  - `provere.py --curenje <kandidat> --svi-dani`: provera curenja na 550 početaka. Stari izveštaj ju je navodio, ali kod za nju nije postojao. K1d, K2 (24 h i 72 h), K4b, K4c i konačni kandidat prolaze;
  - `dani_praznika.py`: tabela „Labor Day po seedu“ (MAPE i pristrasnost dana, jedna decimala). Izveštaj projekta (odeljak 6.4) navodi vrednosti po seedu, a stari izveštaj je imao samo proseke.
- **`analiza_gresaka.py`** više ne dodaje ručno pisane zaključke (`analiza_zakljucci.md`): taj fajl nije među fajlovima faze i pominje prompt. Zaključci su u `istrazivanje.md`, odeljak 4.

**Provere iz zadatka 5** (komande iz `istrazivanje.md`, odeljak 10, u PowerShellu, iz korena):

| Provera | Rezultat |
|---|---|
| `provere.py` | 10 perioda jednako `skup_za_trening`; osnova prolazi proveru curenja, `potrosnja(t − 24 h)` pada (144 sata); `proba_opcija` radi (15 s) |
| `osnova` F0 seed 42 | 5,2951 %, epoha 33, MAE 147,777 |
| `M_S05_256_128_b256` F0 seed 42 | 2,7271 %, epoha 15, MAE 75,976 |
| `M_S05_256_128_b256` avgust seed 42 (18 epoha) | 2,0754 %, MAE 58,746 |
| simulacija seed 42 (18 epoha) | 2,7195 %, MAE 79,759, po danima 1,34 / 2,46 / 3,19 / 2,06 / 4,31 / 4,66 / 1,02 % |
| `sacuvaj.py` (podrazumevani CSV, medijana 18 iz njega) | 29.312 primera; težine bit po bit iste kao `models/model_v4` i kao `Nikola/modeli/kandidat_…`; skaler: `mean_` i `scale_` najviše 1,8·10⁻¹⁵ od `model_v4` (od kandidata u `Nikola/` 0); delilac isti (2.442,5911954891253) |

Četiri nova reda u `radni/provera.csv` jednaka su redovima u `istrazivanje.csv` u svim kolonama osim `vreme` i `trajanje_s`, a nove prognoze po satu su bajt po bajt iste kao kopirane. Razlike nema, pa nema ni šta da se objašnjava. `var_` skalera se od `model_v4` razlikuje do 1,4·10⁻¹⁴. Taj atribut se ne koristi u transformaciji, a izveštaj govori o parametrima skaliranja (`mean_`, `scale_`).

**Generisani izveštaji prema `Nikola/rezultati/`:**

- `rezultati.md`, `ansambli.md`, `tabele_izvestaja.md`: isti, osim reda „Generisano skriptom …“ (nova putanja);
- `spajanje.md`: isti osim naslova i reda „Generisano …“. `spajanje.py` je uz pun CSV samo prepisao `spajanje.json`; SHA-256 je isti kao pre pokretanja i kao u `Nikola/`;
- `analiza_gresaka.md`: tabele iste; nema ručnih zaključaka (gore); grafik je u `radni/grafici/`;
- `curenje.csv` (`serija.py` za 23 kandidata, redom kao u originalu; treninzi se preskaču): isti osim kolone `vreme`;
- `dani_praznika.md`: stari fajl je bio prepisan pokretanjem sa drugim kandidatima (`K2_temp_sr_24h_72h`, `S05_…`). Novi je napravljen komandom iz „Kako ponoviti“ (`osnova K6 K4c M_S05`), i njegova tabela je jednaka tabeli u `IZVESTAJ.md`, odeljak 5. Dodata je tabela po seedu.

**`istrazivanje.md` prema `IZVESTAJ.md`:** odeljci 1–7 su sadržinski isti, sa putanjama projekta. Promene:

- „Korak 6/7/8“ su „Spajanje“, „Dopunska ocena“ i „Čuvanje konačnog kandidata“;
- K9 je opisan bez upućivanja na prompt;
- `poredjenje_gb.py` je izostavljen;
- ispravljena su dva zaokruživanja iz `dani_praznika.md` po seedu: Labor Day 2019 seed 43 je 12,1 (tačno 12,147; ranije 12,2), a 2020 seed 44 +2,3 (tačno 2,346; ranije +2,4). Odluka 45 i izveštaj projekta već imaju 12,1 i +2,3;
- „551“ u odeljku 7 je 550, kao u odeljku 5.

Odeljak 8 je napomena o fazi 10, odeljak 9 ima odluke 44–48 umesto otvorenih pitanja, odeljak 10 (izolacija) je uklonjen, a „Kako ponoviti“ je sada odeljak 10, sa novim komandama i proverom ponovljivosti.

**Izveštaj projekta:** oznaka `[N]` je zamenjena oznakom `[I]` (26 mesta, uključujući `[I, E]` i `[M, I]`), uz nov opis izvora. Rečenica u odeljku 4.2 sada navodi nove putanje (`Nikola/` se pominjao samo u opisu izvora i u 4.2). Svaki broj sa `[N]` je pronađen u novom izvoru: F0, F1–F3, test i prozori su u `rezultati.md` i `tabele_izvestaja.md`; Δtemp, 7. 6. i korelacija u `analiza_gresaka.md`; spajanje i dropout u `spajanje.md`; ansambl u `ansambli.md`; Labor Day po seedu u `dani_praznika.md`; simulacija po seedu i skaler u `istrazivanje.md`, odeljak 7, i u CSV-u; 550 u `istrazivanje.md`. `izvestaj.docx` je napravljen ponovo (`pandoc izvestaj.md -o izvestaj.docx --shift-heading-level-by=-1 --reference-doc=<kopija starog izvestaj.docx>`). A4, fontovi (Arial, Calibri, Consolas) i polje PAGE u podnožju su ostali; 17 tabela, 490 pasusa i isti stilovi kao ranije; nema reči „Nikola“ ni oznake `[N]`.

**Testovi** (`tests/test_istrazivanje.py`; 42 brza, 2 spora):

- svi moduli i `spajanje.json` postoje, a nijedan modul ne pominje `Nikola`;
- `app.py`, `eksperimenti.py`, `services/` i `data_access/` ne uvoze ni `istrazivanje` ni ime ijednog modula iz `istrazivanje/`;
- izlazne putanje i `ISTRAZIVANJE_CSV` se proveravaju u zasebnom procesu, jer uvoz `okruzenje` menja `sys.path`. CSV van radnog foldera se odbija;
- kopija baze: pravi se, ista kopija prolazi, a različita ili nedostajuća baza prekida skript; baza projekta se ne dira;
- spori: baza iz `Training/` u `tmp_path`, pa `ulazi.skup` sa šest dodatnih ulaza prema `skup_za_trening(KONFIGURACIJA_MODELA)` za F0 trening i validaciju (`assert_frame_equal`, `rtol` 1e-12).

**Kriterijumi:**

| # | Ishod |
|---|---|
| 1 | **Prolazi.** 16 modula i `spajanje.json`; nijedan ne pominje niti uvozi `Nikola` (test). |
| 2 | **Prolazi.** CSV bajt po bajt isti (`cmp`, SHA-256 `266b4eda…`); provere iz zadatka 5 iste do poslednje decimale; težine bit po bit iste kao `model_v4`. |
| 3 | **Prolazi.** `izvestaj.md` i `izvestaj.docx` nemaju „Nikola“; brojevi su u novom izvoru (gore), uz ispravku 551 → 550 (pitanje 47). |
| 4 | **Prolazi.** Bez promptova, izolacije i pominjanja alata (pretraga reči). `provere.py`, četiri pokretanja iz zadatka 5, `sacuvaj.py`, `serija.py`, `spajanje.py` i izveštaji su pokrenuti komandama iz odeljka 10. |
| 5 | **Prolazi.** Testovi slojeva i putanja prolaze. `data/potrosnja.db` i `models/` posle svih pokretanja imaju isti SHA-256. |
| 6 | **Prolazi.** `pytest`: 395 prošlo (2 min 17 s); `pytest -m spori`: 24 prošlo (2 min 15 s). |
| 7 | **Prolazi.** SHA-256 704 fajla u `Nikola/`, `models/` i `data/potrosnja.db` isti kao na početku. `git diff --stat`: samo `.gitignore` (+1 red); novi su `istrazivanje/` i `tests/test_istrazivanje.py` (`README.md` u korenu je bio nov pre faze). U `docs/` su posle početka menjani samo: `faze/ugovor.md`, `plan-rada.md`, `izvestaj/izvestaj.md`, `izvestaj/izvestaj.docx`, nov `izvestaj/istrazivanje.csv`, `istrazivanje.md` i sedam fajlova u `izvestaj/istrazivanje/`, i ovaj fajl. |

**Napomene za fazu 12:**

- U repozitorijumu treba da budu `istrazivanje/` bez `radni/` (u `.gitignore`), `docs/izvestaj/istrazivanje.csv`, `istrazivanje.md` i `docs/izvestaj/istrazivanje/`.
- Posle preuzimanja istraživanje traži `data/potrosnja.db` (pravi je `alati/pripremi_bazu.py`). Kopija baze se pravi iz nje, pa SHA-256 nove baze ne mora biti isti kao ovde, jer se razlikuju npr. vremena uvoza u dnevniku. Provere iz zadatka 5 i `provere.py` rade bez prognoza po satu, pa su dobra provera „preuzmi i pokreni“.
- `analiza_gresaka.py`, `ansambli.py`, `dani_praznika.py` i `tabele_izvestaja.py` čitaju prognoze po satu iz `radni/prognoze/`, koje nisu u repozitorijumu (odluka 53). U preuzetom projektu ih prave tek `pokreni.py` i `simulacija.py`, za ceo CSV oko 2 h; `sazetak.py` i `spajanje.py` rade i bez njih. To piše u `istrazivanje.md`, odeljak 10.
- `Nikola/` se i dalje pominje u istorijskim tekstovima plana (odluke 44, 49 i 53, pitanja 26–37) i u fajlovima faza 10–12. To nije menjano.

## Provera

*(popunjava agent nezavisne provere u novoj sesiji, odluka 22; ne menja kod ni testove)*

**Provereno 12. 12. 2026.** Pre i posle svih pokretanja sačuvan je SHA-256 704 fajla (`Nikola/`, `models/`, `data/potrosnja.db`).

| # | Kako je provereno | Ishod |
|---|---|---|
| 1 | `istrazivanje/` ima svih 16 modula, `spajanje.json` (isti kao `Nikola/rezultati/spajanje.json`) i `README.md`; pretraga „Nikola“ u `istrazivanje/` ne nalazi ništa; izlazne putanje su samo u `okruzenje.py` | prolazi |
| 2 | `cmp` `istrazivanje.csv` / `Nikola/rezultati/rezultati.csv`: isti. Komande iz `istrazivanje.md`, odeljak 10, sa sopstvenim privremenim CSV-om u `radni/`: `provere.py` (10 perioda jednako, curenje u oba smera, opcije), osnova F0 5,2951 % / epoha 33, konačni F0 2,7271 % / epoha 15, avgust 2,0754 %, simulacija 2,7195 % (MAE 79,8; dani 1,34 … 1,02); četiri reda jednaka redovima u `istrazivanje.csv` u svim kolonama osim `vreme` i `trajanje_s`. `sacuvaj.py` u novo ime: težine bit po bit iste kao `models/model_v4`, `mean_` i `scale_` do 1,8·10⁻¹⁵, delilac isti | prolazi |
| 3 | `izvestaj.md` i `word/*.xml` iz `izvestaj.docx`: nema „Nikola“ ni `[N]`; `[I]` 23, `[I, E]` 2, `[M, I]` 1 u oba fajla; A4, Arial/Calibri/Consolas, PAGE u podnožju. Brojevi sa `[I]` (F0–F3, 4,89, 74,2/148,0, prozori, Δtemp 5,85/6,76, 7. 6., 72 h, spajanje 3,24, Labor Day po seedu, simulacija po seedu, ansambl 2,39, 550, skaler) pronađeni u `istrazivanje.md` ili `docs/izvestaj/istrazivanje/` | prolazi |
| 4 | Pretraga „prompt“, „izolac“, alata i „korak“ u `istrazivanje.md`, `istrazivanje/` i generisanim izveštajima: ostaje samo „Korak“ kao korak spajanja i korak u „Kako ponoviti“; odeljci 8–10 prema zadatku 4; razlike generisanih izveštaja prema `Nikola/rezultati/` su one navedene u „Predaja“ | prolazi |
| 5 | Testovi iz zadatka 8 prolaze; posle svih pokretanja SHA-256 baze projekta, kopije u `radni/data/` i `models/` isti kao na početku | prolazi |
| 6 | `pytest`: 395 prošlo (2 min 46 s); `pytest -m spori`: 24 prošlo (2 min 30 s) | prolazi |
| 7 | SHA-256 704 fajla isti; `git diff --stat`: samo `.gitignore` (+1 red `istrazivanje/radni/`); novi `istrazivanje/` i `tests/test_istrazivanje.py` (`README.md` u korenu postoji od ranije); `services/`, `data_access/`, `app.py`, `eksperimenti.py`, `alati/` i stari testovi bez izmena; ugovor, odeljak 8, upućuje na `istrazivanje/ulazi.py` (odluka 62) | prolazi |

**Primećeni problemi:** nema. Privremeni fajlovi provere (`radni/provera_nezavisna*`, `radni/modeli/kandidat_provera_nezavisna/`) obrisani su posle poređenja.

## Ručna provera

*(korisnik lično; posle nje korisnik pravi commit faze)*

- [ ] Pročitati `docs/izvestaj/istrazivanje.md` u celini.
- [ ] U izveštaju projekta proveriti da izvori brojeva o novom modelu upućuju na `docs/izvestaj/istrazivanje*`.
- [ ] Pokrenuti jednu komandu iz „Kako ponoviti“ (npr. `provere.py`).
