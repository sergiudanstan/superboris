"""Test diferențial: funcțiile Python ale gărzii de date personale (CNP, IBAN) față de modelul Lean.

`graf/lean/vectori/date.json` îl scrie `cd graf/lean && lake exe vectori_date > vectori/date.json`: câteva mii de cazuri,
fiecare cu verdictul funcțiilor Lean `cnpValid`, `ibanValid` și `ibanDetect` (graf/lean/Superboris/DatePersonale.lean).
Testul rulează offline, fără Lean, și cere același verdict din `graf.cnp_valid`, `graf.iban_valid` și `graf.date_personale`.
Singura legătură dintre model și cod e acest test: teoremele Lean vorbesc despre model, nu despre Python.

Formatul JSON (versiune 2, compact):
  {"versiune": 2,
   "etichete": ["valid", ...],                      # tabela de etichete, indexată de caz
   "cnp":  [[eticheta, "șir", valid], ...],         # valid: 1 sau 0
   "iban": [[eticheta, "șir", valid, detect], ...]} # valid, detect: 1, 0 sau -1 (necunoscut)
- `cnp.valid`: șirul întreg e un CNP valid. Se compară cu `date_personale(șir)` (conține un CNP?) și, pe șirurile de 13 cifre
  ASCII cu prima cifră 1-9, și cu `cnp_valid(șir)`.
- `iban.valid`: `iban_valid(șir)` (-1: șirul nu e alfanumeric ASCII, Python ar ridica ValueError).
- `iban.detect`: `date_personale(șir)` conține un IBAN (-1: modelul nu spune nimic, de ex. regexul ar potrivi doar o parte).
"""
import json
from pathlib import Path

import graf

VECTORI = Path(__file__).resolve().parent.parent / "lean" / "vectori" / "date.json"
DATE = json.loads(VECTORI.read_text(encoding="utf-8"))
ETICHETE = DATE["etichete"]
CNP = [(ETICHETE[t], s, bool(v)) for t, s, v in DATE["cnp"]]
IBAN = [(ETICHETE[t], s, v, d) for t, s, v, d in DATE["iban"]]


def are(text, tip):
    return any(t == tip for t, _ in graf.date_personale(text))


def test_format_si_acoperire():
    assert DATE["versiune"] == 2
    assert len(CNP) + len(IBAN) >= 2000
    assert len({s for _, s, _ in CNP}) == len(CNP) and len({s for _, s, *_ in IBAN}) == len(IBAN)  # fără echivalente
    # fără cazuri degenerate: verdicte de ambele feluri și etichetele așteptate
    assert sum(v for *_, v in CNP) >= 100 and sum(not v for *_, v in CNP) >= 100
    assert sum(v == 1 for _, _, v, _ in IBAN) >= 100 and sum(v == 0 for _, _, v, _ in IBAN) >= 100
    assert sum(d == 1 for *_, d in IBAN) >= 100 and sum(d == 0 for *_, d in IBAN) >= 100
    e_cnp = {t for t, *_ in CNP}
    assert {"valid", "control", "control_r", "luna", "feb29", "zi_margine", "judet", "prima_0", "forma", "subst",
            "subst_coliziune"} <= e_cnp
    assert any(t == "subst_coliziune" and v for t, _, v in CNP)  # coliziunea 1 <-> 10 chiar scapă
    # fiecare județ de la 00 la 99 și 29 februarie la toate primele cifre
    assert len([1 for t, *_ in CNP if t == "judet"]) == 100
    assert {s[0] for t, s, _ in CNP if t == "feb29"} == set("123456789")
    e_iban = {t for t, *_ in IBAN}
    assert {"valid_compact", "valid_grupat", "minuscule", "minuscule_grupat", "mixt_tara", "mixt_alternat", "subst_cifra",
            "transp_cifre", "subst_frontiera", "transp_frontiera", "coada_cuvant", "control_iso", "lungime"} <= e_iban
    # litere mici: valide și detectate; cifre de control 00/01/99: refuzate de ISO, 02/97/98 acceptate
    assert all(v in (1, -1) and d == 1 for t, _, v, d in IBAN if t in ("minuscule", "minuscule_grupat", "mixt_tara"))
    iso = {s[2:4]: v for t, s, v, _ in IBAN if t == "control_iso" and " " not in s}
    assert {k for k, v in iso.items() if v == 1} == {"02", "97", "98"} and {k for k, v in iso.items() if v == 0} == {"00", "01", "99"}


def test_cnp_ca_modelul_lean():
    gresite = []
    for i, (tag, s, valid) in enumerate(CNP):
        if are(s, "CNP") != valid:
            gresite.append((i, tag, s, "date_personale", valid))
        if s.isascii() and s.isdigit() and len(s) == 13 and s[0] != "0" and graf.cnp_valid(s) != valid:
            gresite.append((i, tag, s, "cnp_valid", valid))
    assert not gresite, f"{len(gresite)} divergențe, primele: {gresite[:5]}"


def test_iban_ca_modelul_lean():
    gresite = []
    for i, (tag, s, valid, detect) in enumerate(IBAN):
        if valid != -1 and graf.iban_valid(s) != bool(valid):
            gresite.append((i, tag, s, "iban_valid", valid))
        if detect != -1 and are(s, "IBAN") != bool(detect):
            gresite.append((i, tag, s, "date_personale", detect))
    assert not gresite, f"{len(gresite)} divergențe, primele: {gresite[:5]}"


def test_greseala_de_un_caracter_pe_cifre_nu_trece():
    """Teoremele Lean `iban_substitutie` / `iban_transpozitie`, văzute în vectori: nicio greșeală de o cifră nu trece."""
    perturbate = [s for t, s, *_ in IBAN if t in ("subst_cifra", "subst_cifra_minuscule", "transp_cifre", "subst_frontiera")]
    assert len(perturbate) >= 200
    assert not any(graf.iban_valid(s) for s in perturbate)
    assert not any(are(s, "IBAN") for s in perturbate)
    assert not any(graf.iban_valid(s) for t, s, *_ in IBAN if t == "transp_frontiera" and s[3:5].isdigit())
