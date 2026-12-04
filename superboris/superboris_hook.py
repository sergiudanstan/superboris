#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Hook UserPromptSubmit: cuvântul magic „superboris”, scris de utilizator ca atare, activează metoda.

Activează cuvântul gol și cele șase aliasuri explicite de profil. Nu activează: o mențiune între ghilimele, backtick-uri sau paranteze, o cale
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
TIPAR = r"""(?<![A-Za-z0-9_/.~\-`'"„“”‘’«(\[\\{‹])superboris(?:-(?:claude|codex|agy)(?:-rex)?)?(?![A-Za-z0-9_\-`'"“”’»)\]}›]|[./\\][A-Za-z0-9_])"""
COD = r"```[\s\S]*?```|`[^`\n]*`"
BLOCURI = r"task-notification|agent-message|cross-session-message|system-reminder|pasted_content|local-command-[a-z-]+|command-[a-z-]+"
# opțiunile se citesc doar din forme explicite; un flag mai lung (--auto-refresh) sau „fără oprire” din
# descrierea unei mașini nu sunt opțiuni
# „auto” și „--auto” nu mai sar aprobarea: erau prea ușor de scris pe un arbore de client.
FARA_APROBARE = r"--fara-aprobare(?![\w-])|\bfara aprobare\b|\b(no|without)(?: my)? approval\b"
# 0.7.4: aprobarea o dă Claude după ce citește planul (delegată de utilizator pe 02.12.2026); utilizatorul o ia înapoi așa
APROBARE_MANUALA = r"\bcu aprobarea mea\b|--aprobare-manuala(?![\w-])|\bwith my approval\b"
FARA_ANALIZA = r"--fara-analiza(?![\w-])|\bfara analiza\b|\b(no|without|skip) analysis\b"
CU_ANALIZA = r"--analiza(?![\w-])|\bcu analiza\b|\bwith analysis\b"
# modul rapid (0.6.4; formele din 0.7.0): doar „superboris rapid”, --rapid, „în/pe mod(ul) rapid”; „fă rapid un script”,
# „fast mode” și „un mod rapid de…” sunt text de sarcină. O formă negată („nu în mod rapid”) sau adverbială („sortează în
# mod rapid”) se potrivește: modelul verifică expresia, ca la celelalte opțiuni
RAPID = r"\bsuperboris rapid\b|--rapid(?![\w-])|\b(?:in|pe) mod(?:ul)? rapid\b"
# 0.7.0: fără mod cerut, traseul se alege automat (`graf.py traseu`); „complet” obișnuit („un raport complet”) nu e opțiune
# „full mode” și „modul complet” fără prepoziție sunt prea des text de sarcină („adaugă un full mode”): nu se citesc
COMPLET = r"\bsuperboris complet\b|--complet(?![\w-])|\b(?:in|pe) mod(?:ul)? complet\b"


# deschiderile posibile, găsite într-o singură trecere; fără \b: candidații cu granită se aleg per nume,
# ca backtracking-ul backreferinței \1 din expresia veche (numele familiei command-… poate reveni la forma
# mai scurtă tăiată la cratimă)
_DESCHIDERE = re.compile(rf"<({BLOCURI})", re.I)
_FAMILIE_LOCAL = re.compile(r"local-command-", re.I)
_FAMILIE_COMANDA = re.compile(r"command-", re.I)
_INCHIDERE_CACHE = {}
_CROSS = re.compile(r"<cross-session-message\s", re.I)
_FROM = re.compile(r"\bfrom=", re.I)


def _inchidere(nume):
    """Expresia `</(nume)\b[^>]*>` (re.I) pentru un nume de tag, compilată o dată per nume."""
    r = _INCHIDERE_CACHE.get(nume)
    if r is None:
        r = _INCHIDERE_CACHE[nume] = re.compile(rf"</({re.escape(nume)})\b[^>]*>", re.I)
    return r


_BACKREF_CACHE = {}


def _ca_backreferinta(nume, text):
    """True dacă `text` s-ar potrivi cu `\1`, backreferința grupului care a prins `nume` (re.I).

    Plierea backreferinței nu e cea a literalilor din re.I („ſ” se potrivește literal cu „S”,
    dar `\1` nu-l acceptă), deci verificarea se face tot cu re, nu cu lower()/casefold().
    """
    cheie = (nume, text)
    r = _BACKREF_CACHE.get(cheie)
    if r is None:
        r = _BACKREF_CACHE[cheie] = re.compile(rf"({re.escape(nume)})\1", re.I)
    return r.fullmatch(nume + text) is not None


def _granita(a, b):
    """Același \b ca în re: granită de cuvânt între a și b (b=None la capătul textului)."""
    return (a.isalnum() or a == "_") != (b is not None and (b.isalnum() or b == "_"))


def _scoate_blocuri(p):
    """Echivalentul liniar al lui re.sub(rf"<({BLOCURI})\\b[^>]*>.*?</\\1\\b[^>]*>", " ", p, re.S | re.I).

    Închiderea unui nume se caută o singură dată per nume, memoizată, de la poziția curentă înainte:
    vechiul re.sub relua căutarea `.*?` de la fiecare deschidere rămasă neînchisă și parcurgea textul
    pătratic. Majusculele rămân pe seama lui re.I (textul nu se pliază cu lower()/casefold()); `[^>]*`
    trece peste linii noi și peste alte taguri, până la prima `>`.
    """
    blocuri, memo, scurte, scanat, gt = [], {}, {}, 0, -1
    for m in _DESCHIDERE.finditer(p):
        if m.start() < scanat:
            continue  # deschidere înghițită de un bloc deja scos
        nume, q = m[1], m.end()  # q = imediat după nume
        # candidații, în ordinea de backtracking a lui \1: numele întreg (dacă \b se potrivește după el),
        # apoi, la familii, formele mai scurte tăiate la cratimă, de la lung la scurt
        candidati = []
        if _granita(nume[-1], p[q] if q < len(p) else None):
            candidati.append(nume)
        f = _FAMILIE_LOCAL.match(nume) or _FAMILIE_COMANDA.match(nume)
        if f:
            scurt = scurte.get(nume)
            if scurt is None:
                scurt = scurte[nume] = [nume[:i] for i in range(len(nume) - 1, f.end(), -1)
                                        if _granita(nume[i - 1], nume[i])]
            candidati += scurt
        if not candidati:
            continue  # \b nu se potrivește nici pe numele întreg, nici pe cele scurtate
        if gt < q:  # [^>]*>: până la prima > după nume; aceeași > servește toate deschiderile dinaintea ei
            gt = p.find(">", q)
            if gt < 0:
                break  # nicio > mai departe: nicio deschidere rămasă nu se mai poate închide
        dupa = gt + 1
        for n in candidati:
            stare = memo.get(n)
            if stare is None:
                stare = memo[n] = [None, None, False]  # [start, end, epuizat]
            if stare[0] is None or stare[0] < dupa:
                if stare[2]:  # s-a căutat până la capăt: numele n-are închidere
                    continue
                inch, poz = None, dupa
                while True:
                    m2 = _inchidere(n).search(p, poz)
                    if m2 is None:
                        break
                    if m2[1] == n or _ca_backreferinta(n, m2[1]):
                        inch = m2
                        break
                    poz = m2.start() + 1  # același literal, altă pliere (ſ/S): caută mai departe
                if inch is None:
                    stare[2] = True
                    continue
                stare[0], stare[1] = inch.start(), inch.end()
            blocuri.append((m.start(), stare[1]))
            scanat = stare[1]
            break
    if not blocuri:
        return p
    bucati, ultim = [], 0
    for s, e in blocuri:
        bucati.append(p[ultim:s])
        bucati.append(" ")  # blocul scos, ca în re.sub-ul vechi
        ultim = e
    bucati.append(p[ultim:])
    return "".join(bucati)


def curata(p):
    """Textul scris de utilizator: fără blocurile generate de sistem; codul e înlocuit cu spații."""
    # eticheta de închidere poate purta și ea atribute: textul lipit vine ca <pasted_content id="x">…</pasted_content id="x">
    p = _scoate_blocuri(p)
    # bloc rămas neînchis: tot ce urmează
    p = re.sub(r"<(task-notification|agent-message)\b.*", " ", p, flags=re.S | re.I)
    p = re.sub(COD, lambda m: " " * len(m[0]), p)
    # cross-session-message neînchis, doar cu from= și doar în afara codului (eticheta goală sau citată între backtick-uri,
    # pomenită de un om, nu taie nimic; proza fără backtick-uri cu forma completă rămâne tratată ca mesaj între sesiuni)
    # liniar: from= se caută doar până la prima > după fiecare deschidere; deschiderile dinaintea aceleiași > au o
    # porțiune inclusă în cea deja căutată, deci se sar (re.sub-ul vechi relua [^>]* de la fiecare: pătratic)
    poz = 0
    while True:
        m = _CROSS.search(p, poz)
        if m is None:
            return p
        gt = p.find(">", m.end())
        sfarsit = gt if gt >= 0 else len(p)
        if _FROM.search(p, m.end(), sfarsit):
            return p[:m.start()] + " "
        if gt < 0:
            return p
        poz = gt


def fara_diacritice(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn").lower()


def citeste(p):
    """None dacă mesajul nu activează metoda; altfel opțiunile citite din el, cu expresia care le-a dat."""
    if not re.search("superboris", p, re.I) or "[SYSTEM NOTIFICATION - NOT USER INPUT]" in p:
        return None
    c = curata(p)
    triggers = list(re.finditer(TIPAR, c, re.I))
    if not triggers:
        return None
    profiles = sorted({m[0].lower() for m in triggers if m[0].lower() != "superboris"})
    f = fara_diacritice(c)
    auto, manual = re.search(FARA_APROBARE, f, re.I), re.search(APROBARE_MANUALA, f, re.I)
    nu, da = re.search(FARA_ANALIZA, f, re.I), re.search(CU_ANALIZA, f, re.I)
    rapid, complet = re.search(RAPID, f, re.I), re.search(COMPLET, f, re.I)
    # cerute amândouă („fără aprobare, cu aprobarea mea”): câștigă oprirea pentru om, iar expresia le arată pe amândouă
    return {**({"profil": profiles[0]} if len(profiles) == 1 else {}),
            **({"conflict_profil": profiles} if len(profiles) > 1 else {}),
            "aprobare": not auto or bool(manual),
            "din_aprobare": "; ".join(x[0].strip() for x in (auto, manual) if x) if auto else None,
            "aprobator": "utilizator" if manual else "claude", "din_aprobator": manual[0].strip() if manual else None,
            "analiza": "nu" if nu else "da" if da else "auto", "din_analiza": (nu or da)[0].strip() if nu or da else None,
            "mod": "rapid" if rapid else "complet" if complet else "auto",
            # ambele cerute: rămâne rapid, dar expresia le arată pe amândouă, ca modelul să vadă conflictul
            "din_mod": "; ".join(x[0].strip() for x in (rapid, complet) if x) or None}


def context(o, in_herdr=None):
    """`in_herdr`: sesiunea rulează într-un panou herdr (implicit din HERDR_ENV=1); doar atunci se cere skill-ul `herdr`."""
    if in_herdr is None:
        in_herdr = os.environ.get("HERDR_ENV") == "1"
    if o.get("conflict_profil"):
        return ("SUPERBORIS: utilizatorul a numit mai multe profiluri incompatibile: "
                + ", ".join(o["conflict_profil"]) + ". Cere alegerea unui singur profil; nu porni nimic.")
    if profil := o.get("profil"):
        rex = profil.endswith("-rex")
        flags = " --fara-aprobare" if not o["aprobare"] else ""
        return (f"SUPERBORIS: profil explicit {profil}. Dacă mesajul cere execuție, pornește "
                f"`uv run --script ~/.claude/skills/graf/scripts/graf.py {profil} <sarcină>{flags}`, "
                "cu sarcina fără alias ca un singur argument. Nu folosi traseul direct sau subagenții "
                "dispecerului: plannerul și fiecare rol trebuie să folosească profilul ales. "
                f"Pentru un graf pregătit scrie `rulare.profil: {profil}` înainte de analiza, run ori resume. "
                + ("Folosește exclusiv Rex, fără comenzi, taburi sau fallback Herdr. " if rex else
                   "Încarcă skill-ul herdr înainte de pornire. Nu folosi Rex. ")
                + "Păstrează aprobările cerute de utilizator și raportează erorile fără să schimbi profilul. "
                  "Dacă mesajul doar discută metoda, nu porni nimic.")
    if not o["aprobare"]:
        aprobare = f"nu (din „{o['din_aprobare']}”)"
    elif o.get("aprobator") == "utilizator":
        aprobare = f"da, o dă utilizatorul (din „{o.get('din_aprobator')}”)"
    else:
        aprobare = ("da, o dă Claude după ce citește planul, fără să întrebe utilizatorul (delegat pe 02.12.2026; "
                    "„cu aprobarea mea” o lasă utilizatorului); în `graf.yaml` scrie `rulare.aprobator: claude`")
    analiza = {"auto": "proporțională (decizi tu după mărimea sarcinii)", "da": f"da (din „{o['din_analiza']}”)",
               "nu": f"nu (din „{o['din_analiza']}”)"}[o["analiza"]]
    return ("SUPERBORIS ACTIVAT: utilizatorul a scris cuvântul magic. Opțiuni citite din mesaj: "
            f"oprire pentru aprobare = {aprobare}; analiză inițială = {analiza}"
            + {"rapid": f"; mod = rapid (din „{o.get('din_mod')}”: secțiunea „Modul rapid” din skill)",
               "complet": f"; mod = complet (din „{o.get('din_mod')}”)"}.get(
                o.get("mod"), "; traseu = automat (`graf.py traseu`, secțiunea „Alegerea traseului” din skill)")
            + ". "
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
