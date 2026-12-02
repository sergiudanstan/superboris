"""Variabilele shell în garda dispecerului (0.6.9): `Mediu`, `expandeaza` și legarea lor în `tinte_bash`
(atribuiri, `export`, bucla `for`), black-box prin `decide`."""
import importlib.util
import json
import os
import sys
import time
from pathlib import Path

import pytest

RADACINA = Path(__file__).resolve().parent.parent / "superboris"
HOOK = RADACINA / "garda_dispecer.py"
spec = importlib.util.spec_from_file_location("garda_dispecer_var", HOOK)
garda = importlib.util.module_from_spec(spec)
spec.loader.exec_module(garda)
variabile = sys.modules["garda.variabile"]
Mediu, expandeaza = variabile.Mediu, variabile.expandeaza


@pytest.fixture(autouse=True)
def _sesiune(monkeypatch):
    monkeypatch.delenv("INVATARE_OPRIT", raising=False)
    monkeypatch.delenv("SUPERBORIS_DISPECER_LIBER", raising=False)


def rulare(tmp_path):
    sd = tmp_path / "rul" / "_graf"
    sd.mkdir(parents=True)
    (sd / "stare.json").write_text(json.dumps({"noduri": {"n": {"status": "ruleaza"}}, "final": None}))
    (tmp_path / "rul" / "src").mkdir()
    return tmp_path / "rul"


def refuzat(tmp_path, cmd):
    r = rulare(tmp_path)
    return garda.decide({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(r)}) is not None


# --- expandeaza, unitar ---

def M(**v):
    return Mediu(v)


@pytest.mark.parametrize("cuvant,mediu,asteptat", [
    ("$F", M(F="src/a"), ["src/a"]),
    ("${F}", M(F="src/a"), ["src/a"]),
    ("$D/out.txt", M(D="/tmp"), ["/tmp/out.txt"]),
    ("${D}x/$E", M(D="a", E="b"), ["ax/b"]),
    ("$NECUNOSCUT", M(), ["$NECUNOSCUT"]),
    ("${NECUNOSCUT}/x", M(), ["${NECUNOSCUT}/x"]),
    ("fara/variabile", M(), ["fara/variabile"]),
    ("${X:-def}", M(), ["def"]),
    ("${X:-def}", M(X=""), ["def"]),
    ("${X:-def}", M(X="v"), ["v"]),
    ("${X:-$Y/z}", M(Y="q"), ["q/z"]),
    ("${F%.py}", M(F="src/a.py"), ["src/a"]),
    ("${F%.*}", M(F="a.b.c"), ["a.b"]),
    ("${F%%.*}", M(F="a.b.c"), ["a"]),
    ("${F#src/}", M(F="src/a"), ["a"]),
    ("${F#*/}", M(F="a/b/c"), ["b/c"]),
    ("${F##*/}", M(F="a/b/c"), ["c"]),
    ("${F%.py}.bak", M(F="a.py"), ["a.bak"]),
    ("${F%.txt}", M(F="a.py"), ["a.py"]),
    ("${!X}", M(X="a"), ["${!X}"]),
    ("$", M(), ["$"]),
    ("$$", M(), ["$$"]),
])
def test_expandeaza(cuvant, mediu, asteptat):
    assert expandeaza(cuvant, mediu) == asteptat


def test_tilda(monkeypatch):
    monkeypatch.setenv("HOME", "/h/u")
    assert expandeaza("~", M()) == ["/h/u"]
    assert expandeaza("~/x", M()) == ["/h/u/x"]
    assert expandeaza("a~/x", M()) == ["a~/x"]
    assert expandeaza("~altul/x", M()) == ["~altul/x"]


def test_home_pwd_tmpdir(monkeypatch):
    monkeypatch.setenv("HOME", "/h/u")
    monkeypatch.setenv("TMPDIR", "/t/")
    monkeypatch.setenv("PWD", "/p")
    assert expandeaza("$HOME/x", M()) == ["/h/u/x"]
    assert expandeaza("${TMPDIR}x", M()) == ["/t/x"]
    assert expandeaza("$PWD/x", M()) == ["/p/x"]
    assert expandeaza("$PWD/x", Mediu(cwd="/c")) == ["/c/x"]
    assert expandeaza("$HOME", M(HOME="/alt")) == ["/alt"]   # atribuirea bate mediul procesului


def test_bucla_toate_valorile():
    m = Mediu()
    m.leaga_bucla("f", ["a", "b", "c"])
    assert expandeaza("$f", m) == ["a", "b", "c"]
    assert expandeaza("d/$f.txt", m) == ["d/a.txt", "d/b.txt", "d/c.txt"]
    assert expandeaza("${f%.py}", m) == ["a", "b", "c"]
    m.leaga_bucla("g", ["1", "2"])
    assert expandeaza("$f$g", m) == ["a1", "a2", "b1", "b2", "c1", "c2"]


def test_bucla_glob_ca_atare():
    m = Mediu()
    m.leaga_bucla("f", ["*.py"])
    assert expandeaza("$f", m) == ["*.py"]


def test_atribuie_expandeaza_valoarea(monkeypatch):
    monkeypatch.setenv("HOME", "/h/u")
    m = Mediu()
    m.atribuie("D", "~/x")
    m.atribuie("E", "$D/y")
    m.atribuie("U", "$NECUNOSC/z")
    assert (m.variabile["D"], m.variabile["E"], m.variabile["U"]) == ("/h/u/x", "/h/u/x/y", "$NECUNOSC/z")
    m.leaga_bucla("f", ["a", "b"])
    m.atribuie("g", "$f")
    assert expandeaza("$g", m) == ["a", "b"]
    m.atribuie("f", "z")   # o atribuire noua scoate variabila din bucla
    assert expandeaza("$f", m) == ["z"]


def test_copia_nu_se_scurge():
    m = M(A="1")
    c = m.copie()
    c.atribuie("A", "2")
    c.leaga_bucla("b", ["x", "y"])
    assert expandeaza("$A$b", m) == ["1$b"]


def test_plafon_expansiuni():
    m = Mediu()
    for n in "abcd":
        m.leaga_bucla(n, [str(i) for i in range(10)])
    r = expandeaza("$a$b$c$d", m)
    assert 1 <= len(r) <= variabile.MAXIM


def test_rapid_pe_cuvant_patologic():
    t = time.perf_counter()
    expandeaza("$" * 50000 + "${" * 20000 + "x", M())
    expandeaza("$A" * 20000, M(A="v"))
    assert time.perf_counter() - t < 2


# --- black-box prin decide ---

REFUZ = {
    "atribuire_apoi_touch": "F=src/a; touch $F",
    "atribuire_si": "F=src/a && touch $F",
    "atribuire_acolade": "F=src/a; touch ${F}",
    "atribuire_redirect": "F=src/a; echo x > $F",
    "export_cp": "export D=src && cp /tmp/a $D/b",
    "export_apoi_newline": "export D=src\ncp /tmp/a $D/b",
    "declare_x": "declare -x D=src; touch $D/f",
    "local_readonly": "readonly D=src; rm $D/f",
    "concatenare": "D=src; touch $D/out.txt",
    "sufix_taiat": "F=src/a.py; touch ${F%.py}.bak",
    "implicit": "D=src; touch ${E:-$D}/f",
    "inlantuit": "A=src; B=$A/sub; touch $B/f",
    "for_rm": "for f in src/a src/b; do rm $f; done",
    "for_o_valoare_rea": "for f in /tmp/a src/b; do touch $f; done",
    "for_concatenat": "for f in a b; do touch src/$f.txt; done",
    "for_pe_linii": "for f in a b\ndo\ntouch src/$f\ndone",
    "for_subshell": "(F=src/a; touch $F)",
    "for_bash_c": "F=src/a; bash -c \"touch $F\"",
}


@pytest.mark.parametrize("cmd", REFUZ.values(), ids=REFUZ.keys())
def test_refuz(tmp_path, cmd):
    assert refuzat(tmp_path, cmd), cmd


PERMIS = {
    "tmp": "D=/tmp; touch $D/x",
    "necunoscuta": "echo $UNDEF > /tmp/x",
    "export_in_afara": "export D=/tmp/x && cp /tmp/a $D/b",
    "for_in_afara": "for f in /tmp/a /tmp/b; do rm $f; done",
    "for_citeste_src": "for f in src/a src/b; do cat $f > /tmp/out; done",
    "for_glob_citit": "for f in *.py; do echo $f; done",
    "citeste": "F=src/a; cat $F > /tmp/x",
    "atribuire_suprascrisa": "F=src/a; F=/tmp/z; touch $F",
    "export_fara_valoare": "export D; touch /tmp/x",
    "git": "D=src; git status",
}


@pytest.mark.parametrize("cmd", PERMIS.values(), ids=PERMIS.keys())
def test_permis(tmp_path, cmd):
    assert not refuzat(tmp_path, cmd), cmd


def test_tinte_exacte(tmp_path):
    t = garda.tinte_bash("for f in x y; do touch d/$f; done", "/w")
    assert sorted(t) == ["/w/d/x", "/w/d/y"]
    assert garda.tinte_bash("export D=/q && cp /tmp/a $D/b", "/w") == ["/q/b"]
    assert garda.tinte_bash("F=a; touch $F", "/w") == ["/w/a"]
