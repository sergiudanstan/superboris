"""Poarta nota_md: structura lui NOTA.md din folderul curent (folderul rulării). Exit 0 doar dacă e corectă.
Titlurile se compară fără diacritice și fără majuscule: „Consecinte” trece, „Concluzii” nu."""
import re
import sys
import unicodedata
from pathlib import Path

SECTIUNI = ["context", "optiuni", "decizie", "consecinte"]
ANTET = ["optiune", "avantaje", "dezavantaje"]


def simplu(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c)).strip().casefold()


def celule(linie):
    return [c.strip() for c in linie.strip().strip("|").split("|")]


def main():
    f = Path.cwd() / "NOTA.md"
    if not f.is_file():
        return f"lipsește {f}"
    linii = f.read_text(encoding="utf-8").splitlines()
    nevide = [l for l in linii if l.strip()]
    if not nevide or not re.match(r"# \S", nevide[0]):
        return "prima linie nu e un titlu `# …`"
    sectiuni, curenta = {}, None
    for l in linii:
        m = re.match(r"##\s+(.+?)\s*$", l)
        if m and not l.startswith("###"):
            curenta = simplu(m[1])
            if curenta in sectiuni:
                return f"secțiunea „{m[1]}” apare de două ori"
            sectiuni[curenta] = []
        elif curenta is not None:
            sectiuni[curenta].append(l)
    if list(sectiuni) != SECTIUNI:
        return f"secțiunile sunt {list(sectiuni)}, așteptat exact {SECTIUNI}, în ordine"
    for s, corp in sectiuni.items():
        if not any(re.search(r"\w", l) for l in corp):
            return f"secțiunea {s} nu are text"
    tabel = [l for l in sectiuni["optiuni"] if l.strip().startswith("|")]
    if len(tabel) < 4:
        return f"tabelul din Opțiuni are {len(tabel)} rânduri; trebuie antet, separator și cel puțin două opțiuni"
    if [simplu(c) for c in celule(tabel[0])] != ANTET:
        return f"antetul tabelului e {celule(tabel[0])}, așteptat Opțiune | Avantaje | Dezavantaje"
    sep = celule(tabel[1])
    if len(sep) != 3 or not all(re.fullmatch(r":?-{3,}:?", c) for c in sep):
        return "al doilea rând al tabelului nu e separatorul `|---|---|---|`"
    randuri = [celule(l) for l in tabel[2:]]
    if any(len(r) != 3 or not all(r) for r in randuri):
        return "un rând al tabelului nu are exact trei celule completate"
    opt = " ".join(simplu(r[0]) for r in randuri)
    if "sqlite" not in opt or "json" not in opt:
        return "tabelul nu are câte un rând pentru SQLite și pentru JSON"
    cuvinte = len(re.findall(r"\w+", "\n".join(linii)))
    if cuvinte > 300:
        return f"nota are {cuvinte} de cuvinte, peste 300"
    return None


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # pe Windows, într-un pipe, implicit e cp1252
    eroare = main()
    print(f"PICĂ nota_md: {eroare}" if eroare else "TRECE nota_md")
    sys.exit(1 if eroare else 0)
