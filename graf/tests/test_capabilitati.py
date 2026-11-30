"""Încărcarea progresivă (documentul COS „Limbaje și reprezentare cognitivă”, §4 și §10): indexul L1 al capabilităților,
generat din registrul bibliotecii, și măsurarea „Tokens to Understand” pe nivelurile L1–L3. Indexul e o funcție pură a
registrului și se rescrie la fiecare scriere a registrului, deci nu poate rămâne în urmă față de el."""
import json
import subprocess
import sys
import threading
from pathlib import Path

import pytest

import competente
import graf

REPO = Path(__file__).resolve().parents[2]
SKILL = {"versiune": 2, "descriere": "Cinematica unui robot five-bar", "stare": "validat",
         "contract": {"intrari": [], "iesiri": ["fivebar_kin.py"]}, "scheme": {},
         "statistici": {"folosiri": 3, "reusite": 2, "esuate": 1, "minute": 4.0}, "istoric": [{"promovat_de": "x"}]}


@pytest.fixture
def bib(tmp_path, monkeypatch):
    monkeypatch.setenv("SUPERBORIS_BIBLIOTECA", str(tmp_path / "biblioteca"))
    return tmp_path / "biblioteca"


def test_indexul_e_derivat_din_registru_fara_istoric():
    idx = competente.capabilitati({"b-skill": SKILL, "a-skill": {**SKILL, "versiune": 1}})
    assert [e["nume"] for e in idx["skilluri"]] == ["a-skill", "b-skill"]        # ordonat, determinist
    e = idx["skilluri"][1]
    assert e == {"nume": "b-skill", "versiune": 2, "descriere": "Cinematica unui robot five-bar",
                 "contract": {"intrari": [], "iesiri": ["fivebar_kin.py"]}, "srl": 4, "folosiri": 3, "reusite": 2,
                 "manifest": "b-skill/SKILL.md"}
    assert "istoric" not in json.dumps(idx)                                      # L1 e compact: fără proveniență
    assert competente.capabilitati({}) == {**idx, "skilluri": []}


def test_scrierea_registrului_rescrie_indexul(bib):
    competente.scrie_registru({"a-skill": SKILL})
    f = bib / "capabilitati.json"
    assert json.loads(f.read_text(encoding="utf-8")) == competente.capabilitati({"a-skill": SKILL})
    competente.scrie_registru({"a-skill": {**SKILL, "versiune": 3}})            # perturbare: indexul se mișcă
    assert json.loads(f.read_text(encoding="utf-8"))["skilluri"][0]["versiune"] == 3


def test_promovarea_reala_apare_in_index(m, bib):
    m.scrie([{"id": "a", "tip": "mecanic", "brief": "scrie a.txt", "iesiri": ["a.txt"], "verificare": "test -f a.txt"}],
            sarcina="Scrie fișierul a.txt cu un salut")
    assert m.run() == 0
    R = graf.Rulare(m.gfile, resume=True, descopera=False, reia=False)
    competente.promoveaza(competente.extrage(R, "scrie-a"), "Dan", graf)
    idx = json.loads((bib / "capabilitati.json").read_text(encoding="utf-8"))
    assert [(e["nume"], e["versiune"], e["contract"]) for e in idx["skilluri"]] == \
        [("scrie-a", 1, {"intrari": [], "iesiri": ["a.txt"]})]


def test_lizibilitatea_masoara_nivelurile(bib):
    d = bib / "a-skill"
    (d / "exemplu").mkdir(parents=True)
    (d / "SKILL.md").write_text("m" * 400, encoding="utf-8")
    (d / "graf.yaml").write_text("g" * 800, encoding="utf-8")
    (d / "exemplu" / "x.py").write_text("x" * 2800, encoding="utf-8")
    (d / "exemplu" / "img.png").write_bytes(b"\x89PNG\r\n\x1a\n\xff\x00" * 50)    # binarul nu e text de citit
    competente.scrie_registru({"a-skill": SKILL})
    L = competente.lizibilitate()
    (nume, l1, l2, l3), = L["skilluri"]
    assert nume == "a-skill" and l2 == 100 and l3 == 100 + 200 + 700             # tokeni ≈ caractere / 4
    assert 0 < l1 < l2 < l3 and L["index"] > 0
    t = competente.text_lizibilitate(L)
    assert "| a-skill |" in t and "reducere" in t


def test_lizibilitatea_bibliotecii_goale(bib):
    assert "goală" in competente.text_lizibilitate(competente.lizibilitate())


def test_indexul_din_repo_corespunde_registrului():
    """Garda de drift: dacă biblioteca din repo are registru, indexul ei e exact cel generat din el."""
    reg = REPO / "biblioteca" / "biblioteca.json"
    if not reg.exists():
        pytest.skip("biblioteca din repo e goală")
    idx = json.loads((REPO / "biblioteca" / "capabilitati.json").read_text(encoding="utf-8"))
    assert idx == competente.capabilitati(json.loads(reg.read_text(encoding="utf-8")))


def test_comanda_capabilitati_nu_acopera_o_scriere_facuta_sub_zavor(bib):
    """`capabilitati` citește și rescrie registrul. Fără zăvor pe ambele, o notare paralelă se pierde."""
    competente.scrie_registru({"a-skill": {**SKILL, "statistici": {**SKILL["statistici"], "folosiri": 0}}})
    terminat, erori = threading.Event(), []

    def comanda():
        try:
            p = subprocess.run([sys.executable, "-B", str(REPO / "graf" / "scripts" / "graf.py"), "capabilitati"],
                               capture_output=True, text=True, encoding="utf-8")
            if p.returncode != 0:
                erori.append(p.stdout + p.stderr)
        except BaseException as e:
            erori.append(repr(e))
        finally:
            terminat.set()

    with competente._zavor():
        fir = threading.Thread(target=comanda, daemon=True)
        fir.start()
        tinut = not terminat.wait(0.5)
        reg = json.loads((bib / "biblioteca.json").read_text(encoding="utf-8"))
        reg["a-skill"]["statistici"]["folosiri"] = 1
        competente._scrie_json(bib / "biblioteca.json", reg)
        competente._scrie_json(bib / "capabilitati.json", competente.capabilitati(reg))
    assert terminat.wait(5) and fir.join(timeout=1) is None
    assert not erori, erori
    assert tinut, "capabilitati a rescris registrul fără să aștepte zăvorul"
    reg = json.loads((bib / "biblioteca.json").read_text(encoding="utf-8"))
    idx = json.loads((bib / "capabilitati.json").read_text(encoding="utf-8"))
    assert reg["a-skill"]["statistici"]["folosiri"] == 1
    assert idx["skilluri"][0]["folosiri"] == 1


def test_nan_nu_e_o_configuratie_fivebar():
    import importlib.util
    cale = REPO / "biblioteca" / "fivebar-cinematica" / "exemplu" / "fivebar_kin.py"
    spec = importlib.util.spec_from_file_location("fivebar_kin_biblioteca", cale)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    p = mod.Parametri(0.20, 0.25, 0.35)
    with pytest.raises(ValueError):
        mod.directa(float("nan"), 0.3, p)
    with pytest.raises(ValueError):
        mod.singularitati(float("nan"), 0.3, p)


def test_lacatul_bibliotecii_sta_in_afara_git():
    r = subprocess.run(["git", "check-ignore", "-q", "biblioteca/.biblioteca.lock"], cwd=REPO)
    assert r.returncode == 0


def test_comanda_capabilitati(bib):
    competente.scrie_registru({"a-skill": SKILL})
    (bib / "capabilitati.json").unlink()                                        # comanda îl regenerează
    p = subprocess.run([sys.executable, "-B", str(REPO / "graf" / "scripts" / "graf.py"), "capabilitati"],
                       capture_output=True, text=True, encoding="utf-8")
    assert p.returncode == 0, p.stderr
    assert (bib / "capabilitati.json").exists() and "reducere" in p.stdout and "a-skill" in p.stdout
