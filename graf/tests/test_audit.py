"""Verificarea automată, straturile 3 și 4 (v0.2.31): auditul deciziilor și documentul de responsabilitate.
Fiecare test prinde un caz rău plauzibil: un fișier schimbat după aprobare, o decizie de rutare fără motiv, o
dependență cu licență necunoscută, un e-mail personal într-o ieșire, o semnătură care nu mai acoperă livrabilul."""
import hashlib
import importlib
import json
import stat

import pytest

import graf

A = {"id": "a", "tip": "mecanic", "brief": "scrie a.txt", "iesiri": ["a.txt"], "verificare": "test -f a.txt"}


@pytest.fixture(autouse=True)
def _cheie_semnatura(tmp_path, monkeypatch):
    """Cheia semnăturii stă în afara rulării; testele o țin într-un fișier temporar, nu în ~/.claude."""
    monkeypatch.setenv("SUPERBORIS_CHEIE_SEMNATURA", str(tmp_path / "cheie" / "semnatura.key"))


def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def audit_json(m):
    return json.loads((m.gd / "audit.json").read_text(encoding="utf-8"))


def resp_json(m):
    return json.loads((m.gd / "responsabilitate.json").read_text(encoding="utf-8"))


# ---------- 3. auditul deciziilor ----------
def test_rularea_scrie_un_audit_complet_in_ordine_cronologica(m):
    m.scrie([A])
    assert m.run() == 0
    a = audit_json(m)
    assert a["complet"] is True and not a["probleme"]
    assert (m.gd / "audit.md").exists()
    t = [x["t"] for x in a["cronologie"]]
    assert t == sorted(t)
    fel = {x["fel"] for x in a["cronologie"]}
    assert {"rutare", "verificare", "aprobare"} <= fel
    start = [x for x in a["cronologie"] if x["fel"] == "rutare" and x["nod"] == "a"][0]
    assert start["agent"] == "slab" and "lanțul mecanic" in start["motiv"]
    poarta = [x for x in a["cronologie"] if x["fel"] == "verificare" and x["nod"] == "a"][0]
    assert poarta["comanda"] == "test -f a.txt" and poarta["exit"] == 0 and "durata" in poarta
    assert poarta["iesiri"] == {"a.txt": sha(m.dir / "a.txt")}
    assert a["noduri"]["a"]["critic"] == "critic: 0"          # nod mecanic cu poartă: fără critic, declarat
    assert m.cli("audit", m.gfile) == 0


def test_un_fisier_schimbat_dupa_aprobare_face_auditul_incomplet(m, capsys):
    m.scrie([A])
    assert m.run() == 0
    (m.dir / "a.txt").write_text("schimbat de mână\n", encoding="utf-8")
    capsys.readouterr()
    assert m.cli("audit", m.gfile) == 1
    out = capsys.readouterr().out
    assert "a.txt" in out and "schimbat după aprobare" in out
    assert audit_json(m)["complet"] is False


def test_o_decizie_de_rutare_fara_motiv_e_semnalata(m, capsys):
    m.scrie([A])
    assert m.run() == 0
    f = m.gd / "log" / "evenimente.jsonl"
    ev = [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines()]
    for e in ev:
        if e["ev"] == "start":
            e.pop("rutare")
    f.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in ev), encoding="utf-8")
    capsys.readouterr()
    assert m.cli("audit", m.gfile) == 1
    assert "fără motiv" in capsys.readouterr().out


def test_un_nod_care_schimba_iesirea_altuia_dupa_aprobare_nu_lasa_rularea_sa_iasa_0(m):
    def b(ctx):
        (ctx.dir / "b.txt").write_text("b\n", encoding="utf-8")
        (ctx.dir / "a.txt").write_text("rescris de b\n", encoding="utf-8")   # nedeclarat în iesiri lui b
    m.fals.builderi["b"] = b
    m.scrie([A, {"id": "b", "tip": "mecanic", "brief": "scrie b.txt", "iesiri": ["b.txt"], "depinde_de": ["a"],
                 "verificare": "test -f b.txt"}])
    assert m.run() == 2
    assert m.ev("audit_incomplet")
    assert any("a.txt" in p for p in audit_json(m)["probleme"])


def test_iesirea_declarata_si_de_nodul_din_aval_poate_fi_rescrisa(m):
    def b(ctx):
        (ctx.dir / "a.txt").write_text("rescris de b, declarat\n", encoding="utf-8")
    m.fals.builderi["b"] = b
    m.scrie([A, {"id": "b", "tip": "mecanic", "brief": "rescrie a.txt", "iesiri": ["a.txt"], "depinde_de": ["a"],
                 "verificare": "test -f a.txt"}])
    assert m.run() == 0
    assert audit_json(m)["complet"] is True


def test_auditul_cuprinde_verdictele_criticilor_aprobarea_umana_si_regulile(m):
    m.scrie([{**A, "critic": 1}], revizie_plan=True, aprobare=True)
    assert m.run() == 3
    assert m.cli("resume", m.gfile) == 0
    a = audit_json(m)
    verdict = [x for x in a["cronologie"] if x["fel"] == "critic" and x["nod"] == "a"]
    assert verdict and verdict[0]["verdict"] == "APROBAT" and verdict[0]["fisier"].endswith("a.critic0.1.md")
    assert [x for x in a["cronologie"] if x["fel"] == "aprobare_umana"]
    assert "reguli" in a and all("sha256" in r for r in a["reguli"])


def test_auditorul_e_alt_agent_decat_builderii_si_scrie_anomaliile(m):
    m.fals.audit = ["ANOMALII\n- predarea de la slab nu are motiv clar\n"]
    m.scrie([A], auditor=True)
    assert m.run() == 0                                   # anomaliile auditorului se raportează, nu blochează
    audit = [a for a, f, n, _ in m.fals.prompturi if f == "audit"]
    builderi = {a for a, f, n, _ in m.fals.prompturi if f == "builder"}
    assert len(audit) == 1 and audit[0] not in builderi
    assert (m.gd / "audit.md").as_posix() in m.brief("_audit.md")
    assert m.ev("auditor", anomalii=True)
    assert "predarea de la slab" in (m.gd / "retro.md").read_text(encoding="utf-8")


# ---------- 4. responsabilitate ----------
def test_responsabilitatea_semnaleaza_licenta_necunoscuta_si_datele_personale(m):
    def b(ctx):
        (ctx.dir / "requirements.txt").write_text("pyyaml\npachet-inexistent-zzz==1.0\n", encoding="utf-8")
        (ctx.dir / "date.txt").write_text("Contact: ion.popescu@gmail.com, tel. 0722 123 456\n"
                                          "Exemplu: test@example.com\n", encoding="utf-8")
    m.fals.builderi["d"] = b
    m.scrie([{"id": "d", "tip": "mecanic", "brief": "R1: dependențele; R2: datele de contact",
              "iesiri": ["requirements.txt", "date.txt"], "verificare": "test -f date.txt"}])
    assert m.run() == 0
    r = resp_json(m)
    liv = {x["fisier"]: x for x in r["livrabile"]}
    assert liv["date.txt"]["sha256"] == sha(m.dir / "date.txt")
    p = liv["date.txt"]["produs_de"]
    assert p["agent"] == "slab" and p["plata"] == "test" and p["furnizor"] == "alfa"
    assert set(liv["date.txt"]["cerinte"]) == {"R1", "R2"} and liv["date.txt"]["dovezi"]
    dep = {d["nume"]: d for d in r["dependente"]}
    assert dep["pachet-inexistent-zzz"]["licenta"] is None and dep["pachet-inexistent-zzz"]["semnalat"]
    assert dep["pyyaml"]["licenta"] and not dep["pyyaml"]["semnalat"]
    gdpr = r["gdpr"]
    assert any(g["fisier"] == "date.txt" and g["fel"] == "e-mail" and g["valoare"] == "io" + "*" * 17 + "om"
               for g in gdpr)
    assert any(g["fel"] == "telefon" for g in gdpr)
    assert not any("example.com" in g["valoare"] for g in gdpr)
    assert r["secrete"] == []
    md = (m.gd / "responsabilitate.md").read_text(encoding="utf-8")
    assert "art. 50" in md and "generat" in md.lower() and "pachet-inexistent-zzz" in md


def test_un_cnp_valid_e_semnalat_unul_invalid_nu(m):
    m.fals.builderi["d"] = lambda ctx: (ctx.dir / "d.txt").write_text(
        "CNP 1800101221144 și 1234567890123\n", encoding="utf-8") and None
    m.scrie([{"id": "d", "tip": "mecanic", "brief": "d", "iesiri": ["d.txt"], "verificare": "test -f d.txt"}])
    assert m.run() == 0
    cnp = [g["valoare"] for g in resp_json(m)["gdpr"] if g["fel"] == "CNP"]
    assert cnp == ["18*********44"]                                      # doar forma mascată; CNP-ul invalid lipsește


def test_semnatura_umana_acopera_hashurile_acceptate(m, capsys):
    m.scrie([A])
    assert m.run() == 0
    assert m.cli("responsabilitate", m.gfile) == 1             # nesemnat: livrarea nu are pe nimeni care răspunde
    assert m.cli("semneaza", m.gfile, "Dan (proprietar)") == 0
    s = json.loads((m.gd / "semnaturi.json").read_text(encoding="utf-8"))[-1]
    assert s["cine"] == "Dan (proprietar)" and s["cand"] and s["hashuri"] == {"a.txt": sha(m.dir / "a.txt")}
    md = (m.gd / "responsabilitate.md").read_text(encoding="utf-8")
    assert "Dan (proprietar)" in md and "rămâne a omului care semnează" in md
    assert m.cli("responsabilitate", m.gfile) == 0
    (m.dir / "a.txt").write_text("altceva\n", encoding="utf-8")
    capsys.readouterr()
    assert m.cli("responsabilitate", m.gfile) == 1
    assert "a.txt" in capsys.readouterr().out


def test_criticul_de_sistem_verifica_documentul_de_responsabilitate(m):
    m.scrie([A], critic_final=True)
    assert m.run() == 0
    assert (m.gd / "responsabilitate.md").as_posix() in m.brief("_sistem.md")



def test_un_rand_al_jurnalului_modificat_dupa_rulare_face_auditul_incomplet(m, capsys):
    m.scrie([A])
    assert m.run() == 0
    f = m.gd / "log" / "evenimente.jsonl"
    linii = f.read_text(encoding="utf-8").splitlines(True)
    k = next(i for i, l in enumerate(linii) if '"ev": "poarta"' in l)
    linii[k] = linii[k].replace('"exit": 0', '"exit": 0, "nota": "adăugat de mână"')   # motivul rămâne, lanțul se rupe
    f.write_text("".join(linii), encoding="utf-8")
    capsys.readouterr()
    assert m.cli("audit", m.gfile) == 1
    assert "jurnalul evenimentelor" in capsys.readouterr().out


# ---------- revizia PR #45 ----------
def test_reluarea_unei_rulari_dinainte_de_audit_nu_iese_cu_2(m):
    """Nodurile aprobate de o versiune fără audit (fără `poarta`, `critic_0`, hash-uri) nu fac auditul incomplet."""
    m.scrie([A, dict(A, id="b", iesiri=["b.txt"], verificare="test -f b.txt", depinde_de=["a"], intrari=["a.txt"])])
    assert m.run() == 0
    f = m.gd / "log" / "evenimente.jsonl"
    ev = [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines()]
    for e in ev:                                                          # ca un jurnal scris de v0.2.32
        e.pop("rutare", None)
        if e["ev"] == "pornire":
            e.pop("audit", None)
        if e["ev"] == "aprobat":
            e.pop("iesiri", None)
    ev = [e for e in ev if e["ev"] not in ("poarta", "critic_0")]
    import graf
    randuri, prev = [], graf.ZERO                                          # lanțul refăcut, ca într-un jurnal real
    for e in ev:
        e["prev"] = prev
        randuri.append(json.dumps(e, ensure_ascii=False))
        prev = graf.hash_rand(randuri[-1])
    f.write_text("".join(r + "\n" for r in randuri), encoding="utf-8")
    st = m.stare()
    st.pop("jurnal", None)
    (m.gd / "stare.json").write_text(json.dumps(st), encoding="utf-8")
    a = importlib.import_module("audit").construieste(graf.Rulare(m.gfile, resume=True, descopera=False, reia=False))
    assert a["complet"], a["probleme"]                                    # înainte: „lanț incomplet”, exit 2
    assert any("dinainte de audit" in x for x in a.get("avertismente", []))


def test_semnatura_e_refuzata_cat_timp_rularea_e_activa(m, capsys):
    m.scrie([A])
    assert m.run() == 0
    st = m.stare()
    st.pop("final", None)
    (m.gd / "stare.json").write_text(json.dumps(st), encoding="utf-8")
    assert m.cli("semneaza", m.gfile, "Dan") != 0                        # înainte: scria în jurnal din alt proces
    assert not (m.gd / "semnaturi.json").exists()


def test_semnatura_nu_scrie_in_jurnal_si_apare_in_audit(m):
    m.scrie([A])
    assert m.run() == 0
    f = m.gd / "log" / "evenimente.jsonl"
    inainte = f.read_bytes()
    assert m.cli("semneaza", m.gfile, "Dan (proprietar)") == 0
    assert f.read_bytes() == inainte                     # lanțul de hash-uri rămâne al rulării
    assert m.cli("audit", m.gfile) == 0
    assert [x for x in audit_json(m)["cronologie"] if x["ev"] == "semnatura" and x["cine"] == "Dan (proprietar)"]


# ---------- revizia a doua a PR #45 ----------
def _jurnal_vechi(m):
    """Jurnalul rulării, rescris ca de o versiune fără audit (fără `poarta`, `critic_0`, hash-uri), cu lanțul refăcut."""
    import graf
    f = m.gd / "log" / "evenimente.jsonl"
    ev = [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines()]
    for e in ev:
        e.pop("rutare", None)
        e.pop("iesiri", None)
        if e["ev"] == "pornire":
            e.pop("audit", None)
    randuri, prev = [], graf.ZERO
    for e in [e for e in ev if e["ev"] not in ("poarta", "critic_0")]:
        e["prev"] = prev
        randuri.append(json.dumps(e, ensure_ascii=False))
        prev = graf.hash_rand(randuri[-1])
    f.write_text("".join(r + "\n" for r in randuri), encoding="utf-8")
    st = m.stare()
    st.pop("jurnal", None)
    (m.gd / "stare.json").write_text(json.dumps(st), encoding="utf-8")


def test_livrabilele_unui_nod_aprobat_dinainte_de_audit_intra_in_responsabilitate_ca_vechi(m):
    m.scrie([A])
    assert m.run() == 0
    _jurnal_vechi(m)
    assert m.cli("responsabilitate", m.gfile) == 1
    liv = {x["fisier"]: x for x in resp_json(m)["livrabile"]}
    assert "a.txt" in liv and liv["a.txt"]["vechi"]                     # înainte: lipsea, semnătura nu-l acoperea
    assert m.cli("semneaza", m.gfile, "Dan") == 0
    s = json.loads((m.gd / "semnaturi.json").read_text(encoding="utf-8"))[-1]
    assert s["hashuri"] == {"a.txt": sha(m.dir / "a.txt")}


def test_semnatura_e_refuzata_in_timpul_unui_resume(m):
    m.scrie([A])
    assert m.run() == 0
    coduri = []
    m.fals.dupa_prompt = lambda ctx: ctx.nod == "b" and ctx.fel == "builder" and coduri.append(m.cli("semneaza", m.gfile, "Dan"))
    m.scrie([A, {"id": "b", "tip": "mecanic", "brief": "scrie b.txt", "iesiri": ["b.txt"], "depinde_de": ["a"],
                 "verificare": "test -f b.txt"}])
    assert m.run("resume") == 0
    assert coduri and coduri[0] != 0                                      # înainte: `final` vechi lăsa semnătura să treacă


def test_auditul_unui_jurnal_mare_e_liniar(m):
    import time
    m.scrie([A])
    assert m.run() == 0
    f = m.gd / "log" / "evenimente.jsonl"
    with open(f, "a", encoding="utf-8") as x:
        for k in range(6000):
            x.write(json.dumps({"t": "2026-11-27T10:00:00", "nod": f"n{k}", "ev": "start", "agent": "slab", "prev": "0"}) + "\n")
    import graf
    R = graf.Rulare(m.gfile, resume=True, descopera=False, reia=False)
    t0 = time.perf_counter()
    importlib.import_module("audit").construieste(R)
    assert time.perf_counter() - t0 < 2.0


def test_o_exceptie_in_auditor_nu_opreste_rularea_fara_retro(m, monkeypatch):
    def cade(R):
        raise RuntimeError("auditorul a căzut")
    monkeypatch.setattr(importlib.import_module("audit"), "ruleaza_auditorul", cade)
    m.scrie([A], auditor=True)
    assert m.run() == 2
    assert (m.gd / "retro.md").exists() and m.ev("audit_eroare")


def test_fara_anomalii_scris_cu_diacritice_nu_e_anomalie(m):
    m.fals.audit = ["**FĂRĂ_ANOMALII**\n"]
    m.scrie([A], auditor=True)
    assert m.run() == 0
    assert m.ev("auditor", anomalii=False)


def test_deciziile_de_verificare_noi_apar_in_cronologie(m):
    m.scrie([A])
    assert m.run() == 0
    m.R.log("a", "mutanti_sariti", motiv="test")
    a = importlib.import_module("audit").construieste(m.R)
    assert [x for x in a["cronologie"] if x["ev"] == "mutanti_sariti"]


def test_criticul_aprobat_trebuie_sa_fie_al_iteratiei_aprobate(m):
    import graf
    m.scrie([{**A, "critic": 1}])
    assert m.run() == 0
    f = m.gd / "log" / "evenimente.jsonl"
    ev = [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines()]
    for e in ev:
        if e["ev"] == "aprobat" and e["nod"] == "a":
            e["iter"] = 2                                 # aprobarea pretinde altă iterație decât verdictul
    randuri, prev = [], graf.ZERO
    for e in ev:
        e["prev"] = prev
        randuri.append(json.dumps(e, ensure_ascii=False))
        prev = graf.hash_rand(randuri[-1])
    f.write_text("".join(r + "\n" for r in randuri), encoding="utf-8")
    st = m.stare()
    st.pop("jurnal", None)
    (m.gd / "stare.json").write_text(json.dumps(st), encoding="utf-8")
    a = importlib.import_module("audit").construieste(graf.Rulare(m.gfile, resume=True, descopera=False, reia=False))
    assert any("iterația aprobată" in p for p in a["probleme"])


def test_codul_de_iesire_al_portii_nu_se_ia_din_textul_comenzii(m):
    m.scrie([dict(A, verificare="test -f a.txt || (exit 1)")])
    assert m.run() == 0
    assert [e["exit"] for e in m.ev("poarta", nod="a")] == [0]          # înainte: 1, luat din comandă


# ---------- revizia a treia a PR #45: semnătura, date personale, markdown, mutanți ----------
def _semnaturi(m):
    return json.loads((m.gd / "semnaturi.json").read_text(encoding="utf-8"))


def _scrie_semnaturi(m, sem):
    (m.gd / "semnaturi.json").write_text(json.dumps(sem), encoding="utf-8")


def _refa_lant(m, ev):
    """Jurnalul rescris din `ev`, cu lanțul de hash-uri refăcut (ca de un agent care falsifică jurnalul)."""
    import graf
    randuri, prev = [], graf.ZERO
    for e in ev:
        e["prev"] = prev
        randuri.append(json.dumps(e, ensure_ascii=False))
        prev = graf.hash_rand(randuri[-1])
    (m.gd / "log" / "evenimente.jsonl").write_text("".join(r + "\n" for r in randuri), encoding="utf-8")
    st = m.stare()
    st.pop("jurnal", None)
    (m.gd / "stare.json").write_text(json.dumps(st), encoding="utf-8")


def _jurnal(m):
    return [json.loads(l) for l in (m.gd / "log" / "evenimente.jsonl").read_text(encoding="utf-8").splitlines()]


def test_o_semnatura_scrisa_de_un_agent_in_folderul_rularii_nu_e_valabila(m):
    m.scrie([A])
    assert m.run() == 0
    _scrie_semnaturi(m, [{"cine": "Cineva Important", "cand": "2026-11-27T10:00:00",
                          "audit_complet": True, "hashuri": {"a.txt": sha(m.dir / "a.txt")}}])
    assert m.cli("responsabilitate", m.gfile) != 0                       # înainte: 0, semnătura falsă era acceptată


def test_semnatura_cu_hmac_stricat_pe_audit_complet_nu_e_valabila(m):
    m.scrie([A])
    assert m.run() == 0
    assert m.cli("semneaza", m.gfile, "Dan") == 0
    assert m.cli("responsabilitate", m.gfile) == 0
    sem = _semnaturi(m)
    sem[-1]["cine"] = "Altcineva"                                        # câmp acoperit de HMAC
    _scrie_semnaturi(m, sem)
    assert audit_json(m)["complet"] is True
    assert m.cli("responsabilitate", m.gfile) != 0
    assert resp_json(m)["semnatura"]["valabila"] is False


def test_cheia_e_in_afara_rularii_cu_permisiuni_0600_si_semnatura_poarta_utilizatorul(m):
    import getpass, os
    m.scrie([A])
    assert m.run() == 0
    assert m.cli("semneaza", m.gfile, "Dan") == 0
    cheie = os.environ["SUPERBORIS_CHEIE_SEMNATURA"]
    assert os.path.getsize(cheie) == 32 and stat.S_IMODE(os.stat(cheie).st_mode) == 0o600
    assert not os.path.abspath(cheie).startswith(str(m.dir))
    s = _semnaturi(m)[-1]
    assert s["utilizator"] == getpass.getuser() and len(s["hmac"]) == 64 and s["audit_sha"] and s["jurnal"]


@pytest.mark.parametrize("cine", ["Dan\nAlt rand", "Dan\rx", "Dan `x`", "Dan | x", "# Titlu", "x" * 81])
def test_numele_semnatarului_cu_caractere_periculoase_e_refuzat(m, cine):
    m.scrie([A])
    assert m.run() == 0
    assert m.cli("semneaza", m.gfile, cine) == 2
    assert not (m.gd / "semnaturi.json").exists()


def test_semnaturi_json_stricat_nu_e_lista_goala(m):
    m.scrie([A])
    assert m.run() == 0
    for stricat in ("{nu e json", json.dumps([{"cine": "Dan"}])):
        (m.gd / "semnaturi.json").write_text(stricat, encoding="utf-8")
        assert m.cli("semneaza", m.gfile, "Dan") != 0                    # înainte: suprascria cu lista nouă
        assert (m.gd / "semnaturi.json").read_text(encoding="utf-8") == stricat
        assert m.cli("responsabilitate", m.gfile) != 0


def test_semnatura_pe_un_jurnal_care_nu_mai_contine_hashul_ancorat_nu_e_valabila(m):
    m.scrie([A])
    assert m.run() == 0
    assert m.cli("semneaza", m.gfile, "Dan") == 0
    ev = _jurnal(m)
    ev[-1]["nota"] = "rescris după semnătură"                           # ultimul rând (cel ancorat) se schimbă
    _refa_lant(m, ev)
    assert m.cli("responsabilitate", m.gfile) != 0
    s = resp_json(m)["semnatura"]
    assert s["valabila"] is False and any("jurnal" in x for x in s["motive"])


def test_semnatura_data_pe_un_audit_incomplet_ramane_nevalabila(m):
    m.scrie([A])
    assert m.run() == 0
    (m.dir / "a.txt").write_text("schimbat\n", encoding="utf-8")        # auditul devine incomplet
    assert m.cli("semneaza", m.gfile, "Dan") == 0
    s = resp_json(m)["semnatura"]
    assert s["valabila"] is False and any("incomplet" in x for x in s["motive"])
    assert _semnaturi(m)[-1]["audit_complet"] is False


def test_o_semnatura_pe_zero_livrabile_nu_e_valabila(m):
    m.scrie([{"id": "z", "tip": "mecanic", "brief": "nimic", "verificare": "true"}])
    assert m.run() == 0
    assert m.cli("semneaza", m.gfile, "Dan") == 0
    assert resp_json(m)["livrabile"] == []
    assert m.cli("responsabilitate", m.gfile) != 0


def test_datele_personale_apar_doar_mascate_cu_fisier_si_linie(m):
    m.fals.builderi["d"] = lambda ctx: (ctx.dir / "d.txt").write_text(
        "prima\nContact ion.popescu@gmail.com, tel 0722 123 456, CNP 1800101221144\n", encoding="utf-8") and None
    m.scrie([{"id": "d", "tip": "mecanic", "brief": "d", "iesiri": ["d.txt"], "verificare": "test -f d.txt"}])
    assert m.run() == 0
    gdpr = resp_json(m)["gdpr"]
    assert gdpr and all(g["fisier"] == "d.txt" and g["linie"] == 2 for g in gdpr)
    brut = (m.gd / "responsabilitate.json").read_text(encoding="utf-8") + (m.gd / "responsabilitate.md").read_text(encoding="utf-8")
    for valoare in ("ion.popescu@gmail.com", "0722 123 456", "1800101221144"):
        assert valoare not in brut
    assert {g["valoare"] for g in gdpr if g["fel"] == "CNP"} == {"18*********44"}


def test_textul_din_jurnal_e_neutralizat_pentru_markdown(m):
    m.scrie([A])
    assert m.run() == 0
    m.R.log("a", "predare", agent="slab", motiv="x\n# Titlu fals `cod`")
    m.R.log("a", "meta_plan", diff="-vechi\n+```\n# alt titlu")
    importlib.import_module("audit").scrie_audit(m.R)
    md = (m.gd / "audit.md").read_text(encoding="utf-8")
    linii = md.splitlines()
    assert "# Titlu fals" in md and not any(l.startswith("# Titlu") for l in linii)
    assert "`cod`" not in md.replace("\\`", "")
    assert not any(l.startswith("+```") for l in linii)                   # fence-ul din diff nu se mai închide


def test_granita_de_audit_lipsa_cu_noduri_aprobate_e_avertizata_in_audit(m):
    m.scrie([A])
    assert m.run() == 0
    _jurnal_vechi(m)
    a = importlib.import_module("audit").construieste(m.R.__class__(m.gfile, resume=True, descopera=False, reia=False))
    assert any("granița de audit lipsește" in x for x in a["avertismente"])
    importlib.import_module("audit").scrie_audit(m.R)
    assert "granița de audit lipsește" in (m.gd / "audit.md").read_text(encoding="utf-8")


def test_nod_aprobat_cu_poarta_picata_face_auditul_incomplet(m):          # M1
    m.scrie([A])
    assert m.run() == 0
    ev = _jurnal(m)
    for e in ev:
        if e["ev"] == "poarta":
            e["ok"] = False
    _refa_lant(m, ev)
    a = importlib.import_module("audit").construieste(m.R.__class__(m.gfile, resume=True, descopera=False, reia=False))
    assert a["complet"] is False and any("poartă trecută" in p for p in a["probleme"])


def test_aprobat_fara_hashurile_iesirilor_e_semnalat_in_lipsa(m):         # M7
    m.scrie([A])
    assert m.run() == 0
    ev = _jurnal(m)
    for e in ev:
        if e["ev"] == "aprobat":
            e.pop("iesiri", None)
    _refa_lant(m, ev)
    a = importlib.import_module("audit").construieste(m.R.__class__(m.gfile, resume=True, descopera=False, reia=False))
    assert "hash-ul ieșirilor la aprobare" in a["noduri"]["a"]["lipsa"] and a["complet"] is False


# ---------- revizia finală a PR #45 ----------
def test_un_hmac_cu_caractere_non_ascii_nu_blocheaza_documentul(m):
    m.scrie([A])
    assert m.run() == 0
    assert m.cli("semneaza", m.gfile, "Dan") == 0
    sem = _semnaturi(m)
    sem[-1]["hmac"] = "é" * 64
    _scrie_semnaturi(m, sem)
    assert m.cli("responsabilitate", m.gfile) == 1          # înainte: TypeError în compare_digest (traceback)
    assert resp_json(m)["semnatura"]["valabila"] is False


def test_o_semnatura_falsa_nu_apare_in_cronologia_auditului(m):
    m.scrie([A])
    assert m.run() == 0
    assert m.cli("semneaza", m.gfile, "Dan") == 0
    sem = _semnaturi(m) + [{**_semnaturi(m)[-1], "cine": "CEO", "hmac": "x" * 64}]
    _scrie_semnaturi(m, sem)
    m.cli("responsabilitate", m.gfile)
    text = (m.gd / "audit.md").read_text(encoding="utf-8")
    assert "Dan" in text and "CEO" not in text


def test_data_semnaturii_nu_injecteaza_un_titlu_in_document(m):
    m.scrie([A])
    assert m.run() == 0
    assert m.cli("semneaza", m.gfile, "Dan") == 0
    sem = _semnaturi(m)
    sem[-1]["cand"] = "x\n# FALS"
    _scrie_semnaturi(m, sem)
    m.cli("responsabilitate", m.gfile)
    assert "\n# FALS" not in (m.gd / "responsabilitate.md").read_text(encoding="utf-8")



# ---------- REPOSITORY_REVIEW.md #2 și #3: aprobarea legată de poartă, ieșirile declarate lipsă ----------
def _audit_dupa(m, schimba):
    """Auditul unei rulări al cărei jurnal e rescris de `schimba(ev)`, cu lanțul refăcut (falsificare consecventă)."""
    import graf
    ev = _jurnal(m)
    schimba(ev)
    _refa_lant(m, ev)
    return importlib.import_module("audit").construieste(graf.Rulare(m.gfile, resume=True, descopera=False, reia=False))


@pytest.mark.parametrize("fel", ["iter", "iesiri"])
def test_aprobarea_trebuie_sa_acopere_ce_a_verificat_poarta(m, fel):
    m.scrie([A])
    assert m.run() == 0

    def schimba(ev):
        for e in ev:
            if e["ev"] == "poarta" and e["nod"] == "a":
                if fel == "iter":
                    e["iter"] = 7                                  # poarta trecută e a altei încercări
                else:
                    e["iesiri"] = {"a.txt": "0" * 64}              # poarta a verificat alți octeți
    a = _audit_dupa(m, schimba)
    assert not a["complet"] and any("poart" in p and "`a`" in p for p in a["probleme"]), a["probleme"]


def test_aprobarea_legata_de_poarta_trece_pe_jurnalul_nemodificat(m):
    m.scrie([A])
    assert m.run() == 0
    a = _audit_dupa(m, lambda ev: None)                            # control: același jurnal, lanț refăcut
    assert a["complet"], a["probleme"]


def test_iesirea_declarata_lipsa_la_aprobare_face_auditul_incomplet(m, monkeypatch):
    # al doilea strat: din 0.8.3 runner-ul pică poarta la o ieșire lipsă (`iesiri_lipsa`, test_poarta_083.py); aici e
    # oprit, ca într-un jurnal scris de o versiune mai veche, iar auditul trebuie să prindă singur aprobarea
    monkeypatch.setattr(graf.Rulare, "iesiri_lipsa", lambda self, n, h: [])

    def builder(ctx):
        (ctx.dir / "a.txt").write_text("ok\n", encoding="utf-8")

    m.fals.builderi["a"] = builder
    m.scrie([dict(A, iesiri=["a.txt", "rezultat.txt"])])          # builderul uită rezultat.txt; verificarea nu-l cere
    assert m.run() != 0                                            # rularea iese cu 0 doar cu audit complet
    assert [e["iesiri"] for e in m.ev("aprobat", nod="a")] and m.ev("aprobat", nod="a")[0]["iesiri"].keys() == {"a.txt"}
    a = audit_json(m)
    assert not a["complet"] and any("rezultat.txt" in p and "`a`" in p for p in a["probleme"]), a["probleme"]


def test_iesirile_prin_folder_sau_tipar_nu_cer_fisiere_anume(m):
    # control: `out/` și `*.log` nu numesc un fișier anume; doar numele întregi se cer la aprobare
    m.scrie([dict(A, iesiri=["a.txt", "out/", "*.log"])])
    assert m.run() == 0
    assert audit_json(m)["complet"]


def test_contributiile_din_afara_buclei_apar_la_livrabil(m):
    m.scrie([A])
    assert m.run() == 0
    (m.gd / "contributii.json").write_text(json.dumps([
        {"fisier": "a.txt", "agent": "slab", "motiv": "D8: a preluat iterația 3"},
        {"fisier": "lipsa.txt", "agent": "slab", "motiv": "greșit"}]), encoding="utf-8")
    m.cli("responsabilitate", m.gfile)
    liv = {x["fisier"]: x for x in resp_json(m)["livrabile"]}
    c = liv["a.txt"]["contributii"]
    assert [(x["agent"], x["motiv"], x["furnizor"]) for x in c] == [("slab", "D8: a preluat iterația 3", "alfa")]
    md = (m.gd / "responsabilitate.md").read_text(encoding="utf-8")
    assert "D8: a preluat iterația 3" in md
    assert "lipsa.txt" in md and "nu e livrabil" in md                 # o intrare pe un fișier greșit nu dispare tăcut


def test_auditul_cere_livrabilele_unui_nod_cu_prefix_subliniere(m, monkeypatch):
    monkeypatch.setattr(graf.Rulare, "iesiri_lipsa", lambda self, n, h: [])  # auditul singur, ca mai sus

    def builder(ctx):
        (ctx.dir / "a.txt").write_text("ok\n", encoding="utf-8")

    nod = dict(A, id="_livrare", iesiri=["a.txt", "rezultat.txt"])
    m.fals.builderi["_livrare"] = builder
    m.scrie([nod])
    assert m.run() == 2
    a = audit_json(m)
    assert not a["complet"]
    assert any("rezultat.txt" in p and "`_livrare`" in p for p in a["probleme"])


def test_criticul_din_aceeasi_familie_e_avertisment_cu_nume_iar_verdictul_efectiv_nu_dubleaza_aprobarea(m):
    """Bancă calc_py, 01.12.2026: audit.md arăta „-: politica.critic_alt_model…” (fără critic), `avertismente` era gol,
    iar `critic_efectiv` apărea ca a doua linie „APROBAT” fără fișier, identică cu `critic_aprobat`."""
    sonnet = {"kind": "shell", "plata": "test", "cmd": "fals", "familie": "anthropic"}
    m.agenti(agenti={"sonnet": sonnet, "opus": sonnet}, rutare={"cod": ["sonnet"], "critic": ["sonnet", "opus", "mediu"]},
             politica={"critic_alt_model": True})
    m.scrie([dict(A, tip="cod", critic=1)])
    assert m.run() == 0
    a = audit_json(m)
    (fam,) = [x for x in a["cronologie"] if x["ev"] == "critic_aceeasi_familie"]
    assert fam["agent"] == "opus" and "sonnet" in fam["motiv"]
    assert any("aceeași familie" in w and "opus" in w and "sonnet" in w for w in a["avertismente"])
    assert sum("aceeași familie" in w for w in a["avertismente"]) == 1          # o pereche, un rând
    md = (m.gd / "audit.md").read_text(encoding="utf-8")
    assert "## Avertismente" in md and "| opus: politica.critic_alt_model" in md
    efectiv = [l for l in md.splitlines() if "| critic |" in l and "verdict efectiv" in l]
    aprobat = [l for l in md.splitlines() if "| critic |" in l and "a.critic0.1.md" in l]
    assert len(efectiv) == 1 and len(aprobat) == 1 and "verdict efectiv" not in aprobat[0]


def test_hash_de_provenienta_nu_se_confunda_cu_telefonul_in_audit():
    import audit
    text = "provenienta:\n  jurnal: " + "c0722123456" + "a" * 53
    assert not audit.gdpr(text, "skill.md")
    assert [g["fel"] for g in audit.gdpr("jurnal: 0722123456", "skill.md")] == ["telefon"]


# sha256(str(k)) reale care, în afara unui câmp de proveniență, treceau drept telefon (k=…) și CNP valid
HASH_TELEFON = "50825d7e9707bb6cb23e0737fd7945c0723096951e89328bf1b8c557282c71dc"
HASH_CNP = "5bc1250104894191a821ea06dc0ca5a4903fea1daa0de83e53d878dbab4428e0"


@pytest.mark.parametrize("text", [json.dumps({"ev": "aprobat", "h": HASH_TELEFON}), f"commit {HASH_CNP}",
                                  f"jurnal: {HASH_CNP}", f"md5 {HASH_TELEFON[:32]} sha1 {HASH_CNP[:40]}"])
def test_hash_hex_complet_nu_e_telefon_sau_cnp_nicaieri(text):
    """Un hash hex de cel puțin 32 de caractere nu e date personale, oriunde stă: nu doar în `jurnal:`."""
    import audit
    assert not audit.gdpr(text, "livrabil.md"), text


def test_hash_hex_nu_ascunde_datele_reale_de_langa_el():
    import audit
    text = f"{HASH_TELEFON} tel 0722 123 456, CNP 1960101123456\n{HASH_CNP}"
    assert sorted(g["fel"] for g in audit.gdpr(text, "x.md")) == ["CNP", "telefon"]
    assert [g["linie"] for g in audit.gdpr(text, "x.md")] == [1, 1]


@pytest.mark.parametrize("prefix", ["0x", "id_", "sha_"])
def test_hash_hex_cu_prefix_lipit_nu_e_date_personale(prefix):
    """`0x<hash>` (jurnale, Ethereum) și `id_<hash>`: prefixul lipit nu împiedică recunoașterea hash-ului."""
    import audit
    assert not audit.gdpr(prefix + HASH_TELEFON, "x.md")
    assert not audit.gdpr(prefix + HASH_CNP, "x.md")
