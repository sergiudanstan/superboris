#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml", "paho-mqtt"]
# ///
"""Proba reală a canalului agent ↔ agent (`rulare.canal: mqtt`), aceeași pe Windows și pe macOS.

Pornește o rulare superboris adevărată (agenți Claude în herdr) cu două noduri care rulează deodată:
`server` inventează un token și i-l trimite lui `client` prin `graf.py mesaj`; `client` îl primește, îl scrie și
confirmă cu `ACK`. Nimic altceva nu le leagă: fără canal, `client` n-ar avea de unde ști tokenul.

Folosire (dintr-un panou herdr, cu Mosquitto pornit pe localhost:1883):
    uv run --script graf/proba_canal/proba.py [folder] [--contract]
Cu `--contract`, graful nu cere `canal: mqtt`: clientul are `contract_de_la: {server: …}` (0.7.12).
Exit 0 = VERDICT: TRECE; 1 = PICĂ; 2 = mediul nu e gata (herdr, broker).
"""
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
GRAF = REPO / "graf" / "scripts" / "graf.py"

VERIFICA = '''import pathlib, re, sys
p = pathlib.Path
tok = p("server_token.txt").read_text(encoding="utf-8").strip() if p("server_token.txt").exists() else ""
if not re.fullmatch(r"[0-9a-f]{12}", tok):
    sys.exit(f"server_token.txt: {tok!r} nu e un token hex de 12 caractere")
if sys.argv[1] == "server":
    ack = p("server_ack.txt").read_text(encoding="utf-8").strip() if p("server_ack.txt").exists() else ""
    sys.exit(0 if ack == f"ACK {tok}" else f"server_ack.txt: {ack!r} != 'ACK {tok}'")
got = p("client_token.txt").read_text(encoding="utf-8").strip() if p("client_token.txt").exists() else ""
sys.exit(0 if got == tok else f"client_token.txt: {got!r} != {tok!r}")
'''

SERVER = """Ești nodul `server`. Generează un token aleator de 12 caractere hex (de exemplu cu modulul `secrets` din
Python) și scrie doar valoarea lui în `server_token.txt`. Trimite-l nodului `client` prin canalul din secțiunea
„Canal cu nodurile paralele”: mesajul trebuie să fie exact `TOKEN=<token>`. Apoi așteaptă confirmarea clientului cu
`mesaj inbox … --asteapta 120` (repetă dacă nu a sosit) până primești `ACK <token>` și scrie acel text, exact, în
`server_ack.txt`."""

CLIENT = """Ești nodul `client`. Tokenul îl afli DOAR din canalul descris în secțiunea „Canal cu nodurile
paralele”, nu din fișiere: NU citi `server_token.txt`. Rulează `mesaj inbox … --asteapta 120` (repetă dacă nu a
sosit) până primești de la `server` un mesaj `TOKEN=<token>`. Scrie doar valoarea tokenului în `client_token.txt`,
apoi trimite serverului exact `ACK <token>`."""


def broker_viu(host="localhost", port=1883):
    try:
        socket.create_connection((host, port), timeout=2).close()
        return True
    except OSError:
        return False


def pregateste(folder, contract=False):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "verifica.py").write_text(VERIFICA, encoding="utf-8")
    gd = folder / "_graf"
    gd.mkdir(exist_ok=True)
    verif = "uv run --no-project python verifica.py"
    g = {"rulare": {"nume": "proba-canal", "dir": str(folder), "canal": "mqtt",
                    "sarcina": "Proba canalului MQTT: server și client își transmit un token în timp ce lucrează.",
                    "succes": "client_token.txt == server_token.txt și server_ack.txt == ACK <token>",
                    "aprobare": False, "meta": "niciodata", "critic_final": False, "formal": False,
                    "mutanti": False, "auditor": False, "max_taburi": 4, "livrabil_unic": True},
         "noduri": [
             {"id": "server", "tip": "cod", "brief": SERVER, "iesiri": ["server_token.txt", "server_ack.txt"],
              "protejat": ["verifica.py"], "verificare": f"{verif} server", "critic": 0, "max_iter": 2},
             {"id": "client", "tip": "cod", "brief": CLIENT, "iesiri": ["client_token.txt"],
              "protejat": ["verifica.py"], "verificare": f"{verif} client", "critic": 0, "max_iter": 2}]}
    if contract:  # 0.7.12: fără `canal: mqtt`; contractul pornește canalul și ține aprobarea clientului
        del g["rulare"]["canal"]
        g["noduri"][1]["contract_de_la"] = {"server": "tokenul serverului, ca mesaj `TOKEN=<token>`"}
    f = gd / "graf.yaml"
    f.write_text(yaml.safe_dump(g, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return f


def judeca(folder, cod):
    gd = folder / "_graf"
    mesaje = [json.loads(l) for l in (gd / "mesaje.jsonl").read_text(encoding="utf-8").splitlines()] \
        if (gd / "mesaje.jsonl").exists() else []
    tok = (folder / "server_token.txt").read_text(encoding="utf-8").strip() if (folder / "server_token.txt").exists() else ""
    st = json.loads((gd / "stare.json").read_text(encoding="utf-8")) if (gd / "stare.json").exists() else {}
    aprobat = {i for i, n in st.get("noduri", {}).items() if n.get("status") == "aprobat"}
    verificari = [
        ("rularea a ieșit cu 0 (toate nodurile aprobate)", cod == 0),
        ("server și client aprobate", {"server", "client"} <= aprobat),
        ("mesaj server → client cu TOKEN=<token>",
         any(m["de"] == "server" and m["catre"] == "client" and m["text"].strip() == f"TOKEN={tok}" for m in mesaje)),
        ("mesaj client → server cu ACK <token>",
         any(m["de"] == "client" and m["catre"] == "server" and m["text"].strip() == f"ACK {tok}" for m in mesaje)),
        ("client_token.txt == server_token.txt",
         bool(tok) and (folder / "client_token.txt").exists()
         and (folder / "client_token.txt").read_text(encoding="utf-8").strip() == tok),
    ]
    for nume, ok in verificari:
        print(f"  [{'OK ' if ok else 'NU '}] {nume}")
    print(f"  mesaje în _graf/mesaje.jsonl: {len(mesaje)}")
    for m in mesaje:
        print(f"    {m['t']}  {m['de']} → {m['catre']}: {m['text'][:80]}")
    return all(ok for _, ok in verificari)


def main():
    for s in (sys.stdout, sys.stderr):  # consola Windows (cp1252) nu are ș/ț: fără asta, proba cade la afișare
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8", errors="replace")
    if os.environ.get("HERDR_ENV") != "1":
        print("proba: rulează dintr-un panou herdr (HERDR_ENV=1)")
        return 2
    if not broker_viu():
        print("proba: niciun broker MQTT pe localhost:1883 (pornește Mosquitto: `brew services start mosquitto` pe "
              "macOS, serviciul `mosquitto` pe Windows)")
        return 2
    contract = "--contract" in sys.argv
    arg = [a for a in sys.argv[1:] if a != "--contract"]
    folder = Path(arg[0] if arg else Path.home() / "Downloads" / f"proba_canal_{int(time.time())}")
    if folder.exists() and any(folder.iterdir()):
        print(f"proba: {folder} nu e gol")
        return 2
    gfile = pregateste(folder, contract)
    print(f"proba: {sys.platform}, rularea în {folder}")
    t0 = time.time()
    cod = subprocess.call(["uv", "run", "--script", str(GRAF), "run", str(gfile)])
    print(f"proba: graf.py run a ieșit cu {cod} după {time.time() - t0:.0f}s")
    ok = judeca(folder, cod)
    print(f"VERDICT: {'TRECE' if ok else 'PICĂ'} ({sys.platform})")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
