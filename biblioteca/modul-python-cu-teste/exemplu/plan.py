"""Planificarea sarcinilor cu dependente pe resurse care lucreaza pe rand."""
import json
import sys


def _valideaza(sarcini):
    vazute = set()
    for x in sarcini:
        if x["id"] in vazute:
            raise ValueError(f"id duplicat: {x['id']}")
        vazute.add(x["id"])
    for x in sarcini:
        d = x["durata"]
        if type(d) is not int or d <= 0:
            raise ValueError(f"durata invalida: {x['id']}")
    for x in sarcini:
        for y in x["depinde"]:
            if y not in vazute:
                raise ValueError(f"dependenta necunoscuta: {x['id']} -> {y}")
    # eliminare topologica repetata; ce ramane nu poate porni niciodata
    ramase = {x["id"]: set(x["depinde"]) for x in sarcini}
    ordine = []
    gata = [i for i, dep in ramase.items() if not dep]
    while gata:
        i = gata.pop()
        ordine.append(i)
        del ramase[i]
        for j, dep in ramase.items():
            if i in dep:
                dep.discard(i)
                if not dep:
                    gata.append(j)
    if ramase:
        raise ValueError("ciclu: " + ", ".join(sorted(ramase)))
    return ordine


def planifica(sarcini):
    ordine = _valideaza(sarcini)
    dupa_id = {x["id"]: x for x in sarcini}
    dependenti = {i: [] for i in dupa_id}
    for x in sarcini:
        for d in set(x["depinde"]):
            dependenti[d].append(x["id"])
    rang = {}
    for i in reversed(ordine):  # dependentii au rangul calculat inainte
        rang[i] = dupa_id[i]["durata"] + max((rang[j] for j in dependenti[i]), default=0)

    sfarsit = {}
    ocupata = {}  # resursa -> momentul eliberarii
    plan = []
    t = 0
    while len(sfarsit) < len(sarcini):
        pregatite = [x for x in sarcini if x["id"] not in sfarsit
                     and all(d in sfarsit and sfarsit[d] <= t for d in x["depinde"])]
        pregatite.sort(key=lambda x: (-rang[x["id"]], -x["durata"], x["id"]))
        for x in pregatite:
            if ocupata.get(x["resursa"], 0) <= t:
                sfarsit[x["id"]] = t + x["durata"]
                ocupata[x["resursa"]] = sfarsit[x["id"]]
                plan.append({"id": x["id"], "start": t, "sfarsit": sfarsit[x["id"]],
                             "resursa": x["resursa"]})
        viitoare = [f for f in sfarsit.values() if f > t]
        if not viitoare:
            break
        t = min(viitoare)
    plan.sort(key=lambda p: (p["start"], p["id"]))
    return plan


def main(argv):
    with open(argv[1]) as f:
        sarcini = json.load(f)
    try:
        rezultat = planifica(sarcini)
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2
    total = max((p["sfarsit"] for p in rezultat), default=0)
    print(json.dumps({"plan": rezultat, "durata_totala": total}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
