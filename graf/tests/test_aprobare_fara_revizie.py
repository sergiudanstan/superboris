"""`aprobare: true` oprește pentru aprobare și fără revizia planului (30.11.2026: rularea test_minim_superboris a
pornit nodul fără oprire, deși graf.yaml cerea aprobare). Graful cu planner se oprește tot o singură dată, după
fragmentul plannerului; o rulare deja aprobată nu se mai oprește la resume."""
import importlib

import pytest

import graf

A = {"id": "a", "tip": "mecanic", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt"}


def test_aprobare_fara_revizie_opreste_inainte_de_primul_nod(m):
    m.scrie([A], aprobare=True, revizie_plan=False)
    assert m.cli("run", m.gfile) == 3
    assert m.stare()["oprire"] == "aprobare"
    assert (m.gd / "graf_propus.md").is_file()
    assert not m.ev("start", nod="a")
    assert m.cli("resume", m.gfile) == 0
    assert m.ev("aprobare_umana")
    assert m.stare()["noduri"]["a"]["status"] == "aprobat"
    assert m.cli("resume", m.gfile) == 0          # aprobat o dată: nu se mai oprește
    assert len(m.ev("asteapta_aprobare")) == 1


def test_fara_aprobare_nu_se_opreste(m):
    m.scrie([A], aprobare=False, revizie_plan=False)
    assert m.cli("run", m.gfile) == 0
    assert not m.ev("asteapta_aprobare")


def test_livrabil_unic_cu_aprobare_se_opreste(m):
    """`livrabil_unic` oprește revizia planului (0.4.1); aprobarea cerută rămâne."""
    m.scrie([A], aprobare=True, livrabil_unic=True)
    assert m.cli("run", m.gfile) == 3
    assert not m.ev("start", nod="a")
    assert m.cli("resume", m.gfile) == 0


# ---------- 0.7.2: aprobarea dată de Claude se vede ca atare în jurnal și în audit (revizia PR #103) ----------
def test_aprobarea_data_de_claude_nu_e_umana_si_apare_in_avertismente(m):
    audit = importlib.import_module("audit")
    m.scrie([A], aprobare=True, revizie_plan=False, aprobator="claude")
    assert m.cli("run", m.gfile) == 3
    assert m.cli("resume", m.gfile) == 0
    assert m.ev("aprobare_dispecer") and not m.ev("aprobare_umana")
    a = audit.construieste(graf.Rulare(m.gfile, resume=True, descopera=False, reia=False))
    assert any("aprobarea planului a dat-o Claude" in x for x in a["avertismente"])


def test_aprobator_invalid_se_refuza(m):
    m.scrie([A], aprobare=True, aprobator="robotul")
    with pytest.raises(ValueError):
        graf.Rulare(m.gfile, reia=False)


def test_criticul_scazut_explicit_si_criticul_de_sistem_oprit_apar_in_avertismente(m):
    audit = importlib.import_module("audit")
    B = dict(A, id="b", iesiri=["b.txt"], verificare="test -f b.txt", tip="cod", critic=0)   # cod: implicit 1
    m.scrie([A, B], aprobare=False, revizie_plan=False, critic_final=False)
    assert m.cli("run", m.gfile) == 0
    a = audit.construieste(graf.Rulare(m.gfile, resume=True, descopera=False, reia=False))
    linie = [x for x in a["avertismente"] if "critic scăzut" in x]
    assert linie and "`b`" in linie[0] and "`a`" not in linie[0]     # mecanic cu poartă: implicitul e oricum 0
    assert any("fără critic de sistem" in x for x in a["avertismente"])


def test_fara_scaderi_explicite_nu_apar_avertismente_de_critic(m):
    audit = importlib.import_module("audit")
    m.scrie([A], aprobare=False, revizie_plan=False, critic_final=True)  # mediul de test scrie implicit false
    assert m.cli("run", m.gfile) == 0
    a = audit.construieste(graf.Rulare(m.gfile, resume=True, descopera=False, reia=False))
    assert not [x for x in a["avertismente"] if "critic" in x]


def test_criticul_de_sistem_oprit_de_livrabil_unic_apare_in_avertismente(m):
    audit = importlib.import_module("audit")
    m.scrie([A], aprobare=False, revizie_plan=False, critic_final=True, livrabil_unic=True)
    assert m.cli("run", m.gfile) == 0
    a = audit.construieste(graf.Rulare(m.gfile, resume=True, descopera=False, reia=False))
    assert any("fără critic de sistem: oprit de `livrabil_unic`" in x for x in a["avertismente"])
