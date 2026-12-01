"""K5: textul plannerului și al skill-ului spune același lucru ca regula 1 din `graf.py`.

Citește fișierele reale din `graf/`, nu copia mutată de fixture; mecanic, pe șiruri.
"""
from pathlib import Path

GRAF = Path(__file__).resolve().parents[1]
CHEIE = "scrie același fișier, în serie"
CONTRARE = [
    "O muchie fără fișier consumat se justifică doar printr-o resursă comună",
    "Fără fișier, ambele noduri primesc aceeași resursă",
    "Muchia fără fișier consumat sau resursă comună nu se admite",
    "cere un fișier în `intrari` sau o resursă comună;",
    "caz în care muchia are acel motiv scris în brief",
    "scrie același fișier, în serie” după primul",
]


def text(*cale):
    return GRAF.joinpath(*cale).read_text(encoding="utf-8")


def test_controlul_gaseste_textele(tmp_path):
    # control: căutarea chiar găsește un șir care există în fișier
    assert "Ești planner" in text("templates", "planner_extra.md")
    assert "Pasul 1" in text("SKILL.md")


def test_expresia_cheie_in_planner_si_in_skill():
    for f in (("templates", "planner_extra.md"), ("SKILL.md",)):
        assert CHEIE in text(*f), f


def test_frazele_contrare_au_disparut():
    for f in (("templates", "planner_extra.md"), ("SKILL.md",)):
        t = text(*f)
        for fraza in CONTRARE:
            assert fraza not in t, (f, fraza)


def test_conventia_folderului_cu_slash():
    p = text("templates", "planner_extra.md")
    assert "cu `/` la sfârșit" in p and "ocrotește tot folderul" in p


def test_r5_si_r3_in_text():
    p = text("templates", "planner_extra.md")
    s = text("SKILL.md")
    assert "în afara `iesiri`" in p and "iesiri_stricte: true" in p
    assert "în afara `iesiri`" in s and "iesiri_stricte: true" in s
    assert "înainte de critici" in p and "înainte de critici" in s


def test_motivul_scrierii_in_serie_e_fisierul_comun_din_iesiri():
    """Regula 1 din `graf.py` cere fișierul în `iesiri` ale ambelor noduri, nu un motiv scris în brief."""
    # din 0.6.1 regulile planului stau în referință (`docs/REFERINTA.md`), nu în README
    for f in (("templates", "planner_extra.md"), ("SKILL.md",), ("templates", "brief_meta.md"), ("..", "docs", "REFERINTA.md")):
        t = text(*f)
        assert "în serie" in t and "`iesiri`" in t, f
        assert "în serie” după primul" not in t and "motiv scris în brief" not in t, f
