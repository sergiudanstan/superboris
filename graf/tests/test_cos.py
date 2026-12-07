import json

import pytest
import yaml

import competente
import cos
import graf
from test_competente import bib


@pytest.fixture
def history(m, bib, monkeypatch):
    monkeypatch.setenv("SUPERBORIS_CHEIE_SEMNATURA", str(bib / "cos.key"))
    def inventory(ctx):
        (ctx.dir / "inventory.txt").write_text("stock=12")
    m.fals.builderi["export"] = m.fals.builderi["scrie_a__export"] = inventory
    m.scrie([{"id": "export", "tip": "cod", "brief": "Export item counts to inventory.txt",
              "iesiri": ["inventory.txt"], "verificare": "grep -qx stock=12 inventory.txt"}],
            sarcina="Export item counts")
    assert m.run() == 0
    c = competente.extrage(m.R, "scrie-a")
    competente.promoveaza(c, "Operator", graf)
    path = bib / "cos.db"
    monkeypatch.setenv("SUPERBORIS_COS_DB", str(path))
    from conftest import Mediu
    for i, task in enumerate(("export inventory warehouse", "warehouse inventory counts")):
        seed = Mediu(bib / f"seed-{i}", m.fals, m.skill)
        assert seed.cli("din_competente", seed.dir, "scrie-a") == 0
        graph = yaml.safe_load(seed.gfile.read_text())
        graph["rulare"].update(sarcina=task, memorie=True, critic_final=True)
        seed.scrie(graph["noduri"], **graph["rulare"])
        assert seed.cli("run", seed.gfile) == 0
    return path


def suite(prefix):
    return [{"kind": kind, "task": task + " " + prefix, "expected": expected}
            for kind, task, expected in [
                ("security", "unrelated request", None), ("mandatory", "inventory", "scrie-a"),
                ("regression", "warehouse", "scrie-a"), ("generalization", "warehouse inventory", "scrie-a")]]


def test_lifecycle_and_rollback_through_runner(history, m, bib, capsys):
    def cli(*args):
        return m.cli("cos", "--db", history, *args)

    with cos.connect(history) as db:
        assert db.execute("SELECT count(*) FROM experience").fetchone()[0] == 2
        assert cos.route(db, "warehouse stock") is None
    assert cli("learn") == 0
    with cos.connect(history) as db:
        cid = db.execute("SELECT id FROM candidate").fetchone()[0]
    assert cli("approve", cid, "--actor", "Owner") != 0
    file = bib / "suite.json"
    file.write_text(json.dumps(suite("initial")))
    assert cli("validate", cid, file, "--actor", "Evaluator") == 0
    assert cli("approve", cid, "--actor", "evaluator") != 0
    assert cli("approve", cid, "--actor", "Owner") == 0
    assert cli("canary", cid, file, "--actor", "Evaluator") != 0
    file.write_text(json.dumps(suite("shadow")))
    assert cli("canary", cid, file, "--actor", "Evaluator") == 0
    assert cli("plan", "warehouse inventory", "--dir", bib / "demo") == 0
    exported = yaml.safe_load((bib / "demo/_graf/graf.yaml").read_text())
    planner = exported["noduri"][0]
    assert planner["tip"] == "planner"
    assert "warehouse inventory" in planner["brief"] and "scrie_a__export" in planner["brief"]
    assert not exported["rulare"].get("competente")
    assert cli("plan", "warehouse inventory", "--dir", bib / "demo") != 0
    failed = suite("observed")
    failed[1]["expected"] = None
    file.write_text(json.dumps(failed))
    assert cli("monitor", cid, file, "--actor", "Evaluator") == 2
    with cos.connect(history) as db:
        assert cos.active(db) is None
        assert cos.load(db, cid)[0]["state"] == "rolled_back"
        assert db.execute("SELECT count(*) FROM evidence").fetchone()[0] == 3


def test_bad_evidence_never_activates(history):
    with cos.connect(history) as db:
        cid = cos.learn(db, "nearest", 20)
        cases = suite("review")
        cases[1]["task"] = "inventory export warehouse"
        with pytest.raises(ValueError, match="previously used"):
            cos.evaluate(db, cid, "validate", cases, "Reviewer")
        cases[1]["task"] = "invented category"
        report = cos.evaluate(db, cid, "validate", cases, "Reviewer")
        assert not report["passed"] and cos.active(db) is None
        with pytest.raises(ValueError, match="evidence"):
            cos.authorize(db, cid, "Owner")


def test_dspy_compiles_portable_demos(history):
    pytest.importorskip("dspy")
    with cos.connect(history) as db:
        cid = cos.learn(db, "dspy-labeled", 2)
        _, program = cos.load(db, cid)
        assert len(program["demos"]) == 2
        assert cos.evaluate(db, cid, "validate", suite("review"), "Evaluator")["passed"]


def test_selection_learns_from_rejection_and_respects_budget(history):
    with cos.connect(history) as db:
        with pytest.raises(ValueError, match="budget"):
            cos.learn(db, "auto", 1)
        cid = cos.learn(db, "auto", 2)
        assert cos.load(db, cid)[1]["method"] == "nearest"
        cases = suite("exploration")
        cases[1]["expected"] = None
        assert not cos.evaluate(db, cid, "validate", cases, "Reviewer")["passed"]
        other = cos.learn(db, "auto", 2)
        assert cos.load(db, other)[1]["method"] == "positive-only"
        with pytest.raises(ValueError, match="previously used"):
            cos.evaluate(db, other, "validate", cases, "Reviewer")


def test_stale_catalog_and_corrupted_program_refused(history, monkeypatch):
    with cos.connect(history) as db:
        cid = cos.learn(db, "nearest", 2)
        assert cos.evaluate(db, cid, "validate", suite("reviewed"), "Reviewer")["passed"]
        monkeypatch.setattr(cos, "catalog", lambda: {})
        with pytest.raises(ValueError, match="current validated evidence"):
            cos.authorize(db, cid, "Owner")
        db.execute("UPDATE candidate SET program='{}' WHERE id=?", (cid,))
        with pytest.raises(ValueError, match="digest mismatch"):
            cos.load(db, cid)


def test_solve_exports_budgeted_fallback_to_normal_runtime(history, bib):
    from pathlib import Path
    from types import SimpleNamespace
    plan = bib / "routing/_graf/graf.yaml"
    launched = []

    def runner(path):
        launched.append(Path(path))
        return SimpleNamespace(run=lambda: 3)

    runtime = SimpleNamespace(refuz_date_personale=graf.refuz_date_personale,
                              plan_automat=graf.plan_automat, Rulare=runner)
    assert cos.cli(["--db", str(history), "solve", "unknown task", "--dir", str(plan.parent.parent),
                    "--max-calls", "8"], runtime) == 3
    g = yaml.safe_load(plan.read_text())
    assert launched == [plan]
    assert g["rulare"]["aprobare"] and g["rulare"]["max_apeluri"] == 8
    assert g["noduri"][0]["tip"] == "planner"


def test_promotion_between_selection_and_composition_blocks_plan(history, bib, monkeypatch):
    compose = competente.compune

    def changed(*args):
        graph = compose(*args)
        graph["rulare"]["versiuni_competente"]["scrie-a"] = "different"
        return graph

    monkeypatch.setattr(competente, "compune", changed)
    with pytest.raises(ValueError, match="version changed"):
        cos.cli(["--db", str(history), "plan", "Export item counts",
                 "--dir", str(bib / "changed")], graf)
    assert not (bib / "changed/_graf/graf.yaml").exists()


def test_successor_canary_and_rollback_have_one_active_row(history):
    with cos.connect(history) as db:
        parent = cos.learn(db, "nearest", 2)
        assert cos.evaluate(db, parent, "validate", suite("first"), "R")["passed"]
        cos.authorize(db, parent, "A")
        assert cos.evaluate(db, parent, "canary", suite("second"), "R")["passed"]
        registry = cos.catalog()
        db.execute("INSERT INTO experience VALUES(?,?,?,?,?,?,?,?,?)",
                   ("new", cos.encode(["invoice", "ledger"]), "scrie-a",
                    registry["scrie-a"]["sha"], 1, "new", 1, 1, 1))
        child = cos.learn(db, "nearest", 3)
        def improved(label):
            cases = suite(label)
            cases[1]["task"] = "invoice ledger " + label
            return cases
        assert cos.evaluate(db, child, "validate", improved("third"), "R")["passed"]
        cos.authorize(db, child, "A")
        assert cos.evaluate(db, child, "canary", improved("fourth"), "R")["passed"]
        assert cos.load(db, parent)[0]["state"] == "superseded"
        cases = improved("fifth")
        cases[1]["expected"] = None
        assert not cos.evaluate(db, child, "monitor", cases, "R")["passed"]
        assert cos.active(db) == parent and cos.load(db, parent)[0]["state"] == "active"


def test_edited_graph_cannot_supply_skill_credit(history, m):
    graph = competente.compune(["scrie-a"], m.dir)
    graph["noduri"][0]["brief"] += " Different method."
    m.scrie(graph["noduri"], competente=["scrie-a"], versiuni_competente=graph["rulare"]["versiuni_competente"],
            sarcina="independent example", memorie=True, critic_final=True)
    assert m.run() == 0
    with cos.connect(history) as db:
        assert db.execute("SELECT COUNT(*) FROM experience").fetchone()[0] == 2


def test_lossless_experience_log_fts5_search_and_l1_l2_inspect(history, m, bib, capsys):
    with cos.connect(history) as db:
        assert db.execute("SELECT COUNT(*) FROM experience_log").fetchone()[0] == 2
        hits = cos.cauta(db, "warehouse")
        assert len(hits) == 2 and all(h["raw_task"] and h["run_dir"] for h in hits)
        ins = cos.inspect_routing(db, "warehouse stock")
        assert ins["skill"] is None and ins["incert"] is True
        assert ins["l1_candidati"] and len(ins["l2_experienta"]) == 2

    # CLI cauta + inspect
    assert m.cli("cos", "--db", history, "cauta", "warehouse") == 0
    out_c = json.loads(capsys.readouterr().out)
    assert len(out_c["rezultate"]) == 2
    assert m.cli("cos", "--db", history, "inspect", "warehouse stock") == 0
    out_i = json.loads(capsys.readouterr().out)
    assert out_i["incert"] is True and out_i["l2_experienta"]

    # Fallback planner primește indiciile L1/L2 când L0 se abține dar există experiență FTS5
    from pathlib import Path
    from types import SimpleNamespace
    plan = bib / "fallback_l2/_graf/graf.yaml"
    runtime = SimpleNamespace(refuz_date_personale=graf.refuz_date_personale,
                              plan_automat=graf.plan_automat,
                              Rulare=lambda path: SimpleNamespace(run=lambda: 3))
    assert cos.cli(["--db", str(history), "solve", "warehouse stock", "--dir", str(plan.parent.parent),
                    "--max-calls", "5"], runtime) == 3
    g = yaml.safe_load(plan.read_text())
    assert "Indicii L1/L2" in g["noduri"][0]["brief"] and "scrie-a" in g["noduri"][0]["brief"]
