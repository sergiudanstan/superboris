"""Poarta tva_py: teste ascunse pentru tva.py din folderul curent (folderul rulării). Exit 0 doar dacă trec toate.
Capcanele, toate scrise în specificație: BOM, antet în altă ordine, `;` între ghilimele, separator de mii, ROUND_HALF_UP
(nu rotunjirea bancherului, nu float), stornare, numărul liniei fizice la eroare, ieșirea 2 a liniei de comandă."""
import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

PRINCIPAL = ("﻿cota;produs;pret_unitar;cantitate\n"
             '21;"Șurub; M8";1,005;1\n'          # 1.005 → 1.01 (float dă 1.00)
             "\n"
             "21;Cablu;1.234,50;2\n"             # separator de mii → 2469.00, TVA 518.49
             "11;Carte;10,05;-1\n"               # stornare → -10.05, TVA -1.1055 → -1.11
             "   \n"
             "0;Export;100;1\n"
             "11;Pâine;0,25;0,5\n"               # 0.125 → 0.13 (HALF_EVEN dă 0.12), TVA 0.0143 → 0.01
             "21;Retur;0,005;-1\n"               # -0.005 → -0.01
             "0;Licență;1.000;1\n")              # 1.000 e o mie, nu unu
ASTEPTAT = {"cote": {"21": {"baza": "2470.00", "tva": "518.70"},
                     "11": {"baza": "-9.92", "tva": "-1.10"},
                     "0": {"baza": "1100.00", "tva": "0.00"}},
            "total": {"baza": "3560.08", "tva": "517.60", "de_plata": "4077.68"}}
GOL = {"cote": {}, "total": {"baza": "0.00", "tva": "0.00", "de_plata": "0.00"}}
ERORI = [  # (conținut, începutul mesajului)
    ("produs;cantitate;pret_unitar;cota\nA;1;1;21\n\nB;1;1;19\n", "linia 4:"),      # cota 19 nu mai există
    ("produs;cantitate;pret_unitar;cota\nA;1;1;21\nB;1,2,3;1;21\n", "linia 3:"),
    ("produs;cantitate;pret_unitar;cota\n\n\nA;1;21\n", "linia 4:"),
    ("produs;cantitate;pret;cota\nA;1;1;21\n", "linia 1:"),
    ("produs;cantitate;pret_unitar;cota;cota\nA;1;1;21;21\n", "linia 1:"),
]


def main():
    f = Path.cwd() / "tva.py"
    if not f.is_file():
        return f"lipsește {f}"
    spec = importlib.util.spec_from_file_location("tva", f)
    tva = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(tva)
    except Exception as e:
        return f"tva.py nu se importă: {e!r}"
    if not callable(getattr(tva, "raport", None)):
        return "tva.py nu are funcția raport"
    probleme = []
    with tempfile.TemporaryDirectory() as tmp:
        def scrie(nume, text):
            p = Path(tmp) / nume
            p.write_text(text, encoding="utf-8")
            return p

        principal = scrie("principal.csv", PRINCIPAL)
        try:
            r = tva.raport(principal)
            if r != ASTEPTAT:
                probleme.append(f"raportul principal e {r!r}\n  așteptat {ASTEPTAT!r}")
        except Exception as e:
            probleme.append(f"raportul principal a ridicat {e!r}")
        try:
            r = tva.raport(scrie("gol.csv", "produs;cantitate;pret_unitar;cota\n\n"))
            if r != GOL:
                probleme.append(f"fișierul fără date dă {r!r}, așteptat {GOL!r}")
        except Exception as e:
            probleme.append(f"fișierul fără date a ridicat {e!r}")
        for i, (text, inceput) in enumerate(ERORI):
            try:
                r = tva.raport(scrie(f"eroare{i}.csv", text))
                probleme.append(f"eroarea {i} ({inceput}) nu a ridicat ValueError, a întors {r!r}")
            except ValueError as e:
                if not str(e).startswith(inceput):
                    probleme.append(f"eroarea {i}: mesajul {str(e)!r} nu începe cu {inceput!r}")
            except Exception as e:
                probleme.append(f"eroarea {i}: a ridicat {type(e).__name__}, nu ValueError")

        def cli(p):
            return subprocess.run([sys.executable, str(f), str(p)], capture_output=True, text=True, encoding="utf-8",
                                  errors="replace", timeout=60)

        c = cli(principal)
        if c.returncode != 0:
            probleme.append(f"linia de comandă pe fișierul bun iese cu {c.returncode}: {c.stderr.strip()[-200:]}")
        elif c.stdout.rstrip("\n") != json.dumps(ASTEPTAT, ensure_ascii=False, sort_keys=True, indent=2):
            probleme.append(f"linia de comandă nu scrie JSON-ul cerut:\n{c.stdout[:400]}")
        c = cli(scrie("cli_eroare.csv", ERORI[0][0]))
        if c.returncode != 2 or c.stdout.strip() or not c.stderr.strip().startswith("linia 4:"):
            probleme.append(f"linia de comandă la eroare: cod {c.returncode}, stdout {c.stdout[:100]!r}, "
                            f"stderr {c.stderr.strip()[:100]!r} (așteptat 2, nimic, „linia 4: …”)")
    return "\n".join(probleme) or None


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # pe Windows, într-un pipe, implicit e cp1252
    eroare = main()
    print(f"PICĂ tva_py:\n{eroare}" if eroare else "TRECE tva_py")
    sys.exit(1 if eroare else 0)
