"""Pohlepno spajanje kandidata i provera izbora mreže.

    .venv\\Scripts\\python istrazivanje\\spajanje.py

1. Delovi su svi kandidati sa statusom „potvrđeno bolji“ ili „obećavajući“ prema osnovi.
2. Početak je deo sa najmanjim prosekom MAPE-a preko F0–F3 (prosek četiri proseka foldova);
   ostali se dodaju redom po tom proseku. Dodatak se zadržava samo ako prosek preko F0–F3
   padne za bar 0,1 p. p. i F0 se ne pogorša. Preskaču se delovi čiji su dodatni ulazi već u
   spoju (bez novih opcija) i delovi koji menjaju opciju koju je spoj već promenio.
3. Na konačnom spoju se probaju neuroni [128, 64], [128, 64, 32], [256, 128] i batch 256 i
   512; varijanta se usvaja po istom pravilu (prosek F0–F3 bar 0,1 p. p. niži, F0 ne gori).
Svaki korak ide na F0–F3 × 3 seeda; spojevi se zapisuju u `istrazivanje/spajanje.json`
(registruju se u `kandidati.KANDIDATI`), a tok odluka u
`docs/izvestaj/istrazivanje/spajanje.md`. Kombinacije koje već postoje u CSV-u rezultata se
ne treniraju ponovo, pa se uz pun CSV ovde samo ponovo pravi `spajanje.md`.
"""

from __future__ import annotations

import dataclasses
import json

import numpy as np

import okruzenje
import ocena
import pokreni
from kandidati import KANDIDATI, OSNOVNE_OPCIJE, spoji

JSON = okruzenje.SPAJANJE_JSON
MD = okruzenje.izvestaj("spajanje.md")
FOLDOVI = ("F0", "F1", "F2", "F3")
PRAG = 0.1
MREZE = [((128, 64), 256), ((128, 64), 512), ((128, 64, 32), 256), ((128, 64, 32), 512),
         ((256, 128), 256), ((256, 128), 512)]
ISKLJUCENI = {"osnova", "proba_opcija", "osnova_ponovo", "osnova_paralelno", "osnova_e100"}


def _ucitaj_json() -> list[dict]:
    return json.loads(JSON.read_text(encoding="utf-8")) if JSON.exists() else []


def _registruj(ime: str, delovi: list[str], **izmene) -> None:
    zapisi = [z for z in _ucitaj_json() if z["ime"] != ime]
    zapisi.append({"ime": ime, "delovi": delovi,
                   "izmene": {k: (list(v) if isinstance(v, tuple) else v)
                              for k, v in izmene.items()}})
    JSON.write_text(json.dumps(zapisi, ensure_ascii=False, indent=1), encoding="utf-8")
    KANDIDATI[ime] = spoji(ime, delovi, **izmene)


def _foldovi(ime: str) -> dict[str, float]:
    t = ocena.po_foldu(ocena.ucitaj_rezultate(), ime)
    return {f: float(t.loc[f, "prosek"]) for f in FOLDOVI}


def _prosek(m: dict[str, float]) -> float:
    return float(np.mean([m[f] for f in FOLDOVI]))


def _pokreni(ime: str) -> dict[str, float]:
    pokreni.main([ime])
    return _foldovi(ime)


def _promenjene_opcije(ime: str) -> set[str]:
    o = KANDIDATI[ime].opcije
    return {p.name for p in dataclasses.fields(o) if getattr(o, p.name) != getattr(OSNOVNE_OPCIJE, p.name)}


def _b(x: float, znak: bool = False) -> str:
    return (f"{x:+.2f}" if znak else f"{x:.2f}").replace(".", ",").replace("-", "−")


def main() -> None:
    df = ocena.ucitaj_rezultate()
    delovi = []
    for ime in dict.fromkeys(df["kandidat"]):
        if ime in ISKLJUCENI or ime.startswith(("S", "M_")) or ime not in KANDIDATI:
            continue
        if ocena.oceni(df, ime)["status"] in ("potvrđeno bolji", "obećavajući"):
            delovi.append((ime, _prosek(_foldovi(ime))))
    delovi.sort(key=lambda x: x[1])
    osnova = _foldovi("osnova")

    linije = ["# Pohlepno spajanje", "",
              "Generisano skriptom `istrazivanje/spajanje.py`. MAPE u %, prosek 3 seeda; „F0–F3“ = prosek "
              "četiri proseka foldova. Dodatak se zadržava ako F0–F3 padne za bar 0,1 p. p. i F0 "
              "se ne pogorša.", "",
              f"Osnova: F0 {_b(osnova['F0'])}, F0–F3 {_b(_prosek(osnova))}.", "",
              "Redosled delova (po F0–F3): " + ", ".join(f"{d} ({_b(p)})" for d, p in delovi), "",
              "| Korak | Spoj | F0 | F1 | F2 | F3 | F0–F3 | Δ F0–F3 prema trenutnom | odluka |",
              "|---|---|---|---|---|---|---|---|---|"]

    def zapisi_md():
        MD.write_text("\n".join(linije) + "\n", encoding="utf-8")

    trenutni_delovi = [delovi[0][0]]
    trenutni_ime = delovi[0][0]
    trenutno = _foldovi(trenutni_ime)
    linije.append(f"| 0 | {trenutni_ime} | " + " | ".join(_b(trenutno[f]) for f in FOLDOVI)
                  + f" | {_b(_prosek(trenutno))} | — | početak |")
    zapisi_md()

    korak = 0
    for deo, _ in delovi[1:]:
        k = KANDIDATI[deo]
        uk = KANDIDATI[trenutni_ime]
        nove_opcije = _promenjene_opcije(deo)
        if set(k.spec.dodatni) <= set(uk.spec.dodatni) and not nove_opcije:
            linije.append(f"| — | + {deo} | | | | | | | preskočen (ulazi već u spoju) |")
            continue
        if nove_opcije & _promenjene_opcije(trenutni_ime):
            linije.append(f"| — | + {deo} | | | | | | | preskočen (opcija {', '.join(nove_opcije)} "
                          "već promenjena) |")
            continue
        korak += 1
        ime = f"S{korak:02d}_{deo}"
        _registruj(ime, trenutni_delovi + [deo])
        print(f"=== korak {korak}: {KANDIDATI[ime].opis}", flush=True)
        m = _pokreni(ime)
        d = _prosek(m) - _prosek(trenutno)
        zadrzi = d <= -PRAG and m["F0"] <= trenutno["F0"]
        linije.append(f"| {korak} | {ime} = {' + '.join(trenutni_delovi + [deo])} | "
                      + " | ".join(_b(m[f]) for f in FOLDOVI)
                      + f" | {_b(_prosek(m))} | {_b(d, True)} | "
                      + ("**zadržan**" if zadrzi else "odbačen") + " |")
        zapisi_md()
        if zadrzi:
            trenutni_delovi, trenutni_ime, trenutno = trenutni_delovi + [deo], ime, m

    linije += ["", f"**Spoj posle dodavanja:** {trenutni_ime} = {' + '.join(trenutni_delovi)}; "
               f"F0 {_b(trenutno['F0'])}, F0–F3 {_b(_prosek(trenutno))}.", "",
               "## Izbor mreže na spoju", "",
               "| Varijanta | F0 | F1 | F2 | F3 | F0–F3 | Δ F0–F3 prema spoju | odluka |",
               "|---|---|---|---|---|---|---|---|"]
    zapisi_md()
    spoj_ime, spoj = trenutni_ime, trenutno
    najbolji, najbolje = spoj_ime, spoj
    for neuroni, batch in MREZE:
        o = KANDIDATI[spoj_ime].opcije
        if tuple(o.neuroni) == neuroni and o.batch == batch:
            linije.append(f"| {spoj_ime} ({list(neuroni)}, batch {batch}) | "
                          + " | ".join(_b(spoj[f]) for f in FOLDOVI)
                          + f" | {_b(_prosek(spoj))} | — | spoj |")
            continue
        ime = f"M_{spoj_ime.split('_')[0]}_{'_'.join(map(str, neuroni))}_b{batch}"
        _registruj(ime, trenutni_delovi, neuroni=neuroni, batch=batch)
        print(f"=== mreža {ime}: {KANDIDATI[ime].opis}", flush=True)
        m = _pokreni(ime)
        d = _prosek(m) - _prosek(spoj)
        usvoji = d <= -PRAG and m["F0"] <= spoj["F0"]
        linije.append(f"| {ime} ({list(neuroni)}, batch {batch}) | "
                      + " | ".join(_b(m[f]) for f in FOLDOVI)
                      + f" | {_b(_prosek(m))} | {_b(d, True)} | "
                      + ("ispunjava pravilo" if usvoji else "ne ispunjava") + " |")
        zapisi_md()
        if usvoji and _prosek(m) < _prosek(najbolje):
            najbolji, najbolje = ime, m

    s = ocena.oceni(ocena.ucitaj_rezultate(), najbolji)
    linije += ["", f"**Konačni kandidat:** {najbolji} ({KANDIDATI[najbolji].opis}); "
               f"F0 {_b(najbolje['F0'])}, F0–F3 {_b(_prosek(najbolje))}; status prema osnovi: "
               f"**{s['status']}** (uslovi 1/2/3: "
               + "/".join("da" if s.get(u) else "ne" for u in ("u1", "u2", "u3")) + ")."]
    zapisi_md()
    print("\n".join(linije))


if __name__ == "__main__":
    main()
