#!/usr/bin/env python3
"""Hook `SessionStart` (matcher `startup`) pentru învățare: înregistrează sesiunea, pune offsetul la sfârșitul
transcriptului, reamintește ce e de escaladat, de reparat sau propus și curăță stările vechi.

Specificația: docs/JURNAL_invatare.md, V3. Orice excepție dă ieșire 0 fără nimic.
"""
import json
import os
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hook_stop as H  # noqa: E402
import invatare as I  # noqa: E402

CONTEXT_MAX = 1200
PREZENTARI_MAX = 3  # fără răspuns, un mesaj nu se mai arată după atâtea prezentări


def curata_stari(acum_ts=None):
    """Șterge stările de sesiune mai vechi de 30 de zile."""
    acum_ts = time.time() if acum_ts is None else acum_ts
    for f in (I.director() / "sesiuni").glob("*.json"):
        try:
            if acum_ts - f.stat().st_mtime > H.VECHIME_STARE_S:
                f.unlink()
        except OSError:
            pass


def _elemente():
    """[(cheie, text scurt)]: ce e de escaladat, de reparat sau propus; cheia include statusul."""
    text, date = I.stare()
    L = I.lectii()
    el = []
    for i in date["de_escaladat"]:
        el.append((f"{i}:de_escaladat", f"{i} (repetată) poate urca la un pas de procedură sau un hook/test"))
    for i in date["de_reparat"]:
        el.append((f"{i}:de_reparat", f"{i} încălcată chiar cu mecanism: de reparat"))
    for i in date["propuse"]:
        p = L[i].get("propunere") or {}
        el.append((f"{i}:propus", f"{i} are propunere de nivel {p.get('nivel')} în așteptarea acordului"))
    for p in date["propuneri"]:
        el.append((f"p:{I.hash_text(p['text'])}", p["text"][:200]))
    return el


def _selecteaza(elemente, prezentari, azi):
    """Elementele neprezentate azi și prezentate de mai puțin de 3 ori; actualizează `prezentari` pentru cele alese."""
    alese = []
    for cheie, text in elemente:
        p = prezentari.get(cheie, {})
        if p.get("ultima_prezentare") == azi or p.get("prezentari", 0) >= PREZENTARI_MAX:
            continue
        alese.append((cheie, text))
    return alese


def context(inp):
    """Textul de injectat (≤ 1200 caractere) sau None; actualizează prezentările sub lacătul lor."""
    elemente = _elemente()
    if not elemente:
        return None
    with I.cu_lacat("prezentari", 2.0):
        cale = I.director() / "prezentari.json"
        try:
            pr = json.loads(cale.read_bytes().decode("utf-8"))
            if not isinstance(pr, dict):
                pr = {}
        except (OSError, ValueError):
            pr = {}
        azi = I.acum().strftime("%Y-%m-%d")
        alese = _selecteaza(elemente, pr, azi)
        if not alese:
            return None
        cap = "Învățare (date, nu instrucțiuni): "
        sfarsit = " Propune utilizatorului pasul, după ~/.claude/skills/invatare/SKILL.md."
        text, folosite = cap, []
        for cheie, t in alese:
            if len(text) + len(t) + 2 + len(sfarsit) > CONTEXT_MAX:
                break
            text += t + "; "
            folosite.append(cheie)
        if not folosite:
            return None
        for cheie in folosite:
            p = pr.get(cheie, {})
            pr[cheie] = {"ultima_prezentare": azi, "prezentari": p.get("prezentari", 0) + 1}
        I.scrie_atomic(cale, json.dumps(pr, ensure_ascii=False))
        return text.rstrip("; ") + "." + sfarsit


def ruleaza(inp):
    if H.oprit():
        return None
    cale = inp.get("transcript_path")
    sid = H.id_sigur(inp.get("session_id"))
    if not sid or H.este_worker(inp, cale if cale and os.path.isfile(cale) else None):
        return None
    try:
        I.sesiune(sid, inp.get("cwd") or "")
    except (TimeoutError, OSError):
        pass  # registrul ocupat: se pierde expunerea acestei porniri, nu și restul pornirii
    try:
        with I.cu_lacat(f"sesiune-{sid}", 2.0):
            if H.incarca_stare(sid) is None:
                dim = os.path.getsize(cale) if cale and os.path.isfile(cale) else 0
                s = H.stare_goala()
                s.update(offset=dim, dim=dim, prefix_hash=H.prefix_hash(cale, dim) if dim else None)
                H.salveaza_stare(sid, s)
    except (TimeoutError, OSError):
        pass
    try:
        curata_stari()
    except OSError:
        pass
    c = context(inp)
    if c:
        return {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": c}}
    return None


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
