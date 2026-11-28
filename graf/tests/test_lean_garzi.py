"""Proiectul Lean din `graf/lean`: demonstrațiile nu au găuri (`sorry`, `admit`, `axiom`), iar vectorii comiși
în `graf/lean/vectori/` sunt exact ce scot generatoarele modelului. Testele diferențiale (`test_lean_date.py`,
`test_lean_meta.py`, `test_lean_graf.py`) compară apoi codul Python cu acești vectori, fără Lean.

Reconstruirea cu Lean rulează doar cu `SUPERBORIS_LEAN=1` (`lake build` la rece durează zeci de secunde); altfel se
verifică doar textul surselor, ca suita să rămână offline și rapidă."""
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

LEAN = Path(__file__).resolve().parents[1] / "lean"
GENERATOARE = {"vectori_date": "date.json", "vectori_meta": "meta.json", "vectori_graf": "graf.json"}
# în demonstrații (nu și în generatoarele din Vectori/, care sunt programe): găuri și ocoliri ale kernelului
INTERZISE = re.compile(r"\b(sorry|admit|native_decide|implemented_by|extern)\b|^\s*(private\s+)?(axiom|unsafe)\b", re.M)


def fara_comentarii(text):
    """Comentariile Lean (`-- …` și `/- … -/`, imbricate) înlocuite cu spații, ca numerele de linie să rămână."""
    iesire, i, adancime = [], 0, 0
    while i < len(text):
        if text.startswith("/-", i):
            adancime, i = adancime + 1, i + 2
            iesire.append("  ")
        elif adancime and text.startswith("-/", i):
            adancime, i = adancime - 1, i + 2
            iesire.append("  ")
        elif not adancime and text.startswith("--", i):
            j = text.find("\n", i)
            j = len(text) if j < 0 else j
            iesire.append(" " * (j - i))
            i = j
        else:
            iesire.append(text[i] if not adancime or text[i] == "\n" else " ")
            i += 1
    return "".join(iesire)


def gauri(text):
    cod = fara_comentarii(text)
    return [cod.count("\n", 0, m.start()) + 1 for m in INTERZISE.finditer(cod)]


def surse():
    """Modulele cu demonstrații (generatoarele din `Superboris/Vectori/` sunt programe, verificate de `lake exe axiome`)."""
    return sorted(p for p in (LEAN / "Superboris").rglob("*.lean") if "Vectori" not in p.parts)


def test_demonstratiile_nu_au_sorry_admit_sau_axiom():
    assert len(surse()) >= 3
    rele = [f"{p.relative_to(LEAN)}:{n}" for p in surse() for n in gauri(p.read_text(encoding="utf-8"))]
    assert rele == []


def test_detectorul_de_gauri_prinde_ce_trebuie_si_ignora_comentariile():
    """Martorul: fără el, un detector stricat ar da „curat” pe orice."""
    assert gauri("theorem t : 1 = 1 := by\n  sorry\n") == [2]
    assert gauri("axiom ax : False\n") == [1]
    assert gauri("example : True := by admit\n") == [1]
    assert gauri("theorem t : 2 + 2 = 4 := by native_decide\n") == [1]
    assert gauri("@[implemented_by f] def g : Nat := 0\n") == [1]
    assert gauri("unsafe def h : Nat := 0\n") == [1]
    assert gauri("-- fără sorry aici\n/- nici admit, /- imbricat: axiom -/ -/\ntheorem t : True := trivial\n") == []


def test_fiecare_modul_e_importat_si_fiecare_generator_are_vectorii_comisi():
    radacina = (LEAN / "Superboris.lean").read_text(encoding="utf-8")
    for modul in ("DatePersonale", "GardaMeta", "Graf"):
        assert f"import Superboris.{modul}" in radacina
        text = (LEAN / "Superboris" / f"{modul}.lean").read_text(encoding="utf-8")
        assert "theorem" in fara_comentarii(text), f"{modul}.lean nu are nicio teoremă"
    lakefile = (LEAN / "lakefile.lean").read_text(encoding="utf-8")
    for exe, fisier in GENERATOARE.items():
        assert f"lean_exe {exe}" in lakefile
        date = json.loads((LEAN / "vectori" / fisier).read_text(encoding="utf-8"))
        assert date, f"vectori/{fisier} e gol"


@pytest.mark.skipif(os.environ.get("SUPERBORIS_LEAN") != "1" or not shutil.which("lake"),
                    reason="reconstruirea cu Lean rulează doar cu SUPERBORIS_LEAN=1 și lake instalat")
def test_lean_construieste_si_vectorii_comisi_sunt_cei_generati():
    r = subprocess.run(["lake", "build"], cwd=LEAN, capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-3000:]
    assert "declaration uses 'sorry'" not in r.stdout + r.stderr
    # axiomele fiecărei teoreme, citite din mediul compilat: prinde și ce scapă de căutarea în text
    # (`sorryAx`, axiomele lui `native_decide`); proba cu un `sorry` și un `native_decide` plantate le-a raportat pe ambele
    a = subprocess.run(["lake", "exe", "axiome"], cwd=LEAN, capture_output=True, text=True, timeout=900)
    assert a.returncode == 0, a.stderr[-3000:]
    axiome = json.loads(a.stdout.strip().splitlines()[-1])
    assert axiome["teoreme"] >= 300 and axiome["nestandard"] == [], axiome
    for exe, fisier in GENERATOARE.items():
        g = subprocess.run(["lake", "exe", exe], cwd=LEAN, capture_output=True, text=True, timeout=900)
        assert g.returncode == 0, g.stderr[-3000:]
        assert json.loads(g.stdout) == json.loads((LEAN / "vectori" / fisier).read_text(encoding="utf-8")), \
            f"vectori/{fisier} nu mai e ce scoate `lake exe {exe}`: regenerează-l"
