"""Etapa 5 din docs/planuri/ORCHESTRARE_ADAPTIVA.md: experimente A/B între strategii, pe aceleași sarcini.

`bench experiment --a lant --b adaptiv` rulează fiecare sarcină cu ambele strategii (ordinea alternează la fiecare
repetare), iar `bench compara --experiment lant adaptiv` promovează B (exit 0) doar dacă B nu regresează pe nicio
sarcină (acceptare, timp) și câștigă măsurabil; altfel exit 1; sub 2 rulări pe strategie și sarcină, exit 2."""
import importlib

import pytest
import yaml

from test_bench import rand, scrie_istoric


@pytest.fixture
def bench(tmp_path, monkeypatch):
    b = importlib.import_module("bench")
    monkeypatch.setattr(b, "ISTORIC", tmp_path / "istoric.jsonl")
    monkeypatch.setenv("HERDR_ENV", "1")
    monkeypatch.setattr(b, "BENCH", tmp_path / "banca")
    d = tmp_path / "banca" / "s"
    d.mkdir(parents=True)
    (d / "accept.py").write_text("")
    (d / "graf.yaml").write_text(yaml.safe_dump({"rulare": {"nume": "s", "dir": "."}, "noduri": [{"id": "x", "tip": "cod"}]}))
    return b


def test_strategia_se_aplica_pe_rulare(bench):
    g = {"rulare": {"nume": "s"}, "noduri": []}
    assert bench.aplica_strategie(g, "adaptiv")["rulare"]["rutare_adaptiva"] is True
    assert bench.aplica_strategie(g, "lant")["rulare"].get("rutare_adaptiva") in (None, False)
    assert "rutare_adaptiva" not in g["rulare"]                                  # originalul nu se atinge
    assert bench.aplica_strategie(g, "zbor") is None


def test_experimentul_alterneaza_ordinea_si_marcheaza_randurile(bench, tmp_path):
    apeluri = []

    def fals(graf, sarcina, baza, strategie=None):
        apeluri.append(strategie)
        return rand("9.9.9", sarcina, strategie=strategie)

    ist = tmp_path / "i.jsonl"
    assert bench.experiment(None, "lant", "adaptiv", istoric=ist, repeta=2, ruleaza_fn=fals) == 0
    assert apeluri == ["lant", "adaptiv", "adaptiv", "lant"]
    assert [r["strategie"] for r in bench.citeste_istoric(ist)] == apeluri
    assert "necunoscut" in str(bench.experiment(None, "lant", "zbor", istoric=ist, ruleaza_fn=fals))


def test_compara_experimentul(bench, tmp_path):
    ist = tmp_path / "i.jsonl"
    A = [rand("9", "s", minute=10.0, strategie="lant") for _ in range(3)]
    mai_rapid = [rand("9", "s", minute=5.0, strategie="adaptiv") for _ in range(3)]
    scrie_istoric(ist, A + mai_rapid)
    assert bench.compara_experiment("lant", "adaptiv", ist) == 0                # același rezultat, jumătate din timp
    scrie_istoric(ist, A + [rand("9", "s", accept=False, minute=5.0, strategie="adaptiv") for _ in range(3)])
    assert bench.compara_experiment("lant", "adaptiv", ist) == 1                # mai rapid, dar pică
    scrie_istoric(ist, A + [rand("9", "s", minute=10.0, strategie="adaptiv") for _ in range(3)])
    assert bench.compara_experiment("lant", "adaptiv", ist) == 1                # la egalitate rămâne A
    scrie_istoric(ist, A[:1] + mai_rapid[:1])
    assert bench.compara_experiment("lant", "adaptiv", ist) == 2                # prea puține rulări


def test_cli(bench, tmp_path):
    ist = tmp_path / "i.jsonl"
    scrie_istoric(ist, [rand("9", "s", minute=10.0, strategie="lant") for _ in range(2)]
                  + [rand("9", "s", minute=4.0, strategie="adaptiv") for _ in range(2)])
    assert bench.main(["compara", "--experiment", "lant", "adaptiv", "--istoric", str(ist)]) == 0
