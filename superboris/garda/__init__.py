"""Garda dispecerului: refuză scrierile dispecerului în folderul unei rulări superboris cât lucrează un nod.

Pachetul e împărțit după responsabilitate: `bash` (linia de Bash și țintele ei), `comenzi` (comenzile care scriu),
`imbricate` (comenzile care rulează alte comenzi), `interpretor` și `cod` (codul inline), `scripturi` (scripturi și
rețete din fișiere), `variabile` (variabilele shell) și `propagare` (constantele din codul inline)."""
import json
import os
import sys
import time
from pathlib import Path

from .cai import expanda
from .bash import preproceseaza, tinte_bash, tinte_grup, tokeni
from .cod import PLAFON, literali, scrie_cod, tinte_cod
from .comenzi import tinte_comanda
from .imbricate import comenzi_imbricate
from .interpretor import cod_interpretor, e_interpretor

PROASPAT = 30 * 60  # secunde: o stare neatinsă de atâta timp e a unei rulări moarte, nu a unui agent care lucrează
ACTIVE = ("ruleaza", "coordonare")
__all__ = ["ACTIVE", "PLAFON", "PROASPAT", "activa", "cod_interpretor", "comenzi_imbricate", "decide", "e_interpretor",
           "literali", "main", "preproceseaza", "radacina_rularii", "scrie_cod", "stari_rulare", "tinte_bash",
           "tinte_cod", "tinte_comanda", "tinte_grup", "tokeni"]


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
        if not isinstance(d, dict) or d.get("final") or d.get("oprit") or acum - ceas > PROASPAT:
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


def decide(inp, acum=None):
    """Mesajul de refuz, sau None dacă scrierea e permisă."""
    if os.environ.get("INVATARE_OPRIT") == "1" or os.environ.get("SUPERBORIS_DISPECER_LIBER") == "1":
        return None
    ti, cwd = inp.get("tool_input") or {}, inp.get("cwd") or os.getcwd()
    if inp.get("tool_name") == "Bash":
        tinte = tinte_bash(ti.get("command") or "", cwd)
    else:
        f = ti.get("file_path") or ti.get("notebook_path")
        tinte = [str(Path(cwd, expanda(f)))] if f else []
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
    for flux in (sys.stdin, sys.stdout):   # pe Windows un pipe e în pagina de cod a sistemului: motivul are diacritice
        try:
            flux.reconfigure(encoding="utf-8")
        except Exception:
            pass
    try:
        inp = json.load(sys.stdin)
        motiv = decide(inp) if isinstance(inp, dict) else None
    except Exception:
        return
    if motiv:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                 "permissionDecisionReason": motiv}}, ensure_ascii=False))
