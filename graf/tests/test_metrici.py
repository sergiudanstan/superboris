"""Etapa 1 din docs/planuri/ORCHESTRARE_ADAPTIVA.md: măsurătoarea, din jurnalele rulărilor.

Pe agent × rol: încercări, rezultate acceptate, rata lor, timpul median al turei, minute-agent pe rezultat acceptat,
verificări picate, erori repetate, predări; pe rulare: intervențiile umane (opriri pentru aprobare)."""
import json

import metrici


def jurnal(d, evenimente):
    f = d / "_graf" / "log" / "evenimente.jsonl"
    f.parent.mkdir(parents=True)
    f.write_text("".join(json.dumps(e) + "\n" for e in evenimente), encoding="utf-8")
    return f


def ev(t, nod, ev, **kw):
    return {"t": f"2026-11-30T10:{t:02d}:00", "nod": nod, "ev": ev, **kw}


def test_numerele_pe_un_jurnal_scris_de_mana(tmp_path):
    jurnal(tmp_path / "r1", [
        ev(0, "a", "tura", agent="haiku", tip="mecanic", sec=60, rez="gata"),
        ev(1, "a", "verificare_picata", iter=1, agent="haiku"),
        ev(2, "a", "tura", agent="haiku", tip="mecanic", sec=120, rez="gata"),
        ev(3, "a", "aprobat", iter=2, agent="haiku"),
        ev(4, "b", "tura", agent="haiku", tip="mecanic", sec=30, rez="tacut"),
        ev(5, "b", "predare", de_la="haiku", motiv="tacut"),
        ev(6, "b", "tura", agent="sonnet", tip="mecanic", sec=90, rez="gata"),
        ev(7, "b", "eroare_repetata", iter=1, agent="sonnet"),
        ev(8, "b~critic0", "tura", agent="opus", tip="critic", sec=40, rez="gata"),
        ev(9, "b", "critic_modificari", critic="opus"),
        ev(10, "_graf", "asteapta_aprobare", meta=False),
    ])
    m = metrici.metrici(metrici.jurnale([tmp_path]))
    h = m["profil"]["haiku|mecanic"]
    assert (h["incercari"], h["acceptate"], h["verificari_picate"], h["predari"]) == (3, 1, 1, 1)
    assert h["rata"] == round(1 / 3, 3) and h["timp_median"] == 60 and h["minute_pe_acceptat"] == 3.5
    s = m["profil"]["sonnet|mecanic"]
    assert (s["incercari"], s["acceptate"], s["erori_repetate"], s["minute_pe_acceptat"]) == (1, 0, 1, None)
    c = m["profil"]["opus|critic"]
    assert (c["incercari"], c["verdicte"], c["modificari"]) == (1, 1, 1)
    assert m["rulari"] == 1 and m["interventii_umane"] == 1


def test_greutatea_scade_cu_varsta(tmp_path):
    """Deriva: o încercare de acum un timp de înjumătățire cântărește pe jumătate."""
    jurnal(tmp_path / "r", [
        {"t": "2026-11-16T10:00:00", "nod": "a", "ev": "tura", "agent": "x", "tip": "cod", "sec": 10, "rez": "gata"},
        {"t": "2026-11-16T10:01:00", "nod": "a", "ev": "aprobat", "agent": "x"},
        {"t": "2026-11-30T10:00:00", "nod": "b", "ev": "tura", "agent": "x", "tip": "cod", "sec": 10, "rez": "gata"},
    ])
    import datetime as dt
    m = metrici.metrici(metrici.jurnale([tmp_path]), acum=dt.datetime(2026, 11, 30, 10), injumatatire_zile=14)
    p = m["profil"]["x|cod"]
    assert p["incercari"] == 2 and p["acceptate"] == 1
    assert p["incercari_p"] == 1.5 and p["acceptate_p"] == 0.5


def test_jurnalele_se_gasesc_la_doua_niveluri_si_cele_stricate_se_sar(tmp_path):
    jurnal(tmp_path / "unu", [ev(0, "a", "tura", agent="x", tip="cod", sec=1, rez="gata")])
    jurnal(tmp_path / "grup" / "doi", [ev(0, "a", "tura", agent="x", tip="cod", sec=1, rez="gata")])
    rau = tmp_path / "trei" / "_graf" / "log"
    rau.mkdir(parents=True)
    (rau / "evenimente.jsonl").write_text("{nu e json\n", encoding="utf-8")
    m = metrici.metrici(metrici.jurnale([tmp_path]))
    assert m["rulari"] == 2 and m["profil"]["x|cod"]["incercari"] == 2   # cel stricat nu e o rulare


def test_aprobatul_dupa_o_tura_a_altui_model_nu_se_atribuie_turei_vechi(tmp_path):
    """Revizia PR #77: tura sărită (alt model) lăsa `aprobat`-ul să cadă pe o tură mai veche a aceluiași nod."""
    jurnal(tmp_path / "r", [
        ev(0, "a", "tura", agent="x", tip="cod", sec=10, model="nou"),
        ev(1, "a", "verificare_picata", agent="x"),
        ev(2, "a", "tura", agent="x", tip="cod", sec=10, model="vechi"),
        ev(3, "a", "aprobat", agent="x"),
    ])
    p = metrici.metrici(metrici.jurnale([tmp_path]), modele={"x": "nou"})["profil"]["x|cod"]
    assert (p["incercari"], p["acceptate"]) == (1, 0)
