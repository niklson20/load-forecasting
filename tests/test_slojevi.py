"""Provera pravila slojeva (odluke 24 i 25; ugovor, odeljak 2)."""

import ast
from pathlib import Path

import pytest

KOREN = Path(__file__).resolve().parents[1]


def _python_fajlovi(folder: str) -> list[Path]:
    return sorted((KOREN / folder).rglob("*.py"))


def _uvezeni_moduli(putanja: Path) -> set[str]:
    """Imena svih modula koje fajl uvozi (`import a.b` i `from a.b import c`)."""
    stablo = ast.parse(putanja.read_text(encoding="utf-8"))
    moduli = set()
    for cvor in ast.walk(stablo):
        if isinstance(cvor, ast.Import):
            moduli.update(alias.name for alias in cvor.names)
        elif isinstance(cvor, ast.ImportFrom) and cvor.module:
            moduli.add(cvor.module)
    return moduli


def _tekstovi_bez_docstringova(putanja: Path) -> list[str]:
    """Sve tekstualne konstante u kodu fajla, osim docstringova."""
    stablo = ast.parse(putanja.read_text(encoding="utf-8"))
    docstringovi = set()
    for cvor in ast.walk(stablo):
        if isinstance(cvor, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            telo = cvor.body
            if telo and isinstance(telo[0], ast.Expr) and isinstance(telo[0].value, ast.Constant):
                docstringovi.add(id(telo[0].value))
    return [
        cvor.value
        for cvor in ast.walk(stablo)
        if isinstance(cvor, ast.Constant) and isinstance(cvor.value, str) and id(cvor) not in docstringovi
    ]


def _koren_modula(ime: str) -> str:
    return ime.split(".")[0]


@pytest.mark.parametrize("fajl", _python_fajlovi("services"), ids=lambda p: p.name)
def test_servisi_nemaju_putanju_do_training(fajl):
    sumnjivi = [t for t in _tekstovi_bez_docstringova(fajl) if "training" in t.lower()]
    assert not sumnjivi, f"{fajl.name} ima ugrađenu putanju do Training/: {sumnjivi}"


@pytest.mark.parametrize("fajl", _python_fajlovi("data_access"), ids=lambda p: p.name)
def test_data_access_ne_uvozi_services(fajl):
    moduli = {_koren_modula(m) for m in _uvezeni_moduli(fajl)}
    assert "services" not in moduli, f"{fajl.name} uvozi services"


@pytest.mark.parametrize("ime", ["app.py", "eksperimenti.py"])
def test_interfejs_i_eksperimenti_ne_uvoze_bazu(ime):
    fajl = KOREN / ime
    if not fajl.exists():
        pytest.skip(f"{ime} još ne postoji")
    moduli = {_koren_modula(m) for m in _uvezeni_moduli(fajl)}
    zabranjeni = moduli & {"data_access", "sqlite3"}
    assert not zabranjeni, f"{ime} uvozi {sorted(zabranjeni)}"
