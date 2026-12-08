"""Sve funkcije čitanja i pisanja u bazu (ugovor, odeljak 5; odluke 5, 21, 25, 33 i 34).

Pravila:
- vreme je u bazi tekst `YYYY-MM-DD HH:MM:SS`, a u Pythonu `pd.Timestamp` bez zone (ugovor, odeljak 3);
- `od` i `do` su `pd.Timestamp` ili `None` (bez granice), uključivo;
- svaka funkcija upisa sama završava svoju transakciju (commit, a kod greške rollback);
- nijedna funkcija ne zatvara konekciju.
"""

import datetime
import sqlite3
from contextlib import contextmanager
from pathlib import Path

import numpy as np
import pandas as pd

FORMAT_VREMENA = "%Y-%m-%d %H:%M:%S"


# --- pomoćne funkcije ---------------------------------------------------------


@contextmanager
def _transakcija(conn: sqlite3.Connection):
    """Izvršava blok kao jednu transakciju: commit na kraju, rollback kod greške."""
    if not conn.in_transaction:
        conn.execute("BEGIN")
    try:
        yield
    except BaseException:
        conn.rollback()
        raise
    else:
        conn.commit()


def _vreme_u_tekst(vreme) -> str | None:
    """Pretvara jedno vreme (Timestamp, datetime, date ili tekst) u tekst za bazu."""
    if vreme is None or (not isinstance(vreme, str) and pd.isna(vreme)):
        return None
    t = pd.Timestamp(vreme)
    if t.tzinfo is not None:
        raise ValueError(f"Vreme mora biti bez vremenske zone: {vreme!r}")
    return t.strftime(FORMAT_VREMENA)


def _kolona_vremena_u_tekst(vremena: pd.Series) -> list[str]:
    """Pretvara kolonu vremena u listu tekstova; prazno vreme nije dozvoljeno."""
    t = pd.to_datetime(vremena)
    if getattr(t.dt, "tz", None) is not None:
        raise ValueError("Vreme mora biti bez vremenske zone.")
    if t.isna().any():
        raise ValueError("Kolona 'vreme' ne sme imati prazne vrednosti.")
    return t.dt.strftime(FORMAT_VREMENA).tolist()


def _tekst_u_vreme(kolona: pd.Series) -> pd.Series:
    """Pretvara kolonu teksta iz baze u `datetime64` bez zone (NULL postaje NaT)."""
    return pd.to_datetime(kolona, format=FORMAT_VREMENA)


def _brojevi(kolona: pd.Series) -> list[float | None]:
    """Vrednosti brojne kolone za upis: NaN i None postaju NULL."""
    brojevi = pd.to_numeric(kolona)
    return [None if pd.isna(v) else float(v) for v in brojevi.tolist()]


def _tekstovi(kolona: pd.Series) -> list[str | None]:
    """Vrednosti tekstualne kolone za upis: NaN i None postaju NULL."""
    return [None if pd.isna(v) else str(v) for v in kolona.tolist()]


def _sql_vrednost(v):
    """Pretvara jednu vrednost u tip koji `sqlite3` prima (vremena u tekst)."""
    if v is None:
        return None
    if isinstance(v, (pd.Timestamp, datetime.datetime, datetime.date, np.datetime64)):
        return _vreme_u_tekst(v)
    try:
        if pd.isna(v):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(v, np.generic):
        return v.item()
    if isinstance(v, Path):
        return str(v)
    return v


def _kolone_tabele(conn: sqlite3.Connection, tabela: str) -> dict[str, str]:
    """Kolone tabele i njihovi tipovi, redom iz šeme."""
    return {red[1]: red[2].upper() for red in conn.execute(f"PRAGMA table_info({tabela})")}


def _meteo_kolone(conn: sqlite3.Connection) -> dict[str, str]:
    """Meteo kolone šeme (bez `vreme`) i njihovi tipovi."""
    kolone = _kolone_tabele(conn, "meteo")
    kolone.pop("vreme")
    return kolone


def _uslov_opsega(kolona: str, od, do) -> tuple[str, list[str]]:
    """WHERE uslov za uključive granice; `None` znači bez granice."""
    delovi, parametri = [], []
    if od is not None:
        delovi.append(f"{kolona} >= ?")
        parametri.append(_vreme_u_tekst(od))
    if do is not None:
        delovi.append(f"{kolona} <= ?")
        parametri.append(_vreme_u_tekst(do))
    uslov = (" WHERE " + " AND ".join(delovi)) if delovi else ""
    return uslov, parametri


def _opseg(conn: sqlite3.Connection, sql: str) -> tuple[pd.Timestamp | None, pd.Timestamp | None]:
    prvi, poslednji = conn.execute(sql).fetchone()
    if prvi is None:
        return None, None
    return pd.Timestamp(prvi), pd.Timestamp(poslednji)


# --- potrošnja ----------------------------------------------------------------


def upisi_potrosnju(conn: sqlite3.Connection, df: pd.DataFrame) -> int:
    """Upisuje satnu potrošnju zamenom po satu i vraća broj upisanih redova.

    Kolone: `vreme`, `opterecenje`. Ako sat postoji, nova vrednost zamenjuje staru (odluka 5),
    ali NULL ne briše postojeću vrednost (odluka 33). NaN se upisuje kao NULL.
    """
    redovi = list(zip(_kolona_vremena_u_tekst(df["vreme"]), _brojevi(df["opterecenje"])))
    sql = (
        "INSERT INTO potrosnja (vreme, opterecenje) VALUES (?, ?) "
        "ON CONFLICT(vreme) DO UPDATE SET "
        "opterecenje = COALESCE(excluded.opterecenje, opterecenje)"
    )
    with _transakcija(conn):
        conn.executemany(sql, redovi)
    return len(redovi)


def citaj_potrosnju(conn: sqlite3.Connection, od=None, do=None) -> pd.DataFrame:
    """Vraća `[vreme, opterecenje]` za sate od `od` do `do` (uključivo), sortirano po vremenu.

    NULL vrednosti se čitaju kao NaN.
    """
    uslov, parametri = _uslov_opsega("vreme", od, do)
    df = pd.read_sql_query(
        f"SELECT vreme, opterecenje FROM potrosnja{uslov} ORDER BY vreme", conn, params=parametri
    )
    df["vreme"] = _tekst_u_vreme(df["vreme"])
    df["opterecenje"] = df["opterecenje"].astype(float)
    return df


def opseg_potrosnje(conn: sqlite3.Connection) -> tuple[pd.Timestamp | None, pd.Timestamp | None]:
    """Prvi i poslednji sat koji ima vrednost potrošnje (NULL sati se ne računaju)."""
    return _opseg(
        conn, "SELECT MIN(vreme), MAX(vreme) FROM potrosnja WHERE opterecenje IS NOT NULL"
    )


# --- meteo --------------------------------------------------------------------


def upisi_meteo(conn: sqlite3.Connection, df: pd.DataFrame) -> int:
    """Upisuje satne meteo podatke zamenom po satu i vraća broj upisanih redova.

    Kolone: `vreme` i bilo koji podskup meteo kolona iz šeme. Menjaju se samo kolone koje `df`
    ima; ostale kolone postojećeg reda zadržavaju vrednost (odluka 21). NULL ne briše
    postojeću vrednost (odluka 33). Kolona koje nema u šemi izaziva `ValueError`.
    """
    tipovi = _meteo_kolone(conn)
    kolone = [k for k in df.columns if k != "vreme"]
    nepoznate = [k for k in kolone if k not in tipovi]
    if nepoznate:
        raise ValueError(f"Kolone kojih nema u tabeli meteo: {nepoznate}")

    vrednosti = [_kolona_vremena_u_tekst(df["vreme"])]
    for k in kolone:
        vrednosti.append(_tekstovi(df[k]) if tipovi[k] == "TEXT" else _brojevi(df[k]))
    redovi = list(zip(*vrednosti))

    spisak = ", ".join(["vreme", *kolone])
    mesta = ", ".join("?" * (len(kolone) + 1))
    if kolone:
        izmene = ", ".join(f"{k} = COALESCE(excluded.{k}, {k})" for k in kolone)
        na_sukob = f"DO UPDATE SET {izmene}"
    else:
        na_sukob = "DO NOTHING"
    sql = f"INSERT INTO meteo ({spisak}) VALUES ({mesta}) ON CONFLICT(vreme) {na_sukob}"
    with _transakcija(conn):
        conn.executemany(sql, redovi)
    return len(redovi)


def citaj_meteo(conn: sqlite3.Connection, od=None, do=None, kolone=None) -> pd.DataFrame:
    """Vraća `[vreme, *kolone]` za sate od `od` do `do` (uključivo), sortirano po vremenu.

    `kolone=None` znači sve meteo kolone iz šeme. Brojne kolone su `float` (NULL je NaN),
    a `conditions` je tekst (NULL je prazna vrednost, `pd.isna` je tačno).
    """
    tipovi = _meteo_kolone(conn)
    kolone = list(tipovi) if kolone is None else list(kolone)
    nepoznate = [k for k in kolone if k not in tipovi]
    if nepoznate:
        raise ValueError(f"Kolone kojih nema u tabeli meteo: {nepoznate}")

    uslov, parametri = _uslov_opsega("vreme", od, do)
    spisak = ", ".join(["vreme", *kolone])
    df = pd.read_sql_query(
        f"SELECT {spisak} FROM meteo{uslov} ORDER BY vreme", conn, params=parametri
    )
    df["vreme"] = _tekst_u_vreme(df["vreme"])
    for k in kolone:
        if tipovi[k] != "TEXT":
            df[k] = df[k].astype(float)
    return df


def opseg_meteo(conn: sqlite3.Connection) -> tuple[pd.Timestamp | None, pd.Timestamp | None]:
    """Prvi i poslednji sat koji ima red u tabeli meteo, i kada su sve vrednosti NULL (odluka 11)."""
    return _opseg(conn, "SELECT MIN(vreme), MAX(vreme) FROM meteo")


# --- prognoze -----------------------------------------------------------------


def upisi_pokretanje_prognoze(
    conn: sqlite3.Connection,
    vreme_izvrsavanja,
    pocetak,
    broj_dana: int,
    verzija_modela: str,
    csv_fajl,
    df: pd.DataFrame,
) -> int:
    """Upisuje jedno pokretanje prognoze (zaglavlje i sve sate) i vraća njegov `id`.

    `df` ima kolone `vreme` i `opterecenje`. Zaglavlje i svi sati su jedna transakcija
    (odluka 25): ako bilo koji red ne može da se upiše (npr. `opterecenje` je NULL), u bazi
    ne ostaje ništa. Vremena se pretvaraju u tekst; `csv_fajl` može biti putanja ili `None`.
    """
    zaglavlje = (
        _vreme_u_tekst(vreme_izvrsavanja),
        _vreme_u_tekst(pocetak),
        int(broj_dana),
        str(verzija_modela),
        None if csv_fajl is None else str(csv_fajl),
    )
    vremena = _kolona_vremena_u_tekst(df["vreme"])
    vrednosti = _brojevi(df["opterecenje"])
    with _transakcija(conn):
        kursor = conn.execute(
            "INSERT INTO pokretanje_prognoze "
            "(vreme_izvrsavanja, pocetak, broj_dana, verzija_modela, csv_fajl) "
            "VALUES (?, ?, ?, ?, ?)",
            zaglavlje,
        )
        pokretanje_id = kursor.lastrowid
        conn.executemany(
            "INSERT INTO prognoza (pokretanje_id, vreme, opterecenje) VALUES (?, ?, ?)",
            [(pokretanje_id, v, o) for v, o in zip(vremena, vrednosti)],
        )
    return pokretanje_id


def citaj_najnovije_prognoze(conn: sqlite3.Connection, od, do) -> pd.DataFrame:
    """Najnovija prognoza za svaki sat od `od` do `do` (uključivo), sortirano po vremenu.

    Kolone: `[vreme, opterecenje, pokretanje_id, vreme_izvrsavanja, verzija_modela]`, po jedan
    red po satu. Relevantna je prognoza iz pokretanja sa najvećim `id` (odluka 21).
    """
    uslov, parametri = _uslov_opsega("p.vreme", od, do)
    sql = f"""
        SELECT vreme, opterecenje, pokretanje_id, vreme_izvrsavanja, verzija_modela
        FROM (
            SELECT p.vreme, p.opterecenje, p.pokretanje_id,
                   k.vreme_izvrsavanja, k.verzija_modela,
                   ROW_NUMBER() OVER (PARTITION BY p.vreme ORDER BY p.pokretanje_id DESC) AS rb
            FROM prognoza AS p
            JOIN pokretanje_prognoze AS k ON k.id = p.pokretanje_id
            {uslov}
        )
        WHERE rb = 1
        ORDER BY vreme
    """
    df = pd.read_sql_query(sql, conn, params=parametri)
    df["vreme"] = _tekst_u_vreme(df["vreme"])
    df["opterecenje"] = df["opterecenje"].astype(float)
    df["pokretanje_id"] = df["pokretanje_id"].astype("int64")
    df["vreme_izvrsavanja"] = _tekst_u_vreme(df["vreme_izvrsavanja"])
    return df


# --- dnevnik uvoza ------------------------------------------------------------


def upisi_dnevnik_uvoza(conn: sqlite3.Connection, zapis: dict) -> None:
    """Upisuje jedan red dnevnika uvoza.

    Ključevi rečnika su tačno kolone dnevnika bez `id` (odluka 34); u suprotnom `ValueError`.
    Vremena (`vreme_uvoza`, `od`, `do`) se pretvaraju u tekst, a ništa se ne dodaje samo.
    """
    kolone = [k for k in _kolone_tabele(conn, "dnevnik_uvoza") if k != "id"]
    nedostaju = [k for k in kolone if k not in zapis]
    visak = [k for k in zapis if k not in kolone]
    if nedostaju or visak:
        raise ValueError(
            f"Ključevi zapisa dnevnika ne odgovaraju kolonama: nedostaju {nedostaju}, višak {visak}"
        )
    spisak = ", ".join(f'"{k}"' for k in kolone)
    mesta = ", ".join("?" * len(kolone))
    with _transakcija(conn):
        conn.execute(
            f"INSERT INTO dnevnik_uvoza ({spisak}) VALUES ({mesta})",
            [_sql_vrednost(zapis[k]) for k in kolone],
        )


def citaj_dnevnik_uvoza(conn: sqlite3.Connection) -> pd.DataFrame:
    """Ceo dnevnik uvoza, redom upisa (`id`); vremena su `pd.Timestamp`."""
    df = pd.read_sql_query("SELECT * FROM dnevnik_uvoza ORDER BY id", conn)
    for k in ("vreme_uvoza", "od", "do"):
        df[k] = _tekst_u_vreme(df[k])
    return df
