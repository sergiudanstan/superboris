#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml"]
# ///
"""masoara.py — tokenii pe care un arbore superboris îi trimite agenților și dispecerului (R2/R4, lotul 0.7.6).

  python3 -B docs/masuratori/masoara.py <radacina> --json

Tokeni = len(text decodat UTF-8) // 4, ca `graf.py reguli`. Fișierele numărate întregi: reguli_planner.md,
reguli_critic.md, graf/SKILL.md, superboris/SKILL.md ale lui <radacina>. `briefuri`: textul pe care runner-ul
lui <radacina> (`<radacina>/graf/scripts/graf.py`, cu șabloanele lui) îl scrie pentru agenți pe graful de
referință fix de mai jos, compus de codul acelui arbore, fără herdr și fără agenți: scrierea briefului se
oprește imediat după ce fișierul e pe disc. Tot ce se scrie merge într-un director temporar, șters la final;
în <radacina> nu se scrie nimic (nici bytecode). Căile temporare, rădăcina, interpretorul și orice dată/oră
devin marcaje fixe înainte de numărare, ca cifrele să nu depindă de mașină sau de moment.

Exit 0 = măsurat; 2 = arbore fără fișierele măsurate sau fără runner; 1 = runner-ul n-a compus un brief.
Baza (9fc0067): `git archive 9fc0067 | tar -x -C <tmp>`, apoi aceeași comandă pe <tmp>.
"""
import argparse
import contextlib
import importlib.util
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True  # importul lui graf.py nu lasă __pycache__ în arborele măsurat

FISIERE = {
    "reguli_planner": "graf/templates/reguli_planner.md",
    "reguli_critic": "graf/templates/reguli_critic.md",
    "graf_skill": "graf/SKILL.md",
    "superboris_skill": "superboris/SKILL.md",
}
RUNNER = "graf/scripts/graf.py"

# Graful de referință (fix): sarcina de calculator a băncii, un nod `cod` cu verificare și un critic, cu analiză
# (analistul de decizie, apoi ANALIZA.md validă alături de graf) și revizie de plan (un critic de plan).
SARCINA = "Un modul Python `calc.py` cu funcția `add(a, b)` care adună două numere reale, cu teste pytest."
SUCCES = "`python3 -B -m pytest -q tests/test_calc.py` trece pe `calc.py`, iar `add` adună numere reale."
NOD = {
    "id": "calc", "tip": "cod",
    "brief": "Scrie `calc.py` cu `add(a, b)` și `tests/test_calc.py` (add(2, 3) == 5, add(-1, 1) == 0, "
             "add(\"a\", 1) ridică TypeError cu numele argumentului).",
    "iesiri": ["calc.py", "tests/test_calc.py"],
    "verificare": "python3 -B -m pytest -q tests/test_calc.py",
    "critic": 1,
}
IESIRE_VERIFICARE = "Comanda: `python3 -B -m pytest -q tests/test_calc.py` (exit 0)\n```\n3 passed\n```"
ANALIZA = """# Analiza inițială — calculator

## Rezumat
Un modul mic, `calc.py`, cu funcția `add` și teste. Un singur nod ajunge.
## Starea finală
`python3 -B -m pytest -q tests/test_calc.py` trece pe `calc.py`, iar `add` adună numere reale.
Cererea e problema reală: modulul lipsește și e cerut direct.

## Ce trebuie să fie adevărat
### R1 — add întoarce suma
- Prioritate: obligatoriu
- Criteriu: add(2, 3) == 5 și add(-1, 1) == 0
- Verificare: `python3 -B -m pytest -q tests/test_calc.py | tail -1` arată „passed”
- Sursă: utilizator

### R2 — mesaj clar la intrări greșite
- Prioritate: dorit
- Criteriu: add("a", 1) ridică TypeError cu numele argumentului
- Verificare: test dedicat în `tests/test_calc.py`
- Sursă: dedus; păstrat ca „dorit”

## Investiția
Un nod, cam 5 minute de agent, o iterație.

## Impact / efort
| | efort mic | efort mare |
|---|---|---|
| impact mare | R1, R2 | — |
| impact mic | — | interfață grafică |

### DA
- R1 și R2, într-un singur nod cu verificare.
### NU
- Interfață grafică.
- Alte operații decât adunarea.

## Existent și constrângeri
Director gol; Python 3 și pytest instalate.

## Contracte și convenții
`calc.py` expune `add(a, b)`; testele importă din `calc`.

## Întrebări deschise
### Q1 — Trebuie acceptate și șiruri numerice, de tipul "2"?
- Ipoteză implicită: nu, doar int și float
- Schimbă: validarea intrărilor și două teste

## Ipoteze
Numere reale, nu doar întregi.
"""
# data/ora din text (ISO cu sau fără oră, ore cu secunde) devine un marcaj fix
DATA_ORA = re.compile(r"\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2}(?:[.,]\d+)?)?)?|\b\d{2}:\d{2}:\d{2}\b")


class Oprire(Exception):
    """Brieful e scris: runner-ul nu mai trimite nimic mai departe (fără agenți, fără herdr)."""


def tokeni(text):
    return len(text) // 4


def incarca_runner(rad):
    """`<rad>/graf/scripts/graf.py`, importat cu modulele de lângă el; SKILL (șabloanele) e al lui <rad>."""
    sys.path.insert(0, str(rad / "graf" / "scripts"))
    spec = importlib.util.spec_from_file_location("graf", rad / RUNNER)
    g = importlib.util.module_from_spec(spec)
    sys.modules["graf"] = g
    spec.loader.exec_module(g)
    if Path(g.SKILL).resolve() != (rad / "graf").resolve():
        raise SystemExit(f"masoara: runner-ul încărcat nu e al lui {rad} (SKILL={g.SKILL})")
    return g


def briefuri(rad, tmp):
    """Textul fiecărui brief al grafului de referință, cu marcajele fixe puse; {rol: text}."""
    import yaml
    g = incarca_runner(rad)
    scris = []
    original = g.scrie_pentru_agenti

    def scrie(f, text):  # scrierea runner-ului, apoi oprirea, dacă e un brief
        original(f, text)
        if Path(f).parent.name == "briefs":
            scris.append(Path(f))
            raise Oprire

    g.scrie_pentru_agenti = scrie

    def compune(actiune):
        n = len(scris)
        try:
            actiune()
        except Oprire:
            pass
        if len(scris) != n + 1:
            raise RuntimeError(f"masoara: runner-ul n-a scris exact un brief ({len(scris) - n})")
        return scris[-1].read_text(encoding="utf-8")

    proiect = tmp / "proiect"
    gd = proiect / "_graf"
    gd.mkdir(parents=True)
    agenti = yaml.safe_load((rad / "graf" / "agenti.yaml").read_text(encoding="utf-8"))
    rulare = {"nume": "referinta", "dir": str(proiect), "sarcina": SARCINA, "succes": SUCCES, "aprobare": False,
              "revizie_plan": True, "memorie": False}
    gfile = gd / "graf.yaml"
    gfile.write_text(yaml.safe_dump({"rulare": rulare, "noduri": [NOD]}, allow_unicode=True, sort_keys=False),
                     encoding="utf-8")
    texte = {}
    # analistul de decizie: graful de analiză scris de `graf_analiza`, rulat de un Rulare al lui
    ga = Path(g.graf_analiza(gfile))
    ra = g.Rulare(ga, descopera=False)
    texte["analist"] = compune(lambda: ra.scrie_brief("an_decizie", 1, 1, ""))
    # ANALIZA.md validă alături de graf: builderul, criticul și criticul de plan trimit la ea
    (gd / "analiza" / "ANALIZA.md").write_text(ANALIZA, encoding="utf-8")
    r = g.Rulare(gfile, descopera=False)
    if not r.ref_analiza("builder"):
        raise RuntimeError("masoara: runner-ul nu primește ANALIZA.md de referință (verificarea analizei pică)")
    texte["builder"] = compune(lambda: r.scrie_brief("calc", 1, 1, ""))
    builder = agenti["rutare"]["cod"][0]
    texte["critic"] = compune(lambda: r.critici("calc", r.noduri["calc"], builder, 1, IESIRE_VERIFICARE))
    texte["critic_plan"] = compune(r.revizuieste_planul)
    # rădăcina apare și cum o vede runner-ul (`SKILL.parent`, rezolvată prin legături simbolice)
    marcaj = {str(tmp): "<TMP>", str(tmp.resolve()): "<TMP>", str(rad): "<RADACINA>",
              str(rad.resolve()): "<RADACINA>", str(Path(g.SKILL).parent): "<RADACINA>",
              sys.executable: "<PYTHON>", str(Path(sys.executable).resolve()): "<PYTHON>"}
    for rol, t in texte.items():
        for s in sorted(marcaj, key=len, reverse=True):
            t = t.replace(s, marcaj[s])
        texte[rol] = DATA_ORA.sub("<DATA>", t)
    return texte


def masoara(rad):
    rad = Path(rad).expanduser().absolute()
    lipsa = [p for p in [*FISIERE.values(), RUNNER] if not (rad / p).is_file()]
    if lipsa:
        print(f"masoara: {rad} nu are {', '.join(lipsa)}", file=sys.stderr)
        raise SystemExit(2)
    k = {cheie: tokeni((rad / p).read_text(encoding="utf-8")) for cheie, p in FISIERE.items()}
    tmp = Path(tempfile.mkdtemp(prefix="masoara-"))
    try:  # jurnalul runner-ului (`log`) scrie pe stdout: merge pe stderr, ca stdout să rămână doar JSON-ul
        with contextlib.redirect_stdout(sys.stderr):
            b = {rol: tokeni(t) for rol, t in briefuri(rad, tmp).items()}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    k["briefuri"] = {**b, "total": sum(b.values())}
    return {"radacina": str(rad), "tokeni": k}


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("radacina")
    p.add_argument("--json", action="store_true", help="ieșirea ca JSON (implicit: tabel)")
    a = p.parse_args()
    rez = masoara(a.radacina)
    if a.json:
        print(json.dumps(rez, ensure_ascii=False))
        return
    for cheie, v in rez["tokeni"].items():
        if isinstance(v, dict):
            for rol, x in v.items():
                print(f"briefuri.{rol}\t{x}")
        else:
            print(f"{cheie}\t{v}")


if __name__ == "__main__":
    main()
