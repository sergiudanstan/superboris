"""Măsurătoarea din jurnalele rulărilor (etapa 1 din docs/planuri/ORCHESTRARE_ADAPTIVA.md).

Pe agent × rol (tipul sarcinii din `tura`): încercări, rezultate acceptate, rata lor, timpul median al turei,
minute-agent pe rezultat acceptat, verificări picate, erori repetate, predări; la critici, verdictele și cererile de
modificări. Pe toate rulările: câte jurnale și câte opriri pentru aprobare umană. Fiecare încercare are și o greutate
care scade cu vârsta (`injumatatire_zile`): profilurile din etapa 2 citesc variantele ponderate (`*_p`).
Doar biblioteca standard."""
import datetime as dt
import json
from pathlib import Path

BUILDERI = ("mecanic", "cod", "continut")


def jurnale(radacini):
    """`_graf/log/evenimente.jsonl` din rădăcini, din subfolderele lor și din cele de sub ele (două niveluri)."""
    gasite = []
    for r in radacini:
        r = Path(r).expanduser()
        for tipar in ("_graf/log/evenimente.jsonl", "*/_graf/log/evenimente.jsonl", "*/*/_graf/log/evenimente.jsonl"):
            gasite += sorted(r.glob(tipar))
    return list(dict.fromkeys(gasite))


def citeste(f):
    ev = []
    try:
        for linie in Path(f).read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                ev.append(json.loads(linie))
            except ValueError:
                continue
    except OSError:
        pass
    return ev


def mediana(v):
    v = sorted(v)
    return v[len(v) // 2] if v else None


def metrici(fisiere, acum=None, injumatatire_zile=30, modele=None):
    """`modele`: agent → modelul de acum; turele notate cu alt model nu intră (un model schimbat pornește profil nou)."""
    acum = acum or dt.datetime.now()
    modele = modele or {}
    p, durate, rulari, interventii = {}, {}, 0, 0

    def greutate(t):
        try:
            zile = max(0.0, (acum - dt.datetime.fromisoformat(t)).total_seconds() / 86400)
        except (TypeError, ValueError):
            return 1.0
        return 0.5 ** (zile / injumatatire_zile) if injumatatire_zile else 1.0

    def rand(agent, rol):
        return p.setdefault(f"{agent}|{rol}", {"agent": agent, "rol": rol, "incercari": 0, "acceptate": 0,
                                               "incercari_p": 0.0, "acceptate_p": 0.0, "verificari_picate": 0,
                                               "erori_repetate": 0, "predari": 0, "verdicte": 0, "modificari": 0,
                                               "secunde": 0})

    for f in fisiere:
        ev = citeste(f)
        if not ev:
            continue
        rulari += 1
        rol_nod = {}  # (nod, agent) → rolul ultimei ture: verdictele și predările se atribuie aceluiași rol
        comp_nod = {}  # (nod, agent) → competențele nodului din ture
        aprobate = set()  # (nod, agent) deja acceptat de la ultima lui tură
        for e in ev:
            tip, agent, nod = e.get("ev"), e.get("agent"), str(e.get("nod", ""))
            if tip == "tura" and agent and e.get("tip") and e.get("model") and modele.get(agent) \
                    and e["model"] != modele[agent]:
                rol_nod[(nod, agent)] = None  # tura altui model: verdictele de după ea nu cad pe o tură mai veche
                comp_nod.pop((nod, agent), None)
                continue
            if tip == "tura" and agent and e.get("tip"):
                r = rand(agent, e["tip"])
                r["incercari"] += 1
                r["incercari_p"] += greutate(e.get("t"))
                r["secunde"] += int(e.get("sec") or 0)
                durate.setdefault(f"{agent}|{e['tip']}", []).append(int(e.get("sec") or 0))
                rol_nod[(nod, agent)] = e["tip"]
                aprobate.discard((nod, agent))
                # etapa 4: profilul agent × competență, rânduri `agent|@nume`; doar turele builderilor, singurele care
                # pot fi acceptate (o tură de critic pe nodul competenței ar coborî agentul la rutare)
                for c in (e.get("competente") or []) if e["tip"] in BUILDERI else []:
                    if not isinstance(c, str) or not c:  # un rând stricat nu oprește profilul tuturor rulărilor
                        continue
                    rc = rand(agent, f"@{c}")
                    rc["incercari"] += 1
                    rc["incercari_p"] += greutate(e.get("t"))
                    rc["secunde"] += int(e.get("sec") or 0)
                    comp_nod.setdefault((nod, agent), set()).add(c)
            elif tip == "aprobat" and agent and (rol := rol_nod.get((nod, agent))) and (nod, agent) not in aprobate:
                aprobate.add((nod, agent))  # un `aprobat` repetat fără tură nouă (reluare) nu e o a doua acceptare
                r = rand(agent, rol)
                r["acceptate"] += 1
                r["acceptate_p"] += greutate(e.get("t"))
                for c in comp_nod.get((nod, agent), ()):
                    rc = rand(agent, f"@{c}")
                    rc["acceptate"] += 1
                    rc["acceptate_p"] += greutate(e.get("t"))
            elif tip in ("verificare_picata", "eroare_repetata") and agent and (rol := rol_nod.get((nod, agent))):
                rand(agent, rol)["verificari_picate" if tip == "verificare_picata" else "erori_repetate"] += 1
            elif tip == "predare" and e.get("de_la") and (rol := rol_nod.get((nod, e["de_la"]))):
                rand(e["de_la"], rol)["predari"] += 1
            elif tip in ("critic_aprobat", "critic_modificari") and e.get("critic"):
                rol = next((rl for (n, a), rl in rol_nod.items() if a == e["critic"] and n.startswith(nod + "~")),
                           "critic")
                r = rand(e["critic"], rol)
                r["verdicte"] += 1
                r["modificari"] += tip == "critic_modificari"
            elif tip == "asteapta_aprobare":
                interventii += 1
    for k, r in p.items():
        r["rata"] = round(r["acceptate"] / r["incercari"], 3) if r["incercari"] and (r["rol"] in BUILDERI
                                                                                  or r["rol"].startswith("@")) else None
        r["timp_median"] = mediana(durate.get(k, []))
        r["minute_pe_acceptat"] = round(r["secunde"] / 60 / r["acceptate"], 2) if r["acceptate"] else None
        r["incercari_p"], r["acceptate_p"] = round(r["incercari_p"], 3), round(r["acceptate_p"], 3)
    return {"rulari": rulari, "interventii_umane": interventii, "profil": p}


def tabel(m):
    L = [f"rulări: {m['rulari']}, opriri pentru aprobare: {m['interventii_umane']}",
         f"{'agent':22} {'rol':9} {'încerc.':>7} {'accept.':>7} {'rata':>6} {'med. s':>7} {'min/acc':>8} "
         f"{'v.pic.':>6} {'predări':>7} {'verdicte':>8}"]
    for r in sorted(m["profil"].values(), key=lambda r: (r["rol"], -(r["rata"] or 0), r["agent"])):
        L.append(f"{r['agent'][:22]:22} {r['rol'][:9]:9} {r['incercari']:7} {r['acceptate']:7} "
                 f"{'' if r['rata'] is None else r['rata']:>6} {'' if r['timp_median'] is None else r['timp_median']:>7} "
                 f"{'' if r['minute_pe_acceptat'] is None else r['minute_pe_acceptat']:>8} {r['verificari_picate']:6} "
                 f"{r['predari']:7} {r['verdicte']:8}")
    return "\n".join(L)
