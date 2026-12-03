"""Memoria vectorială (opțională: `rulare.memorie_vectoriala: true` sau `SUPERBORIS_MEMORIE=vectori`).

Memoria episodică (`competente.episoade`), skill-urile potrivite și memoria negativă caută după asemănarea sarcinilor.
Jaccard-ul pe cuvinte (`competente.asemanare`) nu vede două sarcini care spun același lucru cu alte cuvinte: pe 4
perechi înrudite măsurate pe 02.12.2026 („calc.py cu add, sub…” față de „modul de calculator cu operații
aritmetice”), Jaccard a dat 0,00–0,09. Cu embeddings locale (Ollama, `nomic-embed-text`) perechile înrudite au dat
cosinus 0,70–0,77, iar cele neînrudite 0,60–0,65.

- Vectorii stau în SQLite (`~/.claude/superboris/vectori.db`, în afara repo-ului: o bază în repo ar face copia
  instalată „necurată” pentru `livrare.py`), cache-uiți după hash-ul textului. Distanța e `vec_distance_cosine` din
  sqlite-vec; unde sqlite-vec lipsește (fără wheel, ex. Windows ARM64), cosinusul se calculează în Python, pe aceiași
  vectori.
- Scorul e recalibrat pe scara Jaccard: `(cos - C0) / (1 - C0)`, cu `C0 = 0,64` (`SUPERBORIS_VECTOR_C0`), ca pragurile
  existente (`PRAG_ASEMANARE = 0,15`) să rămână valabile. Eșantionul de calibrare e mic (8 perechi): pragul se
  ajustează cu date.
- Orice eroare (Ollama oprit, Python fără extensii încărcabile, răspuns HTTP rupt) întoarce None: memoria rămâne pe
  Jaccard, cu un singur avertisment pe stderr. Limită cunoscută: prima rulare cu multe episoade necache-uite face
  câte un apel Ollama pe text, în serie.
"""
import hashlib
import json
import math
import os
import sqlite3
import struct
import sys
import threading
import urllib.request
from pathlib import Path

_lock = threading.Lock()
_stare = {"db": None, "indisponibil": None}


def activ():
    return os.environ.get("SUPERBORIS_MEMORIE") == "vectori"


def cale_db():
    return Path(os.environ.get("SUPERBORIS_VECTOR_DB", Path.home() / ".claude" / "superboris" / "vectori.db"))


def c0():
    return float(os.environ.get("SUPERBORIS_VECTOR_C0", "0.64"))


def model():
    return os.environ.get("SUPERBORIS_EMBED", "nomic-embed-text")


def _h(text):
    """Cheia din formatul vechi (tabelul `vectori`, până la 0.7.12): doar textul, fără model."""
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def _cheie(text):
    """Cheia din `embed_cache`, aceeași ca în orch (`store._h(model, kind, text)`): un model schimbat nu mai
    refolosește vectorii altuia, iar superboris și orch își împart cache-ul când `SUPERBORIS_VECTOR_DB` arată baza
    lui orch (transport orch, pasul 5, 03.12.2026)."""
    return hashlib.sha1(chr(0x1F).join([model(), "document", text]).encode("utf-8")).hexdigest()


def _sqlite_vec():
    """Modulul sqlite-vec încărcat în baza deschisă, sau None (lipsește ori Python fără extensii încărcabile)."""
    try:
        import sqlite_vec
        return sqlite_vec
    except ImportError:
        return None


def _embed(texte):
    url = os.environ.get("SUPERBORIS_OLLAMA", "http://127.0.0.1:11434").rstrip("/") + "/api/embed"
    corp = json.dumps({"model": model(),
                       "input": ["search_document: " + t for t in texte]}).encode()
    req = urllib.request.Request(url, data=corp, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())["embeddings"]


def _db():
    if _stare["db"] is None:
        f = cale_db()
        f.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(f, timeout=30, check_same_thread=False, isolation_level=None)
        sv, vec = _sqlite_vec(), False
        if sv:
            try:
                db.enable_load_extension(True)
                sv.load(db)
                db.enable_load_extension(False)
                vec = True
            except (AttributeError, sqlite3.Error):  # Python compilat fără extensii încărcabile
                vec = False
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("CREATE TABLE IF NOT EXISTS embed_cache(key TEXT PRIMARY KEY, vec BLOB NOT NULL)")
        _stare["db"], _stare["vec"] = db, vec
    return _stare["db"]


def _blob(v):
    return struct.pack(f"{len(v)}f", *v)


def _vectori(texte):
    """Vectorii (BLOB float32) pentru texte, din cache sau calculați o singură dată."""
    db = _db()
    chei = [_cheie(t) for t in texte]
    have = {h: v for h, v in db.execute(
        f"SELECT key, vec FROM embed_cache WHERE key IN ({','.join('?' * len(chei))})", chei)}
    lipsa = [i for i, h in enumerate(chei) if h not in have]
    if lipsa and model() == "nomic-embed-text" and db.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'vectori'").fetchone():
        # cache-ul vechi a fost scris doar cu modelul implicit: se refolosește și se mută în formatul nou
        vechi = {h: v for h, v in db.execute(
            f"SELECT h, v FROM vectori WHERE h IN ({','.join('?' * len(lipsa))})", [_h(texte[i]) for i in lipsa])}
        for i in [i for i in lipsa if _h(texte[i]) in vechi]:
            have[chei[i]] = vechi[_h(texte[i])]
            db.execute("INSERT OR IGNORE INTO embed_cache(key, vec) VALUES(?, ?)", (chei[i], have[chei[i]]))
        lipsa = [i for i in lipsa if chei[i] not in have]
    if lipsa:
        for i, v in zip(lipsa, _embed([texte[i] for i in lipsa])):
            have[chei[i]] = _blob(v)
            db.execute("INSERT OR IGNORE INTO embed_cache(key, vec) VALUES(?, ?)", (chei[i], have[chei[i]]))
    return [have[h] for h in chei]


def _cos_python(a, b):
    x, y = struct.unpack(f"{len(a) // 4}f", a), struct.unpack(f"{len(b) // 4}f", b)
    n = math.sqrt(sum(t * t for t in x) * sum(t * t for t in y))
    return sum(p * q for p, q in zip(x, y)) / n if n else 0.0


def similaritate(a, b):
    """Asemănarea semantică a două texte pe scara Jaccard (0–1), sau None când memoria vectorială nu e disponibilă
    (atunci apelantul rămâne pe Jaccard). O indisponibilitate se anunță o singură dată, pe stderr."""
    if not a or not b or _stare["indisponibil"]:
        return None
    try:
        with _lock:
            va, vb = _vectori([str(a), str(b)])
            if _stare.get("vec"):
                cos = 1.0 - _db().execute("SELECT vec_distance_cosine(?, ?)", (va, vb)).fetchone()[0]
            else:
                cos = _cos_python(va, vb)
    except Exception as e:  # rezerva pe Jaccard e chiar scopul: nicio eroare de aici nu oprește un brief
        _stare["indisponibil"] = str(e) or type(e).__name__
        print(f"memorie vectorială indisponibilă ({_stare['indisponibil']}); rămâne asemănarea pe cuvinte",
              file=sys.stderr)
        return None
    return max(0.0, (cos - c0()) / (1.0 - c0()))
