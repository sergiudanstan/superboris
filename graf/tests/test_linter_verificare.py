"""P0.2: linterul de non-vacuitate pentru `verificare` (avertismente în `valideaza`, niciodată refuz)."""
from pathlib import Path

import graf


def nd(i, **kw):
    return {"id": i, "tip": "cod", "brief": f"Lucrează la {i}.", **kw}


def L(**kw):
    return graf.probleme_verificare({"a": nd("a", **kw)}, "/proj")


def test_comenzi_constante():
    for c in ("true", ":", "exit 0", "echo ok", "echo gata && echo bine", "  true  "):
        w = L(iesiri=["a.py"], verificare=c)
        assert len(w) == 1 and "a" in w[0] and "constantă" in w[0], c
    assert L(iesiri=["a.py"], verificare="echo ok > a.py && test -s a.py") == []   # control: nu doar echo


def test_comenzi_care_nu_pot_pica():
    for c in ("pytest a.py || true", "python a.py; true", "python a.py ; exit 0", "python a.py || :"):
        w = L(iesiri=["a.py"], verificare=c)
        assert len(w) == 1 and "nu poate pica" in w[0], c
    assert L(iesiri=["a.py"], verificare="python a.py") == []


def test_comanda_fara_legatura_cu_iesirile():
    w = L(iesiri=["src/calc.py"], verificare="ls -la /etc")
    assert len(w) == 1 and "nicio ieșire" in w[0]
    for ok in ("test -f src/calc.py", "python -c 'import calc'", "grep -q def src", "wc -l calc.py"):   # perturbare/control
        assert L(iesiri=["src/calc.py"], verificare=ok) == [], ok


def test_pytest_fara_cai_si_noduri_fara_iesiri_sunt_legate():
    assert L(iesiri=["a.py"], verificare="pytest") == []
    assert L(iesiri=["a.py"], verificare="python -m pytest -q") == []
    assert L(verificare="ls -la") == []                            # fără iesiri/protejat nu se judecă legătura
    assert L(iesiri=["a.py"], verificare="bash scripts/test_all.sh") == []   # test/script cunoscut
    assert L(iesiri=["a.py"]) == []                                # fără verificare: nimic de semnalat


def test_protejat_si_foldere_leaga_comanda():
    assert L(protejat=["lib/**"], verificare="git diff --quiet lib") == []
    assert L(iesiri=["web/"], verificare="ls web") == []
    assert len(L(protejat=["lib/**"], verificare="ls docs")) == 1


def test_valideaza_tipareste_avertismentele_si_iese_cu_0(m, capsys):
    m.scrie([nd("a", iesiri=["a.py"], verificare="true")])
    assert m.cli("valideaza", m.gfile) == 0
    assert "AVERTISMENT" in capsys.readouterr().out
    # `livrabil_unic: false`: testul urmărește avertismentele linterului, nu propunerea pentru un nod
    m.scrie([nd("a", iesiri=["a.py"], verificare="test -f a.py")], livrabil_unic=False, succes="a.py există")
    assert m.cli("valideaza", m.gfile) == 0
    assert "AVERTISMENT" not in capsys.readouterr().out


def test_planul_exemplu_nu_primeste_avertismente_de_verificare():
    import yaml
    doc = yaml.safe_load((Path(__file__).resolve().parent.parent / "templates" / "graf_exemplu.yaml").read_text(encoding="utf-8"))
    noduri = graf.noduri_din_lista(doc.get("noduri"))
    assert graf.probleme_verificare(noduri, "/proj") == []


def test_valideaza_cere_starea_finala_ca_avertisment(m, capsys):
    """Pasul 1 (0.6.0): fără `rulare.succes`, `valideaza` avertizează, dar nu oprește planul."""
    m.scrie([nd("a", iesiri=["a.py"], verificare="test -f a.py")], livrabil_unic=False)
    assert m.cli("valideaza", m.gfile) == 0
    assert "lipsește `rulare.succes`" in capsys.readouterr().out
    m.scrie([nd("a", iesiri=["a.py"], verificare="test -f a.py")], livrabil_unic=False, succes="a.py există")
    assert m.cli("valideaza", m.gfile) == 0
    assert "rulare.succes" not in capsys.readouterr().out
