"""Bugetul de rulare (P1.4): `max_apeluri` și `max_minute_agent` din `rulare:`, opt-in. La 80% evenimentul `buget_80` și,
cu `meta: mereu`, trecerea pe `la_probleme`; la 100% nodurile care n-au pornit devin `blocat` cu cauza `buget`, cele în
lucru se termină, evenimentul e `buget_epuizat`, ieșirea 2. Retro-ul arată mereu apelurile, minutele de agent și
eficiența (aprobate pe agent-oră, risipa pe iterații respinse)."""
import re

import pytest

import graf


def nd(i, **kw):
    return {"id": i, "tip": "mecanic", "brief": f"Lucrează la {i}.", "iesiri": [f"{i}.txt"],
            "verificare": f"head -n 1 {i}.txt | grep -qx TRECE", "critic": 0, **kw}


def lant(k):
    nume = "abcdefgh"[:k]
    return [nd(n, **({"depinde_de": [nume[j - 1]]} if j else {})) for j, n in enumerate(nume)]


def trece(ctx):
    (ctx.dir / f"{ctx.nod}.txt").write_text("TRECE\n", encoding="utf-8")


@pytest.fixture(autouse=True)
def constructori(m):
    for nume in "abcdefgh":
        m.fals.builderi[nume] = trece


@pytest.fixture
def minute(m, monkeypatch):
    """Ceasul de agent virtual: fiecare tură durează `m.min_tura` minute."""
    m.min_tura = 10
    monkeypatch.setattr(graf, "ceas_real", m.ceas.time)
    m.fals.dupa_prompt = lambda ctx: m.ceas.sleep(60 * m.min_tura)
    return m


def test_fara_buget_nimic_nu_se_schimba(m):
    m.scrie(lant(5))
    assert m.run() == 0
    assert m.ev("buget_80") == [] and m.ev("buget_epuizat") == []
    assert all(s["status"] == "aprobat" and "cauza" not in s for s in m.stare()["noduri"].values())
    assert m.R.max_apeluri is None and m.R.max_minute_agent is None


@pytest.mark.parametrize("cheie,val", [("max_apeluri", "x"), ("max_apeluri", 0), ("max_apeluri", -3),
                                        ("max_apeluri", True), ("max_apeluri", 2.5), ("max_minute_agent", "x"),
                                        ("max_minute_agent", 0), ("max_minute_agent", -1), ("max_minute_agent", False)])
def test_validare_optiuni(m, cheie, val):
    m.scrie(lant(1), **{cheie: val})
    with pytest.raises(ValueError, match=cheie):
        graf.Rulare(m.gfile)


def test_max_apeluri_blocheaza_ce_n_a_pornit(m):
    m.scrie(lant(6), max_apeluri=5)
    assert m.run() == 2
    st = m.stare()["noduri"]
    assert [st[i]["status"] for i in "abcde"] == ["aprobat"] * 5
    assert st["f"]["status"] == "blocat" and st["f"]["cauza"] == "buget"
    e80, e100 = m.ev("buget_80"), m.ev("buget_epuizat")
    assert len(e80) == 1 and len(e100) == 1
    assert e80[0]["tip"] == "apeluri" and e80[0]["folosit"] == 4 and e80[0]["limita"] == 5
    assert e100[0]["tip"] == "apeluri" and e100[0]["folosit"] == 5
    assert m.ev("start", nod="f") == []


def test_nodul_in_lucru_se_termina_dupa_epuizare(m):
    # un singur nod cu critic: builder + critic = 2 apeluri, peste limita de 1; nodul se termină, nimic nu îl taie
    m.scrie([nd("a", critic=1), nd("b", depinde_de=["a"])], max_apeluri=1)
    assert m.run() == 2
    st = m.stare()["noduri"]
    assert st["a"]["status"] == "aprobat"
    assert st["b"]["status"] == "blocat" and st["b"]["cauza"] == "buget"
    assert len(m.ev("buget_epuizat")) == 1


def test_meta_mereu_trece_pe_la_probleme_la_80(m):
    m.scrie(lant(6), max_apeluri=8, meta="mereu")
    assert m.run() == 2
    e80 = m.ev("buget_80")
    assert len(e80) == 1 and e80[0]["meta_la_probleme"] is True
    assert m.R.mod_meta == "la_probleme"
    jurnal = (m.gd / "log" / "evenimente.jsonl").read_text(encoding="utf-8").splitlines()
    k80 = next(k for k, l in enumerate(jurnal) if '"ev": "buget_80"' in l)
    assert not any('"ev": "meta_start"' in l for l in jurnal[k80:])
    assert any('"ev": "meta_start"' in l for l in jurnal[:k80])  # până atunci Meta a lucrat


def test_buget_minute(minute):
    m = minute
    m.scrie(lant(5), max_minute_agent=25)
    assert m.run() == 2
    st = m.stare()["noduri"]
    assert [st[i]["status"] for i in "abc"] == ["aprobat"] * 3
    assert st["d"]["status"] == "blocat" and st["d"]["cauza"] == "buget"
    e80, e100 = m.ev("buget_80"), m.ev("buget_epuizat")
    assert e80[0]["tip"] == "minute" and e80[0]["folosit"] == pytest.approx(20, abs=1) and e80[0]["limita"] == 25
    assert e100[0]["tip"] == "minute" and e100[0]["folosit"] == pytest.approx(30, abs=1)
    assert st["e"]["status"] == "blocat" and st["e"]["cauza"] == "blocat_amonte"


def test_retro_arata_mereu_totaluri_si_eficienta(minute):
    m = minute
    # a: prima încercare pică (10 min risipite), a doua trece; b trece din prima -> 30 min, 3 apeluri, 2 aprobate
    def a(ctx):
        (ctx.dir / "a.txt").write_text("TRECE\n" if ctx.nr == 2 else "pica\n", encoding="utf-8")
    m.fals.builderi["a"] = a
    m.scrie(lant(2))
    assert m.run() == 0
    retro = (m.gd / "retro.md").read_text(encoding="utf-8")
    assert "## Buget și eficiență" in retro
    assert "Apeluri către agenți: 3" in retro
    min_ = float(re.search(r"Minute de agent: ([\d.]+)", retro)[1])
    ora = float(re.search(r"Noduri aprobate pe agent-oră: ([\d.]+)", retro)[1])
    risipa = int(re.search(r"Risipă \(iterații respinse\): (\d+)%", retro)[1])
    assert 30 <= min_ < 33 and ora == pytest.approx(2 / (min_ / 60), abs=0.1)
    assert 32 <= risipa <= 34   # o tură de trei, pe iterația respinsă
    assert "fără buget setat" in retro


def test_retro_cu_buget_arata_limitele(m):
    m.scrie(lant(3), max_apeluri=2)
    m.run()
    retro = (m.gd / "retro.md").read_text(encoding="utf-8")
    assert "max_apeluri 2" in retro and "buget_epuizat" in retro


def test_plan_implicit_avala_fara_meta_de_rutina(m):
    import yaml

    m.scrie(lant(2))
    plan = yaml.safe_load(m.gfile.read_text())
    del plan["rulare"]["meta"]
    m.gfile.write_text(yaml.safe_dump(plan))
    assert m.run() == 0
    assert m.R.mod_meta == "la_probleme"
    assert m.stare()["noduri"]["b"]["status"] == "aprobat"
    assert not m.ev("meta_start")


def test_predare_fara_pauza_dispecerului(m, monkeypatch):
    import threading

    from unittest.mock import Mock

    semnale = []

    class Semnal(threading.Event):
        def wait(self, timeout=None):
            primit = super().wait(timeout)
            semnale.append(primit)
            return primit

    # Instrumentăm doar evenimentul dispecerului, separat de evenimentele interne ale Thread.
    fire = Mock(wraps=threading)
    fire.Event = Semnal
    monkeypatch.setattr(graf, "threading", fire)
    m.scrie(lant(4))
    assert m.run() == 0
    assert len(m.ev("aprobat")) == 4
    assert semnale and all(semnale)
