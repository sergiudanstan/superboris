"""Interpretoarele (shell, python, node, ruby, perl) și codul lor inline."""
import os
import re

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
