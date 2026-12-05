#!/usr/bin/env python3
"""Generează tabelul Bend din TRANZITII, fără să importe runner-ul sau să atingă legile."""
import ast
import sys
from pathlib import Path

RADACINA = Path(__file__).resolve().parent.parent
GRAF = RADACINA / "graf" / "scripts" / "graf.py"
IESIRE = Path(__file__).resolve().parent / "generat.bend"


def text():
    atribuire = next(n for n in ast.parse(GRAF.read_text(encoding="utf-8")).body
                     if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "TRANZITII"
                                                         for t in n.targets))
    tranzitii = ast.literal_eval(atribuire.value)
    stari = sorted(set(tranzitii) | {s for destinatii in tranzitii.values() for s in destinatii})
    linii = ["# GENERAT de python3 bend/genereaza.py din TRANZITII. Nu se editează manual.",
             "import Base", "", "type Stare is Data:"]
    linii += [f"  {s.capitalize()}{{}}" for s in stari]
    linii += ["", "def egale(a: Stare, b: Stare) -> Bool:", "  match a b:"]
    for s in stari:
        linii += [f"    case {s.capitalize()}{{}} {s.capitalize()}{{}}:", "      True{}"]
    linii += ["    case _ _:", "      False{}", "", "def asteapta(s: Stare) -> Bool:",
              "  match s:", "    case Asteapta{}:", "      True{}", "    case _:", "      False{}",
              "", "def tranzitie(vechi: Stare, nou: Stare) -> Bool:", "  match vechi nou:"]
    for vechi in stari:
        for nou in sorted(tranzitii.get(vechi, ())):
            linii += [f"    case {vechi.capitalize()}{{}} {nou.capitalize()}{{}}:", "      True{}"]
    linii += ["    case _ _:", "      False{}", ""]
    return "\n".join(linii)


if __name__ == "__main__":
    nou = text()
    if "--verifica" in sys.argv[1:]:
        if not IESIRE.exists() or IESIRE.read_text(encoding="utf-8") != nou:
            sys.exit("Modelul Bend nu corespunde lui graf.py: rulează python3 bend/genereaza.py")
        print("generat.bend corespunde lui graf.py")
    else:
        IESIRE.write_text(nou, encoding="utf-8")
        print(IESIRE)
