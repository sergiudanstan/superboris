"""Verificarea automată, straturile 1 și 2 (v0.2.31): proprietăți formale scrise de un verificator din afara
builderului și mutanți generați de runner pe ieșirile de cod. Fiecare test prinde un caz rău plauzibil:
o proprietate încălcată, teste slabe cu mutanți supraviețuitori, proprietăți relaxate după aprobare."""
import importlib
import shutil

import pytest

import graf

CALC_GRESIT = "def absolut(x):\n    return x\n"
CALC_BUN = "def absolut(x):\n    return -x if x < 0 else x\n"
PROP = """import random

from calc import absolut

r = random.Random(0)
for _ in range(200):
    x = r.randint(-1000, 1000)
    assert absolut(x) >= 0, f"contraexemplu: x={x}, absolut(x)={absolut(x)}"
print("proprietati: ok")
"""
NOD_CALC = {"id": "calc", "tip": "cod", "brief": "Funcția absolut(x) în calc.py.", "iesiri": ["calc.py"],
            "verificare": "python3 -B -c 'import calc'"}


def vf():
    """Modulul nou, importat în test: înainte de implementare fiecare test pică pe cont propriu."""
    return importlib.import_module("verificare")


def fara_unelte(monkeypatch):
    """Rezultat stabil pe orice mașină: nici hypothesis, nici z3, nici mypy/pyright/node."""
    monkeypatch.setattr(vf(), "unelte", lambda: {})


def formalist(ctx):
    """Verificatorul formal scriptat: scrie proprietățile și testul lor, din cerințe."""
    if ctx.fel == "formal":
        d = ctx.gd / "formal" / ctx.nod
        d.mkdir(parents=True, exist_ok=True)
        (d / "proprietati.md").write_text("- postcondiție: absolut(x) >= 0 pentru orice întreg x\n", encoding="utf-8")
        (d / "test_prop_absolut.py").write_text(PROP, encoding="utf-8")


def builder_calc(*coduri):
    def b(ctx):
        (ctx.dir / "calc.py").write_text(coduri[min(ctx.nr, len(coduri)) - 1], encoding="utf-8")
    return b


# ---------- 1. verificarea formală ----------
def test_o_proprietate_incalcata_respinge_lucrarea_cu_contraexemplul(m, monkeypatch):
    fara_unelte(monkeypatch)
    m.fals.builderi["calc"] = builder_calc(CALC_GRESIT, CALC_BUN)
    m.fals.dupa_prompt = formalist
    m.scrie([NOD_CALC], formal=True)       # implicit la nodurile `cod` cu ieșiri Python
    assert m.run() == 0
    assert m.ev("formal_picat", nod="calc")
    feedback = m.brief("calc.2.md")
    assert "contraexemplu: x=-" in feedback and "proprietăți" in feedback.lower()
    formal = [a for a, f, n, _ in m.fals.prompturi if f == "formal"]
    assert len(formal) == 1                 # proprietățile se scriu o dată, nu la fiecare iterație
    builderi = [a for a, f, n, _ in m.fals.prompturi if f == "builder" and n == "calc"]
    assert formal[0] != builderi[0]         # alt agent decât builderul
    assert m.stare()["noduri"]["calc"]["status"] == "aprobat"
    trecut = m.ev("formal_trecut", nod="calc")
    assert trecut and "mypy" in " ".join(trecut[-1]["lipsa"])   # raportul spune ce lipsea


def test_formal_e_doar_la_nodurile_de_cod_cu_iesiri_python_sau_js(m, monkeypatch):
    fara_unelte(monkeypatch)
    m.fals.dupa_prompt = formalist
    m.scrie([{"id": "doc", "tip": "cod", "brief": "scrie readme", "iesiri": ["README.md"]}], formal=True)
    assert m.run() == 0
    assert not [p for p in m.fals.prompturi if p[1] == "formal"]


def test_proprietatile_se_ingheata_dupa_aprobare(m, monkeypatch, capsys):
    fara_unelte(monkeypatch)
    m.fals.builderi["calc"] = builder_calc(CALC_BUN)
    m.fals.dupa_prompt = formalist
    m.scrie([NOD_CALC], formal=True)
    assert m.run() == 0
    f = m.gd / "formal" / "calc" / "test_prop_absolut.py"
    assert m.cli("formal", m.gfile, "calc") == 0
    f.write_text("print('relaxat')\n", encoding="utf-8")        # builderul (sau oricine) relaxează proprietatea
    capsys.readouterr()
    assert m.cli("formal", m.gfile, "calc") == 1
    assert "înghețat" in capsys.readouterr().out
    assert f.read_text(encoding="utf-8") == PROP                  # restaurată din copia înghețată
    (m.dir / "calc.py").write_text(CALC_GRESIT, encoding="utf-8")
    capsys.readouterr()
    assert m.cli("formal", m.gfile, "calc") == 1                  # comanda deterministă vede contraexemplul
    assert "contraexemplu" in capsys.readouterr().out


@pytest.mark.skipif(not shutil.which("node"), reason="fără node: analiza statică JS e semnalată ca lipsă")
def test_analiza_statica_js_prinde_o_eroare_de_sintaxa(tmp_path):
    (tmp_path / "a.js").write_text("function f( {\n", encoding="utf-8")
    ok, text, lipsa = vf().analiza_statica(tmp_path, ["a.js"], {"node": shutil.which("node")})
    assert not ok and "a.js" in text and "node" not in lipsa


# ---------- 2. mutanți ----------
COD = "def aduna(a, b):\n    return a + b\n\n\ndef mai_mic(a, b):\n    return a < b\n"
SLAB = "import calc\nassert calc.aduna(0, 0) == 0\n"
TARE = ("import calc\nassert calc.aduna(2, 3) == 5\nassert calc.mai_mic(1, 2)\nassert not calc.mai_mic(2, 2)\n"
        "assert not calc.mai_mic(3, 2)\n")
NODURI_TESTE = [
    {"id": "calc", "tip": "cod", "brief": "aduna și mai_mic în calc.py", "iesiri": ["calc.py"],
     "verificare": "python3 -B -c 'import calc'"},
    {"id": "teste_calc", "tip": "cod", "brief": "teste pentru calc.py", "iesiri": ["test_calc.py"],
     "depinde_de": ["calc"], "verificare": "python3 -B test_calc.py"},
]


def test_mutatiile_python_acopera_operatorii_ceruti():
    src = ("def f(a, b):\n    if a < b and a == b:\n        return True\n    x = a + 1\n    return x - b\n\n\n"
           "if __name__ == '__main__':\n    f(1, 2)\n")
    mut = vf().mutatii_python(src)
    tipuri = {d for _, d, _ in mut}
    for t in ("`<` → `<=`", "`==` → `!=`", "`and` → `or`", "`True` → `False`", "`+` → `-`", "`-` → `+`",
              "return scos", "constanta 1 → 2"):
        assert t in tipuri, t
    assert all(l != 8 for l, _, _ in mut)       # `__name__ == '__main__'` nu e un mutant util
    for _, _, s in mut:
        compile(s, "m.py", "exec")


def test_mutatiile_js_sar_peste_siruri_si_comentarii():
    src = ('function f(a, b) {\n  // a + b în comentariu\n  const s = "a < b";\n'
           '  if (a < b && a === b) { return true; }\n  return a + 1;\n}\n')
    mut = vf().mutatii_js(src)
    assert {l for l, _, _ in mut} == {4, 5}
    tipuri = {d for _, d, _ in mut}
    for t in ("`<` → `<=`", "`===` → `!==`", "`&&` → `||`", "`true` → `false`", "`+` → `-`", "return scos",
              "constanta 1 → 2"):
        assert t in tipuri, t


def test_teste_slabe_cu_mutanti_supravietuitori_resping_nodul_de_teste(m):
    m.fals.builderi["calc"] = lambda ctx: (ctx.dir / "calc.py").write_text(COD, encoding="utf-8") and None
    m.fals.builderi["teste_calc"] = lambda ctx: (ctx.dir / "test_calc.py").write_text(
        SLAB if ctx.nr == 1 else TARE, encoding="utf-8") and None
    m.scrie(NODURI_TESTE, mutanti=True)     # implicit la nodurile `teste_*`
    assert m.run() == 0
    sub = m.ev("mutanti_sub_prag", nod="teste_calc")
    assert sub and sub[0]["scor"] < 0.8
    feedback = m.brief("teste_calc.2.md")
    assert "calc.py:2" in feedback and "calc.py:6" in feedback and "`+` → `-`" in feedback
    peste = m.ev("mutanti_trecut", nod="teste_calc")
    assert peste and peste[-1]["scor"] == 1.0 and peste[-1]["total"] == 4
    assert not m.ev("mutanti_sub_prag", nod="calc") and not m.ev("mutanti_trecut", nod="calc")   # fără teste: fără mutanți
    assert (m.dir / "calc.py").read_text(encoding="utf-8") == COD   # mutanții lucrează în copii, nu în folder


def test_comanda_mutanti_iese_1_sub_prag_cu_supravietuitorii(m, capsys):
    (m.dir / "calc.py").write_text(COD, encoding="utf-8")
    (m.dir / "test_calc.py").write_text(TARE, encoding="utf-8")
    m.scrie(NODURI_TESTE)
    assert m.cli("mutanti", m.gfile, "teste_calc") == 0
    (m.dir / "test_calc.py").write_text(SLAB, encoding="utf-8")
    capsys.readouterr()
    assert m.cli("mutanti", m.gfile, "teste_calc") == 1
    out = capsys.readouterr().out
    assert "25%" in out and "calc.py:6" in out


def test_pragul_si_maximul_se_pot_alege_pe_nod(m, capsys):
    (m.dir / "calc.py").write_text(COD, encoding="utf-8")
    (m.dir / "test_calc.py").write_text(SLAB, encoding="utf-8")
    m.scrie([NODURI_TESTE[0], {**NODURI_TESTE[1], "mutanti": {"prag": 0, "max": 2}}])
    assert m.cli("mutanti", m.gfile, "teste_calc") == 0
    out = capsys.readouterr().out
    assert "din 2 mutanți" in out


# ---------- revizia PR #45 ----------
UTIL = "def dublu(x):\n    return x + x\n\n\ndef e_par(x):\n    return x % 2 == 0\n"
NODURI_LANT = [
    {"id": "util", "tip": "cod", "brief": "util.py", "iesiri": ["util.py"], "verificare": "python3 -B -c 'import util'"},
    {"id": "calc", "tip": "cod", "brief": "calc.py", "iesiri": ["calc.py"], "depinde_de": ["util"],
     "intrari": ["util.py"], "verificare": "python3 -B -c 'import calc'"},
    {"id": "teste_calc", "tip": "cod", "brief": "teste pentru calc.py", "iesiri": ["test_calc.py"],
     "depinde_de": ["calc"], "intrari": ["calc.py"], "verificare": "python3 -B test_calc.py"},
]


def test_mutantii_ating_doar_dependentele_directe_nu_si_stramosii_indirecti(m):
    (m.dir / "util.py").write_text(UTIL, encoding="utf-8")
    (m.dir / "calc.py").write_text(COD, encoding="utf-8")
    (m.dir / "test_calc.py").write_text(TARE, encoding="utf-8")
    m.scrie(NODURI_LANT)
    R = graf.Rulare(m.gfile, reia=False)
    r = vf().mutanti(R, R.noduri["teste_calc"])
    assert r["fisiere"] == ["calc.py"] and r["scor"] == 1.0              # înainte: și util.py, scor 0,29


def test_verificarea_cu_calea_absoluta_a_rularii_sare_mutantii(m):
    (m.dir / "calc.py").write_text(COD, encoding="utf-8")
    (m.dir / "test_calc.py").write_text(TARE, encoding="utf-8")
    noduri = [dict(NODURI_TESTE[0]), dict(NODURI_TESTE[1], verificare=f"cd '{graf.cale(m.dir)}' && python3 -B test_calc.py")]
    m.scrie(noduri, mutanti=True)
    assert m.run() == 0                                                  # înainte: toți supraviețuiau, nod eșuat
    assert m.ev("mutanti_sariti", nod="teste_calc") and not m.ev("mutanti_sub_prag")


def test_constantele_din_argumentele_cu_nume_nu_se_muta():
    desc = [d for _, d, _ in vf().mutatii_python("def f(p):\n    p.mkdir(exist_ok=True)\n    print(1, flush=True)\n    return 1\n")]
    assert not any("True" in d for d in desc)                            # înainte: mutanți echivalenți, imposibil de omorât
    assert any("constanta 1" in d for d in desc)


def test_modificarea_meta_a_nodului_dezgheata_proprietatile(m):
    m.scrie([NOD_CALC])
    R = graf.Rulare(m.gfile, reia=False)
    d = vf().dir_formal(R, "calc")
    d.mkdir(parents=True)
    (d / "test_prop_x.py").write_text("assert True\n", encoding="utf-8")
    vf().ingheata(R, "calc")
    assert (d / ".inghetat").exists()
    R.aplica_meta([{"actiune": "modifica", "nod": "calc", "brief": "Alt brief: absolut(x) cu altă semnătură."}], "calc")
    assert not (d / ".inghetat").exists()                                # înainte: proprietățile vechi blocau nodul


def test_o_actiune_meta_respinsa_nu_dezgheata_proprietatile(m):
    m.scrie([NOD_CALC])
    R = graf.Rulare(m.gfile, reia=False)
    d = vf().dir_formal(R, "calc")
    d.mkdir(parents=True)
    (d / "test_prop_x.py").write_text("assert True\n", encoding="utf-8")
    vf().ingheata(R, "calc")
    with pytest.raises(ValueError):                      # a doua acțiune e invalidă: nimic nu se aplică
        R.aplica_meta([{"actiune": "modifica", "nod": "calc", "brief": "alt brief"},
                       {"actiune": "modifica", "nod": "nu_exista", "brief": "x"}], "calc")
    assert (d / ".inghetat").exists()
