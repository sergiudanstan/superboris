"""Variabilele shell cunoscute într-o comandă și expansiunea cuvintelor (`$X`, `${X}`, `~`)."""
import os
import re
from fnmatch import fnmatchcase
from itertools import islice, product

ATRIBUIRI = {"export", "local", "declare", "readonly", "typeset"}   # `export X=v`: atribuirile de după ele contează
SUPLIMENTARE = ("HOME", "PWD", "TMPDIR")   # din mediul procesului (PWD: cwd-ul, dacă `Mediu` îl știe)
MAXIM = 64   # expansiuni ale unui cuvânt, cel mult (restul se ignoră: hook-ul nu întârzie)
_REF = re.compile(r"\$(?:(\w+)|\{([^{}]*)\})")
_OP = re.compile(r"(\w+)(:-|##|#|%%|%)(.*)", re.S)
_NUME = re.compile(r"\w+")


MAX_LUNG = 4096   # caractere: o expansiune mai lungă rămâne textuală (memoria nu crește exponențial)

class Mediu:
    """Variabilele shell cunoscute într-un punct al comenzii. `tinte_bash` ține un `Mediu` pe comandă; un subshell și
    recursia (`$( … )`, `bash -c`, `eval`) primesc o `copie()`. `variabile`: valoarea unică; `bucle`: variabilele cu mai
    multe valori (`for f in a b c`)."""

    def __init__(self, variabile=None, bucle=None, cwd=None):
        self.variabile: dict[str, str] = dict(variabile or {})
        self.bucle: dict[str, list[str]] = {k: list(v) for k, v in (bucle or {}).items()}
        self.cwd = cwd

    def atribuie(self, nume: str, valoare: str) -> None:
        """Atribuirea `nume=valoare` dintr-o poziție de comandă; valoarea se expandează în mediul de acum
        (`D=$D/x`, `D=~/x`)."""
        val = expandeaza(valoare, self)
        self.variabile.pop(nume, None)
        self.bucle.pop(nume, None)
        if len(val) == 1:
            self.variabile[nume] = val[0]
        else:
            self.bucle[nume] = val

    def leaga_bucla(self, nume: str, valori: list[str]) -> None:
        """`for nume in valori`: variabila ia pe rând toate valorile (expandate de apelant)."""
        self.variabile.pop(nume, None)
        self.bucle[nume] = list(dict.fromkeys(valori)) or [""]

    def copie(self) -> "Mediu":
        return Mediu(self.variabile, self.bucle, self.cwd)

    def valori(self, nume: str):
        """Valorile cunoscute ale variabilei, sau None."""
        if nume in self.bucle:
            return self.bucle[nume]
        if nume in self.variabile:
            return [self.variabile[nume]]
        if nume == "PWD" and self.cwd:
            return [str(self.cwd)]
        if nume in SUPLIMENTARE and os.environ.get(nume):
            return [os.environ[nume]]
        return None


def _taie(val: str, op: str, model: str, mediu: Mediu) -> list[str]:
    """`${X%suf}`, `${X%%suf}`, `${X#pref}`, `${X##pref}` cu model glob simplu."""
    rez = []
    for m in expandeaza(model, mediu):
        sufix, lung = op[0] == "%", len(op) == 2
        n = len(val)
        taieturi = range(n + 1) if (sufix == lung) else range(n, -1, -1)   # cel mai lung: de la capătul care taie mai mult
        out = val
        for i in taieturi:
            parte = val[i:] if sufix else val[:i]
            if fnmatchcase(parte, m):
                out = val[:i] if sufix else val[i:]
                break
        rez.append(out)
    return rez


def _ref(nume: str, corp, mediu: Mediu):
    """Alternativele unei referințe, sau None dacă rămâne textual."""
    if corp is None:
        return mediu.valori(nume)
    m = _OP.fullmatch(corp)
    if m:
        nume, op, arg = m.groups()
        vals = mediu.valori(nume)
        if op == ":-":
            if vals and any(vals):
                return [v for v in vals if v]
            return expandeaza(arg, mediu)
        if vals is None:
            return None
        return [x for v in vals for x in _taie(v, op, arg, mediu)]
    if _NUME.fullmatch(corp):
        return mediu.valori(corp)
    return None


def expandeaza(cuvant: str, mediu: Mediu) -> list[str]:
    """Expansiunile posibile ale unui cuvânt (`$X`, `${X}`, `${X:-d}`, `${X%suf}`, `${X#pref}`, `~`) în `mediu`; o
    variabilă necunoscută lasă cuvântul neschimbat (variabilele de buclă dau toate valorile). Întoarce mereu cel
    puțin un element."""
    if cuvant == "~" or cuvant.startswith("~/"):
        acasa = os.environ.get("HOME") or os.path.expanduser("~")
        cuvant = acasa + cuvant[1:]
    if "$" not in cuvant:
        return [cuvant]
    bucati, i = [], 0   # fiecare bucată: listă de alternative
    for m in _REF.finditer(cuvant):
        if m.start() > i:
            bucati.append([cuvant[i:m.start()]])
        alt = _ref(m.group(1) or "", None, mediu) if m.group(1) else _ref("", m.group(2), mediu)
        bucati.append(alt if alt else [m.group(0)])
        i = m.end()
    if i < len(cuvant):
        bucati.append([cuvant[i:]])
    if sum(max(map(len, b), default=0) for b in bucati) > MAX_LUNG:   # `X=$X$X` repetat: necunoscut, nu exponențial
        return [cuvant]
    rez = ["".join(c) for c in islice(product(*bucati), MAXIM)]
    return list(dict.fromkeys(rez)) or [cuvant]
