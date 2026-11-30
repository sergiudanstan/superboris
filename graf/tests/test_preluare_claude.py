"""Când un agent nu merge (nu pornește, tace, rămâne fără tokeni), preia imediat Claude: lista `preluare` din
agenti.yaml, pe tip de sarcină (Sonnet, apoi Opus; Opus întâi la judecată și planner). Cerut de utilizator pe
26.11.2026, după proba pe viu în care grok a tăcut și nodul cu `doar: true` a picat. Claude preia și la nodurile
cu listă impusă. Escaladarea după o lucrare respinsă și înlocuirea criticului lent rămân pe lanțurile lor."""
import json

A = {"id": "a", "tip": "mecanic", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt", "critic": 0}
PRELUARE = {"implicit": ["tare"], "judecata": ["jude", "tare"]}


def porniti(m):
    return [a[a.index("--label") + 1].split(" · ")[0] for a in m.fals.apeluri if a[:2] == ("tab", "create")]


def test_agentul_epuizat_e_preluat_de_claude_nu_de_urmatorul_din_lant(m):
    m.agenti(preluare=PRELUARE)
    m.fals.epuizati = {"slab"}
    m.scrie([A])
    assert m.run() == 0
    assert porniti(m) == ["slab", "tare"]                      # fără preluare ar fi venit `mediu`
    assert m.stare()["noduri"]["a"]["agent_final"] == "tare"
    assert m.ev("preluare", de_la="slab", agent="tare")


def test_fara_sectiunea_preluare_ramane_lantul(m):
    m.fals.epuizati = {"slab"}
    m.scrie([A])
    assert m.run() == 0
    assert m.stare()["noduri"]["a"]["agent_final"] == "mediu" and not m.ev("preluare")


def test_la_nodul_cu_lista_impusa_claude_preia_cand_lista_cade(m):
    m.agenti(preluare=PRELUARE)
    m.fals.epuizati = {"slab"}
    m.scrie([dict(A, agenti=["slab"], doar=True)])
    assert m.run() == 0                                        # înainte: nod eșuat, „niciun agent disponibil”
    assert m.stare()["noduri"]["a"]["agent_final"] == "tare"
    assert m.ev("preluare_in_afara_listei", agent="tare")


def test_judecata_ia_lista_ei(m):
    m.agenti(preluare=PRELUARE, rutare={"judecata": ["slab", "mediu", "tare", "jude"]})
    m.fals.epuizati = {"slab"}
    m.scrie([dict(A, tip="judecata")])
    assert m.run() == 0
    assert m.stare()["noduri"]["a"]["agent_final"] == "jude"


def test_claude_epuizat_si_el_trece_la_urmatorul_claude_apoi_la_lant(m):
    m.agenti(preluare={"implicit": ["tare", "jude"]})
    m.fals.epuizati = {"slab", "tare"}
    m.scrie([A])
    assert m.run() == 0
    assert m.stare()["noduri"]["a"]["agent_final"] == "jude"
    assert [e["agent"] for e in m.ev("preluare")] == ["tare", "jude"]


def test_criticul_cazut_nu_e_inlocuit_de_un_claude_din_familia_builderului(m):
    m.agenti(preluare={"implicit": ["slab2", "tare"]}, rutare={"critic": ["mediu", "jude", "tare"]})
    m.fals.epuizati = {"mediu"}
    m.scrie([dict(A, critic=1)])                               # builder: slab (familia alfa), ca și slab2
    assert m.run() == 0
    critici = [p[0] for p in m.fals.prompturi if p[1] == "critic"]
    assert "slab2" not in critici and critici[-1] == "tare"     # slab2 e din familia builderului: sărit


def test_pornirea_esuata_e_preluata_de_claude(m, monkeypatch):
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    m.agenti(agenti={"lent": {"kind": "grok", "plata": "test", "familie": "zeta", "args": []}},
             rutare={"mecanic": ["lent", "slab", "mediu"]}, preluare=PRELUARE)
    m.fals.erori_start["lent"] = ["agent_not_ready"] * 10
    m.scrie([A])
    assert m.run() == 0
    assert m.stare()["noduri"]["a"]["agent_final"] == "tare"   # nu `slab`, următorul din lanț


def test_starea_predarii_spune_cine_a_preluat(m):
    m.agenti(preluare=PRELUARE)
    m.fals.epuizati = {"slab"}
    m.scrie([A])
    assert m.run() == 0
    e = m.ev("preluare")[0]
    assert e["motiv"] == "epuizat" and e["nod"] == "a"
    assert json.loads((m.gd / "stare.json").read_text(encoding="utf-8"))["predari"][0]["de_la"] == "slab"


def test_criticul_preluat_nu_e_un_claude_oprit_ca_lent(m):
    import graf
    m.agenti(preluare={"implicit": ["tare"]}, rutare={"critic": ["mediu", "jude", "tare"]})
    m.fals.epuizati = {"mediu"}
    m.scrie([dict(A, critic=1)])
    R = graf.Rulare(m.gfile)
    R.lenti.add("tare")                                        # oprit ca lent la alt nod, mai devreme
    assert R.run() == 0
    critici = [p[0] for p in m.fals.prompturi if p[1] == "critic"]
    assert "tare" not in critici and critici[-1] == "jude"


def test_meta_si_analiza_au_listele_lor_in_configuratia_reala():
    import yaml
    from conftest import GRAF
    p = yaml.safe_load((GRAF / "agenti.yaml").read_text(encoding="utf-8"))["preluare"]
    assert p["meta"][0] == "claude-opus-xhigh" and p["analiza"][0] == "claude"
    assert all(a in yaml.safe_load((GRAF / "agenti.yaml").read_text(encoding="utf-8"))["agenti"]
               for l in p.values() for a in l)


def _fara_cota(m, *agenti):
    """Agenți marcați fără tokeni dinainte (`epuizat_pana` în viitor), ca după o rulare anterioară."""
    f = m.skill / "stare_agenti.json"
    sa = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    for a in agenti:
        sa.setdefault(a, {})["epuizat_pana"] = "2099-01-01T00:00:00"
    f.write_text(json.dumps(sa), encoding="utf-8")


def test_agentul_extern_fara_tokeni_dinainte_lasa_sarcina_lui_claude(m):
    # cerut de utilizator pe 29.11.2026: dacă grok, codex, qwen, opencode sau agy nu mai au tokeni, totul trece pe
    # Claude; înainte, agentul ocolit lăsa sarcina următorului din lanț, adică tot unui agent extern
    m.agenti(preluare=PRELUARE)
    _fara_cota(m, "slab")
    m.scrie([A])
    assert m.run() == 0
    assert m.stare()["noduri"]["a"]["agent_final"] == "tare"            # nu `mediu`, următorul din lanț
    assert m.ev("preluare", de_la="slab", agent="tare", motiv="epuizat")


def test_nodul_cu_lista_impusa_fara_tokeni_dinainte_trece_la_claude(m):
    m.agenti(preluare=PRELUARE)
    _fara_cota(m, "slab")
    m.scrie([dict(A, agenti=["slab"], doar=True)])
    assert m.run() == 0                                                  # înainte: „niciun agent disponibil”
    assert m.stare()["noduri"]["a"]["agent_final"] == "tare"


def test_fara_preluare_agentul_fara_tokeni_lasa_lantul_ca_inainte(m):
    _fara_cota(m, "slab")                                                # control: fără secțiunea `preluare`
    m.scrie([A])
    assert m.run() == 0
    assert m.stare()["noduri"]["a"]["agent_final"] == "mediu" and not m.ev("preluare")


def test_preluarea_poarta_lista_nu_numele_claude(m):
    """Văzut pe viu (30.11.2026, graful doar cu Grok): `preluare` din agenti.yaml avea alt Grok, iar jurnalul
    scria `preluare_claude`. Evenimentul poartă lista din care a venit agentul, oricare ar fi el."""
    m.agenti(preluare=PRELUARE)
    m.fals.epuizati = {"slab"}
    m.scrie([A])
    assert m.run() == 0
    assert m.ev("preluare", de_la="slab", agent="tare", lista=["tare"]) and not m.ev("preluare_claude")
