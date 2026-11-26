"""V5 (superboris ↔ invatare): INVATARE_OPRIT=1 în mediul agenților, regula Meta nedublată și înregistrată,
`graf.py reguli` cu asemănarea din invatare. SKILL și INVATARE_DIR sunt temporare; reguli_*.md din repo rămân neatinse."""
import hashlib
import sys

import pytest
import yaml

import graf
from conftest import GRAF

sys.path.insert(0, str(GRAF.parent / "invatare"))
import invatare as I  # noqa: E402

A = {"id": "a", "tip": "cod", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt", "critic": 0}
GROK = {"kind": "grok", "plata": "test", "familie": "zeta", "args": []}
REGULA = "Testele protejate nu scriu capturi sub globul protejat al rulării."


@pytest.fixture(autouse=True)
def registru(tmp_path, monkeypatch):
    monkeypatch.setenv("INVATARE_DIR", str(tmp_path / "registru"))
    monkeypatch.delenv("INVATARE_OPRIT", raising=False)
    monkeypatch.setenv("SHELL", "/bin/zsh")
    monkeypatch.setattr(graf, "_INVATARE", [], raising=False)


def amprente_repo():
    return {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted((GRAF / "templates").glob("reguli_*.md"))}


@pytest.fixture(autouse=True)
def repo_neatins():
    inainte = amprente_repo()
    yield
    assert amprente_repo() == inainte


def rand_meta(m, regula=REGULA, rol="builder", nid="a"):
    m.scrie([A])
    R = graf.Rulare(m.gfile)
    R.aplica_meta([{"actiune": "sablon", "rol": rol, "regula": regula}], nid)
    return R


def fisier(m, rol="builder"):
    return (m.skill / "templates" / f"reguli_{rol}.md")


def comenzi_de_pornire(m):
    return [a[3] for a in m.fals.apeluri if a[:2] == ("pane", "run")]


# ---------- (1) INVATARE_OPRIT=1 în comanda agenților
def test_variabila_ajunge_in_shell_inaintea_agentului(m, monkeypatch):
    monkeypatch.setattr(graf, "WINDOWS", False)
    m.agenti(agenti={"lent": GROK})
    m.scrie([A])
    R = graf.Rulare(m.gfile)
    R.porneste("lent", "lent · a")                      # kind cu `agent start`
    R.porneste("slab", "slab · a")                      # kind shell
    ordine = [a[:2] for a in m.fals.apeluri if a[:2] in (("pane", "run"), ("agent", "start"))]
    assert ordine == [("pane", "run"), ("agent", "start"), ("pane", "run"), ("pane", "run")]
    env = "unalias agy 2>/dev/null; export INVATARE_OPRIT=1"
    pornite = comenzi_de_pornire(m)
    assert pornite == [env, env, "fals"]


def test_pe_windows_forma_e_cea_din_powershell(m, monkeypatch):
    monkeypatch.setattr(graf, "WINDOWS", True)
    m.scrie([A])
    graf.Rulare(m.gfile).porneste("slab", "slab · a")
    assert comenzi_de_pornire(m) == ["$env:INVATARE_OPRIT='1'", "fals"]


# ---------- (2) regula Meta
def test_regula_noua_se_scrie_ca_pana_acum_si_se_inregistreaza(m):
    inainte = fisier(m).read_text(encoding="utf-8")
    rand_meta(m)
    nou = fisier(m).read_text(encoding="utf-8")[len(inainte):]
    assert nou.startswith(f"- {REGULA} _(meta, ") and nou.endswith("\n")
    L = list(I.lectii().values())
    assert len(L) == 1 and L[0]["tip"] == "rulare" and L[0]["unde"] == "superboris:builder"
    assert L[0]["text"] == REGULA and L[0]["fisier"] == str(fisier(m))


def test_regula_asemanatoare_din_registru_nu_se_dubleaza_si_numara_incalcare(m):
    id_ = I.adauga("Testele protejate nu scriu capturi sub globul protejat.", "superboris:builder", "rulare", "t",
                   skill=m.skill)
    inainte = fisier(m).read_text(encoding="utf-8")
    R = rand_meta(m)
    assert fisier(m).read_text(encoding="utf-8") == inainte
    assert I.lectii()[id_]["incalcari"] == 1 and len(I.lectii()) == 1
    assert not m.ev("dublura_evitata")


def test_regula_asemanatoare_doar_in_fisier_da_dublura_evitata_in_jurnal(m):
    with open(fisier(m), "a", encoding="utf-8") as f:
        f.write("- Testele protejate nu scriu capturi sub globul protejat. _(meta, 2026-11-22, x)_\n")
    inainte = fisier(m).read_text(encoding="utf-8")
    rand_meta(m)
    assert fisier(m).read_text(encoding="utf-8") == inainte and I.lectii() == {}
    ev = m.ev("dublura_evitata")
    assert len(ev) == 1 and ev[0]["rol"] == "builder" and ev[0]["jaccard"] >= 0.10


def test_regula_asemanatoare_din_alt_rol_nu_o_blocheaza(m):
    with open(fisier(m, "critic"), "a", encoding="utf-8") as f:
        f.write(f"- {REGULA} _(meta, 2026-11-22, x)_\n")
    rand_meta(m)
    assert REGULA in fisier(m).read_text(encoding="utf-8") and len(I.lectii()) == 1


def test_perturbare_regula_diferita_nu_e_oprita(m):
    I.adauga("Testele protejate nu scriu capturi sub globul protejat.", "superboris:builder", "rulare", "t", skill=m.skill)
    rand_meta(m, regula="Livrabilele web nu încarcă resurse externe din rețea.")
    assert "Livrabilele web" in fisier(m).read_text(encoding="utf-8")
    assert sorted(l["incalcari"] for l in I.lectii().values()) == [0, 0]


def test_regula_doar_vag_inrudita_se_scrie_si_nu_numara_incalcare(m):
    """Revizia PR #31: dublura regulii Meta se judeca la J_REFUZ (0,10), sub pragul de înrudire al raportului (0,15):
    o regulă doar vag înrudită era aruncată și număra o încălcare a celei vechi."""
    veche = "Testele protejate nu scriu capturi sub globul protejat."
    vaga = ("Testele de integrare pornesc serviciul local, așteaptă portul, verifică răspunsul, apoi opresc procesul "
            "și curăță folderul temporar al capturilor.")
    assert I.J_REFUZ <= I.asemanare(veche, vaga)[0] < graf.INRUDITE
    id_ = I.adauga(veche, "superboris:builder", "rulare", "t", skill=m.skill)
    rand_meta(m, regula=vaga)
    assert vaga in fisier(m).read_text(encoding="utf-8")
    assert I.lectii()[id_]["incalcari"] == 0 and not m.ev("dublura_evitata")


def test_registru_corupt_regula_se_scrie_ca_azi(m, monkeypatch):
    def strica(*a, **k):
        raise OSError("registru corupt")
    monkeypatch.setattr(I, "lectii", strica)
    rand_meta(m)
    assert f"- {REGULA} _(meta, " in fisier(m).read_text(encoding="utf-8")
    assert not (I.director() / "registru.jsonl").exists() or I.evenimente() == []


def test_lacat_ocupat_regula_se_scrie_ca_azi(m):
    with I.cu_lacat("fisiere"):                          # ocupat: așteaptă 2 s reale, apoi scrie fără registru
        rand_meta(m)
    assert f"- {REGULA} _(meta, " in fisier(m).read_text(encoding="utf-8")
    assert I.lectii() == {}


def test_fara_modulul_invatare_regula_se_scrie_ca_azi(m, monkeypatch):
    monkeypatch.setattr(graf, "_invatare", lambda: None)
    rand_meta(m)
    assert f"- {REGULA} _(meta, " in fisier(m).read_text(encoding="utf-8")


# ---------- (3) graf.py reguli
def test_raportul_foloseste_asemanarea_din_invatare(m, tmp_path, monkeypatch):
    d = tmp_path / "r"
    d.mkdir()
    (d / "reguli_builder.md").write_text("# R\n\n- Alfa beta gamma.\n- Zzzzz yyyyy xxxxx.\n", encoding="utf-8")
    assert not [r for r in graf.raport_reguli(d)[0] if "înrudite" in r]
    monkeypatch.setattr(I, "asemanare", lambda a, b: (0.77, 3))
    monkeypatch.setattr(graf, "_INVATARE", [I])
    assert any("înrudite (0.77)" in r for r in graf.raport_reguli(d)[0])


def test_raportul_are_rezerva_fara_invatare(m, tmp_path, monkeypatch):
    monkeypatch.setattr(graf, "_invatare", lambda: None)
    d = tmp_path / "r"
    d.mkdir()
    (d / "reguli_builder.md").write_text(
        "# R\n\n- Testele protejate nu scriu capturi sub globul protejat.\n"
        "- Nodurile paralele nu scriu capturi sub globul protejat al testelor.\n", encoding="utf-8")
    assert any("înrudite" in r for r in graf.raport_reguli(d)[0])


def _cuv(*idx):
    return " ".join(chr(97 + i % 26) + chr(97 + i // 26) + "cdef" for i in idx)


def test_pragul_de_inrudire_taie_perechile_de_cuvinte_generice(m, tmp_path):
    """J = 2/14 = 0,14 (două reguli de 8 cuvinte cu 2 comune) nu se afișează; J = 2/13 = 0,15 da."""
    d = tmp_path / "r"
    d.mkdir()
    (d / "reguli_builder.md").write_text(
        f"# R\n\n- {_cuv(*range(8))}.\n- {_cuv(0, 1, *range(20, 26))}.\n", encoding="utf-8")
    assert not [r for r in graf.raport_reguli(d)[0] if "înrudite" in r]
    (d / "reguli_builder.md").write_text(
        f"# R\n\n- {_cuv(*range(8))}.\n- {_cuv(0, 1, *range(20, 25))}.\n", encoding="utf-8")
    assert [r for r in graf.raport_reguli(d)[0] if "înrudite (0.15)" in r]


def test_in_csh_si_tcsh_variabila_se_pune_cu_setenv(monkeypatch):
    monkeypatch.setattr(graf, "WINDOWS", False)
    for sh, linie in (("/bin/tcsh", "unalias agy; setenv INVATARE_OPRIT 1"),
                      ("/bin/csh", "unalias agy; setenv INVATARE_OPRIT 1"),
                      ("/bin/zsh", "unalias agy 2>/dev/null; export INVATARE_OPRIT=1"),
                      ("", "unalias agy 2>/dev/null; export INVATARE_OPRIT=1")):
        monkeypatch.setenv("SHELL", sh)
        assert graf.pregatire_panou() == linie
