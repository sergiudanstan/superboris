#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Hook UserPromptSubmit: cuvântul magic „superboris”, scris de utilizator ca atare, activează metoda.

Activează doar cuvântul gol. Nu activează: o mențiune între ghilimele, backtick-uri sau paranteze, o cale
(/…/superboris_demo), o formă cu sufix (superboris-ul, superboris.py), un bloc de cod sau un text generat
de sistem (notificări de sarcini în fundal, rapoartele subagenților, memento-uri, conținut lipit). Aceeași regulă colorează cuvântul
în câmpul de scriere (hooks/register.ts): ce e colorat activează, ce nu e colorat nu activează.
"""
import json
import os
import re
import sys
import unicodedata

# același tipar ca în hooks/register.ts (tests/test_hook.py le compară pe aceleași mesaje)
TIPAR = r"""(?<![A-Za-z0-9_/.~\-`'"„“”‘’«(\[])superboris(?![A-Za-z0-9_\-`'"“”’»)\]]|[./\\][A-Za-z0-9_])"""
COD = r"```[\s\S]*?```|`[^`\n]*`"
BLOCURI = r"task-notification|agent-message|cross-session-message|system-reminder|pasted_content|local-command-[a-z-]+|command-[a-z-]+"
# opțiunile se citesc doar din forme explicite; un flag mai lung (--auto-refresh) sau „fără oprire” din
# descrierea unei mașini nu sunt opțiuni
FARA_APROBARE = (TIPAR + r"[\s,:;–—-]{0,3}auto(?![\w-])|--auto(?![\w-])|--fara-aprobare(?![\w-])|\bfara aprobare\b"
                 r"|\b(no|without) approval\b")
FARA_ANALIZA = r"--fara-analiza(?![\w-])|\bfara analiza\b|\b(no|without|skip) analysis\b"
CU_ANALIZA = r"--analiza(?![\w-])|\bcu analiza\b|\bwith analysis\b"


def curata(p):
    """Textul scris de utilizator: fără blocurile generate de sistem; codul e înlocuit cu spații."""
    # eticheta de închidere poate purta și ea atribute: textul lipit vine ca <pasted_content id="x">…</pasted_content id="x">
    p = re.sub(rf"<({BLOCURI})\b[^>]*>.*?</\1\b[^>]*>", " ", p, flags=re.S | re.I)
    # bloc rămas neînchis: tot ce urmează
    p = re.sub(r"<(task-notification|agent-message)\b.*", " ", p, flags=re.S | re.I)
    p = re.sub(COD, lambda m: " " * len(m[0]), p)
    # cross-session-message neînchis, doar cu from= și doar în afara codului (eticheta goală sau citată între backtick-uri,
    # pomenită de un om, nu taie nimic; proza fără backtick-uri cu forma completă rămâne tratată ca mesaj între sesiuni)
    return re.sub(r"<cross-session-message\s[^>]*\bfrom=.*", " ", p, flags=re.S | re.I)


def fara_diacritice(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn").lower()


def citeste(p):
    """None dacă mesajul nu activează metoda; altfel opțiunile citite din el, cu expresia care le-a dat."""
    if "[SYSTEM NOTIFICATION - NOT USER INPUT]" in p:
        return None
    c = curata(p)
    if not re.search(TIPAR, c, re.I):
        return None
    f = fara_diacritice(c)
    auto = re.search(FARA_APROBARE, f, re.I)
    nu, da = re.search(FARA_ANALIZA, f, re.I), re.search(CU_ANALIZA, f, re.I)
    return {"aprobare": not auto, "din_aprobare": auto[0].strip() if auto else None,
            "analiza": "nu" if nu else "da" if da else "auto", "din_analiza": (nu or da)[0].strip() if nu or da else None}


def context(o, in_herdr=None):
    """`in_herdr`: sesiunea rulează într-un panou herdr (implicit din HERDR_ENV=1); doar atunci se cere skill-ul `herdr`."""
    if in_herdr is None:
        in_herdr = os.environ.get("HERDR_ENV") == "1"
    aprobare = "da" if o["aprobare"] else f"nu (din „{o['din_aprobare']}”)"
    analiza = {"auto": "proporțională (decizi tu după mărimea sarcinii)", "da": f"da (din „{o['din_analiza']}”)",
               "nu": f"nu (din „{o['din_analiza']}”)"}[o["analiza"]]
    return ("SUPERBORIS ACTIVAT: utilizatorul a scris cuvântul magic. Opțiuni citite din mesaj: "
            f"oprire pentru aprobare = {aprobare}; analiză inițială = {analiza}. "
            "Dacă mesajul cere o sarcină de executat, verifică întâi că expresia din care a fost citită o opțiune "
            "chiar asta voia să spună; apoi invocă skill-ul `superboris` (Skill tool) și urmează-l pas cu pas, cu "
            "aceste opțiuni" + (", iar înainte de orice comandă herdr din rulare încarcă și skill-ul `herdr` (Skill "
                                "tool): sesiunea rulează în herdr (HERDR_ENV=1)" if in_herdr else "") +
            ". Dacă mesajul doar discută sau configurează metoda, nu porni nimic și răspunde normal.")


def main():
    # Claude Code trimite și citește UTF-8; pe Windows Python ar folosi cp1252: „fără analiză” n-ar mai fi
    # recunoscut, iar „ț” din răspuns ar da UnicodeEncodeError (hook-ul ar cădea fără să activeze nimic)
    for s in (sys.stdin, sys.stdout):
        s.reconfigure(encoding="utf-8")
    try:
        p = json.load(sys.stdin).get("prompt", "")
    except Exception:
        return
    o = citeste(p) if isinstance(p, str) else None
    if o:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": context(o)}},
                         ensure_ascii=False))


if __name__ == "__main__":
    main()
