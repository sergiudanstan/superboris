"""Controlul utilizatorului asupra schimbărilor Meta-Agentului: ce depășește planul aprobat așteaptă aprobarea
(aceeași oprire cu exit 3 ca la aprobarea grafului), iar retro-ul arată mereu diferențele față de planul aprobat."""
import yaml

import graf

A = {"id": "a", "tip": "cod", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt"}
B = {"id": "b", "tip": "mecanic", "depinde_de": ["a"], "brief": "Scrie b.txt.", "iesiri": ["b.txt"],
     "verificare": "test -f b.txt"}
C = {"id": "c", "tip": "mecanic", "depinde_de": ["a"], "brief": "Scrie c.txt.", "iesiri": ["c.txt"],
     "verificare": "test -f c.txt"}


def adauga_c(m, **rulare):
    """Plan aprobat de utilizator (a → b); după `a`, Meta-Agentul vrea un nod nou, `c`."""
    m.fals.meta = [{"decizie": "continua", "motiv": "ok", "actiuni": []},   # revizia planului
                   {"decizie": "adapteaza", "motiv": "mai trebuie c", "actiuni": [{"actiune": "adauga", "noduri": [dict(C)]}]}]
    m.scrie([A, B], aprobare=True, revizie_plan=True, meta="mereu", **rulare)
    assert m.run() == 3                                   # planul așteaptă aprobarea
    assert m.cli("resume", m.gfile) == 3                  # planul e aprobat; nodul nou al Meta-Agentului, încă nu


def test_nodul_nou_al_meta_asteapta_aprobarea(m):
    adauga_c(m)
    st = m.stare()
    assert st["oprire"] == "aprobare_meta" and "c" not in st["noduri"]     # graful a rămas cum era
    assert "c" not in yaml.safe_load((m.gd / "plan_efectiv.yaml").read_text(encoding="utf-8"))
    assert "adauga" in (m.gd / "graf_propus.md").read_text(encoding="utf-8")  # utilizatorul vede ce se cere
    assert m.cli("resume", m.gfile) == 0                  # „da”: se aplică, nodurile rulează
    assert m.stare()["noduri"]["c"]["status"] == "aprobat" and m.stare()["noduri"]["b"]["status"] == "aprobat"


def test_refuzul_lasa_graful_neschimbat_si_ajunge_la_meta(m):
    adauga_c(m)
    assert m.cli("respinge_meta", m.gfile, "nu vreau nodul c") == 0
    assert m.cli("resume", m.gfile) == 0
    st = m.stare()
    assert "c" not in st["noduri"] and st["noduri"]["b"]["status"] == "aprobat"
    feedback = m.fals.brieful("meta", "_meta")[-1]
    assert m.ev("meta_start", declansator="meta_respins")
    assert "nu vreau nodul c" in m.brief(feedback)


def test_in_modul_auto_meta_ramane_liber(m):
    m.fals.meta = [{"decizie": "adapteaza", "motiv": "x", "actiuni": [{"actiune": "adauga", "noduri": [dict(C)]}]}]
    m.scrie([A, B], aprobare=False, meta="mereu")
    assert m.run() == 0
    assert m.stare()["noduri"]["c"]["status"] == "aprobat"


def test_aprobare_meta_se_poate_opri_explicit(m):
    m.fals.meta = [{"decizie": "adapteaza", "motiv": "x", "actiuni": [{"actiune": "adauga", "noduri": [dict(C)]}]}]
    m.scrie([A, B], aprobare=True, aprobare_meta=False, meta="mereu")
    assert m.run() == 0
    assert m.stare()["noduri"]["c"]["status"] == "aprobat"


def test_ce_cere_aprobare(m):
    m.scrie([dict(A, agenti=["slab"]), B], aprobare=True)
    R = graf.Rulare(m.gfile)
    R.stare["plan_autorizat"] = R.plan_nod_cu_campuri()
    cere = R.actiuni_peste_plan
    assert not cere([{"actiune": "reia", "nod": "a"}])
    assert not cere([{"actiune": "reia", "nod": "a", "verificare": "test -f a.txt", "agenti": ["slab"]}])  # nimic nou
    assert not cere([{"actiune": "sterge", "nod": "b"}, {"actiune": "continua"}])
    assert cere([{"actiune": "adauga", "noduri": [dict(C)]}])
    assert cere([{"actiune": "modifica", "nod": "b", "verificare": "true"}])
    assert cere([{"actiune": "reia", "nod": "a", "iesiri": ["a.txt", "x.txt"]}])
    assert cere([{"actiune": "reia", "nod": "a", "protejat": ["x"]}])
    assert cere([{"actiune": "reia", "nod": "a", "agenti": ["mediu"]}])      # agent care nu e în plan
    assert not cere([{"actiune": "reia", "nod": "a", "agenti": ["slab", "slab"]}])


def test_retro_arata_diferentele_fata_de_planul_aprobat_si_in_auto(m):
    m.fals.meta = [{"decizie": "adapteaza", "motiv": "x", "actiuni": [
        {"actiune": "adauga", "noduri": [dict(C, agenti=["mediu"])]},
        {"actiune": "modifica", "nod": "b", "verificare": "test -s b.txt"}]}]
    m.scrie([A, B], aprobare=False, meta="mereu")
    assert m.run() == 0
    retro = (m.gd / "retro.md").read_text(encoding="utf-8")
    sec = retro.split("## Diferențe față de planul aprobat")[1].split("\n## ")[0]
    assert "nod adăugat: `c`" in sec and "agenți noi: mediu" in sec
    assert "`b`" in sec and "verificare" in sec


def test_retro_fara_diferente(m):
    m.scrie([A, B], meta="niciodata")
    assert m.run() == 0
    assert "Diferențe față de planul aprobat\n- niciuna" in (m.gd / "retro.md").read_text(encoding="utf-8")
