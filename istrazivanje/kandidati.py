"""Registar kandidata: ime -> (opis, specifikacija ulaza, opcije treninga).

Novi kandidat = jedan red u `KANDIDATI` (i, ako treba, nova funkcija u `ulazi.REGISTAR`).
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass

import okruzenje  # noqa: F401
from trening import OSNOVNE_OPCIJE, Opcije
from ulazi import OSNOVNA_SPEC, Spec


@dataclass(frozen=True)
class Kandidat:
    ime: str
    opis: str
    spec: Spec = OSNOVNA_SPEC
    opcije: Opcije = OSNOVNE_OPCIJE


def _k(ime: str, opis: str, spec: Spec = OSNOVNA_SPEC, **opcije) -> Kandidat:
    return Kandidat(ime, opis, spec, dataclasses.replace(OSNOVNE_OPCIJE, **opcije))


KANDIDATI: dict[str, Kandidat] = {k.ime: k for k in [
    _k("osnova", "Polazni model projekta (model_v3, odluka 41)"),
    # Kratka proba da sve opcije treninga rade (2 epohe); nije kandidat za poređenje.
    _k("proba_opcija", "Proba opcija: dropout, L2, ReduceLROnPlateau, težine, relativni cilj",
       epohe=2, dropout=0.1, l2=1e-5, smanji_stopu=True, tezine="novije_12m_x2",
       cilj="relativni"),

    # --- svaki kandidat je jedna promena u odnosu na osnovu ----------------------------------
    # A. meteo
    _k("K1b_razlika_temp_7d", "temp(t) - temp(t - 168 h)",
       spec=Spec(dodatni=("razlika_temp_7d",))),
    _k("K1_temp_pre_7d", "temp(t - 168 h)", spec=Spec(dodatni=("temp_pre_7d",))),
    _k("K1d_temp_dan_pre_7d", "dnevni prosek temperature dana datum(t) - 7",
       spec=Spec(dodatni=("temp_dan_pre_7d",))),
    _k("K1c_temp_feels_pre_7d", "temp(t - 168 h) i feelslike(t - 168 h)",
       spec=Spec(dodatni=("temp_pre_7d", "feelslike_pre_7d"))),
    _k("K2_temp_sr_24h_72h", "prosek temperature za 24 h i 72 h unazad",
       spec=Spec(dodatni=("temp_sr_24h", "temp_sr_72h"))),
    _k("K2_temp_sr_72h", "prosek temperature za 72 h unazad",
       spec=Spec(dodatni=("temp_sr_72h",))),
    _k("K2b_temp_max_min_dan", "najviša i najniža temperatura kalendarskog dana sata t",
       spec=Spec(dodatni=("temp_max_dan", "temp_min_dan"))),
    _k("K3_stepen_sati_18", "cdh = max(temp - 18, 0), hdh = max(18 - temp, 0)",
       spec=Spec(dodatni=("cdh18", "hdh18"))),
    _k("K3b_stepen_sati_21", "cdh = max(temp - 21, 0), hdh = max(18 - temp, 0)",
       spec=Spec(dodatni=("cdh21", "hdh18"))),
    # B. potrošnja iz prošlosti (>= 168 h)
    _k("K4a_pre_14d", "potrošnja(t - 336 h)", spec=Spec(dodatni=("potrosnja_pre_14d",))),
    _k("K4b_prosek_4_sedmice", "prosek potrošnje t - 168, -336, -504, -672 h",
       spec=Spec(dodatni=("prosek_4_sedmice",))),
    _k("K4c_pre_14d_i_prosek", "potrošnja(t - 336 h) i prosek 4 sedmice",
       spec=Spec(dodatni=("potrosnja_pre_14d", "prosek_4_sedmice"))),
    _k("K5_dan_pre_7d", "prosek i maksimum potrošnje dana datum(t) - 7",
       spec=Spec(dodatni=("potrosnja_dan_pre_7d_prosek", "potrosnja_dan_pre_7d_max"))),
    # C. kalendar
    _k("K6_praznici_okolina", "praznik pre 7 dana, dan pre i dan posle praznika",
       spec=Spec(dodatni=("praznik_pre_7d", "dan_pre_praznika", "dan_posle_praznika"))),
    # D. cilj i trening
    _k("K7_relativni", "cilj y / potrosnja_pre_7d", cilj="relativni"),
    _k("K10a_dropout", "dropout 0,1 posle svakog skrivenog sloja", dropout=0.1),
    _k("K10b_l2_1e-5", "L2 1e-5", l2=1e-5),
    _k("K10b_l2_1e-4", "L2 1e-4", l2=1e-4),
    _k("K10c_smanji_stopu", "ReduceLROnPlateau(val_mape, 0,5, 5)", smanji_stopu=True),
    _k("K10d_lr0005_e100", "stopa 0,0005, 100 epoha", stopa_ucenja=0.0005, epohe=100),
    _k("K10e_b512", "batch 512", batch=512),
    _k("K11_tezine", "poslednjih 12 meseci treninga ×2", tezine="novije_12m_x2"),
]}


def spoji(ime: str, delovi: list[str], **izmene) -> Kandidat:
    """Kandidat koji spaja dodatne ulaze i opcije treninga datih kandidata (spajanje).

    Dodatni ulazi idu redom delova, bez ponavljanja; opcija koja se kod dela razlikuje od
    osnove prenosi se u spoj. `izmene` (npr. `neuroni`, `batch`) se primenjuju na kraju.
    """
    dodatni: list[str] = []
    opcije = {}
    for d in delovi:
        k = KANDIDATI[d]
        dodatni += [u for u in k.spec.dodatni if u not in dodatni]
        for polje in dataclasses.fields(Opcije):
            v = getattr(k.opcije, polje.name)
            if v != getattr(OSNOVNE_OPCIJE, polje.name):
                opcije[polje.name] = v
    opcije.update(izmene)
    opis = " + ".join(delovi) + "".join(f"; {k} = {v}" for k, v in izmene.items())
    return Kandidat(ime, opis, Spec(dodatni=tuple(dodatni)),
                    dataclasses.replace(OSNOVNE_OPCIJE, **opcije))


def _ucitaj_spojeve() -> None:
    """Registruje spojeve zapisane u `istrazivanje/spajanje.json` (piše ih `spajanje.py`)."""
    import json

    putanja = okruzenje.SPAJANJE_JSON
    if not putanja.exists():
        return
    for s in json.loads(putanja.read_text(encoding="utf-8")):
        izmene = {k: (tuple(v) if isinstance(v, list) else v)
                  for k, v in s.get("izmene", {}).items()}
        KANDIDATI.setdefault(s["ime"], spoji(s["ime"], s["delovi"], **izmene))


def dodaj(kandidat: Kandidat) -> Kandidat:
    """Registruje kandidata (koristi se iz drugih modula, npr. za varijante)."""
    if kandidat.ime in KANDIDATI:
        raise ValueError(f"Kandidat '{kandidat.ime}' već postoji.")
    KANDIDATI[kandidat.ime] = kandidat
    return kandidat


_ucitaj_spojeve()
