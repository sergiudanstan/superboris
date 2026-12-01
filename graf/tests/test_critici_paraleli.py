"""Cei doi critici ai aceluiași nod (`critic: 2`, sau nod planner) lucrează în același timp, pe agenți și familii diferite."""
import threading

import pytest

import graf
from test_critic_lent import tine

BETA = {"kind": "shell", "plata": "test", "cmd": "fals", "familie": "beta"}
A2 = {"id": "a", "tip": "cod", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt", "critic": 2}


def verdicte(m):
    """perspectivă -> agent, din verdictele criticilor nodului `a`."""
    return {e["perspectiva"]: e["critic"] for e in m.ev(nod="a") if e["ev"].startswith("critic_")}


def ruleaza(m, nod=A2, **rulare):
    m.scrie([nod], **rulare)
    assert m.run() == 0
    return verdicte(m)


# builderul lui `a` e „slab” (alfa): criticii vin din lanțul [slab, mediu, tare, jude], fără alfa
def test_criticii_nodului_lucreaza_in_acelasi_timp(m):
    sosite = set()

    def retine(ctx):  # niciun critic nu primește răspuns până n-au sosit ambele briefuri
        if ctx.fel != "critic":
            return False
        sosite.add(ctx.brief_path.name)
        return len(sosite) < 2

    m.fals.retine = retine
    m.fals.stare_agent = {"mediu": "working", "tare": "working"}  # așteptarea nu atinge pragurile de tăcere
    assert ruleaza(m) == {"corectitudine": "mediu", "sistem": "tare"}
    assert not m.ev("predare") and not m.ev("niciun_agent_disponibil")


def test_criticii_sunt_pe_agenti_si_familii_diferite(m):
    m.agenti(rutare={"critic": ["slab", "slab2", "mediu", "tare"]})  # slab și slab2 sunt din familia builderului
    m.fals.retine = lambda ctx: ctx.fel == "critic" and len(m.fals.brieful("critic", "a")) < 2
    m.fals.stare_agent = {"mediu": "working", "tare": "working"}
    assert ruleaza(m) == {"corectitudine": "mediu", "sistem": "tare"}


def test_cu_o_singura_familie_disponibila_criticii_iau_totusi_agenti_diferiti(m):
    m.agenti(rutare={"critic": ["mediu", "tare"]}, agenti={"tare": BETA})
    assert ruleaza(m) == {"corectitudine": "mediu", "sistem": "tare"}


def test_la_predare_criticii_raman_pe_agenti_si_familii_diferite(m):
    m.fals.epuizati = {"mediu"}          # „corectitudine” predă; „tare” e al celuilalt critic, deci preia „jude”
    m.fals.stare_agent = {"mediu": "working", "tare": "working"}
    m.fals.retine = lambda ctx: ctx.fel == "critic" and ctx.agent == "tare" and not m.ev("predare")
    assert ruleaza(m) == {"corectitudine": "jude", "sistem": "tare"}


def test_la_predare_criticul_ocoleste_si_familia_celuilalt(m):
    m.agenti(rutare={"critic": ["slab", "mediu", "slab2", "tare", "jude"]},
             agenti={"slab2": BETA})  # slab2 e din familia lui „mediu”
    m.fals.epuizati = {"tare"}
    assert ruleaza(m) == {"corectitudine": "mediu", "sistem": "jude"}


# ---------- ordinea feedbackului ----------
def test_feedbackul_pastreaza_ordinea_corectitudine_sistem_chiar_daca_sistem_termina_primul(m):
    raspuns = m.fals._raspuns

    def per_critic(fel, nod, ctx):
        if fel == "critic" and ctx.brief_path.name.endswith(".1.md"):
            return "MODIFICARI\n- OBS_" + ("SISTEM" if ".critic1." in ctx.brief_path.name else "CORECTITUDINE") + "\n"
        return raspuns(fel, nod, ctx)

    m.fals._raspuns = per_critic
    m.fals.retine = lambda ctx: (ctx.fel == "critic" and ".critic0." in ctx.brief_path.name
                                 and not m.ev("critic_modificari", perspectiva="sistem"))
    m.fals.stare_agent = {"mediu": "working", "tare": "working"}
    ruleaza(m)
    assert [e["perspectiva"] for e in m.ev("critic_modificari", nod="a")] == ["sistem", "corectitudine"]
    brief = m.brief("a.2.md")
    assert brief.index("OBS_CORECTITUDINE") < brief.index("OBS_SISTEM")
    assert "Criticul mediu (corectitudine) cere modificări" in brief and "Criticul tare (sistem) cere modificări" in brief


def test_un_singur_critic_care_cere_modificari_ajunge_la_builder(m):
    m.fals.critici["a"] = ["MODIFICARI\n- OBS_UNU\n"]  # primul critic care răspunde; celălalt aprobă
    m.fals.retine = lambda ctx: ctx.fel == "critic" and ".critic1." in ctx.brief_path.name and not m.ev("critic_modificari")
    m.fals.stare_agent = {"mediu": "working", "tare": "working"}
    ruleaza(m)
    brief = m.brief("a.2.md")
    assert "OBS_UNU" in brief and brief.count("cere modificări") == 1


# ---------- un singur critic: neschimbat ----------
def test_un_nod_cu_un_critic_il_judeca_pe_firul_nodului_si_exact_ca_inainte(m, monkeypatch):
    fire = {}
    executa = graf.Rulare.executa

    def spion(self, nid, *a, **kw):
        fire[nid] = (threading.current_thread(), kw.get("grup"))
        return executa(self, nid, *a, **kw)

    monkeypatch.setattr(graf.Rulare, "executa", spion)
    assert ruleaza(m, dict(A2, critic=1)) == {"corectitudine": "mediu"}
    assert fire["a~critic0"] == (fire["a"][0], None)  # același fir, fără grup
    assert not m.ev("niciun_agent_disponibil") and m.fals.brieful("critic", "a") == ["a.critic0.1.md"]


# ---------- critic lent, critic căzut, fără agent ----------
def test_regula_criticului_lent_merge_pentru_unul_din_cei_doi(m):
    tine(m, "mediu", "critic")                       # „corectitudine” lucrează la nesfârșit; „tare” răspunde imediat
    m.fals.stare_agent["tare"] = "working"
    assert ruleaza(m) == {"corectitudine": "jude", "sistem": "tare"}  # înlocuitorul rapid nu ia agentul celuilalt
    assert [(e["nod"], e["de_la"], e["motiv"]) for e in m.ev("predare")] == [("a~critic0", "mediu", "lent")]
    assert ("mediu", "esc") in m.fals.taste and ("tare", "esc") not in m.fals.taste


@pytest.mark.parametrize("k", [0, 1])
def test_un_critic_cazut_esueaza_nodul_dupa_ce_celalalt_a_terminat(m, monkeypatch, k):
    trimite = graf.Rulare.trimite

    def cade(self, pane, agent, text):
        if f"a.critic{k}.1.md" in text:
            raise RuntimeError("panoul a dispărut")
        return trimite(self, pane, agent, text)

    monkeypatch.setattr(graf.Rulare, "trimite", cade)
    m.scrie([A2, dict(A2, id="b", depinde_de=["a"], brief="Scrie b.txt.", iesiri=["b.txt"], verificare="test -f b.txt")])
    assert m.run() != 0
    assert m.stare()["noduri"]["a"]["status"] == "esuat"
    assert "panoul a dispărut" in m.ev("eroare", nod="a")[0]["err"]
    assert len(m.ev("critic_aprobat", nod="a")) == 1  # celălalt critic și-a dus verdictul la capăt
    assert not m.fals.brieful("builder", "b")        # un nod căzut nu trece silențios: dependentul nu pornește


def test_cand_al_doilea_critic_nu_are_agent_nodul_trece_la_claude(m):
    m.agenti(rutare={"critic": ["slab", "mediu"]})   # builderul și familia lui sunt excluși: un singur critic posibil
    m.scrie([dict(A2, max_iter=1)])
    m.run()
    assert m.ev("niciun_agent_disponibil", nod="a~critic1")
    assert not m.ev("critic_aprobat", nod="a") or len(m.ev("critic_aprobat", nod="a")) == 1


def test_critic_alt_model_false_nu_primeste_critic_din_familia_builderului_nici_la_a_doua_trecere(m):
    """#14: builderul e „slab” (alfa); criticul 1 ia singurul agent din altă familie (mediu), criticul 2 n-are alt
    candidat decât slab2 (alfa). A doua trecere a selecției ignora familia builderului și îl accepta."""
    m.agenti(rutare={"critic": ["mediu", "slab2"]}, politica={"critic_alt_model": False})
    m.scrie([dict(A2, agenti=["slab"], doar=True, max_iter=1)])
    m.run()
    assert "slab2" not in verdicte(m).values()
    assert m.ev("niciun_agent_disponibil")


def test_critic_alt_model_false_exclude_familia_builderului_la_preluare(m):
    m.agenti(rutare={"critic": ["mediu", "slab2"]}, preluare={"critic": ["slab2", "tare"]},
             politica={"critic_alt_model": False})
    m.fals.epuizati = {"mediu"}
    m.scrie([dict(A2, critic=1, agenti=["slab"], doar=True)])
    assert m.run() == 0
    assert m.ev("preluare", nod="a~critic0", agent="tare")
    assert "slab2" not in verdicte(m).values()


def test_un_loc_de_critic_fara_agent_nu_respinge_verdictul_celuilalt_si_avertizeaza_in_audit(m):
    """0.6.2 (testul A/B din 01.12.2026, nodul `porti`): `critic: 2` cu un singur critic posibil (celălalt e builderul)
    respingea automat fiecare iterație, iar nodul își epuiza lanțul fără niciun defect real. Acum contează verdictele
    date; lipsa celuilalt e o garanție slăbită, deci intră în jurnal și în avertismentele auditului."""
    import audit
    m.agenti(rutare={"critic": ["slab", "mediu"]})   # builderul (slab) e exclus: un singur critic posibil
    m.scrie([dict(A2, max_iter=1)])
    assert m.run() == 0
    assert m.ev("niciun_agent_disponibil", nod="a~critic1")
    (e,) = m.ev("critici_insuficienti", nod="a")
    assert (e["ceruti"], e["disponibili"]) == (2, 1)
    eff = m.ev("critic_efectiv", nod="a")
    assert [(x["loc"], x["total"], x["ok"]) for x in eff] == [(0, 1, True)]
    a = audit.scrie_audit(graf.Rulare(m.gfile, resume=True))
    assert a["complet"], a["probleme"]
    assert any("`a`" in x and "2 critici ceruți" in x and "1 disponibil" in x for x in a["avertismente"]), a["avertismente"]


def test_un_critic_lipsa_din_cota_nu_coboara_garda(m):
    """Revizia PR #93: lanțul are destui critici (mediu, tare), dar `tare` e fără cotă. Lipsa e trecătoare, nu
    structurală: nodul se respinge ca înainte, fără `critici_insuficienti`."""
    import json
    m.agenti(rutare={"critic": ["slab", "mediu", "tare"]})
    (m.skill / "stare_agenti.json").write_text(json.dumps({"tare": {"epuizat_pana": "2099-01-01T00:00:00"}}),
                                               encoding="utf-8")
    m.scrie([dict(A2, max_iter=1, escaladare=False)])
    assert m.run() == 2
    assert not m.ev("critici_insuficienti") and not m.ev("aprobat", nod="a")


def test_critic_2_fara_niciun_critic_posibil_ramane_respins(m):
    m.agenti(rutare={"critic": ["slab"]})            # doar builderul: niciun critic
    m.scrie([dict(A2, max_iter=1, escaladare=False)])
    assert m.run() == 2
    assert not m.ev("critici_insuficienti") and not m.ev("aprobat", nod="a")
