# Proba canalului agent ↔ agent (MQTT)

Rulare reală (agenți Claude în herdr) care dovedește că două noduri paralele vorbesc între ele prin MQTT, în timp
ce lucrează: `server` inventează un token și îl trimite lui `client` (`graf.py mesaj trimite`), `client` îl primește
(`graf.py mesaj inbox --asteapta`), îl scrie și confirmă cu `ACK`. Fără canal, `client` n-ar avea de unde ști tokenul.

`proba.py` pregătește rularea, o pornește cu `graf.py run`, apoi verifică: ieșire 0, ambele noduri aprobate,
mesajele `TOKEN=` și `ACK` în `_graf/mesaje.jsonl`, `client_token.txt == server_token.txt`. Ultima linie e
`VERDICT: TRECE` sau `VERDICT: PICĂ` (exit 0 / 1; 2 = mediul nu e gata).

## macOS

```sh
brew install mosquitto uv ollama && brew services start mosquitto && brew services start ollama
ollama pull nomic-embed-text                                   # pentru memoria vectorială
# într-un worktree separat: copia `main` e cea instalată (legăturile din ~/.claude/skills), nu se comută
cd ~/code/superboris && git fetch && git worktree add ../superboris-canal origin/feat/canal-mqtt && cd ../superboris-canal
# testele canalului și ale memoriei vectoriale, inclusiv cele cu Mosquitto și Ollama reale (niciunul „skipped”):
uv run --no-project --with pytest --with pyyaml --with paho-mqtt --with sqlite-vec python -B -m pytest -rs \
  graf/tests/test_canal.py graf/tests/test_vectori.py tests/test_uv.py
# suita completă (pe macOS ar trebui să fie verde, ca înainte):
uv run --no-project --with pytest --with pyyaml python -B -m pytest
# proba reală, dintr-un panou herdr (HERDR_ENV=1), cu Claude autentificat:
uv run --script graf/proba_canal/proba.py
```

## Windows

Mosquitto ca serviciu (`winget install EclipseFoundation.Mosquitto`), apoi aceleași două comenzi `uv` dintr-un
panou herdr.

Trimite înapoi ieșirea completă a ambelor comenzi: linia `VERDICT`, lista de verificări și mesajele.
