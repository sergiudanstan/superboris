"""Harta din documentul COS „Limbaje și reprezentare cognitivă” („## Ce există deja în superboris”) trimite la cod
real: fiecare referință între backtick-uri din secțiune se rezolvă, altfel documentul descrie ceva ce nu există."""
import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DOC = REPO / "docs" / "planuri" / "COS_Limbaje_si_Reprezentare_Cognitiva.md"
COD = "\n".join(f.read_text(encoding="utf-8") for f in sorted((REPO / "graf" / "scripts").glob("*.py")))


def sectiune():
    m = re.search(r"^## Ce există deja în superboris\n(.*?)(?=^## )", DOC.read_text(encoding="utf-8"), re.S | re.M)
    assert m, "lipsește secțiunea „## Ce există deja în superboris”"
    return m[1]


def problema(ref):
    """De ce `ref` nu se rezolvă (None = se rezolvă): cale din repo, comandă graf.py, funcție, altfel text din cod."""
    if m := re.fullmatch(r"graf\.py (\w+)", ref):
        return None if re.search(rf'cmd == "{m[1]}"|cmd in \([^)]*"{m[1]}"', COD) else "comandă inexistentă"
    if m := re.fullmatch(r"(\w+)\(\)", ref):
        return None if re.search(rf"^def {m[1]}\(", COD, re.M) else "funcție inexistentă"
    if "/" in ref:
        return None if (REPO / ref).exists() else "cale inexistentă"
    return None if ref in COD or (REPO / ref).is_file() else "nu apare în cod"


def test_fiecare_referinta_din_harta_exista():
    refs = re.findall(r"`([^`]+)`", sectiune())
    assert len(refs) >= 20, refs
    rele = {r: p for r in refs if (p := problema(r))}
    assert not rele, rele


def test_verificatorul_prinde_referintele_false():
    """Controlul: o referință inventată din fiecare formă e prinsă (altfel testul de mai sus ar trece pe orice)."""
    for r in ("graf.py nu_exista", "nu_exista_fn()", "docs/NU_EXISTA.md", "NU_EXISTA.yaml", "camp_inventat_xyz"):
        assert problema(r), r
    for r in ("graf.py capabilitati", "capabilitati()", "docs/SPEC_skill.md", "TRANZITII"):
        assert problema(r) is None, r
