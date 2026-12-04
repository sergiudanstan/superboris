"""Test diferențial: funcțiile Python ale gărzii de date personale (CNP, IBAN) față de modelul Lean.

`graf/lean/vectori/date.json` îl scrie `cd graf/lean && lake exe vectori_date > vectori/date.json`: câteva mii de cazuri,
fiecare cu verdictul funcțiilor Lean `cnpValid`, `ibanValid` și `ibanDetect` (graf/lean/Superboris/DatePersonale.lean).
Testul rulează offline, fără Lean, și cere același verdict din `graf.cnp_valid`, `graf.iban_valid` și `graf.date_personale`.
Singura legătură dintre model și cod e acest test: teoremele Lean vorbesc despre model, nu despre Python.

Formatul JSON (versiune 3, compact):
  {"versiune": 3,
   "registru": {"AD": 24, ...},                  # registrul IBAN (țară -> lungime) din model
   "etichete": ["valid", ...],                      # tabela de etichete, indexată de caz
   "cnp":  [[eticheta, "șir", valid], ...],         # valid: 1 sau 0
   "iban": [[eticheta, "șir", valid, detect], ...], # valid, detect: 1, 0 sau -1 (necunoscut)
   "hash_etichete": [...],                          # etichetele secțiunii `hash`
   "hash": [[eticheta, "intrare", "ieșire"], ...]}  # ieșirea modelului `faraHashuri`
- `cnp.valid`: șirul întreg e un CNP valid, simplu sau grupat (`cnpDetect`: 13 cifre, sau grupările `1 800101 221144` și
  `1 80 01 01 22 114 4` cu același separator din ` `, `-`, `- `, ` -`, ` - `). Se compară cu `date_personale(șir)` (conține un CNP?) și, pe șirurile de 13 cifre
  ASCII cu prima cifră 1-9, și cu `cnp_valid(șir)`.
- `iban.valid`: `iban_valid(șir)` (-1: șirul nu e alfanumeric ASCII, Python ar ridica ValueError).
- `hash`: `audit.fara_hashuri(intrare) == ieșire` (modelul `faraHashuri`, pe ASCII; teoremele Lean: aceeași lungime, fiecare
  caracter rămâne sau devine spațiu).
- `iban.detect`: `date_personale(șir)` conține un IBAN (-1: modelul nu spune nimic, de ex. regexul ar potrivi doar o parte).
"""
import json
from pathlib import Path

import audit
import graf

VECTORI = Path(__file__).resolve().parent.parent / "lean" / "vectori" / "date.json"
DATE = json.loads(VECTORI.read_text(encoding="utf-8"))
ETICHETE = DATE["etichete"]
CNP = [(ETICHETE[t], s, bool(v)) for t, s, v in DATE["cnp"]]
IBAN = [(ETICHETE[t], s, v, d) for t, s, v, d in DATE["iban"]]
HASH = [(DATE["hash_etichete"][t], s, o) for t, s, o in DATE["hash"]]


def are(text, tip):
    return any(t == tip for t, _ in graf.date_personale(text))


def test_format_si_acoperire():
    assert DATE["versiune"] == 3
    assert len(CNP) + len(IBAN) >= 2000
    assert len({s for _, s, _ in CNP}) == len(CNP) and len({s for _, s, *_ in IBAN}) == len(IBAN)  # fără echivalente
    # fără cazuri degenerate: verdicte de ambele feluri și etichetele așteptate
    assert sum(v for *_, v in CNP) >= 100 and sum(not v for *_, v in CNP) >= 100
    assert sum(v == 1 for _, _, v, _ in IBAN) >= 100 and sum(v == 0 for _, _, v, _ in IBAN) >= 100
    assert sum(d == 1 for *_, d in IBAN) >= 100 and sum(d == 0 for *_, d in IBAN) >= 100
    e_cnp = {t for t, *_ in CNP}
    assert {"valid", "control", "control_r", "luna", "feb29", "zi_margine", "judet", "prima_0", "forma", "subst",
            "subst_coliziune", "grupat", "grupat_control", "grupat_luna",
            "grupat_judet", "grupat_separatori_diferiti", "grupat_dublu_spatiu", "grupat_neuzual",
            "grupat_sep_neprevazut"} <= e_cnp
    # CNP cu separatori: 2 grupări x 5 separatori x 8 CNP-uri valide, toate prinse; formele nevalide sau neuzuale, niciuna
    assert sum(v for t, _, v in CNP if t == "grupat") == 80
    assert not any(v for t, _, v in CNP if t.startswith("grupat_"))
    assert any(t == "subst_coliziune" and v for t, _, v in CNP)  # coliziunea 1 <-> 10 chiar scapă
    # fiecare județ de la 00 la 99 și 29 februarie la toate primele cifre
    assert len([1 for t, *_ in CNP if t == "judet"]) == 100
    assert {s[0] for t, s, _ in CNP if t == "feb29"} == set("123456789")
    e_iban = {t for t, *_ in IBAN}
    assert {"valid_compact", "valid_grupat", "minuscule", "minuscule_grupat", "mixt_tara", "mixt_alternat", "subst_cifra",
            "transp_cifre", "subst_frontiera", "transp_frontiera", "coada_cuvant", "control_iso", "lungime_gresita", "registru", "tara_necunoscuta", "hex_mod97_valid"} <= e_iban
    # litere mici: valide și detectate; cifre de control 00/01/99: refuzate de ISO, 02/97/98 acceptate
    assert all(v in (1, -1) and d == 1 for t, _, v, d in IBAN if t in ("minuscule", "minuscule_grupat", "mixt_tara"))
    iso = {s[2:4]: v for t, s, v, _ in IBAN if t == "control_iso" and " " not in s}
    assert {k for k, v in iso.items() if v == 1} == {"02", "97", "98"} and {k for k, v in iso.items() if v == 0} == {"00", "01", "99"}


def test_registrul_iban_din_python_e_cel_din_lean():
    """Tabelul țară -> lungime din `graf.py` (DP_IBAN_LUNGIMI) trebuie să fie identic cu `registru` din Lean."""
    assert graf.DP_IBAN_LUNGIMI == DATE["registru"]
    assert len(DATE["registru"]) == 89


def test_tari_si_lungimi_din_registru_in_vectori():
    reg = DATE["registru"]
    for t, s, v, d in IBAN:
        if t == "registru":
            assert v == 1 and d == 1 and reg[s[:2]] == len(s), s
        if t in ("lungime_gresita", "tara_necunoscuta", "hex_mod97_valid"):
            assert v == 0 and d in (0, -1) and not are(s, "IBAN"), (t, s)
    assert sum(t == "registru" for t, *_ in IBAN) == 89
    assert sum(t == "lungime_gresita" for t, *_ in IBAN) >= 200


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


def test_fara_hashuri_ca_modelul_lean():
    gresite = [(i, tag, s, audit.fara_hashuri(s), o) for i, (tag, s, o) in enumerate(HASH) if audit.fara_hashuri(s) != o]
    assert not gresite, f"{len(gresite)} divergențe, primele: {gresite[:3]}"


def test_fara_hashuri_vectori_acoperire_si_proprietati():
    """Vectorii nu sunt degenerați, iar proprietățile demonstrate în Lean (aceeași lungime; caracter păstrat sau spațiu) se văd în ei."""
    assert len(HASH) >= 300 and len({s for _, s, _ in HASH}) == len(HASH)
    assert all(s.isascii() and len(o) == len(s) and all(b in (a, " ") for a, b in zip(s, o)) for _, s, o in HASH)
    assert sum(s != o for _, s, o in HASH) >= 100 and sum(s == o for _, s, o in HASH) >= 100  # blanchiate și lăsate
    by = {(t, s): o for t, s, o in HASH}
    tel = "0722123456"
    anul = [s for t, s, o in HASH if t == "tel_anul" and s.startswith(tel + "/2026") and len(s) == len(tel) + 5 + 32]
    assert anul and all(by[("tel_anul", s)] == s for s in anul)  # numărul cu an lipit de hex rămâne neatins
    assert any(t == "tel_lipit" and o.strip() == "" for t, _, o in HASH)  # telefonul lipit direct de hex dispare odată cu el
