"""Garda dispecerului (0.6.7): cât lucrează un agent al grafului, scrierile dispecerului în folderul rulării sunt refuzate.

Scenariul A/B calc_py (01.12.2026): analistul lucra, dispecerul a scris `porti/` în folderul rulării, iar runner-ul
i-a atribuit analistului fișierele și i-a respins analiza de două ori."""
import importlib.util
import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parent.parent / "superboris" / "garda_dispecer.py"
spec = importlib.util.spec_from_file_location("garda_dispecer", HOOK)
garda = importlib.util.module_from_spec(spec)
spec.loader.exec_module(garda)


@pytest.fixture(autouse=True)
def _sesiune_dispecer(monkeypatch, tmp_path_factory):
    monkeypatch.delenv("INVATARE_OPRIT", raising=False)
    monkeypatch.delenv("SUPERBORIS_DISPECER_LIBER", raising=False)
    # intrările fără `cwd` se rezolvă față de os.getcwd(): suita rulată dintr-o rulare vie (repo/ sub un folder cu
    # `_graf/`) ar vedea agentul acelei rulări, deci testul pornește dintr-un folder neutru
    monkeypatch.chdir(tmp_path_factory.mktemp("cwd_neutru"))


def rulare(tmp_path, status="ruleaza", final=None, analiza=True):
    """Folder de rulare cu `_graf/analiza/stare.json` (forma scrisă de runner)."""
    sd = tmp_path / "_graf" / ("analiza" if analiza else "")
    sd.mkdir(parents=True)
    (sd / "stare.json").write_text(json.dumps({"noduri": {"an_decizie": {"status": status}}, "final": final}))
    return tmp_path


def test_scrierea_in_porti_cat_lucreaza_analistul_e_refuzata(tmp_path):
    r = rulare(tmp_path)
    for inp in ({"tool_name": "Write", "tool_input": {"file_path": str(r / "porti" / "poarta_calc.py")}},
                {"tool_name": "Edit", "tool_input": {"file_path": str(r / "porti/fixturi/ok/calc.py")}},
                {"tool_name": "Bash", "tool_input": {"command": f"mkdir -p {r.as_posix()}/porti/fixturi"}},
                {"tool_name": "Bash", "tool_input": {"command": "echo x > porti/p.py"}, "cwd": str(r)},
                {"tool_name": "Bash", "tool_input": {"command": f"cp a.py {r.as_posix()}/porti/a.py"}}):
        motiv = garda.decide(inp)
        assert motiv and "an_decizie" in motiv and "scratchpad" in motiv, inp


def test_fara_ocupare_activa_dispecerul_scrie_liber(tmp_path):
    cmd = {"tool_name": "Write", "tool_input": {"file_path": str(tmp_path / "porti" / "p.py")}}
    assert garda.decide(cmd) is None                                    # fără _graf/: nu e rulare
    r = rulare(tmp_path / "a", status="aprobat")
    assert garda.decide({"tool_name": "Write", "tool_input": {"file_path": str(r / "porti/p.py")}}) is None
    r = rulare(tmp_path / "b", final="2026-12-01T20:25:03")             # rulare încheiată, chiar cu un nod rămas `ruleaza`
    assert garda.decide({"tool_name": "Write", "tool_input": {"file_path": str(r / "porti/p.py")}}) is None
    r = rulare(tmp_path / "c")                                          # stare veche: rulare moartă, nu agent care lucrează
    assert garda.decide({"tool_name": "Write", "tool_input": {"file_path": str(r / "porti/p.py")}},
                        acum=time.time() + 2 * garda.PROASPAT) is None


def test_ce_nu_atinge_folderul_rularii_ramane_liber(tmp_path, monkeypatch):
    r = rulare(tmp_path)
    for inp in ({"tool_name": "Write", "tool_input": {"file_path": str(r / "_graf" / "graf.yaml")}},      # _graf/ e al runner-ului și al dispecerului
                {"tool_name": "Write", "tool_input": {"file_path": str(tmp_path.parent / "scratch" / "p.py")}},
                {"tool_name": "Bash", "tool_input": {"command": "graf.py run _graf/graf.yaml 2>&1 | tail"}, "cwd": str(r)},
                {"tool_name": "Bash", "tool_input": {"command": f"cat {r.as_posix()}/ANALIZA.md > /dev/null"}},
                {"tool_name": "Bash", "tool_input": {"command": "echo 'nu închis"}}):                  # comandă neparsabilă: tace
        assert garda.decide(inp) is None, inp
    cmd = {"tool_name": "Write", "tool_input": {"file_path": str(r / "porti" / "p.py")}}
    monkeypatch.setenv("INVATARE_OPRIT", "1")                           # agentul rulării (panou pornit de graf.py)
    assert garda.decide(cmd) is None
    monkeypatch.delenv("INVATARE_OPRIT")
    monkeypatch.setenv("SUPERBORIS_DISPECER_LIBER", "1")                # ocolire intenționată
    assert garda.decide(cmd) is None


def test_hook_ca_proces_refuza_cu_json_pretool(tmp_path):
    r = rulare(tmp_path)
    inp = {"tool_name": "Write", "tool_input": {"file_path": str(r / "porti" / "p.py")}, "cwd": str(r)}
    p = subprocess.run([sys.executable, "-B", str(HOOK)], input=json.dumps(inp), capture_output=True, text=True,
                       env={"PATH": "/usr/bin:/bin"})
    o = json.loads(p.stdout)["hookSpecificOutput"]
    assert p.returncode == 0 and o["hookEventName"] == "PreToolUse" and o["permissionDecision"] == "deny"
    p = subprocess.run([sys.executable, "-B", str(HOOK)], input="nu e json", capture_output=True, text=True)
    assert p.returncode == 0 and p.stdout == ""                         # intrare stricată: nu blochează


def test_hook_ca_proces_scrie_utf8_si_cu_pipe_in_cp1252(tmp_path):
    """Pe Windows, stdout-ul unui pipe e în cp1252: motivul cu diacritice („ț”) făcea `print` să arunce, iar refuzul
    nu ajungea la Claude Code. PYTHONIOENCODING=cp1252 reproduce situația pe orice sistem."""
    r = rulare(tmp_path)
    inp = {"tool_name": "Write", "tool_input": {"file_path": str(r / "porti" / "p.py")}, "cwd": str(r)}
    p = subprocess.run([sys.executable, "-B", str(HOOK)], input=json.dumps(inp).encode(), capture_output=True,
                       env={"PATH": "/usr/bin:/bin", "PYTHONIOENCODING": "cp1252"})
    assert p.returncode == 0, p.stderr
    o = json.loads(p.stdout.decode("utf-8"))["hookSpecificOutput"]
    assert o["permissionDecision"] == "deny" and "intenționată" in o["permissionDecisionReason"]


@pytest.mark.skipif(sys.platform != "win32", reason="forma `/c/...` a lui Git Bash există doar pe Windows")
def test_caile_git_bash_cu_litera_de_disc_sunt_recunoscute(tmp_path):
    """În Git Bash, Claude Code scrie căile ca `/c/Users/...`: garda le citea ca `C:/c/Users/...` și le lăsa să treacă."""
    r = rulare(tmp_path)
    msys = "/" + r.drive[0].lower() + r.as_posix()[2:]
    sub = msys[3:]   # calea fără `/c/`
    for cmd in (f"mkdir -p {msys}/porti", f"cd {msys} && touch porti/p.py"):
        assert garda.decide({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(r)}), cmd
    cmd = f"cd /{msys[1]} && mkdir -p {sub}/porti"   # `/c` singur e rădăcina discului, nu cwd-ul de pe disc
    assert garda.decide({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(r.parent)}), cmd
    assert garda.decide({"tool_name": "Write", "tool_input": {"file_path": f"{msys}/porti/p.py"}})


def test_bash_numara_doar_tintele_reale(tmp_path):
    """Revizia PR #96: sursa lui cp, expresia lui sed -i, modul lui chmod și cuvintele din argumente nu sunt ținte."""
    r = rulare(tmp_path)
    (r / "src").mkdir()
    for cmd in ("cp src/a.py /tmp/copie.py", "sed -i 's/x/y/' _graf/foo.txt", "chmod 755 /tmp/x", "grep -r mv src",
                "rsync -a src/ /tmp/s/", "ln -s src/a.py /tmp/a.py"):   # mv-ul surselor: vezi testul de mai jos
        assert garda.decide({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(r)}) is None, cmd
    for cmd in ("cp /tmp/a.py src/a.py", "sed -i 's/x/y/' src/a.py", "chmod +x src/a.sh", "rm -f src/a.py src/b.py",
                f"cd /tmp && touch src2 ; mkdir -p {r.as_posix()}/src/x", "sudo cp /tmp/a src/a"):  # 0.7.2: după `cd`, ținta relativă e în /tmp
        assert garda.decide({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(r)}), cmd


def test_redirectionarile_cu_descriptor_nu_ascund_tinta(tmp_path):
    """Revizia a doua a PR-ului #96: `2>&1` nu face din `1` ținta comenzii și nu ascunde ținta reală."""
    r = rulare(tmp_path)
    for cmd in (f"cp a.txt {r.as_posix()}/src/b 2>&1", f"mv /tmp/a {r.as_posix()}/src/a >&2", f"touch {r.as_posix()}/src/x 2>/dev/null"):
        assert garda.decide({"tool_name": "Bash", "tool_input": {"command": cmd}}), cmd
    for cmd in ("cp a /tmp/x 2>&1", "echo hi >&2", "ls 2>&1 | tail", "cat < src/a.py"):
        assert garda.decide({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(r)}) is None, cmd


def test_dd_truncate_mv_si_tinta_explicita(tmp_path):
    """Revizia PR #96 (rundele 3 și 4): la dd doar `of=` e țintă; valoarea lui `truncate -s` nu e cale; sursa lui mv
    (ștearsă din folder) e scriere; `cp -t DIR` scrie în DIR; `>|` e o redirecționare."""
    r = rulare(tmp_path)
    for cmd in ("dd if=src/a.img of=/tmp/b.img bs=1M", "truncate -s 0 /tmp/x.log", "cp -t /tmp/d src/a.py src/b.py",
                "truncate --size=0 /tmp/x", "touch -t 202612011200 /tmp/x"):
        assert garda.decide({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(r)}) is None, cmd
    for cmd in ("dd if=/tmp/a of=src/b.img", "truncate -s 0 src/a.py", "mv src/a.py /tmp/a.py",
                "cp -t src /tmp/a.py /tmp/b.py", "echo x >| src/a.py", "sed -i '' 's/x/y/' src/a.py",
                "touch -t 202612011200 src/a.py"):
        assert garda.decide({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(r)}), cmd


def test_formele_lipite_ale_flagurilor_si_pipe_ul_cu_stderr(tmp_path):
    """Revizia PR #99: `--target-directory=DIR`, `-rt DIR`, `-tDIR`, `sed --expression=… -i`, `sed -ni`, `|& tee`."""
    r = rulare(tmp_path)
    for cmd in ("cp --target-directory=src /tmp/a", "cp -rt src /tmp/a", "cp -tsrc /tmp/a", "mv -ft src /tmp/a",
                "sed --expression=s/x/y/ -i src/a.py", "sed -ni 's/x/y/p' src/a.py", "sed -ne 's/x/y/p' -i src/a.py",
                "ls |& tee src/f"):
        assert garda.decide({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(r)}), cmd
    for cmd in ("cp -rt /tmp/d src/a.py", "cp --target-directory=/tmp/d src/a.py", "sed -ne 's/x/y/p' src/a.py",
                "ls |& tee /tmp/f"):
        assert garda.decide({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(r)}) is None, cmd


def test_abrevierile_gnu_ale_optiunilor_lungi(tmp_path):
    """Revizia PR #99: getopt_long acceptă orice prefix unic al unei opțiuni lungi (`cp --target=src` =
    `--target-directory=src`, `sed --in-pl`, `truncate --si 0`, `touch --da DATA`, `chmod --ref=F`); rsync (popt) nu."""
    r = rulare(tmp_path)
    for cmd in ("cp --target=src /tmp/a", "cp --targ src /tmp/a", "mv --target=src /tmp/a", "ln --target src /tmp/a",
                "install --target=src /tmp/a", "sed --in-pl 's/x/y/' src/a.py", "sed --expr=s/x/y/ -i src/a.py",
                "chmod --ref=/tmp/r src/a.sh", "chmod --ref /tmp/r src/a.sh", "truncate --si 0 src/a.py",
                "touch --da 2026-12-01 src/a"):
        assert garda.decide({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(r)}), cmd
    for cmd in ("cp --target=/tmp/d src/a.py", "cp --targ /tmp/d src/a.py", "mv --target=/tmp/d /tmp/a",
                "touch --da 2026-12-01 /tmp/x", "truncate --si 0 /tmp/x", "sed --expr=s/x/y/ src/a.py",
                "cp --suf=.bak /tmp/a /tmp/b", "chmod --ref=src/r /tmp/a"):
        assert garda.decide({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(r)}) is None, cmd


def test_sed_l_ia_o_valoare_care_nu_e_expresie(tmp_path):
    """Revizia PR #99: valoarea lui `sed -l N` (`-lN`, `--line-length=N`, `--line N`) nu e nici cale, nici expresie;
    doar `-e`/`-f` fac din toate poziționalele fișiere."""
    r = rulare(tmp_path)
    for cmd in ("sed -l 80 -i 's/x/y/' src/a.py", "sed -l80 -i 's/x/y/' src/a.py", "sed --line 80 -i 's/x/y/' src/a.py"):
        assert garda.decide({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(r)}), cmd
    for cmd in ("sed -l 80 -i 's/x/y/' /tmp/a", "sed -l80 -i 's/x/y/' /tmp/a", "sed --line-length=80 -i 's/x/y/' /tmp/a",
                "sed --line 80 -i 's/x/y/' /tmp/a"):
        assert garda.decide({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(r)}) is None, cmd


def test_chmod_cu_mod_care_incepe_cu_liniuta(tmp_path):
    """Revizia PR #99: la chmod, `-x`, `-rwx`, `-x,g+w` sunt modul, nu flaguri; `-R`, `-f`, `-v` rămân flaguri."""
    r = rulare(tmp_path)
    for cmd in ("chmod -x src/a.sh", "chmod -R -w src", "chmod -rwx src/a", "chmod -x,g+w src/a", "chmod -v -x src/a"):
        assert garda.decide({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(r)}), cmd
    for cmd in ("chmod -x /tmp/a.sh", "chmod -R -w /tmp/d", "chmod -x -w /tmp/a", "chmod 755 /tmp/x"):
        assert garda.decide({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(r)}) is None, cmd
