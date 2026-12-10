"""Testovi verzija modela `models/model_vN/` (faza 4; odluke 13, 18 i 28)."""

import hashlib
import json

import keras
import numpy as np
import pandas as pd
import pytest

from services import verzije_modela
from services.priprema import Skaler
from services.putanje import folder_modela
from services.tipovi import NevazeciZahtev
from services.verzije_modela import lista_verzija, sacuvaj_novu_verziju, ucitaj_verziju


def _mali_model_i_skaler(seed: int = 0):
    """Mala mreža (jedna epoha) i skaler na veštačkim podacima."""
    rng = np.random.default_rng(seed)
    X = pd.DataFrame(rng.normal(size=(50, 3)), columns=["a", "b", "c"])
    y = pd.Series(2000 + 100 * rng.normal(size=50))
    keras.utils.set_random_seed(seed)
    model = keras.Sequential([keras.Input(shape=(3,)), keras.layers.Dense(4, activation="relu"),
                              keras.layers.Dense(1)])
    model.compile(optimizer="adam", loss="mae")
    skaler = Skaler().fit(X, y)
    model.fit(skaler.transformisi_X(X), skaler.transformisi_y(y), epochs=1, verbose=0)
    return model, skaler, X


def _info(od="2018-01-01", do="2021-08-30") -> dict:
    return {"verzija": None, "opis": None, "trening_od": od, "trening_do": do, "seed": 42}


def _otisak(folder) -> dict:
    """SHA-256 svakog fajla u folderu (bajt-za-bajt poređenje)."""
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder.iterdir()) if p.is_file()}


def test_prva_i_druga_verzija_bez_prepisivanja(radni_folder):
    model, skaler, _ = _mali_model_i_skaler()
    info = _info()
    assert sacuvaj_novu_verziju(radni_folder, model, skaler, info) == "model_v1"
    v1 = folder_modela(radni_folder) / "model_v1"
    assert sorted(p.name for p in v1.iterdir()) == ["info.json", "model.keras", "scaler.joblib"]
    assert info["verzija"] == "model_v1"
    assert info["opis"] == "v1 — 2018 — 30.8.2021"
    pre = _otisak(v1)

    model2, skaler2, _ = _mali_model_i_skaler(seed=1)
    assert sacuvaj_novu_verziju(radni_folder, model2, skaler2, _info()) == "model_v2"
    assert _otisak(v1) == pre


def test_info_json_utf8_bez_escape(radni_folder):
    model, skaler, _ = _mali_model_i_skaler()
    sacuvaj_novu_verziju(radni_folder, model, skaler, _info())
    tekst = (folder_modela(radni_folder) / "model_v1" / "info.json").read_text(encoding="utf-8")
    assert "—" in tekst                       # ensure_ascii=False
    assert json.loads(tekst)["verzija"] == "model_v1"


def test_rupe_u_numeraciji_se_ne_popunjavaju(radni_folder):
    koren = folder_modela(radni_folder)
    (koren / "model_v3").mkdir(parents=True)
    (koren / "model_v3" / "info.json").write_text("{}", encoding="utf-8")
    (koren / "model_vx").mkdir()
    (koren / "drugo").mkdir()
    (koren / "model_v9.txt").write_text("nije folder", encoding="utf-8")
    pre = (koren / "model_v3" / "info.json").read_bytes()

    model, skaler, _ = _mali_model_i_skaler()
    assert sacuvaj_novu_verziju(radni_folder, model, skaler, _info()) == "model_v4"
    assert (koren / "model_v3" / "info.json").read_bytes() == pre
    assert not (koren / "model_v1").exists()


def test_postojeci_folder_se_nikad_ne_prepisuje(radni_folder, monkeypatch):
    """I ako izbor broja „previdi“ postojeći folder, čuvanje ide u sledeći slobodan."""
    koren = folder_modela(radni_folder)
    (koren / "model_v1").mkdir(parents=True)
    (koren / "model_v1" / "info.json").write_text('{"x": 1}', encoding="utf-8")
    monkeypatch.setattr(verzije_modela, "_folderi_verzija", lambda rf: [])
    model, skaler, _ = _mali_model_i_skaler()
    assert sacuvaj_novu_verziju(radni_folder, model, skaler, _info()) == "model_v2"
    assert (koren / "model_v1" / "info.json").read_text(encoding="utf-8") == '{"x": 1}'
    assert sorted(p.name for p in (koren / "model_v1").iterdir()) == ["info.json"]


def test_lista_verzija_najnovija_prva_po_broju(radni_folder):
    koren = folder_modela(radni_folder)
    for n in (1, 2, 9, 10, 11):
        (koren / f"model_v{n}").mkdir(parents=True)
        info = {"opis": f"v{n} — opis", "trening_od": "2018-01-01", "trening_do": "2021-05-31"}
        (koren / f"model_v{n}" / "info.json").write_text(json.dumps(info), encoding="utf-8")
    (koren / "model_v12").mkdir()             # prekinuto čuvanje: bez info.json
    (koren / "ostalo").mkdir()

    verzije = lista_verzija(radni_folder)
    assert [v.naziv for v in verzije] == ["model_v11", "model_v10", "model_v9", "model_v2",
                                          "model_v1"]
    assert verzije[0].opis == "v11 — opis"
    assert verzije[0].info["trening_do"] == "2021-05-31"


def test_lista_verzija_bez_foldera(radni_folder):
    assert lista_verzija(radni_folder) == []


def test_ucitana_verzija_daje_iste_prognoze(radni_folder):
    model, skaler, X = _mali_model_i_skaler()
    info = _info()
    naziv = sacuvaj_novu_verziju(radni_folder, model, skaler, info)
    m2, s2, info2 = ucitaj_verziju(radni_folder, naziv)
    assert info2 == info
    assert s2.delilac == skaler.delilac
    p1 = model.predict(skaler.transformisi_X(X), verbose=0)
    p2 = m2.predict(s2.transformisi_X(X), verbose=0)
    np.testing.assert_array_equal(p1, p2)


@pytest.mark.parametrize("naziv", ["model_v7", "../model_v1", "model_v1/..", "nesto", ""])
def test_ucitaj_nepostojecu_verziju(radni_folder, naziv):
    model, skaler, _ = _mali_model_i_skaler()
    sacuvaj_novu_verziju(radni_folder, model, skaler, _info())
    with pytest.raises(NevazeciZahtev):
        ucitaj_verziju(radni_folder, naziv)


@pytest.mark.parametrize("broj, od, do, opis", [
    # primeri iz odluke 39
    (1, "2018-01-01", "2021-05-31", "v1 — 2018 — 31.5.2021"),
    (3, "2018-01-01", "2021-08-30", "v3 — 2018 — 30.8.2021"),
    (4, "2019-03-15", "2021-05-31", "v4 — 15.3.2019 — 31.5.2021"),
    (5, "2021-01-01", "2021-02-28", "v5 — 1.1.2021 — 28.2.2021"),
    # kraj 31. 12. je uvek pun datum; bez vodećih nula
    (6, "2019-03-04", "2021-12-31", "v6 — 4.3.2019 — 31.12.2021"),
    (7, "2020-01-01", "2020-12-31", "v7 — 1.1.2020 — 31.12.2020"),
])
def test_opis_verzije(broj, od, do, opis):
    assert verzije_modela._opis(broj, _info(od, do)) == opis


def test_nema_funkcije_za_brisanje():
    javne = [ime for ime in dir(verzije_modela) if not ime.startswith("_")]
    assert not [ime for ime in javne if "bris" in ime.lower() or "delete" in ime.lower()]
