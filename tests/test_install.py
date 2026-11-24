"""install.sh pe un HOME temporar: leagă skill-urile, înregistrează hook-ul o singură dată, nu strică nimic."""
import json
import os
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent


def instaleaza(home):
    return subprocess.run(["bash", str(REPO / "install.sh")], env={**os.environ, "HOME": str(home)},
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
    assert hookuri(tmp_path) == ["python3 ~/.claude/skills/superboris/superboris_hook.py"]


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
    assert hookuri(tmp_path) == ["echo alt-hook", "python3 ~/.claude/skills/superboris/superboris_hook.py"]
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
