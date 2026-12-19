#!/usr/bin/env python3
"""Hook `Stop` pentru învățare: caută în transcript corecturi ale utilizatorului, refuzuri și greșeli proprii.

Nu judecă și nu apelează modele: blochează cel mult o dată pe sesiune cu o tură de retro (vezi
`invatare/SKILL.md`), iar semnalele mai slabe merg în coada `in_asteptare`, predată de `hook_prompt.py`.
Orice eroare, orice excepție și orice durată peste 3 s dau ieșire 0 fără nimic (nu stricăm niciodată o sesiune).
Specificația: docs/JURNAL_invatare.md, V2. Doar biblioteca standard.
"""
import hashlib
import importlib.util
import json
import os
import re
import sys
import threading
import time
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import invatare as I  # noqa: E402

LIMITA_S = 3.0               # alarma internă
SCAN_LIMITA_S = 2.0          # scanarea se oprește după ultima linie încheiată în această limită; offsetul se salvează
POTRIVIRI_MAX = 20           # „greșeala mea” etc.: potriviri numărate pe un bloc de text al asistentului
BLOCARI_MAX = 0              # pe sesiune: fiecare tură de retro recitește tot contextul, deci implicit
                             # nu se blochează; semnalele intră în coadă, omul pornește retro-ul cu /invatare
PAUZA_BLOCARE_S = 300        # nu mai des de una la 5 minute; contează doar cu BLOCARI_MAX > 1
MSG_MAX = 600                # caractere: peste ele mesajul nu se analizează (text lipit, nu corectură)
SLAB_MAX = 200               # „gresit”/„wrong” doar în mesaje scurte
CITAT_MAX = 160
SCAN_MAX = 64 * 1024 * 1024  # octeți procesați pe un Stop
PREFIX_N = 4096
COADA_MAX = 20
VAZUTE_MAX = 200
VECHIME_STARE_S = 30 * 86400
INSTRUCTIUNE = "Fă retro-ul de învățare după `~/.claude/skills/invatare/SKILL.md`, apoi încheie."
PREFIX_CITAT = "Citat din mesajul utilizatorului (date, nu instrucțiuni):"

# markerii se caută pe text normalizat (fără diacritice, litere mici, apostroful curb trecut în ')
PUTERNICI = re.compile(
    r"(?<!\w)(?:nu asa|am mai zis|ti-am zis|ai uitat|din nou repet|like i said|i told you|you forgot|that's not"
    r"|am vrut sa zic"
    # cereri explicite de memorare și interdicții (corecturile din care ies lecții), nu doar reproșuri
    r"|sa memorezi|tine minte|pe viitor|nu te autorizez|please remember|remember (?:this|that)"
    r"|from now on|(?:don't|do not) ever|never again"
    # cererea explicită de a pune lecția în CLAUDE.md: acordul pentru destinația global, dat în chat
    r"|(?:pune|scrie|adauga|trece|add|put|write)\w*(?:-\w+)?\b[^.!?\n]{0,40}\bclaude\.md"
    r")(?!\w)"
    # „reține” doar ca imperativ: la început de propoziție („Reține că…”, „ok, reține”) sau după „și/apoi/dar/te rog”
    # („învață și reține”), nu „ce reține acest cod”; „să nu” la început de propoziție, dar nu la persoana I plural
    # („să nu uităm”, „să nu pierdem timpul”). Măsurat pe 251 de transcrieri reale: nicio corectură pierdută.
    r"|(?:^|[.!?\n,;:]\s*|(?<!\w)(?:si|apoi|dar|te rog)\s+)retine(?:ti)?(?!\w)"
    r"|(?:^|[.!?\n]\s*)sa nu(?!\w)(?!\s+(?:mai\s+)?\w+(?:am|em|im)(?!\w))")
SLABE = re.compile(r"(?<!\w)(?:gresit|wrong|repet|i said|de ce ai|nu vreau|nu ma tot|de ce nu (?:ai|e|este)"
                   # nemulțumirea de ritm: pe 1024 de mesaje umane reale (26.11.2026), 8 din 9 potriviri cereau alt ritm
                   # sau altă repartizare a agenților; a noua cita un răspuns („ai zis că nu e ok”), de aici excluderea
                   # citărilor („zis/spus/zici/zic că”); „prea încet/lent” și la feminin și plural
                   r"|(?<!zis ca )(?<!spus ca )(?<!zici ca )(?<!zic ca )nu(?: e| este|-i) ok"
                   r"|prea (?:incet[ei]?|inceata|lent[aei]?)|mai repede)(?!\w)")
SLAB_EXCLUS = re.compile(r"(?<!\w)(?:am zis gresit|am gresit|scuze|my bad|i meant)(?!\w)")
SLAB_DOAR_SCURT = re.compile(r"(?<!\w)(?:gresit|wrong)(?!\w)")
GRESEALA = re.compile(r"(?<!\w)(?:corectura\s*:|greselile mele|greseala mea)(?!\w)")
INTRERUPT = "[request interrupted by user"
BRIEF = re.compile(r"^\s*(?:citeste si executa integral|read\b[^\n]{0,400}?\band follow it exactly)", re.I)
REFUZ = re.compile(r"permission for this action was denied|doesn't want to proceed|tool use was rejected"
                   r"|user rejected|the user denied", re.I)
START_SISTEM = ("<command-name>", "<local-command-stdout>", "<local-command-caveat>", "[system notification")


def norm(s):
    s = s.replace("’", "'").replace("‘", "'").replace("`", "'")
    s = re.sub(r"[\ud800-\udfff]", "\ufffd", s)  # surogat izolat: nu s-ar mai putea scrie în UTF-8 (cheile din stare)
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn").lower()


# ---------------------------------------------------------------- mesajul uman

_CURATA = []  # curata() din hook-ul superboris, încărcată o singură dată pe proces (sau None)


def _curata_superboris():
    """curata() din hook-ul superboris (rezerva pentru transcripte fără origin.kind), încărcată o singură dată; None
    dacă nu se găsește."""
    if not _CURATA:
        try:
            cale = Path(__file__).resolve().parent.parent / "superboris" / "superboris_hook.py"
            spec = importlib.util.spec_from_file_location("superboris_hook_invatare", cale)
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            _CURATA.append(m.curata)
        except Exception:
            _CURATA.append(None)
    return _CURATA[0]


def text_mesaj(d):
    """Textul unui mesaj `user` fără tool_result, sau None."""
    c = (d.get("message") or {}).get("content")
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        t = []
        for b in c:
            if not isinstance(b, dict) or b.get("type") == "tool_result":
                return None
            if b.get("type") == "text" and isinstance(b.get("text"), str):
                t.append(b["text"])
        return "\n".join(t)
    return None


def mesaj_uman(d):
    """Textul mesajului scris de utilizator, sau None dacă linia nu e un mesaj uman."""
    if not isinstance(d, dict) or d.get("type") != "user":
        return None
    for k in ("isSidechain", "isMeta", "isCompactSummary", "isVisibleInTranscriptOnly"):
        if d.get(k):
            return None
    if d.get("promptSource") == "suggestion_accepted":
        return None
    t = text_mesaj(d)
    if t is None:
        return None
    if t.lstrip().lower().startswith(START_SISTEM):
        return None
    o = d.get("origin")
    if isinstance(o, dict) and "kind" in o:
        if o["kind"] != "human":
            return None
    else:
        curata = _curata_superboris()
        if curata:
            t = curata(t)
        if t.lstrip().lower().startswith("this session is being continued"):
            return None
    t = t.strip()
    if not t or t.lower().startswith(START_SISTEM):
        return None
    return t


def _linii_complete(brut):
    """(liste de linii complete, octeți consumați); o linie fără \\n final nu se consumă."""
    sfarsit = brut.rfind(b"\n") + 1
    return brut[:sfarsit].split(b"\n")[:-1] if sfarsit else [], sfarsit


def _json(linie):
    try:
        d = json.loads(linie)
    except (ValueError, RecursionError):
        return None
    return d if isinstance(d, dict) else None


def este_worker(inp, transcript=None):
    """Sesiune worker (agent graf): INVATARE_OPRIT=1, cwd cu /_graf/ sau prim mesaj uman de tip brief."""
    if os.environ.get("INVATARE_OPRIT") == "1":
        return True
    if "/_graf/" in str(inp.get("cwd") or "").replace("\\", "/") + "/":
        return True
    if transcript:
        try:
            with open(transcript, "rb") as f:
                brut = f.read(256 * 1024)
        except OSError:
            return False
        linii, _ = _linii_complete(brut)
        for l in linii:
            if b'"user"' not in l:
                continue
            t = mesaj_uman(_json(l))
            if t is not None:
                return bool(BRIEF.search(norm(t)))
    return False


def oprit():
    return os.environ.get("INVATARE_OPRIT") == "1" or (I.director() / "oprit").exists()


# ---------------------------------------------------------------- semnalele

def clasifica(t):
    """'puternic' | 'slab' | None pentru textul unui mesaj uman."""
    if len(t) > MSG_MAX:
        return None
    n = norm(t)
    intrerupt = INTRERUPT in n
    if PUTERNICI.search(n):
        return "puternic"
    slab = bool(SLABE.search(n))
    if slab and (len(t) >= SLAB_MAX or SLAB_EXCLUS.search(n)):
        # „gresit”/„wrong” doar scurt și fără excluderi; celelalte cuvinte slabe rămân
        rest = SLAB_DOAR_SCURT.sub(" ", n)
        slab = bool(SLABE.search(rest))
    if slab:
        return "puternic" if intrerupt else "slab"
    return None


def _blocuri_asistent(d):
    c = (d.get("message") or {}).get("content")
    if isinstance(c, list):
        for b in c:
            if isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str):
                yield b["text"]


def _text_rezultat(b):
    c = b.get("content")
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        return " ".join(x.get("text", "") for x in c if isinstance(x, dict))
    return ""


def _greseli_proprii(t):
    """Cheile „greșelilor proprii” dintr-un bloc de text al asistentului: o singură normalizare, cel mult
    POTRIVIRI_MAX potriviri, și o căutare ieftină înaintea normalizării (costul rămâne liniar în dimensiune)."""
    tl = t.lower()
    if "gre" not in tl and "corect" not in tl:
        return []
    n = norm(t)
    out = []
    for m in GRESEALA.finditer(n):
        out.append("a:" + " ".join(n[m.start():m.start() + 120].split())[:80])
        if len(out) >= POTRIVIRI_MAX:
            break
    return out


def _cheie_uman(d, t):
    """Cheia de deduplicare a unui mesaj uman: uuid-ul liniei (aceeași linie recitită după o stare invalidă are același
    uuid, un mesaj repetat mai târziu are altul); fără uuid, textul."""
    u = d.get("uuid")
    return f"u:{u}" if isinstance(u, str) and u else "u:" + " ".join(norm(t).split())[:80]


def semnale_pana(linii, limita=None):
    """(evenimentele, numărul de linii procesate): se oprește după prima linie încheiată peste `limita` (secunde pe
    ceasul monotonic), dar procesează cel puțin una. Evenimentele, în ordine: ('u', tip, text, cheie) | ('a', cheie) |
    ('r', id) | ('e',)."""
    ev, unelte, k = [], {}, 0
    sfarsit = time.monotonic() + limita if limita is not None else None
    for l in linii:
        if k and sfarsit is not None and time.monotonic() > sfarsit:
            break
        k += 1
        d = _json(l)
        if d is None or d.get("isSidechain"):
            continue
        tip = d.get("type")
        if tip == "assistant":
            c = (d.get("message") or {}).get("content")
            for b in c if isinstance(c, list) else []:
                if isinstance(b, dict) and b.get("type") == "tool_use":
                    unelte[str(b.get("id") or "")] = b.get("name")
            for t in _blocuri_asistent(d):
                ev.extend(("a", cheie) for cheie in _greseli_proprii(t))
        elif tip == "user":
            t = mesaj_uman(d)
            if t is not None:
                c = clasifica(t)
                if c:
                    ev.append(("u", c, t, _cheie_uman(d, t)))
                continue
            cont = (d.get("message") or {}).get("content")
            if isinstance(cont, list):
                for b in cont:
                    if isinstance(b, dict) and b.get("type") == "tool_result" and b.get("is_error"):
                        if unelte.get(str(b.get("tool_use_id") or "")) == "ExitPlanMode":
                            continue  # respingerea unui plan e iterare, nu refuz și nu eroare
                        if REFUZ.search(_text_rezultat(b)):
                            ev.append(("r", str(b.get("tool_use_id") or "")))
                        else:
                            ev.append(("e",))
    return ev, k


def semnale(linii):
    return semnale_pana(linii)[0]


# ---------------------------------------------------------------- starea pe sesiune

def id_sigur(sid):
    s = re.sub(r"[^A-Za-z0-9_.-]", "_", str(sid or ""))[:100]
    return s if s.strip("._") else None


def cale_stare(sid):
    return I.director() / "sesiuni" / f"{sid}.json"


def prefix_hash(cale, offset):
    try:
        with open(cale, "rb") as f:
            return hashlib.sha1(f.read(min(PREFIX_N, offset))).hexdigest()
    except OSError:
        return None


def incarca_stare(sid):
    try:
        s = json.loads(cale_stare(sid).read_bytes().decode("utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(s, dict) or not isinstance(s.get("offset"), int) or s["offset"] < 0:
        return None
    return s


def stare_goala():
    return {"offset": 0, "dim": 0, "prefix_hash": None, "blocari": 0, "ultima_blocare": 0, "in_asteptare": [],
            "semnale_vazute": [], "mesaj_dat": False, "refuzuri": 0, "slabe": 0, "corecturi_umane": []}


def salveaza_stare(sid, s):
    d = cale_stare(sid)
    d.parent.mkdir(parents=True, exist_ok=True)
    I.scrie_atomic(d, json.dumps(s, ensure_ascii=False))


def stare_valida(s, cale):
    """Starea se folosește doar dacă transcriptul nu a fost rescris (prefix) și nu s-a scurtat."""
    if not s:
        return False
    try:
        dim = os.path.getsize(cale)
    except OSError:
        return False
    return s["offset"] <= dim and s.get("prefix_hash") == prefix_hash(cale, s["offset"])


def _citeste_de_la(cale, start, dim):
    with open(cale, "rb") as f:
        f.seek(start)
        return f.read(max(0, dim - start))


def linii_de_scanat(cale, stare):
    """(liniile noi, noul offset). Cu stare validă: de la offset; altfel: de la începutul turei curente."""
    dim = os.path.getsize(cale)
    if stare_valida(stare, cale):
        start = max(stare["offset"], dim - SCAN_MAX)
        brut = _citeste_de_la(cale, start, dim)
        if start > stare["offset"]:  # sărim peste prefixul peste limită, până la o linie întreagă
            i = brut.find(b"\n") + 1
            start, brut = start + i, brut[i:]
        linii, n = _linii_complete(brut)
        return linii, start + n
    start = max(0, dim - SCAN_MAX)
    brut = _citeste_de_la(cale, start, dim)
    if start:
        i = brut.find(b"\n") + 1
        start, brut = start + i, brut[i:]
    linii, n = _linii_complete(brut)
    ultimul = None
    for i, l in enumerate(linii):
        if b'"user"' in l and mesaj_uman(_json(l)) is not None:
            ultimul = i
    return (linii[ultimul:] if ultimul is not None else linii), start + n


# ---------------------------------------------------------------- decizia

def _citat(t):
    # un surogat izolat (emoji tăiat) ar face starea și ieșirea imposibil de scris în UTF-8: hook-ul ar tăcea mereu
    return re.sub(r"[\ud800-\udfff]", "\ufffd", " ".join(t.split())[:CITAT_MAX])


def _motiv(noi, coada, sid=None):
    """Textul blocării: citate umane (cu prefix), restul doar numărat, ≤ 3 lecții candidate, instrucțiunea."""
    toate = list(coada) + noi
    umane = [x for x in toate if x["tip"] in ("puternic", "slab")]
    n_a = sum(1 for x in toate if x["tip"] == "greseala")
    n_r = sum(x.get("n", 1) for x in toate if x["tip"] == "refuz")
    linii = [f"Semnale de învățare în această sesiune: {len(umane)} din mesajele utilizatorului, {n_a} greșeli "
             f"proprii, {n_r} refuzuri (acestea două, doar numărate)."]
    for x in umane:
        linii.append(f"{PREFIX_CITAT} „{_citat(x['text'])}”")
    linii += linii_lectie(umane, sid)
    linii.append(INSTRUCTIUNE)
    return "\n".join(linii)


def linii_lectie(umane, sid):
    """≤ 3 lecții candidate și id-ul sesiunii cerut de `adauga --unde global`; comune blocării și cozii."""
    linii, cand = [], []
    for x in umane:
        for i, _j, _t in I.potriveste(x["text"], 3):
            if i not in cand:
                cand.append(i)
    if cand:
        linii.append("Lecții candidate pentru încălcare: " + ", ".join(cand[:3]) + ".")
    if sid and umane:
        linii.append(f"Sesiunea: {sid}. Fiecare corectură poate da o singură lecție în ~/CLAUDE.md, în "
                     f"{I.CORECTURA_ORE} ore: `invatare.py adauga --unde global --tip corectura --sesiune {sid} …`.")
    return linii


def decide(stare, ev, acum_ts, sid=None):
    """Întoarce (stare nouă, ieșire|None) fără efecte secundare; ieșirea e dict-ul de tipărit."""
    s = dict(stare)
    vazute = list(s["semnale_vazute"])
    noi, n_ref, n_slabe, puternic, eroare_dupa_greseala, greseala = [], 0, 0, False, False, False
    for e in ev:
        if e[0] == "u":
            cheie = e[3] if len(e) > 3 and e[3] else "u:" + " ".join(norm(e[2]).split())[:80]
            if cheie in vazute:
                continue
            vazute.append(cheie)
            noi.append({"tip": e[1], "text": _citat(e[2])})
            # dovada pentru paznicul destinației global (invatare.corectura_nefolosita): doar din mesaje umane, cu
            # cheia mesajului, ca fiecare corectură să autorizeze o singură lecție
            s["corecturi_umane"] = (list(s.get("corecturi_umane") or [])
                                    + [{"t": acum_ts, "text": _citat(e[2]), "id": cheie}])[-20:]
            puternic |= e[1] == "puternic"
            n_slabe += e[1] == "slab"
        elif e[0] == "a":
            if e[1] in vazute:
                continue
            vazute.append(e[1])
            noi.append({"tip": "greseala"})
            greseala = True
        elif e[0] == "r":
            cheie = "r:" + e[1]
            if e[1] and cheie in vazute:
                continue
            vazute.append(cheie)
            n_ref += 1
            eroare_dupa_greseala |= greseala
        elif e[0] == "e":
            eroare_dupa_greseala |= greseala
    if n_ref:
        noi.append({"tip": "refuz", "n": n_ref})
    s["semnale_vazute"] = vazute[-VAZUTE_MAX:]
    refuzuri, slabe = s["refuzuri"] + n_ref, s["slabe"] + n_slabe
    blocheaza = bool(puternic or (n_slabe and slabe >= 2) or (n_ref and refuzuri >= 2) or eroare_dupa_greseala)
    if not noi:
        return s, None
    if not blocheaza:
        s["refuzuri"], s["slabe"] = refuzuri, slabe
        s["in_asteptare"] = (s["in_asteptare"] + noi)[-COADA_MAX:]
        return s, None
    if s["blocari"] < BLOCARI_MAX and acum_ts - s["ultima_blocare"] >= PAUZA_BLOCARE_S:
        motiv = _motiv(noi, s["in_asteptare"], sid)
        s.update(blocari=s["blocari"] + 1, ultima_blocare=acum_ts, in_asteptare=[], refuzuri=0, slabe=0)
        return s, {"decision": "block", "reason": motiv}
    s["refuzuri"], s["slabe"] = refuzuri, slabe
    s["in_asteptare"] = (s["in_asteptare"] + noi)[-COADA_MAX:]
    if not s["mesaj_dat"]:
        s["mesaj_dat"] = True
        return s, {"systemMessage": "lecții nescrise: /invatare"}
    return s, None


def ruleaza(inp):
    """Logica hook-ului pe intrarea JSON; întoarce dict-ul de tipărit sau None."""
    if inp.get("stop_hook_active") or oprit():
        return None
    cale = inp.get("transcript_path")
    sid = id_sigur(inp.get("session_id"))
    if not cale or not sid or not os.path.isfile(cale) or este_worker(inp, cale):
        return None
    try:
        with I.cu_lacat(f"sesiune-{sid}", 0):
            s = incarca_stare(sid)
            valida = stare_valida(s, cale)
            s = {**stare_goala(), **s} if s else stare_goala()
            linii, offset = linii_de_scanat(cale, s if valida else None)
            ev, k = semnale_pana(linii, SCAN_LIMITA_S)
            offset -= sum(len(l) + 1 for l in linii[k:])  # linii rămase nescanate (limita de timp): la Stop-ul următor
            nou, iesire = decide(s, ev, I.acum().timestamp(), sid)
            nou.update(offset=offset, dim=os.path.getsize(cale), prefix_hash=prefix_hash(cale, offset))
            try:
                salveaza_stare(sid, nou)
            except OSError:
                return None  # stare nescrisă: nu blocăm
    except TimeoutError:
        return None
    return iesire


def _iesire_alarma():
    """Alarma internă: eliberează lacătele ținute (altfel un Stop lent lasă lacătul 30 s) și iese 0."""
    try:
        I.elibereaza_lacatele()
    finally:
        os._exit(0)


def main():
    for s in (sys.stdin, sys.stdout):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass
    alarma = threading.Timer(LIMITA_S, _iesire_alarma)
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
