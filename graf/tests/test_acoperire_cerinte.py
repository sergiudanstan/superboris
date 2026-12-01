"""P0.1: acoperirea cerințelor R<n> din ANALIZA.md de către noduri (`valideaza`) și secțiunea Evaluabilitate din retro."""
import yaml

import graf

ANALIZA = """# Analiză

## Cerințe

### R1 — Adună
- Prioritate: must
- Criteriu: suma e corectă
- Verificare: `pytest`
- Sursă: sarcina

### R2 — Scade
- Prioritate: must
- Criteriu: diferența e corectă
- Verificare: `pytest`
- Sursă: sarcina
"""


def nd(i, **kw):
    return {"id": i, "tip": "cod", "brief": f"Lucrează la {i}.", **kw}


def analiza(m, text=ANALIZA):
    f = m.gd / "analiza" / "ANALIZA.md"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text, encoding="utf-8")


def test_cerinte_din_analiza_se_extrag():
    assert graf.cerinte_analiza(ANALIZA) == ["R1", "R2"]
    assert graf.cerinte_analiza("nimic aici") == []


def test_cerinta_neacoperita_e_eroare_iar_acoperirea_prin_cerinte_sau_brief_trece():
    noduri = {"a": nd("a", cerinte=["R1"], iesiri=["a.py"], verificare="pytest a.py")}
    r = graf.probleme_acoperire(noduri, ANALIZA)
    assert len(r["erori"]) == 1 and "R2" in r["erori"][0] and "R1" not in r["erori"][0]
    noduri["b"] = nd("b", brief="Implementează R2 în b.py.", iesiri=["b.py"], verificare="pytest b.py")   # perturbare
    assert graf.probleme_acoperire(noduri, ANALIZA)["erori"] == []


def test_acoperita_doar_de_critic_e_avertisment():
    noduri = {"a": nd("a", cerinte=["R1", "R2"], iesiri=["a.py"], verificare="pytest a.py"),
              "b": nd("b", cerinte=["R2"], iesiri=["b.md"], critic=1)}
    assert graf.probleme_acoperire(noduri, ANALIZA)["avertismente"] == []
    noduri["a"] = nd("a", cerinte=["R1"], iesiri=["a.py"], verificare="pytest a.py")
    r = graf.probleme_acoperire(noduri, ANALIZA)
    assert r["erori"] == [] and len(r["avertismente"]) == 1 and "R2" in r["avertismente"][0] and "critic" in r["avertismente"][0]


def test_fara_analiza_sau_fara_cerinte_nu_cere_nimic():
    r = graf.probleme_acoperire({"a": nd("a")}, None)
    assert r["erori"] == [] and r["avertismente"] == [] and r["cerinte"] == []
    assert graf.probleme_acoperire({"a": nd("a")}, "## Scop\ntext")["erori"] == []


def test_valideaza_refuza_cand_analiza_exista_si_trece_cand_lipseste(m, capsys):
    a = nd("a", cerinte=["R1"], iesiri=["a.py"], verificare="pytest a.py")
    m.scrie([a])
    assert m.cli("valideaza", m.gfile) == 0                       # fără analiză: ca înainte
    analiza(m)
    cod = m.cli("valideaza", m.gfile)
    assert isinstance(cod, str) and cod.startswith("INVALID:") and "R2" in cod
    # `livrabil_unic: false`: testul urmărește doar avertismentele de acoperire, nu propunerea pentru 2 noduri
    m.scrie([a, nd("b", cerinte=["R2"], iesiri=["b.py"], verificare="pytest b.py")], livrabil_unic=False,
            succes="pytest trece pe a.py și b.py")
    assert m.cli("valideaza", m.gfile) == 0
    assert "AVERTISMENT" not in capsys.readouterr().out.split("OK:")[-1]


def test_valideaza_fragmentul_numara_si_nodurile_existente(m):
    analiza(m)
    m.scrie([nd("plan", tip="planner"), nd("vechi", cerinte=["R1"], iesiri=["v.py"], verificare="pytest v.py")])
    frag = m.gd / "graf_nou" / "plan.yaml"
    frag.parent.mkdir(exist_ok=True)
    frag.write_text(yaml.safe_dump([nd("nou", iesiri=["n.py"], verificare="pytest n.py")]), encoding="utf-8")
    cod = m.cli("valideaza", frag)
    assert isinstance(cod, str) and "R2" in cod
    frag.write_text(yaml.safe_dump([nd("nou", cerinte=["R2"], iesiri=["n.py"], verificare="pytest n.py")]), encoding="utf-8")
    assert m.cli("valideaza", frag) == 0


def test_graful_cu_planner_nu_e_refuzat_pentru_cerinte(m):
    analiza(m)
    m.scrie([nd("plan", tip="planner", iesiri=["_graf/graf_nou/plan.yaml"])])
    assert m.cli("valideaza", m.gfile) == 0


def test_retro_evaluabilitate(m):
    analiza(m)
    m.scrie([nd("a", cerinte=["R1"], iesiri=["a.txt"], verificare="test -f a.txt", critic=0),
             nd("b", depinde_de=["a"], cerinte=["R2"], intrari=["a.txt"], iesiri=["b.txt"], critic=1, brief="scrie b.txt")])
    R = graf.Rulare(m.gfile, resume=True)
    text = "\n".join(R.retro_evaluabilitate())
    assert "Evaluabilitate" in text and "50%" in text and "R2" in text and "R1" not in text.split("doar de critici")[-1]


def test_retro_fara_analiza_nu_are_sectiunea(m):
    m.scrie([nd("a", iesiri=["a.txt"], verificare="test -f a.txt", critic=0)])
    R = graf.Rulare(m.gfile, resume=True)
    assert R.retro_evaluabilitate() == []
