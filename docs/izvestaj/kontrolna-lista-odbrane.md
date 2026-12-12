# Kontrolna lista za odbranu

**Model za odbranu: `model_v4`**, u listi „Verzija modela“ prikazan kao **„v4 — 2018 — 30.8.2021“** (folder `models/model_v4/`; trening 1. 1. 2018 – 30. 8. 2021, 21 ulaz, slojevi 256 i 128, 18 epoha, seed 42, 29.312 primera).

> **Pažnja:** `model_v2` i `model_v3` imaju skoro isti opis („v2 — 2018 — 30.8.2021“, „v3 — 2018 — 30.8.2021“). `model_v2` je probni model, a `model_v3` je raniji finalni model sa 15 ulaza. Uvek gledati **v4** na početku opisa.

Natpisi pod navodnicima su doslovno iz aplikacije.

## Dan pre odbrane

- [ ] U `models/model_v4/` postoje `model.keras`, `scaler.joblib` i `info.json`. U `info.json` piše `"verzija": "model_v4"` i `"trening_do": "2021-08-30"`, a lista `"ulazi"` ima 21 ime.
- [ ] Napraviti rezervnu kopiju celog foldera projekta (sa `data/`, `models/` i `.venv/`), npr. na USB. Ništa iz `models/` ne brisati.
- [ ] Pokrenuti aplikaciju (ispod) i u kartici „Uvoz“ proveriti „Podaci u bazi“: potrošnja i meteorološki podaci od **1. 1. 2018. 00:00** do **30. 8. 2021. 23:00**.
- [ ] U kartici „Prognoza“ proveriti da je u listi „Verzija modela“ izabrano „v4 — 2018 — 30.8.2021“ i da je „Početni datum prognoze“ **31.08.2021**.
- [ ] Ne pokretati prognozu za 31. 8. pre odbrane: bez `weather_test.csv` se ionako odbija.

## Na dan odbrane, korak po korak

1. **Pokretanje.** U korenu projekta: `.venv\Scripts\streamlit run app.py`. Aplikacija se otvara u pregledaču.
2. **Radni folder.** U bočnoj traci „Radni folder“ mora biti **koren projekta** (`…\Prognoza_potrosnje`), a ne `…\simulacija`. Ispod polja piše „Baza: …\Prognoza_potrosnje\data\potrosnja.db“.
3. **Uvoz `weather_test.csv`.** Kartica „Uvoz“ → „Meteorološki fajlovi (CSV)“ → izabrati `Test/weather_test.csv` → „Uvezi meteorološke podatke“.
   - Poruka „Uvoz je završen. Broj uvezenih fajlova: 1.“
   - U tabeli „Upravo uvezeni fajlovi“: **168** sati, od **31. 8. 2021. 00:00** do **6. 9. 2021. 23:00**. Odbačene, popunjene i prazne ćelije su očekivane, jer fajl ima iste greške kao trening fajlovi.
   - „Podaci u bazi“: meteorološki podaci do 6. 9. 2021. 23:00, potrošnja i dalje do 30. 8. 2021. 23:00.
4. **Prognoza.** Kartica „Prognoza“:
   - „Verzija modela“: **„v4 — 2018 — 30.8.2021“** (proveriti ponovo, posebno ako je u međuvremenu neko pokrenuo trening);
   - „Početni datum prognoze“: **31.08.2021** (podrazumevano);
   - „Broj dana“: **7**;
   - „Pokreni prognozu“.

   Očekivano: „Prognoza je izvršena: 168 sati, od 31. 8. 2021. 00:00 do 6. 9. 2021. 23:00, model v4 — 2018 — 30.8.2021.“ Plava poruka o popunjenim meteorološkim satima je u redu. Poruke o zameni potrošnje ne bi trebalo da bude: model koristi potrošnju 3–30. 8. 2021, koja nema rupa. CSV prognoze je automatski sačuvan u `exports/`.
5. **Popunjavanje obrasca.** Ispod prognoze, odeljak „Popunjavanje obrasca“:
   - „Obrazac (forecast_template.csv)“: izabrati `Test/forecast_template.csv`;
   - „Naziv izlaznog fajla“: upisati **pravo** ime, u obliku `Prezime_Ime_BrojIndeksa.csv`, sa nastavkom `.csv`;
   - „Popuni obrazac“.

   Očekivano: „Obrazac je popunjen: 168 redova. Sačuvan je u fajl: …\exports\Prezime_Ime_BrojIndeksa.csv“. Ako obrazac sat označava krajem (01:00 … 24:00), aplikacija to kaže u plavoj napomeni i sama pomera sate; to je u redu.
6. **Provera fajla** (u Notepad-u ili PowerShell-u, **ne** u Excelu):
   - [ ] prvi red je `DateTime,Load`;
   - [ ] **168** redova podataka. U PowerShell-u: `(Import-Csv exports\Prezime_Ime_BrojIndeksa.csv).Count` daje 168;
   - [ ] kolona `DateTime` je ista kao u obrascu (isti zapis datuma, isti redosled);
   - [ ] decimalni znak je **tačka**, nijedna vrednost `Load` nije prazna, nula ni negativna (tipična satna potrošnja je otprilike 1.500–4.500).
7. **Predaja.** Predati `exports/Prezime_Ime_BrojIndeksa.csv` ili isti fajl sa dugmeta „Preuzmi popunjeni obrazac“.

## Ako nešto ne ide

| Poruka ili problem | Uzrok | Šta raditi |
|---|---|---|
| „Prognoza nije pokrenuta: meteorološki podaci postoje do 30. 8. 2021. 23:00, izaberite raniji početni datum ili uvezite meteorološke podatke za period prognoze.“ | `weather_test.csv` nije uvezen ili je uvezen u drugi radni folder | proveriti radni folder (korak 2) i uraditi korak 3 |
| „… meteorološki podaci postoje do …, izaberite manji broj dana.“ | `weather_test.csv` ne pokriva svih 168 sati | u „Upravo uvezeni fajlovi“ proveriti „od“ i „do“; aplikacija popunjava najviše 6 sati posle kraja fajla |
| „Prognoza nije pokrenuta: meteorološki podaci postoje tek od …, a model koristi i meteorološke podatke iz 7 dana prije prognoze; …“ | baza nema temperaturu iz sedmice pre prognoze; u korenu projekta se ne javlja, jer baza ima meteo podatke od 2018. | izabran je pogrešan radni folder (npr. nov, prazan); vratiti koren projekta (korak 2) |
| „Obrazac nije popunjen: za N od 168 sati obrasca nema prognoze …“ | prognoza nije pokrenuta za ceo period obrasca | poruka navodi period obrasca; pokrenuti prognozu od njegovog prvog dana, 7 dana, pa ponovo popuniti obrazac |
| Greška o nazivu izlaznog fajla | naziv nema `.csv` ili sadrži folder ili zabranjene znakove | upisati samo ime fajla, npr. `Petrovic_Petar_RA1-2024.csv` |
| Dvostruki uvoz `weather_test.csv` ili dvostruka prognoza | — | ništa se ne kvari: uvoz zamenjuje iste sate, a obrazac uzima **najnoviju** prognozu za svaki sat |
| Pogrešna verzija u prognozi | izabrana je druga verzija | izabrati v4 i ponovo pokrenuti prognozu, **pa ponovo popuniti obrazac** |

## Ako profesor pokrene trening

- Svaki trening pravi **novu** verziju (`model_v5`, `model_v6` …) u novom folderu. `model_v4` se nikad ne prepisuje, a aplikacija nema opciju brisanja modela.
- Posle novog treninga lista „Verzija modela“ podrazumevano bira **najnoviju** verziju. **Pre prognoze za predaju ručno izabrati „v4 — 2018 — 30.8.2021“.**
- Obrazac se popunjava **najnovijom prognozom** za svaki sat, bez obzira na model. Ako je profesor pokrenuo prognozu za 31. 8 – 6. 9. sa svojim modelom, pokrenuti prognozu sa v4 **neposredno pre** popunjavanja obrasca.
- Trening sa podrazumevanim vrednostima kartice „Trening“ (1. 1. 2018 – 30. 8. 2021, 256 i 128 neurona, 18 epoha, batch 256, stopa 0,001, `relu`, `mape`, bez validacije) ponavlja finalni trening i traje kraće od pola minuta. Opcioni period validacije mora biti posle kraja treninga. Za kraću demonstraciju dovoljno je smanjiti broj epoha. Poruka posle čuvanja modela je „Trening uspješno izvršen“, uz naziv nove verzije.

## Brojevi za usmeno obrazloženje

| Šta | Vrednost |
|---|---|
| MAPE na validaciji (1. 6 – 31. 7. 2021) | 2,71 % (`model_v3`: 5,41 %; naivna prognoza „isti sat pre 7 dana“: 17,07 %) |
| MAPE na tri dodatna perioda validacije (avg.–sep. 2019, avg.–sep. 2020, dec. 2020 – jan. 2021) | 2,71 % (`model_v3`: 4,89 %) |
| MAPE na testu (1–30. 8. 2021) | `model_v3`: 5,33 %, **nezavisna ocena**; `model_v4`: 2,64 %, dopunska ocena, jer je test viđen pre izrade novog modela (naivna: 11,76 %) |
| Simulacija odbrane (24–30. 8. 2021, nije nezavisna ocena) | 2,72 %, N = 168 (`model_v3`: 4,61 %; naivna: 8,79 %) |
| Ulazi (21) | sat, dan u sedmici i mesec (sin/cos), vikend, praznik, polupraznik, potrošnja pre 7 dana, `temp`, `feelslike`, `dew`, `humidity`, `uvindex`; dodatno: prosek temperature za 24 h i 72 h unazad, prosečna temperatura dana pre 7 dana, razlika temperature prema istom satu pre 7 dana, potrošnja pre 14 dana, prosek potrošnje 4 sedmice unazad |
| Zašto dodatni ulazi | `model_v3` nije znao koliko se vreme promenilo od sedmice iz koje uzima potrošnju: precenjivao je posle toplih, a potcenjivao posle hladnijih sedmica |
| Praznik u sedmici odbrane | Labor Day, ponedeljak 6. 9. 2021 (`praznik` = 1). Rizik: na Labor Day 2019, sa jednim Labor Day-om u treningu, novi model je grešio oko 11 %; finalni trening ima tri |
| Pretpostavka | `weather_test.csv` sadrži izmerene vrednosti, kao trening podaci; sa vremenskom prognozom greška bi bila veća |
| Region | SAD: američki datumi promene sata, ponašanje na američkim praznicima, format `MM/DD/YYYY` |

Detalji i izvori brojeva su u izveštaju (`izvestaj.md`).
