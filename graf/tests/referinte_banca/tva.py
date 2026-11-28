import csv
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP

COLOANE = {"produs", "cantitate", "pret_unitar", "cota"}
COTE = {"21", "11", "0"}
DOI = Decimal("0.01")


def numar(t):
    t = t.strip()
    if not re.fullmatch(r"-?(\d{1,3}(\.\d{3})+|\d+)(,\d+)?", t):
        raise ValueError(t)
    return Decimal(t.replace(".", "").replace(",", "."))


def bani(x):
    return f"{x:.2f}"


def raport(cale):
    with open(cale, encoding="utf-8-sig", newline="") as f:
        linii = f.read().splitlines()
    antet, cote = None, {}
    for n, linie in enumerate(linii, 1):
        if not linie.strip():
            continue
        campuri = next(csv.reader([linie], delimiter=";"))
        if antet is None:
            if n != 1 or len(campuri) != 4 or set(campuri) != COLOANE:
                raise ValueError(f"linia {n}: antet greșit {campuri}")
            antet = campuri
            continue
        if len(campuri) != 4:
            raise ValueError(f"linia {n}: {len(campuri)} câmpuri, nu 4")
        d = dict(zip(antet, campuri))
        if d["cota"].strip() not in COTE:
            raise ValueError(f"linia {n}: cotă necunoscută {d['cota']!r}")
        try:
            baza = (numar(d["cantitate"]) * numar(d["pret_unitar"])).quantize(DOI, ROUND_HALF_UP)
        except (ValueError, ArithmeticError) as e:
            raise ValueError(f"linia {n}: număr ilizibil {e}") from None
        c = d["cota"].strip()
        tva = (baza * Decimal(c) / 100).quantize(DOI, ROUND_HALF_UP)
        b, t = cote.get(c, (Decimal(0), Decimal(0)))
        cote[c] = (b + baza, t + tva)
    if antet is None:
        raise ValueError("linia 1: lipsește antetul")
    tb = sum((b for b, _ in cote.values()), Decimal(0))
    tt = sum((t for _, t in cote.values()), Decimal(0))
    return {"cote": {c: {"baza": bani(b), "tva": bani(t)} for c, (b, t) in cote.items()},
            "total": {"baza": bani(tb), "tva": bani(tt), "de_plata": bani(tb + tt)}}


if __name__ == "__main__":
    try:
        r = raport(sys.argv[1])
    except ValueError as e:
        print(e, file=sys.stderr)
        sys.exit(2)
    print(json.dumps(r, ensure_ascii=False, sort_keys=True, indent=2))
