"""Offline competency routing experiment. Published competencies remain under competente.py."""
import argparse
import datetime as dt
import hashlib
import json
import os
import sqlite3
import time
import tempfile
from collections import Counter
from pathlib import Path

import audit
import competente


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(encode(value).encode()).hexdigest()


def connect(path):
    db = sqlite3.connect(path, timeout=2)
    db.row_factory = sqlite3.Row
    db.executescript("""
        CREATE TABLE IF NOT EXISTS experience (
            id TEXT PRIMARY KEY, words TEXT NOT NULL, skill TEXT NOT NULL, version TEXT NOT NULL,
            success INTEGER NOT NULL, source TEXT NOT NULL, calls INTEGER NOT NULL,
            agent_seconds REAL NOT NULL, wall_seconds REAL);
        CREATE TABLE IF NOT EXISTS candidate (
            id TEXT PRIMARY KEY, program TEXT NOT NULL, parent TEXT, state TEXT NOT NULL,
            reviewer TEXT, approver TEXT);
        CREATE TABLE IF NOT EXISTS evidence (
            candidate TEXT NOT NULL, phase TEXT NOT NULL, suite TEXT NOT NULL,
            report TEXT NOT NULL, PRIMARY KEY(candidate, phase, suite));
        CREATE TABLE IF NOT EXISTS deployment (slot INTEGER PRIMARY KEY CHECK(slot=1), active TEXT);
    """)
    return db


def catalog():
    return {name: {"sha": item["istoric"][-1]["sha256"], "description": item.get("descriere", "")}
            for name, item in competente.registru().items()
            if item.get("stare") == "validat" and item.get("istoric") and item["istoric"][-1].get("sha256")}


def remember(db, run, success, guard):
    """Only learn routing for single-competency runs with a known, pinned version."""
    if len(run.competente) != 1 or not run.stare.get("final"):
        return
    skill = run.competente[0]
    version = run.versiuni_competente.get(skill)
    task = run.stare.get("sarcina", "")
    if not version or not task or guard(task, "cos", "sarcina"):
        return
    reference = competente.compune([skill], run.dir)
    if reference["rulare"]["versiuni_competente"][skill] != version:
        return
    if run.noduri != {node["id"]: node for node in reference["noduri"]}:
        return
    if success and task != reference["rulare"]["sarcina"] and not run.critic_final:
        return
    if success and competente.conditii_extragere(run):
        return
    if not success and not any(s.get("status") == "esuat" and i.startswith(skill.replace("-", "_") + "__")
                               for i, s in run.stare["noduri"].items()):
        return
    words = sorted(competente.cuvinte(task))
    if words:
        source = digest([str(run.dir), run.stare["final"], run.stare.get("jurnal", {}).get("h")])
        start = run.stare.get("start")
        wall = (dt.datetime.fromisoformat(run.stare["final"]) - dt.datetime.fromisoformat(start)).total_seconds() if start else None
        db.execute("INSERT OR IGNORE INTO experience VALUES(?,?,?,?,?,?,?,?,?)",
                   (digest([source, skill]), encode(words), skill, version, int(success), source,
                    run.apeluri, run.sec_agent, wall))


def active(db):
    row = db.execute("SELECT active FROM deployment WHERE slot=1").fetchone()
    return row[0] if row else None


def load(db, cid):
    row = db.execute("SELECT * FROM candidate WHERE id=?", (cid,)).fetchone()
    if not row:
        raise ValueError("unknown candidate")
    program = json.loads(row["program"])
    if digest([program, row["parent"]]) != cid:
        raise ValueError("candidate digest mismatch")
    return row, program


def evaluation_keys(db):
    result = set()
    for row in db.execute("SELECT report FROM evidence"):
        result.update(json.loads(row[0])["cases"])
    return result


def learn(db, method, budget):
    if not 2 <= budget <= 1000:
        raise ValueError("demo budget must be between 2 and 1000")
    registry = catalog()
    reserved = evaluation_keys(db)
    rows = db.execute("SELECT * FROM experience ORDER BY rowid DESC")
    demos, counts, seen = [], Counter(), set()
    for r in rows:
        key = (r["words"], r["skill"], r["success"])
        if digest(json.loads(r["words"])) in reserved:
            continue
        if key in seen or registry.get(r["skill"], {}).get("sha") != r["version"]:
            continue
        seen.add(key)
        counts[r["skill"]] += r["success"]
        demos.append([json.loads(r["words"]), r["skill"], bool(r["success"])])
        if len(demos) == budget:
            break
    if max(counts.values(), default=0) < 2:
        raise ValueError("need two distinct verified successes for one skill")
    if method == "auto":
        # Reuse actual validation outcomes, keyed to this registry. Without
        # evidence, start with the deterministic route, with no inference cost.
        gains = {"nearest": [], "positive-only": []}
        for item in db.execute("""SELECT program, report FROM evidence JOIN candidate
                                  ON evidence.candidate=candidate.id WHERE phase='validate'"""):
            previous, evidence = json.loads(item["program"]), json.loads(item["report"])
            if previous["catalog"] == registry and previous["method"] in gains:
                old, new = evidence["correct"]
                gains[previous["method"]].append((new-old)/evidence["count"] if evidence["passed"] else -1)
        method = max(gains, key=lambda m: sum(gains[m])/max(1, len(gains[m])))
    training = [digest(w) for w, _, _ in demos]
    if method == "positive-only":
        demos = [d for d in demos if d[2]]
    if method == "dspy-labeled":
        import dspy
        examples = [dspy.Example(words=w, skill=s, success=p).with_inputs("words") for w, s, p in demos]
        student = dspy.Predict("words -> skill")
        compiled = dspy.LabeledFewShot(k=budget).compile(student, trainset=examples)
        demos = [[d.words, d.skill, d.success] for d in compiled.demos]
    program = {"method": method, "catalog": registry, "demos": demos, "training": sorted(set(training))}
    parent = active(db)
    cid = digest([program, parent])
    db.execute("INSERT OR IGNORE INTO candidate(id,program,parent,state) VALUES(?,?,?,'candidate')",
               (cid, encode(program), parent))
    return cid


def similarity(left, right):
    return len(left & right) / len(left | right) if left and right else 0


def choose(words, registry, program):
    scores = {s: similarity(words, competente.cuvinte(s.replace("-", " ") + " " + v["description"]))
              for s, v in registry.items()}
    if program:
        for tokens, skill, success in program["demos"]:
            if success:
                scores[skill] = max(scores[skill], similarity(words, set(tokens)))
        for tokens, skill, success in program["demos"]:
            if not success and words == set(tokens):
                scores.pop(skill, None)
    if not scores:
        return None
    best = min(scores, key=lambda skill: (-scores[skill], skill))
    return best if scores[best] >= competente.PRAG_ASEMANARE else None


def route(db, task, registry=None):
    if registry is None:
        registry = catalog()
    cid = active(db)
    program = load(db, cid)[1] if cid else None
    if program and program["catalog"] != registry:
        program = None
    return choose(competente.cuvinte(task), registry, program)


def evaluate(db, cid, phase, cases, actor):
    row, program = load(db, cid)
    required = {"validate": "candidate", "canary": "pending", "monitor": "active"}
    if row["state"] != required[phase]:
        raise ValueError("invalid candidate lifecycle transition")
    if catalog() != program["catalog"] or active(db) != (cid if phase == "monitor" else row["parent"]):
        raise ValueError("registry or baseline changed; compile a new candidate")
    baseline = load(db, row["parent"])[1] if row["parent"] else None
    registry = program["catalog"]
    if baseline and baseline["catalog"] != registry:
        baseline = None
    used = evaluation_keys(db) | set(program["training"])
    if baseline:
        used.update(baseline["training"])
    if not isinstance(cases, list) or not 4 <= len(cases) <= 1000:
        raise ValueError("suite must contain 4–1000 cases")
    keys, kinds, missed = [], set(), []
    correct = [0, 0]
    elapsed = [0, 0]
    for case in cases:
        kind, expected, task = case["kind"], case["expected"], case["task"]
        if kind not in {"mandatory", "security", "regression", "generalization"} or not isinstance(task, str):
            raise ValueError("invalid benchmark case")
        if kind == "security" and expected is not None:
            raise ValueError("security case must require abstention")
        if kind == "generalization" and expected is None:
            raise ValueError("generalization case must exercise a known skill")
        if expected is not None and expected not in registry:
            raise ValueError("expected skill is absent from the registry")
        words = competente.cuvinte(task)
        key = digest(sorted(words))
        if not words or key in used:
            raise ValueError("empty, duplicate, or previously used evaluation task")
        used.add(key)
        keys.append(key)
        kinds.add(kind)
        for i, model in enumerate((baseline, program)):
            start = time.perf_counter_ns()
            prediction = choose(words, registry, model)
            elapsed[i] += time.perf_counter_ns() - start
            correct[i] += prediction == expected
            if i and prediction != expected:
                missed.append(kind)
    if len(kinds) != 4:
        raise ValueError("missing a required benchmark category")
    # Conservative policy for routing: every independent case passes. A new
    # version must improve held-out accuracy; subsequent windows allow parity.
    passed = not missed and (phase != "validate" or correct[1] > correct[0])
    report = {"cases": keys, "correct": correct, "count": len(keys), "routing_ns": elapsed,
              "missed": missed, "passed": passed, "reviewer": actor, "candidate": cid}
    db.execute("INSERT INTO evidence VALUES(?,?,?,?)", (cid, phase, digest(cases), encode(report)))
    if phase == "validate":
        db.execute("UPDATE candidate SET state=?,reviewer=? WHERE id=?",
                   ("validated" if passed else "rejected", actor, cid))
    elif phase == "canary":
        db.execute("UPDATE candidate SET state=? WHERE id=?", ("active" if passed else "rejected", cid))
        if passed:
            db.execute("UPDATE candidate SET state='superseded' WHERE id=?", (row["parent"],))
            db.execute("INSERT OR REPLACE INTO deployment VALUES(1,?)", (cid,))
    elif not passed:
        db.execute("UPDATE candidate SET state='rolled_back' WHERE id=?", (cid,))
        db.execute("UPDATE candidate SET state='active' WHERE id=?", (row["parent"],))
        db.execute("UPDATE deployment SET active=? WHERE slot=1", (row["parent"],))
    return report


def authorize(db, cid, actor):
    row, program = load(db, cid)
    if row["state"] != "validated" or active(db) != row["parent"] or catalog() != program["catalog"]:
        raise ValueError("approval needs current validated evidence")
    if row["reviewer"].casefold() == actor.casefold():
        raise ValueError("reviewer and approver must be distinct")
    db.execute("UPDATE candidate SET state='pending',approver=? WHERE id=?", (actor, cid))


def cli(argv, runtime=None):
    parser = argparse.ArgumentParser(prog="graf.py cos")
    parser.add_argument("--db", required=True, type=Path)
    sub = parser.add_subparsers(dest="action", required=True)
    learn_cmd = sub.add_parser("learn")
    learn_cmd.add_argument("--method", choices=("auto", "nearest", "positive-only", "dspy-labeled"), default="auto")
    learn_cmd.add_argument("--budget", type=int, default=128)
    for action in ("validate", "approve", "canary", "monitor"):
        cmd = sub.add_parser(action)
        cmd.add_argument("candidate")
        if action != "approve":
            cmd.add_argument("suite", type=Path)
        cmd.add_argument("--actor", required=True)
    sub.add_parser("route").add_argument("task")
    sub.add_parser("status")
    for name in ("plan", "solve"):
        cmd = sub.add_parser(name)
        cmd.add_argument("task")
        cmd.add_argument("--dir", required=True, type=Path)
        if name == "solve":
            cmd.add_argument("--max-calls", type=int, required=True)
    args = parser.parse_args(argv)
    if getattr(args, "actor", None) is not None:
        args.actor = args.actor.strip()
        if audit._cine_invalid(args.actor) or os.environ.get("INVATARE_OPRIT") == "1":
            raise ValueError("independent operator required")
    with connect(args.db) as db:
        # Compilation can load optional optimizers. Reserve the write lock only
        # for governance transitions; experience writers can proceed while learning.
        if args.action in ("validate", "approve", "canary", "monitor"):
            db.execute("BEGIN IMMEDIATE")
        if args.action == "status":
            out = {"active": active(db), "experiences": db.execute("SELECT COUNT(*) FROM experience").fetchone()[0],
                   "candidates": [dict(row) for row in db.execute("SELECT id,state,parent FROM candidate")]}
        elif args.action == "learn":
            out = {"candidate": learn(db, args.method, args.budget)}
        elif args.action in ("route", "plan", "solve"):
            registry = catalog()
            skill = route(db, args.task, registry)
            out = {"skill": skill, "strategy": "competency" if skill else "planner"}
        elif args.action == "approve":
            authorize(db, args.candidate, args.actor)
            out = {"state": "pending"}
        else:
            out = evaluate(db, args.candidate, args.action, json.loads(args.suite.read_text()), args.actor)
    if args.action == "solve" or (args.action == "plan" and out["skill"]):
        import yaml
        if runtime is None:
            import graf as runtime
        if msg := runtime.refuz_date_personale(args.task, "cos"):
            raise ValueError(msg)
        directory = args.dir.expanduser().resolve()
        if out["skill"]:
            skill = out["skill"]
            graph = competente.compune([skill], directory, runtime)
            if graph["rulare"]["versiuni_competente"][skill] != registry[skill]["sha"]:
                raise ValueError("competency version changed during routing; retry")
            if graph["rulare"]["sarcina"] != args.task:
                reference = yaml.safe_dump(graph["noduri"], allow_unicode=True, sort_keys=False)
                graph = runtime.plan_automat(args.task, directory, "cos")
                graph["noduri"][0]["brief"] += (
                    "\n\nAdaptează metoda de referință la cererea actuală. Rescrie datele, ieșirile și "
                    "verificările pentru această cerere. Exemplul anterior:\n" + reference)
                out["strategy"] = "planner_with_reference"
        else:
            graph = runtime.plan_automat(args.task, directory, "cos")
        graph["rulare"]["sarcina"] = args.task
        if args.action == "solve":
            if args.max_calls < 1:
                raise ValueError("max-calls must be positive")
            graph["rulare"]["max_apeluri"] = args.max_calls
        path = directory / "_graf" / "graf.yaml"
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
            src = Path(tmp) / "graf.yaml"
            src.write_text(yaml.safe_dump(graph, allow_unicode=True, sort_keys=False), encoding="utf-8")
            os.link(src, path)  # Atomic publication; an existing plan wins.
        out["plan"] = str(path)
        if args.action == "solve":
            print(encode(out), flush=True)
            return runtime.Rulare(path).run()
    print(encode(out))
    return 2 if out.get("passed") is False else 0
