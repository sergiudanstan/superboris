"""Memorie L1/L2 bazată pe SQLite FTS5 + SQL read-only peste jurnalele imuabile ale rulărilor.

Principiul: evenimentele și răspunsurile brute din `_graf/` rămân sursa de adevăr (L2, append-only), iar baza
SQLite (`~/.claude/superboris/memorie.db`, sau `SUPERBORIS_MEMORIE_DB`) este o vedere derivată și reconstruibilă
(L1 + index FTS5). Comprimarea se amână până la momentul interogării (closed-loop), fără dependențe externe
(doar biblioteca standard `sqlite3`).

Securitate și confidențialitate:
- Fiecare text (sarcină, eveniment, document, memorie negativă) trece prin garda de secrete și date personale
  înainte de indexare și înainte de afișare; elementele care nu trec sunt omise.
- Interogările SQL rulează strict read-only (`mode=ro`, `PRAGMA query_only = ON`, authorizer care permite doar
  `SELECT`/`READ`/funcții sigure, limită de pași VM și limită de rânduri/caractere).
- Domeniul proiectului (`--proiect`) izolează baza într-un instantaneu `:memory:` doar pe rădăcinile permise,
  astfel încât nici măcar SQL-ul nu poate citi rulările altui proiect.
"""
import argparse
import hashlib
import json
import os
import re
import sqlite3
import sys
import urllib.parse
from pathlib import Path

import competente

MAX_FISIER = 512_000          # octeți: fișierele uriașe nu umflă indexul FTS5
MAX_RANDURI_SQL = 200
MAX_CARACTERE_IESIRE = 16_000
MAX_PASI_VM = 500             # × 10_000 instrucțiuni SQLite = 5M pași per interogare SQL
CITESTE_MAX_LINII = 200
CITESTE_MAX_CARACTERE = 12_000


def cale_db():
    return Path(os.environ.get("SUPERBORIS_MEMORIE_DB",
                               Path.home() / ".claude" / "superboris" / "memorie.db")).expanduser()


def _g(g=None):
    return competente._modul_graf(g)


def _permis(text, g=None):
    """True doar dacă textul nu conține secrete sau date personale detectate de garda lui graf."""
    if not text:
        return True
    gm = _g(g)
    if gm.Rulare.SECRET.search(text):
        return False
    return not gm.refuz_date_personale(text, "memorie", "memoria L2")


def _fts_tokenizer(db):
    """Preferă `unicode61 remove_diacritics 2` (diacriticele românești ș/ț/ă/â/î se potrivesc și fără ele);
    cade pe `unicode61` pe SQLite mai vechi."""
    try:
        db.execute("CREATE VIRTUAL TABLE temp._proba_fts USING fts5(x, tokenize='unicode61 remove_diacritics 2')")
        db.execute("DROP TABLE temp._proba_fts")
        return "unicode61 remove_diacritics 2"
    except sqlite3.OperationalError:
        return "unicode61"


def _schema_istoric(db):
    tok = _fts_tokenizer(db)
    db.executescript(f"""
        CREATE TABLE IF NOT EXISTS surse (
            cale TEXT PRIMARY KEY,
            mtime REAL NOT NULL,
            marime INTEGER NOT NULL,
            tip TEXT NOT NULL,
            run_id TEXT
        );
        CREATE TABLE IF NOT EXISTS rulari (
            run_id TEXT PRIMARY KEY,
            dir TEXT NOT NULL,
            gd TEXT NOT NULL,
            nume TEXT,
            sarcina TEXT,
            status TEXT,
            aprobate INTEGER,
            noduri INTEGER,
            esuate_json TEXT,
            blocati_aval INTEGER DEFAULT 0,
            final TEXT,
            jurnal_h TEXT,
            nota INTEGER,
            nota_fraza TEXT
        );
        CREATE TABLE IF NOT EXISTS evenimente (
            run_id TEXT NOT NULL,
            seq INTEGER NOT NULL,
            t TEXT,
            nod TEXT,
            ev TEXT,
            detalii TEXT,
            PRIMARY KEY (run_id, seq)
        );
        CREATE TABLE IF NOT EXISTS documente (
            run_id TEXT NOT NULL,
            cale_rel TEXT NOT NULL,
            tip TEXT NOT NULL,
            continut TEXT NOT NULL,
            PRIMARY KEY (run_id, cale_rel)
        );
        CREATE TABLE IF NOT EXISTS negative (
            cheie TEXT NOT NULL,
            run_dir TEXT,
            sarcina TEXT,
            nod_id TEXT NOT NULL,
            metoda TEXT,
            cauza TEXT,
            conditii TEXT,
            sursa TEXT,
            final TEXT,
            PRIMARY KEY (cheie, nod_id)
        );
        CREATE TABLE IF NOT EXISTS skilluri (
            nume TEXT PRIMARY KEY,
            versiune INTEGER,
            stare TEXT,
            descriere TEXT,
            contract_json TEXT,
            folosiri INTEGER,
            reusite INTEGER,
            esuate INTEGER,
            srl INTEGER,
            manifest TEXT
        );
        CREATE VIRTUAL TABLE IF NOT EXISTS doc_fts USING fts5(
            run_id UNINDEXED, cale_rel UNINDEXED, tip UNINDEXED, text,
            tokenize='{tok}'
        );
        CREATE VIRTUAL TABLE IF NOT EXISTS ev_fts USING fts5(
            run_id UNINDEXED, seq UNINDEXED, nod UNINDEXED, ev UNINDEXED, detalii,
            tokenize='{tok}'
        );
        CREATE VIRTUAL TABLE IF NOT EXISTS neg_fts USING fts5(
            cheie UNINDEXED, run_dir UNINDEXED, nod_id UNINDEXED, text,
            tokenize='{tok}'
        );
    """)


def _schema_jurnal(db):
    tok = _fts_tokenizer(db)
    db.executescript(f"""
        CREATE TABLE evenimente (
            seq INTEGER PRIMARY KEY,
            t TEXT,
            nod TEXT,
            ev TEXT,
            detalii TEXT
        );
        CREATE TABLE raspunsuri (
            fisier TEXT PRIMARY KEY,
            tip TEXT NOT NULL,
            continut TEXT NOT NULL
        );
        CREATE TABLE mesaje (
            seq INTEGER PRIMARY KEY,
            t TEXT,
            de_la TEXT,
            catre TEXT,
            cheie TEXT,
            valoare TEXT,
            brut TEXT
        );
        CREATE VIRTUAL TABLE ev_fts USING fts5(
            seq UNINDEXED, nod UNINDEXED, ev UNINDEXED, detalii,
            tokenize='{tok}'
        );
        CREATE VIRTUAL TABLE rasp_fts USING fts5(
            fisier UNINDEXED, tip UNINDEXED, text,
            tokenize='{tok}'
        );
        CREATE VIRTUAL TABLE mesaje_fts USING fts5(
            seq UNINDEXED, de_la UNINDEXED, catre UNINDEXED, text,
            tokenize='{tok}'
        );
    """)


def _autorizeaza_citire(action, arg1, arg2, dbname, source):
    """Authorizer SQLite strict read-only: permite doar citiri și funcții sigure (fără scrieri, DDL, ATTACH,
    PRAGMA arbitrare sau load_extension). Permite intern doar `PRAGMA data_version` (citire, cerută de FTS5)."""
    permise = (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ)
    rec = getattr(sqlite3, "SQLITE_RECURSIVE", None)
    if rec is not None:
        permise = (*permise, rec)
    if action in permise:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_PRAGMA and (arg1 or "").lower() == "data_version" and arg2 is None:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_FUNCTION:
        nume = (arg2 or "").lower()
        if nume in ("load_extension", "sqlite_compileoption_used", "sqlite_compileoption_get"):
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def _activeaza_citire_stricta(db):
    db.execute("PRAGMA query_only = ON")
    db.set_authorizer(_autorizeaza_citire)
    pasi = [0]

    def opreste():
        pasi[0] += 1
        return 1 if pasi[0] > MAX_PASI_VM else 0

    db.set_progress_handler(opreste, 10_000)


def _curata_fts_simplu(q):
    """Transformă o interogare brută cu punctuație (`prc_v2`, `test-delta`, `a/b`) în tokeni FTS5 citați."""
    termeni = re.findall(r"[^\s\"'()*:^]+", str(q or ""))
    termeni = [t.replace('"', "") for t in termeni if t.replace('"', "")]
    return " ".join(f'"{t}"' for t in termeni)


def _executa_fts(db, sql, query, params_prefix=(), params_suffix=()):
    q = str(query or "").strip()
    if not q:
        return []
    try:
        return db.execute(sql, (*params_prefix, q, *params_suffix)).fetchall()
    except sqlite3.OperationalError:
        simplu = _curata_fts_simplu(q)
        if not simplu:
            return []
        try:
            return db.execute(sql, (*params_prefix, simplu, *params_suffix)).fetchall()
        except sqlite3.OperationalError:
            return []


def _id_rulari(lista_gd):
    """Atribuie fiecărui `_graf` un `run_id` scurt și stabil: numele folderului rulării când e unic, altfel
    `<nume>-<sha6>` din calea rezolvată."""
    pe_nume = {}
    for gd in lista_gd:
        nume = gd.parent.name or "rulare"
        pe_nume.setdefault(nume, []).append(gd)
    rez = {}
    for gd in lista_gd:
        nume = gd.parent.name or "rulare"
        if len(pe_nume[nume]) == 1:
            rez[gd] = nume
        else:
            h = hashlib.sha1(str(gd.resolve()).encode("utf-8")).hexdigest()[:6]
            rez[gd] = f"{nume}-{h}"
    return rez


def _fisiere_rulare(gd):
    """(cale_relativă, tip, Path) pentru fișierele L2 sigure (fără legături simbolice, în interiorul rulării)."""
    rad = gd.parent.resolve()
    gdr = gd.resolve()
    cand = [
        ("analiza/ANALIZA.md", "analiza", gd / "analiza" / "ANALIZA.md"),
        ("analiza/decizii.md", "decizii", gd / "analiza" / "decizii.md"),
        ("retro.md", "retro", gd / "retro.md"),
        ("audit.md", "audit", gd / "audit.md"),
        ("observatii_plan.md", "plan", gd / "observatii_plan.md"),
        ("mesaje.jsonl", "mesaje", gd / "mesaje.jsonl"),
        ("REZUMAT.md", "rezumat", gd.parent / "REZUMAT.md"),
    ]
    rasp = gd / "raspunsuri"
    if rasp.is_dir() and not rasp.is_symlink():
        for f in sorted(rasp.glob("*.md")):
            cand.append((f"raspunsuri/{f.name}", "raspuns", f))
    out = []
    for rel, tip, p in cand:
        try:
            if not p.is_file() or p.is_symlink():
                continue
            pr = p.resolve()
            if not (pr.is_relative_to(gdr) or (rel == "REZUMAT.md" and pr.is_relative_to(rad))):
                continue
            if p.stat().st_size > MAX_FISIER:
                continue
            out.append((rel, tip, p))
        except OSError:
            continue
    return out


def _citeste_evenimente_brut(cale, g=None):
    """Citește `evenimente.jsonl`, elimină `prev` (hash-ul de lanț) și filtrează rândurile cu secrete/date personale."""
    if not cale.is_file() or cale.is_symlink():
        return [], 0
    rows, omise = [], 0
    try:
        linii = cale.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return [], 0
    for seq, l in enumerate(linii, 1):
        if not l.strip():
            continue
        if not _permis(l, g):
            omise += 1
            continue
        try:
            o = json.loads(l)
        except ValueError:
            continue
        if not isinstance(o, dict):
            continue
        rest = {k: v for k, v in o.items() if k not in ("t", "nod", "ev", "prev")}
        det = json.dumps(rest, ensure_ascii=False, sort_keys=True) if rest else ""
        rows.append((seq, str(o.get("t") or ""), str(o.get("nod") or ""), str(o.get("ev") or ""), det))
    return rows, omise


def _sterge_rulare(db, run_id):
    for t in ("rulari", "evenimente", "documente", "doc_fts", "ev_fts", "surse"):
        db.execute(f"DELETE FROM {t} WHERE run_id = ?", (run_id,))


def _note_pe_dir(note):
    out = {}
    if not note:
        return out
    for l in competente._text(note).splitlines():
        try:
            x = json.loads(l)
            out[str(Path(x["dir"]).resolve())] = x
        except (ValueError, KeyError, TypeError, OSError):
            continue
    return out


def _status_rulare(stare):
    if competente.reusita(stare):
        return "reusita"
    if not stare.get("final"):
        return "in_curs"
    return "esec"


def sincronizeaza(db, radacini=None, *, g=None, note=None, proiect=None, commit=True, init_schema=True):
    """Sincronizează incremental baza derivată SQLite (`db`) din fișierele L2 aflate sub `radacini`.
    Șterge rulările care nu mai există sub `radacini`, ca baza să nu rețină fantome sau date din alt domeniu."""
    gm = _g(g)
    if init_schema:
        _schema_istoric(db)
    note_map = _note_pe_dir(note)
    descoperite = []
    vazute_gd = set()
    for gd, s in competente._rulari(radacini):
        try:
            gdr = gd.resolve()
        except OSError:
            continue
        if gdr in vazute_gd:
            continue
        vazute_gd.add(gdr)
        descoperite.append((gd, s))
    ids = _id_rulari([gd for gd, _ in descoperite])
    active_ids = set(ids.values())
    stat = {"rulari": len(descoperite), "reindexed": 0, "omise_securitate": 0}

    # Prune runs outside current scope
    existente = {r[0] for r in db.execute("SELECT run_id FROM rulari").fetchall()}
    for vechi in existente - active_ids:
        _sterge_rulare(db, vechi)

    for gd, s in descoperite:
        run_id = ids[gd]
        st_path = gd / "stare.json"
        ev_path = gd / "log" / "evenimente.jsonl"
        fisiere = _fisiere_rulare(gd)
        # Fingerprint: stare.json + evenimente.jsonl + L2 documents + note
        amprenta_surse = {}
        for p_tip, p in [("stare", st_path), ("evenimente", ev_path)]:
            if p.is_file() and not p.is_symlink():
                try:
                    st = p.stat()
                    amprenta_surse[str(p.resolve())] = (st.st_mtime, st.st_size, p_tip)
                except OSError:
                    pass
        for rel, tip, p in fisiere:
            try:
                st = p.stat()
                amprenta_surse[str(p.resolve())] = (st.st_mtime, st.st_size, f"doc:{rel}")
            except OSError:
                pass
        nota = note_map.get(str(gd.parent.resolve()))
        nota_key = f"nota:{run_id}"
        nota_sig = (0.0, len(json.dumps(nota, sort_keys=True, ensure_ascii=False)) if nota else 0, "nota")
        amprenta_surse[nota_key] = nota_sig

        vechi_surse = {r[0]: (r[1], r[2], r[3]) for r in db.execute(
            "SELECT cale, mtime, marime, tip FROM surse WHERE run_id = ?", (run_id,)).fetchall()}
        if vechi_surse == amprenta_surse:
            continue

        stat["reindexed"] += 1
        _sterge_rulare(db, run_id)
        sarcina = str(s.get("sarcina") or "")
        if not _permis(sarcina, gm):
            stat["omise_securitate"] += 1
            sarcina = "[omis: conține secrete sau date personale]"
        noduri = s.get("noduri") or {}
        esuate_rad = {i: n.get("cauza") or "?" for i, n in noduri.items()
                      if n.get("status") == "esuat" or (n.get("status") == "blocat" and n.get("cauza") != "blocat_amonte")}
        blocati = [i for i, n in noduri.items() if n.get("status") == "blocat" and n.get("cauza") == "blocat_amonte"]
        esuate = esuate_rad if esuate_rad else {i: n.get("cauza") or "?" for i, n in noduri.items()
                                                if n.get("status") in ("esuat", "blocat")}
        aprobate = sum(n.get("status") == "aprobat" for n in noduri.values())
        jurnal_h = str((s.get("jurnal") or {}).get("h") or "") if isinstance(s.get("jurnal"), dict) else ""
        nota_nr = nota.get("nota") if isinstance(nota, dict) else None
        nota_fr = str(nota.get("fraza") or "") if isinstance(nota, dict) else ""
        if nota_fr and not _permis(nota_fr, gm):
            stat["omise_securitate"] += 1
            nota_fr = ""
        db.execute(
            "INSERT INTO rulari VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (run_id, competente.fara_acasa(gd.parent), str(gd.resolve()), str(s.get("nume") or gd.parent.name),
             sarcina, _status_rulare(s), aprobate, len(noduri),
             json.dumps(esuate, ensure_ascii=False, sort_keys=True),
             len(blocati) if esuate_rad else 0, str(s.get("final") or ""), jurnal_h, nota_nr, nota_fr))

        # Index events
        ev_rows, om = _citeste_evenimente_brut(ev_path, gm)
        stat["omise_securitate"] += om
        if ev_rows:
            db.executemany("INSERT INTO evenimente VALUES(?,?,?,?,?,?)",
                           [(run_id, seq, t, nod, ev, det) for seq, t, nod, ev, det in ev_rows])
            db.executemany("INSERT INTO ev_fts VALUES(?,?,?,?,?)",
                           [(run_id, seq, nod, ev, f"{nod} {ev} {det}".strip()) for seq, t, nod, ev, det in ev_rows])

        # Index L2 documents
        for rel, tip, p in fisiere:
            text = competente._text(p)
            if not text.strip():
                continue
            if not _permis(text, gm):
                stat["omise_securitate"] += 1
                continue
            db.execute("INSERT INTO documente VALUES(?,?,?,?)", (run_id, rel, tip, text))
            db.execute("INSERT INTO doc_fts VALUES(?,?,?,?)", (run_id, rel, tip, text))

        db.executemany("INSERT INTO surse VALUES(?,?,?,?,?)",
                       [(k, mt, sz, tp, run_id) for k, (mt, sz, tp) in amprenta_surse.items()])

    # Sync negative.jsonl (lightweight, rebuild table cleanly for scope)
    db.execute("DELETE FROM negative")
    db.execute("DELETE FROM neg_fts")
    proiect_r = Path(proiect).resolve() if proiect is not None else None
    rad_r = [Path(r).expanduser().resolve() for r in radacini] if radacini is not None else None
    for l in competente._text(competente.negative_fisier()).splitlines():
        try:
            x = json.loads(l)
        except ValueError:
            continue
        if not (isinstance(x, dict) and isinstance(x.get("negative"), list)):
            continue
        if proiect_r is not None or rad_r is not None:
            d = competente._cale_proiect(x.get("provenienta"))
            if d is None or (d != proiect_r if proiect_r is not None
                             else not any(r == d or r in d.parents for r in rad_r)):
                continue
        if not _permis(l, gm):
            stat["omise_securitate"] += 1
            continue
        cheie = str(x.get("cheie") or f"{(x.get('provenienta') or {}).get('dir', '?')}|{x.get('final', '')}")
        rdir = str((x.get("provenienta") or {}).get("dir") or "")
        sarc = str(x.get("sarcina") or "")
        fin = str(x.get("final") or "")
        for idx, n in enumerate(x["negative"]):
            if not isinstance(n, dict):
                continue
            nid = str(n.get("id") or f"n{idx}")
            met = str(n.get("metoda") or "")
            cauza = str(n.get("cauza") or "")
            cond = "; ".join(str(c) for c in (n.get("conditii") or [])) if isinstance(n.get("conditii"), list) else ""
            sursa = str(n.get("sursa") or "")
            db.execute("INSERT OR REPLACE INTO negative VALUES(?,?,?,?,?,?,?,?,?)",
                       (cheie, rdir, sarc, nid, met, cauza, cond, sursa, fin))
            blob = " ".join(p for p in (sarc, nid, met, cauza, cond, sursa) if p)
            db.execute("INSERT INTO neg_fts VALUES(?,?,?,?)", (cheie, rdir, nid, blob))

    # Sync skills (L1 catalog)
    db.execute("DELETE FROM skilluri")
    try:
        reg = competente.registru()
    except ValueError:
        reg = {}
    for nume, x in sorted(reg.items()):
        st_sk = x.get("statistici") or {}
        db.execute(
            "INSERT INTO skilluri VALUES(?,?,?,?,?,?,?,?,?,?)",
            (nume, int(x.get("versiune") or 0), str(x.get("stare") or ""), str(x.get("descriere") or ""),
             json.dumps(x.get("contract") or {}, ensure_ascii=False, sort_keys=True),
             int(st_sk.get("folosiri") or 0), int(st_sk.get("reusite") or 0), int(st_sk.get("esuate") or 0),
             int(competente.srl(x)), f"{nume}/SKILL.md"))

    if commit:
        db.commit()
    return stat


def _deschide_istoric(radacini=None, *, g=None, note=None, proiect=None, doar_citire=True):
    """Deschide și sincronizează baza de istoric.
    Când `proiect` este dat, folosește o bază `:memory:` izolată pe acel proiect (nici SQL-ul nu vede alte
    proiecte); altfel folosește baza derivată persistentă `cale_db()` (și o redeschide `mode=ro` pentru citire)."""
    if proiect is not None:
        db = sqlite3.connect(":memory:")
        db.row_factory = sqlite3.Row
        sincronizeaza(db, radacini, g=g, note=note, proiect=proiect)
        if doar_citire:
            _activeaza_citire_stricta(db)
        return db
    f = cale_db()
    f.parent.mkdir(parents=True, exist_ok=True)
    wdb = sqlite3.connect(f, timeout=30, isolation_level=None)
    try:
        wdb.execute("PRAGMA journal_mode=WAL")
        wdb.execute("PRAGMA busy_timeout=30000")
        _schema_istoric(wdb)
        wdb.execute("BEGIN IMMEDIATE")
        try:
            sincronizeaza(wdb, radacini, g=g, note=note, proiect=None, commit=False, init_schema=False)
            if wdb.in_transaction:
                wdb.execute("COMMIT")
        except BaseException:
            if wdb.in_transaction:
                wdb.execute("ROLLBACK")
            raise
    finally:
        wdb.close()
    if not doar_citire:
        db = sqlite3.connect(f, timeout=30)
        db.row_factory = sqlite3.Row
        return db
    uri = "file:" + urllib.parse.quote(str(f.resolve()), safe="/:\\") + "?mode=ro"
    db = sqlite3.connect(uri, uri=True, timeout=30)
    db.row_factory = sqlite3.Row
    _activeaza_citire_stricta(db)
    return db


def lista(radacini=None, *, g=None, note=None, proiect=None, limit=30):
    """Catalog L1 al rulărilor din domeniu (fără a citi conținutul complet al documentelor)."""
    limit = max(1, min(int(limit), MAX_RANDURI_SQL))
    db = _deschide_istoric(radacini, g=g, note=note, proiect=proiect, doar_citire=True)
    try:
        rows = db.execute(
            "SELECT run_id, dir, nume, status, aprobate, noduri, esuate_json, blocati_aval, final, "
            "substr(jurnal_h, 1, 12) AS jurnal_h, nota, nota_fraza, substr(sarcina, 1, 160) AS sarcina "
            "FROM rulari ORDER BY final DESC, run_id ASC LIMIT ?",
            (limit,),
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["esuate"] = json.loads(d.pop("esuate_json") or "{}")
            out.append(d)
        return out
    finally:
        db.close()


def cauta(query, radacini=None, *, g=None, note=None, proiect=None, tip="tot", limit=10):
    """Căutare FTS5 peste documente (`doc`), evenimente (`ev`) și memoria negativă (`neg`), cu fragmente high-scent."""
    gm = _g(g)
    limit = max(1, min(int(limit), MAX_RANDURI_SQL))
    db = _deschide_istoric(radacini, g=g, note=note, proiect=proiect, doar_citire=True)
    try:
        rez = []
        if tip in ("tot", "doc"):
            rows = _executa_fts(
                db,
                "SELECT run_id, cale_rel, tip, snippet(doc_fts, 3, '«', '»', '…', 20) AS fragment, bm25(doc_fts) AS rang "
                "FROM doc_fts WHERE doc_fts MATCH ? ORDER BY rang LIMIT ?",
                query, params_suffix=(limit,),
            )
            for r in rows:
                frag = str(r["fragment"] or "")
                if _permis(frag, gm):
                    rez.append({"sursa_tip": "doc", "run_id": r["run_id"], "sursa": r["cale_rel"],
                                "tip": r["tip"], "fragment": frag, "rang": round(float(r["rang"]), 4)})
        if tip in ("tot", "ev"):
            rows = _executa_fts(
                db,
                "SELECT run_id, seq, nod, ev, snippet(ev_fts, 4, '«', '»', '…', 20) AS fragment, bm25(ev_fts) AS rang "
                "FROM ev_fts WHERE ev_fts MATCH ? ORDER BY rang LIMIT ?",
                query, params_suffix=(limit,),
            )
            for r in rows:
                frag = str(r["fragment"] or "")
                if _permis(frag, gm):
                    rez.append({"sursa_tip": "ev", "run_id": r["run_id"], "sursa": f"evenimente#{r['seq']}",
                                "seq": r["seq"], "nod": r["nod"], "ev": r["ev"],
                                "fragment": frag, "rang": round(float(r["rang"]), 4)})
        if tip in ("tot", "neg"):
            rows = _executa_fts(
                db,
                "SELECT cheie, run_dir, nod_id, snippet(neg_fts, 3, '«', '»', '…', 20) AS fragment, bm25(neg_fts) AS rang "
                "FROM neg_fts WHERE neg_fts MATCH ? ORDER BY rang LIMIT ?",
                query, params_suffix=(limit,),
            )
            for r in rows:
                frag = str(r["fragment"] or "")
                if _permis(frag, gm):
                    rez.append({"sursa_tip": "neg", "run_id": r["run_dir"], "sursa": f"negative:{r['nod_id']}",
                                "nod": r["nod_id"], "fragment": frag, "rang": round(float(r["rang"]), 4)})
        rez.sort(key=lambda x: x["rang"])
        return rez[:limit]
    finally:
        db.close()


def _verifica_sql(sql_text):
    s = str(sql_text or "").strip()
    if not s:
        raise ValueError("interogarea SQL este goală")
    if not re.match(r"^(?:select|with)\b", s, re.I):
        raise ValueError("sunt permise doar interogări SQL read-only (`SELECT` sau `WITH`)")
    return s


def _ruleaza_sql_pe(db, sql_text, *, g=None, limit=50):
    gm = _g(g)
    s = _verifica_sql(sql_text)
    limit = max(1, min(int(limit), MAX_RANDURI_SQL))
    try:
        cur = db.execute(s)
    except (sqlite3.DatabaseError, sqlite3.ProgrammingError) as e:
        raise ValueError(f"SQL respins: {e}") from None
    cols = [d[0] for d in (cur.description or [])]
    rows = []
    trunchiat = False
    omise = 0
    total_chars = 0
    for idx, r in enumerate(cur):
        if idx >= limit:
            trunchiat = True
            break
        rec = {c: r[i] for i, c in enumerate(cols)}
        txt = json.dumps(rec, ensure_ascii=False)
        if not _permis(txt, gm):
            omise += 1
            continue
        if total_chars + len(txt) > MAX_CARACTERE_IESIRE and rows:
            trunchiat = True
            break
        total_chars += len(txt)
        rows.append(rec)
    return {"coloane": cols, "randuri": rows, "trunchiat": trunchiat, "omise_securitate": omise}


def sql_istoric(sql_text, radacini=None, *, g=None, note=None, proiect=None, limit=50):
    """Rulează o interogare SQL read-only peste baza derivată a istoricului (izolat pe `proiect` când e cerut)."""
    db = _deschide_istoric(radacini, g=g, note=note, proiect=proiect, doar_citire=True)
    try:
        return _ruleaza_sql_pe(db, sql_text, g=g, limit=limit)
    finally:
        db.close()


def _citeste_fereastra(linii, de_la=1, pana_la=None):
    start = max(1, int(de_la or 1))
    end = min(len(linii), int(pana_la)) if pana_la else min(len(linii), start + CITESTE_MAX_LINII - 1)
    if end - start + 1 > CITESTE_MAX_LINII:
        end = start + CITESTE_MAX_LINII - 1
    out, chars = [], 0
    for idx in range(start, end + 1):
        linie = linii[idx - 1]
        if chars + len(linie) > CITESTE_MAX_CARACTERE and out:
            break
        out.append((idx, linie))
        chars += len(linie) + 1
    return out, len(linii)


def _citeste_din_gd(gd, sursa, *, g=None, de_la=1, pana_la=None):
    """Citește verbatim un fișier L2 sau o fereastră din `evenimente.jsonl` / `mesaje.jsonl`, cu protecție împotriva
    traversării de cale, legăturilor simbolice și scurgerilor de secrete/date personale."""
    gm = _g(g)
    gd = Path(gd).resolve()
    rad = gd.parent.resolve()
    s = str(sursa or "").strip().replace("\\", "/")
    if s.startswith("_graf/"):
        s = s[len("_graf/"):]
    if not s or os.path.isabs(s) or ".." in Path(s).parts:
        raise ValueError(f"sursă invalidă: {sursa!r}")
    if s in ("evenimente", "log/evenimente.jsonl"):
        p = gd / "log" / "evenimente.jsonl"
        if not p.is_file() or p.is_symlink():
            raise ValueError(f"lipsește {p}")
        rows, omise = _citeste_evenimente_brut(p, gm)
        linii = [f"{seq}\t{t}\t{nod}\t{ev}\t{det}" for seq, t, nod, ev, det in rows]
        fereastra, total = _citeste_fereastra(linii, de_la=de_la, pana_la=pana_la)
        return {"sursa": "log/evenimente.jsonl", "total_linii": total, "omise_securitate": omise,
                "linii": [{"nr": n, "text": txt} for n, txt in fereastra]}
    if s == "mesaje":
        s = "mesaje.jsonl"
    p = (rad / "REZUMAT.md") if s == "REZUMAT.md" else (gd / s)
    if not p.is_file() or p.is_symlink():
        raise ValueError(f"fișier inexistent sau legătură simbolică: {sursa!r}")
    pr = p.resolve()
    if not (pr.is_relative_to(gd) or (s == "REZUMAT.md" and pr.is_relative_to(rad))):
        raise ValueError(f"cale în afara rulării: {sursa!r}")
    text = competente._text(p)
    if not _permis(text, gm):
        raise ValueError("conținut omis: conține secrete sau date personale")
    fereastra, total = _citeste_fereastra(text.splitlines(), de_la=de_la, pana_la=pana_la)
    return {"sursa": s, "total_linii": total, "omise_securitate": 0,
            "linii": [{"nr": n, "text": txt} for n, txt in fereastra]}


def citeste_istoric(run_ref, sursa, radacini=None, *, g=None, note=None, proiect=None, de_la=1, pana_la=None):
    """Citește verbatim o sursă L2 dintr-o rulare identificată prin `run_id`, cale sau prefix `jurnal_h`."""
    ref = str(run_ref or "").strip()
    if not ref:
        raise ValueError("lipsește identificatorul rulării (`run_id`)")
    db = _deschide_istoric(radacini, g=g, note=note, proiect=proiect, doar_citire=True)
    try:
        row = db.execute(
            "SELECT run_id, gd FROM rulari WHERE run_id = ? OR dir = ? "
            "OR (length(?) >= 6 AND substr(jurnal_h, 1, length(?)) = ?) LIMIT 1",
            (ref, ref, ref, ref, ref),
        ).fetchone()
        if not row:
            raise ValueError(f"rulare necunoscută în domeniul curent: {run_ref!r}")
        gd = Path(row["gd"])
        run_id = row["run_id"]
    finally:
        db.close()
    res = _citeste_din_gd(gd, sursa, g=g, de_la=de_la, pana_la=pana_la)
    res["run_id"] = run_id
    return res


# ---------- jurnalul unei singure rulări (pentru Meta-Agent și depanare live) ----------

def _gd_din_cale(cale):
    p = Path(cale).expanduser().resolve()
    if p.is_dir():
        return p / "_graf" if (p / "_graf").is_dir() else p
    return p.parent


def _baza_jurnal(cale, *, g=None):
    """Bază SQLite `:memory:` peste jurnalul și răspunsurile unei singure rulări (fără nicio scriere pe disc)."""
    gm = _g(g)
    gd = _gd_din_cale(cale)
    if not gd.is_dir():
        raise ValueError(f"folder de rulare inexistent: {gd}")
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    _schema_jurnal(db)
    omise = 0

    ev_rows, om = _citeste_evenimente_brut(gd / "log" / "evenimente.jsonl", gm)
    omise += om
    if ev_rows:
        db.executemany("INSERT INTO evenimente VALUES(?,?,?,?,?)", ev_rows)
        db.executemany("INSERT INTO ev_fts VALUES(?,?,?,?)",
                       [(seq, nod, ev, f"{nod} {ev} {det}".strip()) for seq, t, nod, ev, det in ev_rows])

    for rel, tip, p in _fisiere_rulare(gd):
        if tip == "mesaje":
            continue
        text = competente._text(p)
        if not text.strip():
            continue
        if not _permis(text, gm):
            omise += 1
            continue
        db.execute("INSERT INTO raspunsuri VALUES(?,?,?)", (rel, tip, text))
        db.execute("INSERT INTO rasp_fts VALUES(?,?,?)", (rel, tip, text))

    mp = gd / "mesaje.jsonl"
    if mp.is_file() and not mp.is_symlink():
        for seq, l in enumerate(competente._text(mp).splitlines(), 1):
            if not l.strip():
                continue
            if not _permis(l, gm):
                omise += 1
                continue
            try:
                o = json.loads(l)
            except ValueError:
                continue
            if not isinstance(o, dict):
                continue
            de_la = str(o.get("de_la") or o.get("nod") or "")
            catre = str(o.get("catre") or "")
            cheie = str(o.get("cheie") or o.get("subiect") or "")
            val = json.dumps(o.get("valoare"), ensure_ascii=False) if "valoare" in o else str(o.get("mesaj") or "")
            db.execute("INSERT INTO mesaje VALUES(?,?,?,?,?,?,?)", (seq, str(o.get("t") or ""), de_la, catre, cheie, val, l))
            db.execute("INSERT INTO mesaje_fts VALUES(?,?,?,?)", (seq, de_la, catre, f"{cheie} {val} {l}"))

    db.commit()
    _activeaza_citire_stricta(db)
    return db, gd, omise


def descrie_jurnal(cale, *, g=None):
    """Descrierea schemei și a conținutului jurnalului unei rulări (tipuri de evenimente, noduri, fișiere L2)."""
    db, gd, omise = _baza_jurnal(cale, g=g)
    try:
        ev_pe_tip = {r["ev"]: r["n"] for r in db.execute(
            "SELECT ev, COUNT(*) AS n FROM evenimente GROUP BY ev ORDER BY n DESC, ev ASC").fetchall()}
        ev_pe_nod = {r["nod"]: r["n"] for r in db.execute(
            "SELECT nod, COUNT(*) AS n FROM evenimente GROUP BY nod ORDER BY nod ASC").fetchall()}
        total_ev = db.execute("SELECT COUNT(*) FROM evenimente").fetchone()[0]
        total_mes = db.execute("SELECT COUNT(*) FROM mesaje").fetchone()[0]
        fisiere = [{"fisier": r["fisier"], "tip": r["tip"], "caractere": len(r["continut"])}
                   for r in db.execute("SELECT fisier, tip, continut FROM raspunsuri ORDER BY fisier").fetchall()]
        return {
            "gd": competente.fara_acasa(gd),
            "evenimente_total": total_ev,
            "evenimente_pe_tip": ev_pe_tip,
            "evenimente_pe_nod": ev_pe_nod,
            "mesaje_total": total_mes,
            "documente": fisiere,
            "omise_securitate": omise,
            "tabele_sql": {
                "evenimente": ["seq", "t", "nod", "ev", "detalii"],
                "raspunsuri": ["fisier", "tip", "continut"],
                "mesaje": ["seq", "t", "de_la", "catre", "cheie", "valoare", "brut"],
                "fts": ["ev_fts", "rasp_fts", "mesaje_fts"],
            },
        }
    finally:
        db.close()


def cauta_jurnal(cale, query, *, g=None, limit=15):
    """Căutare FTS5 în jurnalul, răspunsurile și mesajele unei singure rulări."""
    gm = _g(g)
    limit = max(1, min(int(limit), MAX_RANDURI_SQL))
    db, _, _ = _baza_jurnal(cale, g=gm)
    try:
        rez = []
        for r in _executa_fts(
            db,
            "SELECT seq, nod, ev, snippet(ev_fts, 3, '«', '»', '…', 20) AS fragment, bm25(ev_fts) AS rang "
            "FROM ev_fts WHERE ev_fts MATCH ? ORDER BY rang LIMIT ?",
            query, params_suffix=(limit,),
        ):
            frag = str(r["fragment"] or "")
            if _permis(frag, gm):
                rez.append({"sursa_tip": "ev", "sursa": f"evenimente#{r['seq']}", "seq": r["seq"],
                            "nod": r["nod"], "ev": r["ev"], "fragment": frag, "rang": round(float(r["rang"]), 4)})
        for r in _executa_fts(
            db,
            "SELECT fisier, tip, snippet(rasp_fts, 2, '«', '»', '…', 20) AS fragment, bm25(rasp_fts) AS rang "
            "FROM rasp_fts WHERE rasp_fts MATCH ? ORDER BY rang LIMIT ?",
            query, params_suffix=(limit,),
        ):
            frag = str(r["fragment"] or "")
            if _permis(frag, gm):
                rez.append({"sursa_tip": "doc", "sursa": r["fisier"], "tip": r["tip"],
                            "fragment": frag, "rang": round(float(r["rang"]), 4)})
        for r in _executa_fts(
            db,
            "SELECT seq, de_la, catre, snippet(mesaje_fts, 3, '«', '»', '…', 20) AS fragment, bm25(mesaje_fts) AS rang "
            "FROM mesaje_fts WHERE mesaje_fts MATCH ? ORDER BY rang LIMIT ?",
            query, params_suffix=(limit,),
        ):
            frag = str(r["fragment"] or "")
            if _permis(frag, gm):
                rez.append({"sursa_tip": "mesaj", "sursa": f"mesaje#{r['seq']}", "seq": r["seq"],
                            "de_la": r["de_la"], "catre": r["catre"],
                            "fragment": frag, "rang": round(float(r["rang"]), 4)})
        rez.sort(key=lambda x: x["rang"])
        return rez[:limit]
    finally:
        db.close()


def citeste_jurnal(cale, sursa, *, g=None, de_la=1, pana_la=None):
    return _citeste_din_gd(_gd_din_cale(cale), sursa, g=g, de_la=de_la, pana_la=pana_la)


def sql_jurnal(cale, sql_text, *, g=None, limit=50):
    db, _, _ = _baza_jurnal(cale, g=g)
    try:
        return _ruleaza_sql_pe(db, sql_text, g=g, limit=limit)
    finally:
        db.close()


# ---------- formatare și CLI ----------

def _rezolva_domeniu(proiect, global_, radacini_cli):
    if radacini_cli:
        rad = [Path(x).expanduser() for x in radacini_cli]
        return rad, (Path(proiect).expanduser().resolve() if proiect else None)
    if global_:
        return competente.radacini_rulari(global_=True), None
    if proiect:
        p = Path(proiect).expanduser().resolve()
        return [p], p
    if os.environ.get("SUPERBORIS_RULARI"):
        return competente.radacini_rulari(), None
    p = Path.cwd().resolve()
    return [p], p


def _format_lista(rows):
    if not rows:
        return "istoric: nicio rulare găsită în domeniul curent (folosește `--global` sau `SUPERBORIS_RULARI`)"
    L = ["| run_id | status | aprobate | eșuate (rădăcină) | nota | final | sarcină |",
         "|---|---|---|---|---|---|---|"]
    for r in rows:
        es = ", ".join(f"{k}({v})" for k, v in sorted(r["esuate"].items()))
        if r.get("blocati_aval"):
            es += f" (+{r['blocati_aval']} aval)"
        nota = f"{r['nota']}/5" if r.get("nota") is not None else "-"
        sarc = re.sub(r"\s+", " ", r.get("sarcina") or "").replace("|", "\\|")[:90]
        L.append(f"| {r['run_id']} | {r['status']} | {r['aprobate']}/{r['noduri']} | {es or '-'} | "
                 f"{nota} | {(r.get('final') or '-')[:19]} | {sarc} |")
    return "\n".join(L)


def _format_cauta(rows):
    if not rows:
        return "niciun rezultat"
    L = []
    for r in rows:
        prefix = f"[{r['sursa_tip']}] {r.get('run_id', '')} {r['sursa']}".strip()
        frag = re.sub(r"\s+", " ", r.get("fragment") or "")
        L.append(f"- {prefix}: {frag}")
    return "\n".join(L)


def _format_sql(res):
    if not res["randuri"]:
        return "(0 rânduri)"
    cols = res["coloane"]
    L = ["| " + " | ".join(cols) + " |", "| " + " | ".join("---" for _ in cols) + " |"]
    for r in res["randuri"]:
        vals = [re.sub(r"\s+", " ", str(r.get(c, ""))).replace("|", "\\|")[:200] for c in cols]
        L.append("| " + " | ".join(vals) + " |")
    if res.get("trunchiat"):
        L.append("… (trunchiat)")
    return "\n".join(L)


def _format_citeste(res):
    antet = f"# {res.get('run_id', '')} {res['sursa']} (total {res['total_linii']} linii)".strip()
    corp = [f"{x['nr']}: {x['text']}" for x in res["linii"]]
    return "\n".join([antet, *corp])


def cli_istoric(argv, g=None, note=None):
    p = argparse.ArgumentParser(prog="graf.py istoric", description="Căutare L1/L2 (FTS5 + SQL read-only) în rulările trecute.")
    sub = p.add_subparsers(dest="actiune", required=True)

    def adauga_comune(q):
        q.add_argument("--proiect", help="Izolează căutarea la folderul unui proiect")
        q.add_argument("--global", dest="global_", action="store_true", help="Caută în toate rădăcinile globale")
        q.add_argument("--radacini", nargs="*", help="Rădăcini explicite de rulări")
        q.add_argument("--json", action="store_true", help="Ieșire JSON")

    adauga_comune(sub.add_parser("reindex"))
    ql = sub.add_parser("lista")
    adauga_comune(ql)
    ql.add_argument("--limit", type=int, default=30)

    qc = sub.add_parser("cauta")
    qc.add_argument("query")
    qc.add_argument("--tip", choices=("tot", "doc", "ev", "neg"), default="tot")
    qc.add_argument("--limit", type=int, default=10)
    adauga_comune(qc)

    qr = sub.add_parser("citeste")
    qr.add_argument("run_id")
    qr.add_argument("sursa")
    qr.add_argument("--de-la", type=int, default=1)
    qr.add_argument("--pana-la", type=int, default=None)
    adauga_comune(qr)

    qs = sub.add_parser("sql")
    qs.add_argument("query")
    qs.add_argument("--limit", type=int, default=50)
    adauga_comune(qs)

    a = p.parse_args(argv)
    rad, proi = _rezolva_domeniu(a.proiect, a.global_, a.radacini)
    if a.actiune == "reindex":
        db = _deschide_istoric(rad, g=g, note=note, proiect=proi, doar_citire=False)
        try:
            st = {
                "db": ":memory:" if proi is not None else str(cale_db()),
                "rulari": db.execute("SELECT COUNT(*) FROM rulari").fetchone()[0],
                "evenimente": db.execute("SELECT COUNT(*) FROM evenimente").fetchone()[0],
                "documente": db.execute("SELECT COUNT(*) FROM documente").fetchone()[0],
                "negative": db.execute("SELECT COUNT(*) FROM negative").fetchone()[0],
                "skilluri": db.execute("SELECT COUNT(*) FROM skilluri").fetchone()[0],
            }
        finally:
            db.close()
        print(json.dumps(st, ensure_ascii=False, indent=1) if a.json else
              f"istoric reindexat ({st['db']}): {st['rulari']} rulări, {st['documente']} documente, "
              f"{st['evenimente']} evenimente, {st['negative']} negative, {st['skilluri']} skill-uri")
        return 0
    if a.actiune == "lista":
        rows = lista(rad, g=g, note=note, proiect=proi, limit=a.limit)
        print(json.dumps(rows, ensure_ascii=False, indent=1) if a.json else _format_lista(rows))
        return 0
    if a.actiune == "cauta":
        rows = cauta(a.query, rad, g=g, note=note, proiect=proi, tip=a.tip, limit=a.limit)
        print(json.dumps(rows, ensure_ascii=False, indent=1) if a.json else _format_cauta(rows))
        return 0
    if a.actiune == "citeste":
        res = citeste_istoric(a.run_id, a.sursa, rad, g=g, note=note, proiect=proi,
                              de_la=a.de_la, pana_la=a.pana_la)
        print(json.dumps(res, ensure_ascii=False, indent=1) if a.json else _format_citeste(res))
        return 0
    if a.actiune == "sql":
        res = sql_istoric(a.query, rad, g=g, note=note, proiect=proi, limit=a.limit)
        print(json.dumps(res, ensure_ascii=False, indent=1) if a.json else _format_sql(res))
        return 0
    return 2


def cli_jurnal(argv, g=None):
    p = argparse.ArgumentParser(prog="graf.py jurnal", description="Căutare read-only (FTS5 + SQL) în jurnalul unei rulări.")
    sub = p.add_subparsers(dest="actiune", required=True)

    qd = sub.add_parser("descrie")
    qd.add_argument("graf")
    qd.add_argument("--json", action="store_true")

    qc = sub.add_parser("cauta")
    qc.add_argument("graf")
    qc.add_argument("query")
    qc.add_argument("--limit", type=int, default=15)
    qc.add_argument("--json", action="store_true")

    qr = sub.add_parser("citeste")
    qr.add_argument("graf")
    qr.add_argument("sursa")
    qr.add_argument("--de-la", type=int, default=1)
    qr.add_argument("--pana-la", type=int, default=None)
    qr.add_argument("--json", action="store_true")

    qs = sub.add_parser("sql")
    qs.add_argument("graf")
    qs.add_argument("query")
    qs.add_argument("--limit", type=int, default=50)
    qs.add_argument("--json", action="store_true")

    a = p.parse_args(argv)
    if a.actiune == "descrie":
        d = descrie_jurnal(a.graf, g=g)
        if a.json:
            print(json.dumps(d, ensure_ascii=False, indent=1))
        else:
            ev_s = ", ".join(f"{k}={v}" for k, v in list(d["evenimente_pe_tip"].items())[:12])
            docs = ", ".join(x["fisier"] for x in d["documente"])
            print(f"jurnal {d['gd']}: {d['evenimente_total']} evenimente ({ev_s or '-'}), "
                  f"{d['mesaje_total']} mesaje, {len(d['documente'])} documente [{docs or '-'}]\n"
                  f"tabele SQL: evenimente(seq,t,nod,ev,detalii), raspunsuri(fisier,tip,continut), "
                  f"mesaje(seq,t,de_la,catre,cheie,valoare,brut), FTS5: ev_fts, rasp_fts, mesaje_fts")
        return 0
    if a.actiune == "cauta":
        rows = cauta_jurnal(a.graf, a.query, g=g, limit=a.limit)
        print(json.dumps(rows, ensure_ascii=False, indent=1) if a.json else _format_cauta(rows))
        return 0
    if a.actiune == "citeste":
        res = citeste_jurnal(a.graf, a.sursa, g=g, de_la=a.de_la, pana_la=a.pana_la)
        print(json.dumps(res, ensure_ascii=False, indent=1) if a.json else _format_citeste(res))
        return 0
    if a.actiune == "sql":
        res = sql_jurnal(a.graf, a.query, g=g, limit=a.limit)
        print(json.dumps(res, ensure_ascii=False, indent=1) if a.json else _format_sql(res))
        return 0
    return 2
