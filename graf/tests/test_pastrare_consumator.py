"""0.7.7: la `resume`, un nod din aval al unui nod reluat nu se mai reface când dependența se reaprobă cu aceleași ieșiri.

Pe 02.12.2026 (rularea de optimizare 0.7.6), scoaterea unei ieșiri din `suita_ermetica` a reluat nodul, care s-a
reaprobat cu hash-uri identice; `integrare` a fost totuși refăcut integral (~8 minute de agent, zero schimbări de
intrare). Consumatorul trece tot în `asteapta` la `resume` (o dependență care pică îl blochează, ca înainte), dar își
păstrează dovada aprobării; când îi vine rândul, aprobarea se restabilește fără agent doar dacă definiția lui, ieșirile
lui și ieșirile aprobate ale dependențelor sunt aceleași.
"""
import graf

A = {"id": "a", "tip": "mecanic", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt"}
B = {"id": "b", "tip": "mecanic", "depinde_de": ["a"], "brief": "Scrie b.txt din a.txt.", "iesiri": ["b.txt"],
     "intrari": ["a.txt"], "verificare": "test -f b.txt"}
C = {"id": "c", "tip": "mecanic", "depinde_de": ["b"], "brief": "Scrie c.txt din b.txt.", "iesiri": ["c.txt"],
     "intrari": ["b.txt"], "verificare": "test -f c.txt"}
A2 = dict(A, verificare="test -s a.txt")  # altă definiție a lui `a`: `resume` îl reverifică


def _scrie(continut):
    def builder(ctx):
        (ctx.dir / "a.txt").write_text(continut, encoding="utf-8")
    return builder


def test_consumatorul_se_pastreaza_cand_dependenta_iese_la_fel(m):
    m.fals.builderi["a"] = _scrie("la fel\n")
    m.scrie([A, B, C])
    assert m.cli("run", m.gfile) == 0
    m.scrie([A2, B, C])
    assert m.cli("resume", m.gfile) == 0
    assert len(m.ev("aprobat", nod="a")) == 2                     # `a` s-a reverificat
    for nid in ("b", "c"):                                        # avalul nu s-a refăcut: niciun brief nou, nicio poartă
        assert len(m.fals.brieful("builder", nid)) == 1, nid
        assert len(m.ev("aprobat", nod=nid)) == 1, nid
        assert m.ev("aprobare_pastrata", nod=nid), nid
        assert m.stare()["noduri"][nid]["status"] == "aprobat"
    assert m.cli("audit", m.gfile) == 0
    aud = (m.gd / "audit.md").read_text(encoding="utf-8")
    linie = next(l for l in aud.splitlines() if "aprobare păstrată la reluare" in l)   # omul care semnează o vede
    assert linie.replace("\\`", "`").endswith("`b`, `c`"), linie


def test_consumatorul_se_reface_cand_dependenta_iese_altfel(m):
    continut = iter(["prima\n", "a doua\n"])

    def builder(ctx):
        (ctx.dir / "a.txt").write_text(next(continut), encoding="utf-8")
    m.fals.builderi["a"] = builder
    m.scrie([A, B, C])
    assert m.cli("run", m.gfile) == 0
    m.scrie([A2, B, C])
    assert m.cli("resume", m.gfile) == 0
    assert len(m.ev("aprobat", nod="b")) == 2                     # intrarea lui `b` s-a schimbat: se reface
    assert not m.ev("aprobare_pastrata", nod="b")
    # `b` s-a reaprobat cu același b.txt (builderul fals nu rescrie un fișier existent): `c` se judecă pe pasul lui
    assert len(m.ev("aprobat", nod="c")) == 1 and m.ev("aprobare_pastrata", nod="c")


def test_consumatorul_cu_iesirea_schimbata_pe_disc_se_reface(m):
    m.fals.builderi["a"] = _scrie("la fel\n")
    m.scrie([A, B])
    assert m.cli("run", m.gfile) == 0
    (m.dir / "b.txt").write_text("editat de mână\n", encoding="utf-8")
    m.scrie([A2, B])
    assert m.cli("resume", m.gfile) == 0
    assert len(m.ev("aprobat", nod="b")) == 2
    assert not m.ev("aprobare_pastrata", nod="b")


def test_meta_reia_consumatorul_nu_pastreaza_aprobarea(m):
    """O reluare cerută explicit (Meta, `reia`) nu e ocolită de dovada păstrată la un `resume` anterior."""
    m.fals.builderi["a"] = _scrie("la fel\n")
    m.scrie([A, B])
    assert m.cli("run", m.gfile) == 0
    R = graf.Rulare(m.gfile, resume=True, descopera=False, reia=False)
    R.stare["noduri"]["b"]["pastrare"] = {"final": "x", "agent": "y", "definitie": graf.amprenta(B), "iesiri": {},
                                          "dep": {}}
    assert R.aplica_meta([{"actiune": "reia", "nod": "b"}], None) is True
    assert "pastrare" not in R.stare["noduri"]["b"]


def test_intrarea_externa_schimbata_reface_consumatorul(m):
    """Revizia PR #107: o intrare care nu e ieșirea unei dependențe directe (aici o specificație) intră în dovadă."""
    m.fals.builderi["a"] = _scrie("la fel\n")
    (m.dir / "spec.md").write_text("v1\n", encoding="utf-8")
    b = dict(B, intrari=["a.txt", "spec.md"])
    m.scrie([A, b])
    assert m.cli("run", m.gfile) == 0
    (m.dir / "spec.md").write_text("v2\n", encoding="utf-8")
    m.scrie([A2, b])
    assert m.cli("resume", m.gfile) == 0
    assert len(m.ev("aprobat", nod="b")) == 2
    assert not m.ev("aprobare_pastrata", nod="b")


def test_resume_cu_acelasi_plan_reverifica_intrarea_modificata_si_avalul(m):
    spec = m.dir / "spec.md"
    spec.write_text("v1\n", encoding="utf-8")
    a = dict(A, intrari=["spec.md"])

    def builder(ctx):
        (ctx.dir / "a.txt").write_text((ctx.dir / "spec.md").read_text(encoding="utf-8"), encoding="utf-8")

    m.fals.builderi["a"] = builder
    m.scrie([a, B])
    assert m.cli("run", m.gfile) == 0
    spec.write_text("v2\n", encoding="utf-8")
    assert m.cli("resume", m.gfile) == 0
    assert (m.dir / "a.txt").read_text(encoding="utf-8") == "v2\n"
    assert m.ev("intrari_reverificate", nod="a")
    assert all(len(m.ev("aprobat", nod=nid)) == 2 for nid in ("a", "b"))
