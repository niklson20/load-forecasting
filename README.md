# Prognoza potrošnje električne energije

Predmetni projekat iz predmeta Inteligentni softverski infrastrukturni sistemi (ISIS, 2026). Tekst zadatka je u fajlu [Projektni zadatak ISIS 2026.md](Projektni%20zadatak%20ISIS%202026.md).

Aplikacija pravi satnu prognozu potrošnje električne energije za jedan do sedam dana unapred (najviše 168 sati) pomoću neuronske mreže. Podatke o potrošnji i vremenu uvozi iz sirovih CSV fajlova, čisti ih i čuva u SQLite bazi na satnom nivou. Iz baze trenira model, pravi prognozu, upisuje je u bazu i prikazuje tabelom i grafikom, uz izvoz u CSV. Na odbrani popunjava dostavljeni obrazac sa 168 prognoziranih vrednosti.

Repozitorijum sadrži kod, finalni model `model_v4`, izveštaj i dokumentaciju o tome kako je projekat nastao. Podaci za trening (folder `Training/`) nisu u repozitorijumu; posle preuzimanja ih treba dodati (odeljak „Prvo pokretanje“).

## Sadržaj repozitorijuma

```
app.py                  korisnički interfejs (Streamlit); poziva samo servisni sloj
eksperimenti.py         eksperimenti za izbor modela; poziva iste servise kao aplikacija
services/               servisni sloj: uvoz i čišćenje, priprema podataka, trening, prognoza, izvoz, obrazac
data_access/            pristup bazi: šema i sve funkcije čitanja i pisanja
alati/                  pomoćni skriptovi: pravljenje baze, priprema simulacije odbrane, profilisanje podataka
istrazivanje/           kod istraživanja iz kog je nastao model_v4
tests/                  pytest testovi (brzi i spori)
models/model_v4/        finalni model: model.keras, scaler.joblib, info.json
docs/
  izvestaj/             izveštaj (izvestaj.md, izvestaj.docx), kontrolna lista za odbranu i izvori brojeva iz izveštaja
  plan-rada.md          plan rada sa svim donetim odlukama
  faze/                 faze implementacije, ugovor između faza i zapisnici provere svake faze
requirements.txt        tačne verzije biblioteka
pytest.ini              podešavanje testova
```

Slojevi aplikacije: `app.py` i `eksperimenti.py` pozivaju samo `services/`, a samo `data_access/` radi sa bazom. Posle uvoza se podaci za trening i prognozu čitaju isključivo iz baze. Pravila slojeva proverava test `tests/test_slojevi.py`.

## Zahtevi

- Python 3.13 (projekat je rađen sa 3.13.2).
- Biblioteke iz `requirements.txt`, sa tačnim verzijama. Iste verzije daju isti model pri ponovljenom treningu.

Instalacija u novo virtuelno okruženje, iz korena projekta:

```
python -m venv .venv
.venv\Scripts\activate              (Windows)
source .venv/bin/activate           (Linux, macOS)
pip install -r requirements.txt
```

Sve komande ispod pokreću se iz korena projekta, sa aktiviranim okruženjem.

## Prvo pokretanje

Podaci za trening nisu u repozitorijumu. Folder `Training/` sa podacima sa predmeta stavlja se u koren projekta, sa podfolderima `Load Data` (1.329 dnevnih fajlova potrošnje, `YYYYMM/YYYYMMDD_load.csv`) i `Weather Data` (četiri meteo fajla, `weather_2018.csv` … `weather_2021.csv`). Folder može biti i na drugom mestu; tada se navodi opcijom `--training`.

Baza nije u repozitorijumu. Pravi se jednom komandom iz foldera `Training/`:

```
python alati/pripremi_bazu.py
```

Skript uvozi sve fajlove potrošnje i sva četiri meteo fajla preko istog servisa za uvoz kao aplikacija, pa baza prolazi isto čišćenje i ima isti dnevnik uvoza. Traje desetak sekundi i na kraju ispisuje broj fajlova, broj upisanih sati i brojeve čišćenja (odbačene, popunjene i prazne vrednosti), kao i period podataka u bazi (1. 1. 2018 – 30. 8. 2021). Ako baza već postoji, skript je ne menja; `python alati/pripremi_bazu.py --zameni` pravi novu bazu umesto nje, a `models/` i `exports/` ne dira. Opcije: `python alati/pripremi_bazu.py --help`.

Zatim se pokreće aplikacija:

```
streamlit run app.py
```

Aplikacija se otvara u pregledaču i ima četiri kartice:

1. **Uvoz:** izbor CSV fajlova potrošnje (pojedinačno ili ceo folder) i meteoroloških fajlova; prikaz perioda podataka u bazi i dnevnika uvoza.
2. **Trening:** period treninga, opcioni period validacije i hiperparametri. Svaki trening pravi novu verziju modela.
3. **Prognoza:** izbor verzije modela, početnog datuma i broja dana (1–7). Prognoza se upisuje u bazu i automatski izvozi u `exports/`. Ovde se popunjava i obrazac za odbranu.
4. **Prikaz:** prognoze za izabrani period, tabelom i grafikom, sa izvozom u CSV; ako postoji ostvarena potrošnja, uporedo sa njom, uz MAPE i MAE.

Drugi način pravljenja baze je kartica „Uvoz“: izabrati sve fajlove iz `Training/Load Data` (ili ceo folder), pa sva četiri fajla iz `Training/Weather Data`. Rezultat je ista baza.

Radni folder se bira u bočnoj traci; podrazumevano je to koren projekta. U njemu aplikacija drži `data/potrosnja.db`, `models/` i `exports/`.

## Prognoza i odbrana

Posle pravljenja baze prognoza radi odmah, bez treninga, sa modelom `model_v4` (u listi „Verzija modela“ prikazan kao „v4 — 2018 — 30.8.2021“). Na primer, prognoza od 24. 8. 2021, za 7 dana, daje 168 sati.

Podaci u bazi se završavaju 30. 8. 2021, pa je podrazumevani početak prognoze 31. 8. 2021. Za tu sedmicu meteorološki podaci stižu tek na odbrani, u folderu `Test/` (`weather_test.csv` i `forecast_template.csv`), koji nije u repozitorijumu. Bez njih aplikacija odbija prognozu od 31. 8. porukom da meteorološki podaci postoje do 30. 8. 2021. 23:00. Tok na odbrani:

1. kartica „Uvoz“: uvesti `Test/weather_test.csv` kao meteorološki fajl;
2. kartica „Prognoza“: izabrati „v4 — 2018 — 30.8.2021“, početni datum 31. 8. 2021, 7 dana, pa pokrenuti prognozu;
3. odeljak „Popunjavanje obrasca“ ispod prognoze: izabrati `Test/forecast_template.csv`, upisati naziv izlaznog fajla (`Prezime_Ime_BrojIndeksa.csv`) i popuniti obrazac. Fajl se čuva u `exports/` i može se preuzeti dugmetom.

Detaljan tok, očekivane poruke i šta raditi ako nešto ne ide su u [docs/izvestaj/kontrolna-lista-odbrane.md](docs/izvestaj/kontrolna-lista-odbrane.md).

## Model

`model_v4` je višeslojni perceptron (Keras): 21 ulaz, dva skrivena sloja sa 256 i 128 neurona (`relu`) i jedan izlaz, potrošnja u ciljanom satu. Funkcija gubitka je `mape`. Trening: 1. 1. 2018 – 30. 8. 2021, bez korona-perioda (15. 3 – 31. 5. 2020), 18 epoha, batch 256, stopa učenja 0,001, seed 42, 29.312 satnih primera.

Ulazi za svaki sat prognoze:

- **osnovnih 15:** sat, dan u sedmici i mesec (sinus i kosinus), vikend, praznik i polupraznik (američki kalendar, jer su podaci iz SAD), potrošnja u istom satu pre 7 dana i meteorološki podaci za taj sat (`temp`, `feelslike`, `dew`, `humidity`, `uvindex`);
- **dodatnih 6:** prosek temperature za 24 h i za 72 h unazad, prosečna temperatura dana pre 7 dana, razlika temperature prema istom satu pre 7 dana, potrošnja pre 14 dana i prosek potrošnje za četiri sedmice unazad.

Svi ulazi su poznati za svih 168 sati prognoze, pa prognoza nije rekurzivna. Ulazi se skaliraju `StandardScaler`-om, a izlaz se samo deli prosečnom potrošnjom iz treninga.

Glavni rezultati (MAPE), iz [izveštaja](docs/izvestaj/izvestaj.md):

| Ocena | `model_v4` | Raniji `model_v3` | Naivna prognoza („isti sat pre 7 dana“) |
|---|---:|---:|---:|
| Validacija, 1. 6 – 31. 7. 2021 | 2,71 % | 5,41 % | 17,07 % |
| Test, 1–30. 8. 2021 | 2,64 % (dopunska ocena) | 5,33 % (nezavisna ocena) | 11,76 % |
| Simulacija odbrane, 24–30. 8. 2021 | 2,72 % | 4,61 % | 8,79 % |

Test je viđen pre izrade `model_v4`, pa je nezavisna ocena projekta 5,33 % za `model_v3`, a 2,64 % je dopunska ocena. Simulacija proverava tok odbrane i nije nezavisna ocena. Objašnjenja, ostale ocene i izvori svih brojeva su u izveštaju.

## Trening

Kartica „Trening“ sa podrazumevanim vrednostima ponavlja finalni trening (1. 1. 2018 – 30. 8. 2021, isti hiperparametri, seed 42). Svaki trening pravi novu verziju u sledećem slobodnom folderu, u preuzetom projektu `models/model_v5/`, i nikad ne prepisuje postojeću; aplikacija nema brisanje modela. Uz iste verzije biblioteka ponovljeni trening daje model sa istim težinama kao `model_v4`; na drugom računaru ili sa drugim verzijama moguće su male razlike.

## Eksperimenti, istraživanje i simulacija odbrane

- **Eksperimenti** (`python eksperimenti.py --help`): izbor početka treninga, hiperparametara, funkcije gubitka i meteoroloških ulaza za `model_v3`, sa tri seeda po kombinaciji. Skript ne piše u `models/`. Rezultati: `docs/izvestaj/eksperimenti.md` i `eksperimenti.csv`.
- **Istraživanje** (`istrazivanje/`): kandidati za tačniji model, ocena na četiri vremenska perioda, provera curenja i izbor dodatnih ulaza za `model_v4`. Radi nad kopijom baze u `istrazivanje/radni/`, pa baza projekta mora postojati. Opis i komande: [istrazivanje/README.md](istrazivanje/README.md); rezultati i zaključci: [docs/izvestaj/istrazivanje.md](docs/izvestaj/istrazivanje.md).
- **Simulacija odbrane** (`python alati/pripremi_simulaciju.py`): pravi zaseban radni folder `simulacija/`, sa podacima do 23. 8. 2021, meteorološkim fajlom `simulacija/Test/weather_sim.csv` za 24–30. 8. 2021 i obrascem `simulacija/Test/forecast_template.csv`. U aplikaciji se zatim kao radni folder izabere `simulacija/` i prođe ceo tok odbrane: trening sa podrazumevanim vrednostima, uvoz `weather_sim.csv`, prognoza od 24. 8, popunjavanje obrasca. Za poređenje sa stvarnom potrošnjom u kartici „Prikaz“ uvesti dnevne fajlove potrošnje 24–30. 8. 2021 iz `Training/Load Data/202108`. Baza i modeli u korenu projekta se pritom ne diraju.

## Testovi

```
python -m pytest              brzi testovi, na malim veštačkim podacima
python -m pytest -m spori     spori testovi, nad stvarnim podacima iz Training/
```

Spori testovi prave sopstvene baze iz `Training/` u privremenim folderima, pa ne zavise od baze ni modela u radnom folderu. Ako `Training/` ne postoji u korenu projekta, spori testovi se preskaču.

## Šta nije u repozitorijumu

- `Training/`: podaci sa predmeta se ne objavljuju; dodaju se posle preuzimanja (odeljak „Prvo pokretanje“).
- `data/`: baza se pravi iz `Training/` (`alati/pripremi_bazu.py` ili kartica „Uvoz“) i menja se posle svake prognoze.
- `exports/`: CSV izvozi i popunjeni obrasci koje aplikacija pravi.
- `simulacija/`: pravi ga `alati/pripremi_simulaciju.py`.
- `models/model_v1`–`model_v3`: probni i raniji modeli. U repozitorijumu je samo finalni `model_v4`, da se verzije sa sličnim opisima ne bi mešale.
- `istrazivanje/radni/`: kopija baze i veliki međurezultati istraživanja, koje kod pravi ponovo.
- Folder `Test/` sa odbrane, koji se dobija tek na odbrani.
