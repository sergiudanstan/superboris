"""Un critic prea lent e oprit, iar sarcina lui trece la un agent rapid (lanțul `rapid`: codex sau claude)."""
import pytest
import yaml

from conftest import GRAF

A = {"id": "a", "tip": "cod", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt"}
BETA = {"kind": "shell", "plata": "test", "cmd": "fals", "familie": "beta"}


def tine(m, agent, fel, pana_la=None):
    """Agentul lucrează la sarcinile de felul `fel` fără să răspundă: mereu, sau până la secunda virtuală `pana_la`."""
    m.fals.stare_agent[agent] = "working"
    vechi = m.fals.retine or (lambda ctx: False)
    m.fals.retine = lambda ctx: vechi(ctx) or (ctx.fel == fel and ctx.agent == agent and (
        pana_la is None or m.ceas.time() - m.ceas.t0 < pana_la))


def ruleaza(m, nod=A, **rulare):
    m.scrie([nod], **rulare)
    assert m.run() == 0
    return [(e["nod"], e["de_la"], e["motiv"]) for e in m.ev("predare")], [e["critic"] for e in m.ev("critic_aprobat")]


# builderul nodului `a` e „slab”, criticul lui e „mediu”; lanțul `rapid` de test e [tare, jude]
def test_criticul_care_lucreaza_de_peste_cinci_minute_e_oprit_si_inlocuit(m):
    sosiri = {}
    m.fals.dupa_prompt = lambda ctx: sosiri.setdefault(ctx.agent, m.ceas.time())
    tine(m, "mediu", "critic")
    assert ruleaza(m) == ([("a~critic0", "mediu", "lent")], ["tare"])
    assert ("mediu", "esc") in m.fals.taste                 # tura agentului lent a fost oprită
    assert 300 < sosiri["tare"] - sosiri["mediu"] < 360     # nu înainte de limită


def test_si_criticul_de_plan_prea_lent_e_inlocuit_fara_sa_ia_agentul_celuilalt(m):
    m.agenti(rutare={"rapid": ["slab", "tare", "jude"]})    # „slab” e rapid, dar e al celuilalt critic
    tine(m, "mediu", "critic_plan")
    predari, _ = ruleaza(m, sarcina="Fă un modul care adună două numere.", revizie_plan=True)
    assert predari == [("_plan~critic1", "mediu", "lent")]
    assert {e["perspectiva"]: e["critic"] for e in m.ev("critic_aprobat", nod="_plan")} == {
        "corectitudine": "slab", "sistem": "tare"}


@pytest.mark.parametrize("rapid", [[], ["slab"], ["mediu"]])  # lanț gol; doar builderul; doar agentul lent însuși
def test_fara_agent_rapid_liber_criticul_lent_isi_termina_treaba(m, rapid):
    m.agenti(rutare={"rapid": rapid})
    tine(m, "mediu", "critic", 700)
    assert ruleaza(m) == ([], ["mediu"])


def test_inlocuitorul_nu_mai_are_limita(m):
    tine(m, "mediu", "critic")
    tine(m, "tare", "critic", 1500)                         # și el e lent: e lăsat să termine, nu predat mai departe
    assert ruleaza(m) == ([("a~critic0", "mediu", "lent")], ["tare"])


@pytest.mark.parametrize("timp_critic,inlocuit", [(0, False), (900, False), (120, True)])
def test_limita_se_schimba_din_rulare(m, timp_critic, inlocuit):
    tine(m, "mediu", "critic", 700)
    predari, _ = ruleaza(m, timp_critic=timp_critic)
    assert bool(predari) == inlocuit


def test_un_builder_care_lucreaza_mult_nu_e_inlocuit(m):
    tine(m, "slab", "builder", 1500)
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


def test_limita_ajunge_si_la_criticul_analizei(m):
    m.scrie([], sarcina="Fă un modul care adună două numere.", timp_critic=0)
    assert m.cli("analiza", m.gfile) == 0
    assert yaml.safe_load((m.gd / "analiza" / "graf.yaml").read_text())["rulare"]["timp_critic"] == 0


def test_lantul_rapid_are_doar_codex_si_claude_iar_grok_se_opreste_cu_ctrl_c():
    cfg = yaml.safe_load((GRAF / "agenti.yaml").read_text())
    assert {cfg["agenti"][a]["kind"] for a in cfg["rutare"]["rapid"]} == {"codex", "claude"}
    assert cfg["agenti"]["grok"]["intrerupe"] == "ctrl+c"
