"""Runner-ul folosește ce oferă herdr 0.9.5 dincolo de taburi și agenți: verifică la pornire integrările de stare
ale agenților (`herdr integration status`) și anunță oprirea pentru aprobare și sfârșitul rulării
(`herdr notification show`). Văzut pe 26.11.2026: integrările lui grok, agy și qwen erau învechite."""
import pytest

import graf

A = {"id": "a", "tip": "cod", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt", "critic": 0}
GROK = {"kind": "grok", "plata": "test", "familie": "zeta", "args": []}
AGY = {"kind": "agy", "plata": "test", "familie": "google", "args": []}
CODEX = {"kind": "codex", "plata": "test", "familie": "openai", "args": []}
STATUS = ("pi: current (v9) (/p)\n"
          "codex: current (v10) (/c)\n"
          "grok: outdated (v2 < v3) (/g)\n"
          "antigravity-cli: not installed (/a)\n"
          "letta (experimental): not installed (/l)\n")


@pytest.fixture(autouse=True)
def programe(monkeypatch):
    """Pe mașina testelor programele agenților pot lipsi: aici sunt instalate toate, în afară de hermes."""
    monkeypatch.setattr(graf, "instalat", lambda kind: kind != "hermes")


def notificari(m):
    return [a for a in m.fals.apeluri if a[:2] == ("notification", "show")]


def test_integrarile_invechite_ale_agentilor_din_config_se_semnaleaza(m):
    m.agenti(agenti={"grokt": GROK, "agyt": AGY, "codext": CODEX})
    m.fals.integrari = STATUS
    m.scrie([A])
    assert m.run() == 0
    e = m.ev("integrari_herdr")
    assert len(e) == 1
    assert e[0]["invechite"] == {"grok": "outdated", "antigravity-cli": "not installed"}  # agy = antigravity-cli
    assert "herdr integration install grok" in e[0]["comanda"]


def test_fara_integrari_invechite_nu_se_noteaza_nimic(m):
    m.agenti(agenti={"codext": CODEX})
    m.fals.integrari = STATUS
    m.scrie([A])
    assert m.run() == 0
    assert not m.ev("integrari_herdr")                  # pi și letta nu sunt în agenti.yaml: nu contează


def test_agentul_care_lipseste_de_pe_masina_nu_se_semnaleaza(m):
    m.agenti(agenti={"hermest": {"kind": "hermes", "plata": "test", "familie": "nous", "args": []}})
    m.fals.integrari = "hermes: not installed (/h)\n"
    m.scrie([A])
    assert m.run() == 0
    assert not m.ev("integrari_herdr")


def test_sfarsitul_rularii_se_anunta_cu_sunet(m):
    m.scrie([A])
    assert m.run() == 0
    n = notificari(m)
    assert len(n) == 1 and n[0][n[0].index("--sound") + 1] == "done" and "--body" in n[0]


def test_oprirea_pentru_aprobare_se_anunta_cu_sunetul_de_cerere(m):
    m.scrie([A], revizie_plan=True, aprobare=True)
    assert m.run() == 3
    n = notificari(m)
    assert len(n) == 1 and n[0][n[0].index("--sound") + 1] == "request"


def test_o_notificare_care_esueaza_nu_opreste_rularea(m, monkeypatch):
    def cade(*a, **k):
        if a[:2] == ("notification", "show"):
            raise RuntimeError("herdr: notification indisponibil")
        return fals(*a, **k)
    fals = m.fals
    monkeypatch.setattr(graf, "herdr", cade)
    m.scrie([A])
    assert m.run() == 0


def test_fara_herdr_in_path_verificarea_integrarilor_nu_opreste_pornirea(m, monkeypatch):
    def lipsa(*a, **k):
        if a[:2] == ("integration", "status"):
            raise FileNotFoundError("herdr")
        return fals(*a, **k)
    fals = m.fals
    monkeypatch.setattr(graf, "herdr", lipsa)
    m.scrie([A])
    assert m.run() == 0


def test_notificarea_are_limita_de_timp(m, monkeypatch):
    """Un `notification show` care ar aștepta închiderea anunțului nu ține runner-ul agățat."""
    vazute = []

    def cu_timp(*a, **k):
        if a[:2] == ("notification", "show"):
            vazute.append(k.get("timeout"))
        return fals(*a, **{c: v for c, v in k.items() if c != "timeout"})
    fals = m.fals
    monkeypatch.setattr(graf, "herdr", cu_timp)
    m.scrie([A])
    assert m.run() == 0
    assert vazute and all(t and t <= 15 for t in vazute)


def test_analiza_nu_suna_claude_continua_singur_cu_planul(m):
    from test_analiza import _analiza
    assert _analiza(m) == 0
    assert not notificari(m)


def test_verificarea_integrarilor_are_limita_de_timp(m, monkeypatch):
    vazute = []

    def cu_timp(*a, **k):
        if a[:2] == ("integration", "status"):
            vazute.append(k.get("timeout"))
        return fals(*a, **{c: v for c, v in k.items() if c != "timeout"})
    fals = m.fals
    monkeypatch.setattr(graf, "herdr", cu_timp)
    m.scrie([A])
    assert m.run() == 0
    assert vazute == [10]


def test_analiza_reluata_cu_resume_nu_suna_nici_ea(m):
    from test_analiza import _analiza
    assert _analiza(m) == 0
    assert m.cli("resume", m.gd / "analiza" / "graf.yaml") == 0
    assert not notificari(m)
