"""Livrabil unic (0.4.1) și garda „un singur coordonator”. Cerute de utilizator pe 30.11.2026 (nota 2): un document de
20 de pagini a consumat o sesiune de 5 h, cu revizia planului, Meta la fiecare nod și criticul de sistem peste criticul
nodului, iar un al doilea coordonator a scris în jurnal în timpul rulării."""
import json

import pytest

import graf


def nd(i, **kw):
    return {"id": i, "tip": "mecanic", "brief": f"Lucrează la {i}.", "iesiri": [f"{i}.txt"],
            "verificare": f"head -n 1 {i}.txt | grep -qx TRECE", "critic": 0, **kw}


def trece(ctx):
    (ctx.dir / f"{ctx.nod}.txt").write_text("TRECE\n", encoding="utf-8")


@pytest.fixture(autouse=True)
def constructori(m):
    for nume in "ab":
        m.fals.builderi[nume] = trece


def test_livrabil_unic_opreste_etapele_dublate(m):
    m.scrie([nd("a")], livrabil_unic=True, revizie_plan=True, meta="mereu", critic_final=True)
    R = graf.Rulare(m.gfile)
    assert (R.revizie_plan, R.mod_meta, R.critic_final) == (False, "la_probleme", False)
    assert R.max_minute_agent == graf.MINUTE_LIVRABIL_UNIC
    assert m.run() == 0
    [e] = m.ev("livrabil_unic")
    assert e["schimbat"] == {"revizie_plan": False, "meta": "la_probleme", "critic_final": False,
                             "max_minute_agent": graf.MINUTE_LIVRABIL_UNIC}


def test_livrabil_unic_pastreaza_bugetul_si_meta_niciodata_scrise(m):
    m.scrie([nd("a")], livrabil_unic=True, max_minute_agent=15, meta="niciodata")
    R = graf.Rulare(m.gfile)
    assert R.max_minute_agent == 15 and R.mod_meta == "niciodata"


def test_fara_livrabil_unic_nimic_nu_se_schimba(m):
    m.scrie([nd("a")], revizie_plan=True, meta="mereu", critic_final=True)
    R = graf.Rulare(m.gfile)
    assert (R.revizie_plan, R.mod_meta, R.critic_final, R.max_minute_agent) == (True, "mereu", True, None)


@pytest.mark.parametrize("val", ["da", 1, "true"])
def test_livrabil_unic_validat(m, val):
    m.scrie([nd("a")], livrabil_unic=val)
    with pytest.raises(ValueError, match="livrabil_unic"):
        graf.Rulare(m.gfile)


def test_valideaza_propune_livrabil_unic_la_doua_noduri(m, capsys):
    m.scrie([nd("a"), nd("b", depinde_de=["a"], intrari=["a.txt"])])
    assert m.cli("valideaza", m.gfile) == 0
    assert "livrabil unic" in capsys.readouterr().out
    m.scrie([nd("a"), nd("b", depinde_de=["a"], intrari=["a.txt"])], livrabil_unic=False)
    assert m.cli("valideaza", m.gfile) == 0
    assert "livrabil unic" not in capsys.readouterr().out


def test_scriitor_strain_opreste_rularea(m):
    def scrie_si_strica(ctx):
        trece(ctx)
        with open(m.gd / "log" / "evenimente.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"t": "x", "nod": "a", "ev": "poarta", "dovada": "alt coordonator"}) + "\n")
    m.fals.builderi["a"] = scrie_si_strica
    m.scrie([nd("a"), nd("b", depinde_de=["a"], intrari=["a.txt"])])
    assert m.run() != 0
    [e] = m.ev("scriitor_strain")
    assert e["randuri_straine"] == 1
    assert m.stare()["noduri"]["b"]["status"] == "blocat"
    assert m.stare()["noduri"]["b"].get("cauza") == "scriitor_strain"


def test_fara_scriitor_strain_lantul_ramane_intreg(m):
    m.scrie([nd("a"), nd("b", depinde_de=["a"], intrari=["a.txt"])])
    assert m.run() == 0
    assert m.ev("scriitor_strain") == []
    ok, _ = graf.verifica_lant(m.gd / "log" / "evenimente.jsonl", m.stare().get("jurnal"))
    assert ok


# ---------- garda pe ieșiri (0.5.4): un fișier schimbat între poartă și aprobare ----------
def nd_critic(i, **kw):
    return nd(i, critic=1, **kw)


def critic_scrie(m, continut):
    """Criticul nodului `a` (sau alt proces în timpul lui) rescrie a.txt după ce poarta a trecut."""
    def dupa(ctx):
        if ctx.nod == "a" and "critic" in ctx.brief_path.name:
            (m.dir / "a.txt").write_text(continut, encoding="utf-8")
    m.fals.dupa_prompt = dupa


def test_iesire_stricata_dupa_poarta_opreste_rularea(m):
    critic_scrie(m, "STRICAT\n")
    m.scrie([nd_critic("a"), nd("b", depinde_de=["a"], intrari=["a.txt"])])
    assert m.run() != 0
    [e] = m.ev("scriitor_strain")
    assert e["tip"] == "iesiri" and e["fisiere"] == ["a.txt"]
    st = m.stare()["noduri"]
    assert st["a"]["status"] == "esuat" and st["a"].get("cauza") == "scriitor_strain"
    assert st["b"]["status"] == "blocat"


def test_iesire_rescrisa_dar_corecta_cere_un_verdict_nou(m):
    def pastreaza(ctx):
        if not (ctx.dir / "a.txt").exists():
            trece(ctx)
    m.fals.builderi["a"] = pastreaza
    critic_scrie(m, "TRECE\nrecompilat\n")
    m.scrie([nd_critic("a")])
    assert m.run() == 0
    [e] = m.ev("iesiri_schimbate_dupa_poarta")
    assert e["fisiere"] == ["a.txt"]
    poarta, aprobat = m.ev("poarta", nod="a")[-1], m.ev("aprobat", nod="a")[-1]
    prima, ultima = m.ev("critic_efectiv", nod="a")
    assert prima["iesiri"] != ultima["iesiri"]
    assert m.ev("verdict_critic_invalidat", nod="a")
    assert poarta["iesiri"] == ultima["iesiri"] == aprobat["iesiri"]
    assert ultima["nr"] == aprobat["nr"] != prima["nr"]


def test_fara_schimbare_dupa_poarta_nicio_reverificare(m):
    m.scrie([nd_critic("a")])
    assert m.run() == 0
    assert m.ev("iesiri_schimbate_dupa_poarta") == [] and not any(e.get("reverificare") for e in m.ev("poarta"))


def _plan_calc(m, **rul):
    """Planul din A/B calc_py (01.12.2026): teste -> modul + document al metodei, dispecerul a scris `false`."""
    teste = nd("teste_calc", iesiri=["test_calc.py", "pytest.ini"], verificare="true")
    calc = nd("calc", depinde_de=["teste_calc"], intrari=["test_calc.py"], iesiri=["calc.py"], verificare="true")
    doc = nd("doc_graf", iesiri=["graf_propus.md"], verificare="true")
    m.scrie([teste, calc, doc], **rul)
    return graf.Rulare(m.gfile)


def test_testele_si_documentul_metodei_nu_sunt_livrabile_de_produs(m):
    R = _plan_calc(m, livrabil_unic=False, revizie_plan=True, meta="mereu", critic_final=True)
    assert graf.livrabile_de_produs(R.noduri) == ["calc"]
    assert R.livrabil_unic is True
    assert (R.revizie_plan, R.mod_meta, R.critic_final) == (False, "la_probleme", False)
    assert "suprascris" in R.livrabil_unic_schimbat


def test_doua_livrabile_de_produs_raman_neschimbate(m):
    m.scrie([nd("a", iesiri=["a.py"]), nd("b", iesiri=["b.py"]), nd("t", iesiri=["test_a.py"])],
            livrabil_unic=False, revizie_plan=True, meta="mereu")
    R = graf.Rulare(m.gfile)
    assert R.livrabil_unic is False and R.revizie_plan is True and R.mod_meta == "mereu"
    assert R.livrabil_unic_schimbat == {}


def test_modul_complet_doar_cu_citatul_utilizatorului(m):
    with pytest.raises(ValueError, match="modul_complet_cerut"):
        _plan_calc(m, livrabil_unic="complet")
    R = _plan_calc(m, livrabil_unic="complet", modul_complet_cerut="vreau toate etapele", revizie_plan=True)
    assert R.livrabil_unic is False and R.revizie_plan is True


def test_valideaza_avertizeaza_la_false_peste_un_singur_livrabil(m, capsys):
    _plan_calc(m, livrabil_unic=False)
    assert m.cli("valideaza", m.gfile) == 0
    assert "suprascris" in capsys.readouterr().out


def test_directorul_de_teste_ca_iesire_nu_e_livrabil_de_produs():
    """Revizia PR #96 (runda 4): un director de ieșire `tests/` nu e livrabil de produs, deci „modul + tests/” rămâne unic."""
    for c in ("tests", "tests/", "calc/tests", "calc/tests/", "src/__tests__", "test"):
        assert not graf.livrabil_de_produs(c), c
    for c in ("calc", "calc/", "calc/core.py", "testare.md"):
        assert graf.livrabil_de_produs(c), c
    assert graf.livrabile_de_produs({"calc": {"iesiri": ["calc/"]}, "teste": {"iesiri": ["calc/tests/"]}}) == ["calc"]


def test_livrabil_unic_pastreaza_revizia_planului_peste_doua_noduri(m):
    # Rularea path planning din 02.12.2026: un document, dar un plan de 9 noduri cu matematică de domeniu; revizia
    # planului era oprită de `livrabil_unic`, iar criticul independent pornit de mână a găsit un blocaj de buget și
    # șase defecte (unghiuri neîmpachetate, scenariu de singularitate inexistent în zonă). Revizia se oprește doar
    # la planurile mici (cel mult `PRAG_NODURI_FARA_REVIZIE` noduri), cum cerea regula „Sarcină mică”.
    m.scrie([nd("a"), nd("b", depinde_de=["a"], intrari=["a.txt"]), nd("c", depinde_de=["b"], intrari=["b.txt"])],
            livrabil_unic=True, revizie_plan=True)
    R = graf.Rulare(m.gfile)
    assert R.livrabil_unic and R.revizie_plan is True
    m.scrie([nd("a"), nd("b", depinde_de=["a"], intrari=["a.txt"])], livrabil_unic=True, revizie_plan=True)
    assert graf.Rulare(m.gfile).revizie_plan is False
