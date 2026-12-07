#!/usr/bin/env python3
"""Învățare recursivă: registrul lecțiilor, potrivirea, destinațiile și măsurarea (doar biblioteca standard).

Folosit ca modul (`import invatare`) și ca CLI (`python3 invatare.py <comandă> …`, vezi `python3 invatare.py -h`).
Specificația: docs/JURNAL_invatare.md, secțiunile „Interfața” și V1.
"""
import argparse
import contextlib
import datetime
import hashlib
import json
import os
import random
import re
import sqlite3
import sys
import time
import unicodedata
from pathlib import Path

LACAT_PARASIT = 30.0      # secunde: un lacăt mai vechi se consideră părăsit
TEXT_MAX = 300            # caractere pe rândul unei lecții
J_CANDIDAT, COMUNE_MIN = 0.08, 2
J_REFUZ = 0.10            # sub el adauga nu refuză; la J >= 0,10 cere --nou
ACOPERIRE_MIN = 0.60      # al doilea criteriu: comune/min(|A|,|B|), pentru reformulările scurte ale unei lecții lungi
ACOPERIRE_CUVINTE = 3     # ...doar dacă cel mai scurt text are cel puțin atâtea rădăcini
INDEX_MAX = 150           # caractere pe un rând din MEMORY.md (strict sub)
MEMORIE_RANDURI, MEMORIE_OCTETI = 180, 20 * 1024
N_SESIUNI = 5             # sesiuni de expunere după escaladare, pentru efect
N_EXPUNERE = 10           # sesiuni de expunere pentru „eficientă”
RETRO_MIN, PRECIZIE_MIN = 5, 0.30
CORECTURA_ORE = 6         # o corectură văzută de hook autorizează o lecție în ~/CLAUDE.md atâtea ore
LECTII_MAX = 10           # rânduri în #lessons, peste ele doar informare
TIPURI = ("corectura", "greseala", "rulare", "fapt")
REZULTATE = ("lectie", "incalcare", "fals", "nimic")
SECTIUNE_INVATARE = "## Lecții despre învățare"

AVERTISMENTE = []         # umplută de adauga (memorie); CLI-ul o tipărește pe stderr


class Dublura(ValueError):
    """Textul seamănă (J >= 0,10) cu o lecție existentă; se repetă cu nou=True."""

    def __init__(self, id, jaccard, text):
        super().__init__(f"seamănă cu {id} (J={jaccard:.2f}): {text[:80]}")
        self.id, self.jaccard, self.text = id, jaccard, text


# ---------------------------------------------------------------- infrastructura

def director():
    d = os.environ.get("INVATARE_DIR")
    return Path(d).expanduser() if d else Path.home() / ".claude" / "invatare"


def acum():
    return datetime.datetime.now(datetime.timezone.utc)


def _t():
    return acum().strftime("%Y-%m-%dT%H:%M:%SZ")


def _data():
    return acum().strftime("%Y-%m-%d")


_LACATE_TINUTE = {}       # cale -> token: lacătele ținute acum de acest proces (alarma hook-ului le eliberează)
_TMP_TINUTE = set()       # fișierele .tmp ale scrierilor în curs


def _pid_viu(continut):
    """False doar dacă lacătul conține un pid (`pid:token`) de pe acest sistem care nu mai există; gol sau ilizibil
    înseamnă „viu” (între creare și scrierea pid-ului)."""
    if os.name != "posix":  # pe Windows os.kill(pid, 0) ar încheia procesul
        return True
    m = re.match(r"(\d+)(?::|$)", continut.strip())
    if not m or int(m.group(1)) <= 0:
        return True
    try:
        os.kill(int(m.group(1)), 0)
    except ProcessLookupError:
        return False
    except OSError:
        return True
    return True


def _sterge_lacat(cale, token):
    """Șterge lacătul doar dacă e încă al nostru (altul îl poate fi rupt și luat după 30 s)."""
    try:
        if Path(cale).read_text(encoding="utf-8", errors="replace") == token:
            Path(cale).unlink()
    except OSError:
        pass


def elibereaza_lacatele():
    """Șterge lacătele ținute de acest proces și fișierele .tmp rămase (apelată de alarma hook-urilor, înainte de
    `os._exit`, ca un Stop lent să nu lase un lacăt părăsit 30 s)."""
    for cale, token in list(_LACATE_TINUTE.items()):
        _sterge_lacat(cale, token)
    _LACATE_TINUTE.clear()
    for tmp in list(_TMP_TINUTE):
        try:
            os.unlink(tmp)
        except OSError:
            pass
    _TMP_TINUTE.clear()


@contextlib.contextmanager
def cu_lacat(nume, timeout=2.0):
    """Lacăt portabil: fișierul director()/<nume>.lacat creat cu O_CREAT|O_EXCL și cu conținutul `pid:token`;
    așteptare în buclă cu sleep; un lacăt mai vechi de 30 s sau al unui proces mort e părăsit și se rupe; la ieșire
    se șterge doar dacă tokenul e încă al nostru; la timeout, TimeoutError."""
    d = director()
    d.mkdir(parents=True, exist_ok=True)
    cale = d / f"{nume}.lacat"
    limita = time.monotonic() + timeout
    token = f"{os.getpid()}:{random.randrange(1 << 60):x}"
    while True:
        try:
            fd = os.open(str(cale), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            pass
        except PermissionError:  # Windows: fișier în curs de ștergere
            pass
        try:
            parasit = time.time() - cale.stat().st_mtime > LACAT_PARASIT
            if not parasit:
                parasit = not _pid_viu(cale.read_text(encoding="utf-8", errors="replace"))
            if parasit:
                try:
                    cale.unlink()
                except OSError:
                    pass
                continue
        except OSError:
            continue  # a dispărut între timp
        if time.monotonic() >= limita:
            raise TimeoutError(f"lacătul {nume} e ocupat")
        time.sleep(random.uniform(0.002, 0.012))
    _LACATE_TINUTE[str(cale)] = token
    try:
        os.write(fd, token.encode())
        os.close(fd)
        yield
    finally:
        _LACATE_TINUTE.pop(str(cale), None)
        _sterge_lacat(cale, token)


def scrie_atomic(cale, text):
    """tmp în același director, apoi os.replace (3 reîncercări la PermissionError, pentru Windows)."""
    cale = Path(cale)
    if cale.is_symlink():
        cale = cale.resolve()
    tmp = cale.with_name(f".{cale.name}.{os.getpid()}.{random.randrange(1 << 30)}.tmp")
    _TMP_TINUTE.add(str(tmp))
    try:
        with open(tmp, "wb") as f:
            f.write(text.encode("utf-8"))
            f.flush()
            os.fsync(f.fileno())
        if cale.exists():
            try:
                os.chmod(tmp, cale.stat().st_mode & 0o7777)
            except OSError:
                pass
        for incercare in range(3):
            try:
                os.replace(tmp, cale)
                return
            except PermissionError:
                if incercare == 2:
                    raise
                time.sleep(0.05)
    finally:
        _TMP_TINUTE.discard(str(tmp))
        try:
            tmp.unlink()
        except OSError:
            pass


def _citeste(cale):
    return Path(cale).read_bytes().decode("utf-8")


# ---------------------------------------------------------------- registrul

def _registru():
    return director() / "registru.jsonl"


def evenimente(strict=False):
    """Toate evenimentele din registru (liniile stricate se sar); listă goală dacă nu există."""
    try:
        brut = _registru().read_bytes().decode("utf-8", "replace")
    except FileNotFoundError:
        return []
    except OSError:
        if strict:
            raise
        return []
    ev = []
    for linie in brut.splitlines():
        try:
            o = json.loads(linie)
        except ValueError:
            continue
        if isinstance(o, dict):
            ev.append(o)
    return ev


def sesiune_curenta():
    """Id-ul sesiunii Claude Code din care rulează comanda: Claude Code îl pune în CLAUDE_CODE_SESSION_ID;
    INVATARE_SESIUNE îl înlocuiește (teste, rulări de mână)."""
    return os.environ.get("INVATARE_SESIUNE") or os.environ.get("CLAUDE_CODE_SESSION_ID") or ""


def scrie_eveniment(ev):
    """O linie JSON adăugată sub lacătul `registru`; adaugă `t` și `sesiune` dacă lipsesc."""
    ev = dict(ev)
    ev.setdefault("t", _t())
    ev.setdefault("sesiune", sesiune_curenta())
    linie = (json.dumps(ev, ensure_ascii=False) + "\n").encode("utf-8")
    with cu_lacat("registru"):
        cale = _registru()
        cale.parent.mkdir(parents=True, exist_ok=True)
        with open(cale, "ab") as f:
            if f.tell() > 0:
                with open(cale, "rb") as r:
                    r.seek(-1, os.SEEK_END)
                    if r.read(1) != b"\n":
                        linie = b"\n" + linie
            f.write(linie)
            f.flush()
            os.fsync(f.fileno())
    return ev


def _id_nou(ev):
    n = 0
    for e in ev:
        if e.get("ev") == "adauga":
            m = re.fullmatch(r"L(\d+)", str(e.get("id", "")))
            if m:
                n = max(n, int(m.group(1)))
    return f"L{n + 1}"


def lectii():
    """Plierea evenimentelor: {id: {id, text, unde, fisier, tip, nivel, incalcari, status, hash, sursa, t, mecanism,
    propunere, escaladari, dovezi, motiv_retragere, incalcari_nivel}}. status: activ | de_escaladat | de_reparat |
    propus | retras. `incalcari` = total; `incalcari_nivel` = de la ultima escaladare."""
    L = {}
    for e in evenimente():
        k, i = e.get("ev"), e.get("id")
        if k == "adauga" and i:
            L[i] = {"id": i, "text": e.get("text", ""), "unde": e.get("unde", ""), "fisier": e.get("fisier"),
                    "tip": e.get("tip", ""), "nivel": 1, "incalcari": 0, "incalcari_nivel": 0, "status": "activ",
                    "hash": e.get("hash") or hash_text(e.get("text", "")), "sursa": e.get("sursa", ""),
                    "t": e.get("t"), "mecanism": None, "propunere": None, "escaladari": [], "dovezi": [],
                    "motiv_retragere": None}
            continue
        l = L.get(i)
        if l is None:
            continue
        if k == "incalcare":
            l["incalcari"] += 1
            l["incalcari_nivel"] += 1
            l["dovezi"].append({"t": e.get("t"), "dovada": e.get("dovada", ""), "sursa": e.get("sursa", "")})
            if l["status"] in ("activ", "propus", "de_escaladat"):
                if l["nivel"] >= 3:
                    l["status"] = "de_reparat"
                elif l["incalcari_nivel"] >= 2:
                    l["status"] = "de_escaladat"
        elif k == "propunere":
            l["propunere"] = {"nivel": e.get("nivel"), "mecanism": e.get("mecanism", ""), "t": e.get("t")}
            if l["status"] in ("activ", "de_escaladat"):
                l["status"] = "propus"
        elif k == "escaladare":
            l["escaladari"].append({"t": e.get("t"), "nivel": e.get("nivel"), "mecanism": e.get("mecanism", ""),
                                    "inainte": l["incalcari"]})
            l.update(nivel=e.get("nivel", l["nivel"]), mecanism=e.get("mecanism"), propunere=None,
                     incalcari_nivel=0)
            if l["status"] != "retras":
                l["status"] = "activ"
        elif k == "retragere":
            l["status"], l["motiv_retragere"] = "retras", e.get("motiv", "")
    return L


# ---------------------------------------------------------------- asemănarea

_ANCORA = re.compile(r"<!--\s*L\d+\s*-->")
_SEMNATURA = re.compile(r"_\([^)]*\)_")


def _fara_diacritice(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def curata_text(text):
    """Textul fără ancora <!-- Lnn --> și fără semnătura _(…)_, cu spațiile strânse."""
    return re.sub(r"\s+", " ", _SEMNATURA.sub("", _ANCORA.sub("", text))).strip()


def hash_text(text):
    return hashlib.sha256(curata_text(text).encode("utf-8")).hexdigest()[:16]


def cuvinte(text):
    """Mulțimea rădăcinilor (6 litere) ale cuvintelor de cel puțin 5 litere: fără ancoră și semnătură, fără
    diacritice, litere mici."""
    t = _fara_diacritice(_SEMNATURA.sub(" ", _ANCORA.sub(" ", text))).lower()
    return {c[:6] for c in re.findall(r"[^\W\d_]{5,}", t)}


def asemanare(a, b):
    """(jaccard, număr de rădăcini comune)."""
    A, B = cuvinte(a), cuvinte(b)
    if not A or not B:
        return 0.0, 0
    c = len(A & B)
    return c / len(A | B), c


def acoperire(a, b):
    """Comunele / rădăcinile celui mai scurt text (0 dacă acesta are sub ACOPERIRE_CUVINTE): o reformulare scurtă
    a unei lecții lungi are Jaccard mic, dar acoperire mare."""
    A, B = cuvinte(a), cuvinte(b)
    if min(len(A), len(B)) < ACOPERIRE_CUVINTE:
        return 0.0
    return len(A & B) / min(len(A), len(B))


def _inrudite(a, b):
    """(jaccard, comune, dublura): dublura = J >= 0,10 sau acoperire >= 0,60, cu cel puțin 2 cuvinte comune."""
    j, c = asemanare(a, b)
    return j, c, c >= COMUNE_MIN and (j >= J_REFUZ or acoperire(a, b) >= ACOPERIRE_MIN)


def _candidate(text, top, corpus):
    if corpus is None:
        corpus = [(i, l["text"]) for i, l in lectii().items() if l["status"] != "retras"]
    rez = []
    for i, t in corpus:
        j, c, dubla = _inrudite(text, t)
        if dubla or (j >= J_CANDIDAT and c >= COMUNE_MIN):
            rez.append((i, j, t, dubla))
    rez.sort(key=lambda x: (-x[3], -x[1], str(x[0])))
    return rez[:top]


def potriveste(text, top=3, corpus=None):
    """Candidatele [(id, jaccard, text)]: J >= 0,08 și cel puțin 2 cuvinte comune, sau acoperire >= 0,60 (vezi
    `acoperire`), dublurile întâi, apoi descrescător după J. Implicit se caută în lecțiile neretrase din registru;
    `corpus` = [(id, text-cheie)] înlocuiește căutarea (memorii: description)."""
    return [x[:3] for x in _candidate(text, top, corpus)]


# ---------------------------------------------------------------- destinațiile

def _valideaza_text(text):
    if not isinstance(text, str) or not text.strip():
        raise ValueError("textul lecției e gol")
    if "\n" in text or "\r" in text or len((text + "x").splitlines()) > 1:
        raise ValueError("textul lecției trebuie să fie un singur rând")
    if any(unicodedata.category(c) in ("Cc", "Zl", "Zp") and c != "\t" for c in text):
        raise ValueError("textul lecției nu poate conține caractere de control sau separatoare de linie")
    if len(text) > TEXT_MAX:
        raise ValueError(f"textul are {len(text)} caractere; maximum {TEXT_MAX}")
    if re.search(r"https?://|ftp://|www\.", text, re.I) or "://" in text:
        raise ValueError("textul nu poate conține URL-uri")
    if "$(" in text:
        raise ValueError("textul nu poate conține $(")


def _linii(continut):
    """Liniile cu terminator, desparțite doar la \\n (nu la U+2028, \\x0c etc., ca `str.splitlines`)."""
    return re.findall(r"[^\n]*\n|[^\n]+", continut)


def _eol(linii):
    return "\r\n" if linii and linii[0].endswith("\r\n") else "\n"


def _insereaza_sectiune(continut, test_start, linie, creeaza_sectiune=None):
    """Inserează `linie` după ultimul rând `- ` al secțiunii care începe la rândul pentru care test_start(l) e adevărat
    (se termină la următorul titlu `#… `). Dacă secțiunea lipsește: ValueError, sau se adaugă la sfârșit
    (`creeaza_sectiune` = titlul). Întoarce textul nou."""
    linii = _linii(continut)
    eol = _eol(linii)
    start = next((i for i, l in enumerate(linii) if test_start(l.rstrip("\r\n"))), None)
    if start is None:
        if creeaza_sectiune is None:
            raise ValueError("secțiunea nu există în fișier")
        if linii and not linii[-1].endswith(("\n", "\r")):
            linii[-1] += eol
        return "".join(linii) + (eol if linii else "") + creeaza_sectiune + eol + eol + linie + eol
    sfarsit = len(linii)
    for j in range(start + 1, len(linii)):
        if re.match(r"#{1,6}\s", linii[j]):
            sfarsit = j
            break
    ultim = max((j for j in range(start + 1, sfarsit) if linii[j].startswith("- ")), default=None)
    poz = ultim + 1 if ultim is not None else start + 1
    if poz > 0 and not linii[poz - 1].endswith(("\n", "\r")):
        linii[poz - 1] += eol
    linii.insert(poz, linie + eol)
    return "".join(linii)


def _scrie_verificat(cale, calculeaza, verifica, scrieri=None):
    """Sub lacătul `fisiere` (apelantul îl ține): recitește, calculează textul nou, scrie atomic, recitește și
    verifică; cel mult 2 reîncercări, apoi OSError."""
    cale = Path(cale).resolve()
    original = ultima_scriere = None
    for _ in range(3):
        try:
            vechi = _citeste(cale)
        except FileNotFoundError:
            vechi = None
        nou = calculeaza(vechi or "")
        if nou is not None:
            if (_citeste(cale) if cale.exists() else None) != vechi:
                continue
            if ultima_scriere is None or vechi != ultima_scriere:
                original = vechi
            scrie_atomic(cale, nou)
            ultima_scriere = nou
            if scrieri is not None:
                precedent = scrieri.get(cale)
                baza = precedent[0] if precedent is not None and vechi == precedent[1] else vechi
                scrieri[cale] = (baza, nou)
        if verifica(_citeste(cale)):
            return
    if scrieri is None and ultima_scriere is not None and original is not None and _citeste(cale) == ultima_scriere:
        scrie_atomic(cale, original)  # nu lăsăm în fișierul utilizatorului un rând pe care registrul nu îl cunoaște
    raise OSError(f"scrierea în {cale} nu s-a putut verifica")


def _slug(text, existente):
    cuv = re.findall(r"[a-z0-9]+", _fara_diacritice(text).lower())
    s = "-".join(cuv[:6])[:48].strip("-") or "lectie"
    cand, k = s, 2
    while cand in existente:
        cand, k = f"{s}-{k}", k + 1
    return cand


def _rand_index(slug, text):
    pref = f"- [{slug}]({slug}.md) — "
    loc = INDEX_MAX - 1 - len(pref)
    hook = text if len(text) <= loc else text[:max(0, loc - 1)].rstrip() + "…"
    return pref + hook


def _scrie_memorie(id, text, tip, sursa, memorie, scrieri):
    if not memorie or not Path(memorie).expanduser().is_dir():
        raise ValueError("directorul de memorie nu există (se dă explicit, nu se creează)")
    d = Path(memorie).expanduser()
    # reîncercarea după un eșec parțial (fișierul scris, evenimentul nu) are același id: același fișier, nu un slug nou
    semn = f"**Why:** lecția {id}, tip {tip}, sursa {sursa},"
    desc = f"description: {json.dumps(text, ensure_ascii=False)}\n"
    slug = None
    for p in sorted(d.glob("*.md")):
        try:
            t = _citeste(p) if p.name != "MEMORY.md" else ""
        except (OSError, UnicodeDecodeError):  # o legătură moartă sau un fișier binar nu oprește lecția
            continue
        if semn in t and desc in t:
            slug = p.stem
            break
    if slug is None:
        slug = _slug(text, {p.stem for p in d.glob("*.md")})
    f = d / f"{slug}.md"
    continut = ("---\n"
                f"name: {slug}\n"
                f"description: {json.dumps(text, ensure_ascii=False)}\n"
                "metadata:\n"
                "  type: feedback\n"
                "---\n\n"
                f"{text}\n\n"
                f"**Why:** lecția {id}, tip {tip}, sursa {sursa}, {_data()}.\n\n"
                f"**How to apply:** la sarcinile în care apare aceeași situație; dacă se încalcă din nou, "
                f"`incalcare {id}`.\n")
    index = d / "MEMORY.md"
    linie = _rand_index(slug, text)
    assert len(linie) < INDEX_MAX
    _scrie_verificat(f, lambda v: continut if v != continut else None, lambda v: v == continut, scrieri)

    def adauga_index(v):
        if f"({slug}.md)" in v:
            return None
        return v + ("" if not v or v.endswith("\n") else "\n") + linie + "\n"
    _scrie_verificat(index, adauga_index, lambda v: linie in v.splitlines(), scrieri)
    v = _citeste(index)
    if len(v.splitlines()) > MEMORIE_RANDURI or len(v.encode("utf-8")) > MEMORIE_OCTETI:
        AVERTISMENTE.append(f"MEMORY.md are {len(v.splitlines())} rânduri și {len(v.encode('utf-8'))} octeți; la "
                            f"pornire se încarcă oficial doar primele 200 de rânduri sau 25 KB")
    return str(f)


def _scrie_global(id, text, claude_md, scrieri):
    f = Path(claude_md).expanduser() if claude_md else Path.home() / "CLAUDE.md"
    if not f.is_file():
        raise ValueError(f"{f} nu există")
    ancora = f"<!-- {id} -->"
    linie = f"- {text} {ancora}"
    _scrie_verificat(f, lambda v: None if ancora in v else _insereaza_sectiune(v, lambda l: l.rstrip() == "#lessons",
                                                                                  linie),
                     lambda v: linie in v.splitlines(), scrieri)
    return str(f)


def _scrie_reguli(id, text, rol, sursa, skill, scrieri):
    if not re.fullmatch(r"[a-z_]+", rol) or rol == "securitate":
        raise ValueError(f"rol invalid pentru reguli_<rol>.md: {rol!r} (securitate e scris de mână)")
    if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,40}", sursa or ""):
        raise ValueError("sursa unei reguli superboris e un id generic ([A-Za-z0-9_.:-], până la 40)")
    base = Path(skill).expanduser() if skill else Path.home() / ".claude" / "skills" / "graf"
    f = base / "templates" / f"reguli_{rol}.md"
    if not f.is_file():
        raise ValueError(f"{f} nu există")
    ancora = f"<!-- {id} -->"
    linie = f"- {text} {ancora} _(claude, {_data()}, {sursa})_"

    def calc(v):
        if ancora in v:
            return None
        linii = _linii(v)
        eol = _eol(linii)
        ultim = max((i for i, l in enumerate(linii) if l.startswith("- ")), default=len(linii) - 1)
        if ultim >= 0 and not linii[ultim].endswith(("\n", "\r")):
            linii[ultim] += eol
        linii.insert(ultim + 1, linie + eol)
        return "".join(linii)
    _scrie_verificat(f, calc, lambda v: linie in v.splitlines(), scrieri)
    return str(f)


def _scrie_invatare(id, text, skill, scrieri):
    base = Path(skill).expanduser() if skill else Path.home() / ".claude" / "skills" / "invatare"
    f = base / "SKILL.md"
    if not f.is_file():
        raise ValueError(f"{f} nu există")
    ancora = f"<!-- {id} -->"
    linie = f"- {text} {ancora}"
    _scrie_verificat(f, lambda v: None if ancora in v else _insereaza_sectiune(
        v, lambda l: l.rstrip() == SECTIUNE_INVATARE, linie, SECTIUNE_INVATARE),
        lambda v: linie in v.splitlines(), scrieri)
    return str(f)


def _sid(sesiune):
    s = re.sub(r"[^A-Za-z0-9_.-]", "_", str(sesiune or ""))[:100]
    return s if s.strip("._") else ""


def corectura_nefolosita(sesiune, ore=CORECTURA_ORE, ev=None):
    """Prima corectură scrisă de utilizator pe care hook-ul Stop a văzut-o în sesiunea dată, în ultimele `ore` ore
    (`sesiuni/<id>.json`, câmpul `corecturi_umane`), și din care nu s-a scris încă o lecție globală:
    {"sesiune", "id", "t", "text"} sau None. E paznicul destinației global: un text venit din unelte sau din pagini nu
    ajunge în ~/CLAUDE.md doar pentru că modelul îl declară „corectura”, iar o corectură autorizează o singură lecție
    (evenimentul `adauga` o poartă în câmpul `corectura`)."""
    sid = _sid(sesiune)
    if not sid:
        return None
    try:
        s = json.loads((director() / "sesiuni" / f"{sid}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(s, dict) or not isinstance(s.get("corecturi_umane"), list):
        return None
    folosite = {(e["corectura"].get("sesiune"), e["corectura"].get("id")) for e in (evenimente() if ev is None else ev)
                if e.get("ev") == "adauga" and isinstance(e.get("corectura"), dict)}
    prag = acum().timestamp() - ore * 3600
    for c in s["corecturi_umane"]:
        if not (isinstance(c, dict) and isinstance(c.get("t"), (int, float)) and c["t"] >= prag):
            continue
        text = str(c.get("text") or "")
        ident = str(c.get("id") or f"{c['t']}:{text}")
        if (sid, ident) not in folosite:
            return {"sesiune": sid, "id": ident, "t": c["t"], "text": text}
    return None


def _restaureaza(scrieri):
    # O editare externă poate păstra legătura din MEMORY.md către lecție. Păstrăm ambele pentru reîncercare.
    if any(cale.is_symlink() or not cale.is_file() or cale.read_bytes() != scris.encode("utf-8")
           for cale, (_, scris) in scrieri.items()):
        return
    for cale in reversed(scrieri):
        original, _ = scrieri[cale]
        if original is None:
            cale.unlink()
        else:
            scrie_atomic(cale, original)


def adauga(text, unde, tip, sursa, nou=False, memorie=None, skill=None, claude_md=None, doar_registru=False,
           fisier=None, sesiune=None):
    """Scrie lecția în destinație, o verifică prin recitire și abia apoi scrie evenimentul `adauga`; întoarce id-ul
    (Lnn). unde: global | memorie | superboris:<rol> | invatare. Fără nou=True refuză (Dublura) la J >= 0,10 sau acoperire >= 0,60.
    doar_registru=True înregistrează fără să scrie în fișier (pentru regula pe care graf.py a scris-o deja); nu scrie
    nimic în destinație, deci nu trece nici prin paznicul destinației global. Dacă evenimentul nu ajunge în registru,
    fișierele scrise sunt restaurate dacă între timp conținutul lor a rămas același."""
    AVERTISMENTE.clear()
    _valideaza_text(text)
    if tip not in TIPURI:
        raise ValueError(f"tip necunoscut {tip!r}; admise: {', '.join(TIPURI)}")
    rol = None
    if unde.startswith("superboris:"):
        unde, rol = "superboris", unde.split(":", 1)[1]
        if not rol:
            raise ValueError("superboris:<rol> cere un rol")
    elif unde not in ("global", "memorie", "invatare"):
        raise ValueError(f"destinație necunoscută {unde!r}")
    if unde == "global" and tip != "corectura":
        raise ValueError("global e permis doar pentru tip corectura (mesaj scris de utilizator)")
    paznic = unde == "global" and not doar_registru
    if paznic:
        curenta = sesiune_curenta()
        if sesiune and curenta and _sid(sesiune) != _sid(curenta):
            raise ValueError(f"global: corectura trebuie să fie din sesiunea curentă ({curenta}), nu din {sesiune}")
        sid = sesiune or curenta
    if unde == "memorie" and not doar_registru and not memorie:
        raise ValueError("destinația memorie cere directorul de memorie (memorie=…)")
    nume_unde = f"superboris:{rol}" if rol else unde
    with cu_lacat("fisiere", 10):
        corectura = corectura_nefolosita(sid) if paznic else None  # sub lacăt: două lecții nu iau aceeași corectură
        if paznic and corectura is None:
            raise ValueError(f"global cere o corectură a utilizatorului văzută de hook-ul Stop în sesiunea dată "
                             f"(--sesiune <id>, în ultimele {CORECTURA_ORE} ore) și nefolosită: fiecare corectură "
                             f"autorizează o singură lecție; altfel lecția se scrie în memorie")
        if not nou:
            for i, j, t, dubla in _candidate(text, 1, None):
                if dubla:
                    raise Dublura(i, j, t)
        id = _id_nou(evenimente())
        scrieri = {}
        try:
            if doar_registru:
                cale = fisier
            elif unde == "global":
                cale = _scrie_global(id, text, claude_md, scrieri)
            elif unde == "memorie":
                cale = _scrie_memorie(id, text, tip, sursa, memorie, scrieri)
            elif unde == "superboris":
                cale = _scrie_reguli(id, text, rol, sursa, skill, scrieri)
            else:
                cale = _scrie_invatare(id, text, skill, scrieri)
            e = {"ev": "adauga", "id": id, "text": text, "unde": nume_unde, "fisier": cale, "tip": tip,
                 "sursa": sursa, "hash": hash_text(text)}
            if corectura:
                e["corectura"] = corectura
            scrie_eveniment(e)
        except Exception:
            # evenimentul care a ajuns totuși în registru își păstrează fișierul; altfel lecția ar fi activă fără urmă
            if scrieri:
                try:
                    ev = evenimente(strict=True)
                except OSError:
                    ev = None  # nu ștergem cât timp registrul nu poate confirma dacă a primit evenimentul
                if ev is not None and not any(x.get("ev") == "adauga" and x.get("id") == id for x in ev):
                    _restaureaza(scrieri)
            raise
    return id


# ---------------------------------------------------------------- operațiile pe registru

def _lectie(id):
    l = lectii().get(id)
    if l is None:
        raise ValueError(f"lecție necunoscută: {id}")
    return l


def _scurt(s, nume, max_=TEXT_MAX):
    s = (s or "").strip()
    if not s:
        raise ValueError(f"{nume} e gol")
    return s[:max_]


def incalcare(id, dovada, sursa):
    """Numără o încălcare; a doua la nivel 1 sau 2 → de_escaladat, una la nivel 3 → de_reparat. Întoarce lecția."""
    _lectie(id)
    scrie_eveniment({"ev": "incalcare", "id": id, "dovada": _scurt(dovada, "dovada"), "sursa": sursa or ""})
    return _lectie(id)


def _verifica_nivel(l, nivel, mecanism):
    if nivel not in (1, 2, 3):
        raise ValueError("nivelul e 1, 2 sau 3")
    if nivel < l["nivel"]:
        raise ValueError(f"nivelul {nivel} e sub cel curent ({l['nivel']})")
    return _scurt(mecanism, "mecanismul")


def propunere(id, nivel, mecanism):
    """Propune urcarea (nu schimbă nivelul; aceasta cere acordul utilizatorului). Întoarce lecția."""
    l = _lectie(id)
    mecanism = _verifica_nivel(l, nivel, mecanism)
    scrie_eveniment({"ev": "propunere", "id": id, "nivel": nivel, "mecanism": mecanism})
    return _lectie(id)


def escaladeaza(id, nivel, mecanism):
    """Înregistrează escaladarea efectuată (după acord, implementare și test); nivelul 3 peste 3 = reparație."""
    l = _lectie(id)
    mecanism = _verifica_nivel(l, nivel, mecanism)
    scrie_eveniment({"ev": "escaladare", "id": id, "nivel": nivel, "mecanism": mecanism})
    return _lectie(id)


def retrage(id, motiv):
    _lectie(id)
    scrie_eveniment({"ev": "retragere", "id": id, "motiv": _scurt(motiv, "motivul")})
    return _lectie(id)


def retro(sesiune, semnale, marker, rezultat):
    if rezultat not in REZULTATE:
        raise ValueError(f"rezultat necunoscut {rezultat!r}; admise: {', '.join(REZULTATE)}")
    if not isinstance(semnale, int):
        semnale = [str(s)[:160] for s in (semnale or [])]
    scrie_eveniment({"ev": "retro", "sesiune": sesiune or "", "semnale": semnale, "marker": marker or "",
                     "rezultat": rezultat})


def sesiune(id, cwd):
    """Expunerea (numitorul ratelor): un eveniment `sesiune` pe id; False dacă există deja."""
    if any(e.get("ev") == "sesiune" and e.get("id") == id for e in evenimente()):
        return False
    scrie_eveniment({"ev": "sesiune", "id": id, "sesiune": id, "cwd": cwd or ""})
    return True


# ---------------------------------------------------------------- importul

def _cale_claude_md(claude_md):
    return Path(claude_md).expanduser() if claude_md else Path.home() / "CLAUDE.md"


def _randuri_sectiune(continut):
    """Rândurile `- ` de sub linia exactă #lessons, până la următorul titlu."""
    out, in_sec = [], False
    for l in continut.splitlines():
        if not in_sec:
            in_sec = l.rstrip() == "#lessons"
        elif re.match(r"#{1,6}\s", l):
            break
        elif l.startswith("- "):
            out.append(l[2:])
    return out


def _frontmatter(continut):
    linii = continut.splitlines()
    if not linii or linii[0].strip() != "---":
        return None
    for j in range(1, len(linii)):
        if linii[j].strip() == "---":
            return linii[1:j]
    return None


def _memorie_feedback(continut):
    """(description, primul paragraf din corp) dacă fișierul are frontmatter cu metadata.type: feedback, altfel
    None. Descrierea singură e prea scurtă pentru potrivire (dublura „fără plăți” ↔ regula de securitate are
    J=0 pe description și 0,105 cu primul paragraf)."""
    fm = _frontmatter(continut)
    if fm is None:
        return None
    tip, desc, in_meta = None, None, False
    for l in fm:
        if l.startswith("metadata:"):
            in_meta = True
        elif l[:1] not in (" ", "\t") and l.strip():
            in_meta = False
            m = re.match(r"description:\s*(.*)$", l)
            if m:
                v = m.group(1).strip()
                if v.startswith('"'):
                    try:
                        v = json.loads(v)
                    except ValueError:
                        v = v.strip('"')
                desc = v
        elif in_meta:
            m = re.match(r"\s+type:\s*(\S+)\s*$", l)
            if m:
                tip = m.group(1)
    if tip != "feedback" or not desc:
        return None
    corp = "\n".join(continut.splitlines()[len(fm) + 2:]).strip()
    p1 = re.split(r"\n\s*\n", corp)[0].strip() if corp else ""
    return desc, ("" if p1.startswith(desc) or p1.startswith("**") else re.sub(r"\s+", " ", p1))


def corpus_fisiere(claude_md=None, memorie=None, reguli=None, cu_securitate=True):
    """Textele-cheie ale fișierelor reale [(id, text)] (id = cale#nr sau cale), pentru `potriveste(…, corpus=…)`:
    rândurile #lessons, description din memoriile feedback, rândurile reguli_*.md (inclusiv securitate)."""
    out = []
    for e in _surse(claude_md, memorie, reguli, cu_securitate):
        out.append((e["loc"], e["text"]))
    return out


def _surse(claude_md, memorie, reguli, cu_securitate=False):
    out = []
    cm = _cale_claude_md(claude_md)
    if cm.is_file():
        for n, r in enumerate(_randuri_sectiune(_citeste(cm)), 1):
            out.append({"unde": "global", "fisier": str(cm), "loc": f"{cm.name}#{n}", "text": curata_text(r)})
    dm = ([Path(memorie).expanduser()] if memorie else
          sorted((Path.home() / ".claude" / "projects").glob("*/memory")))
    for d in dm:
        for f in sorted(d.glob("*.md")):
            if f.name == "MEMORY.md":
                continue
            try:
                m = _memorie_feedback(_citeste(f))
            except (OSError, UnicodeDecodeError):
                continue
            if m:
                out.append({"unde": "memorie", "fisier": str(f), "loc": f.name,
                            "text": curata_text((m[0] + " " + m[1]).strip()), "hash": hash_text(m[0])})
    dr = Path(reguli).expanduser() if reguli else Path.home() / ".claude" / "skills" / "graf" / "templates"
    for f in sorted(dr.glob("reguli_*.md")):
        rol = f.stem[len("reguli_"):]
        if rol == "securitate" and not cu_securitate:
            continue
        for n, l in enumerate(_citeste(f).splitlines(), 1):
            if l.startswith("- "):
                out.append({"unde": f"superboris:{rol}", "fisier": str(f), "loc": f"{f.name}#{n}",
                            "text": curata_text(l[2:])})
    return out


def importa(scrie=False, claude_md=None, memorie=None, reguli=None):
    """Lecțiile existente din fișiere, ca listă [{unde, fisier, text, hash, de_importat, id?}]. Implicit doar
    raportează; scrie=True adaugă evenimente `adauga` (tip importat) pentru cele al căror hash nu e în registru.
    Fișierele nu se ating."""
    gasite = _surse(claude_md, memorie, reguli)
    with cu_lacat("fisiere", 10):
        cunoscute = {l["hash"] for l in lectii().values()}
        vazute = set()
        for g in gasite:
            h = g["hash"] = g.get("hash") or hash_text(g["text"])
            g["de_importat"] = h not in cunoscute and h not in vazute
            vazute.add(h)
        if scrie:
            ev = evenimente()
            for g in gasite:
                if not g["de_importat"]:
                    continue
                g["id"] = _id_nou(ev)
                e = scrie_eveniment({"ev": "adauga", "id": g["id"], "text": g["text"], "unde": g["unde"],
                                     "fisier": g["fisier"], "tip": "importat", "sursa": "import", "hash": g["hash"]})
                ev.append(e)
    for g in gasite:
        g.pop("loc", None)
    return gasite


# ---------------------------------------------------------------- starea și curățarea

def _sesiuni_intre(ev, de_la, pana=None):
    return sum(1 for e in ev if e.get("ev") == "sesiune" and e.get("t", "") >= de_la
               and (pana is None or e.get("t", "") < pana))


def _efecte(L, ev):
    """Pentru fiecare lecție escaladată, efectul ultimei escaladări: ratele de încălcare pe sesiune înainte și după."""
    out = {}
    for i, l in L.items():
        if not l["escaladari"]:
            continue
        esc = l["escaladari"]
        ultima = esc[-1]
        de_la = esc[-2]["t"] if len(esc) > 1 else (l["t"] or "")
        inc_t = [d["t"] or "" for d in l["dovezi"]]
        inainte = sum(1 for t in inc_t if de_la <= t < ultima["t"])
        dupa = sum(1 for t in inc_t if t >= ultima["t"])
        s_inainte = _sesiuni_intre(ev, de_la, ultima["t"])
        s_dupa = _sesiuni_intre(ev, ultima["t"])
        efect = inainte / max(1, s_inainte) - dupa / max(1, s_dupa)
        out[i] = {"nivel": ultima["nivel"], "mecanism": ultima["mecanism"], "inainte": inainte, "dupa": dupa,
                  "sesiuni_inainte": s_inainte, "sesiuni_dupa": s_dupa, "efect": efect}
    return out


def stare():
    """(text, date): rezumatul registrului; date are lecții pe status, precizia pe marker, efectul escaladărilor și
    propunerile automate (lecție `invatare` sau reparație)."""
    ev = evenimente()
    L = lectii()
    pe_status = {}
    for l in L.values():
        pe_status[l["status"]] = pe_status.get(l["status"], 0) + 1
    ses = {e.get("id") for e in ev if e.get("ev") == "sesiune"}
    markeri = {}
    for e in ev:
        if e.get("ev") == "retro":
            m = markeri.setdefault(e.get("marker") or "(fără marker)", {"retro": 0, "utile": 0, "fals": 0, "nimic": 0})
            m["retro"] += 1
            r = e.get("rezultat")
            if r in ("lectie", "incalcare"):
                m["utile"] += 1
            elif r in m:
                m[r] += 1
    for m in markeri.values():
        m["precizie"] = m["utile"] / m["retro"] if m["retro"] else None
    efecte = _efecte(L, ev)
    hashuri = {l["hash"] for l in L.values() if l["status"] != "retras"}
    propuneri = []

    def propune(p):
        if hash_text(p["text"]) not in hashuri:
            propuneri.append(p)
    for nume, m in sorted(markeri.items()):
        if m["retro"] >= RETRO_MIN and m["precizie"] < PRECIZIE_MIN:
            propune({"tip": "lectie_invatare", "unde": "invatare", "marker": nume,
                     "text": f"Markerul „{nume}” a dat semnal fals sau fără lecție în "
                             f"{round(100 * (1 - m['precizie']))}% din retro-uri: restrânge-l sau scoate-l.",
                     "motiv": f"precizie {m['precizie']:.0%} pe {m['retro']} retro-uri"})
    for i, f in sorted(efecte.items()):
        if f["sesiuni_dupa"] >= N_SESIUNI and f["inainte"] >= 1 and f["efect"] <= 0 and L[i]["status"] != "retras":
            propune({"tip": "reparatie", "id": i,
                     "text": f"Escaladarea lecției {i} (nivel {f['nivel']}) nu a redus încălcările după "
                             f"{f['sesiuni_dupa']} sesiuni: repară sau înlocuiește mecanismul.",
                     "motiv": f"{f['inainte']} încălcări înainte, {f['dupa']} după"})
    date = {"lectii": len(L), "pe_status": pe_status, "sesiuni": len(ses),
            "de_escaladat": sorted(i for i, l in L.items() if l["status"] == "de_escaladat"),
            "de_reparat": sorted(i for i, l in L.items() if l["status"] == "de_reparat"),
            "propuse": sorted(i for i, l in L.items() if l["status"] == "propus"),
            "markeri": markeri, "efecte": efecte, "propuneri": propuneri}
    t = [f"Lecții: {len(L)} ({', '.join(f'{k} {v}' for k, v in sorted(pe_status.items())) or 'niciuna'}); "
         f"sesiuni măsurate: {len(ses)}."]
    if date["de_escaladat"]:
        t.append("De escaladat: " + ", ".join(date["de_escaladat"]))
    if date["de_reparat"]:
        t.append("De reparat: " + ", ".join(date["de_reparat"]))
    if date["propuse"]:
        t.append("Cu propunere în așteptare: " + ", ".join(date["propuse"]))
    for nume, m in sorted(markeri.items()):
        t.append(f"Marker „{nume}”: {m['utile']}/{m['retro']} utile"
                 + (f" ({m['precizie']:.0%})" if m["precizie"] is not None else ""))
    for i, f in sorted(efecte.items()):
        cifra = (f"efect {f['efect']:+.2f}" if f["sesiuni_dupa"] >= N_SESIUNI
                 else f"efect insuficient ({f['sesiuni_dupa']}/{N_SESIUNI} sesiuni după)")
        t.append(f"Efect {i} (nivel {f['nivel']}): {f['inainte']} încălcări înainte ({f['sesiuni_inainte']} sesiuni), "
                 f"{f['dupa']} după ({f['sesiuni_dupa']} sesiuni), {cifra}")
    for p in propuneri:
        t.append(f"Propunere ({p['tip']}): {p['text']} [{p['motiv']}]")
    return "\n".join(t), date


def _hashuri_fisier(continut):
    """Hash-urile textelor-cheie dintr-un fișier de lecții, ca la import: rândurile `- ` (fără prefix, ancoră și
    semnătură) și `description` dintr-o memorie feedback."""
    h = set()
    for r in continut.splitlines():
        h.add(hash_text(r[2:] if r.startswith("- ") else r))
    m = _memorie_feedback(continut)
    if m:
        h.add(hash_text(m[0]))
    return h


def curata(claude_md=None):
    """Doar candidatele, nu schimbă nimic: perechi asemănătoare, text redundant (nivel >= 2 cu mecanism),
    lecții eficiente (expunere >= N sesiuni, zero încălcări) și #lessons peste 10 rânduri (informare)."""
    ev = evenimente()
    L = {i: l for i, l in lectii().items() if l["status"] != "retras"}
    ids = sorted(L, key=lambda x: int(x[1:]) if x[1:].isdigit() else 0)
    out = []
    for a in range(len(ids)):
        for b in range(a + 1, len(ids)):
            j, c, dubla = _inrudite(L[ids[a]]["text"], L[ids[b]]["text"])
            if dubla:
                out.append({"tip": "pereche", "id_a": ids[a], "id_b": ids[b], "jaccard": j, "comune": c})
    for i in ids:
        l = L[i]
        if l["nivel"] >= 2 and l["mecanism"] and l["status"] == "activ" and l["fisier"]:
            try:
                continut = _citeste(l["fisier"])
                prezent = f"<!-- {i} -->" in continut or l["hash"] in _hashuri_fisier(continut)
            except (OSError, UnicodeDecodeError):
                prezent = False
            if prezent:
                out.append({"tip": "redundant", "id": i, "nivel": l["nivel"], "mecanism": l["mecanism"],
                            "fisier": l["fisier"]})
        if l["status"] == "activ" and l["incalcari"] == 0 and l["t"]:
            expunere = _sesiuni_intre(ev, l["t"])
            if expunere >= N_EXPUNERE:
                out.append({"tip": "eficienta", "id": i, "sesiuni": expunere})
    cm = _cale_claude_md(claude_md)
    if cm.is_file():
        n = len(_randuri_sectiune(_citeste(cm)))
        if n > LECTII_MAX:
            out.append({"tip": "informare", "randuri_lessons": n, "maxim": LECTII_MAX})
    return out


# ---------------------------------------------------------------- căutare L2 (FTS5) și audit L0

def _fts_tok(db):
    try:
        db.execute("CREATE VIRTUAL TABLE temp._inv_fts_probe USING fts5(x, tokenize='unicode61 remove_diacritics 2')")
        db.execute("DROP TABLE temp._inv_fts_probe")
        return "unicode61 remove_diacritics 2"
    except sqlite3.OperationalError:
        return "unicode61"


def cauta(query, limit=10, toate=False):
    """Căutare FTS5 în tot registrul L2 (`registru.jsonl`: textul lecțiilor, dovezile încălcărilor, mecanismele și
    motivele de retragere). Implicit doar lecțiile active; cu `toate=True`, include și cele retrase din cache-ul L0."""
    q = str(query or "").strip()
    if not q:
        return []
    limit = max(1, min(int(limit), 100))
    L = lectii()
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    try:
        tok = _fts_tok(db)
        db.execute(f"CREATE VIRTUAL TABLE l2 USING fts5("
                   f"id UNINDEXED, status UNINDEXED, nivel UNINDEXED, unde UNINDEXED, text, tokenize='{tok}')")
        for i, l in L.items():
            if not toate and l["status"] == "retras":
                continue
            parti = [l["text"], l.get("mecanism") or "", l.get("motiv_retragere") or ""]
            parti += [d.get("dovada") or "" for d in l.get("dovezi") or []]
            blob = " ".join(p for p in parti if p)
            db.execute("INSERT INTO l2 VALUES(?,?,?,?,?)", (i, l["status"], l["nivel"], l["unde"], blob))
        sql = ("SELECT id, status, nivel, unde, snippet(l2, 4, '«', '»', '…', 20) AS fragment, bm25(l2) AS rang "
               "FROM l2 WHERE l2 MATCH ? ORDER BY rang LIMIT ?")
        try:
            rows = db.execute(sql, (q, limit)).fetchall()
        except sqlite3.OperationalError:
            termeni = [t.replace('"', "") for t in re.findall(r"[^\s\"'()*:^]+", q) if t.replace('"', "")]
            simplu = " ".join(f'"{t}"' for t in termeni)
            if not simplu:
                return []
            try:
                rows = db.execute(sql, (simplu, limit)).fetchall()
            except sqlite3.OperationalError:
                return []
        return [{"id": r["id"], "status": r["status"], "nivel": r["nivel"], "unde": r["unde"],
                 "text": L[r["id"]]["text"], "incalcari": L[r["id"]]["incalcari"],
                 "fragment": r["fragment"], "rang": round(float(r["rang"]), 4)} for r in rows]
    finally:
        db.close()


def audit_l0(claude_md=None, memorie=None, reguli=None):
    """Auditul cache-ului fierbinte L0 (`#lessons`, `reguli_*.md`, memoriile feedback): măsoară amprenta în tokeni
    și indică lecțiile care pot fi evacuate din L0 (impuse deja la nivel ≥ 2 sau eficiente), rămânând căutabile în L2
    cu `invatare.py cauta --toate`."""
    surse = _surse(claude_md, memorie, reguli, cu_securitate=False)
    pe_dest = {}
    for s in surse:
        k = s["unde"]
        pe_dest.setdefault(k, {"randuri": 0, "tokeni": 0})
        pe_dest[k]["randuri"] += 1
        pe_dest[k]["tokeni"] += (len(s["text"]) + 3) // 4
    cand = curata(claude_md=claude_md)
    de_evacuat = [c for c in cand if c["tip"] in ("redundant", "eficienta")]
    dubluri = [c for c in cand if c["tip"] == "pereche"]
    return {
        "total_randuri_l0": sum(x["randuri"] for x in pe_dest.values()),
        "total_tokeni_l0": sum(x["tokeni"] for x in pe_dest.values()),
        "pe_destinatie": pe_dest,
        "de_evacuat_din_l0": de_evacuat,
        "dubluri_l0": dubluri,
        "nota": "Lecțiile retrase din L0 rămân integral în registrul L2 (`invatare.py cauta --toate`).",
    }


# ---------------------------------------------------------------- CLI

def _arg_parser():
    p = argparse.ArgumentParser(prog="invatare.py", description=__doc__.splitlines()[0])
    s = p.add_subparsers(dest="cmd", required=True)

    def sp(nume, *args, **kw):
        q = s.add_parser(nume, **kw)
        for a, k in args:
            q.add_argument(a, **k)
        return q
    sp("director")
    sp("lectii", ("--json", {"action": "store_true"}))
    sp("potriveste", ("text", {}), ("--top", {"type": int, "default": 3}))
    sp("cauta", ("query", {}), ("--limit", {"type": int, "default": 10}),
       ("--toate", {"action": "store_true"}), ("--json", {"action": "store_true"}))
    sp("l0", ("--claude-md", {}), ("--memorie", {}), ("--reguli", {}), ("--json", {"action": "store_true"}))
    sp("adauga", ("--text", {"required": True}), ("--unde", {"required": True}),
           ("--tip", {"required": True, "choices": TIPURI}), ("--sursa", {"required": True}),
           ("--nou", {"action": "store_true"}), ("--memorie", {}), ("--skill", {}), ("--claude-md", {}),
           ("--doar-registru", {"action": "store_true"}), ("--fisier", {}), ("--sesiune", {}))
    sp("incalcare", ("id", {}), ("--dovada", {"required": True}), ("--sursa", {"default": ""}))
    sp("propunere", ("id", {}), ("--nivel", {"type": int, "required": True}), ("--mecanism", {"required": True}))
    sp("escaladeaza", ("id", {}), ("--nivel", {"type": int, "required": True}), ("--mecanism", {"required": True}))
    sp("retrage", ("id", {}), ("--motiv", {"required": True}))
    sp("retro", ("--sesiune", {"default": ""}), ("--semnale", {"action": "append", "default": []}),
       ("--marker", {"default": ""}), ("--rezultat", {"required": True, "choices": REZULTATE}))
    sp("sesiune", ("id", {}), ("--cwd", {"default": ""}))
    sp("importa", ("--scrie", {"action": "store_true"}), ("--claude-md", {}), ("--memorie", {}), ("--reguli", {}),
       ("--json", {"action": "store_true"}))
    sp("stare", ("--json", {"action": "store_true"}))
    sp("curata", ("--claude-md", {}), ("--json", {"action": "store_true"}))
    return p


def _json(o):
    print(json.dumps(o, ensure_ascii=False, indent=1))


def main(argv=None):
    for f in (sys.stdout, sys.stderr):
        with contextlib.suppress(Exception):
            f.reconfigure(encoding="utf-8")
    a = _arg_parser().parse_args(argv)
    try:
        if a.cmd == "director":
            print(director())
        elif a.cmd == "lectii":
            L = lectii()
            if a.json:
                _json(L)
            for i, l in L.items():
                if not a.json:
                    print(f"{i}\t{l['status']}\tn{l['nivel']}\t{l['unde']}\t{l['incalcari']}\t{l['text'][:100]}")
        elif a.cmd == "potriveste":
            for i, j, t in potriveste(a.text, a.top):
                print(f"{i}\t{j:.2f}\t{t[:120]}")
        elif a.cmd == "cauta":
            rez = cauta(a.query, a.limit, a.toate)
            if a.json:
                _json(rez)
            else:
                for r in rez:
                    print(f"{r['id']}\t{r['status']}\tn{r['nivel']}\t{r['unde']}\t{r['fragment']}")
        elif a.cmd == "l0":
            rez = audit_l0(a.claude_md, a.memorie, a.reguli)
            if a.json:
                _json(rez)
            else:
                print(f"L0 cache: {rez['total_randuri_l0']} rânduri (~{rez['total_tokeni_l0']} tokeni), "
                      f"{len(rez['de_evacuat_din_l0'])} de evacuat în L2, {len(rez['dubluri_l0'])} dubluri")
                for c in rez["de_evacuat_din_l0"]:
                    det = c.get("mecanism") or f"{c.get('sesiuni')} sesiuni fără încălcări"
                    print(f"- {c['tip']} {c['id']}: {det}")
        elif a.cmd == "adauga":
            id = adauga(a.text, a.unde, a.tip, a.sursa, a.nou, a.memorie, a.skill, a.claude_md, a.doar_registru,
                        a.fisier, sesiune=a.sesiune)
            for w in AVERTISMENTE:
                print("avertisment:", w, file=sys.stderr)
            print(id)
        elif a.cmd in ("incalcare", "propunere", "escaladeaza", "retrage"):
            if a.cmd == "incalcare":
                l = incalcare(a.id, a.dovada, a.sursa)
            elif a.cmd == "propunere":
                l = propunere(a.id, a.nivel, a.mecanism)
            elif a.cmd == "escaladeaza":
                l = escaladeaza(a.id, a.nivel, a.mecanism)
            else:
                l = retrage(a.id, a.motiv)
            print(f"{l['id']}\t{l['status']}\tnivel {l['nivel']}\tîncălcări {l['incalcari']}")
        elif a.cmd == "retro":
            retro(a.sesiune, a.semnale, a.marker, a.rezultat)
        elif a.cmd == "sesiune":
            print("nouă" if sesiune(a.id, a.cwd) else "existentă")
        elif a.cmd == "importa":
            g = importa(a.scrie, a.claude_md, a.memorie, a.reguli)
            if a.json:
                _json(g)
            else:
                n = sum(1 for x in g if x["de_importat"])
                print(f"{'importate' if a.scrie else 'de importat (dry-run)'}: {n} din {len(g)} găsite")
        elif a.cmd == "stare":
            t, d = stare()
            _json(d) if a.json else print(t)
        elif a.cmd == "curata":
            c = curata(a.claude_md)
            if a.json:
                _json(c)
            for x in c:
                if not a.json:
                    print(json.dumps(x, ensure_ascii=False))
    except Dublura as e:
        print(f"dublură: {e} (repetă cu --nou dacă nu e aceeași lecție)", file=sys.stderr)
        return 3
    except (ValueError, OSError, TimeoutError) as e:
        print(f"eroare: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
