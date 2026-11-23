"""Rulări întregi cu herdr fals: bucla builder → verificare → critici, escaladarea și predarea."""

A = {"id": "a", "tip": "cod", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt"}
B = {"id": "b", "tip": "mecanic", "depinde_de": ["a"], "brief": "Scrie b.txt.", "iesiri": ["b.txt"],
     "verificare": "test -f b.txt"}


def test_graf_simplu_se_termina_cu_0(m):
    m.scrie([A, B])
    assert m.run() == 0
    st = m.stare()["noduri"]
    assert st["a"]["status"] == st["b"]["status"] == "aprobat"
    assert st["a"]["agent_final"] == "slab"       # primul din lanțul `cod`
    assert m.fals.brieful("critic", "a")           # nod de cod: un critic implicit
    assert not m.fals.brieful("critic", "b")       # nod mecanic cu verificare: fără critic
    assert (m.dir / "a.txt").exists() and (m.dir / "b.txt").exists()


def test_criticul_e_din_alta_familie_decat_builderul(m):
    m.scrie([A])
    assert m.run() == 0
    builder, critic = m.stare()["noduri"]["a"]["agenti"]
    assert (builder, critic) == ("slab", "mediu")  # slab e alfa; primul critic din altă familie e mediu (beta)


def test_lucrarea_respinsa_urca_la_modelul_urmator(m):
    m.fals.critici["a"] = ["MODIFICARI\n- lipsește antetul\n"]
    m.scrie([A])
    assert m.run() == 0
    assert m.stare()["noduri"]["a"]["agent_final"] == "mediu"
    assert m.ev("escaladare", nod="a")
    assert "lipsește antetul" in m.brief("a.2.md")  # feedbackul ajunge la builderul următor


def test_agentul_fara_tokeni_preda_sarcina(m):
    m.fals.epuizati = {"slab"}
    m.scrie([A])
    assert m.run() == 0
    predari = m.ev("predare", nod="a")
    assert predari and predari[0]["motiv"] == "epuizat" and predari[0]["de_la"] == "slab"
    assert m.stare()["noduri"]["a"]["agent_final"] == "mediu"


def test_verificarea_picata_respinge_si_la_max_iter_nodul_esueaza(m):
    m.scrie([dict(A, verificare="false", max_iter=2), B])
    assert m.run() == 2
    st = m.stare()["noduri"]
    assert st["a"]["status"] == "esuat" and st["b"]["status"] == "blocat"
    assert len(m.ev("verificare_picata", nod="a")) == 2
