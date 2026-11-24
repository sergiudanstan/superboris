"""Verificările din livrare.py care nu cer rețea: revizia proaspătă, secretele din diff, fișierele mari, versiunea."""
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
import livrare  # noqa: E402

COMMIT = "2026-11-24T08:00:00Z"


def test_revizia_trebuie_sa_fie_dupa_ultimul_commit():
    veche = {"body": "## Revizie independentă\nfără probleme", "createdAt": "2026-11-24T07:59:59Z"}
    noua = {**veche, "createdAt": "2026-11-24T08:05:00Z"}
    alta = {"body": "arată bine", "createdAt": "2026-11-24T09:00:00Z"}
    assert not livrare.revizie_proaspata([], COMMIT)
    assert not livrare.revizie_proaspata([veche, alta], COMMIT)
    assert livrare.revizie_proaspata([veche, alta, noua], COMMIT)


def test_o_mentiune_a_reviziei_in_text_nu_tine_loc_de_revizie():
    c = {"body": "urmează ## Revizie independentă", "createdAt": "2026-11-24T09:00:00Z"}
    assert not livrare.revizie_proaspata([c], COMMIT)


def test_secretul_se_cauta_doar_in_randurile_adaugate():
    cheie = "sk-ant-" + "a" * 30
    diff = f"--- a/x.py\n+++ b/x.py\n-vechi = '{cheie}'\n context\n+nou = 1\n"
    assert livrare.secrete(diff) == []
    assert len(livrare.secrete(diff + f"+cheie = '{cheie}'\n")) == 1


def test_fisierele_mari_urmarite_de_git_sunt_gasite(tmp_path):
    for c in (["init", "-q"], ["config", "user.email", "t@t"], ["config", "user.name", "t"]):
        subprocess.run(["git", *c], cwd=tmp_path, check=True)
    (tmp_path / "mic.txt").write_text("ab")
    (tmp_path / "mare.bin").write_text("x" * 50)
    (tmp_path / "neurmarit.bin").write_text("x" * 50)
    subprocess.run(["git", "add", "mic.txt", "mare.bin"], cwd=tmp_path, check=True)
    assert livrare.fisiere_mari(tmp_path, limita=10) == ["mare.bin"]


def test_versiunea_se_citeste_din_manifest():
    assert livrare.versiune('{"name": "superboris", "version": "0.2.10+4"}') == "0.2.10+4"
