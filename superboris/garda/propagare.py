"""Valorile constante de tip cale ale variabilelor din codul inline (`d = "/tmp/x"; open(d + "/f", "w")`).

Fără execuție de cod: python prin `ast` (interpretare abstractă pe seturi de valori, sensibilă la ordine și la ramuri),
node/ruby/perl prin regex pe codul cu literalii mascați. Timp liniar în lungimea codului, plafon 200 KB.
Valorile multiple ale unei variabile (ramuri, reatribuiri) se întorc toate, separate prin `SEP` (\\x00)."""
import ast
import bisect
import keyword
import re
import warnings

SEP = "\x00"
_PLAFON = 200_000
_MAX_VAL = 16       # peste atâtea valori posibile, variabila e socotită necunoscută
_MAX_LUNG = 4096    # caractere: o valoare mai lungă nu e o cale, e socotită necunoscută (memoria rămâne mică)
_FAM = ("python", "node", "ruby", "perl")


# ---------------------------------------------------------------- valori: liste de str, None = necunoscut
def _uniune(*liste):
    ies = []
    for lst in liste:
        for v in lst:
            if v is not None and len(v) > _MAX_LUNG:   # o cale nu e atât de lungă: `x = x + x` repetat crește exponențial
                return [None]
            if v not in ies:
                ies.append(v)
    return ies if len(ies) <= _MAX_VAL else [None]


def _produs(a, b, f):
    if None in a or None in b or len(a) * len(b) > _MAX_VAL:
        return [None]
    if max(map(len, a), default=0) + max(map(len, b), default=0) > _MAX_LUNG:
        return [None]
    return _uniune([f(x, y) for x in a for y in b])


def _concat(a, b):
    return _produs(a, b, lambda x, y: x + y)


def _j(x, y):
    """Semantica os.path.join: o parte absolută o înlocuiește pe cea de dinainte."""
    if y.startswith("/") or not x:
        return y
    return x + y if x.endswith("/") else x + "/" + y


def _join(parti):
    ies = [""]
    for p in parti:
        ies = _produs(ies, p, _j)
    return ies


def _dirname(s):
    t = s.rstrip("/")
    if not t:
        return "/" if s else "."
    return t[:t.rfind("/")] or "/" if "/" in t else "."


def _curat(vals):
    return SEP.join(vals) if vals and None not in vals and all(isinstance(v, str) for v in vals) else None


# ---------------------------------------------------------------- python (ast)
class _Buget(Exception):
    """Analiza ar costa prea mult (multe instrucțiuni × multe variabile): se renunță, variabilele rămân necunoscute."""


_BUGET = 3_000_000


_CALE = {"Path", "PurePath", "PurePosixPath", "pathlib.Path", "pathlib.PurePath", "os.path.join", "posixpath.join",
         "path.join"}
_ID = {"str", "os.fspath", "os.path.abspath", "os.path.normpath", "os.path.realpath", "os.path.expanduser",
       "os.path.expandvars"}
_ID_ATTR = {"resolve", "absolute", "expanduser", "as_posix"}
_JOIN_ATTR = {"joinpath"}


def _dotted(n):
    if isinstance(n, ast.Name):
        return n.id
    if isinstance(n, ast.Attribute):
        d = _dotted(n.value)
        return d + "." + n.attr if d else None
    return None


def _pe(n, env):
    """Valorile posibile ale expresiei `n` (listă de str; None = necunoscut)."""
    if isinstance(n, ast.Constant):
        return [n.value] if isinstance(n.value, str) else [None]
    if isinstance(n, ast.Name):
        return list(env.get(n.id, [None]))
    if isinstance(n, ast.JoinedStr):
        ies = [""]
        for p in n.values:
            if isinstance(p, ast.Constant):
                v = [p.value]
            elif isinstance(p, ast.FormattedValue) and p.format_spec is None and p.conversion in (-1, 115):
                v = _pe(p.value, env)
            else:
                return [None]
            ies = _concat(ies, v)
        return ies
    if isinstance(n, ast.BinOp):
        if isinstance(n.op, ast.Add):
            return _concat(_pe(n.left, env), _pe(n.right, env))
        if isinstance(n.op, ast.Div):
            return _join([_pe(n.left, env), _pe(n.right, env)])
        if isinstance(n.op, ast.Mod) and isinstance(n.left, ast.Constant) and isinstance(n.left.value, str):
            args = n.right.elts if isinstance(n.right, ast.Tuple) else [n.right]
            return _format(n.left.value, re.compile(r"%s"), [_pe(a, env) for a in args])
        return [None]
    if isinstance(n, ast.IfExp):
        return _uniune(_pe(n.body, env), _pe(n.orelse, env))
    if isinstance(n, ast.BoolOp):
        return _uniune(*[_pe(v, env) for v in n.values])
    if isinstance(n, ast.Attribute) and n.attr == "parent":
        return [_dirname(v) if v is not None else None for v in _pe(n.value, env)]
    if isinstance(n, ast.Call) and not n.keywords:
        d = _dotted(n.func)
        if d in _CALE:
            return _join([_pe(a, env) for a in n.args]) if n.args else [None]
        if d in _ID and len(n.args) == 1:
            return _pe(n.args[0], env)
        if d == "os.path.dirname" and len(n.args) == 1:
            return [_dirname(v) if v is not None else None for v in _pe(n.args[0], env)]
        if isinstance(n.func, ast.Attribute):
            if n.func.attr in _ID_ATTR and not n.args:
                return _pe(n.func.value, env)
            if n.func.attr in _JOIN_ATTR:
                return _join([_pe(n.func.value, env)] + [_pe(a, env) for a in n.args])
            if n.func.attr == "format" and isinstance(n.func.value, ast.Constant) \
                    and isinstance(n.func.value.value, str):
                return _format(n.func.value.value, re.compile(r"\{\}"), [_pe(a, env) for a in n.args])
    return [None]


def _format(sablon, rx, args):
    parti = rx.split(sablon)
    if len(parti) - 1 != len(args):
        return [None]
    ies = [parti[0]]
    for a, rest in zip(args, parti[1:]):
        ies = _concat(_concat(ies, a), [rest])
    return ies


_COMPUSE = tuple(getattr(ast, n) for n in ("If", "For", "AsyncFor", "While", "With", "AsyncWith", "Try", "TryStar",
                                           "FunctionDef", "AsyncFunctionDef", "ClassDef", "Match") if hasattr(ast, n))
_BUCLE = tuple(getattr(ast, n) for n in ("For", "AsyncFor", "While"))


class _Py:
    """O singură trecere peste arbore; pentru fiecare instrucțiune (sau antet de instrucțiune compusă) păstrează mediul
    de dinainte de ea, ca `la(pos)` să răspundă fără o nouă trecere."""

    def __init__(self, cod):
        self.rec, self.adanc, self.cost = True, 0, 0
        self.ever, self.reg, self.ultim = {}, [], None
        self.mod = 0
        self.linii = [0]
        for m in re.finditer("\n", cod):
            self.linii.append(m.end())
        self.cod = cod

    def off(self, lin, col):
        s = self.linii[lin - 1]
        if self.cod.isascii():
            return s + col
        sfarsit = self.linii[lin] if lin < len(self.linii) else len(self.cod)
        return s + len(self.cod[s:sfarsit].encode("utf-8")[:col].decode("utf-8", "ignore"))

    def inregistreaza(self, a, b, env):
        cheie = (id(env), self.mod)
        if self.ultim is None or self.ultim[0] != cheie:
            self.cost += len(env) + 1
            if self.cost > _BUGET:
                raise _Buget()
            self.ultim = (cheie, dict(env))
        self.reg.append((a, b, self.ultim[1]))

    def la(self, pos):
        """Mediul (nume -> valori) valabil în punctul `pos`."""
        i = bisect.bisect_right(self.reg, (pos, float("inf"), None)) - 1
        return self.reg[i][2] if i >= 0 else {}

    def seteaza(self, env, nume, vals):
        self.mod += 1
        env[nume] = vals
        self.ever[nume] = _uniune(self.ever.get(nume, []), vals)

    def leaga(self, env, t, v, val):
        """Leagă ținta `t` la nodul valoare `v` (sau la valorile `val` deja calculate)."""
        if isinstance(t, ast.Name):
            self.seteaza(env, t.id, val if val is not None else _pe(v, env))
        elif isinstance(t, (ast.Tuple, ast.List)):
            if isinstance(v, (ast.Tuple, ast.List)) and len(v.elts) == len(t.elts) \
                    and not any(isinstance(e, ast.Starred) for e in v.elts + t.elts):
                for a, b in zip(t.elts, v.elts):
                    self.leaga(env, a, b, None)
            else:
                for a in t.elts:
                    self.leaga(env, a.value if isinstance(a, ast.Starred) else a, None, [None])

    def necunoscute(self, env, t):
        self.leaga(env, t, None, [None])

    def blocuri(self, s):
        for camp in ("body", "orelse", "finalbody"):
            b = getattr(s, camp, None)
            if isinstance(b, list):
                yield b
        for h in getattr(s, "handlers", []) or []:
            yield h.body
        for c in getattr(s, "cases", []) or []:
            yield c.body

    def bloc(self, stmts, env):
        for s in stmts:
            self.stmt(s, env)

    def stmt(self, s, env):
        if self.rec:
            a = self.off(s.lineno, s.col_offset)
            b = self.off(s.end_lineno, s.end_col_offset)
            if isinstance(s, _COMPUSE):
                b = min([self.off(x[0].lineno, x[0].col_offset) for x in self.blocuri(s) if x] + [b])
            self.inregistreaza(a, b, env)
        if isinstance(s, ast.Assign):
            val = _pe(s.value, env)
            for t in s.targets:
                self.leaga(env, t, s.value, val if isinstance(t, ast.Name) else None)
        elif isinstance(s, ast.AnnAssign):
            if s.value is not None:
                self.leaga(env, s.target, s.value, None)
        elif isinstance(s, ast.AugAssign):
            if isinstance(s.target, ast.Name):
                if isinstance(s.op, ast.Add):
                    self.seteaza(env, s.target.id, _concat(env.get(s.target.id, [None]), _pe(s.value, env)))
                else:
                    self.seteaza(env, s.target.id, [None])
        elif isinstance(s, ast.If):
            t, e = dict(env), dict(env)
            self.bloc(s.body, t)
            self.bloc(s.orelse, e)
            self.inlocuieste(env, _unesc(t, e))
        elif isinstance(s, _BUCLE):
            self.bucla(s, env)
        elif isinstance(s, (ast.With, getattr(ast, "AsyncWith", ast.With))):
            for it in s.items:
                if it.optional_vars is not None:
                    self.necunoscute(env, it.optional_vars)
            self.bloc(s.body, env)
        elif isinstance(s, (ast.Try, getattr(ast, "TryStar", ast.Try))):
            b = dict(env)
            self.bloc(s.body, b)
            o = dict(b)
            self.bloc(s.orelse, o)
            rez = o
            for h in s.handlers:
                hh = _unesc(env, b)
                if h.name:
                    self.seteaza(hh, h.name, [None])
                self.bloc(h.body, hh)
                rez = _unesc(rez, hh)
            self.bloc(s.finalbody, rez)
            self.inlocuieste(env, rez)
        elif isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef)):
            interior = dict(env)
            a = s.args
            for p in a.posonlyargs + a.args + a.kwonlyargs + [x for x in (a.vararg, a.kwarg) if x]:
                interior[p.arg] = [None]
            self.bloc(s.body, interior)
            self.seteaza(env, s.name, [None])
        elif isinstance(s, ast.ClassDef):
            self.bloc(s.body, dict(env))
            self.seteaza(env, s.name, [None])
        elif isinstance(s, ast.Delete):
            for t in s.targets:
                if isinstance(t, ast.Name):
                    env.pop(t.id, None)
        elif isinstance(s, (ast.Import, ast.ImportFrom)):
            for a in s.names:
                self.seteaza(env, (a.asname or a.name).split(".")[0], [None])
        elif getattr(ast, "Match", None) and isinstance(s, ast.Match):
            rez = dict(env)
            for c in s.cases:
                cc = dict(env)
                self.bloc(c.body, cc)
                rez = _unesc(rez, cc)
            self.inlocuieste(env, rez)

    def inlocuieste(self, env, nou):
        self.mod += 1
        env.clear()
        env.update(nou)

    def bucla(self, s, env):
        interior = dict(env)
        if not isinstance(s, ast.While):
            self.necunoscute(interior, s.target)
        if self.rec and self.adanc < 3:
            # prima trecere nu înregistrează: valorile de la iterația următoare ajung la a doua
            self.rec = False
            try:
                self.bloc(s.body, interior)
            finally:
                self.rec = True
            interior = _unesc(env, interior)
        self.adanc += 1
        corp = dict(interior)
        self.bloc(s.body, corp)
        self.adanc -= 1
        e = dict(env)
        self.bloc(s.orelse, e)
        self.inlocuieste(env, _unesc(env, interior, corp, e))


def _unesc(*envs):
    """Îmbinarea mediilor din ramuri: reuniunea valorilor posibile."""
    ies = {}
    for e in envs:
        for k, v in e.items():
            ies[k] = _uniune(ies[k], v) if k in ies else list(v)
    return ies


def _analiza_py(cod):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        arbore = ast.parse(cod)
    p = _Py(cod)
    env = {}
    p.bloc(arbore.body, env)
    p.reg.append((len(cod), len(cod) + 1, env))     # starea de după ultima instrucțiune
    p.reg.sort(key=lambda x: x[:2])
    return p


# ---------------------------------------------------------------- node / ruby / perl (regex)
_RX_MASCA = {
    "node": re.compile(r"'(?:[^'\\]|\\.)*(?:'|\Z)|\"(?:[^\"\\]|\\.)*(?:\"|\Z)|`(?:[^`\\]|\\.)*(?:`|\Z)"
                       r"|//[^\n]*|/\*.*?(?:\*/|\Z)", re.S),
    "ruby": re.compile(r"'(?:[^'\\]|\\.)*(?:'|\Z)|\"(?:[^\"\\]|\\.)*(?:\"|\Z)|`(?:[^`\\]|\\.)*(?:`|\Z)"
                       r"|#(?!\{)[^\n]*", re.S),
    "perl": re.compile(r"'(?:[^'\\]|\\.)*(?:'|\Z)|\"(?:[^\"\\]|\\.)*(?:\"|\Z)|`(?:[^`\\]|\\.)*(?:`|\Z)"
                       r"|(?<!\$)#[^\n]*", re.S),
}
_NL = re.compile(r"[^\n]")


def _masca(cod, fam):
    """Literalele și comentariile devin spații (ghilimelele de capăt rămân); lungimea rămâne."""
    def f(m):
        t = m.group()
        if t[0] in "'\"`":
            if len(t) >= 2 and t[-1] == t[0]:
                return t[0] + _NL.sub(" ", t[1:-1]) + t[0]
            return t[0] + _NL.sub(" ", t[1:])
        return _NL.sub(" ", t)
    return _RX_MASCA[fam].sub(f, cod)


_PERECHE = {")": "(", "]": "[", "}": "{"}


def _top(m, ops):
    """Pozițiile (start, lungime) ale operatorilor din `ops` (regex) la nivel 0 de paranteze, în textul mascat `m`."""
    ies, adanc = [], 0
    rx = re.compile(ops)
    for i, c in enumerate(m):
        if c in "([{":
            adanc += 1
        elif c in ")]}":
            adanc -= 1
        elif adanc == 0:
            t = rx.match(m, i)
            if t and t.end() > i:
                ies.append((i, t.end() - i))
    return ies


def _taie(e, m, poz):
    """Împarte `e` la pozițiile (start, lungime) date."""
    ies, a = [], 0
    for i, l in poz:
        ies.append(e[a:i])
        a = i + l
    ies.append(e[a:])
    return ies


def _inchide(m, i):
    """Poziția parantezei care închide m[i] (dacă m[i] deschide), altfel -1."""
    adanc = 0
    for j in range(i, len(m)):
        if m[j] in "([{":
            adanc += 1
        elif m[j] in ")]}":
            adanc -= 1
            if adanc == 0:
                return j
    return -1


_RX_JOIN = re.compile(r"(?:os\.path\.join|path\.join|path\.posix\.join|path\.resolve|File\.join|Path\.join|"
                      r"File\.expand_path|File\.absolute_path|Pathname\.new|File::Spec->catfile|File::Spec->catdir|"
                      r"catfile|catdir)\s*\(")
_RX_ID = re.compile(r"[$@]?[A-Za-z_][\w$]*")
_ESC = {"n": "\n", "t": "\t", "r": "\r"}


def _desc(s):
    return re.sub(r"\\(.)", lambda m: _ESC.get(m.group(1), m.group(1)), s, flags=re.S)


def _interpolat(corp, q, fam, env):
    """Valorile unui literal cu ghilimele `q` (corp = textul dintre ghilimele); interpolarea doar cu variabile cunoscute."""
    if fam == "node" and q == "`":
        rx = re.compile(r"\$\{\s*([A-Za-z_$][\w$]*)\s*\}|\$\{")
    elif fam == "ruby" and q in '"`':
        rx = re.compile(r"#\{\s*([A-Za-z_]\w*)\s*\}|#\{|#[@$]")
    elif fam == "perl" and q in '"`':
        rx = re.compile(r"(?<!\\)(?:\$(\w+)(?![\w\[{]|->)|\$\{(\w+)\}|[$@][\w{])")
    else:
        return [_desc(corp)] if q != "`" or fam == "node" else [None]
    ies, a = [""], 0
    for m in rx.finditer(corp):
        nume = next((g for g in m.groups() if g), None)
        ies = _concat(ies, [_desc(corp[a:m.start()])])
        ies = _concat(ies, list(env.get(nume, [None])) if nume else [None])
        a = m.end()
    return _concat(ies, [_desc(corp[a:])])


def _ev(e, env, fam, adanc=0):
    e = e.strip()
    if not e or adanc > 12:
        return [None]
    m = _masca(e, fam)
    if m[0] == "(" and _inchide(m, 0) == len(m) - 1:
        return _ev(e[1:-1], env, fam, adanc + 1)
    sau = _top(m, r"\|\||\?\?|\bor\b(?!\s*=)" if fam != "node" else r"\|\||\?\?")
    if sau:
        return _uniune(*[_ev(x, env, fam, adanc + 1) for x in _taie(e, m, sau)])
    for i, _ in _top(m, r"\?(?![.?])"):
        for j, _ in _top(m[i + 1:], r":(?!:)"):
            return _uniune(_ev(e[i + 1:i + 1 + j], env, fam, adanc + 1), _ev(e[i + 2 + j:], env, fam, adanc + 1))
        return [None]
    op = r"\+(?!\+)" if fam != "perl" else r"(?<![\d.])\.(?![\d.=])"
    plus = [(i, l) for i, l in _top(m, op) if m[:i].strip() and m[i + l:].strip()]
    if plus:
        ies = [""]
        for x in _taie(e, m, plus):
            ies = _concat(ies, _ev(x, env, fam, adanc + 1))
        return ies
    j = _RX_JOIN.match(m)
    if j and _inchide(m, j.end() - 1) == len(m) - 1:
        pozv = _top(m[j.end():-1], ",")
        arg = e[j.end():-1]
        parti = [x for x in _taie(arg, m[j.end():-1], pozv) if x.strip()]
        return _join([_ev(x, env, fam, adanc + 1) for x in parti]) if parti else [None]
    q = m[0]
    if q in "'\"`" and len(m) >= 2 and m[-1] == q and q not in m[1:-1]:
        return _interpolat(e[1:-1], q, fam, env)
    if _RX_ID.fullmatch(e):
        return list(env.get(e.lstrip("$@"), [None]))
    return [None]


def _fin(m, i):
    """Sfârșitul expresiei care începe la `i` în textul mascat: `;`, `,` sau paranteză neînchisă la nivel 0, ori linie
    nouă fără operator în coadă."""
    adanc, n = 0, len(m)
    for j in range(i, n):
        c = m[j]
        if c in "([{":
            adanc += 1
        elif c in ")]}":
            if adanc == 0:
                return j
            adanc -= 1
        elif adanc == 0:
            if c in ";,":
                return j
            if c == "\n":
                inainte = m[i:j].rstrip()
                if not re.search(r"(?:\+|\.|\|\||&&|\?|:|\\|\bor|\band)$", inainte) or not inainte:
                    return j
    return n


_RX_ATR = {
    "node": re.compile(r"(?<![\w$.])(?:(?:const|let|var)\s+)?([A-Za-z_$][\w$]*)\s*(\+?=)(?![=>])"),
    "ruby": re.compile(r"(?<![\w@$.:])[@$]{0,2}([A-Za-z_]\w*)\s*(\+?=)(?![=~>])"),
    "perl": re.compile(r"(?<![\w$])\$([A-Za-z_]\w*)\s*(\.?=)(?![=~])"),
}
_RAMURA = {
    "node": re.compile(r"\b(?:if|else|switch|case|for|while|do|try|catch|finally)\b|[{}?]|&&|\|\|"),
    "ruby": re.compile(r"\b(?:if|else|elsif|unless|case|when|while|until|for|rescue|ensure|begin|do|and|or)\b"
                       r"|[{}?]|&&|\|\|"),
    "perl": re.compile(r"\b(?:if|else|elsif|unless|while|until|for|foreach|and|or)\b|[{}?]|&&|\|\|"),
}
_MODIF = re.compile(r"\s(?:if|unless|while|until|for|foreach)\b")


class _Rx:
    """Atribuirile din codul node/ruby/perl, evaluate o singură dată în ordinea textului; `la(pos)` ia ultima stare
    dinaintea lui `pos`."""

    def __init__(self, cod, fam):
        m = _masca(cod, fam)
        env, ultim = {}, {}
        self.ever, self.ev = {}, {}
        for t in _RX_ATR[fam].finditer(m):
            nume, op = t.group(1), t.group(2)
            # `x = y if c`: modificator, atribuirea e condiționată
            sfarsit = _fin(m, t.end())
            cond = False
            if fam in ("ruby", "perl"):
                k = _MODIF.search(m, t.end(), sfarsit)
                if k:
                    cond = True
                    sfarsit = k.start()
            vals = _ev(cod[t.end():sfarsit], env, fam)
            if op[0] in "+.":
                vals = _concat(env.get(nume, [None]), vals)
            self.ever[nume] = _uniune(self.ever.get(nume, []), vals)
            precedent = ultim.get(nume, t.start())
            env[nume] = _uniune(env.get(nume, []), vals) if cond or _RAMURA[fam].search(m, precedent, t.start()) \
                else vals
            ultim[nume] = t.start()
            self.ev.setdefault(nume, []).append((t.start(), env[nume]))

    def la(self, pos, nume=None):
        if pos is None:
            return {k: v for k, v in self.ever.items() if nume is None or k in nume}
        ies = {}
        for k, lst in self.ev.items():
            if nume is None or k in nume:
                i = bisect.bisect_left(lst, (pos,)) - 1
                if i >= 0:
                    ies[k] = lst[i][1]
        return ies


class _PyAn:
    def __init__(self, cod):
        self.p = _analiza_py(cod)

    def la(self, pos, nume=None):
        env = self.p.ever if pos is None else self.p.la(pos)
        return {k: v for k, v in env.items() if nume is None or k in nume}


_cache = [None, None, None]


def _analiza(cod, fam):
    """Analiza lui `cod` (păstrată pentru ultimul cod: `tinte_cod` întreabă pentru fiecare apel de scriere); None dacă
    codul nu se poate analiza."""
    if _cache[0] is cod or (_cache[1] == fam and _cache[0] == cod):
        return _cache[2]
    try:
        an = _PyAn(cod) if fam == "python" else _Rx(cod, fam)
    except Exception:       # includ RecursionError, SyntaxError, _Buget: analiza nu are voie să strice hook-ul
        an = None
    _cache[:] = [cod, fam, an]
    return an


# ---------------------------------------------------------------- interfața
def constante(cod: str, familie: str, pos: int | None = None) -> dict[str, str]:
    """Variabilele din `cod` (de familia `familie`: python, node, ruby, perl) cu valori constante de tip cale: numele
    variabilei, fără sigil (`$`, `@`), la valorile ei literale, separate prin `SEP` (\\x00) când sunt mai multe
    (ramuri, reatribuiri). O variabilă care poate fi și altceva decât o constantă lipsește din rezultat.

    `pos` = poziția (în `cod`) a folosirii: atunci contează doar ce se știe până acolo (python: pe ramuri, ultima valoare
    înainte de folosire; node/ruby/perl: atribuirile în linie dreaptă se înlocuiesc, cele din ramuri se reunesc). Fără
    `pos`, toate valorile atribuite vreodată. Orice problemă de analiză (cod invalid, prea mare) dă {}."""
    if familie not in _FAM or len(cod) > _PLAFON:
        return {}
    an = _analiza(cod, familie)
    if an is None:
        return {}
    return {k: v for k, v in ((k, _curat(v)) for k, v in an.la(pos).items()) if v is not None}


def _eval(expr, env, familie):
    if familie == "python":
        expr = expr.strip()
        # Un nume ASCII are aceeași semantică precum ast.Name, fără reconstrucția arborelui la fiecare apel.
        if expr.isascii() and expr.isidentifier() and not keyword.iskeyword(expr):
            return _curat(env.get(expr, [None]))
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            nod = ast.parse("(" + expr + "\n)", mode="eval").body
        return _curat(_pe(nod, env))
    return _curat(_ev(expr, env, familie))


def valoare_la(cod: str, expr: str, familie: str, pos: int) -> str | None:
    """Valorile posibile ale expresiei `expr` din `cod`, folosită în punctul `pos` (`d + "/f"`, `Path(d) / "f"`,
    `os.path.join(d, "f")`, `` `${d}/f` ``, `"$d/f"`, `File.join(d, "f")`, sau doar `d`), separate prin `SEP`. None dacă nu
    se poate stabili. E punctul de legare pentru `tinte_cod`: analiza lui `cod` se face o dată, apoi fiecare întrebare e ieftină."""
    try:
        if familie not in _FAM or len(cod) > _PLAFON or len(expr) > _PLAFON:
            return None
        an = _analiza(cod, familie)
        if an is None:
            return None
        nume = set(re.findall(r"[A-Za-z_][\w$]*", expr))
        return _eval(expr, {k: v for k, v in an.la(pos, nume).items()}, familie)
    except Exception:
        return None


def valoare(expr: str, consts: dict[str, str], familie: str) -> str | None:
    """Valorile posibile ale expresiei `expr` (text din cod: `d + "/f"`, `Path(d) / "f"`, `os.path.join(d, "f")`,
    `` `${d}/f` ``, `"$d/f"`, `File.join(d, "f")`), cu variabilele din `consts` (rezultatul `constante`); separate prin
    `SEP`. None dacă nu se poate stabili sau dacă nu e nimic constant."""
    try:
        if familie not in _FAM or len(expr) > _PLAFON:
            return None
        return _eval(expr, {k: v.split(SEP) for k, v in consts.items()}, familie)
    except Exception:
        return None
