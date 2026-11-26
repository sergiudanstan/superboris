"""install.sh pe un HOME temporar: leagă skill-urile, înregistrează hook-ul o singură dată, nu strică nimic."""
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent


HOOK = "~/.claude/skills/superboris/superboris_hook.py"
# cu uv în PATH, install.sh pornește hook-ul prin `uv run --script` (PEP 723); fără, prin `python3`
COMANDA = f"uv run --script {HOOK}" if shutil.which("uv") else f"python3 {HOOK}"


def fara_uv():
    """PATH-ul de acum fără folderele în care e `uv`."""
    return os.pathsep.join(d for d in os.environ["PATH"].split(os.pathsep) if not Path(d, "uv").exists())


def instaleaza(home, path=None):
    return subprocess.run(["bash", str(REPO / "install.sh")],
                          env={**os.environ, "HOME": str(home), "PATH": path or os.environ["PATH"]},
                          capture_output=True, text=True, encoding="utf-8")


def legatura(p):
    """Legătură simbolică sau, pe Windows fără Developer Mode, joncțiune (install.sh o face când nu poate legătura)."""
    return p.is_symlink() or (os.name == "nt" and p.is_junction())


def hookuri(home):
    d = json.loads((home / ".claude" / "settings.json").read_text(encoding="utf-8"))
    return [h["command"] for g in d["hooks"]["UserPromptSubmit"] for h in g["hooks"]]


def test_instalare_pe_o_masina_goala(tmp_path):
    r = instaleaza(tmp_path)
    assert r.returncode == 0, r.stderr
    for s in ("graf", "superboris"):
        leg = tmp_path / ".claude" / "skills" / s
        assert legatura(leg) and leg.resolve() == (REPO / s).resolve()
        assert (leg / "SKILL.md").exists()
    assert hookuri(tmp_path) == [COMANDA]


def test_a_doua_rulare_nu_schimba_nimic(tmp_path):
    assert instaleaza(tmp_path).returncode == 0
    inainte = (tmp_path / ".claude" / "settings.json").read_text(encoding="utf-8")
    r = instaleaza(tmp_path)
    assert r.returncode == 0 and "ok:" in r.stdout
    assert (tmp_path / ".claude" / "settings.json").read_text(encoding="utf-8") == inainte
    assert len(hookuri(tmp_path)) == 1
    assert not list((tmp_path / ".claude").glob("settings.json.bak-superboris-*"))   # nimic de salvat la prima scriere


def test_setarile_existente_raman_si_se_face_o_copie(tmp_path):
    c = tmp_path / ".claude"
    c.mkdir()
    vechi = {"model": "opus", "permissions": {"allow": ["Bash(ls:*)"]},
             "hooks": {"UserPromptSubmit": [{"hooks": [{"type": "command", "command": "echo alt-hook"}]}],
                       "Stop": [{"hooks": [{"type": "command", "command": "echo stop"}]}]}}
    (c / "settings.json").write_text(json.dumps(vechi), encoding="utf-8")
    assert instaleaza(tmp_path).returncode == 0
    d = json.loads((c / "settings.json").read_text(encoding="utf-8"))
    assert d["model"] == "opus" and d["permissions"] == vechi["permissions"] and d["hooks"]["Stop"] == vechi["hooks"]["Stop"]
    assert hookuri(tmp_path) == ["echo alt-hook", COMANDA]
    copii = list(c.glob("settings.json.bak-superboris-*"))
    assert len(copii) == 1 and json.loads(copii[0].read_text(encoding="utf-8")) == vechi


def test_nu_suprascrie_un_folder_existent(tmp_path):
    real = tmp_path / ".claude" / "skills" / "graf"
    real.mkdir(parents=True)
    (real / "al_meu.txt").write_text("nu mă șterge", encoding="utf-8")
    r = instaleaza(tmp_path)
    assert r.returncode != 0 and "refuz" in r.stderr
    assert (real / "al_meu.txt").read_text(encoding="utf-8") == "nu mă șterge" and not legatura(real)


@pytest.mark.skipif(os.name == "nt", reason="pe Windows legătura simbolică cere Developer Mode, iar drepturile 0600 "
                                            "nu există (st_mode nu le reflectă)")
def test_settings_legat_simbolic_ramane_legatura_si_isi_pastreaza_drepturile(tmp_path):
    c, dot = tmp_path / ".claude", tmp_path / "dotfiles"
    c.mkdir()
    dot.mkdir()
    real = dot / "settings.json"
    real.write_text(json.dumps({"model": "opus"}), encoding="utf-8")
    real.chmod(0o600)
    (c / "settings.json").symlink_to(real)
    assert instaleaza(tmp_path).returncode == 0
    assert (c / "settings.json").is_symlink() and (c / "settings.json").resolve() == real.resolve()
    assert json.loads(real.read_text(encoding="utf-8"))["model"] == "opus" and hookuri(tmp_path)
    assert real.stat().st_mode & 0o777 == 0o600


def test_settings_care_nu_e_json_opreste_instalarea_inainte_de_orice_schimbare(tmp_path):
    c = tmp_path / ".claude"
    c.mkdir()
    (c / "settings.json").write_text('{ // comentariu\n  "model": "opus" }', encoding="utf-8")
    r = instaleaza(tmp_path)
    assert r.returncode != 0 and "settings.json" in r.stderr and "Traceback" not in r.stderr
    assert not (c / "skills" / "graf").exists() and not (c / "skills" / "superboris").exists()
    assert (c / "settings.json").read_text(encoding="utf-8").startswith("{ // comentariu")


def test_fara_uv_hook_ul_porneste_cu_python3(tmp_path):
    r = instaleaza(tmp_path, fara_uv())
    assert r.returncode == 0, r.stderr
    assert hookuri(tmp_path) == [f"python3 {HOOK}"]
    assert "Bash(python3 ~/.claude/skills/graf/scripts/graf.py *)" in r.stdout
    assert "Bash(python3 -u ~/.claude/skills/graf/scripts/graf.py *)" in r.stdout   # forma din SKILL fără uv


@pytest.mark.skipif(not shutil.which("uv"), reason="cere uv")
def test_cu_uv_hook_ul_vechi_python3_trece_pe_uv_si_comanda_scrisa_de_mana_ramane(tmp_path):
    c = tmp_path / ".claude"
    c.mkdir()
    vechi = {"hooks": {"UserPromptSubmit": [
        {"hooks": [{"type": "command", "command": f"python3 {HOOK}", "timeout": 10}]},
        {"hooks": [{"type": "command", "command": f"/opt/py/bin/python {HOOK}"}]}]}}
    (c / "settings.json").write_text(json.dumps(vechi), encoding="utf-8")
    r = instaleaza(tmp_path)
    assert r.returncode == 0, r.stderr
    assert hookuri(tmp_path) == [f"uv run --script {HOOK}", f"/opt/py/bin/python {HOOK}"]
    assert "schimbat:" in r.stdout and len(list(c.glob("settings.json.bak-superboris-*"))) == 1
    assert "Bash(uv run --script ~/.claude/skills/graf/scripts/graf.py *)" in r.stdout
    r = instaleaza(tmp_path)                                    # a doua oară: nimic de schimbat
    assert "ok:" in r.stdout and len(hookuri(tmp_path)) == 2


# ---------- skill-ul oficial herdr ----------
def cu_herdr_fals(tmp_path, text="---\nname: herdr\n---\n# Herdr\n"):
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    h = bin_ / "herdr"
    h.write_text(f"#!/bin/sh\n[ \"$1\" = --skill ] && printf '%s' '{text}'\n", encoding="utf-8")
    h.chmod(0o755)
    return {**os.environ, "HOME": str(tmp_path / "home"), "PATH": f"{bin_}{os.pathsep}{os.environ['PATH']}"}


def ruleaza(env):
    return subprocess.run(["bash", str(REPO / "install.sh")], env=env, capture_output=True, text=True, encoding="utf-8")


@pytest.mark.skipif(os.name == "nt", reason="scriptul herdr fals e un script sh")
def test_skill_ul_oficial_herdr_e_scris_si_legat(tmp_path):
    env = cu_herdr_fals(tmp_path)
    r = ruleaza(env)
    assert r.returncode == 0, r.stderr
    leg = tmp_path / "home" / ".claude" / "skills" / "herdr"
    assert legatura(leg) and (leg / "SKILL.md").read_text(encoding="utf-8").startswith("---\nname: herdr")
    r = ruleaza(env)
    assert r.returncode == 0 and f"ok:     {leg}" in r.stdout


@pytest.mark.skipif(os.name == "nt", reason="scriptul herdr fals e un script sh")
def test_un_skill_herdr_existent_nu_e_atins(tmp_path):
    env = cu_herdr_fals(tmp_path)
    propriu = tmp_path / "home" / ".claude" / "skills" / "herdr"
    propriu.mkdir(parents=True)
    (propriu / "SKILL.md").write_text("al meu", encoding="utf-8")
    assert ruleaza(env).returncode == 0
    assert (propriu / "SKILL.md").read_text(encoding="utf-8") == "al meu" and not propriu.is_symlink()
    assert not (tmp_path / "home" / ".agents").exists()


def test_fara_herdr_nu_se_scrie_niciun_skill_herdr(tmp_path):
    cale = os.pathsep.join(d for d in os.environ["PATH"].split(os.pathsep) if not (Path(d) / "herdr").exists())
    r = subprocess.run(["bash", str(REPO / "install.sh")], env={**os.environ, "HOME": str(tmp_path), "PATH": cale},
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    assert not (tmp_path / ".claude" / "skills" / "herdr").exists() and "herdr" in r.stdout  # „atenție: lipsesc: herdr”


@pytest.mark.skipif(os.name == "nt", reason="scriptul herdr fals e un script sh")
def test_un_herdr_fara_skill_nu_strica_instalarea(tmp_path):
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    (bin_ / "herdr").write_text("#!/bin/sh\necho 'unknown option --skill' >&2\nexit 2\n", encoding="utf-8")
    (bin_ / "herdr").chmod(0o755)
    env = {**os.environ, "HOME": str(tmp_path / "home"), "PATH": f"{bin_}{os.pathsep}{os.environ['PATH']}"}
    r = ruleaza(env)
    assert r.returncode == 0, r.stderr
    assert "herdr --skill" in r.stdout and not (tmp_path / "home" / ".claude" / "skills" / "herdr").exists()
    assert not list((tmp_path / "home").rglob("SKILL.md.tmp"))


@pytest.mark.skipif(os.name == "nt", reason="scriptul herdr fals e un script sh")
def test_un_skill_herdr_gol_nu_se_instaleaza(tmp_path):
    env = cu_herdr_fals(tmp_path, text="")
    r = ruleaza(env)
    assert r.returncode == 0, r.stderr
    assert not (tmp_path / "home" / ".claude" / "skills" / "herdr").exists()
    assert not list((tmp_path / "home").rglob("SKILL.md*"))


@pytest.mark.skipif(os.name == "nt", reason="uv-ul fals e un script sh")
def test_un_uv_care_nu_porneste_hook_ul_lasa_python3(tmp_path):
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    (bin_ / "uv").write_text("#!/bin/sh\necho 'error: no interpreter found' >&2\nexit 2\n", encoding="utf-8")
    (bin_ / "uv").chmod(0o755)
    r = instaleaza(tmp_path / "home", f"{bin_}{os.pathsep}{fara_uv()}")
    assert r.returncode == 0, r.stderr
    assert hookuri(tmp_path / "home") == [f"python3 {HOOK}"]
