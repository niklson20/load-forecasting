"""Testovi korisničkog interfejsa (faza 6) sa `streamlit.testing.v1.AppTest`.

Aplikacija se uvek pokreće nad radnim folderom u `tmp_path` (postavlja se kroz
`session_state['radni_folder']`), pa testovi ne diraju bazu ni modele u korenu projekta.
"""

from datetime import date
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from services import prognoza, uvoz
from services.konfiguracija import (
    KOLONE_IZVOZA,
    PODRAZUMEVANI_HIPERPARAMETRI,
    TEKSTOVI,
)
from services.putanje import folder_izvoza, folder_modela, otvori

APP = Path(__file__).resolve().parents[1] / "app.py"
KARTICE = ["Uvoz", "Trening", "Prognoza", "Prikaz"]

# prvi trening ili prognoza u procesu učitava TensorFlow, pa jedno izvršavanje traje duže
TIMEOUT = 120


def _app(radni_folder: Path) -> AppTest:
    at = AppTest.from_file(str(APP), default_timeout=TIMEOUT)
    at.session_state["radni_folder"] = str(radni_folder)
    return at.run()


def _po_natpisu(elementi, natpis: str):
    nadjeni = [e for e in elementi if e.label == natpis]
    assert len(nadjeni) == 1, f"očekivan tačno jedan element „{natpis}“, nađeno {len(nadjeni)}"
    return nadjeni[0]


def _tekstovi(elementi) -> list[str]:
    return [e.value for e in elementi]


def _bez_gresaka(at: AppTest) -> None:
    assert not at.exception, [e.value for e in at.exception]
    assert not at.error, _tekstovi(at.error)


def _kartica(at: AppTest, naziv: str):
    return at.tabs[KARTICE.index(naziv)]


def _neuroni(at: AppTest) -> list:
    return [n for n in at.number_input if n.key and n.key.startswith("neuroni_")]


# --- osnovno: pokretanje, kartice, dugmad, polja ------------------------------------------


def test_aplikacija_se_pokrece_bez_izuzetka(radni_folder):
    at = _app(radni_folder)
    _bez_gresaka(at)


def test_cetiri_kartice_sa_tacnim_nazivima(radni_folder):
    at = _app(radni_folder)
    assert [t.label for t in at.tabs] == KARTICE


def test_dugmad_imaju_natpise_iz_tekstova(radni_folder):
    at = _app(radni_folder)
    trening = _kartica(at, "Trening")
    prognoza_k = _kartica(at, "Prognoza")
    assert TEKSTOVI["dugme_trening"] in [b.label for b in trening.button]
    assert TEKSTOVI["dugme_prognoza"] in [b.label for b in prognoza_k.button]
    assert at.button(key="dugme_trening").label == TEKSTOVI["dugme_trening"]
    assert at.button(key="dugme_prognoza").label == TEKSTOVI["dugme_prognoza"]


def test_broj_polja_za_neurone_prati_broj_slojeva(radni_folder):
    at = _app(radni_folder)
    podrazumevano = PODRAZUMEVANI_HIPERPARAMETRI.neuroni
    assert [n.value for n in _neuroni(at)] == podrazumevano

    at.number_input(key="broj_slojeva").set_value(4).run()
    polja = _neuroni(at)
    assert len(polja) == 4
    # sužavajuće podrazumevane vrednosti (odluka 7), npr. 128 → 64 → 32 → 16
    assert [n.value for n in polja] == [podrazumevano[0] // 2 ** i for i in range(4)]
    assert [n.label for n in polja] == [f"Neurona u sloju {i}" for i in range(1, 5)]

    at.number_input(key="broj_slojeva").set_value(1).run()
    assert len(_neuroni(at)) == 1
    _bez_gresaka(at)


def test_prazan_radni_folder_bez_modela(radni_folder):
    """Bez verzija modela prognoza se ne nudi, a aplikacija ne pada."""
    at = _app(radni_folder)
    assert at.button(key="dugme_prognoza").disabled
    assert any("nema sačuvanih verzija modela" in t for t in _tekstovi(at.info))
    assert any("nema prognoza" in t for t in _tekstovi(at.info))


def test_nepostojeci_radni_folder(tmp_path):
    folder = tmp_path / "nema"
    at = _app(folder)
    assert not at.exception
    assert not at.tabs
    assert any("ne postoji" in t for t in _tekstovi(at.sidebar.error))
    assert not folder.exists()


# --- greške (odluka 26) -----------------------------------------------------------------


def test_nevazeci_zahtev_kao_st_error(radni_folder):
    """Validacija pre perioda treninga: poruka servisa kao st.error, bez modela."""
    at = _app(radni_folder)
    _po_natpisu(at.date_input, "Početak treninga").set_value(date(2021, 3, 1))
    _po_natpisu(at.date_input, "Kraj treninga").set_value(date(2021, 3, 31))
    at.date_input(key="validacija_od").set_value(date(2021, 2, 1))
    at.date_input(key="validacija_do").set_value(date(2021, 2, 10))
    at.button(key="dugme_trening").click().run()

    assert not at.exception
    assert len(at.error) == 1
    assert TEKSTOVI["poruka_trening"] not in _tekstovi(at.success)
    assert not folder_modela(radni_folder).exists()


def test_druga_greska_kao_st_exception(radni_folder, monkeypatch):
    """Greška u programu se prikazuje cela (st.exception), a ostale kartice rade."""
    def kvar(*args, **kwargs):
        raise RuntimeError("veštački kvar")

    monkeypatch.setattr(prognoza, "prognoze_za_prikaz", kvar)
    at = _app(radni_folder)
    assert len(at.exception) == 1
    assert "veštački kvar" in at.exception[0].value
    assert [t.label for t in at.tabs] == KARTICE
    assert at.button(key="dugme_trening").label == TEKSTOVI["dugme_trening"]


def test_uvoz_iz_praznog_foldera_daje_poruku(radni_folder, tmp_path):
    prazan = tmp_path / "prazan"
    prazan.mkdir()
    at = _app(radni_folder)
    at.radio(key="nacin_potrosnje").set_value("Folder").run()
    at.text_input(key="folder_potrosnje").set_value(str(prazan))
    at.button(key="dugme_uvoz_potrosnje").click().run()
    assert not at.exception
    assert len(at.error) == 1 and "nema fajlova potrošnje" in at.error[0].value


# --- ceo tok kroz interfejs --------------------------------------------------------------


def test_uvoz_kroz_interfejs(radni_folder, generator_csv):
    generator_csv.potrosnja_period("2021-03-01", "2021-03-03")
    meteo = generator_csv.meteo("2021-03-01", "2021-03-03")

    at = _app(radni_folder)
    at.radio(key="nacin_potrosnje").set_value("Folder").run()
    at.text_input(key="folder_potrosnje").set_value(str(generator_csv.folder_potrosnje))
    at.button(key="dugme_uvoz_potrosnje").click().run()
    _bez_gresaka(at)
    uvoz_k = _kartica(at, "Uvoz")
    # tabela upravo uvezenih fajlova (3 dana) i ceo dnevnik ispod
    assert [len(d.value) for d in uvoz_k.dataframe] == [3, 3]
    assert "Vrijeme uvoza" in uvoz_k.dataframe[0].value.columns

    at.file_uploader(key="fajlovi_meteo").set_value(
        (meteo.name, meteo.read_bytes(), "text/csv"))
    at.button(key="dugme_uvoz_meteo").click().run()
    _bez_gresaka(at)
    uvoz_k = _kartica(at, "Uvoz")
    assert [len(d.value) for d in uvoz_k.dataframe] == [1, 4]
    assert list(uvoz_k.dataframe[1].value["Vrsta"]) == ["meteo"] + ["potrošnja"] * 3

    conn = otvori(radni_folder)
    try:
        pregled = uvoz.pregled_baze(conn)
    finally:
        conn.close()
    assert str(pregled["potrosnja_do"]) == "2021-03-03 23:00:00"
    assert str(pregled["meteo_do"]) == "2021-03-03 23:00:00"


def test_ceo_tok_kroz_interfejs(radni_folder, generator_csv):
    """Uvoz → trening sa validacijom (2 epohe) → prognoza → prikaz sa ostvarenim i izvoz."""
    generator_csv.potrosnja_period("2021-03-01", "2021-04-10")
    meteo = generator_csv.meteo("2021-03-01", "2021-04-17")

    at = _app(radni_folder)
    at.radio(key="nacin_potrosnje").set_value("Folder").run()
    at.text_input(key="folder_potrosnje").set_value(str(generator_csv.folder_potrosnje))
    at.button(key="dugme_uvoz_potrosnje").click().run()
    at.file_uploader(key="fajlovi_meteo").set_value(
        (meteo.name, meteo.read_bytes(), "text/csv"))
    at.button(key="dugme_uvoz_meteo").click().run()
    _bez_gresaka(at)

    # podrazumevani period treninga je ceo opseg potrošnje iz baze
    assert _po_natpisu(at.date_input, "Početak treninga").value == date(2021, 3, 1)
    assert _po_natpisu(at.date_input, "Kraj treninga").value == date(2021, 4, 10)

    # trening sa validacijom
    _po_natpisu(at.date_input, "Kraj treninga").set_value(date(2021, 3, 31))
    at.date_input(key="validacija_od").set_value(date(2021, 4, 1))
    at.date_input(key="validacija_do").set_value(date(2021, 4, 10))
    at.number_input(key="epohe").set_value(2)
    at.number_input(key="broj_slojeva").set_value(1).run()
    at.number_input(key="neuroni_0").set_value(8)
    at.button(key="dugme_trening").click().run()
    _bez_gresaka(at)
    trening_k = _kartica(at, "Trening")
    assert _tekstovi(trening_k.success) == [TEKSTOVI["poruka_trening"]]
    tekst = " ".join(_tekstovi(trening_k.markdown))
    assert "model_v1" in tekst and "v1 — 1.3.2021 — 31.3.2021" in tekst
    assert "Greška na validaciji: MAPE" in tekst and "Najbolja epoha:" in tekst
    assert (folder_modela(radni_folder) / "model_v1" / "info.json").exists()

    # prognoza: podrazumevani početak je dan posle poslednje potrošnje, verzija najnovija
    assert _po_natpisu(at.date_input, "Početni datum prognoze").value == date(2021, 4, 11)
    assert _po_natpisu(at.selectbox, "Verzija modela").value == "model_v1"
    at.button(key="dugme_prognoza").click().run()
    _bez_gresaka(at)
    prognoza_k = _kartica(at, "Prognoza")
    assert len(prognoza_k.success) == 1
    tabela = prognoza_k.dataframe[0].value
    assert list(tabela.columns) == list(KOLONE_IZVOZA) and len(tabela) == 168
    assert tabela.iloc[0, 0] == "11. 4. 2021. 00:00"
    izvozi = sorted(folder_izvoza(radni_folder).iterdir())
    assert len(izvozi) == 1
    assert any(str(izvozi[0]) in t for t in _tekstovi(prognoza_k.markdown))
    assert len(prognoza_k.download_button) == 1

    # prikaz: podrazumevano opseg poslednje prognoze, bez ostvarenog
    prikaz_k = _kartica(at, "Prikaz")
    assert len(prikaz_k.dataframe[0].value) == 168
    assert KOLONE_IZVOZA[1] in prikaz_k.dataframe[0].value.columns
    assert "Ostvareno opterećenje" not in prikaz_k.dataframe[0].value.columns
    assert [b.label for b in prikaz_k.download_button] == ["Izvezi CSV"]

    # druga prognoza u prošlosti: prikaz ima ostvareno i metrike
    _po_natpisu(at.date_input, "Početni datum prognoze").set_value(date(2021, 4, 4))
    at.button(key="dugme_prognoza").click().run()
    _bez_gresaka(at)
    prikaz_k = _kartica(at, "Prikaz")
    assert "Ostvareno opterećenje" in prikaz_k.dataframe[0].value.columns
    assert any("MAPE" in t and "(N = 168 od 168)" in t for t in _tekstovi(prikaz_k.markdown))

    # delimičan opseg: 1–10. 4. ima prognozu samo za 4–10. 4.
    _po_natpisu(at.date_input, "Prikaz od").set_value(date(2021, 4, 1)).run()
    _bez_gresaka(at)
    assert "Prikazano 168 od 240 sati." in _tekstovi(_kartica(at, "Prikaz").info)

    # odbijena prognoza: posle kraja meteo podataka, poruka kao st.error
    _po_natpisu(at.date_input, "Početni datum prognoze").set_value(date(2021, 4, 20))
    at.button(key="dugme_prognoza").click().run()
    assert not at.exception
    assert len(at.error) == 1 and at.error[0].value.startswith("Prognoza nije pokrenuta")
    assert len(list(folder_izvoza(radni_folder).iterdir())) == 2
