"""Grupul A1 (revizia independentă): stări, reluare, aprobare. Firul vechi nu aprobă un nod repornit (#1), reluarea
unui producător invalidează consumatorii (#2), `resume` cu altă verificare reia nodul (#3), aprobarea se consumă doar
după propunerea publicată (#4), un nod șters de Meta nu reapare (#7)."""
import json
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


# ---------- #3: aprobarea este legată de definiția efectivă ----------
@pytest.mark.parametrize("veche", [False, True], ids=["cu-amprenta", "fara-amprenta"])
def test_3_resume_reverifica_nodul_cu_poarta_editata(m, veche):
    def gol(ctx):
        (ctx.dir / "a.txt").touch()

    m.fals.builderi["a"] = gol
    m.scrie([dict(A, max_iter=1), B])
    assert m.cli("run", m.gfile) == 0
    if veche:
        st = m.stare()
        for nod in st["noduri"].values():
            nod.pop("definitie_aprobata", None)
        (m.gd / "stare.json").write_text(json.dumps(st), encoding="utf-8")
    m.scrie([dict(A, max_iter=1, verificare="test -s a.txt"), B])
    assert m.cli("resume", m.gfile) == 2
    st = m.stare()["noduri"]
    assert st["a"]["status"] == "esuat"
    assert st["b"]["status"] == "blocat"
    assert m.ev("poarta", nod="a")[-1]["ok"] is False


def test_3_auditul_refuza_aprobarea_unei_alte_definitii(m):
    m.scrie([A])
    assert m.cli("run", m.gfile) == 0
    m.scrie([dict(A, verificare="test -s a.txt")])
    assert m.cli("audit", m.gfile) == 1


# ---------- #4: resume consumă doar propunerea publicată ----------
def test_4_resume_dupa_scriere_esuata_publica_inainte_sa_aprobe(m, monkeypatch):
    m.scrie([A], aprobare=True, revizie_plan=True)
    propunere = m.gd / "graf_propus.md"
    scrie = type(propunere).write_text

    def esueaza(f, *args, **kwargs):
        if f.name.startswith(propunere.name):
            raise OSError("scriere eșuată")
        return scrie(f, *args, **kwargs)

    with monkeypatch.context() as temporar:
        temporar.setattr(type(propunere), "write_text", esueaza)
        with pytest.raises(OSError, match="scriere eșuată"):
            m.cli("run", m.gfile)
    assert not propunere.exists()
    assert m.cli("resume", m.gfile) == 3
    assert propunere.is_file()
    assert not m.ev("aprobare_umana")
    assert m.cli("resume", m.gfile) == 0


@pytest.mark.parametrize("schimbare", ["plan", "fisier", "actiuni"])
def test_4_resume_republica_propunerea_schimbata(m, schimbare):
    if schimbare == "plan":
        m.scrie([A], aprobare=True, revizie_plan=True)
        assert m.cli("run", m.gfile) == 3
        m.scrie([dict(A, brief="Scrie un rezultat mai detaliat.")], aprobare=True, revizie_plan=True)
    else:
        m.fals.meta = [{"decizie": "adapteaza", "motiv": "mai trebuie c",
                        "actiuni": [{"actiune": "adauga", "noduri": [C]}]}]
        m.scrie([A, B], aprobare=False, aprobare_meta=True, meta="mereu")
        assert m.cli("run", m.gfile) == 3
        if schimbare == "fisier":
            (m.gd / "graf_propus.md").write_text("trunchiat", encoding="utf-8")
        else:
            st = m.stare()
            st["meta_in_asteptare"]["actiuni"][0]["noduri"][0]["brief"] = "Scrie un rezultat mai detaliat."
            (m.gd / "stare.json").write_text(json.dumps(st), encoding="utf-8")
    assert m.cli("resume", m.gfile) == 3
    assert not m.ev("aprobare_umana") and not m.ev("meta_aprobata_de_utilizator")
    assert m.cli("resume", m.gfile) == 0


# ---------- #7: ștergerea autorizată rămâne în vigoare la resume ----------
def test_7_nodul_sters_revine_numai_dupa_editarea_definitiei(m):
    m.fals.meta = [{"decizie": "adapteaza", "motiv": "b nu mai trebuie", "actiuni": [{"actiune": "sterge", "nod": "b"}]}]
    m.scrie([A, B], aprobare=False, aprobare_meta=True, meta="mereu")
    assert m.cli("run", m.gfile) == 3
    assert m.stare()["oprire"] == "aprobare_meta"
    assert m.cli("resume", m.gfile) == 0
    assert "b" not in m.stare()["noduri"]
    assert "b" not in graf.Rulare(m.gfile, resume=True, descopera=False, reia=False).noduri
    assert m.cli("resume", m.gfile) == 0
    assert "b" not in m.stare()["noduri"]
    assert not m.ev("start", nod="b")

    m.scrie([A, dict(B, brief="Scrie o versiune nouă a b.txt.")], aprobare=False, aprobare_meta=True, meta="mereu")
    assert m.cli("resume", m.gfile) == 0
    assert m.stare()["noduri"]["b"]["status"] == "aprobat"
    assert len(m.ev("aprobat", nod="b")) == 1
