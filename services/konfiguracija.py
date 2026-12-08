"""Sve konstante projekta na jednom mestu (ugovor, odeljak 7; odluke 3, 8, 19 i 27).

Tekstovi koje zadatak navodi doslovno (ijekavski) uzimaju se samo odavde (odluka 8).
"""

from pathlib import Path

from services.tipovi import Hiperparametri

# --- čišćenje potrošnje (odluka 3) ---------------------------------------------

PRAG_ODSTUPANJA = 0.20              # najveće dozvoljeno odstupanje od medijane suseda
OKOLINA_TACAKA = 6                  # ±6 tačaka, ±30 min
NIZ_ISTIH_VREDNOSTI = 6             # niz od 6 ili više istih vrednosti je nevažeći
MIN_TACAKA_PO_SATU = 6              # sat sa manje važećih tačaka je nedostajući
MAKS_RUPA_ZA_INTERPOLACIJU = 6      # najduža rupa (u satima) koja se interpolira pri uvozu

# --- prognoza (odluka 11) ------------------------------------------------------

MAKS_SATI_VAN_METEO_PERIODA = 6     # koliko sati van uvezenog meteo perioda prognoza sme da popuni
ZAMENE_POTROSNJE_DANA = (14, 21, 28)
MAKS_DANA_PROGNOZE = 7

# --- meteo podaci (odluke 3, 10 i 16) ------------------------------------------

# Fizičke granice: par (min, max), krajevi uključeni; None u paru = bez granice sa te strane.
# Vrednost None umesto para znači da granica još nije određena.
FIZICKE_GRANICE = {
    "temp": (-40, 45),
    "feelslike": (-40, 45),
    "dew": None,                    # faza 1
    "humidity": (0, 100),
    "precip": None,                 # faza 1
    "snow": None,                   # faza 1
    "snowdepth": None,              # faza 1
    "windgust": None,               # faza 1
    "windspeed": None,              # faza 1
    "winddir": None,                # faza 1
    "sealevelpressure": None,       # faza 1
    "cloudcover": None,             # faza 1
    "visibility": None,             # faza 1
    "solarradiation": None,         # faza 1
    "solarenergy": None,            # faza 1
    "uvindex": None,                # faza 1
}

# 16 brojnih kolona redom iz šeme + conditions (odluka 10)
METEO_KOLONE = (
    "temp", "feelslike", "dew", "humidity",
    "precip", "snow", "snowdepth",
    "windgust", "windspeed", "winddir",
    "sealevelpressure", "cloudcover", "visibility",
    "solarradiation", "solarenergy", "uvindex",
    "conditions",
)

# Kolone koje se pri uvozu ne interpoliraju (odluka 10)
METEO_BEZ_POPUNJAVANJA = ("windgust", "solarradiation", "solarenergy", "winddir", "conditions")

# Potpuno prazne kolone izvornih fajlova; ne uvoze se (odluka 10)
IZBACENE_KOLONE = ("precipprob", "preciptype", "severerisk")

# Kolone koje smeju biti ulaz modela: prvi red tabele u odluci 16
DOZVOLJENI_METEO_ULAZI = (
    "temp", "feelslike", "dew", "humidity",
    "precip", "snow", "snowdepth", "windspeed",
    "sealevelpressure", "cloudcover", "visibility", "uvindex",
)

# --- trening (odluke 1, 4, 14 i 19) --------------------------------------------

# Izuzeti periodi treninga: (od, do), uključivo, ceo dan (odluka 4)
IZUZETI_PERIODI = [("2020-03-15", "2020-05-31")]

PODRAZUMEVANA_ZEMLJA = "US"

# Nazivi praznika iz biblioteke `holidays` (odluka 14)
PRAZNICI_US = ()                    # faza 3
POLUPRAZNICI_US = ()                # faza 3

SEED = 42
SEEDOVI_EKSPERIMENATA = (42, 43, 44)

# Jedino mesto podrazumevane funkcije gubitka (odluke 19 i 27)
KONFIGURACIJA_MODELA = {
    "meteo_ulazi": ["temp", "feelslike", "dew", "humidity"],
    "polupraznik": True,
    "funkcija_gubitka": "mae",
}

AKTIVACIJE = ("relu", "tanh", "sigmoid", "elu")
FUNKCIJE_GUBITKA = ("mae", "mape")

# Privremene početne vrednosti; konačne bira faza 7 (odluke 7 i 27).
# Zajednički objekat: ko želi da ga menja, pravi kopiju (dataclasses.replace).
PODRAZUMEVANI_HIPERPARAMETRI = Hiperparametri(
    [64, 32], 50, 64, 0.001, "relu", KONFIGURACIJA_MODELA["funkcija_gubitka"]
)

# --- radni folder (odluka 17) --------------------------------------------------

PODRAZUMEVANI_RADNI_FOLDER = Path(__file__).resolve().parents[1]

# --- tekstovi i izvoz (odluka 8) -----------------------------------------------

TEKSTOVI = {
    "dugme_trening": "Trening",
    "poruka_trening": "Trening uspješno izvršen",
    "dugme_prognoza": "Pokreni prognozu",
}
KOLONE_IZVOZA = ("Datum i vrijeme", "Prognozirano opterećenje")
ENKODING_IZVOZA = "utf-8-sig"
KOLONE_OBRASCA = ("DateTime", "Load")
