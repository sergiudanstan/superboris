"""Etapa 5 din docs/planuri/ORCHESTRARE_ADAPTIVA.md: experimente A/B între strategii, pe aceleași sarcini.

`bench experiment --a lant --b adaptiv` rulează fiecare sarcină cu ambele strategii (ordinea alternează la fiecare
repetare), iar `bench compara --experiment lant adaptiv` promovează B (exit 0) doar dacă B nu regresează pe nicio
sarcină (acceptare, timp) și câștigă măsurabil; altfel exit 1; sub 2 rulări pe strategie și sarcină, exit 2."""
import importlib
import json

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
    scrie_istoric(ist, [rand("9", "s", minute=10.0, strategie="lant") for _ in range(3)]
                  + [rand("9", "s", minute=4.0, strategie="adaptiv") for _ in range(3)])
    assert bench.main(["compara", "--experiment", "lant", "adaptiv", "--istoric", str(ist)]) == 0


def test_castigul_doar_de_timp_cere_trei_rulari_si_intervale_separate(bench, tmp_path):
    """Experimentul real din 01.12.2026: 2 rulări pe strategie, una `lant` întârziată de auditor (agenți fără cotă).
    Pe 2 rulări, timpul nu dovedește nimic: câștigul doar de timp cere n ≥ 3 pe ambele părți și intervale
    interquartile care nu se suprapun (oglinda regulii de regresie)."""
    ist = tmp_path / "i.jsonl"
    scrie_istoric(ist, [rand("9", "s", minute=m, strategie="lant") for m in (10.9, 2.5)]
                  + [rand("9", "s", minute=m, strategie="adaptiv") for m in (1.4, 1.5)])
    assert bench.compara_experiment("lant", "adaptiv", ist) == 1
    scrie_istoric(ist, [rand("9", "s", minute=m, strategie="lant") for m in (2.0, 2.5, 9.0)]
                  + [rand("9", "s", minute=m, strategie="adaptiv") for m in (1.0, 1.5, 3.0)])
    assert bench.compara_experiment("lant", "adaptiv", ist) == 1                # intervalele se suprapun


def test_experimentul_ingheata_profilul_la_pornire(bench, tmp_path, monkeypatch):
    """Revizia PR #77: fără îngheț, `adaptiv` învăța din rulările aceluiași experiment (A și B nu erau independente).
    Profilul se calculează o dată, la pornire, și ajunge la rulări prin SUPERBORIS_PROFIL."""
    import json, os
    monkeypatch.setenv("SUPERBORIS_RULARI", str(tmp_path / "nicio_rulare"))
    vazute = []

    def fals(graf, sarcina, baza, strategie=None):
        vazute.append(os.environ.get("SUPERBORIS_PROFIL"))
        return rand("9", sarcina, strategie=strategie)

    assert bench.experiment(None, "lant", "adaptiv", istoric=tmp_path / "i.jsonl", dir_=tmp_path / "exp", ruleaza_fn=fals) == 0
    assert len(set(vazute)) == 1 and vazute[0] and "profil" in json.loads(open(vazute[0]).read())
    assert "SUPERBORIS_PROFIL" not in os.environ


def test_randurile_experimentului_nu_intra_in_compararea_pe_versiuni(bench):
    """Revizia PR #77: rândurile `bench experiment` (jumătate cu `rutare_adaptiva`) intrau în poarta pe versiuni și în
    baza raportului de ablație."""
    scrie_istoric(bench.ISTORIC, [rand("1.0.0", "s"), rand("1.0.1", "s", accept=False, strategie="adaptiv")])
    assert bench.main(["compara"]) == 2                     # 1.0.1 are doar rânduri de experiment: nimic de comparat
    scrie_istoric(bench.ISTORIC, [rand("1.0.0", "s", accept=False, strategie="lant"), rand("1.0.0", "s", ablatie="meta")])
    assert bench.main(["compara", "--ablatie"]) == 2        # baza completă nu vine din experiment


def test_profilul_inghetat_sare_turele_altui_model(bench, tmp_path, monkeypatch):
    """Revizia PR #77: profilul înghețat de experiment se calcula fără filtrul de model din `ordine_adaptiva`."""
    import metrici
    primit = {}
    real = metrici.metrici
    monkeypatch.setattr(metrici, "metrici", lambda ev, **kw: primit.update(kw) or real(ev, **kw))
    stub = type("G", (), {"modele_agenti": staticmethod(lambda: {"slab": "m2"})})
    fals = lambda g, s, b, strategie=None: rand("9", s, strategie=strategie)  # noqa: E731
    assert bench.experiment(stub, "lant", "adaptiv", istoric=tmp_path / "i.jsonl", dir_=tmp_path / "e", ruleaza_fn=fals) == 0
    assert primit.get("modele") == {"slab": "m2"}


def test_competente_care_nu_sunt_siruri_nu_opresc_metricile(tmp_path):
    """Revizia PR #77: un rând `tura` cu `competente: [{...}]` oprea `metrici` (TypeError) pentru toate rulările."""
    import metrici
    f = tmp_path / "r" / "_graf" / "log" / "evenimente.jsonl"
    f.parent.mkdir(parents=True)
    f.write_text("".join(json.dumps(e) + "\n" for e in [
        {"t": "2026-11-30T10:00:00", "nod": "a", "ev": "tura", "agent": "x", "tip": "cod", "sec": 5,
         "competente": [{"a": 1}, "bun", 3]},
        {"t": "2026-11-30T10:01:00", "nod": "a", "ev": "aprobat", "agent": "x"}]), encoding="utf-8")
    p = metrici.metrici(metrici.jurnale([tmp_path]))["profil"]
    assert p["x|@bun"]["acceptate"] == 1 and not any("{" in k or k.endswith("@3") for k in p)


def test_experimentul_compara_doar_aceeasi_versiune(bench, tmp_path):
    """Revizia PR #77: rândurile unei strategii din altă versiune a codului intrau în același A/B."""
    ist = tmp_path / "i.jsonl"
    vechi = [rand("1.0.0", "s", accept=False, strategie="lant") for _ in range(4)]
    nou = [rand("1.0.1", "s", strategie=st) for st in ("lant", "lant", "adaptiv", "adaptiv")]
    scrie_istoric(ist, vechi + nou)
    assert bench.compara_experiment("lant", "adaptiv", ist) == 1          # pe 1.0.1: egalitate, rămâne A


def test_strategia_rapida_opreste_straturile_scumpe(bench):
    g = {"rulare": {"nume": "x"}, "noduri": [{"id": "a"}]}
    r = bench.aplica_strategie(g, "rapid")["rulare"]
    assert (r["revizie_plan"], r["critic_final"], r["formal"], r["mutanti"], r["meta"]) == (
        False, False, False, False, "la_probleme")


def test_strategia_orch_schimba_doar_transportul(bench):
    """Pasul 6 al transportului orch (03.12.2026): `bench experiment --a lant --b orch` compară cele două transporturi
    pe aceleași sarcini; strategia nu atinge nimic altceva din rulare."""
    g = {"rulare": {"nume": "x"}, "noduri": [{"id": "a"}]}
    assert bench.aplica_strategie(g, "orch")["rulare"] == {"nume": "x", "transport": "orch"}
