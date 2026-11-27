"""Detectorul de date personale (CNP, IBAN, email, telefon) pe textul care pleacă spre agenți: analiza, run, auto."""
import pytest

import graf

A = {"id": "a", "tip": "cod", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt"}


def cnp(baza="180010112345"):
    """CNP de test: 12 cifre inventate + cifra de control calculată aici."""
    c = sum(int(x) * int(p) for x, p in zip(baza, "279146358279")) % 11
    return baza + str(1 if c == 10 else c)


def iban(banca="TEST", cont="1234567890123456"):
    """IBAN românesc de test, cu cifrele de control mod-97 calculate aici."""
    rest = int((banca + cont + "RO00").translate({ord(c): str(ord(c) - 55) for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"})) % 97
    return f"RO{98 - rest:02d}{banca}{cont}"


CNP, IBAN = cnp(), iban()
CNP_GRESIT = CNP[:-1] + str((int(CNP[-1]) + 1) % 10)
IBAN_GRESIT = IBAN[:2] + f"{(int(IBAN[2:4]) % 98) + 1:02d}" + IBAN[4:]


def tipuri(text):
    return [t for t, _ in graf.date_personale(text)]


def test_cnp_valid_prins_si_mascat():
    (tip, masca), = graf.date_personale(f"Clientul are CNP {CNP}.")
    assert tip == "CNP" and masca == CNP[:2] + "…" and CNP not in masca


def test_cnp_cu_control_gresit_nu_e_prins():
    assert tipuri(f"număr de serie {CNP_GRESIT}") == []


def test_iban_valid_prins_si_cu_spatii():
    assert tipuri(f"cont {IBAN}") == ["IBAN"]
    assert tipuri("cont " + " ".join(IBAN[i:i + 4] for i in range(0, len(IBAN), 4))) == ["IBAN"]


def test_iban_cu_control_gresit_nu_e_prins():
    assert tipuri(f"cont {IBAN_GRESIT}") == []


def test_email_prins():
    assert tipuri("scrie la ion.popescu@exemplu.ro azi") == ["email"]


@pytest.mark.parametrize("tel", ["0721 234 567", "0721.234.567", "0721234567", "+40 721 234 567", "0040721234567",
                                 "+40721-234-567"])
def test_telefon_romanesc_prins(tel):
    assert tipuri(f"sună la {tel}.") == ["telefon"]


def test_text_fara_date_personale_trece():
    text = ("Fă un modul care adună numere, versiunea 1.2.3, data 2026-11-27, 4096 de octeți, "
            "id 1234567890123, port 8080, utilizator@gazda fără domeniu.")
    assert graf.date_personale(text) == []


# ---------- punctele de intrare ----------
def test_analiza_refuza_date_personale_in_sarcina(m):
    m.scrie([], sarcina=f"Verifică clientul cu CNP {CNP}")
    cod = m.cli("analiza", m.gfile)
    assert cod not in (0, 2, None) and "CNP" in cod and CNP not in cod and "permite_date_personale" in cod
    assert not m.fals.prompturi and not (m.gd / "analiza" / "graf.yaml").exists()


def test_analiza_refuza_date_personale_in_context(m):
    m.scrie([], sarcina="Fă ceva.", context="Contact: ion.popescu@exemplu.ro")
    cod = m.cli("analiza", m.gfile)
    assert cod not in (0, 2, None) and "email" in cod and "ion.popescu@exemplu.ro" not in cod
    assert not m.fals.prompturi


def test_run_refuza_date_personale_in_sarcina_si_in_context(m):
    for camp in ("sarcina", "context"):
        m.scrie([A], **{"sarcina": "Fă a.txt.", "context": "Fără nimic.", camp: f"cont {IBAN}"})
        cod = m.cli("run", m.gfile)
        assert cod not in (0, 2, 3, None) and "IBAN" in cod and IBAN not in cod
        assert not m.fals.prompturi


def test_resume_refuza_la_fel(m):
    m.scrie([A], sarcina="telefon 0721 234 567")
    cod = m.cli("resume", m.gfile)
    assert cod not in (0, 2, 3, None) and "telefon" in cod and not m.fals.prompturi


def test_auto_refuza_inainte_sa_scrie_graful(m, tmp_path):
    cod = m.cli("auto", "Scrie lui ion@exemplu.ro", tmp_path / "proiect", "--fara-aprobare")
    assert cod not in (0, None) and "email" in cod
    assert not (tmp_path / "proiect" / "_graf" / "graf.yaml").exists()


def test_permite_date_personale_ocoleste_run_si_analiza(m):
    m.scrie([A], sarcina="Fă a.txt, contact public: contact@exemplu.ro", permite_date_personale=True)
    assert m.cli("run", m.gfile) == 0
    assert m.fals.prompturi
    m.scrie([], sarcina="Contact public: contact@exemplu.ro", permite_date_personale=True)
    assert m.cli("analiza", m.gfile) in (0, 2)
    g = (m.gd / "analiza" / "graf.yaml").read_text(encoding="utf-8")
    assert "permite_date_personale: true" in g   # rularea analizei nu refuză textul a doua oară


def test_auto_cu_flag_ocoleste(m, tmp_path, monkeypatch):
    monkeypatch.setattr(graf.Rulare, "run", lambda self: 0)
    assert m.cli("auto", "Scrie lui ion@exemplu.ro", tmp_path / "proiect", "--fara-aprobare",
                 "--permite-date-personale") == 0
    assert "permite_date_personale: true" in (tmp_path / "proiect" / "_graf" / "graf.yaml").read_text(encoding="utf-8")
