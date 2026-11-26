"""Runner-ul respectă skill-ul oficial herdr (~/.claude/skills/herdr/SKILL.md): orice control herdr începe cu
HERDR_ENV=1 și se oprește în afara unui panou herdr, taburile de fundal se deschid cu --no-focus, iar fără
spațiul de lucru (rulare.workspace / HERDR_WORKSPACE_ID) nu se alege tăcut un workspace străin."""
import pytest

A = {"id": "a", "tip": "mecanic", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt"}


def tab_create(m):
    return [a for a in m.fals.apeluri if a[:2] == ("tab", "create")]


def test_in_afara_herdr_runner_ul_nu_porneste(m, monkeypatch):
    monkeypatch.delenv("HERDR_ENV", raising=False)
    m.scrie([A])
    with pytest.raises(SystemExit, match="herdr"):
        m.run()
    assert not tab_create(m)


def test_fara_spatiu_de_lucru_nu_se_alege_w16(m, monkeypatch):
    monkeypatch.setenv("HERDR_ENV", "1")
    monkeypatch.delenv("HERDR_WORKSPACE_ID", raising=False)
    m.scrie([A])
    with pytest.raises(SystemExit, match="HERDR_WORKSPACE_ID"):
        m.run()
    assert not tab_create(m)


def test_taburile_se_deschid_fara_focus(m):
    m.scrie([A])
    assert m.run() == 0
    create = tab_create(m)
    assert create and all("--no-focus" in a for a in create)
