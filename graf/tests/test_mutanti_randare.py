"""Mutanții nu pornesc implicit pe nodurile de randare (0.7.5). În rularea five-bar din 02.12.2026, scriptul de
animație a primit mutanți: ei schimbau culori și grosimi de linie, testele nu aveau ce prinde, scorul a ieșit 0,4 și
lucrul bun a fost respins. Un nod de cod care produce un fișier randat (film, PDF, imagine) nu are mutanți decât
dacă îi cere explicit."""
import graf
import verificare


def nod(i, iesiri, **kw):
    return {"id": i, "tip": "cod", "brief": f"Lucrează la {i}.", "iesiri": iesiri,
            "verificare": "python3 -m pytest -q", "critic": 0, **kw}


def pregateste(m):
    for f in ("scripts/anim.py", "tests/test_anim.py", "fb/cin.py", "tests/test_cin.py"):
        (m.dir / f).parent.mkdir(parents=True, exist_ok=True)
        (m.dir / f).write_text("def f(x):\n    return x\n", encoding="utf-8")


def test_nodul_care_randeaza_nu_are_mutanti_implicit(m):
    pregateste(m)
    m.scrie([nod("animatie", ["scripts/anim.py", "tests/test_anim.py", "out/film.mp4"]),
             nod("raport", ["scripts/anim.py", "tests/test_anim.py", "out/raport.pdf", "out/fig/"]),
             nod("nucleu", ["fb/cin.py", "tests/test_cin.py"])], mutanti=True)
    R = graf.Rulare(m.gfile)
    assert verificare.config_mutanti(R, R.noduri["animatie"]) is None
    assert verificare.config_mutanti(R, R.noduri["raport"]) is None
    assert verificare.config_mutanti(R, R.noduri["nucleu"]) is not None  # codul de calcul îi păstrează


def test_mutanti_ceruti_explicit_pe_nod_raman(m):
    pregateste(m)
    m.scrie([nod("animatie", ["scripts/anim.py", "tests/test_anim.py", "out/film.mp4"], mutanti=True)])
    R = graf.Rulare(m.gfile)
    assert verificare.config_mutanti(R, R.noduri["animatie"]) is not None


def test_saritul_pe_randare_apare_in_jurnal_si_in_audit(m):
    """Revizia PR #105: nodul care randează pierdea mutanții în tăcere; omul care semnează trebuie să vadă."""
    def builder(ctx):
        for f in ("scripts/anim.py", "tests/test_anim.py", "out/film.mp4"):
            (ctx.dir / f).parent.mkdir(parents=True, exist_ok=True)
            (ctx.dir / f).write_text("x = 1\n", encoding="utf-8")
    m.fals.builderi["animatie"] = builder
    m.scrie([nod("animatie", ["scripts/anim.py", "tests/test_anim.py", "out/film.mp4"], verificare="true")],
            mutanti=True)
    m.run()
    ev = m.ev("mutanti_sariti", nod="animatie")
    assert ev and "randează" in ev[-1]["motiv"]
    assert "mutanti sariti" in (m.gd / "audit.md").read_text(encoding="utf-8")
