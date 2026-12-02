"""Comenzile care rulează alte comenzi (`eval`, `xargs`, `find`, `timeout`, …)."""
import re
import shlex

from .comenzi import SCRIE

IMBRICATE = {"eval", "xargs", "find", "timeout", "nice", "stdbuf", "watch", "flock"}
# xargs: comenzile care scriu (cele din SCRIE cresc odată cu garda), cele care rulează alte comenzi și interpretoarele
SCRIE_X = SCRIE | IMBRICATE | {"sed", "sh", "bash", "zsh", "dash", "ksh", "python", "python3", "node", "ruby", "perl", "nohup", "env", "command", "sudo", "time", "exec", "builtin"}
XARGS_VAL = {"-I", "-J", "-n", "-P", "-L", "-d", "-E", "-s", "-a", "-R", "-S"}
EXEC = {"-exec", "-execdir", "-ok", "-okdir"}
MARC = "__XARGS__"


XARGS_LUNG = {"--max-args", "--max-procs", "--max-lines", "--delimiter", "--max-chars", "--process-slot-var"}
GREP_VAL = set("efmABCdD")


def _clean(x):
    return not re.search(r"[$`]", x)


def _grep_cai(a):
    """Căile pe care le caută `grep` (după model, dacă nu vine din -e/-f)."""
    poz, model, i = [], False, 0
    while i < len(a):
        x = a[i]
        if x == "--":
            poz += a[i + 1:]
            break
        if x.startswith("--"):
            if x in ("--regexp", "--file"):
                model, i = True, i + 1
            elif x in ("--max-count", "--after-context", "--before-context", "--context", "--directories", "--devices"):
                i += 1
            elif x in ("--include", "--exclude", "--exclude-dir", "--exclude-from", "--include-dir", "--label"):
                i += 1
            elif x.startswith(("--regexp=", "--file=")):
                model = True
        elif x.startswith("-") and len(x) > 1:
            for k, c in enumerate(x[1:], 1):
                if c in GREP_VAL:
                    model = model or c in "ef"
                    i += k == len(x) - 1
                    break
        else:
            poz.append(x)
        i += 1
    return poz if model else poz[1:]


def _candidati(producator):
    """Căile pe care le citește `xargs` din comanda din stânga pipe-ului: listă de șiruri sau None (necunoscut: cwd)."""
    if not producator:
        return None
    try:
        t = shlex.split(producator)
    except ValueError:
        return None
    if not t or not all(_clean(x) for x in t):
        return None
    nume, a = t[0].rsplit("/", 1)[-1], t[1:]
    if nume == "find":
        while a and a[0] in ("-H", "-L", "-P", "-E", "-X", "-x", "-s", "-d"):
            a = a[1:]
        i = 0
        while i < len(a) and not (a[i].startswith("-") or a[i] in ("(", "!")):
            i += 1
        return a[:i] or ["."]
    if nume == "ls":   # `ls DIR` tipărește nume goale, pe care xargs le ia relativ la cwd; doar `ls -d` tipărește căile date
        if not any(x.startswith("-") and not x.startswith("--") and "d" in x for x in a):
            return None
        return [x for x in a if not x.startswith("-")] or None
    if nume == "echo":
        while a and re.fullmatch(r"-[neE]+", a[0]):
            a = a[1:]
        return [w for x in a for w in x.split()] or None
    if nume == "printf":
        if not a:
            return None
        c = a[1:] if "%" in a[0] else a[:1]
        return [w for x in c for w in x.split()] or None
    if nume == "grep" or nume == "egrep" or nume == "fgrep":
        return _grep_cai(a) or None
    return None


def _xargs(a, producator=None):
    i, repl, lista, delim = 0, None, False, False
    while i < len(a):
        x = a[i]
        if x == "--":
            i += 1
            break
        if not x.startswith("-") or x == "-":
            break
        if x in XARGS_VAL or x in XARGS_LUNG:
            if x in ("-I", "-J") and i + 1 < len(a):
                repl, lista = a[i + 1], x == "-J"
            if x in ("-a", "--arg-file"):
                producator = None
            delim = delim or x in ("-d", "--delimiter")
            i += 2
        else:
            if x[:2] in ("-I", "-J") and len(x) > 2:
                repl, lista = x[2:], x[1] == "J"
            elif x == "-i":
                repl = "{}"
            elif x.startswith("-i") and not x.startswith("-i-"):
                repl = x[2:]
            elif x == "--replace":
                repl = "{}"
            elif x.startswith("--replace="):
                repl = x[10:]
            elif x.startswith(("--arg-file=", "-a")) or (x.startswith("-a") and len(x) > 2):
                producator = None
            elif x in ("-0", "--null") or x.startswith(("-d", "--delimiter=")):
                delim = True
            i += 1
    cmd = a[i:]
    if not cmd or cmd[0].rsplit("/", 1)[-1] not in SCRIE_X:
        return []
    cand = _candidati(producator)
    if delim and producator and producator.split()[0].rsplit("/", 1)[-1] != "find":
        cand = None   # alt delimitator: echo/printf dau un singur articol
    if cand is not None and any(x.startswith("-") for x in cand):
        cand = None
    if repl:
        if cand is None:
            return [(shlex.join([MARC if y == repl else y.replace(repl, MARC) for y in cmd]), None)]
        if lista:
            return [(shlex.join([z for y in cmd for z in (cand if y == repl else [y])]), None)]
        return [(shlex.join([y.replace(repl, c) for y in cmd]), None) for c in cand]
    if cand is None:
        return [(shlex.join(cmd) + " " + MARC, None)]
    return [(shlex.join(cmd + cand), None)]


def _find(a):
    i = 0
    while i < len(a) and not (a[i].startswith("-") or a[i] in ("(", "!")):
        i += 1
    radacini = a[:i] or ["."]
    out = []
    if "-delete" in a[i:]:
        out.append(("rm -rf " + shlex.join(radacini), None))
    j = i
    while j < len(a):
        if a[j] in EXEC:
            k = j + 1
            while k < len(a) and a[k] not in (";", "+"):
                k += 1
            cmd = a[j + 1:k]
            if cmd:
                for r in radacini:
                    out.append((shlex.join([y.replace("{}", r) for y in cmd]), None))
            j = k
        j += 1
    return out


def _dupa_optiuni(a, cu_valoare, pozitionale=0):
    """Sare optiunile (cele din `cu_valoare` iau o valoare) si `pozitionale` argumente; restul e comanda rulata."""
    i = 0
    while i < len(a):
        x = a[i]
        if x == "--":
            i += 1
            break
        if x.startswith("-") and len(x) > 1:
            i += 2 if x in cu_valoare else 1
        else:
            break
    return a[i + pozitionale:]


def comenzi_imbricate(nume, args, producator=None):
    """Comenzile pe care le rulează `nume args` ca (comandă, folder relativ sau None). `producator` e textul comenzii
    din stânga unui pipe (`find /tmp | xargs rm` → "find /tmp"); pentru `xargs` dă argumentele (find → rădăcinile, echo → cuvintele, grep → căile)."""
    nume = nume.rsplit("/", 1)[-1]
    if nume == "eval":
        return [(" ".join(args), None)] if args else []
    if nume == "xargs":
        return _xargs(args, producator)
    if nume == "find":
        return _find(args)
    if nume == "timeout":
        c = _dupa_optiuni(args, {"-s", "--signal", "-k", "--kill-after"}, 1)
    elif nume == "nice":
        c = _dupa_optiuni(args, {"-n", "--adjustment"})
    elif nume == "stdbuf":
        c = _dupa_optiuni(args, {"-i", "-o", "-e", "--input", "--output", "--error"})
    elif nume == "watch":
        c = _dupa_optiuni(args, {"-n", "--interval", "-d"})
    elif nume == "flock":
        if "-c" in args or "--command" in args:
            k = args.index("-c") if "-c" in args else args.index("--command")
            return [(" ".join(args[k + 1:]), None)] if args[k + 1:] else []
        c = _dupa_optiuni(args, {"-w", "--timeout", "-E", "--conflict-exit-code"}, 1)
    elif nume == "nohup":
        c = _dupa_optiuni(args, set())
    else:
        return []
    return [(shlex.join(c), None)] if c else []
