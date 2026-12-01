"""Fiecare sarcină pornește curat: nicio conversație, niciun tab și niciun plan rămas de la alta.

Găsite de revizia independentă Codex (30.11.2026) și, la predare, văzut pe viu: criticul Claude blocat la un
dialog a fost deblocat după predare și a scris un verdict în paralel cu Codex, care primise aceeași critică."""
import os

import graf

A = {"id": "a", "tip": "mecanic", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt", "critic": 0}
B = {"id": "b", "tip": "mecanic", "depinde_de": ["a"], "brief": "Scrie b.txt.", "iesiri": ["b.txt"],
     "verificare": "test -f b.txt", "critic": 0}
CU_RESET = {"kind": "shell", "plata": "test", "cmd": "fals", "familie": "alfa", "reset": "/clear"}


def test_clear_nu_pleaca_in_timpul_unei_ture(m):
    """Revizia Codex #11: dacă agentul încă lucrează după așteptare, `/clear` (la codex `/new`, refuzat în tură)
    nu se trimite; tabul se închide, iar sarcina următoare se naște într-un tab nou."""
    m.agenti(agenti={"slab": CU_RESET})
    m.scrie([A], echipa=["slab"])
    R = graf.Rulare(m.gfile)
    R.formeaza_echipa()
    e = R.echipa["slab"]
    e["ultimul"] = "vechi"                       # tabul a mai avut o sarcină
    m.fals.stare_agent["slab"] = "working"       # și tura ei nu s-a oprit
    assert R.ia_tab_echipa("slab", "a") is None
    assert ("slab", "/clear") not in m.fals.comenzi
    assert not m.fals.taburi[e["tab"]]["deschis"]


def test_agentul_tacut_nu_ramane_in_echipa_dupa_predare(m):
    """Revizia Codex #10: după tăcere, blocare sau timeout, tura nu e oprită. Un tab de echipă marcat liber ar
    putea primi altă sarcină, iar agentul vechi ar putea scrie târziu în aceeași lucrare. Tabul se închide."""
    m.agenti(agenti={"slab": CU_RESET}, rutare={"mecanic": ["slab", "mediu"]})
    m.fals.tacuti = {"slab"}
    m.scrie([A], echipa=["slab"])
    assert m.run() == 0
    assert m.ev("predare", de_la="slab", motiv="tacut")
    assert m.ev("tab_inchis", agent="slab", motiv="tacut")
    assert "slab" not in m.R.echipa


def test_tabul_altei_rulari_vii_din_acelasi_folder_nu_e_luat(m):
    """Revizia Codex #9: o rulare vie din același folder își păstrează tabul de echipă."""
    m.agenti(agenti={"slab": CU_RESET})
    tab_altei, pane = m.tab_echipa("slab", pid=os.getppid())     # același folder, alt proces, viu
    m.scrie([A], echipa=["slab"])
    assert m.run() == 0
    assert m.R.echipa["slab"]["tab"] != tab_altei and not m.ev("preluat")
    assert not m.fals.panouri[pane].get("primit") and m.fals.comenzi == []


def test_run_nou_nu_mosteneste_fragmentul_vechi(m):
    """Revizia Codex #5: un `run` nou în același folder nu poate folosi `graf_nou/<nod>.yaml` al rulării de
    dinainte; fragmentul vechi trece în `graf_nou/vechi/`, nu se șterge."""
    vechi = m.gd / "graf_nou" / "plan.yaml"
    vechi.parent.mkdir(parents=True, exist_ok=True)
    vechi.write_text("noduri: []\n", encoding="utf-8")
    m.scrie([A])
    graf.Rulare(m.gfile)
    assert not vechi.exists()
    assert list((m.gd / "graf_nou" / "vechi").rglob("plan.yaml"))


def test_resume_pastreaza_fragmentul(m):
    f = m.gd / "graf_nou" / "plan.yaml"
    m.scrie([A])
    graf.Rulare(m.gfile)
    f.write_text("noduri: []\n", encoding="utf-8")
    graf.Rulare(m.gfile, resume=True)
    assert f.exists()


def test_codex_nu_mai_e_in_agenti_yaml():
    """Utilizatorul nu mai are Codex (30.11.2026, seara: „codex nu mai am, șterge-l”). Fără niciun agent de tip
    codex, nici descoperirea din ~/.codex/models_cache.json nu mai adaugă modele (cere un agent de bază)."""
    import yaml
    from conftest import GRAF
    cfg = yaml.safe_load((GRAF / "agenti.yaml").read_text(encoding="utf-8"))
    assert not [a for a, c in cfg["agenti"].items() if c["kind"] == "codex"]
    assert not [(t, a) for t, l in cfg["rutare"].items() for a in l if a.startswith("codex")]
    assert not [a for l in (cfg.get("preluare") or {}).values() for a in l if a.startswith("codex")]


def test_rularea_cu_sandbox_isi_inchide_taburile_de_echipa_la_final(m):
    """Văzut pe viu (30.11.2026): un tab de echipă izolat e legat de folderul lui, deci nicio rulare din alt folder
    nu-l mai poate lua. Lăsat deschis după final, rămâne orfan în herdr; cu sandbox implicit, la fiecare rulare."""
    m.agenti(agenti={"slab": CU_RESET})
    m.scrie([A, B], echipa=["slab"], sandbox=True)
    assert m.run() == 0
    assert m.ev("echipa_inchisa", agent="slab")
    assert not any(t["deschis"] for t in m.fals.taburi.values())
    assert not m.R.echipa


def test_fara_sandbox_tabul_de_echipa_ramane_pentru_rularea_urmatoare(m):
    m.agenti(agenti={"slab": CU_RESET})
    m.scrie([A], echipa=["slab"])
    assert m.run() == 0
    assert m.R.echipa["slab"] and m.fals.taburi[m.R.echipa["slab"]["tab"]]["deschis"]


def test_sandbox_implicit_cu_graf_in_afara_folderului_spune_cum_se_repara(m, tmp_path):
    """Revizia independentă (30.11.2026): un graf.yaml vechi, fără cheia `sandbox`, cu `_graf` în afara lui `dir`,
    pica la 0.3.0 cu un mesaj care nu spunea că vina e implicitul nou."""
    import pytest, yaml
    alt = tmp_path / "proiect"
    alt.mkdir()
    m.scrie([A])
    g = yaml.safe_load(m.gfile.read_text(encoding="utf-8"))
    g["rulare"].pop("sandbox")
    g["rulare"]["dir"] = str(alt)
    m.gfile.write_text(yaml.safe_dump(g, allow_unicode=True), encoding="utf-8")
    with pytest.raises(ValueError, match="sandbox: false"):
        graf.Rulare(m.gfile)


def test_memorie_goala_inseamna_proiect():
    """Revizia independentă (30.11.2026): `memorie:` fără valoare (None în YAML) ridica ValueError."""
    import competente
    assert competente.scope_memorie(None) == "proiect"
