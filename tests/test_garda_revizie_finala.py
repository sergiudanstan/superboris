"""Revizia independentă finală a PR #100 (0.7.1): `<<` aritmetic, prefixe cu opțiuni, lanțuri de scripturi,
argumentele scriptului, plafonul închis, `$PWD`. Fiecare caz a trecut de gardă înainte de reparație."""
import importlib.util
import json
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parent.parent / "superboris" / "garda_dispecer.py"
spec = importlib.util.spec_from_file_location("garda_dispecer_rf", HOOK)
garda = importlib.util.module_from_spec(spec)
spec.loader.exec_module(garda)


@pytest.fixture(autouse=True)
def _sesiune_dispecer(monkeypatch):
    monkeypatch.delenv("INVATARE_OPRIT", raising=False)
    monkeypatch.delenv("SUPERBORIS_DISPECER_LIBER", raising=False)


@pytest.fixture
def r(tmp_path):
    (tmp_path / "_graf").mkdir()
    (tmp_path / "_graf" / "stare.json").write_text(json.dumps({"noduri": {"n": {"status": "ruleaza"}}}))
    (tmp_path / "src").mkdir()
    return tmp_path


def refuz(r, cmd):
    return garda.decide({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(r)}) is not None


@pytest.mark.parametrize("cmd", ["x=$((1<<3))\ntouch src/a", "echo $((1<<3))\ntouch src/a",
                                 "[[ 1 -lt 2 ]] && echo $((2<<1))\nrm src/a", "(( y = 1 << 2 ))\ncp /tmp/a src/a"])
def test_shift_aritmetic_nu_e_heredoc(r, cmd):
    assert refuz(r, cmd)


def test_heredocul_adevarat_ramane(r):
    assert not refuz(r, "cat <<EOF\ntouch src/a\nEOF")       # corpul e text pentru cat, nu comandă
    assert refuz(r, "cat > src/a <<EOF\nx\nEOF")


@pytest.mark.parametrize("cmd", ["sudo -n cp /tmp/a src/a", "sudo -u me cp /tmp/a src/a", "command -p cp /tmp/a src/a",
                                 "env -i cp /tmp/a src/a", "env -C src touch a", "time -p touch src/a", "\\cp /tmp/a src/a",
                                 "time -o src/t.log ls"])
def test_prefixele_cu_optiuni(r, cmd):
    assert refuz(r, cmd)


@pytest.mark.parametrize("cmd", ["sudo -n ls src", "env -i ls", "env -C /tmp touch a", "time -p ls"])
def test_prefixele_fara_scriere_in_rulare(r, cmd):
    assert not refuz(r, cmd)


def test_lant_de_scripturi_rulate_direct(r, tmp_path_factory):
    d = tmp_path_factory.mktemp("s")
    (d / "c.sh").write_text("touch src/x\n")
    (d / "b.sh").write_text(f"{d}/c.sh\n")
    (d / "a.sh").write_text(f"{d}/b.sh\n")
    for f in ("a.sh", "b.sh", "c.sh"):
        (d / f).chmod(0o755)
    assert refuz(r, f"{d}/a.sh")
    assert refuz(r, f"bash {d}/a.sh")


def test_argumentele_ajung_la_script(r, tmp_path_factory):
    d = tmp_path_factory.mktemp("s")
    (d / "p3.py").write_text("import shutil, sys\nshutil.copy('/tmp/a', sys.argv[1])\n")
    (d / "x.sh").write_text('touch "$1"\n')
    assert refuz(r, f"python3 {d}/p3.py src/a")
    assert not refuz(r, f"python3 {d}/p3.py /tmp/b")
    assert refuz(r, f"bash {d}/x.sh src/a")
    assert not refuz(r, f"bash {d}/x.sh /tmp/b")
    (d / "x.sh").chmod(0o755)
    assert refuz(r, f"{d}/x.sh src/a")


def test_plafonul_e_conservator_doar_in_rulare(r, tmp_path):
    mare = "echo " + "x" * 210_000 + "\ntouch src/a"
    assert refuz(r, mare)
    assert garda.decide({"tool_name": "Bash", "tool_input": {"command": mare}, "cwd": "/tmp"}) is None


def test_pwd_e_cwd_ul(r):
    assert refuz(r, "cp /tmp/a $PWD/src/a")
    assert refuz(r, 'echo x > "$PWD/src/b"')


# runda 3 a reviziei finale: ce nu se poate analiza e conservator; awk care scrie din program
def test_awk_scrie_din_program(r):
    assert refuz(r, """awk 'BEGIN{print 1 > "src/a"}'""")
    assert refuz(r, """awk '{print >> "src/log"}' /tmp/in""")
    assert not refuz(r, """awk 'BEGIN{print 1 > "/tmp/a"}'""")
    assert not refuz(r, "awk '{print $1}' src/a")


def test_ghilimele_neinchise_sunt_conservatoare(r):
    assert refuz(r, "echo 'neinchis > src/a")
    assert garda.decide({"tool_name": "Bash", "tool_input": {"command": "echo 'neinchis"}, "cwd": "/tmp"}) is None


def test_peste_adancime_e_conservator(r):
    cmd = "touch src/a"
    for _ in range(12):
        cmd = "bash -c " + __import__("shlex").quote(cmd)
    assert refuz(r, cmd)


# runda 4 a reviziei finale: memoria la valori care cresc exponențial; `2>&1 >F`; `cd`, `cd -`
def test_dublarile_nu_umfla_memoria(r):
    import resource
    cod = "x='a'\n" + "x=x+x\n" * 40 + "open(x,'w')"
    garda.decide({"tool_name": "Bash", "tool_input": {"command": f'python3 -c "{cod}"'}, "cwd": str(r)})
    sh = "X=a; " + "X=$X$X; " * 40 + "touch /tmp/$X"
    garda.decide({"tool_name": "Bash", "tool_input": {"command": sh}, "cwd": str(r)})
    assert resource.getrusage(resource.RUSAGE_SELF).ru_maxrss < 2_000_000_000   # octeți pe macOS: sub 2 GB, fără OOM


@pytest.mark.parametrize("cmd", ["ls 2>&1 >/dev/null", "ls 2>&1 > /dev/null", "ls >&2 >/dev/null", "ls >/dev/null 2>&1"])
def test_redirectionari_cu_descriptor_fara_refuz_fals(r, cmd):
    assert not refuz(r, cmd)


def test_redirectionare_dupa_descriptor_e_tinta(r):
    assert refuz(r, "make 2>&1 > src/a")
    assert garda.decide({"tool_name": "Bash", "tool_input": {"command": f"make 2>&1 > {r}/src/a"}, "cwd": "/tmp"})


def test_cd_fara_argument_si_cd_minus(r):
    assert not refuz(r, "cd; touch x")                  # în $HOME, nu în rulare
    assert not refuz(r, "cd /tmp; cd src2; cd -; touch y")   # înapoi în /tmp
    assert refuz(r, "cd /tmp; cd -; touch src/a")       # înapoi în rulare


# runda 4: comenzile care scriu și nu erau văzute
@pytest.mark.parametrize("cmd", ["gzip src/a", "bzip2 src/a", "xz -d src/a.xz", "zip src/a.zip /tmp/x", "zip -m /tmp/a.zip src/b",
                                 "shred -u src/a", "mkfifo src/p", "pip install -t src/lib x", "pip install -e .",
                                 "uv sync", "uv add requests", "cargo build", "sed -n 'w src/out' /tmp/in",
                                 "sed 's/a/b/w src/log' /tmp/in", "sed -e '/x/w src/o' /tmp/in"])
def test_comenzi_noi_refuzate(r, cmd):
    assert refuz(r, cmd)


@pytest.mark.parametrize("cmd", ["gzip -c src/a > /tmp/a.gz", "gzip -t src/a.gz", "zip /tmp/a.zip src/b", "pip install x",
                                 "pip list", "uv run --script /tmp/x.py", "uv sync --directory /tmp/p", "cargo --version",
                                 "sed -n '1,5p' src/a", "sed 's/w x/y/' src/a"])
def test_comenzi_noi_fara_refuz_fals(r, cmd):
    assert not refuz(r, cmd)
