"""Cauza terminală a unui nod `esuat` sau `blocat` (P0.5): `stare.json` primește la nod câmpul `cauza`, cu una dintre
max_iter, eroare_repetata, timeout, cota, lant_epuizat, blocat_amonte, meta_limita, buget, exceptie. Starea și TRANZITII nu se
schimbă; `resume` șterge cauza; audit și retro grupează eșecurile pe cauză."""
import json

import graf

CAUZE = {"max_iter", "eroare_repetata", "timeout", "cota", "blocat_amonte", "meta_limita", "buget", "exceptie"}


def nd(i, **kw):
    return {"id": i, "tip": "mecanic", "brief": f"Lucrează la {i}.", "iesiri": ["out.txt"],
            "verificare": "cat out.txt; head -n 1 out.txt | grep -qx TRECE", "critic": 0, **kw}


def scrie(texte):
    def f(ctx):
        t = texte[min(ctx.nr, len(texte)) - 1]
        (ctx.dir / "out.txt").write_text(t + "\n", encoding="utf-8")
    return f


def nod(m, i):
    return m.stare()["noduri"][i]


def test_max_iter(m):
    m.fals.builderi["a"] = scrie(["eroare alfa", "eroare beta"])
    m.scrie([nd("a", max_iter=2, escaladare=False)])
    m.run()
    assert nod(m, "a")["status"] == "esuat" and nod(m, "a")["cauza"] == "max_iter"


def test_eroare_repetata(m):
    m.fals.builderi["a"] = scrie(["aceeasi eroare"])
    m.scrie([nd("a", max_iter=4)])
    m.run()
    assert nod(m, "a")["status"] == "esuat" and nod(m, "a")["cauza"] == "eroare_repetata"


def test_lant_epuizat(m):
    # lanțul mecanic are trei agenți: la a patra iterație toți au fost deja respinși (nu e vorba de cotă)
    m.fals.builderi["a"] = scrie(["eroare alfa", "eroare beta", "eroare gama", "eroare delta"])
    m.scrie([nd("a", max_iter=4)])
    m.run()
    assert nod(m, "a")["status"] == "esuat" and nod(m, "a")["cauza"] == "lant_epuizat"


def test_blocat_amonte(m):
    m.fals.builderi["a"] = scrie(["eroare alfa", "eroare beta"])
    m.scrie([nd("a", max_iter=2, escaladare=False), nd("b", depinde_de=["a"])])
    m.run()
    assert nod(m, "b")["status"] == "blocat" and nod(m, "b")["cauza"] == "blocat_amonte"
    assert nod(m, "a")["cauza"] == "max_iter"


def test_cota_niciun_agent(m):
    m.fals.epuizati = set(graf.yaml.safe_load((m.skill / "agenti.yaml").read_text(encoding="utf-8"))["agenti"])
    m.scrie([nd("a", max_iter=2)])
    m.run()
    assert nod(m, "a")["status"] == "esuat" and nod(m, "a")["cauza"] == "cota"


def test_timeout(m):
    toti = ("slab", "mediu", "tare", "slab2", "jude", "metaa")
    m.fals.stare_agent = {a: "working" for a in toti}  # lucrează, dar nu scrie niciodată „gata”
    m.fals.tacuti = set(toti)
    m.scrie([nd("a", max_iter=2)], timeout_nod=60)
    m.run()
    assert nod(m, "a")["status"] == "esuat" and nod(m, "a")["cauza"] == "timeout"


def test_meta_limita(m):
    m.fals.builderi["a"] = scrie(["eroare alfa", "eroare beta"])
    m.scrie([nd("a", max_iter=2, escaladare=False)], meta="la_probleme", max_meta=0)
    m.run()
    assert m.ev("meta_limita_atinsa", nod="a")
    assert nod(m, "a")["status"] == "esuat" and nod(m, "a")["cauza"] == "meta_limita"


def test_exceptie(m, monkeypatch):
    def rau(self, nid, *a, **k):
        raise RuntimeError("stricat")
    monkeypatch.setattr(graf.Rulare, "scrie_brief", rau)
    m.scrie([nd("a")])
    m.run()
    assert nod(m, "a")["status"] == "esuat" and nod(m, "a")["cauza"] == "exceptie"


def test_aprobat_nu_are_cauza(m):
    m.fals.builderi["a"] = scrie(["TRECE"])
    m.scrie([nd("a")])
    m.run()
    assert nod(m, "a")["status"] == "aprobat" and "cauza" not in nod(m, "a")


def test_resume_sterge_cauza(m):
    m.fals.builderi["a"] = scrie(["eroare alfa", "eroare beta"])
    m.scrie([nd("a", max_iter=2, escaladare=False), nd("b", depinde_de=["a"])])
    m.run()
    assert nod(m, "a")["cauza"] == "max_iter" and nod(m, "b")["cauza"] == "blocat_amonte"
    R = graf.Rulare(m.gfile, resume=True)
    for i in ("a", "b"):
        assert R.stare["noduri"][i]["status"] == "asteapta" and "cauza" not in R.stare["noduri"][i]
    m.fals.builderi["a"] = scrie(["TRECE"])
    m.run("resume")
    assert nod(m, "a")["status"] == "aprobat" and "cauza" not in nod(m, "a")


def test_audit_si_retro_grupeaza_pe_cauza(m):
    m.fals.builderi["a"] = scrie(["eroare alfa", "eroare beta"])
    m.scrie([nd("a", max_iter=2, escaladare=False), nd("b", depinde_de=["a"])])
    m.run()
    a = json.loads((m.gd / "audit.json").read_text(encoding="utf-8"))
    assert a["esuate"] == {"a": {"status": "esuat", "cauza": "max_iter"},
                           "b": {"status": "blocat", "cauza": "blocat_amonte"}}
    assert "blocat_amonte" in (m.gd / "audit.md").read_text(encoding="utf-8")
    retro = (m.gd / "retro.md").read_text(encoding="utf-8")
    assert "## Eșecuri pe cauză" in retro
    assert "- max_iter: a" in retro and "- blocat_amonte: b" in retro
