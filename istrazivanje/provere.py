"""Obavezne provere okvira i provera curenja za bilo kog kandidata.

    .venv\\Scripts\\python istrazivanje\\provere.py                 # sve provere okvira
    .venv\\Scripts\\python istrazivanje\\provere.py --curenje <kandidat>
    .venv\\Scripts\\python istrazivanje\\provere.py --curenje <kandidat> --svi-dani

Provere okvira:
1. `ulazi.skup` za osnovu jednak je `priprema.skup_za_trening` (trening i ocena svih foldova);
2. provera curenja: osnova prolazi, a namerno pogrešan ulaz `potrosnja(t - 24 h)` pada;
3. sve opcije treninga rade u kratkom treningu (2 epohe), bez upisa u rezultate.

Provera curenja kandidata je podrazumevano na 36 početaka 7-dnevnih prozora F0–F3; sa
`--svi-dani` na 550 početaka: svaki dan F0–F3 i avgusta 2021, u ponoć i u 13:00.
"""

from __future__ import annotations

import argparse
import sys

import numpy as np
import pandas as pd

import okruzenje
import ocena
import ulazi
from kandidati import KANDIDATI
from services import priprema


def pocetci_prozora() -> list[pd.Timestamp]:
    """Početak svakog 7-dnevnog prozora ocene u foldovima F0–F3."""
    return [pd.Timestamp(od) for f in ocena.FOLDOVI.values() for od, _ in ocena.prozori(f.od, f.do)]


def pocetci_svih_dana() -> list[pd.Timestamp]:
    """Svaki dan foldova F0–F3 i avgusta 2021, u 00:00 i u 13:00."""
    return [pd.Timestamp(dan) + pd.Timedelta(hours=sat)
            for f in ocena.SVI_FOLDOVI.values()
            for dan in pd.date_range(f.od, f.do, freq="D") for sat in (0, 13)]


def proveri_kandidata(podaci, ime: str, pocetci: list[pd.Timestamp] | None = None) -> list[str]:
    spec = KANDIDATI[ime].spec
    return ulazi.proveri_curenje(podaci, spec, pocetci_prozora() if pocetci is None else pocetci)


def provera_skupa(conn, podaci) -> None:
    konf = ulazi.OSNOVNA_SPEC.konfiguracija()
    periodi = []
    for f in ocena.SVI_FOLDOVI.values():
        periodi += [(ocena.POCETAK_TRENINGA, f.trening_do), (f.od, f.do)]
    for od, do in dict.fromkeys(periodi):
        X0, y0 = priprema.skup_za_trening(conn, od, do, konf, "US")
        X1, y1 = ulazi.skup(podaci, od, do)
        pd.testing.assert_frame_equal(X1, X0)
        pd.testing.assert_series_equal(y1, y0)
        print(f"  {od} – {do}: X {X1.shape}, y {len(y1)} — jednako skup_za_trening")


def provera_opcija(podaci) -> None:
    from trening import predvidi, treniraj

    f = ocena.FOLDOVI["F0"]
    k = KANDIDATI["proba_opcija"]
    Xt, yt = ulazi.skup(podaci, ocena.POCETAK_TRENINGA, f.trening_do, k.spec)
    Xv, yv = ulazi.skup(podaci, f.od, f.do, k.spec)
    rez = treniraj(Xt, yt, k.opcije, 42, Xv, yv)
    p = predvidi(rez, Xv)
    m, _ = ocena.metrike_perioda(yv, p, f.od, f.do)
    assert np.isfinite(p).all()
    print(f"  proba_opcija (2 epohe, sve opcije uključene): MAPE {m.mape:.2f} %, "
          f"lr na kraju {rez.istorija.get('learning_rate', ['?'])[-1]}")
    rez2 = treniraj(Xt, yt, k.opcije, 42)
    print(f"  ista proba bez validacije: MAPE {ocena.metrike_perioda(yv, predvidi(rez2, Xv), f.od, f.do)[0].mape:.2f} %")


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--curenje", metavar="KANDIDAT", default=None)
    p.add_argument("--svi-dani", action="store_true",
                   help="uz --curenje: svaki dan F0–F3 i avgusta, u 00:00 i 13:00")
    a = p.parse_args(argv)

    conn = okruzenje.otvori()
    try:
        podaci = ulazi.ucitaj_podatke(conn)
        if a.curenje:
            pocetci = pocetci_svih_dana() if a.svi_dani else pocetci_prozora()
            greske = proveri_kandidata(podaci, a.curenje, pocetci)
            print(f"Provera curenja '{a.curenje}' ({len(pocetci)} početaka): "
                  + ("PROŠAO" if not greske else f"PAO u {len(greske)} početaka"))
            for g in greske[:5]:
                print("  ", g)
            return 1 if greske else 0

        print("1. Skup osnove prema priprema.skup_za_trening:")
        provera_skupa(conn, podaci)

        print("2. Provera curenja:")
        g0 = ulazi.proveri_curenje(podaci, ulazi.OSNOVNA_SPEC, pocetci_prozora())
        print(f"  osnova: {'PROŠAO' if not g0 else 'PAO: ' + '; '.join(g0[:3])}")
        losa = ulazi.zameni(ulazi.OSNOVNA_SPEC, dodatni=("NAMERNO_LOSE_potrosnja_pre_24h",))
        g1 = ulazi.proveri_curenje(podaci, losa, pocetci_prozora())
        print(f"  potrosnja(t - 24 h): {'PAO (očekivano)' if g1 else 'PROŠAO (GREŠKA PROVERE!)'}"
              f"; npr. {g1[0] if g1 else ''}")
        if g0 or not g1:
            return 1

        print("3. Opcije treninga:")
        provera_opcija(podaci)
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
