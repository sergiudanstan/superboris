"""Grupul A1 (revizia independentă): stări, reluare, aprobare. Firul vechi nu aprobă un nod repornit (#1), reluarea
unui producător invalidează consumatorii (#2), `resume` cu altă verificare reia nodul (#3), aprobarea se consumă doar
după propunerea publicată (#4), un nod șters de Meta nu reapare (#7)."""
import time as timp_real

import pytest
import yaml

import graf

A = {"id": "a", "tip": "mecanic", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt"}
B = {"id": "b", "tip": "mecanic", "depinde_de": ["a"], "brief": "Scrie b.txt din a.txt.", "iesiri": ["b.txt"],
     "intrari": ["a.txt"], "verificare": "test -f b.txt"}
C = {"id": "c", "tip": "mecanic", "brief": "Scrie c.txt.", "iesiri": ["c.txt"], "verificare": "test -f c.txt"}


# ---------- #1: firul vechi nu aprobă un nod deja repornit ----------
def test_1_firul_vechi_nu_aproba_nodul_repornit(m, monkeypatch):
    """Meta reia `a` din tura lui de coordonare; dispecerul îl repornește înainte ca firul vechi să verifice starea.
    Firul vechi nu mai deține execuția: nodul rămâne `ruleaza` cât lucrează noua încercare."""
    m.fals.meta = [{"decizie": "reia", "motiv": "t", "actiuni": [{"actiune": "reia", "nod": "a"}]}]
    vazut, apel, gata_vechi = [], {"n": 0}, []

    def builder_a(ctx):
        apel["n"] += 1
        if apel["n"] == 2:   # noua încercare: starea lui `a` după ce firul vechi și-a încheiat tura
            for _ in range(3000):
                if gata_vechi:
                    break
                timp_real.sleep(0.001)
            timp_real.sleep(0.1)
            vazut.append(m.R.stare["noduri"]["a"]["status"])
        m.fals.construieste(ctx)
    m.fals.builderi["a"] = builder_a
    meta_orig = graf.Rulare.meta

    def meta_lenta(self, declansator, nid, detalii):
        r = meta_orig(self, declansator, nid, detalii)
        if declansator == "nod_aprobat" and nid == "a" and r:
            for _ in range(3000):   # firul vechi întârzie până când dispecerul a repornit nodul
                if self.stare["noduri"]["a"]["status"] == "ruleaza":
                    break
                timp_real.sleep(0.001)
            gata_vechi.append(1)
        return r
    monkeypatch.setattr(graf.Rulare, "meta", meta_lenta)
    m.scrie([A, B], meta="mereu")
    assert m.run() == 0
    assert apel["n"] == 2
    assert vazut == ["ruleaza"]


# ---------- #2: reluarea unui producător invalidează consumatorii ----------
def _a_b_aprobate(m, **rulare):
    m.scrie([A, B], **rulare)
    assert m.run() == 0
    return graf.Rulare(m.gfile, resume=True, descopera=False, reia=False)


def test_2_reia_invalideaza_consumatorii_aprobati(m):
    R = _a_b_aprobate(m)
    assert R.stare["noduri"]["b"]["status"] == "aprobat"
    assert R.aplica_meta([{"actiune": "reia", "nod": "a"}], None) is True
    assert R.stare["noduri"]["a"]["status"] == "asteapta"
    assert R.stare["noduri"]["b"]["status"] == "asteapta"        # consumatorul nu rămâne aprobat pe contractul vechi
    assert m.ev("consumator_invalidat", nod="b")


def test_2_reia_amana_cat_timp_un_consumator_lucreaza(m):
    R = _a_b_aprobate(m)
    R.stare["noduri"]["b"]["status"] = "ruleaza"
    with pytest.raises(ValueError):
        R.aplica_meta([{"actiune": "reia", "nod": "a"}], None)
    assert R.stare["noduri"]["a"]["status"] == "aprobat"          # nimic nu s-a schimbat


def test_2_resume_dupa_reluare_reface_consumatorul(m):
    m.scrie([A, B, dict(C, depinde_de=["b"], intrari=["b.txt"])])
    assert m.run() == 0
    assert m.R.aplica_meta([{"actiune": "reia", "nod": "a"}], None) is True
    assert m.R.stare["noduri"]["c"]["status"] == "asteapta"
    m.R.salveaza()
    assert m.run("resume") == 0
    for nid in ("a", "b", "c"):
        assert m.stare()["noduri"][nid]["status"] == "aprobat"
        assert len(m.ev("aprobat", nod=nid)) == 2
