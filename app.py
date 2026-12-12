"""Korisnički interfejs (Streamlit), faza 6.

Pokretanje: `streamlit run app.py`.

Interfejs samo prikazuje kontrole i poziva servise iz ugovora (odluka 24): ne uvozi
`data_access` ni `sqlite3` i ne čita sam ni bazu ni CSV fajlove. Baza se otvara za svaku akciju
i zatvara posle nje (odluka 25). Greške za korisnika (`NevazeciZahtev`, `PrognozaOdbijena`)
prikazuju se kao poruka, a svaka druga greška ceo, sa tragom poziva (odluka 26).

Svi tekstovi u interfejsu su ijekavski (odluka 30); tekstovi koje zadatak navodi doslovno
uzimaju se samo iz `services/konfiguracija.py` (odluka 8).
"""

from contextlib import closing, contextmanager
from dataclasses import asdict
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st

from services import metrike, prognoza, trening, uvoz, verzije_modela
from services.konfiguracija import (
    AKTIVACIJE,
    FUNKCIJE_GUBITKA,
    KOLONE_IZVOZA,
    KONFIGURACIJA_MODELA,
    MAKS_DANA_PROGNOZE,
    PODRAZUMEVANA_ZEMLJA,
    PODRAZUMEVANI_HIPERPARAMETRI,
    PODRAZUMEVANI_RADNI_FOLDER,
    TEKSTOVI,
)
from services.putanje import otvori
from services.tipovi import Hiperparametri, NevazeciZahtev, PrognozaOdbijena

KARTICE = ("Uvoz", "Trening", "Prognoza", "Prikaz")

# granice izbora datuma; Streamlit inače dozvoljava samo ±10 godina od podrazumevane vrednosti
NAJRANIJI_DATUM = date(1990, 1, 1)
NAJKASNIJI_DATUM = date(2100, 12, 31)

MAKS_SLOJEVA = 10

# rezultati poslednjih akcija, da ostanu vidljivi posle sledećeg klika (Streamlit ponovo
# izvršava ceo skript posle svake promene)
REZULTATI = ("rez_uvoza", "rez_treninga", "rez_prognoze")

KOLONE_DNEVNIKA = {
    "fajl": "Fajl",
    "vrsta": "Vrsta",
    "vreme_uvoza": "Vrijeme uvoza",
    "od": "Od",
    "do": "Do",
    "broj_uvezenih": "Uvezeno",
    "broj_odbacenih": "Odbačeno",
    "broj_popunjenih": "Popunjeno",
    "broj_praznih": "Prazno",
    "napomena": "Napomena",
}
VRSTE_UVOZA = {"potrosnja": "potrošnja", "meteo": "meteo"}

KOLONA_OSTVARENO = "Ostvareno opterećenje"


# --- pomoćne funkcije ---------------------------------------------------------------


@contextmanager
def _akcija():
    """Prikazuje grešku akcije umesto da aplikacija padne (odluka 26).

    `NevazeciZahtev` i `PrognozaOdbijena` su greške za korisnika: prikazuje se samo poruka.
    Svaka druga greška je greška u programu i prikazuje se cela, sa tragom poziva.
    """
    try:
        yield
    except (NevazeciZahtev, PrognozaOdbijena) as e:
        st.error(str(e))
    except Exception as e:  # noqa: BLE001 — namerno: svaka druga greška se prikazuje cela
        st.exception(e)


def _baza(radni_folder: Path):
    """Konekcija za jednu akciju; zatvara se na kraju `with` bloka (odluka 25)."""
    return closing(otvori(radni_folder))


def _tekst_vremena(t) -> str:
    """Sat za prikaz, npr. '31. 8. 2021. 00:00'; prazno ako vremena nema."""
    if t is None or pd.isna(t):
        return ""
    t = pd.Timestamp(t)
    return f"{t.day}. {t.month}. {t.year}. {t:%H:%M}"


def _tekst_datuma(d) -> str:
    """Datum za prikaz, npr. '31. 8. 2021.'."""
    return f"{d.day}. {d.month}. {d.year}."


def _tekst_broja(x, decimale: int = 1) -> str:
    """Broj sa decimalnim zarezom (ugovor, odeljak 11); prazno ako vrednosti nema."""
    if x is None or pd.isna(x):
        return ""
    return f"{float(x):.{decimale}f}".replace(".", ",")


def _datum_ili(t, podrazumevano: date) -> date:
    return podrazumevano if t is None or pd.isna(t) else pd.Timestamp(t).date()


def _tabela_dnevnika(df: pd.DataFrame) -> pd.DataFrame:
    """Dnevnik uvoza za prikaz: ijekavski nazivi kolona, vremena kao tekst."""
    prikaz = df.reindex(columns=list(KOLONE_DNEVNIKA)).copy()
    for k in ("vreme_uvoza", "od", "do"):
        prikaz[k] = prikaz[k].map(_tekst_vremena)
    prikaz["vrsta"] = prikaz["vrsta"].map(lambda v: VRSTE_UVOZA.get(v, v))
    prikaz["napomena"] = prikaz["napomena"].fillna("")
    return prikaz.rename(columns=KOLONE_DNEVNIKA)


def _grafik(vremena, serije: dict) -> None:
    """Linijski grafik jedne ili više serija nad istim satima."""
    podaci = pd.DataFrame(serije, index=pd.DatetimeIndex(vremena))
    st.line_chart(podaci, x_label="Vrijeme", y_label="Opterećenje")


def _obrisi_rezultate() -> None:
    """Rezultati pripadaju radnom folderu; posle promene foldera se ne prikazuju."""
    for kljuc in REZULTATI:
        st.session_state.pop(kljuc, None)


def _podrazumevani_neuroni(i: int) -> int:
    """Podrazumevani broj neurona u sloju `i` (od 0): sužava se, npr. 64 → 32 → 16 (odluka 7)."""
    neuroni = PODRAZUMEVANI_HIPERPARAMETRI.neuroni
    if i < len(neuroni):
        return neuroni[i]
    return max(1, neuroni[-1] // 2 ** (i - len(neuroni) + 1))


# --- bočna traka --------------------------------------------------------------------


def bocna_traka() -> Path | None:
    """Izbor radnog foldera (odluka 17); `None` ako folder ne postoji."""
    st.session_state.setdefault("radni_folder", str(PODRAZUMEVANI_RADNI_FOLDER))
    st.sidebar.header("Postavke")
    st.sidebar.text_input(
        "Radni folder",
        key="radni_folder",
        on_change=_obrisi_rezultate,
        help="Folder sa bazom (data/), verzijama modela (models/) i izvozima (exports/). "
             "Za simulaciju odbrane izaberite folder simulacija/.",
    )
    folder = Path(st.session_state["radni_folder"].strip().strip('"'))
    if not folder.is_dir():
        st.sidebar.error(f"Folder „{folder}“ ne postoji.")
        return None
    st.sidebar.caption(f"Baza: {folder / 'data' / 'potrosnja.db'}")
    return folder


# --- kartica „Uvoz“ -----------------------------------------------------------------


def kartica_uvoz(radni_folder: Path) -> None:
    st.subheader("Potrošnja")
    nacin = st.radio(
        "Izvor podataka o potrošnji",
        ("Izbor fajlova", "Folder"),
        horizontal=True,
        key="nacin_potrosnje",
    )
    if nacin == "Izbor fajlova":
        izabrani = st.file_uploader(
            "Fajlovi potrošnje (CSV)", type="csv", accept_multiple_files=True,
            key="fajlovi_potrosnje",
        )
    else:
        folder_potrosnje = st.text_input(
            "Folder sa fajlovima potrošnje",
            key="folder_potrosnje",
            help="Uvoze se svi fajlovi *_load.csv iz foldera i njegovih podfoldera.",
        )
    if st.button("Uvezi potrošnju", key="dugme_uvoz_potrosnje"):
        st.session_state.pop("rez_uvoza", None)
        with _akcija():
            if nacin == "Izbor fajlova":
                izvori = list(izabrani or [])
            else:
                izvori = _fajlovi_iz_foldera(folder_potrosnje)
            if izvori is not None:
                with st.spinner("Uvoz potrošnje je u toku…"), _baza(radni_folder) as conn:
                    st.session_state["rez_uvoza"] = uvoz.uvezi_potrosnju(conn, izvori)

    st.subheader("Meteorološki podaci")
    meteo_fajlovi = st.file_uploader(
        "Meteorološki fajlovi (CSV)", type="csv", accept_multiple_files=True,
        key="fajlovi_meteo",
    )
    if st.button("Uvezi meteorološke podatke", key="dugme_uvoz_meteo"):
        st.session_state.pop("rez_uvoza", None)
        with _akcija(), st.spinner("Uvoz meteoroloških podataka je u toku…"), \
                _baza(radni_folder) as conn:
            st.session_state["rez_uvoza"] = uvoz.uvezi_meteo(conn, list(meteo_fajlovi or []))

    izvestaji = st.session_state.get("rez_uvoza")
    if izvestaji:
        st.success(f"Uvoz je završen. Broj uvezenih fajlova: {len(izvestaji)}.")
        st.markdown("**Upravo uvezeni fajlovi**")
        tabela = pd.DataFrame([asdict(i) for i in izvestaji])
        st.dataframe(_tabela_dnevnika(tabela), hide_index=True)

    st.divider()
    with _akcija(), _baza(radni_folder) as conn:
        pregled = uvoz.pregled_baze(conn)
        dnevnik = uvoz.dnevnik_uvoza(conn)
        st.subheader("Podaci u bazi")
        st.write(_tekst_opsega("Potrošnja", pregled["potrosnja_od"], pregled["potrosnja_do"]))
        st.write(_tekst_opsega("Meteorološki podaci", pregled["meteo_od"], pregled["meteo_do"]))

        st.subheader("Dnevnik uvoza")
        if dnevnik.empty:
            st.info("Dnevnik uvoza je prazan.")
        else:
            st.caption("Najnoviji uvoz je na vrhu. Potrošnja: odbačene su 5-minutne tačke, "
                       "a popunjeni i prazni su sati. Meteorološki podaci: sve su ćelije.")
            st.dataframe(_tabela_dnevnika(dnevnik.iloc[::-1]), hide_index=True)


def _fajlovi_iz_foldera(tekst: str) -> list[Path] | None:
    """Fajlovi potrošnje iz foldera koji je korisnik upisao; `None` uz poruku ako ih nema."""
    tekst = (tekst or "").strip().strip('"')
    if not tekst:
        st.error("Upišite putanju foldera sa fajlovima potrošnje.")
        return None
    folder = Path(tekst)
    if not folder.is_dir():
        st.error(f"Folder „{folder}“ ne postoji.")
        return None
    fajlovi = uvoz.fajlovi_potrosnje_iz_foldera(folder)
    if not fajlovi:
        st.error(f"U folderu „{folder}“ nema fajlova potrošnje (*_load.csv).")
        return None
    return fajlovi


def _tekst_opsega(naziv: str, od, do) -> str:
    if od is None or pd.isna(od):
        return f"{naziv}: nema podataka."
    return f"{naziv}: od {_tekst_vremena(od)} do {_tekst_vremena(do)}."


# --- kartica „Trening“ --------------------------------------------------------------


def kartica_trening(radni_folder: Path) -> None:
    pregled = {}
    with _akcija(), _baza(radni_folder) as conn:
        pregled = uvoz.pregled_baze(conn)
    danas = date.today()
    od_baze = _datum_ili(pregled.get("potrosnja_od"), danas)
    do_baze = _datum_ili(pregled.get("potrosnja_do"), danas)
    if pregled and pregled.get("potrosnja_do") is None:
        st.info("U bazi nema podataka o potrošnji. Najprije uvezite podatke u kartici „Uvoz“.")

    st.subheader("Period")
    kolone = st.columns(2)
    # bez ključa: kad se posle uvoza promeni opseg u bazi, menja se i podrazumevani period
    od = kolone[0].date_input("Početak treninga", value=od_baze,
                              min_value=NAJRANIJI_DATUM, max_value=NAJKASNIJI_DATUM,
                              format="DD.MM.YYYY")
    do = kolone[1].date_input("Kraj treninga", value=do_baze,
                              min_value=NAJRANIJI_DATUM, max_value=NAJKASNIJI_DATUM,
                              format="DD.MM.YYYY")
    # st.caption("Korona-period od 15. 3. do 31. 5. 2020. se uvijek izuzima iz treninga.")
    kolone = st.columns(2)
    validacija_od = kolone[0].date_input(
        "Početak validacije", value=None, min_value=NAJRANIJI_DATUM,
        max_value=NAJKASNIJI_DATUM, format="DD.MM.YYYY", key="validacija_od",
        help="Neobavezno. Prazno znači trening bez validacije.")
    validacija_do = kolone[1].date_input(
        "Kraj validacije", value=None, min_value=NAJRANIJI_DATUM,
        max_value=NAJKASNIJI_DATUM, format="DD.MM.YYYY", key="validacija_do",
        help="Neobavezno. Prazno znači trening bez validacije.")

    st.subheader("Mreža")
    hp = PODRAZUMEVANI_HIPERPARAMETRI
    broj_slojeva = st.number_input(
        "Broj skrivenih slojeva", min_value=1, max_value=MAKS_SLOJEVA,
        value=len(hp.neuroni), step=1, key="broj_slojeva")
    kolone = st.columns(int(broj_slojeva))
    neuroni = [
        kolone[i].number_input(f"Neurona u sloju {i + 1}", min_value=1, max_value=4096,
                               value=_podrazumevani_neuroni(i), step=1, key=f"neuroni_{i}")
        for i in range(int(broj_slojeva))
    ]

    kolone = st.columns(3)
    epohe = kolone[0].number_input("Broj epoha", min_value=1, max_value=10_000,
                                   value=hp.epohe, step=1, key="epohe")
    batch = kolone[1].number_input("Veličina batch-a", min_value=1, max_value=1_000_000,
                                   value=hp.batch, step=1, key="batch")
    stopa_ucenja = kolone[2].number_input(
        "Stopa učenja", min_value=0.000001, max_value=1.0, value=hp.stopa_ucenja,
        step=0.0001, format="%.6f", key="stopa_ucenja")
    kolone = st.columns(3)
    aktivacija = kolone[0].selectbox("Aktivaciona funkcija", AKTIVACIJE,
                                     index=AKTIVACIJE.index(hp.aktivacija), key="aktivacija")
    funkcija_gubitka = kolone[1].selectbox(
        "Funkcija gubitka", FUNKCIJE_GUBITKA,
        index=FUNKCIJE_GUBITKA.index(KONFIGURACIJA_MODELA["funkcija_gubitka"]),
        key="funkcija_gubitka")
    zemlja = kolone[2].text_input("Zemlja praznika", value=PODRAZUMEVANA_ZEMLJA,
                                  key="zemlja", help="Oznaka države za kalendar praznika.")

    if st.button(TEKSTOVI["dugme_trening"], type="primary", key="dugme_trening"):
        st.session_state.pop("rez_treninga", None)
        izbor = Hiperparametri(
            neuroni=[int(n) for n in neuroni],
            epohe=int(epohe),
            batch=int(batch),
            stopa_ucenja=float(stopa_ucenja),
            aktivacija=aktivacija,
            funkcija_gubitka=funkcija_gubitka,
        )
        with _akcija(), st.spinner("Trening je u toku…"), _baza(radni_folder) as conn:
            r = trening.treniraj(conn, radni_folder, od, do, izbor, zemlja=zemlja.strip(),
                                 validacija_od=validacija_od, validacija_do=validacija_do)
            st.session_state["rez_treninga"] = {
                "verzija": r.verzija,
                "opis": r.info.get("opis", r.verzija),
                "metrike": (metrike.tekst_metrika(r.metrike_validacije)
                            if r.metrike_validacije is not None else None),
                "najbolja_epoha": r.najbolja_epoha,
            }

    rez = st.session_state.get("rez_treninga")
    if rez:
        # poruka tek posle povratka iz treniraj, kada je model već sačuvan (odluka 8)
        st.success(TEKSTOVI["poruka_trening"])
        st.write(f"Nova verzija modela: **{rez['opis']}** (folder models/{rez['verzija']})")
        if rez["metrike"] is not None:
            st.write(f"Greška na validaciji: {rez['metrike']}")
            st.write(f"Najbolja epoha: {rez['najbolja_epoha']}")


# --- kartica „Prognoza“ -------------------------------------------------------------


def kartica_prognoza(radni_folder: Path) -> date | None:
    """Vraća podrazumevani početak prognoze (i za karticu „Prikaz“)."""
    pocetak_baze = None
    with _akcija(), _baza(radni_folder) as conn:
        pocetak_baze = prognoza.podrazumevani_pocetak(conn)
    verzije = []
    with _akcija():
        verzije = verzije_modela.lista_verzija(radni_folder)

    if not verzije:
        st.info("U radnom folderu nema sačuvanih verzija modela. "
                "Najprije pokrenite trening u kartici „Trening“.")
    opisi = {v.naziv: v.opis for v in verzije}
    # bez ključa: posle novog treninga podrazumevano je izabrana najnovija verzija (odluka 18)
    verzija = st.selectbox("Verzija modela", list(opisi), format_func=opisi.get,
                           index=0 if verzije else None)

    kolone = st.columns(2)
    pocetak = kolone[0].date_input(
        "Početni datum prognoze", value=pocetak_baze or date.today(),
        min_value=NAJRANIJI_DATUM, max_value=NAJKASNIJI_DATUM, format="DD.MM.YYYY",
        help="Podrazumijevano je prvi dan poslije posljednjih podataka o potrošnji.")
    broj_dana = kolone[1].number_input("Broj dana", min_value=1, max_value=MAKS_DANA_PROGNOZE,
                                       value=MAKS_DANA_PROGNOZE, step=1, key="broj_dana")

    if st.button(TEKSTOVI["dugme_prognoza"], type="primary", key="dugme_prognoza",
                 disabled=not verzije):
        st.session_state.pop("rez_prognoze", None)
        with _akcija(), st.spinner("Prognoza je u toku…"), _baza(radni_folder) as conn:
            r = prognoza.pokreni_prognozu(conn, radni_folder, pocetak, int(broj_dana), verzija)
            st.session_state["rez_prognoze"] = (r, opisi.get(verzija, verzija))

    if "rez_prognoze" in st.session_state:
        r, opis = st.session_state["rez_prognoze"]
        vremena = r.prognoza["vreme"]
        st.success(f"Prognoza je izvršena: {len(r.prognoza)} sati, od "
                   f"{_tekst_vremena(vremena.iloc[0])} do {_tekst_vremena(vremena.iloc[-1])}, "
                   f"model {opis}.")
        for poruka in r.poruke:
            st.info(poruka)
        st.dataframe(pd.DataFrame({
            KOLONE_IZVOZA[0]: vremena.map(_tekst_vremena),
            KOLONE_IZVOZA[1]: r.prognoza["opterecenje"].map(_tekst_broja),
        }), hide_index=True)
        _grafik(vremena, {KOLONE_IZVOZA[1]: r.prognoza["opterecenje"].to_numpy()})
        st.write(f"Prognoza je automatski sačuvana u fajl: {r.csv_putanja}")
        st.download_button(
            "Preuzmi CSV",
            data=prognoza.csv_izvoza(r.prognoza),
            file_name=r.csv_putanja.name,
            mime="text/csv",
            on_click="ignore",
            key="preuzmi_prognozu",
        )

    # faza 8: popunjavanje obrasca za odbranu (odluke 12, 17 i 27)
    _odeljak_obrasca(radni_folder)

    return pocetak_baze


# faza 8
def _odeljak_obrasca(radni_folder: Path) -> None:
    """Popunjava `forecast_template.csv` najnovijom prognozom (servis `odbrana`).

    Naziv izlaza unosi korisnik (odluka 27); `Prezime_Ime_BrojIndeksa.csv` je samo uzorak.
    Rezultat se pamti uz radni folder, pa se posle promene foldera ne prikazuje.
    """
    # faza 8: servis odbrane i kolone obrasca koristi samo ovaj odeljak
    from services import odbrana
    from services.konfiguracija import KOLONE_OBRASCA

    st.divider()
    st.subheader("Popunjavanje obrasca")
    st.caption("Kolona Load obrasca popunjava se posljednjom prognozom za svaki sat. "
               "Prije popunjavanja pokrenite prognozu za cijeli period obrasca.")
    obrazac = st.file_uploader("Obrazac (forecast_template.csv)", type="csv",
                               key="obrazac_odbrane")
    naziv_izlaza = st.text_input(
        "Naziv izlaznog fajla", key="naziv_izlaza", placeholder="Prezime_Ime_BrojIndeksa.csv",
        help="Fajl se čuva u folderu exports/ radnog foldera; naziv mora da se završava "
             "na .csv.")

    if st.button("Popuni obrazac", key="dugme_obrazac"):
        st.session_state.pop("rez_obrasca", None)
        with _akcija(), _baza(radni_folder) as conn:
            df, putanja = odbrana.popuni_obrazac(conn, radni_folder, obrazac, naziv_izlaza)
            st.session_state["rez_obrasca"] = (str(radni_folder), df, putanja)

    rez = st.session_state.get("rez_obrasca")
    if not rez or rez[0] != str(radni_folder):
        return
    _, df, putanja = rez
    st.success(f"Obrazac je popunjen: {len(df)} redova. Sačuvan je u fajl: {putanja}")
    if df.attrs.get("sat_oznacen_krajem"):
        st.info("Obrazac označava sat njegovim krajem (od 01:00 do 24:00), pa je u svaki red "
                "upisana prognoza za sat koji se u njemu završava.")
    st.dataframe(pd.DataFrame({
        KOLONE_OBRASCA[0]: df[KOLONE_OBRASCA[0]],
        KOLONE_OBRASCA[1]: df[KOLONE_OBRASCA[1]].map(_tekst_broja),
    }), hide_index=True)
    st.download_button(
        "Preuzmi popunjeni obrazac",
        data=df.attrs["csv"],
        file_name=putanja.name,
        mime="text/csv",
        on_click="ignore",
        key="preuzmi_obrazac",
    )


# --- kartica „Prikaz“ ---------------------------------------------------------------


def kartica_prikaz(radni_folder: Path, pocetak_baze: date | None) -> None:
    # podrazumevani opseg: poslednja pokrenuta prognoza, inače sedmica od podrazumevanog početka
    if "rez_prognoze" in st.session_state:
        vremena = st.session_state["rez_prognoze"][0].prognoza["vreme"]
        od_podr, do_podr = vremena.iloc[0].date(), vremena.iloc[-1].date()
    else:
        od_podr = pocetak_baze or date.today()
        do_podr = od_podr + timedelta(days=MAKS_DANA_PROGNOZE - 1)

    kolone = st.columns(2)
    od = kolone[0].date_input("Prikaz od", value=od_podr, min_value=NAJRANIJI_DATUM,
                              max_value=NAJKASNIJI_DATUM, format="DD.MM.YYYY")
    do = kolone[1].date_input("Prikaz do", value=do_podr, min_value=NAJRANIJI_DATUM,
                              max_value=NAJKASNIJI_DATUM, format="DD.MM.YYYY")

    with _akcija(), _baza(radni_folder) as conn:
        df, sa_prognozom, ukupno = prognoza.prognoze_za_prikaz(conn, od, do)
        if sa_prognozom == 0:
            st.info("U izabranom periodu nema prognoza.")
            return
        if sa_prognozom < ukupno:
            st.info(f"Prikazano {sa_prognozom} od {ukupno} sati.")
        else:
            st.caption(f"Prikazano {sa_prognozom} od {ukupno} sati.")

        ima_ostvareno = bool(df["ostvareno"].notna().any())
        if ima_ostvareno:
            po_satu = df.set_index("vreme")
            m = metrike.izracunaj_metrike(po_satu["ostvareno"], po_satu["opterecenje"])
            st.write(f"Poređenje sa ostvarenom potrošnjom: {metrike.tekst_metrika(m)}")

        tabela = {
            KOLONE_IZVOZA[0]: df["vreme"].map(_tekst_vremena),
            KOLONE_IZVOZA[1]: df["opterecenje"].map(_tekst_broja),
        }
        serije = {KOLONE_IZVOZA[1]: df["opterecenje"].to_numpy()}
        if ima_ostvareno:
            tabela[KOLONA_OSTVARENO] = df["ostvareno"].map(_tekst_broja)
            serije[KOLONA_OSTVARENO] = df["ostvareno"].to_numpy()
        tabela["Verzija modela"] = df["verzija_modela"]
        tabela["Vrijeme izvršavanja prognoze"] = df["vreme_izvrsavanja"].map(_tekst_vremena)
        st.dataframe(pd.DataFrame(tabela), hide_index=True)
        _grafik(df["vreme"], serije)

        st.download_button(
            "Izvezi CSV",
            data=prognoza.csv_izvoza(df),
            file_name=f"prikaz_{od:%Y-%m-%d}_{do:%Y-%m-%d}.csv",
            mime="text/csv",
            on_click="ignore",
            key="izvezi_prikaz",
        )


# --- glavni deo ---------------------------------------------------------------------


def main() -> None:
    st.set_page_config(page_title="Prognoza potrošnje", layout="wide")
    st.title("Prognoza potrošnje električne energije")

    radni_folder = bocna_traka()
    if radni_folder is None:
        st.error("Izaberite postojeći radni folder u bočnoj traci.")
        return

    uvoz_k, trening_k, prognoza_k, prikaz_k = st.tabs(KARTICE)
    with uvoz_k:
        kartica_uvoz(radni_folder)
    with trening_k:
        kartica_trening(radni_folder)
    with prognoza_k:
        pocetak_baze = kartica_prognoza(radni_folder)
    with prikaz_k:
        kartica_prikaz(radni_folder, pocetak_baze)


main()
