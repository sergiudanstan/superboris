"""#18: cu `sandbox: strict`, o comandă de verificare scrisă sau schimbată de un agent (planner, Meta) nu rulează:
izolarea agentului nu acoperă procesele pornite de runner. Cea scrisă de om în graf.yaml rulează ca până acum."""
import yaml

import graf
from test_sandbox import IZOLAT, SANDBOX

PLANNER = {"id": "plan", "tip": "planner", "brief": "Planifică.", "iesiri": ["_graf/graf_nou/plan.yaml"],
           "verificare": "true", "critic": 0, "max_iter": 2}
X = {"id": "x", "tip": "mecanic", "brief": "Scrie x.txt.", "iesiri": ["x.txt"], "verificare": "true", "critic": 0,
     "depinde_de": ["plan"], "max_iter": 2}


def strict(m, noduri, **rulare):
    m.agenti(agenti={"izo": IZOLAT, **{f"izo{i}": {**IZOLAT, "familie": f"f{i}"} for i in (2, 3, 4)}}, sandbox=SANDBOX,
             rutare={r: ["izo", "izo2", "izo3", "izo4"] for r in graf.ROLURI})
    m.scrie(noduri, sandbox="strict", **rulare)


def fragment(ctx):
    (ctx.gd / "graf_nou").mkdir(exist_ok=True)
    (ctx.gd / "graf_nou" / "plan.yaml").write_text(
        yaml.safe_dump([{k: v for k, v in X.items() if k != "depinde_de"}]), encoding="utf-8")


def test_comanda_din_fragmentul_plannerului_nu_ruleaza_in_strict(m):
    strict(m, [PLANNER])
    m.fals.builderi["plan"] = fragment
    assert m.run() == 2
    st = m.stare()["noduri"]
    assert st["plan"]["status"] == "aprobat" and st["x"]["status"] != "aprobat"
    r = m.ev("verificare_refuzata_strict", nod="x")
    assert r and "izolare" in r[0]["motiv"]
    assert "verificare refuzată" in (m.gd / "retro.md").read_text(encoding="utf-8").lower()


def test_comanda_scrisa_de_om_ruleaza_in_strict(m):
    strict(m, [{**X, "depinde_de": []}])
    assert m.run() == 0
    assert not m.ev("verificare_refuzata_strict")


def test_comanda_adaugata_de_meta_nu_ruleaza_in_strict(m):
    strict(m, [{**X, "id": "a", "depinde_de": [], "iesiri": ["a.txt"]},
               {**X, "id": "c", "depinde_de": ["a"], "iesiri": ["c.txt"]}], meta="mereu", aprobare_meta=False)
    m.fals.meta = [{"decizie": "adapteaza", "motiv": "x", "actiuni": [
        {"actiune": "adauga", "noduri": [{**X, "id": "b", "depinde_de": ["a"], "iesiri": ["b.txt"]}]}]}]
    assert m.run() == 2
    st = m.stare()["noduri"]
    assert st["a"]["status"] == "aprobat" and st["b"]["status"] != "aprobat"
    assert m.ev("verificare_refuzata_strict", nod="b")


def test_in_afara_modului_strict_comanda_agentului_ruleaza(m):
    m.scrie([PLANNER], sandbox=True)
    m.fals.builderi["plan"] = fragment
    assert m.run() == 0 and not m.ev("verificare_refuzata_strict")


def test_formal_nu_ruleaza_in_strict(m):
    strict(m, [{**X, "depinde_de": [], "tip": "cod", "iesiri": ["x.py"], "formal": True}])
    assert m.run() == 2
    assert m.ev("verificare_refuzata_strict", nod="x", strat="formal")
