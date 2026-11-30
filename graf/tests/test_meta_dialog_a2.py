"""Grup A2: dialogul INTREABA, intervențiile Meta paralele, retro (#6, #8, #22, #24, #25)."""
N = {"id": "a", "tip": "mecanic", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt",
     "critic": 0, "max_iter": 1}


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
