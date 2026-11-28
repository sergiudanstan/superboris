"""`bench ablatie`: aceleași sarcini cu câte o componentă oprită, apoi raportul pe componentă."""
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
    g = {"rulare": {"nume": "s", "dir": ".", "meta": "la_probleme", "critic_final": True},
         "noduri": [{"id": "x", "tip": "cod", "brief": "b"}, {"id": "y", "tip": "cod", "brief": "b", "depinde_de": ["x"]}]}
    (d / "graf.yaml").write_text(yaml.safe_dump(g))
    return b


def test_aplica_ablatia_pe_optiunile_existente(bench):
    g = {"rulare": {"meta": "la_probleme", "critic_final": True}, "noduri": [{"id": "x"}, {"id": "y", "escaladare": True}]}
    a = bench.aplica_ablatie(g, "formal")
    assert a["rulare"]["formal"] is False and a["rulare"]["meta"] == "la_probleme"
    assert bench.aplica_ablatie(g, "mutanti")["rulare"]["mutanti"] is False
    assert bench.aplica_ablatie(g, "meta")["rulare"]["meta"] == "niciodata"
    assert [n["escaladare"] for n in bench.aplica_ablatie(g, "escaladare")["noduri"]] == [False, False]
    c = bench.aplica_ablatie(g, "critic")
    assert [n["critic"] for n in c["noduri"]] == [0, 0] and c["rulare"]["critic_final"] is False
    assert g["rulare"]["critic_final"] is True and "formal" not in g["rulare"]   # originalul nu se atinge


def test_componenta_necunoscuta_e_refuzata(bench):
    assert bench.aplica_ablatie({"rulare": {}, "noduri": []}, "zbor") is None


def test_ablatie_ruleaza_fiecare_varianta_si_marcheaza_randurile(bench, tmp_path):
    apeluri = []

    def fals(graf, sarcina, baza, ablatie=None):
        apeluri.append(ablatie)
        return {**rand("9.9.9", sarcina), **({"ablatie": ablatie} if ablatie else {})}

    ist = tmp_path / "i.jsonl"
    assert bench.ablatie(None, istoric=ist, repeta=2, ruleaza_fn=fals) == 0
    assert sorted(set(apeluri)) == sorted(bench.COMPONENTE) and len(apeluri) == 2 * len(bench.COMPONENTE)
    import json
    randuri = [json.loads(l) for l in ist.read_text().splitlines()]
    assert {r["ablatie"] for r in randuri} == set(bench.COMPONENTE)


def test_ablatie_cu_o_componenta_data(bench, tmp_path):
    apeluri = []
    ist = tmp_path / "i.jsonl"
    bench.ablatie(None, istoric=ist, componenta="meta", ruleaza_fn=lambda g, s, b, ablatie=None: apeluri.append(ablatie) or rand("9", s, ablatie=ablatie))
    assert apeluri == ["meta"]
    assert "necunoscut" in str(bench.ablatie(None, istoric=ist, componenta="zbor", ruleaza_fn=None))


def test_randurile_de_ablatie_nu_intra_in_compararea_pe_versiuni(bench):
    scrie_istoric(bench.ISTORIC, [rand("1.0.0", "s"), rand("1.0.1", "s"), rand("1.0.1", "s", accept=False, ablatie="meta")])
    assert bench.main(["compara"]) == 0


def test_raportul_pe_componenta_arata_ce_a_schimbat_rezultatul(bench, capsys):
    completa = [rand("1.0.0", "s", accept=True, minute=2.0, iteratii={"x": 1}) for _ in range(3)]
    fara_critic = [rand("1.0.0", "s", accept=a, minute=2.0, iteratii={"x": 1}, ablatie="critic") for a in (0, 0, 1)]
    fara_meta = [rand("1.0.0", "s", accept=True, minute=2.1, iteratii={"x": 1}, ablatie="meta") for _ in range(3)]
    scrie_istoric(bench.ISTORIC, completa + fara_critic + fara_meta)
    assert bench.main(["compara", "--ablatie"]) == 0
    out = capsys.readouterr().out
    linii = {l.split("|")[1].strip(): l for l in out.splitlines() if l.startswith("| ") and "---" not in l}
    assert "scade" in linii["critic"] and "scade" not in linii["meta"], out
    assert "critic" in out.split("Schimbă rezultatul")[1] and "meta" not in out.split("Schimbă rezultatul")[1]


def test_raportul_fara_varianta_completa_sau_fara_ablatii_iese_cu_2(bench, capsys):
    assert bench.main(["compara", "--ablatie"]) == 2
    scrie_istoric(bench.ISTORIC, [rand("1.0.0", "s", ablatie="meta")])
    assert bench.main(["compara", "--ablatie"]) == 2
