"""Revizia planului scris de Claude: cei doi critici lucrează în același timp, pe agenți și familii diferite."""
import json

import pytest

import graf

A = {"id": "a", "tip": "cod", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt"}
SARCINA = "Fă un modul Python care adună două numere, cu teste."


def verdicte(m):
    """perspectivă -> agent, din verdictele criticilor de plan."""
    return {e["perspectiva"]: e["critic"] for e in m.ev(nod="_plan") if e["ev"].startswith("critic_")}


def ruleaza(m, **rulare):
    m.scrie([A], sarcina=SARCINA, revizie_plan="complet", **rulare)
    assert m.run() == 0
    return verdicte(m)


# ---------- în același timp ----------
def test_criticii_planului_lucreaza_in_acelasi_timp(m):
    sosite = set()

    def retine(ctx):  # niciun critic de plan nu primește răspuns până n-au sosit ambele briefuri
        if ctx.fel != "critic_plan":
            return False
        sosite.add(ctx.brief_path.name)
        return len(sosite) < 2

    m.fals.retine = retine
    m.fals.stare_agent = {"slab": "working", "mediu": "working"}  # așteptarea nu atinge pragurile de tăcere
    assert ruleaza(m) == {"corectitudine": "slab", "sistem": "mediu"}
    assert not m.ev("predare") and not m.ev("niciun_agent_disponibil")


def test_agentii_sunt_impartiti_inainte_sa_porneasca_vreun_critic(m, monkeypatch):
    """„Corectitudine” primește primul agent din lanț, oricare fir ar ajunge primul la alegere."""
    vazut = []
    executa = graf.Rulare.executa

    def spion(self, nid, *a, **kw):
        if kw.get("grup") is not None:
            with self.lock:
                vazut.append(dict(kw["grup"]))
        return executa(self, nid, *a, **kw)

    monkeypatch.setattr(graf.Rulare, "executa", spion)
    ruleaza(m)
    assert vazut == [{"_plan~critic0": "slab", "_plan~critic1": "mediu"}] * 2


def test_observatiile_ajung_la_meta_in_ordinea_perspectivelor(m):
    """Criticul „sistem” termină primul; Meta-Agentul le primește tot în ordinea corectitudine, sistem."""
    m.fals.plan = {0: "MODIFICARI\n- OBS_CORECTITUDINE\n", 1: "MODIFICARI\n- OBS_SISTEM\n"}
    m.fals.retine = lambda ctx: (ctx.fel == "critic_plan" and ctx.nr == 0
                                 and not m.ev("critic_modificari", perspectiva="sistem"))
    m.fals.stare_agent = {"slab": "working"}
    ruleaza(m, meta="la_probleme")
    assert [e["perspectiva"] for e in m.ev("critic_modificari", nod="_plan")] == ["sistem", "corectitudine"]
    brief = m.brief("_meta.1.md")
    assert brief.index("OBS_CORECTITUDINE") < brief.index("OBS_SISTEM")
    assert "Criticul slab (corectitudine): MODIFICARI" in brief and "Criticul mediu (sistem): MODIFICARI" in brief


# ---------- agenți și familii diferite ----------
def test_criticii_nu_impart_familia_cat_exista_alta(m):
    m.agenti(rutare={"critic": ["slab", "slab2", "mediu"]})  # slab și slab2 sunt din aceeași familie
    assert ruleaza(m) == {"corectitudine": "slab", "sistem": "mediu"}


def test_niciun_critic_din_familia_anthropic_cat_exista_alta(m):
    m.agenti(agenti={"claudiu": {"kind": "shell", "plata": "test", "cmd": "fals", "familie": "anthropic"}},
             rutare={"critic": ["claudiu", "slab", "mediu"]})  # planul e scris de Claude: nu-l judecă tot Claude
    assert ruleaza(m) == {"corectitudine": "slab", "sistem": "mediu"}


def test_agentul_fara_tokeni_dinainte_e_sarit_la_impartire(m):
    (m.skill / "stare_agenti.json").write_text(json.dumps({"slab": {"epuizat_pana": "2999-01-01T00:00:00"}}), encoding="utf-8")
    assert ruleaza(m) == {"corectitudine": "mediu", "sistem": "tare"}


def test_cu_o_singura_familie_criticii_iau_totusi_agenti_diferiti(m):
    m.agenti(rutare={"critic": ["slab", "slab2"]})
    assert ruleaza(m) == {"corectitudine": "slab", "sistem": "slab2"}


def test_cu_un_singur_agent_judeca_un_singur_critic(m):
    m.agenti(rutare={"critic": ["jude"]})
    assert ruleaza(m) == {"corectitudine": "jude"}
    assert m.ev("niciun_agent_disponibil", nod="_plan~critic1")


# ---------- la predare ----------
def test_la_predare_criticii_nu_ajung_pe_acelasi_agent(m):
    m.fals.epuizati = {"slab", "mediu"}  # primele două alegeri n-au tokeni: ambii critici predau în același timp
    assert sorted(ruleaza(m).values()) == ["jude", "tare"]


def test_criticul_care_preda_ocoleste_agentul_celuilalt_si_dupa_ce_acela_a_terminat(m):
    m.fals.epuizati = {"mediu"}
    m.fals.stare_agent = {"mediu": "working"}
    # „mediu” își arată lipsa de tokeni abia după verdictul lui „slab”: la predare celălalt critic a terminat deja
    m.fals.retine = lambda ctx: (ctx.fel == "critic_plan" and ctx.agent == "mediu"
                                 and not m.ev("critic_aprobat", perspectiva="corectitudine"))
    assert ruleaza(m) == {"corectitudine": "slab", "sistem": "tare"}
    ev = [(e["nod"], e["ev"]) for e in m.ev()]
    assert ev.index(("_plan", "critic_aprobat")) < ev.index(("_plan~critic1", "predare"))


def test_la_predare_criticul_ocoleste_si_familia_celuilalt(m):
    m.agenti(rutare={"critic": ["slab", "mediu", "slab2", "tare"]})
    m.fals.epuizati = {"mediu"}          # „sistem” predă: slab2 e liber, dar e din familia criticului „corectitudine”
    assert ruleaza(m) == {"corectitudine": "slab", "sistem": "tare"}


def test_la_predare_criticul_poate_ramane_in_familia_lui(m):
    m.agenti(rutare={"critic": ["slab", "slab2", "mediu", "tare"]})
    m.fals.epuizati = {"slab"}           # doar familia celuilalt critic e ocolită, nu și cea a agentului predat
    assert ruleaza(m) == {"corectitudine": "slab2", "sistem": "mediu"}


@pytest.mark.parametrize("celalalt_lucreaza_inca", [True, False])
def test_criticul_tacut_e_predat_fara_sa_ia_agentul_celuilalt(m, celalalt_lucreaza_inca):
    m.fals.tacuti = {"slab"}
    if celalalt_lucreaza_inca:           # „mediu” răspunde abia după ce „slab” a fost predat
        m.fals.stare_agent = {"mediu": "working"}
        m.fals.retine = lambda ctx: ctx.fel == "critic_plan" and ctx.agent == "mediu" and not m.ev("predare")
    m.scrie([dict(A, agenti=["jude"], doar=True, critic=0)], sarcina=SARCINA, revizie_plan="complet")
    assert m.run() == 0
    assert verdicte(m) == {"corectitudine": "tare", "sistem": "mediu"}
    assert [(e["nod"], e["motiv"]) for e in m.ev("predare")] == [("_plan~critic0", "tacut")]


def test_agentul_care_nu_porneste_e_inlocuit_fara_sa_ia_agentul_celuilalt(m):
    m.agenti(agenti={"lent": {"kind": "grok", "plata": "test", "familie": "zeta", "args": []}},
             rutare={"critic": ["lent", "slab", "mediu", "tare"]})
    m.fals.erori_start["lent"] = ["agent_pane_busy"] * 3
    assert ruleaza(m) == {"corectitudine": "mediu", "sistem": "slab"}
    assert m.ev("pornire_esuata", nod="_plan~critic0")


# ---------- un critic căzut ----------
def _cade(monkeypatch, k):
    """Trimiterea briefului către criticul `k` al planului ridică o eroare."""
    trimite = graf.Rulare.trimite

    def cade(self, pane, agent, text):
        if f"_plan.critic{k}.md" in text:
            raise RuntimeError("panoul a dispărut")
        return trimite(self, pane, agent, text)

    monkeypatch.setattr(graf.Rulare, "trimite", cade)


@pytest.mark.parametrize("k,ramasa", [(0, "OBS_SISTEM"), (1, "OBS_CORECTITUDINE")])
def test_un_critic_cazut_nu_opreste_revizia(m, monkeypatch, k, ramasa):
    _cade(monkeypatch, k)
    m.fals.plan = {0: "MODIFICARI\n- OBS_CORECTITUDINE\n", 1: "MODIFICARI\n- OBS_SISTEM\n"}
    ruleaza(m, meta="la_probleme", echipa=["slab", "mediu"])
    assert "panoul a dispărut" in m.ev("eroare", nod=f"_plan~critic{k}")[0]["err"]
    brief = m.brief("_meta.1.md")
    assert ramasa in brief and brief.count("OBS_") == 1          # observația celuilalt critic ajunge la Meta-Agent
    # trimiterea a căzut într-un tab de echipă: întâi s-a încercat un tab nou pentru același agent, apoi criticul a căzut
    assert m.ev("tab_fara_agent", nod=f"_plan~critic{k}")
    assert all(e["ocupat"] is None for e in m.R.echipa.values())  # niciun tab de echipă rămas ocupat
    assert not [t["label"] for t in m.fals.taburi.values() if t["deschis"] and " · " in t["label"]]  # nici taburi de sarcină


def test_criticul_cazut_nu_lasa_deschis_tabul_lui(m, monkeypatch):
    _cade(monkeypatch, 1)
    ruleaza(m)                           # fără echipă: fiecare critic are tabul lui
    assert m.ev("eroare", nod="_plan~critic1")
    assert "mediu · _plan~critic1" in [t["label"] for t in m.fals.taburi.values()]
    assert not [t["label"] for t in m.fals.taburi.values() if t["deschis"]]


# ---------- 0.6.0: un critic de plan implicit (acțiunea creează informație) ----------
def test_revizia_implicita_are_un_singur_critic_care_judeca_din_ambele_perspective(m):
    m.scrie([A], sarcina=SARCINA, revizie_plan=True)
    assert m.run() == 0
    assert list(verdicte(m)) == ["corectitudine"]
    assert m.ev("revizie_un_critic")
    brief = m.brief("_plan.critic0.md")
    assert "CORECTITUDINEA" in brief and "SISTEMIC" in brief                   # ambele perspective într-un critic
    assert not (m.gd / "briefs" / "_plan.critic1.md").exists()


def test_plan_mare_primeste_doi_critici_si_fara_complet(m):
    noduri = [dict(A, id=f"n{k}", iesiri=[f"n{k}.txt"], verificare=f"test -f n{k}.txt", brief=f"Scrie n{k}.txt.")
              for k in range(graf.PRAG_PLAN_MARE + 1)]
    m.scrie(noduri, sarcina=SARCINA, revizie_plan=True)
    assert m.run() == 0
    assert set(verdicte(m)) == {"corectitudine", "sistem"} and not m.ev("revizie_un_critic")


def test_revizie_plan_necunoscuta_e_refuzata(m):
    m.scrie([A], sarcina=SARCINA, revizie_plan="dubla")
    with pytest.raises(ValueError, match="revizie_plan"):
        graf.Rulare(m.gfile)


def test_succesul_ajunge_la_criticul_planului_si_la_criticul_de_sistem(m):
    m.scrie([A], sarcina=SARCINA, revizie_plan=True, critic_final=True, succes="a.txt există și conține „gata”")
    assert m.run() == 0
    for b in ("_plan.critic0.md", "_sistem.md"):
        assert "Starea finală acceptată" in m.brief(b) and "a.txt există și conține „gata”" in m.brief(b), b


def test_succes_gol_e_refuzat(m):
    m.scrie([A], sarcina=SARCINA, succes="   ")
    with pytest.raises(ValueError, match="succes"):
        graf.Rulare(m.gfile)


def test_cu_aprobare_observatiile_planului_le_aplica_dispecerul_nu_meta(m):
    """0.6.3 (testele A/B din 01.12.2026: Meta pe planul inițial a costat 10 și 8,5 min înainte de aprobare): când
    rularea se oprește oricum pentru aprobare, observațiile criticului de plan ajung în graf_propus.md și în
    observatii_plan.md, iar dispecerul (Claude, deja în sesiune) le aplică în graf.yaml; Meta-Agentul nu pornește."""
    m.fals.plan = {0: "MODIFICARI\n- OBS_PLAN_DE_APLICAT\n"}
    m.scrie([A], sarcina=SARCINA, revizie_plan=True, aprobare=True, meta="la_probleme")
    assert m.run() == 3
    assert not m.ev("meta_start")
    assert m.ev("observatii_pentru_dispecer", nod="_plan")
    assert "OBS_PLAN_DE_APLICAT" in (m.gd / "observatii_plan.md").read_text(encoding="utf-8")
    propus = (m.gd / "graf_propus.md").read_text(encoding="utf-8")
    assert "Observațiile criticului de plan" in propus and "OBS_PLAN_DE_APLICAT" in propus


def test_dupa_editarea_dispecerului_primul_resume_republica_iar_al_doilea_aproba(m):
    """Revizia PR #94: aprobarea e legată de planul publicat. Dispecerul aplică observațiile în graf.yaml, un `resume`
    republică propunerea (exit 3, fără aprobare), iar „da”-ul utilizatorului vine pe planul nou."""
    import yaml
    m.fals.plan = {0: "MODIFICARI\n- OBS\n"}
    m.scrie([A], sarcina=SARCINA, revizie_plan=True, aprobare=True, meta="la_probleme")
    assert m.run() == 3
    g = yaml.safe_load(m.gfile.read_text(encoding="utf-8"))
    g["noduri"][0]["brief"] = "Scrie a.txt (observația aplicată)."
    m.gfile.write_text(yaml.safe_dump(g, allow_unicode=True), encoding="utf-8")
    assert m.cli("resume", m.gfile) == 3                 # republicat, nu aprobat
    assert "observația aplicată" in (m.gd / "plan_efectiv.yaml").read_text(encoding="utf-8")
    assert m.cli("resume", m.gfile) == 0                 # „da” pe planul nou
