"""Canalul agent ↔ agent prin MQTT (`rulare.canal: mqtt`): doi builderi care rulează deodată își trimit informații
fără să aștepte ca celălalt să termine. `_graf/mesaje.jsonl` e cutia poștală și jurnalul; MQTT aduce mesajul live
(`mesaj inbox --asteapta`). Fără broker, inbox-ul citește fișierul la o secundă: rularea nu depinde de Mosquitto."""
import json
import os
import socket
import threading
import time

from pathlib import Path

import pytest

import canal
import graf


def _port_inchis():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]  # nimic nu ascultă după închidere


@pytest.fixture
def fara_broker(monkeypatch):
    monkeypatch.setenv("SUPERBORIS_MQTT", f"127.0.0.1:{_port_inchis()}")


def test_trimite_si_inbox_prin_fisier(tmp_path, fara_broker, capsys):
    gd = tmp_path / "_graf"
    gd.mkdir()
    r = canal.trimite(gd, "server", "client", "TOKEN=abc123")
    assert r["fisier"] and r["mqtt"] is False  # brokerul lipsește: mesajul e totuși în cutia poștală
    linie = json.loads((gd / "mesaje.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert (linie["de"], linie["catre"], linie["text"]) == ("server", "client", "TOKEN=abc123")
    assert [x["text"] for x in canal.inbox(gd, "client")] == ["TOKEN=abc123"]
    assert canal.inbox(gd, "server") == []  # fiecare nod își vede doar mesajele lui


def test_inbox_asteapta_mesaj_trimis_dupa(tmp_path, fara_broker):
    gd = tmp_path / "_graf"
    gd.mkdir()
    threading.Timer(1.5, lambda: canal.trimite(gd, "client", "server", "ACK abc123")).start()
    t0 = time.time()
    got = canal.inbox(gd, "server", asteapta=15)
    assert [x["text"] for x in got] == ["ACK abc123"] and time.time() - t0 < 10


def test_cli_coduri_de_iesire(m, fara_broker, capsys):
    m.scrie([{"id": "a", "tip": "mecanic", "sarcina": "x"}])
    assert m.cli("mesaj", "trimite", m.gfile, "a", "b", "salut") == 0
    assert m.cli("mesaj", "inbox", m.gfile, "b") == 0
    assert "[de la a] salut" in capsys.readouterr().out
    assert m.cli("mesaj", "inbox", m.gfile, "nimeni") == 3  # niciun mesaj
    assert m.cli("mesaj", "trimite", m.gfile, "a", "b", "") == 2  # text gol: argumente greșite


def _rulare(m, **rulare):
    m.scrie([{"id": "server", "tip": "mecanic", "sarcina": "s", "iesiri": ["s.txt"]},
             {"id": "client", "tip": "mecanic", "sarcina": "c", "iesiri": ["c.txt"]},
             {"id": "final", "tip": "mecanic", "sarcina": "f", "iesiri": ["f.txt"], "depinde_de": ["server", "client"]}],
            **rulare)
    return graf.Rulare(m.gfile)


def test_briefurile_numesc_vecinii_paraleli_si_comenzile(m):
    R = _rulare(m, canal="mqtt")
    t = R.scrie_brief("server", 1, 1, "").read_text(encoding="utf-8")
    assert "## Canal cu nodurile paralele (MQTT)" in t
    assert "`client`" in t and "`final`" not in t.split("## Canal")[1].split("##")[0]  # final depinde de server
    assert "mesaj trimite" in t and "mesaj inbox" in t and "{{" not in t
    t_final = R.scrie_brief("final", 1, 1, "").read_text(encoding="utf-8")
    assert "## Canal cu nodurile paralele" not in t_final  # niciun nod nu rulează deodată cu el


def test_fara_canal_briefurile_raman_ca_inainte(m, monkeypatch):
    monkeypatch.delenv("SUPERBORIS_CANAL", raising=False)
    R = _rulare(m)
    t = R.scrie_brief("server", 1, 1, "").read_text(encoding="utf-8")
    assert "Canal" not in t and "{{CANAL}}" not in t


def test_canal_din_mediu_si_valoare_invalida(m, monkeypatch):
    monkeypatch.setenv("SUPERBORIS_CANAL", "mqtt")
    assert _rulare(m).canal == "mqtt"
    monkeypatch.delenv("SUPERBORIS_CANAL")
    with pytest.raises(ValueError, match="rulare.canal"):
        _rulare(m, canal="porumbel")


def _broker_local():
    try:
        import paho.mqtt.client  # noqa: F401
    except ImportError:
        return False
    try:
        socket.create_connection(("localhost", 1883), timeout=1).close()
        return True
    except OSError:
        return False


@pytest.mark.skipif(not _broker_local(), reason="necesită paho-mqtt și un broker MQTT pe localhost:1883")
def test_mqtt_real_livreaza_live(tmp_path, monkeypatch):
    """Cu broker (Mosquitto pe localhost): mesajul ajunge pe topic, iar inbox-ul care așteaptă îl primește live."""
    import paho.mqtt.client as mqtt

    monkeypatch.delenv("SUPERBORIS_MQTT", raising=False)
    gd = tmp_path / "_graf"
    gd.mkdir()
    vazute, gata = [], threading.Event()
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    c.on_message = lambda cl, u, msg: (vazute.append(json.loads(msg.payload)), gata.set())
    c.connect("localhost", 1883)
    c.subscribe(canal.topic(gd, "client"), qos=1)
    c.loop_start()
    time.sleep(0.5)
    threading.Timer(1.0, lambda: canal.trimite(gd, "server", "client", "TOKEN=live")).start()
    got = canal.inbox(gd, "client", asteapta=10)
    assert gata.wait(5) and vazute[0]["text"] == "TOKEN=live"
    assert [x["text"] for x in got] == ["TOKEN=live"]
    c.loop_stop()
    c.disconnect()


def test_scrieri_concurente_nu_pierd_mesaje(tmp_path, fara_broker):
    """Revizia PR #112: pe Windows, append-ul nu e atomic între procese (1150/1200 fără lacăt)."""
    import subprocess
    import sys
    gd = tmp_path / "_graf"
    gd.mkdir()
    cod = ("import sys; sys.path.insert(0, sys.argv[1]); import canal\n"
           "for i in range(150): canal.trimite(sys.argv[2], sys.argv[3], 'final', f'{sys.argv[3]}-{i}')")
    scripts = str(Path(canal.__file__).parent)
    env = {**os.environ, "SUPERBORIS_MQTT": "off"}  # se măsoară lacătul, nu conexiunile refuzate (~2 s pe Windows)
    ps = [subprocess.Popen([sys.executable, "-c", cod, scripts, str(gd), f"p{k}"], env=env) for k in range(4)]
    for p in ps:
        assert p.wait(120) == 0
    assert len(canal.citeste(gd, "final")) == 600


def test_inbox_intoarce_doar_mesajele_noi_si_asteapta_dupa_ele(tmp_path, fara_broker):
    """Revizia PR #112: fără cursor, `--asteapta` întorcea pe loc același mesaj vechi (buclă de tokeni)."""
    gd = tmp_path / "_graf"
    gd.mkdir()
    canal.trimite(gd, "a", "b", "primul")
    assert [m["text"] for m in canal.inbox(gd, "b")] == ["primul"]
    t0 = time.time()
    assert canal.inbox(gd, "b", asteapta=2) == []  # nimic nou: așteaptă, nu dă iar „primul”
    assert time.time() - t0 >= 1.5
    threading.Timer(1.0, lambda: canal.trimite(gd, "a", "b", "al doilea")).start()
    assert [m["text"] for m in canal.inbox(gd, "b", asteapta=10)] == ["al doilea"]
    assert [m["text"] for m in canal.inbox(gd, "b", toate=True)] == ["primul", "al doilea"]


def test_nume_de_nod_invalid_refuzat(m, fara_broker):
    m.scrie([{"id": "a", "tip": "mecanic", "sarcina": "x"}])
    assert m.cli("mesaj", "trimite", m.gfile, "a", "b/#", "x") == 2
    assert m.cli("mesaj", "inbox", m.gfile, "+") == 2
    assert not (m.gd / "mesaje.jsonl").exists()


def test_brief_fara_canal_pastreaza_randul_gol(m, monkeypatch):
    monkeypatch.delenv("SUPERBORIS_CANAL", raising=False)
    t = _rulare(m).scrie_brief("server", 1, 1, "").read_text(encoding="utf-8")
    assert "\n\n## Ieșiri așteptate" in t


def test_stare_json_fara_crlf(m):
    """Windows: `stare.json` scris în mod text avea \r\n, iar hash-ul era pe \n (rularea se oprea)."""
    _rulare(m).salveaza()
    assert b"\r\n" not in (m.gd / "stare.json").read_bytes()
