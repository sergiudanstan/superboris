#!/usr/bin/env python3
"""Hook PreToolUse (Write, Edit, NotebookEdit, Bash): garda dispecerului.

Cât lucrează un agent al unui graf (o rulare cu un nod `ruleaza`/`coordonare`, stare proaspătă), dispecerul (sesiunea
Claude care orchestrează) nu scrie în folderul rulării în afara lui `_graf/`: runner-ul i-ar atribui scrierea agentului
(`scrieri_in_afara`) și i-ar respinge lucrarea (A/B calc_py și AB_delta, 01.12.2026). Scrierea e refuzată cu mesaj clar;
dispecerul scrie în scratchpad sau după ce agenții termină. Agenții înșiși (INVATARE_OPRIT=1 în panoul pornit de graf.py)
nu sunt atinși. Ocolire intenționată: SUPERBORIS_DISPECER_LIBER=1.

Doar biblioteca standard. Orice excepție sau intrare neînțeleasă dă ieșire 0, fără nimic (hook-ul nu blochează din eroare).
Pentru Bash garda e euristică: se uită la comenzi care scriu (redirecționări, tee, cp, mv, mkdir, touch, rm, sed -i, …).
Nu vede scrierile din interpretoare (`python3 -c …`) și nici țintele relative după un `cd`: refuzul ei e o plasă, nu o garanție.
"""
import json
import os
import re
import shlex
import sys
import time
from pathlib import Path

PROASPAT = 30 * 60  # secunde: o stare neatinsă de atâta timp e a unei rulări moarte, nu a unui agent care lucrează
ACTIVE = ("ruleaza", "coordonare")
SCRIE = {"tee", "cp", "mv", "mkdir", "touch", "rm", "rmdir", "ln", "install", "dd", "truncate", "chmod", "rsync", "patch"}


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


def tinte_bash(cmd, cwd):
    """Căile (absolute) pe care o comandă Bash pare să le scrie: țintele redirecționărilor și argumentele comenzilor care
    scriu, luate doar în poziția de comandă. La cp/mv/ln/install/rsync ținta e ultimul argument; la sed -i și chmod
    primul argument (expresia, modul) nu e cale."""
    try:
        lx = shlex.shlex(cmd, posix=True, punctuation_chars=";&|()<>")
        lx.whitespace_split = True
        t = list(lx)
    except ValueError:
        return []
    t = [x for i, x in enumerate(t) if not (x.isdigit() and t[i + 1:i + 2] and t[i + 1][0] in "<>")]  # `2>`, `2>&1`
    tinte, cmd_poz, grup, sari = [], True, None, False  # grup = [comanda, argumente] a comenzii care scrie, în curs
    for i, x in enumerate(t):
        if sari:
            sari = False
        elif x in (";", "&&", "||", "|", "&", "(", ")"):
            tinte += tinte_comanda(grup)
            cmd_poz, grup = True, None
        elif re.fullmatch(r"[<>&]+", x):  # redirecționare: cuvântul următor e ținta, afară de un descriptor (`>&1`, `>&-`)
            sari = True
            if ">" in x and i + 1 < len(t) and not re.fullmatch(r"\d+|-", t[i + 1]):
                tinte.append(t[i + 1])
        elif cmd_poz:
            if x in ("sudo", "env", "command", "nohup") or re.fullmatch(r"\w+=.*", x):
                continue
            cmd_poz = False
            if x in SCRIE or x == "sed":
                grup = [x, []]
        elif grup and not x.startswith("-"):
            grup[1].append(x)
        elif grup and grup[0] == "sed" and x.startswith("-i"):
            grup.append("i")
    return [str(Path(cwd, os.path.expanduser(x))) for x in tinte + tinte_comanda(grup) if x]


def tinte_comanda(grup):
    """Țintele de scriere ale unei comenzi din SCRIE (sau sed), din argumentele ei fără flaguri."""
    if not grup:
        return []
    nume, arg = grup[0], grup[1]
    if nume == "sed":
        return arg[1:] if len(grup) > 2 else []
    if nume in ("cp", "mv", "ln", "install", "rsync"):
        return arg[-1:] if len(arg) > 1 else []
    if nume == "chmod":
        return arg[1:]
    return arg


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
