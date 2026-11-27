"""Test diferențial: funcțiile Python ale gărzii de date personale (CNP, IBAN) față de modelul Lean.

`graf/lean/vectori/date.json` îl scrie `cd graf/lean && lake exe vectori_date > vectori/date.json`: câteva mii de cazuri,
fiecare cu verdictul funcțiilor Lean `cnpValid`, `ibanValid` și `ibanDetect` (graf/lean/Superboris/DatePersonale.lean).
Testul rulează offline, fără Lean, și cere același verdict din `graf.cnp_valid`, `graf.iban_valid` și `graf.date_personale`.
Singura legătură dintre model și cod e acest test: teoremele Lean vorbesc despre model, nu despre Python.

Formatul JSON (versiune 1):
  {"versiune": 1,
   "cnp":  [{"id", "tag", "input", "valid": bool}],
   "iban": [{"id", "tag", "input", "valid": bool|null, "detect": bool|null}]}
- `cnp.valid`: șirul întreg e un CNP valid. Se compară cu `date_personale(input)` (conține un CNP?) și, pe șirurile de 13 cifre
  ASCII cu prima cifră 1-9, și cu `cnp_valid(input)`.
- `iban.valid`: `iban_valid(input)` (null: șirul nu e alfanumeric ASCII, Python ar ridica ValueError).
- `iban.detect`: `date_personale(input)` conține un IBAN (null: modelul nu spune nimic, de ex. regexul ar potrivi doar o parte).
"""
import json
from pathlib import Path

import pytest

import graf

VECTORI = Path(__file__).resolve().parent.parent / "lean" / "vectori" / "date.json"
DATE = json.loads(VECTORI.read_text(encoding="utf-8"))
CNP, IBAN = DATE["cnp"], DATE["iban"]


def are(text, tip):
    return any(t == tip for t, _ in graf.date_personale(text))


def test_format_si_acoperire():
    assert DATE["versiune"] == 1
    assert len(CNP) + len(IBAN) >= 1000
    for fam in (CNP, IBAN):
        assert [c["id"] for c in fam] == list(range(len(fam)))
    # fără cazuri degenerate: verdicte de ambele feluri în fiecare familie și etichetele așteptate
    assert sum(c["valid"] for c in CNP) >= 100 and sum(not c["valid"] for c in CNP) >= 100
    assert sum(c["valid"] is True for c in IBAN) >= 100 and sum(c["valid"] is False for c in IBAN) >= 100
    assert sum(c["detect"] is True for c in IBAN) >= 100 and sum(c["detect"] is False for c in IBAN) >= 100
    etichete = {c["tag"] for c in CNP}
    assert {"valid", "control", "feb29", "subst", "subst_coliziune", "prima_0"} <= etichete
    assert any(t.startswith("judet_") for t in etichete) and any(t.startswith("luna_") for t in etichete)
    assert any(c["tag"] == "subst_coliziune" and c["valid"] for c in CNP)  # coliziunea 1 <-> 10 chiar scapă
    assert {"valid_compact", "valid_grupat", "minuscule", "subst_cifra", "transp_cifre", "coada_cuvant"} <= {c["tag"] for c in IBAN}


def test_cnp_ca_modelul_lean():
    gresite = []
    for c in CNP:
        s = c["input"]
        if are(s, "CNP") != c["valid"]:
            gresite.append((c["id"], c["tag"], s, "date_personale", c["valid"]))
        if s.isascii() and s.isdigit() and len(s) == 13 and s[0] != "0" and graf.cnp_valid(s) != c["valid"]:
            gresite.append((c["id"], c["tag"], s, "cnp_valid", c["valid"]))
    assert not gresite, f"{len(gresite)} divergențe, primele: {gresite[:5]}"


def test_iban_ca_modelul_lean():
    gresite = []
    for c in IBAN:
        s = c["input"]
        if c["valid"] is not None and graf.iban_valid(s) != c["valid"]:
            gresite.append((c["id"], c["tag"], s, "iban_valid", c["valid"]))
        if c["detect"] is not None and are(s, "IBAN") != c["detect"]:
            gresite.append((c["id"], c["tag"], s, "date_personale", c["detect"]))
    assert not gresite, f"{len(gresite)} divergențe, primele: {gresite[:5]}"


def test_greseala_de_un_caracter_pe_cifre_nu_trece():
    """Teoremele Lean `iban_substitutie` / `iban_transpozitie`, văzute în vectori: nicio greșeală de o cifră nu trece."""
    perturbate = [c for c in IBAN if c["tag"] in ("subst_cifra", "transp_cifre")]
    assert len(perturbate) >= 500
    assert not any(graf.iban_valid(c["input"]) for c in perturbate)
    assert not any(are(c["input"], "IBAN") for c in perturbate)
