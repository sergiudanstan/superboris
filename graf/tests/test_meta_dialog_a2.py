"""Grup A2: dialogul INTREABA, intervențiile Meta paralele, retro (#6, #8, #22, #24, #25)."""
import threading

import graf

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
    assert m.ev("dialog_epuizat", nod="a")[0]["intrebari"] == 3
    assert not m.ev("poarta", nod="a")
    assert m.stare()["noduri"]["a"]["status"] != "aprobat"


def test_semnal_invalid_nu_deschide_poarta_si_restaureaza_protejatele(m):
    (m.dir / "contract.txt").write_text("original", encoding="utf-8")

    def builder(ctx):
        (ctx.dir / "contract.txt").write_text("modificat", encoding="utf-8")
        (ctx.dir / "a.txt").write_text("ok", encoding="utf-8")
        return "GATA mai târziu"

    m.fals.builderi["a"] = builder
    m.scrie([{**N, "protejat": ["contract.txt"]}], echipa=["slab"])
    assert m.run() != 0
    assert m.ev("semnal_gata_invalid", nod="a")
    assert not m.ev("poarta", nod="a")
    assert (m.dir / "contract.txt").read_text(encoding="utf-8") == "original"


def test_a_doua_interventie_nu_suprascrie_propunerea_in_asteptare(m, monkeypatch):
    """Ambele intervenții Meta încep înainte ca una să poată publica."""
    bariera = threading.Barrier(2, timeout=5)
    executa = graf.Rulare.executa

    def executa_in_paralel(self, nid, n, tip, brief, *args, **kwargs):
        if tip == "meta" and "a fost aprobat" in brief.read_text(encoding="utf-8-sig"):
            bariera.wait()
        return executa(self, nid, n, tip, brief, *args, **kwargs)

    def decizie(ctx):
        return {"decizie": "adapteaza", "motiv": "x", "actiuni": [
            {"actiune": "adauga", "noduri": [_nou("n_" + ctx.brief_path.name.split(".")[1])]}]}

    monkeypatch.setattr(graf.Rulare, "executa", executa_in_paralel)
    m.fals.meta = [decizie, decizie]
    m.scrie([A, C, {**_nou("b"), "depinde_de": ["a"]}, {**_nou("d"), "depinde_de": ["c"]}], aprobare=True, revizie_plan=True, meta="mereu")
    assert m.run() == 3
    assert m.cli("resume", m.gfile) == 3
    asteapta = m.ev("meta_asteapta_aprobare")
    assert len(m.fals.brieful("meta", "_meta")) >= 2
    assert len(asteapta) == 1
    assert m.stare()["meta_in_asteptare"]["k"] == asteapta[0]["k"]
    assert any(e.get("k") for e in m.ev("meta_sarita_in_asteptare"))


def _garda(m, plan, actiuni, **automat):
    """`actiuni_peste_plan` pe un plan autorizat dat."""
    import graf
    m.scrie([A], aprobare=True)
    R = graf.Rulare(m.gfile)
    R.stare["plan_autorizat"] = plan
    R.aprobare_meta = True
    R.automat.update(automat)
    return R.actiuni_peste_plan(actiuni)


PLANNER = {"tip": "planner", "brief": "x", "iesiri": ["g.yaml"], "verificare": "true", "critic": 2}


def test_critic_planner_2_la_1_nu_cere_aprobare(m):
    """#24: la planner `critici` impune minim doi: execuția rămâne la doi, deci garda nu cere aprobare."""
    assert _garda(m, {"p": dict(PLANNER)}, [{"actiune": "modifica", "nod": "p", "critic": 1}]) == []
    assert _garda(m, {"p": dict(PLANNER)}, [{"actiune": "modifica", "nod": "p", "critic": 0}]) == []


def test_critic_planner_3_la_2_cere_aprobare(m):
    assert _garda(m, {"p": {**PLANNER, "critic": 3}}, [{"actiune": "modifica", "nod": "p", "critic": 2}]) \
        == ["`p`: critic scăzut"]


def test_meta_nu_dezactiveaza_formal_aprobat(m):
    """#22: formal: true -> false dispare un strat de verificare: cere aprobare."""
    plan = {"c": {"tip": "cod", "brief": "x", "iesiri": ["c.py"], "verificare": "true", "formal": True}}
    motive = _garda(m, plan, [{"actiune": "reia", "nod": "c", "formal": False}])
    assert motive == ["`c`: formal dezactivat"]
    assert _garda(m, plan, [{"actiune": "reia", "nod": "c", "formal": True}]) == []
    assert _garda(m, plan, [{"actiune": "reia", "nod": "c", "formal": None}], formal=True) == []


def test_meta_pastreaza_straturile_implicite(m):
    plan = {"teste_c": {"tip": "cod", "iesiri": ["c.py"], "verificare": "true"}}
    assert _garda(m, plan, [{"actiune": "reia", "nod": "teste_c", "formal": False, "mutanti": False}],
                  formal=True, mutanti=True) == [
        "`teste_c`: formal dezactivat", "`teste_c`: mutanti dezactivat sau slăbit",
    ]


def test_meta_nu_dezactiveaza_sau_slabeste_mutantii_aprobati(m):
    plan = {"c": {"tip": "cod", "brief": "x", "iesiri": ["c.py"], "verificare": "true", "mutanti": {"prag": 0.8}}}
    assert _garda(m, plan, [{"actiune": "reia", "nod": "c", "mutanti": False}]) == ["`c`: mutanti dezactivat sau slăbit"]
    assert _garda(m, plan, [{"actiune": "reia", "nod": "c", "mutanti": {"prag": 0.5}}]) == ["`c`: mutanti dezactivat sau slăbit"]
    assert _garda(m, plan, [{"actiune": "reia", "nod": "c", "mutanti": {"prag": 0.9}}]) == []


def test_meta_pastreaza_acoperirea_mutantilor_aprobati(m):
    plan = {"c": {"tip": "cod", "iesiri": ["c.py"], "verificare": "true",
                  "mutanti": {"max": 10, "fisiere": ["c.py", "d.py"]}}}
    for mutanti in ({"max": 9, "fisiere": ["c.py", "d.py"]},
                    {"max": 10, "fisiere": ["c.py"]}, {"max": 10}):
        assert _garda(m, plan, [{"actiune": "reia", "nod": "c", "mutanti": mutanti}])
    assert _garda(m, plan, [{"actiune": "reia", "nod": "c",
                             "mutanti": {"max": 10, "fisiere": ["c.py", "d.py", "e.py"]}}]) == []


def test_retro_imperecheaza_interventiile_suprapuse_dupa_k(m):
    """#25: două meta_start la rând: fiecare decizie se atribuie intervenției ei (k), nu ultimei deschise."""
    import json
    m.scrie([A])
    R = graf.Rulare(m.gfile)
    ev = [{"ev": "meta_start", "nod": "a", "t": "2026-11-27T10:00:00", "declansator": "nod_esuat", "k": 1},
          {"ev": "meta_start", "nod": "c", "t": "2026-11-27T10:01:00", "declansator": "nod_aprobat", "k": 2},
          {"ev": "meta_start", "nod": "d", "t": "2026-11-27T10:02:00", "declansator": "sarit", "k": 3},
          {"ev": "meta_start", "nod": "e", "t": "2026-11-27T10:03:00", "declansator": "fara_raspuns", "k": 4},
          {"ev": "meta_sarita_in_asteptare", "nod": "d", "t": "2026-11-27T10:04:00", "k": 3},
          {"ev": "meta_decizie", "nod": "a", "t": "2026-11-27T10:05:00", "k": 1, "decizie": "adapteaza"},
          {"ev": "meta_decizie", "nod": "c", "t": "2026-11-27T10:06:00", "k": 2, "decizie": "continua"},
          {"ev": "meta_fara_raspuns", "nod": "e", "t": "2026-11-27T10:10:00", "k": 4}]
    (R.gd / "log").mkdir(parents=True, exist_ok=True)
    (R.gd / "log" / "evenimente.jsonl").write_text("".join(json.dumps(e) + "\n" for e in ev), encoding="utf-8")
    R.retro()
    sec = (R.gd / "retro.md").read_text(encoding="utf-8").split("## Meta-Agent")[1].split("\n## ")[0]
    assert "| nod_esuat | 1 | adapteaza 1 | 5.0 |" in sec
    assert "| nod_aprobat | 1 | continua 1 | 5.0 |" in sec
    assert "| sarit | 1 | sărită 1 | 2.0 |" in sec
    assert "| fara_raspuns | 1 | fără răspuns 1 | 7.0 |" in sec


def test_meta_scrie_k_in_evenimentul_de_incheiere(m):
    m.scrie([A, {**C, "depinde_de": ["a"]}], meta="mereu")
    assert m.run() == 0
    assert {e["k"] for e in m.ev("meta_start")} == {e["k"] for e in m.ev("meta_decizie")} != set()
