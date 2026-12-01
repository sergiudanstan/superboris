"""Mediul porților (0.6.5): runner-ul pornit cu `uv run --script` stă într-un venv efemer fără pytest, iar `python3 -m pytest`
din poartă îi moștenea PATH-ul (A/B calc_py, 01.12.2026). Poarta rulează fără venv-ul runner-ului, iar o ieșire care
spune că lipsește unealta e eveniment `mediu`, nu respingere a builderului."""
import os
import stat
import sys

import graf


def nd(i, verificare, **kw):
    return {"id": i, "tip": "mecanic", "brief": f"Lucrează la {i}.", "iesiri": ["out.txt"],
            "verificare": verificare, "critic": 0, **kw}


def test_poarta_nu_vede_python3_din_venv_ul_runnerului(m, tmp_path, monkeypatch):
    venv = tmp_path / "venv"
    (venv / "bin").mkdir(parents=True)
    py = venv / "bin" / "python3"  # ca python3-ul efemer al lui uv: fără pytest
    py.write_text("#!/bin/sh\necho 'No module named pytest' >&2\nexit 1\n")
    py.chmod(py.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setattr(sys, "prefix", str(venv))
    monkeypatch.setenv("VIRTUAL_ENV", str(venv))
    monkeypatch.setenv("PATH", f"{venv / 'bin'}{os.pathsep}{os.environ['PATH']}")
    # trece doar dacă `python3` din poartă NU e cel din venv (iar `python3 -m pytest` ar găsi pytest-ul sistemului)
    m.scrie([nd("a", f'test "$(command -v python3)" != "{py}" && test -z "$VIRTUAL_ENV"')])
    m.run()
    assert m.stare()["noduri"]["a"]["status"] == "aprobat"


def test_mediu_fara_venv_scoate_doar_venv_ul(tmp_path, monkeypatch):
    venv = tmp_path / "v"
    monkeypatch.setattr(sys, "prefix", str(venv))
    monkeypatch.setattr(sys, "base_prefix", str(tmp_path / "baza"))
    env = graf.mediu_fara_venv({"PATH": os.pathsep.join([str(venv / "bin"), "/usr/bin", "/bin"]),
                                "VIRTUAL_ENV": str(venv), "ALTA": "1"})
    assert env["PATH"] == os.pathsep.join(["/usr/bin", "/bin"])
    assert "VIRTUAL_ENV" not in env and env["ALTA"] == "1"
    # fără venv (sys.prefix == sys.base_prefix) și fără VIRTUAL_ENV: mediul rămâne neatins
    monkeypatch.setattr(sys, "base_prefix", str(venv))
    intact = {"PATH": f"{venv / 'bin'}{os.pathsep}/usr/bin"}
    assert graf.mediu_fara_venv(intact) == intact


def test_lipsa_pytest_e_eveniment_de_mediu_nu_respingere(m):
    m.scrie([nd("a", "echo \"/usr/bin/python3: No module named pytest\" >&2; exit 1", max_iter=4)])
    m.run()
    s = m.stare()["noduri"]["a"]
    assert s["status"] == "esuat" and s["cauza"] == "mediu"
    ev = m.ev("mediu", nod="a")
    assert len(ev) == 1 and "pytest" in ev[0]["iesire"]
    assert m.ev("verificare_picata") == [] and m.ev("eroare_repetata") == []
    assert m.ev("meta_pornit") == [] and not (m.gd / "briefs" / "a.2.md").exists()


def test_eroare_de_mediu_nu_prinde_teste_picate():
    assert graf.eroare_de_mediu("python3: command not found")
    assert graf.eroare_de_mediu("zsh:1: command not found: pytest")
    assert graf.eroare_de_mediu("ModuleNotFoundError: No module named 'pytest'")
    assert not graf.eroare_de_mediu("FAILED test_x.py::t - assert 1 == 2\n1 failed")
    assert not graf.eroare_de_mediu("ModuleNotFoundError: No module named 'numpy'")


def test_venv_ul_proiectului_ramane(tmp_path, monkeypatch):
    """Revizia PR #96: un VIRTUAL_ENV al proiectului (nu al runner-ului) rămâne, cu pytest-ul lui."""
    monkeypatch.setattr(sys, "prefix", str(tmp_path / "runner"))
    monkeypatch.setattr(sys, "base_prefix", str(tmp_path / "baza"))
    proiect = str(tmp_path / "p" / ".venv")
    env = graf.mediu_fara_venv({"PATH": os.pathsep.join([os.path.join(proiect, "bin"), "/usr/bin"]), "VIRTUAL_ENV": proiect})
    assert env["PATH"] == os.pathsep.join([os.path.join(proiect, "bin"), "/usr/bin"]) and env["VIRTUAL_ENV"] == proiect


def test_mesajul_de_mediu_dintr_un_test_rulat_nu_e_eroare_de_mediu():
    """Revizia PR #96: pytest a rulat (are linie de sumar), deci unealta există; textul vine dintr-un test."""
    assert not graf.eroare_de_mediu("bash: python3: command not found\nFAILED t.py::a - assert 1\n1 failed, 3 passed in 0.12s")
    assert not graf.eroare_de_mediu("----- Captured stderr -----\nNo module named pytest\n==== 2 passed in 1.01s ====")


def test_runner_pornit_din_venv_ul_proiectului_cu_pytest_il_pastreaza(tmp_path, monkeypatch):
    """Revizia a doua a PR-ului #96: runner-ul pornit din venv-ul proiectului (cu pytest) nu și-l scoate din PATH."""
    venv = tmp_path / "p" / ".venv"
    (venv / "lib" / "python3.12" / "site-packages" / "pytest").mkdir(parents=True)
    monkeypatch.setattr(sys, "prefix", str(venv))
    monkeypatch.setattr(sys, "base_prefix", str(tmp_path / "baza"))
    env = {"PATH": os.pathsep.join([str(venv / "bin"), "/usr/bin"]), "VIRTUAL_ENV": str(venv)}
    assert graf.mediu_fara_venv(env) == env
