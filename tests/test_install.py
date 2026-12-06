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


def _cale_uv_rapid():
    """Un wrapper `uv` în PATH-ul testelor care răspunde instantaneu la proba `uv run --quiet --script` din install.sh,
    ca cele ~20 de rulări ale lui install.sh să nu pornească de fiecare dată un subproces uv + python."""
    real = shutil.which("uv")
    if not real or os.name == "nt":
        return os.environ["PATH"]
    import tempfile
    d = Path(tempfile.mkdtemp(prefix="uv-test-"))
    w = d / "uv"
    w.write_text(f'#!/bin/sh\n[ "$1" = run ] && [ "$2" = --quiet ] && exit 0\nexec "{real}" "$@"\n', encoding="utf-8")
    w.chmod(0o755)
    return f"{d}{os.pathsep}{os.environ['PATH']}"


_PATH_RAPID = _cale_uv_rapid()


def fara_uv():
    """PATH-ul de acum fără folderele în care e `uv`."""
    return os.pathsep.join(d for d in os.environ["PATH"].split(os.pathsep) if not Path(d, "uv").exists())


def instaleaza(home, path=None):
    return subprocess.run(["bash", str(REPO / "install.sh")],
                          env={**os.environ, "HOME": str(home), "PATH": path if path is not None else _PATH_RAPID},
                          capture_output=True, text=True, encoding="utf-8")


def legatura(p):
    """Legătură simbolică sau, pe Windows fără Developer Mode, joncțiune (install.sh o face când nu poate legătura)."""
    return p.is_symlink() or (os.name == "nt" and p.is_junction())


def hookuri(home, ev="UserPromptSubmit"):
    d = json.loads((home / ".claude" / "settings.json").read_text(encoding="utf-8"))
    return [h["command"] for g in d["hooks"][ev] for h in g["hooks"]]


def _cu_garda(h):
    f = f'$HOME/.claude/skills/invatare/hook_{h}.py'
    return f'[ -f "{f}" ] && python3 "{f}" || exit 0'


PROMPT = [COMANDA, _cu_garda("prompt")]   # hook-ul superboris (cu uv sau python3) + cel al învățării
STOP = _cu_garda("stop")
START = _cu_garda("start")


def test_instalare_pe_o_masina_goala(tmp_path):
    r = instaleaza(tmp_path)
    assert r.returncode == 0, r.stderr
    for s in ("graf", "superboris", "invatare"):
        leg = tmp_path / ".claude" / "skills" / s
        assert legatura(leg) and leg.resolve() == (REPO / s).resolve()
        assert (leg / "SKILL.md").exists()
    assert hookuri(tmp_path) == PROMPT


def test_hook_urile_invatarii_au_forma_ceruta(tmp_path):
    assert instaleaza(tmp_path).returncode == 0
    d = json.loads((tmp_path / ".claude" / "settings.json").read_text(encoding="utf-8"))["hooks"]
    assert hookuri(tmp_path, "Stop") == [STOP] and hookuri(tmp_path, "SessionStart") == [START]
    assert d["SessionStart"][0]["matcher"] == "startup" and "matcher" not in d["Stop"][0]
    (rep,) = [g for g in d["PreToolUse"] if "hook_repetare.py" in g["hooks"][0]["command"]]   # L60, nivelul 3
    assert rep["matcher"] == "Bash|Agent|Task" and rep["hooks"][0]["command"].endswith("|| exit 0")
    for ev in ("Stop", "SessionStart", "UserPromptSubmit", "PreToolUse"):
        for g in d[ev]:
            assert all(h["type"] == "command" and h["timeout"] == 10 for h in g["hooks"])


def test_a_doua_rulare_nu_schimba_nimic(tmp_path):
    assert instaleaza(tmp_path).returncode == 0
    inainte = (tmp_path / ".claude" / "settings.json").read_text(encoding="utf-8")
    r = instaleaza(tmp_path)
    assert r.returncode == 0 and "ok:" in r.stdout
    assert (tmp_path / ".claude" / "settings.json").read_text(encoding="utf-8") == inainte
    assert len(hookuri(tmp_path)) == 2 and len(hookuri(tmp_path, "Stop")) == 1 and len(hookuri(tmp_path, "SessionStart")) == 1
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
    assert d["model"] == "opus" and d["permissions"] == vechi["permissions"]
    assert hookuri(tmp_path) == ["echo alt-hook", *PROMPT]
    assert hookuri(tmp_path, "Stop") == ["echo stop", STOP] and d["hooks"]["Stop"][0] == vechi["hooks"]["Stop"][0]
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


@pytest.mark.parametrize("ev", ["UserPromptSubmit", "PreToolUse"])
@pytest.mark.parametrize("intrari", ["invalid", [None], [{"hooks": [{"type": "command", "command": None}]}]])
def test_un_hook_invalid_opreste_instalarea_inainte_de_legaturi(tmp_path, monkeypatch, ev, intrari):
    monkeypatch.setenv("PYTHONOPTIMIZE", "1")
    c = tmp_path / ".claude"
    c.mkdir()
    original = json.dumps({"hooks": {ev: intrari}})
    (c / "settings.json").write_text(original, encoding="utf-8")
    r = instaleaza(tmp_path)
    assert r.returncode != 0 and "settings.json" in r.stderr and "Traceback" not in r.stderr
    assert not (c / "skills").exists()
    assert (c / "settings.json").read_text(encoding="utf-8") == original


def test_destinatia_tarzie_blocata_nu_lasa_legaturi_partiale(tmp_path):
    skills = tmp_path / ".claude" / "skills"
    (skills / "invatare").mkdir(parents=True)
    r = instaleaza(tmp_path)
    assert r.returncode != 0 and "refuz" in r.stderr
    assert not any(legatura(skills / s) for s in ("graf", "superboris"))


@pytest.mark.skipif(os.name == "nt", reason="proba folosește o legătură simbolică POSIX")
def test_reverifica_tinta_daca_apare_dupa_inceperea_instalarii(tmp_path):
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    mkdir = bin_ / "mkdir"
    mkdir.write_text(
        '#!/bin/sh\nset -e\ncommand -p mkdir "$@"\nln -s /alta-instalare "$HOME/.claude/skills/graf"\n',
        encoding="utf-8",
    )
    mkdir.chmod(0o755)
    r = instaleaza(tmp_path, f"{bin_}{os.pathsep}{_PATH_RAPID}")
    assert r.returncode != 0 and "spre altceva" in r.stderr
    assert not legatura(tmp_path / ".claude" / "skills" / "superboris")


def test_settings_care_nu_e_json_opreste_instalarea_inainte_de_orice_schimbare(tmp_path):
    c = tmp_path / ".claude"
    c.mkdir()
    (c / "settings.json").write_text('{ // comentariu\n  "model": "opus" }', encoding="utf-8")
    r = instaleaza(tmp_path)
    assert r.returncode != 0 and "settings.json" in r.stderr and "Traceback" not in r.stderr
    assert not any((c / "skills" / s).exists() for s in ("graf", "superboris", "invatare"))
    assert (c / "settings.json").read_text(encoding="utf-8").startswith("{ // comentariu")


def test_a_doua_rulare_cu_hook_urile_existente_nu_schimba_nimic_si_nu_face_copie(tmp_path):
    c = tmp_path / ".claude"
    c.mkdir()
    (c / "settings.json").write_text(json.dumps({"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "echo stop"}]}]}}),
                                     encoding="utf-8")
    assert instaleaza(tmp_path).returncode == 0
    dupa_prima = (c / "settings.json").read_text(encoding="utf-8")
    copii = sorted(c.glob("settings.json.bak-superboris-*"))
    r = instaleaza(tmp_path)
    assert r.returncode == 0 and "adăugat" not in r.stdout and "copie" not in r.stdout
    assert (c / "settings.json").read_text(encoding="utf-8") == dupa_prima
    assert sorted(c.glob("settings.json.bak-superboris-*")) == copii and len(copii) == 1


@pytest.mark.skipif(not shutil.which("uv") or os.name == "nt", reason="cere wrapper-ul POSIX uv")
def test_proba_uv_nu_depinde_de_scriitorul_dintr_un_pipe(tmp_path, monkeypatch):
    startup = tmp_path / "bash-env"
    startup.write_text(
        "echo() { if [ \"$*\" = '{\"prompt\": \"\"}' ]; then return 141; fi; builtin echo \"$@\"; }\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("BASH_ENV", str(startup))
    home = tmp_path / "home"
    assert instaleaza(home).returncode == 0
    assert f"uv run --script {HOOK}" in hookuri(home)


def test_un_hook_al_invatarii_deja_prezent_nu_se_dubleaza(tmp_path):
    c = tmp_path / ".claude"
    c.mkdir()
    propriu = 'py "/altundeva/invatare/hook_stop.py"'
    (c / "settings.json").write_text(json.dumps({"hooks": {"Stop": [{"hooks": [{"type": "command", "command": propriu}]}]}}),
                                     encoding="utf-8")
    assert instaleaza(tmp_path).returncode == 0
    assert hookuri(tmp_path, "Stop") == [propriu] and hookuri(tmp_path, "SessionStart") == [START]


def test_fara_uv_hook_ul_porneste_cu_python3(tmp_path):
    r = instaleaza(tmp_path, fara_uv())
    assert r.returncode == 0, r.stderr
    assert hookuri(tmp_path) == [f"python3 {HOOK}", PROMPT[1]]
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
    assert hookuri(tmp_path) == [f"uv run --script {HOOK}", f"/opt/py/bin/python {HOOK}", PROMPT[1]]
    assert "schimbat:" in r.stdout and len(list(c.glob("settings.json.bak-superboris-*"))) == 1
    assert "Bash(uv run --script ~/.claude/skills/graf/scripts/graf.py *)" in r.stdout
    r = instaleaza(tmp_path)                                    # a doua oară: nimic de schimbat
    assert "ok:" in r.stdout and len(hookuri(tmp_path)) == 3


# ---------- skill-ul oficial herdr ----------
def cu_herdr_fals(tmp_path, text="---\nname: herdr\n---\n# Herdr\n"):
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    h = bin_ / "herdr"
    h.write_text(f"#!/bin/sh\n[ \"$1\" = --skill ] && printf '%s' '{text}'\n", encoding="utf-8")
    h.chmod(0o755)
    return {**os.environ, "HOME": str(tmp_path / "home"), "PATH": f"{bin_}{os.pathsep}{_PATH_RAPID}"}


def ruleaza(env):
    return subprocess.run(["bash", str(REPO / "install.sh")], env=env, capture_output=True, text=True, encoding="utf-8")


@pytest.mark.skipif(os.name == "nt", reason="scriptul herdr fals e un script sh")
def test_skill_ul_oficial_herdr_e_scris_si_legat(tmp_path):
    env = cu_herdr_fals(tmp_path)
    r = ruleaza(env)
    assert r.returncode == 0, r.stderr
    leg = tmp_path / "home" / ".claude" / "skills" / "herdr"
    assert legatura(leg) and (leg / "SKILL.md").read_text(encoding="utf-8").startswith("---\nname: herdr")
    aliases = set((tmp_path / "home" / ".agents" / "skills").glob("superboris-*"))
    r = ruleaza(env)
    assert r.returncode == 0 and f"ok:     {leg}" in r.stdout
    assert set((tmp_path / "home" / ".agents" / "skills").glob("superboris-*")) == aliases
    assert len(aliases) == 6 and all(legatura(p) for p in aliases)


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
    cale = os.pathsep.join(d for d in _PATH_RAPID.split(os.pathsep) if not (Path(d) / "herdr").exists())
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
    env = {**os.environ, "HOME": str(tmp_path / "home"), "PATH": f"{bin_}{os.pathsep}{_PATH_RAPID}"}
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


def test_repo_fara_invatare_nu_leaga_si_nu_inregistreaza_nimic(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    for f in ("install.sh",):
        (repo / f).write_text((REPO / f).read_text(encoding="utf-8"), encoding="utf-8")
    for s in ("graf", "superboris"):
        (repo / s).mkdir()
    home = tmp_path / "home"
    home.mkdir()
    r = subprocess.run(["bash", str(repo / "install.sh")], env={**os.environ, "HOME": str(home)},
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode != 0 and "invatare/hook_stop.py" in r.stderr
    assert not (home / ".claude").exists()


@pytest.mark.parametrize("h", ["stop", "start", "prompt"])
def test_hook_cu_legatura_atarnata_iese_0(tmp_path, h):
    """Ținta legăturii lipsește: fără gardă python ar ieși cu 2 (exit 2 pe Stop = blocare)."""
    comanda = {"stop": STOP, "start": START, "prompt": PROMPT[1]}[h]
    (tmp_path / ".claude" / "skills").mkdir(parents=True)
    os.symlink(tmp_path / "nu-exista", tmp_path / ".claude" / "skills" / "invatare")
    r = subprocess.run(["sh", "-c", comanda], env={**os.environ, "HOME": str(tmp_path)}, input="{}",
                       capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout == "" and r.stderr == ""
    fara = subprocess.run(["sh", "-c", comanda.split(" && ")[1].split(" || ")[0]], env={**os.environ, "HOME": str(tmp_path)},
                          input="{}", capture_output=True, text=True)
    assert fara.returncode == 2                      # fără gardă: exact defectul


@pytest.mark.skipif(os.name == "nt", reason="uv-ul fals e un script sh")
def test_un_uv_care_nu_porneste_hook_ul_lasa_python3(tmp_path):
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    (bin_ / "uv").write_text("#!/bin/sh\necho 'error: no interpreter found' >&2\nexit 2\n", encoding="utf-8")
    (bin_ / "uv").chmod(0o755)
    r = instaleaza(tmp_path / "home", f"{bin_}{os.pathsep}{fara_uv()}")
    assert r.returncode == 0, r.stderr
    assert hookuri(tmp_path / "home") == [f"python3 {HOOK}", PROMPT[1]]


def test_profile_aliases_install_in_all_present_clients(tmp_path):
    (tmp_path / ".agents").mkdir()
    (tmp_path / ".gemini").mkdir()
    p = instaleaza(tmp_path)
    assert p.returncode == 0, p.stderr
    for target in (".claude/skills", ".agents/skills", ".gemini/config/skills"):
        for family in ("claude", "codex", "agy"):
            for suffix in ("", "-rex"):
                alias = f"superboris-{family}{suffix}"
                f = tmp_path / target / alias / "SKILL.md"
                assert f.is_file() and f"name: {alias}\n" in f.read_text(encoding="utf-8")
