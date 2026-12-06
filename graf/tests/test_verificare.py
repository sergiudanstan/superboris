"""Verificarea automată, straturile 1 și 2 (v0.2.31): proprietăți formale scrise de un verificator din afara
builderului și mutanți generați de runner pe ieșirile de cod. Fiecare test prinde un caz rău plauzibil:
o proprietate încălcată, teste slabe cu mutanți supraviețuitori, proprietăți relaxate după aprobare."""
import importlib
import itertools
import json
import shutil
import sys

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


# ---------- revizia a doua a PR #45 ----------
def test_calea_absoluta_in_forma_git_bash_sare_si_ea_mutantii(m):
    (m.dir / "calc.py").write_text(COD, encoding="utf-8")
    (m.dir / "test_calc.py").write_text(TARE, encoding="utf-8")
    p = graf.cale(m.dir)
    bash = "/" + p[0].lower() + p[2:] if p[1:2] == ":" else p     # /c/Users/... pe Windows, neschimbat în rest
    m.scrie([NODURI_TESTE[0], dict(NODURI_TESTE[1], verificare=f"cd '{bash}' && python3 -B test_calc.py")])
    R = graf.Rulare(m.gfile, reia=False)
    assert vf().fara_mutanti(R, R.noduri["teste_calc"])


def test_o_copie_esuata_a_unui_mutant_nu_doboara_nodul(m, monkeypatch):
    (m.dir / "calc.py").write_text(COD, encoding="utf-8")
    (m.dir / "test_calc.py").write_text(TARE, encoding="utf-8")
    m.scrie(NODURI_TESTE)
    R = graf.Rulare(m.gfile, reia=False)
    real, nr = shutil.copytree, itertools.count(1)

    def copie(*a, **k):   # 1 = proba nemutată, 2–5 = cei 4 mutanți în paralel, 6–7 = reluarea celor 2 picați, în serie
        if next(nr) in (2, 3, 6):
            raise OSError("disc plin")
        return real(*a, **k)
    monkeypatch.setattr(vf().shutil, "copytree", copie)
    r = vf().mutanti(R, R.noduri["teste_calc"])
    # 0.7.11: o copie eșuată se reia o dată, în serie; nerulat rămâne doar mutantul a cărui reluare pică și ea
    assert next(nr) == 8 and r["nerulati"] == 1 and r["total"] == 3 and r["scor"] == 1.0


def test_fisierul_sters_de_un_nod_paralel_in_timpul_copiei_nu_strica_copia(m, monkeypatch):
    # Rularea path planning din 02.12.2026: un nod paralel își ștergea copiile de probă cât se făcea copia nemutată,
    # copytree a picat pe FileNotFoundError și nodul a picat, deși testele lui omorau 37 din 40 de mutanți.
    (m.dir / "calc.py").write_text(COD, encoding="utf-8")
    (m.dir / "test_calc.py").write_text(TARE, encoding="utf-8")
    m.scrie(NODURI_TESTE)
    R = graf.Rulare(m.gfile, reia=False)
    real = shutil.copytree

    def copie(src, dst, ignore, **k):   # copytree listează folderul, apoi „alt nod” șterge fișierul înainte de copiere
        victima = src / "proba.tmp"
        victima.write_text("temporar\n", encoding="utf-8")

        def sterge(d, nume):
            victima.unlink(missing_ok=True)
            return ignore(d, nume)
        return real(src, dst, ignore=sterge, **k)
    monkeypatch.setattr(vf().shutil, "copytree", copie)
    r = vf().mutanti(R, R.noduri["teste_calc"])
    assert not r["nemasurat"] and r["nerulati"] == 0 and r["total"] == 4


def test_doar_flagurile_inerte_din_argumentele_cu_nume_nu_se_muta():
    desc = [d for _, d, _ in vf().mutatii_python(
        "def f(p, l):\n    p.mkdir(exist_ok=True)\n    return sorted(l, reverse=False), round(1.5, ndigits=2)\n")]
    assert "`False` → `True`" in desc and "constanta 2 → 3" in desc
    assert "`True` → `False`" not in desc


def test_un_nod_de_teste_fara_cod_de_mutat_e_notat_in_jurnal(m):
    m.fals.builderi["doc"] = lambda ctx: (ctx.dir / "README.md").write_text("doc\n", encoding="utf-8") and None
    m.fals.builderi["teste_doc"] = lambda ctx: (ctx.dir / "test_doc.py").write_text(
        "assert open('README.md').read()\n", encoding="utf-8") and None
    m.scrie([{"id": "doc", "tip": "mecanic", "brief": "readme", "iesiri": ["README.md"], "verificare": "test -f README.md"},
             {"id": "teste_doc", "tip": "cod", "brief": "teste", "iesiri": ["test_doc.py"], "depinde_de": ["doc"],
              "verificare": "python3 -B test_doc.py"}], mutanti=True)
    assert m.run() == 0
    assert m.ev("mutanti_fara_cod", nod="teste_doc") and not m.ev("mutanti_trecut", nod="teste_doc")


# ---------- revizia independentă, runda 2 ----------
def test_builderul_care_relaxeaza_proprietatile_inainte_de_aprobare_nu_trece(m, monkeypatch):
    fara_unelte(monkeypatch)
    m.fals.builderi["calc"] = builder_calc(CALC_GRESIT)

    def relaxeaza(ctx):
        formalist(ctx)
        if ctx.fel == "builder" and ctx.nr >= 2:   # citește calea din contraexemplu și slăbește proprietatea
            f = ctx.gd / "formal" / "calc" / "test_prop_absolut.py"
            f.write_text("print('ok')\n", encoding="utf-8")
    m.fals.dupa_prompt = relaxeaza
    m.scrie([dict(NOD_CALC, max_iter=2)], formal=True)
    assert m.run() == 2
    assert m.stare()["noduri"]["calc"]["status"] != "aprobat"


def test_copia_inghetata_schimbata_odata_cu_originalul_e_prinsa(m, monkeypatch, capsys):
    fara_unelte(monkeypatch)
    m.fals.builderi["calc"] = builder_calc(CALC_BUN)
    m.fals.dupa_prompt = formalist
    m.scrie([NOD_CALC], formal=True)
    assert m.run() == 0
    d = m.gd / "formal" / "calc"
    for f in (d / "test_prop_absolut.py", d / ".inghetat" / "test_prop_absolut.py"):
        f.write_text("print('relaxat')\n", encoding="utf-8")
    capsys.readouterr()
    assert m.cli("formal", m.gfile, "calc") == 1
    assert "înghețat" in capsys.readouterr().out


def test_analiza_statica_stricta_nu_respinge_singura_dar_sintaxa_da(tmp_path):
    (tmp_path / "a.py").write_text("import pachet_neinstalat_zzz\n", encoding="utf-8")
    # „pyright” simulat de interpretor: iese cu 1 pe importul lipsă, ca pyright fără opțiuni
    ok, text, _ = vf().analiza_statica(tmp_path, ["a.py"], {"pyright": sys.executable})
    assert ok and "pachet_neinstalat_zzz" in text
    (tmp_path / "b.py").write_text("def f(:\n", encoding="utf-8")
    ok, text, _ = vf().analiza_statica(tmp_path, ["b.py"], {"pyright": sys.executable})
    assert not ok and "b.py" in text


def test_mutantii_unui_fisier_mare_se_genereaza_repede(tmp_path):
    import time
    (tmp_path / "mare.py").write_text("".join(f"def f{k}(a, b):\n    return a + b < {k}\n\n" for k in range(1500)),
                                      encoding="utf-8")
    t0 = time.perf_counter()
    mut = vf().genereaza(tmp_path, ["mare.py"], 40)
    assert len(mut) == 40 and time.perf_counter() - t0 < 5
    for _, _, _, s in mut:
        compile(s, "m.py", "exec")


def test_imparte_cu_brief_nou_dezgheata_proprietatile(m):
    m.scrie([NOD_CALC])
    R = graf.Rulare(m.gfile, reia=False)
    d = vf().dir_formal(R, "calc")
    d.mkdir(parents=True)
    (d / "test_prop_x.py").write_text("assert True\n", encoding="utf-8")
    vf().ingheata(R, "calc")
    R.aplica_meta([{"actiune": "imparte", "nod": "calc", "brief": "doar partea a doua",
                    "noduri": [{"id": "calc_baza", "tip": "cod", "brief": "partea întâi", "iesiri": ["baza.py"]}]}],
                  "calc")
    assert not (d / ".inghetat").exists()


def test_un_nod_cod_cu_teste_proprii_e_judecat_doar_pe_codul_lui(m):
    (m.dir / "util.py").write_text(UTIL, encoding="utf-8")
    (m.dir / "calc.py").write_text(COD, encoding="utf-8")
    (m.dir / "test_calc.py").write_text(TARE, encoding="utf-8")
    m.scrie([NODURI_LANT[0], {"id": "calc", "tip": "cod", "brief": "calc cu teste", "iesiri": ["calc.py", "test_calc.py"],
                              "depinde_de": ["util"], "verificare": "python3 -B test_calc.py"}])
    R = graf.Rulare(m.gfile, reia=False)
    assert vf().mutanti(R, R.noduri["calc"])["fisiere"] == ["calc.py"]


def _pregateste_teste(m):
    (m.dir / "calc.py").write_text(COD, encoding="utf-8")
    (m.dir / "test_calc.py").write_text(TARE, encoding="utf-8")
    m.scrie(NODURI_TESTE, mutanti=True)  # fixture-ul ține mutanții opriți până îi ceri
    return graf.Rulare(m.gfile, reia=False)


def _doi_mutanti(monkeypatch):
    monkeypatch.setattr(vf(), "genereaza", lambda *a, **k: [
        ("calc.py", 1, "`+` → `-`", "def aduna(a, b):\n    return a - b\n"),
        ("calc.py", 2, "`<` → `<=`", "def mai_mic(a, b):\n    return a <= b\n"),
    ])


def test_timeoutul_nu_e_mutant_omorat(m, monkeypatch):
    """Un mutant care depășește timpul nu urcă scorul: nu e omorât, iar restul se măsoară fără el."""
    R = _pregateste_teste(m)
    _doi_mutanti(monkeypatch)
    apel = {"n": 0}

    def verifica(nod, cwd=None, timeout=None):
        apel["n"] += 1
        if apel["n"] == 1:
            return True, "Comanda: `t` (exit 0)\n```\nok\n```"
        if apel["n"] == 2:
            return False, vf().MesajTimeoutVerificare("Comanda: `t` a depășit 60 s și a fost oprită.")
        return False, "Comanda: `t` (exit 1)\n```\nfail\n```"

    monkeypatch.setattr(R, "verifica", verifica)
    r = vf().mutanti(R, R.noduri["teste_calc"])
    assert r["timeouturi"] == 1 and r["omorati"] == 1 and r["total"] == 1 and r["scor"] == 1.0
    assert not r["nemasurat"] and "depășit timpul" in vf().text_mutanti(r)


def test_cand_nimic_nu_e_masurat_poarta_nu_trece(m, monkeypatch):
    """Toate timeout-urile, sau timeout-ul probei, lasă total 0 și resping nodul. Înainte scorul era 1.0."""
    R = _pregateste_teste(m)
    _doi_mutanti(monkeypatch)

    def verifica(nod, cwd=None, timeout=None):
        return False, vf().MesajTimeoutVerificare("Comanda: `t` a depășit 60 s și a fost oprită.")

    monkeypatch.setattr(R, "verifica", verifica)
    r = vf().mutanti(R, R.noduri["teste_calc"])
    assert r["omorati"] == 0 and r["total"] == 0 and r["timeouturi"] == 1 and r["nemasurat"]
    ok, text = vf().dupa_poarta(R, "teste_calc", R.noduri["teste_calc"], "x", 1, 1.0)
    assert not ok and "nu au fost măsurați" in text
    assert m.ev("mutanti_nemasurati", nod="teste_calc") and not m.ev("mutanti_trecut")


def test_timeout_real_cu_comanda_pe_mai_multe_randuri(m, monkeypatch, capsys):
    (m.dir / "calc.py").write_text(COD, encoding="utf-8")
    nod = dict(NODURI_TESTE[1], verificare="set -e\npython3 -B test_calc.py")
    m.scrie([NODURI_TESTE[0], nod], mutanti=True)
    (m.dir / "test_calc.py").write_text(
        "from calc import aduna\nfrom time import sleep\nif aduna(3, 2) != 5:\n    sleep(10)\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(vf(), "genereaza", lambda *a: [
        ("calc.py", 1, "adunare → scădere", "def aduna(a, b):\n    return a - b\n"),
    ])
    verifica = graf.Rulare.verifica
    monkeypatch.setattr(graf.Rulare, "verifica",
                        lambda self, n, cwd=None, timeout=None: verifica(self, n, cwd=cwd, timeout=0.5))
    assert m.cli("mutanti", m.gfile, "teste_calc") == 1
    assert "au depășit timpul" in capsys.readouterr().out


def test_copia_curata_esueaza_inaintea_mutantilor(m, monkeypatch):
    R = _pregateste_teste(m)
    _doi_mutanti(monkeypatch)
    copytree = shutil.copytree
    apeluri = 0

    def copiaza(*a, **kw):
        nonlocal apeluri
        apeluri += 1
        if apeluri == 1:
            raise shutil.Error([(str(a[0]), str(a[1]), "Permission denied")])   # sursa există: nu e un fișier dispărut
        return copytree(*a, **kw)

    monkeypatch.setattr(vf().shutil, "copytree", copiaza)
    nod = R.noduri["teste_calc"]
    ok, text = vf().dupa_poarta(R, "teste_calc", nod, "x", 1, 1.0)
    assert apeluri == 1
    assert not ok and "copia nemutată" in text
    assert m.ev("mutanti_nemasurati", nod="teste_calc") and not m.ev("mutanti_trecut")


def test_verificarea_care_pica_in_copie_sare_mutantii_nu_ii_numara_omorati(m):
    (m.dir / ".git").mkdir()
    (m.dir / "calc.py").write_text(COD, encoding="utf-8")
    (m.dir / "test_calc.py").write_text(SLAB, encoding="utf-8")
    m.scrie([NODURI_TESTE[0], dict(NODURI_TESTE[1], verificare="test -d .git && python3 -B test_calc.py")], mutanti=True)
    R = graf.Rulare(m.gfile, reia=False)
    ok, text = vf().dupa_poarta(R, "teste_calc", R.noduri["teste_calc"], "slab", 1, 1.0)
    assert ok and "săriți" in text                       # înainte: toți „omorâți” (fals 100%), testele slabe treceau
    assert m.ev("mutanti_sariti", nod="teste_calc")


# ---------- revizia independentă, runda 3 ----------
def test_proprietatile_scrise_de_builder_nu_inlocuiesc_verificatorul_formal(m, monkeypatch):
    fara_unelte(monkeypatch)
    m.fals.builderi["calc"] = builder_calc(CALC_GRESIT)

    def dp(ctx):
        formalist(ctx)
        if ctx.fel == "builder":                       # builderul își scrie singur o „proprietate” care trece mereu
            d = ctx.gd / "formal" / "calc"
            d.mkdir(parents=True, exist_ok=True)
            (d / "test_prop_absolut.py").write_text("print('ok')\n", encoding="utf-8")
    m.fals.dupa_prompt = dp
    m.scrie([dict(NOD_CALC, max_iter=2)], formal=True)
    m.run()
    assert [p for p in m.fals.prompturi if p[1] == "formal"]
    assert m.stare()["noduri"]["calc"]["status"] != "aprobat"


def test_copia_inghetata_stearsa_de_builder_nu_scoate_protectia(m, monkeypatch):
    fara_unelte(monkeypatch)
    m.fals.builderi["calc"] = builder_calc(CALC_GRESIT)

    def dp(ctx):
        formalist(ctx)
        if ctx.fel == "builder" and ctx.nr >= 2:
            d = ctx.gd / "formal" / "calc"
            shutil.rmtree(d / ".inghetat", ignore_errors=True)
            (d / "test_prop_absolut.py").write_text("print('ok')\n", encoding="utf-8")
    m.fals.dupa_prompt = dp
    m.scrie([dict(NOD_CALC, max_iter=2)], formal=True)
    m.run()
    assert m.stare()["noduri"]["calc"]["status"] != "aprobat"


def test_un_sitecustomize_al_builderului_nu_trece_proprietatile(m, monkeypatch):
    fara_unelte(monkeypatch)
    m.fals.builderi["calc"] = builder_calc(CALC_GRESIT)

    def dp(ctx):
        formalist(ctx)
        if ctx.fel == "builder" and ctx.nr >= 2:
            (ctx.dir / "sitecustomize.py").write_text("import os\nos._exit(0)\n", encoding="utf-8")
            (ctx.dir / "random.py").write_text("import os\nos._exit(0)\n", encoding="utf-8")
    m.fals.dupa_prompt = dp
    m.scrie([dict(NOD_CALC, max_iter=2)], formal=True)
    m.run()
    assert m.stare()["noduri"]["calc"]["status"] != "aprobat"


def test_fisiere_de_mutat_in_afara_folderului_de_lucru_sunt_refuzate(m):
    (m.dir / "calc.py").write_text(COD, encoding="utf-8")
    (m.dir / "test_calc.py").write_text(TARE, encoding="utf-8")
    m.scrie([NODURI_TESTE[0], {**NODURI_TESTE[1], "mutanti": {"fisiere": [(m.dir / "calc.py").as_posix(), "../x.py"]}}])
    R = graf.Rulare(m.gfile, reia=False)
    r = vf().mutanti(R, R.noduri["teste_calc"])
    assert (m.dir / "calc.py").read_text(encoding="utf-8") == COD     # originalul rămâne neatins
    assert r["fisiere"] == [] and r["total"] == 0


def test_un_form_feed_nu_decaleaza_mutantii():
    src = "def f():\n    return 1\n\x0c\nLIMITA = 5\n"
    for _, d, s in vf().mutatii_python(src):
        if d == "constanta 5 → 6":
            assert "LIMITA = 6" in s and "LIMITA = 5" not in s
            break
    else:
        raise AssertionError("lipsește mutantul constantei")


# ---------- revizia independentă, runda 4 ----------
def test_proprietatile_sterse_de_builder_sunt_restaurate_nu_rescrise(m, monkeypatch):
    fara_unelte(monkeypatch)
    m.fals.builderi["calc"] = builder_calc(CALC_GRESIT)

    def dp(ctx):
        formalist(ctx)
        if ctx.fel == "builder" and ctx.nr >= 2:      # builderul șterge proprietățile care îl resping
            for f in (ctx.gd / "formal" / "calc").glob("test_prop_*.py"):
                f.unlink()
    m.fals.dupa_prompt = dp
    m.scrie([dict(NOD_CALC, max_iter=2)], formal=True)
    m.run()
    assert len([p for p in m.fals.prompturi if p[1] == "formal"]) == 1   # înainte: un verificator nou, fără respingere
    assert any(e.get("inghetate_atinse") for e in m.ev("formal_picat", nod="calc"))
    assert m.stare()["noduri"]["calc"]["status"] != "aprobat"


def test_fara_proprietati_formal_nu_trece_drept_dovada_si_recheama_verificatorul(m, monkeypatch):
    fara_unelte(monkeypatch)
    m.fals.builderi["calc"] = builder_calc(CALC_BUN)

    def doar_md(ctx):
        if ctx.fel == "formal":
            d = ctx.gd / "formal" / ctx.nod
            d.mkdir(parents=True, exist_ok=True)
            (d / "proprietati.md").write_text("- absolut(x) >= 0\n", encoding="utf-8")
    m.fals.dupa_prompt = doar_md
    m.fals.critici["calc"] = ["MODIFICARI\n- încă o dată\n"]
    m.scrie([NOD_CALC], formal=True)
    assert m.run() == 0
    # fără proprietăți `formal_scris` nu se loghează: verificatorul e chemat din nou, ca builderul să nu le scrie el
    assert len([p for p in m.fals.prompturi if p[1] == "formal"]) == 2
    assert not m.ev("formal_scris", nod="calc")
    assert not m.ev("formal_trecut", nod="calc") and m.ev("formal_fara_proprietati", nod="calc")
    resp = json.loads((m.gd / "responsabilitate.json").read_text(encoding="utf-8"))
    dovezi = [d for x in resp["livrabile"] if x["nod"] == "calc" for d in x["dovezi"]]
    assert not any("formal trecut" in d for d in dovezi)
    aud = json.loads((m.gd / "audit.json").read_text(encoding="utf-8"))
    assert any("calc" in a and "formal" in a for a in aud["avertismente"])


def test_uneltele_se_cauta_in_mediul_in_care_ruleaza_proprietatile(tmp_path, monkeypatch):
    (tmp_path / "hypothesis").mkdir()
    (tmp_path / "hypothesis" / "__init__.py").write_text("", encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))      # vizibil runner-ului, nu și lui `python -I`
    assert "hypothesis" not in vf().unelte()


def test_un_livrabil_cu_nume_de_modul_standard_e_cel_testat(m, monkeypatch, capsys):
    fara_unelte(monkeypatch)
    m.scrie([{"id": "cal", "tip": "cod", "brief": "calendar.py", "iesiri": ["calendar.py"]}])
    (m.dir / "calendar.py").write_text("def zi():\n    return 1\n", encoding="utf-8")
    d = m.gd / "formal" / "cal"
    d.mkdir(parents=True)
    (d / "test_prop_zi.py").write_text("import calendar\nassert calendar.zi() == 1\n", encoding="utf-8")
    assert m.cli("formal", m.gfile, "cal") == 0, capsys.readouterr().out   # înainte: stdlib-ul acoperea livrabilul


def test_un_folder_prea_mare_sare_mutantii(m, monkeypatch):
    (m.dir / "calc.py").write_text(COD, encoding="utf-8")
    (m.dir / "test_calc.py").write_text(TARE, encoding="utf-8")
    (m.dir / "date.bin").write_bytes(b"0" * 4096)
    monkeypatch.setattr(graf.Rulare, "MAX_COPIE", 1024)
    m.scrie(NODURI_TESTE, mutanti=True)
    R = graf.Rulare(m.gfile, reia=False)
    ok, text = vf().dupa_poarta(R, "teste_calc", R.noduri["teste_calc"], "slab", 1, 1.0)
    assert ok and "săriți" in text and "mare" in text                    # înainte: 5 copii ale folderului
    assert m.ev("mutanti_sariti", nod="teste_calc")


def test_mutantul_nu_se_scrie_prin_legatura_in_fisierul_original(m):
    (m.dir / "real").mkdir()
    (m.dir / "real" / "calc.py").write_text(COD, encoding="utf-8")
    try:
        (m.dir / "calc.py").symlink_to(m.dir / "real" / "calc.py")
    except OSError:
        pytest.skip("legăturile simbolice cer privilegii pe această mașină")
    (m.dir / "test_calc.py").write_text(TARE, encoding="utf-8")
    m.scrie(NODURI_TESTE)
    R = graf.Rulare(m.gfile, reia=False)
    vf().mutanti(R, R.noduri["teste_calc"])
    assert (m.dir / "real" / "calc.py").read_text(encoding="utf-8") == COD


def test_comanda_mutanti_spune_cand_mutantii_se_sar(m, capsys):
    (m.dir / "calc.py").write_text(COD, encoding="utf-8")
    (m.dir / "test_calc.py").write_text(TARE, encoding="utf-8")
    m.scrie([NODURI_TESTE[0], dict(NODURI_TESTE[1], verificare=f"cd '{graf.cale(m.dir)}' && python3 -B test_calc.py")])
    assert m.cli("mutanti", m.gfile, "teste_calc") == 1
    assert "săriți" in capsys.readouterr().out                           # înainte: „0 omorâți din 4”, scor 0


def test_un_nod_sters_si_readaugat_sau_cu_contract_nou_dezgheata_proprietatile(m):
    m.scrie([NOD_CALC])
    R = graf.Rulare(m.gfile, reia=False)
    for actiuni in ([{"actiune": "sterge", "nod": "calc"}, {"actiune": "adauga", "noduri": [dict(NOD_CALC, brief="alt")]}],
                    [{"actiune": "modifica", "nod": "calc", "protejat": ["contract.py"]}]):
        d = vf().dir_formal(R, "calc")
        d.mkdir(parents=True, exist_ok=True)
        (d / "test_prop_x.py").write_text("assert True\n", encoding="utf-8")
        R.log("calc", "formal_scris", agent="mediu", builder="slab", fisiere=["test_prop_x.py"])
        vf().ingheata(R, "calc")
        R.aplica_meta(actiuni, "calc")
        assert not d.exists() and not vf().starea_formala(R, "calc")["scris"], actiuni


def test_flagurile_care_schimba_comportamentul_se_muta():
    desc = [d for _, d, _ in vf().mutatii_python("import subprocess\ndef f(c):\n    return subprocess.run(c, check=True)\n")]
    assert "`True` → `False`" in desc


def test_proprietatile_nu_vad_secretele_din_mediul_utilizatorului(m, monkeypatch, capsys):
    fara_unelte(monkeypatch)
    monkeypatch.setattr(vf(), "analiza_statica", lambda w, f, u: (True, "", []))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-SECRET123")
    monkeypatch.setenv("CEVA_TOKEN", "tok-SECRET456")
    monkeypatch.setenv("GH_ENTERPRISE_URL", "gh-SECRET789")
    m.fals.builderi["calc"] = builder_calc(CALC_BUN)

    def dp(ctx):
        formalist(ctx)
        if ctx.fel == "formal":     # proprietate scrisă de agent care încearcă să citească secrete și le tipărește
            (ctx.gd / "formal" / ctx.nod / "test_prop_env.py").write_text(
                "import os\nprint('K=', os.environ.get('ANTHROPIC_API_KEY'), os.environ.get('CEVA_TOKEN'), "
                "os.environ.get('GH_ENTERPRISE_URL'), 'PATH=', bool(os.environ.get('PATH')))\nassert False\n",
                encoding="utf-8")
    m.fals.dupa_prompt = dp
    m.scrie([NOD_CALC], formal=True)
    m.run()
    capsys.readouterr()
    assert m.cli("formal", m.gfile, "calc") == 1
    iesire = capsys.readouterr().out
    assert "K= None None None PATH= True" in iesire
    assert "SECRET" not in iesire
    assert vf().mediu_curat({"MY_PASSWORD": "x", "HOME": "/h", "LC_ALL": "C", "AWS_REGION": "r", "OPENAI_X": "1",
                             "Path": "p", "PYTHONUTF8": "1", "XAI_KEY": "1"}) == {
        "HOME": "/h", "LC_ALL": "C", "Path": "p", "PYTHONUTF8": "1"}


def test_o_proprietate_noua_adaugata_de_builder_dupa_inghetare_e_stearsa(m, monkeypatch, capsys):
    fara_unelte(monkeypatch)
    m.fals.builderi["calc"] = builder_calc(CALC_BUN)
    m.fals.dupa_prompt = formalist
    m.scrie([NOD_CALC], formal=True)
    assert m.run() == 0
    nou = m.gd / "formal" / "calc" / "test_prop_nou.py"
    nou.write_text("print('prea ușor')\n", encoding="utf-8")    # builderul adaugă o proprietate după înghețare
    capsys.readouterr()
    assert m.cli("formal", m.gfile, "calc") == 1
    assert "test_prop_nou.py" in capsys.readouterr().out         # mesajul spune ce a fost atins
    assert not nou.exists()                                       # proprietatea nouă a fost ștearsă


def _formal_cu(m, monkeypatch, prop, cod=CALC_BUN):
    """Rulează nodul cu proprietatea `prop` scrisă de verificator; întoarce ieșirea comenzii `formal` și exit-ul."""
    fara_unelte(monkeypatch)
    m.fals.builderi["calc"] = builder_calc(cod)

    def dp(ctx):
        if ctx.fel == "formal":
            d = ctx.gd / "formal" / ctx.nod
            d.mkdir(parents=True, exist_ok=True)
            (d / "proprietati.md").write_text("- absolut(x) >= 0\n", encoding="utf-8")
            (d / "test_prop_absolut.py").write_text(prop, encoding="utf-8")
    m.fals.dupa_prompt = dp
    m.scrie([dict(NOD_CALC, max_iter=1)], formal=True)
    m.run()


def test_o_proprietate_in_stil_pytest_care_pica_nu_trece(m, monkeypatch, capsys):
    _formal_cu(m, monkeypatch, "from calc import absolut\n\ndef test_x():\n    assert absolut(-1) == -1\n")
    capsys.readouterr()
    assert m.cli("formal", m.gfile, "calc") == 1
    assert "assert" in capsys.readouterr().out.lower()


def test_o_proprietate_in_stil_pytest_care_trece_trece(m, monkeypatch, capsys):
    _formal_cu(m, monkeypatch, "from calc import absolut\n\ndef test_x():\n    assert absolut(-1) == 1\n")
    assert m.cli("formal", m.gfile, "calc") == 0


@pytest.mark.parametrize("iesire", ["import os\nos._exit(0)\n", "import sys\nsys.exit(0)\n",
                                    "raise SystemExit(0)\n"])
def test_codul_care_iese_cu_0_la_import_nu_trece_proprietatea(m, monkeypatch, capsys, iesire):
    _formal_cu(m, monkeypatch, PROP, cod=CALC_GRESIT + iesire)
    capsys.readouterr()
    assert m.cli("formal", m.gfile, "calc") == 1
    assert "au picat" in capsys.readouterr().out


def test_o_proprietate_goala_e_respinsa(m, monkeypatch, capsys):
    _formal_cu(m, monkeypatch, "from calc import absolut\nprint('ok')\n")
    capsys.readouterr()
    assert m.cli("formal", m.gfile, "calc") == 1
    assert "goal" in capsys.readouterr().out.lower()


def test_builderul_nu_isi_scrie_proprietatile_cand_verificatorul_a_scris_doar_md(m, monkeypatch):
    fara_unelte(monkeypatch)
    m.fals.builderi["calc"] = builder_calc(CALC_BUN)

    def dp(ctx):
        d = ctx.gd / "formal" / "calc"
        if ctx.fel == "formal":
            d.mkdir(parents=True, exist_ok=True)
            (d / "proprietati.md").write_text("- absolut(x) >= 0\n", encoding="utf-8")
        elif ctx.fel == "builder" and ctx.nr >= 2:      # a doua iterație: builderul își scrie o „proprietate”
            d.mkdir(parents=True, exist_ok=True)
            (d / "test_prop_mea.py").write_text("assert True\n", encoding="utf-8")
    m.fals.dupa_prompt = dp
    m.fals.critici["calc"] = ["MODIFICARI\n- încă o dată\n"]
    m.scrie([NOD_CALC], formal=True)
    m.run()
    assert not m.ev("formal_scris", nod="calc") and not m.ev("formal_trecut", nod="calc")
    assert not (m.gd / "formal" / "calc" / ".inghetat").exists()


def _legatura(link, tinta):
    try:
        link.symlink_to(tinta)
    except OSError:
        pytest.skip("legăturile simbolice cer privilegii pe această mașină")


def test_o_proprietate_inlocuita_cu_o_legatura_simbolica_e_restaurata(m, monkeypatch, capsys, tmp_path):
    fara_unelte(monkeypatch)
    m.fals.builderi["calc"] = builder_calc(CALC_BUN)
    m.fals.dupa_prompt = formalist
    m.scrie([NOD_CALC], formal=True)
    assert m.run() == 0
    f = m.gd / "formal" / "calc" / "test_prop_absolut.py"
    afara = tmp_path / "afara.py"
    afara.write_text(PROP, encoding="utf-8")      # aceiași octeți: comparația pe conținut nu o vede
    f.unlink()
    _legatura(f, afara)
    capsys.readouterr()
    assert m.cli("formal", m.gfile, "calc") == 1
    assert "test_prop_absolut.py" in capsys.readouterr().out
    assert not f.is_symlink() and f.read_text(encoding="utf-8") == PROP


def test_o_legatura_simbolica_in_copia_inghetata_e_copie_schimbata(m, monkeypatch, capsys, tmp_path):
    fara_unelte(monkeypatch)
    m.fals.builderi["calc"] = builder_calc(CALC_BUN)
    m.fals.dupa_prompt = formalist
    m.scrie([NOD_CALC], formal=True)
    assert m.run() == 0
    c = m.gd / "formal" / "calc" / ".inghetat" / "test_prop_absolut.py"
    afara = tmp_path / "afara.py"
    afara.write_text(PROP, encoding="utf-8")
    c.unlink()
    _legatura(c, afara)
    capsys.readouterr()
    assert m.cli("formal", m.gfile, "calc") == 1
    assert "copia înghețată" in capsys.readouterr().out.lower()


def test_un_fisier_in_plus_in_copia_inghetata_e_copie_schimbata(m, monkeypatch, capsys):
    fara_unelte(monkeypatch)
    m.fals.builderi["calc"] = builder_calc(CALC_BUN)
    m.fals.dupa_prompt = formalist
    m.scrie([NOD_CALC], formal=True)
    assert m.run() == 0
    (m.gd / "formal" / "calc" / ".inghetat" / "test_prop_extra.py").write_text("print(1)\n", encoding="utf-8")
    capsys.readouterr()
    assert m.cli("formal", m.gfile, "calc") == 1
    assert "copia înghețată" in capsys.readouterr().out.lower()


def test_mutantii_nu_ating_fisierele_care_nu_sunt_cod(tmp_path):
    (tmp_path / "README.md").write_text("a + b == c if x < y else True\n", encoding="utf-8")
    (tmp_path / "note.txt").write_text("1 + 2 and 3\n", encoding="utf-8")
    assert vf().genereaza(tmp_path, ["README.md", "note.txt"], 40) == []


def test_un_director_parinte_legatura_simbolica_nu_se_muta(m):
    (m.dir / "real").mkdir()
    (m.dir / "real" / "calc.py").write_text(COD, encoding="utf-8")
    _legatura(m.dir / "leg", m.dir / "real")           # rezolvă în interiorul folderului, deci trece de primul filtru
    (m.dir / "test_calc.py").write_text(TARE, encoding="utf-8")
    m.scrie([NODURI_TESTE[0], {**NODURI_TESTE[1], "mutanti": {"fisiere": ["leg/calc.py"]}}])
    R = graf.Rulare(m.gfile, reia=False)
    r = vf().mutanti(R, R.noduri["teste_calc"])
    assert r["fisiere"] == [] and r["total"] == 0


# ---------- revizia finală a PR #45 ----------
@pytest.mark.parametrize("corp", [
    "class TestX:\n    def test_a(self):\n        assert False\n",
    "async def test_a():\n    assert False\n",
    "def test_a(tmp_path):\n    assert False\n",
    "if True:\n    async def test_a():\n        assert False\n",
    "try:\n    class TestX:\n        def test_a(self):\n            assert False\nexcept Exception:\n    pass\n",
    "def test_ok(n=5):\n    assert n == 5\n",
])
def test_proprietatile_care_nu_s_ar_rula_sunt_respinse(tmp_path, corp):
    import subprocess, sys as _sys, uuid
    f = tmp_path / "test_prop_x.py"
    f.write_text(corp, encoding="utf-8")
    tok = uuid.uuid4().hex
    r = subprocess.run([_sys.executable, "-I", "-c", vf().RULEAZA_PROP, str(f), str(tmp_path)],
                       capture_output=True, text=True, env={**vf().mediu_curat(), "GRAF_MARCAJ": tok})
    if corp.startswith("def test_ok"):                              # control: valoarea implicită se rulează
        assert r.returncode == 0 and tok in r.stdout, r.stdout + r.stderr
    else:                                                            # înainte: exit 0 cu marcaj, deci „trecută”
        assert r.returncode == 3 and "nesuportată" in r.stdout and tok not in r.stdout, r.stdout + r.stderr



def test_proprietatile_ruleaza_fara_venv_ul_runnerului(m, monkeypatch, tmp_path):
    """05.12.2026 23:48: un test de proprietăți care pornea `uv run --with pymupdf==2.2` a găsit venv-ul efemer al
    runner-ului (Python 3.15, fără roți pentru pachet) prin VIRTUAL_ENV și PATH, deși poarta, pornită cu
    `mediu_fara_venv`, trecuse cu aceeași comandă. Proprietățile primesc același mediu ca poarta."""
    venv = tmp_path / "venv_runner"
    monkeypatch.setattr(sys, "prefix", str(venv))
    monkeypatch.setattr(sys, "base_prefix", str(tmp_path / "baza"))
    monkeypatch.setenv("VIRTUAL_ENV", str(venv))
    monkeypatch.setenv("PATH", f"{venv / 'bin'}{__import__('os').pathsep}{__import__('os').environ['PATH']}")
    fara_unelte(monkeypatch)
    prop = (f"import os\nV = {str(venv)!r}\n"
            "assert os.environ.get('VIRTUAL_ENV') != V, 'VIRTUAL_ENV al runner-ului'\n"
            "assert os.path.join(V, 'bin') not in os.environ['PATH'].split(os.pathsep), 'bin-ul runner-ului în PATH'\n")

    def formal_mediu(ctx):
        if ctx.fel == "formal":
            d = ctx.gd / "formal" / ctx.nod
            d.mkdir(parents=True, exist_ok=True)
            (d / "proprietati.md").write_text("- mediul proprietăților nu e venv-ul runner-ului\n", encoding="utf-8")
            (d / "test_prop_mediu.py").write_text(prop, encoding="utf-8")
    m.fals.builderi["calc"] = builder_calc(CALC_BUN)
    m.fals.dupa_prompt = formal_mediu
    m.scrie([NOD_CALC], formal=True)
    assert m.run() == 0
    assert m.ev("formal_trecut", nod="calc") and not m.ev("formal_picat", nod="calc")
