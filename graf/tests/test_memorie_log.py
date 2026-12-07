"""Memoria L1/L2 (FTS5 + SQL read-only) și semnalele high-scent din memoria negativă/episodică.

Fiecare test verifică o proprietate concretă (L1 scent, FTS5 cu diacritice, SQL read-only, izolare pe proiect,
secrete/date personale, protecție traversal/symlink, jurnalul unei rulări fără scrieri pe disc) și are controlul lui.
"""
import json
import os
import types

import pytest

import competente
import graf
import memorie_log
from test_competente import bib


def _rulare_completa(rad, nume, sarcina, noduri, *, final="2026-12-06T12:00:00", jurnal_h="a1b2c3d4e5f67890",
                     evenimente=None, raspunsuri=None, analiza="", retro="", rezumat="", mesaje=None):
    rdir = rad / "rulari" / nume
    gd = rdir / "_graf"
    (gd / "log").mkdir(parents=True, exist_ok=True)
    (gd / "stare.json").write_text(json.dumps({
        "nume": nume, "sarcina": sarcina, "noduri": noduri, "final": final,
        "jurnal": {"h": jurnal_h, "linii": len(evenimente or [])},
    }, ensure_ascii=False), encoding="utf-8")
    if evenimente:
        (gd / "log" / "evenimente.jsonl").write_text(
            "\n".join(json.dumps(e, ensure_ascii=False) for e in evenimente) + "\n", encoding="utf-8")
    if raspunsuri:
        (gd / "raspunsuri").mkdir(exist_ok=True)
        for fn, txt in raspunsuri.items():
            (gd / "raspunsuri" / fn).write_text(txt, encoding="utf-8")
    if analiza:
        (gd / "analiza").mkdir(exist_ok=True)
        (gd / "analiza" / "ANALIZA.md").write_text(analiza, encoding="utf-8")
    if retro:
        (gd / "retro.md").write_text(retro, encoding="utf-8")
    if rezumat:
        (rdir / "REZUMAT.md").write_text(rezumat, encoding="utf-8")
    if mesaje:
        (gd / "mesaje.jsonl").write_text(
            "\n".join(json.dumps(x, ensure_ascii=False) for x in mesaje) + "\n", encoding="utf-8")
    return rdir, gd


@pytest.fixture
def mem_db(bib, monkeypatch):
    dbp = bib / "memorie.db"
    monkeypatch.setenv("SUPERBORIS_MEMORIE_DB", str(dbp))
    return dbp


# ---------- L1 scent: memorie negativă și episodică ----------

def test_reflectie_filtreaza_blocat_amonte_si_pastreaza_cauza_radacina(tmp_path):
    rasp = tmp_path / "raspunsuri"
    rasp.mkdir()
    (rasp / "a.critic0.1.md").write_text("MODIFICARI\n- lipsește toleranța la singularitate\n", encoding="utf-8")
    R = types.SimpleNamespace(
        gd=tmp_path, nume="fivebar", dir=str(tmp_path.parent),
        stare={
            "sarcina": "Dinamica fivebar", "final": "2026-12-06T10:00:00", "jurnal": {"h": "deadbeef1234"},
            "noduri": {
                "a": {"status": "esuat", "cauza": "max_iter"},
                "b": {"status": "blocat", "cauza": "blocat_amonte"},
                "c": {"status": "blocat", "cauza": "blocat_amonte"},
            },
        },
        noduri={"a": {"brief": "scrie dinamica"}, "b": {"brief": "integrează"}, "c": {"brief": "raport"}},
    )
    ref = competente.reflectie(R)
    assert [n["id"] for n in ref["negative"]] == ["a"]
    assert ref["negative"][0]["sursa"] == "_graf/raspunsuri/a.critic0.1.md"
    assert ref["negative"][0]["conditii"] == ["lipsește toleranța la singularitate"]
    assert ref["blocati_aval"] == ["b", "c"]
    # Control: dacă există DOAR noduri blocat_amonte (fără rădăcină eșuată), nu se aruncă în tăcere
    R_doar_bl = types.SimpleNamespace(**{**R.__dict__, "stare": {
        **R.stare, "noduri": {"b": {"status": "blocat", "cauza": "blocat_amonte"}}}})
    ref_bl = competente.reflectie(R_doar_bl)
    assert [n["id"] for n in ref_bl["negative"]] == ["b"] and "blocati_aval" not in ref_bl


def test_invata_extrage_obiectii_din_criticul_de_sistem_si_din_audit(bib, tmp_path):
    gd = tmp_path / "r1" / "_graf"
    (gd / "raspunsuri").mkdir(parents=True)
    (gd / "raspunsuri" / "_sistem.md").write_text(
        "MODIFICARI\n- figura 3 are axele inversate\n- lipsesc unitățile de măsură\n", encoding="utf-8")
    R = types.SimpleNamespace(
        gd=gd, nume="r1", dir=str(tmp_path / "r1"), memorie=True,
        stare={"sarcina": "Raport fivebar cu figuri", "final": "t1", "rezultat_final": False,
               "jurnal": {"h": "111122223333"}, "noduri": {"a": {"status": "aprobat"}}},
        noduri={"a": {"brief": "generează raportul"}},
    )
    rez = competente.invata(R, graf, automat=True, aprobata=False)
    assert rez["tip"] == "negativa" and rez["inregistrari"] == 1
    neg_item = rez["reflectie"]["negative"][0]
    assert neg_item["id"] == "_rulare"
    assert neg_item["sursa"] == "_graf/raspunsuri/_sistem.md"
    assert "figura 3 are axele inversate" in neg_item["conditii"]
    txt = competente.text_negative(competente.negative("Raport fivebar cu figuri"), graf)
    assert "_graf/raspunsuri/_sistem.md" in txt and "figura 3 are axele inversate" in txt

    # Al doilea caz: fără critic de sistem respins, dar cu audit incomplet
    gd2 = tmp_path / "r2" / "_graf"
    gd2.mkdir(parents=True)
    (gd2 / "audit.json").write_text(json.dumps({
        "complet": False, "probleme": ["nodul `a`: lipsește poarta executată"],
    }), encoding="utf-8")
    R2 = types.SimpleNamespace(
        gd=gd2, nume="r2", dir=str(tmp_path / "r2"), memorie=True,
        stare={"sarcina": "Audit fivebar test", "final": "t2", "rezultat_final": False,
               "jurnal": {"h": "444455556666"}, "noduri": {"a": {"status": "aprobat"}}},
        noduri={"a": {"brief": "scrie a"}},
    )
    rez2 = competente.invata(R2, graf, automat=True, aprobata=False)
    n2 = rez2["reflectie"]["negative"][0]
    assert n2["sursa"] == "_graf/audit.json"
    assert "lipsește poarta executată" in n2["conditii"][0]


def test_episoade_comprima_blocat_amonte_si_adauga_pointer_l2(bib):
    _rulare_completa(
        bib, "delta_run", "Planifică celula delta cu 120 pick-uri",
        {"porti": {"status": "esuat", "cauza": "cota"},
         "kin": {"status": "blocat", "cauza": "blocat_amonte"},
         "traj": {"status": "blocat", "cauza": "blocat_amonte"}},
    )
    eps = competente.episoade("Planifică celula delta cu 120 pick-uri")
    txt = competente.text_episoade(eps, graf)
    assert "`porti` (cota)" in txt and "+2 blocate aval" in txt
    assert "`kin`" not in txt and "`traj`" not in txt
    assert "graf.py istoric cauta" in txt


# ---------- istoric: SQLite FTS5 + SQL read-only ----------

def test_istoric_reindex_lista_cauta_citeste_si_sql(m, bib, mem_db, capsys):
    _rulare_completa(
        bib, "fivebar_din", "Calculează ecuațiile dinamice fivebar",
        {"eq": {"status": "esuat", "cauza": "verificare"}, "rap": {"status": "blocat", "cauza": "blocat_amonte"}},
        evenimente=[
            {"t": "10:00:00", "nod": "eq", "ev": "start", "agent": "claude"},
            {"t": "10:01:00", "nod": "eq", "ev": "verificare_picata", "err": "eroare la coloana prc_v2: NaN"},
        ],
        raspunsuri={"eq.critic0.1.md": "MODIFICARI\n- verifică ecuației de constrângere și stabilizarea Baumgarte\n"},
        analiza="## Starea finală\nDinamica fivebar validată.\n",
        retro="# Retro\n## Feedback ignorat\n- niciunul\n",
        rezumat="Verdict: eșec pe prc_v2.\n",
    )

    # Reindex incremental: prima dată indexează, a doua oară 0 reindexări
    db = memorie_log._deschide_istoric(competente.radacini_rulari(), g=graf, doar_citire=False)
    try:
        st2 = memorie_log.sincronizeaza(db, competente.radacini_rulari(), g=graf)
        assert st2["rulari"] == 1 and st2["reindexed"] == 0
    finally:
        db.close()

    # Lista (CLI)
    assert m.cli("istoric", "lista", "--json") == 0
    rows = json.loads(capsys.readouterr().out)
    assert len(rows) == 1 and rows[0]["run_id"] == "fivebar_din" and rows[0]["blocati_aval"] == 1

    # Căutare FTS5 cu diacritice normalizate (ecuatiei -> ecuației) + punctuație brută (prc_v2: NaN)
    hits_diac = memorie_log.cauta("ecuatiei", competente.radacini_rulari(), g=graf)
    assert hits_diac and any(h["sursa"] == "raspunsuri/eq.critic0.1.md" for h in hits_diac)
    hits_punct = memorie_log.cauta("prc_v2: NaN", competente.radacini_rulari(), g=graf)
    assert hits_punct and any(h["sursa_tip"] == "ev" for h in hits_punct)

    # Citire verbatim (document + fereastră evenimente + prefix hash)
    doc = memorie_log.citeste_istoric("fivebar_din", "raspunsuri/eq.critic0.1.md", competente.radacini_rulari(), g=graf)
    assert "Baumgarte" in doc["linii"][1]["text"]
    evs = memorie_log.citeste_istoric("a1b2c3d4", "evenimente", competente.radacini_rulari(), g=graf, de_la=2, pana_la=2)
    assert len(evs["linii"]) == 1 and "prc_v2" in evs["linii"][0]["text"]

    # SQL read-only
    assert m.cli("istoric", "sql", "SELECT run_id, nod, ev FROM evenimente WHERE ev = 'verificare_picata'", "--json") == 0
    res = json.loads(capsys.readouterr().out)
    assert res["randuri"] == [{"run_id": "fivebar_din", "nod": "eq", "ev": "verificare_picata"}]


@pytest.mark.parametrize("bad_sql", [
    "DELETE FROM rulari",
    "INSERT INTO rulari(run_id, dir, gd) VALUES('x','y','z')",
    "UPDATE rulari SET status='reusita'",
    "DROP TABLE rulari",
    "PRAGMA query_only = OFF",
    "PRAGMA table_info(rulari)",
    "ATTACH DATABASE ':memory:' AS hack",
    "SELECT 1; DROP TABLE rulari",
])
def test_istoric_sql_blocheaza_orice_scriere_sau_pragma(bib, mem_db, bad_sql):
    _rulare_completa(bib, "r1", "Sarcina", {"a": {"status": "aprobat"}})
    with pytest.raises(ValueError):
        memorie_log.sql_istoric(bad_sql, competente.radacini_rulari(), g=graf)


def test_istoric_izoleaza_proiectul_inclusiv_la_sql(bib, mem_db):
    p1, _ = _rulare_completa(bib, "proiect_a", "Sarcina secretă alfa", {"a": {"status": "aprobat"}},
                             analiza="Detaliu exclusiv ALFA_UNIC\n")
    p2, _ = _rulare_completa(bib, "proiect_b", "Sarcina secretă beta", {"a": {"status": "aprobat"}},
                             analiza="Detaliu exclusiv BETA_UNIC\n")
    # Izolat pe proiect_a: SQL și FTS5 NU văd proiect_b
    res_a = memorie_log.sql_istoric("SELECT run_id FROM rulari", [p1], g=graf, proiect=p1)
    assert [r["run_id"] for r in res_a["randuri"]] == ["proiect_a"]
    assert memorie_log.cauta("BETA_UNIC", [p1], g=graf, proiect=p1) == []
    assert memorie_log.cauta("ALFA_UNIC", [p1], g=graf, proiect=p1)
    with pytest.raises(ValueError, match="necunoscută"):
        memorie_log.citeste_istoric("proiect_b", "analiza/ANALIZA.md", [p1], g=graf, proiect=p1)
    # Control global: le vede pe ambele
    res_g = memorie_log.sql_istoric("SELECT run_id FROM rulari ORDER BY run_id", [bib / "rulari"], g=graf, proiect=None)
    assert [r["run_id"] for r in res_g["randuri"]] == ["proiect_a", "proiect_b"]


def test_istoric_nu_indexeaza_secrete_sau_date_personale_si_blocheaza_traversal(bib, mem_db, tmp_path):
    secret = "sk-ant-" + "z" * 40
    email = "ion.popescu@firma-reala.ro"
    rdir, gd = _rulare_completa(
        bib, "sec_run", "Sarcina curată", {"a": {"status": "aprobat"}},
        evenimente=[
            {"t": "10:00:00", "nod": "a", "ev": "start", "nota": "eveniment curat ALPHA99"},
            {"t": "10:00:01", "nod": "a", "ev": "eroare", "nota": f"token {secret}"},
        ],
        raspunsuri={
            "a.critic0.1.md": f"MODIFICARI\n- contactează {email}\n",
            "a.critic0.2.md": "APROBAT\n- totul curat OK77\n",
        },
    )
    # Symlink spre fișier privat extern
    privat = tmp_path / "privat.txt"
    privat.write_text("SECRET_EXTERN", encoding="utf-8")
    os.symlink(privat, gd / "raspunsuri" / "link.md")

    rad = competente.radacini_rulari()
    assert memorie_log.cauta("ALPHA99", rad, g=graf)
    assert memorie_log.cauta("OK77", rad, g=graf)
    assert memorie_log.cauta(secret, rad, g=graf) == []
    assert memorie_log.cauta("firma-reala", rad, g=graf) == []
    assert memorie_log.cauta("SECRET_EXTERN", rad, g=graf) == []

    # Citire directă: refuză date personale, symlink și path traversal
    with pytest.raises(ValueError, match="secrete sau date personale"):
        memorie_log.citeste_istoric("sec_run", "raspunsuri/a.critic0.1.md", rad, g=graf)
    with pytest.raises(ValueError):
        memorie_log.citeste_istoric("sec_run", "raspunsuri/link.md", rad, g=graf)
    with pytest.raises(ValueError, match="invalidă"):
        memorie_log.citeste_istoric("sec_run", "../../privat.txt", rad, g=graf)


# ---------- jurnal: căutare L2 în rularea curentă (pentru Meta-Agent) ----------

def test_jurnal_interogheaza_evenimente_peste_fereastra_de_40_fara_sa_scrie_pe_disc(m, tmp_path, capsys):
    evs = [{"t": f"10:00:{i:02d}", "nod": "n1", "ev": "pas", "detaliu": f"pasul_{i}"} for i in range(1, 61)]
    evs[2]["detaliu"] = "CONTRACT_VECHI_CHEMIE_42"  # linia 3: dincolo de ultimele 40
    rdir, gd = _rulare_completa(
        tmp_path, "live", "Rulare lungă", {"n1": {"status": "esuat", "cauza": "max_iter"}},
        evenimente=evs,
        raspunsuri={"n1.critic0.1.md": "MODIFICARI\n- verifică precizia la pasul 3\n"},
        mesaje=[{"t": "10:00:05", "de_la": "n1", "catre": "n2", "cheie": "port", "valoare": 8123}],
    )
    gfile = gd / "graf.yaml"
    gfile.write_text("rulare: {nume: live}\nnoduri: []\n", encoding="utf-8")
    inainte = sorted(str(p.relative_to(gd)) for p in gd.rglob("*"))

    d = memorie_log.descrie_jurnal(gfile, g=graf)
    assert d["evenimente_total"] == 60 and d["mesaje_total"] == 1
    assert any(x["fisier"] == "raspunsuri/n1.critic0.1.md" for x in d["documente"])

    # FTS5 găsește evenimentul din linia 3 (dincolo de fereastra de 40 de linii din brief_meta.md) + mesajul
    hits = memorie_log.cauta_jurnal(gfile, "CONTRACT_VECHI_CHEMIE_42", g=graf)
    assert hits and hits[0]["seq"] == 3
    hits_m = memorie_log.cauta_jurnal(gfile, "8123", g=graf)
    assert hits_m and hits_m[0]["sursa_tip"] == "mesaj"

    # CLI sql + citeste
    assert m.cli("jurnal", "sql", gfile, "SELECT seq, nod FROM evenimente WHERE seq <= 3 ORDER BY seq", "--json") == 0
    sq = json.loads(capsys.readouterr().out)
    assert [r["seq"] for r in sq["randuri"]] == [1, 2, 3]
    assert m.cli("jurnal", "citeste", gfile, "evenimente", "--de-la", "3", "--pana-la", "3", "--json") == 0
    cit = json.loads(capsys.readouterr().out)
    assert "CONTRACT_VECHI_CHEMIE_42" in cit["linii"][0]["text"]

    # Read-only: zero fișiere noi scrise în _graf/ (nu declanșează scriitor_strain)
    dupa = sorted(str(p.relative_to(gd)) for p in gd.rglob("*"))
    assert dupa == inainte

    # SQL periculos respins și pe jurnal
    with pytest.raises(ValueError):
        memorie_log.sql_jurnal(gfile, "DELETE FROM evenimente", g=graf)


def test_sabloanele_expun_uneltele_l2_read_only():
    tpl = graf.SKILL / "templates"
    assert "graf.py istoric" in (tpl / "analist_decizie.md").read_text(encoding="utf-8")
    assert "graf.py jurnal" in (tpl / "brief_meta.md").read_text(encoding="utf-8")
    assert "graf.py istoric" in (tpl / "planner_extra.md").read_text(encoding="utf-8")
