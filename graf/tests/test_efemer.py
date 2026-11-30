"""Agenții mor între sarcini. Memoria de pe disc rămâne.

`/clear` (la codex `/new`) se trimite înainte de o sarcină nouă, inclusiv o iterație
nouă a aceluiași nod. În sarcină, răspunsul la INTREABA nu golește: prefixul de cache
rămâne. Un agent fără `reset` e închis, iar sarcina următoare se naște într-un tab nou.
"""
import json


CU_RESET = {"kind": "shell", "plata": "test", "cmd": "fals", "familie": "alfa", "reset": "/clear"}
FARA = {"kind": "shell", "plata": "test", "cmd": "fals", "familie": "alfa"}


def _nod(i, *dep):
    n = {"id": i, "tip": "mecanic", "brief": f"Scrie {i}.txt.", "iesiri": [f"{i}.txt"],
         "verificare": f"test -f {i}.txt", "critic": 0}
    if dep:
        n["depinde_de"] = list(dep)
        n["intrari"] = [f"{d}.txt" for d in dep]
    return n


def test_clear_intre_iteratii_aceluiasi_nod(m):
    """Iterația 2 e o sarcină nouă: chatul iterației 1 nu rămâne. Cheia `amintire` rămâne pe disc."""
    m.agenti(agenti={"slab": CU_RESET}, rutare={"mecanic": ["slab"]})
    (m.skill / "stare_agenti.json").write_text(
        json.dumps({"amintire": {"rulari": 3}}), encoding="utf-8")
    n = {"n": 0}

    def builder(ctx):
        n["n"] += 1
        (ctx.dir / "a.txt").write_text("" if n["n"] == 1 else "ok\n", encoding="utf-8")

    m.fals.builderi["a"] = builder
    m.scrie([{**_nod("a"), "verificare": "test -s a.txt", "escaladare": False}], echipa=["slab"])
    assert m.run() == 0
    assert m.fals.comenzi == [("slab", "/clear")]
    assert m.ev("context_golit", nod="a", comanda="/clear")
    assert not m.ev("tab_inchis", motiv="intre_sarcini")
    sa = json.loads((m.skill / "stare_agenti.json").read_text(encoding="utf-8"))
    assert sa["amintire"] == {"rulari": 3}
    assert sa["slab"]["stat"]["mecanic"]["aprobate"] >= 1


def test_intrebarea_din_sarcina_nu_golește_conversatia(m):
    """INTREABA e aceeași sarcină: nu se rupe prefixul ca să răspundă cineva."""
    m.agenti(agenti={"slab": CU_RESET, "mediu": CU_RESET}, rutare={"mecanic": ["slab"], "critic": ["mediu"]})
    pasi = []

    def builder(ctx):
        pasi.append(ctx.nr)
        if len(pasi) == 1:
            (ctx.gd / "intrebari" / "a.md").write_text("CATRE: critic\nE gata?\n", encoding="utf-8")
            return "INTREABA"
        (ctx.dir / "a.txt").write_text("ok\n", encoding="utf-8")

    m.fals.builderi["a"] = builder
    m.scrie([_nod("a")], echipa=["slab"])
    assert m.run() == 0 and len(pasi) == 2
    assert m.fals.comenzi == []
    assert not m.ev("context_golit")


def test_agentul_fara_reset_moare_intre_sarcini(m):
    """Fără `/clear`, tabul nu își cară nodul dinainte. Memoria scrisă înainte rămâne."""
    (m.skill / "stare_agenti.json").write_text(
        json.dumps({"amintire": {"rulari": 1}}), encoding="utf-8")
    m.agenti(agenti={"slab": FARA}, rutare={"mecanic": ["slab"]})
    m.scrie([_nod("a"), _nod("b", "a")], echipa=["slab"])
    assert m.run() == 0
    assert m.fals.comenzi == []
    assert m.ev("tab_inchis", motiv="intre_sarcini", agent="slab")
    assert json.loads((m.skill / "stare_agenti.json").read_text(encoding="utf-8"))["amintire"] == {"rulari": 1}
