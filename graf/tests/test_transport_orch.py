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


# ---------- pasul 3: așteptarea pe evenimente ----------

def lucreaza(m, secunde, apoi=None):
    """Builderul `cl` lucrează `secunde` virtuale (herdr-ul fals îl arată „working”), apoi termină; `apoi(ctx)` se cheamă
    o dată, la expirare, înainte de răspuns."""
    sosit = {}

    def retine(ctx):
        if ctx.agent != "cl" or ctx.fel != "builder":
            return False
        t0 = sosit.setdefault(ctx.brief_path, m.ceas.time())
        if m.ceas.time() - t0 < secunde:
            return True
        if apoi and not sosit.get("apoi"):
            sosit["apoi"] = True
            apoi(ctx)
        return False

    m.fals.retine = retine


@pytest.mark.parametrize("transport,maxim", [("herdr", None), ("orch", 10)])
def test_cat_evenimentele_spun_working_starea_nu_se_mai_cere_pe_cli(m, monkeypatch, transport, maxim):
    monkeypatch.delenv("SUPERBORIS_TRANSPORT", raising=False)
    cl(m, transport=transport)
    lucreaza(m, 180)
    assert m.run() == 0
    cereri = len([a for a in m.fals.apeluri if a[:2] == ("agent", "get")])
    if maxim is None:
        assert cereri >= 30                       # pe CLI: o cerere la 5 s, ~36 în 3 minute
    else:
        assert cereri <= maxim, cereri            # pe evenimente: doar verificarea directă la 30 s
    assert m.stare()["noduri"]["a"]["status"] == "aprobat"


def test_abonarile_se_inchid_la_orice_iesire_din_asteptare(m):
    cl(m, transport="orch")
    lucreaza(m, 30)
    assert m.run() == 0
    assert m.fals.api.abonari and all(s.closed for s in m.fals.api.abonari)


def test_panoul_inchis_cat_evenimentul_spune_working_e_prins_de_verificarea_directa(m):
    """herdr nu trimite nimic când un panou se închide: ultima stare rămâne „working”, iar verificarea directă de la
    30 s trebuie să-l prindă și să predea nodul."""
    m.agenti(agenti={"cl": CL, "slab": {"kind": "shell", "plata": "test", "cmd": "fals", "familie": "alfa"}},
             rutare={"cod": ["cl", "slab"]})
    m.scrie([A], transport="orch")
    inchis = {}

    def retine(ctx):
        if ctx.agent != "cl":
            return False
        t0 = inchis.setdefault("t0", m.ceas.time())
        if m.ceas.time() - t0 > 40 and "la" not in inchis:
            inchis["la"] = m.ceas.time()
            m.fals.iesiti.add(ctx.pane and next(k for k, v in m.fals.panouri.items() if v is ctx.pane))
        return True                                  # nu termină niciodată

    m.fals.retine = retine
    assert m.run() == 0
    pred = m.ev("predare", nod="a", de_la="cl")
    assert pred and pred[0]["motiv"] == "inchis"
    assert m.stare()["noduri"]["a"]["agent_final"] == "slab"


# ---------- reparația din bancă: promptul trimis înainte să apară caseta ❯ ----------

def test_orch_asteapta_caseta_inainte_sa_considere_agentul_gata(m, monkeypatch):
    """Banca (03.12.2026): pe orch, `agent.wait` a întors `idle` înainte ca Claude să-și deseneze caseta, iar
    sarcina a ajuns în PowerShell; agentul era predat ca „tăcut” după ~95 s. Acum pornirea așteaptă caseta."""
    monkeypatch.delenv("SUPERBORIS_TRANSPORT", raising=False)
    cl(m, transport="orch")
    m.fals.caseta_tarzie = {"cl": 3}
    assert m.run() == 0
    assert m.fals.api.metode.count("pane.read") >= 3
    assert not m.ev("predare", nod="a")
    assert m.stare()["noduri"]["a"]["agent_final"] == "cl"


def test_orch_fara_caseta_pornirea_cade_si_nodul_se_preda(m):
    m.agenti(agenti={"cl": CL, "slab": {"kind": "shell", "plata": "test", "cmd": "fals", "familie": "alfa"}},
             rutare={"cod": ["cl", "slab"]})
    m.scrie([A], transport="orch")
    m.fals.caseta_tarzie = {"cl": -1}                                    # Claude nu ajunge niciodată gata
    assert m.run() == 0
    tab_cl = [t for t, x in m.fals.taburi.items() if x["label"].startswith("cl")]
    assert tab_cl and not any(m.fals.taburi[t]["deschis"] for t in tab_cl)
    assert m.stare()["noduri"]["a"]["agent_final"] == "slab"


def test_orch_dupa_dialogul_de_incredere_asteapta_caseta(m, monkeypatch):
    """Banca, a doua rundă (03.12.2026): tabul de echipă trecea prin dialogul de încredere; după Enter, Claude își
    termina pornirea, iar sarcina trimisă imediat ajungea înaintea casetei și se pierdea."""
    monkeypatch.delenv("SUPERBORIS_TRANSPORT", raising=False)
    cl(m, transport="orch")
    m.fals.erori_start["cl"] = ["agent_not_ready"]
    m.fals.banner["cl"] = "Is this a project you trust?\n❯ No, exit\n  Yes, I trust this folder\n"
    m.fals.caseta_tarzie = {"cl": 3}
    assert m.run() == 0
    assert m.ev("folder_de_incredere_acceptat")
    assert not m.ev("predare", nod="a")
    assert m.stare()["noduri"]["a"]["agent_final"] == "cl"
