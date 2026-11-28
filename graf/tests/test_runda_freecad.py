"""Reparațiile din rularea freecad-mcp-securitate (28.11.2026). Fiecare test pică pe codul de dinainte."""
import json

import graf
from test_cota_si_taburi import DESCOPERA

A = {"id": "a", "tip": "cod", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt"}
B = {"id": "b", "tip": "mecanic", "depinde_de": ["a"], "intrari": ["a.txt"], "brief": "Scrie b.txt.",
     "iesiri": ["b.txt"], "verificare": "test -f b.txt"}


# ---------- 1. retro-ul nu cade pe un agent cu `epuizat_pana: null` în stare_agenti.json ----------
def test_retro_trece_peste_epuizat_pana_null(m):
    (m.skill / "stare_agenti.json").write_text(json.dumps({"mediu": {"epuizat_pana": None}}), encoding="utf-8")
    m.scrie([A])
    assert m.run() == 0
    assert (m.gd / "retro.md").exists()


# ---------- 2. modelele descoperite se pot exclude permanent din agenti.yaml ----------
def test_modelul_exclus_nu_intra_in_lanturi(m, monkeypatch, tmp_path):
    cache = tmp_path / "acasa" / ".codex" / "models_cache.json"
    cache.parent.mkdir(parents=True)
    cache.write_text(json.dumps({"models": [{"slug": s, "visibility": "list"}
                                            for s in ("gpt-a", "gpt-oss-120b-medium", "gpt-nou")]}), encoding="utf-8")
    m.agenti(agenti={"cx": {"kind": "codex", "plata": "test", "args": ["-m", "gpt-a"]}},
             descoperire={"exclude": ["gpt-oss"]})
    monkeypatch.setattr(graf.Rulare, "descopera", DESCOPERA)
    m.scrie([A])
    R = graf.Rulare(m.gfile, reia=False)
    assert "codex~gpt-nou" in R.cfg["agenti"]
    assert "codex~gpt-oss-120b-medium" not in R.cfg["agenti"]
    assert all("codex~gpt-oss-120b-medium" not in lant for lant in R.cfg["rutare"].values())
    assert R.descoperite["excluse"] == ["codex~gpt-oss-120b-medium"]


# ---------- 3. un critic care scrie doar GATA, fără verdict, e înlocuit, nu citit ca MODIFICARI ----------
def test_criticul_fara_verdict_e_inlocuit(m):
    m.fals.fara_verdict = {"mediu"}            # primul critic după builderul `slab`
    m.scrie([dict(A, max_iter=1)])             # o singură iterație: un MODIFICARI fals ar da exit 2
    assert m.run() == 0
    assert m.ev("critic_fara_verdict", nod="a", critic="mediu")
    assert m.ev("critic_aprobat", nod="a", critic="tare")
    assert not m.ev("critic_modificari", nod="a")


def test_criticul_fara_verdict_de_doua_ori_ramane_modificari(m):
    m.fals.fara_verdict = {"mediu", "tare", "jude"}
    m.scrie([dict(A, max_iter=1)])
    assert m.run() == 2                        # fără niciun verdict, lucrarea nu trece ca aprobată
    assert len(m.ev("critic_fara_verdict", nod="a")) == 2
    assert m.ev("critic_modificari", nod="a")


# ---------- 4. editarea din graf.yaml câștigă și la un nod adăugat de Meta ----------
C_META = {"id": "c", "tip": "mecanic", "depinde_de": ["a"], "intrari": ["a.txt"], "brief": "Scrie c.txt.",
          "iesiri": ["c.txt"], "verificare": "grep -q META c.txt", "max_iter": 1}


def test_editarea_din_yaml_castiga_la_nodul_adaugat_de_meta(m):
    m.fals.meta = [{"decizie": "adapteaza", "motiv": "test", "actiuni": [{"actiune": "adauga", "noduri": [C_META]}]}]
    m.scrie([A, B], meta="mereu")
    assert m.run() == 2                        # verificarea pusă de Meta nu poate trece
    assert m.R.noduri["c"]["verificare"] == "grep -q META c.txt"
    m.scrie([A, B, dict(C_META, verificare="test -s c.txt")], meta="mereu")   # reparația făcută de mână
    assert m.run("resume") == 0
    assert m.ev("editare_yaml_preluata", nod="c")
    assert m.R.noduri["c"]["verificare"] == "test -s c.txt"


def test_nodul_meta_ramane_cat_timp_lipseste_din_yaml(m):
    m.fals.meta = [{"decizie": "adapteaza", "motiv": "test", "actiuni": [{"actiune": "adauga", "noduri": [C_META]}]}]
    m.scrie([A, B], meta="mereu")
    assert m.run() == 2
    assert m.run("resume") == 2
    assert m.R.noduri["c"]["verificare"] == "grep -q META c.txt"
