"""Escaladarea urcă, nu coboară (0.7.5). În rularea five-bar din 02.12.2026, Sonnet era penalizat pe `cod` (6 respingeri
din ultimele 10), așa că penalizarea l-a pus pe Opus primul; după ce Opus a fost respins, lucrul a „urcat” la Sonnet.
Penalizarea poate alege primul agent, dar după o respingere urmează doar agenți de deasupra celui respins pe scara
din `agenti.yaml`; când nu mai e niciunul, lanțul e epuizat, ca la capătul scării."""
import json

from test_feedback_ignorat import nd, scrie


def test_dupa_respingere_nu_coboara_sub_agentul_respins(m):
    # `slab` e primul pe scara mecanic [slab, mediu, tare], dar penalizat: lanțul devine [mediu, tare, slab]
    (m.skill / "stare_agenti.json").write_text(json.dumps({"slab": {"recente": {"mecanic": [0, 0, 0, 1]}}}),
                                               encoding="utf-8")
    m.fals.builderi["a"] = scrie(["nu trece"])
    m.scrie([nd("a", max_iter=4)])
    m.run()
    agenti = [e["agent"] for e in m.ev("start", nod="a")]
    assert agenti == ["mediu", "tare"]  # înainte: ["mediu", "tare", "slab"]
    assert m.stare()["noduri"]["a"]["status"] != "aprobat"


def test_fara_penalizare_scara_ramane_aceeasi(m):
    m.fals.builderi["a"] = scrie(["nu trece", "nu trece", "TRECE"])
    m.scrie([nd("a", max_iter=4)])
    m.run()
    assert [e["agent"] for e in m.ev("start", nod="a")] == ["slab", "mediu", "tare"]
    assert m.stare()["noduri"]["a"]["status"] == "aprobat"


def test_motivul_de_rutare_numeste_agentul_coborat_de_penalizare(m):
    # Rularea path planning din 02.12.2026: Sonnet penalizat pe `cod` (4 din 10 acceptate), Opus a pornit primul, iar
    # jurnalul scria doar „poziția 1 în lanțul cod”, fără să spună că Sonnet fusese coborât și de ce.
    (m.skill / "stare_agenti.json").write_text(json.dumps({"slab": {"recente": {"mecanic": [0, 0, 0, 1]}}}),
                                               encoding="utf-8")
    m.fals.builderi["a"] = scrie(["TRECE"])
    m.scrie([nd("a", max_iter=2)])
    m.run()
    (start,) = m.ev("start", nod="a")
    assert start["agent"] == "mediu"
    assert "slab coborât" in start["rutare"] and "penalizat" in start["rutare"]


def test_fara_penalizare_motivul_nu_numeste_coborari(m):
    m.fals.builderi["a"] = scrie(["TRECE"])
    m.scrie([nd("a", max_iter=2)])
    m.run()
    (start,) = m.ev("start", nod="a")
    assert start["agent"] == "slab" and "coborât" not in start["rutare"]


def test_varful_scarii_respins_reincearca_cat_mai_are_iteratii(m):
    # Rularea path planning din 02.12.2026: Sonnet penalizat, Opus (vârful scării `cod`) a pornit primul; după o
    # singură verificare picată lanțul era „epuizat” și nodul eșua cu 3 iterații nefolosite. Vârful respins nu mai are
    # pe cine să escaladeze, deci își repară lucrarea în aceeași conversație cât mai are iterații.
    (m.skill / "stare_agenti.json").write_text(json.dumps({
        "slab": {"recente": {"mecanic": [0, 0, 0, 1]}}, "mediu": {"recente": {"mecanic": [0, 0, 0, 1]}}}),
        encoding="utf-8")
    m.fals.builderi["a"] = scrie(["nu trece", "TRECE"])
    m.scrie([nd("a", max_iter=4)])
    m.run()
    assert [e["agent"] for e in m.ev("start", nod="a")] == ["tare"]
    assert m.ev("reincercare_varf", nod="a")
    assert m.stare()["noduri"]["a"]["status"] == "aprobat"
