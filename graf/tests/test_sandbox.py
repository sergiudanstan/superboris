"""`rulare.sandbox`: agenții al căror kind are intrare în secțiunea `sandbox` din agenti.yaml pornesc izolați;
ceilalți sunt anunțați (implicit true) sau nu mai pornesc (strict). `false` lasă flagurile de auto-aprobare."""
import pytest

import graf

A = {"id": "a", "tip": "mecanic", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt"}
IZOLAT = {"kind": "vibe", "lansare": "tui", "exe": "fals", "plata": "test", "familie": "zeta", "asteapta_pornire": 1,
          "reset": "/clear", "args": ["--fara-frane", "--model", "x"]}
SANDBOX = {"vibe": {"scoate": ["--fara-frane"], "adauga": ["--izolat"]}}


def pregateste(m, **rulare):
    m.agenti(agenti={"izo": IZOLAT}, rutare={"mecanic": ["izo", "slab"]}, sandbox=SANDBOX)
    m.scrie([A], **rulare)


def comenzi(m, agent):
    return [p.get("comanda", "") for p in m.fals.panouri.values() if p["agent"] == agent]


def test_fara_optiune_sandboxul_e_pornit(m):
    import yaml
    pregateste(m)
    g = yaml.safe_load(m.gfile.read_text(encoding="utf-8"))
    del g["rulare"]["sandbox"]  # hamul scrie false; cheia lipsă e implicitul
    m.gfile.write_text(yaml.safe_dump(g, allow_unicode=True, sort_keys=False), encoding="utf-8")
    assert graf.Rulare(m.gfile).sandbox is True
    assert graf.Rulare(m.gfile).args_agent("izo") == ["--model", "x", "--izolat"]
    assert m.run() == 0
    assert comenzi(m, "izo") == ["fals --model x --izolat"]


def test_sandbox_false_lasa_argumentele_din_agenti_yaml(m):
    pregateste(m, sandbox=False)
    assert graf.Rulare(m.gfile).args_agent("izo") == ["--fara-frane", "--model", "x"]
    assert m.run() == 0
    assert comenzi(m, "izo") == ["fals --fara-frane --model x"] and not m.ev("sandbox_neacoperit")
    assert "## Sandbox" not in (m.gd / "retro.md").read_text(encoding="utf-8")


def test_cu_sandbox_flagul_de_ocolire_dispare_si_cele_de_izolare_apar(m):
    pregateste(m, sandbox=True)
    assert graf.Rulare(m.gfile).args_agent("izo") == ["--model", "x", "--izolat"]
    assert m.run() == 0
    assert comenzi(m, "izo") == ["fals --model x --izolat"]


def test_agentul_fara_sandbox_e_anuntat_dar_lucreaza(m):
    pregateste(m, sandbox=True)
    m.agenti(rutare={"mecanic": ["slab", "izo"]})
    assert m.run() == 0
    assert m.ev("aprobat", agent="slab")
    neacoperiti = {e["agent"] for e in m.ev("sandbox_neacoperit")}
    assert "slab" in neacoperiti and "izo" not in neacoperiti
    retro = (m.gd / "retro.md").read_text(encoding="utf-8")
    assert "## Sandbox" in retro and "- mod: pilot" in retro and "- au pornit fără sandbox: slab\n" in retro


def test_in_modul_strict_agentul_fara_sandbox_nu_mai_porneste(m):
    pregateste(m, sandbox="strict")
    m.agenti(rutare={"mecanic": ["slab", "izo"]})
    assert m.run() == 0
    assert m.ev("aprobat", agent="izo") and not m.ev("start", agent="slab")
    assert "slab" in m.ev("sandbox_strict")[0]["exclusi"] and "izo" not in m.ev("sandbox_strict")[0]["exclusi"]
    assert not m.ev("sandbox_neacoperit")
    retro = (m.gd / "retro.md").read_text(encoding="utf-8")
    assert "- mod: strict" in retro and "- excluși din lanțuri și din echipă: jude, mediu, metaa, slab, tare\n" in retro


def test_anuntul_se_face_o_singura_data_pe_agent(m):
    pregateste(m, sandbox=True)
    assert m.run() == 0
    m.R.porneste("slab", "slab · unul")
    m.R.porneste("slab", "slab · încă unul")
    assert len(m.ev("sandbox_neacoperit", agent="slab")) == 1


def test_o_valoare_necunoscuta_e_refuzata(m):
    pregateste(m, sandbox="da")
    with pytest.raises(ValueError, match="rulare.sandbox"):
        graf.Rulare(m.gfile)


def test_tabul_de_echipa_poarta_eticheta_sandbox(m):
    import json
    pregateste(m, sandbox=True, echipa=["izo"])
    vazut = []   # registrul în timpul rulării: la final, cu sandbox, taburile de echipă se închid
    m.fals.dupa_prompt = lambda ctx: vazut.append(json.loads((m.skill / "echipe.json").read_text(encoding="utf-8")))
    assert m.run() == 0
    assert [t["label"] for t in m.fals.taburi.values() if t["label"].startswith("izo")] == ["izo · sandbox"]
    assert [e["sandbox"] for e in vazut[0].values() if e["agent"] == "izo"] == [True]
    assert json.loads((m.skill / "echipe.json").read_text(encoding="utf-8")) == {}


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
    # Codex nu mai e în agenti.yaml (30.11.2026, seara); politica pe kind rămâne, deci o probează un codex sintetic
    codex = {"kind": "codex", "args": ["--dangerously-bypass-approvals-and-sandbox", "-m", "gpt-6.2-sol"]}
    m.agenti(agenti={k: v for k, v in cfg["agenti"].items() if k in ("agy", "grok", "claude", "qwen")} | {"codex": codex},
             sandbox=cfg["sandbox"])
    m.scrie([A], sandbox=True)
    R = graf.Rulare(m.gfile, descopera=False)
    # rețeaua închisă explicit: `-c` bate `network_access = true` din ~/.codex/config.toml (revizia externă, 27.11)
    assert R.args_agent("codex") == ["-m", "gpt-6.2-sol", "--sandbox", "workspace-write",
                                     "-c", "sandbox_workspace_write.network_access=false", "-a", "never"]
    assert R.args_agent("agy")[-1] == "--sandbox" and "--dangerously-skip-permissions" in R.args_agent("agy")
    assert R.args_agent("grok") == ["--always-approve", "--sandbox", "workspace"]
    assert "--dangerously-skip-permissions" not in R.args_agent("claude")
    assert R.args_agent("claude")[-2:] == ["--permission-mode", "auto"]
    assert R.args_agent("qwen")[-2:] == ["--sandbox", "true"]
    assert cfg["sandbox"]["codex"]["nivel"] == "os" and cfg["sandbox"]["agy"]["nivel"] == "os"
    assert cfg["sandbox"]["grok"]["nivel"] == "partial" and cfg["sandbox"]["qwen"]["nivel"] == "partial"
    assert cfg["sandbox"]["claude"]["nivel"] == "permisiuni"


def test_strict_tine_si_pentru_agentul_numit_direct_in_nod(m):
    """Găsit la revizie: `slab2` nu e în niciun lanț, deci excluderea făcută o dată, la pornire, nu-l vedea."""
    pregateste(m, sandbox="strict")
    m.scrie([{**A, "agenti": ["slab2"]}], sandbox="strict")
    assert m.run() == 0
    assert not m.ev("start", agent="slab2") and m.ev("aprobat", agent="izo")


def test_in_strict_nodul_fara_niciun_agent_cu_sandbox_esueaza_cu_motivul_in_jurnal(m):
    pregateste(m, sandbox="strict")
    m.agenti(rutare={"mecanic": ["slab", "mediu"]})
    assert m.run() == 2
    assert not m.ev("start")
    assert "sandbox strict" in m.ev("niciun_agent_disponibil")[0]["motiv"]


def test_strict_tine_si_pentru_agentul_care_isi_recapata_cota_in_timpul_rularii(m):
    pregateste(m, sandbox="strict")
    R = graf.Rulare(m.gfile)
    R.sa["slab"] = {"epuizat_pana": "2000-01-01T00:00:00"}  # cota i-a revenit
    assert not R.disponibil("slab") and R.disponibil("izo")
    with pytest.raises(RuntimeError, match="sandbox strict"):
        R.porneste("slab", "slab · x")
    assert not m.fals.taburi


def test_in_pilot_agentul_numit_direct_in_nod_e_si_el_anuntat(m):
    pregateste(m, sandbox=True)
    m.scrie([{**A, "agenti": ["slab2"]}], sandbox=True)
    assert m.run() == 0
    assert [e["agent"] for e in m.ev("sandbox_neacoperit")] == ["slab2"]


def test_fara_optiune_agentul_fara_intrare_e_anuntat_dar_nu_e_exclus(m):
    import yaml
    pregateste(m)
    g = yaml.safe_load(m.gfile.read_text(encoding="utf-8"))
    del g["rulare"]["sandbox"]
    m.gfile.write_text(yaml.safe_dump(g, allow_unicode=True, sort_keys=False), encoding="utf-8")
    R = graf.Rulare(m.gfile)
    assert R.disponibil("slab") and R.fara_sandbox("slab") and not R.fara_sandbox("izo")


def test_tabul_izolat_al_altui_folder_nu_e_refolosit_nici_cu_procesul_incheiat(m, tmp_path):
    """Găsit la revizie: tabul izolat rămâne legat de folderul în care a pornit; în alt folder n-ar putea scrie."""
    import json
    pregateste(m, sandbox=True, echipa=["izo"])
    vechi, _ = m.tab_echipa("izo", dir_=tmp_path / "alt_proiect", pid=999999)
    f = m.skill / "echipe.json"
    reg = json.loads(f.read_text(encoding="utf-8"))
    reg[vechi]["sandbox"] = True
    f.write_text(json.dumps(reg), encoding="utf-8")
    assert m.run() == 0
    assert not m.ev("preluat") and m.ev("start", agent="izo")[0]["tab"] != vechi


def test_analiza_mosteneste_optiunea(m):
    import yaml
    pregateste(m, sandbox="strict", sarcina="Scrie un convertor.")
    g = graf.graf_analiza(m.gfile)
    assert yaml.safe_load(g.read_text(encoding="utf-8"))["rulare"]["sandbox"] == "strict"


def test_cu_sandbox_graf_trebuie_sa_fie_in_folderul_rularii(m, tmp_path):
    pregateste(m, sandbox=True, dir=str(tmp_path / "altundeva"))
    with pytest.raises(ValueError, match="_graf"):
        graf.Rulare(m.gfile)
    pregateste(m, sandbox=False, dir=str(tmp_path / "altundeva"))
    graf.Rulare(m.gfile)  # sandbox oprit: un _graf în afara folderului rulării rămâne permis


def test_unu_nu_tine_loc_de_true(m):
    pregateste(m, sandbox=1)
    with pytest.raises(ValueError, match="rulare.sandbox"):
        graf.Rulare(m.gfile)


def test_auto_trateaza_flagul_sandbox_ca_alias(m, monkeypatch):
    apeluri = []

    def auto_intern(sarcina, dir_=None, fara_aprobare=False, *, sandbox_strict=False, permite_dp=False):
        apeluri.append((sarcina, dir_, fara_aprobare, sandbox_strict, permite_dp))
        return 0

    monkeypatch.setattr(graf, "auto", auto_intern)
    for optiuni in ([], ["--sandbox"], ["--sandbox=strict"]):
        assert m.cli("auto", "Scrie un convertor.", m.dir, "--fara-aprobare", "--permite-date-personale", *optiuni) == 0
    assert apeluri == [("Scrie un convertor.", str(m.dir), True, strict, True) for strict in (False, False, True)]
