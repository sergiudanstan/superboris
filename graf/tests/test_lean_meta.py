"""Test diferențial: garda de aprobare a schimbărilor Meta-Agentului (`actiuni_peste_plan`, `aplica_meta`,
`rulare.aprobare_meta`) față de modelul Lean din `graf/lean/Superboris/GardaMeta.lean`.

Vectorii (`graf/lean/vectori/meta.json`) vin din `cd graf/lean && lake exe vectori_meta > vectori/meta.json`
(determinist). Testul rulează offline și fără Lean: citește JSON-ul comis și cere codului Python același verdict
ca modelul pe fiecare caz. Modelul e demonstrat în Lean; legătura model <-> cod e DOAR acest test.
"""
import json
import re
from pathlib import Path

import pytest

import graf

VECTORI = Path(__file__).resolve().parent.parent / "lean" / "vectori" / "meta.json"
ROLURI = list(graf.ROLURI)

# singura eroare a lui `aplica_meta` nemodelată în Lean: regula 2 din `siguranta_perechi` (scrieri comune, `protejat`,
# `intrari` peste `iesiri`, `resurse`). Modelul acceptă atunci mai mult decât codul, deci teoremele sunt mai tari decât
# comportamentul real. `KeyError`/`TypeError` NU mai sunt tolerate: ar fi o regresie. `nod inexistent`, `tip necunoscut`,
# `null` în liste, ciclu, dependențe spre noduri inexistente, `cvorum` și brief cu date personale sunt modelate.
ERORI_NEMODELATE = ("paralelism",)   # `siguranta_perechi`: singura validare nemodelată în Lean
MAI_STRICT_MAX = 30                  # plafon pe cazurile în care Python respinge și modelul nu (01.12: 26 din 1105, toate `paralelism`)
DP = "Scrie raportul și trimite-l lui ion.popescu@gmail.com."   # brief-ul cu codul 9 din vectori


def numele_agentilor(R):
    nume = sorted(R.cfg["agenti"])[:6]
    assert len(nume) == 6
    return nume


CHEI_NOD = {"t": "tip", "g": "agenti", "d": "doar", "o": "iesiri", "q": "protejat", "v": "verificare", "c": "critic",
            "e": "escaladare", "k": "cvorum", "f": "fv", "b": "brief", "m": "max_iter", "n": "depinde_de",
            "in": "intrari", "rs": "resurse", "fo": "formal", "mu": "mutanti"}


def id_py(i):
    """Codul de id din vectori: `<1000` = `n<i>`, `1000..1999` = `N<i-1000>` (aceeași clasă la casefold), `≥2000` = `_n<i>`."""
    return f"n{i}" if i < 1000 else f"N{i - 1000}" if i < 2000 else f"_n{i}"


def id_cod(s):
    return int(s[2:]) if s.startswith("_n") else 1000 + int(s[1:]) if s[0] == "N" else int(s[1:])


def camp_py(k, v, nume, nid=0):
    """Un câmp din vectori (cheie scurtă, cod) -> perechea (cheie, valoare) ca în graf.yaml."""
    k = CHEI_NOD[k]
    if v is None:
        return ("fara_verificare" if k == "fv" else k), None
    if k == "tip":
        v = ROLURI[v]
    elif k == "agenti":
        v = [nume[i] for i in v]
    elif k == "iesiri":   # 100..199: dosarul propriu al nodului (`subGraf`), 200..299: altă cale din `_graf/`, ≥ 300: cu `\\` (risc)
        v = [f"_graf/noduri/{id_py(nid)}/f{i}" if 100 <= i < 200 else f"_graf/f{i}" if 200 <= i < 300
             else f"_graf/noduri/{id_py(nid)}/..\\..\\f{i}" if i >= 300 else f"f{i}" for i in v]
    elif k == "protejat":
        v = [f"f{i}" for i in v]
    elif k == "verificare":
        v = "" if v == 0 else f"v{v}"
    elif k == "fv":
        k, v = "fara_verificare", ("" if v == 0 else f"m{v}")
    elif k == "brief":
        v = DP if v == 9 else f"b{v}"
    elif k == "depinde_de":
        v = [f"n{i}" for i in v]
    elif k == "mutanti" and isinstance(v, dict):
        v = {**v, "prag": v["prag"] / 100, "fisiere": [f"f{i}.py" for i in v["fisiere"]]}
    return k, v


def nod_py(j, nume, cu_id=True):
    """Nodul din vectori -> dict Python ca în graf.yaml. `brief` lipsă înseamnă `b<id>`, `depinde_de` lipsă = []."""
    n = {"id": id_py(j["i"])} if cu_id else {}
    n["brief"] = (DP if j["b"] == 9 else f"b{j['b']}") if "b" in j else f"b{j['i']}"
    n["depinde_de"] = []
    for k, v in j.items():
        if k != "i":
            n.__setitem__(*camp_py(k, v, nume, j['i']))
    return n


def campuri_py(j, nume):
    """Câmpurile unei acțiuni; `null` din JSON rămâne `None` (cheia e în acțiune, valoarea nu se poate folosi)."""
    return dict(camp_py(k, v, nume, j.get('x', 0)) for k, v in j.items() if k in CHEI_NOD)


def actiune_py(j, nume):
    cod = j["a"]
    a = {"actiune": {"r": "reia", "m": "modifica", "+": "adauga", "/": "imparte", "-": "sterge", "s": "sablon",
                     "u": "rutare", "c": "continua", "?": "zboara"}[cod]}
    if "x" in j:
        a["nod"] = f"n{j['x']}"
    if "N" in j:
        a["noduri"] = [nod_py(n, nume) for n in j["N"]]
    elif cod == "+":
        a["noduri"] = []
    if cod == "s":
        a["rol"] = ["builder", "critic", "planner", "analist", "inexistent"][min(j["ro"], 4)]
        a["regula"] = {0: "", 9: DP}.get(j["rg"], f"regula {j['rg']}")
    if cod == "u":
        a["tip"] = ROLURI[j["T"]] if j["T"] < len(ROLURI) else "inexistent"
        a["ordine"] = [nume[i] for i in j["O"]]
    a.update(campuri_py(j, nume))
    return a


def motiv_lean(m, nume):
    """Motivul Python (text) -> jetonul din vectori."""
    if (r := re.fullmatch(r"nod nou `([nN]\d+|_n\d+)`", m)):
        return f"nod:{id_cod(r[1])}"
    if (r := re.fullmatch(r"`n(\d+)`: (iesiri|protejat|verificare|tip|cvorum) schimbat", m)):
        return f"camp:{r[1]}:{r[2]}"
    if (r := re.fullmatch(r"`n(\d+)`: agenti \(agenți noi: (.*)\)", m)):
        return f"agenti:{r[1]}:" + ",".join(str(nume.index(g)) for g in r[2].split(", "))
    if (r := re.fullmatch(r"`n(\d+)`: critic scăzut", m)):
        return f"critic:{r[1]}"
    if (r := re.fullmatch(r"`n(\d+)`: formal dezactivat", m)):
        return f"formal:{r[1]}"
    if (r := re.fullmatch(r"`n(\d+)`: formal activat", m)):
        return f"formal+:{r[1]}"
    if (r := re.fullmatch(r"`n(\d+)`: mutanti dezactivat sau slăbit", m)):
        return f"mutanti:{r[1]}"
    if (r := re.fullmatch(r"`n(\d+)`: fara_verificare", m)):
        return f"fv:{r[1]}"
    if (r := re.fullmatch(r"`n(\d+)`: doar scos \(lanț mai larg\)", m)):
        return f"doar:{r[1]}"
    if (r := re.fullmatch(r"`n(\d+)`: escaladare repornită", m)):
        return f"esc:{r[1]}"
    if (r := re.fullmatch(r"`n(\d+)`: depinde_de scoase", m)):
        return f"dep:{r[1]}"
    if (r := re.fullmatch(r"`n(\d+)`: nod din plan șters", m)):
        return f"sterge:{r[1]}"
    if (r := re.fullmatch(r"sablon `(\w+)`: regulă scrisă direct în graf/templates", m)):
        return f"sablon:{['builder', 'critic', 'planner', 'analist'].index(r[1]) if r[1] != 'inexistent' else 4}"
    if (r := re.fullmatch(r"rutare `(\w+)`: agenți scoși din lanț (.*)", m)):
        return f"rutarescos:{ROLURI.index(r[1]) if r[1] in ROLURI else len(ROLURI)}:" + ",".join(str(nume.index(g)) for g in r[2].split(", "))
    if (r := re.fullmatch(r"rutare `(\w+)`: agenți noi (.*)", m)):
        return f"rutare:{ROLURI.index(r[1]) if r[1] in ROLURI else len(ROLURI)}:" + ",".join(str(nume.index(g)) for g in r[2].split(", "))
    raise AssertionError(f"motiv necunoscut: {m!r}")


def normal(n):
    """Nodul fără cheile care înseamnă „lipsă” (None, doar fals, fara_verificare gol), ca să poată fi comparat."""
    return {k: v for k, v in n.items() if v is not None and not (k == "doar" and not v)
            and not (k == "fara_verificare" and not v)}


@pytest.fixture
def rulare(m):
    m.scrie([{"id": "a", "tip": "cod", "brief": "x", "iesiri": ["a.txt"], "verificare": "true"}], aprobare=True)
    R = graf.Rulare(m.gfile)
    nume = numele_agentilor(R)
    R.cfg["rutare"] = {t: nume[:3] for t in ROLURI}   # = `cfgV` din Lean: [0, 1, 2] pentru orice tip
    return R, nume


def incarca():
    return json.loads(VECTORI.read_text(encoding="utf-8"))


def lanturi(c, v, nume):
    """`R.sa["_rutare_meta"]`: lanțurile cazului (lipsă = cele standard din vectori), pe tipuri."""
    return {ROLURI[t]: [nume[g] for g in l] for t, l in enumerate(c.get("l", v["lant"]))}


def test_vectorii_exista():
    v = incarca()
    assert len(v["cazuri"]) >= 1000, "regenerează: cd graf/lean && lake exe vectori_meta > vectori/meta.json"
    assert VECTORI.stat().st_size < 400_000, "vectorii de test nu pot face git-ul greu (regula: JSON-uri mici)"


def test_actiuni_peste_plan_ca_in_lean(rulare):
    """Pe fiecare caz: aceeași listă de motive (în aceeași ordine) ca `motiveCuGarda`."""
    R, nume = rulare
    v = incarca()
    cere = libere = 0
    for i, c in enumerate(v["cazuri"]):
        R.aprobare_meta = c.get("am", True)
        R.stare["plan_autorizat"] = None if c.get("pn") else {f"n{n['i']}": nod_py(n, nume, cu_id=False) for n in c["p"]}
        R.noduri = {f"n{n['i']}": nod_py(n, nume) for n in c["p"]}   # graful curent = planul (modelul vede doar planul)
        R.stare["agenti_autorizati"] = [nume[g] for g in c.get("x", [])]
        R.max_reguli_meta, R.stare["reguli_meta"] = (1, []) if c.get("dr") else (0, [])
        R.sa["_rutare_meta"] = lanturi(c, v, nume)
        actiuni = [actiune_py(a, nume) for a in c["a"]]
        motive = [motiv_lean(x, nume) for x in R.actiuni_peste_plan(actiuni)]
        assert motive == c["m"], f"cazul {i}: Python {motive} != Lean {c['m']}\n{json.dumps(c)}"
        cere += bool(motive)
        libere += not motive and c.get("am", True) and not c.get("pn")
    # vectorii acoperă și cazurile fără motive (garda pornită) și pe cele cu motive
    assert cere > 500 and libere > 150, (cere, libere)


def test_aplica_meta_ca_in_lean(rulare):
    """`aplica_meta` pe toate cazurile: același graf rezultat (câmpurile din plan) și aceleași lanțuri; unde
    modelul respinge, Python respinge; unde Python respinge mai mult, doar din erori nemodelate."""
    R, nume = rulare
    R.scrie_plan_efectiv = lambda: None
    R.forma = lambda *a, **k: None
    R.anunta_fara_verificare = lambda: None
    R.regula_meta = lambda *a, **k: None
    R.log = lambda *a, **k: None
    R.salveaza = lambda *a, **k: None
    v = incarca()
    identice = respinse_ambele = mai_strict = tip_nul_reparat = 0
    tipuri = {}
    campuri = graf.Rulare.CAMPURI_NOD
    for i, c in enumerate(v["cazuri"]):
        R.noduri = {f"n{n['i']}": nod_py(n, nume) for n in c["p"]}
        R.din_yaml = {}
        R.stare["noduri"] = {i_: {"status": "asteapta", "iter": 0, "agenti": []} for i_ in R.noduri}
        R.stare["noduri_extra"] = []
        R.sa["_rutare_meta"] = lanturi(c, v, nume)
        R.permite_dp = c.get("pd", False)
        actiuni = [actiune_py(a, nume) for a in c["a"]]
        try:
            R.aplica_meta(actiuni, None)
            eroare = None
        except Exception as e:  # noqa: BLE001 - orice excepție de validare a grafului
            eroare = f"{type(e).__name__}: {e}"
        lean = c.get("r")
        if eroare is not None:
            if lean is None:
                respinse_ambele += 1
            else:
                assert any(s in eroare for s in ERORI_NEMODELATE), f"cazul {i}: eroare neașteptată {eroare}"
                mai_strict += 1
                k_ = next(x for x in ERORI_NEMODELATE if x in eroare)
                tipuri[k_] = tipuri.get(k_, 0) + 1
            continue
        if lean is None:
            # decalaj cunoscut: `tip: null` e respins pe loc în Lean (`campuriOk`), dar în Python doar la sfârșit
            # (`verifica_graf`), deci o acțiune ulterioară care pune alt `tip` îl repară; modelul e mai strict
            assert any("t" in a and a["t"] is None for a in c["a"]), f"cazul {i}: Python a aplicat, Lean respinge\n{json.dumps(c)}"
            tip_nul_reparat += 1
            continue
        noduri_lean = lean.get("n", c["p"])   # fără `n`: nodurile n-au fost schimbate
        asteptat = {id_py(n["i"]): normal(nod_py(n, nume, cu_id=False)) for n in noduri_lean}
        real = {k: normal({f: x[f] for f in campuri if f in x}) for k, x in R.noduri.items()}
        asteptat = {k: {f: x for f, x in n.items() if f in campuri} for k, n in asteptat.items()}
        assert real == asteptat, f"cazul {i}: noduri diferite\nPython {real}\nLean   {asteptat}\n{json.dumps(c)}"
        lant_lean = lean.get("l", c.get("l", v["lant"]))
        for t, tip in enumerate(ROLURI):
            assert set(R.lant({}, tip)) == {nume[g] for g in lant_lean[t]}, f"cazul {i}: lanț {tip}"
        identice += 1
    assert identice > 300 and respinse_ambele > 100, (identice, respinse_ambele, mai_strict, tipuri)
    assert mai_strict <= MAI_STRICT_MAX, (mai_strict, tipuri)
    assert tip_nul_reparat <= MAI_STRICT_MAX, tip_nul_reparat


@pytest.mark.parametrize("v", incarca()["citire"],
                         ids=lambda v: f"{v['cheie']}-aprobare={v['aprobare']}")
def test_citirea_aprobare_meta_ca_in_lean(m, v):
    """`rulare.aprobare_meta`: lipsă -> ca `aprobare`; boolean -> valoarea; altceva -> eroare."""
    rulare = {"aprobare": v["aprobare"]}
    if v["cheie"] != "absent":
        rulare["aprobare_meta"] = {"true": True, "false": False, "alt": "false"}[v["cheie"]]
    m.scrie([{"id": "a", "tip": "cod", "brief": "x", "iesiri": ["a.txt"], "verificare": "true"}], **rulare)
    if v["rezultat"] is None:
        with pytest.raises(ValueError, match="aprobare_meta"):
            graf.Rulare(m.gfile)
    else:
        assert graf.Rulare(m.gfile).aprobare_meta is v["rezultat"]


def _rulare_cu_plan(m, noduri):
    m.scrie(noduri, aprobare=True, meta="niciodata")
    R = graf.Rulare(m.gfile)
    R.stare["plan_autorizat"] = R.plan_nod_cu_campuri()
    for f in ("scrie_plan_efectiv", "forma", "anunta_fara_verificare", "salveaza", "log"):
        setattr(R, f, lambda *a, **k: None)
    return R


def test_aprobarea_nu_pierde_agenti_autorizati(m):
    """Contraexemplul din Lean (`example` despre `actualizeazaPlan`): `y` a primit legitim agentul lui `x`; omul
    aprobă apoi o schimbare care scoate agentul din `x`. Agentul rămâne autorizat: aceeași cerere pentru `y`
    nu cere iar aprobare."""
    R = _rulare_cu_plan(m, [
        {"id": "x", "brief": "b", "agenti": ["slab"], "iesiri": ["x.txt"], "verificare": "true"},
        {"id": "y", "brief": "b", "agenti": ["mediu"], "iesiri": ["y.txt"], "verificare": "true"}])
    cer_y = [{"actiune": "reia", "nod": "y", "agenti": ["slab"]}]
    assert R.actiuni_peste_plan(cer_y) == []                 # slab e în plan: liber
    R.noduri["y"]["agenti"] = ["slab"]                       # aplicat liber
    R.stare["noduri"] = {i: {"status": "asteapta", "iter": 0, "agenti": []} for i in R.noduri}
    R.stare["meta_in_asteptare"] = {"k": 1, "nod": None, "declansator": "t", "motive": ["x"], "decizie": "aprobat",
                                    "actiuni": [{"actiune": "reia", "nod": "x", "agenti": ["mediu"]}]}
    R.rezolva_meta_asteptata()
    assert R.noduri["x"]["agenti"] == ["mediu"]
    assert R.actiuni_peste_plan(cer_y) == []                 # slab a fost autorizat o dată: rămâne
    assert "slab" in R.stare["agenti_autorizati"]
    assert R.actiuni_peste_plan([{"actiune": "reia", "nod": "y", "agenti": ["tare"]}])   # alții tot cer


def test_scoaterea_unei_dependente_cere_aprobare(m):
    """Un `cvorum` păzit nu are rost dacă `depinde_de` se poate goli liber: scoaterea cere, adăugarea nu."""
    R = _rulare_cu_plan(m, [
        {"id": "a", "brief": "b", "iesiri": ["a.txt"], "verificare": "true"},
        {"id": "c", "brief": "b", "iesiri": ["c.txt"], "verificare": "true"},
        {"id": "b", "brief": "b", "depinde_de": ["a"], "iesiri": ["b.txt"], "verificare": "true"}])
    cere = R.actiuni_peste_plan
    assert cere([{"actiune": "reia", "nod": "b", "depinde_de": []}])
    assert cere([{"actiune": "modifica", "nod": "b", "depinde_de": ["c"]}])      # a scos, c adăugat
    assert not cere([{"actiune": "reia", "nod": "b", "depinde_de": ["a", "c"]}])  # doar adăugare
    assert not cere([{"actiune": "reia", "nod": "b", "depinde_de": ["a"]}])


# ---- atomicitatea lui `aplica_meta`, `null` în liste, escaladare, date personale în brief-uri ----------------------
import yaml  # noqa: E402

NA = {"id": "a", "tip": "mecanic", "brief": "Scrie a.", "iesiri": ["a.txt"], "verificare": "test -f a.txt"}
NB = {"id": "b", "tip": "mecanic", "depinde_de": ["a"], "brief": "Scrie b.", "iesiri": ["b.txt"],
      "verificare": "test -f b.txt"}


def _stare_consecventa(R):
    assert set(R.noduri) == {i for i in R.stare["noduri"] if i != "_sistem"}, "noduri și stare.noduri nu mai coincid"


def test_reia_apoi_sterge_in_aceeasi_intervenție_nu_blocheaza_rularea(m):
    """`[reia b, sterge b]`: `b` ajungea în `resetate` și dispărea din `tot`, iar `tot["b"]` ridica `KeyError` DUPĂ
    `self.noduri = tot`: noduri fără `b`, dar `stare.noduri` cu `b` în așteptare, deci `run` nu mai ieșea."""
    m.fals.meta = [{"decizie": "adapteaza", "motiv": "x", "actiuni": [
        {"actiune": "reia", "nod": "b"}, {"actiune": "sterge", "nod": "b"}]}]
    m.scrie([NA, NB], aprobare=False, meta="mereu")
    assert m.run() == 0
    st = m.stare()
    assert "b" not in st["noduri"] and st["noduri"]["a"]["status"] == "aprobat"


def test_adauga_apoi_sterge_nu_lasa_stare_orfana(m):
    m.scrie([NA, NB], aprobare=False)
    R = graf.Rulare(m.gfile)
    for f in ("scrie_plan_efectiv", "forma", "anunta_fara_verificare", "salveaza", "log"):
        setattr(R, f, lambda *a, **k: None)
    R.aplica_meta([{"actiune": "adauga", "noduri": [{"id": "c", "brief": "c", "depinde_de": ["a"]}]},
                   {"actiune": "sterge", "nod": "c"}], None)
    _stare_consecventa(R)


def test_aplica_meta_e_atomic_la_orice_eroare(m):
    """O eroare oriunde în acțiuni lasă graful, starea și acțiunile neschimbate."""
    m.scrie([NA, NB], aprobare=False)
    R = graf.Rulare(m.gfile)
    for f in ("scrie_plan_efectiv", "forma", "anunta_fara_verificare", "salveaza", "log"):
        setattr(R, f, lambda *a, **k: None)
    inainte = json.dumps([R.noduri, R.stare["noduri"], R.stare["noduri_extra"]], sort_keys=True, default=str)
    nou = {"id": "c", "brief": "c"}
    cu_eroare = [{"actiune": "adauga", "noduri": [nou]}, {"actiune": "modifica", "nod": "zzz"}]
    with pytest.raises(ValueError):
        R.aplica_meta(cu_eroare, None)
    assert json.dumps([R.noduri, R.stare["noduri"], R.stare["noduri_extra"]], sort_keys=True, default=str) == inainte
    assert nou == {"id": "c", "brief": "c"}        # nici nodul din acțiune nu e mutat (`depinde_de` implicit)


@pytest.mark.parametrize("camp", ["agenti", "iesiri", "protejat", "depinde_de", "intrari", "resurse"])
def test_null_unde_se_asteapta_lista_e_refuzat_cu_valueerror(m, camp):
    m.scrie([NA, NB], aprobare=False)
    R = graf.Rulare(m.gfile)
    for f in ("scrie_plan_efectiv", "forma", "anunta_fara_verificare", "salveaza", "log"):
        setattr(R, f, lambda *a, **k: None)
    inainte = json.dumps(R.noduri, sort_keys=True)
    for act in ({"actiune": "reia", "nod": "b", camp: None},
                {"actiune": "adauga", "noduri": [{"id": "c", "brief": "c", camp: None}]}):
        with pytest.raises(ValueError, match="null"):
            R.aplica_meta([act], None)
    assert json.dumps(R.noduri, sort_keys=True) == inainte


def test_escaladare_fals_pozitiv(m):
    """Un nod cu `escaladare: false` nu cere aprobare pentru un `reia` cu alt câmp liber (de ex. `brief` nou);
    cere doar când acțiunea repornește escaladarea (`escaladare` prezent și nu `false`)."""
    R = _rulare_cu_plan(m, [dict(NA, escaladare=False)])
    cere = R.actiuni_peste_plan
    assert cere([{"actiune": "reia", "nod": "a"}]) == []
    assert cere([{"actiune": "reia", "nod": "a", "brief": "alt brief"}]) == []
    assert cere([{"actiune": "reia", "nod": "a", "escaladare": False}]) == []
    assert cere([{"actiune": "reia", "nod": "a", "escaladare": True}])
    assert cere([{"actiune": "reia", "nod": "a", "escaladare": None}])


def _rulare_simpla(m, **rulare):
    m.scrie([NA, NB], aprobare=False, **rulare)
    R = graf.Rulare(m.gfile)
    for f in ("scrie_plan_efectiv", "forma", "anunta_fara_verificare", "salveaza", "log"):
        setattr(R, f, lambda *a, **k: None)
    return R


DP = "Scrie raportul și trimite-l lui ion.popescu@gmail.com."


@pytest.mark.parametrize("actiune", [
    {"actiune": "adauga", "noduri": [{"id": "c", "brief": DP}]},
    {"actiune": "imparte", "nod": "b", "noduri": [{"id": "c", "brief": DP}]},
    {"actiune": "reia", "nod": "b", "brief": DP},
    {"actiune": "modifica", "nod": "b", "brief": DP}])
def test_brief_cu_date_personale_adus_de_meta_e_refuzat(m, actiune):
    R = _rulare_simpla(m)
    inainte = json.dumps([R.noduri, R.stare["noduri"]], sort_keys=True)
    with pytest.raises(ValueError, match="date personale"):
        R.aplica_meta([actiune], None)
    assert json.dumps([R.noduri, R.stare["noduri"]], sort_keys=True) == inainte


def test_brief_cu_date_personale_e_permis_cu_permite_date_personale(m):
    R = _rulare_simpla(m, permite_date_personale=True)
    R.aplica_meta([{"actiune": "reia", "nod": "b", "brief": DP}], None)
    assert R.noduri["b"]["brief"] == DP


def test_fragmentul_plannerului_cu_date_personale_e_respins_cu_mesaj(m):
    m.scrie([dict(NA, id="plan", tip="planner", iesiri=["_graf/graf_nou/plan.yaml"], verificare="true")], aprobare=False)
    R = graf.Rulare(m.gfile)
    for f in ("scrie_plan_efectiv", "forma", "anunta_fara_verificare", "salveaza", "log"):
        setattr(R, f, lambda *a, **k: None)
    frag = R.gd / "graf_nou" / "plan.yaml"
    frag.parent.mkdir(exist_ok=True)
    frag.write_text(yaml.safe_dump([{"id": "c", "brief": DP, "tip": "mecanic"}]), encoding="utf-8")
    mesaj = R.adauga_graf_nou("plan")
    assert mesaj and "date personale" in mesaj and "brief-ul nodului `c`" in mesaj
    assert "c" not in R.noduri and "c" not in R.stare["noduri"]


# ---- `sterge` și `sablon` sub gardă ------------------------------------------------------------------------------


def test_sterge_pe_nod_din_plan_cere_aprobare(m):
    """Meta nu poate scoate fără om un nod din planul aprobat (de ex. cel cu testul de acceptare); un nod care nu e în
    plan (adăugat de Meta) se poate șterge liber, iar `adauga` cere dacă nodul are risc (aici, o ieșire nouă)."""
    R = _rulare_cu_plan(m, [NA, NB])
    cere = R.actiuni_peste_plan
    assert cere([{"actiune": "sterge", "nod": "b"}]) == ["`b`: nod din plan șters"]
    assert cere([{"actiune": "sterge", "nod": "zzz"}]) == []
    assert cere([{"actiune": "adauga", "noduri": [{"id": "c", "brief": "c", "iesiri": ["c.txt"]}]},
                 {"actiune": "sterge", "nod": "c"}]) \
        == ["nod nou `c`"]


def test_aprobarea_unui_sterge_scoate_nodul_si_din_planul_autorizat(m):
    R = _rulare_cu_plan(m, [NA, NB])
    R.stare["noduri"] = {i: {"status": "asteapta", "iter": 0, "agenti": []} for i in R.noduri}
    R.stare["meta_in_asteptare"] = {"k": 1, "nod": None, "declansator": "t", "motive": ["x"], "decizie": "aprobat",
                                    "actiuni": [{"actiune": "sterge", "nod": "b"}]}
    R.rezolva_meta_asteptata()
    assert "b" not in R.noduri and "b" not in R.stare["plan_autorizat"] and "a" in R.stare["plan_autorizat"]


def test_sablon_cu_scriere_directa_cere_aprobare(m):
    """Regula scrisă în `graf/templates` (max_reguli_meta > 0, doza neepuizată) cere aprobare; ce merge doar în
    `reguli_propuse.md` (doza 0 sau epuizată) și regula goală rămân libere."""
    R = _rulare_cu_plan(m, [NA])
    sablon = [{"actiune": "sablon", "rol": "builder", "regula": "Scrie teste."}]
    R.max_reguli_meta = 0
    assert R.actiuni_peste_plan(sablon) == []
    R.max_reguli_meta = 1
    assert R.actiuni_peste_plan(sablon) == ["sablon `builder`: regulă scrisă direct în graf/templates"]
    assert R.actiuni_peste_plan([{"actiune": "sablon", "rol": "builder", "regula": "  "}]) == []
    R.stare["reguli_meta"] = [{"rol": "critic", "regula": "x"}]          # doza e epuizată
    assert R.actiuni_peste_plan(sablon) == []


@pytest.mark.parametrize("permis", [False, True])
def test_regula_sablon_cu_date_personale(m, permis):
    R = _rulare_simpla(m, **({"permite_date_personale": True} if permis else {}))
    act = {"actiune": "sablon", "rol": "builder", "regula": DP}
    if permis:
        R.aplica_meta([act], None)
    else:
        with pytest.raises(ValueError, match="date personale"):
            R.aplica_meta([act], None)


# ---- `rutare` care scoate agenți din lanț -----------------------------------------------------------------------


def test_rutare_care_scoate_agenti_din_lant_cere_aprobare(m):
    """Ocolirea: `rutare critic` cu un singur agent din plan (al builderului) lăsa criticii pe același model cu
    builderul, fără aprobare. Scoaterea unui agent din lanțul curent cere; reordonarea, adăugarea unui agent
    autorizat și revenirea la config (când config include lanțul curent) rămân libere."""
    R = _rulare_cu_plan(m, [dict(NA, agenti=["slab"])])
    cfg = R.cfg["rutare"]["critic"]                    # lanțul curent = cel din config: slab, mediu, tare, jude
    assert "slab" in cfg and len(cfg) >= 3
    cere = R.actiuni_peste_plan
    scoasi = ", ".join(sorted(set(cfg) - {"slab"}))
    assert cere([{"actiune": "rutare", "tip": "critic", "ordine": ["slab"]}]) \
        == [f"rutare `critic`: agenți scoși din lanț {scoasi}"]
    assert cere([{"actiune": "rutare", "tip": "critic", "ordine": list(reversed(cfg))}]) == []        # reordonare
    assert cere([{"actiune": "rutare", "tip": "critic", "ordine": cfg + ["slab"]}]) == []             # nimic scos
    assert cere([{"actiune": "rutare", "tip": "critic", "ordine": []}]) == []                         # = config
    R.sa["_rutare_meta"] = {"critic": ["slab"]}        # lanț deja micșorat (cu aprobare): revenirea la config adaugă
    assert cere([{"actiune": "rutare", "tip": "critic", "ordine": []}])                               # agenți neautorizați
    for rol in ("mecanic", "meta"):                    # la toate rolurile, nu doar la cele de revizie
        lant = R.cfg["rutare"][rol]
        assert cere([{"actiune": "rutare", "tip": rol, "ordine": lant[:1]}]) == (
            [f"rutare `{rol}`: agenți scoși din lanț {', '.join(sorted(lant[1:]))}"] if len(lant) > 1 else [])


def test_invalidarea_consumatorilor_ca_in_lean(rulare):
    R, nume = rulare
    for v in incarca()["reluari"]:
        R.noduri = {f"n{n['i']}": nod_py(n, nume) for n in v["n"]}
        R.stare["noduri_extra"] = []
        coordonator = v["coordonator"]
        stari = {i: "asteapta" for i in R.noduri}
        stari.update({f"n{i}": "aprobat" for i in v["aprobate"]})
        stari.update({f"n{i}": "coordonare" if i == coordonator else "ruleaza" for i in v["active"]})
        R.stare["noduri"] = {i: {"status": status, "iter": 0} for i, status in stari.items()}
        actiuni = [{"actiune": "reia", "nod": "n1"}]
        if v["invalideaza"] is None:
            with pytest.raises(ValueError, match="consumatorul"):
                R.aplica_meta(actiuni, None)
        else:
            R.aplica_meta(actiuni, f"n{coordonator}" if coordonator else None)
        for i in v["invalideaza"] or []:
            stari[f"n{i}"] = "asteapta"
        assert {i: s["status"] for i, s in R.stare["noduri"].items()} == stari


def test_stergerea_yaml_la_resume_ca_in_lean(m):
    definitii = {i: {"id": "a", "brief": str(i), "verificare": "true"} for i in (1, 2)}
    m.scrie([definitii[1]])
    R = graf.Rulare(m.gfile, descopera=False)
    assert R.aplica_meta([{"actiune": "sterge", "nod": "a"}], None)
    R.salveaza()
    for v in incarca()["stergeri"]:
        curenta = v["curenta"]
        m.scrie([definitii[curenta]] if curenta else [])
        reluata = graf.Rulare(m.gfile, resume=True, descopera=False)
        assert ("a" in reluata.stare.get("noduri_sterse", {})) is v["pastreaza"]
        assert ("a" in reluata.noduri) is bool(curenta and not v["pastreaza"])
