"""Canalul agent ↔ agent prin MQTT (opțional: `rulare.canal: mqtt` sau `SUPERBORIS_CANAL=mqtt`).

Doi builderi care rulează deodată își pot trimite informații (un contract, un nume, o valoare comună) fără să aștepte
ca celălalt să termine. Fără canal, un nod află ceva de la altul doar din ieșirile lui, după aprobare.

- `_graf/mesaje.jsonl` e cutia poștală și jurnalul: fiecare mesaj e un rând `{t, id, de, catre, text}`. Un mesaj
  trimis înainte ca destinatarul să asculte nu se pierde, iar auditul îl găsește lângă celelalte fișiere ale rulării.
- MQTT (`superboris/v1/msg/<rulare>/<catre>`, QoS 1) aduce mesajul live: `inbox --asteapta` se trezește la
  notificare, nu la un interval. Brokerul: `SUPERBORIS_MQTT=host:port`, implicit `localhost:1883` (Mosquitto).
- Fără broker sau fără `paho-mqtt`, `inbox --asteapta` citește fișierul la o secundă: rularea nu depinde de broker.

Agenții nu scriu `_graf/log/evenimente.jsonl` (e al runner-ului, cu lanț de hash-uri); cutia poștală e separată.
"""
import hashlib
import json
import os
import sys
import threading
import time
import uuid
from pathlib import Path

FISIER = "mesaje.jsonl"
VALORI = ("mqtt", "niciunul")


def broker():
    h, _, p = os.environ.get("SUPERBORIS_MQTT", "localhost:1883").rpartition(":")
    return (h or "localhost"), int(p or 1883)


def id_rulare(gd):
    """Același id pentru aceeași rulare, din calea folderului `_graf` (fără majuscule/minuscule pe Windows)."""
    return hashlib.sha1(str(Path(gd).resolve()).casefold().encode()).hexdigest()[:10]


def topic(gd, catre):
    return f"superboris/v1/msg/{id_rulare(gd)}/{catre}"


def _client(nume):
    """Un client MQTT conectat sau None (fără paho, fără broker): canalul trece pe fișier."""
    try:
        import paho.mqtt.client as mqtt
    except ImportError:
        return None
    host, port = broker()
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"superboris-{nume}-{uuid.uuid4().hex[:6]}")
    try:
        c.connect(host, port, keepalive=30)
    except OSError:
        return None
    return c


def _cutie(gd):
    return Path(gd) / FISIER


def trimite(gd, de, catre, text):
    """Scrie mesajul în cutia poștală, apoi îl publică pe MQTT. Întoarce {id, fisier, mqtt}."""
    m = {"t": time.strftime("%Y-%m-%dT%H:%M:%S"), "id": uuid.uuid4().hex, "de": de, "catre": catre, "text": text}
    linie = json.dumps(m, ensure_ascii=False) + "\n"
    with open(_cutie(gd), "a", encoding="utf-8") as f:  # un rând scurt, o singură scriere în mod append
        f.write(linie)
    publicat = False
    c = _client(f"trimite-{de}")
    if c:
        try:
            c.loop_start()
            info = c.publish(topic(gd, catre), json.dumps(m, ensure_ascii=False), qos=1)
            info.wait_for_publish(5)
            publicat = info.is_published()
        finally:
            c.loop_stop()
            c.disconnect()
    return {"id": m["id"], "fisier": True, "mqtt": publicat}


def citeste(gd, catre):
    f = _cutie(gd)
    if not f.exists():
        return []
    out = []
    for linie in f.read_text(encoding="utf-8").splitlines():
        try:
            m = json.loads(linie)
        except ValueError:
            continue  # un rând pe jumătate scris (alt proces chiar acum) se citește la trecerea următoare
        if m.get("catre") == catre:
            out.append(m)
    return out


def inbox(gd, nod, asteapta=0):
    """Mesajele pentru `nod`. Dacă nu e niciunul și `asteapta` > 0, așteaptă până la atâtea secunde unul nou:
    trezit de MQTT când există broker, altfel la fiecare secundă. Fișierul rămâne sursa de adevăr."""
    msgs = citeste(gd, nod)
    if msgs or asteapta <= 0:
        return msgs
    semnal = threading.Event()
    c = _client(f"inbox-{nod}")
    if c:
        c.on_message = lambda *a: semnal.set()
        c.on_connect = lambda cl, u, fl, rc, pr: cl.subscribe(topic(gd, nod), qos=1)
        c.loop_start()
    try:
        final = time.time() + asteapta
        while time.time() < final:
            msgs = citeste(gd, nod)  # și după abonare: un mesaj sosit chiar înainte nu se pierde
            if msgs:
                return msgs
            semnal.wait(min(1.0, max(0.0, final - time.time())))
            semnal.clear()
        return citeste(gd, nod)
    finally:
        if c:
            c.loop_stop()
            c.disconnect()


def _gd(arg):
    """`_graf` dintr-un graf.yaml sau direct dintr-un folder `_graf`."""
    p = Path(arg).expanduser().resolve()
    return p if p.is_dir() else p.parent


def cli(a):
    """`mesaj trimite <graf.yaml|_graf> <de> <catre> "<text>"` (0) ·
    `mesaj inbox <graf.yaml|_graf> <nod> [--asteapta N]` (0 cu mesaje, 3 fără)."""
    if len(a) >= 5 and a[0] == "trimite":
        text = " ".join(a[4:]).strip()
        if not text:
            print("mesaj trimite: textul e gol", file=sys.stderr)
            return 2
        r = trimite(_gd(a[1]), a[2], a[3], text)
        print(f"mesaj trimis către {a[3]}" + ("" if r["mqtt"] else " (fără broker MQTT: doar în cutia poștală)"))
        return 0
    if len(a) >= 3 and a[0] == "inbox":
        asteapta = 0.0
        if "--asteapta" in a:
            i = a.index("--asteapta")
            try:
                asteapta = float(a[i + 1])
            except (IndexError, ValueError):
                print("mesaj inbox: --asteapta cere un număr de secunde", file=sys.stderr)
                return 2
        msgs = inbox(_gd(a[1]), a[2], asteapta)
        if not msgs:
            print("niciun mesaj" + (f" în {asteapta:g}s" if asteapta else ""))
            return 3
        for m in msgs:
            print(f"[de la {m['de']}] {m['text']}")
        return 0
    print(cli.__doc__, file=sys.stderr)
    return 2
