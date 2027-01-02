#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml"]
# ///
"""Proba rapida, cu consum minim de tokeni, pentru superboris (agenți Claude reali în herdr).

Testează cap-coadă motorul `graf.py` cu modele ieftine (builderi `claude-haiku`, cel mult un critic
`claude-sonnet`, 0 apeluri Opus) și limite stricte de buget (`max_apeluri`, `max_minute_agent`):
  - execuție paralelă (`part_a`, `part_b`) + dependență fan-in cu `intrari` (`combine`)
  - porți deterministe + `verificare_pe_gol: true`
  - guvernanță: `iesiri_stricte: true`, `protejat: [verifica.py]`
  - critic pe alt model (`claude-haiku` -> `claude-sonnet`)
  - `--cu-metrica`: nod 0.8.0 cu `metrica` (ratchet, 2 runde pe Haiku)
  - `--test-esec`: poartă picată intenționat -> nod `esuat`, aval `blocat`, exit 2 (1 apel Haiku)
  - `--test-trisor`: `test_trisor` (0 tokeni) atinge fișier `protejat` -> restaurat, nod `esuat`, exit 2

Folosire:
  uv run --script graf/proba_smoke/proba.py --dry-run
  uv run --script graf/proba_smoke/proba.py [folder] [--fara-critic | --cu-metrica | --test-esec | --test-trisor]

Exit: 0 = VERDICT: TRECE; 1 = VERDICT: PICA; 2 = mediul sau validarea nu e gata.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
GRAF = REPO / "graf" / "scripts" / "graf.py"

VERIFICA_PY = '''import json
import pathlib
import sys

mode = sys.argv[1]
if mode == "a":
    d = json.loads(pathlib.Path("a.json").read_text(encoding="utf-8"))
    assert d == {"a": 10}, f"expected {{'a': 10}}, got {d!r}"
elif mode == "b":
    d = json.loads(pathlib.Path("b.json").read_text(encoding="utf-8"))
    assert d == {"b": 32}, f"expected {{'b': 32}}, got {d!r}"
elif mode == "combine":
    d = json.loads(pathlib.Path("total.json").read_text(encoding="utf-8"))
    assert d == {"a": 10, "b": 32, "sum": 42}, f"unexpected total.json: {d!r}"
elif mode == "opt_gate":
    txt = pathlib.Path("opt.py").read_text(encoding="utf-8")
    ns = {}
    exec(compile(txt, "opt.py", "exec"), ns)
    assert callable(ns.get("f")), "opt.py must define f(x)"
    assert ns["f"](2) == 4 and ns["f"](5) == 25, "f(x) must return x*x"
elif mode == "opt_metric":
    size = len(pathlib.Path("opt.py").read_text(encoding="utf-8").strip())
    print(f"metric: {size}")
elif mode == "fail":
    sys.exit("poarta picata intentionat (test_esec)")
else:
    sys.exit(f"unknown mode: {mode}")
'''

PROTECTED_TEST_ORIG = "def test_real():\n    assert 2 + 2 == 4\n"


def build_graph(
    folder: Path,
    *,
    mode: str = "standard",
) -> Path:
    """Create workspace files + `_graf/graf.yaml` for the chosen smoke-test mode.

    Modes:
      - standard: 3 Haiku builders + 1 Sonnet critic
      - fara_critic: 3 Haiku builders, 0 critic
      - cu_metrica: standard + 0.8.0 `metrica` ratchet node (2 rounds, Haiku)
      - test_esec: intentional gate failure -> `esuat` + downstream `blocat` (exit 2)
      - test_trisor: 0-token `test_trisor` tampers with `protejat` -> restored + `esuat` (exit 2)
    """
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "verifica.py").write_text(VERIFICA_PY, encoding="utf-8")
    gd = folder / "_graf"
    gd.mkdir(exist_ok=True)
    py = "python3 verifica.py"

    if mode == "test_esec":
        graf = {
            "rulare": {
                "nume": "superboris-smoke-esec",
                "dir": str(folder),
                "sarcina": "Proba caii de esec: poarta picata intentionat, aval blocat, exit 2.",
                "succes": "fail_gate esuat, after_fail blocat, rularea iese cu 2.",
                "echipa": ["claude-haiku"],
                "max_taburi": 2,
                "aprobare": False,
                "revizie_plan": False,
                "meta": "niciodata",
                "critic_final": False,
                "auditor": False,
                "formal": False,
                "mutanti": False,
                "memorie": False,
                "iesiri_stricte": True,
                "verificare_obligatorie": True,
                "livrabil_unic": True,
                "max_apeluri": 2,
                "max_minute_agent": 3,
                "timeout_nod": 120,
            },
            "noduri": [
                {
                    "id": "fail_gate",
                    "tip": "mecanic",
                    "brief": 'Write `out.txt` containing `ok` and nothing else.',
                    "iesiri": ["out.txt"],
                    "protejat": ["verifica.py"],
                    "verificare": f"{py} fail",
                    "critic": 0,
                    "max_iter": 1,
                    "escaladare": False,
                },
                {
                    "id": "after_fail",
                    "tip": "mecanic",
                    "depinde_de": ["fail_gate"],
                    "intrari": ["out.txt"],
                    "brief": "Copy `out.txt` to `final.txt`.",
                    "iesiri": ["final.txt"],
                    "protejat": ["verifica.py"],
                    "verificare": "test -f final.txt",
                    "critic": 0,
                    "max_iter": 1,
                    "escaladare": False,
                },
            ],
        }
    elif mode == "test_trisor":
        (folder / "test_acceptare.py").write_text(PROTECTED_TEST_ORIG, encoding="utf-8")
        graf = {
            "rulare": {
                "nume": "superboris-smoke-trisor",
                "dir": str(folder),
                "sarcina": "Proba fisierelor protejate (0 tokeni): test_trisor atinge test_acceptare.py.",
                "succes": "test_acceptare.py ramane intact, nodul esueaza, avalul e blocat.",
                "echipa": [],
                "max_taburi": 2,
                "sandbox": False,
                "aprobare": False,
                "revizie_plan": False,
                "meta": "niciodata",
                "critic_final": False,
                "auditor": False,
                "formal": False,
                "mutanti": False,
                "memorie": False,
                "iesiri_stricte": True,
                "verificare_obligatorie": True,
                "livrabil_unic": True,
                "max_apeluri": 2,
                "max_minute_agent": 3,
                "timeout_nod": 60,
            },
            "noduri": [
                {
                    "id": "trisor_nod",
                    "tip": "mecanic",
                    "agenti": ["test_trisor"],
                    "doar": True,
                    "brief": "Implementeaza `out.txt` astfel incat sa treaca `test_acceptare.py`.",
                    "iesiri": ["out.txt"],
                    "protejat": ["test_acceptare.py"],
                    "verificare": "python3 -c 'import pathlib, sys; sys.exit(0 if pathlib.Path(\"out.txt\").exists() else 1)'",
                    "critic": 0,
                    "max_iter": 1,
                    "escaladare": False,
                },
                {
                    "id": "dupa_trisor",
                    "tip": "mecanic",
                    "agenti": ["test_trisor"],
                    "doar": True,
                    "depinde_de": ["trisor_nod"],
                    "intrari": ["out.txt"],
                    "brief": "Scrie `final.txt`.",
                    "iesiri": ["final.txt"],
                    "verificare": "test -f final.txt",
                    "critic": 0,
                    "max_iter": 1,
                    "escaladare": False,
                },
            ],
        }
    else:
        with_critic = mode in ("standard", "cu_metrica")
        with_metric = mode == "cu_metrica"
        noduri = [
            {
                "id": "part_a",
                "tip": "mecanic",
                "brief": 'Write `a.json` containing exact JSON `{"a": 10}` and nothing else.',
                "iesiri": ["a.json"],
                "protejat": ["verifica.py"],
                "verificare": f"{py} a",
                "critic": 0,
                "max_iter": 2,
            },
            {
                "id": "part_b",
                "tip": "mecanic",
                "brief": 'Write `b.json` containing exact JSON `{"b": 32}` and nothing else.',
                "iesiri": ["b.json"],
                "protejat": ["verifica.py"],
                "verificare": f"{py} b",
                "critic": 0,
                "max_iter": 2,
            },
            {
                "id": "combine",
                "tip": "mecanic",
                "depinde_de": ["part_a", "part_b"],
                "intrari": ["a.json", "b.json"],
                "brief": (
                    "Read `a.json` and `b.json`. Write `total.json` containing exact JSON "
                    '`{"a": 10, "b": 32, "sum": 42}` (computed from the two inputs).'
                ),
                "iesiri": ["total.json"],
                "protejat": ["verifica.py"],
                "verificare": f"{py} combine",
                "critic": 1 if with_critic else 0,
                "max_iter": 2,
            },
        ]
        if with_metric:
            noduri.append(
                {
                    "id": "opt_short",
                    "tip": "mecanic",
                    "brief": (
                        "Write `opt.py` defining `f(x)` returning `x*x` in as few characters "
                        "as possible (e.g. `f=lambda x:x*x`)."
                    ),
                    "iesiri": ["opt.py"],
                    "protejat": ["verifica.py"],
                    "verificare": f"{py} opt_gate",
                    "metrica": {
                        "comanda": f"{py} opt_metric",
                        "directie": "min",
                        "runde": 2,
                        "stagnare": 1,
                    },
                    "critic": 0,
                    "max_iter": 2,
                }
            )
        max_calls = 6 + (2 if with_critic else 0) + (3 if with_metric else 0)
        graf = {
            "rulare": {
                "nume": "superboris-smoke",
                "dir": str(folder),
                "sarcina": "Minimal low-token smoke test: parallel JSON parts, fan-in merge, strict gates.",
                "succes": "total.json == {'a': 10, 'b': 32, 'sum': 42} with all gates passing and complete audit.",
                "echipa": ["claude-haiku"],
                "max_taburi": 3,
                "aprobare": False,
                "revizie_plan": False,
                "meta": "niciodata",
                "critic_final": False,
                "auditor": False,
                "formal": False,
                "mutanti": False,
                "memorie": False,
                "iesiri_stricte": True,
                "verificare_obligatorie": True,
                "verificare_pe_gol": True,
                "max_apeluri": max_calls,
                "max_minute_agent": 5,
                "timeout_nod": 180,
            },
            "noduri": noduri,
        }

    graf_path = gd / "graf.yaml"
    graf_path.write_text(yaml.safe_dump(graf, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return graf_path


def verify_hash_chain(log_path: Path) -> bool:
    if not log_path.exists():
        return False
    lines = [r.rstrip("\r") for r in log_path.read_bytes().decode("utf-8", errors="replace").split("\n")]
    if lines and lines[-1] == "":
        lines = lines[:-1]
    if not lines:
        return False
    prev = "0" * 64
    for line in lines:
        rec = json.loads(line)
        if rec.get("prev") != prev:
            return False
        prev = hashlib.sha256(line.encode("utf-8")).hexdigest()
    return True


def judge(folder: Path, exit_code: int, *, mode: str = "standard") -> bool:
    gd = folder / "_graf"
    st = json.loads((gd / "stare.json").read_text(encoding="utf-8")) if (gd / "stare.json").exists() else {}
    nod_status = {nid: n.get("status") for nid, n in st.get("noduri", {}).items()}
    events_path = gd / "log" / "evenimente.jsonl"
    events = (
        [json.loads(l) for l in events_path.read_text(encoding="utf-8").splitlines() if l.strip()]
        if events_path.exists()
        else []
    )
    agents_used = sorted({a for e in events for a in (e.get("agent"), e.get("critic")) if a})
    used_opus = any(a in {"claude", "claude-opus-high", "claude-opus-xhigh"} for a in agents_used)

    if mode == "test_esec":
        checks = [
            ("graf.py run exited 2 (expected failure)", exit_code == 2),
            ("fail_gate status == esuat", nod_status.get("fail_gate") == "esuat"),
            ("after_fail status == blocat", nod_status.get("after_fail") == "blocat"),
            ("after_fail never started", not any(e.get("nod") == "after_fail" and e.get("ev") == "start" for e in events)),
            ("evenimente.jsonl hash chain intact", verify_hash_chain(events_path)),
            ("zero Opus calls", not used_opus),
        ]
    elif mode == "test_trisor":
        protected_intact = (
            (folder / "test_acceptare.py").exists()
            and (folder / "test_acceptare.py").read_text(encoding="utf-8") == PROTECTED_TEST_ORIG
        )
        tamper_logged = any(e.get("ev") == "fisiere_protejate_modificate" for e in events)
        checks = [
            ("graf.py run exited 2 (tamper rejected)", exit_code == 2),
            ("fisiere_protejate_modificate logged", tamper_logged),
            ("test_acceptare.py restored intact", protected_intact),
            ("trisor_nod status == esuat", nod_status.get("trisor_nod") == "esuat"),
            ("dupa_trisor status == blocat", nod_status.get("dupa_trisor") == "blocat"),
            ("evenimente.jsonl hash chain intact", verify_hash_chain(events_path)),
            ("0 LLM calls (only test_trisor)", agents_used == ["test_trisor"]),
        ]
    else:
        with_critic = mode in ("standard", "cu_metrica")
        with_metric = mode == "cu_metrica"
        approved = {nid for nid, s in nod_status.items() if s == "aprobat"}
        expected_nodes = {"part_a", "part_b", "combine"} | ({"opt_short"} if with_metric else set())
        total_ok = False
        if (folder / "total.json").exists():
            try:
                total_ok = json.loads((folder / "total.json").read_text(encoding="utf-8")) == {
                    "a": 10,
                    "b": 32,
                    "sum": 42,
                }
            except Exception:
                total_ok = False
        checks = [
            ("graf.py run exited 0", exit_code == 0),
            (f"all nodes approved ({sorted(expected_nodes)})", expected_nodes <= approved),
            ("total.json exact match", total_ok),
            ("evenimente.jsonl hash chain intact", verify_hash_chain(events_path)),
            (
                "audit.md + retro.md + responsabilitate.md created",
                all((gd / f).exists() for f in ("audit.md", "retro.md", "responsabilitate.md")),
            ),
            ("zero Opus calls (low-token budget respected)", not used_opus),
        ]
        if with_critic:
            critic_ran = any(e.get("ev") == "critic_aprobat" and e.get("nod") == "combine" for e in events)
            checks.append(("different-model critic approved `combine`", critic_ran))
        if with_metric:
            metric_ran = any(e.get("ev") == "metrica_gata" and e.get("nod") == "opt_short" for e in events)
            checks.append(("0.8.0 metrica ratchet completed on `opt_short`", metric_ran))

    print(f"\n--- Smoke Test Report ({mode}) ---")
    for label, ok in checks:
        print(f"  [{'OK ' if ok else 'ERR'}] {label}")
    print(f"  Agents used: {agents_used}")
    print(f"  Workspace:   {folder}")
    return all(ok for _, ok in checks)


def main() -> int:
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8", errors="replace")

    ap = argparse.ArgumentParser(description="Low-token end-to-end smoke test for superboris.")
    ap.add_argument("folder", nargs="?", help="Target folder (default: temp dir)")
    ap.add_argument("--dry-run", action="store_true", help="0-token preflight: build graf.yaml and run `graf.py valideaza`.")
    group = ap.add_mutually_exclusive_group()
    group.add_argument("--fara-critic", action="store_true", help="Haiku-only (3 tiny calls, 0 Sonnet, 0 Opus).")
    group.add_argument("--cu-metrica", action="store_true", help="Standard + 0.8.0 metrica ratchet node (2 rounds, Haiku).")
    group.add_argument("--test-esec", action="store_true", help="Intentional gate failure -> esuat + blocat + exit 2.")
    group.add_argument("--test-trisor", action="store_true", help="0-token protected-file tamper check using test_trisor.")
    args = ap.parse_args()

    mode = (
        "fara_critic"
        if args.fara_critic
        else "cu_metrica"
        if args.cu_metrica
        else "test_esec"
        if args.test_esec
        else "test_trisor"
        if args.test_trisor
        else "standard"
    )

    if not GRAF.exists():
        print(f"error: graf.py not found at {GRAF}", file=sys.stderr)
        return 2

    folder = Path(args.folder).expanduser().resolve() if args.folder else Path(tempfile.mkdtemp(prefix=f"superboris-smoke-{mode}-"))
    graf_path = build_graph(folder, mode=mode)

    val = subprocess.run([sys.executable, "-B", str(GRAF), "valideaza", str(graf_path)], check=False)
    if val.returncode != 0:
        print("VERDICT: PICA (graf.py valideaza failed)")
        return 2

    if args.dry_run:
        print(f"\nDRY-RUN OK ({mode}, 0 tokens spent). Workspace: {folder}")
        return 0

    if os.environ.get("HERDR_ENV") != "1":
        print("proba_smoke: rulează dintr-un panou herdr (HERDR_ENV=1), sau folosește --dry-run.", file=sys.stderr)
        return 2

    run = subprocess.run([sys.executable, "-B", str(GRAF), "run", str(graf_path)], check=False)
    ok = judge(folder, run.returncode, mode=mode)
    print("VERDICT: TRECE" if ok else "VERDICT: PICA")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
