"""#12 (revizie independentă): aliasurile Claude (haiku, sonnet, opus) sunt același abonament. Limita contului
(sesiune de 5 ore, săptămânală) epuizează toate; o limită pe model („Opus limit reached”) doar agentul care a primit-o.
Presupunere: specific modelului e doar „<Model> limit” / „limit for <Model>”; restul, chiar dacă pomenește un model, e al contului."""
from pathlib import Path

import yaml

import graf

A = {"id": "a", "tip": "mecanic", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt", "critic": 0}
CLAUDE = ("claude-haiku", "claude-sonnet", "claude", "claude-opus-high", "claude-opus-xhigh")
# bucăți, ca să nu declanșeze detectorul runner-ului când un agent citește fișierul
CONT = "5-hour limit " + "reached ∙ resets 3am"
PE_MODEL = "Opus limit " + "reached ∙ resets 3am"


def rulare(m):
    m.scrie([A])
    m.agenti(agenti={a: {"kind": "shell", "plata": "test", "cmd": "fals", "cota": "claude"} for a in CLAUDE}
             | {"fara-cota": {"kind": "shell", "plata": "test", "cmd": "fals"}})
    return graf.Rulare(m.gfile, reia=False)


def test_agenti_yaml_pune_cota_claude_pe_toate_intrarile_claude():
    A_ = yaml.safe_load((Path(__file__).resolve().parent.parent / "agenti.yaml").read_text(encoding="utf-8"))["agenti"]
    assert {a for a, c in A_.items() if c.get("cota") == "claude"} == set(CLAUDE)
    assert {a for a, c in A_.items() if c["kind"] == "claude"} == set(CLAUDE)   # 01.12.2026: agy-sonnet/agy-opus scoși


def test_limita_comuna_contului_epuizeaza_toate_aliasurile_claude(m):
    R = rulare(m)
    R.marcheaza_epuizat("claude-sonnet", CONT)
    assert all("epuizat_pana" in R.sa[a] for a in CLAUDE)
    assert "epuizat_pana" not in R.sa.get("fara-cota", {})


def test_limita_pe_model_epuizeaza_doar_agentul_care_a_primit_mesajul(m):
    R = rulare(m)
    R.marcheaza_epuizat("claude", PE_MODEL)
    assert "epuizat_pana" in R.sa["claude"]
    assert not any("epuizat_pana" in R.sa.get(a, {}) for a in ("claude-sonnet", "claude-haiku"))


def test_limita_contului_care_pomeneste_un_model_ramane_comuna(m):
    """Revizia PR #72: „weekly limit reached; try Opus or Sonnet later” e o limită a contului; numele unui model
    în frază nu o face specifică modelului. Specifică e doar forma „<Model> limit” / „limit for <Model>”."""
    R = rulare(m)
    R.marcheaza_epuizat("claude-sonnet", "Weekly limit " + "reached; try Opus or Sonnet later ∙ resets 3am")
    assert all("epuizat_pana" in R.sa[a] for a in CLAUDE)


# forma reală din 01.12.2026 (banca 0.4.1): fără „reached”, cu „hit your 5-hour limit”; fără recunoaștere, agentul
# era clasat „tăcut”, cota nu se marca, iar nodul eșua cu `niciun_agent_disponibil`
HIT = "  ⎿  You've " + "hit your 5-hour limit · resets 2:50pm (Europe/Bucharest)"


def test_hit_your_5_hour_limit_e_mesaj_de_cota():
    assert graf.QUOTA.search(HIT)
    assert graf.QUOTA.search("You've " + "hit your weekly limit · resets Dec 3 at 12pm")
    assert not graf.QUOTA.search("Testul acoperă limita de 5 ore a sesiunii.")


def test_hit_your_5_hour_limit_epuizeaza_contul_pana_la_ora_din_mesaj(m):
    R = rulare(m)
    R.marcheaza_epuizat("claude-sonnet", HIT)
    assert all("epuizat_pana" in R.sa[a] for a in CLAUDE)
    assert R.sa["claude"]["epuizat_pana"][11:16] == "14:50"
