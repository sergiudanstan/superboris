"""Windows (Git Bash + herdr cu panouri PowerShell): ce e altfel decât pe macOS și ce trebuie să rămână la fel.
Testele rulează pe orice sistem; cele care ating doar API-uri Windows sunt marcate. Găsite la portarea din 24.11.2026:
os.kill(pid, 0) oprea procesul, cheia codex scrisă cu `\\U` strica config.toml, panoul rămas doar cu powershell.exe
nu era recunoscut ca shell, iar căile cu `\\` din briefuri nu ajungeau întregi la un agent care lucrează în Git Bash."""
import codecs
import json
import os
import subprocess
import sys
import textwrap

import pytest
import yaml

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


# ---------- din prima rulare pe viu pe Windows (24.11.2026): agenți reali în panouri PowerShell ----------
SECRET = "api_" + 'key = "' + "abcdefgh" + '12345678"'   # compus aici, ca fișierul de test să nu arate a secret


def test_git_bash_nu_e_niciodata_un_lansator_wsl(monkeypatch, tmp_path):
    """Pe viu: un critic a rulat `bash` din PowerShell și a nimerit în WSL, unde `python3 -m pytest` e alt Python.
    Lansatorul stătea în Microsoft\\WindowsApps, nu în System32."""
    wsl = [tmp_path / "Microsoft" / "WindowsApps" / "bash.exe", tmp_path / "Windows" / "System32" / "bash.exe"]
    git = tmp_path / "pf" / "Git" / "bin" / "bash.exe"
    for f in (*wsl, git):
        f.parent.mkdir(parents=True)
        f.write_bytes(b"")
    for v in ("CLAUDE_CODE_GIT_BASH_PATH", "ProgramFiles(x86)", "LocalAppData"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setenv("ProgramFiles", str(tmp_path / "pf"))
    for lansator in wsl:
        monkeypatch.setattr(graf.shutil, "which", lambda nume, l=lansator: str(l) if nume == "bash" else None)
        assert graf.Path(graf.bash_windows()) == git           # `bash` din PATH e WSL: se ia Git Bash din locul lui
        monkeypatch.setenv("CLAUDE_CODE_GIT_BASH_PATH", str(lansator))
        assert graf.Path(graf.bash_windows()) == git           # nici cerut explicit nu se folosește
        monkeypatch.delenv("CLAUDE_CODE_GIT_BASH_PATH")
    monkeypatch.setenv("ProgramFiles", str(tmp_path / "gol"))
    with pytest.raises(RuntimeError, match="Git Bash"):
        graf.bash_windows()                                     # doar lansatoare WSL: eroare limpede, nu WSL


@pytest.mark.parametrize("octeti,text", [
    (codecs.BOM_UTF16_LE + "GATA\r\n".encode("utf-16-le"), "GATA\n"),                        # `echo GATA > f`, Windows PowerShell
    (b"GATA \r\n", "GATA \n"),                                                               # la fel, în cmd
    (codecs.BOM_UTF8 + "APROBAT\r\n- în regulă\r\n".encode(), "APROBAT\n- în regulă\n"),     # UTF-8 cu BOM
    ("MODIFICARI\n- lipsește ieșirea\n".encode(), "MODIFICARI\n- lipsește ieșirea\n"),       # UTF-8 simplu
])
def test_fisierele_scrise_de_agenti_din_powershell_se_citesc(tmp_path, octeti, text):
    f = tmp_path / "f"
    f.write_bytes(octeti)
    assert graf.citeste_text(f) == text


def test_un_fisier_in_pagina_de_cod_a_sistemului_nu_opreste_runnerul(tmp_path):
    f = tmp_path / "raspuns.md"
    f.write_bytes("MODIFICARI\r\n- în afară de rând".encode("cp1250"))   # Set-Content pe un Windows românesc
    text = graf.citeste_text(f)                                          # nu e UTF-8 valid: nu ridică eroare
    assert text.startswith("MODIFICARI\n- ") and graf.aprobat(text) is False


def test_agentii_care_scriu_utf16_duc_nodul_la_capat(m):
    """Builderul și criticul scriu fișierul gata și răspunsul cu `>` din Windows PowerShell: UTF-16 cu BOM.
    Citite ca UTF-8, opreau nodul cu UnicodeDecodeError."""
    m.fals.codare = "utf-16"
    m.fals.critici = {"a": ["MODIFICARI\n- lipsește ceva"]}
    m.scrie([dict(A, tip="cod")])
    assert m.run() == 0
    assert not m.ev("eroare") and len(m.ev("critic_modificari")) == 1 and len(m.ev("critic_aprobat")) == 1


def test_scanerul_de_secrete_citeste_si_utf16(m):
    """Un fișier UTF-16 e plin de octeți nuli: trecea drept binar, cu tot cu secretul din el."""
    m.scrie([A])
    R = graf.Rulare(m.gfile)
    (m.dir / "cfg.ps1").write_bytes(SECRET.encode("utf-16"))             # scris cu `>` din Windows PowerShell
    (m.dir / "date.bin").write_bytes(b"\x00\x01" + SECRET.encode())      # binar adevărat: rămâne nescanat
    assert R.scaneaza_secrete("2000-01-01T00:00:00") == ["cfg.ps1"]


def test_scanerul_de_secrete_citeste_si_utf16_trunchiat(m):
    """Un agent oprit la jumătatea unui `>` lasă un număr impar de octeți: secretul trebuie găsit oricum."""
    m.scrie([A])
    R = graf.Rulare(m.gfile)
    (m.dir / "cfg.ps1").write_bytes(SECRET.encode("utf-16") + b"x")
    assert R.scaneaza_secrete("2000-01-01T00:00:00") == ["cfg.ps1"]


def test_scanerul_de_secrete_citeste_pe_windows_si_pagina_de_cod(m, monkeypatch):
    m.scrie([A])
    R = graf.Rulare(m.gfile)
    (m.dir / "cfg.py").write_bytes(b"# cl\xe9 priv\xe9e\n" + SECRET.encode())   # Set-Content: nu e UTF-8 valid
    monkeypatch.setattr(graf, "WINDOWS", True)
    assert R.scaneaza_secrete("2000-01-01T00:00:00") == ["cfg.py"]
    monkeypatch.setattr(graf, "WINDOWS", False)                          # pe macOS și Linux rămâne ca înainte
    assert R.scaneaza_secrete("2000-01-01T00:00:00") == []


def test_agentul_tui_instalat_intr_o_cale_cu_spatii_porneste_din_powershell(monkeypatch):
    monkeypatch.setattr(graf, "WINDOWS", True)
    monkeypatch.setattr(graf, "cale_exe", lambda exe: r"C:\Users\Nume Prenume\AppData\Local\agy\bin\agy.EXE")
    assert graf.linie_tui("~/.local/bin/agy", ["--model", "x"]) == \
        r'& "C:\Users\Nume Prenume\AppData\Local\agy\bin\agy.EXE" --model x'
    monkeypatch.setattr(graf, "cale_exe", lambda exe: r"C:\Users\Dan\AppData\Local\agy\bin\agy.EXE")
    assert graf.linie_tui("~/.local/bin/agy", ["--model", "x"]) == r"C:\Users\Dan\AppData\Local\agy\bin\agy.EXE --model x"
    monkeypatch.setattr(graf, "WINDOWS", False)
    monkeypatch.setattr(graf, "cale_exe", lambda exe: exe)
    assert graf.linie_tui("~/.local/bin/agy", []) == "~/.local/bin/agy"


def test_verificarea_unui_nod_se_poate_rula_din_linia_de_comanda(m, capsys):
    """`graf.py verifica` o rulează ca runner-ul (pe Windows, în Git Bash): calea unui agent al cărui shell e PowerShell."""
    m.scrie([A, {"id": "b", "tip": "mecanic", "brief": "Scrie b.txt."}])
    assert m.cli("verifica", m.gfile, "a") == 1 and "test -f a.txt" in capsys.readouterr().out
    (m.dir / "a.txt").write_text("ok\n", encoding="utf-8")
    assert m.cli("verifica", m.gfile, "a") == 0 and "(exit 0)" in capsys.readouterr().out
    assert m.cli("verifica", m.gfile, "b") == 0 and "nu are verificare" in capsys.readouterr().out
    assert "nod necunoscut" in m.cli("verifica", m.gfile, "x")
    assert not (m.gd / "stare.json").exists()                  # doar citește: nu pornește și nu schimbă nimic


def test_brieful_spune_pe_windows_unde_ruleaza_verificarea_si_are_bom(m, monkeypatch):
    """Pe viu: un critic din PowerShell a judecat verificările ca stricate (`test` nu există acolo, `bash` era WSL),
    iar Get-Content din Windows PowerShell citește un brief fără BOM cu diacriticele stricate."""
    m.scrie([A])
    R = graf.Rulare(m.gfile)
    monkeypatch.setattr(graf, "WINDOWS", False)
    unix = R.scrie_brief("a", 1, 1, "").read_bytes()
    assert b"Pe Windows" not in unix and b"{{" not in unix and not unix.startswith(codecs.BOM_UTF8)
    monkeypatch.setattr(graf, "WINDOWS", True)
    # cu `/`, ca testul să treacă și pe macOS: acolo `Path` nu desparte o cale Windows scrisă cu `\`
    monkeypatch.setattr(graf, "bash_windows", lambda: "C:/Program Files/Git/bin/bash.exe")
    f = R.scrie_brief("a", 1, 2, "")
    assert f.read_bytes().startswith(codecs.BOM_UTF8)
    text = graf.citeste_text(f)
    assert "Git Bash (`C:/Program Files/Git/bin/bash.exe`)" in text
    assert f'verifica "{graf.cale(m.gfile)}" a`' in text and "Get-Content -Encoding UTF8" in text and "{{" not in text


def test_niciun_brief_nu_ramane_cu_marcaje_necompletate(m):
    """Marcajul {{PE_WINDOWS}} e în patru șabloane: builder, critic (și al planului), sistem și meta."""
    b = {"id": "b", "tip": "mecanic", "depinde_de": ["a"], "brief": "Scrie b.txt.", "iesiri": ["b.txt"],
         "verificare": "test -f b.txt"}
    m.scrie([dict(A, tip="cod"), b], sarcina="două fișiere", revizie_plan=True, critic_final=True, meta="mereu")
    assert m.run() == 0
    briefuri = {f.name: graf.citeste_text(f) for f in (m.gd / "briefs").iterdir()}
    assert {"a.1.md", "a.critic0.1.md", "_plan.critic0.md", "_sistem.md", "_meta.1.md"} <= set(briefuri)
    for nume, text in briefuri.items():
        assert "{{" not in text, nume


def test_comenzile_generate_tin_caile_cu_spatii_intre_ghilimele(m, tmp_path):
    """C:\\Users\\Nume Prenume\\…: fără ghilimele, comanda de validare dată plannerului se rupe la spațiu."""
    gd = tmp_path / "cu spatiu" / "_graf"
    gd.mkdir(parents=True)
    (gd / "graf.yaml").write_text(yaml.safe_dump({"rulare": {"nume": "t", "echipa": []}, "noduri": [
        {"id": "plan", "tip": "planner", "brief": "Construiește graful."}]}), encoding="utf-8")
    text = graf.citeste_text(graf.Rulare(gd / "graf.yaml").scrie_brief("plan", 1, 1, ""))
    assert f"valideaza '{graf.cale(gd)}/graf_nou/plan.yaml'" in text


def test_comenzile_generate_de_runner_folosesc_interpretorul_lui_nu_python3_din_path():
    """Fără PyYAML pe `python3` din PATH, verificările analizei picau (12 teste). Comanda generată trebuie să
    pornească cu interpretorul care rulează runner-ul, citat ca să reziste la spații în cale."""
    import shlex
    cmd = f"{graf.python_curent()} x"
    assert shlex.split(cmd)[0] == graf.cale(sys.executable)
    assert not cmd.startswith("python3 ")
