"""Experimentul MVP din COS §9 (`graf.py bench cos`): aceeași sarcină prin `auto`, în trei brațe — fără memorie, doar cu
skill-urile validate, cu toată memoria —, cu memoria luată dintr-un folder separat de evaluare."""
import importlib
import json
import os

import competente
import graf


def test_bench_cos_ruleaza_cele_trei_brate(tmp_path, monkeypatch):
    bench = importlib.import_module("bench")
    vazute = []

    def auto_fals(sarcina, dir_, fara_aprobare=False, memorie=True, critic_plan=2, **kw):
        vazute.append({"memorie": memorie, "critic_plan": critic_plan, "fara_aprobare": fara_aprobare, "spec": "Specificația" in sarcina,
                       "rulari": os.environ.get("SUPERBORIS_RULARI"), "bib": os.environ.get("SUPERBORIS_BIBLIOTECA")})
        return 0

    monkeypatch.setattr(graf, "auto", auto_fals)
    monkeypatch.setattr(bench, "poarta", lambda s, d: (True, ""))
    monkeypatch.setenv("SUPERBORIS_RULARI", "/inainte")
    ist = tmp_path / "istoric.jsonl"
    rc = bench.main(["cos", "--sarcina", "tva_py", "--dir", str(tmp_path / "ev"), "--memorie", str(tmp_path / "mem"),
                     "--istoric", str(ist)], graf)
    assert rc == 0
    randuri = [json.loads(l) for l in ist.read_text(encoding="utf-8").splitlines()]
    assert [r["brat"] for r in randuri] == ["fara_memorie", "biblioteca", "cos"] and all(r["accept"] for r in randuri)
    assert [v["memorie"] for v in vazute] == [False, "biblioteca", True]
    assert all(v["fara_aprobare"] and v["spec"] for v in vazute)
    assert all(v["rulari"] == str(tmp_path / "mem" / "rulari") and v["bib"] == str(tmp_path / "mem" / "biblioteca")
               for v in vazute)                                          # memoria experimentului, nu ~/Downloads
    assert os.environ["SUPERBORIS_RULARI"] == "/inainte"                 # mediul se reface după rulare


def test_plannerul_primeste_memoria_dupa_brat(tmp_path, monkeypatch):
    monkeypatch.setattr(competente, "context_competente", lambda s, g=None, **k: "\n## Metamemorie: ce știe\n- x\n")
    monkeypatch.setattr(competente, "potrivite", lambda s, k=3: [(0.5, "scrie-a", {"versiune": 1, "descriere": "d"})])
    cos, bib, gol = (graf.brief_planner("Scrie a.txt", m) for m in (True, "biblioteca", False))
    assert "Metamemorie" in cos and "Competențe validate" not in cos
    assert "Competențe validate" in bib and "scrie-a" in bib and "Metamemorie" not in bib
    assert "Metamemorie" not in gol and "Competențe" not in gol and "Scrie a.txt" in gol


def test_auto_fara_memorie_nu_scrie_nici_memoria(tmp_path, monkeypatch):
    scrise = {}

    class RFals:
        SECRET = graf.Rulare.SECRET

        def __init__(self, gfile, *a, **k):
            import yaml
            scrise.update(yaml.safe_load(open(gfile, encoding="utf-8")))
            self.stare = {}

        def run(self):
            return 0

    monkeypatch.setattr(graf, "Rulare", RFals)
    graf.auto("Scrie a.txt", str(tmp_path / "a"), fara_aprobare=True, memorie=False)
    assert scrise["rulare"]["memorie"] is False
    graf.auto("Scrie a.txt", str(tmp_path / "b"), fara_aprobare=True)  # control: implicit, memoria rămâne pornită
    assert "memorie" not in scrise["rulare"]


def test_bench_cos_trimite_criticii_planului(tmp_path, monkeypatch):
    bench = importlib.import_module("bench")
    vazute = []
    monkeypatch.setattr(graf, "auto", lambda s, d, critic_plan=2, **kw: vazute.append(critic_plan) or 0)
    monkeypatch.setattr(bench, "poarta", lambda s, d: (True, ""))
    ist = tmp_path / "i.jsonl"
    bench.main(["cos", "--sarcina", "tva_py", "--dir", str(tmp_path), "--critic-plan", "1", "--istoric", str(ist)], graf)
    assert vazute == [1, 1, 1] and all(json.loads(l)["critic_plan"] == 1 for l in ist.read_text().splitlines())
    vazute.clear()
    bench.main(["cos", "--sarcina", "tva_py", "--dir", str(tmp_path), "--istoric", str(ist)], graf)
    assert vazute == [2, 2, 2]                                           # implicit: protocolul COS, doi critici
