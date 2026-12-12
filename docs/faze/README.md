# Faze implementacije

Implementacija je podeljena na 13 faza (0–12). Svaku fazu može da uradi zaseban agent, u novoj sesiji, samo na osnovu fajlova u repozitorijumu (odluka 20 u [planu](../plan-rada.md)).

## Dokumenti

| Fajl | Sadržaj |
|---|---|
| [../plan-rada.md](../plan-rada.md) | izvor istine: nalazi o podacima i sve donete odluke |
| [ugovor.md](ugovor.md) | struktura projekta, šema baze, potpisi funkcija, tipovi i konstante koje dele sve faze |
| `faza-N-*.md` | zadatak jedne faze |

## Redosled i zavisnosti

| # | Faza | Zavisi od | Može paralelno sa |
|---|---|---|---|
| 0 | [Kostur i pristup bazi](faza-0-kostur.md) | — (ugovor je potvrđen) | 1 |
| 1 | [Profilisanje podataka](faza-1-profilisanje.md) | — | 0 |
| 2 | [Uvoz i čišćenje](faza-2-uvoz.md) | 0, 1 | 6 |
| 3 | [Skup za učenje](faza-3-skup-za-ucenje.md) | 2 | 6 |
| 4 | [Trening i verzije modela](faza-4-trening.md) | 3 | 6 |
| 5 | [Prognoza, izvoz i prikaz](faza-5-prognoza.md) | 4 | 6, 7 |
| 6 | [Korisnički interfejs](faza-6-interfejs.md) | 0 (završna provera tek posle 5) | 2–5, 7 |
| 7 | [Eksperimenti](faza-7-eksperimenti.md) | 4 | 5, 6 |
| 8 | [Odbrana i simulacija](faza-8-odbrana.md) | 5, 6, 7 | — |
| 9 | [Izveštaj i završna provera](faza-9-izvestaj.md) | 7, 8 | — |
| 10 | [Poboljšanje modela: `model_v4`](faza-10-poboljsanje-modela.md) (odluka 44) | 9 | — |
| 11 | [Istraživanje u projektu](faza-11-istrazivanje.md) (odluke 53 i 59) | 10 | — |
| 12 | [Priprema repozitorijuma](faza-12-repozitorijum.md) (odluke 52 i 54–61) | 11 | — |

Posle faze 1 i posle faze 7 korisnik donosi odluke (granice meteo kolona, pobednički eksperiment). Sledeća faza ne počinje pre toga.

Faza 8 zavisi i od faze 7: simulacija odbrane trenira model sa podrazumevanim hiperparametrima, pa oni moraju biti konačni, da bi se proverio upravo model koji se predaje.

### Preporučeni redosled

Faze se puštaju **jedna po jedna**, a svaka se završava commitom pre nego što sledeća počne. Razlog: agent provere poredi izmene sa commitom prethodne faze (`git diff --stat`), pa bi se izmene dve faze koje rade istovremeno pomešale. Izuzetak su faze 0 i 1, jer faza 1 piše samo u `alati/` i `docs/izvestaj/`.

| Korak | Faza | Šta korisnik radi posle |
|---|---|---|
| 1 | **0 i 1 paralelno**, u dve sesije | provera i ručna provera za obe; potvrda granica meteo kolona iz faze 1; commit faze 0, pa commit faze 1 |
| 2 | **2** | provera, ručna provera, commit |
| 3 | **3** | provera, ručna provera, commit |
| 4 | **4** | provera, ručna provera, commit |
| 5 | **5** | provera, ručna provera, commit |
| 6 | **6** | provera, ručna provera (prolazak kroz aplikaciju), commit |
| 7 | **7** | odluka o pobedničkoj kombinaciji, upis u plan i konstante, commit |
| 8 | **8** | provera, ručna provera (simulacija), commit |
| 9 | **9** | čitanje izveštaja, zapis verzije finalnog modela, commit |
| 10 | **10** | provera, ručna provera, trening `model_v4`, commit |
| 11 | **11** | provera, ručna provera (`istrazivanje.md`, izvori u izveštaju), commit |
| 12 | **12** | provera, ručna provera (spisak fajlova, README), commit, pa push kada korisnik odluči |

**Brža varijanta:** faza 6 radi samo na `app.py`, pa se može pustiti paralelno sa fazama 2–5. Tada se njena provera i commit rade tek posle faze 5, a provera faze 6 poredi samo `app.py` i `tests/test_app.py`.

## Tok jedne faze

Svaka faza prolazi kroz četiri koraka (odluka 22):

1. **Implementacija**, u novoj sesiji iz korena projekta:

   ```
   Implementiraj fazu N prema docs/faze/faza-N-<naziv>.md.
   ```

   Agent prvo čita lokalno uputstvo za rad u korenu, koje nije u repozitorijumu (učitava se automatski), plan, ugovor i fajl svoje faze, pa odeljke „Predaja“ faza od kojih zavisi. Na kraju popunjava „Predaja“.
2. **Nezavisna provera**, u drugoj novoj sesiji:

   ```
   Proveri fazu N prema docs/faze/faza-N-<naziv>.md.
   ```

   Agent provere nije pisao kod faze. Pokreće sve testove, sam proverava svaki kriterijum prihvatanja, proverava da su potpisi iz ugovora nepromenjeni i da su menjani samo fajlovi faze, i popunjava odeljak „Provera“. Ne menja kod ni testove; ako nešto ne prolazi, popravka ide u novu sesiju implementacije, pa se provera ponavlja.
3. **Ručna provera:** korisnik prolazi kroz listu u odeljku „Ručna provera“.
4. **Commit faze:** pravi ga korisnik (ili agent na izričit zahtev korisnika), tek posle obe provere.

Paralelne faze rade na različitim fajlovima (videti „Fajlovi“ u svakoj fazi). Ako dva agenta rade istovremeno, svaki dobija svoj git worktree ili radi na svojoj grani.

## Šablon fajla faze

Svaki fajl faze ima iste odeljke:

1. **Cilj:** šta faza daje.
2. **Preduslovi:** šta mora da postoji pre početka.
3. **Odluke koje važe:** brojevi odluka iz plana; agent ih čita u planu.
4. **Fajlovi:** šta faza pravi ili menja. Ostale fajlove ne dira.
5. **Zadaci:** šta tačno treba uraditi, sa zamkama koje su već poznate.
6. **Kriterijumi prihvatanja:** provere koje moraju da prođu pre predaje.
7. **Van opsega:** šta faza ne radi.
8. **Predaja:** popunjava agent implementacije: šta je urađeno, odstupanja, brojevi za izveštaj, napomene za sledeću fazu.
9. **Provera:** popunjava agent nezavisne provere: tabela *kriterijum | kako je provereno | ishod* i primećeni problemi.
10. **Ručna provera:** 2–3 stvari koje korisnik lično pogleda pre commita.

## Opšta pravila za sve agente

- Radi samo svoju fazu. Ako primetiš problem u drugoj fazi, zapiši ga u „Predaja“, ne popravljaj ga.
- Odluku koja nije pokrivena planom ili ugovorom ne donosi agent sam: zapiši pitanje u „Otvorena pitanja“ u planu, sa predlogom, i pitaj korisnika. Korisnik odgovara na jedno pitanje u isto vreme.
- Pre upisa nove odluke u plan proveri poslednji broj odluke; plan mogu menjati i druge sesije.
- Tvrdnje o podacima proveri na podacima pre nego što ih zapišeš.
- Pre predaje pokreni `.venv\Scripts\python -m pytest` i `.venv\Scripts\python -m pytest -m spori`; svi testovi moraju da prođu (odluka 31).
- Ne menjaj testove ranijih faza. Ako misliš da je neki pogrešan, zapiši to u „Predaja“ (odluka 31).
- Ne pravi commit dok korisnik to ne zatraži.
