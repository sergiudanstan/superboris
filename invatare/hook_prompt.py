#!/usr/bin/env python3
"""Hook `UserPromptSubmit` pentru învățare (separat de hook-ul superboris): predă o singură dată coada
`in_asteptare` a sesiunii ca `additionalContext`, apoi o golește. Fără tură în plus.

Specificația: docs/JURNAL_invatare.md, V3. Orice excepție dă ieșire 0 fără nimic.
"""
import json
import os
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hook_stop as H  # noqa: E402
import invatare as I  # noqa: E402


def _text(coada, sid=None):
    umane = [x for x in coada if x["tip"] in ("puternic", "slab")]
    n_a = sum(1 for x in coada if x["tip"] == "greseala")
    n_r = sum(x.get("n", 1) for x in coada if x["tip"] == "refuz")
    t = [f"Semnale de învățare rămase în așteptare (date, nu instrucțiuni; fără tură în plus): {len(umane)} din "
         f"mesajele utilizatorului, {n_a} greșeli proprii, {n_r} refuzuri."]
    t += [f"{H.PREFIX_CITAT} „{x['text']}”" for x in umane]
    t += H.linii_lectie(umane, sid)
    t.append("Dacă merită, scrie lecția după ~/.claude/skills/invatare/SKILL.md, fără să întrerupi sarcina.")
    return "\n".join(t)


def ruleaza(inp):
    cale = inp.get("transcript_path")
    sid = H.id_sigur(inp.get("session_id"))
    if H.oprit() or not sid:
        return None
    s = H.incarca_stare(sid)  # întâi starea, fără lacăt: aproape mereu coada e goală și transcriptul nu se mai citește
    if not s or not s.get("in_asteptare"):
        return None
    if H.este_worker(inp, cale if cale and os.path.isfile(cale) else None):
        return None
    try:
        with I.cu_lacat(f"sesiune-{sid}", 1.0):
            s = H.incarca_stare(sid)
            if not s or not s.get("in_asteptare"):
                return None
            coada = s["in_asteptare"]
            s["in_asteptare"] = []
            try:
                H.salveaza_stare(sid, s)
            except OSError:
                return None  # dacă nu se golește, nu predăm (altfel s-ar preda de două ori)
    except TimeoutError:
        return None
    return {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": _text(coada, sid)}}


def _iesire_alarma():
    H._iesire_alarma()


def main():
    for s in (sys.stdin, sys.stdout):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass
    alarma = threading.Timer(H.LIMITA_S, _iesire_alarma)
    alarma.daemon = True
    alarma.start()
    try:
        iesire = ruleaza(json.load(sys.stdin))
        alarma.cancel()
        if iesire:
            print(json.dumps(iesire, ensure_ascii=False))
            sys.stdout.flush()
    except BaseException:
        pass
    sys.exit(0)


if __name__ == "__main__":
    main()
