"""Nodul cu `metrica` (ratchet, după skill-ul supergem): poarta rămâne garda de corectitudine, iar după ce trece,
comanda metricii tipărește `metric: <număr>`. O rundă mai bună strict păstrează ieșirile ca cea mai bună variantă; una
egală, mai slabă sau picată le readuce la cea mai bună, fără escaladare și fără să consume `max_iter`. Bucla se
oprește după `runde` sau după `stagnare` runde la rând fără progres; criticul judecă abia cea mai bună variantă."""
import pytest

import graf

METRICA = "echo \"metric: $(head -n 1 out.txt)\""


def nd(i, metrica=None, **kw):
    return {"id": i, "tip": "mecanic", "brief": f"Lucrează la {i}.", "iesiri": ["out.txt"],
            "verificare": "grep -Eqx '[0-9]+' out.txt", "critic": 0,
            "metrica": {"comanda": METRICA, "directie": "max", "runde": 5, **(metrica or {})}, **kw}


def scrie(texte):
    """Builder scriptat: la încercarea `nr` scrie `out.txt` cu texte[nr] (ultimul text se repetă)."""
    def f(ctx):
        (ctx.dir / "out.txt").write_text(texte[min(ctx.nr, len(texte)) - 1] + "\n", encoding="utf-8")
    return f


def iesire(m):
    return (m.dir / "out.txt").read_text(encoding="utf-8").strip()


def decizii(m, nid="a"):
    return [(e["decizie"], e["valoare"]) for e in m.ev("metrica_runda", nod=nid)]


def test_pastreaza_doar_imbunatatirile_si_termina_pe_cea_mai_buna(m):
    m.fals.builderi["a"] = scrie(["3", "5", "4", "7", "2"])
    m.scrie([nd("a", max_iter=2, escaladare=False)])
    m.run()
    assert decizii(m) == [("pastrat", 3.0), ("pastrat", 5.0), ("respins", 4.0), ("pastrat", 7.0), ("respins", 2.0)]
    assert m.stare()["noduri"]["a"]["status"] == "aprobat"
    assert iesire(m) == "7"                       # cea mai bună variantă, nu ultima încercare
    assert m.ev("escaladare") == [] and m.ev("verificare_picata") == []
    gata = m.ev("metrica_gata", nod="a")
    assert len(gata) == 1 and gata[0]["cea_mai_buna"] == 7.0 and gata[0]["runde"] == 5
    # runda respinsă readuce ieșirile la cea mai bună variantă înainte de următoarea încercare
    assert "5" in m.brief("a.4.md") and "respins" in m.brief("a.4.md")


def test_directia_min_si_stagnarea_opresc_bucla_devreme(m):
    m.fals.builderi["a"] = scrie(["9", "4", "4", "6", "1"])
    m.scrie([nd("a", metrica={"directie": "min", "runde": 10, "stagnare": 2}, escaladare=False)])
    m.run()
    # 4 egal cu 4 nu e o îmbunătățire strictă: două runde fără progres opresc bucla înainte de „1”
    assert decizii(m) == [("pastrat", 9.0), ("pastrat", 4.0), ("respins", 4.0), ("respins", 6.0)]
    assert iesire(m) == "4"
    assert m.stare()["noduri"]["a"]["status"] == "aprobat"


def test_poarta_picata_dupa_prima_varianta_buna_e_o_runda_cazuta(m):
    m.fals.builderi["a"] = scrie(["5", "nu e numar", "6"])
    m.scrie([nd("a", metrica={"runde": 3}, escaladare=False)])
    m.run()
    assert decizii(m) == [("pastrat", 5.0), ("cazut", None), ("pastrat", 6.0)]
    assert iesire(m) == "6"
    assert m.ev("verificare_picata") == []


def test_fara_varianta_buna_poarta_picata_merge_pe_traseul_obisnuit(m):
    m.fals.builderi["a"] = scrie(["nu", "8"])
    m.scrie([nd("a", metrica={"runde": 1}, max_iter=3, escaladare=False)])
    m.run()
    assert len(m.ev("verificare_picata", nod="a")) == 1
    assert decizii(m) == [("pastrat", 8.0)]
    assert m.stare()["noduri"]["a"]["status"] == "aprobat"


def test_metrica_care_nu_tipareste_numarul_e_verificare_picata(m):
    m.fals.builderi["a"] = scrie(["5"])
    m.scrie([nd("a", metrica={"comanda": "echo fara numar"}, max_iter=2, escaladare=False)])
    m.run()
    assert len(m.ev("verificare_picata", nod="a")) == 2
    assert m.stare()["noduri"]["a"]["status"] != "aprobat"
    assert "metric:" in m.brief("a.2.md")


def test_ultima_linie_metric_conteaza():
    assert graf.ultima_metrica("metric: 1\nzgomot\nmetric: 2.5\n") == 2.5
    assert graf.ultima_metrica("metric: nan\n") is None
    assert graf.ultima_metrica("fara\n") is None


def test_dupa_terminare_criticul_nu_poate_scadea_metrica(m):
    # după terminare, criticul cere o schimbare; varianta nouă scade metrica, deci se anulează și se cere alta
    m.fals.builderi["a"] = scrie(["5", "3", "6"])
    m.fals.critici["a"] = ["MODIFICARI\n- comentariu\n"]
    m.scrie([nd("a", metrica={"runde": 1}, critic=1, max_iter=4, escaladare=False)])
    m.run()
    assert m.stare()["noduri"]["a"]["status"] == "aprobat"
    assert iesire(m) == "6"
    assert [e["decizie"] for e in m.ev("metrica_dupa_gata", nod="a")] == ["anulat", "acceptat"]


@pytest.mark.parametrize("cfg, mesaj", [
    ({"comanda": ""}, "comanda"),
    ({"directie": "sus"}, "directie"),
    ({"runde": 0}, "runde"),
    ({"runde": 51}, "runde"),
    ({"stagnare": 0}, "stagnare"),
    ({"prag": -1}, "prag"),
])
def test_configuratia_invalida_e_respinsa(cfg, mesaj):
    n = nd("a", metrica=cfg)
    with pytest.raises(ValueError, match=mesaj):
        graf.metrica_conf(n)


def test_metrica_cere_poarta():
    n = nd("a")
    del n["verificare"]
    with pytest.raises(ValueError, match="verificare"):
        graf.metrica_conf(n)


def test_valideaza_respinge_metrica_invalida(m):
    m.scrie([nd("a", metrica={"directie": "sus"})])
    assert m.cli("valideaza", m.gfile) not in (0, None)


def test_planul_efectiv_arata_metrica(m):
    m.scrie([nd("a")])
    R = graf.Rulare(m.gfile, resume=False, descopera=False)
    assert "metrica" in R.plan_yaml()


def test_meta_nu_poate_rescrie_metrica():
    assert "metrica" not in graf.Rulare.CAMPURI_NOD
    assert "metrica" not in graf.Rulare.CHEI_NOD_LIBER


# ---- revizia independentă a PR #127 ----

def test_metrica_cere_iesiri():
    n = nd("a")
    n["iesiri"] = []
    with pytest.raises(ValueError, match="iesiri"):
        graf.metrica_conf(n)


def test_evaluatorul_atins_de_builder_e_readus_si_runda_cade(m):
    (m.dir / "eval.sh").write_text("echo \"metric: $(head -n 1 out.txt)\"\n", encoding="utf-8")

    def builder(ctx):
        (ctx.dir / "out.txt").write_text(["3", "4", "5"][min(ctx.nr, 3) - 1] + "\n", encoding="utf-8")
        if ctx.nr == 2:  # încearcă să-și umfle scorul
            (ctx.dir / "eval.sh").write_text("echo 'metric: 999'\n", encoding="utf-8")
    m.fals.builderi["a"] = builder
    m.scrie([nd("a", metrica={"comanda": "sh eval.sh", "runde": 3}, escaladare=False)])
    m.run()
    assert decizii(m) == [("pastrat", 3.0), ("cazut", None), ("pastrat", 5.0)]
    assert "999" not in (m.dir / "eval.sh").read_text(encoding="utf-8")
    assert m.ev("metrica_evaluator_atins", nod="a")
    assert "eval.sh" in m.brief("a.3.md")


def test_evaluatorul_nu_poate_fi_iesire_a_nodului(m):
    (m.dir / "eval.sh").write_text("echo 'metric: 1'\n", encoding="utf-8")
    m.fals.builderi["a"] = scrie(["3"])
    n = nd("a", metrica={"comanda": "sh eval.sh", "runde": 2}, max_iter=1, escaladare=False)
    n["iesiri"] = ["out.txt", "eval.sh"]
    m.scrie([n])
    m.run()
    assert m.stare()["noduri"]["a"]["status"] != "aprobat"
    assert decizii(m) == []


def test_dupa_terminare_pragul_nu_lasa_metrica_sa_scada(m):
    m.fals.builderi["a"] = scrie(["5", "4", "6"])
    m.fals.critici["a"] = ["MODIFICARI\n- comentariu\n"]
    m.scrie([nd("a", metrica={"runde": 1, "prag": 2}, critic=1, max_iter=4, escaladare=False)])
    m.run()
    assert [e["decizie"] for e in m.ev("metrica_dupa_gata", nod="a")] == ["anulat", "acceptat"]
    assert iesire(m) == "6"


def test_definitia_schimbata_reporneste_rundele(m):
    m.fals.builderi["a"] = scrie(["3", "5"])
    m.scrie([nd("a", metrica={"runde": 2}, escaladare=False)])
    m.run()
    assert [e["runda"] for e in m.ev("metrica_runda", nod="a")] == [1, 2]
    R = m.R
    n = dict(R.noduri["a"], metrica={"comanda": METRICA, "directie": "max", "runde": 4})
    assert R.runda_metrica("a", n, True)[0] == "continua"
    assert m.ev("metrica_runda", nod="a")[-1]["runda"] == 1


def test_instantaneele_planului_contin_metrica(m):
    m.scrie([nd("a")])
    R = graf.Rulare(m.gfile, resume=False, descopera=False)
    assert "metrica" in R.plan_nod_cu_campuri()["a"]


@pytest.mark.parametrize("cmd, prog", [
    ("python3 eval.py --rapid", ["eval.py"]),
    ("timeout 60 sh scripts/bench.sh", ["scripts/bench.sh"]),
    ("LC_ALL=C ./eval && echo gata", ["./eval", "echo"]),
    ("uv run python -I eval.py out.txt", ["eval.py"]),
])
def test_programele_executate_de_metrica(m, cmd, prog):
    m.scrie([nd("a")])
    R = graf.Rulare(m.gfile, resume=False, descopera=False)
    assert R.programe_metrica({"comanda": cmd}) == prog
