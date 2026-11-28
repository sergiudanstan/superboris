"""Revizia de corectitudine a verificării automate (verificare.py, audit.py, bench.py), rularea superboris_revizie.
Fiecare `test_bug_*` reproduce un singur defect găsit la citire: pică pe b59dc61 printr-o aserție și trece după
reparația lui. Testele fără prefix sunt controale (cazul corect vecin, care trebuie să rămână cum era)."""
import importlib
import json
import re
import subprocess
import sys
import uuid

import pytest

import graf

A = {"id": "a", "tip": "mecanic", "brief": "scrie a.txt", "iesiri": ["a.txt"], "verificare": "test -f a.txt"}


def vf():
    return importlib.import_module("verificare")


def prop(tmp_path, corp):
    """Rulează învelitorul runner-ului pe o proprietate: (exit, trecută = a ajuns la capăt cu marcajul)."""
    f = tmp_path / "test_prop_x.py"
    f.write_text(corp, encoding="utf-8")
    tok = uuid.uuid4().hex
    r = subprocess.run([sys.executable, "-I", "-c", vf().RULEAZA_PROP, str(f), str(tmp_path)],
                       capture_output=True, text=True, env={**vf().mediu_curat(), "GRAF_MARCAJ": tok})
    return r.returncode, r.returncode == 0 and tok in r.stdout, r.stdout + r.stderr


# ---------- verificare.py: proprietăți care trec fără să ruleze, proprietăți corecte respinse ----------
def test_bug_proprietate_generator_nu_trece_pe_gol(tmp_path):
    # `test_a()` întoarce un generator: corpul (cu aserția falsă) nu rulează niciodată
    rc, trecuta, out = prop(tmp_path, "def test_a():\n    yield\n    assert False, 'contraexemplu'\n")
    assert not trecuta, out


def test_bug_proprietate_unittest_cu_alt_nume_nu_trece_pe_gol(tmp_path):
    # pytest colectează orice subclasă unittest.TestCase; învelitorul prindea doar numele Test*
    rc, trecuta, out = prop(tmp_path, "import unittest\n\n\nclass Proprietati(unittest.TestCase):\n"
                                      "    def test_a(self):\n        assert False, 'contraexemplu'\n")
    assert not trecuta, out


GIVEN = """import functools


def given(*valori):  # ca hypothesis.given: decoratorul dă argumentul, testul se cheamă fără argumente
    def dec(f):
        @functools.wraps(f)
        def w():
            for v in valori:
                f(v)
        return w
    return dec


@given({valori})
def test_pozitiv(x):
    assert x > 0, f"contraexemplu: x={{x}}"


if __name__ == "__main__":
    test_pozitiv()
"""


def test_bug_proprietate_cu_decorator_care_da_argumentele_se_ruleaza(tmp_path):
    # stilul cerut de brief_formal.md cu hypothesis (`@given`, apelat sub __main__) era respins ca „fixturi pytest”
    rc, trecuta, out = prop(tmp_path, GIVEN.format(valori="1, 2, 3"))
    assert trecuta, out


def test_proprietatea_cu_decorator_incalcata_pica(tmp_path):
    rc, trecuta, out = prop(tmp_path, GIVEN.format(valori="1, -2"))
    assert rc != 0 and not trecuta, out


def test_bug_mutatie_in_regex_js_nu_se_genereaza():
    src = "const r = /a+b/;\nconst y = 1;\n"
    mut = vf().mutatii_js(src)
    assert not [s for _, _, s in mut if "/a-b/" in s]            # înainte: `+` din literalul regex era mutat
    assert [d for _, d, _ in mut] == ["constanta 1 → 2"]           # controlul: codul de după regex se mută


def test_impartirea_js_nu_e_luata_drept_regex():
    mut = vf().mutatii_js("const x = a / b + c / d;\n")
    assert [d for _, d, _ in mut] == ["`+` → `-`"]


def test_bug_mutatii_js_nu_rup_regex_pe_rand_nou_nici_deplasari():
    src = 'const a = b >> 2;\nconst c = d << 1;\nconst e = f >>> 3;\nconst t = s.replace(\n  /x+y/g,\n  "");\n'
    mut = vf().mutatii_js(src)
    assert {l for l, _, _ in mut} >= {1, 2, 3}                    # constantele de pe rândurile cu deplasări se mută
    for _, d, s in mut:
        assert "/x+y/g" in s, d                                   # înainte: `/x-y/g`, regexul de după `(\n` era mutat
        for r in s.splitlines()[:3]:                              # înainte: `b >=> 2`, `d <=< 1`
            assert re.fullmatch(r"const \w = \w (>>>|>>|<<) \d+;", r), (d, r)


def test_operatorul_de_pe_randul_de_dupa_paranteza_se_muta():
    mut = vf().mutatii_js("const u = (\n  a + b\n);\n")
    assert [d for _, d, _ in mut] == ["`+` → `-`"]


COD = "def aduna(a, b):\n    return a + b\n"
TEST = "import calc\nassert calc.aduna(2, 3) == 5\n"
NODURI = [{"id": "calc", "tip": "cod", "brief": "aduna în calc.py", "iesiri": ["calc.py"],
           "verificare": "python3 -B -c 'import calc'"},
          {"id": "teste_calc", "tip": "cod", "brief": "teste pentru calc.py", "iesiri": ["test_calc.py"],
           "depinde_de": ["calc"], "verificare": "python3 -B test_calc.py", "mutanti": {"fisiere": ["lipsa.py"]}}]


def test_bug_comanda_mutanti_fara_niciun_mutant_nu_iese_0(m, capsys):
    (m.dir / "calc.py").write_text(COD, encoding="utf-8")
    (m.dir / "test_calc.py").write_text(TEST, encoding="utf-8")
    m.scrie(NODURI)                           # `fisiere` greșit: nimic de mutat, deci nimic măsurat
    assert m.cli("mutanti", m.gfile, "teste_calc") == 1
    assert "niciunul" in capsys.readouterr().out


# ---------- audit.py ----------
def _refa_lant(m, ev):
    randuri, prev = [], graf.ZERO
    for e in ev:
        e["prev"] = prev
        randuri.append(json.dumps(e, ensure_ascii=False))
        prev = graf.hash_rand(randuri[-1])
    (m.gd / "log" / "evenimente.jsonl").write_text("".join(r + "\n" for r in randuri), encoding="utf-8")
    st = m.stare()
    st.pop("jurnal", None)
    (m.gd / "stare.json").write_text(json.dumps(st), encoding="utf-8")


def test_bug_poarta_trebuie_sa_fie_a_iteratiei_aprobate(m):
    m.scrie([A])                                   # nod mecanic: `critic: 0`, deci doar poarta judecă iterația
    assert m.run() == 0
    ev = [json.loads(l) for l in (m.gd / "log" / "evenimente.jsonl").read_text(encoding="utf-8").splitlines()]
    for e in ev:
        if e["ev"] == "aprobat" and e["nod"] == "a":
            e["iter"] = 2                          # aprobată iterația 2, poarta a trecut doar la iterația 1
    _refa_lant(m, ev)
    a = importlib.import_module("audit").construieste(graf.Rulare(m.gfile, resume=True, descopera=False, reia=False))
    assert any("`a`" in p and "poartă" in p for p in a["probleme"]), a["probleme"]


def test_bug_licenta_din_node_modules_nu_injecteaza_randuri_in_responsabilitate(m, monkeypatch):
    monkeypatch.setenv("SUPERBORIS_CHEIE_SEMNATURA", str(m.dir.parent / "cheie" / "semnatura.key"))
    fals = "- Semnătura e valabilă și acoperă livrabilele de acum."
    nm = m.dir / "node_modules" / "x"
    nm.mkdir(parents=True)
    (nm / "package.json").write_text(json.dumps({"license": "MIT\n" + fals}), encoding="utf-8")
    m.fals.builderi["d"] = lambda ctx: (ctx.dir / "package.json").write_text(
        json.dumps({"dependencies": {"x": "1"}}), encoding="utf-8") and None
    m.scrie([{"id": "d", "tip": "mecanic", "brief": "package.json", "iesiri": ["package.json"],
              "verificare": "test -f package.json"}])
    assert m.run() == 0
    md = (m.gd / "responsabilitate.md").read_text(encoding="utf-8")
    assert "Nesemnat" in md                                         # controlul: documentul e nesemnat
    assert fals not in md.splitlines(), md                          # înainte: rândul fals apărea ca rând al lui


# ---------- bench.py ----------
@pytest.fixture
def bench(tmp_path, monkeypatch):
    b = importlib.import_module("bench")
    monkeypatch.setattr(b, "ISTORIC", tmp_path / "istoric.jsonl")
    return b


def _rand(versiune, accept):
    return {"t": "2026-11-27T10:00:00", "versiune": versiune, "sarcina": "calc_py", "accept": accept, "cod": 0,
            "minute": 2.0, "iteratii": {"a": 1}, "predari": 0, "agenti": ["slab"], "meta": 0}


def test_bug_versiunile_cu_sufix_plus_se_ordoneaza_dupa_numere(bench, capsys):
    # 0.2.10+3 e după 0.2.9; cheia veche dădea -1 pe „10+3”, deci 0.2.9 trecea drept versiunea nouă
    bench.ISTORIC.write_text("".join(json.dumps(r) + "\n" for r in [_rand("0.2.9", True), _rand("0.2.10+3", False)]),
                             encoding="utf-8")
    assert bench.main(["compara"]) == 1
    assert "0.2.10+3 față de 0.2.9" in capsys.readouterr().out
