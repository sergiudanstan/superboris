"""L60, nivelul 3 (01.12.2026): hook-ul PreToolUse oprește a doua rulare a suitei complete sau a doua rundă de revizie
pe exact același cod (același HEAD, același diff necomis), în aceeași sesiune. Proba: două rulări consecutive."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

DIR = Path(__file__).resolve().parent.parent / "invatare"


def hook(intrare, inv):
    env = {**os.environ, "INVATARE_DIR": str(inv), "PYTHONDONTWRITEBYTECODE": "1"}
    env.pop("INVATARE_OPRIT", None)
    r = subprocess.run([sys.executable, "-B", str(DIR / "hook_repetare.py")], input=json.dumps(intrare),
                       capture_output=True, text=True, encoding="utf-8", env=env, timeout=30)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)["hookSpecificOutput"] if r.stdout.strip() else None


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "repo"
    r.mkdir()
    for c in (["init", "-q"], ["config", "user.email", "t@t"], ["config", "user.name", "t"]):
        subprocess.run(["git", *c], cwd=r, check=True)
    (r / "a.py").write_text("x = 1\n")
    subprocess.run(["git", "add", "-A"], cwd=r, check=True)
    subprocess.run(["git", "commit", "-qm", "x"], cwd=r, check=True)
    return r


def bash(repo, cmd, sid="s1"):
    return {"session_id": sid, "cwd": str(repo), "hook_event_name": "PreToolUse", "tool_name": "Bash",
            "tool_input": {"command": cmd}}


SUITA = "uv run --no-project --with pytest --with pyyaml python -B -m pytest -q"


def test_a_doua_suita_completa_pe_acelasi_cod_e_oprita(repo, tmp_path):
    inv = tmp_path / "inv"
    assert hook(bash(repo, SUITA), inv) is None
    r = hook(bash(repo, SUITA + " 2>&1 | tail -3"), inv)
    assert r["permissionDecision"] == "deny" and "L60" in r["permissionDecisionReason"]
    assert "SUPERBORIS_REPETA=1" in r["permissionDecisionReason"]
    assert hook(bash(repo, "SUPERBORIS_REPETA=1 " + SUITA), inv) is None        # repetarea cerută explicit trece
    assert hook(bash(repo, SUITA, sid="alta"), inv) is None                     # altă sesiune, altă socoteală


def test_codul_schimbat_sau_testele_punctuale_nu_sunt_repetari(repo, tmp_path):
    inv = tmp_path / "inv"
    assert hook(bash(repo, SUITA), inv) is None
    (repo / "a.py").write_text("x = 2\n")                                       # diff necomis nou
    assert hook(bash(repo, SUITA), inv) is None
    for cmd in (SUITA + " tests/test_a.py", SUITA + " -k nume", "python3 -m pytest tests/x.py::t"):
        assert hook(bash(repo, cmd), inv) is None and hook(bash(repo, cmd), inv) is None
    assert hook(bash(repo, "git status"), inv) is None


def test_cd_in_alt_repo_la_inceputul_comenzii_conteaza(repo, tmp_path):
    inv = tmp_path / "inv"
    cale = repo.as_posix()   # în Bash, `C:\Users` fără ghilimele își pierde backslash-urile
    if sys.platform == "win32":
        cale = "/" + cale[0].lower() + cale[2:]   # forma Git Bash: `/c/Users/...`
    assert hook(bash(tmp_path, f"cd {cale} && {SUITA}"), inv) is None
    assert hook(bash(tmp_path, f"cd {cale} && {SUITA}"), inv)["permissionDecision"] == "deny"


def test_a_doua_revizie_pe_acelasi_cod_e_oprita(repo, tmp_path):
    inv = tmp_path / "inv"
    rev = {"session_id": "s1", "cwd": str(repo), "hook_event_name": "PreToolUse", "tool_name": "Agent",
           "tool_input": {"description": "Independent PR diff review", "prompt": f"Revizuiești diff-ul din {repo}"}}
    assert hook(rev, inv) is None
    assert hook(rev, inv)["permissionDecision"] == "deny"
    intentionat = dict(rev, tool_input={**rev["tool_input"], "description": "review SUPERBORIS_REPETA=1"})
    assert hook(intentionat, inv) is None
    alt = dict(rev, tool_input={"description": "Caută fișiere", "prompt": "găsește config-ul"})
    assert hook(alt, inv) is None and hook(alt, inv) is None


def test_intrare_stricata_sau_fara_git_iese_0_fara_nimic(tmp_path):
    inv = tmp_path / "inv"
    assert hook({"tool_name": "Bash"}, inv) is None
    assert hook(bash(tmp_path / "nu-exista", SUITA), inv) is None


# ---------- notele reviziei (PR #88) ----------
def test_fisierul_nou_modificat_nu_e_aceeasi_amprenta(repo, tmp_path):
    inv = tmp_path / "inv"
    (repo / "test_nou.py").write_text("a\n")
    assert hook(bash(repo, SUITA), inv) is None
    (repo / "test_nou.py").write_text("b\n")                                     # neurmărit, conținut schimbat
    assert hook(bash(repo, SUITA), inv) is None


@pytest.mark.parametrize("cmd", [
    'git commit -m "nu repeta pytest; gata"', "pip install pytest", "uv run --with pytest ruff check",
    "python3 -m pytest --collect-only", "python3 -m pytest -m slow", "pytest --lf", "pytest tests",
    "echo pytest", "grep -n pytest pytest.ini"])
def test_comenzile_care_nu_ruleaza_toata_suita_nu_se_socotesc(repo, tmp_path, cmd):
    inv = tmp_path / "inv"
    assert hook(bash(repo, cmd), inv) is None and hook(bash(repo, cmd), inv) is None


@pytest.mark.parametrize("cmd", [
    "pytest --cov=src/ --junitxml=out/x.xml", "python3 -B -m pytest -q -p no:cacheprovider 2>&1 | tail -3",
    "INVATARE_DIR=/tmp/x uv run pytest -x", "py.test --rootdir sub/dir"])
def test_suita_completa_cu_optiuni_cu_cale_e_tot_suita(repo, tmp_path, cmd):
    inv = tmp_path / "inv"
    assert hook(bash(repo, cmd), inv) is None
    assert hook(bash(repo, cmd), inv)["permissionDecision"] == "deny"


def test_cd_cu_ghilimele_si_variabile(tmp_path, monkeypatch):
    r = tmp_path / "cu spatiu"
    r.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=r, check=True)
    inv = tmp_path / "inv"
    cmd = f'cd "{r}" && pytest'
    assert hook(bash(tmp_path, cmd), inv) is None and hook(bash(tmp_path, cmd), inv)["permissionDecision"] == "deny"


def test_revizori_paraleli_cu_alt_scop_trec_iar_task_e_tot_agent(repo, tmp_path):
    inv = tmp_path / "inv"
    a = {"session_id": "s1", "cwd": str(repo), "tool_name": "Task",
         "tool_input": {"description": "Review: corectitudine", "prompt": "diff"}}
    b = dict(a, tool_input={"description": "Review: securitate", "prompt": "diff"})
    assert hook(a, inv) is None and hook(b, inv) is None
    assert hook(a, inv)["permissionDecision"] == "deny"
    c = dict(a, tool_input={"description": "Implementează", "prompt": "address review comments"})
    assert hook(c, inv) is None and hook(c, inv) is None                        # „review” doar în prompt


def test_refuzul_ajunge_si_cu_pipe_in_cp1252(repo, tmp_path):
    """Pe Windows (stdout cp1252, fără `fcntl`) hook-ul ieșea fără nimic: a doua suită trecea. PYTHONIOENCODING=cp1252
    reproduce pagina de cod pe orice sistem."""
    env = {**os.environ, "INVATARE_DIR": str(tmp_path / "inv"), "PYTHONIOENCODING": "cp1252"}
    env.pop("INVATARE_OPRIT", None)
    iesiri = [subprocess.run([sys.executable, "-B", str(DIR / "hook_repetare.py")],
                             input=json.dumps(bash(repo, SUITA)).encode(), capture_output=True, env=env, timeout=30)
              for _ in range(2)]
    assert [p.returncode for p in iesiri] == [0, 0] and iesiri[0].stdout == b""
    o = json.loads(iesiri[1].stdout.decode("utf-8"))["hookSpecificOutput"]
    assert o["permissionDecision"] == "deny" and "același" in o["permissionDecisionReason"]
