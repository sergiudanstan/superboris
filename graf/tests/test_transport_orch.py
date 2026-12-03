"""Transportul orch, pasul 2 (03.12.2026): agenții Claude pornesc prin API-ul pe socket al herdr (`rulare.transport:
orch`), cu variabilele de mediu date tabului, fără linia tastată în shell; implicit rămâne CLI-ul herdr."""
import pytest

import graf

A = {"id": "a", "tip": "cod", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt", "critic": 0}
CL = {"kind": "claude", "plata": "test", "familie": "zeta", "args": ["--permission-mode", "auto"]}


def cl(m, **rulare):
    m.agenti(agenti={"cl": CL}, rutare={"cod": ["cl"]})
    m.scrie([A], **rulare)


def test_orch_porneste_claude_prin_api_cu_env_fara_linie_in_shell(m):
    cl(m, transport="orch")
    assert m.run() == 0
    api = m.fals.api
    assert "tab.create" in api.metode and "agent.start" in api.metode and "agent.wait" in api.metode
    assert all(env == {"INVATARE_OPRIT": "1"} for env in api.env.values()) and api.env
    assert not [a for a in m.fals.apeluri if a[:2] == ("pane", "run")]     # nicio linie tastată în shell
    assert not [a for a in m.fals.apeluri if a[:2] == ("agent", "start") and "--timeout" in a]  # nu pe CLI
    start = m.ev("start", nod="a", agent="cl")
    assert start and start[0]["transport"] == "orch" and start[0]["pornire_sec"] >= 0
    assert m.stare()["noduri"]["a"]["status"] == "aprobat"


def test_implicit_ramane_cli_herdr_si_masoara_pornirea(m, monkeypatch):
    monkeypatch.delenv("SUPERBORIS_TRANSPORT", raising=False)
    cl(m)
    assert m.run() == 0
    assert not m.fals.api.metode                                          # API-ul nu e atins
    assert [a for a in m.fals.apeluri if a[:2] == ("agent", "start")]
    start = m.ev("start", nod="a", agent="cl")
    assert start[0]["transport"] == "herdr" and start[0]["pornire_sec"] >= 0


def test_orch_accepta_dialogul_de_incredere_in_folderul_rularii(m):
    cl(m, transport="orch")
    m.fals.erori_start["cl"] = ["agent_not_ready"]                     # pornit, dar stă într-un dialog
    m.fals.banner["cl"] = "Is this a project you trust?\n❯ No, exit\n  Yes, I trust this folder\n"
    assert m.run() == 0
    assert "agent.start" in m.fals.api.metode                           # pornit prin API, nu pe CLI
    assert ("cl", "down") in m.fals.taste and ("cl", "enter") in m.fals.taste
    assert m.ev("folder_de_incredere_acceptat")
    assert m.stare()["noduri"]["a"]["status"] == "aprobat"


def test_orch_reincearca_cat_shellul_nu_e_inca_la_prompt(m):
    cl(m, transport="orch")
    m.fals.erori_start["cl"] = ["agent_pane_busy", "agent_pane_busy"]
    assert m.run() == 0
    assert m.fals.api.metode.count("agent.start") == 3
    assert m.stare()["noduri"]["a"]["status"] == "aprobat"


def test_orch_alt_dialog_la_pornire_inchide_tabul_si_preda(m):
    m.agenti(agenti={"cl": CL, "slab": {"kind": "shell", "plata": "test", "cmd": "fals", "familie": "alfa"}},
             rutare={"cod": ["cl", "slab"]})
    m.scrie([A], transport="orch")
    m.fals.erori_start["cl"] = ["agent_not_ready"]
    m.fals.banner["cl"] = "Choose a theme\n> dark\n"                     # dialog necunoscut: nu se apasă nimic
    assert m.run() == 0
    assert m.fals.api.metode.count("agent.start") == 1 and "tab.close" in m.fals.api.metode
    assert ("cl", "enter") not in m.fals.taste and ("cl", "down") not in m.fals.taste
    tab_cl = [t for t, x in m.fals.taburi.items() if x["label"].startswith("cl")]
    assert tab_cl and not any(m.fals.taburi[t]["deschis"] for t in tab_cl)
    assert m.stare()["noduri"]["a"]["agent_final"] == "slab"


def test_transport_necunoscut_e_refuzat(m):
    cl(m, transport="socket")
    with pytest.raises(ValueError, match="rulare.transport"):
        graf.Rulare(m.gfile)
