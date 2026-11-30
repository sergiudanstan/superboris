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
