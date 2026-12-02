"""Acceptare black-box (țintă 0.6.9, runda 3) pe decide(): xargs cu producător, git, propagare în cod inline.

Scrise înainte de implementare: garda nu urmărește încă producătorul din fața lui xargs, subcomenzile git și
variabilele din codul inline. cwd = o rulare activă cu src/.
"""
import importlib.util
import json
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parent.parent / "superboris" / "garda_dispecer.py"
spec = importlib.util.spec_from_file_location("garda_dispecer", HOOK)
garda = importlib.util.module_from_spec(spec)
spec.loader.exec_module(garda)


@pytest.fixture(autouse=True)
def _sesiune_dispecer(monkeypatch):
    monkeypatch.delenv("INVATARE_OPRIT", raising=False)
    monkeypatch.delenv("SUPERBORIS_DISPECER_LIBER", raising=False)


@pytest.fixture
def rul(tmp_path):
    """O rulare activă (nod `ruleaza`) cu src/; întoarce rădăcina ei."""
    r = tmp_path / "rul"
    sd = r / "_graf" / "analiza"
    sd.mkdir(parents=True)
    (sd / "stare.json").write_text(json.dumps({"noduri": {"an_decizie": {"status": "ruleaza"}}, "final": None}))
    (r / "src").mkdir()
    (r / "src" / "a").write_text("date\n")
    return r


def verifica(cmd, cwd, refuz):
    motiv = garda.decide({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(cwd)})
    if refuz:
        assert motiv and "an_decizie" in motiv, cmd
    else:
        assert motiv is None, cmd


# (id, comanda, refuz?)
CAZURI_XARGS = [
    ("xargs_find_tmp_pyc_permis", "find /tmp -name '*.pyc' | xargs rm", False),
    ("xargs_echo_tmp_permis", "echo /tmp/a /tmp/b | xargs rm", False),
    ("xargs_find_src_refuz", "find src | xargs rm", True),
    ("xargs_ls_refuz", "ls | xargs rm", True),
    ("xargs_git_ls_files_sed_refuz", "git ls-files | xargs sed -i s/a/b/", True),
]

CAZURI_GIT = [
    ("git_checkout_b_permis", "git checkout -b x", False),
    ("git_switch_c_permis", "git switch -c x", False),
    ("git_checkout_b_origin_refuz", "git checkout -b x origin/main", True),
    ("git_switch_main_refuz", "git switch main", True),
    ("git_checkout_dd_cale_tmp_permis", "git checkout -- /tmp/r/a", False),
    ("git_restore_staged_permis", "git restore --staged src/a", False),
    ("git_restore_fisier_refuz", "git restore src/a", True),
    ("git_reset_permis", "git reset", False),
    ("git_reset_hard_refuz", "git reset --hard", True),
    ("git_stash_list_permis", "git stash list", False),
    ("git_rm_cached_permis", "git rm --cached src/a", False),
    ("git_branch_D_permis", "git branch -D x", False),
    ("git_commit_permis", "git commit -m x", False),
]

CAZURI_PROPAGARE = [
    ("py_var_cale_relativa_refuz", """python3 -c "p='src/a.py'; open(p,'w')" """, True),
    ("py_var_cale_tmp_permis", """python3 -c "p='/tmp/a'; open(p,'w')" """, False),
    ("py_var_concatenare_refuz", """python3 -c "d='src'; open(d+'/a','w')" """, True),
    ("py_var_os_path_join_tmp_permis",
     """python3 -c "import os; d='/tmp'; open(os.path.join(d,'a'),'w')" """, False),
    ("node_var_writeFileSync_refuz",
     """node -e "const p='src/a'; require('fs').writeFileSync(p,'x')" """, True),
]


@pytest.mark.parametrize("cmd,refuz", [c[1:] for c in CAZURI_XARGS], ids=[c[0] for c in CAZURI_XARGS])
def test_xargs_producator(rul, cmd, refuz):
    verifica(cmd, rul, refuz)


@pytest.mark.parametrize("cmd,refuz", [c[1:] for c in CAZURI_GIT], ids=[c[0] for c in CAZURI_GIT])
def test_git(rul, cmd, refuz):
    verifica(cmd, rul, refuz)


@pytest.mark.parametrize("cmd,refuz", [c[1:] for c in CAZURI_PROPAGARE], ids=[c[0] for c in CAZURI_PROPAGARE])
def test_propagare_cod_inline(rul, cmd, refuz):
    verifica(cmd, rul, refuz)
