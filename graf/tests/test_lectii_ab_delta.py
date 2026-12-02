"""0.7.8: lecțiile testului A/B pe delta_py din 02.12.2026 (superboris 0.7.7: poarta ascunsă trecută, nota 95 față de
74, dar ~141 de minute față de ~18).

1. Incidentul I1: dispecerul a întărit scripturile porților (`_graf/porti/*.py`) după observațiile criticului de plan
   și a dat `resume` ca să republice propunerea; amprenta propunerii nu cuprindea scripturile, deci `resume` a aprobat
   planul și a pornit primul nod fără aprobarea omului. Amprenta cuprinde acum fișierele numite în `verificare` care nu
   sunt ieșiri ale nodurilor.
2. La fiecare refacere a nodului `documente` (5 reporniri), lanțul a luat-o de la Sonnet: Sonnet construiește, Opus
   respinge, escaladare, Opus aprobă. Un nod aprobat înainte pornește acum de la agentul care l-a aprobat.
"""
import graf

A = {"id": "a", "tip": "mecanic", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "bash porti/a.sh",
     "critic": 1}


def _poarta(m, text="test -f a.txt\n"):
    (m.dir / "porti").mkdir(exist_ok=True)
    (m.dir / "porti" / "a.sh").write_text(text, encoding="utf-8")


def test_scriptul_portii_schimbat_republica_propunerea(m):
    _poarta(m)
    m.scrie([A], aprobare=True, revizie_plan=False)
    assert m.cli("run", m.gfile) == 3
    _poarta(m, "test -s a.txt\n")                                      # poarta întărită după publicare
    assert m.cli("resume", m.gfile) == 3                               # republicată, nu aprobată
    assert not m.ev("aprobare_umana") and not m.ev("start", nod="a")
    assert m.cli("resume", m.gfile) == 0                               # abia acum aprobă
    assert len(m.ev("aprobare_umana")) == 1


def test_scriptul_portii_neschimbat_aproba_la_primul_resume(m):
    _poarta(m)
    m.scrie([A], aprobare=True, revizie_plan=False)
    assert m.cli("run", m.gfile) == 3
    assert m.cli("resume", m.gfile) == 0
    assert len(m.ev("aprobare_umana")) == 1


def test_nodul_refacut_porneste_de_la_agentul_care_l_a_aprobat(m):
    _poarta(m)
    m.fals.critici["a"] = ["MODIFICARI\n- a.txt: lipsește ceva"]      # slab respins, mediu aprobă
    m.scrie([A])
    assert m.cli("run", m.gfile) == 0
    assert m.stare()["noduri"]["a"]["agent_final"] == "mediu"
    m.scrie([dict(A, brief="Scrie a.txt, cu antet.")])                 # definiție nouă: nodul se reverifică
    assert m.cli("resume", m.gfile) == 0
    starturi = [e["agent"] for e in m.ev("start", nod="a")]
    assert starturi == ["slab", "mediu", "mediu"], starturi             # fără a doua urcare de la slab


def test_iesirea_prin_glob_citita_de_poarta_nu_e_script_de_poarta(m):
    """Revizia PR #108: o ieșire potrivită de un glob (`out/*.txt`) și citită de poartă nu intră în amprentă."""
    m.scrie([{"id": "o", "tip": "mecanic", "brief": "Scrie out/a.txt.", "iesiri": ["out/*.txt"],
              "verificare": "test -s out/a.txt"}], aprobare=True, revizie_plan=False)
    (m.dir / "out").mkdir()
    (m.dir / "out" / "a.txt").write_text("x\n", encoding="utf-8")
    R = graf.Rulare(m.gfile, resume=False, descopera=False, reia=False)
    assert R.fisiere_porti() == {}


def test_agentii_de_sub_aprobator_nu_apar_ca_respinsi_in_nota(m):
    """Revizia PR #108: la refacere, agenții săriți de sub aprobator n-au respins nimic: nota de preluare a unei
    escaladări ulterioare numește doar builderii respinși în execuția aceasta."""
    _poarta(m)
    m.fals.critici["a"] = ["MODIFICARI\n- a.txt: lipsește ceva"]      # prima rulare: slab respins, mediu aprobă
    m.scrie([A])
    assert m.cli("run", m.gfile) == 0
    m.fals.critici["a"] = ["MODIFICARI\n- a.txt: încă lipsește"]      # refacerea: mediu respins, urcă la tare
    m.scrie([dict(A, brief="Scrie a.txt, cu antet.")])
    assert m.cli("resume", m.gfile) == 0
    starturi = [e["agent"] for e in m.ev("start", nod="a")]
    assert starturi[2:] == ["mediu", "tare"], starturi
    nota = m.brief(sorted(b for b in m.fals.brieful("builder", "a"))[-1])
    assert "## Preiei o lucrare respinsă" in nota and "slab" not in nota.split("## Preiei o lucrare respinsă")[1][:200]
