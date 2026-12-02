"""Memoria vectorială (opțională: `rulare.memorie_vectoriala: true` sau `SUPERBORIS_MEMORIE=vectori`).

Memoria episodică (`competente.episoade`), skill-urile potrivite și memoria negativă caută după asemănarea sarcinilor.
Jaccard-ul pe cuvinte (`competente.asemanare`) nu vede două sarcini care spun același lucru cu alte cuvinte: pe 4
perechi înrudite măsurate pe 02.12.2026 („calc.py cu add, sub…” față de „modul de calculator cu operații
aritmetice”), Jaccard a dat 0,00–0,09. Cu embeddings locale (Ollama, `nomic-embed-text`) perechile înrudite au dat
cosinus 0,70–0,77, iar cele neînrudite 0,60–0,65.

- Vectorii stau în SQLite cu sqlite-vec (`~/.claude/superboris/vectori.db`, în afara repo-ului: o bază în repo ar
  face copia instalată „necurată” pentru `livrare.py`), cache-uiți după hash-ul textului; distanța e
  `vec_distance_cosine` din sqlite-vec.
- Scorul e recalibrat pe scara Jaccard: `(cos - C0) / (1 - C0)`, cu `C0 = 0,64` (`SUPERBORIS_VECTOR_C0`), ca pragurile
  existente (`PRAG_ASEMANARE = 0,15`) să rămână valabile. Eșantionul de calibrare e mic (8 perechi): pragul se
  ajustează cu date.
- Fără Ollama sau fără sqlite-vec, `similaritate` întoarce None și memoria rămâne pe Jaccard, ca înainte.
"""
import hashlib
import json
import os
import sqlite3
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

DIM = 768
_lock = threading.Lock()
_stare = {"db": None, "indisponibil": None}


def activ():
    return os.environ.get("SUPERBORIS_MEMORIE") == "vectori"


def cale_db():
    return Path(os.environ.get("SUPERBORIS_VECTOR_DB", Path.home() / ".claude" / "superboris" / "vectori.db"))


def c0():
    return float(os.environ.get("SUPERBORIS_VECTOR_C0", "0.64"))


def _h(text):
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def _embed(texte):
    url = os.environ.get("SUPERBORIS_OLLAMA", "http://127.0.0.1:11434").rstrip("/") + "/api/embed"
    corp = json.dumps({"model": os.environ.get("SUPERBORIS_EMBED", "nomic-embed-text"),
                       "input": ["search_document: " + t for t in texte]}).encode()
    req = urllib.request.Request(url, data=corp, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())["embeddings"]


def _db():
    if _stare["db"] is None:
        import sqlite_vec
        f = cale_db()
        f.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(f, timeout=30, check_same_thread=False, isolation_level=None)
        db.enable_load_extension(True)
        sqlite_vec.load(db)
        db.enable_load_extension(False)
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("CREATE TABLE IF NOT EXISTS vectori(h TEXT PRIMARY KEY, v BLOB NOT NULL)")
        _stare["db"] = db
    return _stare["db"]


def _vectori(texte):
    """Vectorii (BLOB float32) pentru texte, din cache sau calculați o singură dată."""
    import sqlite_vec
    db = _db()
    chei = [_h(t) for t in texte]
    have = {h: v for h, v in db.execute(
        f"SELECT h, v FROM vectori WHERE h IN ({','.join('?' * len(chei))})", chei)}
    lipsa = [i for i, h in enumerate(chei) if h not in have]
    if lipsa:
        for i, v in zip(lipsa, _embed([texte[i] for i in lipsa])):
            have[chei[i]] = sqlite_vec.serialize_float32(v)
            db.execute("INSERT OR IGNORE INTO vectori(h, v) VALUES(?, ?)", (chei[i], have[chei[i]]))
    return [have[h] for h in chei]


def similaritate(a, b):
    """Asemănarea semantică a două texte pe scara Jaccard (0–1), sau None când memoria vectorială nu e disponibilă
    (atunci apelantul rămâne pe Jaccard). O indisponibilitate se anunță o singură dată, pe stderr."""
    if not a or not b or _stare["indisponibil"]:
        return None
    try:
        with _lock:
            va, vb = _vectori([str(a), str(b)])
            d = _db().execute("SELECT vec_distance_cosine(?, ?)", (va, vb)).fetchone()[0]
    except (ImportError, OSError, urllib.error.URLError, sqlite3.Error, ValueError, KeyError) as e:
        _stare["indisponibil"] = str(e)
        print(f"memorie vectorială indisponibilă ({e}); rămâne asemănarea pe cuvinte", file=sys.stderr)
        return None
    cos = 1.0 - d
    return max(0.0, (cos - c0()) / (1.0 - c0()))
