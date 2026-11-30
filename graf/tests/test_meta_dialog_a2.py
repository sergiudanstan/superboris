"""Grup A2: dialogul INTREABA, intervențiile Meta paralele, retro (#6, #8, #22, #24, #25)."""
N = {"id": "a", "tip": "mecanic", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt",
     "critic": 0, "max_iter": 1}
A = {"id": "a", "tip": "mecanic", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt"}
C = {"id": "c", "tip": "mecanic", "brief": "Scrie c.txt.", "iesiri": ["c.txt"], "verificare": "test -f c.txt"}


def _nou(i):
    return {"id": i, "tip": "mecanic", "brief": f"Scrie {i}.txt.", "iesiri": [f"{i}.txt"], "verificare": f"test -f {i}.txt"}


def test_a_patra_intrebare_nu_e_livrare(m):
    """#8: după 3 răspunsuri, fișierul gata spune tot INTREABA: nodul nu intră în verificare și nu se aprobă."""
    def builder(ctx):
        (ctx.gd / "intrebari" / "a.md").write_text("CATRE: critic\nE gata?\n", encoding="utf-8")
        (ctx.dir / "a.txt").write_text("ok\n", encoding="utf-8")
        return "INTREABA"

    m.fals.builderi["a"] = builder
    m.scrie([N], echipa=["slab"])
    assert m.run() != 0
    assert m.ev("dialog_epuizat", nod="a")
    assert not m.ev("poarta", nod="a")
    assert m.stare()["noduri"]["a"]["status"] != "aprobat"


def test_a_doua_interventie_nu_suprascrie_propunerea_in_asteptare(m):
    """#6: două intervenții Meta pornite înainte de orice propunere: prima publicată rămâne, a doua se lasă."""
    m.fals.stare_agent = {a: "working" for a in ("slab", "mediu", "tare", "jude", "metaa")}
    m.fals.retine = lambda ctx: ctx.fel == "meta" and "a fost aprobat" in ctx.brief and len(m.fals.brieful("meta", "_meta")) < 3
    m.fals.meta = [{"decizie": "continua", "motiv": "ok", "actiuni": []}] + [lambda ctx: {"decizie": "adapteaza", "motiv": "x", "actiuni": [
        {"actiune": "adauga", "noduri": [_nou("n_" + ctx.brief_path.name.split(".")[1])]}]}] * 2
    m.scrie([A, C, {**_nou("b"), "depinde_de": ["a"]}, {**_nou("d"), "depinde_de": ["c"]}], aprobare=True, revizie_plan=True, meta="mereu")
    assert m.run() == 3
    assert m.cli("resume", m.gfile) == 3
    asteapta = m.ev("meta_asteapta_aprobare")
    assert len(m.fals.brieful("meta", "_meta")) >= 2
    assert len(asteapta) == 1
    assert m.stare()["meta_in_asteptare"]["k"] == asteapta[0]["k"]
