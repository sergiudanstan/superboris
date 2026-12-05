"""Auditul deciziilor și documentul de responsabilitate al unei rulări (straturile 3 și 4 ale verificării automate).

Partea deterministă, la finalul rulării și la cerere:
- `_graf/audit.json` și `audit.md`: în ordine cronologică, fiecare decizie de rutare cu motivul ei, fiecare verificare
  (comanda, codul de ieșire, durata, sha256 al ieșirilor în momentul ei), fiecare verdict de critic cu fișierul lui,
  schimbările Meta-Agentului (diff de plan), aprobările umane și regulile aplicate. Auditul e complet când fiecare nod
  aprobat are start, poartă trecută, critic aprobat sau `critic: 0`, aprobare, iar ieșirile lui sunt cele aprobate.
- `_graf/responsabilitate.json` și `.md`: pentru fiecare livrabil sha256, cine l-a produs (agent, model, furnizor,
  plată), cerințele și dovezile, licențele dependențelor declarate, secretele, semnalele GDPR (euristic, local) și
  declarația de conținut generat de AI. Semnătura umană (`graf.py semneaza`) acoperă hash-urile de atunci.
  Datele personale găsite (GDPR) apar doar mascate (primele 2 și ultimele 2 caractere), cu fișierul și linia.

Semnătura umană: `cine`, `cand`, hash-urile livrabilelor, ultimul hash al jurnalului și sha256 al `audit.json` din
momentul semnării primesc un HMAC-SHA256, cu o cheie ținută în afara folderului rulării
(`~/.claude/superboris/semnatura.key`, 32 de octeți aleatori, 0600, creată la prima semnare; calea poate fi dată prin
variabila de mediu `SUPERBORIS_CHEIE_SEMNATURA`). Valabilă e doar semnătura cu HMAC corect, cu hash-uri care se
potrivesc cu fișierele de acum, al cărei hash de jurnal e încă un rând al lanțului de acum și dată pe un audit complet.
LIMITĂ, spusă deschis: un agent cu drepturile utilizatorului, fără sandbox, poate citi cheia și poate semna el. HMAC-ul
oprește falsificarea din folderul rulării (un agent care scrie doar `_graf/semnaturi.json`) și falsificarea naivă; garanția
deplină cere semnarea în afara mașinii, de exemplu un commit sau o etichetă GPG a hash-ului jurnalului.

Partea de agent: auditorul (lanțul `judecata`, alt agent decât builderii) citește audit.md și scrie anomaliile.

  graf.py audit <graf.yaml>                 scrie auditul; exit 0 complet, 1 incomplet
  graf.py semneaza <graf.yaml> "<cine>"     acceptarea umană a livrabilelor de acum
  graf.py responsabilitate <graf.yaml>      regenerează documentul; exit 0 doar cu audit complet și semnătură valabilă
"""
import difflib
import getpass
import hashlib
import hmac
import importlib.metadata
import json
import os
import posixpath
import re
import secrets
import sys
from pathlib import Path

try:
    import tomllib
except ImportError:  # Python 3.10: pyproject.toml rămâne necitit, semnalat
    tomllib = None

FEL = {
    "start": "rutare", "preluare": "rutare", "preluare_claude": "rutare", "escaladare": "rutare", "predare": "rutare",
    "critic_aceeasi_familie": "rutare", "preluare_in_afara_listei": "rutare", "niciun_agent_disponibil": "rutare",
    "fara_credite_api": "rutare", "reincercare_varf": "rutare",
    "poarta": "verificare", "verificare_picata": "verificare", "feedback_ignorat": "verificare", "formal_trecut": "verificare",
    "formal_picat": "verificare", "mutanti_trecut": "verificare", "mutanti_sub_prag": "verificare",
    "secret_in_cod": "verificare", "fisiere_protejate_modificate": "verificare", "formal_inghetat": "verificare",
    "formal_scris": "verificare", "formal_fara_agent": "verificare", "formal_dezghetat": "verificare",
    "mutanti_sariti": "verificare", "mutanti_fara_cod": "verificare", "mutanti_nemasurati": "verificare",
    "formal_fara_proprietati": "verificare",
    "audit_eroare": "esec", "buget_80": "esec", "buget_epuizat": "esec", "oprit_semnal": "esec",
    "critic_aprobat": "critic", "critic_modificari": "critic", "critic_0": "critic",
    "critic_efectiv": "critic", "a_doua_opinie": "critic", "critici_insuficienti": "critic",
    "meta_decizie": "meta", "meta_plan": "meta", "meta_decizie_invalida": "meta",
    "aprobare_umana": "aprobare_umana", "semnatura": "aprobare_umana",
    "aprobare_dispecer": "aprobare_dispecer", "meta_aprobata_de_dispecer": "aprobare_dispecer",
    "meta_aprobata_de_utilizator": "aprobare_umana",
    "aprobat": "aprobare", "aprobare_pastrata": "aprobare", "esuat": "esec", "eroare": "esec", "auditor": "auditor",
}
DECLARATIE = (
    "Livrabilele de mai sus au fost generate sau modificate de sisteme de inteligență artificială (agenții și modelele "
    "numite la fiecare fișier), orchestrate de superboris, și verificate automat (poartă, critici, verificare formală, "
    "mutanți, audit). Declarația e făcută în spiritul obligațiilor de transparență din AI Act (Regulamentul (UE) "
    "2024/1689, art. 50): cine primește conținutul trebuie să știe că e generat de AI. Verificările automate nu "
    "înlocuiesc judecata umană. Responsabilitatea pentru livrare rămâne a omului care semnează.")
EMAIL = re.compile(r"(?<![\w.+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}\b")
EMAIL_REZERVAT = re.compile(r"@(?:[\w-]+\.)*(?:example\.(?:com|org|net)|example|test|invalid|localhost)$|^no-?reply@",
                            re.I)
TELEFON = re.compile(r"(?<![\d+])(?:(?:\+|00)40[\s.-]?|0)7\d{2}[\s.-]?\d{3}[\s.-]?\d{3}(?!\d)"
                     r"|(?<![\d+])\+\d{1,3}[\s.-]?\d{3}[\s.-]?\d{3}[\s.-]?\d{3,4}(?!\d)")
CNP = re.compile(r"(?<!\d)[1-9]\d{12}(?!\d)")


def _md(x):
    """Text din jurnal sau din linia de comandă, făcut inofensiv în markdown: fără linii noi (nu poate începe un titlu),
    backtick-uri și `|` escapate."""
    return re.sub(r"[\r\n\u2028\u2029]+", " ", str(x)).replace("`", "\\`").replace("|", "\\|")


def _md_bloc(x):
    """Ca `_md`, pentru un bloc de cod: liniile rămân, dar un ``` nu mai poate închide blocul."""
    return str(x).replace("\r", "").replace("`", "\\`")


def _masca(v):
    v = str(v)
    return v[:2] + "*" * (len(v) - 4) + v[-2:] if len(v) > 4 else "*" * len(v)


def _g(R):
    return sys.modules[type(R).__module__]


def sha256(f):
    h = hashlib.sha256()
    with open(f, "rb") as x:
        for bloc in iter(lambda: x.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def hash_iesiri(R, n, radacina=None):
    """{fișier relativ: sha256} pentru ieșirile declarate ale nodului, așa cum sunt acum pe disc."""
    r = Path(radacina or R.dir)
    rez = {}
    for rel in sorted(R.fisiere_iesiri(r, _g(R).lista(n.get("iesiri")))):
        try:
            rez[rel] = sha256(r / rel)
        except OSError:
            pass
    return rez


def iesiri_numite(R, n):
    """Fișierele numite întreg în `iesiri` (nu foldere, nu tipare) pe care `hash_iesiri` le-ar vedea dacă ar exista:
    nu cele din afara folderului rulării, din `_graf` (rapoartele analiștilor) sau din folderele de unelte, pe care
    hash-ul le sare intenționat."""
    rez = []
    for x in _g(R).lista(n.get("iesiri")):
        if x.endswith("/") or any(c in x for c in "*?[") or os.path.isabs(x):
            continue
        x = posixpath.normpath(x)
        if x in (".", "..") or x.startswith("../") or Path(R.dir, x).is_dir():  # folder fără `/`: hash-ul are fișierele lui
            continue
        p = Path(R.dir, x)
        if p == R.gd or R.gd in p.parents or any(parte in R.FARA_RAPORT for parte in Path(x).parts):
            continue
        rez.append(x)
    return rez


def motiv_rutare(R, n, lant, agent, exclude, fara_familii, lista=None, preluare=None):
    """De ce a primit `agent` sarcina: poziția în lanț și, pentru fiecare agent sărit, motivul."""
    if preluare:
        return f"preluare după {preluare[0]} ({preluare[1]}), din lista `preluare` a lui agenti.yaml"
    ordine = list(lista) if lista is not None else R.lant(n, lant)
    if agent not in ordine:
        return f"{agent}: în afara lanțului {lant}"
    i = ordine.index(agent)
    sarite = []
    for a in ordine[:i]:
        if a in exclude:
            sarite.append(f"{a} exclus (builderul, respins la o iterație anterioară sau predat)")
        elif not R.disponibil(a):
            sarite.append(f"{a} indisponibil (cotă epuizată, politica de cost, sandbox sau nu pornește)")
        elif R.familie(a) in fara_familii:
            sarite.append(f"{a} din familia exclusă {R.familie(a)}")
        elif a in R.lenti:
            sarite.append(f"{a} oprit pentru lentoare")
        else:
            sarite.append(f"{a} ocupat de o sarcină paralelă")
    # agenții de deasupra lui pe scara din agenti.yaml pe care penalizarea sau rutarea adaptivă i-a pus după el
    scara = _g(R).lista(n.get("agenti")) + list(R.sa.get("_rutare_meta", {}).get(lant) or R.cfg["rutare"].get(lant) or [])
    if lista is None and agent in scara:
        sarite += [f"{a} coborât: penalizat (respins în peste jumătate din încercările recente pe {lant})"
                   if R.penalizare(a, lant) else f"{a} coborât de rutarea adaptivă (profilul din jurnale)"
                   for a in ordine[i + 1:] if a in scara[:scara.index(agent)]]
    t = f"poziția {i + 1} în lanțul {lant}"
    if lant == "rapid":
        t += " (înlocuiește un critic prea lent)"
    return t + ("; sărite: " + "; ".join(sarite) if sarite else "")


def diff_plan(inainte, dupa):
    d = "".join(difflib.unified_diff(inainte.splitlines(True), dupa.splitlines(True), "plan înainte", "plan după"))
    return d[:6000]


def evenimente(R):
    """Evenimentele jurnalului (cu cititorul runner-ului: un rând rupt de o oprire bruscă se sare)."""
    return _g(R).evenimente_jurnal(R.gd / "log" / "evenimente.jsonl")


def _intrare(e):
    fel = FEL.get(e["ev"], "critic")
    x = {"t": e["t"], "nod": e["nod"], "fel": fel, "ev": e["ev"]}
    if e["nod"] == "_sistem" and e["ev"] in ("aprobat", "modificari"):
        return {**x, "fel": "critic", "critic": e.get("agent"), "verdict": "APROBAT" if e["ev"] == "aprobat" else
                "MODIFICARI", "fisier": "raspunsuri/_sistem.md", "perspectiva": "sistem"}
    if fel == "rutare":
        motiv = {"start": e.get("rutare"), "predare": e.get("motiv"),
                 "escaladare": e.get("de_la") and f"lucrare respinsă (verificare sau critic): urcă de la {e['de_la']}",
                 "reincercare_varf": "lucrare respinsă; nu mai este disponibil un alt agent și nodul mai are încercări",
                 "preluare": e.get("de_la") and f"{e['de_la']} a căzut ({e.get('motiv')})",
                 "preluare_claude": e.get("de_la") and f"{e['de_la']} a căzut ({e.get('motiv')})",  # jurnale până la 0.3.0
                 "critic_aceeasi_familie": "politica.critic_alt_model: alt model din aceeași familie "
                                           f"({e.get('familie')}) cu builderul {e.get('builder')}",
                 "preluare_in_afara_listei": "preluarea (lista `preluare`) trece peste `doar`",
                 "niciun_agent_disponibil": e.get("motiv") or "toți agenții lanțului sunt excluși sau indisponibili",
                 "fara_credite_api": "politica de cost: fără credite API"}.get(e["ev"])
        return {**x, "agent": e.get("agent") or e.get("de_la") or e.get("critic"), "motiv": motiv or ""}
    if fel == "critic":
        if e["ev"] == "critic_0":
            return {**x, "verdict": "critic: 0", "motiv": e.get("motiv")}
        if e["ev"] == "critic_efectiv":
            return {**x, "critic": e.get("critic"), "perspectiva": e.get("perspectiva"),
                    "verdict": "APROBAT" if e.get("ok") else "MODIFICARI", "nr": e.get("nr"),
                    "pornire": e.get("pornire"), "loc": e.get("loc"), "a_doua_opinie": e.get("a_doua_opinie")}
        if e["ev"] == "a_doua_opinie":
            return {**x, "critic": e.get("critic"), "perspectiva": "a doua opinie",
                    "verdict": e.get("verdict"), "fisier": e.get("fisier"), "nr": e.get("nr"),
                    "pornire": e.get("pornire"), "loc": e.get("loc")}
        return {**x, "critic": e.get("critic"), "perspectiva": e.get("perspectiva"), "fisier": e.get("fisier"),
                "verdict": "APROBAT" if e["ev"] == "critic_aprobat" else "MODIFICARI"}
    return {**x, **{k: v for k, v in e.items() if k not in ("t", "nod", "ev")}}


def contracte_tarzii(R, ev=None):
    """Contracte schimbate care nu au încă o aprobare nouă a consumatorului și a avalului."""
    ev = evenimente(R) if ev is None else ev
    start = R.stare.get("start") or ""
    aprobari, tarzii = {}, {}
    for k, e in enumerate(ev):
        nid = e["nod"]
        if e["ev"] == "aprobat":
            aprobari[nid] = k
        elif (e["ev"] == "contract_schimbat_tarziu" and nid in R.noduri
              and (e.get("rulare_start") == start if "rulare_start" in e else (e.get("t") or "") >= start)):
            producator = e.get("producator") or "?"
            if producator in (R.noduri[nid].get("contract_de_la") or {}):
                tarzii[nid, producator] = k
    rezultat = []
    for (nid, producator), schimbat in tarzii.items():
        aprobare = aprobari.get(nid, -1)
        if aprobare <= schimbat or any(aprobari.get(i, -1) <= aprobare
                                      for i in _g(R).consumatori(R.noduri, {nid})):
            rezultat.append((nid, producator))
    return sorted(rezultat)


def construieste(R):
    ev = evenimente(R)
    # granița versiunii cu audit: prima pornire marcată `audit`; ce e înainte (o rulare reluată după actualizare)
    # e „vechi”: avertisment, nu problemă
    granita = next((k for k, e in enumerate(ev) if e["ev"] == "pornire" and e.get("audit")), len(ev))
    avertismente = []
    if granita == len(ev) and any(s.get("status") == "aprobat" for n_, s in R.stare["noduri"].items()
                                  if n_ in R.noduri):
        avertismente.append("granița de audit lipsește (nicio `pornire` marcată `audit`): toată rularea e tratată ca de "
                            "dinainte de audit, iar lipsurile nodurilor aprobate nu se socotesc probleme")
    alese = [(k, e) for k, e in enumerate(ev) if e["ev"] in FEL or (e["nod"] == "_sistem" and e["ev"] == "modificari")]
    cron = [_intrare(e) for _, e in alese]
    # criticul nu e independent de builder ca familie: omul care semnează trebuie să-l vadă, nu doar în cronologie
    perechi = {}   # un rând pe pereche critic/builder, cu nodurile ei: doar-Claude ar da altfel un rând pe nod
    for _, e in alese:
        if e["ev"] == "critic_aceeasi_familie":
            cheie = (e.get("critic") or "?", e.get("builder") or "?", e.get("familie") or "?")
            perechi.setdefault(cheie, dict())[e["nod"]] = None
    avertismente += [f"critic din aceeași familie ({f}) cu builderul: {c} judecă lucrul lui {b} "
                     f"(noduri: {', '.join(f'`{n}`' for n in noduri)})" for (c, b, f), noduri in perechi.items()]
    # 0.7.4: garanții slăbite din politica „aprobarea o dă Claude” și din criticii scoși: omul care semnează le vede
    if any(e["ev"] == "aprobare_dispecer" for _, e in alese):
        avertismente.append("aprobarea planului a dat-o Claude (dispecerul), nu un om: `rulare.aprobator: claude`")
    if any(e["ev"] == "meta_aprobata_de_dispecer" for _, e in alese):
        avertismente.append("o schimbare a Meta-Agentului peste planul aprobat a aprobat-o Claude (dispecerul), nu un om")
    # oprire prin semnal: un agent rămas neînchis poate lucra și consuma cotă pentru rularea moartă (BUG 05.12.2026)
    neinchise = sum(int(e.get("neinchise") or 0) for _, e in alese if e["ev"] == "oprit_semnal")
    if neinchise:
        avertismente.append(f"la oprirea prin semnal, {neinchise} agenți n-au putut fi închiși: pot lucra încă în "
                            "taburile lor (`rex block ls` / `herdr tab list`)")
    # 0.7.7: o aprobare restabilită la `resume` fără agent (dependențele reaprobate cu aceleași ieșiri)
    pastrate = sorted({e["nod"] for _, e in alese if e["ev"] == "aprobare_pastrata"})
    if pastrate:
        avertismente.append("aprobare păstrată la reluare, fără poartă și critic noi (definiția, ieșirile și intrările "
                            f"neschimbate): {', '.join(f'`{n}`' for n in pastrate)}")
    # doar criticul scăzut explicit sub implicitul tipului: un nod mecanic cu poartă n-a avut niciodată critic
    ce = _g(R).Rulare.critici_efectivi
    fara_critic = [i for i, n in R.noduri.items() if "critic" in n and ce(n) < ce({k: v for k, v in n.items() if k != "critic"})
                   and R.stare["noduri"].get(i, {}).get("status") == "aprobat"]
    if fara_critic:
        avertismente.append("critic scăzut în plan sub implicitul tipului, pe nodurile aprobate: "
                            + ", ".join(f"`{i}`" for i in fara_critic))
    if not getattr(R, "critic_final", True):
        de_ce = ("`critic_final: false` scris în graf.yaml" if getattr(R, "critic_final_oprit_explicit", False)
                 else "oprit de `livrabil_unic`")
        avertismente.append(f"rulare fără critic de sistem: {de_ce}")
    semnate = [{"t": s.get("cand", ""), "nod": "_graf", "fel": "aprobare_umana", "ev": "semnatura",
                "cine": s.get("cine"), "fisiere": len(s.get("hashuri") or {})} for s in _semnaturi_verificate(R)]
    # rândurile fără `prev` sunt dinainte de v0.2.32 (lanțul le primește doar la început): atunci rutarea nu avea motiv
    probleme = [f"{x['t']} `{x['nod']}`: decizie de rutare fără motiv ({x['ev']}, {x.get('agent')})"
                for (k, e), x in zip(alese, cron) if x["fel"] == "rutare" and not x.get("motiv") and "prev" in e
                and k > granita]
    probleme += [f"`{c}`: contract de la `{a}` schimbat după aprobare; consumatorul și avalul trebuie revalidate"
                 for c, a in contracte_tarzii(R, ev)]
    jurnal = R.gd / "log" / "evenimente.jsonl"
    if jurnal.exists():  # lanțul de hash-uri al jurnalului (v0.2.32): un rând modificat, șters sau tăiat se vede
        lant_ok, lant_mesaj = _g(R).verifica_lant(jurnal, R.stare.get("jurnal"))
        if not lant_ok:
            probleme.append(f"jurnalul evenimentelor: {lant_mesaj}")
    pe_nod, aprobari = {}, {}
    for k, e in enumerate(ev):
        nid = e["nod"]
        istoric = pe_nod.setdefault(nid, [])
        if e["ev"] == "aprobat" and (nid != "_sistem" or "iter" in e):
            aprobari[nid] = (k, len(istoric))
        istoric.append(e)
    for r in R.stare.get("jurnal_rupt") or []:  # ancora nepotrivită găsită la o reluare (vezi Rulare.log)
        probleme.append(f"jurnalul evenimentelor, la reluarea din {r.get('t')}: {r.get('mesaj')}")
    noduri, ultim = {}, {}   # ultim: fișier -> (index, sha, nod) la ultima aprobare care îl declară
    for nid, s in R.stare["noduri"].items():
        if nid not in R.noduri or s.get("status") != "aprobat":
            continue
        istoric = pe_nod.get(nid, [])
        aprobare = aprobari.get(nid)
        k, pozitie = aprobare or (len(ev), len(istoric))
        d = {"status": "aprobat", "builder": s.get("agent_final")}
        lipsa = []
        if aprobare is None:
            lipsa.append("aprobare")
        inainte = istoric[:pozitie]
        if not any(e["ev"] == "start" for e in inainte):
            lipsa.append("start")
        porti = [e for e in inainte if e["ev"] == "poarta"]
        d["poarta"] = porti[-1].get("comanda") if porti else None
        if not porti or not porti[-1].get("ok"):
            lipsa.append("poartă trecută")
        elif aprobare:  # aprobarea acoperă ce a verificat poarta: aceeași încercare, aceiași octeți (REPOSITORY_REVIEW.md #2)
            p = porti[-1]
            if "iter" in p and "iter" in ev[k] and p["iter"] != ev[k]["iter"]:
                lipsa.append("poartă trecută la iterația aprobată")
            if "iesiri" in p and "iesiri" in ev[k] and p["iesiri"] != ev[k]["iesiri"]:
                lipsa.append("aceleași ieșiri la poartă și la aprobare")
        d["critic"] = None
        if aprobare and "nr" in ev[k]:
            campuri = ("pornire", "nr", "iter")
            incercare = tuple(ev[k].get(c) for c in campuri)
            crit = [e for e in inainte if e["ev"] in ("critic_efectiv", "critic_0")
                    and tuple(e.get(c) for c in campuri) == incercare]
            if len(crit) == 1 and crit[0]["ev"] == "critic_0":
                d["critic"] = "critic: 0"
            elif crit and all(e.get("ok") is True and e.get("total") == len(crit) for e in crit) \
                    and {e.get("loc") for e in crit} == set(range(len(crit))):
                d["critic"] = ", ".join(e["critic"] for e in crit)
                if ev[k].get("critic_legat") and any(e.get("iesiri") != ev[k].get("iesiri") for e in crit):
                    lipsa.append("aceleași ieșiri la critic și la aprobare")
            else:
                lipsa.append("verdict efectiv favorabil pentru fiecare perspectivă la iterația aprobată")
        else:  # aprobare dintr-un jurnal scris înaintea verdictelor efective
            crit = [e for e in inainte if e["ev"] in ("critic_aprobat", "critic_0")]
            if not crit:
                lipsa.append("critic aprobat sau `critic: 0` declarat")
            else:
                d["critic"] = "critic: 0" if crit[-1]["ev"] == "critic_0" else crit[-1].get("critic")
                if aprobare and crit[-1]["ev"] == "critic_aprobat" and "iter" in ev[k] and crit[-1].get("iter") != ev[k]["iter"]:
                    lipsa.append("critic aprobat la iterația aprobată")
        if aprobare and "iesiri" not in ev[k]:
            lipsa.append("hash-ul ieșirilor la aprobare")
        elif aprobare:  # un fișier numit în `iesiri` (nu folder, nu tipar) trebuie să existe la aprobare (REPOSITORY_REVIEW.md #3)
            lipsa += [f"ieșirea declarată `{x}` la aprobare (lipsă sau ilizibilă)"
                      for x in iesiri_numite(R, R.noduri.get(nid, {}))
                      if x.casefold() not in {y.casefold() for y in (ev[k].get("iesiri") or {})}]  # hash-ul ia numele real (casefold)
        if aprobare:
            if "definitie" in ev[k] and ev[k]["definitie"] != _g(R).amprenta(R.noduri.get(nid)):
                lipsa.append("aprobare pentru definiția efectivă a nodului")
            d["aprobat"] = ev[k]["t"]
            iesiri, vechi = ev[k].get("iesiri"), "iesiri" not in ev[k] and k < granita
            if vechi:  # aprobat de o versiune fără hash-uri: se iau cele de acum, marcate „vechi”
                iesiri = hash_iesiri(R, R.noduri.get(nid, {}))
            for rel, h in (iesiri or {}).items():
                if rel not in ultim or ultim[rel][0] < k:
                    ultim[rel] = (k, h, nid, vechi)
        # un strat de verificare care nu a judecat nimic la iterația aprobată nu e o problemă, dar omul care semnează
        # trebuie să-l vadă
        for strat in ("formal_", "mutanti_"):  # ultimul rezultat al stratului înaintea aprobării
            e = next((e for e in reversed(inainte) if e["ev"].startswith(strat)
                      and e["ev"] not in ("formal_scris", "formal_inghetat", "formal_dezghetat")), None)
            if aprobare and e and e["ev"] in ("formal_fara_proprietati", "formal_fara_agent", "mutanti_sariti"):
                avertismente.append(f"`{nid}`: {e['ev'].replace('_', ' ')}" + (f" ({e['motiv']})" if e.get("motiv") else ""))
        e = next((e for e in reversed(inainte) if e["ev"] == "critici_insuficienti"), None)
        if aprobare and e and "nr" in ev[k] and (e.get("pornire"), e.get("nr"), e.get("iter")) == tuple(
                ev[k].get(c) for c in ("pornire", "nr", "iter")):  # garanție slăbită la iterația aprobată
            avertismente.append(f"`{nid}`: {e['ceruti']} critici ceruți, doar {e['disponibili']} "
                                f"{'disponibil' if e['disponibili'] == 1 else 'disponibili'}: aprobat pe verdictele date")
        if lipsa and aprobare and k < granita:
            avertismente.append(f"`{nid}`: aprobat dinainte de audit (lipsește {', '.join(lipsa)})")
            lipsa = []
        if lipsa:
            probleme.append(f"`{nid}`: lanț incomplet, lipsește {', '.join(lipsa)}")
        d["lipsa"] = lipsa
        noduri[nid] = d
    for rel, (_, h, nid, _v) in sorted(ultim.items()):
        f = R.dir / rel
        if not f.is_file():
            probleme.append(f"{rel}: șters după aprobare (aprobat la nodul `{nid}`)")
        elif sha256(f) != h:
            probleme.append(f"{rel}: schimbat după aprobare (aprobat la nodul `{nid}`)")
    g = _g(R)
    rez = R.dir / "REZUMAT.md"  # rezumatul comprimat al dispecerului: o formă greșită e de văzut, nu blochează auditul
    if rez.is_file():
        avertismente += [f"REZUMAT.md: {p}" for p in g.probleme_rezumat(g.citeste_text(rez), R.dir)]
    reguli = [{"fisier": f.name, "sha256": sha256(f)} for f in sorted((g.SKILL / "templates").glob("reguli_*.md"))]
    # nodurile care nu s-au încheiat cu bine, cu cauza din stare.json (`cauza`), și iterațiile care au ignorat feedbackul
    esuate = {i: {"status": s["status"], "cauza": s.get("cauza")} for i, s in R.stare["noduri"].items()
              if s.get("status") in ("esuat", "blocat")}
    ignorat = {}
    for e in ev:
        if e["ev"] == "feedback_ignorat":
            ignorat[e["nod"]] = ignorat.get(e["nod"], 0) + 1
    return {"rulare": R.nume, "generat": g.acum(), "complet": not probleme, "probleme": probleme,
            "avertismente": avertismente, "noduri": noduri, "esuate": esuate, "feedback_ignorat": ignorat,
            "aprobate": {rel: {"sha256": h, "nod": nid, "vechi": v} for rel, (_, h, nid, v) in sorted(ultim.items())},
            "cronologie": sorted(cron + semnate, key=lambda x: x["t"]), "reguli": reguli, "reguli_meta": R.stare.get("reguli_meta", [])}


def _detalii(x):
    if x["fel"] == "rutare":
        return f"{_md(x.get('agent') or '-')}: {_md(x['motiv']) if x.get('motiv') else '**FĂRĂ MOTIV**'}"
    if x["fel"] == "verificare" and x["ev"] == "poarta":
        return (f"`{_md(x.get('comanda') or '(fără comandă)')}` exit {x.get('exit')}, {x.get('durata')} s, "
                f"ieșiri {', '.join(f'{_md(k)} {v[:12]}' for k, v in (x.get('iesiri') or {}).items()) or '-'}")
    if x["fel"] == "critic":
        revizuit = " (după a doua opinie)" if x.get("a_doua_opinie") else ""
        if x["ev"] == "critic_efectiv":  # rezumatul iterației, nu încă un verdict al aceluiași critic
            revizuit = f" (verdict efectiv){revizuit}"
        return (f"{_md(x.get('critic') or '-')} ({_md(x.get('perspectiva') or '-')}): "
                f"{x['verdict']}{revizuit} {_md(x.get('fisier') or '')}")
    if x["ev"] == "meta_plan":
        return "diff de plan:\n\n```diff\n" + _md_bloc(x.get("diff") or "") + "\n```\n"
    rest = {k: v for k, v in x.items() if k not in ("t", "nod", "fel", "ev")}
    nume = f"{x['ev']}: " if x["ev"] in ("feedback_ignorat", "buget_80", "buget_epuizat") else ""
    return nume + _md(json.dumps(rest, ensure_ascii=False)[:400])


def text_audit(a):
    L = [f"# Audit — {a['rulare']}", "", f"Generat {a['generat']}. Complet: **{'da' if a['complet'] else 'NU'}**."]
    if a["probleme"]:
        L += ["", "## Probleme"] + [f"- {_md(p)}" for p in a["probleme"]]
    if a.get("avertismente"):
        L += ["", "## Avertismente"] + [f"- {_md(p)}" for p in a["avertismente"]]
    L += ["", "## Noduri aprobate", "| nod | builder | poartă | critic | aprobat | lipsește |", "|---|---|---|---|---|---|"]
    L += [f"| {_md(i)} | {_md(d.get('builder'))} | `{_md(d.get('poarta'))}` | {_md(d.get('critic'))} | "
          f"{d.get('aprobat', '-')} | {', '.join(d['lipsa']) or '-'} |" for i, d in a["noduri"].items()]
    if a.get("esuate"):
        L += ["", "## Noduri eșuate sau blocate", "| nod | status | cauza |", "|---|---|---|"]
        L += [f"| {_md(i)} | {d['status']} | {_md(d.get('cauza') or 'necunoscută')} |" for i, d in a["esuate"].items()]
    if a.get("feedback_ignorat"):
        L += ["", "## Feedback ignorat (ieșiri neschimbate după o iterație respinsă)"]
        L += [f"- {_md(i)}: {k}" for i, k in a["feedback_ignorat"].items()]
    L += ["", "## Cronologie", "| ora | nod | fel | detalii |", "|---|---|---|---|"]
    for x in a["cronologie"]:
        det = _detalii(x)
        if "\n" in det:
            L += [f"| {x['t']} | {_md(x['nod'])} | {x['fel']} | vezi mai jos |", "", det, "",
                  "| ora | nod | fel | detalii |", "|---|---|---|---|"]
        else:
            L.append(f"| {x['t']} | {_md(x['nod'])} | {x['fel']} | {det} |")
    L += ["", "## Reguli aplicate (șabloanele din briefuri)"] + [f"- {r['fisier']}: {r['sha256'][:16]}" for r in a["reguli"]]
    L += [f"- scrisă de Meta-Agent în reguli_{_md(r.get('rol'))}.md: {_md(str(r.get('regula'))[:160])}" for r in a["reguli_meta"]]
    if a.get("auditor"):
        au = a["auditor"]
        L += ["", f"## Auditor: {au['agent']}", "Anomalii: " + ("da" if au["anomalii"] else "niciuna"), "", au["text"]]
    return "\n".join(L) + "\n"


def scrie_audit(R, auditor=None):
    a = construieste(R)
    vechi = R.gd / "audit.json"
    if auditor is None and vechi.exists():
        try:
            auditor = json.loads(vechi.read_text(encoding="utf-8")).get("auditor")
        except ValueError:
            auditor = None
    if auditor:
        a["auditor"] = auditor
    (R.gd / "audit.json").write_text(json.dumps(a, indent=1, ensure_ascii=False), encoding="utf-8")
    (R.gd / "audit.md").write_text(text_audit(a), encoding="utf-8")
    return a


def ruleaza_auditorul(R):
    """Agentul auditor: lanțul `judecata`, alt agent decât builderii (și, fără `critic_alt_model`, altă familie)."""
    g = _g(R)
    builderi = ({s.get("agent_final") for s in R.stare["noduri"].values()}
                | {e.get("agent") for e in evenimente(R) if e["ev"] == "start" and e["nod"] in R.noduri}) & set(R.cfg["agenti"])
    rc, gc, bc = R.gd / "raspunsuri" / "_audit.md", R.semn("_audit"), R.gd / "briefs" / "_audit.md"
    if rc.exists():
        rc.rename(rc.with_name(f"_audit.{len(list(rc.parent.glob('_audit*')))}.md"))
    g.scrie_pentru_agenti(bc, R.sablon("brief_audit.md", RULARE=R.nume, DIR=R.dir, AUDIT=R.gd / "audit.md",
                                       JURNAL=R.gd / "log" / "evenimente.jsonl", RASPUNS=rc, GATA=gc,
                                       PE_WINDOWS=R.pe_windows()))
    n = {"id": "_audit", "tip": "judecata", "brief": "Auditul deciziilor rulării."}
    cs = R.executa("_audit", n, "judecata", bc, gc, exclude=builderi,
                   fara_familii=R.familii_critic({R.familie(a) for a in builderi}))
    if not cs:
        R.log("_audit", "auditor", agent=None, anomalii=None)
        return None
    R.elibereaza(cs[2])
    text = g.citeste_text(rc) if rc.exists() else "ANOMALII\n- auditorul nu a scris răspunsul"
    prima = next((g.fara_diacritice(l.strip().lstrip("#*> ")).upper() for l in text.splitlines() if l.strip()), "")
    anomalii = not prima.startswith("FARA_ANOMALII")
    R.log("_audit", "auditor", agent=cs[0], anomalii=anomalii, fisier=g.cale(rc))
    return {"agent": cs[0], "anomalii": anomalii, "fisier": g.cale(rc), "text": text.strip()[:6000]}


def final(R, toate):
    """La finalul rulării: auditul, auditorul și responsabilitatea. `exit 0` cere un audit complet. O excepție nu
    oprește rularea (urmează retro-ul): se notează `audit_eroare`, iar rularea iese cu 2."""
    try:
        return _final(R, toate)
    except Exception as e:
        R.log("_audit", "audit_eroare", err=repr(e)[:300])
        return False


def _final(R, toate):
    a = scrie_audit(R)
    if R.automat.get("auditor", True) and a["noduri"]:
        au = ruleaza_auditorul(R)
        if au:
            a = scrie_audit(R, au)
    scrie_responsabilitate(R, a)
    if not a["complet"]:
        R.log("_audit", "audit_incomplet", probleme=a["probleme"][:20])
        return False
    return toate


# ---------- responsabilitate ----------
_LICENTE = None


def licenta_py(nume):
    global _LICENTE
    if _LICENTE is None:
        _LICENTE = {}
        for d in importlib.metadata.distributions():
            md = d.metadata
            cheie = re.sub(r"[-_.]+", "-", md.get("Name") or "").lower()
            lic = md.get("License-Expression") or md.get("License") or ""
            if not lic or lic.upper() == "UNKNOWN" or len(lic) > 80:
                lic = next((c.split("::")[-1].strip() for c in md.get_all("Classifier") or []
                            if c.startswith("License ::")), lic if lic and len(lic) <= 80 and lic.upper() != "UNKNOWN" else "")
            _LICENTE.setdefault(cheie, lic or None)
    return _LICENTE.get(re.sub(r"[-_.]+", "-", nume).lower())


def licenta_npm(R, nume):
    f = R.dir / "node_modules" / nume / "package.json"
    try:
        lic = json.loads(f.read_text(encoding="utf-8")).get("license")
        return lic if isinstance(lic, str) and lic else None
    except (OSError, ValueError):
        return None


def dependente(R, livrabile):
    """Dependențele declarate în livrabile (requirements*.txt, pyproject.toml, package.json), cu licența din
    metadatele locale (pip / node_modules). Necunoscută = semnalată."""
    rez = []
    for rel in livrabile:
        f, nume = R.dir / rel, Path(rel).name
        try:
            text = f.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        pip, npm = [], []
        if re.fullmatch(r"requirements.*\.txt", nume):
            for l in text.splitlines():
                l = l.split("#")[0].strip()
                m = re.match(r"[A-Za-z0-9][A-Za-z0-9._-]*", l)
                if m and not l.startswith("-"):
                    pip.append(m[0])
        elif nume == "pyproject.toml" and tomllib:
            try:
                d = tomllib.loads(text)
                pip += [re.match(r"[A-Za-z0-9][A-Za-z0-9._-]*", x)[0] for x in d.get("project", {}).get("dependencies", [])
                        if re.match(r"[A-Za-z0-9]", x)]
            except ValueError:
                pass
        elif nume == "package.json":
            try:
                d = json.loads(text)
                npm += list(d.get("dependencies") or {}) + list(d.get("devDependencies") or {})
            except ValueError:
                pass
        rez += [{"nume": p, "ecosistem": "pip", "declarat_in": rel, "licenta": licenta_py(p)} for p in pip]
        rez += [{"nume": p, "ecosistem": "npm", "declarat_in": rel, "licenta": licenta_npm(R, p)} for p in npm]
    for d in rez:
        d["semnalat"] = d["licenta"] is None
    return rez


def _cnp_valid(s):
    luna, zi = int(s[3:5]), int(s[5:7])
    if not (1 <= luna <= 12 and 1 <= zi <= 31):
        return False
    c = sum(int(a) * int(b) for a, b in zip(s[:12], "279146358279")) % 11
    return (1 if c == 10 else c) == int(s[12])


# un hash hex complet (MD5, SHA-1, SHA-256: cel puțin 32 de caractere hex, ca token întreg) nu e telefon și nici CNP,
# oriunde stă: în proveniență, în jurnal (`"h": …`), într-un livrabil, și cu `0x` sau `id_` lipit în față; un șir numai
# de cifre nu ascundea nimic oricum. Limită: un telefon lipit direct de peste 20 de litere hex dispare odată cu „hash-ul”
# un token care începe cu cifră imediat după `cifră/`, `cifră-` sau `cifră.` continuă un număr (`0722123456/2026…`,
# unde anul după bară scoate numărul din telefoane), nu e un hash separat
_HASH_HEX = re.compile(r"(?<![^\W_])(?!(?<=\d[/.-])\d)(?:0[xX])?[0-9a-fA-F]{32,}(?![^\W_])")


def fara_hashuri(text):
    """Hash-urile hex complete, înlocuite cu spații de aceeași lungime: pozițiile, deci și liniile, rămân aceleași."""
    return _HASH_HEX.sub(lambda m: " " * len(m[0]), text)


def gdpr(text, rel):
    """Date personale aparente: e-mail, telefon, CNP (IBAN nu e căutat). Doar euristic și local; nimic nu pleacă din
    mașină, iar rezultatul are valoarea mascată (primele 2 și ultimele 2 caractere), fișierul și linia."""
    def g(fel, m):  # valoarea brută nu iese din funcție: doar forma mascată, fișierul și linia
        return {"fisier": rel, "linie": text.count("\n", 0, m.start()) + 1, "fel": fel, "valoare": _masca(m[0])}
    rez = [g("e-mail", m) for m in EMAIL.finditer(text) if not EMAIL_REZERVAT.search(m[0])]
    fara = fara_hashuri(text)
    rez += [g("telefon", m) for m in TELEFON.finditer(fara)]
    rez += [g("CNP", m) for m in CNP.finditer(fara) if _cnp_valid(m[0])]
    return rez


def _text(f):
    try:
        if f.stat().st_size > 2_000_000:
            return None
        b = f.read_bytes()
    except OSError:
        return None
    if b"\0" in b[:8192]:
        return None
    return b.decode("utf-8", errors="replace")


class SemnaturiStricate(ValueError):
    """`semnaturi.json` nu e o listă de semnături cu câmpurile cerute: nu se tratează ca listă goală."""


_CAMPURI = {"cine": str, "cand": str, "utilizator": str, "hashuri": dict, "jurnal": str, "audit_sha": str,
            "audit_complet": bool, "hmac": str}


def semnaturi(R):
    f = R.gd / "semnaturi.json"
    if not f.exists():
        return []
    try:
        sem = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise SemnaturiStricate(f"semnaturi.json nu se poate citi ({e.__class__.__name__}): îl repară omul, nu se suprascrie")
    if not isinstance(sem, list):
        raise SemnaturiStricate("semnaturi.json nu e o listă")
    for k, x in enumerate(sem, 1):
        rau = [c for c, t in _CAMPURI.items() if not isinstance(x, dict) or not isinstance(x.get(c), t)]
        if rau:
            raise SemnaturiStricate(f"semnaturi.json: intrarea {k} nu are câmpurile cerute ({', '.join(rau)})")
    return sem


def _semnaturi_verificate(R):
    """Doar semnăturile cu HMAC corect intră în cronologia auditului: o intrare scrisă de un agent în
    `semnaturi.json` nu apare acolo ca aprobare umană (auditorul-agent citește `audit.md`)."""
    cheie = _cheie()
    return [s for s in _semnaturi_sigure(R) if cheie is not None and _hmac_corect(cheie, s)]


def _semnaturi_sigure(R):
    try:
        return semnaturi(R)
    except SemnaturiStricate:
        return []


def _hmac_corect(cheie, s):
    """HMAC-ul semnăturii, comparat în timp constant; orice formă nepotrivită (de exemplu caractere non-ASCII, scrise
    de un agent ca să blocheze documentul) e „HMAC incorect”, nu o excepție. `audit_sha` intră în HMAC doar ca
    informație: `audit.json` se poate rescrie legitim după semnare (un audit reluat), deci nu se compară cu fișierul."""
    try:
        return hmac.compare_digest(_hmac(cheie, s).encode("ascii"), str(s["hmac"]).encode("ascii"))
    except (UnicodeEncodeError, KeyError, TypeError, ValueError):
        return False


def _cale_cheie():
    return Path(os.environ.get("SUPERBORIS_CHEIE_SEMNATURA") or Path.home() / ".claude" / "superboris" / "semnatura.key")


def _cheie(creeaza=False):
    """Cheia HMAC (32 de octeți), în afara folderului rulării. Creată doar la semnare, cu 0600."""
    f = _cale_cheie()
    if not f.exists() and creeaza:
        f.parent.mkdir(parents=True, exist_ok=True)
        try:
            fd = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            pass
        else:
            with os.fdopen(fd, "wb") as x:
                x.write(secrets.token_bytes(32))
    try:
        k = f.read_bytes()
    except OSError:
        return None
    return k if len(k) >= 16 else None


def _hmac(cheie, x):
    corp = {c: x[c] for c in ("cine", "cand", "utilizator", "hashuri", "jurnal", "audit_sha", "audit_complet")}
    return hmac.new(cheie, json.dumps(corp, sort_keys=True, ensure_ascii=False).encode("utf-8"), hashlib.sha256).hexdigest()


def _hashuri_jurnal(R):
    """Hash-urile tuturor rândurilor jurnalului (plus ZERO, ancora unui jurnal gol)."""
    g = _g(R)
    f = R.gd / "log" / "evenimente.jsonl"
    return {g.ZERO} | ({g.hash_rand(l) for l in g.randuri_jurnal(f)} if f.exists() else set())


def _cine_invalid(cine):
    if not cine:
        return "lipsește numele sau rolul celui care acceptă"
    if len(cine) > 80:
        return "numele sau rolul are peste 80 de caractere"
    if any(c in cine for c in "\n\r`|") or cine.startswith("#"):
        return "numele sau rolul nu poate conține linii noi, backtick, `|` și nici să înceapă cu `#`"
    return None


def construieste_responsabilitate(R, a=None):
    a = a or construieste(R)
    g, ev = _g(R), evenimente(R)
    livrabile = []
    for rel, x in a["aprobate"].items():
        nid, f = x["nod"], R.dir / rel
        if not f.is_file():
            continue
        n, s = R.noduri.get(nid, {}), R.stare["noduri"].get(nid, {})
        agent = s.get("agent_final")
        c = R.cfg["agenti"].get(agent, {})
        cerinte = [str(x) for x in g.lista(n.get("cerinte"))] or sorted(set(re.findall(r"\bR\d+\b", str(n.get("brief", "")))))
        dovezi = []
        for e in ev:
            if e["nod"] != nid:
                continue
            if e["ev"] == "poarta" and e.get("ok"):
                dovezi.append(f"poarta `{e.get('comanda') or '(fără comandă)'}` exit {e.get('exit')} la {e['t']}")
            elif e["ev"] == "critic_aprobat":
                dovezi.append(f"critic {e.get('critic')} ({e.get('perspectiva')}): APROBAT, {e.get('fisier')}")
            elif e["ev"] in ("formal_trecut", "mutanti_trecut"):
                dovezi.append(e["ev"].replace("_", " ") + (f", scor {e.get('scor')}" if "scor" in e else ""))
        dovezi += [f"lista de verificare {g.cale(f)}" for f in sorted((R.gd / "liste").glob(f"{nid}.critic*.md"))]
        livrabile.append({"fisier": rel, "sha256": sha256(f), "nod": nid, "vechi": bool(x.get("vechi")),
                          "cerinte": cerinte, "dovezi": dovezi,
                          "produs_de": {"agent": agent, "model": c.get("model") or agent,
                                        "furnizor": R.familie(agent) if agent in R.cfg["agenti"] else None,
                                        "plata": c.get("plata", "abonament")}})
    # contribuții pe care jurnalul nu le vede (ex. Claude preia manual o iterație): _graf/contributii.json,
    # [{"fisier", "agent", "motiv"}]; o intrare pe un fișier care nu e livrabil rămâne vizibilă, nu dispare
    try:
        contrib = json.loads((R.gd / "contributii.json").read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):  # scris de mână: un JSON stricat nu oprește responsabilitatea
        contrib = []
    contrib = [c for c in contrib if isinstance(c, dict) and "fisier" in c and "agent" in c] if isinstance(contrib, list) else []
    dupa_fisier = {x["fisier"]: x for x in livrabile}
    for c in contrib:
        ag = c["agent"]
        if c["fisier"] in dupa_fisier:
            d = R.cfg["agenti"].get(ag, {})
            dupa_fisier[c["fisier"]].setdefault("contributii", []).append(
                {"agent": ag, "model": d.get("model") or ag, "furnizor": R.familie(ag) if ag in R.cfg["agenti"] else None,
                 "plata": d.get("plata", "abonament"), "motiv": c.get("motiv", "")})
    contrib_orfane = [c for c in contrib if c["fisier"] not in dupa_fisier]
    texte = {x["fisier"]: _text(R.dir / x["fisier"]) for x in livrabile}
    secrete = sorted(rel for rel, t in texte.items() if t and R.SECRET.search(t))
    date = [d for rel, t in texte.items() if t for d in gdpr(t, rel)]
    eroare = None
    try:
        sem = semnaturi(R)
    except SemnaturiStricate as e:
        sem, eroare = [], str(e)
    acum_h = {x["fisier"]: x["sha256"] for x in livrabile}
    ultima = sem[-1] if sem else None
    if ultima:
        diferite = sorted(k for k in set(acum_h) | set(ultima["hashuri"]) if acum_h.get(k) != ultima["hashuri"].get(k))
        motive = []
        cheie = _cheie()
        if cheie is None:
            motive.append("cheia semnăturii lipsește: HMAC-ul nu se poate verifica")
        elif not _hmac_corect(cheie, ultima):
            motive.append("HMAC incorect: semnătura nu a fost dată de `graf.py semneaza` cu cheia acestei mașini sau a fost schimbată")
        if diferite:
            motive.append("hash-urile livrabilelor s-au schimbat după semnătură")
        if not acum_h:
            motive.append("semnătura nu acoperă niciun livrabil")
        if ultima["jurnal"] not in _hashuri_jurnal(R):
            motive.append("hash-ul jurnalului ancorat la semnare nu mai e în lanțul de acum (jurnal rescris sau tăiat)")
        if not ultima["audit_complet"]:
            motive.append("semnătura a fost dată pe un audit incomplet")
        ultima = {**ultima, "valabila": not motive, "neacoperite": diferite, "motive": motive}
    return {"rulare": R.nume, "generat": g.acum(), "audit_complet": a["complet"], "livrabile": livrabile,
            "dependente": dependente(R, list(acum_h)), "secrete": secrete, "gdpr": date,
            "contributii_orfane": contrib_orfane,
            "declaratie_ai": DECLARATIE, "semnatura": ultima, "semnaturi": len(sem), "eroare_semnaturi": eroare}


def text_responsabilitate(r):
    L = [f"# Responsabilitate — {r['rulare']}", "", f"Generat {r['generat']}. Audit complet: "
         f"**{'da' if r['audit_complet'] else 'NU'}** (`audit.md`).", "", "## Livrabile",
         "| fișier | sha256 | produs de | model | furnizor | plată | cerințe |", "|---|---|---|---|---|---|---|"]
    for x in r["livrabile"]:
        p = x["produs_de"]
        L.append(f"| {_md(x['fisier'])}{' (aprobat înainte de audit)' if x.get('vechi') else ''} | `{x['sha256'][:16]}` | "
                 f"{_md(p['agent'])} | {_md(p['model'])} | {_md(p['furnizor'])} | {_md(p['plata'])} | "
                 f"{_md(', '.join(x['cerinte'])) or '(nedeclarate)'} |")
    cu = [x for x in r["livrabile"] if x.get("contributii")]
    if cu or r.get("contributii_orfane"):
        L += ["", "### Contribuții în afara buclei (`contributii.json`)"]
        L += [f"- `{_md(x['fisier'])}`: {_md(c['agent'])} ({_md(c['model'])}, {_md(c['furnizor'])}, {_md(c['plata'])}), "
              f"{_md(c['motiv'])}" for x in cu for c in x["contributii"]]
        L += [f"- **`{_md(c['fisier'])}` nu e livrabil**: intrarea ({_md(c['agent'])}, {_md(c.get('motiv', ''))}) "
              "nu se atașează nicăieri" for c in r.get("contributii_orfane", [])]
    L += ["", "### Dovezi"]
    for x in r["livrabile"]:
        L += [f"- `{_md(x['fisier'])}` (nodul `{_md(x['nod'])}`):"] + [f"  - {_md(d)}" for d in x["dovezi"] or ["(niciuna)"]]
    L += ["", "## Dependențe declarate și licențe"]
    L += [f"- {_md(d['nume'])} ({d['ecosistem']}, din {_md(d['declarat_in'])}): "
          + (_md(d["licenta"]) if d["licenta"] else "**licență necunoscută: de verificat înainte de livrare**")
          for d in r["dependente"]] or ["- niciuna declarată în livrabile"]
    L += ["", "## Scanerul de secrete", "- " + (_md(", ".join(r["secrete"])) + ": arată a secret" if r["secrete"] else "nimic găsit")]
    L += ["", "## Semnale GDPR (euristic, local; nimic nu a fost trimis în afară)"]
    L += [f"- {_md(d['fisier'])}, linia {d['linie']}: {d['fel']} `{_md(d['valoare'])}` (mascat)" for d in r["gdpr"]] or ["- niciunul"]
    L += ["", "## Declarație de conținut generat de AI", DECLARATIE, "", "## Acceptare umană"]
    s = r["semnatura"]
    if r.get("eroare_semnaturi"):
        L.append(f"- **Eroare în semnaturi.json**: {_md(r['eroare_semnaturi'])}")
    if not s:
        L.append("- **Nesemnat.** Acceptarea: `graf.py semneaza <graf.yaml> \"<nume sau rol>\"`.")
    else:
        L.append(f"- Semnat de **{_md(s['cine'])}** ({_md(s['utilizator'])}) la {_md(s['cand'])}, pentru {len(s['hashuri'])} fișiere.")
        L.append("- Semnătura e valabilă și acoperă livrabilele de acum." if s["valabila"] else
                 f"- **Semnătura nu e valabilă**: {_md('; '.join(s['motive']))}"
                 + (f" ({_md(', '.join(s['neacoperite']))})" if s["neacoperite"] else "") + ".")
        L.append("- Responsabilitatea pentru livrare rămâne a omului care semnează.")
    return "\n".join(L) + "\n"


def scrie_responsabilitate(R, a=None):
    r = construieste_responsabilitate(R, a)
    (R.gd / "responsabilitate.json").write_text(json.dumps(r, indent=1, ensure_ascii=False), encoding="utf-8")
    (R.gd / "responsabilitate.md").write_text(text_responsabilitate(r), encoding="utf-8")
    return r


def text_retro(R):
    """Secțiunea „Verificare automată” din retro.md."""
    g = _g(R)
    L = ["\n## Verificare automată"]
    try:
        a = json.loads((R.gd / "audit.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return L + ["- auditul nu a fost scris"]
    L.append(f"- audit: {'complet' if a['complet'] else 'INCOMPLET'} (`{g.cale(R.gd / 'audit.md')}`)")
    L += [f"  - {p}" for p in a["probleme"][:20]]
    ev = evenimente(R)
    for nume, eticheta in (("formal_picat", "proprietăți formale picate"), ("mutanti_sub_prag", "teste sub pragul mutanților")):
        k = [e["nod"] for e in ev if e["ev"] == nume]
        if k:
            L.append(f"- {eticheta}: {', '.join(sorted(set(k)))} ({len(k)} respingeri)")
    au = a.get("auditor")
    if au:
        L.append(f"- auditor {au['agent']}: {'anomalii' if au['anomalii'] else 'fără anomalii'} ({au['fisier']})")
        if au["anomalii"]:
            L += [f"  > {l}" for l in au["text"].splitlines()[:20]]
    try:
        r = json.loads((R.gd / "responsabilitate.json").read_text(encoding="utf-8"))
        semnale = sum(d["semnalat"] for d in r["dependente"]) + len(r["gdpr"]) + len(r["secrete"])
        L.append(f"- responsabilitate: `{g.cale(R.gd / 'responsabilitate.md')}`, {semnale} semnale; acceptarea ta: "
                 f"`graf.py semneaza {g.cale(R.gfile)} \"<nume sau rol>\"`")
    except (OSError, ValueError):
        pass
    return L


# ---------- linia de comandă ----------
def cli(cmd, a, g):
    if not a or (cmd == "semneaza") != (len(a) == 2) or len(a) > 2:
        return g.__doc__
    R = g.Rulare(a[0], resume=True, descopera=False, reia=False)
    if cmd == "audit":
        x = scrie_audit(R)
        print(f"audit {'complet' if x['complet'] else 'INCOMPLET'}: {g.cale(R.gd / 'audit.md')}")
        for p in x["probleme"]:
            print(f"- {p}")
        return 0 if x["complet"] else 1
    if cmd == "semneaza":
        cine = a[1].strip()
        eroare = _cine_invalid(cine)
        if eroare:
            print(f"semneaza: {eroare}", file=sys.stderr)
            return 2
        if not R.stare.get("final"):  # alt proces ar scrie în același jurnal: lanțul de hash-uri s-ar rupe
            return "semneaza: rularea nu s-a încheiat (lipsește `final` în stare.json); semnează după final"
        try:
            vechi = semnaturi(R)
        except SemnaturiStricate as e:
            print(f"semneaza: {e}", file=sys.stderr)
            return 2
        try:
            cheie = _cheie(creeaza=True)
        except OSError as e:
            cheie = None
            print(f"semneaza: cheia nu se poate crea ({e})", file=sys.stderr)
        if cheie is None:
            print(f"semneaza: lipsește o cheie utilizabilă la {_cale_cheie()}", file=sys.stderr)
            return 2
        x = scrie_audit(R)
        r = construieste_responsabilitate(R, x)
        intrare = {"cine": cine, "cand": g.acum(), "utilizator": getpass.getuser(), "audit_complet": x["complet"],
                   "hashuri": {l["fisier"]: l["sha256"] for l in r["livrabile"]},
                   "jurnal": g.capat_jurnal(R.gd / "log" / "evenimente.jsonl")["h"],
                   "audit_sha": sha256(R.gd / "audit.json")}
        sem = vechi + [{**intrare, "hmac": _hmac(cheie, intrare)}]
        (R.gd / "semnaturi.json").write_text(json.dumps(sem, indent=1, ensure_ascii=False), encoding="utf-8")
        # semnătura stă în semnaturi.json, nu în jurnal: alt proces nu are voie să scrie în lanțul rulării
        scrie_responsabilitate(R, x)
        print(f"semnat de {cine}: {len(sem[-1]['hashuri'])} fișiere; {g.cale(R.gd / 'responsabilitate.md')}")
        if not x["complet"]:
            print("ATENȚIE: auditul e incomplet; semnătura nu face livrarea valabilă, nici după ce auditul se completează.")
        if not sem[-1]["hashuri"]:
            print("ATENȚIE: nu există livrabile aprobate; o semnătură pe zero livrabile nu e valabilă.")
        return 0
    x = scrie_audit(R)
    r = scrie_responsabilitate(R, x)
    s = r["semnatura"]
    motive = ([] if x["complet"] else ["auditul e incomplet: " + "; ".join(x["probleme"][:10])])
    if r["eroare_semnaturi"]:
        motive.append(r["eroare_semnaturi"])
    elif not s:
        motive.append("nesemnat: `graf.py semneaza <graf.yaml> \"<nume sau rol>\"`")
    elif not s["valabila"]:
        motive.append(f"semnătura lui {s['cine']} nu e valabilă: " + "; ".join(s["motive"])
                      + (f" ({', '.join(s['neacoperite'])})" if s["neacoperite"] else ""))
    print(f"responsabilitate: {g.cale(R.gd / 'responsabilitate.md')}")
    for m in motive:
        print(f"- {m}")
    return 0 if not motive else 1
