"""Observarea live (`rulare.observare: mqtt`): fiecare rând din `evenimente.jsonl` pleacă și pe MQTT, după ce e scris
pe disc (outbox), plus starea nodurilor (retained) și prezența runner-ului (Last Will). Brokerul doar transportă: oprit,
căzut la mijloc sau lipsă, rularea, jurnalul și stare.json rămân identice."""
import json
import socket
import threading
import time

import pytest

import canal
import competente
import graf


class ClientFals:
    """Ca paho: `publish` ține minte (topic, payload, retain); `will_set` și `connect` se notează."""
    toate = []

    def __init__(self, *a, **k):
        self.publicate, self.will = [], None
        ClientFals.toate.append(self)

    def max_queued_messages_set(self, n):
        self.coada = n

    def will_set(self, topic, payload, qos=0, retain=False):
        self.will = (topic, json.loads(payload), retain)

    on_connect = None

    def connect(self, host, port, keepalive=60):
        raise AssertionError("Oglinda folosește connect_async (reîncearcă singur), nu connect")

    def connect_async(self, host, port, keepalive=60):
        self.asincron = True

    def reconnect_delay_set(self, a, b):
        pass

    def is_connected(self):
        return True

    def loop_start(self):
        if self.on_connect:  # brokerul răspunde: paho cheamă on_connect din firul lui
            self.on_connect(self, None, None, None, None)

    def loop_stop(self):
        pass

    def disconnect(self):
        pass

    def publish(self, topic, payload, qos=0, retain=False):
        self.publicate.append((topic, json.loads(payload), retain))

        class Info:
            def wait_for_publish(self, t=None):
                pass
        return Info()


@pytest.fixture
def paho_fals(monkeypatch):
    """Un modul `paho.mqtt.client` fals în sys.modules: testele merg și fără paho instalat (`livrare.py`)."""
    import sys
    import types
    ClientFals.toate = []
    pachete = {n: types.ModuleType(n) for n in ("paho", "paho.mqtt", "paho.mqtt.client")}
    pachete["paho.mqtt.client"].Client = ClientFals
    pachete["paho.mqtt.client"].CallbackAPIVersion = types.SimpleNamespace(VERSION2=2)
    pachete["paho"].mqtt, pachete["paho.mqtt"].client = pachete["paho.mqtt"], pachete["paho.mqtt.client"]
    for n, mod in pachete.items():
        monkeypatch.setitem(sys.modules, n, mod)
    monkeypatch.delenv("SUPERBORIS_MQTT", raising=False)
    return ClientFals


NODURI = [{"id": "a", "tip": "mecanic", "brief": "x", "iesiri": ["a.txt"]},
          {"id": "b", "tip": "mecanic", "brief": "y", "iesiri": ["b.txt"], "depinde_de": ["a"]}]


def _jurnal(m):
    return graf.randuri_jurnal(m.gd / "log" / "evenimente.jsonl")


def test_oprita_implicit_nu_atinge_paho(m, paho_fals, monkeypatch):
    monkeypatch.delenv("SUPERBORIS_OBSERVARE", raising=False)
    m.scrie(NODURI)
    assert m.run() == 0
    assert m.R.oglinda is None and paho_fals.toate == []


def test_fiecare_rand_din_jurnal_pleaca_in_ordine_cu_seq(m, paho_fals):
    m.scrie(NODURI, observare="mqtt")
    assert m.run() == 0
    c, = paho_fals.toate
    baza = canal.baza_run(m.gd)
    ev = [(t, p) for t, p, r in c.publicate if t.startswith(f"{baza}/ev/")]
    linii = _jurnal(m)
    assert [p["rand"] for _, p in ev] == linii  # exact rândurile de pe disc, în ordinea lor
    assert [p["seq"] for _, p in ev] == list(range(1, len(linii) + 1))
    for t, p in ev:
        r = json.loads(p["rand"])
        assert t == f"{baza}/ev/{canal._segment(r['nod'])}/{canal._segment(r['ev'])}"
    assert all(not r for t, p, r in c.publicate if "/ev/" in t)  # evenimentele nu sunt retained


def test_starea_nodurilor_si_prezenta_runnerului_sunt_retained(m, paho_fals):
    m.scrie(NODURI, observare="mqtt")
    assert m.run() == 0
    c, = paho_fals.toate
    baza = canal.baza_run(m.gd)
    stari = [(t, p["status"]) for t, p, r in c.publicate if "/nod/" in t and r]
    assert (f"{baza}/nod/a/stare", "aprobat") in stari and (f"{baza}/nod/b/stare", "aprobat") in stari
    assert c.will[0] == f"{baza}/runner" and c.will[1]["stare"] == "offline" and c.will[2] is True
    runner = [p["stare"] for t, p, r in c.publicate if t == f"{baza}/runner" and r]
    assert runner[0] == "online" and runner[-1] == "offline"  # oprirea curată îl trimite fără Last Will


def test_fara_broker_rularea_e_identica(m, monkeypatch, tmp_path):
    """Broker oprit: aceeași rulare, cu și fără observare, lasă aceleași evenimente și aceleași stări."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    monkeypatch.setenv("SUPERBORIS_MQTT", f"127.0.0.1:{port}")
    m.scrie(NODURI)
    assert m.run() == 0
    fara = [(json.loads(l)["nod"], json.loads(l)["ev"]) for l in _jurnal(m)]
    st_fara = {i: s["status"] for i, s in m.stare()["noduri"].items()}
    for d in ("log", "gata", "briefs", "raspunsuri"):
        for f in (m.gd / d).glob("*"):
            if f.is_file():
                f.unlink()
    (m.gd / "stare.json").unlink()
    m.scrie(NODURI, observare="mqtt")
    assert m.run() == 0
    assert m.R.oglinda is not None and m.R.oglinda.c is None  # închisă la final, fără excepție
    cu = [(json.loads(l)["nod"], json.loads(l)["ev"]) for l in _jurnal(m)]
    assert cu == fara and {i: s["status"] for i, s in m.stare()["noduri"].items()} == st_fara
    assert m.cli("lant", m.gfile) == 0


def test_publicarea_care_crapa_nu_opreste_rularea(m, paho_fals, monkeypatch):
    def crapa(self, *a, **k):
        raise OSError("broker căzut la mijloc")
    monkeypatch.setattr(ClientFals, "publish", crapa)
    m.scrie(NODURI, observare="mqtt")
    assert m.run() == 0 and all(s["status"] == "aprobat" for s in m.stare()["noduri"].values())


def test_observare_din_mediu_si_valoare_invalida(m, monkeypatch):
    m.scrie(NODURI)
    monkeypatch.setenv("SUPERBORIS_OBSERVARE", "mqtt")
    assert graf.Rulare(m.gfile).observare == "mqtt"
    monkeypatch.delenv("SUPERBORIS_OBSERVARE")
    m.scrie(NODURI, observare="porumbel")
    with pytest.raises(ValueError, match="rulare.observare"):
        graf.Rulare(m.gfile)


def test_urmareste_pornit_inaintea_rularii_alege_topicul_rularii(tmp_path):
    """Folderul `_graf` nu există încă: topicul trebuie să fie al lui, nu al părintelui (proba din 03.12.2026)."""
    gd = tmp_path / "proba" / "_graf"
    assert canal._gd(gd) == gd.resolve() and canal._gd(gd / "graf.yaml") == gd.resolve()
    gd.mkdir(parents=True)
    assert canal.baza_run(canal._gd(gd)) == canal.baza_run(gd)


def test_fluxul_ignora_duplicatele_qos1_si_prinde_golurile_si_rupturile():
    h = graf.hash_rand
    r1 = json.dumps({"ev": "a", "prev": graf.ZERO})
    r2 = json.dumps({"ev": "b", "prev": h(r1)})
    r3 = json.dumps({"ev": "c", "prev": h(r2)})
    st = {"seq": None, "h": None}
    assert [canal.pas_flux(st, n, r, h, graf.ZERO) for n, r in ((1, r1), (1, r1), (2, r2), (2, r2))] == \
        ["ok", "dup", "ok", "dup"]
    st2 = {"seq": None, "h": None}
    assert [canal.pas_flux(st2, n, r, h, graf.ZERO) for n, r in ((1, r1), (3, r3))] == ["ok", "gol"]
    st3 = {"seq": None, "h": None}
    assert [canal.pas_flux(st3, n, r, h, graf.ZERO) for n, r in ((1, r1), (2, json.dumps({"prev": "x"})))] == \
        ["ok", "rupt"]


def test_segmentele_de_topic_nu_schimba_ierarhia():
    assert canal._segment("a/b+c#d e") == "a_b_c_d_e" and canal._segment("") == "_"


def test_memorie_folosita_are_scorurile_si_ce_a_intrat_in_brief(tmp_path, monkeypatch):
    monkeypatch.delenv("SUPERBORIS_MEMORIE", raising=False)
    eps = [(0.5 - i * 0.05, tmp_path / f"r{i}" / "_graf", {}) for i in range(4)]
    neg = [(0.31234, {"provenienta": {"dir": "/p"}})]
    pot = [(0.2, "delta-celula", {})]
    f = competente.memorie_folosita(eps, neg, pot)
    assert f["metoda"] == "jaccard" and f["prag"] == competente.PRAG_ASEMANARE
    assert [e["in_brief"] for e in f["episoade"]] == [True, True, True, False]  # primele 3 ajung în text
    assert f["negative"] == [{"sursa": "/p", "scor": 0.312, "in_brief": True}]
    assert f["skilluri"] == [{"sursa": "delta-celula", "scor": 0.2, "in_brief": True}]


def test_memorie_folosita_intra_in_jurnal_o_singura_data(m):
    m.scrie(NODURI)
    fapte = {"metoda": "jaccard", "prag": 0.15, "episoade": [{"sursa": "~/x", "scor": 0.4, "in_brief": True}],
             "negative": [], "skilluri": []}
    (m.gd / "memorie_folosita.json").write_text(json.dumps(fapte), encoding="utf-8")
    assert m.run() == 0
    e, = m.ev("memorie_folosita")
    assert e["episoade"] == fapte["episoade"] and e["metoda"] == "jaccard"
    assert m.run("resume") == 0
    assert len(m.ev("memorie_folosita")) == 1  # același fișier: nu se repetă la resume


def _broker_local():
    try:
        import paho.mqtt.client  # noqa: F401
        socket.create_connection(("localhost", 1883), timeout=1).close()
        return True
    except (ImportError, OSError):
        return False


@pytest.mark.skipif(not _broker_local(), reason="necesită paho-mqtt și un broker MQTT pe localhost:1883")
def test_mqtt_real_fluxul_reface_jurnalul(m, monkeypatch):
    """Cu Mosquitto: un abonat primește atâtea evenimente câte rânduri are jurnalul, iar lanțul se verifică din flux."""
    monkeypatch.delenv("SUPERBORIS_MQTT", raising=False)
    m.scrie(NODURI, observare="mqtt")
    linii_vazute = []
    rez = {}
    t = threading.Thread(target=lambda: rez.update(canal.urmareste(m.gd, graf.hash_rand, graf.ZERO, durata=6,
                                                                   iesire=linii_vazute.append)))
    t.start()
    time.sleep(1.0)  # abonarea înainte de primul rând
    assert m.run() == 0
    t.join(15)
    assert rez == {"vazute": len(_jurnal(m)), "goluri": 0, "lant_rupt": 0}


def test_brokerul_aparut_dupa_pornire_primeste_tot_in_ordine(paho_fals, monkeypatch, tmp_path):
    """Revizia #115: brokerul lipsea la primul rând, iar rularea nu mai era observată deloc."""
    monkeypatch.setattr(paho_fals, "loop_start", lambda self: None)  # conexiunea vine mai târziu
    o = canal.Oglinda(tmp_path, {"rulare": "r"})
    for k in (1, 2, 3):
        o.eveniment(k, "a", "tura", json.dumps({"k": k}))
    c, = paho_fals.toate
    assert c.publicate == [] and getattr(c, "asincron", False)
    o._la_conectare(c)  # brokerul pornește
    o.eveniment(4, "a", "aprobat", json.dumps({"k": 4}))
    ev = [p["seq"] for t, p, r in c.publicate if "/ev/" in t]
    assert ev == [1, 2, 3, 4] and c.publicate[0][1]["stare"] == "online"
    o._la_deconectare()
    o.eveniment(5, "a", "x", "{}")
    assert [p["seq"] for t, p, r in c.publicate if "/ev/" in t] == [1, 2, 3, 4]  # 5 așteaptă reconectarea
    o._la_conectare(c)
    assert [p["seq"] for t, p, r in c.publicate if "/ev/" in t][-1] == 5


# ---------- pasul 4 al transportului orch: starea live a agentului pe `agent/<nid>` ----------

CL = {"kind": "claude", "plata": "test", "familie": "zeta", "args": []}
A1 = [{"id": "a", "tip": "cod", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt", "critic": 0}]


def _lucreaza_cl(m, secunde):
    sosit = {}
    m.fals.retine = lambda ctx: ctx.agent == "cl" and m.ceas.time() - sosit.setdefault(ctx.brief_path, m.ceas.time()) < secunde


def test_starea_agentului_pe_orch_e_retained_pe_agent_nid_si_se_incheie_cu_terminat(m, paho_fals):
    m.agenti(agenti={"cl": CL}, rutare={"cod": ["cl"]})
    m.scrie(A1, observare="mqtt", transport="orch")
    _lucreaza_cl(m, 60)
    assert m.run() == 0
    c, = paho_fals.toate
    baza = canal.baza_run(m.gd)
    ag = [(p, r) for t, p, r in c.publicate if t == f"{baza}/agent/a"]
    assert ag and all(r for _, r in ag)                                   # retained: un abonat nou vede starea
    assert "working" in [p["stare"] for p, _ in ag]
    assert ag[-1][0]["stare"] == "terminat" and ag[-1][0]["rezultat"] == "gata" and ag[-1][0]["agent"] == "cl"


def test_starea_agentului_nu_strica_seq_ul_evenimentelor(m, paho_fals):
    m.agenti(agenti={"cl": CL}, rutare={"cod": ["cl"]})
    m.scrie(A1, observare="mqtt", transport="orch")
    _lucreaza_cl(m, 60)
    assert m.run() == 0
    c, = paho_fals.toate
    baza = canal.baza_run(m.gd)
    ev = [p for t, p, r in c.publicate if t.startswith(f"{baza}/ev/")]
    assert [p["seq"] for p in ev] == list(range(1, len(_jurnal(m)) + 1))  # niciun gol pentru `urmareste`


def test_pe_cli_sau_fara_observare_nu_se_publica_starea_agentului(m, paho_fals, monkeypatch):
    monkeypatch.delenv("SUPERBORIS_TRANSPORT", raising=False)
    m.agenti(agenti={"cl": CL}, rutare={"cod": ["cl"]})
    m.scrie(A1, observare="mqtt")                                         # transport herdr: fără evenimente herdr
    _lucreaza_cl(m, 30)
    assert m.run() == 0
    c, = paho_fals.toate
    assert not [t for t, p, r in c.publicate if "/agent/" in t]
