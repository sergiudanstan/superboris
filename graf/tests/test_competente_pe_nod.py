"""Etapa 4 din docs/planuri/ORCHESTRARE_ADAPTIVA.md: nodurile cer competențe, iar profilul se ține și pe competență.

Un nod poate purta `competente: [nume]`. Tura notează competențele nodului, metricile dau rânduri `agent|@nume`,
iar rutarea adaptivă folosește profilul competenței când are cel puțin 3 încercări, altfel pe cel al rolului."""
import json

import graf
import metrici

A = {"id": "a", "tip": "mecanic", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt",
     "critic": 0, "competente": ["analiza-repo"]}


def test_campul_competente_e_valid_si_ajunge_in_tura(m):
    m.scrie([A])
    assert m.run() == 0
    assert m.ev("tura", agent="slab", competente=["analiza-repo"])


def test_competente_care_nu_e_lista_de_siruri_e_refuzat(m):
    import pytest
    m.scrie([{**A, "competente": "analiza-repo"}])
    with pytest.raises(ValueError, match="competente"):
        graf.Rulare(m.gfile)


def test_metricile_dau_profil_pe_competenta(tmp_path):
    f = tmp_path / "r" / "_graf" / "log" / "evenimente.jsonl"
    f.parent.mkdir(parents=True)
    f.write_text("".join(json.dumps(e) + "\n" for e in [
        {"t": "2026-11-30T10:00:00", "nod": "a", "ev": "tura", "agent": "x", "tip": "cod", "sec": 60,
         "competente": ["analiza-repo"]},
        {"t": "2026-11-30T10:01:00", "nod": "a", "ev": "aprobat", "agent": "x"}]), encoding="utf-8")
    p = metrici.metrici(metrici.jurnale([tmp_path]))["profil"]
    assert p["x|@analiza-repo"]["incercari"] == 1 and p["x|@analiza-repo"]["acceptate"] == 1
    assert p["x|cod"]["incercari"] == 1


def test_rutarea_adaptiva_foloseste_profilul_competentei(m):
    m.scrie([A], rutare_adaptiva=True)
    R = graf.Rulare(m.gfile, reia=False)
    R.profil = {"slab|mecanic": {"incercari_p": 10, "acceptate_p": 9},      # bun pe rol în general
                "slab|@analiza-repo": {"incercari_p": 10, "acceptate_p": 0},  # slab pe competența asta
                "mediu|@analiza-repo": {"incercari_p": 10, "acceptate_p": 9}}
    assert R.lant(A, "mecanic")[0] == "mediu"
    assert R.lant({**A, "competente": []}, "mecanic")[0] == "slab"
