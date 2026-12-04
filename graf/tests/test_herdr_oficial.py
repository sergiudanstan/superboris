"""Runner-ul vorbește cu herdr ca în skill-ul oficial herdr (~/.agents/skills/herdr): agenții recunoscuți pornesc
cu `agent start`, primesc sarcina cu `agent prompt --wait`, se citesc, se întreabă și se opresc prin comenzile
`agent`, iar o sarcină nu se retrimite niciodată. Văzut pe viu pe 26.11.2026, cu qwen, agy, codex și opencode."""
import yaml

import graf
from conftest import GRAF

A = {"id": "a", "tip": "cod", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt", "critic": 0}
B = {"id": "b", "tip": "cod", "depinde_de": ["a"], "brief": "Scrie b.txt.", "iesiri": ["b.txt"],
     "verificare": "test -f b.txt", "critic": 0}
AGY = {"kind": "agy", "plata": "test", "familie": "google", "args": ["--model", "x"]}
GROK = {"kind": "grok", "plata": "test", "familie": "zeta", "args": []}


def apeluri(m, *prefix):
    return [a for a in m.fals.apeluri if a[:len(prefix)] == prefix]


def test_agy_porneste_cu_agent_start_dupa_ce_aliasul_e_scos(m, monkeypatch):
    """Pe viu: aliasul `agy` (wrapper-ul agy_click.py) punea agy sub Python și `agent start` expira."""
    monkeypatch.setenv("SHELL", "/bin/zsh")
    monkeypatch.setattr(graf, "WINDOWS", False)
    m.agenti(agenti={"agyt": AGY})
    m.scrie([A])
    R = graf.Rulare(m.gfile)
    pane, _ = R.porneste("agyt", "agyt · a")
    pornire = [a[:3] for a in m.fals.apeluri if a[:2] in (("pane", "run"), ("agent", "start"))]
    assert pornire == [("pane", "run", pane), ("agent", "start", pornire[1][2])]
    assert apeluri(m, "pane", "run")[0][3] == "unalias agy 2>/dev/null; export INVATARE_OPRIT=1"
    start = apeluri(m, "agent", "start")[0]
    assert start[start.index("--kind") + 1] == "agy" and start[start.index("--") + 1:] == ("--model", "x")


def test_dialogul_de_incredere_al_lui_agy_opreste_pornirea(m, monkeypatch):
    """Pe viu: într-un folder neîncrezut, herdr raportează agy idle, deși pe ecran e „Do you trust…”."""
    monkeypatch.setattr(graf, "WINDOWS", False)
    m.agenti(agenti={"agyt": AGY})
    m.fals.banner["agyt"] = "Do you trust the contents of this project?\n> Yes, I trust this folder"
    m.scrie([A])
    R = graf.Rulare(m.gfile)
    try:
        R.porneste("agyt", "agyt · a")
        raise AssertionError("pornirea trebuia să cadă")
    except RuntimeError as e:
        assert "încredere" in str(e)
    assert not apeluri(m, "agent", "prompt") and not any(t["deschis"] for t in m.fals.taburi.values())


def test_promptul_fara_activitate_se_noteaza_si_nu_se_retrimite(m):
    m.agenti(agenti={"lent": GROK}, rutare={"cod": ["lent", "slab"]})
    m.fals.fara_activitate = {"lent"}                     # promptul ajunge, dar herdr nu vede tura pornind în 5 s
    m.scrie([A])
    assert m.run() == 0
    prompturi = apeluri(m, "agent", "prompt")
    assert len(prompturi) == 1 and "--wait" in prompturi[0]
    assert m.ev("prompt_fara_activitate", nod="a", agent="lent")
    assert m.stare()["noduri"]["a"]["agent_final"] == "lent"


def test_promptul_ramas_in_caseta_primeste_enter_si_nu_se_preda(m):
    """Văzut pe viu (03.12.2026, Haiku, Sonnet și Opus): după `agent prompt --wait` → agent_prompt_stalled, textul
    stătea netrimis în caseta `❯`; runner-ul aștepta ~100 s, marca agentul „tăcut” și preda nodul. Ca în skill-ul
    oficial herdr: se citește ecranul înainte de a decide ce se trimite; textul din casetă primește doar Enter."""
    m.agenti(agenti={"lent": GROK}, rutare={"cod": ["lent", "slab"]})
    m.fals.fara_enter = {"lent"}
    m.scrie([A])
    assert m.run() == 0
    assert ("lent", "enter") in m.fals.taste
    assert len(apeluri(m, "agent", "prompt")) == 1           # promptul nu se retrimite: primește doar Enter
    assert m.ev("prompt_enter_retrimis", nod="a", agent="lent")
    assert not m.ev("prompt_fara_activitate", nod="a")
    assert not m.ev("predare", nod="a")
    assert m.stare()["noduri"]["a"]["agent_final"] == "lent"


def test_promptul_aparut_tarziu_in_caseta_primeste_enter_in_asteptare(m):
    """Văzut pe viu (03.12.2026, proba cu 2 noduri): la verificarea de imediat după agent_prompt_stalled caseta era
    goală, iar textul a apărut abia mai târziu; agentul era predat ca „tăcut” cu textul încă în casetă."""
    m.agenti(agenti={"lent": GROK}, rutare={"cod": ["lent", "slab"]})
    m.fals.enter_tarziu = {"lent"}
    m.scrie([A])
    assert m.run() == 0
    assert m.fals.taste.count(("lent", "enter")) == 1
    assert len(apeluri(m, "agent", "prompt")) == 1
    assert m.ev("prompt_enter_retrimis", nod="a", agent="lent", cand="asteptare")
    assert not m.ev("predare", nod="a")
    assert m.stare()["noduri"]["a"]["agent_final"] == "lent"


def test_promptul_ajuns_fara_activitate_nu_primeste_enter(m):
    """Textul nu e în casetă (a ajuns, tura doar n-a fost văzută pornind): nicio tastă în plus."""
    m.agenti(agenti={"lent": GROK}, rutare={"cod": ["lent", "slab"]})
    m.fals.fara_activitate = {"lent"}
    m.scrie([A])
    assert m.run() == 0
    assert ("lent", "enter") not in m.fals.taste
    assert not m.ev("prompt_enter_retrimis", nod="a")


def test_agentul_recunoscut_se_citeste_si_se_intreaba_prin_comenzile_agent(m):
    m.agenti(agenti={"lent": GROK}, rutare={"cod": ["lent", "slab"]})
    m.scrie([A])
    R = graf.Rulare(m.gfile)
    pane, _ = R.porneste("lent", "lent · a")
    brief, gata = R.scrie_brief("a", 1, 1, ""), R.semn("a.1")
    R.trimite(pane, "lent", f"Citește și execută integral sarcina din {brief}.")
    m.fals.apeluri.clear()
    gata.unlink()                                         # agentul a răspuns deja; așteptarea face măcar o citire
    m.fals.tacuti = {"lent"}
    R.asteapta(pane, "lent", gata, 0)
    pe_panou = [a[:2] for a in m.fals.apeluri if pane in a]
    assert ("agent", "read") in pe_panou and ("agent", "get") in pe_panou
    assert ("pane", "read") not in pe_panou and ("pane", "get") not in pe_panou
    citire = apeluri(m, "agent", "read")[0]
    assert citire[citire.index("--source") + 1] == "recent-unwrapped"


def test_tura_agentului_recunoscut_se_opreste_cu_agent_send_keys(m):
    m.agenti(agenti={"lent": GROK}, rutare={"cod": ["lent", "slab"]})
    m.scrie([A])
    R = graf.Rulare(m.gfile)
    pane, _ = R.porneste("lent", "lent · a")
    m.fals.apeluri.clear()
    assert R.intrerupe(pane, "lent")
    assert apeluri(m, "agent", "send-keys") == [("agent", "send-keys", pane, "esc")]
    assert not apeluri(m, "pane", "send-keys")


def test_golirea_contextului_asteapta_fara_until_repetat(m):
    """Skill-ul oficial: `agent wait` fără `--until` așteaptă deja idle, done sau blocked."""
    m.agenti(agenti={"lent": dict(GROK, reset="/new")}, rutare={"cod": ["lent"]})
    m.scrie([A, B], echipa=["lent"])
    assert m.run() == 0
    asteptari = apeluri(m, "agent", "wait")
    assert asteptari and all("--until" not in a for a in asteptari)
    assert ("lent", "/new") in m.fals.comenzi


def test_dialogul_de_incredere_al_lui_agy_nu_primeste_tastele_lui_claude(m, monkeypatch):
    """Din revizia independentă: `down` + `enter` sunt pentru dialogul lui claude. La agy, `down` mută selecția de pe
    „Yes, I trust this folder”: dacă pornirea cade cu dialogul pe ecran, agy nu primește nicio tastă."""
    monkeypatch.setattr(graf, "WINDOWS", False)
    m.agenti(agenti={"agyt": AGY})
    m.fals.banner["agyt"] = "Do you trust the contents of this project?\n> Yes, I trust this folder"
    m.fals.erori_start["agyt"] = ["agent_not_ready"]
    m.scrie([A])
    R = graf.Rulare(m.gfile)
    try:
        R.porneste("agyt", "agyt · a")
        raise AssertionError("pornirea trebuia să cadă")
    except RuntimeError:
        pass
    assert [k for a, k in m.fals.taste if a == "agyt"] == []


def test_agentul_idle_care_a_lucrat_si_isi_misca_ecranul_nu_e_tacut(m):
    """Din revizia independentă și din skill-ul oficial: agy și grok pot fi idle cât lucrează în fundal.
    Mișcarea ecranului se ignoră doar la un agent nevăzut lucrând (ecranul de pornire)."""
    m.agenti(agenti={"lent": GROK}, rutare={"cod": ["lent", "slab"]})
    m.fals.tacuti, m.fals.stare_agent["lent"] = {"lent"}, "idle"
    m.scrie([A])
    R = graf.Rulare(m.gfile)
    pane, _ = R.porneste("lent", "lent · a")
    brief, gata = R.scrie_brief("a", 1, 1, ""), R.semn("a.1")
    assert R.trimite(pane, "lent", f"Citește și execută integral sarcina din {brief}.") == "trimis"
    citiri, orig = [0], m.fals._apel

    def apel(a):                                            # lucrează în fundal 200 s: ecranul se mișcă, herdr zice idle
        if a[:2] == ("agent", "read"):
            citiri[0] += 1
            if citiri[0] == 40:
                gata.write_text("GATA\n", encoding="utf-8")
            m.fals.panouri[pane]["text"] += "."
        return orig(a)

    m.fals._apel = apel
    assert R.asteapta(pane, "lent", gata, 0, a_lucrat=True)[0] == "gata"


def test_promptul_cu_activitate_vazuta_conteaza_ca_lucru(m):
    """`agent prompt --wait` reușit = herdr a văzut tura pornind. Agentul care termină repede fără fișierul gata
    primește ghiontul, nu e predat ca tăcut."""
    m.agenti(agenti={"lent": GROK}, rutare={"cod": ["lent", "slab"]})
    m.fals.tacuti, m.fals.stare_agent["lent"] = {"lent"}, "done"
    m.scrie([A])
    assert m.run() == 0
    assert m.ev("predare", de_la="lent", motiv="tacut")
    assert any("creează fișierul" in t for a, t in m.fals.comenzi if a == "lent")   # a primit întâi ghiontul


def test_unalias_esuat_nu_opreste_pornirea_lui_agy(m, monkeypatch):
    """Din revizia independentă (runda 3): `unalias` e doar o curățenie; dacă herdr îl refuză, agy pornește oricum."""
    monkeypatch.setattr(graf, "WINDOWS", False)
    m.agenti(agenti={"agyt": AGY})
    orig = m.fals._apel

    def apel(a):
        if a[:2] == ("pane", "run") and a[3].startswith("unalias "):
            raise RuntimeError('herdr: {"error":{"code":"input_too_long","message":"refuzat"}}')
        return orig(a)

    m.fals._apel = apel
    m.scrie([A])
    R = graf.Rulare(m.gfile)
    R.porneste("agyt", "agyt · a")
    assert apeluri(m, "agent", "start")


def test_ghiontul_refuzat_pentru_ca_agentul_e_blocat_nu_opreste_nodul(m):
    """Din revizia independentă (rundele 1 și 3): agentul devine blocked între citirea stării și ghiont; herdr
    refuză promptul cu agent_blocked. Așteptarea continuă, iar regula de 2 minute pentru „blocat” decide."""
    m.agenti(agenti={"lent": GROK}, rutare={"cod": ["lent", "slab"]})
    m.fals.tacuti = {"lent"}
    m.scrie([A])
    R = graf.Rulare(m.gfile)
    pane, _ = R.porneste("lent", "lent · a")
    brief, gata = R.scrie_brief("a", 1, 1, ""), R.semn("a.1")
    R.trimite(pane, "lent", f"Citește și execută integral sarcina din {brief}.")
    orig = m.fals._apel

    def apel(a):
        if a[:2] == ("agent", "prompt"):
            m.fals.panouri[pane]["stare"] = "blocked"
            raise RuntimeError('herdr: {"error":{"code":"agent_blocked","message":"agent is blocked"}}')
        return orig(a)

    m.fals._apel = apel
    assert R.asteapta(pane, "lent", gata, 0, a_lucrat=True)[0] == "blocat"


def test_clear_se_trimite_fara_wait(m):
    """Măsurat pe viu (30.11.2026, Claude Haiku): `/clear` nu pornește o tură, deci `agent prompt --wait` cade
    în `agent_prompt_stalled` după 5,4 s, la fiecare sarcină; fără `--wait` comanda durează 0,3 s, iar
    conversația se golește la fel. Sarcina însăși pleacă tot cu `--wait`."""
    m.agenti(agenti={"lent": {**GROK, "reset": "/clear"}}, rutare={"cod": ["lent"]})
    m.scrie([A, B], echipa=["lent"])
    assert m.run() == 0
    clear = [a for a in apeluri(m, "agent", "prompt") if a[3] == "/clear"]
    sarcini = [a for a in apeluri(m, "agent", "prompt") if a[3] != "/clear"]
    assert clear and all("--wait" not in a for a in clear)
    assert sarcini and all("--wait" in a for a in sarcini)


def test_semn_gata_citit_inainte_de_interogarea_terminalului(m, monkeypatch):
    m.scrie([A])
    r = graf.Rulare(m.gfile)
    gata = r.semn("a.1")
    pauze = []
    bucati = iter(["", "GAT", "GATA", "GATA\n"])

    def termina(secunde):
        pauze.append(secunde)
        gata.write_text(next(bucati), encoding="utf-8")

    monkeypatch.setattr(m.ceas, "sleep", termina)
    assert r.asteapta("pane", "slab", gata, 0) == ("gata", 0)
    assert pauze == [1, 1, 1, 1]
    pauze.clear()
    assert r.asteapta("pane", "slab", gata, 0) == ("gata", 0)
    assert pauze == []



def test_semn_gata_are_nevoie_de_o_linie_dar_accepta_utf16(tmp_path):
    gata = tmp_path / "gata"
    assert not graf.semn_gata_complet(gata)
    gata.write_text("   \n", encoding="utf-16")
    assert not graf.semn_gata_complet(gata)
    gata.write_text("INTREABA", encoding="utf-16")
    assert not graf.semn_gata_complet(gata)
    gata.write_text("INTREABA\r\n", encoding="utf-16")
    assert graf.semn_gata_complet(gata)
