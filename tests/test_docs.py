"""Antetul YAML al celor două SKILL.md trebuie să fie valid: altfel skill-ul nu se încarcă sau își pierde descrierea."""
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("skill", ["graf", "superboris"])
def test_antetul_skill_ului_e_yaml_valid(skill):
    text = (REPO / skill / "SKILL.md").read_text(encoding="utf-8")
    assert text.startswith("---\n")
    antet = yaml.safe_load(text.split("---\n")[1])
    assert antet["name"] == skill
    assert isinstance(antet["description"], str) and len(antet["description"]) > 100
    assert "\n" not in antet["description"].strip()
