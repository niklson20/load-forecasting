"""Otvaranje baze i šema (ugovor, odeljci 4 i 5; odluke 21 i 25)."""

import sqlite3
from pathlib import Path

SEMA = """
CREATE TABLE IF NOT EXISTS potrosnja (
    vreme        TEXT PRIMARY KEY,
    opterecenje  REAL               -- NULL = duža rupa (odluka 3)
);

CREATE TABLE IF NOT EXISTS meteo (
    vreme            TEXT PRIMARY KEY,
    temp REAL, feelslike REAL, dew REAL, humidity REAL,
    precip REAL, snow REAL, snowdepth REAL,
    windgust REAL, windspeed REAL, winddir REAL,
    sealevelpressure REAL, cloudcover REAL, visibility REAL,
    solarradiation REAL, solarenergy REAL, uvindex REAL,
    conditions TEXT
);

-- Jedno pokretanje prognoze (u planu ranije „verzija prognoze“, odluka 5)
CREATE TABLE IF NOT EXISTS pokretanje_prognoze (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    vreme_izvrsavanja  TEXT NOT NULL,     -- 'YYYY-MM-DD HH:MM:SS'
    pocetak            TEXT NOT NULL,     -- prvi prognozirani sat
    broj_dana          INTEGER NOT NULL,  -- 1..7
    verzija_modela     TEXT NOT NULL,     -- npr. 'model_v3' (odluka 18)
    csv_fajl           TEXT               -- putanja automatskog izvoza
);

CREATE TABLE IF NOT EXISTS prognoza (
    pokretanje_id  INTEGER NOT NULL REFERENCES pokretanje_prognoze(id),
    vreme          TEXT NOT NULL,
    opterecenje    REAL NOT NULL,
    PRIMARY KEY (pokretanje_id, vreme)
);

CREATE TABLE IF NOT EXISTS dnevnik_uvoza (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    fajl             TEXT NOT NULL,
    vrsta            TEXT NOT NULL,      -- 'potrosnja' | 'meteo'
    vreme_uvoza      TEXT NOT NULL,
    od               TEXT,               -- prvi upisani sat
    do               TEXT,               -- poslednji upisani sat
    broj_uvezenih    INTEGER NOT NULL,   -- upisani satni redovi
    broj_odbacenih   INTEGER NOT NULL,   -- potrošnja: nevažeće 5-min tačke; meteo: nevažeće ćelije
    broj_popunjenih  INTEGER NOT NULL,   -- potrošnja: interpolirani sati; meteo: interpolirane ćelije
    broj_praznih     INTEGER NOT NULL,   -- potrošnja: sati ostavljeni NULL; meteo: ćelije ostavljene NULL
    napomena         TEXT                -- preskočene kolone (odluka 10)
);
"""


def otvori_bazu(putanja_baze: Path) -> sqlite3.Connection:
    """Otvara bazu na zadatoj putanji i vraća konekciju.

    Pravi folder baze i tabele ako ne postoje (`CREATE TABLE IF NOT EXISTS`), pa ponovno
    otvaranje postojeće baze ne menja ni šemu ni podatke. Uključuje `PRAGMA foreign_keys`.
    Konekciju zatvara onaj ko je otvorio (odluka 25).
    """
    putanja_baze = Path(putanja_baze)
    putanja_baze.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(putanja_baze)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(SEMA)
    except Exception:
        conn.close()
        raise
    return conn
