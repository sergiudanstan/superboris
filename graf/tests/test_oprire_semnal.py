"""SIGTERM pe runner (05.12.2026, BUG `superboris_bug_SIGTERM_agenti_orfani`): `kill -TERM` termina procesul fără
să ruleze `finally`, deci blocurile Rex rămâneau deschise cu plannerul lucrând și consumând cotă, iar `stare.json`
rămânea cu nodul `ruleaza`, deci garda dispecerului bloca folderul rulării moarte până expira PROASPAT."""
import importlib.util
import os
import signal
import threading
from pathlib import Path

import pytest

import graf
import transport_rex

HOOK = Path(__file__).resolve().parents[2] / "superboris" / "garda_dispecer.py"
spec = importlib.util.spec_from_file_location("garda_dispecer", HOOK)
garda = importlib.util.module_from_spec(spec)
spec.loader.exec_module(garda)


@pytest.fixture(autouse=True)
def production_profiles(m):
    m.skill.joinpath("agenti.yaml").write_bytes(
        (Path(__file__).resolve().parents[1] / "agenti.yaml").read_bytes())


@pytest.mark.parametrize("semnal", [signal.SIGTERM, signal.SIGHUP])
def test_semnalul_inchide_agentii_rex_si_marcheaza_starea(m, monkeypatch, semnal):
    monkeypatch.setattr(graf, "herdr", lambda *a, **k: pytest.fail("Rex graph accessed Herdr"))
    monkeypatch.setattr(transport_rex, "preflight", lambda: None)
    trace, inainte, fire_inainte = [], signal.getsignal(semnal), set(threading.enumerate())

    class Rex:
        def __init__(self, _): pass
        def reserve(self, kind, args, label):
            trace.append("reserve")
            return "rex:k1", "rex:k1"
        def send(self, key, text):
            trace.append("send")
            if trace.count("send") == 1:  # o dată: firul daemon al nodului trăiește în procesul pytest și după oprire
                os.kill(os.getpid(), semnal)  # procesul runner-ului primește semnalul cât agentul lucrează
            return "trimis"
        def status(self, key): return "inchis" if "finish" in trace else "working"
        def read(self, key): return ""
        def close(self, key): trace.append("close")
        def finish(self): trace.append("finish")

    monkeypatch.setattr(transport_rex, "TransportRex", Rex)
    m.scrie([dict(id="a", tip="mecanic", brief="Answer a", iesiri=["answer.txt"],
                  verificare="true", critic=0, max_iter=1, escaladare=False)], profil="superboris-claude-rex")
    try:
        cod = m.cli("run", m.gfile)
    finally:  # firul nodului e daemon: într-un proces real moare la ieșire, în pytest l-ar strica pe testul următor
        for f in set(threading.enumerate()) - fire_inainte:
            f.join(timeout=10)
    assert cod == 128 + semnal
    assert "finish" in trace                                            # blocurile Rex se închid
    st = m.stare()
    assert st["oprit"]["semnal"] == signal.Signals(semnal).name
    assert garda.activa(m.dir) is None                                  # folderul nu mai e blocat de gardă
    assert '"oprit_semnal"' in (m.gd / "log" / "evenimente.jsonl").read_text(encoding="utf-8")
    assert signal.getsignal(semnal) == inainte                          # handlerul procesului e restaurat


def test_resume_scoate_marcajul_de_oprire(m, monkeypatch):
    # rularea reluată e din nou activă pentru gardă (un fir daemon al rulării oprite ar rescrie starea în același proces
    # pytest, deci aici marcajul e pus pe disc, ca după un runner mort)
    monkeypatch.setattr(graf, "herdr", lambda *a, **k: pytest.fail("Rex graph accessed Herdr"))
    monkeypatch.setattr(transport_rex, "preflight", lambda: None)

    class Rex:
        def __init__(self, _): pass
        def reserve(self, kind, args, label): return "rex:k1", "rex:k1"
        def send(self, key, text):
            (m.dir / "answer.txt").write_text("answer\n")
            (m.gd / "gata" / "a.1.p1").write_text("GATA\n")
            return "trimis"
        def status(self, key): return "done"
        def read(self, key): return ""
        def close(self, key): pass
        def finish(self): pass

    monkeypatch.setattr(transport_rex, "TransportRex", Rex)
    m.scrie([dict(id="a", tip="mecanic", brief="Answer a", iesiri=["answer.txt"],
                  verificare="grep -qx answer answer.txt", critic=0, max_iter=1, escaladare=False)],
            profil="superboris-claude-rex")
    graf.Rulare(m.gfile, descopera=False, reia=False).salveaza()
    st = m.stare()
    st["oprit"] = {"semnal": "SIGTERM", "t": "2026-12-05T12:00:00"}
    (m.gd / "stare.json").write_text(__import__("json").dumps(st), encoding="utf-8")
    assert m.cli("resume", m.gfile) == 0
    assert "oprit" not in m.stare()


def test_garda_ignora_rularea_oprita_de_semnal(tmp_path):
    import json
    (tmp_path / "_graf").mkdir()
    st = {"noduri": {"plan": {"status": "ruleaza"}}}
    (tmp_path / "_graf" / "stare.json").write_text(json.dumps(st))
    assert garda.activa(tmp_path) == "plan"                             # controlul: fără marcaj, nodul e activ
    st["oprit"] = {"semnal": "SIGTERM", "t": "2026-12-05T12:00:00"}
    (tmp_path / "_graf" / "stare.json").write_text(json.dumps(st))
    assert garda.activa(tmp_path) is None


def test_herdr_la_semnal_inchide_doar_taburile_ramase(m, monkeypatch):
    inchise = []
    monkeypatch.setattr(graf, "herdr", lambda *a, **k: inchise.append(a[2]) if a[:2] == ("tab", "close") else None)
    m.scrie([dict(id="a", tip="mecanic", brief="x", iesiri=["x.txt"], verificare="true", critic=0)])
    R = graf.Rulare(m.gfile, descopera=False, reia=False)
    assert R.transport != "rex"
    R.deschise.update({"claude · a": "t1", "claude-opus · b": "t2", "claude-sonnet · c": "t3"})
    R.inchide_transport("t2")                       # închis normal: un id herdr refolosit nu se mai atinge la semnal
    R.echipa.update({"claude-haiku": {"pane": "p4", "tab": "t4", "ocupat": "a"},
                     "claude-sonnet": {"pane": "p5", "tab": "t5", "ocupat": None}})
    assert inchise == ["t2"] and set(R.deschise.values()) == {"t1", "t3"}
    assert R.inchide_la_semnal() == 3
    assert sorted(inchise[1:]) == ["t1", "t3", "t4"]  # nodurile + echipa ocupată; echipa liberă rămâne pentru reluare
    assert list(R.echipa) == ["claude-sonnet"]


def test_auditul_avertizeaza_agentii_neinchisi_la_semnal(m):
    import audit
    m.scrie([dict(id="a", tip="mecanic", brief="x", iesiri=["x.txt"], verificare="true", critic=0)])
    R = graf.Rulare(m.gfile, descopera=False, reia=False)
    R.log("_graf", "pornire", audit=1)
    R.log("_graf", "oprit_semnal", semnal="SIGTERM", agenti_inchisi=0, neinchise=2)
    assert any("2 agenți n-au putut fi închiși" in a for a in audit.construieste(R)["avertismente"])


def test_transportul_rex_e_unul_singur_la_noduri_paralele(m, monkeypatch):
    # 05.12.2026 18:15: text_f1 și text_f2 au pornit în aceeași secundă, fiecare și-a creat un TransportRex, al doilea
    # l-a suprascris pe primul, iar tura rezervată în cel pierdut a dat KeyError la `send`
    import time as _t
    create = []

    class Rex:
        def __init__(self, _):
            create.append(self)
            _t.sleep(0.05)  # constructorul real face un TemporaryDirectory: fereastra în care al doilea fir intră
    monkeypatch.setattr(transport_rex, "TransportRex", Rex)
    m.scrie([dict(id="a", tip="mecanic", brief="x", iesiri=["x.txt"], verificare="true", critic=0)],
            profil="superboris-claude-rex")
    R = graf.Rulare(m.gfile, descopera=False, reia=False)
    vazute = []
    fire = [threading.Thread(target=lambda: vazute.append(R.rex)) for _ in range(4)]
    for f in fire:
        f.start()
    for f in fire:
        f.join()
    assert len(create) == 1 and all(v is create[0] for v in vazute)


def test_rex_nu_trimite_clear_intre_sarcini(m, monkeypatch):
    # 05.12.2026 23:48: la reîncercarea lui `integrare`, `/clear` a plecat ca tură Rex (un `claude --print` nou), iar
    # brief-ul trimis imediat după a dat `RuntimeError('tura Rex încă lucrează')`. Pe Rex fiecare tură pornește un
    # proces nou: golirea înseamnă un bloc nou, deci tabul se închide și sarcina următoare primește altul.
    monkeypatch.setattr(graf, "herdr", lambda *a, **k: pytest.fail("Rex graph accessed Herdr"))
    m.scrie([dict(id="a", tip="mecanic", brief="x", iesiri=["x.txt"], verificare="true", critic=0)],
            profil="superboris-claude-rex")
    R = graf.Rulare(m.gfile, descopera=False, reia=False)
    assert R.transport == "rex"
    monkeypatch.setattr(R, "trimite", lambda *a, **k: pytest.fail("/clear trimis ca tură Rex"))
    assert R.goleste_context("claude", "rex:k1", "a") is False
