"""Garda dispecerului (0.6.9): scripturi și rețete din fișiere (`python3 x.py`, `bash x.sh`, `make`, `npm run`, `uv run`).
Țintele se iau din fișierul rulat; runner-ul `graf.py` nu trebuie refuzat fals."""
import importlib.util
import json
import sys
import time
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parent.parent / "superboris" / "garda_dispecer.py"
spec = importlib.util.spec_from_file_location("garda_dispecer_sc", HOOK)
garda = importlib.util.module_from_spec(spec)
spec.loader.exec_module(garda)
tinte_executabil = sys.modules["garda.scripturi"].tinte_executabil   # legat de integrator la `tinte_bash`

GRAF = Path("/Users/sara/code/superboris-wt-garda99/graf/scripts/graf.py")


@pytest.fixture(autouse=True)
def _sesiune(monkeypatch):
    monkeypatch.delenv("INVATARE_OPRIT", raising=False)
    monkeypatch.delenv("SUPERBORIS_DISPECER_LIBER", raising=False)


def T(cmd, cwd):
    return garda.tinte_bash(cmd, str(cwd))


def scrie(d, nume, text):
    p = Path(d, nume)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    return p


def rulare(tmp_path):
    g = tmp_path / "rul" / "_graf"
    g.mkdir(parents=True)
    (g / "stare.json").write_text(json.dumps({"noduri": {"n": {"status": "ruleaza"}}}))
    return tmp_path / "rul"


# ---- interpretoare cu script din fișier

def test_python_script_tinta_literala(tmp_path):
    scrie(tmp_path, "s.py", "open('/t/o.txt', 'w').write('x')\n")
    assert T("python3 s.py", tmp_path) == ["/t/o.txt"]


def test_python_script_comanda_lansata(tmp_path):
    scrie(tmp_path, "s.py", "import subprocess\nsubprocess.run(['touch', '/t/c'])\n")
    assert "/t/c" in T("python3 -B s.py arg", tmp_path)


def test_python_script_tinta_relativa_fata_de_cwd(tmp_path):
    scrie(tmp_path, "s.py", "open('out.txt', 'w').write('x')\n")
    assert T("python3 s.py", tmp_path) == [str(tmp_path / "out.txt")]


def test_python_modul_si_script_lipsa_nu_dau_tinte(tmp_path):
    assert T("python3 -m pytest", tmp_path) == []
    assert T("python3 nu_exista.py", tmp_path) == []


def test_script_peste_300kb_nu_se_citeste(tmp_path):
    scrie(tmp_path, "s.py", "open('/t/o', 'w')\n" + "#" * 300_001)
    assert T("python3 s.py", tmp_path) == []


def test_script_ținta_din_variabila_nu_e_incerta(tmp_path):
    scrie(tmp_path, "s.py", "import sys\nopen(sys.argv[1], 'w').write('x')\n")
    assert T("python3 s.py", tmp_path) == []


def test_node_ruby_perl_script(tmp_path):
    scrie(tmp_path, "s.js", "require('fs').writeFileSync('/t/n.txt', 'x')\n")
    scrie(tmp_path, "s.rb", "File.write('/t/r.txt', 'x')\n")
    scrie(tmp_path, "s.pl", "open(my $f, '>', '/t/p.txt'); print $f 'x';\n")
    assert T("node s.js", tmp_path) == ["/t/n.txt"]
    assert T("ruby s.rb", tmp_path) == ["/t/r.txt"]
    assert T("perl s.pl", tmp_path) == ["/t/p.txt"]


def test_script_shell_recursiv_cu_cwd_comenzii(tmp_path):
    scrie(tmp_path, "s.sh", "echo x > /t/a.txt\ntouch rel.txt\n")
    t = T("bash s.sh", tmp_path)
    assert "/t/a.txt" in t and str(tmp_path / "rel.txt") in t
    assert "/t/a.txt" in T("sh -e s.sh", tmp_path)


def test_source_si_punct_ca_bash(tmp_path):
    scrie(tmp_path, "s.sh", "touch /t/s\n")
    assert T("source s.sh", tmp_path) == ["/t/s"]
    assert T(". ./s.sh", tmp_path) == ["/t/s"]


def test_script_shell_cd_in_script(tmp_path):
    scrie(tmp_path, "s.sh", "cd sub\ntouch f\n")
    assert T("bash s.sh", tmp_path) == [str(tmp_path / "sub" / "f")]


# ---- runner-ul graf.py nu e refuzat

@pytest.mark.skipif(not GRAF.is_file(), reason="graf.py lipsește")
@pytest.mark.parametrize("cmd", [f"uv run --script {GRAF} status _graf/graf.yaml", f"python3 {GRAF} reguli",
                                 f"uv run --script {GRAF} valideaza _graf/graf.yaml", f"python3 {GRAF} run"])
def test_runner_graf_nu_e_refuzat(tmp_path, cmd):
    r = rulare(tmp_path)
    assert garda.decide({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(r)}) is None


# ---- uv run

def test_uv_run_script_ca_python(tmp_path):
    scrie(tmp_path, "s.py", "open('/t/u.txt', 'w')\n")
    assert T("uv run --script s.py a b", tmp_path) == ["/t/u.txt"]
    assert T("uv run --no-project --with pyyaml s.py", tmp_path) == ["/t/u.txt"]
    assert T("uv run --with=x s.py", tmp_path) == ["/t/u.txt"]


def test_uv_run_comanda_obisnuita(tmp_path):
    scrie(tmp_path, "s.py", "open('/t/u.txt', 'w')\n")
    assert T("uv run python s.py", tmp_path) == ["/t/u.txt"]
    assert T("uv run touch /t/x", tmp_path) == ["/t/x"]
    assert T("uv run --with pytest python -B -m pytest -q", tmp_path) == []
    assert T("uv run pytest", tmp_path) == []


# ---- make

MK = """CC = cc
OUT = build
.PHONY: all clean
all: app
app: main.o
\t@$(CC) -o $@ $<
main.o: main.c
\t-touch $(OUT)/main.stamp
\techo done > /t/log.txt
clean:
\trm -rf dist
"""


def test_make_tinta_implicita_cu_dependente(tmp_path):
    scrie(tmp_path, "Makefile", MK)
    t = T("make", tmp_path)
    assert str(tmp_path / "build" / "main.stamp") in t
    assert "/t/log.txt" in t
    assert str(tmp_path / "app") in t and str(tmp_path / "main.o") in t
    assert str(tmp_path / "all") not in t and str(tmp_path / "dist") not in t


def test_make_tinta_ceruta_si_phony(tmp_path):
    scrie(tmp_path, "Makefile", MK)
    assert T("make clean", tmp_path) == [str(tmp_path / "dist")]


def test_make_C_f_si_variabile(tmp_path):
    scrie(tmp_path, "sub/mk.mk", "t:\n\ttouch $(D)/x\n")
    assert T("make -C sub -f mk.mk D=/t t", tmp_path) == [str(tmp_path / "sub" / "t"), "/t/x"]


def test_make_dry_run_si_fara_makefile(tmp_path):
    scrie(tmp_path, "Makefile", "t:\n\ttouch f\n")
    assert T("make -n t", tmp_path) == []
    assert T("make", tmp_path / "gol") == []


def test_make_recursiv_si_recursie_limitata(tmp_path):
    scrie(tmp_path, "Makefile", "a:\n\t$(MAKE) -C sub b\n")
    scrie(tmp_path, "sub/Makefile", "b:\n\ttouch z\n")
    assert str(tmp_path / "sub" / "z") in T("make a", tmp_path)
    scrie(tmp_path, "Makefile", "a:\n\t$(MAKE) a\n")
    assert isinstance(T("make a", tmp_path), list)   # nu se agață


def test_make_max_50_tinte(tmp_path):
    scrie(tmp_path, "Makefile", "all: " + " ".join(f"t{i}" for i in range(80)) + "\n" +
          "".join(f"t{i}:\n\ttouch f{i}\n" for i in range(80)))
    t = T("make all", tmp_path)
    assert str(tmp_path / "f1") in t and str(tmp_path / "f70") not in t


def test_make_regula_model(tmp_path):
    scrie(tmp_path, "Makefile", "%.o: %.c\n\tcc -c $< -o $@\n")
    assert str(tmp_path / "x.o") in T("make x.o", tmp_path)


# ---- npm / pnpm / yarn

PKG = {"scripts": {"build": "tsc --out /t/dist.js", "prebuild": "touch pre.txt", "postbuild": "echo x > post.txt",
                   "test": "node t.js > /t/t.log", "start": "touch /t/started", "all": "npm run build"}}


def test_npm_run_cu_pre_post(tmp_path):
    scrie(tmp_path, "package.json", json.dumps(PKG))
    t = T("npm run build", tmp_path)
    assert str(tmp_path / "pre.txt") in t and str(tmp_path / "post.txt") in t
    assert T("npm test", tmp_path) == ["/t/t.log"]
    assert T("npm start", tmp_path) == ["/t/started"]
    assert str(tmp_path / "pre.txt") in T("npm run all", tmp_path)


def test_pnpm_yarn_si_prefix(tmp_path):
    scrie(tmp_path, "p/package.json", json.dumps(PKG))
    assert T("yarn test", tmp_path / "p") == ["/t/t.log"]
    assert T("pnpm run test", tmp_path / "p") == ["/t/t.log"]
    assert T("npm --prefix p test", tmp_path) == ["/t/t.log"]
    assert T("npm run test -- --x", tmp_path / "p") == ["/t/t.log"]


def test_npm_install_tinte(tmp_path):
    scrie(tmp_path, "package.json", "{}")
    assert T("npm install", tmp_path) == [str(tmp_path / "node_modules"), str(tmp_path / "package-lock.json")]
    assert str(tmp_path / "pnpm-lock.yaml") in T("pnpm i", tmp_path)
    assert str(tmp_path / "yarn.lock") in T("yarn add x", tmp_path)
    assert str(tmp_path / "package-lock.json") in T("npm ci", tmp_path)


def test_npx_si_script_inexistent(tmp_path):
    scrie(tmp_path, "package.json", json.dumps(PKG))
    assert T("npx tsc", tmp_path) == []
    assert T("npm run nu_exista", tmp_path) == []
    (tmp_path / "sub").mkdir()
    assert str(tmp_path / "pre.txt") in T("npm run build", tmp_path / "sub")   # package.json se caută în sus ca la npm


def test_package_json_stricat(tmp_path):
    scrie(tmp_path, "package.json", "{nu e json")
    assert T("npm test", tmp_path) == []


def test_npm_recursie_ciclica_se_opreste(tmp_path):
    scrie(tmp_path, "package.json", json.dumps({"scripts": {"a": "npm run a"}}))
    t0 = time.time()
    assert T("npm run a", tmp_path) == []
    assert time.time() - t0 < 2


# ---- decizia hook-ului

def test_decide_refuza_scriptul_care_scrie_in_rulare(tmp_path):
    r = rulare(tmp_path)
    scrie(tmp_path, "s.py", f"open('{r}/porti/p.py', 'w')\n")
    inp = {"tool_name": "Bash", "tool_input": {"command": "python3 ../s.py"}, "cwd": str(r)}
    assert garda.decide(inp)


def test_decide_refuza_make_si_npm_in_rulare(tmp_path):
    r = rulare(tmp_path)
    scrie(r, "Makefile", "t:\n\ttouch porti_nou.txt\n")
    scrie(r, "package.json", json.dumps({"scripts": {"b": "touch rezultat.txt"}}))
    for cmd in ("make t", "npm run b"):
        assert garda.decide({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(r)}), cmd


def test_decide_nu_refuza_script_care_scrie_in_scratchpad(tmp_path):
    r = rulare(tmp_path)
    scrie(tmp_path, "s.py", "open('/private/tmp/x/o', 'w')\n")
    scrie(r, "Makefile", ".PHONY: t\nt:\n\ttouch /tmp/x\n")
    for cmd in ("python3 ../s.py", "make t", "npm test"):
        assert garda.decide({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(r)}) is None, cmd


def test_script_mare_dar_sub_plafon_e_analizat(tmp_path):
    """Contrapartida testelor de runner: pe un script mare analiza chiar găsește ținta literală (calea nu e moartă)."""
    scrie(tmp_path, "mare.py", "def f(p):\n    open(p, 'w').write('x')\n" + "x = 1\n" * 25_000 + "open('/t/lit.txt', 'w')\n")
    assert T("python3 mare.py", tmp_path) == ["/t/lit.txt"]


def test_executabil_dupa_shebang_si_extensie(tmp_path):
    scrie(tmp_path, "a", "#!/usr/bin/env python3\nopen('/t/e', 'w')\n")
    scrie(tmp_path, "b.sh", "touch /t/b\n")
    scrie(tmp_path, "c", "#!/bin/bash\ntouch /t/c\n")
    assert tinte_executabil("./a", str(tmp_path), 0) == ["/t/e"]
    assert tinte_executabil("b.sh", str(tmp_path), 0) == ["/t/b"]
    assert tinte_executabil("c", str(tmp_path), 0) == ["/t/c"]
    assert tinte_executabil("nu_exista", str(tmp_path), 0) == []
