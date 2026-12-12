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
# Vrednosti iz tabele u odluci 10 (potvrđeno posle faze 1, 10. 12. 2026).
FIZICKE_GRANICE = {
    "temp": (-40, 45),              # °C
    "feelslike": (-40, 45),         # °C
    "dew": (-40, 45),               # °C
    "humidity": (1, 100),           # %; 0 % se u prirodi ne javlja (odluka 10)
    "precip": (0, 305),             # mm za sat
    "snow": (0, 30),                # cm za sat
    "snowdepth": (0, 500),          # cm
    "windgust": (0, 410),           # km/h
    "windspeed": (0, 250),          # km/h
    "winddir": (0, 360),            # °
    "sealevelpressure": (870, 1085),  # hPa
    "cloudcover": (0, 100),         # %
    "visibility": (0, 300),         # km
    "solarradiation": (0, 1400),    # W/m²
    "solarenergy": (0, 5),          # MJ/m² za sat
    "uvindex": (0, 15),             # indeks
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

# Nazivi praznika iz biblioteke `holidays` (odluka 14), provereni u verziji 0.110 (jezik en_US).
# Pomereni (observed) dani su navedeni posebno, jer ih biblioteka vodi pod svojim nazivom.
# Columbus Day, Veterans Day i Juneteenth namerno nisu ni u jednom spisku (običan dan).
PRAZNICI_US = (
    "New Year's Day", "New Year's Day (observed)",
    "Memorial Day",
    "Independence Day", "Independence Day (observed)",
    "Labor Day",
    "Thanksgiving Day",
    "Christmas Day", "Christmas Day (observed)",
)
# Presidents' Day je u biblioteci „Washington's Birthday“. Dan posle Thanksgivinga
# biblioteka nema; računa ga services/kalendar.py.
POLUPRAZNICI_US = (
    "Martin Luther King Jr. Day",
    "Washington's Birthday",
)

SEED = 42
SEEDOVI_EKSPERIMENATA = (42, 43, 44)

# Ulazi iz prethodnih sati i dana (odluke 44 i 49); definicije su u ugovoru, odeljak 8,
# a računa ih samo services/priprema.py (napravi_ulaze, odluka 35).
DOZVOLJENI_DODATNI_ULAZI = (
    "temp_sr_24h", "temp_sr_72h", "temp_dan_pre_7d", "razlika_temp_7d",
    "potrosnja_pre_14d", "prosek_4_sedmice",
)

# Jedino mesto podrazumevane funkcije gubitka (odluke 19 i 27).
# Pobednički izbor eksperimenata faze 7 (odluka 41): + uvindex, gubitak mape.
# Novi model (odluke 44 i 49): + dodatni ulazi; ključ nije obavezan (bez njega lista ulaza je
# ista kao za model_v1–model_v3).
KONFIGURACIJA_MODELA = {
    "meteo_ulazi": ["temp", "feelslike", "dew", "humidity", "uvindex"],
    "polupraznik": True,
    "dodatni_ulazi": list(DOZVOLJENI_DODATNI_ULAZI),
    "funkcija_gubitka": "mape",
}

AKTIVACIJE = ("relu", "tanh", "sigmoid", "elu")
FUNKCIJE_GUBITKA = ("mae", "mape")

# Novi model (odluka 44): mreža [256, 128], 18 epoha = medijana najboljih epoha 15, 18 i 29
# (odluka 4). Ranije (odluka 41): [128, 64], 24 epohe. Zajednički objekat: ko želi da ga menja,
# pravi kopiju (dataclasses.replace).
PODRAZUMEVANI_HIPERPARAMETRI = Hiperparametri(
    [256, 128], 18, 256, 0.001, "relu", KONFIGURACIJA_MODELA["funkcija_gubitka"]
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
