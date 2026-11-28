"""v0.2.32: lanțul de hash-uri din evenimente.jsonl (`graf.py lant`), ocuparea agenților și lanțul critic din retro,
fereastra `recente` a penalizării (rutarea după rezultatele recente)."""
import json

import graf

A = {"id": "a", "tip": "cod", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt"}
B = {"id": "b", "tip": "mecanic", "depinde_de": ["a"], "intrari": ["a.txt"], "brief": "Scrie b.txt.",
     "iesiri": ["b.txt"], "verificare": "test -f b.txt"}


def jurnal(m):
    return m.gd / "log" / "evenimente.jsonl"


def rescrie(m, linii):
    jurnal(m).write_text("".join(l + "\n" for l in linii), encoding="utf-8")


# ---------- lanțul de hash-uri ----------
def test_rularea_lasa_un_lant_intreg_si_ancora_in_stare(m):
    m.scrie([A, B])
    assert m.run() == 0
    linii = graf.randuri_jurnal(jurnal(m))
    assert json.loads(linii[0])["prev"] == graf.ZERO
    assert all(json.loads(l)["prev"] == graf.hash_rand(p) for p, l in zip(linii, linii[1:]))
    ancora = m.stare()["jurnal"]
    assert 0 < ancora["linii"] <= len(linii) and ancora["h"] == graf.hash_rand(linii[ancora["linii"] - 1])
    assert m.cli("lant", m.gfile) == 0


def test_lant_prinde_randul_modificat_sters_inserat_si_coada_taiata(m):
    m.scrie([A, B])
    assert m.run() == 0
    linii = graf.randuri_jurnal(jurnal(m))
    k = len(linii) // 2
    modificat = linii[:k] + [linii[k].replace('"ev": "', '"ev": "x', 1)] + linii[k + 1:]
    for stricat in (modificat, linii[:k] + linii[k + 1:], linii[:k] + ['{"t": "x", "ev": "fals"}'] + linii[k:],
                    linii[:3]):
        rescrie(m, stricat)
        assert m.cli("lant", m.gfile) == 1, stricat[-1]
    rescrie(m, linii)
    assert m.cli("lant", m.gfile) == 0  # perturbarea, întoarsă: lanțul e iar întreg


def test_jurnalul_vechi_fara_prev_se_continua_si_reluarea_nu_rupe_lantul(m):
    vechi = ['{"t": "2026-11-01T10:00:00", "nod": "_graf", "ev": "pornire"}',
             '{"t": "2026-11-01T10:00:01", "nod": "a", "ev": "start", "agent": "slab"}']
    jurnal(m).parent.mkdir(parents=True, exist_ok=True)
    rescrie(m, vechi)
    m.scrie([A])
    assert m.run() == 0
    linii = graf.randuri_jurnal(jurnal(m))
    assert linii[:2] == vechi and json.loads(linii[2])["prev"] == graf.hash_rand(vechi[1])
    m.scrie([A, B])
    assert m.run("resume") == 0  # alt obiect Rulare: capătul lanțului se recitește de pe disc
    ok, mesaj = graf.verifica_lant(jurnal(m), m.stare()["jurnal"])
    assert ok and "2 vechi" in mesaj, mesaj


def test_separatorul_unicode_din_text_nu_rupe_lantul(m):
    m.scrie([A])
    assert m.run() == 0
    m.R.log("a", "nota", text="rând altul\x85gata")  # splitlines() ar rupe aici rândul în trei
    assert m.cli("lant", m.gfile) == 0


def test_brieful_meta_nu_primeste_hashurile(m):
    m.scrie([A])
    assert m.run() == 0
    linie = graf.randuri_jurnal(jurnal(m))[-1]
    import re
    assert '"prev"' in linie and '"prev"' not in re.sub(r', "prev": "[0-9a-f]{64}"', "", linie)


# ---------- ocupare și lanț critic ----------
def ev(t, nume, **kw):
    return {"t": f"2026-11-27T10:{t:05.2f}".replace(".", ":"), "ev": nume, **kw}


def test_ocupare_reuneste_turele_pe_agent_si_sare_peste_opririle_dintre_porniri():
    E = [ev(0, "pornire"),
         ev(10, "tura", agent="x", sec=600),   # x: 10:00–10:10
         ev(12, "tura", agent="x", sec=300),   # x: 10:07–10:12, se suprapune: x a lucrat 12 min, nu 15
         ev(12, "tura", agent="y", sec=120),   # y: 10:10–10:12
         ev(40, "pornire"),                    # 28 min de oprire: nu intră în fereastră
         ev(45, "tura", agent="y", sec=180)]   # y: 10:42–10:45
    o = graf.ocupare(E)
    assert round(o["agenti"]["x"]["minute"], 6) == 12 and o["agenti"]["x"]["ture"] == 2
    assert round(o["agenti"]["y"]["minute"], 6) == 5
    assert round(o["fereastra"], 6) == 15 and round(o["minute_activ"], 6) == 15


def test_lant_critic_e_drumul_cel_mai_lung_prin_depinde_de():
    noduri = {"a": {}, "b": {"depinde_de": ["a"]}, "c": {"depinde_de": ["a"]}, "d": {"depinde_de": ["b", "c"]}}
    assert graf.lant_critic(noduri, {"a": 2, "b": 10, "c": 3, "d": 1}) == (13, ["a", "b", "d"])
    assert graf.lant_critic(noduri, {"a": 2, "b": 1, "c": 3, "d": 1}) == (6, ["a", "c", "d"])  # perturbare
    assert graf.lant_critic({"a": {"depinde_de": ["b"]}, "b": {"depinde_de": ["a"]}}, {"a": 1, "b": 1})[0] <= 2


def test_rularea_logheaza_turele_si_retro_are_ocuparea(m):
    m.scrie([A, B])
    assert m.run() == 0
    ture = m.ev("tura")
    assert {e["agent"] for e in ture} >= {"slab", "mediu"} and all(e["rez"] == "gata" for e in ture)
    retro = (m.gd / "retro.md").read_text(encoding="utf-8")
    assert "## Ocupare" in retro and "Lanțul critic: a → b" in retro and "| slab |" in retro


# ---------- penalizarea pe fereastra recentă ----------
def rulare_goala(sa):
    R = graf.Rulare.__new__(graf.Rulare)
    R.sa = sa
    return R


def test_agentul_indreptat_nu_ramane_penalizat_pe_viata():
    sa = {}
    for k in ["respins_de_critic"] * 6 + ["aprobate"] * 3:
        graf.Rulare.aplica_delta(sa, ("stat", "x", "cod", k))
    assert sa["x"]["stat"]["cod"] == {"respins_de_critic": 6, "aprobate": 3}  # contoarele de o viață: 6 din 9 rele
    assert sa["x"]["recente"]["cod"] == [0] * 6 + [1] * 3
    assert rulare_goala(sa).penalizare("x", "cod") == 1  # 6 din ultimele 9 rele: tot penalizat
    for _ in range(4):
        graf.Rulare.aplica_delta(sa, ("stat", "x", "cod", "aprobate"))
    assert len(sa["x"]["recente"]["cod"]) == 10
    assert rulare_goala(sa).penalizare("x", "cod") == 0  # ultimele 10: 3 rele, 7 bune


def test_fara_fereastra_decid_contoarele_vechi_iar_predarile_nu_intra_in_ea():
    vechi = {"x": {"stat": {"cod": {"verificari_picate": 3, "aprobate": 1}}}}
    assert rulare_goala(vechi).penalizare("x", "cod") == 1
    graf.Rulare.aplica_delta(vechi, ("stat", "x", "cod", "predari"))
    assert "recente" not in vechi["x"]


def test_nodurile_esuate_intra_in_fereastra_ca_in_contoarele_vechi():
    # revizia PR #43: 8 noduri căzute și 3 aprobări dădeau 0 cu fereastra, 1 cu contoarele de dinainte
    sa = {}
    for k in ["esuate"] * 8 + ["aprobate"] * 3:
        graf.Rulare.aplica_delta(sa, ("stat", "x", "cod", k))
    assert rulare_goala(sa).penalizare("x", "cod") == 1
    for _ in range(7):
        graf.Rulare.aplica_delta(sa, ("stat", "x", "cod", "aprobate"))
    assert rulare_goala(sa).penalizare("x", "cod") == 0  # perturbare: ultimele 10 sunt aprobate


def test_verdictul_ocuparii_desparte_dependentele_de_timpul_pierdut_in_noduri():
    def t(minut):
        return f"2026-11-27T10:{minut:02d}:00"

    def rul(lucru_c):
        R = graf.Rulare.__new__(graf.Rulare)
        R.noduri = {"a": {}, "b": {"depinde_de": ["a"]}, "c": {}}
        E = [{"t": t(0), "ev": "start", "nod": "a"}, {"t": t(10), "ev": "tura", "nod": "a", "agent": "x", "sec": 600},
             {"t": t(10), "ev": "aprobat", "nod": "a"}, {"t": t(10), "ev": "start", "nod": "b"},
             {"t": t(15), "ev": "tura", "nod": "b", "agent": "y", "sec": 300}, {"t": t(15), "ev": "aprobat", "nod": "b"},
             {"t": t(0), "ev": "start", "nod": "c"},
             {"t": t(40), "ev": "tura", "nod": "c~critic0", "agent": "z", "sec": lucru_c * 60},
             {"t": t(40), "ev": "aprobat", "nod": "c"}]
        return "\n".join(R.retro_ocupare(E))

    assert "Lanțul critic: c = 40.0 min" in rul(2)
    assert "doar 2.0 din 40.0 min" in rul(2)             # nodul lung, agentul aproape mereu oprit
    assert "așteptarea vine din dependențe" in rul(35)   # perturbare: agentul a lucrat aproape tot nodul
    assert "| z | 1 | 35.0 | 88% |" in rul(35)



def test_durata_nodului_din_lantul_critic_nu_numara_oprirea_dintre_porniri():
    # revizia PR #43: nod pornit, runner oprit 3 ore, `resume`; lanțul critic ieșea 185 min la o fereastră de 10
    R = graf.Rulare.__new__(graf.Rulare)
    R.noduri = {"a": {}}
    E = [{"t": "2026-11-27T10:00:00", "ev": "pornire", "nod": "_graf"},
         {"t": "2026-11-27T10:00:00", "ev": "start", "nod": "a"},
         {"t": "2026-11-27T10:05:00", "ev": "tura", "nod": "a", "agent": "x", "sec": 300},
         {"t": "2026-11-27T13:00:00", "ev": "pornire", "nod": "_graf"},
         {"t": "2026-11-27T13:00:00", "ev": "start", "nod": "a"},
         {"t": "2026-11-27T13:05:00", "ev": "tura", "nod": "a", "agent": "x", "sec": 300},
         {"t": "2026-11-27T13:05:00", "ev": "aprobat", "nod": "a"}]
    text = "\n".join(R.retro_ocupare(E))
    assert "Fereastra de lucru 10.0 min" in text and "Lanțul critic: a = 10.0 min" in text, text


def test_randul_scris_pe_jumatate_la_o_oprire_bruscă_nu_strica_reluarea(m):
    m.scrie([A])
    assert m.run() == 0
    with open(jurnal(m), "a", encoding="utf-8") as f:
        f.write('{"t": "2026-11-27T10:00:00", "nod": "a", "ev": "st')  # runner omorât în mijlocul scrierii
    assert m.cli("lant", m.gfile) == 1  # coada ruptă se raportează, nu trece drept întreagă
    m.scrie([A, B])
    assert m.run("resume") == 0
    linii = graf.randuri_jurnal(jurnal(m))
    rupt = [i for i, l in enumerate(linii) if l.endswith('"ev": "st')]
    assert len(rupt) == 1 and json.loads(linii[rupt[0] + 1])["prev"] == graf.hash_rand(linii[rupt[0]])
    ok, mesaj = graf.verifica_lant(jurnal(m), m.stare()["jurnal"])
    assert ok and "1 rând rupt" in mesaj, mesaj
    assert "## Ocupare" in (m.gd / "retro.md").read_text(encoding="utf-8")  # retro-ul citește peste rândul rupt


def test_retro_si_meta_citesc_jurnalul_cu_separatori_unicode(m):
    m.scrie([A])
    assert m.run() == 0
    m.R.log("a", "nota", text="rând\u2028altul")
    m.R.retro()  # cu splitlines(), json.loads pica pe jumătatea de rând
    assert "## Ocupare" in (m.gd / "retro.md").read_text(encoding="utf-8")


# ---------- revizia PR #43, runda 2 ----------
def test_nodul_cazut_cu_eroare_se_inchide_in_lantul_critic():
    R = graf.Rulare.__new__(graf.Rulare)
    R.noduri = {"a": {}, "b": {}}
    E = [{"t": "2026-11-27T10:00:00", "ev": "pornire", "nod": "_graf"},
         {"t": "2026-11-27T10:00:00", "ev": "start", "nod": "a"},
         {"t": "2026-11-27T10:01:00", "ev": "eroare", "nod": "a"},
         {"t": "2026-11-27T10:00:00", "ev": "start", "nod": "b"},
         {"t": "2026-11-27T10:20:00", "ev": "tura", "nod": "b", "agent": "x", "sec": 1200},
         {"t": "2026-11-27T10:20:00", "ev": "aprobat", "nod": "b"},
         {"t": "2026-11-27T13:59:00", "ev": "asteapta_aprobare", "nod": "_graf"},  # fără `eroare`: `a` ar ține 239 min
         {"t": "2026-11-27T14:00:00", "ev": "pornire", "nod": "_graf"}]
    text = "\n".join(R.retro_ocupare(E))
    assert "Lanțul critic: b = 20.0 min" in text, text


def test_jurnalul_fara_niciun_prev_nu_e_declarat_intreg(m):
    m.scrie([A])
    assert m.run() == 0
    linii = [json.dumps({k: v for k, v in json.loads(l).items() if k != "prev"}, ensure_ascii=False)
             for l in graf.randuri_jurnal(jurnal(m))]
    rescrie(m, linii)
    (m.gd / "stare.json").unlink()
    ok, mesaj = graf.verifica_lant(jurnal(m))
    assert not ok and "fără lanț" in mesaj, mesaj
    assert m.cli("lant", m.gfile) == 1


def test_lant_cu_stare_stricata_iese_cu_1_si_mesaj(m, capsys):
    m.scrie([A])
    assert m.run() == 0
    for stricat in ("{nu e json", '{"jurnal": "x"}', "[1, 2]"):
        (m.gd / "stare.json").write_text(stricat, encoding="utf-8")
        assert m.cli("lant", m.gfile) == 1, stricat
        assert "stare.json" in capsys.readouterr().out


def test_evenimentele_fara_t_sau_ev_si_ora_care_merge_inapoi_nu_strica_ocuparea(m):
    m.scrie([A])
    assert m.run() == 0
    with open(jurnal(m), "a", encoding="utf-8") as f:
        f.write('{"nod": "a"}\n')
    assert all("t" in e and "ev" in e for e in graf.evenimente_jurnal(jurnal(m)))
    R = graf.Rulare.__new__(graf.Rulare)
    R.noduri = {"a": {}}
    E = [{"t": "2026-11-27T10:00:00", "ev": "start", "nod": "a"},  # ora de iarnă: verdictul „înaintea” startului
         {"t": "2026-11-27T09:30:00", "ev": "tura", "nod": "a", "agent": "x", "sec": 60},
         {"t": "2026-11-27T09:30:00", "ev": "aprobat", "nod": "a"}]
    assert "Lanțul critic: a = 0.0 min" in "\n".join(R.retro_ocupare(E))


def test_reluarea_nu_sterge_dovada_cozii_taiate(m):
    # REPOSITORY_REVIEW.md #1: prima scriere a reluării refăcea ancora din jurnalul de pe disc, iar salvarea o
    # suprascria pe cea veche; coada tăiată înainte de `resume` trecea apoi drept lanț întreg
    m.scrie([A])
    assert m.run() == 0
    linii = graf.randuri_jurnal(jurnal(m))
    rescrie(m, linii[:3])                                    # coada tăiată după ultima salvare
    assert m.cli("lant", m.gfile) == 1
    m.scrie([A, B])
    m.run("resume")
    assert m.cli("lant", m.gfile) == 1                       # dovada rămâne după reluare
    rupt = m.stare()["jurnal_rupt"]
    assert len(rupt) == 1 and rupt[0]["ancora"]["linii"] == len(linii) and "tăiată" in rupt[0]["mesaj"]
    ev = graf.evenimente_jurnal(jurnal(m))
    assert any(e["ev"] == "jurnal_rupt" for e in ev)         # și în jurnal, la reluare
    audit = json.loads((m.gd / "audit.json").read_text(encoding="utf-8"))
    assert not audit["complet"] and any("la reluarea din" in p for p in audit["probleme"])


def test_reluarea_dupa_o_oprire_bruscă_nu_e_jurnal_rupt(m):
    # control: rândurile scrise după ultima salvare (runner omorât) lasă ancora validă; nu e o tăiere
    m.scrie([A])
    assert m.run() == 0
    with open(jurnal(m), "a", encoding="utf-8") as f:
        f.write('{"t": "2026-11-27T10:00:00", "nod": "a", "ev": "st')
    m.scrie([A, B])
    assert m.run("resume") == 0
    assert "jurnal_rupt" not in m.stare()
