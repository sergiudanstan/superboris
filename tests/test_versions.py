"""Versiunea din plugin.json și CHANGELOG.md trebuie să fie aceeași: de ea depinde release.yml."""
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / ".github" / "scripts" / "check_versions.py"


def test_versiunea_declarata_e_sectiunea_cea_mai_noua_din_changelog():
    declarat = json.loads((REPO / "superboris/.claude-plugin/plugin.json").read_text(encoding="utf-8"))["version"]
    r = subprocess.run([sys.executable, "-B", str(SCRIPT)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert declarat in r.stdout


def test_scriptul_refuza_cand_versiunile_difera(tmp_path):
    (tmp_path / ".github/scripts").mkdir(parents=True)
    (tmp_path / "superboris/.claude-plugin").mkdir(parents=True)
    (tmp_path / ".github/scripts/check_versions.py").write_text(SCRIPT.read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "superboris/.claude-plugin/plugin.json").write_text('{"version": "9.9.9"}', encoding="utf-8")
    (tmp_path / "CHANGELOG.md").write_text("## [Unreleased]\n\n## [0.2.11] - 2026-11-26\n", encoding="utf-8")
    r = subprocess.run([sys.executable, "-B", str(tmp_path / ".github/scripts/check_versions.py")],
                       capture_output=True, text=True)
    assert r.returncode == 1
    assert "9.9.9" in r.stderr and "0.2.11" in r.stderr
