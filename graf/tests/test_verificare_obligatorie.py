"""`rulare.verificare_obligatorie: true` (implicit false): un nod de lucru fără `verificare` e refuzat la `valideaza`
(graf și fragmente), la pornire și la ce adaugă Meta-Agentul; excepția e `fara_verificare: "<motiv>"`, care ajunge în
jurnal și în retro.md. Planner, analiza, judecata, critic și meta nu au comandă de verificare și sunt scutite."""
import pytest
import yaml

import graf

CU = {"id": "a", "tip": "cod", "brief": "Scrie a.", "iesiri": ["a.txt"], "verificare": "test -f a.txt"}
FARA = {"id": "b", "tip": "continut", "brief": "Scrie b.", "iesiri": ["b.txt"]}
MOTIV = "text liber, fără comandă"


def test_implicit_nu_cere_verificare(m):
    m.scrie([FARA])
    assert m.cli("valideaza", m.gfile) == 0


def test_valideaza_graful_refuza_nodul_fara_verificare(m):
    m.scrie([CU, FARA], verificare_obligatorie=True)
    cod = m.cli("valideaza", m.gfile)
    assert isinstance(cod, str) and cod.startswith("INVALID:") and "verificare_obligatorie" in cod and "b" in cod
    m.scrie([CU, {**FARA, "critic": 2}], verificare_obligatorie=True)       # nici criticul nu înlocuiește comanda
    assert isinstance(m.cli("valideaza", m.gfile), str)
    m.scrie([CU, {**FARA, "fara_verificare": MOTIV}], verificare_obligatorie=True)  # perturbare: cu motiv trece
    assert m.cli("valideaza", m.gfile) == 0


@pytest.mark.parametrize("motiv", ["", "  ", None, 5])
def test_motivul_trebuie_sa_fie_text_nevid(m, motiv):
    m.scrie([{**FARA, "fara_verificare": motiv}], verificare_obligatorie=True)
    cod = m.cli("valideaza", m.gfile)
    assert isinstance(cod, str) and "fara_verificare" in cod


def test_tipurile_fara_comanda_sunt_scutite(m):
    scutite = [{"id": t, "tip": t, "brief": "x", "iesiri": [f"_graf/{t}.md"]} for t in ("planner", "analiza", "judecata", "critic", "meta")]
    m.scrie(scutite, verificare_obligatorie=True)
    assert m.cli("valideaza", m.gfile) == 0
    m.scrie([{"id": "p", "tip": "planner", "brief": "x"}, {"id": "j", "tip": "judecata", "brief": "x"}],
            verificare_obligatorie=True)                                      # fără `iesiri`: tot scutit
    assert m.cli("valideaza", m.gfile) == 0


@pytest.mark.parametrize("tip", ["planner", "analiza", "judecata", "critic", "meta"])
@pytest.mark.parametrize("iesire", ["raport.md", "src/", "./raport.md"])
def test_tipul_scutit_cu_fisier_de_lucru_nu_ocoleste_regula(m, tip, iesire):
    """Revizia PR #50: `tip: judecata` + `iesiri` fără `verificare` trecea, iar `tip: cod` era refuzat."""
    nod = {"id": "j", "tip": tip, "brief": "x", "iesiri": [iesire]}
    m.scrie([nod], verificare_obligatorie=True)
    cod = m.cli("valideaza", m.gfile)
    assert isinstance(cod, str) and "verificare_obligatorie" in cod
    m.scrie([{**nod, "iesiri": ["_graf/j.md", iesire]}], verificare_obligatorie=True)   # un singur fișier de lucru ajunge
    assert isinstance(m.cli("valideaza", m.gfile), str)
    m.scrie([{**nod, "fara_verificare": MOTIV}], verificare_obligatorie=True)           # excepția declarată rămâne
    assert m.cli("valideaza", m.gfile) == 0
    m.scrie([{**nod, "verificare": "true"}], verificare_obligatorie=True)
    assert m.cli("valideaza", m.gfile) == 0


def test_valideaza_fragmentul_cere_verificare(m):
    m.scrie([{"id": "plan", "tip": "planner", "brief": "Planifică."}], verificare_obligatorie=True)
    frag = m.gd / "graf_nou" / "plan.yaml"
    frag.parent.mkdir(exist_ok=True)
    frag.write_text(yaml.safe_dump([FARA]), encoding="utf-8")
    cod = m.cli("valideaza", frag)
    assert isinstance(cod, str) and "verificare_obligatorie" in cod
    frag.write_text(yaml.safe_dump([{**FARA, "fara_verificare": MOTIV}]), encoding="utf-8")
    assert m.cli("valideaza", frag) == 0


def test_pornirea_refuza_graful_fara_verificare(m):
    m.scrie([CU, FARA], verificare_obligatorie=True)
    with pytest.raises(ValueError, match="verificare_obligatorie"):
        m.run()
    assert not (m.dir / "b.txt").exists()                                     # nimic n-a pornit


def test_meta_nu_poate_adauga_sau_rescrie_fara_verificare(m):
    m.scrie([CU], verificare_obligatorie=True)
    R = graf.Rulare(m.gfile)
    with pytest.raises(ValueError, match="verificare_obligatorie"):
        R.aplica_meta([{"actiune": "adauga", "noduri": [{**FARA, "depinde_de": ["a"], "intrari": ["a.txt"]}]}], "a")
    assert list(R.noduri) == ["a"]
    R.stare["noduri"]["a"]["status"] = "esuat"
    with pytest.raises(ValueError, match="verificare_obligatorie"):
        R.aplica_meta([{"actiune": "reia", "nod": "a", "verificare": ""}], "a")
    R.stare["noduri"]["a"]["status"] = "asteapta"
    ok = {**FARA, "depinde_de": ["a"], "intrari": ["a.txt"], "fara_verificare": MOTIV}   # perturbare: cu motiv trece
    assert R.aplica_meta([{"actiune": "adauga", "noduri": [ok]}], "a") and "b" in R.noduri


def test_motivul_apare_in_jurnal_si_in_retro(m):
    m.scrie([CU, {**FARA, "depinde_de": ["a"], "intrari": ["a.txt"], "fara_verificare": MOTIV}], verificare_obligatorie=True)
    assert m.run() == 0
    assert [e["motiv"] for e in m.ev("fara_verificare", nod="b")] == [MOTIV]
    retro = (m.gd / "retro.md").read_text(encoding="utf-8")
    assert "Fără verificare" in retro and MOTIV in retro


def test_campul_trece_prin_validarea_campurilor_si_planul_efectiv():
    assert "fara_verificare" in graf.Rulare.CAMPURI_NOD
