"""livrare.py cap-coadă pe un git și un gh falși (fără rețea, fără repo real): ce comenzi pleacă, în ce ordine, cu
ce cod de ieșire și ce mesaje. Fiecare `test_bug_*` reproduce un defect găsit la revizia superboris_revizie."""
import json
import subprocess
import sys
import types
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
import livrare  # noqa: E402


@pytest.fixture(autouse=True)
def _fara_fixarea_reala(tmp_path, monkeypatch):
    """Cât rulează un `/test-ab`, `~/.claude/superboris-fixat.json` există; testele nu-l citesc (revizia PR #96)."""
    monkeypatch.setattr(livrare, "FIXARE", tmp_path / "superboris-fixat.json")

SHA, MERGE = "a" * 40, "c" * 40
MAN = livrare.MANIFEST
PYTEST = f"{sys.executable} -B -m pytest"


class Fals:
    """subprocess.run al lui livrare.py: răspunde după comanda întreagă; cheia `inst:<comanda>` e pentru copia
    instalată (cwd = folderul ei). Comenzile necunoscute ies cu 0, fără ieșire."""

    def __init__(self, wt, inst):
        self.wt, self.inst, self.trimise = wt, inst, []
        pr = {"number": 7, "state": "OPEN", "isDraft": True, "headRefOid": SHA, "baseRefName": "main",
              "comments": [{"body": f"## Revizie independentă\n\nRevizuit: {SHA}\n"}]}
        self.r = {
            "git branch --show-current": "rev", "inst:git branch --show-current": "main",
            "gh pr view --json number,state,isDraft,comments,headRefOid,baseRefName": json.dumps(pr),
            "git rev-parse HEAD": SHA, "git rev-list --count HEAD..origin/main": "0",
            "git diff --no-color --no-ext-diff origin/main...HEAD": "+++ b/x.py\n+x = 1",
            f"git show origin/main:{MAN}": '{"version": "0.2.39"}',
            "git rev-parse --path-format=absolute --git-common-dir": str(inst / ".git"),
            "inst:git rev-list --count origin/main..main": "0",
            PYTEST: (0, "9 passed"),
            "gh pr view 7 --json mergeCommit": json.dumps({"mergeCommit": {"oid": MERGE}}),
            "gh pr view 7 --json baseRefName --jq .baseRefName": "main",
            f"inst:git show {MERGE}:{MAN}": '{"version": "0.2.40"}',
            "inst:git rev-parse v0.2.40^{commit}": MERGE,
        }

    def __call__(self, cmd, cwd=None, **kw):
        c = " ".join(str(x) for x in cmd)
        la_inst = cwd is not None and Path(cwd).resolve() == self.inst
        self.trimise.append(("inst:" if la_inst else "") + c)
        r = self.r.get("inst:" + c) if la_inst and "inst:" + c in self.r else self.r.get(c, "")
        rc, out = r if isinstance(r, tuple) else (0, r)
        return subprocess.CompletedProcess(cmd, rc, out, "eroare falsă\n" if rc else "")


@pytest.fixture
def f(tmp_path, monkeypatch):
    wt, inst = tmp_path / "wt", (tmp_path / "inst").resolve()
    (wt / MAN).parent.mkdir(parents=True)
    (wt / MAN).write_text('{"name": "superboris", "version": "0.2.40"}', encoding="utf-8")
    inst.mkdir()
    monkeypatch.setattr(livrare, "REPO", wt)
    fals = Fals(wt, inst)
    monkeypatch.setattr(livrare, "subprocess", types.SimpleNamespace(run=fals))
    monkeypatch.chdir(tmp_path)                       # `incheie` face chdir: monkeypatch îl readuce
    return fals


def iesire(a):
    with pytest.raises(SystemExit) as e:
        livrare.main(a)
    return str(e.value.code)


def pr(fals, **x):
    p = json.loads(fals.r["gh pr view --json number,state,isDraft,comments,headRefOid,baseRefName"])
    fals.r["gh pr view --json number,state,isDraft,comments,headRefOid,baseRefName"] = json.dumps({**p, **x})


# ---------- defectele ----------
def test_bug_fisier_mare_cu_nume_cu_diacritice_e_gasit(tmp_path):
    for c in (["init", "-q"], ["config", "core.quotePath", "true"]):   # implicitul git: nume non-ASCII între ghilimele
        subprocess.run(["git", *c], cwd=tmp_path, check=True)
    (tmp_path / "mare.bin").write_text("x" * 50)
    (tmp_path / "arhivă_mare.bin").write_text("x" * 50)
    subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
    assert sorted(livrare.fisiere_mari(tmp_path, limita=10)) == ["arhivă_mare.bin", "mare.bin"]


def test_bug_arhiva_peste_un_fisier_existent_e_refuzata_inainte_de_merge(f, tmp_path):
    (tmp_path / "ocupat").write_text("nu e folder")
    p = livrare.probleme(json.loads(f.r["gh pr view --json number,state,isDraft,comments,headRefOid,baseRefName"]),
                         tmp_path / "ocupat")
    assert any("nu pot scrie arhiva" in x for x in p), p       # înainte: trecea, iar mkdir pica după merge


@pytest.fixture
def diff_real(f, tmp_path, monkeypatch):
    """Un repo git real în care ramura adaugă un secret fals peste `origin/main`. Doar comanda `git diff` a lui
    livrare.py ajunge la git-ul real, cu argumentele ei; configurația vine numai din mediu."""
    g = tmp_path / "g"
    g.mkdir()
    (tmp_path / "gitconfig").write_text("")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    for v in ("GIT_CONFIG_COUNT", "GIT_CONFIG_KEY_0", "GIT_CONFIG_VALUE_0", "GIT_EXTERNAL_DIFF"):
        monkeypatch.delenv(v, raising=False)

    def git(*c):
        subprocess.run(["git", "-c", "user.name=test", "-c", "user.email=test@example.invalid", *c], cwd=g,
                       check=True, capture_output=True)
    git("init", "-q")
    (g / "x.py").write_text("x = 1\n")
    git("add", ".")
    git("commit", "-qm", "baza")
    git("update-ref", "refs/remotes/origin/main", "HEAD")
    (g / "x.py").write_text("x = 1\ncheie = 'sk-ant-" + "a" * 30 + "'\n")
    git("commit", "-qam", "ramura")

    def run(cmd, cwd=None, **kw):
        return subprocess.run(cmd, cwd=g, **kw) if tuple(cmd[:2]) == ("git", "diff") else f(cmd, cwd, **kw)
    monkeypatch.setattr(livrare, "subprocess", types.SimpleNamespace(run=run))
    return lambda: livrare.probleme(json.loads(f.r["gh pr view --json number,state,isDraft,comments,headRefOid,baseRefName"]),
                                    None)


def test_secretul_din_diff_e_gasit_fara_configuratie(diff_real):
    assert [x for x in diff_real() if "secret în diff" in x], "controlul: fără configurație, secretul e găsit"


def test_bug_secret_in_diff_e_gasit_si_cu_diff_colorat_sau_extern(diff_real, monkeypatch):
    for cheie in ("color.diff=always", "diff.external=true"):
        k, v = cheie.split("=")
        monkeypatch.setenv("GIT_CONFIG_COUNT", "1")
        monkeypatch.setenv("GIT_CONFIG_KEY_0", k)
        monkeypatch.setenv("GIT_CONFIG_VALUE_0", v)
        assert [x for x in diff_real() if "secret în diff" in x], cheie   # înainte: 0 găsite
    monkeypatch.delenv("GIT_CONFIG_COUNT")
    monkeypatch.setenv("GIT_EXTERNAL_DIFF", "true")
    assert [x for x in diff_real() if "secret în diff" in x], "GIT_EXTERNAL_DIFF=true"


# copia instalată: `git status` fără istoricul băncii, pe care livrare.py îl judecă separat (0.5.8)
STATUS_INST = f"inst:git status --porcelain -- . :(exclude){livrare.ISTORIC}"


# ---------- livrarea întreagă ----------
def test_proba_nu_schimba_nimic_si_spune_ca_e_gata(f, capsys):
    livrare.main(["--proba"])
    out = capsys.readouterr().out
    assert "gata de livrare: PR #7" in out and "draft" in out and "teste: 9 passed" in out
    assert not [c for c in f.trimise if c.startswith(("gh api -X PUT", "gh pr ready", "git push", "git tag v"))]
    assert "git fetch -q origin" in f.trimise and PYTEST in f.trimise


def test_livrarea_imbina_eticheteaza_arhiveaza_si_sterge_worktree_ul(f, tmp_path, capsys):
    z = tmp_path / "livr"
    livrare.main(["--zip", str(z)])
    t = f.trimise
    ordine = ["gh pr ready 7", f"gh api -X PUT repos/{{owner}}/{{repo}}/pulls/7/merge -f merge_method=squash -f sha={SHA}", "inst:git pull -q --ff-only",
              f"inst:git tag v0.2.40 {MERGE}", "inst:git push -q origin v0.2.40",
              f"inst:git archive --format=zip --prefix=superboris/ -o {z.resolve() / 'superboris-v0.2.40.zip'} v0.2.40",
              f"inst:git worktree remove {f.wt}", "inst:git branch -d rev", "inst:git push -q origin --delete rev"]
    assert [c for c in t if c in ordine] == ordine
    assert z.is_dir() and Path.cwd() == f.inst
    out = capsys.readouterr().out
    assert "instalat: v0.2.40" in out and "arhivă:" in out and "șters: worktree-ul" in out


def test_un_pr_care_nu_e_draft_nu_e_marcat_gata(f):
    pr(f, isDraft=False)
    livrare.main([])
    assert "gh pr ready 7" not in f.trimise and f"gh api -X PUT repos/{{owner}}/{{repo}}/pulls/7/merge -f merge_method=squash -f sha={SHA}" in f.trimise


def test_toate_problemele_se_spun_odata_si_nimic_nu_se_imbina(f, tmp_path):
    f.r.update({"git status --porcelain": " M x.py", "git rev-parse HEAD": "b" * 40,
                "git rev-list --count HEAD..origin/main": "2",
                "git diff --no-color --no-ext-diff origin/main...HEAD": "+cheie = 'sk-ant-" + "a" * 30 + "'",
                f"git show origin/main:{MAN}": '{"version": "0.2.40"}', "git tag -l v0.2.40": "v0.2.40",
                STATUS_INST: "?? nou", PYTEST: (1, "1 failed")})
    msg = iesire([])
    for x in ("NU se livrează", "schimbări necomise", "nu e cea urcată", "main a avansat",
              "secret în diff", "versiunea nu a crescut", "eticheta v0.2.40 există", "revizie independentă",
              "copia instalată", "testele pică"):
        assert x in msg, x
    assert not [c for c in f.trimise if "/merge" in c]


def test_copia_instalata_cu_commituri_neurcate_sau_chiar_ea_e_refuzata(f):
    f.r["inst:git rev-list --count origin/main..main"] = "1"
    assert "nu sunt pe GitHub" in livrare.instalata_curata(f.inst)
    f.r["inst:git branch --show-current"] = "alta"
    assert "nu e pe main" in livrare.instalata_curata(f.inst)
    assert "nu din copia instalată" in livrare.instalata_curata(f.wt)


@pytest.mark.parametrize("ramura", ["main", ""])
def test_de_pe_main_sau_fara_ramura_nu_se_livreaza(f, ramura):
    f.r["git branch --show-current"] = ramura
    assert "nu de pe main" in iesire([])
    assert "gh pr view --json number,state,isDraft,comments,headRefOid,baseRefName" not in f.trimise


def test_fara_remote_se_opreste_la_fetch_cu_mesajul_lui_git(f):
    f.r["git fetch -q origin"] = (128, "")
    msg = iesire(["--proba"])
    assert msg.startswith("a eșuat: git fetch -q origin") and "eroare falsă" in msg


def test_un_pr_inchis_nu_se_livreaza(f):
    pr(f, state="CLOSED")
    assert "nu e deschis (CLOSED)" in iesire([])


def test_un_pr_cu_alta_baza_nu_se_imbina(f):
    pr(f, baseRefName="develop")
    assert "nu main" in iesire([])
    assert not [c for c in f.trimise if "/merge" in c]


def test_un_pr_cu_baza_schimbata_in_timpul_testelor_nu_se_imbina(f):
    f.r["gh pr view 7 --json baseRefName --jq .baseRefName"] = "develop"
    assert "nu main" in iesire([])
    assert PYTEST in f.trimise
    assert not [c for c in f.trimise if "/merge" in c]


def test_argumentele_gresite_si_ajutorul(f, capsys):
    assert "livrare.py" in iesire(["--zip"])
    livrare.main(["-h"])
    assert "--proba" in capsys.readouterr().out
    assert f.trimise == []


def test_un_pr_deja_imbinat_doar_termina_livrarea(f, capsys):
    pr(f, state="MERGED")
    f.r["inst:git tag -l v0.2.40"] = "v0.2.40"                  # eticheta pusă la rularea oprită
    f.r["inst:git branch -d rev"] = (1, "")
    livrare.main([])
    out = capsys.readouterr().out
    assert "e deja îmbinat" in out and "ramura locală rev a rămas" in out
    assert not [c for c in f.trimise if c.startswith(("gh api -X PUT", "inst:git tag v"))]
    assert "inst:git push -q origin v0.2.40" in f.trimise and PYTEST not in f.trimise


def test_dupa_merge_fara_commit_de_merge_sau_cu_eticheta_straina_se_opreste(f):
    pr(f, state="MERGED")
    f.r["gh pr view 7 --json mergeCommit"] = json.dumps({"mergeCommit": None})
    assert "nu arată încă commit-ul de merge" in iesire([])
    f.r["gh pr view 7 --json mergeCommit"] = json.dumps({"mergeCommit": {"oid": MERGE}})
    f.r["inst:git rev-parse v0.2.40^{commit}"] = "d" * 40
    assert "arată spre alt commit" in iesire([])
    assert "inst:git push -q origin v0.2.40" not in f.trimise
    f.r[STATUS_INST] = " M x"
    assert "PR-ul e îmbinat, dar copia instalată" in iesire([])


def test_un_repo_public_se_livreaza(f, capsys):
    """Repo-ul e public din 18.12.2026: vizibilitatea nu mai e un motiv de refuz și nici nu se mai cere."""
    f.r["gh repo view --json visibility -q .visibility"] = "PUBLIC"
    livrare.main(["--proba"])
    assert "gata de livrare" in capsys.readouterr().out
    assert not [c for c in f.trimise if c.startswith("gh repo view")]
