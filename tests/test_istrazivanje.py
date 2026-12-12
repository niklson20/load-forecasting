"""Testovi istraživanja u projektu (faza 11; odluke 53 i 59).

Brzi: aplikacija ne uvozi ništa iz `istrazivanje/`, izlazne putanje istraživanja su samo u
radnom folderu, `istrazivanje/spajanje.json` i `docs/izvestaj/`, kopija baze se pravi i
proverava. Spori: skup iz `istrazivanje/ulazi.py` sa šest dodatnih ulaza jednak je
`skup_za_trening` sa `KONFIGURACIJA_MODELA` (F0), na bazi uvezenoj iz `Training/`.
"""

from __future__ import annotations

import ast
import importlib
import json
import os
import subprocess
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

KOREN = Path(__file__).resolve().parents[1]
ISTRAZIVANJE = KOREN / "istrazivanje"
RADNI = ISTRAZIVANJE / "radni"
MODULI_ISTRAZIVANJA = {p.stem for p in ISTRAZIVANJE.glob("*.py")}
OCEKIVANI_MODULI = {
    "okruzenje", "ulazi", "trening", "ocena", "kandidati", "pokreni", "provere", "sazetak",
    "analiza_gresaka", "serija", "ansambli", "spajanje", "simulacija", "sacuvaj",
    "tabele_izvestaja", "dani_praznika",
}


@pytest.fixture
def uvezi_istrazivanje():
    """Uvozi module iz `istrazivanje/` (ravni uvozi, kao pri pokretanju skripta).

    Posle testa vraća `sys.path` i izbacuje uvezene module istraživanja iz `sys.modules`.
    """
    putanja = list(sys.path)
    pre = set(sys.modules)
    sys.path.insert(0, str(ISTRAZIVANJE))
    yield importlib.import_module
    sys.path[:] = putanja
    for ime in set(sys.modules) - pre:
        if ime in MODULI_ISTRAZIVANJA:
            del sys.modules[ime]


# --- kod je u projektu -----------------------------------------------------------


def test_svi_moduli_i_registar_spojeva_postoje():
    assert OCEKIVANI_MODULI <= MODULI_ISTRAZIVANJA
    spojevi = json.loads((ISTRAZIVANJE / "spajanje.json").read_text(encoding="utf-8"))
    assert "M_S05_256_128_b256" in {s["ime"] for s in spojevi}


@pytest.mark.parametrize("fajl", sorted(ISTRAZIVANJE.glob("*.py")), ids=lambda p: p.name)
def test_istrazivanje_ne_upucuje_na_licni_folder(fajl):
    assert "nikola" not in fajl.read_text(encoding="utf-8").lower()


# --- pravila slojeva (odluka 59) -------------------------------------------------


def _uvezeni_koreni(putanja: Path) -> set[str]:
    stablo = ast.parse(putanja.read_text(encoding="utf-8"))
    koreni = set()
    for cvor in ast.walk(stablo):
        if isinstance(cvor, ast.Import):
            koreni.update(alias.name.split(".")[0] for alias in cvor.names)
        elif isinstance(cvor, ast.ImportFrom) and cvor.module and cvor.level == 0:
            koreni.add(cvor.module.split(".")[0])
    return koreni


def _fajlovi_aplikacije() -> list[Path]:
    fajlovi = [KOREN / "app.py", KOREN / "eksperimenti.py"]
    fajlovi += sorted((KOREN / "services").glob("*.py"))
    fajlovi += sorted((KOREN / "data_access").glob("*.py"))
    return [f for f in fajlovi if f.exists()]


@pytest.mark.parametrize("fajl", _fajlovi_aplikacije(), ids=lambda p: f"{p.parent.name}/{p.name}")
def test_aplikacija_ne_uvozi_istrazivanje(fajl):
    zabranjeni = {"istrazivanje"} | MODULI_ISTRAZIVANJA
    uvezeni = _uvezeni_koreni(fajl) & zabranjeni
    assert not uvezeni, f"{fajl.name} uvozi iz istrazivanje/: {sorted(uvezeni)}"


# --- izlazne putanje -------------------------------------------------------------

_ISPIS_PUTANJA = (
    "import json, sys; sys.path.insert(0, r'{folder}'); import okruzenje; "
    "print(json.dumps({{'izlazne': [str(p) for p in okruzenje.IZLAZNE_PUTANJE], "
    "'csv': str(okruzenje.CSV_REZULTATA), 'prognoze': str(okruzenje.PROGNOZE)}}))"
).format(folder=ISTRAZIVANJE)


def _putanje_okruzenja(csv: str | None) -> subprocess.CompletedProcess:
    """Putanje iz `okruzenje.py` u zasebnom procesu (uvoz menja `sys.path` i izlazne tokove)."""
    env = {k: v for k, v in os.environ.items() if k != "ISTRAZIVANJE_CSV"}
    if csv is not None:
        env["ISTRAZIVANJE_CSV"] = csv
    return subprocess.run([sys.executable, "-c", _ISPIS_PUTANJA], cwd=KOREN, env=env,
                          capture_output=True, text=True, encoding="utf-8")


def _dozvoljena(p: Path) -> bool:
    dozvoljeni_folderi = (RADNI, KOREN / "docs" / "izvestaj")
    return p == ISTRAZIVANJE / "spajanje.json" or any(
        p == f or f in p.parents for f in dozvoljeni_folderi)


def _zabranjena(p: Path) -> bool:
    return any(p == KOREN / f or KOREN / f in p.parents
               for f in ("models", "exports", "simulacija"))


def test_izlazne_putanje_samo_u_radnom_folderu_spajanju_i_izvestaju():
    rez = _putanje_okruzenja(None)
    assert rez.returncode == 0, rez.stderr
    podaci = json.loads(rez.stdout.strip().splitlines()[-1])
    putanje = [Path(p).resolve() for p in podaci["izlazne"]]
    assert len(putanje) >= 8
    for p in putanje:
        assert _dozvoljena(p), p
        assert not _zabranjena(p), p
    assert Path(podaci["csv"]).resolve() == KOREN / "docs" / "izvestaj" / "istrazivanje.csv"
    assert Path(podaci["prognoze"]).resolve() == RADNI / "prognoze"


def test_privremeni_csv_u_radnom_folderu():
    rez = _putanje_okruzenja(r"istrazivanje\radni\provera.csv")
    assert rez.returncode == 0, rez.stderr
    podaci = json.loads(rez.stdout.strip().splitlines()[-1])
    assert Path(podaci["csv"]).resolve() == RADNI / "provera.csv"
    assert Path(podaci["prognoze"]).resolve() == RADNI / "provera_prognoze"
    for p in podaci["izlazne"]:
        assert _dozvoljena(Path(p).resolve()) and not _zabranjena(Path(p).resolve()), p


@pytest.mark.parametrize("csv", [
    "docs/izvestaj/drugi.csv",
    "models/rezultati.csv",
    "istrazivanje/radni/rezultati.txt",
    "istrazivanje/radni/../../exports/r.csv",
])
def test_privremeni_csv_van_radnog_foldera_se_odbija(csv):
    rez = _putanje_okruzenja(csv)
    assert rez.returncode != 0
    assert "ISTRAZIVANJE_CSV" in rez.stderr


# --- kopija baze (odluka 59) -------------------------------------------------------


def test_kopija_baze_se_pravi_i_proverava(uvezi_istrazivanje, tmp_path, monkeypatch):
    okruzenje = uvezi_istrazivanje("okruzenje")
    projekat = tmp_path / "data" / "potrosnja.db"
    kopija = tmp_path / "radni" / "data" / "potrosnja.db"
    projekat.parent.mkdir(parents=True)
    projekat.write_bytes(b"baza projekta")
    monkeypatch.setattr(okruzenje, "BAZA_PROJEKTA", projekat)
    monkeypatch.setattr(okruzenje, "BAZA_KOPIJA", kopija)

    assert okruzenje.pripremi_kopiju_baze() == kopija
    assert kopija.read_bytes() == b"baza projekta"
    okruzenje.pripremi_kopiju_baze()                    # ista kopija: prolazi bez izmene
    assert projekat.read_bytes() == b"baza projekta"

    kopija.write_bytes(b"druga baza")
    with pytest.raises(SystemExit, match="razlikuje"):
        okruzenje.pripremi_kopiju_baze()
    assert projekat.read_bytes() == b"baza projekta"   # baza projekta se ne dira

    projekat.unlink()
    with pytest.raises(SystemExit, match="Nema baze projekta"):
        okruzenje.pripremi_kopiju_baze()


def test_konacni_kandidat_ima_dodatne_ulaze_projekta(uvezi_istrazivanje):
    from services.konfiguracija import KONFIGURACIJA_MODELA

    kandidati = uvezi_istrazivanje("kandidati")
    k = kandidati.KANDIDATI["M_S05_256_128_b256"]
    assert k.spec.dodatni == tuple(KONFIGURACIJA_MODELA["dodatni_ulazi"])
    assert list(k.spec.meteo_ulazi) == list(KONFIGURACIJA_MODELA["meteo_ulazi"])
    assert k.opcije.neuroni == (256, 128) and k.opcije.batch == 256


# --- stvarni podaci (marker spori) ---------------------------------------------------


@pytest.fixture(scope="module")
def stvarna_baza(tmp_path_factory):
    """Baza sa celim `Training/` skupom u `tmp_path`, uvezena kroz servis za uvoz (odluka 61)."""
    training = KOREN / "Training"
    if not training.is_dir():
        pytest.skip("Folder Training/ ne postoji.")
    from services import uvoz
    from services.putanje import otvori

    conn = otvori(tmp_path_factory.mktemp("istrazivanje_baza"))
    uvoz.uvezi_potrosnju(conn, uvoz.fajlovi_potrosnje_iz_foldera(training / "Load Data"))
    uvoz.uvezi_meteo(conn, sorted((training / "Weather Data").glob("*.csv")))
    yield conn
    conn.close()


@pytest.mark.spori
@pytest.mark.parametrize("od, do", [(date(2018, 1, 1), date(2021, 5, 31)),
                                    (date(2021, 6, 1), date(2021, 7, 31))],
                         ids=["F0_trening", "F0_validacija"])
def test_spori_skup_istrazivanja_jednak_skupu_za_trening(stvarna_baza, uvezi_istrazivanje,
                                                         od, do):
    from services import priprema
    from services.konfiguracija import KONFIGURACIJA_MODELA

    ulazi = uvezi_istrazivanje("ulazi")
    spec = ulazi.Spec(dodatni=tuple(KONFIGURACIJA_MODELA["dodatni_ulazi"]))
    podaci = ulazi.ucitaj_podatke(stvarna_baza)
    X1, y1 = ulazi.skup(podaci, od, do, spec)
    X0, y0 = priprema.skup_za_trening(stvarna_baza, od, do, KONFIGURACIJA_MODELA, "US")

    assert list(X1.columns) == priprema.lista_ulaza(KONFIGURACIJA_MODELA)
    # proseci temperature se u istraživanju i u projektu sabiraju drugim redom (razlika ~1e-14)
    pd.testing.assert_frame_equal(X1, X0, check_exact=False, rtol=1e-12, atol=1e-10)
    pd.testing.assert_series_equal(y1, y0)
