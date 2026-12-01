#!/usr/bin/env python3
"""Hook PreToolUse (Write, Edit, NotebookEdit, Bash): garda dispecerului.

Cât lucrează un agent al unui graf (o rulare cu un nod `ruleaza`/`coordonare`, stare proaspătă), dispecerul (sesiunea
Claude care orchestrează) nu scrie în folderul rulării în afara lui `_graf/`: runner-ul i-ar atribui scrierea agentului
(`scrieri_in_afara`) și i-ar respinge lucrarea (A/B calc_py și AB_delta, 01.12.2026). Scrierea e refuzată cu mesaj clar;
dispecerul scrie în scratchpad sau după ce agenții termină. Agenții înșiși (INVATARE_OPRIT=1 în panoul pornit de graf.py)
nu sunt atinși. Ocolire intenționată: SUPERBORIS_DISPECER_LIBER=1.

Doar biblioteca standard. Orice excepție sau intrare neînțeleasă dă ieșire 0, fără nimic (hook-ul nu blochează din eroare).
Pentru Bash garda e euristică: se uită la comenzi care scriu (redirecționări, tee, cp, mv, mkdir, touch, rm, sed -i, dd of=, …).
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
_TINTA = {"-t", "--target-directory"}
# flagurile urmate de o valoare care nu e țintă (`truncate -s 0`, `sed -e EXPR`); `-t DIR` e ținta lui cp/mv/ln/install
VALORI = {"cp": _TINTA | {"-S", "--suffix"}, "mv": _TINTA | {"-S", "--suffix"}, "ln": _TINTA | {"-S", "--suffix"},
          "install": _TINTA | {"-m", "-o", "-g", "-S", "--mode", "--owner", "--group", "--suffix"},
          "truncate": {"-s", "-r", "--size", "--reference"}, "sed": {"-e", "-f", "--expression", "--file"},
          "rsync": {"-e", "--rsh"}, "touch": {"-t", "-d", "-r", "--date", "--reference"}, "patch": {"-i", "--input", "-p", "-d", "--directory"}}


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
    scriu, luate doar în poziția de comandă (vezi `tinte_comanda`)."""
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
        elif x in (";", "&&", "||", "|", "|&", "&", "(", ")"):
            tinte += tinte_comanda(grup)
            cmd_poz, grup = True, None
        elif re.fullmatch(r"[<>&]*[<>][<>&|]*", x):  # redirecționare: cuvântul următor e ținta, afară de un descriptor (`>&1`, `>&-`)
            sari = True
            if ">" in x and i + 1 < len(t) and not re.fullmatch(r"\d+|-", t[i + 1]):
                tinte.append(t[i + 1])
        elif cmd_poz:
            if x in ("sudo", "env", "command", "nohup") or re.fullmatch(r"\w+=.*", x):
                continue
            cmd_poz = False
            if x in SCRIE or x == "sed":
                grup = [x, []]
        elif grup:
            grup[1].append(x)
    return [str(Path(cwd, os.path.expanduser(x))) for x in tinte + tinte_comanda(grup) if x]


def tinte_comanda(grup):
    """Țintele de scriere ale unei comenzi din SCRIE (sau sed), din argumentele ei. La dd doar `of=`; la cp/ln/install/
    rsync ținta e `-t DIR` (și `-rt DIR`, `-tDIR`, `--target-directory=DIR`) sau ultimul argument; la mv și sursele
    (dispar din folder); la sed doar cu `-i` (și `-ni`), fără expresie; la chmod fără mod."""
    if not grup:
        return []
    nume, a = grup
    if nume == "dd":
        return [x[3:] for x in a if x.startswith("of=")]
    poz, flaguri, tinta, i = [], [], [], 0
    expr = pe_loc = False   # sed: expresia dată prin -e/-f (atunci toate poziționalele sunt fișiere); -i prezent
    val_ok = VALORI.get(nume, ())
    while i < len(a):
        x = a[i]
        if x == "--":
            poz += a[i + 1:]
            break
        if not (x.startswith("-") and len(x) > 1):
            poz.append(x)
        elif x.startswith("--"):   # flag lung: `--nume=valoare` sau `--nume valoare`
            flaguri.append(x)
            lung, egal, val = x.partition("=")
            pe_loc |= lung == "--in-place"
            if lung in val_ok and not egal and i + 1 < len(a):
                i += 1
                val = a[i]
            if lung in val_ok:
                expr |= nume == "sed"
                if lung in _TINTA:
                    tinta.append(val)
        else:                      # flaguri scurte lipite (`-rt DIR`, `-tDIR`, `-ni`): primul care cere o valoare
            flaguri.append(x)      # o ia din restul grupului sau din argumentul următor
            for j, c in enumerate(x[1:], 1):
                if nume == "sed" and c == "i":   # restul e sufixul copiei; `sed -i ''` pe macOS: sufixul gol
                    pe_loc = True
                    if j == len(x) - 1 and a[i + 1:i + 2] == [""]:
                        i += 1
                    break
                if "-" + c in val_ok:
                    val = x[j + 1:]
                    if not val and i + 1 < len(a):
                        i += 1
                        val = a[i]
                    expr |= nume == "sed"
                    if "-" + c in _TINTA:
                        tinta.append(val)
                    break
        i += 1
    if nume == "sed":
        return (poz if expr else poz[1:]) if pe_loc else []
    if nume == "mv":
        return tinta + poz
    if nume in ("cp", "ln", "install", "rsync"):
        return tinta or (poz[-1:] if len(poz) > 1 else [])
    if nume == "chmod":
        return poz if any(f.startswith("--reference") for f in flaguri) else poz[1:]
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
