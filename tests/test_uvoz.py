"""Testovi uvoza i čišćenja (faza 2; odluke 2, 3, 5, 10, 12, 21, 26, 29, 33, 34 i 37)."""

import io
import time
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from data_access import repozitorijum as repo
from services import uvoz
from services.konfiguracija import FIZICKE_GRANICE, METEO_KOLONE
from services.putanje import otvori
from services.tipovi import NevazeciZahtev

DAN = date(2021, 1, 5)          # utorak, običan dan
MART = date(2021, 3, 14)        # promena sata u SAD: nema sata 02
NOVEMBAR = date(2021, 11, 7)    # promena sata u SAD: sat 01 dvaput


# --- pomoćne funkcije ---------------------------------------------------------


def _t(dan, oznaka: str) -> pd.Timestamp:
    return pd.Timestamp(f"{pd.Timestamp(dan).date()} {oznaka}")


def _profil_sata(gen, dan, sat: int, izostavi=()) -> float:
    """Prosek podrazumevanog profila potrošnje za 5-minutne tačke jednog sata."""
    tacke = [
        gen.profil_potrosnje(_t(dan, f"{sat:02d}:{m:02d}"))
        for m in range(0, 60, 5)
        if f"{sat:02d}:{m:02d}" not in izostavi
    ]
    return float(np.mean(tacke))


def _oznake_sati(sati) -> list[str]:
    """Sve 5-minutne oznake zadatih sati."""
    return [f"{s:02d}:{m:02d}" for s in sati for m in range(0, 60, 5)]


def _potrosnja(conn) -> pd.Series:
    df = repo.citaj_potrosnju(conn)
    return df.set_index("vreme")["opterecenje"]


def _meteo(conn) -> pd.DataFrame:
    return repo.citaj_meteo(conn).set_index("vreme")


def _broj_redova(conn, tabela: str) -> int:
    return conn.execute(f"SELECT COUNT(*) FROM {tabela}").fetchone()[0]


def _meteo_csv(tmp_path, linije: list[str], ime="meteo.csv"):
    """Ručno napisan mali meteo fajl (sa BOM-om), za slučajeve koje generator ne pravi."""
    putanja = tmp_path / ime
    putanja.write_text("\n".join(linije) + "\n", encoding="utf-8-sig")
    return putanja


# --- potrošnja: pravila odluke 3 ---------------------------------------------


def test_obican_dan_daje_24_sata_bez_odbacenih(prazna_baza, generator_csv):
    f = generator_csv.potrosnja(DAN)
    [izv] = uvoz.uvezi_potrosnju(prazna_baza, [f])

    s = _potrosnja(prazna_baza)
    assert len(s) == 24
    assert s.index[0] == _t(DAN, "00:00") and s.index[-1] == _t(DAN, "23:00")
    assert s.notna().all()
    for sat in (0, 7, 23):
        assert s[_t(DAN, f"{sat:02d}:00")] == pytest.approx(_profil_sata(generator_csv, DAN, sat))
    assert (izv.broj_uvezenih, izv.broj_odbacenih, izv.broj_popunjenih, izv.broj_praznih) == (24, 0, 0, 0)


def test_skok_od_25_posto_je_nevazeci(prazna_baza, generator_csv):
    t = _t(DAN, "10:30")
    f = generator_csv.potrosnja(DAN, izmene={"10:30": generator_csv.profil_potrosnje(t) * 1.25})
    [izv] = uvoz.uvezi_potrosnju(prazna_baza, [f])

    assert izv.broj_odbacenih == 1
    ocekivano = _profil_sata(generator_csv, DAN, 10, izostavi={"10:30"})
    assert _potrosnja(prazna_baza)[_t(DAN, "10:00")] == pytest.approx(ocekivano)


def test_skok_od_15_posto_ostaje(prazna_baza, generator_csv):
    t = _t(DAN, "10:30")
    f = generator_csv.potrosnja(DAN, izmene={"10:30": generator_csv.profil_potrosnje(t) * 1.15})
    [izv] = uvoz.uvezi_potrosnju(prazna_baza, [f])
    assert izv.broj_odbacenih == 0


def test_niz_od_6_istih_vrednosti_je_nevazeci(prazna_baza, generator_csv):
    izmene = {o: 2000.0 for o in ["10:00", "10:05", "10:10", "10:15", "10:20", "10:25"]}
    f = generator_csv.potrosnja(DAN, izmene=izmene)
    [izv] = uvoz.uvezi_potrosnju(prazna_baza, [f])

    assert izv.broj_odbacenih == 6
    ocekivano = _profil_sata(generator_csv, DAN, 10, izostavi=set(izmene))
    assert _potrosnja(prazna_baza)[_t(DAN, "10:00")] == pytest.approx(ocekivano)


def test_niz_od_5_istih_vrednosti_ostaje(prazna_baza, generator_csv):
    izmene = {o: 2000.0 for o in ["10:00", "10:05", "10:10", "10:15", "10:20"]}
    f = generator_csv.potrosnja(DAN, izmene=izmene)
    [izv] = uvoz.uvezi_potrosnju(prazna_baza, [f])
    assert izv.broj_odbacenih == 0


def test_nula_negativna_i_prazna_vrednost_su_nevazece(prazna_baza, generator_csv):
    izmene = {"10:05": 0, "10:10": -150, "10:15": None}
    f = generator_csv.potrosnja(DAN, izmene=izmene)
    [izv] = uvoz.uvezi_potrosnju(prazna_baza, [f])

    assert izv.broj_odbacenih == 3
    ocekivano = _profil_sata(generator_csv, DAN, 10, izostavi=set(izmene))
    assert _potrosnja(prazna_baza)[_t(DAN, "10:00")] == pytest.approx(ocekivano)


def test_sat_sa_5_vaznih_tacaka_je_nedostajuci_pa_se_interpolira(prazna_baza, generator_csv):
    izostavi = _oznake_sati([10])[5:]            # ostaje 5 tačaka: 10:00–10:20
    f = generator_csv.potrosnja(DAN, izostavi=izostavi)
    [izv] = uvoz.uvezi_potrosnju(prazna_baza, [f])

    s = _potrosnja(prazna_baza)
    assert izv.broj_popunjenih == 1 and izv.broj_praznih == 0
    assert s[_t(DAN, "10:00")] == pytest.approx((s[_t(DAN, "09:00")] + s[_t(DAN, "11:00")]) / 2)


def test_sat_sa_6_vaznih_tacaka_je_prosek(prazna_baza, generator_csv):
    izostavi = _oznake_sati([10])[6:]            # ostaje 6 tačaka: 10:00–10:25
    f = generator_csv.potrosnja(DAN, izostavi=izostavi)
    [izv] = uvoz.uvezi_potrosnju(prazna_baza, [f])

    assert izv.broj_popunjenih == 0
    ocekivano = _profil_sata(generator_csv, DAN, 10, izostavi=set(izostavi))
    assert _potrosnja(prazna_baza)[_t(DAN, "10:00")] == pytest.approx(ocekivano)


def test_oznaka_van_5_minuta_ulazi_u_svoj_sat(prazna_baza, generator_csv):
    f = generator_csv.potrosnja(DAN, dodaj=[("10:07:30", 2100.0)])
    uvoz.uvezi_potrosnju(prazna_baza, [f])

    tacke = [generator_csv.profil_potrosnje(_t(DAN, o)) for o in _oznake_sati([10])] + [2100.0]
    assert _potrosnja(prazna_baza)[_t(DAN, "10:00")] == pytest.approx(np.mean(tacke))


# --- potrošnja: rupe ------------------------------------------------------------


def test_rupa_od_6_sati_se_interpolira(prazna_baza, generator_csv):
    f = generator_csv.potrosnja(DAN, izostavi=_oznake_sati(range(10, 16)))
    [izv] = uvoz.uvezi_potrosnju(prazna_baza, [f])

    s = _potrosnja(prazna_baza)
    assert s.notna().all()
    assert izv.broj_popunjenih == 6 and izv.broj_praznih == 0
    pre, posle = s[_t(DAN, "09:00")], s[_t(DAN, "16:00")]
    for k, sat in enumerate(range(10, 16), start=1):
        assert s[_t(DAN, f"{sat}:00")] == pytest.approx(pre + (posle - pre) * k / 7)


def test_rupa_od_7_sati_ostaje_null(prazna_baza, generator_csv):
    f = generator_csv.potrosnja(DAN, izostavi=_oznake_sati(range(10, 17)))
    [izv] = uvoz.uvezi_potrosnju(prazna_baza, [f])

    s = _potrosnja(prazna_baza)
    assert len(s) == 24
    assert s.isna().sum() == 7
    assert s[_t(DAN, "10:00"):_t(DAN, "16:00")].isna().all()
    assert izv.broj_popunjenih == 0 and izv.broj_praznih == 7


def test_rupa_na_pocetku_serije_ostaje_null(prazna_baza, generator_csv):
    f = generator_csv.potrosnja(DAN, izostavi=_oznake_sati([0, 1]))
    [izv] = uvoz.uvezi_potrosnju(prazna_baza, [f])

    s = _potrosnja(prazna_baza)
    assert len(s) == 24                          # dan i dalje počinje u 00:00
    assert s[_t(DAN, "00:00"):_t(DAN, "01:00")].isna().all()
    assert izv.broj_popunjenih == 0 and izv.broj_praznih == 2


def test_rupa_preko_granice_dana_se_interpolira(prazna_baza, generator_csv):
    sutra = date(2021, 1, 6)
    f1 = generator_csv.potrosnja(DAN, izostavi=_oznake_sati([22, 23]))
    f2 = generator_csv.potrosnja(sutra, izostavi=_oznake_sati([0]))
    iz1, iz2 = uvoz.uvezi_potrosnju(prazna_baza, [f1, f2])

    assert _potrosnja(prazna_baza).notna().all()
    assert iz1.broj_popunjenih == 2 and iz2.broj_popunjenih == 1   # sat pripada fajlu svog dana


# --- potrošnja: promena sata (odluka 2) -----------------------------------------


def test_novembarski_dan_ima_24_sata_a_sat_01_je_prosek_oba_bloka(prazna_baza, generator_csv):
    f = generator_csv.potrosnja(NOVEMBAR)
    [izv] = uvoz.uvezi_potrosnju(prazna_baza, [f])

    s = _potrosnja(prazna_baza)
    assert len(s) == 24 and s.notna().all()
    # Okolina po redosledu u fajlu meša oba bloka, ali ih ne proglašava nevažećim.
    assert izv.broj_odbacenih == 0
    oba = [generator_csv.profil_potrosnje(_t(NOVEMBAR, o)) for o in _oznake_sati([1, 2])]
    assert s[_t(NOVEMBAR, "01:00")] == pytest.approx(np.mean(oba))


def test_martovski_dan_ima_24_sata_a_sat_02_je_interpoliran(prazna_baza, generator_csv):
    f = generator_csv.potrosnja(MART)
    [izv] = uvoz.uvezi_potrosnju(prazna_baza, [f])

    s = _potrosnja(prazna_baza)
    assert len(s) == 24 and s.notna().all()
    assert izv.broj_popunjenih == 1 and izv.broj_odbacenih == 0
    assert s[_t(MART, "02:00")] == pytest.approx((s[_t(MART, "01:00")] + s[_t(MART, "03:00")]) / 2)


# --- potrošnja: serija, dnevnik i ponovni uvoz -------------------------------------


def test_redosled_izbora_fajlova_ne_menja_rezultat(radni_folder, generator_csv, tmp_path):
    fajlovi = generator_csv.potrosnja_period("2021-01-04", "2021-01-08",
                                             izmene={"23:55": 0, "00:00": 9000.0})
    rezultati = []
    for i, redosled in enumerate((fajlovi, fajlovi[::-1])):
        conn = otvori(tmp_path / f"r{i}")
        try:
            uvoz.uvezi_potrosnju(conn, redosled)
            rezultati.append(_potrosnja(conn))
        finally:
            conn.close()
    pd.testing.assert_series_equal(rezultati[0], rezultati[1])


def test_dnevnik_jedan_red_po_fajlu(prazna_baza, generator_csv):
    fajlovi = generator_csv.potrosnja_period("2021-01-04", "2021-01-06", izmene={"10:05": 0})
    izvestaji = uvoz.uvezi_potrosnju(prazna_baza, fajlovi)

    assert [i.fajl for i in izvestaji] == ["20210104_load.csv", "20210105_load.csv", "20210106_load.csv"]
    assert len({i.vreme_uvoza for i in izvestaji}) == 1                    # odluka 34
    d = uvoz.dnevnik_uvoza(prazna_baza)
    assert len(d) == 3
    assert (d["vrsta"] == "potrosnja").all()
    assert d["broj_uvezenih"].tolist() == [24, 24, 24]
    assert d["broj_odbacenih"].tolist() == [1, 1, 1]
    assert d["od"].tolist() == [_t("2021-01-04", "00:00"), _t("2021-01-05", "00:00"), _t("2021-01-06", "00:00")]
    assert d["do"].tolist() == [_t("2021-01-04", "23:00"), _t("2021-01-05", "23:00"), _t("2021-01-06", "23:00")]


def test_dan_bez_fajla_pripisuje_se_prethodnom_fajlu(prazna_baza, generator_csv):
    fajlovi = [generator_csv.potrosnja(d) for d in ("2021-01-04", "2021-01-05", "2021-01-08")]
    iz1, iz2, iz3 = uvoz.uvezi_potrosnju(prazna_baza, fajlovi)

    s = _potrosnja(prazna_baza)
    assert len(s) == 5 * 24
    assert s[_t("2021-01-06", "00:00"):_t("2021-01-07", "23:00")].isna().all()
    # Odluka 37: dani 6. i 7. 1. idu fajlu od 5. 1.
    assert (iz2.broj_uvezenih, iz2.broj_praznih) == (72, 48)
    assert iz2.do == _t("2021-01-07", "23:00")
    assert iz2.napomena == "uključeni dani bez fajla: 2021-01-06 – 2021-01-07"
    assert (iz1.napomena, iz3.napomena) == ("", "")
    assert sum(i.broj_uvezenih for i in (iz1, iz2, iz3)) == _broj_redova(prazna_baza, "potrosnja")


def test_ponovni_uvoz_ne_menja_redove_ni_vrednosti(prazna_baza, generator_csv):
    fajlovi = generator_csv.potrosnja_period("2021-01-04", "2021-01-06",
                                             izostavi=_oznake_sati([3]), izmene={"12:00": -5})
    uvoz.uvezi_potrosnju(prazna_baza, fajlovi)
    prvi = _potrosnja(prazna_baza)
    uvoz.uvezi_potrosnju(prazna_baza, fajlovi)
    pd.testing.assert_series_equal(prvi, _potrosnja(prazna_baza))
    assert len(uvoz.dnevnik_uvoza(prazna_baza)) == 6


def test_uvoz_dva_nesusedna_dana_ne_brise_dane_izmedju(prazna_baza, generator_csv):
    fajlovi = generator_csv.potrosnja_period("2021-01-01", "2021-01-10")
    uvoz.uvezi_potrosnju(prazna_baza, fajlovi)
    pre = _potrosnja(prazna_baza)
    assert pre.notna().all()

    uvoz.uvezi_potrosnju(prazna_baza, [fajlovi[0], fajlovi[-1]])          # odluka 33
    posle = _potrosnja(prazna_baza)
    assert len(posle) == 240
    pd.testing.assert_series_equal(pre, posle)


def test_uvoz_iz_fajl_objekta(prazna_baza, generator_csv):
    putanja = generator_csv.potrosnja(DAN)
    objekat = io.BytesIO(putanja.read_bytes())
    objekat.name = putanja.name                  # kao Streamlit UploadedFile
    [izv] = uvoz.uvezi_potrosnju(prazna_baza, [objekat])
    assert izv.fajl == "20210105_load.csv" and izv.broj_uvezenih == 24


def test_fajlovi_potrosnje_iz_foldera(generator_csv):
    fajlovi = generator_csv.potrosnja_period("2021-01-30", "2021-02-02")
    (generator_csv.folder_potrosnje / "beleska.csv").write_text("x\n")
    nadjeni = uvoz.fajlovi_potrosnje_iz_foldera(generator_csv.folder_potrosnje)
    assert nadjeni == sorted(fajlovi, key=lambda p: p.name)
    assert [p.parent.name for p in nadjeni] == ["202101", "202101", "202102", "202102"]


# --- neispravan fajl (odluka 26) ------------------------------------------------


def _baza_je_prazna(conn) -> bool:
    return all(_broj_redova(conn, t) == 0 for t in ("potrosnja", "meteo", "dnevnik_uvoza"))


def test_pogresno_zaglavlje_potrosnje_odbija_ceo_uvoz(prazna_baza, generator_csv, tmp_path):
    dobar = generator_csv.potrosnja(DAN)
    los = tmp_path / "20210106_load.csv"
    los.write_text("Vreme,Potrosnja\n01/06/2021 00:00:00,2000\n")
    with pytest.raises(NevazeciZahtev, match="20210106_load.csv"):
        uvoz.uvezi_potrosnju(prazna_baza, [dobar, los])
    assert _baza_je_prazna(prazna_baza)


def test_pogresan_format_vremena_potrosnje_odbija_ceo_uvoz(prazna_baza, generator_csv):
    dobar = generator_csv.potrosnja(DAN)
    los = generator_csv.potrosnja(date(2021, 1, 6))
    tekst = los.read_text().replace("01/06/2021 10:00:00", "2021-01-06 10:00:00")
    los.write_text(tekst)
    with pytest.raises(NevazeciZahtev, match="20210106_load.csv"):
        uvoz.uvezi_potrosnju(prazna_baza, [dobar, los])
    assert _baza_je_prazna(prazna_baza)


def test_meteo_fajl_kao_potrosnja_i_obrnuto(prazna_baza, generator_csv):
    meteo = generator_csv.meteo(DAN, DAN)
    potrosnja = generator_csv.potrosnja(DAN)
    with pytest.raises(NevazeciZahtev, match=meteo.name):
        uvoz.uvezi_potrosnju(prazna_baza, [meteo])
    with pytest.raises(NevazeciZahtev, match=potrosnja.name):
        uvoz.uvezi_meteo(prazna_baza, [potrosnja])
    assert _baza_je_prazna(prazna_baza)


def test_pogresna_meteo_oznaka_odbija_ceo_uvoz(prazna_baza, generator_csv):
    dobar = generator_csv.meteo("2021-01-01", "2021-01-02", ime="dobar.csv")
    los = generator_csv.meteo("2021-01-03", "2021-01-04", ime="los.csv")
    los.write_text(los.read_text(encoding="utf-8-sig").replace("1/3/21 7:00", "3.1.2021 7h"),
                   encoding="utf-8-sig")
    with pytest.raises(NevazeciZahtev, match="los.csv"):
        uvoz.uvezi_meteo(prazna_baza, [dobar, los])
    assert _baza_je_prazna(prazna_baza)


def test_prazan_izbor_i_fajl_bez_redova(prazna_baza, tmp_path):
    with pytest.raises(NevazeciZahtev):
        uvoz.uvezi_potrosnju(prazna_baza, [])
    prazan = tmp_path / "20210105_load.csv"
    prazan.write_text("Time Stamp,Load\n")
    with pytest.raises(NevazeciZahtev, match="20210105_load.csv"):
        uvoz.uvezi_potrosnju(prazna_baza, [prazan])
    assert _baza_je_prazna(prazna_baza)


# --- meteo ----------------------------------------------------------------------


def test_meteo_oba_formata_oznaka_i_zaokruzivanje(prazna_baza, generator_csv):
    # Sati 2, 5, 8 … 23 zapisani su minut ranije (`1:59` → 2:00), kao u stvarnim fajlovima.
    f = generator_csv.meteo(DAN, DAN, sati_sa_59=range(2, 24, 3))
    [izv] = uvoz.uvezi_meteo(prazna_baza, [f])

    m = _meteo(prazna_baza)
    assert len(m) == 24
    assert m.index[0] == _t(DAN, "00:00") and m.index[-1] == _t(DAN, "23:00")
    for sat in range(24):                        # ponoć (`01-05-21`), `1:59` i obični sati
        t = _t(DAN, f"{sat:02d}:00")
        assert m.loc[t, "temp"] == pytest.approx(generator_csv.profil_temperature(t))
    assert izv.broj_odbacenih == 0 and izv.broj_popunjenih == 0
    assert (izv.od, izv.do, izv.broj_uvezenih) == (_t(DAN, "00:00"), _t(DAN, "23:00"), 24)


def test_meteo_zaokruzivanje_1_59_u_2_00(prazna_baza, generator_csv, tmp_path):
    f = _meteo_csv(tmp_path, [
        "datetime,temp",
        "01-05-21,1.0",
        "1/5/21 1:00,2.0",
        "1/5/21 1:59,3.0",
        "1/5/21 3:00,4.0",
    ])
    uvoz.uvezi_meteo(prazna_baza, [f])
    m = _meteo(prazna_baza)
    assert m["temp"].tolist() == [1.0, 2.0, 3.0, 4.0]
    assert m.index[2] == _t(DAN, "02:00")


def test_meteo_duplikati_prosek_a_winddir_i_conditions_prva_vrednost(prazna_baza, tmp_path):
    f = _meteo_csv(tmp_path, [
        "datetime,temp,winddir,conditions",
        "01-05-21,1.0,10,Clear",
        "1/5/21 1:00,2.0,350,Rain",
        "1/5/21 1:00,2.4,10,Clear",
        "1/5/21 2:00,3.0,20,Clear",
    ])
    [izv] = uvoz.uvezi_meteo(prazna_baza, [f])
    m = _meteo(prazna_baza)
    assert len(m) == 3
    red = m.loc[_t(DAN, "01:00")]
    assert red["temp"] == pytest.approx(2.2)
    assert red["winddir"] == 350.0               # ne 180 (odluka 10)
    assert red["conditions"] == "Rain"
    assert izv.broj_uvezenih == 3


def test_meteo_novembarski_dupli_sat_i_tacna_kopija(prazna_baza, generator_csv):
    f = generator_csv.meteo(NOVEMBAR, NOVEMBAR, duplikati=[f"{NOVEMBAR} 07:00"])
    uvoz.uvezi_meteo(prazna_baza, [f])
    m = _meteo(prazna_baza)
    assert len(m) == 24
    t1 = _t(NOVEMBAR, "01:00")
    assert m.loc[t1, "temp"] == pytest.approx(generator_csv.profil_temperature(t1) - 0.15)
    t7 = _t(NOVEMBAR, "07:00")
    assert m.loc[t7, "temp"] == pytest.approx(generator_csv.profil_temperature(t7))


def test_meteo_martovski_sat_02_se_interpolira(prazna_baza, generator_csv):
    f = generator_csv.meteo(MART, MART)
    [izv] = uvoz.uvezi_meteo(prazna_baza, [f])
    m = _meteo(prazna_baza)
    assert len(m) == 24
    t1, t2, t3 = (_t(MART, o) for o in ("01:00", "02:00", "03:00"))
    assert m.loc[t2, "temp"] == pytest.approx((m.loc[t1, "temp"] + m.loc[t3, "temp"]) / 2)
    assert pd.isna(m.loc[t2, "winddir"]) and pd.isna(m.loc[t2, "conditions"])   # ne popunjavaju se
    assert izv.broj_popunjenih > 0


def test_meteo_vrednosti_van_granica_postaju_nedostajuce(prazna_baza, generator_csv):
    izmene = {
        (f"{DAN} 07:00", "temp"): 999.0,
        (f"{DAN} 08:00", "temp"): -99.9,
        (f"{DAN} 09:00", "humidity"): 0,
        (f"{DAN} 10:00", "windspeed"): -1,
        (f"{DAN} 11:00", "temp"): "55555537.2",
    }
    f = generator_csv.meteo(DAN, DAN, izmene=izmene)
    [izv] = uvoz.uvezi_meteo(prazna_baza, [f])
    m = _meteo(prazna_baza)

    assert izv.broj_odbacenih == 5
    # Jednosatne rupe se interpoliraju, pa vrednosti postoje i u granicama su.
    for (oznaka, kolona) in izmene:
        vrednost = m.loc[pd.Timestamp(oznaka), kolona]
        donja, gornja = FIZICKE_GRANICE[kolona]
        assert donja <= vrednost <= gornja
    # Rupa u `temp` je 07:00–08:00 (dva sata), pa je 07:00 na trećini puta od 06:00 do 09:00.
    t6, t7, t9 = _t(DAN, "06:00"), _t(DAN, "07:00"), _t(DAN, "09:00")
    assert m.loc[t7, "temp"] == pytest.approx(m.loc[t6, "temp"] * 2 / 3 + m.loc[t9, "temp"] / 3)
    assert izv.broj_popunjenih == 5


def test_meteo_rupa_od_6_sati_se_interpolira_a_od_7_ne(prazna_baza, generator_csv):
    sest = [f"{DAN} {s:02d}:00" for s in range(3, 9)]
    sedam = [f"2021-01-06 {s:02d}:00" for s in range(3, 10)]
    f = generator_csv.meteo(DAN, "2021-01-06", izostavi=sest + sedam)
    uvoz.uvezi_meteo(prazna_baza, [f])
    m = _meteo(prazna_baza)
    assert len(m) == 48

    kratka = m.loc[pd.Timestamp(sest[0]):pd.Timestamp(sest[-1])]
    assert kratka["temp"].notna().all() and kratka["humidity"].notna().all()
    for k in ("winddir", "conditions", "windgust", "solarradiation", "solarenergy"):
        assert kratka[k].isna().all(), k         # nikad se ne popunjavaju (odluka 10)

    duga = m.loc[pd.Timestamp(sedam[0]):pd.Timestamp(sedam[-1])]
    assert duga["temp"].isna().all()


def test_meteo_preskace_nepoznate_i_izbacene_kolone(prazna_baza, generator_csv):
    izmene = {(f"{DAN} {s:02d}:00", "precipprob"): 40 for s in range(24)}
    izmene[(f"{DAN} 05:00", "severerisk")] = 10
    f = generator_csv.meteo(DAN, DAN, izmene=izmene, dodatne_kolone={"nova_kolona": 7})
    [izv] = uvoz.uvezi_meteo(prazna_baza, [f])

    assert izv.napomena == "preskočene kolone: precipprob, preciptype, severerisk, nova_kolona"
    kolone = [r[1] for r in prazna_baza.execute("PRAGMA table_info(meteo)")]
    assert kolone == ["vreme", *METEO_KOLONE]
    assert _broj_redova(prazna_baza, "meteo") == 24


def test_meteo_fajl_sa_delom_kolona_ne_brise_ostale(prazna_baza, generator_csv, tmp_path):
    pun = generator_csv.meteo(DAN, DAN)
    uvoz.uvezi_meteo(prazna_baza, [pun])
    pre = _meteo(prazna_baza)

    samo_temp = _meteo_csv(tmp_path, ["datetime,temp", "01-05-21,", "1/5/21 1:00,-3.5"])
    uvoz.uvezi_meteo(prazna_baza, [samo_temp])
    posle = _meteo(prazna_baza)
    assert posle.loc[_t(DAN, "01:00"), "temp"] == -3.5
    assert posle.loc[_t(DAN, "00:00"), "temp"] == pre.loc[_t(DAN, "00:00"), "temp"]   # NULL ne briše
    pd.testing.assert_frame_equal(pre.drop(columns="temp"), posle.drop(columns="temp"))


def test_meteo_vise_fajlova_i_ponovni_uvoz(prazna_baza, generator_csv):
    f1 = generator_csv.meteo("2020-12-30", "2020-12-31", ime="weather_2020.csv")
    f2 = generator_csv.meteo("2021-01-01", "2021-01-02", ime="weather_2021.csv")
    izvestaji = uvoz.uvezi_meteo(prazna_baza, [f1, f2])
    assert [i.fajl for i in izvestaji] == ["weather_2020.csv", "weather_2021.csv"]
    assert [i.broj_uvezenih for i in izvestaji] == [48, 48]
    pre = _meteo(prazna_baza)
    uvoz.uvezi_meteo(prazna_baza, [f1, f2])
    pd.testing.assert_frame_equal(pre, _meteo(prazna_baza))
    assert len(pre) == 96


def test_meteo_dnevnik_broji_prazne_celije(prazna_baza, generator_csv):
    f = generator_csv.meteo(DAN, DAN)
    [izv] = uvoz.uvezi_meteo(prazna_baza, [f])
    m = _meteo(prazna_baza)
    assert izv.broj_praznih == int(m.isna().to_numpy().sum())
    d = uvoz.dnevnik_uvoza(prazna_baza)
    assert d.loc[0, "vrsta"] == "meteo" and d.loc[0, "broj_praznih"] == izv.broj_praznih


# --- pregled baze (odluka 29) ---------------------------------------------------


def test_pregled_baze(prazna_baza, generator_csv):
    assert uvoz.pregled_baze(prazna_baza) == {
        "potrosnja_od": None, "potrosnja_do": None, "meteo_od": None, "meteo_do": None,
    }
    f = generator_csv.potrosnja(DAN, izostavi=_oznake_sati(range(16, 24)))   # kraj dana NULL
    uvoz.uvezi_potrosnju(prazna_baza, [f])
    m = generator_csv.meteo(DAN, "2021-01-06", izmene={("2021-01-06 23:00", "temp"): None})
    uvoz.uvezi_meteo(prazna_baza, [m])

    assert uvoz.pregled_baze(prazna_baza) == {
        "potrosnja_od": _t(DAN, "00:00"),
        "potrosnja_do": _t(DAN, "15:00"),        # samo sati sa vrednošću
        "meteo_od": _t(DAN, "00:00"),
        "meteo_do": _t("2021-01-06", "23:00"),   # svi redovi
    }


# --- stvarni podaci (marker spori) ----------------------------------------------


@pytest.fixture(scope="module")
def stvarna_baza(tmp_path_factory):
    """Baza sa celim `Training/` skupom, uvezenim jednom za sve spore testove ovog modula."""
    training = Path(__file__).resolve().parents[1] / "Training"
    if not training.is_dir():
        pytest.skip("Folder Training/ ne postoji.")
    conn = otvori(tmp_path_factory.mktemp("stvarna"))
    fajlovi = uvoz.fajlovi_potrosnje_iz_foldera(training / "Load Data")
    meteo = sorted((training / "Weather Data").glob("*.csv"))
    pocetak = time.perf_counter()
    izvestaji = uvoz.uvezi_potrosnju(conn, fajlovi)
    trajanje = time.perf_counter() - pocetak
    izvestaji += uvoz.uvezi_meteo(conn, meteo)
    yield {"conn": conn, "fajlovi": fajlovi, "meteo": meteo, "izvestaji": izvestaji,
           "trajanje": trajanje}
    conn.close()


@pytest.mark.spori
def test_stvarni_broj_redova_i_opseg(stvarna_baza):
    conn = stvarna_baza["conn"]
    p = _potrosnja(conn)
    m = _meteo(conn)
    assert len(p) == 32_112
    assert (p.index.min(), p.index.max()) == (pd.Timestamp("2018-01-01 00:00"), pd.Timestamp("2021-08-30 23:00"))
    # Meteo fajl 2021. ide do 30. 8. 23:00 (poslednja oznaka `8/30/21 22:59`), pa je broj isti.
    assert len(m) == 32_112
    assert (m.index.min(), m.index.max()) == (p.index.min(), p.index.max())


@pytest.mark.spori
def test_stvarne_rupe_u_potrosnji(stvarna_baza):
    conn = stvarna_baza["conn"]
    p = _potrosnja(conn)
    duzine = sorted(d for _, d in uvoz._nizovi(p.isna().to_numpy()))
    assert duzine == [8, 12, 24, 24, 48, 168]
    assert p.isna().sum() == 284

    d = uvoz.dnevnik_uvoza(conn)
    pot = d[d["vrsta"] == "potrosnja"]
    assert len(pot) == len(stvarna_baza["fajlovi"])
    assert pot["broj_uvezenih"].sum() == 32_112                      # odluka 37
    assert pot["broj_praznih"].sum() == 284
    assert pot["broj_popunjenih"].sum() + pot["broj_praznih"].sum() == 308   # pre interpolacije
    assert p[pd.Timestamp("2021-08-24 00:00"):pd.Timestamp("2021-08-30 23:00")].notna().all()


@pytest.mark.spori
def test_stvarni_svaki_dan_ima_24_sata(stvarna_baza):
    conn = stvarna_baza["conn"]
    for s in (_potrosnja(conn), _meteo(stvarna_baza["conn"])["temp"]):
        po_danu = s.groupby(s.index.normalize()).size()
        assert (po_danu == 24).all()
        assert len(po_danu) == 1338
    p = _potrosnja(conn)
    for dan in ("2018-03-11", "2018-11-04", "2019-03-10", "2019-11-03",
                "2020-03-08", "2020-11-01", "2021-03-14"):
        sati = p[pd.Timestamp(dan):pd.Timestamp(dan) + pd.Timedelta(hours=23)]
        assert sati.notna().all(), dan
        # 01:00 i 02:00 su između susednih sati (bez skoka od pomeranja sata)
        assert sati.iloc[1:4].max() / sati.iloc[1:4].min() < 1.15, dan


@pytest.mark.spori
def test_stvarni_ponovni_uvoz_ne_menja_nista(stvarna_baza):
    conn = stvarna_baza["conn"]
    p, m = _potrosnja(conn), _meteo(conn)
    uvoz.uvezi_potrosnju(conn, stvarna_baza["fajlovi"])
    uvoz.uvezi_meteo(conn, stvarna_baza["meteo"])
    pd.testing.assert_series_equal(p, _potrosnja(conn))
    pd.testing.assert_frame_equal(m, _meteo(conn))


@pytest.mark.spori
def test_stvarni_uvoz_potrosnje_traje_ispod_minuta(stvarna_baza):
    assert stvarna_baza["trajanje"] < 60
