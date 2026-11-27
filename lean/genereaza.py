#!/usr/bin/env python3
"""Scrie lean/Superboris/Generat.lean din tabelele runner-ului (`TRANZITII`, `PENDING` din graf/scripts/graf.py).

Citește fișierul cu `ast`, fără să-l importe: modelul Lean pleacă exact de la valorile din cod. Cu `--verifica` nu
scrie nimic și iese cu 1 dacă fișierul Lean nu mai corespunde codului (îl folosește tests/test_lean.py).
"""
import ast
import sys
from pathlib import Path

RADACINA = Path(__file__).resolve().parent.parent
GRAF = RADACINA / "graf" / "scripts" / "graf.py"
IESIRE = Path(__file__).resolve().parent / "Superboris" / "Generat.lean"


def tabele():
    valori = {}
    for nod in ast.parse(GRAF.read_text(encoding="utf-8")).body:
        tinta = nod.targets[0] if isinstance(nod, ast.Assign) and len(nod.targets) == 1 else \
            nod.target if isinstance(nod, ast.AnnAssign) and nod.value is not None else None
        if isinstance(tinta, ast.Name) and tinta.id in ("TRANZITII", "PENDING"):
            valori[tinta.id] = ast.literal_eval(nod.value)
    lipsa = [n for n in ("TRANZITII", "PENDING") if n not in valori]
    if lipsa:
        sys.exit(f"genereaza.py: nu găsesc {', '.join(lipsa)} ca atribuire la nivelul modulului în {GRAF}")
    return valori["TRANZITII"], valori["PENDING"]


def text():
    tranzitii, pending = tabele()
    stari = sorted(set(tranzitii) | {t for v in tranzitii.values() for t in v} | set(pending))
    L = ["-- GENERAT de lean/genereaza.py din graf/scripts/graf.py (`TRANZITII`, `PENDING`). Nu se editează de mână:",
         "-- `python3 lean/genereaza.py` îl rescrie, iar tests/test_lean.py pică dacă rămâne în urma codului.",
         "", "namespace Superboris", "",
         "/-- Stările unui nod, ca în `stare.json`. -/",
         "inductive Stare where",
         "  | " + " | ".join(stari),
         "  deriving DecidableEq, Repr", "",
         "def Stare.nume : Stare → String"]
    L += [f'  | .{s} => "{s}"' for s in stari]
    L += ["", "/-- Toate stările, pentru enumerări. -/",
          "def Stare.toate : List Stare := [" + ", ".join(f".{s}" for s in stari) + "]", "",
          "/-- `TRANZITII` din graf.py: unde se poate trece dintr-o stare (în afară de `asteapta`, permisă mereu). -/",
          "def tranzitii : Stare → List Stare"]
    L += [f"  | .{s} => [" + ", ".join(f".{t}" for t in sorted(tranzitii.get(s, ()))) + "]" for s in stari]
    L += ["", "/-- `PENDING` din graf.py: stările în care un nod nu s-a încheiat. -/",
          "def pending : Stare → Bool"]
    L += [f"  | .{s} => {'true' if s in pending else 'false'}" for s in stari]
    L += ["", "end Superboris", ""]
    return "\n".join(L)


if __name__ == "__main__":
    nou = text()
    if "--verifica" in sys.argv[1:]:
        vechi = IESIRE.read_text(encoding="utf-8") if IESIRE.exists() else ""
        if vechi != nou:
            sys.exit(f"{IESIRE.relative_to(RADACINA)} nu mai corespunde lui graf.py: rulează python3 lean/genereaza.py")
        print("Generat.lean corespunde lui graf.py")
    else:
        IESIRE.write_text(nou, encoding="utf-8")
        print(f"scris {IESIRE.relative_to(RADACINA)}")
