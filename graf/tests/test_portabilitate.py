"""Windows (Git Bash + herdr cu panouri PowerShell): ce e altfel decât pe macOS și ce trebuie să rămână la fel.
Testele rulează pe orice sistem; cele care ating doar API-uri Windows sunt marcate. Găsite la portarea din 24.11.2026:
os.kill(pid, 0) oprea procesul, cheia codex scrisă cu `\\U` strica config.toml, panoul rămas doar cu powershell.exe
nu era recunoscut ca shell, iar căile cu `\\` din briefuri nu ajungeau întregi la un agent care lucrează în Git Bash."""
import json
import os
import subprocess
import sys
import textwrap

import pytest

import graf
from conftest import GRAF

A = {"id": "a", "tip": "mecanic", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt"}
TUI = {"kind": "vibe", "lansare": "tui", "exe": "fals", "plata": "test", "familie": "zeta", "asteapta_pornire": 1,
       "reset": "/clear"}
POWERSHELL = r"C:\WINDOWS\System32\WindowsPowerShell\v1.0\powershell.exe"


@pytest.mark.parametrize("argv0,shell", [
    ("zsh", True), ("-zsh", True), ("/bin/bash", True), (POWERSHELL, True), (r"C:\Program Files\PowerShell\7\pwsh.exe", True),
    (r"C:\Windows\system32\cmd.exe", True), (r"C:\Program Files\Git\usr\bin\bash.EXE", True),
    (r"C:\Users\eu\.local\bin\claude.exe", False), (r"C:\Users\eu\AppData\Local\agy\bin\agy.EXE", False),
    ("/usr/local/bin/codex", False), ("", False),
])
def test_shell_ul_ramas_in_panou_se_recunoaste_si_dupa_calea_windows(argv0, shell):
    assert (graf.nume_proces(argv0) in graf.SHELLURI) is shell


def test_agentul_iesit_dintr_un_panou_powershell_e_predat_si_nimic_nu_ajunge_in_shell(m):
    m.agenti(agenti={"tui1": TUI}, rutare={"mecanic": ["tui1", "slab"]})
    m.fals.shell = POWERSHELL
    m.fals.tacuti = {"tui1"}
    m.fals.dupa_prompt = lambda ctx: ctx.agent == "tui1" and m.fals.iesiti.add(
        next(p for p, v in m.fals.panouri.items() if v is ctx.pane))
    m.scrie([A])
    assert m.run() == 0
    assert [(e["de_la"], e["motiv"]) for e in m.ev("predare")] == [("tui1", "inchis")]
    assert m.fals.in_shell == []


def test_caile_date_agentilor_au_slash(m):
    """Un agent Claude pe Windows lucrează în Git Bash: `echo GATA > C:\\Users\\…` ar pierde backslash-urile."""
    m.scrie([A])
    assert m.run() == 0
    b = m.brief("a.1.md")
    assert f"`{graf.cale(m.dir)}`" in b and graf.cale(m.gd / "gata" / "a.1.p1") in b
    assert graf.cale(m.dir) == m.dir.as_posix() and "\\" not in graf.cale(m.dir)


def test_cheia_codex_pe_windows_e_sir_literal_si_config_toml_ramane_valid(m, monkeypatch, tmp_path):
    tomllib = pytest.importorskip("tomllib")
    monkeypatch.setattr(graf, "WINDOWS", True)
    cfg = tmp_path / "acasa" / ".codex" / "config.toml"
    cfg.parent.mkdir(parents=True)
    cfg.write_bytes(b'model = "gpt"\r\n\r\n[projects.\'c:\\users\\eu\']\r\ntrust_level = "trusted"\r\n')
    m.scrie([A])
    R = graf.Rulare(m.gfile)
    R.dir = graf.Path(r"C:\Users\Eu\Downloads\Rulare")   # calea așa cum e pe Windows, cu `\U`
    R.incredere_codex()
    R.incredere_codex()                                    # a doua oară nu mai adaugă nimic
    octeti = cfg.read_bytes()
    d = tomllib.loads(octeti.decode("utf-8"))
    assert d["projects"][r"c:\users\eu\downloads\rulare"] == {"trust_level": "trusted"}
    assert d["projects"][r"c:\users\eu"] == {"trust_level": "trusted"} and d["model"] == "gpt"
    assert octeti.count(b"downloads") == 1 and octeti.startswith(b'model = "gpt"\r\n')   # restul fișierului neatins


def test_executabilul_care_nu_e_la_calea_din_agenti_yaml_se_cauta_in_path(m, monkeypatch, tmp_path):
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    exe = bin_ / ("agy.exe" if os.name == "nt" else "agy")
    exe.write_text("", encoding="utf-8")
    exe.chmod(0o755)
    monkeypatch.setenv("PATH", str(bin_))
    assert graf.Path(graf.cale_exe("~/.local/bin/agy")).resolve() == exe.resolve()
    acasa = tmp_path / "acasa" / ".local" / "bin"         # `~` e tmp_path/acasa (fixtura m)
    acasa.mkdir(parents=True)
    (acasa / "agy").write_text("", encoding="utf-8")
    assert graf.cale_exe("~/.local/bin/agy") == "~/.local/bin/agy"   # unde există, calea din agenti.yaml rămâne
    assert graf.cale_exe("fals") == "fals"


def test_un_proces_viu_e_vazut_viu_si_nu_e_oprit_de_intrebare():
    """Pe Windows os.kill(pid, 0) cheamă TerminateProcess: întrebarea „trăiește?” îl omora."""
    p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        assert graf.proces_viu(p.pid) and graf.proces_viu(str(p.pid))
        assert p.poll() is None
    finally:
        p.kill()
        p.wait()
    assert not graf.proces_viu(p.pid) and not graf.proces_viu(None) and not graf.proces_viu("x")


def test_inlocuirea_atomica_se_reia_cat_timp_windows_tine_fisierul(m, monkeypatch, tmp_path):
    tmp, f = tmp_path / "x.tmp", tmp_path / "x.json"
    tmp.write_text("{}", encoding="utf-8")
    replace, pica = graf.Path.replace, [PermissionError(13, "Access is denied")] * 3

    def replace_ocupat(self, tinta):
        if pica:
            raise pica.pop()
        return replace(self, tinta)
    monkeypatch.setattr(graf.Path, "replace", replace_ocupat)
    monkeypatch.setattr(graf, "WINDOWS", True)
    graf.inlocuieste(tmp, f)
    assert f.read_text(encoding="utf-8") == "{}" and not tmp.exists()
    monkeypatch.setattr(graf, "WINDOWS", False)           # pe macOS o eroare de drepturi nu e o cursă: se ridică
    tmp.write_text("{}", encoding="utf-8")
    pica.append(PermissionError(13, "Access is denied"))
    with pytest.raises(PermissionError):
        graf.inlocuieste(tmp, f)


def test_registrul_echipelor_e_zavorat_intre_procese(tmp_path):
    """Două rulări care își iau taburi în același timp: nicio scriere în echipe.json nu se pierde."""
    script = tmp_path / "scrie.py"
    script.write_text(textwrap.dedent(f"""
        import sys
        from pathlib import Path
        sys.path.insert(0, {str(GRAF / "scripts")!r})
        import graf
        graf.SKILL = Path({str(tmp_path)!r})
        for _ in range(60):
            graf.registru_echipe(lambda reg: reg.update(n=reg.get("n", 0) + 1))
    """), encoding="utf-8")
    procese = [subprocess.Popen([sys.executable, str(script)]) for _ in range(2)]
    assert [p.wait(timeout=120) for p in procese] == [0, 0]
    assert json.loads((tmp_path / "echipe.json").read_text(encoding="utf-8")) == {"n": 120}


@pytest.mark.skipif(os.name != "nt", reason="Git Bash și System32\\bash.exe (WSL) există doar pe Windows")
def test_verificarea_ruleaza_in_git_bash_nu_in_wsl(m):
    bash = graf.bash_windows()
    assert "system32" not in bash.lower()
    m.scrie([dict(A, verificare="echo ț | grep -q ț && test -f a.txt && [ \"$(echo a | tail -1)\" = a ]")])
    assert m.run() == 0                                   # o comandă POSIX, cu pipe și diacritice, trece
