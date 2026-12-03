"""Memoria vectorială (`SUPERBORIS_MEMORIE=vectori`): găsește rulări asemănătoare spuse cu alte cuvinte, pe care
Jaccard-ul pe cuvinte nu le vede; fără Ollama sau sqlite-vec rămâne pe Jaccard, ca înainte."""
import json
import socket
import urllib.request

import pytest

import competente
import vectori

CALC = "Creează calc.py cu add, sub, mul, div și teste pytest"
CALC_ALTFEL = "Scrie un modul de calculator cu operații aritmetice și testele lui"
VREME = "Notă despre vremea de mâine la munte"


@pytest.fixture
def vec(tmp_path, monkeypatch):
    pytest.importorskip("sqlite_vec")
    monkeypatch.setenv("SUPERBORIS_MEMORIE", "vectori")
    monkeypatch.setenv("SUPERBORIS_VECTOR_DB", str(tmp_path / "vectori.db"))
    monkeypatch.setattr(vectori, "_stare", {"db": None, "indisponibil": None})
    return vectori


def _fals(monkeypatch, vec, apeluri):
    """Embedder fals: calculatoarele într-o direcție, vremea în alta (cos 1 / cos 0)."""
    def embed(texte):
        apeluri.append(list(texte))
        return [[1.0] + [0.0] * 767 if ("calc" in t.lower()) else [0.0, 1.0] + [0.0] * 766 for t in texte]
    monkeypatch.setattr(vec, "_embed", embed)


def test_jaccard_nu_vede_parafraza():
    assert competente.asemanare(CALC, CALC_ALTFEL) < competente.PRAG_ASEMANARE


def test_vectorii_vad_parafraza_si_se_cache_uiesc(vec, monkeypatch):
    apeluri = []
    _fals(monkeypatch, vec, apeluri)
    assert competente.asemanare_memorie(CALC, CALC_ALTFEL) == pytest.approx(1.0)
    assert competente.asemanare_memorie(CALC, VREME) == 0.0
    n = len(apeluri)
    competente.asemanare_memorie(CALC, CALC_ALTFEL)
    assert len(apeluri) == n  # textele știute vin din SQLite, nu din Ollama


def test_fara_memorie_vectoriala_ramane_jaccard(monkeypatch):
    monkeypatch.delenv("SUPERBORIS_MEMORIE", raising=False)
    assert competente.asemanare_memorie(CALC, CALC_ALTFEL) == competente.asemanare(CALC, CALC_ALTFEL)


def test_ollama_oprit_cade_pe_jaccard_o_singura_data(vec, monkeypatch, capsys):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    monkeypatch.setenv("SUPERBORIS_OLLAMA", f"http://127.0.0.1:{port}")
    assert competente.asemanare_memorie(CALC, CALC_ALTFEL) == competente.asemanare(CALC, CALC_ALTFEL)
    competente.asemanare_memorie(CALC, VREME)
    assert capsys.readouterr().err.count("memorie vectorială indisponibilă") == 1


def test_episoade_gasesc_rularea_parafrazata(vec, monkeypatch, tmp_path):
    _fals(monkeypatch, vec, [])
    r = tmp_path / "rulari" / "veche" / "_graf"
    r.mkdir(parents=True)
    (r / "stare.json").write_text(json.dumps({"sarcina": CALC_ALTFEL, "noduri": {"a": {"status": "aprobat"}},
                                              "final": "x"}), encoding="utf-8")
    gasite = competente.episoade(CALC, radacini=[tmp_path / "rulari"])
    assert [g[1] for g in gasite] == [r]
    monkeypatch.delenv("SUPERBORIS_MEMORIE")
    assert competente.episoade(CALC, radacini=[tmp_path / "rulari"]) == []  # fără vectori: nevăzută, ca înainte


def _ollama():
    try:
        urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=2)
        return True
    except OSError:
        return False


@pytest.mark.skipif(not _ollama(), reason="necesită Ollama cu nomic-embed-text pe localhost:11434")
def test_ollama_real_separa_inrudite_de_neinrudite(vec):
    assert competente.asemanare_memorie(CALC, CALC_ALTFEL) >= competente.PRAG_ASEMANARE
    assert competente.asemanare_memorie(CALC, VREME) < competente.PRAG_ASEMANARE


def test_orice_eroare_cade_pe_jaccard(vec, monkeypatch):
    """Revizia PR #112: AttributeError (Python fără extensii încărcabile), HTTPException etc. nu opresc brieful."""
    def rupt(texte):
        raise AttributeError("enable_load_extension")
    monkeypatch.setattr(vec, "_embed", rupt)
    assert competente.asemanare_memorie(CALC, CALC_ALTFEL) == competente.asemanare(CALC, CALC_ALTFEL)


def test_fara_sqlite_vec_cosinusul_merge_in_python(tmp_path, monkeypatch):
    monkeypatch.setenv("SUPERBORIS_MEMORIE", "vectori")
    monkeypatch.setenv("SUPERBORIS_VECTOR_DB", str(tmp_path / "v.db"))
    monkeypatch.setattr(vectori, "_stare", {"db": None, "indisponibil": None})
    monkeypatch.setattr(vectori, "_sqlite_vec", lambda: None)  # ca pe Windows ARM64, fără wheel
    _fals(monkeypatch, vectori, [])
    assert competente.asemanare_memorie(CALC, CALC_ALTFEL) == pytest.approx(1.0)
    assert competente.asemanare_memorie(CALC, VREME) == 0.0


def test_memorie_vectoriala_false_opreste_mediul_mostenit(m, monkeypatch):
    import graf
    monkeypatch.setenv("SUPERBORIS_MEMORIE", "vectori")
    m.scrie([{"id": "a", "tip": "mecanic", "sarcina": "x"}], memorie_vectoriala=False)
    graf.Rulare(m.gfile)
    assert not vectori.activ()


# ---------- cheia cache-ului: modelul și tipul, ca în orch (transport orch, pasul 5, 03.12.2026) ----------

def _cheie_orch(model, text):
    """Cheia din orch/store.py: sha1("model␟document␟text")."""
    import hashlib
    return hashlib.sha1("\x1f".join([model, "document", text]).encode()).hexdigest()


def test_alt_model_de_embeddings_nu_refoloseste_vectorii_celui_vechi(vec, monkeypatch):
    apeluri = []
    _fals(monkeypatch, vec, apeluri)
    competente.asemanare_memorie(CALC, VREME)
    n = len(apeluri)
    monkeypatch.setenv("SUPERBORIS_EMBED", "alt-model")
    competente.asemanare_memorie(CALC, VREME)
    assert len(apeluri) == n + 1 and sorted(apeluri[-1]) == sorted([CALC, VREME])  # recalculați pe noul model


def test_vectorul_scris_de_orch_in_aceeasi_baza_e_folosit_fara_ollama(vec, monkeypatch):
    import sqlite3
    import struct
    db = sqlite3.connect(vectori.cale_db())
    db.execute("CREATE TABLE embed_cache(key TEXT PRIMARY KEY, vec BLOB NOT NULL)")   # schema din orch/store.py
    for t, v in ((CALC, [1.0] + [0.0] * 767), (CALC_ALTFEL, [1.0] + [0.0] * 767)):
        db.execute("INSERT INTO embed_cache VALUES(?, ?)", (_cheie_orch("nomic-embed-text", t), struct.pack("768f", *v)))
    db.commit()
    db.close()
    apeluri = []
    _fals(monkeypatch, vec, apeluri)
    assert competente.asemanare_memorie(CALC, CALC_ALTFEL) == pytest.approx(1.0)
    assert apeluri == []


def test_cache_ul_vechi_e_refolosit_pentru_modelul_implicit_si_mutat_in_formatul_nou(vec, monkeypatch):
    import hashlib
    import sqlite3
    import struct
    db = sqlite3.connect(vectori.cale_db())
    db.execute("CREATE TABLE vectori(h TEXT PRIMARY KEY, v BLOB NOT NULL)")            # formatul de până la 0.7.12
    for t in (CALC, CALC_ALTFEL):
        db.execute("INSERT INTO vectori VALUES(?, ?)", (hashlib.sha1(t.encode()).hexdigest(), struct.pack("768f", 1.0, *[0.0] * 767)))
    db.commit()
    db.close()
    apeluri = []
    _fals(monkeypatch, vec, apeluri)
    assert competente.asemanare_memorie(CALC, CALC_ALTFEL) == pytest.approx(1.0)
    assert apeluri == []
    noi = sqlite3.connect(vectori.cale_db()).execute("SELECT count(*) FROM embed_cache").fetchone()[0]
    assert noi == 2


def test_cache_ul_vechi_nu_e_refolosit_pentru_alt_model(vec, monkeypatch):
    import hashlib
    import sqlite3
    import struct
    db = sqlite3.connect(vectori.cale_db())
    db.execute("CREATE TABLE vectori(h TEXT PRIMARY KEY, v BLOB NOT NULL)")
    db.execute("INSERT INTO vectori VALUES(?, ?)", (hashlib.sha1(CALC.encode()).hexdigest(), struct.pack("768f", *[0.0] * 768)))
    db.commit()
    db.close()
    monkeypatch.setenv("SUPERBORIS_EMBED", "alt-model")
    apeluri = []
    _fals(monkeypatch, vec, apeluri)
    competente.asemanare_memorie(CALC, VREME)
    assert CALC in apeluri[0]
