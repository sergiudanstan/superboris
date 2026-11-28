"""Legătura dintre demonstrațiile Lean (lean/) și runner (graf/scripts/graf.py).

Fără Lean (rulează mereu):
- `Generat.lean` e scris din `TRANZITII` și `PENDING`: dacă rămâne în urma codului, testul pică;
- dispecerul și `deblocheaza` chiar apelează `decizie_dependente`, funcția modelată în Lean.

Cu `lake` în PATH (altfel sărite, de exemplu în CI):
- proiectul compilează, iar teoremele-cheie depind cel mult de `propext` și `Quot.sound` (fără `sorry`,
  `native_decide` sau axiome proprii);
- modelul Lean calculează exact ca `Rulare.trece` și `decizie_dependente` pe toate cazurile mici (test diferențial);
- o perturbare a fiecărui model (o tranziție nesigură, cvorumul fără așteptare, lanțul fără `prev`) strică
  demonstrația modulului ei, deci demonstrațiile nu trec pe gol.
"""
import ast
import json
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import pytest

RADACINA = Path(__file__).resolve().parent.parent
LEAN = RADACINA / "lean"
GRAF_PY = RADACINA / "graf" / "scripts" / "graf.py"
sys.path.insert(0, str(GRAF_PY.parent))
import graf  # noqa: E402

LAKE = shutil.which("lake")


def toolchain_instalat():
    """Toolchain-ul din lean/lean-toolchain e deja instalat: altfel `lake` ar încerca să-l descarce în test."""
    nume = (LEAN / "lean-toolchain").read_text(encoding="utf-8").strip().replace("/", "--").replace(":", "---")
    elan = Path(os.environ.get("ELAN_HOME", Path.home() / ".elan"))
    return (elan / "toolchains" / nume).is_dir()


cere_lean = pytest.mark.skipif(LAKE is None or not toolchain_instalat(),
                               reason="Lean (lake și toolchain-ul din lean-toolchain) nu e instalat")
AXIOME_PERMISE = {"propext", "Quot.sound"}
TEOREME_CHEIE = 21  # câte `#print axioms` are lean/Superboris/Axiome.lean


# ---------- fără Lean ----------
def test_generat_corespunde_codului():
    r = subprocess.run([sys.executable, str(LEAN / "genereaza.py"), "--verifica"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_generatorul_vede_o_schimbare_in_cod(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("genereaza", LEAN / "genereaza.py")
    gen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gen)
    vechi = '"asteapta": {"ruleaza", "blocat", "esuat"}'
    text = GRAF_PY.read_text(encoding="utf-8")
    assert vechi in text
    copie = tmp_path / "graf.py"
    copie.write_text(text.replace(vechi, '"asteapta": {"ruleaza", "blocat", "esuat", "aprobat"}'), encoding="utf-8")
    monkeypatch.setattr(gen, "GRAF", copie)
    assert gen.text() != (LEAN / "Superboris" / "Generat.lean").read_text(encoding="utf-8")


def apeluri_decizie(sursa):
    """Metodele din `Rulare` care folosesc rezultatul lui `decizie_dependente`: îl atribuie (`decizie = …`) sau îl
    compară direct (`… != "blocheaza"`). Un apel al cărui rezultat e ignorat nu contează."""
    clasa = next(n for n in ast.parse(sursa).body if isinstance(n, ast.ClassDef) and n.name == "Rulare")

    def e_apel(x):
        return isinstance(x, ast.Call) and getattr(x.func, "id", None) == "decizie_dependente"

    def foloseste(m):
        noduri = list(ast.walk(m))
        if any(isinstance(x, ast.Compare) and (e_apel(x.left) or any(e_apel(c) for c in x.comparators))
               for x in noduri):
            return True  # `decizie_dependente(...) != "blocheaza"`
        variabile = {t.id for x in noduri if isinstance(x, ast.Assign) and e_apel(x.value)
                     for t in x.targets if isinstance(t, ast.Name)}
        # `decizie = decizie_dependente(...)`, apoi `decizie` chiar comparată
        return any(isinstance(x, ast.Compare) and isinstance(x.left, ast.Name) and x.left.id in variabile for x in noduri)
    return {m.name for m in clasa.body if isinstance(m, ast.FunctionDef) and foloseste(m)}


def test_dispecerul_si_deblocarea_folosesc_functia_modelata():
    assert {"run_o_data", "deblocheaza"} <= apeluri_decizie(GRAF_PY.read_text(encoding="utf-8"))


def test_garda_vede_un_dispecer_care_ocoleste_functia():
    sursa = GRAF_PY.read_text(encoding="utf-8")
    apel = "decizie = decizie_dependente(deps, k)"
    assert sursa.count(apel) == 1
    stricat = sursa.replace(apel, 'decizie = "porneste" if all(d == "aprobat" for d in deps) else "asteapta"')
    assert "run_o_data" not in apeluri_decizie(stricat)
    ignorat = sursa.replace(apel, 'decizie_dependente(deps, k)\n                    decizie = "porneste"')
    assert "run_o_data" not in apeluri_decizie(ignorat)  # apelul al cărui rezultat e ignorat nu ajunge
    nefolosit = sursa.replace(apel, 'rezultat = decizie_dependente(deps, k)\n                    decizie = "porneste"')
    assert "run_o_data" not in apeluri_decizie(nefolosit)  # atribuit unei variabile pe care nu o compară nimeni


# ---------- comportamentul codului, așa cum îl descriu teoremele (fără Lean) ----------
def _rulare_goala(noduri, stari):
    R = graf.Rulare.__new__(graf.Rulare)
    R.lock = threading.RLock()
    R.noduri = noduri
    R.stare = {"noduri": {i: {"status": s} for i, s in stari.items()}}
    R.log = lambda *a, **k: None
    return R


@pytest.mark.parametrize("dep,k,deblocat", [
    (["asteapta"], None, True),                  # dependența reprogramată: nodul iese din `blocat`
    (["esuat"], None, False),                    # tot eșuată: rămâne blocat
    (["aprobat", "esuat", "asteapta"], 2, True),  # cvorum 2, o dependență din nou în lucru: mai are șansă
    (["aprobat", "esuat", "esuat"], 2, False),    # cvorum 2, toate încheiate, una aprobată: fără șansă
    # (o dependență `blocat` fără dependențe proprii ar fi eliberată ea însăși de `deblocheaza`)
])
def test_deblocheaza_elibereaza_exact_cand_dispecerul_nu_ar_bloca(dep, k, deblocat):
    # `cvorum_blocheaza_doar_fara_sansa`, `fara_cvorum_blocheaza_iff`, `deblocare_consecventa` din Cvorum.lean
    deps = {f"d{j}": s for j, s in enumerate(dep)}
    nod = {"depinde_de": list(deps), **({"cvorum": k} if k else {})}
    R = _rulare_goala({**{d: {} for d in deps}, "x": nod}, {**deps, "x": "blocat"})
    R.deblocheaza()
    assert (R.stare["noduri"]["x"]["status"] == "asteapta") is deblocat


def test_deblocheaza_merge_pana_la_punctul_fix():
    # `x` depinde de `b`, `b` de `d`; `x` e parcurs înaintea lui `b`: e nevoie de a doua trecere
    noduri = {"x": {"depinde_de": ["b"]}, "b": {"depinde_de": ["d"]}, "d": {}}
    R = _rulare_goala(noduri, {"x": "blocat", "b": "blocat", "d": "asteapta"})
    R.deblocheaza()
    assert R.stare["noduri"]["x"]["status"] == R.stare["noduri"]["b"]["status"] == "asteapta"


def test_o_dependenta_blocata_tine_nodul_blocat_fara_cvorum():
    # `fara_cvorum_blocheaza_iff`: `blocat` blochează ca și `esuat`, nu doar `esuat`
    noduri = {"x": {"depinde_de": ["b"]}, "b": {"depinde_de": ["e"]}, "e": {}}
    R = _rulare_goala(noduri, {"x": "blocat", "b": "blocat", "e": "esuat"})
    R.deblocheaza()
    assert R.stare["noduri"]["x"]["status"] == "blocat"


def _jurnal(tmp_path, n=3):
    """Un jurnal scris ca de `Rulare.log`: fiecare `prev` e hash-ul rândului de dinainte."""
    linii, prev = [], graf.ZERO
    for j in range(n):
        rand = json.dumps({"t": "2026-11-27T10:00:00", "nod": "a", "ev": f"e{j}", "prev": prev}, ensure_ascii=False)
        linii.append(rand)
        prev = graf.hash_rand(rand)
    f = tmp_path / "evenimente.jsonl"
    f.write_text("\n".join(linii) + "\n", encoding="utf-8")
    return f, linii


def _rescrie(f, linii, i):
    o = json.loads(linii[i])
    o["ev"] = "rescris"  # același `prev`
    noi = list(linii)
    noi[i] = json.dumps(o, ensure_ascii=False)
    f.write_text("\n".join(noi) + "\n", encoding="utf-8")


def test_jurnalul_se_poarta_ca_teoremele_despre_ancora(tmp_path):
    f, linii = _jurnal(tmp_path)
    ancora = {"linii": 3, "h": graf.hash_rand(linii[2])}
    assert graf.verifica_lant(f, ancora)[0]                       # `log_pastreaza_lantul`
    _rescrie(f, linii, 2)
    assert graf.verifica_lant(f)[0]                               # `ultimul_rand_nu_e_prins_fara_ancora`
    assert not graf.verifica_lant(f, ancora)[0]                   # `cu_ancora_modificare_prinsa` (rândul n)
    assert graf.verifica_lant(f, {"linii": 2, "h": graf.hash_rand(linii[1])})[0]  # `dupa_ancora_nu_e_prins`


def test_jurnalul_prinde_coada_taiata_sub_ancora(tmp_path):
    f, linii = _jurnal(tmp_path, n=4)
    ancora = {"linii": 4, "h": graf.hash_rand(linii[3])}
    for pastrate in (3, 2, 1):  # `ancora_peste_lungime_respinsa`: orice tăiere sub ancoră, nu doar una
        f.write_text("\n".join(linii[:pastrate]) + "\n", encoding="utf-8")
        assert not graf.verifica_lant(f, ancora)[0], pastrate


def test_deblocheaza_se_opreste_cand_trece_refuza():
    noduri = {"x": {"depinde_de": ["d"]}, "d": {}}
    R = _rulare_goala(noduri, {"x": "blocat", "d": "asteapta"})
    apeluri = []

    def refuza(nid, status, **_):
        apeluri.append(nid)
        if len(apeluri) > 50:
            raise AssertionError("deblocheaza se învârte după un refuz")
        return False
    R.trece = refuza
    R.deblocheaza()
    assert R.stare["noduri"]["x"]["status"] == "blocat"


def test_jurnalul_prinde_ultimul_rand_rescris_fara_prev(tmp_path):
    f, linii = _jurnal(tmp_path)
    o = json.loads(linii[2])
    del o["prev"]  # rescris ca un rând „vechi”, după ce lanțul a început
    f.write_text("\n".join(linii[:2] + [json.dumps(o, ensure_ascii=False)]) + "\n", encoding="utf-8")
    assert not graf.verifica_lant(f)[0]


def test_jurnalul_prinde_un_rand_din_mijloc(tmp_path):
    f, linii = _jurnal(tmp_path)
    _rescrie(f, linii, 1)
    assert not graf.verifica_lant(f)[0]                           # `modificare_prinsa`


# ---------- cu Lean ----------
def _lake(*args, cwd=LEAN, timeout=600):
    return subprocess.run([LAKE, *args], cwd=cwd, capture_output=True, text=True, timeout=timeout)


def axiome_nepermise(iesire):
    """{teoremă: axiome din afara celor permise}, din ieșirea lui `#print axioms`."""
    rau = {}
    for nume, ax in re.findall(r"'([^']+)' depends on axioms: \[([^\]]*)\]", iesire):
        extra = {a.strip() for a in ax.split(",")} - AXIOME_PERMISE
        if extra:
            rau[nume] = extra
    return rau


def test_verificatorul_de_axiome_prinde_sorry():
    assert axiome_nepermise("'T' depends on axioms: [propext, sorryAx]") == {"T": {"sorryAx"}}
    assert axiome_nepermise("'T' depends on axioms: [Lean.ofReduceBool]") == {"T": {"Lean.ofReduceBool"}}
    assert axiome_nepermise("'T' depends on axioms: [propext, Quot.sound]\n'U' does not depend on any axioms") == {}


_ENV_LEAN = None
_BUILD_OK = None
_LAKE_ORIG = _lake


def _lake(*args, cwd=LEAN, timeout=600):
    global _BUILD_OK
    if args == ("build",) and cwd == LEAN:
        if _BUILD_OK is None:
            _BUILD_OK = _LAKE_ORIG("build", cwd=LEAN, timeout=timeout)
        return _BUILD_OK
    return _LAKE_ORIG(*args, cwd=cwd, timeout=timeout)


def _lean_direct(fisier):
    global _ENV_LEAN
    if _ENV_LEAN is None:
        r = _lake("env", "sh", "-c", 'python3 -c "import os,json; print(json.dumps(dict(os.environ)))"')
        _ENV_LEAN = json.loads(r.stdout) if r.returncode == 0 else None
    if _ENV_LEAN:
        return subprocess.run(["lean", fisier], cwd=LEAN, env=_ENV_LEAN, capture_output=True, text=True, timeout=600)
    return _lake("env", "lean", fisier)


@cere_lean
def test_lean_compileaza_si_foloseste_doar_axiomele_nucleului():
    import concurrent.futures
    r = _lake("build")
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-3000:]
    # fiecare fișier compilat din nou (build-ul din cache nu reafișează avertismentul): niciun `sorry`, nici într-o lemă
    fisiere = sorted((LEAN / "Superboris").glob("*.lean"))
    _lean_direct("Superboris/Axiome.lean")  # inițializează _ENV_LEAN o dată
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(fisiere)) as ex:
        rez = dict(zip(fisiere, ex.map(lambda f: _lean_direct(f"Superboris/{f.name}"), fisiere)))
    for f, c in rez.items():
        assert c.returncode == 0 and "sorry" not in c.stdout + c.stderr, (f.name, (c.stdout + c.stderr)[-1500:])
    a = rez[LEAN / "Superboris" / "Axiome.lean"]
    assert a.returncode == 0, a.stdout[-2000:] + a.stderr[-2000:]
    verificate = re.findall(r"^'([^']+)' (?:depends on axioms|does not depend on any axioms)", a.stdout, re.M)
    assert len(verificate) == TEOREME_CHEIE, verificate
    assert axiome_nepermise(a.stdout) == {}


@cere_lean
def test_enunturile_teoremelor_cheie_sunt_cele_fixate():
    assert _lake("build").returncode == 0
    r = _lean_direct("Superboris/Enunturi.lean")
    assert r.returncode == 0 and "error" not in r.stdout, r.stdout[-2000:] + r.stderr[-2000:]


def _trece_python(vechi, nou):
    R = graf.Rulare.__new__(graf.Rulare)
    R.lock = threading.RLock()
    R.stare = {"noduri": {"x": {"status": vechi}}}
    R.log = lambda *a, **k: None
    return R.trece("x", nou)


@cere_lean
def test_modelul_lean_calculeaza_ca_runnerul():
    assert _lake("build").returncode == 0
    r = _lean_direct("Superboris/Diferential.lean")
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    randuri = [l.split(" ") for l in r.stdout.splitlines() if l[:2] in ("P ", "D ")]
    perechi = [x for x in randuri if x[0] == "P"]
    decizii = [x for x in randuri if x[0] == "D"]
    assert len(perechi) == 36 and len(decizii) == 259 * 5
    for _, vechi, nou, rez in perechi:
        assert _trece_python(vechi, nou) == (rez == "true"), (vechi, nou)
    for _, deps, k, rez in decizii:
        lista = deps.split(",") if deps else []
        assert graf.decizie_dependente(lista, None if k == "-" else int(k)) == rez, (lista, k)


PERTURBARI = [
    # (modulul care trebuie să pice, fișierul, textul din model, înlocuirea)
    ("Tranzitii", "Generat.lean", "  | .asteapta => [.blocat, .esuat, .ruleaza]",
     "  | .asteapta => [.aprobat, .blocat, .esuat, .ruleaza]"),          # o tranziție nesigură în tabel
    ("Cvorum", "Cvorum.lean", "    if deps.any pending then .asteapta",
     "    if false then .asteapta"),                                       # cvorumul fără așteptarea dependențelor
    ("Jurnal", "Jurnal.lean", "  | p, r :: rs => r.prev == p && lantDela H (H r) rs",
     "  | p, r :: rs => lantDela H (H r) rs"),                             # verificarea care uită de `prev`
    ("Jurnal", "Jurnal.lean", "  lantValid H zero l && decide (n ≤ l.length) && capat H zero (l.take n) == h",
     "  lantValid H zero l && decide (n ≤ l.length)"),                     # ancora care nu mai compară hash-ul
    ("Jurnal", "Jurnal.lean", "  lantValid H zero l && decide (n ≤ l.length) && capat H zero (l.take n) == h",
     "  lantValid H zero l && capat H zero (l.take n) == h"),              # ancora care nu mai vede coada tăiată
    ("Cvorum", "Generat.lean", "  | .ruleaza => true", "  | .ruleaza => false"),  # `ruleaza` scos din PENDING
    ("Cvorum", "Cvorum.lean", "    else if deps.any (fun d => d == .esuat || d == .blocat) then .blocheaza\n    else .asteapta",
     "    else if deps.any (fun d => d == .esuat || d == .blocat) then .asteapta\n    else .blocheaza"),  # fără cvorum, inversat
]


@cere_lean
@pytest.mark.parametrize("modul,fisier,vechi,nou", PERTURBARI, ids=["Tranzitii", "Cvorum", "Jurnal-prev", "Jurnal-ancora", "Jurnal-coada", "Pending", "Fara-cvorum"])
def test_perturbarea_modelului_strica_demonstratia(tmp_path, modul, fisier, vechi, nou):
    copie = tmp_path / "lean"
    shutil.copytree(LEAN, copie, ignore=shutil.ignore_patterns(".lake"))
    f = copie / "Superboris" / fisier
    text = f.read_text(encoding="utf-8")
    assert text.count(vechi) == 1, vechi
    f.write_text(text.replace(vechi, nou), encoding="utf-8")
    r = _lake("build", cwd=copie)
    iesire = r.stdout + r.stderr
    assert r.returncode != 0 and f"- Superboris.{modul}" in iesire, iesire[-2000:]
    for altul in {"Tranzitii", "Cvorum", "Jurnal"} - {modul}:
        assert f"- Superboris.{altul}" not in iesire, altul  # pică doar demonstrația modelului perturbat
