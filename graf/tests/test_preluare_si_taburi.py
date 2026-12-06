"""Găsite în rularea de test `patrulater_html` (27.11.2026), pe Windows, cu agenți reali:
- un agent rămas fără cotă sau ieșit din tab își păstra tabul de echipă deschis, deși nu mai era bun la nimic
  (cerut de utilizator: tabul se închide pe loc, după predare);
- grok ieșea imediat din tabul lui; `agent prompt` dădea `agent_not_running`, iar într-un tab care nu era de echipă
  eroarea urca și critica planului cădea, în loc să fie predată;
- codex scria ora de reset ca dată absolută, pe două rânduri („try again at Nov 29th, 2026 11:34 AM”): runner-ul
  nu o citea și îl ocolea doar 5 ore;
- la criticii planului nu prelua Claude: planul l-a scris Claude, deci familia anthropic era exclusă strict, iar
  predarea mergea la următorul agent extern (cerut de utilizator: când unul nu mai are, îl înlocuiește Claude)."""
import datetime as _dt

import pytest

import graf

AN = _dt.date.today().year + 1

A = {"id": "a", "tip": "mecanic", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt", "critic": 0}
CU_RESET = {"kind": "shell", "plata": "test", "cmd": "fals", "familie": "alfa", "reset": "/clear"}


def test_tabul_de_echipa_al_agentului_epuizat_e_inchis_imediat(m):
    m.agenti(agenti={"slab": CU_RESET})
    m.fals.epuizati = {"slab"}
    m.scrie([A], echipa=["slab"])
    assert m.run() == 0
    tab = m.ev("deschis", agent="slab")[0]["tab"]
    assert not m.fals.taburi[tab]["deschis"]                      # înainte: rămânea deschis, liber, fără cotă
    assert "slab" not in m.R.echipa and m.ev("tab_inchis", agent="slab", motiv="epuizat")
    assert m.stare()["noduri"]["a"]["agent_final"] == "mediu"


def test_agentul_care_nu_mai_ruleaza_intr_un_tab_suplimentar_e_predat_nu_cade_nodul(m):
    m.agenti(agenti={"det": {"kind": "grok", "plata": "test", "familie": "alfa", "args": []}},
             rutare={"mecanic": ["det", "mediu"]})
    m.fals.nu_ruleaza = {"det"}
    m.scrie([A])
    assert m.run() == 0
    assert not m.ev("eroare") and m.ev("predare", de_la="det", motiv="inchis")
    assert m.stare()["noduri"]["a"]["agent_final"] == "mediu"
    tab = next(e["tab"] for e in m.ev("start", agent="det"))
    assert not m.fals.taburi[tab]["deschis"]


def test_ora_de_reset_scrisa_ca_data_absoluta_pe_doua_randuri(m):
    m.scrie([A])
    R = graf.Rulare(m.gfile, reia=False)
    ecran = ("■ You’ve hit your usage limit. Upgrade to Pro (https://chatgpt.com/explore/pro), visit https://\n"
             f"chatgpt.com/settings/usage to purchase more credits or try again at Nov 29th, {AN} 11:34 AM.\n"
             "› Ask Codex to do anything\n")
    R.marcheaza_epuizat("slab", ecran)
    assert R.sa["slab"]["epuizat_pana"] == f"{AN}-11-29T11:34:00"   # anul viitor: testul nu expiră (revizia PR #38)


def test_ora_codex_de_reset_fara_data_pe_randul_urmator(m):
    m.scrie([A])
    R = graf.Rulare(m.gfile, reia=False)
    ecran = ("■ You’ve hit your usage limit. Try again at 6:00 PM.\n"
             "altă activitate\n"
             "■ You’ve hit your usage limit. Upgrade to Pro, visit settings to purchase\n"
             "more credits or try again at 8:57 PM.\n"
             "› Ask Codex to do anything\n")
    R.marcheaza_epuizat("slab", ecran)
    assert R.sa["slab"]["epuizat_pana"].endswith("T20:57:00")


@pytest.mark.parametrize("extra, mesaj, asteptat", [
    ("", "Try again at 6:00 PM.\n› Update the instructions to try again at 8:57 PM.", "18:00"),
    ("■ You’ve hit your usage limit. Try again in 2 hours.\nactivitate\n",
     "\nmore credits or try again at 8:57 PM.", "20:57"),
    ("", "\nmore credits or try again at   8:57 PM.", "20:57"),
])
def test_ora_codex_de_reset_foloseste_doar_mesajul_curent(m, extra, mesaj, asteptat):
    m.scrie([A])
    R = graf.Rulare(m.gfile, reia=False)
    R.marcheaza_epuizat("slab", f"{extra}■ You’ve hit your usage limit. {mesaj}")
    assert R.sa["slab"]["epuizat_pana"].endswith(f"T{asteptat}:00")


@pytest.mark.parametrize("forma", ["Dec 2, {an} at 3:00 PM", "Dec 2nd {an}, 3:00 PM", "Dec 2nd, {an} 3:00 PM"])
def test_variantele_datei_absolute_de_reset(m, forma):
    m.scrie([A])
    R = graf.Rulare(m.gfile, reia=False)
    R.marcheaza_epuizat("slab", "You've hit your usage limit. Try again at " + forma.format(an=AN) + ".\n")
    assert R.sa["slab"]["epuizat_pana"] == f"{AN}-12-02T15:00:00"


def test_criticul_planului_cazut_e_preluat_de_claude_chiar_daca_planul_e_al_lui_claude(m):
    m.agenti(agenti={"tare": {"kind": "shell", "plata": "test", "cmd": "fals", "familie": "anthropic"}},
             preluare={"implicit": ["tare"]}, rutare={"critic": ["slab", "mediu", "jude", "tare"]})
    m.fals.epuizati = {"slab"}
    m.scrie([A], revizie_plan=True)
    assert m.run() == 0
    assert m.ev("preluare", de_la="slab", agent="tare", familie_comuna=True)   # înainte: preluat de `jude`
    assert any(e["agent"] == "tare" for e in m.ev("start", nod="_plan~critic0"))


# ---------- regulile Meta-Agentului: o doză mică pe rulare (degradarea recursivă la date sintetice) ----------
REGULI = ["Capturile de ecran se fac după ce fonturile s-au încărcat complet.",
          "Un fișier CSV exportat declară separatorul zecimal în antet.",
          "Migrațiile bazei de date se rulează întâi pe o copie anonimizată."]


def test_peste_doza_regulile_meta_asteapta_in_reguli_propuse(m, monkeypatch):
    monkeypatch.setattr(graf, "_invatare", lambda: None)   # fără registrul invatare: doar fișierele
    m.scrie([A], max_reguli_meta=2)
    R = graf.Rulare(m.gfile, reia=False)
    inainte = (m.skill / "templates" / "reguli_builder.md").read_text(encoding="utf-8")
    for r in REGULI:
        R.regula_meta("builder", r, "a")
    nou = (m.skill / "templates" / "reguli_builder.md").read_text(encoding="utf-8")[len(inainte):]
    assert REGULI[0] in nou and REGULI[1] in nou and REGULI[2] not in nou
    propuse = (m.gd / "reguli_propuse.md").read_text(encoding="utf-8")
    assert REGULI[2] in propuse and "[builder]" in propuse
    assert m.ev("regula_amanata", rol="builder")
    R.retro()
    retro = (m.gd / "retro.md").read_text(encoding="utf-8")
    assert "Reguli scrise de Meta-Agent" in retro and "1 propuse (doza de reguli scrise direct: 2" in retro


# ---------- lista de verificare a criticului (cerințele descompuse în întrebări, refolosite între iterații) ----------
def test_criticul_primeste_lista_lui_de_verificare_aceeasi_la_fiecare_iteratie(m):
    m.fals.critici = {"a": ["MODIFICARI\n- încă o dată"]}          # prima critică respinge, a doua aprobă
    m.scrie([dict(A, critic=1, tip="cod")])
    assert m.run() == 0
    briefuri = sorted((m.gd / "briefs").glob("a.critic0.*.md"))
    assert len(briefuri) == 2
    lista = graf.cale(m.gd / "liste" / "a.critic0.md")
    assert all(lista in b.read_text(encoding="utf-8") for b in briefuri)   # același fișier, deci refolosit
    assert "nu scoți și nu reformulezi" in briefuri[0].read_text(encoding="utf-8")
    plan = graf.Rulare(m.gfile).lista_verificare("_plan.critic1")
    assert plan.name == "_plan.critic1.md" and plan.parent.is_dir()


# ---------- revizia PR #38 ----------
def test_tabul_de_echipa_al_agentului_care_nu_mai_ruleaza_e_inchis(m):
    """Cazul real: grok e în echipă și iese imediat; tabul de echipă scos din registru rămânea deschis, orfan."""
    m.agenti(agenti={"det": {"kind": "grok", "plata": "test", "familie": "alfa", "args": []}},
             rutare={"mecanic": ["det", "mediu"]})
    m.fals.nu_ruleaza = {"det"}
    m.scrie([A], echipa=["det"])
    assert m.run() == 0
    deschise = [t["label"] for t in m.fals.taburi.values() if t["deschis"]]
    assert not [l for l in deschise if l.startswith("det")], deschise       # înainte: tabul de echipă `det` rămânea
    assert m.stare()["noduri"]["a"]["agent_final"] == "mediu"


@pytest.mark.parametrize("data", ["Feb 30th, 2026 11:34 AM", "Nov 29th, 2026 24:10", "Nov 29th, 2001 11:34 AM"])
def test_o_data_de_reset_invalida_sau_trecuta_nu_strica_nodul(m, data):
    m.scrie([A])
    R = graf.Rulare(m.gfile, reia=False)
    R.marcheaza_epuizat("slab", f"You've hit your usage limit. Try again at\n{data}.\n")   # înainte: ValueError / trecut
    import datetime as dt
    assert dt.datetime.fromisoformat(R.sa["slab"]["epuizat_pana"]) > dt.datetime.now()
