"""Intervențiile Meta-Agentului rulează în paralel (cerut de utilizator, 28.11.2026: „să fie în paralel, nu în serie”).
Înainte, lacătul Meta ținea toată tura agentului: verificările de rutină de după fiecare nod aprobat stăteau la coadă,
iar nodurile din aval ale unui nod așteptau și verificările altor noduri. Acum fiecare nod din aval așteaptă doar
verificarea nodului lui (Meta îl poate încă corecta înainte să pornească)."""
A = {"id": "a", "tip": "mecanic", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt"}
B = {"id": "b", "tip": "mecanic", "depinde_de": ["a"], "intrari": ["a.txt"], "brief": "Scrie b.txt.",
     "iesiri": ["b.txt"], "verificare": "test -f b.txt"}
C = {"id": "c", "tip": "mecanic", "brief": "Scrie c.txt.", "iesiri": ["c.txt"], "verificare": "test -f c.txt"}
D = {"id": "d", "tip": "mecanic", "depinde_de": ["c"], "intrari": ["c.txt"], "brief": "Scrie d.txt.",
     "iesiri": ["d.txt"], "verificare": "test -f d.txt"}


def _ocupati(m):  # agenții ținuți pe loc par „working”, ca runner-ul să nu-i ia drept tăcuți
    m.fals.stare_agent = {a: "working" for a in ("slab", "mediu", "tare", "jude", "metaa")}


def _meta_pentru(ctx, nod):
    return ctx.fel == "meta" and f"Nodul `{nod}` a fost aprobat" in ctx.brief


def test_doua_interventii_meta_lucreaza_in_acelasi_timp(m):
    _ocupati(m)
    m.fals.retine = lambda ctx: ctx.fel == "meta" and len(m.fals.brieful("meta", "_meta")) < 2
    m.scrie([A, B, C, D], meta="mereu")
    assert m.run() == 0
    starturi = m.ev("meta_start")
    assert len(starturi) >= 2 and len({e["k"] for e in starturi}) == len(starturi)   # fișiere separate
    assert not m.ev("predare")


def test_avalul_lui_a_nu_asteapta_verificarea_lui_c(m):
    _ocupati(m)
    vazut = {}

    def retine(ctx):
        if _meta_pentru(ctx, "c"):
            vazut["c"] = True
            return not m.fals.brieful("builder", "b")       # Meta pentru c lucrează până pornește b
        return ctx.fel == "builder" and ctx.nod == "a" and not vazut.get("c")   # c se aprobă primul
    m.fals.retine = retine
    m.scrie([A, B, C, D], meta="mereu")
    assert m.run() == 0
    ev = m.ev()
    start_b = next(i for i, e in enumerate(ev) if e["ev"] == "start" and e.get("nod") == "b")
    decizie_c = next(i for i, e in enumerate(ev) if e["ev"] == "meta_decizie" and e.get("nod") == "c")
    assert start_b < decizie_c
    assert not m.ev("predare")


def test_avalul_asteapta_in_continuare_verificarea_nodului_lui(m):
    m.scrie([A, B], meta="mereu")
    assert m.run() == 0
    ev = m.ev()
    decizie_a = next(i for i, e in enumerate(ev) if e["ev"] == "meta_decizie" and e.get("nod") == "a")
    start_b = next(i for i, e in enumerate(ev) if e["ev"] == "start" and e.get("nod") == "b")
    assert decizie_a < start_b                               # Meta poate încă schimba b înainte să pornească
