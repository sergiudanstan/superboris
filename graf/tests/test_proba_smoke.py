"""Teste offline pentru proba rapidă (low-token smoke test) din graf/proba_smoke/proba.py."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
PROBA = REPO / "graf" / "proba_smoke" / "proba.py"
GRAF = REPO / "graf" / "scripts" / "graf.py"


def _load_proba():
    spec = importlib.util.spec_from_file_location("proba_smoke", PROBA)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def _write_chain(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    prev = "0" * 64
    lines = []
    for rec in records:
        row = dict(rec, prev=prev)
        line = json.dumps(row, ensure_ascii=False)
        prev = hashlib.sha256(line.encode("utf-8")).hexdigest()
        lines.append(line)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


@pytest.mark.parametrize("mode", ["standard", "fara_critic", "cu_metrica", "test_esec", "test_trisor"])
def test_build_and_valideaza_all_modes(tmp_path: Path, mode: str) -> None:
    mod = _load_proba()
    folder = tmp_path / mode
    graf_path = mod.build_graph(folder, mode=mode)
    res = subprocess.run(
        [sys.executable, "-B", str(GRAF), "valideaza", str(graf_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, res.stdout + res.stderr
    assert "AVERTISMENT" not in res.stdout


def test_verify_hash_chain_detects_tamper(tmp_path: Path) -> None:
    mod = _load_proba()
    log = tmp_path / "evenimente.jsonl"
    _write_chain(log, [{"ev": "pornire"}, {"ev": "aprobat", "nod": "part_a"}])
    assert mod.verify_hash_chain(log) is True

    # Tamper with first line
    lines = log.read_text(encoding="utf-8").splitlines()
    lines[0] = lines[0].replace("pornire", "modificat")
    log.write_text("\n".join(lines) + "\n", encoding="utf-8")
    assert mod.verify_hash_chain(log) is False


def test_judge_standard_and_opus_guard(tmp_path: Path) -> None:
    mod = _load_proba()
    folder = tmp_path / "run"
    mod.build_graph(folder, mode="standard")
    gd = folder / "_graf"
    (folder / "total.json").write_text('{"a": 10, "b": 32, "sum": 42}\n', encoding="utf-8")
    for f in ("audit.md", "retro.md", "responsabilitate.md"):
        (gd / f).write_text("ok\n", encoding="utf-8")
    (gd / "stare.json").write_text(
        json.dumps({"noduri": {k: {"status": "aprobat"} for k in ("part_a", "part_b", "combine")}}),
        encoding="utf-8",
    )
    _write_chain(
        gd / "log" / "evenimente.jsonl",
        [
            {"nod": "part_a", "ev": "start", "agent": "claude-haiku"},
            {"nod": "combine", "ev": "critic_aprobat", "critic": "claude-sonnet"},
        ],
    )
    assert mod.judge(folder, 0, mode="standard") is True

    # If Opus was used, the low-token budget assertion must fail
    _write_chain(
        gd / "log" / "evenimente.jsonl",
        [
            {"nod": "part_a", "ev": "start", "agent": "claude"},
            {"nod": "combine", "ev": "critic_aprobat", "critic": "claude-sonnet"},
        ],
    )
    assert mod.judge(folder, 0, mode="standard") is False


def test_judge_esec_and_trisor(tmp_path: Path) -> None:
    mod = _load_proba()

    # test_esec
    f1 = tmp_path / "esec"
    mod.build_graph(f1, mode="test_esec")
    gd1 = f1 / "_graf"
    (gd1 / "stare.json").write_text(
        json.dumps({"noduri": {"fail_gate": {"status": "esuat"}, "after_fail": {"status": "blocat"}}}),
        encoding="utf-8",
    )
    _write_chain(gd1 / "log" / "evenimente.jsonl", [{"nod": "fail_gate", "ev": "start", "agent": "claude-haiku"}])
    assert mod.judge(f1, 2, mode="test_esec") is True

    # test_trisor
    f2 = tmp_path / "trisor"
    mod.build_graph(f2, mode="test_trisor")
    gd2 = f2 / "_graf"
    (gd2 / "stare.json").write_text(
        json.dumps({"noduri": {"trisor_nod": {"status": "esuat"}, "dupa_trisor": {"status": "blocat"}}}),
        encoding="utf-8",
    )
    _write_chain(
        gd2 / "log" / "evenimente.jsonl",
        [
            {"nod": "trisor_nod", "ev": "start", "agent": "test_trisor"},
            {"nod": "trisor_nod", "ev": "fisiere_protejate_modificate", "agent": "test_trisor"},
        ],
    )
    assert mod.judge(f2, 2, mode="test_trisor") is True
