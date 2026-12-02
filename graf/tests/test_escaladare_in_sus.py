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
