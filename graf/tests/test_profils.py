"""Alias profile enforcement and Rex isolation at the runner boundary."""
import os
from pathlib import Path
import shutil
import subprocess
import types

import pytest

import graf
import profil_rulare
import transport_rex


@pytest.fixture(autouse=True)
def production_profiles(m):
    # The existing repository fixture uses fictitious agent kinds for unrelated tests.
    m.skill.joinpath("agenti.yaml").write_bytes(
        (Path(__file__).resolve().parents[1] / "agenti.yaml").read_bytes())


@pytest.mark.parametrize("alias,choice", profil_rulare.PROFILES.items())
def test_profile_config_selects_only_one_family(m, monkeypatch, alias, choice):
    family, transport = choice
    monkeypatch.setenv("SUPERBORIS_TRANSPORT", "orch")
    m.scrie([], profil=alias)
    run = graf.Rulare(m.gfile, descopera=False, reia=False)
    assert run.transport == transport
    assert {a["kind"] for a in run.cfg["agenti"].values()} == {family}
    assert all(run.cfg["rutare"].values())
    assert all(run.cfg["agenti"][a]["kind"] == family for a in run.lista_preluare("planner"))
    if family == "agy":
        assert {a["args"][1] for a in run.cfg["agenti"].values()} == {
            f"gemini-4-neon-{v}" for v in ("low","medium","high","xhigh")}
    if transport == "rex":
        assert run.echipa_cfg == []
    # A resumed run loads the same persisted choice.
    assert graf.Rulare(m.gfile, resume=True, descopera=False, reia=False).transport == transport


@pytest.mark.parametrize("profile,transport", [
    ("superboris-codex-rex", "herdr"), ("superboris-claude", "rex"),
    ("superboris-agy-rex-other", None), ([], None), (None, "rex"),
])
def test_bad_profiles_fail_closed(m, profile, transport):
    m.scrie([], profil=profile, transport=transport)
    assert "INVALID:" in m.cli("valideaza", m.gfile)
    assert not (m.gd / "stare.json").exists()


def test_rex_preflight_never_calls_herdr_or_writes_graph(tmp_path, monkeypatch):
    def no_herdr(*a, **k):
        pytest.fail("Rex alias accessed Herdr")
    monkeypatch.setattr(graf, "herdr", no_herdr)
    monkeypatch.setattr(transport_rex, "executable", lambda: "absent-rex")
    d = tmp_path / "new"
    with pytest.raises(SystemExit, match="Rex indisponibil"):
        graf.auto("small test", str(d), profil="superboris-agy-rex")
    assert not d.exists()


@pytest.mark.parametrize("family", ["claude", "codex", "agy"])
def test_real_runner_uses_only_rex_lifecycle(m, monkeypatch, family):
    def no_herdr(*a, **k):
        pytest.fail("Rex graph accessed Herdr")
    monkeypatch.setattr(graf, "herdr", no_herdr)
    monkeypatch.delenv("HERDR_ENV", raising=False)
    monkeypatch.delenv("HERDR_WORKSPACE_ID", raising=False)
    monkeypatch.setattr(transport_rex, "preflight", lambda: None)
    if family == "codex":
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    trace = []

    class Rex:
        def __init__(self, _): pass
        def reserve(self, kind, args, label):
            trace.append(("reserve", kind))
            return "rex:control", "rex:control"
        def send(self, key, text):
            trace.append(("send", key))
            (m.dir / "answer.txt").write_text("answer\n")
            for f in (m.gd / "gata",):
                (f / "a.1.p1").write_text("GATA\n")
            return "trimis"
        def status(self, key): return "done"
        def read(self, key): return ""
        def close(self, key): trace.append(("close", key))
        def finish(self): trace.append(("finish", None))

    monkeypatch.setattr(transport_rex, "TransportRex", Rex)
    m.scrie([dict(id="a",tip="mecanic",brief="Answer a",iesiri=["answer.txt"],
                  verificare="grep -qx answer answer.txt",critic=0,max_iter=1,escaladare=False)],
            profil=f"superboris-{family}-rex")
    assert m.cli("run", m.gfile) == 0
    assert m.stare()["noduri"]["a"]["status"] == "aprobat"
    assert trace == [("reserve", family), ("send", "rex:control"), ("close", "rex:control"), ("finish", None)]


def test_rex_worker_uses_argv_and_gates_on_exit(tmp_path, monkeypatch):
    capture = []
    def cli(binary, *args):
        capture.append(args)
        return '{"block_ids":["block:123"],"window_id":"window:234"}'
    monkeypatch.setattr(transport_rex, "executable", lambda: "rex")
    monkeypatch.setattr(transport_rex, "call", cli)
    monkeypatch.setattr(transport_rex.shutil, "which", lambda s: "/fake/bin/" + s)
    monkeypatch.setattr(transport_rex.subprocess, "Popen", lambda *a, **k: types.SimpleNamespace(poll=lambda: 0))
    rex = transport_rex.TransportRex(tmp_path)
    key, _ = rex.reserve("agy", ["--model","gemini-4-neon-medium"], "task")
    raw = 'A brief "with quotes" and $(echo ignored)'
    assert rex.send(key, raw) == "trimis"
    assert capture[0][0] == "run" and "--shell=none" in capture[0]
    assert capture[0][-4:] == ("/fake/bin/agy", "--model", "gemini-4-neon-medium", f"--print={raw}")
    assert rex.status(key) == "done"
    rex.finish()
    assert capture[-1] == ("block", "close", "block:123")


@pytest.mark.parametrize("kind", ["claude", "codex", "agy"])
def test_herdr_launch_uses_selected_kind(m, monkeypatch, kind):
    monkeypatch.setattr(transport_rex, "executable", lambda: pytest.fail("Herdr routed to Rex"))
    calls = []
    real = graf.herdr
    def track(*args, **kwargs):
        calls.append(args)
        return real(*args, **kwargs)
    monkeypatch.setattr(graf, "herdr", track)
    m.scrie([], profil=f"superboris-{kind}")
    r = graf.Rulare(m.gfile, descopera=False)
    agent = r.cfg["rutare"]["mecanic"][0]
    pane, tab = r.porneste(agent, "profile-check")
    r.elibereaza(tab)
    started = next(a for a in calls if a[:2] == ("agent", "start"))
    assert started[started.index("--kind") + 1] == kind
    assert any(a[:2] == ("tab", "create") for a in calls)
    if kind == "agy":
        assert "gemini-4-neon-low" in started


def test_rex_analysis_graph_persists_profile(m, monkeypatch):
    m.scrie([], profil="superboris-agy-rex", sarcina="Raport de inventar", memorie=False)
    f = graf.graf_analiza(m.gfile)
    run = graf.Rulare(f, descopera=False, reia=False)
    assert run.transport == "rex"
    assert run.familie_profil == "agy"
    assert all(a.startswith("agy-") for n in run.noduri.values() for a in n.get("agenti", []))


@pytest.mark.parametrize("prompt", [
    "Citește fișierul cu spații și \"ghilimele\".",
    "--literal-leading-dashes",
    "linia întâi\nlinia a doua",
])
def test_agy_print_takes_a_single_literal_flag_value(monkeypatch, prompt):
    monkeypatch.setattr(transport_rex.shutil, "which", lambda _: "/fake/bin/agy")
    assert transport_rex.command("agy", ["--sandbox"], prompt) == [
        "/fake/bin/agy", "--sandbox", f"--print={prompt}",
    ]


def test_installed_agy_parses_rex_print_argument_without_inference(tmp_path):
    if not shutil.which("agy"):
        pytest.skip("AGY CLI is not installed")
    # Ask for an impossible local conversation in an empty HOME. This should
    # fail AFTER argv parsing, BEFORE authenticating or calling a model.
    missing = "superboris-no-such-local-conversation"
    env = {"HOME": str(tmp_path), "USERPROFILE": str(tmp_path),
           "XDG_CONFIG_HOME": str(tmp_path / "config"), "XDG_DATA_HOME": str(tmp_path / "data"),
           "XDG_CACHE_HOME": str(tmp_path / "cache"), "PATH": os.defpath,
           "HTTPS_PROXY": "http://127.0.0.1:1", "HTTP_PROXY": "http://127.0.0.1:1",
           **{k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR") if k in os.environ}}
    cmd = transport_rex.command("agy", [f"--conversation={missing}", "--print-timeout=100ms"],
                                'Citește un fișier cu spații prietenos.')
    result = subprocess.run(cmd, env=env, cwd=tmp_path, stdin=subprocess.DEVNULL, capture_output=True,
                            text=True, timeout=10)
    detail = (result.stdout + result.stderr).lower()
    assert result.returncode != 0
    assert "unexpected argument" not in detail and missing in detail and "not found" in detail, detail


@pytest.mark.parametrize("profile,kind,file_only", [
    ("superboris-agy-rex", "planner", True),
    ("superboris-agy-rex", "mecanic", True),
    ("superboris-agy", "planner", False),
    ("superboris-claude-rex", "planner", False),
    (None, "planner", False),
])
def test_planner_shell_free_brief_is_scoped(m, profile, kind, file_only):
    gate = "test -s distinct-validator-probe"
    m.scrie([dict(id="plan", tip=kind, brief="Write a plan.", verificare=gate,
                  iesiri=["_graf/graf_nou/plan.yaml"])], profil=profile)
    r = graf.Rulare(m.gfile, descopera=False)
    b = r.scrie_brief("plan", 1, 1, "").read_text(encoding="utf-8")
    n = r.noduri["plan"]
    review = r.sablon("brief_critic.md", GATA=r.semn("plan~critic0.1"))
    assert n["verificare"] == gate  # same runner-owned check
    assert (gate not in b) == file_only
    assert ("valideaza " not in b) == (file_only or kind != "planner")
    assert ("echo GATA" not in b) == file_only
    assert ("echo INTREABA" not in b) == file_only
    assert ("echo GATA" not in review) == file_only
    if file_only:
        assert "newline final" in b and "nu porni comenzi shell" in b.lower()


@pytest.mark.skipif(graf.WINDOWS, reason="gate uses a POSIX shell")
@pytest.mark.parametrize("valid", [False, True])
def test_headless_planner_runner_still_checks_plan_and_waits_for_approval(m, monkeypatch, valid):
    import yaml
    def no_herdr(*a, **k):
        pytest.fail("Rex graph accessed Herdr")
    monkeypatch.setattr(graf, "herdr", no_herdr)
    monkeypatch.setattr(transport_rex, "preflight", lambda: None)
    labels = {}
    seen = []

    class Rex:
        def __init__(self, _): pass

        def reserve(self, kind, args, label):
            assert kind == "agy"
            name = label.split(" · ", 1)[1]
            key = "rex:" + name
            labels[key] = name
            return key, key

        def send(self, key, text):
            name = labels[key]
            if name == "plan":
                b = m.brief("plan.1.md")
                fragment = [dict(id="output", tip="mecanic", brief="Write output", iesiri=["output.txt"],
                                 verificare="test -s output.txt", critic=0)]
                if not valid:
                    fragment[0]["depinde_de"] = ["does_not_exist"]
                (m.gd / "graf_nou" / "plan.yaml").write_text(yaml.safe_dump(fragment))
            else:
                assert name.startswith("plan~critic") and valid
                idx = name.removeprefix("plan~critic")
                b = m.brief(f"plan.critic{idx}.1.md")
                (m.gd / "raspunsuri" / f"plan.critic{idx}.1.md").write_text("APROBAT\n")
            assert "echo GATA" not in b
            assert "nu porni comenzi shell" in b.lower()
            (m.gd / "gata" / f"{name}.1.p1").write_text("GATA\n")
            seen.append(name)
            return "trimis"

        def status(self, key): return "done"
        def read(self, key): return ""
        def close(self, key): pass
        def finish(self): pass

    monkeypatch.setattr(transport_rex, "TransportRex", Rex)
    m.scrie([dict(id="plan", tip="planner", brief="Write a plan.", verificare="test -s _graf/graf_nou/plan.yaml",
                  iesiri=["_graf/graf_nou/plan.yaml"], max_iter=1, escaladare=False)],
            profil="superboris-agy-rex", aprobare=True)
    assert m.cli("run", m.gfile) == (3 if valid else 2)
    assert m.ev("poarta", nod="plan")[0]["ok"]  # valid YAML file exists; separate graph validation still runs
    states = m.stare()["noduri"]
    if valid:
        assert states["plan"]["status"] == "aprobat" and states["output"]["status"] == "asteapta"
        assert set(seen) == {"plan", "plan~critic0", "plan~critic1"}
    else:
        assert states["plan"]["status"] == "esuat" and "output" not in states
        assert seen == ["plan"]


@pytest.mark.parametrize("template", ["brief_builder.md", "brief_critic.md", "brief_raspuns.md",
                                      "brief_meta.md", "brief_formal.md", "brief_audit.md", "brief_sistem.md"])
def test_agy_rex_completion_marker_does_not_need_shell(m, template):
    marker = m.gd / "gata" / "node.1.p1"
    brief = graf.sablon(template, agy_rex=True, GATA=marker,
                        SARCINA="Unrelated literal: `echo GATA > {{GATA}}`")
    assert str(marker) in brief
    assert "instrumentul nativ de scriere" in brief
    assert "newline final" in brief
    assert brief.count("echo GATA") == int("Unrelated literal:" in brief)
    assert "echo INTREABA" not in brief
    assert "echo GATA" in graf.sablon(template, GATA=marker)
