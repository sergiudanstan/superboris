"""Comenzile care rulează un script din fișier sau o rețetă (`python3 x.py`, `make`, `npm run`, `npx`, `uv run`)."""
import json
import os
import re
import shlex
from pathlib import Path

from .cai import expanda
from .cod import scrie_cod, tinte_cod
from .interpretor import _args_node, _scurte, e_interpretor

# comenzile fără cod inline, dar care rulează un fișier sau o rețetă; interpretoarele (python3, bash, node, ruby, perl)
# ajung aici când `cod_interpretor` nu găsește cod inline
COMENZI_SCRIPT = {"make", "npm", "pnpm", "yarn", "npx", "uv", "source", "."}   # `source x.sh`, `. x.sh`: ca `bash x.sh`

MAX_FISIER = 200_000   # octeți: un script mai mare nu se citește (același plafon ca analiza codului, `cod.PLAFON`)
MAX_TINTE_MAKE = 50    # ținte make analizate, cel mult
ADANCIME_MAX = 6   # lanțuri de scripturi (`run.sh` → `build.sh` → scriere)
SPECIALE = {"all", "test", "tests", "check", "clean", "distclean", "install", "build", "default", "help", "run", "lint",
            "format", "fmt", "dist", "docs", "doc", "deploy", "dev", "start", "stop", "setup", "bench", "coverage"}
_VAL_UV = {"--with", "-w", "--with-requirements", "--with-editable", "--python", "-p", "--project", "--directory",
           "--env-file", "--extra", "--group", "--package", "--index", "--default-index", "--index-url", "-i",
           "--extra-index-url", "--find-links", "-f", "--exclude-newer", "--refresh-package", "--reinstall-package",
           "--upgrade-package", "-P", "--only-group", "--no-group", "--config-file", "--cache-dir", "--link-mode",
           "--index-strategy", "--resolution", "--prerelease", "--python-platform", "--color", "--keyring-provider"}
_VAL_NPM = {"--prefix", "-C", "--cwd", "--dir", "-w", "--workspace", "--filter", "-F", "--userconfig", "--registry"}
_LOCK = {"npm": "package-lock.json", "pnpm": "pnpm-lock.yaml", "yarn": "yarn.lock"}


def _citeste(cale) -> str | None:
    """Conținutul unui fișier existent de cel mult `MAX_FISIER` octeți, altfel None."""
    try:
        p = Path(cale)
        if not p.is_file() or p.stat().st_size > MAX_FISIER:
            return None
        return p.read_text(encoding="utf-8", errors="replace")
    except (OSError, ValueError):
        return None


def _cale(cwd, x) -> Path:
    return Path(cwd, expanda(x))


def _bash(cod, cwd, adancime, argumente=()) -> list[str]:
    from .bash import tinte_bash   # import local: `garda.bash` importă acest modul
    from .variabile import Mediu
    m = Mediu(cwd=cwd)
    for i, a in enumerate(argumente, 1):   # `$1`, `$2`…: argumentele scriptului
        m.atribuie(str(i), a)
    return tinte_bash(cod, str(cwd), adancime + 1, m)


# codul care își ia căile din argumente: atunci argumentele (fără flaguri) sunt ținte posibile
ARGV = re.compile(r"\bsys\.argv\b|\bargparse\b|\bprocess\.argv\b|\bARGV\b|@ARGV|\$ARGV\[")


def _din_cod(cod, familie, cwd, adancime) -> list[str]:
    """Doar țintele sigure ale unui script din fișier (argumente-țintă literale, comenzile lansate); `incert` se ignoră,
    altfel un runner mare (`graf.py`) ar fi refuzat fals."""
    if not scrie_cod(cod, familie):
        return []
    r = tinte_cod(cod, familie)
    rez = list(r["tinte"])
    for c in r["comenzi"]:
        rez += _bash(c, cwd, adancime)
    return rez


def _fisier_script(nume, args):
    """(familie, fișier-script, argumente) pentru `python3 [flaguri] x.py …`; None la `-m`, `-c`, stdin."""
    fam = "shell" if nume in ("source", ".") else e_interpretor(nume)
    if fam == "python":
        _, _, k, err = _scurte(args, {"c": 1, "m": "modul", "W": 1, "X": 1, "Q": 1}, set())
    elif fam == "ruby":
        _, _, k, err = _scurte(args, {"e": 1, "I": 1, "r": 1, "C": 1, "E": 1, "F": 1, "K": 1}, set())
    elif fam == "perl":
        _, _, k, err = _scurte(args, {"e": 1, "E": 1, "I": 1, "M": 1, "m": 1, "F": 1, "i": "suf"}, set())
    elif fam == "node":
        _, k, err = _args_node(args)
    elif fam == "shell":
        k, err = 0, None
        while k < len(args) and args[k].startswith(("-", "+")) and args[k] not in ("-", "--"):
            k += 1 + (args[k][1:].endswith(("o", "O")) and not args[k].startswith("--"))
        k += k < len(args) and args[k] == "--"
    else:
        return None
    if err or k >= len(args) or args[k] == "-":
        return None
    return fam, args[k], args[k + 1:]


def _interpretor(nume, args, cwd, adancime) -> list[str]:
    s = _fisier_script(nume, args)
    if not s:
        return []
    fam, f, rest = s
    cod = _citeste(_cale(cwd, f))
    if cod is None:
        return []
    if fam == "shell":
        return _bash(cod, cwd, adancime, rest)
    rez = _din_cod(cod, fam, cwd, adancime)
    if rest and ARGV.search(cod) and scrie_cod(cod, fam):
        rez += [a for a in rest if not a.startswith("-")]
    return rez


def _uv(args, cwd, adancime) -> list[str]:
    """`uv run [--script] [flaguri] x.py args` ca python; `uv run cmd args` ca `cmd args`."""
    from .bash import tinte_grup
    if not args or args[0] != "run":
        from .comenzi import _uv_sync   # `uv sync|lock|add|venv|pip install`: .venv, uv.lock în proiect
        return _uv_sync(args)
    i, script = 1, False
    while i < len(args):
        a = args[i]
        if a == "--":
            i += 1
            break
        if not a.startswith("-") or a == "-":
            break
        script |= a == "--script"
        if a in ("--directory",) and i + 1 < len(args):
            cwd = str(_cale(cwd, args[i + 1]))
        elif a.startswith("--directory="):
            cwd = str(_cale(cwd, a.split("=", 1)[1]))
        i += 1 + (a in _VAL_UV)
    rest = args[i:]
    if not rest:
        return []
    if script or (rest[0].endswith(".py") and not e_interpretor(rest[0])):
        return _interpretor("python3", rest, cwd, adancime)
    if adancime >= ADANCIME_MAX:
        return []
    return tinte_grup([rest[0].rsplit("/", 1)[-1], rest[1:], None, None], Path(cwd), adancime + 1)


# ---------------------------------------------------------------------------------------------------- make

def _linii_make(text):
    """Liniile logice (continuările cu `\\` unite), fără comentariile întregi (rețetele păstrează `#`)."""
    rez, tamp = [], ""
    for brut in text.splitlines():
        if tamp:
            brut = tamp + " " + brut.strip()
        if brut.endswith("\\"):
            tamp = brut[:-1]
            continue
        tamp = ""
        rez.append(brut)
    return rez


def _expandeaza_make(s, var, ts=None):
    """`$(X)`/`${X}` din variabilele cunoscute; `$@ $< $^ $*`; `$$` → `$`; necunoscutele rămân `${X}` (garda de bash)."""
    ts = ts or {}
    for _ in range(3):
        nou = re.sub(r"\$\(MAKE\)|\$\{MAKE\}", "make", s)
        nou = re.sub(r"\$\((\w+)\)|\$\{(\w+)\}",
                     lambda m: var.get(m.group(1) or m.group(2), "\0{" + (m.group(1) or m.group(2)) + "}"), nou)
        if nou == s:
            break
        s = nou
    s = re.sub(r"\$([@<^*])", lambda m: ts.get(m.group(1), ""), s)
    return s.replace("$$", "$").replace("\0{", "${")


def _parseaza_make(text, var):
    """({țintă: [(deps, rețetă)]}, ordinea țintelor, phony) din liniile unui Makefile (fără regulile-model)."""
    reguli, ordine, phony = {}, [], set()
    curente = []
    for linie in _linii_make(text):
        if linie.startswith("\t"):
            for t in curente:
                if reguli[t]:
                    reguli[t][-1][1].append(linie[1:])
            continue
        curente = []
        s = linie.strip()
        if not s or s.startswith("#"):
            continue
        a = re.fullmatch(r"(?:export\s+|override\s+)?(\w+)\s*(?:[:?+]?:?=)\s*(.*)", s)
        if a:
            if a.group(1) not in var:
                var[a.group(1)] = a.group(2).split("#")[0].strip()
            continue
        if re.match(r"(ifn?eq|ifn?def|else|endif|include|-include|sinclude|define|endef|export|unexport|vpath)\b", s):
            continue
        m = re.fullmatch(r"([^:]+?)\s*::?\s*([^;=]*?)(?:\s*;\s*(.*))?", s)
        if not m or "=" in m.group(1):
            continue
        tinte = _expandeaza_make(m.group(1), var).split()
        deps = _expandeaza_make(m.group(2), var).split("|")[0].split()
        retete = [m.group(3)] if m.group(3) else []
        if tinte == [".PHONY"]:
            phony.update(deps)
            continue
        for t in tinte:
            if "%" not in t:
                reguli.setdefault(t, []).append((deps, list(retete)))
                if t not in ordine:
                    ordine.append(t)
                curente.append(t)
    return reguli, ordine, phony


def _reguli_model(text, var):
    """Regulile-model (`%.o: %.c`) cu rețetele lor: [(țintă, deps, rețetă)]."""
    rez, cur = [], None
    for linie in _linii_make(text):
        if linie.startswith("\t"):
            if cur is not None:
                cur[2].append(linie[1:])
            continue
        cur = None
        m = re.fullmatch(r"([^:=\s][^:=]*?)\s*::?\s*([^;=]*?)(?:\s*;\s*(.*))?", linie.strip())
        if m and "%" in m.group(1) and "=" not in m.group(1):
            cur = (_expandeaza_make(m.group(1), var).split()[0], _expandeaza_make(m.group(2), var).split("|")[0].split(),
                   [m.group(3)] if m.group(3) else [])
            rez.append(cur)
    return rez


def _make(args, cwd, adancime) -> list[str]:
    if adancime >= ADANCIME_MAX:
        return []
    d, f, cerute, var, i = cwd, None, [], {}, 0
    while i < len(args):
        a = args[i]
        if a in ("-n", "--dry-run", "--just-print", "--recon", "-q", "--question", "-p", "--print-data-base"):
            return []
        if a in ("-C", "--directory") and i + 1 < len(args):
            d = str(_cale(d, args[i + 1]))
            i += 1
        elif a.startswith("--directory="):
            d = str(_cale(d, a.split("=", 1)[1]))
        elif a.startswith("-C") and len(a) > 2 and not a.startswith("--"):
            d = str(_cale(d, a[2:]))
        elif a in ("-f", "--file", "--makefile") and i + 1 < len(args):
            f = args[i + 1]
            i += 1
        elif a.startswith(("--file=", "--makefile=")):
            f = a.split("=", 1)[1]
        elif a == "-j" and i + 1 < len(args) and args[i + 1].isdigit():
            i += 1
        elif a.startswith("-"):
            pass
        elif re.fullmatch(r"\w+=.*", a):
            n, v = a.split("=", 1)
            var[n] = v
        else:
            cerute.append(a)
        i += 1
    if f:
        mk = _cale(d, f)
    else:
        mk = next((p for p in (Path(d, n) for n in ("GNUmakefile", "makefile", "Makefile")) if p.is_file()), None)
    text = _citeste(mk) if mk else None
    if text is None:
        return []
    reguli, ordine, phony = _parseaza_make(text, var)
    modele = _reguli_model(text, var)
    prime = [t for t in ordine if not t.startswith(".")]
    de_facut, vazute, rez = list(cerute or prime[:1]), set(), []
    while de_facut and len(vazute) < MAX_TINTE_MAKE:
        t = de_facut.pop(0)
        if t in vazute:
            continue
        vazute.add(t)
        retete, deps = [], []
        for dp, rt in reguli.get(t, []):
            deps += dp
            retete += [(dp, r) for r in rt]
        if t not in reguli:   # regulă-model: `%.o` se potrivește cu `x.o`, tulpina e `x`
            for tinta_m, dp, rt in modele:
                pre, _, suf = tinta_m.partition("%")
                if t.startswith(pre) and t.endswith(suf) and len(t) > len(pre) + len(suf) - 1:
                    stem = t[len(pre):len(t) - len(suf)]
                    deps = [x.replace("%", stem) for x in dp]
                    retete = [(deps, r) for r in rt]
                    break
        if t in reguli or retete:
            if t not in phony and t not in SPECIALE and not t.startswith("."):
                rez.append(str(Path(d, t)))
        de_facut += [x for x in deps if x not in vazute]
        for dp, r in retete:
            ts = {"@": t, "<": dp[0] if dp else "", "^": " ".join(dp), "*": os.path.splitext(t)[0]}
            r = _expandeaza_make(r, var, ts).strip()
            while r[:1] in ("@", "-", "+", " ", "\t"):
                r = r[1:]
            if r:
                rez += _bash(r, d, adancime)
    return rez


# ---------------------------------------------------------------------------------------------------- npm

def _pachet(d: Path):
    """(folderul pachetului, `scripts` din package.json) căutat de la `d` în sus (npm face la fel)."""
    for r in (d, *list(d.parents)[:6]):
        text = _citeste(r / "package.json")
        if text is not None:
            try:
                sc = json.loads(text).get("scripts") or {}
                return r, sc if isinstance(sc, dict) else {}
            except (ValueError, AttributeError):
                return r, {}
    return None, {}


def _npm(nume, args, cwd, adancime) -> list[str]:
    if adancime >= ADANCIME_MAX:
        return []
    d, pozitionale, i, dupa = Path(cwd), [], 0, []
    while i < len(args):
        a = args[i]
        if a == "--":
            dupa = args[i + 1:]
            break
        if a in ("--prefix", "-C", "--cwd", "--dir") and i + 1 < len(args):
            d = _cale(d, args[i + 1])
            i += 1
        elif a.startswith(("--prefix=", "--cwd=", "--dir=")):
            d = _cale(d, a.split("=", 1)[1])
        elif a in _VAL_NPM:
            i += 1
        elif not a.startswith("-"):
            pozitionale.append(a)
        i += 1
    sub = pozitionale[0] if pozitionale else ("install" if nume == "yarn" else None)
    if sub is None:
        return []
    pkg, scripturi = _pachet(d)
    baza = pkg or d
    rez = []
    if sub in ("install", "ci", "i", "add", "install-test", "it", "clean-install", "isntall", "update", "up", "upgrade"):
        rez += [str(baza / "node_modules"), str(baza / _LOCK[nume])]
        lansate = [x for x in ("preinstall", "install", "postinstall", "prepare") if x in scripturi]
        if sub in ("install-test", "it"):
            lansate += [x for x in ("pretest", "test", "posttest") if x in scripturi]
        sc = [(x, "") for x in lansate]
    else:
        if sub in ("run", "run-script", "rum", "urn"):
            ratate = pozitionale[1:2]
            nume_sc, extra = (ratate[0] if ratate else None), pozitionale[2:]
        elif sub in ("test", "t", "tst"):
            nume_sc, extra = "test", pozitionale[1:]
        elif sub in ("start", "stop", "restart") or (nume != "npm" and sub in scripturi):
            nume_sc, extra = sub, pozitionale[1:]
        else:
            return []
        if not nume_sc:
            return []
        sc = []
        for x in (f"pre{nume_sc}", nume_sc, f"post{nume_sc}"):
            if x in scripturi:
                sc.append((x, shlex.join(extra + dupa) if x == nume_sc else ""))
    for x, ex in sc:
        cmd = scripturi.get(x)
        if isinstance(cmd, str):
            rez += _bash(cmd + (" " + ex if ex else ""), baza, adancime)
    return rez


def tinte_script(nume: str, args: list[str], cwd: str, adancime: int) -> list[str]:
    """Țintele (relative la `cwd` sau absolute) pe care le scrie o comandă ce rulează un script din fișier sau o rețetă:
    `python3 x.py`, `bash x.sh`, `node x.js`, `ruby`, `perl`, `uv run [--script] x.py`, `make`, `npm`/`pnpm`/`yarn`
    `run`|`test`|`install`, `npx`. `adancime` e adâncimea recursiei din `tinte_bash`; pentru recursie, funcția
    importă `tinte_bash` din `garda.bash` în interiorul ei (import local, fiindcă `garda.bash` importă acest modul).
    Un script din fișier dă doar țintele sigure (fără `incert`); rețetele make și scripturile npm se parsează recursiv
    (adâncime cel mult 3); `python3 -m pkg` și `npx` nu dau nimic."""
    if adancime > ADANCIME_MAX:
        return []
    try:
        args = [str(x) for x in args]
        if nume == "make":
            return _make(args, str(cwd), adancime)
        if nume in ("npm", "pnpm", "yarn"):
            return _npm(nume, args, str(cwd), adancime)
        if nume == "uv":
            return _uv(args, str(cwd), adancime)
        if nume == "npx":
            return []
        return _interpretor(nume, args, str(cwd), adancime)
    except Exception:
        return []


def tinte_executabil(cale: str, cwd: str, adancime: int, argumente=()) -> list[str]:
    """Țintele unui fișier rulat direct (`./x.sh`, `/cale/x.py`): interpretorul vine din shebang (`#!/usr/bin/env python3`),
    iar fără shebang din extensie (`.py`, `.sh`, `.js`, `.rb`, `.pl`). Fișier lipsă sau necunoscut: []."""
    try:
        f = _cale(cwd, cale)
        cod = _citeste(f)
        if cod is None or adancime > ADANCIME_MAX:
            return []
        prima = cod.split("\n", 1)[0]
        nume = None
        if prima.startswith("#!"):
            parti = prima[2:].split()
            if parti:
                nume = Path(parti[1] if parti[0].endswith("/env") and len(parti) > 1 else parti[0]).name
                if parti[0].endswith("/env") and len(parti) > 2 and parti[1] == "-S":
                    nume = Path(parti[2]).name
        if not nume or not e_interpretor(nume):
            nume = {".py": "python3", ".sh": "bash", ".js": "node", ".rb": "ruby", ".pl": "perl"}.get(f.suffix)
        return _interpretor(nume, [str(f), *argumente], str(cwd), adancime) if nume else []
    except Exception:
        return []
