"""Verificările din livrare.py care nu cer rețea: revizia proaspătă, secretele din diff, fișierele mari, versiunea."""
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
import livrare  # noqa: E402

SHA = "a" * 40


def com(text):
    return {"body": text, "createdAt": "2026-11-24T09:00:00Z"}


def test_revizia_trebuie_sa_fie_a_exact_acestui_commit():
    alt = com(f"## Revizie independentă\nRevizuit: {'b' * 40}\nfără probleme")
    bun = com(f"## Revizie independentă\n\nRevizuit: {SHA}\n\nfără probleme")
    assert not livrare.revizuit([], SHA)
    assert not livrare.revizuit([alt, com("arată bine")], SHA)
    assert livrare.revizuit([alt, bun], SHA)


def test_o_mentiune_in_text_nu_tine_loc_de_revizie():
    assert not livrare.revizuit([com(f"urmează ## Revizie independentă\nRevizuit: {SHA}")], SHA)
    assert not livrare.revizuit([com(f"## Revizie independentă\nnu am Revizuit: {SHA}")], SHA)
    assert not livrare.revizuit([com(f"## Revizie independentă\nRevizuit: {SHA}0")], SHA)


def test_versiunea_trebuie_sa_creasca_nu_doar_sa_difere():
    assert livrare.ordine("0.2.10+4") > livrare.ordine("0.2.10+3")
    assert livrare.ordine("0.2.11") > livrare.ordine("0.2.10+4")
    assert not livrare.ordine("0.2.9") > livrare.ordine("0.2.10")


def test_secretul_se_cauta_doar_in_randurile_adaugate():
    cheie = "sk-ant-" + "a" * 30
    diff = f"--- a/x.py\n+++ b/x.py\n-vechi = '{cheie}'\n context\n+nou = 1\n"
    assert livrare.secrete(diff) == []
    assert len(livrare.secrete(diff + f"+cheie = '{cheie}'\n")) == 1
    assert len(livrare.secrete(f"+++cheie = '{cheie}'\n")) == 1  # un rând adăugat care începe cu ++, nu un antet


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


def test_argumentele_necunoscute_nu_pornesc_o_livrare(tmp_path):
    assert livrare.argumente([]) == (False, None)
    assert livrare.argumente(["--proba"]) == (True, None)
    assert livrare.argumente(["--zip", str(tmp_path), "--proba"]) == (True, tmp_path.resolve())
    for gresit in (["--prova"], ["--zip"], ["--zip", "--proba"], ["--zip", "a", "b"], ["x"]):
        assert livrare.argumente(gresit) is None, gresit


def test_folderul_arhivei_devine_cale_absoluta():
    assert livrare.argumente(["--zip", "relativ"])[1].is_absolute()


def test_livrarea_cere_orele_din_jurnal_comparate_cu_git_log():
    """L57 la nivelul 2, aprobat de utilizator pe 26.11.2026: orele din jurnal se compară cu `git log` înainte de commit."""
    t = (Path(__file__).resolve().parent.parent / ".claude" / "commands" / "livrare.md").read_text(encoding="utf-8")
    pregatire = t.split("1. **Pregătire.**", 1)[1].split("\n2. ", 1)[0]
    assert "git log" in pregatire and "jurnal" in pregatire.lower()

