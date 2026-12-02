"""Verificarea automată a unui nod, după poarta lui: proprietăți formale (`formal`) și mutanți (`mutanti`).

Fiecare strat are o parte deterministă, în cod, care nu poate fi convinsă, și una de agent, din afara builderului:
- formal: un verificator formal (lanțul `critic`, alt agent decât builderul) scrie invarianții, pre- și postcondițiile
  în `_graf/formal/<nod>/proprietati.md` și le codifică în `test_prop_*.py`; runner-ul le rulează, împreună cu
  analiza statică disponibilă. O proprietate picată respinge lucrarea, cu contraexemplul în feedback. Proprietățile
  se îngheață (`.inghetat/`) imediat ce le scrie verificatorul: o relaxare sau o ștergere ulterioară e restaurată și
  respinsă; proprietăți noi vin doar după o schimbare Meta a nodului (`formal_dezghetat`).
- mutanți: runner-ul schimbă câte un operator în ieșirile de cod (`+`/`-`, `<`/`<=`, `==`/`!=`, `and`/`or`,
  `True`/`False`, un `return` scos, o constantă +1) și rulează verificarea nodului pe fiecare mutant, în paralel, în
  copii temporare. Sub prag, nodul e respins, cu mutanții supraviețuitori.

  graf.py formal  <graf.yaml> <nod>   proprietățile și analiza statică (exit 0 / 1)
  graf.py mutanti <graf.yaml> <nod>   scorul mutanților față de prag (exit 0 / 1)

Fără pachete obligatorii: hypothesis, z3, mypy, pyright și node se folosesc doar dacă există; altfel rămâne rezerva
stdlib (generator cu sămânță fixă, `py_compile`), iar evenimentul spune ce lipsea.

Limite cunoscute:
- folderul de lucru e primul pe `sys.path` (intenționat, ca un livrabil `calendar.py` să fie cel testat), deci un modul
  al builderului cu nume de bibliotecă standard poate umbri biblioteca standard într-o proprietate;
- fără sandbox, un builder care rulează cod poate rescrie și jurnalul: înghețarea apără de greșeli, nu de un
  adversar cu drepturile utilizatorului;
- mediul curățat scoate secretele după nume (`mediu_curat`); un secret într-o variabilă cu alt nume rămâne vizibil.
"""
import ast
import concurrent.futures
import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

COD = (".py", ".js", ".mjs", ".cjs")
TIMEOUT_PROP = 300       # secunde pentru un fișier de proprietăți
PRAG, MAX = 0.8, 40      # implicit pentru `mutanti`
# argumentele cu nume ale căror constante nu se mută: schimbarea lor nu se vede în rezultat (`reverse=`, `ndigits=`
# și restul se mută)
FLAGURI_INERTE = {"exist_ok", "parents", "missing_ok", "ignore_errors", "flush", "indent", "ensure_ascii",
                  "sort_keys", "encoding", "errors", "daemon"}
# variabilele de mediu cu secrete: nu ajung la procesele pornite aici (o proprietate scrisă de agent le-ar putea
# tipări în feedbackul altor agenți); numele se compară fără deosebire de majuscule
SECRETE_CONTINE = ("KEY", "TOKEN", "SECRET", "PASSWORD", "PASSWD", "CREDENTIAL", "AUTH")
SECRETE_INCEPE = ("AWS_", "GH_", "GITHUB_", "ANTHROPIC", "OPENAI", "GEMINI", "GOOGLE_APPLICATION", "AZURE_", "MISTRAL",
                  "DASHSCOPE", "XAI")
IGNORA_COPIE = {".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}


def mediu_curat(env=None):
    """Mediul procesului (sau `env`) fără variabilele cu secrete; PATH, HOME, LANG, LC_*, TMPDIR, PYTHON* rămân."""
    return {k: v for k, v in (os.environ if env is None else env).items()
            if not any(x in k.upper() for x in SECRETE_CONTINE) and not k.upper().startswith(SECRETE_INCEPE)}


def unelte():
    """Uneltele opționale găsite pe mașină: {nume: cale sau True}. Lipsa lor nu oprește nimic."""
    u: dict[str, object] = {x: shutil.which(x) for x in ("mypy", "pyright", "node")}
    # hypothesis și z3 se caută cu `python -I`, ca proprietățile: ce vede doar runner-ul (PYTHONPATH, site-ul
    # utilizatorului) nu le e disponibil
    r = _ruleaza([sys.executable, "-I", "-c", "import importlib.util as u; print(*[x for x in ('hypothesis', 'z3') "
                  "if u.find_spec(x)])"], None, timeout=60)
    u.update({x: True for x in (r.stdout.split() if r.returncode == 0 else [])})
    return {k: v for k, v in u.items() if v}


def e_test(rel):
    p = Path(rel)
    n = p.name
    return (n.startswith("test_") or n.endswith(("_test.py", ".test.js", ".spec.js", ".test.mjs", ".spec.mjs"))
            or bool({"tests", "test", "__tests__"} & set(p.parts[:-1])))


def _g(R):
    """Modulul runner-ului (`graf` în teste, `__main__` la linia de comandă)."""
    return sys.modules[type(R).__module__]


def _lista_iesiri(R, n):
    return [str(x) for x in _g(R).lista(n.get("iesiri"))]


def _iesiri(R, n, cu_stramosi):
    # doar dependențele directe (revizia PR #45): testele unui nod nu au de ce să acopere codul strămoșilor indirecți
    noduri = [n] + ([R.noduri[i] for i in _g(R).lista(n.get("depinde_de")) if i in R.noduri] if cu_stramosi else [])
    return [x for m in noduri for x in _lista_iesiri(R, m)]


def fisiere_cod(R, n, cu_stramosi=False):
    """Ieșirile de cod (Python, JS) care nu sunt teste, existente în folderul de lucru al nodului."""
    w = R.dir_lucru(n["id"])
    return sorted(x for x in R.fisiere_iesiri(w, _iesiri(R, n, cu_stramosi)) if x.endswith(COD) and not e_test(x))


def are_teste(R, n):
    w = R.dir_lucru(n["id"])
    return any(e_test(x) and x.endswith(COD) for x in R.fisiere_iesiri(w, _lista_iesiri(R, n)))


def formal_activ(R, n):
    """`formal: true|false` pe nod câștigă; altfel implicit la nodurile `cod` cu ieșiri Python sau JS."""
    if n.get("formal") is not None:
        return bool(n["formal"])
    return bool(R.automat.get("formal", True)) and n.get("tip") == "cod" and any(
        str(x).endswith(COD) and not e_test(x) for x in _lista_iesiri(R, n))


# fișierele randate: un nod de cod care le produce desenează, iar mutanții lui schimbă culori și grosimi (0.7.5)
RANDATE = (".mp4", ".mov", ".webm", ".mkv", ".avi", ".gif", ".pdf", ".png", ".jpg", ".jpeg", ".webp", ".svg")


def randeaza(R, n):
    return any(str(x).lower().endswith(RANDATE) for x in _lista_iesiri(R, n))


def mutanti_impliciti(R, n):
    return bool(R.automat.get("mutanti", True)) and (
        str(n["id"]).startswith("teste_") or (n.get("tip") == "cod" and are_teste(R, n)))


def config_mutanti(R, n):
    """{prag, max, fisiere} sau None. Implicit la nodurile `teste_*` și `cod` cu teste, care au o verificare, în afară
    de nodurile care randează (film, PDF, imagine): acolo doar cu `mutanti` cerut explicit."""
    v = n.get("mutanti")
    if v is False or not n.get("verificare"):
        return None
    if v is None:
        if not mutanti_impliciti(R, n) or randeaza(R, n):
            return None
    c = v if isinstance(v, dict) else {}
    return {"prag": float(c.get("prag", PRAG)), "max": int(c.get("max", MAX)), "fisiere": c.get("fisiere")}


# ---------- 1. verificarea formală ----------
def dir_formal(R, nid):
    return R.gd / "formal" / str(nid)


def proprietati(d):
    return sorted(d.glob("test_prop_*.py"))


def agent_formal(R, nid, n, builder, nr):
    """Verificatorul formal scrie proprietățile, o dată pe nod (cât timp lipsesc). Alt agent decât builderul, din
    lanțul `critic`, cu regula de familie a criticilor (`politica.critic_alt_model`)."""
    d = dir_formal(R, nid)
    if starea_formala(R, nid)["scris"]:  # scrise o dată: o ștergere e restaurată și respinsă de `formal`
        return True
    # ce e în folder fără `formal_scris` în jurnal nu e al verificatorului (de exemplu, scris de builder): se golește
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True, exist_ok=True)
    brief, gata = R.gd / "briefs" / f"{nid}.formal.{nr}.md", R.semn(f"{nid}~formal.{nr}")
    rasp = R.gd / "raspunsuri" / f"{nid}.formal.{nr}.md"
    u = unelte()
    g = _g(R)
    g.scrie_pentru_agenti(brief, R.sablon(
        "brief_formal.md", ID=nid, DIR=R.dir_lucru(nid), BUILDER=builder, SARCINA=R.text_brief(n),
        IESIRI=", ".join(fisiere_cod(R, n)) or ", ".join(_lista_iesiri(R, n)), FORMAL=d, RASPUNS=rasp, GATA=gata,
        CONTRACT=", ".join(str(x) for x in n.get("protejat", [])) or "(niciun fișier protejat)",
        ANALIZA=R.ref_analiza("critic"), PE_WINDOWS=R.pe_windows(nid),
        UNELTE=", ".join(k for k in ("hypothesis", "z3") if k in u) or "niciuna (folosește generatorul stdlib cu sămânță fixă)",
        COMANDA=f"{g.comanda_exe(sys.executable)} {g.cale_cmd(g.SCRIPT)} formal {g.cale_cmd(R.gfile)} {nid}"))
    rasp.unlink(missing_ok=True)
    cs = R.executa(f"{nid}~formal", n, "critic", brief, gata, exclude={builder},
                   fara_familii=R.familii_critic({R.familie(builder)}), produs=[d / "proprietati.md"])
    if not cs:
        R.log(nid, "formal_fara_agent")
        return False
    R.elibereaza(cs[2])
    if not proprietati(d):   # doar `proprietati.md`: nu se loghează `formal_scris`, verificatorul e chemat din nou
        return True          # (folderul se golește la fiecare chemare), iar builderul nu-și scrie proprietăți
    R.log(nid, "formal_scris", agent=cs[0], builder=builder, fisiere=[f.name for f in proprietati(d)])
    ingheata(R, nid)  # de acum builderul nu le mai poate relaxa: o schimbare e restaurată și respinsă
    return True


def _sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def ingheata(R, nid):
    """Copia proprietăților, luată cum le-a scris verificatorul (și, dacă lipsea, la aprobare). Hash-urile copiei
    intră în jurnal: o copie schimbată odată cu originalul se vede (`formal`)."""
    d = dir_formal(R, nid)
    if not proprietati(d) or (d / ".inghetat").exists():
        return
    (d / ".inghetat").mkdir()
    for f in [d / "proprietati.md"] + proprietati(d):
        if f.exists():
            shutil.copyfile(f, d / ".inghetat" / f.name)
    R.log(nid, "formal_inghetat", hashuri={f.name: _sha(f) for f in sorted((d / ".inghetat").iterdir())})


def starea_formala(R, nid):
    """Din jurnal, după ultimul `formal_dezghetat` al nodului: {scris: verificatorul a scris proprietățile,
    hashuri: ale ultimei înghețări sau None}."""
    scris, hashuri = False, None
    for e in _g(R).evenimente_jurnal(R.gd / "log" / "evenimente.jsonl"):
        if e.get("nod") != nid:
            continue
        if e.get("ev") == "formal_dezghetat":
            scris, hashuri = False, None
        elif e.get("ev") == "formal_scris":
            scris = True
        elif e.get("ev") == "formal_inghetat" and "hashuri" in e:
            hashuri = e["hashuri"]
    return {"scris": scris, "hashuri": hashuri}


def copie_schimbata(R, nid):
    """Fișierele copiei înghețate care nu mai au hash-ul din jurnal (ultimul `formal_inghetat` al nodului). O copie
    ștearsă se reface din original doar dacă originalul are exact hash-urile din jurnal; altfel e „schimbată”."""
    d = dir_formal(R, nid)
    i, h = d / ".inghetat", starea_formala(R, nid)["hashuri"]
    if not h:
        return []
    if not i.is_dir():
        if all((d / k).is_file() and _sha(d / k) == v for k, v in h.items()):
            i.mkdir()
            for k in h:
                shutil.copyfile(d / k, i / k)
            return []
        return sorted(h)
    if i.is_symlink():
        return sorted(h)
    # o legătură sau un nume care nu e fișier obișnuit nu e copie: conținutul ei se poate schimba pe ascuns
    acum = {f.name: _sha(f) if f.is_file() and not f.is_symlink() else "!" for f in i.iterdir()}
    return sorted(k for k in set(h) | set(acum) if h.get(k) != acum.get(k))


def restaureaza_inghetate(d):
    """Fișierele înghețate schimbate sau șterse (și proprietățile noi) revin la copie. Întoarce numele lor."""
    i = d / ".inghetat"
    if not i.is_dir():
        return []
    atinse = []
    for c in sorted(i.iterdir()):
        f = d / c.name
        if f.is_symlink() or not f.exists() or f.read_bytes() != c.read_bytes():
            if f.is_symlink():   # `copyfile` ar scrie prin legătură, în fișierul ei țintă
                f.unlink()
            shutil.copyfile(c, f)
            atinse.append(c.name)
    for f in proprietati(d):
        if not (i / f.name).exists():
            f.unlink()
            atinse.append(f.name)
    return atinse


def analiza_statica(w, fisiere, u):
    """(ok, text, lipsă). Respinge doar sintaxa: `py_compile` pe Python, `node --check` pe JS. mypy sau pyright,
    când există, doar raportează: fără configurația proiectului (pachete din alt mediu, tipuri opționale) ar respinge
    cod corect pe care builderul nu-l poate repara."""
    py = [f for f in fisiere if f.endswith(".py")]
    js = [f for f in fisiere if f.endswith((".js", ".mjs", ".cjs"))]
    ok, L, lipsa = True, [], []
    if py:
        r = _ruleaza([sys.executable, "-B", "-m", "py_compile", *py], w)
        if r.returncode:
            ok = False
            L.append(f"`py_compile` (exit {r.returncode}):\n{_coada(r.stdout + r.stderr)}")
        if u.get("mypy"):
            cmd = [u["mypy"], "--ignore-missing-imports", "--no-color-output", "--no-error-summary", *py]
        elif u.get("pyright"):
            cmd = [u["pyright"], *py]
        else:
            cmd = None
            lipsa.append("mypy/pyright (doar py_compile)")
        if cmd and ok:
            r = _ruleaza(cmd, w)
            L.append(f"`{Path(cmd[0]).name}` (exit {r.returncode}, doar raportat, nu respinge):\n"
                     f"{_coada(r.stdout + r.stderr)}" if r.returncode else f"`{Path(cmd[0]).name}`: fără erori")
    if js:
        if u.get("node"):
            for f in js:
                r = _ruleaza([u["node"], "--check", f], w)
                if r.returncode:
                    ok = False
                    L.append(f"`node --check {f}` (exit {r.returncode}):\n{_coada(r.stdout)}")
            if ok:
                L.append("`node --check`: fără erori")
        else:
            lipsa.append("node (JS fără analiză statică)")
    return ok, "\n".join(L), lipsa


def _ruleaza(cmd, cwd, timeout=TIMEOUT_PROP, env=None):
    """Singurul loc în care verificare.py pornește un proces: mereu cu mediul curățat de secrete. (Verificarea
    nodului, comanda utilizatorului, o rulează `graf.py` și nu trece pe aici.)"""
    try:
        return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                              timeout=timeout, env=mediu_curat(env), stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(cmd, 124, f"a depășit {timeout} s", "")
    except OSError as e:
        return subprocess.CompletedProcess(cmd, 127, f"nu pornește: {e}", "")


def _coada(text, n=30):
    return "```\n" + "\n".join((text or "").strip().splitlines()[-n:]) + "\n```"


# Învelitorul unei proprietăți. Exit 0 nu ajunge: codul builderului (`os._exit(0)`, `sys.exit(0)` la import) ieșe
# curat înainte de aserțiuni. Proprietatea trece doar dacă ajunge la capăt și tipărește marcajul rulării, un token
# generat de runner, dat prin mediu și scos din el înainte de orice import. Funcțiile `test_*` de la nivelul
# modulului (stil pytest) se apelează aici. Un fișier fără funcții `test_*`, `assert`, `raise` sau `exit` e gol.
# Un `test_*` decorat (`@given` din hypothesis) primește argumentele de la decorator: se cheamă fără ele.
RULEAZA_PROP = ("import runpy, sys, random, importlib, os, ast, inspect\n"
                "tok = os.environ.pop('GRAF_MARCAJ', '')\n"
                "for x in ('hypothesis', 'z3'):\n"
                "    try: importlib.import_module(x)\n"
                "    except ImportError: pass\n"
                "f, w = sys.argv[1], sys.argv[2]; sys.argv = [f]; sys.path.insert(0, w)\n"
                "arb = ast.parse(open(f, encoding='utf-8').read())\n"
                "if not any(isinstance(x, (ast.Assert, ast.Raise)) or (isinstance(x, ast.FunctionDef) and "
                "x.name.startswith('test_')) or (isinstance(x, ast.Call) and getattr(x.func, 'id', getattr("
                "x.func, 'attr', '')) in ('exit', 'quit', '_exit')) for x in ast.walk(arb)):\n"
                "    print('proprietate goală: niciun assert, raise, exit sau test_* în fișier'); sys.exit(3)\n"
                "for x in arb.body:\n"
                "    if isinstance(x, ast.ClassDef) and x.name.startswith('Test') or isinstance(x, ast.AsyncFunctionDef) "
                "and x.name.startswith('test_'):\n"
                "        print(f'proprietate nesuportată: {x.name} (clasă Test* sau async test_*) nu s-ar rula; scrie funcții "
                "test_* simple sau un bloc __main__'); sys.exit(3)\n"
                "    if isinstance(x, ast.FunctionDef) and x.name.startswith('test_') and not x.decorator_list and ("
                "len(x.args.posonlyargs) + len(x.args.args) > len(x.args.defaults) or None in x.args.kw_defaults):\n"
                "        print(f'proprietate nesuportată: {x.name} cere parametri fără valoare implicită (fixturi pytest)'); "
                "sys.exit(3)\n"
                "g = runpy.run_path(f, run_name='__main__')\n"
                "for k, v in list(g.items()):\n"
                "    if inspect.isclass(v) and (k.startswith('Test') or 'unittest' in sys.modules and issubclass(v, "
                "sys.modules['unittest'].TestCase)) or k.startswith('test_') and (inspect.iscoroutinefunction(v) or "
                "inspect.isgeneratorfunction(v) or inspect.isasyncgenfunction(v)):\n"
                "        print(f'proprietate nesuportată: {k} (clasă Test* sau unittest.TestCase, test_* async sau generator) "
                "nu s-ar rula'); sys.exit(3)\n"
                "    if k.startswith('test_') and inspect.isfunction(v): v()\n"
                "print(); print(tok)")


def formal(R, n):
    """Partea deterministă: (ok, text, detalii). Restaurează întâi proprietățile înghețate și relaxate."""
    nid, u = n["id"], unelte()
    d, w = dir_formal(R, nid), R.dir_lucru(nid)
    schimbate = copie_schimbata(R, nid)
    if schimbate:
        return False, (f"Copia înghețată a proprietăților formale nu mai e cea din jurnal: {', '.join(schimbate)}. "
                       "Proprietățile nu se pot restaura; nodul se reia doar cu un verificator formal nou "
                       "(Meta: `reia` cu brief nou)."), {"copie_schimbata": schimbate}
    atinse = restaureaza_inghetate(d)
    if atinse:
        return False, (f"Proprietățile formale sunt înghețate de la aprobare, iar {', '.join(atinse)} fusese schimbat. "
                       "Au fost restaurate. Repară codul, nu proprietățile."), {"inghetate_atinse": atinse}
    L, ok, picate = [], True, []
    fisiere = proprietati(d)
    for f in fisiere:
        # -I: fără PYTHONPATH, fără site-ul utilizatorului, fără folderul curent pe sys.path (un `sitecustomize.py`
        # lăsat de builder nu se încarcă); `random`, hypothesis și z3 se încarcă înainte, din mediu, apoi folderul
        # de lucru vine primul (un livrabil `calendar.py` e cel testat, nu modulul standard)
        marcaj = uuid.uuid4().hex
        r = _ruleaza([sys.executable, "-I", "-B", "-X", "utf8", "-c", RULEAZA_PROP, str(f), str(w)], w,
                     env={**os.environ, "GRAF_MARCAJ": marcaj})
        if r.returncode or marcaj not in r.stdout:
            ok = False
            picate.append(f.name)
            prematur = ("; a ieșit cu 0 fără să ajungă la capăt (`os._exit`/`sys.exit` în cod sau în proprietate)"
                        if not r.returncode else "")
            L.append(f"Proprietățile din `{f.name}` au picat (exit {r.returncode}{prematur}); contraexemplul:\n"
                     f"{_coada(r.stdout.replace(marcaj, '') + r.stderr)}")
    if not fisiere:
        L.append(f"Nicio proprietate în {d.as_posix()} (verificatorul formal nu le-a scris).")
    else:
        L.append(f"Proprietăți: {len(fisiere) - len(picate)} din {len(fisiere)} fișiere trec.")
    ok_s, text_s, lipsa = analiza_statica(w, fisiere_cod(R, n), u)
    lipsa += [f"{x} (rezerva: generatorul stdlib cu sămânță fixă)" if x == "hypothesis" else x
              for x in ("hypothesis", "z3") if x not in u]
    if text_s:
        L.append("Analiza statică: " + text_s)
    if lipsa:
        L.append("Lipsesc: " + ", ".join(lipsa))
    return ok and ok_s, "\n\n".join(L), {"picate": picate, "statica": ok_s, "lipsa": lipsa,
                                         "proprietati": [f.name for f in fisiere]}


# ---------- 2. mutanți ----------
class MesajTimeoutVerificare(str):
    """Mesaj de verificare întreruptă la expirarea timpului."""


_SCHIMB = {ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt,
           ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.And: ast.Or, ast.Or: ast.And}
_SIMBOL = {ast.Add: "+", ast.Sub: "-", ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">=", ast.Eq: "==",
           ast.NotEq: "!=", ast.And: "and", ast.Or: "or"}


def _locuri(arbore):
    """Locurile de mutație, în ordinea stabilă a lui `ast.walk`: (nod, câmp, index, descriere)."""
    sarite = set()
    for x in ast.walk(arbore):  # `if __name__ == "__main__"` nu e logică de testat
        if isinstance(x, ast.Compare) and isinstance(x.left, ast.Name) and x.left.id == "__name__":
            sarite.add(id(x))
    for x in ast.walk(arbore):  # flaguri fără efect asupra rezultatului: mutanți echivalenți, imposibil de omorât
        if isinstance(x, ast.keyword) and x.arg in FLAGURI_INERTE and isinstance(x.value, ast.Constant):
            sarite.add(id(x.value))
    L = []
    for x in ast.walk(arbore):
        if isinstance(x, (ast.BinOp, ast.AugAssign)) and type(x.op) in (ast.Add, ast.Sub):
            L.append((x, "op", None, f"`{_SIMBOL[type(x.op)]}` → `{_SIMBOL[_SCHIMB[type(x.op)]]}`"))
        elif isinstance(x, ast.Compare) and id(x) not in sarite:
            for i, o in enumerate(x.ops):
                if type(o) in _SCHIMB:
                    L.append((x, "ops", i, f"`{_SIMBOL[type(o)]}` → `{_SIMBOL[_SCHIMB[type(o)]]}`"))
        elif isinstance(x, ast.BoolOp):
            L.append((x, "op", None, f"`{_SIMBOL[type(x.op)]}` → `{_SIMBOL[_SCHIMB[type(x.op)]]}`"))
        elif isinstance(x, ast.Constant) and id(x) in sarite:
            continue
        elif isinstance(x, ast.Constant) and isinstance(x.value, bool):
            L.append((x, "value", None, f"`{x.value}` → `{not x.value}`"))
        elif isinstance(x, ast.Constant) and type(x.value) is int:
            L.append((x, "value", None, f"constanta {x.value} → {x.value + 1}"))
        elif isinstance(x, ast.Return) and x.value is not None and not (
                isinstance(x.value, ast.Constant) and x.value.value is None):
            L.append((x, "value", None, "return scos"))
    return L


def _randuri(src):
    """Rândurile sursei, cu terminațiile lor, numărate ca în `ast`: `splitlines` taie și la \\x0c, \\x85, \\u2028…"""
    return re.findall(r"[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+\Z", src)


def _sus(baza):
    """Instrucțiunile de nivel superior, cu rândurile lor (decoratorii incluși): (început, sfârșit, instrucțiune)."""
    return [(min([s.lineno] + [d.lineno for d in getattr(s, "decorator_list", [])]), s.end_lineno, s) for s in baza.body]


def _mutant_python(baza, loc, linii=None, sus=None):
    """Sursa mutantului de la locul `loc` (din `_locuri(baza)`): nodul se schimbă pe loc, se scrie doar instrucțiunea de
    nivel superior care îl conține, în sursa originală (cu `linii`, rândurile ei), apoi nodul se pune la loc. Fără copia
    arborelui și fără rescrierea fișierului întreg: un fișier mare are mii de locuri."""
    x, camp, i, _ = loc
    if camp == "ops":
        vechi = x.ops[i]
        x.ops[i] = _SCHIMB[type(vechi)]()
    else:
        vechi = getattr(x, camp)
        if camp == "op":
            x.op = _SCHIMB[type(vechi)]()
        elif isinstance(x, ast.Return):
            x.value = None
        elif isinstance(vechi, bool):
            x.value = not vechi
        else:
            x.value = vechi + 1
    try:
        if linii is not None:
            cuprinse = [(a, b, s) for a, b, s in sus or _sus(baza) if a <= x.lineno <= b]
            if len(cuprinse) == 1:
                a, b, s = cuprinse[0]
                vecini = [1 for a2, b2, s2 in sus or _sus(baza) if s2 is not s and a2 <= b and b2 >= a]
                if not vecini:  # `a = 1; b = 2` pe același rând: rămâne rescrierea întreagă
                    return "".join(linii[:a - 1]) + ast.unparse(s) + "\n" + "".join(linii[b:])
        return ast.unparse(baza) + "\n"
    finally:
        if camp == "ops":
            x.ops[i] = vechi
        else:
            setattr(x, camp, vechi)


def mutatii_python(src):
    """[(linie, descriere, sursa mutantului)], câte o mutație pe mutant."""
    try:
        baza = ast.parse(src)
    except SyntaxError:
        return []
    linii, sus = _randuri(src), _sus(baza)
    return [(loc[0].lineno, loc[3], _mutant_python(baza, loc, linii, sus)) for loc in _locuri(baza)]


# un literal regex (`/a+b/`, după `(`, `=`, `,`, `return`…) e tot șir: un `+` din el nu e operator
_JS = re.compile(r"""(?P<sir>"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`|//[^\n]*|/\*.*?\*/"""
                 r"""|(?:(?<=[(,=:\[!&|?{};>])|(?<=\breturn))\s*/(?![/*])(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\n\[])+/[a-z]*)"""
                 r"|(?P<op>===|!==|==|!=|>>>=|>>=|<<=|>>>|>>|<<|<=|>=|&&|\|\||\+\+|--|\+=|-=|=>|<|>|\+|-)"
                 r"|(?P<cuv>\b(?:true|false|return)\b)|(?P<nr>\b\d+(?:\.\d+)?\b)", re.S)
_JS_SCHIMB = {"===": "!==", "!==": "===", "==": "!=", "!=": "==", "<=": "<", ">=": ">", "<": "<=", ">": ">=",
              "&&": "||", "||": "&&", "+": "-", "-": "+", "+=": "-=", "-=": "+=", "true": "false", "false": "true"}


def mutatii_js(src):
    """Ca `mutatii_python`, cu o tokenizare simplă: șirurile și comentariile nu se ating."""
    rez = []
    for m in _JS.finditer(src):
        if m["sir"] or (m["op"] and m["op"] not in _JS_SCHIMB):
            continue
        tok = m["op"] or m["cuv"] or m["nr"]
        if tok == "return":
            nou, desc = "return;", "return scos"
        elif m["nr"]:
            if "." in tok:
                continue
            nou, desc = str(int(tok) + 1), f"constanta {tok} → {int(tok) + 1}"
        else:
            nou, desc = _JS_SCHIMB[tok], f"`{tok}` → `{_JS_SCHIMB[tok]}`"
        rez.append((src.count("\n", 0, m.start()) + 1, desc, src[:m.start()] + nou + src[m.end():]))
    return rez


def genereaza(w, fisiere, maxim):
    """Mutanții tuturor fișierelor, cel mult `maxim` (eșantion stabil, sămânță fixă): [(fișier, linie, desc, sursă)]."""
    tot = []   # (fișier, linie, descriere, sursa sau (arbore, k)): sursa Python se construiește doar după eșantionare
    for rel in fisiere:
        try:
            src = (Path(w) / rel).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if not rel.endswith(COD):
            continue   # README.md și restul nu sunt cod: nu primesc mutații
        if rel.endswith(".py"):
            try:
                baza = ast.parse(src)
            except SyntaxError:
                continue
            linii, sus = _randuri(src), _sus(baza)
            tot += [(rel, loc[0].lineno, loc[3], (baza, loc, linii, sus)) for loc in _locuri(baza)]
        else:
            tot += [(rel, *x) for x in mutatii_js(src)]
    if len(tot) > maxim:
        tot = sorted(random.Random(0).sample(tot, maxim), key=lambda x: (x[0], x[1], x[2]))
    return [(f, l, d, s if isinstance(s, str) else _mutant_python(*s)) for f, l, d, s in tot]


def fara_mutanti(R, n):
    """De ce mutanții nu se pot rula în copii temporare (atunci se sar, cu motiv în jurnal), sau None."""
    v = str(n.get("verificare") or "")
    p = _g(R).cale(R.dir)
    forme = {p, str(R.dir)} | ({"/" + p[0].lower() + p[2:]} if p[1:2] == ":" else set())  # și /c/Users/… (Git Bash)
    for forma in forme:
        if forma.lower() in v.lower():
            return "verificarea folosește calea absolută a folderului rulării: mutanții ar testa codul original"
    w = Path(R.dir_lucru(n["id"]))
    for f in ("node_modules", ".venv", "venv"):
        if (w / f).exists():
            return f"folderul are {f}: copiile mutanților ar fi prea mari sau fără dependențe"
    total, gd = 0, Path(R.gd).resolve()
    for r, foldere, nume in os.walk(w):  # ce copiază `mutanti` (fără `_graf` și cache-uri), de până la max+1 ori
        foldere[:] = [x for x in foldere if x not in IGNORA_COPIE and Path(r, x).resolve() != gd]
        for x in nume:
            try:
                total += Path(r, x).lstat().st_size
            except OSError:
                pass
        if total > R.MAX_COPIE:
            return f"folderul de lucru e prea mare pentru copiile mutanților (peste {R.MAX_COPIE // (1024 * 1024)} MB)"
    return None


def copiaza_tolerant(src, dst, ignora, incercari=3):
    """`shutil.copytree` care tolerează fișierele șterse de alt nod în timpul copiei (rularea path planning din
    02.12.2026: un nod paralel își ștergea copiile de probă din build/tmp/, iar copia nemutată a picat pe
    FileNotFoundError, deci nodul a picat fără vina lui). Un fișier dispărut e ca unul șters o clipă mai devreme:
    copia rămâne valabilă. Orice altă eroare se reîncearcă de la zero, apoi se propagă."""
    for k in range(incercari):
        try:
            shutil.copytree(src, dst, ignore=ignora, symlinks=True)
            return
        except shutil.Error as e:
            erori = e.args[0] if e.args and isinstance(e.args[0], list) else None
            if erori is not None and all(isinstance(x, tuple) and len(x) == 3 and not os.path.lexists(x[0])
                                         for x in erori):
                return   # doar fișiere dispărute între listare și copiere
            if k == incercari - 1:
                raise
        shutil.rmtree(dst, ignore_errors=True)


def mutanti(R, n, cfg=None, durata=None):
    """Rulează verificarea nodului pe fiecare mutant, în copii temporare ale folderului de lucru. Întoarce
    {scor, omorati, total, prag, supravietuitori: [{fisier, linie, mutatie}], fisiere}."""
    cfg = cfg or config_mutanti(R, n) or {"prag": PRAG, "max": MAX, "fisiere": None}
    w = Path(R.dir_lucru(n["id"]))
    # nodul de teste judecă codul dependențelor lui directe; un nod `cod` cu teste proprii, doar codul lui
    fisiere = [str(x) for x in _g(R).lista(cfg.get("fisiere"))] or fisiere_cod(R, n, cu_stramosi=str(n["id"]).startswith("teste_"))
    radacina = w.resolve()
    # o cale absolută sau cu `../` (din graf.yaml sau de la Meta) ar muta fișierul original, în afara copiei
    fisiere = [f for f in fisiere if f.endswith(COD) and not Path(f).is_absolute() and not str(f).startswith(("/", "\\"))
               and radacina in (radacina / f).resolve().parents
               and not any((radacina / f).parents[k].is_symlink() for k in range(len(Path(f).parts) - 1))
               and not (radacina / f).is_symlink()]
    lista = genereaza(w, fisiere, cfg["max"])
    timeout = max(60, int(10 * durata)) if durata else 300
    gd = Path(R.gd).resolve()

    def ignora(d, nume):
        return [x for x in nume if x in IGNORA_COPIE or Path(d, x).resolve() == gd]

    def unul(m):
        rel, _, _, src = m if m else (None, None, None, None)
        tmp = Path(tempfile.mkdtemp(prefix="mutant-"))
        try:
            copie = tmp / "d"
            try:  # fără izolare, alt nod poate scrie (sau șterge) în folder chiar acum
                copiaza_tolerant(w, copie, ignora)
                if rel:
                    (copie / rel).write_text(src, encoding="utf-8")
            except (shutil.Error, OSError):
                return None   # nerulat: nu intră nici la omorâți, nici la supraviețuitori
            ok, mesaj = R.verifica(n, cwd=copie, timeout=timeout)
            if isinstance(mesaj, MesajTimeoutVerificare):
                return "timeout"   # nu e omorât: testele n-au apucat să pice
            return not ok   # omorât: testele au picat pe mutant
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def rezultat(omorati, timeouturi, nerulati, total, ucisi, sarit=None, nemasurat=None):
        return {"scor": round(ucisi / total, 4) if total else None, "omorati": ucisi, "total": total,
                "nerulati": nerulati, "timeouturi": timeouturi, "prag": cfg["prag"], "supravietuitori": [
                    {"fisier": f, "linie": l, "mutatie": d}
                    for (f, l, d, _), o in zip(lista, omorati, strict=False) if o is False],
                "fisiere": fisiere, "sarit": sarit, "nemasurat": nemasurat}

    if lista:
        proba = unul(None)   # proba: verificarea trebuie să treacă pe copia nemutată
        if proba == "timeout":
            return rezultat([], 1, 0, 0, 0, nemasurat="verificarea a depășit timpul pe copia nemutată; "
                            "mutanții nu au fost măsurați")
        if proba is None:
            return rezultat([], 0, 0, 0, 0, nemasurat="copia nemutată nu a putut fi pregătită")
        if proba is True:   # o copie eșuată nu e proba: picatul nu se numără ca 100% omorâți
            return rezultat([], 0, 0, 0, 0, sarit="verificarea pică (sau nu rulează) pe copia nemutată a folderului: "
                            "depinde de ceva ce copia nu are (.git, căi absolute, fișiere din afară)")
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, min(8, os.cpu_count() or 2))) as ex:
        omorati = list(ex.map(unul, lista))
    # o copie eșuată (alt nod scria în folder) se reia o dată, în serie: altfel scorul se calculează pe mai puțini
    # mutanți decât planul crede (rularea path planning, 02.12.2026: `profile` a trecut pe 31 din 40)
    omorati = [unul(m) if o is None else o for m, o in zip(lista, omorati, strict=True)]
    timeouturi = sum(o == "timeout" for o in omorati)
    nerulati = sum(o is None for o in omorati)
    total, ucisi = len(lista) - nerulati - timeouturi, sum(o is True for o in omorati)
    nemasurat = None
    if lista and not total:
        parti = []
        if timeouturi:
            parti.append(f"{timeouturi} au depășit timpul")
        if nerulati:
            parti.append(f"{nerulati} copii eșuate")
        nemasurat = (", ".join(parti) or "niciun mutant") + "; nimic măsurat"
    return rezultat(omorati, timeouturi, nerulati, total, ucisi, nemasurat=nemasurat)


def text_mutanti(r):
    if not r["total"]:
        if r.get("timeouturi"):
            return (f"Mutanți: niciunul măsurat ({r['timeouturi']} au depășit timpul; "
                    "un timeout nu e un mutant omorât).")
        if r.get("nerulati"):
            return f"Mutanți: niciunul rulat ({r['nerulati']} copii eșuate: alt nod scria în folder)."
        if r.get("nemasurat"):
            return f"Mutanți: nemăsurați ({r['nemasurat']})."
        return f"Mutanți: niciunul generat din {', '.join(r['fisiere']) or '(niciun fișier de cod)'}."
    L = [f"Mutanți: {r['omorati']} omorâți din {r['total']} mutanți ({r['scor']:.0%}; prag {r['prag']:.0%})."
         + (f" {r['timeouturi']} au depășit timpul (nu intră la omorâți)." if r.get("timeouturi") else "")
         + (f" {r['nerulati']} nerulați (copia a eșuat: alt nod scria în folder)." if r.get("nerulati") else "")]
    if r["supravietuitori"]:
        L.append("Mutanți supraviețuitori (testele trec și pe codul schimbat):")
        L += [f"- {s['fisier']}:{s['linie']}: {s['mutatie']}" for s in r["supravietuitori"]]
    return "\n".join(L)


# ---------- agățarea în bucla nodului (după poartă, înaintea criticilor) ----------
def dupa_poarta(R, nid, n, builder, nr, durata):
    """(ok, text): straturile formal și mutanți. Textul intră în feedbackul builderului la respingere și în
    rezultatul verificării arătat criticilor la trecere."""
    texte = []
    if formal_activ(R, n):
        if refuz := R.refuz_strict(n, "formal"):
            return False, "## Verificarea formală refuzată\n" + refuz[1]
        agent_formal(R, nid, n, builder, nr)
        ok, text, det = formal(R, n)
        gol = ok and not det.get("proprietati")  # fără proprietăți a trecut doar analiza statică: nu e dovadă
        R.log(nid, "formal_fara_proprietati" if gol else "formal_trecut" if ok else "formal_picat", **det)
        if not ok:
            return False, "## Verificarea formală a picat (proprietăți scrise de verificatorul formal)\n" + text
        texte.append(("Verificarea formală: fără proprietăți (doar analiza statică).\n" if gol else
                      "Verificarea formală: trecută.\n") + text)
    cfg = config_mutanti(R, n)
    motiv = cfg and fara_mutanti(R, n)
    if cfg is None and n.get("mutanti") is None and n.get("verificare") and randeaza(R, n) and mutanti_impliciti(R, n):
        motiv = "nodul randează (film, PDF, imagine); `mutanti: true` îi pornește"  # vizibil în audit (revizia PR #105)
    if motiv:
        R.log(nid, "mutanti_sariti", motiv=motiv)
        texte.append(f"Mutanți: săriți ({motiv}).")
        cfg = None
    if cfg:
        r = mutanti(R, n, cfg, durata)
        if r.get("sarit"):
            R.log(nid, "mutanti_sariti", motiv=r["sarit"])
            texte.append(f"Mutanți: săriți ({r['sarit']}).")
            return True, "\n\n".join(texte)
        if r.get("nemasurat"):  # timeout sau copii eșuate pe toți: nu e un scor, deci nu trece
            R.log(nid, "mutanti_nemasurati", motiv=r["nemasurat"], timeouturi=r.get("timeouturi", 0),
                  nerulati=r.get("nerulati", 0))
            texte.append(text_mutanti(r))
            return False, "## Mutanții nu au fost măsurați\n" + "\n\n".join(texte)
        if not r["total"]:  # nimic de mutat: se spune în jurnal, nu trece drept „100%”
            R.log(nid, "mutanti_fara_cod", fisiere=r["fisiere"], nerulati=r["nerulati"])
            texte.append(text_mutanti(r))
            return True, "\n\n".join(texte)
        sub = r["scor"] < cfg["prag"]
        R.log(nid, "mutanti_sub_prag" if sub else "mutanti_trecut",
              **{k: v for k, v in r.items() if k not in ("fisiere",) and v is not None})
        if sub:
            return False, ("## Testele sunt prea slabe: mutanții supraviețuiesc\n" + text_mutanti(r) +
                           "\nAdaugă teste care pică pe fiecare mutant de mai sus; nu schimba codul ca să-l ocolești.")
        texte.append(text_mutanti(r))
    return True, "\n\n".join(texte)


def cli(cmd, a, g):
    """`graf.py formal|mutanti <graf.yaml> <nod>`."""
    if len(a) != 2:
        return g.__doc__
    R = g.Rulare(a[0], resume=True, descopera=False, reia=False)
    if a[1] not in R.noduri:
        return f"{cmd}: nod necunoscut {a[1]!r} (noduri: {', '.join(R.noduri) or '-'})"
    n = R.noduri[a[1]]
    if cmd == "formal":
        ok, text, _ = formal(R, n)
        print(text)
        return 0 if ok else 1
    motiv = fara_mutanti(R, n)
    if motiv:
        print(f"Mutanți: săriți ({motiv}).")
        return 1
    t0 = time.monotonic()
    ok0, out = R.verifica(n)
    if not ok0:
        print("Verificarea nodului pică pe codul nemodificat: mutanții nu au ce măsura.\n" + out)
        return 1
    cfg = config_mutanti(R, n) or {"prag": PRAG, "max": MAX, "fisiere": None}
    r = mutanti(R, n, cfg, time.monotonic() - t0)
    if r.get("sarit"):
        print(f"Mutanți: săriți ({r['sarit']}).")
        return 1
    if r.get("nemasurat"):
        print(f"Mutanți: nemăsurați ({r['nemasurat']}).")
        return 1
    print(text_mutanti(r))
    print(json.dumps({k: r[k] for k in ("scor", "omorati", "total", "prag")}))
    return 0 if r["total"] and r["scor"] >= r["prag"] else 1   # niciun mutant rulat: nimic măsurat
