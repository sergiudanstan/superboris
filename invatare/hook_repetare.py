#!/usr/bin/env python3
"""Hook `PreToolUse` (Bash, Agent/Task), L60 la nivelul 3: oprește a doua rulare a suitei complete de teste și a doua rundă
de revizie pe exact același cod (același HEAD, același diff necomis și aceleași fișiere noi), în aceeași sesiune.
O asemenea repetare nu mai poate schimba decizia. Repetarea cerută intenționat trece cu `SUPERBORIS_REPETA=1`.

Doar biblioteca standard. Orice excepție, un folder fără git sau o intrare stricată dau ieșire 0, fără nimic.
"""
import contextlib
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
OPERATORI = {";", "&&", "||", "|", "&", "(", ")"}
SUBSET = {"-k", "-m", "--lf", "--last-failed", "--sw", "--stepwise", "--co", "--collect-only", "--deselect", "--pdb"}
CU_VALOARE = {"-p", "-c", "-o", "-W", "-n", "-r", "--rootdir", "--junitxml", "--cov", "--cov-report", "--tb",
              "--maxfail", "--durations", "--basetemp", "--confcutdir", "--ignore", "--ignore-glob", "--log-file",
              "--override-ini", "--import-mode", "--timeout"}
REVIZIE = re.compile(r"revi[zs]|review", re.I)
TIMEOUT_GIT = 3
VECHI_ZILE = 7


@contextlib.contextmanager
def zavor(cale):
    """Zăvor exclusiv pe fișier, între procese. `fcntl` nu există pe Windows: acolo `msvcrt` blochează primul octet
    (LK_LOCK renunță după ~10 s, deci se reîncearcă)."""
    with open(cale, "a+") as f:
        if os.name == "nt":
            import msvcrt
            f.seek(0)
            while True:
                try:
                    msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, 1)
                    break
                except OSError:
                    continue
            try:
                yield
            finally:
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(f, fcntl.LOCK_UN)


def cale_msys(x):
    """Pe Windows, forma Git Bash `/c/Users/...` e `C:/Users/...` (altfel `os.path.join` păstrează discul din cwd)."""
    if os.name != "nt":   # copie a lui superboris/garda/cai.py:expanda (invatare/ se instalează separat)
        return x
    return re.sub(r"^/([A-Za-z])(?:/|$)", lambda m: m.group(1).upper() + ":/", x)


def director():
    return Path(os.environ.get("INVATARE_DIR") or Path.home() / ".claude" / "invatare")


def tokeni(cmd):
    """Tokenii comenzii, cu operatorii shell separați și ghilimelele păstrate întregi; None dacă nu se pot citi."""
    try:
        lx = shlex.shlex(cmd, posix=True, punctuation_chars=";&|()")
        lx.whitespace_split = True
        return list(lx)
    except ValueError:
        return None


def segmente(t):
    seg = []
    for x in t:
        if x in OPERATORI:
            yield seg
            seg = []
        else:
            seg.append(x)
    yield seg


def program_pytest(seg):
    """Indicele lui `pytest` dacă segmentul îl rulează (program, `-m pytest`, `run pytest`), altfel None."""
    off = 0
    while off < len(seg) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", seg[off]):   # VAR=valoare în față
        off += 1
    t = seg[off:]
    for i, x in enumerate(t):
        if x not in ("pytest", "py.test"):
            continue
        if i == 0 or t[i - 1] in ("run", "exec") or t[i - 1] == "-m" and any("python" in y for y in t[:i - 1]):
            return off + i
    return None


def suita_completa(cmd):
    """pytest rulat fără selecție: fără `-k`/`-m`/`--lf`/… și fără argumente poziționale (căi, fișiere, noduri).
    O opțiune cu valoare necunoscută face valoarea să pară pozițională: hook-ul scapă repetarea, nu blochează."""
    t = tokeni(cmd)
    if not t:
        return False
    for seg in segmente(t):
        i = program_pytest(seg)
        if i is None:
            continue
        rest, sari = seg[i + 1:], False
        for x in rest:
            if sari:
                sari = False
                continue
            if re.fullmatch(r"\d*[<>]+&?\d*", x) or x.startswith(("2>", ">", "<")):
                break   # redirecționare: ce urmează e fișierul ei
            if x in SUBSET or x.startswith(("-k", "--deselect=", "--lf", "-m=")):
                return False
            if x in CU_VALOARE:
                sari = True
                continue
            if not x.startswith("-"):
                return False
        return True
    return False


def git(cwd, *a):
    return subprocess.run(["git", *a], cwd=cwd, capture_output=True, timeout=TIMEOUT_GIT, check=True).stdout


def amprenta(cwd):
    """(rădăcina repo-ului, hash-ul codului de acum: HEAD, diff-ul necomis, fișierele noi cu conținut) sau None."""
    try:
        rad = git(cwd, "rev-parse", "--show-toplevel").decode().strip()
        h = hashlib.sha256()
        cap = subprocess.run(["git", "rev-parse", "--verify", "-q", "HEAD"], cwd=rad, capture_output=True,
                             timeout=TIMEOUT_GIT).stdout   # gol într-un repo fără commit-uri
        h.update(cap)
        h.update(git(rad, "diff", "HEAD") if cap else git(rad, "diff", "--cached"))
        for rel in git(rad, "ls-files", "-z", "--others", "--exclude-standard").split(b"\0"):
            if not rel:
                continue
            f = Path(rad) / rel.decode("utf-8", "surrogateescape")
            h.update(rel + b"\0")
            try:
                st = f.stat()
                h.update(f.read_bytes() if st.st_size <= 5_000_000 else f"{st.st_size}:{st.st_mtime_ns}".encode())
            except OSError:
                pass
        return rad, h.hexdigest()
    except (OSError, subprocess.SubprocessError):
        return None


def curata(d):
    prag = time.time() - VECHI_ZILE * 86400
    for f in d.glob("*.json"):
        try:
            if f.stat().st_mtime < prag:
                f.unlink()
        except OSError:
            pass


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
        fel, t = "suita completă", tokeni(cmd) or []
        if len(t) >= 3 and t[0] == "cd" and t[2] in ("&&", ";"):
            cwd = os.path.join(cwd, cale_msys(os.path.expandvars(os.path.expanduser(t[1]))))
    elif unealta in ("Agent", "Task"):
        desc = str(ti.get("description") or "")
        if OCOLIRE in desc or OCOLIRE in str(ti.get("prompt") or "") or not REVIZIE.search(desc):
            return None
        fel = f"revizia „{desc.strip()}”"   # revizori paraleli cu alt scop au altă descriere
    else:
        return None
    if not os.path.isdir(cwd) or not (a := amprenta(cwd)):
        return None
    rad, h = a
    d = director() / "repetare"
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"{sid}.json"
    with zavor(d / f"{sid}.lock"):   # citire-modificare-scriere: apelurile paralele nu se calcă
        try:
            stare = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            stare = {}
        cheie = f"{fel}:{rad}"
        vechi = stare.get(cheie) or {}
        if vechi.get("amprenta") == h:
            ocolire = (f"prefixează comanda cu `{OCOLIRE}`" if unealta == "Bash"
                       else f"pune `{OCOLIRE}` în descrierea agentului")
            return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                    "permissionDecisionReason": (
                        f"L60: {fel} a rulat deja la {vechi.get('t')} pe exact același cod din {rad} (același "
                        f"HEAD, niciun fișier schimbat de atunci): o repetare nu mai poate schimba decizia. Folosește "
                        f"rezultatul de atunci; dacă repetarea e intenționată (rularea de atunci n-a pornit, test "
                        f"instabil, mediu schimbat), {ocolire}.")}}
        stare[cheie] = {"amprenta": h, "t": time.strftime("%H:%M:%S")}
        tmp = f.with_name(f"{f.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(stare), encoding="utf-8")
        os.replace(tmp, f)
    curata(d)
    return None


def main():
    for flux in (sys.stdin, sys.stdout):   # pe Windows un pipe e în pagina de cod a sistemului: motivul are diacritice
        try:
            flux.reconfigure(encoding="utf-8")
        except Exception:
            pass
    try:
        r = decide(json.load(sys.stdin))
        if r:
            print(json.dumps(r, ensure_ascii=False))
    except Exception:  # un hook stricat nu are voie să blocheze unealta
        pass
    sys.exit(0)


if __name__ == "__main__":
    main()
