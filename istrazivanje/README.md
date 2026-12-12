# Istraživanje za `model_v4`

Kod istraživanja iz kog je nastao `model_v4` (odluke 44 i 53): kandidati za tačniji model od `model_v3`, ocena na četiri vremenska folda sa tri seeda, provera curenja, pohlepno spajanje, dopunska ocena na avgustu 2021 i simulacija sedmice 24–30. 8. 2021. Rezultati i zaključci su u [docs/izvestaj/istrazivanje.md](../docs/izvestaj/istrazivanje.md).

Ovo je pomoćni kod van aplikacije, kao `alati/` (odluka 59): sme da koristi `data_access` i privatne funkcije servisa i ima sopstveni trening u Kerasu. `app.py`, `eksperimenti.py` i `services/` ne uvoze ništa odavde.

## Pokretanje

Iz korena projekta, Python iz `.venv`, npr.:

```
.venv\Scripts\python istrazivanje\provere.py
.venv\Scripts\python istrazivanje\pokreni.py osnova --foldovi F0 --seedovi 42
```

Pun redosled komandi i provera ponovljivosti su u `docs/izvestaj/istrazivanje.md`, odeljak 10. Baza projekta mora postojati (`data/potrosnja.db`).

## Gde piše

| Putanja | Sadržaj |
|---|---|
| `docs/izvestaj/istrazivanje.csv` | jedan red po (kandidat, fold, seed, skup); `pokreni.py` i `simulacija.py` samo dodaju redove |
| `docs/izvestaj/istrazivanje/` | izveštaji koje prave skriptovi: `rezultati.md`, `analiza_gresaka.md`, `curenje.csv`, `spajanje.md`, `ansambli.md`, `dani_praznika.md`, `tabele_izvestaja.md` |
| `istrazivanje/spajanje.json` | registar spojenih kandidata (piše ga `spajanje.py`, čita `kandidati.py`) |
| `istrazivanje/radni/` (van gita) | kopija baze (`data/potrosnja.db`), prognoze po satu (`prognoze/`), `analiza_greske.pkl`, grafici, sačuvani kandidat (`modeli/`) |

Istraživanje ne otvara bazu projekta, već njenu kopiju u radnom folderu: kopija se pravi pri prvom pokretanju, a ako se razlikuje od `data/potrosnja.db` (SHA-256), skript se prekida. Ništa se ne piše u `models/`, `exports/` ni `simulacija/`.

Promenljiva okruženja `ISTRAZIVANJE_CSV` zadaje drugi CSV rezultata (samo unutar `istrazivanje/radni/`), za proveru ponovljivosti bez izmene `istrazivanje.csv`.

## Moduli

| Modul | Uloga |
|---|---|
| `okruzenje.py` | putanje, `sys.path`, kopija baze |
| `ulazi.py` | osnovni ulazi (isti kao `skup_za_trening`) i registar dodatnih ulaza; provera curenja |
| `trening.py` | trening i predikcija sa dodatnim opcijama (dropout, L2, težine, relativni cilj) |
| `ocena.py` | foldovi, metrike, 7-dnevni prozori, ansambl, pravilo „kandidat je bolji“ |
| `kandidati.py` | registar kandidata i spojeva |
| `pokreni.py` | trening kandidata na foldovima i seedovima |
| `provere.py` | provere okvira i provera curenja kandidata |
| `serija.py` | provera curenja, pokretanje i sažetak za više kandidata |
| `spajanje.py` | pohlepno spajanje i izbor mreže |
| `simulacija.py` | simulacija 7-dnevne prognoze 24–30. 8. 2021 |
| `sacuvaj.py` | trening konačnog kandidata postupkom finalnog modela i čuvanje u radni folder |
| `sazetak.py`, `analiza_gresaka.py`, `ansambli.py`, `tabele_izvestaja.py`, `dani_praznika.py` | izveštaji u `docs/izvestaj/istrazivanje/` |
