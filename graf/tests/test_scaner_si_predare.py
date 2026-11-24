"""Scanerul de secrete ocolește ce nu poate fi un secret scris de cineva în livrabil (cache compilat, binare),
iar nota de predare arată munca reală a agentului anterior. Găsit pe viu (24.11.2026): un .pyc din testele altui agent
a trimis două analize terminate la a doua iterație, iar nota de predare lista doar __pycache__ și analiza.out."""
from pathlib import Path

import graf

A = {"id": "a", "tip": "mecanic", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt"}
SECRET = "api_" + 'key = "' + "abcdefgh" + '12345678"'   # compus aici, ca fișierul de test să nu arate a secret


def cu_builder(m, scrie):
    def builder(ctx):
        m.fals.construieste(ctx)
        scrie(ctx.dir)
    m.fals.builderi["a"] = builder


def test_un_pyc_cu_text_de_secret_nu_respinge_nodul(m):
    def scrie(d):
        (d / "__pycache__").mkdir()
        (d / "__pycache__" / "x.cpython-314.pyc").write_text(SECRET, encoding="utf-8")
        (d / ".pytest_cache").mkdir()
        (d / ".pytest_cache" / "v.txt").write_text(SECRET, encoding="utf-8")
        (d / "node_modules").mkdir()
        (d / "node_modules" / "m.js").write_text(SECRET, encoding="utf-8")
        (d / "z.pyo").write_text(SECRET, encoding="utf-8")
    cu_builder(m, scrie)
    m.scrie([A])
    assert m.run() == 0
    assert not m.ev("secret_in_cod") and len(m.fals.brieful("builder", "a")) == 1


def test_un_secret_in_livrabil_text_tot_respinge(m):
    n = []

    def scrie(d):
        n.append(1)
        (d / "cfg.py").write_text(SECRET if len(n) == 1 else "x = 1\n", encoding="utf-8")
    cu_builder(m, scrie)
    m.scrie([A])
    assert m.run() == 0
    assert m.ev("secret_in_cod", nod="a")[0]["fisiere"] == ["cfg.py"] and len(m.fals.brieful("builder", "a")) == 2


def test_un_fisier_binar_cu_octetii_unui_secret_nu_e_semnalat(m):
    def scrie(d):
        (d / "date.bin").write_bytes(b"\x00\x01" + SECRET.encode())
        (d / "ciudat.dat").write_bytes(b"\xff\xfe" + SECRET.encode() * 3)   # nu e UTF-8 valid
    cu_builder(m, scrie)
    m.scrie([A])
    assert m.run() == 0
    assert not m.ev("secret_in_cod")


def test_nota_de_predare_arata_produsul_nodului_si_nu_gunoiul(m):
    ies = "_graf/analiza/raport.md"
    m.scrie([dict(A, iesiri=[ies], verificare="true")])
    m.run()
    d = m.dir
    (d / "__pycache__").mkdir()
    (d / "__pycache__" / "t.pyc").write_text("x", encoding="utf-8")
    (d / ".pytest_cache").mkdir()
    (d / ".pytest_cache" / "n").write_text("x", encoding="utf-8")
    (d / "analiza.out").write_text("x", encoding="utf-8")
    (d / "runner.out").write_text("x", encoding="utf-8")
    (d / "alta.log").write_text("x", encoding="utf-8")
    (d / "src").mkdir()
    (d / "src" / "bun.py").write_text("x", encoding="utf-8")
    (d / "src" / "ramane.log").write_text("x", encoding="utf-8")      # doar *.log direct în folderul rulării se exclude
    (d / "_graf" / "alt.txt").write_text("x", encoding="utf-8")       # restul din _graf rămâne exclus
    nota = m.R.scrie_preluare("a", "slab", "text", "epuizat").read_text(encoding="utf-8")
    assert f"- {ies}" in nota and "- src/bun.py" in nota and "- src/ramane.log" in nota
    for rau in ("__pycache__", ".pytest_cache", "analiza.out", "runner.out", "alta.log", "alt.txt"):
        assert rau not in nota


def test_nota_pentru_succesor_contine_iesirea_predecesorului(m):
    ies = "_graf/analiza/raport.md"
    m.fals.dupa_prompt = lambda c: (c.agent == "slab" and c.fel == "builder" and
                                    (c.dir / ies).parent.mkdir(parents=True, exist_ok=True) is None and
                                    (c.dir / ies).write_text("jumătate de raport\n", encoding="utf-8"))
    m.fals.epuizati = {"slab"}
    m.scrie([dict(A, iesiri=[ies], verificare="true")])
    assert m.run() == 0
    nota = Path(m.stare()["predari"][0]["preluare"]).read_text(encoding="utf-8")
    assert f"- {ies}" in nota
    assert m.stare()["noduri"]["a"]["agent_final"] == "mediu"
