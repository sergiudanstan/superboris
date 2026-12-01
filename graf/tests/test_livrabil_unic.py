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


def test_iesire_rescrisa_dar_corecta_se_reverifica_si_se_aproba(m):
    critic_scrie(m, "TRECE\nrecompilat\n")
    m.scrie([nd_critic("a")])
    assert m.run() == 0
    [e] = m.ev("iesiri_schimbate_dupa_poarta")
    assert e["fisiere"] == ["a.txt"]
    poarta, aprobat = m.ev("poarta", nod="a")[-1], m.ev("aprobat", nod="a")[-1]
    assert poarta.get("reverificare") and poarta["iesiri"] == aprobat["iesiri"]  # auditul vede aceleași fișiere


def test_fara_schimbare_dupa_poarta_nicio_reverificare(m):
    m.scrie([nd_critic("a")])
    assert m.run() == 0
    assert m.ev("iesiri_schimbate_dupa_poarta") == [] and not any(e.get("reverificare") for e in m.ev("poarta"))
