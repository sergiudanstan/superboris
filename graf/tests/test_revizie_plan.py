"""Revizia planului scris de Claude: cei doi critici lucrează în același timp, pe agenți și familii diferite."""
import graf

A = {"id": "a", "tip": "cod", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt"}
SARCINA = "Fă un modul Python care adună două numere, cu teste."


def verdicte(m):
    """perspectivă -> agent, din verdictele criticilor de plan."""
    return {e["perspectiva"]: e["critic"] for e in m.ev(nod="_plan") if e["ev"].startswith("critic_")}


def test_criticii_planului_lucreaza_in_acelasi_timp(m):
    sosite = set()

    def retine(ctx):  # niciun critic de plan nu primește răspuns până n-au sosit ambele briefuri
        if ctx.fel != "critic_plan":
            return False
        sosite.add(ctx.brief_path.name)
        return len(sosite) < 2

    m.fals.retine = retine
    m.fals.stare_agent = {"slab": "working", "mediu": "working"}  # așteptarea nu atinge pragurile de tăcere
    m.scrie([A], sarcina=SARCINA, revizie_plan=True)
    assert m.run() == 0
    assert not m.ev("predare") and not m.ev("niciun_agent_disponibil")
    assert verdicte(m) == {"corectitudine": "slab", "sistem": "mediu"}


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
    m.scrie([A], sarcina=SARCINA, revizie_plan=True)
    assert m.run() == 0
    assert vazut == [{"_plan~critic0": "slab", "_plan~critic1": "mediu"}] * 2


def test_observatiile_ajung_la_meta_in_ordinea_perspectivelor(m):
    """Criticul „sistem” termină primul; Meta-Agentul le primește tot în ordinea corectitudine, sistem."""
    m.fals.plan = {0: "MODIFICARI\n- OBS_CORECTITUDINE\n", 1: "MODIFICARI\n- OBS_SISTEM\n"}
    m.fals.retine = lambda ctx: (ctx.fel == "critic_plan" and ctx.nr == 0
                                 and not m.ev("critic_modificari", perspectiva="sistem"))
    m.fals.stare_agent = {"slab": "working"}
    m.scrie([A], sarcina=SARCINA, revizie_plan=True, meta="la_probleme")
    assert m.run() == 0
    assert [e["perspectiva"] for e in m.ev("critic_modificari", nod="_plan")] == ["sistem", "corectitudine"]
    brief = m.brief("_meta.1.md")
    assert brief.index("OBS_CORECTITUDINE") < brief.index("OBS_SISTEM")
    assert "Criticul slab (corectitudine): MODIFICARI" in brief and "Criticul mediu (sistem): MODIFICARI" in brief


def test_la_predare_criticii_nu_ajung_pe_acelasi_agent(m):
    m.fals.epuizati = {"slab", "mediu"}  # primele două alegeri n-au tokeni: ambii critici predau în același timp
    m.scrie([A], sarcina=SARCINA, revizie_plan=True)
    assert m.run() == 0
    assert sorted(verdicte(m).values()) == ["jude", "tare"]


def test_criticul_care_preda_ocoleste_agentul_celuilalt_si_dupa_ce_acela_a_terminat(m):
    m.fals.epuizati = {"mediu"}          # „slab” a terminat de mult când „mediu” predă: tot nu e ales a doua oară
    m.scrie([A], sarcina=SARCINA, revizie_plan=True)
    assert m.run() == 0
    assert verdicte(m) == {"corectitudine": "slab", "sistem": "tare"}


def test_cu_o_singura_familie_criticii_iau_totusi_agenti_diferiti(m):
    m.agenti(rutare={"critic": ["slab", "slab2"]})  # amândoi din familia alfa
    m.scrie([A], sarcina=SARCINA, revizie_plan=True)
    assert m.run() == 0
    assert verdicte(m) == {"corectitudine": "slab", "sistem": "slab2"}


def test_cu_un_singur_agent_judeca_un_singur_critic(m):
    m.agenti(rutare={"critic": ["jude"]})
    m.scrie([A], sarcina=SARCINA, revizie_plan=True)
    assert m.run() == 0
    assert verdicte(m) == {"corectitudine": "jude"}
    assert m.ev("niciun_agent_disponibil", nod="_plan~critic1")


def test_un_critic_cazut_nu_opreste_revizia(m, monkeypatch):
    trimite = graf.Rulare.trimite

    def cade_la_al_doilea(self, pane, agent, text):
        if "_plan.critic1.md" in text:
            raise RuntimeError("panoul a dispărut")
        return trimite(self, pane, agent, text)

    monkeypatch.setattr(graf.Rulare, "trimite", cade_la_al_doilea)
    m.fals.plan = {0: "MODIFICARI\n- OBS_CORECTITUDINE\n"}
    m.scrie([A], sarcina=SARCINA, revizie_plan=True, meta="la_probleme", echipa=["slab", "mediu"])
    assert m.run() == 0
    assert "panoul a dispărut" in m.ev("eroare", nod="_plan~critic1")[0]["err"]
    assert "OBS_CORECTITUDINE" in m.brief("_meta.1.md")          # observația celuilalt critic ajunge la Meta-Agent
    assert all(e["ocupat"] is None for e in m.R.echipa.values())  # tabul de echipă al criticului căzut e iar liber
    assert "mediu · a~critic0" not in [t["label"] for t in m.fals.taburi.values()]
