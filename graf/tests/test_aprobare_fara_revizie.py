"""`aprobare: true` oprește pentru aprobare și fără revizia planului (30.11.2026: rularea test_minim_superboris a
pornit nodul fără oprire, deși graf.yaml cerea aprobare). Graful cu planner se oprește tot o singură dată, după
fragmentul plannerului; o rulare deja aprobată nu se mai oprește la resume."""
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
