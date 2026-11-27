"""Banca de evaluare a lui graf.py: sarcini de referință mici, rulate ca o rulare obișnuită și judecate de o poartă
de acceptare independentă de verificarea nodului. Fiecare rulare lasă un rând în `graf/bench/istoric.jsonl`;
`compara` pune ultima versiune lângă cea anterioară și iese cu 1 la regresie.

  graf.py bench run [--sarcina X] [--dir D] [--istoric F]   rulează sarcinile (toate sau X) cu agenți reali: consumă cotă
  graf.py bench compara [--fata-de VERSIUNE] [--istoric F]  exit 0 fără regresie, 1 la regresie, 2 fără date

`--istoric F` înlocuiește `graf/bench/istoric.jsonl`: un worktree și copia instalată pot scrie în același istoric.
"""
import datetime as dt
import json
import os
import statistics
import subprocess
import sys
from pathlib import Path

import yaml

BENCH = Path(__file__).resolve().parent.parent / "bench"
ISTORIC = BENCH / "istoric.jsonl"
PLUGIN = Path(__file__).resolve().parents[2] / "superboris" / ".claude-plugin" / "plugin.json"
PRAG_TIMP = 1.5   # timpul median pe sarcină cu peste 50% mai mare e regresie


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


def ruleaza(graf, sarcina, baza):
    """O rulare nouă a sarcinii, în procesul curent (ca `graf.py run`), apoi poarta; întoarce rândul de istoric."""
    acum = dt.datetime.now()
    d = baza / f"{sarcina}-{acum:%Y%m%d-%H%M%S}"
    k = 1
    while d.exists():
        k += 1
        d = baza / f"{sarcina}-{acum:%Y%m%d-%H%M%S}-{k}"
    (d / "_graf").mkdir(parents=True)
    g = yaml.safe_load((BENCH / sarcina / "graf.yaml").read_text(encoding="utf-8"))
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
            "accept": ok, "cod": cod, **metrici(d), "dir": str(d)}


def run(graf, sarcina=None, dir_=None, istoric=None):
    istoric = istoric or ISTORIC
    if os.environ.get("HERDR_ENV") != "1":
        return "bench: nu rulez în afara unui panou herdr (HERDR_ENV nu e 1)"
    sarcini = sorted(p.name for p in BENCH.iterdir() if (p / "graf.yaml").is_file() and (p / "accept.py").is_file())
    if sarcina:
        if sarcina not in sarcini:
            return f"bench: sarcină necunoscută {sarcina!r} (sarcini: {', '.join(sarcini) or '-'})"
        sarcini = [sarcina]
    baza = Path(dir_).expanduser() if dir_ else Path.home() / "Downloads" / "_bench" / f"v{versiune()}"
    toate = True
    for s in sarcini:
        r = ruleaza(graf, s, baza)
        istoric.parent.mkdir(parents=True, exist_ok=True)
        with open(istoric, "a", encoding="utf-8") as f:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
        toate = toate and r["accept"]
    return 0 if toate else 1


def cheie_semver(v):
    return tuple(int(x) if x.isdigit() else -1 for x in v.split("."))


def rezumat(randuri):
    """Pe sarcină: trece (cel puțin jumătate din rulări acceptate), timpul median, iterațiile mediane pe rulare."""
    pe = {}
    for r in randuri:
        pe.setdefault(r["sarcina"], []).append(r)
    rez = {}
    for s, l in pe.items():
        minute = [r["minute"] for r in l if r.get("minute") is not None]
        rez[s] = {"n": len(l), "trece": sum(bool(r.get("accept")) for r in l) * 2 >= len(l),
                  "minute": statistics.median(minute) if minute else None,
                  "iter": statistics.median(sum((r.get("iteratii") or {}).values()) for r in l),
                  "predari": statistics.median(r.get("predari", 0) for r in l)}
    return rez


def compara(fata_de=None, istoric=None):
    istoric = istoric or ISTORIC
    try:
        randuri = [json.loads(l) for l in istoric.read_text(encoding="utf-8").splitlines() if l.strip()]
    except OSError:
        randuri = []
    versiuni = sorted({r["versiune"] for r in randuri}, key=cheie_semver)
    if not versiuni:
        print(f"bench compara: fără date ({istoric})")
        return 2
    noua = versiuni[-1]
    veche = fata_de or (versiuni[-2] if len(versiuni) > 1 else None)
    if veche is None or veche == noua or veche not in versiuni:
        print(f"bench compara: n-am cu ce compara {noua} (versiuni în istoric: {', '.join(versiuni)})")
        return 2
    a = rezumat([r for r in randuri if r["versiune"] == veche])
    b = rezumat([r for r in randuri if r["versiune"] == noua])
    comune = sorted(set(a) & set(b))
    if not comune:
        print(f"bench compara: {veche} și {noua} nu au nicio sarcină comună")
        return 2

    def fmt(x):
        return "-" if x is None else f"{x:g}"

    regresii = []
    L = [f"bench: {noua} față de {veche}", "",
         "| sarcina | acceptare | minute (mediana) | iterații | predări | rulări |", "|---|---|---|---|---|---|"]
    for s in comune:
        x, y = a[s], b[s]
        if x["trece"] and not y["trece"]:
            regresii.append(f"{s}: trecea, acum pică")
        if x["minute"] and y["minute"] is not None and y["minute"] > PRAG_TIMP * x["minute"]:
            regresii.append(f"{s}: timpul median {fmt(x['minute'])} → {fmt(y['minute'])} min (peste +50%)")
        L.append(f"| {s} | {'trece' if x['trece'] else 'pică'} → {'trece' if y['trece'] else 'pică'} | "
                 f"{fmt(x['minute'])} → {fmt(y['minute'])} | {fmt(x['iter'])} → {fmt(y['iter'])} | "
                 f"{fmt(x['predari'])} → {fmt(y['predari'])} | {x['n']} / {y['n']} |")
    it_a, it_b = sum(a[s]["iter"] for s in comune), sum(b[s]["iter"] for s in comune)
    if it_b > it_a + max(1, 0.25 * it_a):  # o iterație în plus e zgomotul obișnuit al agenților
        regresii.append(f"iterații în total: {fmt(it_a)} → {fmt(it_b)}")
    L.append(f"\nIterații în total: {fmt(it_a)} → {fmt(it_b)}")
    for s in sorted(set(a) ^ set(b)):
        L.append(f"- {s}: rulată doar în {veche if s in a else noua}, nu intră în comparație")
    L += ([f"\nREGRESIE ({len(regresii)}):"] + [f"- {r}" for r in regresii]) if regresii else ["\nFără regresie."]
    print("\n".join(L))
    return 1 if regresii else 0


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
    if cmd == "run":
        sarcina, dir_ = opt("--sarcina"), opt("--dir")
        if not rest:
            return run(graf, sarcina, dir_, istoric)
    elif cmd == "compara":
        fata_de = opt("--fata-de")
        if not rest:
            return compara(fata_de, istoric)
    return __doc__
