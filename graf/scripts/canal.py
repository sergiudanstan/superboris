"""Canalul agent ↔ agent prin MQTT (opțional: `rulare.canal: mqtt` sau `SUPERBORIS_CANAL=mqtt`).

Doi builderi care rulează deodată își pot trimite informații (un contract, un nume, o valoare comună) fără să aștepte
ca celălalt să termine. Fără canal, un nod află ceva de la altul doar din ieșirile lui, după aprobare.

- `_graf/mesaje.jsonl` e cutia poștală și jurnalul: fiecare mesaj e un rând `{t, id, de, catre, text}`, scris sub un
  lacăt de fișier (pe Windows, append-ul nu e atomic între procese: fără lacăt, 1150 din 1200 de rânduri au rămas,
  revizia PR #112). Un mesaj trimis înainte ca destinatarul să asculte nu se pierde.
- `inbox` întoarce doar mesajele noi pentru nod (cursor în `_graf/mesaje.citite/<nod>`); `--toate` le arată pe toate.
  Fără cursor, `--asteapta` întorcea pe loc același mesaj vechi și agentul putea intra într-o buclă.
- MQTT (`superboris/v1/msg/<rulare>/<catre>`, QoS 1) aduce mesajul live: `inbox --asteapta` se trezește la
  notificare, nu la un interval. Brokerul: `SUPERBORIS_MQTT=host:port`, implicit `localhost:1883` (Mosquitto). Pe
  broker circulă doar notificarea cu textul (fără TLS): un broker în afara mașinii vede mesajele.
- Fără broker sau fără `paho-mqtt`, `inbox --asteapta` citește fișierul la o secundă: rularea nu depinde de broker.

Agenții nu scriu `_graf/log/evenimente.jsonl` (e al runner-ului, cu lanț de hash-uri); cutia poștală e separată.
"""
import contextlib
import hashlib
import json
import os
import re
import sys
import threading
import time
import uuid
from pathlib import Path

FISIER = "mesaje.jsonl"
NUME = re.compile(r"[A-Za-z0-9_.~-]{1,64}")  # fără `/`, `+`, `#`: ar schimba topicul MQTT


class NumeInvalid(ValueError):
    pass


def valideaza(nod):
    if not isinstance(nod, str) or not NUME.fullmatch(nod):
        raise NumeInvalid(f"nume de nod invalid pentru canal: {nod!r}")
    return nod


def broker():
    h, _, p = os.environ.get("SUPERBORIS_MQTT", "localhost:1883").rpartition(":")
    return (h or "localhost"), int(p or 1883)


def id_rulare(gd):
    """Același id pentru aceeași rulare, din calea folderului `_graf` (fără majuscule/minuscule pe Windows)."""
    return hashlib.sha1(str(Path(gd).resolve()).casefold().encode()).hexdigest()[:10]


def topic(gd, catre):
    return f"superboris/v1/msg/{id_rulare(gd)}/{catre}"


def _client(nume):
    """Un client MQTT conectat sau None (fără paho, fără broker, paho prea vechi, `SUPERBORIS_MQTT=off`): canalul
    trece pe fișier. Pe Windows, o conexiune refuzată pe localhost costă ~2 s: `off` le evită când nu e broker."""
    if os.environ.get("SUPERBORIS_MQTT", "").lower() == "off":
        return None
    try:
        import paho.mqtt.client as mqtt
        c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"superboris-{nume}-{uuid.uuid4().hex[:6]}")
        host, port = broker()
        c.connect(host, port, keepalive=30)
        return c
    except Exception:  # ImportError, AttributeError (paho 1.x), OSError (broker oprit): canalul merge pe fișier
        return None


def _cutie(gd):
    return Path(gd) / FISIER


@contextlib.contextmanager
def _lacat(gd, timp=30):
    """Lacăt exclusiv pe `_graf/mesaje.jsonl.lock` (msvcrt pe Windows, fcntl în rest), între procese."""
    f = open(Path(gd) / (FISIER + ".lock"), "a+b")
    final = time.time() + timp
    try:
        while True:
            try:
                if sys.platform == "win32":
                    import msvcrt
                    f.seek(0)
                    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if time.time() > final:
                    raise TimeoutError("lacătul cutiei poștale e ocupat")
                time.sleep(0.005)
        yield
    finally:
        try:
            if sys.platform == "win32":
                import msvcrt
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        except OSError:
            pass
        f.close()


def trimite(gd, de, catre, text):
    """Scrie mesajul în cutia poștală (sub lacăt), apoi îl publică pe MQTT. Întoarce {id, fisier, mqtt}."""
    valideaza(de), valideaza(catre)
    m = {"t": time.strftime("%Y-%m-%dT%H:%M:%S"), "id": uuid.uuid4().hex, "de": de, "catre": catre, "text": text}
    with _lacat(gd), open(_cutie(gd), "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(m, ensure_ascii=False) + "\n")
    publicat = False
    c = _client(f"trimite-{de}")
    if c:
        try:
            c.loop_start()
            info = c.publish(topic(gd, catre), json.dumps(m, ensure_ascii=False), qos=1)
            info.wait_for_publish(5)
            publicat = info.is_published()
        except Exception:  # mesajul e deja în cutie: inbox-ul îl găsește și fără notificare
            publicat = False
        finally:
            c.loop_stop()
            c.disconnect()
    return {"id": m["id"], "fisier": True, "mqtt": publicat}


def citeste(gd, catre):
    """Toate mesajele pentru `catre`, în ordinea sosirii."""
    f = _cutie(gd)
    if not f.exists():
        return []
    out = []
    for linie in f.read_text(encoding="utf-8").splitlines():
        try:
            m = json.loads(linie)
        except ValueError:
            continue
        if m.get("catre") == catre:
            out.append(m)
    return out


def _cursor(gd, nod):
    return Path(gd) / "mesaje.citite" / nod


def _noi(gd, nod):
    toate = citeste(gd, nod)
    f = _cursor(gd, nod)
    try:
        vazute = int(f.read_text(encoding="utf-8").strip() or 0)
    except (OSError, ValueError):
        vazute = 0
    return toate, toate[vazute:]


def _avanseaza(gd, nod, n):
    f = _cursor(gd, nod)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(str(n), encoding="utf-8")


def inbox(gd, nod, asteapta=0, toate=False):
    """Mesajele noi pentru `nod` (de la ultimul inbox); cu `toate`, tot istoricul. Dacă nu e niciunul nou și
    `asteapta` > 0, așteaptă până la atâtea secunde: trezit de MQTT când există broker, altfel la o secundă."""
    valideaza(nod)
    if toate:  # tot istoricul e văzut: cursorul trece la capăt (altfel poarta contractului l-ar crede necitit)
        lista = citeste(gd, nod)
        _avanseaza(gd, nod, len(lista))
        return lista
    lista, noi = _noi(gd, nod)
    if noi or asteapta <= 0:
        _avanseaza(gd, nod, len(lista))
        return noi
    semnal = threading.Event()
    c = _client(f"inbox-{nod}")
    if c:
        c.on_message = lambda *a: semnal.set()
        c.on_connect = lambda cl, *a: cl.subscribe(topic(gd, nod), qos=1)
        c.loop_start()
    try:
        final = time.time() + asteapta
        while True:
            lista, noi = _noi(gd, nod)  # și după abonare: un mesaj sosit chiar înainte nu se pierde
            if noi or time.time() >= final:
                _avanseaza(gd, nod, len(lista))
                return noi
            semnal.wait(min(1.0, max(0.0, final - time.time())))
            semnal.clear()
    finally:
        if c:
            c.loop_stop()
            c.disconnect()


# ---------- observarea live (`rulare.observare: mqtt`): jurnalul rulării, oglindit pe broker ----------
# Pattern outbox: rândul intră întâi în `evenimente.jsonl` (adevărul, cu lanț de hash-uri), apoi pleacă pe MQTT.
# Brokerul doar transportă: oprit sau căzut la mijloc, rularea, jurnalul și stare.json rămân identice.

def baza_run(gd):
    return f"superboris/v1/run/{id_rulare(gd)}"


def _segment(x):
    """Un nume de nod sau de eveniment ca segment de topic: `/`, `+`, `#` și spațiile ar schimba topicul."""
    return re.sub(r"[/+#\s]", "_", str(x)) or "_"


class Oglinda:
    """Un client MQTT per rulare: `ev/<nod>/<ev>` (fiecare rând din jurnal, cu `seq`), `nod/<nid>/stare` (retained)
    și `runner` (retained, `offline` prin Last Will). Se conectează o singură dată, la primul rând; dacă brokerul
    lipsește, nu mai încearcă și nu aruncă niciodată: observarea nu poate opri o rulare."""

    COADA = 1000  # mesaje ținute cât brokerul e căzut; peste ele se pierd (jurnalul de pe disc le are pe toate)

    def __init__(self, gd, info=None):
        self.gd, self.info = gd, dict(info or {})
        self.c, self.incercat = None, False
        # până la prima conectare (și cât brokerul e căzut) rândurile stau aici, în ordine: paho nu publică fără
        # conexiune, iar primul rând al rulării se pierdea (revizia #115); `gata` îl pune doar on_connect, după golire
        self.lk, self.asteptare, self.gata, self.ultim = threading.Lock(), [], False, None

    def _conectat(self):
        if self.incercat:
            return self.c
        self.incercat = True
        if os.environ.get("SUPERBORIS_MQTT", "").lower() == "off":
            return None
        try:
            import paho.mqtt.client as mqtt
            c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                            client_id=f"superboris-runner-{id_rulare(self.gd)}-{uuid.uuid4().hex[:6]}")
            c.max_queued_messages_set(self.COADA)
            c.will_set(f"{baza_run(self.gd)}/runner", json.dumps({**self.info, "stare": "offline", "cauza": "will"}),
                       qos=1, retain=True)
            # `online` la fiecare conectare, și după un broker repornit; connect_async + loop_start: paho încearcă
            # singur și când brokerul lipsește la pornirea rulării (revizia #115), fără să țină runner-ul
            c.on_connect = self._la_conectare
            c.on_disconnect = self._la_deconectare
            c.reconnect_delay_set(1, 30)
            host, port = broker()
            c.connect_async(host, port, keepalive=30)
            c.loop_start()
            self.c = c
        except Exception:  # fără paho, paho 1.x, broker oprit: rularea merge fără observare
            self.c = None
        return self.c

    def _la_conectare(self, cl, *a):
        with self.lk:
            try:
                cl.publish(f"{baza_run(self.gd)}/runner", json.dumps(
                    {**self.info, "stare": "online", "t": time.strftime("%Y-%m-%dT%H:%M:%S")}), qos=1, retain=True)
                for t, p, r in self.asteptare:
                    self.ultim = cl.publish(t, p, qos=1, retain=r)
                self.asteptare.clear()
                self.gata = True
            except Exception:
                pass

    def _la_deconectare(self, *a):
        with self.lk:
            self.gata = False

    def _publica(self, sub, payload, retain=False):
        c = self._conectat()
        if c is None:
            return
        m = (f"{baza_run(self.gd)}/{sub}", json.dumps(payload, ensure_ascii=False), retain)
        with self.lk:
            try:
                if self.gata:
                    self.ultim = c.publish(m[0], m[1], qos=1, retain=m[2])
                elif len(self.asteptare) < self.COADA:
                    self.asteptare.append(m)
            except Exception:
                pass

    def eveniment(self, seq, nod, ev, rand):
        """`rand` e rândul exact de pe disc: un observator reverifică lanțul `prev` cu sha256 pe el."""
        self._publica(f"ev/{_segment(nod)}/{_segment(ev)}", {"seq": seq, "rand": rand})

    def stare_nod(self, nid, status, **campuri):
        self._publica(f"nod/{_segment(nid)}/stare", {"nod": nid, "status": status, **campuri}, retain=True)

    def stare_agent(self, nid, agent, stare, **campuri):
        """Starea live a agentului care lucrează la nod (transport orch, pasul 4, 03.12.2026), retained pe
        `agent/<nid>`. Nu stă sub `ev/`: acolo fiecare mesaj e un rând din jurnal cu `seq`, iar `urmareste` ar număra
        un mesaj în plus drept gol. Starea agentului nu intră în jurnal (jurnalul ține deciziile, nu sondajele)."""
        self._publica(f"agent/{_segment(nid)}", {"nod": nid, "agent": agent, "stare": stare,
                                                 "t": time.strftime("%Y-%m-%dT%H:%M:%S"), **campuri}, retain=True)

    def inchide(self):
        """Oprirea curată: `offline` retained, apoi deconectare (Last Will nu se mai trimite)."""
        c, self.c = self.c, None
        if c is None:
            return
        try:
            if self.gata:  # fără broker nu se așteaptă: rularea se încheie pe loc
                if self.ultim is not None:
                    self.ultim.wait_for_publish(5)  # ultimele rânduri pleacă înainte de deconectare
                info = c.publish(f"{baza_run(self.gd)}/runner", json.dumps({**self.info, "stare": "offline",
                                                                             "cauza": "oprire"}), qos=1, retain=True)
                info.wait_for_publish(5)
        except Exception:
            pass
        finally:
            try:
                c.loop_stop()
                c.disconnect()
            except Exception:
                pass


def pas_flux(st, seq, rand, hash_rand, zero):
    """Un rând de pe flux: "dup" (redat de QoS 1, ignorat), "gol" (lipsesc rânduri), "rupt" (lanțul `prev` nu se
    leagă) sau "ok". `st` ține ultimul seq și hash-ul lui; primul rând văzut fixează începutul."""
    if st["seq"] is not None and seq <= st["seq"]:
        return "dup"
    rez = "ok"
    if st["seq"] is not None and seq != st["seq"] + 1:
        rez = "gol"
    elif st["h"] is not None or seq == 1:
        try:
            prev = json.loads(rand).get("prev")
        except ValueError:
            prev = None
        if prev != (st["h"] if st["h"] is not None else zero):
            rez = "rupt"
    st["seq"], st["h"] = seq, hash_rand(rand)
    return rez


def urmareste(gd, hash_rand, zero, durata=None, iesire=print):
    """Abonat la `ev/#` al rulării: afișează evenimentele și verifică pe flux golurile de `seq` și lanțul `prev`.
    Întoarce {"vazute", "goluri", "lant_rupt"}. Primul rând văzut fixează începutul (un abonat pornit la mijloc)."""
    import paho.mqtt.client as mqtt
    st = {"vazute": 0, "goluri": 0, "lant_rupt": 0, "seq": None, "h": None}
    lock = threading.Lock()

    def la_mesaj(cl, u, msg):
        try:
            x = json.loads(msg.payload)
            seq, rand = int(x["seq"]), x["rand"]
            r = json.loads(rand)
        except (ValueError, KeyError, TypeError):
            return
        with lock:
            inainte = st["seq"]
            fel = pas_flux(st, seq, rand, hash_rand, zero)
            if fel == "dup":
                return
            if fel == "gol":
                st["goluri"] += 1
                iesire(f"!! gol: după seq {inainte} a venit {seq}")
            elif fel == "rupt":
                st["lant_rupt"] += 1
                iesire(f"!! lanț rupt la seq {seq}")
            st["vazute"] += 1
        extra = {k: v for k, v in r.items() if k not in ("t", "nod", "ev", "prev")}
        iesire(f"[{str(r.get('t', ''))[11:]}] #{seq} {r.get('nod')}: {r.get('ev')} {json.dumps(extra, ensure_ascii=False) if extra else ''}".rstrip())

    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"superboris-urmareste-{uuid.uuid4().hex[:6]}")
    c.on_message = la_mesaj
    c.on_connect = lambda cl, *a: cl.subscribe(f"{baza_run(gd)}/ev/#", qos=1)
    host, port = broker()
    c.connect(host, port, keepalive=30)
    c.loop_start()
    try:
        final = time.time() + durata if durata else None
        while final is None or time.time() < final:
            time.sleep(0.2)
    except KeyboardInterrupt:
        pass
    finally:
        c.loop_stop()
        c.disconnect()
    return {k: st[k] for k in ("vazute", "goluri", "lant_rupt")}


def _gd(arg):
    """`_graf` dintr-un graf.yaml sau direct dintr-un folder `_graf`, și când acesta nu există încă (`urmareste`
    pornit înaintea rulării ar fi luat părintele, deci alt topic)."""
    p = Path(arg).expanduser().resolve()
    return p.parent if p.suffix in (".yaml", ".yml") or p.is_file() else p


def cli(a):
    """`mesaj trimite <graf.yaml|_graf> <de> <catre> "<text>"` (0) ·
    `mesaj inbox <graf.yaml|_graf> <nod> [--asteapta N] [--toate]` (0 cu mesaje noi, 3 fără)."""
    try:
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
            msgs = inbox(_gd(a[1]), a[2], asteapta, toate="--toate" in a)
            if not msgs:
                print("niciun mesaj nou" + (f" în {asteapta:g}s" if asteapta else ""))
                return 3
            for m in msgs:
                print(f"[de la {m['de']}] {m['text']}")
            return 0
    except NumeInvalid as e:
        print(f"mesaj: {e}", file=sys.stderr)
        return 2
    print(cli.__doc__, file=sys.stderr)
    return 2
