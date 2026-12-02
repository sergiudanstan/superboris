"""M3: scripturile își declară Python-ul și dependențele (PEP 723), ca `uv run --script` să nu depindă de `python3`
din PATH și nici de pachetele lui (PyYAML, pytest)."""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPTURI = {"graf/scripts/graf.py": {"pyyaml", "paho-mqtt", "sqlite-vec"}, "superboris/superboris_hook.py": set(), "livrare.py": {"pytest", "pyyaml"}}
UV = shutil.which("uv")


def metadate(f):
    """Blocul `# /// script` după regula de referință din PEP 723, citit cu tomllib."""
    import tomllib
    m = re.search(r"(?m)^# /// script$\s(?P<c>(^#(| .*)$\s)+)^# ///$", Path(f).read_text(encoding="utf-8"))
    assert m, f"{f}: lipsește blocul PEP 723"
    return tomllib.loads("".join(l[2:] if l.startswith("# ") else l[1:] for l in m["c"].splitlines(keepends=True)))


@pytest.mark.skipif(sys.version_info < (3, 11), reason="tomllib apare în 3.11")
@pytest.mark.parametrize("f", sorted(SCRIPTURI))
def test_m3_scriptul_isi_declara_python_si_dependentele(f):
    d = metadate(REPO / f)
    assert d["requires-python"] == ">=3.10"
    assert {re.split(r"[<>=!~ ]", x)[0].lower() for x in d["dependencies"]} == SCRIPTURI[f]


@pytest.mark.skipif(sys.version_info < (3, 11), reason="tomllib apare în 3.11")
@pytest.mark.parametrize("f", sorted(SCRIPTURI))
def test_m3_dependentele_sunt_pep508_valide(f):
    """0.7.10: `; not (...)` nu e marker PEP 508 și `uv run --script` refuza tot scriptul; testul cu uv e sărit pe
    Windows, deci forma se verifică aici, fără uv."""
    req = pytest.importorskip("packaging.requirements")
    for x in metadate(REPO / f)["dependencies"]:
        req.Requirement(x)  # InvalidRequirement la un marker greșit


def _fara_python_in_path(tmp_path):
    """PATH cu `uv` și uneltele de bază, fără niciun `python3`; HOME rămâne cel real, ca uv să-și găsească cache-ul."""
    b = tmp_path / "bin"
    b.mkdir()
    (b / "uv").symlink_to(UV)
    return {**os.environ, "PATH": f"{b}{os.pathsep}/usr/bin{os.pathsep}/bin", "HOME": os.path.expanduser("~")}


@pytest.mark.skipif(not UV or os.name == "nt", reason="cere uv; pe Windows PATH-ul de probă se face altfel")
def test_m3_graf_py_merge_prin_uv_fara_python3_din_path(tmp_path):
    env = _fara_python_in_path(tmp_path)
    assert not any(Path(d, "python3").exists() for d in env["PATH"].split(os.pathsep)[:1])
    g = tmp_path / "graf.yaml"
    g.write_text("rulare: {nume: t}\nnoduri:\n  - {id: a, tip: mecanic, brief: x, iesiri: [a.txt]}\n", encoding="utf-8")
    r = subprocess.run([UV, "run", "--quiet", "--script", str(REPO / "graf/scripts/graf.py"), "valideaza", str(g)],
                       env=env, capture_output=True, text=True, encoding="utf-8", cwd=tmp_path)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "OK" in r.stdout


@pytest.mark.skipif(not UV or os.name == "nt", reason="cere uv")
def test_m3_hook_ul_merge_prin_uv_fara_python3_din_path(tmp_path):
    r = subprocess.run([UV, "run", "--quiet", "--script", str(REPO / "superboris/superboris_hook.py")],
                       input='{"prompt": "superboris fă un test"}', env=_fara_python_in_path(tmp_path),
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0 and "superboris" in r.stdout, r.stdout + r.stderr
