"""`rulare.sandbox`: agenții al căror kind are intrare în secțiunea `sandbox` din agenti.yaml pornesc izolați;
ceilalți sunt anunțați (true) sau nu mai pornesc (strict). Fără opțiune, nimic nu se schimbă."""
import pytest

import graf

A = {"id": "a", "tip": "mecanic", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt"}
IZOLAT = {"kind": "vibe", "lansare": "tui", "exe": "fals", "plata": "test", "familie": "zeta", "asteapta_pornire": 1,
          "reset": "/clear", "args": ["--fara-frane", "--model", "x"]}
SANDBOX = {"vibe": {"scoate": ["--fara-frane"], "adauga": ["--izolat", "--scrie-in", "{GD}"]}}


def pregateste(m, **rulare):
    m.agenti(agenti={"izo": IZOLAT}, rutare={"mecanic": ["izo", "slab"]}, sandbox=SANDBOX)
    m.scrie([A], **rulare)


def comenzi(m, agent):
    return [p.get("comanda", "") for p in m.fals.panouri.values() if p["agent"] == agent]


def test_fara_optiune_argumentele_sunt_cele_din_agenti_yaml(m):
    pregateste(m)
    assert graf.Rulare(m.gfile).args_agent("izo") == ["--fara-frane", "--model", "x"]
    assert m.run() == 0
    assert comenzi(m, "izo") == ["fals --fara-frane --model x"] and not m.ev("sandbox_neacoperit")
    assert "## Sandbox" not in (m.gd / "retro.md").read_text(encoding="utf-8")


def test_cu_sandbox_flagul_de_ocolire_dispare_si_cele_de_izolare_apar(m):
    pregateste(m, sandbox=True)
    assert graf.Rulare(m.gfile).args_agent("izo") == ["--model", "x", "--izolat", "--scrie-in", str(m.gd)]
    assert m.run() == 0
    assert comenzi(m, "izo") == [f"fals --model x --izolat --scrie-in {m.gd}"]


def test_agentul_fara_sandbox_e_anuntat_dar_lucreaza(m):
    pregateste(m, sandbox=True)
    m.agenti(rutare={"mecanic": ["slab", "izo"]})
    assert m.run() == 0
    assert m.ev("aprobat", agent="slab")
    neacoperiti = {e["agent"] for e in m.ev("sandbox_neacoperit")}
    assert "slab" in neacoperiti and "izo" not in neacoperiti
    retro = (m.gd / "retro.md").read_text(encoding="utf-8")
    assert "## Sandbox" in retro and "- mod: pilot" in retro and "neacoperiți (au lucrat fără sandbox): " in retro


def test_in_modul_strict_agentul_fara_sandbox_nu_mai_porneste(m):
    pregateste(m, sandbox="strict")
    m.agenti(rutare={"mecanic": ["slab", "izo"]})
    assert m.run() == 0
    assert m.ev("aprobat", agent="izo") and not m.ev("start", agent="slab")
    assert all(e["exclus"] for e in m.ev("sandbox_neacoperit"))
    assert "- mod: strict" in (m.gd / "retro.md").read_text(encoding="utf-8")


def test_anuntul_se_face_o_singura_data_pe_agent(m):
    pregateste(m, sandbox=True)
    assert m.run() == 0
    m.R.anunta_sandbox()  # bucla runner-ului reintră aici la fiecare „reia”
    assert len(m.ev("sandbox_neacoperit", agent="slab")) == 1


def test_o_valoare_necunoscuta_e_refuzata(m):
    pregateste(m, sandbox="da")
    with pytest.raises(ValueError, match="rulare.sandbox"):
        graf.Rulare(m.gfile)


def test_tabul_de_echipa_poarta_eticheta_sandbox(m):
    pregateste(m, sandbox=True, echipa=["izo"])
    assert m.run() == 0
    assert [t["label"] for t in m.fals.taburi.values() if t["label"].startswith("izo")] == ["izo · sandbox"]
    import json
    reg = json.loads((m.skill / "echipe.json").read_text(encoding="utf-8"))
    assert [e["sandbox"] for e in reg.values() if e["agent"] == "izo"] == [True]


def test_tabul_de_echipa_pornit_fara_sandbox_nu_e_refolosit_intr_o_rulare_cu_sandbox(m):
    pregateste(m, sandbox=True, echipa=["izo"])
    vechi, _ = m.tab_echipa("izo")
    assert m.run() == 0
    assert m.ev("deschis", agent="izo") and not m.ev("preluat", agent="izo")
    assert m.ev("start", agent="izo")[0]["tab"] != vechi


def test_tabul_de_echipa_pornit_cu_sandbox_nu_e_refolosit_fara(m):
    import json
    pregateste(m, echipa=["izo"])
    vechi, _ = m.tab_echipa("izo")
    f = m.skill / "echipe.json"
    reg = json.loads(f.read_text(encoding="utf-8"))
    reg[vechi]["sandbox"] = True
    f.write_text(json.dumps(reg), encoding="utf-8")
    assert m.run() == 0
    assert m.ev("start", agent="izo")[0]["tab"] != vechi


def test_sectiunea_reala_din_agenti_yaml_acopera_codex_si_agy(m):
    import yaml
    cfg = yaml.safe_load((graf.Path(graf.__file__).parent.parent / "agenti.yaml").read_text(encoding="utf-8"))
    m.agenti(agenti={k: v for k, v in cfg["agenti"].items() if k in ("codex", "agy", "grok")}, sandbox=cfg["sandbox"])
    m.scrie([A], sandbox=True)
    R = graf.Rulare(m.gfile, descopera=False)
    assert R.args_agent("codex") == ["-m", "gpt-6.2-sol", "--sandbox", "workspace-write", "-a", "never", "--add-dir", str(m.gd)]
    assert R.args_agent("agy")[-1] == "--sandbox" and "--dangerously-skip-permissions" in R.args_agent("agy")
    assert R.args_agent("grok") == ["--always-approve"]
