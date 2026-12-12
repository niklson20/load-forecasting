"""Testovi skupa za učenje, ulaza modela i skaliranja (faza 3; odluke 3, 4, 13, 16, 19, 28 i 35)."""

import time
from datetime import date
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest
from sklearn.preprocessing import StandardScaler

from data_access import repozitorijum
from services import priprema, uvoz
from services.konfiguracija import DOZVOLJENI_DODATNI_ULAZI, KONFIGURACIJA_MODELA
from services.putanje import otvori
from services.tipovi import NevazeciZahtev

H = pd.Timedelta(hours=1)
NEDELJA = pd.Timedelta(hours=168)


def _vrednost(t: pd.Timestamp) -> float:
    """Jedinstvena veštačka potrošnja za sat `t` (svaki sat ima drugačiju vrednost)."""
    i = (t - pd.Timestamp("2000-01-01")) / H
    return 2000 + 300 * np.sin(2 * np.pi * t.hour / 24) + 0.001 * i


def _upisi(conn, od, do, *, bez_reda=(), null_sati=(), meteo_null=None, potrosnja=None):
    """Upisuje veštačku potrošnju i meteo podatke za svaki sat od `od` 00:00 do `do` 23:00.

    - `bez_reda`: sati (ili `(od, do)` parovi, uključivo) za koje u bazi nema reda potrošnje;
    - `null_sati`: sati sa `opterecenje = NULL`;
    - `meteo_null`: `{kolona: [sati]}` sa NULL meteo vrednošću;
    - `potrosnja`: funkcija `Timestamp -> float` umesto `_vrednost`.
    """
    sati = pd.date_range(pd.Timestamp(od), pd.Timestamp(do) + pd.Timedelta(hours=23), freq="h")
    f = potrosnja or _vrednost
    p = pd.DataFrame({"vreme": sati, "opterecenje": [f(t) for t in sati]})
    izbaci = np.zeros(len(sati), dtype=bool)
    for x in bez_reda:
        a, b = (x, x) if not isinstance(x, tuple) else x
        izbaci |= (sati >= pd.Timestamp(a)) & (sati <= pd.Timestamp(b))
    p.loc[p["vreme"].isin(pd.to_datetime(list(null_sati))), "opterecenje"] = np.nan
    repozitorijum.upisi_potrosnju(conn, p[~izbaci])

    m = pd.DataFrame({
        "vreme": sati,
        "temp": [10 + 0.1 * t.hour for t in sati],
        "feelslike": [8 + 0.1 * t.hour for t in sati],
        "dew": [4 + 0.05 * t.hour for t in sati],
        "humidity": [60 + t.hour for t in sati],
        "cloudcover": [50.0] * len(sati),
        "uvindex": [max(0, 6 - abs(t.hour - 13)) for t in sati],   # ulaz po odluci 41
    })
    for kolona, lista in (meteo_null or {}).items():
        m.loc[m["vreme"].isin(pd.to_datetime(list(lista))), kolona] = np.nan
    repozitorijum.upisi_meteo(conn, m)


def _konf(**izmene) -> dict:
    k = {**KONFIGURACIJA_MODELA, "meteo_ulazi": list(KONFIGURACIJA_MODELA["meteo_ulazi"])}
    k.update(izmene)
    return k


# Konfiguracija bez dodatnih ulaza (kao model_v1–model_v3); dodatne ulaze proverava
# tests/test_dodatni_ulazi.py (faza 10, odluka 49)
OSNOVNA = {k: v for k, v in KONFIGURACIJA_MODELA.items() if k != "dodatni_ulazi"}
DODATNI = list(DOZVOLJENI_DODATNI_ULAZI)


@pytest.fixture
def baza(prazna_baza):
    """Baza sa potpunim podacima od 1. 3. do 30. 4. 2021."""
    _upisi(prazna_baza, "2021-03-01", "2021-04-30")
    return prazna_baza


# --- lista_ulaza ----------------------------------------------------------------


def test_lista_ulaza_podrazumevana():
    assert priprema.lista_ulaza(KONFIGURACIJA_MODELA) == [
        "sat_sin", "sat_cos", "dan_sin", "dan_cos", "mesec_sin", "mesec_cos",
        "vikend", "praznik", "polupraznik", "potrosnja_pre_7d",
        "temp", "feelslike", "dew", "humidity", "uvindex",      # uvindex: odluka 41
        "temp_sr_24h", "temp_sr_72h", "temp_dan_pre_7d", "razlika_temp_7d",   # odluke 44 i 49
        "potrosnja_pre_14d", "prosek_4_sedmice",
    ]
    assert priprema.lista_ulaza(OSNOVNA) == priprema.lista_ulaza(KONFIGURACIJA_MODELA)[:15]


def test_lista_ulaza_bez_polupraznika_i_sa_dodatnim_meteo():
    k = _konf(polupraznik=False, meteo_ulazi=["temp", "cloudcover", "uvindex"])
    assert priprema.lista_ulaza(k) == [
        "sat_sin", "sat_cos", "dan_sin", "dan_cos", "mesec_sin", "mesec_cos",
        "vikend", "praznik", "potrosnja_pre_7d", "temp", "cloudcover", "uvindex",
    ] + DODATNI


@pytest.mark.parametrize("kolona", ["windgust", "solarradiation", "winddir", "conditions", "xyz"])
def test_lista_ulaza_nedozvoljen_meteo(kolona):
    with pytest.raises(NevazeciZahtev):
        priprema.lista_ulaza(_konf(meteo_ulazi=["temp", kolona]))


def test_lista_ulaza_ponovljen_meteo():
    with pytest.raises(NevazeciZahtev):
        priprema.lista_ulaza(_konf(meteo_ulazi=["temp", "temp"]))


# --- skup_za_trening --------------------------------------------------------------


def test_osnovni_oblik(baza):
    X, y = priprema.skup_za_trening(baza, date(2021, 3, 8), date(2021, 4, 30),
                                    KONFIGURACIJA_MODELA, "US")
    assert list(X.columns) == priprema.lista_ulaza(KONFIGURACIJA_MODELA)
    assert X.index.name == "vreme" and X.index.equals(y.index)
    # ceo period, od prvog dana 00:00 do poslednjeg dana 23:00 (nema rupa ni izuzetih sati)
    assert X.index[0] == pd.Timestamp("2021-03-08 00:00")
    assert X.index[-1] == pd.Timestamp("2021-04-30 23:00")
    assert len(X) == 54 * 24
    assert not X.isna().any().any() and not y.isna().any()
    assert y.loc["2021-04-01 10:00"] == pytest.approx(_vrednost(pd.Timestamp("2021-04-01 10:00")))


def test_prva_sedmica_bez_pomaka_se_preskace(baza):
    # podaci počinju 1. 3, pa za 1–7. 3. nema potrošnje pre 7 dana
    X, _ = priprema.skup_za_trening(baza, date(2021, 3, 1), date(2021, 3, 31),
                                    KONFIGURACIJA_MODELA, "US")
    assert X.index[0] == pd.Timestamp("2021-03-08 00:00")
    assert len(X) == 24 * 24


def test_pomak_je_potrosnja_tacno_168_sati_ranije(baza):
    X, _ = priprema.skup_za_trening(baza, date(2021, 3, 8), date(2021, 4, 30),
                                    KONFIGURACIJA_MODELA, "US")
    p = repozitorijum.citaj_potrosnju(baza).set_index("vreme")["opterecenje"]
    rng = np.random.default_rng(0)
    for t in rng.choice(X.index, size=50, replace=False):
        t = pd.Timestamp(t)
        assert X.loc[t, "potrosnja_pre_7d"] == p.loc[t - NEDELJA]


def test_pomak_po_satnom_vremenu_a_ne_po_redovima(prazna_baza):
    # Dan 10. 3. nema nijedan red u bazi, pa pomak po broju redova bi bio pogrešan za sve posle njega.
    _upisi(prazna_baza, "2021-03-01", "2021-04-10", bez_reda=[("2021-03-10 00:00", "2021-03-10 23:00")])
    X, y = priprema.skup_za_trening(prazna_baza, date(2021, 3, 8), date(2021, 4, 10),
                                    KONFIGURACIJA_MODELA, "US")
    dan = pd.Timestamp("2021-03-10")
    # nema cilja za 10. 3. i nema pomaka za 17. 3.
    assert not ((X.index >= dan) & (X.index < dan + pd.Timedelta(days=1))).any()
    assert not ((X.index >= dan + 7 * 24 * H) & (X.index < dan + 8 * 24 * H)).any()
    assert len(X) == (34 - 2) * 24
    for t in X.index:
        assert X.loc[t, "potrosnja_pre_7d"] == _vrednost(t - NEDELJA)


def test_nema_curenja_iz_buducnosti(prazna_baza, tmp_path):
    """Ulazi sata ne zavise od potrošnje u tom satu ni kasnije."""
    od, do = date(2021, 3, 8), date(2021, 4, 20)
    _upisi(prazna_baza, "2021-03-01", "2021-04-20")
    X1, y1 = priprema.skup_za_trening(prazna_baza, od, do, KONFIGURACIJA_MODELA, "US")

    # menja se svaka potrošnja od granice T nadalje
    T = pd.Timestamp("2021-03-25 13:00")
    druga = otvori(tmp_path / "druga")
    try:
        _upisi(druga, "2021-03-01", "2021-04-20",
               potrosnja=lambda t: _vrednost(t) * (3 if t >= T else 1))
        X2, y2 = priprema.skup_za_trening(druga, od, do, KONFIGURACIJA_MODELA, "US")
    finally:
        druga.close()

    assert X1.index.equals(X2.index)
    do_granice = X1.index < T + NEDELJA
    # za sve sate do T + 168 h ulazi su isti, iako se cilj od T nadalje promenio
    pd.testing.assert_frame_equal(X1[do_granice], X2[do_granice])
    assert (y1[X1.index >= T] != y2[X2.index >= T]).all()
    # posle toga se menjaju samo ulazi iz potrošnje (pomaci 168–672 h, odluka 49), a ostale
    # kolone nikad
    assert (X1.loc[~do_granice, "potrosnja_pre_7d"] != X2.loc[~do_granice, "potrosnja_pre_7d"]).all()
    iz_potrosnje = ["potrosnja_pre_7d", "potrosnja_pre_14d", "prosek_4_sedmice"]
    ostale = [k for k in X1.columns if k not in iz_potrosnje]
    pd.testing.assert_frame_equal(X1[ostale], X2[ostale])


def test_null_potrosnja_preskace_cilj_i_pomak(prazna_baza):
    rupa = pd.date_range("2021-03-15 05:00", periods=10, freq="h")
    _upisi(prazna_baza, "2021-03-01", "2021-04-10", null_sati=rupa)
    X, y = priprema.skup_za_trening(prazna_baza, date(2021, 3, 8), date(2021, 4, 10),
                                    KONFIGURACIJA_MODELA, "US")
    assert not X.index.isin(rupa).any()
    assert not X.index.isin(rupa + NEDELJA).any()
    assert len(X) == 34 * 24 - 20


def test_izuzeti_period_korone(prazna_baza):
    _upisi(prazna_baza, "2020-03-01", "2020-06-10")
    X, y = priprema.skup_za_trening(prazna_baza, date(2020, 3, 8), date(2020, 6, 10),
                                    KONFIGURACIJA_MODELA, "US")
    pocetak, kraj = pd.Timestamp("2020-03-15 00:00"), pd.Timestamp("2020-05-31 23:00")
    assert not ((X.index >= pocetak) & (X.index <= kraj)).any()
    assert pd.Timestamp("2020-03-14 23:00") in X.index
    assert pd.Timestamp("2020-06-01 00:00") in X.index
    # sati 1–7. 6. koriste potrošnju iz izuzetog perioda kao pomak (podaci ostaju u bazi)
    assert X.loc["2020-06-01 00:00", "potrosnja_pre_7d"] == pytest.approx(
        _vrednost(pd.Timestamp("2020-05-25 00:00")))


def test_meteo_rupe_se_preskacu_i_ne_popunjavaju(prazna_baza):
    rupa_h = pd.date_range("2021-03-20 00:00", periods=12, freq="h")
    rupa_c = pd.date_range("2021-03-22 00:00", periods=5, freq="h")
    _upisi(prazna_baza, "2021-03-01", "2021-03-31",
           meteo_null={"humidity": rupa_h, "cloudcover": rupa_c})
    X, _ = priprema.skup_za_trening(prazna_baza, date(2021, 3, 8), date(2021, 3, 31),
                                    KONFIGURACIJA_MODELA, "US")
    assert not X.index.isin(rupa_h).any()
    assert rupa_c.isin(X.index).all()            # cloudcover nije ulaz modela
    assert len(X) == 24 * 24 - 12

    k = _konf(meteo_ulazi=["temp", "cloudcover"])
    X2, _ = priprema.skup_za_trening(prazna_baza, date(2021, 3, 8), date(2021, 3, 31), k, "US")
    assert rupa_h.isin(X2.index).all()           # humidity sada nije ulaz
    assert not X2.index.isin(rupa_c).any()


def test_meteo_sat_bez_reda_se_preskace(prazna_baza):
    _upisi(prazna_baza, "2021-03-01", "2021-03-20")
    prazna_baza.execute("DELETE FROM meteo WHERE vreme = '2021-03-12 07:00:00'")
    prazna_baza.commit()
    X, _ = priprema.skup_za_trening(prazna_baza, date(2021, 3, 8), date(2021, 3, 20),
                                    KONFIGURACIJA_MODELA, "US")
    assert pd.Timestamp("2021-03-12 07:00") not in X.index
    assert len(X) == 13 * 24 - 1


def test_promena_konfiguracije_menja_kolone_bez_izmene_koda(baza, monkeypatch):
    k = _konf(polupraznik=False, meteo_ulazi=["temp", "feelslike", "dew", "humidity", "cloudcover"],
              dodatni_ulazi=["prosek_4_sedmice"])
    X, _ = priprema.skup_za_trening(baza, date(2021, 3, 8), date(2021, 3, 31), k, "US")
    assert list(X.columns) == priprema.lista_ulaza(k)
    assert "polupraznik" not in X.columns and list(X.columns[-2:]) == ["cloudcover",
                                                                       "prosek_4_sedmice"]
    assert (X["cloudcover"] == 50.0).all()

    # i kada se promeni sama konstanta (kao u eksperimentima, odluka 19)
    from services import konfiguracija
    monkeypatch.setitem(konfiguracija.KONFIGURACIJA_MODELA, "meteo_ulazi", ["temp", "visibility"])
    X2, _ = priprema.skup_za_trening(baza, date(2021, 3, 8), date(2021, 3, 31),
                                     konfiguracija.KONFIGURACIJA_MODELA, "US")
    assert list(X2.columns)[-9:] == ["potrosnja_pre_7d", "temp", "visibility"] + DODATNI
    assert len(X2) == 0                          # visibility nije upisan u ovu bazu, pa nijedan sat


def test_praznici_u_skupu(prazna_baza):
    _upisi(prazna_baza, "2021-08-20", "2021-09-10")
    X, _ = priprema.skup_za_trening(prazna_baza, date(2021, 9, 1), date(2021, 9, 10),
                                    KONFIGURACIJA_MODELA, "US")
    labor_day = X.index.normalize() == pd.Timestamp("2021-09-06")
    assert (X.loc[labor_day, "praznik"] == 1).all() and labor_day.sum() == 24
    assert (X.loc[~labor_day, "praznik"] == 0).all()


def test_nevazeci_zahtevi(baza):
    with pytest.raises(NevazeciZahtev):
        priprema.skup_za_trening(baza, date(2021, 4, 2), date(2021, 4, 1), KONFIGURACIJA_MODELA, "US")
    with pytest.raises(NevazeciZahtev):
        priprema.skup_za_trening(baza, date(2021, 3, 8), date(2021, 4, 1),
                                 _konf(meteo_ulazi=["windgust"]), "US")


def test_prazna_baza_daje_prazan_skup(prazna_baza):
    X, y = priprema.skup_za_trening(prazna_baza, date(2021, 3, 8), date(2021, 3, 9),
                                    KONFIGURACIJA_MODELA, "US")
    assert len(X) == 0 and len(y) == 0
    assert list(X.columns) == priprema.lista_ulaza(KONFIGURACIJA_MODELA)


def test_jedan_dan(baza):
    X, y = priprema.skup_za_trening(baza, date(2021, 4, 5), date(2021, 4, 5),
                                    KONFIGURACIJA_MODELA, "US")
    assert len(X) == 24 and X.index[0] == pd.Timestamp("2021-04-05 00:00")


# --- napravi_ulaze -----------------------------------------------------------------


def _ulazni_podaci(n=48, kolone=("temp", "feelslike", "dew", "humidity", "cloudcover",
                                 "uvindex")):
    vremena = pd.date_range("2021-08-31", periods=n, freq="h")
    pomak = pd.Series(np.linspace(2000, 2500, n), index=vremena)
    meteo = pd.DataFrame({k: np.arange(n, dtype=float) + i for i, k in enumerate(kolone)},
                         index=vremena)
    return vremena, pomak, meteo


def test_napravi_ulaze_redosled_i_vrednosti():
    vremena, pomak, meteo = _ulazni_podaci()
    X = priprema.napravi_ulaze(vremena, pomak, meteo, OSNOVNA, "US")
    assert list(X.columns) == priprema.lista_ulaza(OSNOVNA)
    assert X.index.equals(vremena) and X.index.name == "vreme"
    np.testing.assert_array_equal(X["potrosnja_pre_7d"], pomak.to_numpy())
    np.testing.assert_array_equal(X["humidity"], meteo["humidity"].to_numpy())
    assert "cloudcover" not in X.columns         # višak meteo kolona se zanemaruje


def test_napravi_ulaze_odbija_pogresan_indeks_i_prazne_vrednosti():
    vremena, pomak, meteo = _ulazni_podaci()
    with pytest.raises(ValueError):
        priprema.napravi_ulaze(vremena, pomak.iloc[1:], meteo, OSNOVNA, "US")
    with pytest.raises(ValueError):
        priprema.napravi_ulaze(vremena, pomak, meteo.iloc[::-1], OSNOVNA, "US")
    with pytest.raises(ValueError):
        priprema.napravi_ulaze(vremena, pomak, meteo.drop(columns="dew"), OSNOVNA, "US")
    p2 = pomak.copy()
    p2.iloc[3] = np.nan
    with pytest.raises(ValueError):
        priprema.napravi_ulaze(vremena, p2, meteo, OSNOVNA, "US")
    m2 = meteo.copy()
    m2.iloc[5, 0] = np.nan
    with pytest.raises(ValueError):
        priprema.napravi_ulaze(vremena, pomak, m2, OSNOVNA, "US")
    # konfiguracija sa dodatnim ulazima bez istorije (odluka 49)
    with pytest.raises(ValueError, match="istorija"):
        priprema.napravi_ulaze(vremena, pomak, meteo, KONFIGURACIJA_MODELA, "US")


def test_skup_za_trening_koristi_napravi_ulaze(baza):
    """Isti sati, isti pomak i isti meteo daju iste ulaze bez obzira ko poziva (odluka 35)."""
    X, _ = priprema.skup_za_trening(baza, date(2021, 3, 8), date(2021, 3, 14),
                                    KONFIGURACIJA_MODELA, "US")
    meteo = repozitorijum.citaj_meteo(baza, X.index[0], X.index[-1]).set_index("vreme")
    meteo.index.name = None
    # istorija dodatnih ulaza (odluka 49): potrošnja i temp iz baze (veštački temp nema rupa)
    sati = pd.date_range(X.index[0] - 4 * NEDELJA, X.index[-1], freq="h")
    istorija = pd.DataFrame({
        "potrosnja": repozitorijum.citaj_potrosnju(baza).set_index("vreme")["opterecenje"],
        "temp": repozitorijum.citaj_meteo(baza, kolone=["temp"]).set_index("vreme")["temp"],
    }).reindex(sati)
    X2 = priprema.napravi_ulaze(X.index, X["potrosnja_pre_7d"].copy(), meteo.reindex(X.index),
                                KONFIGURACIJA_MODELA, "US", istorija)
    pd.testing.assert_frame_equal(X, X2)


# --- Skaler -----------------------------------------------------------------------


@pytest.fixture
def skup(baza):
    return priprema.skup_za_trening(baza, date(2021, 3, 8), date(2021, 4, 30),
                                    KONFIGURACIJA_MODELA, "US")


def test_skaler_y_povratak(skup):
    X, y = skup
    s = priprema.Skaler().fit(X, y)
    assert s.delilac == pytest.approx(y.mean())
    ys = s.transformisi_y(y)
    assert ys.mean() == pytest.approx(1.0)
    np.testing.assert_allclose(s.vrati_y(ys), y.to_numpy(), rtol=1e-12)


def test_skaler_ulaza_je_standard_scaler(skup):
    X, y = skup
    s = priprema.Skaler().fit(X, y)
    assert isinstance(s.skaler_ulaza, StandardScaler)
    Xs = s.transformisi_X(X)
    assert isinstance(Xs, np.ndarray) and Xs.shape == X.shape
    np.testing.assert_allclose(Xs.mean(axis=0), 0, atol=1e-9)
    # veštački temp ima isti dnevni hod svakog dana, pa su proseci temp (odluka 49) konstantni do
    # greške zaokruživanja; StandardScaler ih (kao i konstantne kolone) ne deli
    nekonstantne = X.std(ddof=0).to_numpy() > 1e-9
    np.testing.assert_allclose(Xs.std(axis=0)[nekonstantne], 1, rtol=1e-9)
    # y se ne skalira StandardScaler-om: ostaje pozitivan
    assert (s.transformisi_y(y) > 0).all()


def test_skaler_cuvanje_i_ucitavanje(skup, tmp_path):
    X, y = skup
    s = priprema.Skaler().fit(X, y)
    putanja = tmp_path / "scaler.joblib"
    s.sacuvaj(putanja)

    sadrzaj = joblib.load(putanja)                       # format iz ugovora, odeljak 9
    assert set(sadrzaj) == {"skaler_ulaza", "delilac"}
    assert isinstance(sadrzaj["skaler_ulaza"], StandardScaler)
    assert isinstance(sadrzaj["delilac"], float)

    u = priprema.Skaler.ucitaj(putanja)
    np.testing.assert_array_equal(u.transformisi_X(X), s.transformisi_X(X))
    np.testing.assert_array_equal(u.transformisi_y(y), s.transformisi_y(y))
    np.testing.assert_array_equal(u.vrati_y([0.9, 1.1]), s.vrati_y([0.9, 1.1]))


def test_skaler_pre_fit_i_neispravan_fajl(tmp_path):
    with pytest.raises(ValueError):
        priprema.Skaler().transformisi_y([1.0])
    joblib.dump({"nesto": 1}, tmp_path / "los.joblib")
    with pytest.raises(ValueError):
        priprema.Skaler.ucitaj(tmp_path / "los.joblib")


def test_skaler_odbija_pogresan_redosled_kolona(skup):
    X, y = skup
    s = priprema.Skaler().fit(X, y)
    with pytest.raises(ValueError):
        s.transformisi_X(X[X.columns[::-1]])


# --- stvarni podaci (marker spori) ----------------------------------------------


@pytest.fixture(scope="module")
def stvarna_baza(tmp_path_factory):
    """Baza sa celim `Training/` skupom, uvezenim jednom za sve spore testove ovog modula."""
    training = Path(__file__).resolve().parents[1] / "Training"
    if not training.is_dir():
        pytest.skip("Folder Training/ ne postoji.")
    conn = otvori(tmp_path_factory.mktemp("stvarna"))
    uvoz.uvezi_potrosnju(conn, uvoz.fajlovi_potrosnje_iz_foldera(training / "Load Data"))
    uvoz.uvezi_meteo(conn, sorted((training / "Weather Data").glob("*.csv")))
    yield conn
    conn.close()


@pytest.fixture(scope="module")
def stvarni_skup(stvarna_baza):
    pocetak = time.perf_counter()
    X, y = priprema.skup_za_trening(stvarna_baza, date(2018, 1, 1), date(2021, 5, 31),
                                    KONFIGURACIJA_MODELA, "US")
    return X, y, time.perf_counter() - pocetak


@pytest.mark.spori
def test_stvarni_skup_bez_korone_i_bez_praznih(stvarni_skup):
    X, y, trajanje = stvarni_skup
    assert list(X.columns) == priprema.lista_ulaza(KONFIGURACIJA_MODELA)
    assert X.index.equals(y.index)
    assert not X.isna().any().any() and not y.isna().any()
    korona = (X.index >= pd.Timestamp("2020-03-15")) & (X.index < pd.Timestamp("2020-06-01"))
    assert not korona.any()
    assert X.index.min() == pd.Timestamp("2018-01-08 00:00")    # prva sedmica nema pomak
    assert X.index.max() == pd.Timestamp("2021-05-31 23:00")
    assert trajanje < 10


@pytest.mark.spori
def test_stvarni_broj_primera_i_preskocenih(stvarna_baza, stvarni_skup):
    X, _, _ = stvarni_skup
    s = priprema._sati_za_trening(stvarna_baza, date(2018, 1, 1), date(2021, 5, 31),
                                  KONFIGURACIJA_MODELA)
    assert len(s) == 29_928
    assert int(s["izuzet"].sum()) == 78 * 24
    assert int(s["bez_cilja"].sum()) == 284                   # sve duže rupe (faza 2)
    assert int(s["bez_pomaka"].sum()) == 284 + 168            # rupe pomerene za 7 dana + prva sedmica
    assert len(X) == int(s["koristi"].sum()) == 27_139
    van_korone = ~s["izuzet"]
    udeo = (~s.loc[van_korone, "koristi"]).mean()
    assert 0.02 < udeo < 0.035


@pytest.mark.spori
def test_stvarni_pomak_jednak_bazi(stvarna_baza, stvarni_skup):
    X, _, _ = stvarni_skup
    p = repozitorijum.citaj_potrosnju(stvarna_baza).set_index("vreme")["opterecenje"]
    rng = np.random.default_rng(2026)
    for t in rng.choice(X.index, size=200, replace=False):
        t = pd.Timestamp(t)
        assert X.loc[t, "potrosnja_pre_7d"] == p.loc[t - NEDELJA]


@pytest.mark.spori
def test_stvarni_skalirani_y(stvarni_skup, tmp_path):
    X, y, _ = stvarni_skup
    s = priprema.Skaler().fit(X, y)
    ys = s.transformisi_y(y)
    assert 0.6 <= ys.min() and ys.max() <= 1.9
    np.testing.assert_allclose(s.vrati_y(ys), y.to_numpy(), rtol=1e-12)
    s.sacuvaj(tmp_path / "scaler.joblib")
    u = priprema.Skaler.ucitaj(tmp_path / "scaler.joblib")
    np.testing.assert_array_equal(u.transformisi_X(X), s.transformisi_X(X))


@pytest.mark.spori
def test_stvarni_praznici_u_skupu(stvarni_skup):
    X, _, _ = stvarni_skup
    dani = X.groupby(X.index.normalize())[["praznik", "polupraznik"]].max()
    assert dani.loc["2020-11-26", "praznik"] == 1 and dani.loc["2020-11-27", "polupraznik"] == 1
    assert dani.loc["2020-07-03", "praznik"] == 1
    assert dani.loc["2020-11-11", ["praznik", "polupraznik"]].sum() == 0
