"""Cota comună a agenților de pe același abonament și taburile de echipă ale agenților care nu-și pot goli contextul.
Găsite pe viu (24.11.2026): codex-astra își epuiza cota, runner-ul îi dădea sarcina lui codex (aceeași cotă ChatGPT),
iar un opencode reluat primea sarcina în conversația de acum două zile (682k tokeni, pe credite API)."""
import json
import subprocess
import sys
from pathlib import Path

import yaml

import graf

DESCOPERA = graf.Rulare.descopera   # fixtura `m` îl înlocuiește cu un stub; testul de descoperire îl vrea pe cel real
A = {"id": "a", "tip": "mecanic", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt"}
FARA_RESET = {"kind": "shell", "plata": "test", "cmd": "fals", "familie": "alfa"}


def agent(cota=None):
    return {**FARA_RESET, **({"cota": cota} if cota else {})}


def porniti(m, nume):
    return [e for e in m.ev("start") if e["agent"] == nume]


def test_agentul_cu_aceeasi_cota_nu_e_incercat_dupa_cel_epuizat(m):
    m.agenti(agenti={"slab": agent("abonament"), "slab2": agent("abonament"), "mediu": agent()},
             rutare={"mecanic": ["slab", "slab2", "mediu"]})
    m.fals.epuizati = {"slab"}
    m.scrie([A])
    assert m.run() == 0
    assert not porniti(m, "slab2")                                  # fratele din aceeași cotă nu primește nici măcar un start
    assert m.stare()["noduri"]["a"]["agent_final"] == "mediu"
    sa = json.loads((m.skill / "stare_agenti.json").read_text(encoding="utf-8"))
    assert sa["slab2"]["epuizat_pana"] == sa["slab"]["epuizat_pana"] and sa["slab2"]["mesaj"] == sa["slab"]["mesaj"]
    assert "epuizat_pana" not in sa.get("mediu", {})


def test_agentii_fara_cota_se_incearca_pe_rand(m):
    m.agenti(agenti={"slab": agent(), "slab2": agent(), "mediu": agent()},
             rutare={"mecanic": ["slab", "slab2", "mediu"]})
    m.fals.epuizati = {"slab"}
    m.scrie([A])
    assert m.run() == 0
    assert porniti(m, "slab2") and m.stare()["noduri"]["a"]["agent_final"] == "slab2"


def test_cota_chatgpt_e_pe_cele_patru_intrari_codex_si_numai_pe_ele():
    A_ = yaml.safe_load((Path(__file__).resolve().parent.parent / "agenti.yaml").read_text(encoding="utf-8"))["agenti"]
    cu_cota = {a for a, c in A_.items() if c.get("cota") == "chatgpt"}
    assert cu_cota == {a for a, c in A_.items() if c["kind"] == "codex"} == {"codex-luna", "codex-terra", "codex", "codex-astra"}
    assert {c["cota"] for a, c in A_.items() if c["kind"] == "codex"} == {"chatgpt"}


def test_varianta_descoperita_mosteneste_cota_bazei(m, monkeypatch, tmp_path):
    cache = tmp_path / "acasa" / ".codex" / "models_cache.json"
    cache.parent.mkdir(parents=True)
    cache.write_text(json.dumps({"models": [{"slug": s, "visibility": "list"} for s in ("gpt-a", "gpt-nou")]}), encoding="utf-8")
    m.agenti(agenti={"cx": {"kind": "codex", "plata": "test", "args": ["-m", "gpt-a"], "cota": "chatgpt"}})
    monkeypatch.setattr(graf.Rulare, "descopera", DESCOPERA)
    monkeypatch.setattr(graf, "cale_exe", lambda p: "/nu_exista/agy" if "agy" in str(p) else p)
    m.scrie([A])
    R = graf.Rulare(m.gfile, reia=False)
    assert R.cfg["agenti"]["codex~gpt-nou"]["cota"] == "chatgpt"


def test_tabul_inregistrat_al_agentului_fara_reset_e_inchis_si_inlocuit(m):
    m.agenti(agenti={"slab": FARA_RESET})
    vechi, pane = m.tab_echipa("slab")
    m.scrie([A], echipa=["slab"])
    assert m.run() == 0
    nou = m.R.echipa["slab"]["tab"]
    assert nou != vechi and m.fals.taburi[vechi]["deschis"] is False and m.fals.taburi[nou]["deschis"]
    reg = json.loads((m.skill / "echipe.json").read_text(encoding="utf-8"))
    assert nou in reg and vechi not in reg
    assert m.ev("tab_inlocuit", agent="slab", tab=vechi) and not m.ev("preluat", agent="slab")
    assert not m.fals.panouri[pane].get("primit")                  # conversația veche nu primește nicio sarcină


def test_tabul_lasat_de_o_rulare_incheiata_al_agentului_fara_reset_e_inlocuit(m, tmp_path):
    incheiat = subprocess.Popen([sys.executable, "-c", "pass"])
    incheiat.wait()
    m.agenti(agenti={"slab": FARA_RESET})
    vechi, pane = m.tab_echipa("slab", dir_=tmp_path / "rulare_veche", pid=incheiat.pid)
    m.scrie([A], echipa=["slab"])
    assert m.run() == 0
    nou = m.R.echipa["slab"]["tab"]
    assert nou != vechi and m.fals.taburi[vechi]["deschis"] is False
    reg = json.loads((m.skill / "echipe.json").read_text(encoding="utf-8"))
    assert nou in reg and vechi not in reg
    assert m.ev("tab_inlocuit", agent="slab", tab=vechi) and not m.ev("preluat", agent="slab")
