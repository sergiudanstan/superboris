"""Un critic prea lent e oprit, iar sarcina lui trece la un agent rapid (lanțul `rapid`: codex, Gemini sau claude)."""
import json

import pytest
import yaml

from conftest import GRAF

A = {"id": "a", "tip": "cod", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt"}
BETA = {"kind": "shell", "plata": "test", "cmd": "fals", "familie": "beta"}


B = {"id": "b", "tip": "cod", "depinde_de": ["a"], "brief": "Scrie b.txt.", "iesiri": ["b.txt"], "verificare": "test -f b.txt"}


def tine(m, agent, fel, cat=None, nod=None):
    """Agentul lucrează la sarcinile de felul `fel` (ale nodului `nod`, dacă e dat) fără să răspundă:
    mereu, sau `cat` secunde virtuale de la primirea fiecărei sarcini. Cât ține răspunsul, herdr-ul fals
    îl arată „working”."""
    vechi, sosit = m.fals.retine or (lambda ctx: False), {}

    def retine(ctx):
        if vechi(ctx):
            return True
        if not (ctx.fel == fel and ctx.agent == agent and nod in (None, ctx.nod)):
            return False
        t0 = sosit.setdefault(ctx.brief_path, m.ceas.time())
        return cat is None or m.ceas.time() - t0 < cat

    m.fals.retine = retine


def ruleaza(m, *noduri, **rulare):
    m.scrie(list(noduri) or [A], **rulare)
    assert m.run() == 0
    return [(e["nod"], e["de_la"], e["motiv"]) for e in m.ev("predare")], [e["critic"] for e in m.ev("critic_aprobat")]


# builderul nodului `a` e „slab”, criticul lui e „mediu”; lanțul `rapid` de test e [tare, jude]
def test_criticul_care_lucreaza_de_peste_cinci_minute_e_oprit_si_inlocuit(m):
    sosiri = {}
    m.fals.dupa_prompt = lambda ctx: sosiri.setdefault(ctx.agent, m.ceas.time())
    tine(m, "mediu", "critic")
    assert ruleaza(m) == ([("a~critic0", "mediu", "lent")], ["tare"])
    assert ("mediu", "esc") in m.fals.taste                 # tura agentului lent a fost oprită
    assert sosiri["tare"] - sosiri["mediu"] > 300           # nu înainte de limită


def test_si_criticul_de_plan_prea_lent_e_inlocuit_fara_sa_ia_agentul_celuilalt(m):
    m.agenti(rutare={"rapid": ["slab", "tare", "jude"]})    # „slab” e rapid, dar e al celuilalt critic
    tine(m, "mediu", "critic_plan")
    predari, _ = ruleaza(m, sarcina="Fă un modul care adună două numere.", revizie_plan=True)
    assert predari == [("_plan~critic1", "mediu", "lent")]
    assert {e["perspectiva"]: e["critic"] for e in m.ev("critic_aprobat", nod="_plan")} == {
        "corectitudine": "slab", "sistem": "tare"}


def test_criticul_lent_ramas_pe_sarcina_isi_pastreaza_agentul_fata_de_celalalt_critic(m):
    m.agenti(rutare={"rapid": []})                          # nimeni nu poate prelua: „mediu” lucrează 20 de minute
    tine(m, "mediu", "critic_plan", 1200)
    m.fals.epuizati = {"slab"}                              # celălalt critic rămâne fără tokeni abia în minutul 10
    tine(m, "slab", "critic_plan", 600)
    ruleaza(m, sarcina="Fă un modul care adună două numere.", revizie_plan=True)
    assert {e["perspectiva"]: e["critic"] for e in m.ev("critic_aprobat", nod="_plan")} == {
        "corectitudine": "tare", "sistem": "mediu"}        # la predare, „slab” n-a primit agentul încă ocupat


@pytest.mark.parametrize("rapid", [[], ["slab"], ["mediu"]])  # lanț gol; doar builderul; doar agentul lent însuși
def test_fara_agent_rapid_liber_criticul_lent_isi_termina_treaba(m, rapid):
    m.agenti(rutare={"rapid": rapid})
    tine(m, "mediu", "critic", 700)
    assert ruleaza(m) == ([], ["mediu"])


def test_inlocuitorul_nu_mai_are_limita(m):
    tine(m, "mediu", "critic")
    tine(m, "tare", "critic", 1000)                         # și el e lent: e lăsat să termine, nu predat mai departe
    assert ruleaza(m) == ([("a~critic0", "mediu", "lent")], ["tare"])


@pytest.mark.parametrize("timp_critic,inlocuit", [(0, False), (900, False), (120, True)])
def test_limita_se_schimba_din_rulare(m, timp_critic, inlocuit):
    tine(m, "mediu", "critic", 400)
    predari, _ = ruleaza(m, timp_critic=timp_critic)
    assert bool(predari) == inlocuit


def test_un_builder_care_lucreaza_mult_nu_e_inlocuit(m):
    tine(m, "slab", "builder", 1000)
    assert ruleaza(m, dict(A, critic=0)) == ([], [])
    assert m.stare()["noduri"]["a"]["agent_final"] == "slab"


def test_criticul_tacut_nu_e_socotit_lent(m):
    m.agenti(rutare={"rapid": ["jude"]})
    m.fals.tacuti = {"mediu"}                               # nu lucrează: rămâne pe regula de tăcere, lanțul `critic`
    assert ruleaza(m, timp_critic=120) == ([("a~critic0", "mediu", "tacut")], ["tare"])


def test_agentii_preferati_ai_nodului_nu_intra_in_lantul_rapid(m):
    tine(m, "mediu", "critic")
    _, critici = ruleaza(m, dict(A, agenti=["slab", "jude"]))  # preferințele sunt pentru builder
    assert critici == ["tare"]


def test_tasta_de_oprire_vine_din_agenti_yaml(m):
    m.agenti(agenti={"mediu": dict(BETA, intrerupe="ctrl+c")})
    tine(m, "mediu", "critic")
    ruleaza(m)
    assert ("mediu", "ctrl+c") in m.fals.taste and ("mediu", "esc") not in m.fals.taste


# ---------- limita numără timpul lucrat, nu timpul de la trimiterea sarcinii (văzut pe viu, 24.11.2026) ----------
def test_criticul_care_a_pierdut_promptul_e_tacut_nu_lent(m):
    """Pe viu (24.11.2026): grok a pierdut primul prompt. Sarcina nu se retrimite (skill-ul oficial herdr): criticul
    care n-a lucrat deloc e „tăcut”, iar critica trece la altul; timpul în care a stat nu-l face „lent”."""
    m.fals.pierd_primul = {"mediu"}
    tine(m, "mediu", "critic", 290)
    assert ruleaza(m) == ([("a~critic0", "mediu", "tacut")], ["tare"])


def test_asteptarea_fara_lucru_nu_se_numara(m):
    m.fals.stare_agent["mediu"] = "idle"                    # herdr îl vede inactiv: sarcina a primit-o, dar n-a început
    m.fals.tacuti = {"mediu"}
    assert ruleaza(m, timp_critic=30) == ([("a~critic0", "mediu", "tacut")], ["tare"])   # tăcere, nu lentoare


# ---------- după prima oprire, rularea ține minte cine e lent ----------
def test_agentul_oprit_nu_mai_primeste_critici_in_rularea_aceea(m):
    tine(m, "mediu", "critic")                              # ar fi lent și la al doilea nod, dar nu mai e întrebat
    assert ruleaza(m, A, B) == ([("a~critic0", "mediu", "lent")], ["tare", "tare"])


def test_agentul_oprit_mai_e_folosit_cand_nu_e_alt_critic(m):
    m.agenti(rutare={"critic": ["slab", "mediu", "tare"], "rapid": ["tare"]})
    tine(m, "mediu", "critic", nod="a")

    def tare_ramane_fara_tokeni(ctx):                       # după primul nod, singurul critic rămas e cel lent
        if (ctx.fel, ctx.nod) == ("builder", "b"):
            m.fals.epuizati.add("tare")

    m.fals.dupa_prompt = tare_ramane_fara_tokeni
    assert ruleaza(m, A, B) == ([("a~critic0", "mediu", "lent"), ("b~critic0", "tare", "epuizat")], ["tare", "mediu"])


def test_agentul_oprit_nu_e_socotit_inlocuitor_rapid(m):
    m.agenti(rutare={"rapid": ["mediu", "tare"]})
    tine(m, "mediu", "critic", nod="a")
    tine(m, "tare", "critic", 1000, nod="b")                # lent și el la al doilea nod; singurul „rapid” liber e
    assert ruleaza(m, A, B) == ([("a~critic0", "mediu", "lent")], ["tare", "tare"])   # cel oprit: rămâne pe sarcină


def test_cand_agentii_rapizi_se_termina_critica_revine_la_lantul_obisnuit(m):
    m.agenti(rutare={"rapid": ["tare"]})
    tine(m, "mediu", "critic")
    m.fals.epuizati = {"tare"}                              # înlocuitorul n-are tokeni: preia „jude”, din lanțul `critic`
    assert ruleaza(m) == ([("a~critic0", "mediu", "lent"), ("a~critic0", "tare", "epuizat")], ["jude"])


# ---------- la înlocuire se aplică aceeași politică de familie ----------
def test_inlocuitorul_din_alta_familie_e_preferat_celui_din_familia_builderului(m):
    m.agenti(rutare={"rapid": ["slab2", "tare"]})           # slab2 e primul, dar e din familia builderului
    tine(m, "mediu", "critic")
    assert ruleaza(m) == ([("a~critic0", "mediu", "lent")], ["tare"])


@pytest.mark.parametrize("critic_alt_model", [False, True])
def test_inlocuitorul_rapid_din_familia_builderului_depinde_de_politica(m, critic_alt_model):
    m.agenti(rutare={"rapid": ["slab2"]}, politica={"critic_alt_model": critic_alt_model})
    tine(m, "mediu", "critic", 700)
    asteptat = ([("a~critic0", "mediu", "lent")], ["slab2"]) if critic_alt_model else ([], ["mediu"])
    assert ruleaza(m) == asteptat


# ---------- oprirea turei ----------
def test_agentul_care_nu_se_opreste_la_tasta_ramane_pe_sarcina(m):
    m.fals.surzi = {"mediu"}                                # tasta nu-i oprește tura: predarea ar lăsa doi agenți pe aceeași critică
    tine(m, "mediu", "critic", 700)
    assert ruleaza(m) == ([], ["mediu"])
    assert m.fals.taste.count(("mediu", "esc")) == 2 and m.ev("oprire_esuata", nod="a~critic0")


def test_agentul_care_cere_tasta_de_doua_ori_e_oprit_cu_amandoua_trimise_impreuna(m):
    """Pe viu (24.11.2026): la un singur Esc opencode scrie „esc again to interrupt” și lucrează mai departe."""
    m.fals.dublu = {"mediu"}
    m.agenti(agenti={"mediu": dict(BETA, intrerupe=["esc", "esc"])})
    tine(m, "mediu", "critic")
    assert ruleaza(m) == ([("a~critic0", "mediu", "lent")], ["tare"])
    assert m.fals.taste.count(("mediu", "esc")) == 2 and not m.ev("oprire_esuata")


def test_opencode_se_opreste_cu_esc_de_doua_ori():
    cfg = yaml.safe_load((GRAF / "agenti.yaml").read_text(encoding="utf-8"))
    assert cfg["agenti"]["opencode"]["intrerupe"] == ["esc", "esc"]


def test_verdictul_scris_in_timpul_opririi_ramane_al_agentului_oprit(m):
    m.fals.termina_la_oprire = {"mediu"}
    tine(m, "mediu", "critic")
    assert ruleaza(m) == ([], ["mediu"])
    assert not [t for t in m.fals.taburi.values() if t["label"].startswith("tare")]   # niciun înlocuitor pornit degeaba


# ---------- analiza ----------
def test_limita_ajunge_si_la_criticul_analizei(m):
    m.scrie([], sarcina="Fă un modul care adună două numere.", timp_critic=0)
    assert m.cli("analiza", m.gfile) == 0
    assert yaml.safe_load((m.gd / "analiza" / "graf.yaml").read_text(encoding="utf-8"))["rulare"]["timp_critic"] == 0


def test_si_analistul_prea_lent_e_inlocuit(m):
    """Pe viu (24.11.2026): grok a stat peste 5 minute pe o lentilă, iar coordonatorul a oprit runner-ul de mână."""
    tine(m, "slab", "builder", nod="an_cerinte")            # lentila de cerințe pornește pe „slab”
    m.scrie([], sarcina="Fă un modul care adună două numere.")
    assert m.cli("analiza", m.gfile) == 0
    ev = [json.loads(l) for l in (m.gd / "analiza" / "log" / "evenimente.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [(e["nod"], e["de_la"], e["motiv"]) for e in ev if e["ev"] == "predare"] == [("an_cerinte", "slab", "lent")]
    assert [e["agent"] for e in ev if e["ev"] == "aprobat" and e["nod"] == "an_cerinte"] == ["tare"]


def test_criticul_lent_al_sintezei_e_inlocuit_si_el(m):
    tine(m, "slab", "critic", nod="analiza")                # sinteza o scrie „jude”, o judecă „slab”
    m.scrie([], sarcina="Fă un modul care adună două numere.")
    assert m.cli("analiza", m.gfile) == 0
    ev = [json.loads(l) for l in (m.gd / "analiza" / "log" / "evenimente.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [(e["nod"], e["de_la"], e["motiv"]) for e in ev if e["ev"] == "predare"] == [("analiza~critic0", "slab", "lent")]
    assert [e["critic"] for e in ev if e["ev"] == "critic_aprobat"] == ["tare"]


def test_lantul_rapid_are_codex_gemini_si_claude_iar_grok_se_opreste_cu_ctrl_c():
    cfg = yaml.safe_load((GRAF / "agenti.yaml").read_text(encoding="utf-8"))
    rapid = cfg["rutare"]["rapid"]
    # Claude întâi, hotărât de utilizator pe 27.11.2026 („prefer să fie toate pe claude dacă restul doar stau degeaba”).
    assert [cfg["agenti"][a]["kind"] for a in rapid] == ["claude", "claude", "codex", "codex", "agy"]
    assert next(a for a in rapid if cfg["agenti"][a]["kind"] != "codex") == "claude-sonnet"
    assert "gemini" in cfg["agenti"]["agy-hydrogen"]["args"][-1]
    assert cfg["agenti"]["grok"]["intrerupe"] == "ctrl+c"
