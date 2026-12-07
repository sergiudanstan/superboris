"""Căutare FTS5 în registrul L2 (`invatare.py cauta`) și auditul cache-ului L0 (`invatare.py l0`)."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "invatare"))
import invatare  # noqa: E402


@pytest.fixture
def env_inv(tmp_path, monkeypatch):
    inv_dir = tmp_path / "invatare"
    monkeypatch.setenv("INVATARE_DIR", str(inv_dir))
    return tmp_path


def test_cauta_fts5_gaseste_in_dovezi_mecanism_si_retrase_cu_toate(env_inv):
    l1 = invatare.adauga(
        "Rulează verificarea deterministă înainte de critic.",
        unde="invatare", tip="greseala", sursa="s1", doar_registru=True,
    )
    invatare.incalcare(l1, dovada="a sărit poarta pe fișierul ecuații_fivebar.py", sursa="s2")
    invatare.escaladeaza(l1, nivel=3, mecanism="hook pre_critic_gate.py")
    invatare.retrage(l1, motiv="impusă de hook, evacuată din cache-ul L0")

    l2 = invatare.adauga(
        "Nu scrie fișiere temporare în directorul repo-ului.",
        unde="invatare", tip="greseala", sursa="s3", doar_registru=True,
    )

    # Implicit cauta exclude lecțiile retrase din L0
    assert invatare.cauta("ecuatii_fivebar") == []
    # Cu toate=True, L2 găsește lecția retrasă după dovadă (cu normalizare de diacritice) și după mecanism
    hits_dov = invatare.cauta("ecuatii_fivebar", toate=True)
    assert [h["id"] for h in hits_dov] == [l1] and hits_dov[0]["status"] == "retras"
    hits_mec = invatare.cauta("pre_critic_gate", toate=True)
    assert [h["id"] for h in hits_mec] == [l1]
    # Lecția activă se găsește implicit
    hits_act = invatare.cauta("temporare")
    assert [h["id"] for h in hits_act] == [l2]


def test_audit_l0_raporteaza_tokeni_si_candidate_de_evacuat(env_inv):
    cm = env_inv / "CLAUDE.md"
    cm.write_text("#lessons\n- Lecție veche de test pentru auditul cache-ului L0\n", encoding="utf-8")
    reg_dir = env_inv / "reguli"
    reg_dir.mkdir()
    rf = reg_dir / "reguli_planner.md"
    rf.write_text("- Regula planner impusă deja de test automat <!-- L1 -->\n", encoding="utf-8")

    lid = invatare.adauga(
        "Regula planner impusă deja de test automat",
        unde="superboris:planner", tip="rulare", sursa="s1", doar_registru=True, fisier=str(rf),
    )
    invatare.escaladeaza(lid, nivel=3, mecanism="test_regula_planner")

    rep = invatare.audit_l0(claude_md=str(cm), memorie=str(env_inv / "mem"), reguli=str(reg_dir))
    assert rep["total_randuri_l0"] == 2 and rep["total_tokeni_l0"] > 0
    assert any(c["id"] == lid and c["tip"] == "redundant" for c in rep["de_evacuat_din_l0"])

    # CLI end-to-end
    p = subprocess.run(
        [sys.executable, "-B", str(REPO / "invatare" / "invatare.py"), "l0",
         "--claude-md", str(cm), "--memorie", str(env_inv / "mem"), "--reguli", str(reg_dir), "--json"],
        capture_output=True, text=True, check=True,
    )
    out = json.loads(p.stdout)
    assert out["total_randuri_l0"] == 2
