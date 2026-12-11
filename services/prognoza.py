"""Prognoza, nedostajući ulazi, izvoz i prikaz (faza 5).

Odluke: 5 i 9 (najnovija prognoza, izvoz i prikaz), 6 (metrike), 8 (tekstovi i format
izvoza), 11 (nedostajući ulazi), 18 (verzija modela), 29, 35 i 36.

Izraz „pokretanje prognoze“ označava jedan klik na „Pokreni prognozu“; reč „verzija“ se
odnosi samo na model (odluka 21).
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
import pandas as pd

from data_access import repozitorijum
from services import priprema, trening
from services.konfiguracija import (
    ENKODING_IZVOZA,
    KOLONE_IZVOZA,
    MAKS_DANA_PROGNOZE,
    MAKS_SATI_VAN_METEO_PERIODA,
    ZAMENE_POTROSNJE_DANA,
)
from services.putanje import folder_izvoza
from services.tipovi import NevazeciZahtev, PrognozaOdbijena, RezultatPrognoze
from services.verzije_modela import ucitaj_verziju

if TYPE_CHECKING:
    import sqlite3

# Pomaci potrošnje redom kojim se pokušavaju: pravi ulaz (7 dana), pa zamene (odluka 11)
_POMACI_DANA = (priprema.POMAK_SATI // 24, *ZAMENE_POTROSNJE_DANA)

_ODBIJENA = "Prognoza nije pokrenuta: "


def _tekst_sata(t: pd.Timestamp) -> str:
    """Sat za poruku korisniku, npr. '6. 9. 2021. 23:00'."""
    return f"{t.day}. {t.month}. {t.year}. {t:%H:%M}"


def _tekst_dana(dani: tuple[int, ...]) -> str:
    """'7, 14, 21 ni 28' za poruku o potrošnji koja nedostaje."""
    return ", ".join(str(d) for d in dani[:-1]) + f" ni {dani[-1]}"


# --- podrazumevani početak --------------------------------------------------------


def podrazumevani_pocetak(conn: sqlite3.Connection) -> date | None:
    """Dan posle poslednjeg sata sa vrednošću potrošnje; `None` ako potrošnje nema (odluka 11)."""
    _, poslednji = repozitorijum.opseg_potrosnje(conn)
    if poslednji is None:
        return None
    return (poslednji.normalize() + pd.Timedelta(days=1)).date()


# --- ulazi prognoze (odluka 11) -----------------------------------------------------


def _potrosnja_pre_7d(conn: sqlite3.Connection,
                      sati: pd.DatetimeIndex) -> tuple[pd.Series, list[str]]:
    """Potrošnja pre 7 dana za svaki sat, sa zamenama iz ranijih sedmica (odluka 11).

    Za svaki sat uzima vrednost tačno 168 h ranije; ako je nema, isti sat pre 14, 21, pa 28
    dana. Čita se samo potrošnja **pre** prvog sata prognoze, pa nijedan ulaz ne zavisi od
    potrošnje u satu cilja ili kasnije. Vraća seriju (indeks = `sati`) i poruke o zamenama;
    baca `PrognozaOdbijena` ako za neki sat nema nijedne vrednosti.
    """
    najdalji = max(_POMACI_DANA) * 24
    potrosnja = priprema._potrosnja_po_satu(conn, sati[0] - pd.Timedelta(hours=najdalji),
                                            sati[0] - pd.Timedelta(hours=1))

    pomak = pd.Series(np.nan, index=sati, name="potrosnja_pre_7d")
    poruke = []
    for i, dani in enumerate(_POMACI_DANA):
        kandidat = priprema._pomeri(potrosnja, sati, dani * 24)
        popuni = pomak.isna() & kandidat.notna()
        pomak[popuni] = kandidat[popuni]
        if i > 0 and popuni.any():
            poruke.append(f"Za {int(popuni.sum())} od {len(sati)} sati korišćena je potrošnja "
                          f"od prije {dani} dana.")

    bez = pomak.isna()
    if bez.any():
        prvi = sati[bez.to_numpy()][0]
        raise PrognozaOdbijena(
            f"{_ODBIJENA}za {int(bez.sum())} od {len(sati)} sati nema potrošnje ni prije "
            f"{_tekst_dana(_POMACI_DANA)} dana (prvi takav sat je {_tekst_sata(prvi)}). "
            "Uvezite potrošnju ili izaberite drugi početni datum."
        )
    return pomak, poruke


def _meteo_ulazi(conn: sqlite3.Connection, sati: pd.DatetimeIndex,
                 kolone: list[str]) -> tuple[pd.DataFrame, list[str]]:
    """Meteo ulazi za svaki sat prognoze, popunjeni po odlukama 3, 11 i 16.

    Popunjavaju se samo `kolone` (meteo ulazi verzije modela). Uvezeni period je
    `opseg_meteo` (svi redovi, i potpuno prazni). Unutar njega se svaka rupa popunjava
    linearnom interpolacijom, a na krajevima perioda najbližom važećom vrednošću. Van njega
    se najviše `MAKS_SATI_VAN_METEO_PERIODA` sati popunjava najbližom vrednošću; ako
    horizont izlazi dalje, baca `PrognozaOdbijena`.
    """
    if not kolone:
        return pd.DataFrame(index=sati), []

    m_od, m_do = repozitorijum.opseg_meteo(conn)
    if m_od is None:
        raise PrognozaOdbijena(f"{_ODBIJENA}u bazi nema meteoroloških podataka. "
                               "Uvezite ih prije prognoze.")
    van = pd.Timedelta(hours=MAKS_SATI_VAN_METEO_PERIODA)
    kraj_prvog_dana = sati[0] + pd.Timedelta(hours=23)
    if kraj_prvog_dana > m_do + van:
        # ni prognoza od jednog dana ne bi prošla, pa manji broj dana ne pomaže
        raise PrognozaOdbijena(
            f"{_ODBIJENA}meteorološki podaci postoje do {_tekst_sata(m_do)}, izaberite raniji "
            "početni datum ili uvezite meteorološke podatke za period prognoze."
        )
    if sati[-1] > m_do + van:
        raise PrognozaOdbijena(
            f"{_ODBIJENA}meteorološki podaci postoje do {_tekst_sata(m_do)}, "
            "izaberite manji broj dana."
        )
    if sati[0] < m_od - van:
        raise PrognozaOdbijena(
            f"{_ODBIJENA}meteorološki podaci postoje tek od {_tekst_sata(m_od)}, "
            "izaberite kasniji početni datum."
        )

    # ceo uvezeni period: najbliža važeća vrednost može biti daleko od horizonta
    period = pd.date_range(m_od, m_do, freq="h", name="vreme")
    sirovo = priprema._meteo_po_satu(conn, period, kolone)
    prazne = [k for k in kolone if sirovo[k].isna().all()]
    if prazne:
        raise PrognozaOdbijena(
            f"{_ODBIJENA}u bazi nema nijedne vrijednosti meteorološke kolone "
            f"{', '.join(prazne)}."
        )
    popunjeno = sirovo.interpolate(method="linear", limit_area="inside").ffill().bfill()

    # van perioda (najviše MAKS_SATI_VAN_METEO_PERIODA sati): najbliža vrednost
    sve = pd.date_range(min(sati[0], m_od), max(sati[-1], m_do), freq="h", name="vreme")
    meteo = popunjeno.reindex(sve).ffill().bfill().reindex(sati)

    poruke = []
    u_periodu = (sati >= m_od) & (sati <= m_do)
    rupe = sirovo.reindex(sati).isna().any(axis=1).to_numpy() & u_periodu
    if rupe.any():
        poruke.append(f"Za {int(rupe.sum())} od {len(sati)} sati nedostajući meteorološki "
                      "podaci popunjeni su iz susjednih sati.")
    posle = int((sati > m_do).sum())
    if posle:
        poruke.append(f"Za {posle} sati poslije {_tekst_sata(m_do)} (kraj meteoroloških "
                      "podataka) korišćena je posljednja poznata vrijednost.")
    pre = int((sati < m_od).sum())
    if pre:
        poruke.append(f"Za {pre} sati prije {_tekst_sata(m_od)} (početak meteoroloških "
                      "podataka) korišćena je prva poznata vrijednost.")
    return meteo, poruke


def _ulazi_prognoze(conn: sqlite3.Connection, sati: pd.DatetimeIndex,
                    info: dict) -> tuple[pd.DataFrame, list[str]]:
    """Ulazi modela za sate prognoze prema `info.json` verzije (odluke 11, 19, 28 i 35).

    Posle zamena potrošnje i popunjavanja meteo podataka ulaze pravi
    `priprema.napravi_ulaze`; kolone moraju biti tačno `info['ulazi']` (greška u programu).
    """
    konfiguracija = info["konfiguracija_modela"]
    zemlja = info["zemlja_praznika"]
    pomak, poruke_potrosnje = _potrosnja_pre_7d(conn, sati)
    meteo, poruke_meteo = _meteo_ulazi(conn, sati, list(konfiguracija["meteo_ulazi"]))

    X = priprema.napravi_ulaze(sati, pomak, meteo, konfiguracija, zemlja)
    if list(X.columns) != list(info["ulazi"]):
        raise ValueError(
            f"Kolone ulaza prognoze {list(X.columns)} nisu lista ulaza verzije modela "
            f"{list(info['ulazi'])}."
        )
    return X, poruke_potrosnje + poruke_meteo


# --- pokretanje prognoze ------------------------------------------------------------


def _proveri_zahtev(pocetak, broj_dana) -> date:
    """Proverava početni datum i broj dana; vraća početni datum (odluka 11, zadatak)."""
    ceo = isinstance(broj_dana, (int, np.integer)) and not isinstance(broj_dana, bool)
    if not ceo or not 1 <= broj_dana <= MAKS_DANA_PROGNOZE:
        raise PrognozaOdbijena(
            f"{_ODBIJENA}broj dana prognoze mora biti cio broj od 1 do {MAKS_DANA_PROGNOZE}."
        )
    if pocetak is None:
        raise PrognozaOdbijena(f"{_ODBIJENA}izaberite početni datum prognoze.")
    return pd.Timestamp(pocetak).date()


def _putanja_izvoza(radni_folder: Path, pocetak: date, broj_dana: int,
                    vreme_izvrsavanja: pd.Timestamp) -> Path:
    """Putanja automatskog izvoza, npr. `exports/prognoza_2021-08-31_7d_20261210-140322.csv`.

    Postojeći fajl se ne prepisuje: dva pokretanja u istoj sekundi dobijaju nastavak `_2`, `_3`…
    """
    folder = folder_izvoza(radni_folder)
    osnova = (f"prognoza_{pocetak:%Y-%m-%d}_{int(broj_dana)}d_"
              f"{vreme_izvrsavanja:%Y%m%d-%H%M%S}")
    putanja = folder / f"{osnova}.csv"
    redni = 2
    while putanja.exists():
        putanja = folder / f"{osnova}_{redni}.csv"
        redni += 1
    return putanja


def pokreni_prognozu(
    conn: sqlite3.Connection, radni_folder: Path, pocetak: date, broj_dana: int, verzija: str
) -> RezultatPrognoze:
    """Pravi prognozu za `broj_dana` dana od `pocetak` 00:00 izabranom verzijom modela.

    Pre modela proverava i popunjava ulaze (odluka 11) i baca `PrognozaOdbijena` ako to nije
    moguće; odbijena prognoza ne ostavlja trag ni u bazi ni u `exports/`. Ulaze pravi
    `napravi_ulaze`, a kolone moraju biti tačno `info['ulazi']` verzije (odluka 35). Rezultat
    upisuje u bazu i automatski izvozi u CSV u `exports/` (odluka 9).
    """
    pocetak = _proveri_zahtev(pocetak, broj_dana)
    broj_dana = int(broj_dana)
    sati = priprema._sati_perioda(pocetak, pocetak + timedelta(days=broj_dana - 1))

    # konfiguracija ulaza i zemlja praznika dolaze iz info.json verzije, ne iz konstante (odluka 19)
    model, skaler, info = ucitaj_verziju(radni_folder, verzija)

    # sve provere pre modela; do ovde ništa nije upisano ni u bazu ni u exports/
    X, poruke = _ulazi_prognoze(conn, sati, info)

    y = trening.predvidi(model, skaler, X)
    prognoza = pd.DataFrame({"vreme": sati, "opterecenje": y.to_numpy(dtype=float)})
    if not np.isfinite(prognoza["opterecenje"]).all():
        raise ValueError("Model je dao prognozu koja nije konačan broj.")

    vreme_izvrsavanja = pd.Timestamp.now().floor("s")
    folder_izvoza(radni_folder).mkdir(parents=True, exist_ok=True)
    csv_putanja = _putanja_izvoza(radni_folder, pocetak, broj_dana, vreme_izvrsavanja)

    pokretanje_id = repozitorijum.upisi_pokretanje_prognoze(
        conn, vreme_izvrsavanja, sati[0], broj_dana, verzija, csv_putanja, prognoza
    )
    csv_putanja.write_bytes(csv_izvoza(prognoza))

    return RezultatPrognoze(
        prognoza=prognoza,
        pokretanje_id=int(pokretanje_id),
        csv_putanja=csv_putanja,
        poruke=poruke,
    )


# --- prikaz i izvoz -----------------------------------------------------------------


def prognoze_za_prikaz(
    conn: sqlite3.Connection, od: date, do: date
) -> tuple[pd.DataFrame, int, int]:
    """Najnovija prognoza po satu za period od `od` do `do` (ceo dan, uključivo), sa ostvarenim.

    Vraća `(df, sati_sa_prognozom, ukupno_sati)`; `df` ima i kolonu `ostvareno` (NaN ako
    stvarne potrošnje nema). Odluke 5, 9 i 29.

    `df` ima samo sate za koje prognoza postoji, sortirano po vremenu, sa kolonama
    `[vreme, opterecenje, pokretanje_id, vreme_izvrsavanja, verzija_modela, ostvareno]`.
    Za svaki sat uzima se prognoza iz pokretanja sa najvećim `id`, pa prikaz može da
    kombinuje više pokretanja. Baca `NevazeciZahtev` ako je `od` posle `do`.
    """
    if od is None or do is None:
        raise NevazeciZahtev("Izaberite početni i krajnji datum prikaza.")
    if pd.Timestamp(od) > pd.Timestamp(do):
        raise NevazeciZahtev("Početni datum prikaza je poslije krajnjeg datuma.")
    sati = priprema._sati_perioda(od, do)

    df = repozitorijum.citaj_najnovije_prognoze(conn, sati[0], sati[-1])
    ostvareno = priprema._potrosnja_po_satu(conn, sati[0], sati[-1])
    df["ostvareno"] = ostvareno.reindex(pd.DatetimeIndex(df["vreme"])).to_numpy(dtype=float)
    df = df.reset_index(drop=True)
    return df, int(len(df)), int(len(sati))


def csv_izvoza(df: pd.DataFrame) -> bytes:
    """CSV izvoz prognoze sa kolonama i enkodingom iz odluke 8.

    Koristi samo kolone `vreme` i `opterecenje` (ostale zanemaruje); vreme kao
    'YYYY-MM-DD HH:MM', decimalna tačka. Isti format za automatski izvoz i za izvoz iz kartice
    „Prikaz“ (odluka 36).

    Separator je zarez, kraj reda `\\n`, a enkoding `ENKODING_IZVOZA` (UTF-8 sa BOM-om, da
    Excel ispravno prikaže „ć“).
    """
    izvoz = pd.DataFrame({
        KOLONE_IZVOZA[0]: pd.to_datetime(df["vreme"]).dt.strftime("%Y-%m-%d %H:%M"),
        KOLONE_IZVOZA[1]: pd.to_numeric(df["opterecenje"]).astype(float),
    })
    tekst = izvoz.to_csv(index=False, sep=",", decimal=".", lineterminator="\n")
    return tekst.encode(ENKODING_IZVOZA)
