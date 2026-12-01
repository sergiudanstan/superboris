#!/usr/bin/env python3
"""Hook PreToolUse (Write, Edit, NotebookEdit, Bash): garda dispecerului.

Cât lucrează un agent al unui graf (o rulare cu un nod `ruleaza`/`coordonare`, stare proaspătă), dispecerul (sesiunea
Claude care orchestrează) nu scrie în folderul rulării în afara lui `_graf/`: runner-ul i-ar atribui scrierea agentului
(`scrieri_in_afara`) și i-ar respinge lucrarea (A/B calc_py și AB_delta, 01.12.2026). Scrierea e refuzată cu mesaj clar;
dispecerul scrie în scratchpad sau după ce agenții termină. Agenții înșiși (INVATARE_OPRIT=1 în panoul pornit de graf.py)
nu sunt atinși. Ocolire intenționată: SUPERBORIS_DISPECER_LIBER=1.

Doar biblioteca standard. Orice excepție sau intrare neînțeleasă dă ieșire 0, fără nimic (hook-ul nu blochează din eroare).
Pentru Bash garda e euristică: se uită la comenzile care scriu (redirecționări, tee, cp, mv, mkdir, touch, rm, sed -i/-I,
dd of=, …), pe fiecare linie, urmărește `cd`/`pushd` și subshell-urile, parsează recursiv `bash -c`/`sh -c` și heredoc-urile
date unui shell, iar la codul inline al unui interpretor (`python3 -c`, `python3 - <<EOF`, `node -e`, `ruby -e`,
`perl -e`/`-i`) ia drept ținte literalii care arată a cale, dacă detectorul vede o scriere. Nu citește scripturile din fișiere
(`python3 script.py`) și nu vede căile construite din variabile: refuzul ei e o plasă, nu o garanție.
"""
import bisect
import json
import os
import re
import shlex
import sys
import time
from pathlib import Path

PROASPAT = 30 * 60  # secunde: o stare neatinsă de atâta timp e a unei rulări moarte, nu a unui agent care lucrează
ACTIVE = ("ruleaza", "coordonare")
SCRIE = {"tee", "cp", "mv", "mkdir", "touch", "rm", "rmdir", "ln", "install", "dd", "truncate", "chmod", "rsync", "patch",
         "unlink", "mktemp", "awk", "gawk", "curl", "wget", "tar", "unzip", "git"}
_TINTA = {"-t", "--target-directory"}
# flagurile urmate de o valoare care nu e țintă (`truncate -s 0`, `sed -e EXPR`); `-t DIR` e ținta lui cp/mv/ln/install
VALORI = {"cp": _TINTA | {"-S", "--suffix"}, "mv": _TINTA | {"-S", "--suffix"}, "ln": _TINTA | {"-S", "--suffix"},
          "install": _TINTA | {"-m", "-o", "-g", "-S", "--mode", "--owner", "--group", "--suffix"},
          "truncate": {"-s", "-r", "--size", "--reference"},
          "sed": {"-e", "-f", "--expression", "--file", "-l", "--line-length"},
          "chmod": {"--reference"},  # F e fișierul de referință (citit), nu ținta
          "rsync": {"-e", "--rsh"}, "touch": {"-t", "-d", "-r", "--date", "--reference"}, "patch": {"-i", "--input", "-p", "-d", "--directory", "-o", "--output"}}
EXPR = {"-e", "-f", "--expression", "--file"}  # sed: expresia dată prin flag (atunci toate poziționalele sunt fișiere)
# comenzile GNU cu getopt_long, care acceptă orice prefix unic al unei opțiuni lungi (`--targ` = `--target-directory`);
# rsync (popt) nu face abrevieri. Opțiunile lungi cunoscute: cele din VALORI, plus cele de mai jos (fără valoare separată)
GNU = {"cp", "mv", "ln", "install", "truncate", "sed", "touch", "patch", "chmod", "tar"}
LUNGI = {"sed": {"--in-place"}, "install": {"--directory"},
         "tar": {"--extract", "--get", "--create", "--append", "--update", "--list", "--to-stdout", "--file", "--directory"}}
MOD = re.compile(r"-[rwxXstugoa0-7,+=-]+")  # chmod: `-x`, `-rwx`, `-x,g+w` sunt modul, nu flaguri


def lung_intreg(nume, lung):
    """Opțiunea lungă întreagă pe care o abreviază `lung` (`cp --targ` → `--target-directory`), dacă e prefixul unei
    singure opțiuni cunoscute a comenzii GNU `nume`; altfel `lung` neschimbat (un prefix ambiguu GNU îl refuză oricum)."""
    cunoscute = {f for f in VALORI.get(nume, ()) if f.startswith("--")} | LUNGI.get(nume, set())
    if nume not in GNU or lung in cunoscute or len(lung) < 3:
        return lung
    potrivite = [f for f in cunoscute if f.startswith(lung)]
    return potrivite[0] if len(potrivite) == 1 else lung


def stari_rulare(radacina):
    """Fișierele stare.json ale unei rulări: `_graf/stare.json` și cele din subfoldere (`_graf/analiza/`)."""
    g = radacina / "_graf"
    return [g / "stare.json", *sorted(g.glob("*/stare.json"))]


def activa(radacina, acum=None):
    """Numele nodului care lucrează acum în rularea din `radacina`, sau None."""
    acum = time.time() if acum is None else acum
    for f in stari_rulare(radacina):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            ceas = max([f.stat().st_mtime] + [m.stat().st_mtime for m in (f.parent / "log").glob("evenimente.jsonl")])
        except (OSError, ValueError):
            continue
        if not isinstance(d, dict) or d.get("final") or acum - ceas > PROASPAT:
            continue
        for nid, n in (d.get("noduri") or {}).items():
            if isinstance(n, dict) and n.get("status") in ACTIVE:
                return nid
    return None


def radacina_rularii(p):
    """(rădăcina, relativ) dacă `p` e într-un folder cu `_graf/`, în afara lui `_graf/`; altfel None."""
    p = Path(os.path.realpath(p))
    for r in (p, *p.parents):
        if (r / "_graf").is_dir():
            rel = p.relative_to(r)
            return None if rel.parts[:1] == ("_graf",) else (r, rel)
    return None


# --- a1/preproceseaza.py ---
_META = " \t\n;&|()<>"


def _citeste_eticheta(cmd, i):
    """De la i: eticheta heredoc (cu ghilimele eventuale). Intoarce (tag, pozitie_dupa)."""
    n = len(cmd)
    tag = []
    while i < n and cmd[i] not in _META:
        c = cmd[i]
        if c in "'\"":
            j = cmd.find(c, i + 1)
            if j < 0:
                j = n
            tag.append(cmd[i + 1:j])
            i = j + 1
        elif c == "\\" and i + 1 < n:
            tag.append(cmd[i + 1])
            i += 2
        else:
            tag.append(c)
            i += 1
    return "".join(tag), i


def preproceseaza(cmd):
    out = []
    corpuri = []
    asteapta = []  # (tag, taie_tab) in ordinea aparitiei
    n = len(cmd)
    i = 0
    q = None  # None, "'" sau '"'
    while i < n:
        c = cmd[i]
        if q == "'":
            out.append(c)
            if c == "'":
                q = None
            i += 1
        elif c == "\\" and i + 1 < n:
            if cmd[i + 1] == "\n":
                out.append(" ")  # continuare de linie
            else:
                out.append(cmd[i:i + 2])
            i += 2
        elif q == '"':
            out.append(c)
            if c == '"':
                q = None
            i += 1
        elif c in "'\"":
            q = c
            out.append(c)
            i += 1
        elif c == "#" and (i == 0 or cmd[i - 1] in " \t\n;&|()"):
            j = cmd.find("\n", i)
            j = n if j < 0 else j
            out.append(cmd[i:j])
            i = j
        elif cmd.startswith("<<<", i):
            out.append("<<<")
            i += 3
        elif cmd.startswith("<<", i):
            j = i + 2
            taie = False
            if j < n and cmd[j] == "-":
                taie = True
                j += 1
            k = j
            while k < n and cmd[k] in " \t":
                k += 1
            tag, fin = _citeste_eticheta(cmd, k)
            if tag == "" and fin == k:
                out.append(cmd[i:j])  # << fara eticheta: nu e heredoc
                i = j
                continue
            asteapta.append((tag, taie))
            out.append(cmd[i:fin])
            i = fin
        elif c == "\n":
            out.append("\n")
            i += 1
            for tag, taie in asteapta:
                linii = []
                while i < n:
                    j = cmd.find("\n", i)
                    linie = cmd[i:n if j < 0 else j]
                    i = n if j < 0 else j + 1
                    cmp = linie.lstrip("\t") if taie else linie
                    if cmp == tag:
                        break
                    linii.append(linie)
                corpuri.append("\n".join(linii))
            asteapta = []
        else:
            out.append(c)
            i += 1
    return "".join(out), corpuri


# --- a2/tokeni.py ---
PUNCT = ";&|()<>"


_PARTI = re.compile(r"&>>?|[<>]+[&|]?|&&|\|\||\|&|\||&|;|\n|\(|\)")


_SEP = {"\n": ";"}


def _fara_comentarii(cmd):
    """Scoate `# ...` pana la newline (nu si newline-ul), doar cand `#` e la inceput de cuvant, in afara ghilimelelor."""
    out, i, n, q = [], 0, len(cmd), None
    inceput = True
    while i < n:
        c = cmd[i]
        if q:
            out.append(c)
            if q == '"' and c == "\\" and i + 1 < n:
                i += 1
                out.append(cmd[i])
            elif c == q:
                q = None
            inceput = False
        elif c == "\\" and i + 1 < n:
            out.append(c + cmd[i + 1])
            i += 1
            inceput = False
        elif c in "'\"":
            q = c
            out.append(c)
            inceput = False
        elif c == "#" and inceput:
            while i < n and cmd[i] != "\n":
                i += 1
            continue
        else:
            out.append(c)
            inceput = c in " \t\r\n" or c in PUNCT
        i += 1
    return "".join(out)


def _imparte(tok):
    """Un token de punctuatie lipita -> separatori/redirectii canonice. Fara newline si cu `<`/`>` ramane neschimbat
    (ca la tokenizarea veche, ex. `<(`)."""
    if "\n" not in tok and re.search("[<>]", tok):
        return [tok]
    return [_SEP.get(m, m) for m in _PARTI.findall(tok)]


def tokeni(cmd):
    try:
        lx = shlex.shlex(_fara_comentarii(cmd), posix=True, punctuation_chars=PUNCT + "\n")
        lx.whitespace_split = True
        lx.whitespace = " \t\r"
        lx.commenters = ""
        brut = list(lx)
    except ValueError:
        return []
    t = []
    for x in brut:
        if x and all(c in PUNCT + "\n" for c in x):
            t += _imparte(x)
        else:
            t.append(x)
    return t


# --- a2/speciale.py ---
XARGS_VAL = {"-I", "-n", "-P", "-L", "-d", "-E", "-s", "-a", "-i"}


SCRIE_X = {"tee", "cp", "mv", "mkdir", "touch", "rm", "rmdir", "ln", "install", "dd", "truncate", "chmod", "rsync", "patch",
           "sed", "sh", "bash", "zsh", "dash", "ksh", "python", "python3", "node", "ruby", "perl", "eval", "xargs", "find",
           "timeout", "nice", "stdbuf", "watch", "flock", "nohup"}


EXEC = {"-exec", "-execdir", "-ok", "-okdir"}


MARC = "__XARGS__"


def _xargs(a):
    i, repl = 0, None
    while i < len(a):
        x = a[i]
        if x == "--":
            i += 1
            break
        if not x.startswith("-") or x == "-":
            break
        if x in XARGS_VAL:
            if x == "-I" and i + 1 < len(a):
                repl = a[i + 1]
            i += 2
        else:
            if x.startswith("-I") and len(x) > 2:
                repl = x[2:]
            i += 1
    cmd = a[i:]
    if not cmd or cmd[0].rsplit("/", 1)[-1] not in SCRIE_X:
        return []
    if repl:
        return [(shlex.join([MARC if y == repl else y.replace(repl, MARC) for y in cmd]), None)]
    return [(shlex.join(cmd) + " " + MARC, None)]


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


def comenzi_imbricate(nume, args):
    nume = nume.rsplit("/", 1)[-1]
    if nume == "eval":
        return [(" ".join(args), None)] if args else []
    if nume == "xargs":
        return _xargs(args)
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


# --- a3/interpretor.py ---
INTERPRETOARE = re.compile(r"(bash|sh|zsh|dash)|(python\d*(?:\.\d+)*)|(node|nodejs)|(ruby)|(perl)")


_NUME = ("shell", "python", "node", "ruby", "perl")


def e_interpretor(nume):
        """Familia interpretorului (după basename) sau None."""
        if not isinstance(nume, str) or not nume:
                return None
        m = INTERPRETOARE.fullmatch(os.path.basename(nume))
        if not m:
                return None
        return _NUME[m.lastindex - 1]


def _rez(familie, cod, argumente, pe_loc=False):
        return {"familie": familie, "cod": cod, "argumente": list(argumente), "pe_loc": pe_loc}


def _scurte(args, val, cod_flags):
        """Parcurge flagurile scurte grupate. val: litere cu valoare (lipită sau următoarea).
        cod_flags: literele care dau cod. Întoarce (coduri, pe_loc, index_primul_pozitional, eroare)."""
        coduri, pe_loc, i = [], False, 0
        while i < len(args):
                a = args[i]
                if a == "--":
                        return coduri, pe_loc, i + 1, None
                if a == "-" or not a.startswith("-") or len(a) < 2:
                        return coduri, pe_loc, i, None
                if a.startswith("--"):
                        i += 1
                        continue
                grup, j = a[1:], 0
                while j < len(grup):
                        c = grup[j]
                        if c == "i" and val.get("i") == "suf":
                                pe_loc = True
                                break  # restul grupului e sufixul
                        if c in val and val[c] != "suf":
                                rest = grup[j + 1:]
                                if not rest:
                                        i += 1
                                        if i >= len(args):
                                                return coduri, pe_loc, i, "lipsa"
                                        rest = args[i]
                                if c in cod_flags:
                                        coduri.append(rest)
                                if c == "m" and val.get("m") == "modul":
                                        return coduri, pe_loc, i + 1, "modul"
                                break
                        j += 1
                i += 1
        return coduri, pe_loc, i, None


def cod_interpretor(nume, args, stdin):
        """{familie, cod, argumente, pe_loc} sau None (script/modul/fără cod)."""
        fam = e_interpretor(nume)
        if fam is None:
                return None
        args = list(args)
        if fam == "python":
                val = {"c": 1, "m": "modul", "W": 1, "X": 1, "Q": 1}
                coduri, _, k, err = _scurte(args, val, {"c"})
                if err == "modul" or err == "lipsa":
                        return None
                if coduri:
                        return _rez(fam, coduri[0], args[k:])
                return _stdin(fam, args, k, stdin)
        if fam == "node":
                coduri, k, err = _args_node(args)
                if err:
                        return None
                if coduri:
                        return _rez(fam, "\n".join(coduri), args[k:])
                return _stdin(fam, args, k, stdin)
        if fam == "ruby":
                val = {"e": 1, "I": 1, "r": 1, "C": 1, "E": 1, "F": 1, "K": 1}
                coduri, _, k, err = _scurte(args, val, {"e"})
                if err:
                        return None
                if coduri:
                        return _rez(fam, "\n".join(coduri), args[k:])
                return _stdin(fam, args, k, stdin)
        if fam == "perl":
                val = {"e": 1, "E": 1, "I": 1, "M": 1, "m": 1, "F": 1, "i": "suf"}
                coduri, pe_loc, k, err = _scurte(args, val, {"e", "E"})
                if err:
                        return None
                if coduri:
                        return _rez(fam, "\n".join(coduri), args[k:], pe_loc)
                r = _stdin(fam, args, k, stdin)
                if r:
                        r["pe_loc"] = pe_loc
                return r
        # shell
        return _shell(args, stdin)


def _stdin(fam, args, k, stdin):
        """Fără cod inline: stdin e cod doar dacă nu e script (`-` explicit sau niciun pozițional)."""
        if stdin is None:
                return None
        if k < len(args) and args[k] != "-":
                return None  # fișier script
        return _rez(fam, stdin, args[k + 1:] if k < len(args) else [])


def _args_node(args):
        coduri, i = [], 0
        while i < len(args):
                a = args[i]
                if a == "--":
                        return coduri, i + 1, None
                if a == "-" or not a.startswith("-"):
                        return coduri, i, None
                if a.startswith("--"):
                        nume, eq, v = a.partition("=")
                        if nume in ("--eval", "--print"):
                                if not eq:
                                        i += 1
                                        if i >= len(args):
                                                return coduri, i, "lipsa"
                                        v = args[i]
                                coduri.append(v)
                        elif nume in ("--require", "--import", "--loader") and not eq:
                                i += 1
                        i += 1
                        continue
                grup = a[1:]
                if grup and set(grup) <= set("pe"):  # -e, -p, -pe
                        i += 1
                        if i >= len(args):
                                return coduri, i, "lipsa"
                        coduri.append(args[i])
                elif grup == "r":
                        i += 1
                i += 1
        return coduri, i, None


def _shell(args, stdin):
        i, cod_flag = 0, False
        while i < len(args):
                a = args[i]
                if a == "--":
                        i += 1
                        break
                if a == "-" or len(a) < 2 or a[0] not in "-+":
                        break
                if a.startswith("--"):
                        i += 1
                        continue
                if a[0] == "-" and "c" in a[1:]:
                        cod_flag = True
                if not cod_flag and a[1:].endswith(("o", "O")):
                        i += 1  # -o nume / -O opțiune
                i += 1
                if cod_flag:
                        break
        if cod_flag:
                if i >= len(args):
                        return None
                return _rez("shell", args[i], args[i + 1:])
        if i < len(args) and args[i] != "-":
                return None  # bash script.sh
        if stdin is None:
                return None
        return _rez("shell", stdin, args[i + 1:] if i < len(args) else [])


# --- a4/scrie_cod.py ---
class _Unclosed(Exception):
    """Paranteză deschisă fără pereche în limita analizată."""


class _B(str):
    """Text golit + hărți de paranteze (construite o dată, O(n))."""

    _m = None
    _rm = None

    def _build(self):
        m, rm, st = {}, {}, []
        for t in re.finditer(r"[()\[\]{}]", self):
            if t.group() in "([{":
                st.append(t.start())
            elif st:
                o = st.pop()
                m[o] = t.start()
                rm[t.start()] = o
        self._m, self._rm = m, rm

    @property
    def m(self):
        if self._m is None:
            self._build()
        return self._m

    @property
    def rm(self):
        if self._rm is None:
            self._build()
        return self._rm


_SQ = r"'(?:[^'\\]|\\.)*(?:'|\Z)"


_DQ = r'"(?:[^"\\]|\\.)*(?:"|\Z)'


_BT = r"`(?:[^`\\]|\\.)*(?:`|\Z)"


_RX_BLANK = {
    "python": re.compile(r"'''.*?(?:'''|\Z)|\"\"\".*?(?:\"\"\"|\Z)|" + _SQ + "|" + _DQ + r"|#[^\n]*", re.S),
    "node": re.compile(_SQ + "|" + _DQ + "|" + _BT + r"|//[^\n]*|/\*.*?(?:\*/|\Z)", re.S),
    "ruby": re.compile(_SQ + "|" + _DQ + "|" + _BT + r"|#(?!\{)[^\n]*", re.S),  # #{...} nu e comentariu
    "perl": re.compile(_SQ + "|" + _DQ + "|" + _BT + r"|(?<!\$)#[^\n]*", re.S),
}


_NL = re.compile(r"[^\n]")


def _gol_m(m):
    t = m.group()
    if t[0] == "#" or t.startswith("//") or t.startswith("/*"):
        return _NL.sub(" ", t)
    d = 3 if t[:3] in ("'''", '"""') and len(t) >= 6 else 1
    return t[:d] + _NL.sub(" ", t[d:len(t) - d]) + t[len(t) - d:] if len(t) >= 2 * d else _NL.sub(" ", t)


def _blank(cod, fam):
    """Înlocuiește cu spații conținutul literalilor și comentariile (lungimea rămâne)."""
    return _B(_RX_BLANK[fam].sub(_gol_m, cod))


_TOK = re.compile(r"[,(\[{]")


def _args(bl, i, fara_paranteze=None):
    """Spațiile (s, e) ale argumentelor de nivel 0, după '(' (sau fără paranteze, până la terminator)."""
    n = len(bl)
    mp = bl.m
    if fara_paranteze is None:
        end = mp.get(i - 1)
        if end is None:
            raise _Unclosed
    else:
        lim = min(n, i + 150)
        end = lim
        for t in fara_paranteze:
            p = bl.find(t, i, lim)
            if p >= 0:
                end = min(end, p)
    spans = []
    s = pos = i
    while True:
        t = _TOK.search(bl, pos, end)
        if not t:
            break
        p = t.start()
        if t.group() == ",":
            spans.append((s, p))
            s = pos = p + 1
        else:
            c = mp.get(p)
            if c is None or c >= end:
                break
            pos = c + 1
    spans.append((s, end))
    return spans


def _lit(txt):
    """Conținutul unui literal șir simplu (cu prefix opțional), altfel None."""
    m = re.fullmatch(r"\s*[rbufRBUF]{0,2}(['\"])(.*)\1\s*", txt, re.S)
    return m.group(2) if m else None


PLAFON = 200_000


_MOD = re.compile(r"[rwaxbtU+]+(?:[:|][\w*]*)?")


_MOD_NODE = re.compile(r"[rwax][+sx]*")


def _mod_scriere(lit, rx=_MOD):
    return bool(lit is not None and rx.fullmatch(lit) and re.search(r"[wax+]", lit.split(":")[0]))


_KW = re.compile(r"\s*(\w+)\s*(=|:(?!:)|=>)\s*(?!=)", re.S)


def _kw(raw):
    m = _KW.match(raw)
    return (m.group(1), raw[m.end():]) if m else (None, raw)


def _verifica_mod(cod, bl, rx_nume, fam, nonlit_pozitional):
    """Apeluri de tip open(...) cu mod de scriere în literal sau mod nelitral (la îndoială)."""
    for m in rx_nume.finditer(bl):
        paren = bl[m.end() - 1] == "("
        if paren:
            sp = _args(bl, m.end())
        else:
            fp = ";" if fam == "perl" else "\n"
            sp = _args(bl, m.end(), fp)
        raws = [cod[a:b].strip() for a, b in sp]
        if not paren and raws:
            raws[-1] = re.sub(r"\s+do\b.*$", "", raws[-1], flags=re.S)
        prefix = bl[max(0, m.start() - 1):m.start()]
        for k, r in enumerate(raws):
            nume, val = _kw(r)
            if nume == "mode" or nume == "flags":
                if _mod_scriere(_lit(val), _MOD_NODE if fam == "node" else _MOD) or _lit(val) is None:
                    return True
            elif nume is None:
                if k > 0 and _mod_scriere(_lit(r), _MOD_NODE if fam == "node" else _MOD):
                    return True
                if fam == "ruby" and re.search(r"File::(WRONLY|RDWR|APPEND|CREAT|TRUNC)", r):
                    return True
                if k == 1 and nonlit_pozitional and prefix != "." and _lit(r) is None and r:
                    return True
    return False


_PY = re.compile(
    r"""\.(?:write_text|write_bytes|touch|mkdir|unlink|rmdir|symlink_to|hardlink_to|lchmod|chmod|truncate|extractall)\s*\("""
    r"""|\bos\.(?:remove|unlink|rename|renames|replace|makedirs|mkdir|rmdir|removedirs|truncate|symlink|link|chmod|chown|utime|system|popen|startfile|mkfifo|mknod|fork|kill|exec\w*|spawn\w*|posix_spawn\w*)\s*\("""
    r"""|\bshutil\.(?!which|disk_usage|get_terminal_size)\w+"""
    r"""|\bsubprocess\b|\bPopen\s*\(|\b__import__\s*\(|(?<![\w.])exec\s*\("""
    r"""|\bsqlite3\.connect\s*\(|\btempfile\.(?:mkstemp|mkdtemp|NamedTemporaryFile|TemporaryDirectory|TemporaryFile|SpooledTemporaryFile)"""
    r"""|\bpickle\.dump\s*\(|\b(?:np|numpy)\.(?:save|savez|savez_compressed|savetxt)\s*\(|\.savefig\s*\("""
    r"""|\.to_(?:csv|excel|json|parquet|pickle|hdf|feather|sql|latex|html|markdown|xml)\s*\(\s*[^)\s]"""
    r"""|\.save\s*\(\s*[^)\s]|\burlretrieve\s*\("""
    r"""|(?<![\w.])(?:rmtree|makedirs|unlink|rmdir|copyfile|copytree)\s*\(""")


_PY_OPEN = re.compile(r"\b(?:open|ZipFile|TarFile|fdopen)\s*\(")


def _py(cod, bl):
    if _PY.search(bl):
        return True
    for m in re.finditer(r"\bos\.open\s*\(", bl):
        seg = cod[m.end():m.end() + 200]
        if re.search(r"O_(WRONLY|RDWR|CREAT|APPEND|TRUNC|EXCL)", seg):
            return True
    for m in re.finditer(r"\.(replace|rename)\s*\(", bl):
        sp = _args(bl, m.end())
        if len(sp) == 1 and bl[sp[0][0]:sp[0][1]].strip():
            nume, _ = _kw(cod[sp[0][0]:sp[0][1]])
            if nume in (None, "target"):
                return True
    # nonlit pozitional doar pentru open() simplu / io.open
    for m in _PY_OPEN.finditer(bl):
        pre = bl[max(0, m.start() - 8):m.start()]
        simplu = (m.start() == 0 or bl[m.start() - 1] != "." or re.search(r"(io|codecs|gzip|bz2|lzma)\.$", pre)) \
            and m.group(0).startswith("open")
        sp = _args(bl, m.end())
        raws = [cod[a:b].strip() for a, b in sp]
        for k, r in enumerate(raws):
            nume, val = _kw(r)
            if nume == "mode":
                if _lit(val) is None or _mod_scriere(_lit(val)):
                    return True
            elif nume is None:
                metoda = m.start() > 0 and bl[m.start() - 1] == "." and not simplu
                if (k > 0 or metoda) and _mod_scriere(_lit(r)):
                    return True
                if k == 1 and simplu and _lit(r) is None and r:
                    return True
    return False


_FSN = r"(?:writeFile|appendFile|mkdir|rm|rmdir|unlink|rename|copyFile|cp|truncate|symlink|link|chmod|chown|lchown|utimes|mkdtemp|write|ftruncate)"


_NODE = re.compile(
    r"\b" + _FSN + r"Sync\s*\("
    r"|\b(?:\w*[fF][sS]\w*|promises)\." + _FSN + r"\s*\("
    r"|\b(?:\w*[fF][sS]\w*|promises)\.(?:ensureDir|ensureFile|outputFile|outputJson|writeJson|emptyDir|remove|move|copy|createWriteStream|WriteStream)\b"
    r"|\bcreateWriteStream\s*\(|(?<![\w.])(?:writeFile|appendFile)\s*\("
    r"|\b(?:execSync|execFileSync|spawnSync|execFile|fork)\s*\(|\bchild_process\b"
    r"|\bDeno\.(?:writeTextFile|writeFile|mkdir|remove|rename|copyFile|run|Command)\b|\bBun\.(?:write|spawn|spawnSync)\b")


_NODE_OPEN = re.compile(r"\b(?:\w*[fF][sS]\w*\.)?open(?:Sync)?\s*\(")


def _node(cod, bl):
    if _NODE.search(bl):
        return True
    if re.search(r"""['"`](?:node:)?child_process['"`]""", cod):
        return True
    for m in _NODE_OPEN.finditer(bl):
        sp = _args(bl, m.end())
        if len(sp) > 1:
            r = cod[sp[1][0]:sp[1][1]].strip()
            if _mod_scriere(_lit(r), _MOD_NODE):
                return True
    return False


_RB = re.compile(
    r"\bFile\.(?:write|binwrite|delete|unlink|rename|chmod|chown|lchmod|symlink|link|truncate|utime|mkfifo)\b"
    r"|\bFileUtils\b|\bDir\.(?:mkdir|rmdir|unlink|delete|mktmpdir)\b|\bIO\.(?:write|binwrite|popen|copy_stream|sysopen)\b"
    r"|\.(?:mkpath|rmtree|binwrite)\b|\bOpen3\b|\bOpen4\b|\bPTY\b|\bTempfile\b|\bTmpdir\b"
    r"|(?<![\w.:$@])(?:system|exec|spawn|fork|syscall)\b(?!\s*(?::(?!:)|=>))|\bKernel\.(?:system|exec|spawn)\b"
    r"|\bProcess\.(?:spawn|exec|fork|kill)\b|%x\s*[({\[<!|/]")


_RB_OPEN = re.compile(r"\b(?:File|IO|CSV)\.(?:open|new)\s*\(?")


def _ruby(cod, bl):
    return bool(_RB.search(bl)) or "`" in bl or _verifica_mod(cod, bl, _RB_OPEN, "ruby", True)


_PL = re.compile(
    r"(?<![\w$@%&>:{.])(?:unlink|rename|mkdir|rmdir|system|exec|chmod|chown|utime|truncate|symlink|link|syscall|fork|kill|sysopen)\b(?!\s*(?:=>|\}))"
    r"|\bqx\s*[^\w\s]|\bFile::(?:Copy|Path|Temp|Slurp|Slurper)\b|\bPath::Tiny\b|\bIPC::\w+"
    r"|\b(?:make_path|remove_tree|mkpath|rmtree|write_file|append_file|spew)\s*\(|\$\^I")


def _perl_open(cod, bl):
    for m in re.finditer(r"(?<![\w$@%&>:{.])open\b\s*\(?", bl):
        paren = m.group(0).endswith("(")
        sp = _args(bl, m.end(), None if paren else ";")
        raws = [cod[a:b].strip() for a, b in sp]
        if len(raws) >= 3:
            lit = _lit(raws[1])
            if lit is None:
                return True
            if re.match(r"\s*(?:\+|>|\||-\|)", lit) or "|" in lit:
                return True
        elif len(raws) == 2:
            lit = _lit(raws[1])
            if lit is not None and re.match(r"\s*(?:\+|>|\|)|.*\|\s*$", lit, re.S):
                return True
    return False


def _perl(cod, bl):
    return bool(_PL.search(bl)) or "`" in bl or _perl_open(cod, bl)


def scrie_cod(cod: str, familie: str) -> bool:
    fam = {"python": "python", "py": "python", "node": "node", "nodejs": "node", "js": "node",
           "ruby": "ruby", "rb": "ruby", "perl": "perl", "pl": "perl"}.get(str(familie).lower())
    if fam is None:
        return True  # familie necunoscută: la îndoială, True
    if len(cod) > PLAFON:
        return True
    bl = _blank(cod, fam)
    try:
        return {"python": _py, "node": _node, "ruby": _ruby, "perl": _perl}[fam](cod, bl)
    except _Unclosed:
        return True  # apel neînchis: la îndoială, True


# --- a4/tinte_cod.py ---
_FAM = {"python": "python", "py": "python", "node": "node", "nodejs": "node", "js": "node",
        "ruby": "ruby", "rb": "ruby", "perl": "perl", "pl": "perl"}


_STR = re.compile(r"""([rbufRBUF]{0,2})('(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*"|`(?:[^`\\]|\\.)*`)(.*)""", re.S)


_JOIN = re.compile(r"\s*(?:os\.path\.join|path\.join|path\.resolve|File\.join|Path\.join)\s*\(", re.S)


_TRAIL = re.compile(r"\s+(?:if|unless|or|and|for|foreach|while|until|do)\b.*$|\s*\|\|.*$", re.S)


def _dir(p):
    """Partea statică absolută a unei căi parțiale -> directorul ei; altfel None."""
    if not p or p[0] not in "/~" or "/" not in p:
        return None
    d = p[:p.rfind("/") + 1]
    return d.rstrip("/") or "/"


class _Ctx:
    def __init__(self, cod, bl, fam):
        # comentariile devin spații (literalele rămân): argumentele brute nu mai conțin comentarii
        cod = _RX_BLANK[fam].sub(lambda m: m.group() if m.group()[0] in "'\"`" else _NL.sub(" ", m.group()), cod)
        self.cod, self.bl, self.fam = cod, bl, fam
        self.tinte, self.comenzi = [], []
        self.incert = False
        self.cov = []  # intervale (a, b) recunoscute, pentru reziduu

    # ---- valori
    def val(self, a, b):
        """('lit', s) | ('pre', dir) | None pentru argumentul cod[a:b]."""
        raw = self.cod[a:b].strip()
        fam = self.fam
        if not raw:
            return None
        j = _JOIN.match(raw)
        if j:
            a2 = a + self.cod[a:b].index(raw) + j.end()
            try:
                sp = _args(self.bl, a2)
            except _Unclosed:
                return None
            vs = [self.val(x, y) for x, y in sp]
            if vs and all(v and v[0] == "lit" for v in vs):
                return "lit", "/".join(v[1].strip("/") if k else v[1].rstrip("/") or "/" for k, v in enumerate(vs))
            if vs and vs[0] and vs[0][0] in ("lit", "pre") and vs[0][1].startswith(("/", "~")):
                return "pre", vs[0][1]
            return None
        m = _STR.fullmatch(raw)
        if not m:
            return None
        pref, lit, rest = m.groups()
        q, body = lit[0], lit[1:-1]
        interp = None
        if fam == "python" and "f" in pref.lower():
            k = re.search(r"(?<!\{)\{(?!\{)", body)
            interp = k.start() if k else None
        elif fam == "node" and q == "`":
            k = body.find("${")
            interp = k if k >= 0 else None
        elif fam == "ruby" and q in '"`':
            k = body.find("#{")
            interp = k if k >= 0 else None
        elif fam == "perl" and q in '"`':
            k = re.search(r"(?<!\\)[$@]", body)
            interp = k.start() if k else None
        if interp is not None:
            d = _dir(body[:interp])
            return ("pre", d) if d else None
        if not rest.strip():
            return "lit", body
        if re.match(r"\s*(?:\+|%|\.format\b|\.\s|\.\"|\.\$)", rest):
            d = _dir(body)
            return ("pre", d) if d else None
        return None

    def tinta(self, sp):
        v = self.val(*sp)
        if v is None:
            self.incert = True
        else:
            self.tinte.append(v[1])

    def tinte_lista(self, sp):
        """Argument care poate fi listă de literali (ruby/perl) sau un singur literal."""
        raw = self.cod[sp[0]:sp[1]].strip()
        base = sp[0] + self.cod[sp[0]:sp[1]].index(raw) if raw else sp[0]
        w = re.match(r"%w\s*[\[({<]", raw)
        if w:
            cl = self.bl.m.get(base + w.end() - 1)
            if cl is None:
                self.incert = True
                return
            self.tinte.extend(self.cod[base + w.end():cl].split())
            return
        if raw[:1] == "[" or raw.startswith("qw"):
            o = base + (raw.index("[") if raw[:1] == "[" else re.match(r"qw\s*.", raw).end() - 1)
            cl = self.bl.m.get(o)
            if raw.startswith("qw") and cl is not None:
                self.tinte.extend(self.cod[o + 1:cl].split())
                return
            if cl is None:
                self.incert = True
                return
            for x, y in _args(self.bl, o + 1):
                if self.cod[x:y].strip():
                    self.tinta((x, y))
            return
        self.tinta(sp)

    def comanda(self, sps):
        """Comandă shell din argumente literale (una = linie de shell, mai multe/listă = shlex.join)."""
        parts = []
        for sp in sps:
            raw = self.cod[sp[0]:sp[1]].strip()
            if not raw:
                continue
            base = sp[0] + self.cod[sp[0]:sp[1]].index(raw)
            if raw[0] in "[(" and self.bl.m.get(base) is not None:
                for x, y in _args(self.bl, base + 1):
                    if not self.cod[x:y].strip():
                        continue
                    v = self.val(x, y)
                    if not v or v[0] != "lit":
                        self.incert = True
                        return
                    parts.append(v[1])
                if len(sps) == 1:
                    self.comenzi.append(shlex.join(parts))
                    return
                continue
            v = self.val(*sp)
            if not v or v[0] != "lit":
                self.incert = True
                return
            parts.append(v[1])
        if not parts:
            self.incert = True
        elif len(sps) == 1 and "[" not in self.cod[sps[0][0]:sps[0][1]][:1]:
            self.comenzi.append(parts[0])
        else:
            self.comenzi.append(shlex.join(parts) if len(parts) > 1 else parts[0])

    # ---- apeluri
    def argumente(self, m, fp=None):
        try:
            sps = _args(self.bl, m.end(), fp)
        except _Unclosed:
            self.incert = True
            return None
        if fp is not None and sps:
            a, b = sps[-1]
            t = _TRAIL.search(self.cod[a:b])
            if t:
                sps[-1] = (a, a + t.start())
        return [s for s in sps if self.cod[s[0]:s[1]].strip()]

    def pos_kw(self, sps):
        pos, kw = [], {}
        for a, b in sps:
            n, v = _kw(self.cod[a:b])
            if n is None:
                pos.append((a, b))
            else:
                off = b - len(v)
                kw[n] = (off, b)
        return pos, kw

    def acopera(self, m):
        self.cov.append((m.start(), m.end()))

    def acoperit(self, p):
        i = bisect.bisect_right(self.cov, (p, 1 << 60)) - 1
        # intervalele pot fi imbricate: verificăm câteva înapoi
        for k in range(i, max(-1, i - 8), -1):
            if self.cov[k][0] <= p < self.cov[k][1]:
                return True
        return False


def _mod_w(ctx, sp, nod=False):
    """True dacă argumentul-mod indică scriere (literal de scriere sau nelitral)."""
    v = _lit(ctx.cod[sp[0]:sp[1]])
    if v is None:
        return True
    return _mod_scriere(v, _MOD_NODE if nod else _MOD)


_PY_CALL = re.compile(r"(?<![\w.])(?P<n>[A-Za-z_]\w*(?:\s*\.\s*[A-Za-z_]\w*)*)\s*\(")


_PY_CHAIN = re.compile(r"\)\s*\.\s*(?P<f>\w+)\s*\(")


_PY_PATHM = {"write_text", "write_bytes", "touch", "mkdir", "unlink", "rmdir", "chmod", "lchmod", "truncate",
             "symlink_to", "hardlink_to"}


_PY_ONE = {"remove", "unlink", "mkdir", "makedirs", "rmdir", "removedirs", "truncate", "chmod", "chown", "utime",
           "mkfifo", "mknod", "rmtree"}


_PY_TWO = {"rename", "renames", "replace", "move"}


_PY_DST = {"symlink", "link", "copy", "copy2", "copyfile", "copytree", "copymode", "copystat"}


_PY_BARE = {"rmtree": _PY_ONE, "makedirs": _PY_ONE, "unlink": _PY_ONE, "rmdir": _PY_ONE,
            "copyfile": _PY_DST, "copytree": _PY_DST}


_PY_CMD = {"run", "call", "check_call", "check_output", "Popen", "getoutput", "getstatusoutput"}


_PY_TO = {"to_csv", "to_excel", "to_json", "to_parquet", "to_pickle", "to_hdf", "to_feather", "to_sql", "to_latex",
          "to_html", "to_markdown", "to_xml", "save", "savefig"}


_PY_NP = {"save", "savez", "savez_compressed", "savetxt"}


def _py_regula(c, f, pre, pos, kw, whole):
    """Aplică regula numelui f (prefix pre) pe argumente; întoarce True dacă numele e recunoscut."""
    def p(k, *nume):
        """Argumentul pozițional k sau cel dat prin cuvânt cheie (primul nume găsit); altfel incert."""
        if k < len(pos):
            c.tinta(pos[k])
            return
        for n in nume:
            if n in kw:
                c.tinta(kw[n])
                return
        c.incert = True
    if pre == "os":
        if f in _PY_ONE:
            p(0, "path", "name", "file")
        elif f in _PY_TWO:
            p(0, "src"); p(1, "dst")
        elif f in ("symlink", "link"):
            p(1, "dst")
        elif f in ("system", "popen"):
            c.comanda(pos[:1] or ([kw["command"]] if "command" in kw else [])) if (pos or "command" in kw) \
                else setattr(c, "incert", True)
        elif f == "open":
            if len(pos) > 1 and re.search(r"O_(WRONLY|RDWR|CREAT|APPEND|TRUNC|EXCL)", c.cod[pos[1][0]:pos[1][1]]):
                p(0)
        elif re.match(r"(exec|spawn|posix_spawn)|fork$|kill$|startfile$", f):
            c.incert = True
        else:
            return False
        return True
    if pre == "shutil":
        if f in _PY_ONE:
            p(0, "path")
        elif f == "move":
            p(0, "src"); p(1, "dst")
        elif f in _PY_DST:
            p(1, "dst")
        elif f == "make_archive":
            p(0, "base_name")
        elif f == "unpack_archive":
            if len(pos) > 1:
                p(1)
            elif "extract_dir" in kw:
                c.tinta(kw["extract_dir"])
            else:
                c.incert = True
        elif f in ("which", "disk_usage", "get_terminal_size"):
            pass
        else:
            c.incert = True
        return True
    if pre == "" and f in _PY_BARE:
        r = _PY_BARE[f]
        p(0, "path") if r is _PY_ONE else p(1, "dst")
        return True
    if pre == "subprocess" or (pre == "" and f in ("Popen", "check_output", "check_call", "getoutput", "getstatusoutput")):
        if f in _PY_CMD:
            if pos:
                c.comanda(pos[:1])
            elif "args" in kw:
                c.comanda([kw["args"]])
            else:
                c.incert = True
        else:
            c.incert = True
        return True
    if f in _PY_TO and pre not in ("os", "shutil", "np", "numpy"):
        if pos:
            c.tinta(pos[0])
        else:
            for n in ("path_or_buf", "fname", "path", "fp", "filename", "file"):
                if n in kw:
                    c.tinta(kw[n])
                    break
        return True
    if pre in ("np", "numpy") and f in _PY_NP:
        p(0, "file", "fname")
        return True
    if pre == "pickle" and f == "dump":
        return True
    if pre == "sqlite3" and f == "connect":
        p(0, "database")
        return True
    if pre == "tempfile":
        if "dir" in kw:
            c.tinta(kw["dir"])
        return True
    if f == "urlretrieve":
        if len(pos) > 1:
            c.tinta(pos[1])
        elif "filename" in kw:
            c.tinta(kw["filename"])
        else:
            c.incert = True
        return True
    if f == "extractall":
        if pos:
            c.tinta(pos[0])
        elif "path" in kw:
            c.tinta(kw["path"])
        else:
            c.incert = True
        return True
    if pre == "" and f in ("exec", "__import__"):
        c.incert = True
        return True
    return False


def _py_open(c, pos, kw, nume):
    modul = None
    if len(pos) > 1:
        modul = pos[1]
    elif "mode" in kw:
        modul = kw["mode"]
    if modul is None or not _mod_w(c, modul):
        return
    if pos:
        c.tinta(pos[0])
    elif "file" in kw or "name" in kw:
        c.tinta(kw.get("file") or kw["name"])
    else:
        c.incert = True


def _tinte_python(c):
    bl = c.bl
    for m in re.finditer(r"\bsubprocess\b", bl):
        c.cov.append((m.start(), m.end()))
    for m in _PY_CALL.finditer(bl):
        name = re.sub(r"\s+", "", m.group("n"))
        pre, _, f = name.rpartition(".")
        pre_last = pre.split(".")[-1]
        if f == "open" and pre in ("", "io", "codecs", "gzip", "bz2", "lzma", "tarfile"):
            sps = c.argumente(m)
            if sps is None:
                continue
            pos, kw = c.pos_kw(sps)
            _py_open(c, pos, kw, f)
            c.acopera(m)
            continue
        if f in ("ZipFile", "TarFile"):
            sps = c.argumente(m)
            if sps is None:
                continue
            pos, kw = c.pos_kw(sps)
            _py_open(c, pos, kw, f)
            c.acopera(m)
            continue
        if f in _PY_PATHM or f in ("rename", "replace", "open") and pre not in ("os", "shutil", "") or f in ("write_text",):
            # receiver nerecunoscut (variabilă): doar dacă e metodă de scriere
            if pre and f in _PY_PATHM:
                c.incert = True
                c.acopera(m)
                continue
            if pre and f in ("rename", "replace"):
                sps = c.argumente(m)
                if sps is None:
                    continue
                pos, kw = c.pos_kw(sps)
                if (len(pos) == 1 and not kw and pre_last not in ("str",)) or "target" in kw:
                    c.incert = True
                c.acopera(m)
                continue
            if pre and f == "open":
                sps = c.argumente(m)
                if sps is None:
                    continue
                if any(_mod_scriere(_lit(c.cod[a:b])) for a, b in sps):
                    c.incert = True
                c.acopera(m)
                continue
        if f in _PY_TO or f in ("urlretrieve", "extractall", "exec", "__import__", "connect", "dump", "mkstemp") \
                or pre_last in ("os", "shutil", "subprocess", "np", "numpy", "pickle", "sqlite3", "tempfile") \
                or (pre == "" and f in _PY_BARE or pre == "" and f in ("Popen", "check_output", "check_call",
                                                                        "getoutput", "getstatusoutput")):
            sps = c.argumente(m)
            if sps is None:
                continue
            pos, kw = c.pos_kw(sps)
            if _py_regula(c, f, pre if pre_last == pre else pre_last if pre_last in ("os", "shutil", "subprocess", "np",
                          "numpy", "pickle", "sqlite3", "tempfile") else pre, pos, kw, name):
                c.acopera(m)
    # Path(...).metoda(...)
    for m in _PY_CHAIN.finditer(bl):
        f = m.group("f")
        if f not in _PY_PATHM and f not in ("rename", "replace", "open"):
            continue
        cl = m.start()
        op = bl.rm.get(cl)
        if op is None:
            c.incert = True
            continue
        h = re.search(r"([\w.]+)\s*$", bl[:op])
        c.acopera(m)
        sps = c.argumente(m)
        if sps is None:
            continue
        if not h or h.group(1).split(".")[-1] not in ("Path", "PurePath", "PosixPath", "WindowsPath"):
            if f in _PY_PATHM or f in ("rename", "replace") or (f == "open" and any(
                    _mod_scriere(_lit(c.cod[a:b])) for a, b in sps)):
                c.incert = True
            continue
        try:
            psp = [s for s in _args(bl, op + 1) if c.cod[s[0]:s[1]].strip()]
        except _Unclosed:
            c.incert = True
            continue
        pos, kw = c.pos_kw(sps)
        if f == "open":
            if not (pos and _mod_w(c, pos[0])) and not ("mode" in kw and _mod_w(c, kw["mode"])):
                continue
        v = [c.val(*s) for s in psp]
        if len(v) == 1 and v[0]:
            c.tinte.append(v[0][1])
        elif v and all(x and x[0] == "lit" for x in v):
            c.tinte.append("/".join(x[1] for x in v))
        else:
            c.incert = True
        if f in ("rename", "replace"):
            if pos and not kw:
                c.tinta(pos[0])
            elif not pos and list(kw) == ["target"]:
                c.tinta(kw["target"])
            else:
                c.incert = True


_ND_CALL = re.compile(r"(?<![\w$])(?P<n>[A-Za-z_$][\w$]*(?:\s*\.\s*[A-Za-z_$][\w$]*)*)\s*\(|\.\s*(?P<m>[A-Za-z_$][\w$]*)\s*\(")


_ND_ONE = {"writeFile", "appendFile", "mkdir", "rm", "rmdir", "unlink", "truncate", "chmod", "chown", "lchown",
           "utimes", "createWriteStream", "ensureDir", "ensureFile", "outputFile", "outputJson", "writeJson",
           "outputJSON", "writeJSON", "emptyDir", "remove", "mkdtemp", "writeTextFile", "writeTextFileSync"}


_ND_TWO = {"rename", "move"}


_ND_DST = {"copyFile", "cp", "copy", "symlink", "link"}


_ND_CP = {"cp", "child_process", "childProcess", "proc", "child", "cprocess"}


_ND_CMD1 = {"exec", "execSync"}


_ND_CMD2 = {"execFile", "execFileSync", "spawn", "spawnSync"}


def _tinte_node(c):
    bl = c.bl
    for m in re.finditer(r"\bchild_process\b", bl):
        c.cov.append((m.start(), m.end()))
    for m in _ND_CALL.finditer(bl):
        name = re.sub(r"\s+", "", m.group("n") or m.group("m"))
        pre, _, f = name.rpartition(".")
        base = f[:-4] if f.endswith("Sync") else f
        sync = f.endswith("Sync")
        pl = pre.split(".")[-1] if pre else ""
        fsish = bool(re.search(r"fs|promises", pl, re.I)) or pl in ("Deno",)
        bare = pre == ""
        cmd = (f in ("execSync", "execFileSync", "spawnSync")) or (f in ("exec", "execFile", "spawn", "fork") and
                                                                  (bare or pl in _ND_CP))
        if cmd:
            sps = c.argumente(m)
            c.acopera(m)
            if sps is None:
                continue
            if f == "fork":
                c.incert = True
            elif base in _ND_CMD1:
                c.comanda(sps[:1])
            else:
                a = sps[:2] if len(sps) > 1 and c.cod[sps[1][0]:sps[1][1]].strip()[:1] == "[" else sps[:1]
                c.comanda(a)
            continue
        if pl in ("Deno", "Bun") and f in ("run", "Command", "spawn", "spawnSync"):
            c.incert = True
            c.acopera(m)
            continue
        okw = (fsish or (bare and (sync or f in ("writeFile", "appendFile", "createWriteStream", "copyFile",
                                                 "mkdtemp")))
               or (sync and base in (_ND_ONE | _ND_TWO | _ND_DST)) or (pl == "Bun" and f == "write"))
        if f == "WriteStream":
            continue
        if not okw:
            continue
        key = "writeTextFile" if (pl == "Deno" and f in ("writeFile", "writeTextFile")) else base
        if key in _ND_ONE or key in _ND_TWO or key in _ND_DST or key == "open" or (pl == "Bun" and f == "write"):
            sps = c.argumente(m)
            c.acopera(m)
            if sps is None:
                continue
            if pl == "Bun":
                c.tinta(sps[0]) if sps else setattr(c, "incert", True)
            elif key == "open":
                if len(sps) > 1 and _mod_w(c, sps[1], True) and sps:
                    c.tinta(sps[0])
            elif key in _ND_ONE:
                c.tinta(sps[0]) if sps else setattr(c, "incert", True)
            elif key in _ND_TWO:
                for s in sps[:2]:
                    c.tinta(s)
            else:
                c.tinta(sps[1]) if len(sps) > 1 else setattr(c, "incert", True)
        elif key in ("write", "ftruncate", "writeSync", "close", "closeSync"):
            c.acopera(m)


_RB_CALL = re.compile(r"(?<![\w.:$@])(?P<n>(?:[A-Z]\w*::)*[A-Z]\w*\.[a-z_]\w*[?!]?|system|exec|spawn)(?P<p>\s*\()?")


_RB_FU_DST = {"cp", "copy", "cp_r", "copy_file", "copy_entry", "install", "ln", "ln_s", "ln_sf", "link", "symlink"}


_RB_FU_ONE = {"rm", "rm_f", "rm_r", "rm_rf", "rmdir", "remove", "remove_dir", "remove_file", "remove_entry",
              "remove_entry_secure", "safe_unlink", "mkdir", "mkdir_p", "makedirs", "mkpath", "touch", "rmtree"}


_RB_CLASE = {"File", "FileUtils", "Dir", "IO", "CSV", "Pathname", "Open3", "Open4", "PTY", "Process", "Kernel",
             "Tempfile", "Tmpdir"}


_RB_CMDS = ("Open3.", "Process.spawn", "Process.exec", "Kernel.system", "Kernel.exec", "Kernel.spawn", "IO.popen")


def _tinte_ruby(c):
    bl = c.bl
    for m in re.finditer(r"\b(?:Tempfile|Tmpdir)\b", bl):
        c.cov.append((m.start(), m.end()))
    for m in _RB_CALL.finditer(bl):
        name = m.group("n")
        if name not in ("system", "exec", "spawn") and name.rpartition(".")[0] not in _RB_CLASE:
            continue  # Time.now, JSON.parse etc.: nu sunt API de scriere
        paren = bool(m.group("p"))
        c.cov.append((m.start(), m.end()))
        sps = c.argumente(m, None if paren else "\n")
        if sps is None:
            continue
        pos, kw = c.pos_kw(sps)
        if pos and c.cod[pos[0][0]:pos[0][1]].strip().startswith("{"):
            pos = pos[1:]  # env hash la system
        cls, _, f = name.rpartition(".")
        if name in ("system", "exec", "spawn") or name.startswith(_RB_CMDS):
            if name.startswith(("Open3.", "IO.popen")) or name.startswith("Process") or name.startswith("Kernel"):
                pass
            if pos:
                c.comanda(pos)
            else:
                c.incert = True
        elif cls in ("File", "IO") and f in ("write", "binwrite", "truncate", "mkfifo", "sysopen"):
            c.tinta(pos[0]) if pos else setattr(c, "incert", True)
        elif cls in ("File", "IO", "CSV") and f in ("open", "new"):
            md = pos[1] if len(pos) > 1 else kw.get("mode")
            if md is not None:
                v = _lit(c.cod[md[0]:md[1]])
                raw = c.cod[md[0]:md[1]]
                w = (v is None and not re.search(r"File::RDONLY\s*$", raw)) or _mod_scriere(v)
                if w:
                    c.tinta(pos[0]) if pos else setattr(c, "incert", True)
        elif cls == "File" and f in ("delete", "unlink"):
            for s in pos:
                c.tinta(s)
            if not pos:
                c.incert = True
        elif cls == "File" and f == "rename":
            for s in pos[:2]:
                c.tinta(s)
        elif cls == "File" and f in ("chmod", "lchmod"):
            for s in pos[1:]:
                c.tinta(s)
        elif cls == "File" and f in ("chown", "utime"):
            for s in pos[2:]:
                c.tinta(s)
        elif cls == "File" and f in ("symlink", "link"):
            c.tinta(pos[1]) if len(pos) > 1 else setattr(c, "incert", True)
        elif cls == "Dir" and f in ("mkdir", "rmdir", "unlink", "delete"):
            c.tinta(pos[0]) if pos else setattr(c, "incert", True)
        elif cls == "FileUtils":
            if f in _RB_FU_DST:
                c.tinte_lista(pos[1]) if len(pos) > 1 else setattr(c, "incert", True)
            elif f in ("mv", "move"):
                for s in pos[:2]:
                    c.tinte_lista(s)
            elif f in _RB_FU_ONE:
                c.tinte_lista(pos[0]) if pos else setattr(c, "incert", True)
            elif f in ("chmod", "chmod_R"):
                for s in pos[1:]:
                    c.tinte_lista(s)
            elif f in ("chown", "chown_R"):
                for s in pos[2:]:
                    c.tinte_lista(s)
            elif f in ("pwd", "cd", "compare_file", "identical?", "uptodate?"):
                pass
            else:
                c.incert = True
        elif cls in ("Dir", "File", "IO", "Pathname") and f not in ("mktmpdir", "tmpdir", "popen", "copy_stream"):
            c.cov.pop()  # nerecunoscut: lăsăm reziduul să decidă
        elif cls == "Dir" and f == "mktmpdir":
            if "dir" in kw:
                c.tinta(kw["dir"])
            elif len(pos) > 1:
                c.tinta(pos[1])
        else:
            c.incert = True
    # backticks și %x
    ticks = [t.start() for t in re.finditer("`", bl)]
    for a, b in zip(ticks[0::2], ticks[1::2]):
        body = c.cod[a + 1:b]
        if "#{" in body:
            c.incert = True
        else:
            c.comenzi.append(body)
    if len(ticks) % 2:
        c.incert = True
    for m in re.finditer(r"%x\s*([({\[<!|/])", bl):
        o = m.end() - 1
        cl = bl.m.get(o) if m.group(1) in "({[<" else bl.find(m.group(1), o + 1)
        if cl is None or cl < 0:
            c.incert = True
            continue
        body = c.cod[o + 1:cl]
        if "#{" in body:
            c.incert = True
        else:
            c.comenzi.append(body)
        c.cov.append((m.start(), cl))


_PL_CALL = re.compile(r"(?<![\w$@%&>:{.])(?P<f>open|unlink|rename|mkdir|rmdir|system|exec|chmod|chown|utime|truncate|"
                      r"symlink|link|sysopen|fork|kill|syscall|copy|move|cp|mv|make_path|remove_tree|mkpath|rmtree|"
                      r"write_file|append_file|spew)\b(?!\s*(?:=>|\}))(?P<p>\s*\()?")


def _perl_lista(c, sps):
    """Literali dintr-o listă de argumente perl (inclusiv qw)."""
    out = []
    for a, b in sps:
        raw = c.cod[a:b].strip()
        q = re.match(r"qw\s*[(\[{<]", raw)
        if q:
            out.extend(raw[q.end():raw.rfind(raw[-1])].split())
            continue
        if raw.startswith("{"):
            continue
        v = c.val(a, b)
        if v is None:
            c.incert = True
        else:
            out.append(v[1])
    return out


def _tinte_perl(c):
    bl = c.bl
    uses = {k for k in ("Copy", "Path", "Slurp", "Slurper") if re.search(r"\bFile::" + k + r"\b", bl)}
    for m in re.finditer(r"\bFile::Temp\b", bl):
        c.cov.append((m.start(), m.end()))
    for m in _PL_CALL.finditer(bl):
        f = m.group("f")
        if f in ("copy", "move", "cp", "mv") and "Copy" not in uses:
            continue
        if f in ("make_path", "remove_tree", "mkpath", "rmtree") and "Path" not in uses:
            continue
        if f in ("write_file", "append_file", "spew") and not uses & {"Slurp", "Slurper"}:
            continue
        paren = bool(m.group("p"))
        c.acopera(m)
        sps = c.argumente(m, None if paren else ";")
        if sps is None:
            continue
        if f == "open":
            if len(sps) >= 3:
                md = c.val(*sps[1])
                if md is None or md[0] != "lit":
                    c.incert = True
                    continue
                mode = md[1].strip()
                if mode.startswith(("|-", "-|")) or "|" in mode:
                    c.comanda(sps[2:])
                elif mode.startswith((">", "+")):
                    c.tinta(sps[2])
            elif len(sps) == 2:
                raw = c.cod[sps[1][0]:sps[1][1]].strip()
                mm = re.match(r"""(["'])\s*(\+?[<>]+|\||-\|)?\s*""", raw)
                if not mm:
                    continue  # variabilă: citire implicită (ca în scrie_cod)
                body = raw[1:-1] if raw[-1:] == mm.group(1) else raw[1:]
                if body.rstrip().endswith("|") or body.lstrip().startswith("|"):
                    v = c.val(*sps[1])
                    if v and v[0] == "lit":
                        c.comenzi.append(v[1].strip("| "))
                    else:
                        c.incert = True
                    continue
                mod = re.match(r"\s*(\+?>+|\+<)\s*", body)
                if not mod:
                    continue
                rest = body[mod.end():]
                if mod.group(1) == "+<":
                    pass
                elif rest.startswith("&") or rest == "-":
                    continue
                k = re.search(r"(?<!\\)[$@]", rest) if mm.group(1) == '"' else None
                if k:
                    d = _dir(rest[:k.start()])
                    c.tinte.append(d) if d else setattr(c, "incert", True)
                elif rest:
                    c.tinte.append(rest)
                else:
                    c.incert = True
            continue
        if f in ("unlink", "rmdir", "mkdir", "truncate", "make_path", "remove_tree", "mkpath", "rmtree"):
            args = sps if f in ("unlink", "make_path", "remove_tree", "mkpath", "rmtree") else sps[:1]
            vals = _perl_lista(c, args)
            if not args:
                c.incert = True
            c.tinte.extend(vals)
        elif f in ("rename", "move", "mv"):
            c.tinte.extend(_perl_lista(c, sps[:2]))
        elif f in ("copy", "cp", "symlink", "link"):
            c.tinte.extend(_perl_lista(c, sps[1:2])) if len(sps) > 1 else setattr(c, "incert", True)
        elif f == "chmod":
            c.tinte.extend(_perl_lista(c, sps[1:]))
        elif f in ("chown", "utime"):
            c.tinte.extend(_perl_lista(c, sps[2:]))
        elif f == "sysopen":
            c.tinta(sps[1]) if len(sps) > 1 else setattr(c, "incert", True)
        elif f in ("write_file", "append_file", "spew"):
            c.tinta(sps[0]) if sps else setattr(c, "incert", True)
        elif f in ("system", "exec"):
            c.comanda(sps) if sps else setattr(c, "incert", True)
        else:
            c.incert = True
    ticks = [t.start() for t in re.finditer("`", bl)]
    for a, b in zip(ticks[0::2], ticks[1::2]):
        body = c.cod[a + 1:b]
        if re.search(r"(?<!\\)[$@]", body):
            c.incert = True
        else:
            c.comenzi.append(body)
    if len(ticks) % 2:
        c.incert = True
    for m in re.finditer(r"\bqx\s*([({\[<!|/])", bl):
        o = m.end() - 1
        cl = bl.m.get(o) if m.group(1) in "({[<" else bl.find(m.group(1), o + 1)
        if cl is None or cl < 0:
            c.incert = True
            continue
        body = c.cod[o + 1:cl]
        if re.search(r"(?<!\\)[$@]", body):
            c.incert = True
        else:
            c.comenzi.append(body)
        c.cov.append((m.start(), cl))


_BROAD = {"python": _PY, "node": _NODE, "ruby": _RB, "perl": _PL}


_RUN = {"python": _tinte_python, "node": _tinte_node, "ruby": _tinte_ruby, "perl": _tinte_perl}


def tinte_cod(cod: str, familie: str) -> dict:
    r = {"tinte": [], "comenzi": [], "incert": False}
    fam = _FAM.get(str(familie).lower())
    if fam is None or len(cod) > PLAFON:
        r["incert"] = True
        return r
    if not scrie_cod(cod, fam):
        return r
    bl = _blank(cod, fam)
    c = _Ctx(cod, bl, fam)
    try:
        _RUN[fam](c)
    except _Unclosed:
        c.incert = True
    c.cov.sort()
    # reziduu: API de scriere recunoscut de scrie_cod dar neacoperit de un handler -> incert
    # un import (`import subprocess`, `require('child_process')`) nu scrie nimic: doar apelurile contează
    importuri = [m.span() for m in re.finditer(r"(?m)(?:^|;)[ \t]*(?:import|from)\b[^;\n]*|require\s*\([^)]*\)", bl)]
    if not c.incert:
        for m in _BROAD[fam].finditer(bl):
            if not c.acoperit(m.start()) and not any(a <= m.start() < b for a, b in importuri):
                c.incert = True
                break
    potriviri = [m.start() for m in _BROAD[fam].finditer(bl)]
    doar_importuri = potriviri and all(any(a <= p < b for a, b in importuri) for p in potriviri)
    if not (c.tinte or c.comenzi or c.incert or doar_importuri):
        c.incert = True
    r["tinte"] = list(dict.fromkeys(c.tinte))
    r["comenzi"] = list(dict.fromkeys(c.comenzi))
    r["incert"] = c.incert
    return r


# --- a5/literali.py ---
_MODURI = {"w", "wb", "a", "r+", "x", "rb", "r", ">", ">>", "<", "+<"}


_CODARI = {"utf-8", "utf8", "ascii", "latin-1"}


_FORMATE = {"%s", "{}"}


_MAX = 300


_ESC = {"n": "\n", "t": "\t", "r": "\r", "\\": "\\", "'": "'", '"': '"'}


def _taie_acolade(corp):
    # f-string: scoate {expr} (cu imbricare), {{ -> {, }} -> }
    ies, i, n = [], 0, len(corp)
    while i < n:
        c = corp[i]
        if c == "{" and corp[i + 1:i + 2] == "{":
            ies.append("{"); i += 2
        elif c == "}" and corp[i + 1:i + 2] == "}":
            ies.append("}"); i += 2
        elif c == "{":
            adanc = 1; i += 1
            while i < n and adanc:
                adanc += (corp[i] == "{") - (corp[i] == "}")
                i += 1
        else:
            ies.append(c); i += 1
    return "".join(ies)


def _deescape(corp):
    ies, i, n = [], 0, len(corp)
    while i < n:
        if corp[i] == "\\" and i + 1 < n:
            ies.append(_ESC.get(corp[i + 1], corp[i:i + 2])); i += 2
        else:
            ies.append(corp[i]); i += 1
    return "".join(ies)


def _admis(s):
    if not s or "\n" in s or len(s) > _MAX:
        return False
    return s not in _MODURI and s.lower() not in _CODARI and s not in _FORMATE


def literali(cod: str) -> list[str]:
    ies: list[str] = []
    i, n = 0, len(cod)
    while i < n:
        c = cod[i]
        if c == "#" or (c == "/" and cod[i + 1:i + 2] == "/"):
            while i < n and cod[i] != "\n":
                i += 1
            continue
        if c not in "'\"`":
            i += 1
            continue
        # prefix Python (1-2 litere) lipit de ghilimea, nepreced de identificator
        j = i
        while j > 0 and j > i - 2 and cod[j - 1] in "rbfuRBFU":
            j -= 1
        if j > 0 and (cod[j - 1].isalnum() or cod[j - 1] in "_$"):
            j = i
        pref = cod[j:i].lower()
        brut, fstr = "r" in pref, "f" in pref
        triplu = c != "`" and cod[i:i + 3] == c * 3
        delim = c * 3 if triplu else c
        k = i + len(delim)
        start = k
        while k < n:
            if cod[k] == "\\":
                k += 2
            elif cod.startswith(delim, k):
                break
            else:
                k += 1
        if k >= n:  # neterminat
            break
        corp = cod[start:k]
        i = k + len(delim)
        if c == "`" and "${" in corp:
            continue
        if fstr:
            corp = _taie_acolade(corp)
        if not brut:
            corp = _deescape(corp)
        if _admis(corp) and corp not in ies:
            ies.append(corp)
    return ies


SEPARATORI = {";", "&&", "||", "|", "|&", "&", "(", ")"}
PREFIXE = {"sudo", "env", "command", "nohup", "exec", "time", "builtin"}
# cuvintele cheie ale compuselor shell: comanda următoare e tot în poziție de comandă (`if true; then touch f; fi`)
CHEI = {"if", "then", "else", "elif", "do", "while", "until", "!", "{", "}", "fi", "done", "esac"}
IMBRICATE = {"eval", "xargs", "find", "timeout", "nice", "stdbuf", "watch", "flock"}
SCRIE_X = SCRIE_X | SCRIE | IMBRICATE  # xargs: comenzile care scriu, toate (cele din SCRIE cresc odată cu garda)


PLAFON_BASH = 200_000  # caractere: peste, comanda nu se analizează (hook-ul nu blochează și nu întârzie)


def substitutii(cmd):
    """Comenzile din `$( … )` și din backticks, în afara ghilimelelor simple (și în ghilimele duble), pentru recursie."""
    rez, i, q = [], 0, None
    while i < len(cmd):
        c = cmd[i]
        if q == "'":
            q = None if c == "'" else q
        elif c == "\\":
            i += 1
        elif c == "'" and q is None:
            q = "'"
        elif c == '"':
            q = None if q == '"' else '"'
        elif c == "`":
            j = cmd.find("`", i + 1)
            if j < 0:
                break
            rez.append(cmd[i + 1:j])
            i = j
        elif cmd.startswith("$(", i) and not cmd.startswith("$((", i):
            d, j = 1, i + 2
            while j < len(cmd) and d:
                d += {"(": 1, ")": -1}.get(cmd[j], 0)
                j += 1
            rez.append(cmd[i + 2:j - 1])
            i = j - 1
        i += 1
    return rez


def tinte_bash(cmd, cwd, adancime=0):
    """Căile (absolute) pe care o comandă Bash pare să le scrie: țintele redirecționărilor, argumentele comenzilor care
    scriu (`tinte_comanda`) și ce scrie codul inline al unui interpretor (`tinte_grup`). Newline-ul separă comenzile;
    corpurile heredoc devin stdin-ul comenzii lor. O țintă relativă se rezolvă față de cwd-ul inițial și față de cel
    de după `cd`/`pushd` (un `cd` eșuat lasă comanda în cwd-ul vechi); `( … )` își păstrează cwd-ul."""
    if adancime > 3 or len(cmd) > PLAFON_BASH:
        return []
    cmd, corpuri = preproceseaza(cmd)
    sub = [x for c in substitutii(cmd) for x in tinte_bash(c, cwd, adancime + 1)]   # `"$(touch f)"`, `` `rm f` ``
    t = tokeni(cmd)
    t = [x for i, x in enumerate(t) if not (x.isdigit() and t[i + 1:i + 2] and t[i + 1][0] in "<>")]  # `2>`, `2>&1`
    cur = Path(cwd)
    stiva, tinte, k = [], [], 0
    cmd_poz, grup, sari, cd_pend = True, None, False, False

    def adauga(lista, baza):
        for x in lista:
            if x:
                tinte.append(str(Path(baza, os.path.expanduser(x))))

    for i, x in enumerate(t):
        if sari:
            sari = False
        elif x in SEPARATORI:
            if grup:
                adauga(tinte_grup(grup, cur, adancime), cur)
            grup, cmd_poz, cd_pend = None, True, False
            if x == "(":
                stiva.append(cur)
            elif x == ")" and stiva:
                cur = stiva.pop()
        elif x in ("<<", "<<-", "<<<"):    # heredoc: corpul următor; here-string: cuvântul următor
            sari = True
            corp = t[i + 1] if x == "<<<" and i + 1 < len(t) else (corpuri[k] if k < len(corpuri) else None)
            k += x != "<<<"
            if grup is not None:
                grup[2] = corp
        elif re.fullmatch(r"[<>&]*[<>][<>&|]*", x):  # redirecționare: cuvântul următor e ținta, afară de un descriptor
            sari = True
            if ">" in x and i + 1 < len(t) and not re.fullmatch(r"\d+|-", t[i + 1]):
                adauga([t[i + 1]], cur)
        elif cd_pend:
            if not x.startswith("-"):
                cur, cd_pend = Path(cur, os.path.expanduser(x)), False
        elif cmd_poz:
            if x in PREFIXE or x in CHEI or re.fullmatch(r"\w+=.*", x):
                continue
            cmd_poz = False
            x = x.rsplit("/", 1)[-1] if "/" in x and not x.endswith("/") else x   # `/usr/bin/cp` = `cp`
            if x in ("cd", "pushd"):
                cd_pend = True
            elif x in SCRIE or x in IMBRICATE or x == "sed" or e_interpretor(x):
                grup = [x, [], None]
        elif grup:
            grup[1].append(x)
    if grup:
        adauga(tinte_grup(grup, cur, adancime), cur)
    return list(dict.fromkeys(tinte + sub))


def tinte_grup(grup, cwd, adancime):
    """Țintele unei comenzi. Comenzile care rulează alte comenzi (`eval`, `xargs`, `find -exec/-delete`, `timeout`…) se
    parsează recursiv (`comenzi_imbricate`; `xargs` adaugă argumente necunoscute din stdin: ținta e cwd-ul). La
    interpretoare, codul inline (`cod_interpretor`): shell-ul recursiv; la python/node/ruby/perl, dacă codul scrie
    (`scrie_cod`), țintele sunt argumentele-țintă literale ale apelurilor de scriere și comenzile pe care le lansează
    (`tinte_cod`), iar o țintă din variabilă (`incert`) întoarce la literalii care arată a cale și la argumente;
    `perl -i` scrie fișierele lui. Restul: `tinte_comanda`."""
    nume, a, stdin = grup
    if nume in IMBRICATE:
        rez = []
        for c, d in comenzi_imbricate(nume, a):
            rez += tinte_bash(c.replace("__XARGS__", "."), str(Path(cwd, d) if d else cwd), adancime + 1)
        return rez
    if not e_interpretor(nume):
        return tinte_comanda([nume, a])
    ci = cod_interpretor(nume, a, stdin)
    if not ci:
        return []
    if ci["familie"] == "shell":
        return tinte_bash(ci["cod"], str(cwd), adancime + 1)
    rez = list(ci["argumente"]) if ci["pe_loc"] else []
    if scrie_cod(ci["cod"], ci["familie"]):
        tc = tinte_cod(ci["cod"], ci["familie"])
        rez += tc["tinte"]
        for c in tc["comenzi"]:
            rez += tinte_bash(c, str(cwd), adancime + 1)
        if tc["incert"]:
            atribuite = {m.group(2) for m in re.finditer(r"\b\w+\s*=\s*[rbuRBU]?(['\"])([^'\"\n]+)\1", ci["cod"])}
            rez += [x for x in literali(ci["cod"])
                    if "/" in x or re.search(r"\w\.\w{1,8}$", x) or x in atribuite or Path(cwd, x).exists()]
            rez += list(ci["argumente"])
    return rez


def _valoare(a, i, x, j):
    """Valoarea unui flag scurt din grupul `x` (la poziția j): restul grupului sau argumentul următor; (valoare, i nou)."""
    val = x[j + 1:]
    if not val and i + 1 < len(a):
        i += 1
        val = a[i]
    return val, i


def _unlink(a):
    return [x for x in a if not x.startswith("-")] if "--" not in a else a[a.index("--") + 1:]


def _mktemp(a):
    """`mktemp [-d] [-p DIR] [TEMPLATE]`: șablonul (sub DIR, dacă e dat); fără argumente scrie în tmp (nimic)."""
    poz, d, i, tmpdir = [], "", 0, False
    while i < len(a):
        x = a[i]
        if x == "--":
            poz += a[i + 1:]
            break
        if x.startswith("--"):
            lung, egal, val = x.partition("=")
            if lung in ("--tmpdir", "--tmp"):
                if egal:
                    d = val
                else:
                    tmpdir = True
        elif x.startswith("-") and len(x) > 1:
            for j, c in enumerate(x[1:], 1):
                if c == "p":
                    d, i = _valoare(a, i, x, j)
                    break
                if c == "t":
                    tmpdir = True
        else:
            poz.append(x)
        i += 1
    if d:
        return [os.path.join(d, poz[0])] if poz else [d]
    return [] if tmpdir else poz[:1]


def _awk(a):
    """`awk -i inplace … fișiere`: fișierele (după program; cu `-f`/`-e` toate poziționalele); altfel nimic."""
    poz, inplace, prog, i = [], False, False, 0
    while i < len(a):
        x = a[i]
        if x == "--":
            poz += a[i + 1:]
            break
        if x.startswith("--"):
            lung, egal, val = x.partition("=")
            if lung in ("--include", "--source", "--file", "--exec", "--load", "--assign", "--field-separator") and not egal and i + 1 < len(a):
                i += 1
                val = a[i]
            inplace |= lung == "--include" and val.startswith("inplace")
            prog |= lung in ("--file", "--source", "--exec")
        elif x.startswith("-") and len(x) > 1:
            for j, c in enumerate(x[1:], 1):
                if c in "FvfieElW":
                    val, i = _valoare(a, i, x, j)
                    inplace |= c == "i" and val.startswith("inplace")
                    prog |= c in "feE"
                    break
        else:
            poz.append(x)
        i += 1
    if not inplace:
        return []
    poz = poz if prog else poz[1:]
    return [x for x in poz if not re.fullmatch(r"[A-Za-z_]\w*=.*", x)]


def _curl(a):
    """`curl -o F`, `-O` (numele din URL, în cwd → "."), `--output-dir D`, plus `-D`/`-c` (fișiere scrise)."""
    out, dirs, rest, ofiles, dot, i = [], "", [], [], False, 0
    while i < len(a):
        x = a[i]
        if x.startswith("--"):
            lung, egal, val = x.partition("=")
            if lung in ("--output", "--output-dir", "--dump-header", "--cookie-jar") and not egal and i + 1 < len(a):
                i += 1
                val = a[i]
            if lung == "--output":
                ofiles.append(val)
            elif lung == "--output-dir":
                dirs = val
            elif lung in ("--dump-header", "--cookie-jar"):
                out.append(val)
            elif lung in ("--remote-name", "--remote-name-all"):
                dot = True
        elif x.startswith("-") and len(x) > 1 and x != "-":
            for j, c in enumerate(x[1:], 1):
                if c == "O":
                    dot = True
                elif c in "oDc":
                    val, i = _valoare(a, i, x, j)
                    (ofiles if c == "o" else out).append(val)
                    break
                elif c in "AbCdeEFHKmPQrTtuUwxXyYz":
                    _, i = _valoare(a, i, x, j)
                    break
        i += 1
    res = [os.path.join(dirs, f) for f in ofiles if f != "-"] + out
    if dot:
        res.append(dirs or ".")
    return res


def _wget(a):
    """`wget -O F` (`-O -` nimic), `-P DIR`, fără ele cwd; jurnalul `-o`/`-a` e și el scris."""
    doc, pre, log, i = None, "", [], 0
    while i < len(a):
        x = a[i]
        if x.startswith("--"):
            lung, egal, val = x.partition("=")
            if lung in ("--output-document", "--directory-prefix", "--output-file", "--append-output") and not egal and i + 1 < len(a):
                i += 1
                val = a[i]
            if lung == "--output-document":
                doc = val
            elif lung == "--directory-prefix":
                pre = val
            elif lung in ("--output-file", "--append-output"):
                log.append(val)
        elif x.startswith("-") and len(x) > 1 and x != "-":
            for j, c in enumerate(x[1:], 1):
                if c in "OPoaeTtwUQiBlIXD":
                    val, i = _valoare(a, i, x, j)
                    if c == "O":
                        doc = val
                    elif c == "P":
                        pre = val
                    elif c in "oa":
                        log.append(val)
                    break
        i += 1
    if doc is not None:
        return ([] if doc == "-" else [doc]) + log
    return [pre or "."] + log


def _tar(a):
    """`tar x…` → `-C D` sau "."; `tar c…f ARH` (și r/u) → arhiva; `t` nimic. Prima grupă poate fi fără `-` (`tar xf a`)."""
    mod = set()
    arh, dirs, i, vechi = None, [], 0, not (a and a[0].startswith("-"))
    cu_val = []                                  # flagurile cu valoare dintr-o grupă veche, în ordinea lor
    while i < len(a):
        x = a[i]
        if x.startswith("--"):
            lung, egal, val = x.partition("=")
            lung = lung_intreg("tar", lung)
            if lung in ("--file", "--directory") and not egal and i + 1 < len(a):
                i += 1
                val = a[i]
            if lung == "--file":
                arh = val
            elif lung == "--directory":
                dirs.append(val)
            elif lung in ("--extract", "--get"):
                mod.add("x")
            elif lung in ("--create", "--append", "--update"):
                mod.add("c")
            elif lung == "--to-stdout":
                mod.add("O")
        elif (x.startswith("-") and len(x) > 1) or (vechi and i == 0):
            g = x if x.startswith("-") else "-" + x
            for j, c in enumerate(g[1:], 1):
                if c in "xcru":
                    mod.add("x" if c == "x" else "c")
                elif c == "O":
                    mod.add("O")
                if c in "fCbLNTXIKVgHMF" and not (vechi and i == 0):
                    val, i = _valoare(a, i, g, j)
                    if c == "f":
                        arh = val
                    elif c == "C":
                        dirs.append(val)
                    break
                if c in "fC" and vechi and i == 0:
                    cu_val.append(c)
            if vechi and i == 0:                 # `tar xf a -C D`: valorile vin din argumentele următoare, în ordine
                for c in cu_val:
                    if i + 1 < len(a):
                        i += 1
                        if c == "f":
                            arh = a[i]
                        else:
                            dirs.append(a[i])
        i += 1
    res = []
    if "x" in mod and "O" not in mod:
        res += dirs or ["."]
    if "c" in mod and arh and arh != "-":
        res.append(arh)
    return res


def _unzip(a):
    """`unzip a.zip [-d D]` → D sau "."; `-l`/`-t`/`-p`/`-v`/`-z`/`-c` nu extrag pe disc."""
    d, cit, i = None, False, 0
    while i < len(a):
        x = a[i]
        if x.startswith("-") and len(x) > 1:
            for j, c in enumerate(x[1:], 1):
                if c == "d":
                    d, i = _valoare(a, i, x, j)
                    break
                if c in "ltpvzcZ":
                    cit = True
                if c == "x" or c == "P" or c == "Z":
                    break
        i += 1
    return [] if cit else [d or "."]


_GIT_VAL = {"-c", "--git-dir", "--work-tree", "--namespace", "--super-prefix", "--config-env", "--exec-path"}
def _fara_valori(r, val):
    """Poziționalele unui git/subcomandă, fără flaguri și fără valorile separate ale celor din `val`."""
    rez, i = [], 0
    while i < len(r):
        if r[i] in val:
            i += 1
        elif not r[i].startswith("-"):
            rez.append(r[i])
        i += 1
    return rez


_GIT_SCRIE = {"checkout", "switch", "restore", "clean", "apply", "am", "pull", "merge", "rebase", "cherry-pick",
              "revert", "mv", "rm"}


def _git(a):
    """`git` care scrie în arbore: ținta e "." (sub `-C DIR`); `init`/`clone` au folderul lor; citirile nu scriu."""
    baza, i, lucru = [], 0, []
    while i < len(a) and a[i].startswith("-"):
        x = a[i]
        if x == "-C" and i + 1 < len(a):
            i += 1
            baza.append(a[i])
        elif x.startswith("-C") and len(x) > 2:
            baza.append(x[2:])
        elif x in _GIT_VAL:
            i += 1
        elif x.startswith("--work-tree="):
            lucru.append(x.partition("=")[2])
        i += 1
    if i >= len(a):
        return []
    sub, r = a[i], a[i + 1:]
    poz = [x for x in r if not x.startswith("-")]
    pre = os.path.join(*baza) if baza else ""

    def aici(*c):
        return [os.path.join(pre, *(c or (".",)))]
    if sub in _GIT_SCRIE:
        if sub == "clean" and any(x in ("-n", "--dry-run") or (x[:1] == "-" and x[1:2] != "-" and "n" in x) for x in r):
            return []
        if sub == "apply" and any(x in ("--check", "--stat", "--numstat", "--summary") for x in r):
            return []
        return aici()
    if sub == "reset":
        return aici() if "--" in r or any(x in ("--hard", "--merge", "--keep") for x in r) else []
    if sub == "stash":
        return [] if poz[:1] in (["list"], ["show"]) else aici()
    if sub == "init":
        return aici(poz[0]) if poz else aici()
    if sub == "clone":
        return aici(poz[1]) if len(poz) > 1 else aici()
    if sub == "worktree":
        act = poz[:1]
        if act == ["add"]:
            p = _fara_valori(r, {"-b", "-B", "--reason"})
            return aici(p[1]) if len(p) > 1 else []
        if act in (["remove"], ["move"]):
            p = _fara_valori(r, {"--reason"})
            return [os.path.join(pre, x) for x in p[1:]] or aici()
        return aici() if act == ["prune"] else []
    if sub == "submodule":
        p = _fara_valori(r, {"-b", "--branch", "--name", "--depth", "--reference", "-j", "--jobs"})
        if p[:1] == ["add"]:
            return aici(p[2]) if len(p) > 2 else (aici(p[1]) if len(p) > 1 else aici())
        if p[:1] == ["foreach"]:
            return aici()
        if p[:1] in (["update"], ["init"], ["deinit"], ["sync"]):
            return [os.path.join(pre, x) for x in p[1:]] or aici()
        return aici() if not p else []
    if sub == "branch":
        return aici() if any(x in ("-D", "-d", "-m", "-M", "--delete", "--move") for x in r) else []
    return []


EXTRA = {"unlink": _unlink, "mktemp": _mktemp, "awk": _awk, "gawk": _awk, "curl": _curl, "wget": _wget,
         "tar": _tar, "unzip": _unzip, "git": _git}


def tinte_comanda(grup):
    """Țintele de scriere ale unei comenzi din SCRIE (sau sed), din argumentele ei. La dd doar `of=`; la cp/ln/install/
    rsync ținta e `-t DIR` (și `-rt DIR`, `-tDIR`, `--target-directory=DIR`) sau ultimul argument; la mv și sursele
    (dispar din folder); la sed doar cu `-i` (și `-ni`), fără expresie (afară de `-e`/`-f`) și fără valoarea lui `-l N`;
    la chmod fără mod (primul pozițional, sau `-x`, `-rwx`, `-x,g+w`, care sunt modul, nu flaguri; cu un mod dat așa
    ori cu `--reference`, toate poziționalele sunt fișiere). La comenzile GNU (vezi GNU) o opțiune lungă abreviată
    (`--targ`, `--expr=`, `--in-pl`, `--ref=`) contează ca opțiunea întreagă, dacă prefixul e unic (`lung_intreg`)."""
    if not grup:
        return []
    nume, a = grup
    if nume == "dd":
        return [x[3:] for x in a if x.startswith("of=")]
    if nume in EXTRA:
        return EXTRA[nume](a)
    poz, flaguri, tinta, i, dpatch, opatch = [], [], [], 0, [], []
    expr = pe_loc = mod = dirs = False   # sed: expresia dată prin -e/-f; -i prezent; chmod: modul dat ca `-x`
    val_ok = VALORI.get(nume, ())
    while i < len(a):
        x = a[i]
        if x == "--":
            poz += a[i + 1:]
            break
        if not (x.startswith("-") and len(x) > 1):
            poz.append(x)
        elif nume == "chmod" and not x.startswith("--") and MOD.fullmatch(x):
            mod = True
        elif x.startswith("--"):   # flag lung: `--nume=valoare` sau `--nume valoare`, poate abreviat (`--targ`)
            lung, egal, val = x.partition("=")
            lung = lung_intreg(nume, lung)
            flaguri.append(lung)
            pe_loc |= lung == "--in-place"
            dirs |= nume == "install" and lung == "--directory"
            if lung in val_ok and not egal and i + 1 < len(a):
                i += 1
                val = a[i]
            if lung in val_ok:
                expr |= lung in EXPR
                if lung in _TINTA:
                    tinta.append(val)
                if nume == "patch" and lung == "--directory":
                    dpatch.append(val)
                if nume == "patch" and lung == "--output":
                    opatch.append(val)
        else:                      # flaguri scurte lipite (`-rt DIR`, `-tDIR`, `-ni`): primul care cere o valoare
            flaguri.append(x)      # o ia din restul grupului sau din argumentul următor
            for j, c in enumerate(x[1:], 1):
                if nume == "sed" and c in "iI":   # `-I` (BSD) = `-i`; restul e sufixul copiei; macOS: sufixul gol
                    pe_loc = True
                    # sufix separat: '' sau unul care începe cu '.' (un script sed cu '.' la început e invalid în GNU)
                    if j == len(x) - 1 and a[i + 1:i + 2] and (a[i + 1] == "" or a[i + 1][0] == "."):
                        i += 1
                    break
                dirs |= nume == "install" and c == "d"
                if "-" + c in val_ok:
                    val = x[j + 1:]
                    if not val and i + 1 < len(a):
                        i += 1
                        val = a[i]
                    expr |= "-" + c in EXPR
                    if "-" + c in _TINTA:
                        tinta.append(val)
                    if nume == "patch" and c == "d":
                        dpatch.append(val)
                    if nume == "patch" and c == "o":
                        opatch.append(val)
                    break
        i += 1
    if nume == "sed":
        return (poz if expr else poz[1:]) if pe_loc else []
    if nume == "mv":
        return tinta + poz
    if nume == "install" and dirs:      # `install -d D…`: toate poziționalele sunt foldere create
        return poz
    if nume == "patch":                 # fără fișier pozițional scrie în arborele curent (`-d DIR` îl mută)
        d = dpatch[-1] if dpatch else ""
        if opatch:                      # `-o OUT`: scrie doar OUT, fișierul pozițional e citit
            return [os.path.join(d, opatch[-1])]
        return [os.path.join(d, poz[0])] if poz else [d or "."]
    if nume in ("cp", "ln", "install", "rsync"):
        return tinta or (poz[-1:] if len(poz) > 1 else [])
    if nume == "chmod":
        return poz if mod or "--reference" in flaguri else poz[1:]
    return poz


def decide(inp, acum=None):
    """Mesajul de refuz, sau None dacă scrierea e permisă."""
    if os.environ.get("INVATARE_OPRIT") == "1" or os.environ.get("SUPERBORIS_DISPECER_LIBER") == "1":
        return None
    ti, cwd = inp.get("tool_input") or {}, inp.get("cwd") or os.getcwd()
    if inp.get("tool_name") == "Bash":
        tinte = tinte_bash(ti.get("command") or "", cwd)
    else:
        f = ti.get("file_path") or ti.get("notebook_path")
        tinte = [str(Path(cwd, os.path.expanduser(f)))] if f else []
    for t in tinte:
        r = radacina_rularii(t)
        nod = activa(r[0], acum) if r else None
        if nod:
            return (f"Garda dispecerului: în rularea din {r[0]} lucrează acum un agent (nodul `{nod}`). Dacă scrii "
                    f"`{r[1]}` în folderul rulării, runner-ul îl atribuie agentului și îi respinge lucrarea (`scrieri_in_afara`). "
                    "Scrie în scratchpad sau în `_graf/`, sau așteaptă sfârșitul nodului. "
                    "Ocolire intenționată: SUPERBORIS_DISPECER_LIBER=1.")
    return None


def main():
    try:
        inp = json.load(sys.stdin)
        motiv = decide(inp) if isinstance(inp, dict) else None
    except Exception:
        return
    if motiv:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                 "permissionDecisionReason": motiv}}, ensure_ascii=False))


if __name__ == "__main__":
    main()
