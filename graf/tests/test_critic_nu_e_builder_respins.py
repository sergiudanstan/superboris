"""0.7.7: criticul unei iterații nu e un builder respins al aceluiași nod, cât există altă alegere.

Pe 02.12.2026 (rularea de optimizare 0.7.6), la trei noduri `continut` lucrarea iterației 2 (Opus, după respingerea lui
Sonnet) a fost judecată de Sonnet: builderul respins, mai slab, a aprobat în 41–100 s lucrarea care l-a înlocuit.
Lanțul `critic` primește `claude-opus-high`, care nu construiește, deci alternativa există mereu în producție.
"""

A = {"id": "a", "tip": "mecanic", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt", "critic": 1}


def test_criticul_iteratiei_2_nu_e_builderul_respins(m):
    m.fals.critici["a"] = ["MODIFICARI\n- lipsește ceva"]          # iterația 1: slab construiește, mediu respinge
    m.scrie([A])
    assert m.run() == 0
    crit = {e["iter"]: e["critic"] for e in m.ev("critic_efectiv", nod="a")}
    assert crit[1] == "mediu"
    assert crit[2] not in {"slab", "mediu"}, crit                  # nici builderul respins, nici builderul curent
    assert m.stare()["noduri"]["a"]["agent_final"] == "mediu"


def test_fara_alternativa_criticul_ramane_builderul_respins(m):
    """Lanțul criticilor nu are pe altcineva: nodul nu rămâne fără critic (vechiul comportament)."""
    m.agenti(rutare={"critic": ["slab", "mediu"]})
    m.fals.critici["a"] = ["MODIFICARI\n- lipsește ceva"]
    m.scrie([A])
    assert m.run() == 0
    crit = {e["iter"]: e["critic"] for e in m.ev("critic_efectiv", nod="a")}
    assert crit == {1: "mediu", 2: "slab"}


def test_doi_critici_cu_o_singura_alternativa_nu_raman_fara_critic(m):
    """Ca în producție: lanțul [Sonnet, Opus, Opus high], doi critici, Opus construiește după Sonnet respins. Rămâne
    o singură alternativă pentru două locuri, deci builderul respins poate critica (nodul nu pică „fără critic”)."""
    m.agenti(rutare={"critic": ["slab", "mediu", "tare"]})
    m.fals.critici["a"] = ["MODIFICARI\n- lipsește ceva"]
    m.scrie([dict(A, critic=2)])
    assert m.run() == 0
    assert not m.ev("critici_insuficienti")
    assert {e["critic"] for e in m.ev("critic_efectiv", nod="a") if e["iter"] == 2} == {"slab", "tare"}


def test_alternativa_indisponibila_cade_pe_builderul_respins(m):
    """Revizia PR #107: lanțul are destui agenți pe hârtie, dar alternativa e fără cotă la rulare. Iterația nu e
    respinsă „fără critic”: criticul cade pe builderul respins, ca înainte de 0.7.7."""
    m.agenti(rutare={"critic": ["slab", "mediu", "tare"]})
    m.fals.epuizati = {"tare"}
    m.fals.critici["a"] = ["MODIFICARI\n- lipsește ceva"]
    m.scrie([A])
    assert m.run() == 0
    crit = {e["iter"]: e["critic"] for e in m.ev("critic_efectiv", nod="a")}
    assert crit == {1: "mediu", 2: "slab"}, crit
