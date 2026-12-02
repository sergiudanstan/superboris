"""Propagarea constantelor în codul inline (`garda/propagare.py`): `constante` și `valoare`, apoi black-box prin `decide`.
Cazurile `decide` cu variabile compuse cer legarea `valoare` în `cod.py` (`_Ctx.tinta`); fără ea sunt sărite."""
import importlib.util
import json
import time
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parent.parent / "superboris" / "garda_dispecer.py"
spec = importlib.util.spec_from_file_location("garda_dispecer_prop", HOOK)
garda = importlib.util.module_from_spec(spec)
spec.loader.exec_module(garda)

import sys

cod_mod = sys.modules["garda.cod"]
propagare = sys.modules["garda.propagare"]
constante = propagare.constante
valoare = getattr(propagare, "valoare", lambda *a: None)
SEP = getattr(propagare, "SEP", "\x00")
LEGAT = hasattr(cod_mod, "valoare_la")
legat = pytest.mark.skipif(not LEGAT, reason="legarea `valoare` în cod.py (tinte_cod) e a integratorului")


# (familie, cod, constante așteptate — doar cele verificate)
CAZURI = [
    ("python", "p = 'src/a.py'", {"p": "src/a.py"}),
    ("python", 'p = "src/a.py"', {"p": "src/a.py"}),
    ("python", "p = Path('a') / 'b'", {"p": "a/b"}),
    ("python", "p = pathlib.Path('/t', 'b') / 'c'", {"p": "/t/b/c"}),
    ("python", "p = os.path.join('a', 'b')", {"p": "a/b"}),
    ("python", "p = os.path.join('a', '/abs', 'b')", {"p": "/abs/b"}),
    ("python", "d = 'src'\np = f'{d}/x'", {"p": "src/x", "d": "src"}),
    ("python", "d = 'src'\np = d + '/x'", {"p": "src/x"}),
    ("python", "d = 'src'\np = '%s/x' % d", {"p": "src/x"}),
    ("python", "d = 'src'\np = '{}/x'.format(d)", {"p": "src/x"}),
    ("python", "d = Path('src')\np = d.joinpath('a', 'b')", {"p": "src/a/b"}),
    ("python", "p = Path('src/a').parent / 'z'", {"p": "src/z"}),
    ("python", "p = 'a'\np += '/b'", {"p": "a/b"}),
    ("python", "a, b = 'x', 'y'", {"a": "x", "b": "y"}),
    ("python", "p: str = 's/a'", {"p": "s/a"}),
    ("python", "p = 'a' if c else '/tmp/b'", {"p": "a" + SEP + "/tmp/b"}),
    ("python", "p = 'a'\nif c:\n    p = 'b'", {"p": "a" + SEP + "b"}),
    ("python", "try:\n    p = 'a'\nexcept E:\n    p = 'b'", {"p": "a" + SEP + "b"}),
    ("python", "for i in x:\n    p = 'a'", {"p": "a"}),
    ("python", "def f():\n    p = 'a'", {}),                       # locală funcției: nu se vede la sfârșit
    ("python", "p = 'é'\nq = 'ab' + p", {"q": "abé"}),
    # necunoscute: lipsesc
    ("python", "p = input()", {}),
    ("python", "p = sys.argv[1]", {}),
    ("python", "d = sys.argv[1]\np = d + '/x'", {}),
    ("python", "p = 'a'\np = foo()", {}),
    ("python", "p = 'a'\nif c:\n    p = foo()", {}),
    ("python", "p = 'a'\nfor p in xs:\n    pass", {}),
    ("python", "with open('f') as p:\n    pass", {}),
    ("python", "p = f'{x}/a'", {}),
    ("python", "p = 1", {}),
    ("python", "def :", {}),
    # node
    ("node", "const p = 'src/a'", {"p": "src/a"}),
    ("node", "let p = \"src/a\"", {"p": "src/a"}),
    ("node", "var p = path.join('a', 'b')", {"p": "a/b"}),
    ("node", "const d = 'src'; const p = `${d}/x`", {"p": "src/x"}),
    ("node", "const d = 'src', p = d + '/x'", {"p": "src/x"}),
    ("node", "p = 'a'; p += '/b'", {"p": "a/b"}),
    ("node", "const p = c ? 'a' : '/tmp/b'", {"p": "a" + SEP + "/tmp/b"}),
    ("node", "const p = process.argv[2] || 'src/a'", {}),
    ("node", "const p = process.argv[2]", {}),
    ("node", "const p = `${x}/a`", {}),
    ("node", "let p = 'a'; if (c) { p = 'b' }", {"p": "a" + SEP + "b"}),
    ("node", "const p = 'a' +\n  '/b'", {"p": "a/b"}),
    ("node", "const o = {a: 'x'}; o.p = 'y'", {}),
    # ruby
    ("ruby", "p = 'src/a'", {"p": "src/a"}),
    ("ruby", "p = File.join('a', 'b')", {"p": "a/b"}),
    ("ruby", "d = 'src'\np = \"#{d}/x\"", {"p": "src/x"}),
    ("ruby", "p = 'a'\np = 'b' if c", {"p": "a" + SEP + "b"}),
    ("ruby", "@p = 'src/a'", {"p": "src/a"}),
    ("ruby", "p = ARGV[0]", {}),
    # perl
    ("perl", "my $p = 'src/a';", {"p": "src/a"}),
    ("perl", "my $d = '/t'; my $p = \"$d/x\";", {"p": "/t/x"}),
    ("perl", "my $d = '/t'; my $p = \"${d}/x\";", {"p": "/t/x"}),
    ("perl", "my $d = '/t'; my $p = $d . '/x';", {"p": "/t/x"}),
    ("perl", "my $p = shift;", {}),
    ("perl", "my $p = \"$ARGV[0]/x\";", {}),
]


@pytest.mark.parametrize("fam,cod,asteptat", CAZURI)
def test_constante(fam, cod, asteptat):
    r = constante(cod, fam, len(cod))       # starea la sfârșitul codului
    for k, v in asteptat.items():
        assert set(r.get(k, "?").split(SEP)) == set(v.split(SEP)), (cod, r)
    if not asteptat:
        assert r == {}, (cod, r)


def S(r):
    return set(r.split(SEP))


def test_fara_pozitie_toate_valorile():
    assert S(constante("p = 'a'\np += '/b'", "python")["p"]) == {"a", "a/b"}
    assert S(constante("let p = 'a'; p = 'b'", "node")["p"]) == {"a", "b"}


def test_constante_la_pozitie():
    cod = "p = 'src/a'\nx = open(p)\np = '/tmp/b'\nopen(p, 'w')"
    assert S(constante(cod, "python")["p"]) == {"src/a", "/tmp/b"}            # fără poziție: toate valorile
    assert constante(cod, "python", cod.index("p)"))["p"] == "src/a"             # prima folosire
    assert constante(cod, "python", cod.index("p, 'w'"))["p"] == "/tmp/b"        # reatribuirea înlocuiește
    ram = "p = 'a'\nif c:\n    p = 'b'\nopen(p)"
    assert S(constante(ram, "python", ram.index("p)"))["p"]) == {"a", "b"}      # ramura nu înlocuiește
    ram = "p = 'a'\nif c:\n    p = 'b'\nelse:\n    open(p)"
    assert constante(ram, "python", ram.index("p)"))["p"] == "a"                  # alt braț: nu vede ramura soră
    bucla = "p = 'a'\nfor i in x:\n    open(p)\n    p = 'b'"
    assert S(constante(bucla, "python", bucla.index("p)"))["p"]) == {"a", "b"}  # iterația următoare
    fn = "def f():\n    p = 'a'\n    open(p)"
    assert constante(fn, "python", fn.index("p)"))["p"] == "a"
    nod = "let p = 'src/a'; read(p); p = '/tmp/b'; write(p)"
    assert constante(nod, "node", nod.index("p)"))["p"] == "src/a"
    assert constante(nod, "node", nod.rindex("p)"))["p"] == "/tmp/b"
    nod = "let p = 'a'; if (c) { p = 'b' } write(p)"
    assert S(constante(nod, "node", nod.rindex("p)"))["p"]) == {"a", "b"}


def test_valoare():
    c = {"d": "src", "m": "a" + SEP + "/tmp/b"}
    for fam, expr, v in [("python", "d + '/a'", "src/a"), ("python", "Path(d) / 'a'", "src/a"),
                         ("python", "os.path.join(d, 'a')", "src/a"), ("python", "f'{d}/a'", "src/a"),
                         ("python", "m + '/x'", "a/x" + SEP + "/tmp/b/x"), ("python", "d", "src"),
                         ("python", "str(Path(d, 'a'))", "src/a"),
                         ("node", "d + '/a'", "src/a"), ("node", "`${d}/a`", "src/a"),
                         ("node", "path.join(d, 'a')", "src/a"), ("ruby", "d + '/a'", "src/a"),
                         ("ruby", "\"#{d}/a\"", "src/a"), ("ruby", "File.join(d, 'a')", "src/a"),
                         ("perl", "\"$d/a\"", "src/a"), ("perl", "$d . '/a'", "src/a"), ("perl", "$d", "src")]:
        assert S(valoare(expr, c, fam) or "?") == S(v), (fam, expr)
    for fam, expr in [("python", "x + '/a'"), ("python", "foo(d)"), ("python", "d +"), ("node", "x + '/a'"),
                      ("ruby", "ARGV[0]"), ("perl", "$x . '/a'"), ("python", "")]:
        assert valoare(expr, c, fam) is None, (fam, expr)


def test_robust_si_liniar():
    assert constante("p = 'a'", "cobol") == {}
    assert constante("p = 'a'" + " " * 200_001, "python") == {}                 # peste plafon
    assert constante("x = (" * 5000 + ")" * 5000, "python") == {}               # RecursionError înghițită
    assert constante("p = '\\d'", "python") == {"p": "\\d"}                      # fără avertismente de escape
    for fam, linie in (("python", "p%d = 'a/%d'\n"), ("node", "const p%d = 'a/%d';\n"), ("ruby", "p%d = 'a/%d'\n"),
                       ("perl", "my $p%d = 'a/%d';\n")):
        mare = "".join(linie % (i, i) for i in range(1500))
        t = time.time()
        r = constante(mare, fam, len(mare))
        assert len(r) == 1500 and time.time() - t < 3, fam
    mare = "".join("p%d = 'a/%d'\n" % (i, i) for i in range(4000))        # peste buget: necunoscut, repede
    t = time.time()
    assert constante(mare, "python", len(mare)) == {} and time.time() - t < 3
    # reatribuiri multe la aceeași variabilă și ramuri adânci
    t = time.time()
    constante("p = 'a'\n" + "if c:\n    p = p + 'b'\n" * 3000, "python")
    constante("p = 'a'; " + "if (c) { p = p + 'b' } " * 3000, "node")
    constante("".join("for i in x:\n" + "    " * k + "" for k in range(1)) + "    p = 'a'", "python")
    assert time.time() - t < 5


def _rulare(tmp_path):
    sd = tmp_path / "_graf" / "analiza"
    sd.mkdir(parents=True)
    (sd / "stare.json").write_text(json.dumps({"noduri": {"an_decizie": {"status": "ruleaza"}}, "final": None}))
    return tmp_path


def _bash(r, cmd):
    return garda.decide({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(r)})


def test_decide_variabila_simpla(tmp_path):
    r = _rulare(tmp_path)
    assert _bash(r, "python3 -c \"p='src/a.py'; open(p,'w')\"")
    assert _bash(r, "python3 -c \"p='/tmp/a'; open(p,'w')\"") is None
    assert _bash(r, "python3 -c \"p='/tmp/a'; open(p,'w')\"") is None
    assert _bash(r, "node -e \"const p='src/a'; require('fs').writeFileSync(p,'x')\"")
    assert _bash(r, "node -e \"const p='/tmp/a'; require('fs').writeFileSync(p,'x')\"") is None
    assert _bash(r, "ruby -e \"p='src/a'; File.write(p,'x')\"")
    assert _bash(r, "perl -e 'my $p=\"src/a\"; open(my $f,\">\",$p)'")


@legat
def test_decide_variabile_compuse(tmp_path):
    r = _rulare(tmp_path)
    assert _bash(r, "python3 -c \"d='src'; open(d+'/a','w')\"")
    assert _bash(r, "python3 -c \"d='/tmp'; open(d+'/a','w')\"") is None
    assert _bash(r, "python3 -c \"import os; p=os.path.join('src','a'); open(p,'w')\"")
    assert _bash(r, "python3 -c \"d='src'; p=f'{d}/a'; open(p,'w')\"")
    assert _bash(r, "python3 -c \"p='/tmp/a'\nif 1: p='src/a'\nopen(p,'w')\"")                # ramură: una refuzată
    assert _bash(r, "python3 -c \"p='src/a'\nopen(p)\np='/tmp/b'\nopen(p,'w')\"") is None    # citire, apoi scriere în /tmp
    assert _bash(r, "node -e \"const d='src'; require('fs').writeFileSync(d+'/a','x')\"")
    assert _bash(r, "node -e \"const d='src'; const p=`${d}/a`; require('fs').writeFileSync(p,'x')\"")
    assert _bash(r, "node -e \"const d='/tmp'; require('fs').writeFileSync(d+'/a','x')\"") is None
    assert _bash(r, "ruby -e \"d='src'; File.write(File.join(d,'a'),'x')\"")
    assert _bash(r, "perl -e 'my $d=\"src\"; open(my $f,\">\",\"$d/a\")'")


def test_variabila_necunoscuta_nu_se_confunda(tmp_path):
    """O variabilă cu valoare necunoscută rămâne `incert`, ca înainte: fără valoare inventată."""
    r = tinte = garda.tinte_cod("p = sys.argv[1]; open(p, 'w')", "python")
    assert tinte["incert"] and tinte["tinte"] == []
