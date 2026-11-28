import json
import sys


def planifica(sarcini):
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



if __name__ == "__main__":
    try:
        p = planifica(json.load(open(sys.argv[1], encoding="utf-8")))
    except ValueError as e:
        print(e, file=sys.stderr)
        sys.exit(2)
    print(json.dumps({"plan": p, "durata_totala": max((x["sfarsit"] for x in p), default=0)}, ensure_ascii=False))
