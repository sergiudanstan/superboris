"""Copia clientului herdr din orch (`graf/scripts/orch_nucleu/`, pasul 1 al transportului orch, 03.12.2026).

Copia vine doar din `sincronizeaza_orch.py`, dintr-un commit al lui orch; un fișier editat de mână sau un
`ORIGINE.json` rămas în urmă pică aici."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

import sincronizeaza_orch as so
from orch_nucleu import herdr as oh

NUCLEU = Path(so.__file__).resolve().parent / "orch_nucleu"


def test_copia_are_exact_hashurile_din_origine():
    o = json.loads((NUCLEU / "ORIGINE.json").read_text(encoding="utf-8"))
    assert len(o["commit"]) == 40 and set(o["sha256"]) == set(so.FISIERE.values())
    for nume, h in o["sha256"].items():
        assert so.amprenta((NUCLEU / nume).read_text(encoding="utf-8")) == h, f"{nume} diferă de copia din {o['commit'][:7]}"


def test_amprenta_prinde_o_editare_si_ignora_capetele_de_linie():
    text = (NUCLEU / "herdr.py").read_text(encoding="utf-8")
    assert so.amprenta(text) == so.amprenta(text.replace("\n", "\r\n"))  # CRLF de la checkout nu contează
    assert so.amprenta(text) != so.amprenta(text.replace("CancelIoEx", "CancelIo"))


def test_sincronizarea_refuza_un_repo_fara_commit(tmp_path):
    (tmp_path / "src" / "orch").mkdir(parents=True)
    (tmp_path / "src" / "orch" / "herdr.py").write_text("x = 1\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    assert so.main([str(tmp_path)]) == 1


def test_clientul_ruleaza_doar_pe_biblioteca_standard():
    """Antetul PEP 723 al lui graf.py nu primește pachete noi pentru copie: importul merge în Python curat."""
    r = subprocess.run([sys.executable, "-I", "-c", "import sys; sys.path.insert(0, sys.argv[1]); "
                        "from orch_nucleu import herdr; print(herdr.Herdr.__name__)", str(NUCLEU.parent)],
                       capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.strip() == "Herdr", r.stderr


def test_fara_socket_herdr_clientul_refuza_sa_porneasca(monkeypatch):
    monkeypatch.delenv("HERDR_SOCKET_PATH", raising=False)
    with pytest.raises(RuntimeError, match="HERDR_SOCKET_PATH"):
        oh.Herdr()


def test_eroarea_herdr_pastreaza_codul():
    e = oh.HerdrError("agent.prompt", {"code": "agent_prompt_stalled", "message": "no agent activity"})
    assert e.code == "agent_prompt_stalled" and "agent.prompt" in str(e)
