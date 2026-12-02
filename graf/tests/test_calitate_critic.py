"""Calitatea criticilor (P1.3): o metrică în `stare_agenti.json` și în retro, nu o poartă. Din v0.2.56, fereastra
ultimelor 10 respingeri coboară în lanț criticul care respinge des fără dovadă (vezi test_competente.py)."""
import json

import graf
from test_critici_paraleli import A2, ruleaza

A1 = {"id": "a", "tip": "cod", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt", "critic": 1}


def calitate(m):
    sa = json.loads((m.skill / "stare_agenti.json").read_text(encoding="utf-8"))
    return {a: v["calitate_critic"] for a, v in sa.items() if "calitate_critic" in v}


def raspunde(m, per_critic):
    """`per_critic(ctx)` întoarce textul criticului sau None (răspuns obișnuit)."""
    de_baza = m.fals._raspuns

    def r(fel, nod, ctx):
        t = per_critic(ctx) if fel == "critic" else None
        return t if t is not None else de_baza(fel, nod, ctx)
    m.fals._raspuns = r


def test_aprobarea_si_respingerea_se_numara_pe_agentul_critic(m):
    raspunde(m, lambda ctx: "MODIFICARI\n- a.txt, linia 1: lipsește newline-ul final\n" if ctx.brief_path.name.endswith(".1.md") else None)
    ruleaza(m, A1)
    c = calitate(m)
    assert (c["mediu"]["respingeri"], c["mediu"]["respingeri_fara_dovada"]) == (1, 0)   # a respins prima iterație, cu dovadă
    # a doua iterație (escaladată la mediu) o aprobă tare: din 0.7.7, slab, builderul respins, nu mai critică
    assert c["tare"]["aprobari"] == 1 and c["tare"].get("aprobari_infirmate", 0) == 0 and "slab" not in c


def test_respingere_fara_dovada_e_numarata_separat(m):
    raspunde(m, lambda ctx: "MODIFICARI\n- nu mi se pare bine, mai gândiți-vă\n" if ctx.brief_path.name.endswith(".1.md") else None)
    ruleaza(m, A1)
    c = calitate(m)["mediu"]
    assert c["respingeri"] == 1 and c["respingeri_fara_dovada"] == 1


def test_aprobarea_infirmata_de_alt_critic_pe_aceeasi_iteratie(m):
    def per(ctx):
        if ctx.brief_path.name.endswith(".1.md") and ".critic1." in ctx.brief_path.name:
            return "MODIFICARI\n- a.txt:2 are o greșeală\n"
    raspunde(m, per)
    m.fals.stare_agent = {"mediu": "working", "tare": "working"}
    ruleaza(m, A2)
    c = calitate(m)
    assert c["mediu"]["aprobari_infirmate"] == 1 and c["mediu"]["aprobari"] >= 1   # corectitudine a aprobat, sistem a respins
    assert c["tare"]["respingeri"] == 1 and c["tare"].get("aprobari_infirmate", 0) == 0


def test_control_aprobari_unanime_nu_sunt_infirmate(m):
    m.fals.stare_agent = {"mediu": "working", "tare": "working"}
    ruleaza(m, A2)
    for c in calitate(m).values():
        assert c.get("aprobari_infirmate", 0) == 0 and c.get("respingeri", 0) == 0 and c["aprobari"] == 1


def test_dovada_in_observatii():
    d = graf.are_dovada
    assert d("MODIFICARI\n- în calc.py linia 12 lipsește validarea", [])
    assert d("MODIFICARI\n- rulează `python3 -m unittest` și pică", [])
    assert d("MODIFICARI\n```\nAssertionError: 3 != 4\n```", [])
    assert d("MODIFICARI\n- rezultatul nu e bun, vezi raport", ["raport"])  # numele unei ieșiri a nodului
    assert d("MODIFICARI\n- src/util/x.js e greșit", [])
    # controale: critică vagă, fără nimic verificabil
    assert not d("MODIFICARI\n- codul nu pare clar și mai trebuie lucrat", ["calc.py"])
    assert not d("MODIFICARI\n- Ex. ar fi mai bine să fie robust, etc. Mulțumesc.", [])


def test_retro_arata_calitatea_criticilor(m):
    raspunde(m, lambda ctx: "MODIFICARI\n- vag\n" if ctx.brief_path.name.endswith(".1.md") else None)
    ruleaza(m, A1)
    text = (m.dir / "_graf" / "retro.md").read_text(encoding="utf-8") if (m.dir / "_graf" / "retro.md").exists() else ""
    assert "Calitatea criticilor" in text and "mediu" in text and "fără dovadă" in text, text
