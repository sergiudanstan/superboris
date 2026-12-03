"""Banca de evaluare a lui graf.py: sarcini de referință mici, rulate ca o rulare obișnuită și judecate de o poartă
de acceptare independentă de verificarea nodului. Fiecare rulare lasă un rând în `graf/bench/istoric.jsonl`;
`compara` pune ultima versiune lângă cea anterioară și iese cu 1 la regresie.

  graf.py bench run [--sarcina X] [--repeta N] [--dir D] [--istoric F]   rulează sarcinile (toate sau X), fiecare de N ori
                                                                         (implicit 1), cu agenți reali: consumă cotă
  graf.py bench ablatie [--sarcina X] [--componenta C] [--repeta N] [--completa] [--dir D] [--istoric F]
                                                            aceleași sarcini cu câte o componentă oprită (rânduri cu `ablatie: C`)
  graf.py bench compara [--fata-de VERSIUNE] [--istoric F]  exit 0 fără regresie, 1 la regresie, 2 fără date
  graf.py bench experiment --a lant --b adaptiv [--sarcina X] [--repeta N]   A/B între strategii (`STRATEGII`), cotă reală
  graf.py bench compara --experiment A B [--istoric F]      exit 0 = se promovează B (prin PR), 1 = rămâne A, 2 = date puține
  graf.py bench compara --ablatie [--versiune V] [--istoric F]  raport pe componentă față de varianta completă (exit 0, 2 fără date)

Pragul de zgomot (agenții nu sunt deterministi, deci o singură rulare nu dovedește o regresie):
  acceptare: regresie doar dacă rata nouă < 0,5 ȘI scăderea ratei > 1/n_min (n_min = rulările părții mai mici). O rulare
    căzută din n e deci zgomot, nu regresie. Cu n_min = 1 nu se poate măsura zgomotul: rămâne regula veche (trecea, pică).
    Fisher exact ar fi mai riguros, dar cu n de 1–5 nu declară niciodată nimic; pragul de mai sus e simplu și conservator.
  timp: regresie doar dacă mediana nouă > 1,5 × cea veche ȘI, când ambele părți au n >= 3, cuartila inferioară a celei noi
    depășește cuartila superioară a celei vechi (intervalele interquartile nu se suprapun). Cu n < 3: regula veche + „n mic”.

`--istoric F` înlocuiește `graf/bench/istoric.jsonl`: un worktree și copia instalată pot scrie în același istoric.
"""
import copy
import datetime as dt
import json
import os
import re
import statistics
import subprocess
import sys
from pathlib import Path

import yaml

BENCH = Path(__file__).resolve().parent.parent / "bench"
ISTORIC = BENCH / "istoric.jsonl"
PLUGIN = Path(__file__).resolve().parents[2] / "superboris" / ".claude-plugin" / "plugin.json"
PRAG_TIMP = 1.5   # timpul median pe sarcină cu peste 50% mai mare (și în afara zgomotului, vezi mai jos) e regresie
# componentele opribile la `bench ablatie`: fiecare se oprește prin opțiunile existente din graf.yaml, nu prin cod nou în runner
COMPONENTE = ("critic", "formal", "mutanti", "escaladare", "meta")
# Strategiile experimentelor A/B (etapa 5 din docs/planuri/ORCHESTRARE_ADAPTIVA.md): opțiuni de rulare puse peste graful
# sarcinii. „lant” e implicitul de azi; o strategie nouă intră aici, iar implicitul se schimbă doar prin PR, după un câștig.
STRATEGII = {"lant": {}, "adaptiv": {"rutare_adaptiva": True},
             # modul rapid (0.6.4): fără revizia planului, critic de sistem, formal, mutanți; Meta doar la probleme
             "rapid": {"revizie_plan": False, "critic_final": False, "formal": False, "mutanti": False,
                       "meta": "la_probleme"},
             # transportul orch (pasul 6, 03.12.2026): agenții Claude prin API-ul pe socket al herdr, starea pe evenimente;
             # devine implicit doar dacă `compara --experiment lant orch` arată câștig sau egalitate
             "orch": {"transport": "orch"}}


def versiune():
    try:
        return json.loads(PLUGIN.read_text(encoding="utf-8"))["version"]
    except (OSError, ValueError, KeyError):
        return "necunoscuta"


def metrici(dir_):
    """Metricile unei rulări, citite după nume din `_graf/stare.json` și `_graf/log/evenimente.jsonl`."""
    gd = Path(dir_) / "_graf"
    try:
        st = json.loads((gd / "stare.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        st = {}
    try:
        ev = [json.loads(l) for l in (gd / "log" / "evenimente.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    except (OSError, ValueError):
        ev = []
    noduri = st.get("noduri") or {}
    minute = None
    if st.get("start") and st.get("final"):
        minute = round((dt.datetime.fromisoformat(st["final"]) - dt.datetime.fromisoformat(st["start"])).total_seconds() / 60, 2)
    return {"minute": minute,
            "iteratii": {i: s.get("iter", 0) for i, s in sorted(noduri.items())},
            "predari": len(st.get("predari") or []),
            "agenti": sorted({a for s in noduri.values() for a in s.get("agenti") or []}),
            "meta": sum(e.get("ev") == "meta_start" for e in ev)}


def poarta(sarcina, dir_):
    """Exit-ul lui `accept.py` al sarcinii, rulat în folderul rulării."""
    try:
        r = subprocess.run([sys.executable, "-B", str(BENCH / sarcina / "accept.py")], cwd=dir_, capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=600)
    except subprocess.TimeoutExpired:
        return False, "accept.py: timeout"
    return r.returncode == 0, (r.stdout + r.stderr).strip()


def aplica_ablatie(g, componenta):
    """Copia lui `g` cu `componenta` oprită prin opțiunile existente, sau None pentru o componentă necunoscută.
    critic: `critic: 0` pe fiecare nod și `critic_final: false` (nu există o opțiune pe rulare); formal, mutanti: `rulare.formal`
    și `rulare.mutanti: false`; escaladare: `escaladare: false` pe fiecare nod; meta: `rulare.meta: niciodata`."""
    if componenta not in COMPONENTE:
        return None
    g = copy.deepcopy(g)
    r = g.setdefault("rulare", {})
    if componenta in ("formal", "mutanti"):
        r[componenta] = False
    elif componenta == "meta":
        r["meta"] = "niciodata"
    else:
        for n in g.get("noduri") or []:
            if componenta == "critic":
                n["critic"] = 0
            else:
                n["escaladare"] = False
        if componenta == "critic":
            r["critic_final"] = False
    return g


def aplica_strategie(g, strategie):
    """Copia lui `g` cu opțiunile strategiei puse în `rulare`, sau None pentru o strategie necunoscută."""
    if strategie not in STRATEGII:
        return None
    g = copy.deepcopy(g)
    g.setdefault("rulare", {}).update(STRATEGII[strategie])
    return g


def ruleaza(graf, sarcina, baza, ablatie=None, strategie=None):
    """O rulare nouă a sarcinii, în procesul curent (ca `graf.py run`), apoi poarta; întoarce rândul de istoric.
    `ablatie`: componenta oprită (vezi `aplica_ablatie`); rândul primește câmpul `ablatie`."""
    acum = dt.datetime.now()
    d = baza / f"{sarcina}-{acum:%Y%m%d-%H%M%S}"
    k = 1
    while d.exists():
        k += 1
        d = baza / f"{sarcina}-{acum:%Y%m%d-%H%M%S}-{k}"
    (d / "_graf").mkdir(parents=True)
    g = yaml.safe_load((BENCH / sarcina / "graf.yaml").read_text(encoding="utf-8"))
    if ablatie and ablatie != "completa":
        g = aplica_ablatie(g, ablatie)
    if strategie:
        g = aplica_strategie(g, strategie)
    g["rulare"]["dir"] = str(d)
    gfile = d / "_graf" / "graf.yaml"
    gfile.write_text(yaml.safe_dump(g, allow_unicode=True, sort_keys=False), encoding="utf-8")
    print(f"bench: {sarcina} în {d}", flush=True)
    try:
        cod = graf.Rulare(gfile).run()
    except SystemExit as e:
        cod = 0 if e.code is None else e.code if isinstance(e.code, int) else 1
        if isinstance(e.code, str):
            print(e.code, file=sys.stderr)
    except Exception as e:  # o sarcină căzută nu oprește banca: rândul o arată
        print(f"bench: {sarcina}: runner-ul a căzut: {e!r}", file=sys.stderr)
        cod = 1
    ok, out = poarta(sarcina, d)
    print(f"bench: {sarcina}: runner {cod}, poarta {'TRECE' if ok else 'PICĂ'}" + (f"\n{out}" if out else ""), flush=True)
    return {"t": dt.datetime.now().isoformat(timespec="seconds"), "versiune": versiune(), "sarcina": sarcina,
            "accept": ok, "cod": cod, **metrici(d), "dir": str(d), **({"ablatie": ablatie} if ablatie else {}),
            **({"strategie": strategie} if strategie else {})}


def sarcini_bancii(sarcina):
    sarcini = sorted(p.name for p in BENCH.iterdir() if (p / "graf.yaml").is_file() and (p / "accept.py").is_file())
    if sarcina:
        if sarcina not in sarcini:
            return None, f"bench: sarcină necunoscută {sarcina!r} (sarcini: {', '.join(sarcini) or '-'})"
        sarcini = [sarcina]
    return sarcini, None


def executa(graf, sarcini, dir_, istoric, repeta, variante, ruleaza_fn):
    """Fiecare sarcină × fiecare variantă (None = completă) de `repeta` ori; un rând în istoric după fiecare rulare."""
    ruleaza_fn = ruleaza_fn or ruleaza
    baza = Path(dir_).expanduser() if dir_ else Path.home() / "Downloads" / "_bench" / f"v{versiune()}"
    toate = True
    for s in sarcini:
        for v in variante:
            for _ in range(repeta):
                r = ruleaza_fn(graf, s, baza, ablatie=v) if v else ruleaza_fn(graf, s, baza)
                istoric.parent.mkdir(parents=True, exist_ok=True)
                with open(istoric, "a", encoding="utf-8") as f:
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
                toate = toate and r["accept"]
    return 0 if toate else 1


def run(graf, sarcina=None, dir_=None, istoric=None, repeta=1, ruleaza_fn=None):
    istoric = istoric or ISTORIC
    if os.environ.get("HERDR_ENV") != "1":
        return "bench: nu rulez în afara unui panou herdr (HERDR_ENV nu e 1)"
    sarcini, eroare = sarcini_bancii(sarcina)
    return eroare or executa(graf, sarcini, dir_, istoric, repeta, [None], ruleaza_fn)


def ablatie(graf, sarcina=None, dir_=None, istoric=None, repeta=1, componenta=None, completa=False, ruleaza_fn=None):
    """Aceleași sarcini cu câte o componentă oprită pe rând (rânduri cu `ablatie: <componenta>`); `completa` rulează și
    varianta completă (`ablatie: completa`), ca bază de comparație cu aceleași condiții."""
    istoric = istoric or ISTORIC
    if componenta and componenta not in COMPONENTE:
        return f"bench: componentă necunoscută {componenta!r} (componente: {', '.join(COMPONENTE)})"
    if os.environ.get("HERDR_ENV") != "1":
        return "bench: nu rulez în afara unui panou herdr (HERDR_ENV nu e 1)"
    sarcini, eroare = sarcini_bancii(sarcina)
    if eroare:
        return eroare
    variante = ([componenta] if componenta else list(COMPONENTE)) + (["completa"] if completa else [])
    return executa(graf, sarcini, dir_, istoric, repeta, variante, ruleaza_fn)


def experiment(graf, a, b, sarcina=None, dir_=None, istoric=None, repeta=1, ruleaza_fn=None):
    """Fiecare sarcină cu strategiile `a` și `b`, de `repeta` ori; ordinea alternează la fiecare repetare (a,b / b,a),
    ca o schimbare de cotă sau de model în timpul experimentului să nu cadă mereu pe aceeași strategie."""
    istoric, ruleaza_fn = istoric or ISTORIC, ruleaza_fn or ruleaza
    if a not in STRATEGII or b not in STRATEGII or a == b:
        return f"bench: strategie necunoscută sau aceeași ({a!r}, {b!r}; strategii: {', '.join(STRATEGII)})"
    if os.environ.get("HERDR_ENV") != "1":
        return "bench: nu rulez în afara unui panou herdr (HERDR_ENV nu e 1)"
    sarcini, eroare = sarcini_bancii(sarcina)
    if eroare:
        return eroare
    baza = Path(dir_).expanduser() if dir_ else Path.home() / "Downloads" / "_bench" / f"v{versiune()}-experiment"
    # profilul se îngheață la pornire: altfel `adaptiv` ar învăța din rulările aceluiași experiment (revizia PR #77)
    import competente
    import metrici
    baza.mkdir(parents=True, exist_ok=True)
    inghetat = baza / f"profil-{dt.datetime.now():%Y%m%d-%H%M%S}.json"
    modele = graf.modele_agenti() if graf else {}   # același filtru de model ca `ordine_adaptiva`
    inghetat.write_text(json.dumps(metrici.metrici(metrici.jurnale(competente.radacini_rulari(global_=True)),
                                                   modele=modele), ensure_ascii=False), encoding="utf-8")
    vechi = os.environ.get("SUPERBORIS_PROFIL")
    os.environ["SUPERBORIS_PROFIL"] = str(inghetat)
    try:
        return _experiment(graf, a, b, sarcini, baza, istoric, repeta, ruleaza_fn)
    finally:
        if vechi is None:
            os.environ.pop("SUPERBORIS_PROFIL", None)
        else:
            os.environ["SUPERBORIS_PROFIL"] = vechi


def _experiment(graf, a, b, sarcini, baza, istoric, repeta, ruleaza_fn):
    for s in sarcini:
        for k in range(repeta):
            for v in ((a, b) if k % 2 == 0 else (b, a)):
                r = ruleaza_fn(graf, s, baza, strategie=v)
                istoric.parent.mkdir(parents=True, exist_ok=True)
                with open(istoric, "a", encoding="utf-8") as f:
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return 0


def compara_experiment(a, b, istoric=None):
    """0: B se promovează (nicio sarcină nu regresează la acceptare sau timp, iar B câștigă: rata mai mare peste zgomot
    sau, la aceeași rată, mediana timpului sub 0,8 × cea a lui A, cu n ≥ 3 și intervale interquartile separate); 1: rămâne A; 2: sub 2 rulări pe strategie și sarcină.
    Se compară doar rândurile celei mai noi versiuni în care au rulat ambele strategii.
    Promovarea e o recomandare: implicitul (`STRATEGII`, `rutare_adaptiva`) se schimbă doar prin PR."""
    r = citeste_istoric(istoric or ISTORIC)
    # doar cea mai nouă versiune a codului în care au rulat ambele strategii: altfel A/B amestecă două coduri
    comun = {x.get("versiune") for x in r if x.get("strategie") == a} & {x.get("versiune") for x in r if x.get("strategie") == b}
    if comun:
        v = max(comun, key=lambda x: cheie_semver(str(x)))
        r = [x for x in r if x.get("versiune") == v]
        print(f"experiment {a} / {b} pe versiunea {v}")
    ra, rb = rezumat([x for x in r if x.get("strategie") == a]), rezumat([x for x in r if x.get("strategie") == b])
    comune = sorted(set(ra) & set(rb))
    if not comune or any(ra[s]["n"] < 2 or rb[s]["n"] < 2 for s in comune):
        print(f"experiment {a} / {b}: date insuficiente (cel puțin 2 rulări pe strategie și sarcină)")
        return 2
    castig, regresii = False, []
    for s in comune:
        x, y = ra[s], rb[s]
        n_min = min(x["n"], y["n"])
        if acceptare_scade(x, y) or (x["ok"] / x["n"] - y["ok"] / y["n"] > 1 / n_min):
            regresii.append(f"{s}: acceptare {x['ok']}/{x['n']} → {y['ok']}/{y['n']}")
        if timp_regreseaza(x, y)[0]:
            regresii.append(f"{s}: timp {x['minute']} → {y['minute']} min")
        # câștig doar de timp: oglinda lui `timp_regreseaza`, dar mai strictă (n ≥ 3 pe ambele părți, intervale
        # interquartile separate); pe 2 rulări o singură rulare întârziată decide (experimentul real din 01.12.2026)
        timp_castiga = (y["ok"] * x["n"] == x["ok"] * y["n"] and x["minute"] and y["minute"] is not None
                        and y["minute"] <= 0.8 * x["minute"] and x["q"] and y["q"] and y["q"][1] < x["q"][0])
        if y["ok"] / y["n"] - x["ok"] / x["n"] > 1 / n_min or timp_castiga:
            castig = True
        print(f"{s}: {a} {x['ok']}/{x['n']} acceptate, {x['minute']} min; {b} {y['ok']}/{y['n']}, {y['minute']} min")
    for l in regresii:
        print(f"REGRESIE {l}")
    verdict = 0 if castig and not regresii else 1
    print(f"experiment {a} / {b}: " + (f"se promovează {b} (prin PR)" if verdict == 0 else f"rămâne {a}"))
    return verdict


def cheie_semver(v):
    return tuple(int(x) for x in re.findall(r"\d+", v))   # 0.2.10+3 > 0.2.10 > 0.2.9


def cuartile(x):
    """(Q1, Q3) cu metoda inclusivă, sau None sub 3 valori."""
    if len(x) < 3:
        return None
    q = statistics.quantiles(x, n=4, method="inclusive")
    return q[0], q[2]


def rezumat(randuri):
    """Pe sarcină: trece (cel puțin jumătate din rulări acceptate), timpul median și cuartilele lui, iterațiile mediane."""
    pe = {}
    for r in randuri:
        pe.setdefault(r["sarcina"], []).append(r)
    rez = {}
    for s, l in pe.items():
        # timpul se măsoară doar pe rulările acceptate: una tăiată (cotă, oprire) n-are un timp comparabil
        minute = [r["minute"] for r in l if r.get("minute") is not None and r.get("accept")]
        ok = sum(bool(r.get("accept")) for r in l)
        rez[s] = {"n": len(l), "ok": ok, "trece": ok * 2 >= len(l),
                  "minute": statistics.median(minute) if minute else None, "n_minute": len(minute),
                  "q": cuartile(minute),
                  "iter": statistics.median(sum((r.get("iteratii") or {}).values()) for r in l),
                  "predari": statistics.median(r.get("predari", 0) for r in l)}
    return rez


def acceptare_scade(x, y):
    """Scăderea ratei de acceptare de la `x` la `y` (rezumate) depășește zgomotul?
    Regula: rata nouă < 0,5 ȘI scăderea ratei > 1/n_min, cu n_min = rulările părții mai mici. Astfel o rulare căzută din
    n >= 2 nu e regresie, iar o scădere care lasă rata peste jumătate nu e nici ea. Cu n_min = 1 zgomotul nu se poate
    măsura și rămâne regula veche: trecea (majoritatea rulărilor) și acum pică."""
    n_min = min(x["n"], y["n"])
    if n_min < 2:
        return x["trece"] and not y["trece"]
    ra, rb = x["ok"] / x["n"], y["ok"] / y["n"]
    return rb < 0.5 and ra - rb > 1 / n_min


def acceptare_creste(x, y):
    """Oglinda lui `acceptare_scade`, pentru raportul de ablație."""
    n_min = min(x["n"], y["n"])
    if n_min < 2:
        return y["trece"] and not x["trece"]
    ra, rb = x["ok"] / x["n"], y["ok"] / y["n"]
    return ra < 0.5 and rb - ra > 1 / n_min


def timp_regreseaza(x, y):
    """(regresie, nota) pentru timp: mediana nouă peste PRAG_TIMP × cea veche ȘI, cu n >= 3 pe ambele părți, cuartila
    inferioară nouă peste cea superioară veche. Cu n < 3: doar pragul de mediană, cu nota „n mic”."""
    if not x["minute"] or y["minute"] is None or y["minute"] <= PRAG_TIMP * x["minute"]:
        return False, ""
    if x["q"] and y["q"]:
        return y["q"][0] > x["q"][1], ""
    return True, "n mic"


def analiza(randuri_veche, randuri_noua, veche="veche", noua="nouă"):
    """(linii de raport, regresii) pentru două seturi de rânduri; `compara` îl folosește, iar aceeași intrare în ambele
    părți nu dă regresie (controlul nul)."""
    a, b = rezumat(randuri_veche), rezumat(randuri_noua)
    comune = sorted(set(a) & set(b))

    def fmt(x):
        return "-" if x is None else f"{x:g}"

    def timp(x):
        iqr = f" (IQR {fmt(x['q'][1] - x['q'][0])})" if x["q"] else ""
        return fmt(x["minute"]) + iqr

    regresii, n_mic = [], []
    L = [f"bench: {noua} față de {veche}", "",
         "| sarcina | acceptare | minute (mediana, IQR) | iterații | predări | rulări (n) |", "|---|---|---|---|---|---|"]
    for s in comune:
        x, y = a[s], b[s]
        if acceptare_scade(x, y):
            regresii.append(f"{s}: acceptare {x['ok']}/{x['n']} → {y['ok']}/{y['n']}"
                            + (" (trecea, acum pică)" if x["n"] == 1 or y["n"] == 1 else ""))
        reg, nota = timp_regreseaza(x, y)
        if reg:
            regresii.append(f"{s}: timpul median {fmt(x['minute'])} → {fmt(y['minute'])} min (peste +50%)")
        if nota:
            n_mic.append(s)
        L.append(f"| {s} | {'trece' if x['trece'] else 'pică'} ({x['ok']}/{x['n']}) → {'trece' if y['trece'] else 'pică'} ({y['ok']}/{y['n']}) | "
                 f"{timp(x)} → {timp(y)} | {fmt(x['iter'])} → {fmt(y['iter'])} | "
                 f"{fmt(x['predari'])} → {fmt(y['predari'])} | {x['n']} / {y['n']} |")
    it_a, it_b = sum(a[s]["iter"] for s in comune), sum(b[s]["iter"] for s in comune)
    if it_b > it_a + max(1, 0.25 * it_a):  # o iterație în plus e zgomotul obișnuit al agenților
        regresii.append(f"iterații în total: {fmt(it_a)} → {fmt(it_b)}")
    L.append(f"\nIterații în total: {fmt(it_a)} → {fmt(it_b)}")
    for s in sorted(set(a) ^ set(b)):
        L.append(f"- {s}: rulată doar în {veche if s in a else noua}, nu intră în comparație")
    if n_mic:
        L.append(f"- n mic (sub 3 rulări pe una din părți) la timp: {', '.join(n_mic)}; pragul de mediană singur, fără cuartile")
    L += ([f"\nREGRESIE ({len(regresii)}):"] + [f"- {r}" for r in regresii]) if regresii else ["\nFără regresie."]
    return L, regresii, comune


def citeste_istoric(istoric):
    try:
        linii = istoric.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    rez = []
    for l in linii:  # un rând trunchiat (bench oprit în timpul scrierii) se sare, nu oprește comparația
        try:
            rez.append(json.loads(l))
        except ValueError:
            pass
    return rez


def compara(fata_de=None, istoric=None):
    istoric = istoric or ISTORIC
    # ablațiile și experimentele (`strategie`, jumătate pe altă rutare) au raportul lor
    randuri = [r for r in citeste_istoric(istoric) if not r.get("ablatie") and not r.get("strategie")]
    versiuni = sorted({r["versiune"] for r in randuri}, key=cheie_semver)
    if not versiuni:
        print(f"bench compara: fără date ({istoric})")
        return 2
    noua = versiuni[-1]
    veche = fata_de or (versiuni[-2] if len(versiuni) > 1 else None)
    if veche is None or veche == noua or veche not in versiuni:
        print(f"bench compara: n-am cu ce compara {noua} (versiuni în istoric: {', '.join(versiuni)})")
        return 2
    L, regresii, comune = analiza([r for r in randuri if r["versiune"] == veche],
                                  [r for r in randuri if r["versiune"] == noua], veche, noua)
    if not comune:
        print(f"bench compara: {veche} și {noua} nu au nicio sarcină comună")
        return 2
    print("\n".join(L))
    return 1 if regresii else 0


def compara_ablatii(versiune_=None, istoric=None):
    """Raport pe componentă față de varianta completă (rândurile fără `ablatie` sau cu `ablatie: completa`) din aceeași
    versiune: acceptare, minute, iterații. „Schimbă rezultatul” = acceptarea iese din zgomot (vezi `acceptare_scade`)
    sau timpul regresează după `timp_regreseaza`, în oricare sens. Doar informativ: iese cu 0, sau cu 2 fără date."""
    istoric = istoric or ISTORIC
    randuri = citeste_istoric(istoric)
    cu = [r for r in randuri if r.get("ablatie") and r["ablatie"] != "completa"]
    if not cu:
        print(f"bench compara --ablatie: nicio rulare cu ablație în {istoric}")
        return 2
    v = versiune_ or sorted({r["versiune"] for r in cu}, key=cheie_semver)[-1]
    baza = [r for r in randuri if r["versiune"] == v and r.get("ablatie") in (None, "completa") and not r.get("strategie")]
    if not baza:
        print(f"bench compara --ablatie: {v} n-are varianta completă (`bench run` sau `bench ablatie --completa`)")
        return 2

    def fmt(x):
        return "-" if x is None else f"{x:g}"

    a = rezumat(baza)
    L = [f"bench: ablații în {v}, față de varianta completă", "",
         "| componenta oprită | sarcina | acceptare | minute (mediana) | iterații | rulări (n) | efect |", "|---|---|---|---|---|---|---|"]
    schimba = {}
    for comp in COMPONENTE:
        b = rezumat([r for r in cu if r["versiune"] == v and r["ablatie"] == comp])
        for s in sorted(set(a) & set(b)):
            x, y = a[s], b[s]
            efect = []
            if acceptare_scade(x, y):
                efect.append("acceptarea scade")
            if acceptare_creste(x, y):
                efect.append("acceptarea crește")
            if timp_regreseaza(x, y)[0]:
                efect.append("mai lent")
            if timp_regreseaza(y, x)[0]:
                efect.append("mai rapid")
            if efect:
                schimba.setdefault(comp, []).extend(f"{s}: {e}" for e in efect)
            L.append(f"| {comp} | {s} | {x['ok']}/{x['n']} → {y['ok']}/{y['n']} | {fmt(x['minute'])} → {fmt(y['minute'])} | "
                     f"{fmt(x['iter'])} → {fmt(y['iter'])} | {x['n']} / {y['n']} | {'; '.join(efect) or '-'} |")
    L.append("\nSchimbă rezultatul:")
    L += [f"- {c}: {'; '.join(e)}" for c, e in schimba.items()] or ["- nicio componentă, în afara zgomotului"]
    print("\n".join(L))
    return 0


def main(a, graf=None):
    cmd, rest = (a[0], list(a[1:])) if a else (None, [])

    def opt(nume):
        if nume not in rest:
            return None
        k = rest.index(nume)
        if k + 1 >= len(rest):
            raise SystemExit(f"bench: lipsește valoarea de după {nume}")
        v = rest[k + 1]
        del rest[k:k + 2]
        return v

    istoric = opt("--istoric")
    istoric = Path(istoric).expanduser() if istoric else ISTORIC
    if cmd in ("run", "ablatie"):
        sarcina, dir_, repeta = opt("--sarcina"), opt("--dir"), opt("--repeta")
        try:
            repeta = int(repeta) if repeta is not None else 1
        except ValueError:
            repeta = 0
        if repeta < 1:
            return "bench: --repeta cere un număr întreg >= 1"
        if cmd == "run":
            if not rest:
                return run(graf, sarcina, dir_, istoric, repeta)
        else:
            componenta = opt("--componenta")
            completa = "--completa" in rest
            if completa:
                rest.remove("--completa")
            if not rest:
                return ablatie(graf, sarcina, dir_, istoric, repeta, componenta, completa)
    elif cmd == "experiment":
        a_, b_, sarcina, dir_, repeta = opt("--a"), opt("--b"), opt("--sarcina"), opt("--dir"), opt("--repeta")
        try:
            repeta = int(repeta) if repeta is not None else 2
        except ValueError:
            repeta = 0
        if repeta < 1:
            return "bench: --repeta cere un număr întreg >= 1"
        if not rest and a_ and b_:
            return experiment(graf, a_, b_, sarcina, dir_, istoric, repeta)
    elif cmd == "compara" and "--experiment" in rest:
        k = rest.index("--experiment")
        if len(rest) == k + 3:
            return compara_experiment(rest[k + 1], rest[k + 2], istoric)
    elif cmd == "compara":
        fata_de, versiune_ = opt("--fata-de"), opt("--versiune")
        abl = "--ablatie" in rest
        if abl:
            rest.remove("--ablatie")
        if not rest:
            return compara_ablatii(versiune_, istoric) if abl else compara(fata_de, istoric)
    return __doc__
