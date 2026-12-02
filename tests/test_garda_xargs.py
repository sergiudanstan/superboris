"""xargs cu producătorul din stânga pipe-ului: ținta e ce produce `find`/`echo`/`grep`, nu mereu cwd-ul."""
import importlib.util
import json
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parent.parent / "superboris" / "garda_dispecer.py"
spec = importlib.util.spec_from_file_location("garda_dispecer", HOOK)
garda = importlib.util.module_from_spec(spec)
spec.loader.exec_module(garda)
imb = garda.comenzi_imbricate


@pytest.fixture(autouse=True)
def _sesiune_dispecer(monkeypatch):
    monkeypatch.delenv("INVATARE_OPRIT", raising=False)
    monkeypatch.delenv("SUPERBORIS_DISPECER_LIBER", raising=False)


@pytest.fixture
def rulare(tmp_path):
    sd = tmp_path / "_graf"
    sd.mkdir()
    (sd / "stare.json").write_text(json.dumps({"noduri": {"n": {"status": "ruleaza"}}, "final": None}))
    (tmp_path / "src").mkdir()
    return tmp_path


def refuzat(r, cmd):
    return garda.decide({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(r)}) is not None


PERMIS = [
    "find /tmp -name '*.pyc' | xargs rm",
    "find /tmp -name '*.pyc' -print0 | xargs -0 rm -f",
    "find /tmp/a /tmp/b -type f | xargs rm",
    "echo /tmp/a /tmp/b | xargs rm",
    "printf '%s\\n' /tmp/a /tmp/b | xargs rm",
    "echo /tmp/a | xargs -I R mv R /tmp/b",
    "echo /tmp/a /tmp/b | xargs -I{} cp {} /tmp/d",
    "grep -rl x /tmp/d | xargs rm",
    "find /tmp -name x 2>/dev/null | xargs rm",
    "find -L /tmp -name x | xargs rm",
    "echo /tmp/a | xargs -J % mv % /tmp/b",
    "ls /tmp/d | xargs echo",
]
REFUZ = [
    "find src | xargs rm",
    "find . -name '*.pyc' | xargs rm",
    "find -name '*.pyc' | xargs rm",
    "find /tmp src | xargs rm",
    "ls | xargs rm",
    "echo a b | xargs rm",
    "echo src/a | xargs rm",
    "echo /tmp/a src/b | xargs rm",
    "printf '%s\\n' src/a | xargs rm",
    "echo src/a | xargs -I R mv R /tmp/b",
    "echo src | xargs -I R mv /tmp/a R/x",
    "echo /tmp/a | xargs -I R cp R src/R.bak",
    "cat lista | xargs rm",
    "git ls-files | xargs rm",
    "git diff --name-only | xargs rm",
    "grep -rl x src | xargs rm",
    "grep -rl x | xargs rm",
    "grep -l -e x src | xargs rm",
    "echo $X | xargs rm",
    "echo /tmp/a | xargs -a lista rm",
    "echo /tmp/a | xargs -0 rm",
    "echo src/a | xargs -J % mv % /tmp/b",
    "find src | xargs -i rm {}",
    "find src | xargs --replace rm {}",
    "find src | xargs --max-args 1 rm",
    "find src | xargs -J % rm %",
    "find src | xargs env rm",
    "echo -rf src | xargs rm",
]


@pytest.mark.parametrize("cmd", PERMIS)
def test_permis(rulare, cmd):
    assert not refuzat(rulare, cmd)


@pytest.mark.parametrize("cmd", REFUZ)
def test_refuz(rulare, cmd):
    assert refuzat(rulare, cmd)


def test_candidati_find_si_echo():
    assert imb("xargs", ["rm"], "find /tmp -name x") == [("rm /tmp", None)]
    assert imb("xargs", ["rm"], "find a b -type f") == [("rm a b", None)]
    assert imb("xargs", ["rm"], "find -name x") == [("rm .", None)]
    assert imb("xargs", ["rm"], "echo /tmp/a /tmp/b") == [("rm /tmp/a /tmp/b", None)]
    assert imb("xargs", ["rm"], "printf '%s\\n' /tmp/a") == [("rm /tmp/a", None)]


def test_candidati_necunoscut():
    for prod in ("cat f", "git ls-files", "ls", "sort", "echo", "echo $X", "grep -rl x"):
        assert imb("xargs", ["rm"], prod) == [("rm __XARGS__", None)]


def test_candidati_I_si_J():
    assert imb("xargs", ["-I", "R", "mv", "R", "R.bak"], "echo /a /b") == [("mv /a /a.bak", None), ("mv /b /b.bak", None)]
    assert imb("xargs", ["-J", "%", "mv", "%", "/d"], "echo /a /b") == [("mv /a /b /d", None)]
    assert imb("xargs", ["-i", "rm", "{}"]) == [("rm __XARGS__", None)]
    assert imb("xargs", ["--max-args", "1", "rm"]) == [("rm __XARGS__", None)]


def test_candidat_cu_spatiu_se_citeaza():
    assert imb("xargs", ["rm"], "echo '/tmp/a b'") == [("rm /tmp/a b", None)]


def test_ls_tipareste_nume_goale_relative_la_cwd(rulare):
    """`ls /tmp | xargs rm` șterge numele în cwd, nu în /tmp: ținta e cwd-ul; doar `ls -d` tipărește căile date."""
    assert refuzat(rulare, "ls /tmp | xargs rm")
    assert refuzat(rulare, "ls /tmp/d | xargs -I{} rm {}")
    assert not refuzat(rulare, "ls -d /tmp/a | xargs rm")
