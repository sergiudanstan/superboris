"""Verificarea automată a unui nod, după poarta lui: proprietăți formale (`formal`) și mutanți (`mutanti`).

Fiecare strat are o parte deterministă, în cod, care nu poate fi convinsă, și una de agent, din afara builderului:
- formal: un verificator formal (lanțul `critic`, alt agent decât builderul) scrie invarianții, pre- și postcondițiile
  în `_graf/formal/<nod>/proprietati.md` și le codifică în `test_prop_*.py`; runner-ul le rulează, împreună cu
  analiza statică disponibilă. O proprietate picată respinge lucrarea, cu contraexemplul în feedback. La aprobarea
  nodului proprietățile se îngheață (`.inghetat/`): o relaxare ulterioară e restaurată și respinsă.
- mutanți: runner-ul schimbă câte un operator în ieșirile de cod (`+`/`-`, `<`/`<=`, `==`/`!=`, `and`/`or`,
  `True`/`False`, un `return` scos, o constantă +1) și rulează verificarea nodului pe fiecare mutant, în paralel, în
  copii temporare. Sub prag, nodul e respins, cu mutanții supraviețuitori.

  graf.py formal  <graf.yaml> <nod>   proprietățile și analiza statică (exit 0 / 1)
  graf.py mutanti <graf.yaml> <nod>   scorul mutanților față de prag (exit 0 / 1)

Fără pachete obligatorii: hypothesis, z3, mypy, pyright și node se folosesc doar dacă există; altfel rămâne rezerva
stdlib (generator cu sămânță fixă, `py_compile`), iar evenimentul spune ce lipsea.
"""
import ast
import concurrent.futures
import copy
import importlib.util
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

COD = (".py", ".js", ".mjs", ".cjs")
TIMEOUT_PROP = 300       # secunde pentru un fișier de proprietăți
PRAG, MAX = 0.8, 40      # implicit pentru `mutanti`
IGNORA_COPIE = {".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}


def unelte():
    """Uneltele opționale găsite pe mașină: {nume: cale sau True}. Lipsa lor nu oprește nimic."""
    u: dict[str, object] = {x: shutil.which(x) for x in ("mypy", "pyright", "node")}
    u.update({x: importlib.util.find_spec(x) is not None for x in ("hypothesis", "z3")})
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


def config_mutanti(R, n):
    """{prag, max, fisiere} sau None. Implicit la nodurile `teste_*` și `cod` cu teste, care au o verificare."""
    v = n.get("mutanti")
    if v is False or not n.get("verificare"):
        return None
    if v is None:
        if not R.automat.get("mutanti", True):
            return None
        if not (str(n["id"]).startswith("teste_") or (n.get("tip") == "cod" and are_teste(R, n))):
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
    if proprietati(d):
        return True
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
    R.log(nid, "formal_scris", agent=cs[0], builder=builder, fisiere=[f.name for f in proprietati(d)])
    return True


def ingheata(R, nid):
    """Copia proprietăților la aprobarea nodului: de aici înainte nu se mai relaxează."""
    d = dir_formal(R, nid)
    if not proprietati(d) or (d / ".inghetat").exists():
        return
    (d / ".inghetat").mkdir()
    for f in [d / "proprietati.md"] + proprietati(d):
        if f.exists():
            shutil.copyfile(f, d / ".inghetat" / f.name)
    R.log(nid, "formal_inghetat", fisiere=sorted(f.name for f in (d / ".inghetat").iterdir()))


def restaureaza_inghetate(d):
    """Fișierele înghețate schimbate sau șterse (și proprietățile noi) revin la copie. Întoarce numele lor."""
    i = d / ".inghetat"
    if not i.is_dir():
        return []
    atinse = []
    for c in sorted(i.iterdir()):
        f = d / c.name
        if not f.exists() or f.read_bytes() != c.read_bytes():
            shutil.copyfile(c, f)
            atinse.append(c.name)
    for f in proprietati(d):
        if not (i / f.name).exists():
            f.unlink()
            atinse.append(f.name)
    return atinse


def analiza_statica(w, fisiere, u):
    """(ok, text, lipsă): mypy sau pyright pe Python (altfel py_compile, stdlib), `node --check` pe JS."""
    py = [f for f in fisiere if f.endswith(".py")]
    js = [f for f in fisiere if f.endswith((".js", ".mjs", ".cjs"))]
    ok, L, lipsa = True, [], []
    if py:
        if u.get("mypy"):
            cmd = [u["mypy"], "--ignore-missing-imports", "--no-color-output", "--no-error-summary", *py]
        elif u.get("pyright"):
            cmd = [u["pyright"], *py]
        else:
            lipsa.append("mypy/pyright (rezerva: py_compile)")
            cmd = [sys.executable, "-B", "-m", "py_compile", *py]
        r = _ruleaza(cmd, w)
        if r.returncode:
            ok = False
            L.append(f"`{Path(cmd[0]).name}` (exit {r.returncode}):\n{_coada(r.stdout)}")
        else:
            L.append(f"`{Path(cmd[0]).name}`: fără erori")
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
    try:
        return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                              timeout=timeout, env=env, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(cmd, 124, f"a depășit {timeout} s", "")
    except OSError as e:
        return subprocess.CompletedProcess(cmd, 127, f"nu pornește: {e}", "")


def _coada(text, n=30):
    return "```\n" + "\n".join((text or "").strip().splitlines()[-n:]) + "\n```"


def formal(R, n):
    """Partea deterministă: (ok, text, detalii). Restaurează întâi proprietățile înghețate și relaxate."""
    nid, u = n["id"], unelte()
    d, w = dir_formal(R, nid), R.dir_lucru(nid)
    atinse = restaureaza_inghetate(d)
    if atinse:
        return False, (f"Proprietățile formale sunt înghețate de la aprobare, iar {', '.join(atinse)} fusese schimbat. "
                       "Au fost restaurate. Repară codul, nu proprietățile."), {"inghetate_atinse": atinse}
    L, ok, picate = [], True, []
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(filter(None, [str(w), os.environ.get("PYTHONPATH")])),
           "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1"}
    fisiere = proprietati(d)
    for f in fisiere:
        r = _ruleaza([sys.executable, "-B", str(f)], w, env=env)
        if r.returncode:
            ok = False
            picate.append(f.name)
            L.append(f"Proprietățile din `{f.name}` au picat (exit {r.returncode}); contraexemplul:\n"
                     f"{_coada(r.stdout + r.stderr)}")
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
    for x in ast.walk(arbore):  # `exist_ok=True`, `flush=True`, `indent=1`: mutanți echivalenți, imposibil de omorât
        if isinstance(x, ast.keyword) and isinstance(x.value, ast.Constant):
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


def mutatii_python(src):
    """[(linie, descriere, sursa mutantului)], câte o mutație pe mutant."""
    try:
        baza = ast.parse(src)
    except SyntaxError:
        return []
    rez = []
    for k, (x0, _, _, desc) in enumerate(_locuri(baza)):
        arbore = copy.deepcopy(baza)
        x, camp, i, _ = _locuri(arbore)[k]
        if camp == "op":
            x.op = _SCHIMB[type(x.op)]()
        elif camp == "ops":
            x.ops[i] = _SCHIMB[type(x.ops[i])]()
        elif isinstance(x, ast.Return):
            x.value = None
        elif isinstance(x.value, bool):
            x.value = not x.value
        else:
            x.value += 1
        rez.append((x0.lineno, desc, ast.unparse(arbore) + "\n"))
    return rez


_JS = re.compile(r"""(?P<sir>"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`|//[^\n]*|/\*.*?\*/)"""
                 r"|(?P<op>===|!==|==|!=|<=|>=|&&|\|\||\+\+|--|\+=|-=|=>|<|>|\+|-)"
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
    tot = []
    for rel in fisiere:
        try:
            src = (Path(w) / rel).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        f = mutatii_python if rel.endswith(".py") else mutatii_js
        tot += [(rel, *x) for x in f(src)]
    if len(tot) > maxim:
        tot = sorted(random.Random(0).sample(tot, maxim), key=lambda x: (x[0], x[1], x[2]))
    return tot


def fara_mutanti(R, n):
    """De ce mutanții nu se pot rula în copii temporare (atunci se sar, cu motiv în jurnal), sau None."""
    v = str(n.get("verificare") or "")
    for forma in {_g(R).cale(R.dir), str(R.dir)}:
        if forma.lower() in v.lower():
            return "verificarea folosește calea absolută a folderului rulării: mutanții ar testa codul original"
    w = Path(R.dir_lucru(n["id"]))
    for f in ("node_modules", ".venv", "venv"):
        if (w / f).exists():
            return f"folderul are {f}: copiile mutanților ar fi prea mari sau fără dependențe"
    return None


def mutanti(R, n, cfg=None, durata=None):
    """Rulează verificarea nodului pe fiecare mutant, în copii temporare ale folderului de lucru. Întoarce
    {scor, omorati, total, prag, supravietuitori: [{fisier, linie, mutatie}], fisiere}."""
    cfg = cfg or config_mutanti(R, n) or {"prag": PRAG, "max": MAX, "fisiere": None}
    w = Path(R.dir_lucru(n["id"]))
    fisiere = cfg.get("fisiere") or fisiere_cod(R, n, cu_stramosi=True)
    lista = genereaza(w, fisiere, cfg["max"])
    timeout = max(60, int(10 * durata)) if durata else 300
    gd = Path(R.gd).resolve()

    def ignora(d, nume):
        return [x for x in nume if x in IGNORA_COPIE or Path(d, x).resolve() == gd]

    def unul(m):
        rel, _, _, src = m
        tmp = Path(tempfile.mkdtemp(prefix="mutant-"))
        try:
            copie = tmp / "d"
            shutil.copytree(w, copie, ignore=ignora, symlinks=True)
            (copie / rel).write_text(src, encoding="utf-8")
            ok, _ = R.verifica(n, cwd=copie, timeout=timeout)
            return not ok   # omorât: testele au picat pe mutant
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, min(8, os.cpu_count() or 2))) as ex:
        omorati = list(ex.map(unul, lista))
    supr = [{"fisier": f, "linie": l, "mutatie": d} for (f, l, d, _), o in zip(lista, omorati) if not o]
    total = len(lista)
    return {"scor": round(sum(omorati) / total, 4) if total else 1.0, "omorati": sum(omorati), "total": total,
            "prag": cfg["prag"], "supravietuitori": supr, "fisiere": fisiere}


def text_mutanti(r):
    if not r["total"]:
        return f"Mutanți: niciunul generat din {', '.join(r['fisiere']) or '(niciun fișier de cod)'}."
    L = [f"Mutanți: {r['omorati']} omorâți din {r['total']} mutanți ({r['scor']:.0%}; prag {r['prag']:.0%})."]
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
        agent_formal(R, nid, n, builder, nr)
        ok, text, det = formal(R, n)
        R.log(nid, "formal_trecut" if ok else "formal_picat", **det)
        if not ok:
            return False, "## Verificarea formală a picat (proprietăți scrise de verificatorul formal)\n" + text
        texte.append("Verificarea formală: trecută.\n" + text)
    cfg = config_mutanti(R, n)
    motiv = cfg and fara_mutanti(R, n)
    if motiv:
        R.log(nid, "mutanti_sariti", motiv=motiv)
        texte.append(f"Mutanți: săriți ({motiv}).")
        cfg = None
    if cfg:
        r = mutanti(R, n, cfg, durata)
        sub = r["total"] and r["scor"] < cfg["prag"]
        R.log(nid, "mutanti_sub_prag" if sub else "mutanti_trecut",
              **{k: v for k, v in r.items() if k != "fisiere"})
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
    t0 = time.monotonic()
    ok0, out = R.verifica(n)
    if not ok0:
        print("Verificarea nodului pică pe codul nemodificat: mutanții nu au ce măsura.\n" + out)
        return 1
    cfg = config_mutanti(R, n) or {"prag": PRAG, "max": MAX, "fisiere": None}
    r = mutanti(R, n, cfg, time.monotonic() - t0)
    print(text_mutanti(r))
    print(json.dumps({k: r[k] for k in ("scor", "omorati", "total", "prag")}))
    return 0 if r["scor"] >= r["prag"] else 1
