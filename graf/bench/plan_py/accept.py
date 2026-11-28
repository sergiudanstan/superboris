"""Poarta plan_py: plan.py din folderul curent (folderul rulării), comparat cu o implementare de referință pe un exemplu
calculat de mână, pe erorile cu mesaj exact și pe 300 de grafuri aleatoare (sămânță fixă). Exit 0 doar dacă trec toate."""
import importlib.util
import json
import random
import string
import subprocess
import sys
import tempfile
from pathlib import Path


def referinta(sarcini):
    ids = set()
    for s in sarcini:
        if s["id"] in ids:
            raise ValueError(f"id duplicat: {s['id']}")
        ids.add(s["id"])
    for s in sarcini:
        d = s["durata"]
        if type(d) is not int or d <= 0:
            raise ValueError(f"durata invalida: {s['id']}")
    for s in sarcini:
        for y in s["depinde"]:
            if y not in ids:
                raise ValueError(f"dependenta necunoscuta: {s['id']} -> {y}")
    ramase = {s["id"]: set(s["depinde"]) for s in sarcini}
    while True:
        libere = [i for i, d in ramase.items() if not d]
        if not libere:
            break
        for i in libere:
            del ramase[i]
        for d in ramase.values():
            d.difference_update(libere)
    if ramase:
        raise ValueError("ciclu: " + ", ".join(sorted(ramase)))
    S = {s["id"]: s for s in sarcini}
    urmasi = {i: [] for i in S}
    for s in sarcini:
        for y in s["depinde"]:
            urmasi[y].append(s["id"])
    rang = {}

    def r(i):
        if i not in rang:
            rang[i] = S[i]["durata"] + max((r(u) for u in urmasi[i]), default=0)
        return rang[i]

    for i in S:
        r(i)
    sfarsit, start, liber = {}, {}, {}
    t = 0
    while len(start) < len(S):
        gata = sorted((i for i in S if i not in start and all(y in sfarsit and sfarsit[y] <= t for y in S[i]["depinde"])),
                      key=lambda i: (-rang[i], -S[i]["durata"], i))
        for i in gata:
            res = S[i]["resursa"]
            if liber.get(res, 0) <= t:
                start[i], sfarsit[i] = t, t + S[i]["durata"]
                liber[res] = sfarsit[i]
        if len(start) < len(S):
            t = min(v for v in sfarsit.values() if v > t)
    plan = [{"id": i, "start": start[i], "sfarsit": sfarsit[i], "resursa": S[i]["resursa"]} for i in S]
    return sorted(plan, key=lambda p: (p["start"], p["id"]))


def sarcina(i, d, dep, res):
    return {"id": i, "durata": d, "depinde": dep, "resursa": res}


MANA = [sarcina("A", 3, [], "X"), sarcina("B", 2, [], "X"), sarcina("C", 2, ["A"], "Y"), sarcina("D", 1, [], "Y")]
MANA_PLAN = [{"id": "A", "start": 0, "sfarsit": 3, "resursa": "X"}, {"id": "D", "start": 0, "sfarsit": 1, "resursa": "Y"},
             {"id": "B", "start": 3, "sfarsit": 5, "resursa": "X"}, {"id": "C", "start": 3, "sfarsit": 5, "resursa": "Y"}]
ERORI = [
    ([sarcina("A", 1, [], "X"), sarcina("A", 2, [], "X")], "id duplicat: A"),
    ([sarcina("A", 1, [], "X"), sarcina("B", True, [], "X")], "durata invalida: B"),
    ([sarcina("A", 2.0, [], "X")], "durata invalida: A"),
    ([sarcina("A", 0, ["Z"], "X")], "durata invalida: A"),                     # durata se verifică înaintea dependențelor
    ([sarcina("A", 1, ["B", "Z", "Q"], "X"), sarcina("B", 1, [], "X")], "dependenta necunoscuta: A -> Z"),
    ([sarcina("C", 1, ["B"], "X"), sarcina("B", 1, ["C"], "X"), sarcina("D", 1, ["B"], "Y"), sarcina("A", 1, [], "X")],
     "ciclu: B, C, D"),                                                         # D nu e în ciclu, dar nu poate porni
]


def aleatoare(rnd):
    n = rnd.randint(1, 12)
    ids = rnd.sample([a + b for a in string.ascii_lowercase[:8] for b in string.digits], n)
    resurse = ["R" + str(k) for k in range(rnd.randint(1, 3))]
    out = []
    for k, i in enumerate(ids):  # dependențe doar spre sarcinile de dinainte: graf aciclic
        dep = rnd.sample(ids[:k], rnd.randint(0, min(3, k)))
        out.append(sarcina(i, rnd.randint(1, 5), dep, rnd.choice(resurse)))
    rnd.shuffle(out)
    return out


def main():
    f = Path.cwd() / "plan.py"
    if not f.is_file():
        return f"lipsește {f}"
    spec = importlib.util.spec_from_file_location("plan", f)
    plan = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(plan)
    except Exception as e:
        return f"plan.py nu se importă: {e!r}"
    if not callable(getattr(plan, "planifica", None)):
        return "plan.py nu are funcția planifica"
    probleme = []

    def ruleaza(s):
        return plan.planifica(json.loads(json.dumps(s)))   # o copie: modulul nu are voie să depindă de obiectele noastre

    try:
        if (r := ruleaza(MANA)) != MANA_PLAN:
            probleme.append(f"exemplul de mână: {r!r}\n  așteptat {MANA_PLAN!r}")
        if (r := ruleaza([])) != []:
            probleme.append(f"lista goală dă {r!r}, nu []")
    except Exception as e:
        probleme.append(f"exemplul de mână a ridicat {e!r}")
    for s, mesaj in ERORI:
        try:
            r = plan.planifica(s)
            probleme.append(f"„{mesaj}”: nu a ridicat ValueError, a întors {r!r}")
        except ValueError as e:
            if str(e) != mesaj:
                probleme.append(f"mesajul e {str(e)!r}, așteptat {mesaj!r}")
        except Exception as e:
            probleme.append(f"„{mesaj}”: a ridicat {type(e).__name__}, nu ValueError")
    rnd, gresite = random.Random(2028), 0
    for k in range(300):
        s = aleatoare(rnd)
        try:
            r = ruleaza(s)
        except Exception as e:
            r = repr(e)
        if r != referinta(s):
            gresite += 1
            if gresite == 1:
                probleme.append(f"grafuri aleatoare: primul greșit e #{k}\n  intrare {json.dumps(s)}\n  dat {r!r}\n"
                                f"  așteptat {referinta(s)!r}")
    if gresite:
        probleme.append(f"grafuri aleatoare: {gresite} din 300 greșite")
    with tempfile.TemporaryDirectory() as tmp:
        def cli(s):
            p = Path(tmp) / "intrare.json"
            p.write_text(json.dumps(s), encoding="utf-8")
            return subprocess.run([sys.executable, str(f), str(p)], capture_output=True, text=True, encoding="utf-8",
                                  errors="replace", timeout=60)

        c = cli(MANA)
        try:
            j = json.loads(c.stdout)
        except ValueError:
            j = None
        if c.returncode != 0 or j != {"plan": MANA_PLAN, "durata_totala": 5}:
            probleme.append(f"linia de comandă pe exemplul de mână: cod {c.returncode}, stdout {c.stdout[:300]!r}")
        c = cli(ERORI[-1][0])
        if c.returncode != 2 or c.stdout.strip() or c.stderr.strip() != ERORI[-1][1]:
            probleme.append(f"linia de comandă la ciclu: cod {c.returncode}, stdout {c.stdout[:100]!r}, "
                            f"stderr {c.stderr.strip()[:100]!r} (așteptat 2, nimic, {ERORI[-1][1]!r})")
    return "\n".join(probleme) or None


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # pe Windows, într-un pipe, implicit e cp1252
    eroare = main()
    print(f"PICĂ plan_py:\n{eroare}" if eroare else "TRECE plan_py")
    sys.exit(1 if eroare else 0)
