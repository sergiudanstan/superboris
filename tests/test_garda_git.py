"""Revizia PR #100 (0.6.9): ținta de scriere a `git` din garda dispecerului: doar ce schimbă fișiere, doar fișierele atinse."""
import importlib.util
import json
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parent.parent / "superboris" / "garda_dispecer.py"
spec = importlib.util.spec_from_file_location("garda_dispecer", HOOK)
garda = importlib.util.module_from_spec(spec)
spec.loader.exec_module(garda)


def t(*args):
    return garda.tinte_comanda(["git", list(args)])


# (argumente git, ținte așteptate)
CAZURI = [
    # ramură nouă pe HEAD: arborele nu se schimbă
    (["checkout", "-b", "x"], []), (["checkout", "-B", "x"], []), (["switch", "-c", "x"], []),
    (["switch", "-C", "x"], []), (["checkout", "-bx"], []), (["switch", "--create", "x"], []),
    (["checkout", "--orphan", "x"], []), (["checkout", "-q", "-b", "x"], []), (["switch", "--create=x"], []),
    # cu punct de pornire sau alt commit: fișierele se schimbă
    (["checkout", "-b", "x", "origin/main"], ["."]), (["switch", "-c", "x", "origin/main"], ["."]),
    (["checkout", "-B", "x", "v1"], ["."]), (["switch", "x"], ["."]), (["checkout", "x"], ["."]),
    (["switch", "-"], ["."]), (["checkout", "-f", "x"], ["."]), (["checkout", "-p"], ["."]),
    (["checkout", "."], ["."]), (["switch", "-c", "x", "-t", "origin/x"], ["."]),
    # căi
    (["checkout", "--", "f"], ["f"]), (["checkout", "--", "a", "b"], ["a", "b"]), (["checkout", "ref", "--", "f"], ["f"]),
    (["checkout", "-b", "x", "--", "f"], ["f"]),
    (["restore", "f"], ["f"]), (["restore", "-s", "HEAD~1", "f"], ["f"]), (["restore", "--source=HEAD", "a", "b"], ["a", "b"]),
    (["restore", "--staged", "--worktree", "f"], ["f"]), (["restore", "-SW", "f"], ["f"]), (["restore", "."], ["."]),
    (["restore", "--staged", "f"], []), (["restore", "-S", "f"], []), (["restore", "-s", "HEAD", "--staged", "f"], []),
    (["reset"], []), (["reset", "HEAD~1"], []), (["reset", "--soft", "HEAD~1"], []), (["reset", "--mixed"], []),
    (["reset", "--", "f"], []), (["reset", "--hard"], ["."]), (["reset", "--hard", "HEAD~1"], ["."]),
    (["reset", "--merge"], ["."]), (["reset", "--keep", "x"], ["."]),
    (["stash"], ["."]), (["stash", "pop"], ["."]), (["stash", "apply"], ["."]), (["stash", "push", "-m", "list"], ["."]),
    (["stash", "-u"], ["."]), (["stash", "list"], []), (["stash", "show", "-p"], []), (["stash", "drop"], []),
    (["rm", "--cached", "f"], []), (["rm", "-r", "--cached", "d"], []), (["rm", "-n", "f"], []), (["rm", "f"], ["f"]),
    (["rm", "-rf", "a", "b"], ["a", "b"]), (["rm", "--", "f"], ["f"]),
    (["mv", "a", "b"], ["a", "b"]), (["mv", "-f", "a", "b"], ["a", "b"]), (["mv", "-n", "a", "b"], []),
    (["clean", "-n"], []), (["clean", "-nd"], []), (["clean", "--dry-run"], []), (["clean", "-fd"], ["."]),
    (["worktree", "add", "P"], ["P"]), (["worktree", "add", "-b", "br", "P", "ref"], ["P"]), (["worktree", "list"], []),
    (["branch", "-D", "x"], []), (["branch", "-m", "a", "b"], []), (["tag", "v1"], []), (["tag", "-d", "v1"], []),
    (["commit", "-m", "x"], []), (["commit", "-am", "x"], []), (["add", "f"], []), (["add", "-A"], []), (["push"], []),
    (["push", "-u", "origin", "x"], []), (["fetch"], []), (["status"], []), (["diff"], []), (["log"], []),
]


@pytest.mark.parametrize("args,asteptat", CAZURI, ids=[" ".join(a) for a, _ in CAZURI])
def test_git_tinte(args, asteptat):
    assert t(*args) == asteptat


# cu `-C DIR` ca bază
CU_C = [
    (["checkout", "-b", "x"], []), (["checkout", "-b", "x", "origin/main"], ["D/."]), (["switch", "x"], ["D/."]),
    (["checkout", "--", "f"], ["D/f"]), (["checkout", "ref", "--", "f"], ["D/f"]), (["restore", "f"], ["D/f"]),
    (["restore", "--staged", "f"], []), (["reset"], []), (["reset", "--hard"], ["D/."]), (["stash"], ["D/."]),
    (["stash", "list"], []), (["rm", "--cached", "f"], []), (["rm", "f"], ["D/f"]), (["mv", "a", "b"], ["D/a", "D/b"]),
    (["worktree", "add", "P"], ["D/P"]), (["clean", "-n"], []), (["commit", "-m", "x"], []),
]


@pytest.mark.parametrize("args,asteptat", CU_C, ids=[" ".join(a) for a, _ in CU_C])
def test_git_cu_baza(args, asteptat):
    assert t("-C", "D", *args) == asteptat


def decide(cmd, cwd):
    return garda.decide({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(cwd)})


def rulare(d):
    sd = d / "_graf" / "analiza"
    sd.mkdir(parents=True)
    (sd / "stare.json").write_text(json.dumps({"noduri": {"an_decizie": {"status": "ruleaza"}}, "final": None}))
    (d / "src").mkdir(exist_ok=True)
    return d


@pytest.mark.parametrize("cmd,refuzat", [
    ("git checkout -b nou", False), ("git switch -c nou", False), ("git reset", False), ("git restore --staged f", False),
    ("git stash list", False), ("git rm --cached f", False), ("git branch -D x", False),
    ("git checkout -b nou origin/main", True), ("git switch main", True), ("git checkout -- f", True), ("git restore f", True),
    ("git reset --hard", True), ("git stash", True), ("git rm f", True), ("git mv a b", True),
])
def test_git_decizie(tmp_path, cmd, refuzat):
    r = rulare(tmp_path / "rul")
    assert (decide(cmd, r) is not None) == refuzat, cmd


def test_git_in_alt_folder_permis(tmp_path):
    r = rulare(tmp_path / "rul")
    assert decide("git checkout main", tmp_path / "afara") is None
    assert decide(f"git -C {r} checkout main", tmp_path / "afara") is not None
    assert decide(f"git -C {r} checkout -b nou", tmp_path / "afara") is None
