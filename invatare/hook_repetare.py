#!/usr/bin/env python3
"""Hook `PreToolUse` (Bash, Agent), L60 la nivelul 3: oprește a doua rulare a suitei complete de teste și a doua rundă
de revizie pe exact același cod (același HEAD, același diff necomis și aceleași fișiere noi), în aceeași sesiune.
O asemenea repetare nu mai poate schimba decizia. Repetarea cerută intenționat trece cu `SUPERBORIS_REPETA=1`.

Doar biblioteca standard. Orice excepție, un folder fără git sau o intrare stricată dau ieșire 0, fără nimic.
"""
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path

OCOLIRE = "SUPERBORIS_REPETA=1"
SEGMENT = re.compile(r"\|\||&&|[|;]")
CD = re.compile(r"^\s*cd\s+(\S+)\s*&&")
REVIZIE = re.compile(r"revi[zs]|review", re.I)


def director():
    return Path(os.environ.get("INVATARE_DIR") or Path.home() / ".claude" / "invatare")


def suita_completa(cmd):
    """pytest fără `-k`, fără căi, fișiere sau noduri anume: toată suita."""
    for seg in SEGMENT.split(cmd):
        try:
            t = shlex.split(seg)
        except ValueError:
            t = seg.split()
        if "pytest" not in t:
            continue
        rest = t[t.index("pytest") + 1:]
        return not any(x == "-k" or x.startswith("-k") and len(x) > 2 or "/" in x or ".py" in x or "::" in x
                       for x in rest if not re.fullmatch(r"\d?>&?\d?|\d?>.*", x))
    return False


def git(cwd, *a):
    return subprocess.run(["git", *a], cwd=cwd, capture_output=True, timeout=10, check=True).stdout


def amprenta(cwd):
    """(rădăcina repo-ului, hash-ul codului de acum) sau None în afara unui repo git."""
    try:
        rad = git(cwd, "rev-parse", "--show-toplevel").decode().strip()
        h = hashlib.sha256()
        for a in (("rev-parse", "HEAD"), ("diff", "HEAD"), ("ls-files", "--others", "--exclude-standard")):
            h.update(git(rad, *a))
        return rad, h.hexdigest()
    except (OSError, subprocess.SubprocessError):
        return None


def decide(inp):
    sid = re.sub(r"[^A-Za-z0-9_-]", "", str(inp.get("session_id") or ""))[:80]
    unealta, ti = inp.get("tool_name"), inp.get("tool_input") or {}
    if not sid or os.environ.get("INVATARE_OPRIT") == "1" or (director() / "oprit").exists():
        return None
    cwd = inp.get("cwd") or os.getcwd()
    if unealta == "Bash":
        cmd = str(ti.get("command") or "")
        if OCOLIRE in cmd or not suita_completa(cmd):
            return None
        fel, m = "suita completă", CD.match(cmd)
        if m:
            cwd = os.path.expanduser(m.group(1).strip("'\""))
    elif unealta == "Agent":
        text = f"{ti.get('description') or ''} {ti.get('prompt') or ''}"
        if OCOLIRE in text or not REVIZIE.search(text):
            return None
        fel = "revizia"
    else:
        return None
    if not os.path.isdir(cwd) or not (a := amprenta(cwd)):
        return None
    rad, h = a
    f = director() / "repetare" / f"{sid}.json"
    try:
        stare = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        stare = {}
    cheie, acum = f"{fel}:{rad}", time.strftime("%H:%M:%S")
    vechi = stare.get(cheie) or {}
    if vechi.get("amprenta") == h:
        ocolire = (f"prefixează comanda cu `{OCOLIRE}`" if unealta == "Bash"
                   else f"pune `{OCOLIRE}` în descrierea agentului")
        return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                "permissionDecisionReason": (
                    f"L60: {fel} a rulat deja la {vechi.get('t')} pe exact același cod din {rad} (același HEAD, "
                    f"niciun fișier schimbat de atunci): o repetare nu mai poate schimba decizia. Folosește "
                    f"rezultatul de atunci; dacă repetarea e intenționată (test instabil, mediu schimbat), "
                    f"{ocolire}.")}}
    stare[cheie] = {"amprenta": h, "t": acum}
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_name(f"{f.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(stare), encoding="utf-8")
    os.replace(tmp, f)
    return None


def main():
    try:
        r = decide(json.load(sys.stdin))
        if r:
            print(json.dumps(r, ensure_ascii=False))
    except Exception:  # un hook stricat nu are voie să blocheze unealta
        pass
    sys.exit(0)


if __name__ == "__main__":
    main()
