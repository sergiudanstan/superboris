"""Semnalul `feedback_ignorat` (P0.3): după o iterație respinsă (verificare picată sau critic MODIFICARI), dacă la
iterația următoare ieșirile nodului au aceleași hash-uri și iterația e din nou respinsă, jurnalul primește
`feedback_ignorat` (nod, iter, agent), builderul primește în feedback un prefix explicit, statistica agentului numără
un eșec (`feedback_ignorat`, văzut de `penalizare`), iar auditul și retro-ul îl arată cu numărul pe agent."""
import json

import graf

PREFIX = "Nu ai schimbat nimic în ieșiri față de iterația respinsă"


def nd(i, **kw):
    return {"id": i, "tip": "mecanic", "brief": f"Lucrează la {i}.", "iesiri": ["out.txt"],
            "verificare": "head -n 1 out.txt | grep -qx TRECE", "critic": 0, **kw}


def scrie(texte):
    """Builder scriptat: la încercarea `nr` scrie `out.txt` cu texte[nr] (ultimul text se repetă)."""
    def f(ctx):
        t = texte[min(ctx.nr, len(texte)) - 1]
        (ctx.dir / "out.txt").write_text(t + "\n", encoding="utf-8")
    return f


def test_verificare_picata_cu_aceleasi_iesiri_da_feedback_ignorat(m):
    m.fals.builderi["a"] = scrie(["nu trece"])
    m.scrie([nd("a", max_iter=3, escaladare=False)])
    m.run()
    ev = m.ev("feedback_ignorat", nod="a")
    assert [e["iter"] for e in ev] == [2, 3]
    assert all(e["agent"] for e in ev)
    # iterația 2 e cea care ignoră feedbackul: prefixul ajunge în brieful următoarei (3), nu în al ei
    assert PREFIX not in m.brief("a.1.md") and PREFIX not in m.brief("a.2.md")
    assert PREFIX in m.brief("a.3.md")
    stat = m.R.sa[ev[0]["agent"]]["stat"]["mecanic"]
    assert stat["feedback_ignorat"] == 2 and stat["verificari_picate"] == 3
    assert m.cli("lant", m.gfile) == 0


def test_iesiri_schimbate_nu_dau_feedback_ignorat(m):
    m.fals.builderi["a"] = scrie(["eroare alfa", "eroare beta", "TRECE"])
    m.scrie([nd("a", max_iter=4, escaladare=False)])
    m.run()
    assert m.stare()["noduri"]["a"]["status"] == "aprobat"
    assert m.ev("feedback_ignorat") == []
    assert PREFIX not in m.brief("a.2.md") and PREFIX not in m.brief("a.3.md")
    assert "feedback_ignorat" not in m.R.sa.get("slab", {}).get("stat", {}).get("mecanic", {})


def test_nod_fara_iesiri_nu_da_feedback_ignorat(m):
    n = nd("a", max_iter=2, escaladare=False, verificare="false")
    n["iesiri"] = []
    m.scrie([n])
    m.run()
    assert m.ev("feedback_ignorat") == []


def test_critic_modificari_cu_aceleasi_iesiri_si_aprobare_ulterioara(m):
    m.fals.builderi["a"] = scrie(["TRECE"])
    m.fals.critici["a"] = ["MODIFICARI\n- una\n", "MODIFICARI\n- alta\n"]
    m.scrie([nd("a", max_iter=4, critic=1)])
    m.run()
    ev = m.ev("feedback_ignorat", nod="a")
    # iterația 2: aceleași ieșiri, respinsă din nou -> semnal; iterația 3: aceleași ieșiri, dar aprobată -> nimic
    assert [e["iter"] for e in ev] == [2]
    assert m.stare()["noduri"]["a"]["status"] == "aprobat"
    assert PREFIX not in m.brief("a.2.md") and PREFIX in m.brief("a.3.md")


def test_penalizare_vede_feedback_ignorat(m):
    m.scrie([nd("a")])
    R = graf.Rulare(m.gfile, resume=False, descopera=False)
    R.sa = {"x": {"stat": {"mecanic": {"feedback_ignorat": 3}}}, "y": {"stat": {"mecanic": {"aprobate": 3}}}}
    assert R.penalizare("x", "mecanic") == 1
    assert R.penalizare("y", "mecanic") == 0
    # fereastra `recente`: feedbackul ignorat intră ca încercare picată
    sa = {}
    graf.Rulare.aplica_delta(sa, ("stat", "x", "mecanic", "feedback_ignorat"))
    assert sa["x"]["recente"]["mecanic"] == [0]


def test_audit_si_retro_arata_feedback_ignorat(m):
    m.fals.builderi["b"] = scrie(["nu trece"])
    m.scrie([nd("b", max_iter=3, escaladare=False)])
    m.run()
    ag = m.ev("feedback_ignorat", nod="b")[0]["agent"]
    retro = (m.gd / "retro.md").read_text(encoding="utf-8")
    assert "## Feedback ignorat" in retro
    assert f"- {ag}: 2" in retro
    a = json.loads((m.gd / "audit.json").read_text(encoding="utf-8"))
    assert any(x["ev"] == "feedback_ignorat" and x["fel"] == "verificare" for x in a["cronologie"])
    md = (m.gd / "audit.md").read_text(encoding="utf-8")
    assert "## Feedback ignorat" in md and "feedback_ignorat:" in md
    assert a["feedback_ignorat"] == {"b": 2}
