"""Câte un test pentru fiecare reparație din runda v0.2. Fiecare pică pe codul de dinainte."""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

import graf
from conftest import GRAF, HERDR_REAL

A = {"id": "a", "tip": "cod", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt"}
B = {"id": "b", "tip": "mecanic", "depinde_de": ["a"], "brief": "Scrie b.txt.", "iesiri": ["b.txt"],
     "verificare": "test -f b.txt"}


def mecanic(i, dep=None, **kw):
    return {"id": i, "tip": "mecanic", "brief": f"Scrie {i}.txt.", "iesiri": [f"{i}.txt"],
            "verificare": f"test -f {i}.txt", "depinde_de": [dep] if dep else [], **kw}


# ---------- a. Meta-Agentul păstrează buget pentru eșecuri ----------
def test_a_meta_pastreaza_rezerva_pentru_esecuri(m):
    lant = [mecanic("n1"), mecanic("n2", "n1"), mecanic("n3", "n2"), mecanic("n4", "n3"),
            mecanic("n5", "n4", verificare="false", max_iter=1)]
    m.scrie(lant, meta="mereu", max_meta=4)
    assert m.run() == 2
    # patru noduri aprobate cu noduri în aval, apoi un eșec: eșecul trebuie să ajungă la Meta-Agent
    assert m.ev("meta_start", declansator="nod_esuat"), "bugetul s-a dus pe verificările de rutină"
    assert len(m.ev("meta_start", declansator="nod_aprobat")) == 1  # max_meta 4 − rezerva 3


# ---------- b. criticul vede ce au cerut criticii dinainte ----------
def test_b_criticul_vede_cererile_anterioare(m):
    m.fals.critici["a"] = ["MODIFICARI\n- adaugă antetul XYZ în a.txt\n"]
    m.scrie([A])
    assert m.run() == 0
    assert "adaugă antetul XYZ" in m.brief("a.critic0.2.md")
    assert "adaugă antetul XYZ" not in m.brief("a.critic0.1.md")


# ---------- c. criticul de sistem e din altă familie decât builderii ----------
def test_c_criticul_de_sistem_din_alta_familie_decat_builderii(m):
    m.agenti(rutare={"judecata": ["slab2", "jude"]})   # slab2 e din familia builderului (alfa)
    m.scrie([A], critic_final=True)
    assert m.run() == 0
    assert m.stare()["noduri"]["a"]["agent_final"] == "slab"
    assert m.stare()["critic_sistem"]["agent"] == "jude"


# ---------- d. resume nu transformă un verdict de sistem respins în succes ----------
def test_d_resume_rejudeca_dupa_critic_de_sistem_respins(m):
    m.fals.sistem = ["MODIFICARI\n- lipsește x\n", "MODIFICARI\n- tot lipsește x\n"]
    m.scrie([A], critic_final=True)
    assert m.run() == 2
    assert m.run("resume") == 2
    assert len(m.fals.brieful("sistem", "_sistem")) == 2
    assert "tot lipsește x" in (m.gd / "raspunsuri" / "_sistem.md").read_text(encoding="utf-8")
    assert "lipsește x" in (m.gd / "raspunsuri" / "_sistem.1.md").read_text(encoding="utf-8")   # primul verdict rămâne pe disc


def test_d_resume_dupa_reparatie_ajunge_la_0(m):
    m.fals.sistem = ["MODIFICARI\n- lipsește x\n"]     # a doua oară: APROBAT
    m.scrie([A], critic_final=True)
    assert m.run() == 2
    assert m.run("resume") == 0


# ---------- e. status arată starea reală ----------
def test_e_status_arata_nodul_esuat(m, capsys):
    m.scrie([dict(A, verificare="false", max_iter=1), B])
    assert m.run() == 2
    capsys.readouterr()
    assert m.cli("status", m.gfile) == 0
    linii = {l.split()[0]: l for l in capsys.readouterr().out.splitlines() if l.strip()}
    assert "esuat" in linii["a"] and "iter=1" in linii["a"]
    assert "blocat" in linii["b"]


def test_e_status_nu_schimba_starea_de_pe_disc(m):
    m.scrie([dict(A, verificare="false", max_iter=1)])
    assert m.run() == 2
    inainte = (m.gd / "stare.json").read_text(encoding="utf-8")
    m.cli("status", m.gfile)
    assert (m.gd / "stare.json").read_text(encoding="utf-8") == inainte


# ---------- f. verificarea care depășește timpul e o respingere obișnuită ----------
def test_f_verificarea_cu_timeout_e_respingere(m, monkeypatch):
    import time
    monkeypatch.setattr(graf, "TIMEOUT_VERIFICARE", 0.08)
    # „sleep 30; true”: shell-ul pornește sleep ca proces-copil, care ține deschis pipe-ul de ieșire
    m.scrie([dict(A, verificare="sleep 30; true", max_iter=2)])
    t0 = time.monotonic()
    assert m.run() == 2
    assert time.monotonic() - t0 < 10, "copiii verificării n-au fost opriți odată cu ea"
    assert not m.ev("eroare")
    assert len(m.ev("verificare_picata", nod="a")) == 2
    assert "depășit" in m.brief("a.2.md")


def test_f_tabul_de_echipa_se_elibereaza_si_la_exceptie(m, monkeypatch):
    def bum(self, n):
        raise RuntimeError("bum")
    monkeypatch.setattr(graf.Rulare, "verifica", bum)
    m.scrie([A], echipa=["slab"])
    assert m.run() == 2
    assert m.ev("eroare", nod="a")
    assert m.R.echipa["slab"]["ocupat"] is None


# ---------- g. agentul deja fără cotă la pornire e „epuizat”, nu „tăcut” ----------
def test_g_agent_deja_epuizat_la_pornire(m):
    m.fals.banner["slab"] = "⎿  You've hit your weekly limit · resets Nov 25 at 12pm (Europe/Bucharest)\n"
    m.fals.tacuti = {"slab"}
    m.scrie([A])
    assert m.run() == 0
    assert m.ev("predare", nod="a")[0]["motiv"] == "epuizat"
    assert json.loads((m.skill / "stare_agenti.json").read_text(encoding="utf-8"))["slab"].get("epuizat_pana")


def test_g_mesaj_vechi_de_cota_nu_inseamna_epuizat(m):
    m.fals.banner["slab"] = "Individual quota reached. Resets in 0h2m.\n" + "".join(f"linie {i}\n" for i in range(40))
    m.fals.tacuti = {"slab"}
    m.scrie([A])
    assert m.run() == 0
    assert m.ev("predare", nod="a")[0]["motiv"] == "tacut"


# ---------- h. resume aprobă graful doar după o oprire pentru aprobare ----------
def _planner(m):
    def scrie_plan(ctx):
        (ctx.gd / "graf_nou" / "plan.yaml").write_text(yaml.safe_dump([mecanic("x")], allow_unicode=True), encoding="utf-8")
    m.fals.builderi["plan"] = scrie_plan
    return {"id": "plan", "tip": "planner", "brief": "Construiește graful.", "iesiri": ["_graf/graf_nou/plan.yaml"],
            "max_iter": 1}


def test_h_resume_dupa_esec_nu_sare_peste_aprobare(m):
    plan = _planner(m)
    m.scrie([dict(plan, verificare="false")], aprobare=True)
    assert m.run() == 2                                   # plannerul a eșuat: nimic de aprobat încă
    m.scrie([dict(plan, verificare="true")], aprobare=True)
    assert m.cli("resume", m.gfile) == 3                  # graful nou așteaptă aprobarea
    assert m.stare()["noduri"]["x"]["status"] == "asteapta"
    assert m.cli("resume", m.gfile) == 0                  # abia acum e aprobat
    assert m.stare()["noduri"]["x"]["status"] == "aprobat"


# ---------- i. Meta-Agentul nu poate relua un nod care rulează în alt fir ----------
def test_i_reia_refuza_nodul_care_ruleaza(m):
    m.scrie([A, mecanic("c")])
    R = graf.Rulare(m.gfile)
    R.stare["noduri"]["c"]["status"] = "ruleaza"
    with pytest.raises(ValueError):
        R.aplica_meta([{"actiune": "reia", "nod": "c"}], "a")
    assert R.stare["noduri"]["c"]["status"] == "ruleaza"


def test_i_reia_pe_nodul_care_a_declansat_ramane_permis(m):
    m.scrie([A, B])
    R = graf.Rulare(m.gfile)
    R.stare["noduri"]["a"]["status"] = "coordonare"
    assert R.aplica_meta([{"actiune": "reia", "nod": "a"}], "a") is True
    assert R.stare["noduri"]["a"]["status"] == "asteapta"


def test_i_stergerea_unui_nod_e_raportata_ca_schimbare(m):
    m.scrie([A, mecanic("c")])
    R = graf.Rulare(m.gfile)
    assert R.aplica_meta([{"actiune": "sterge", "nod": "c"}], None) is True
    assert "c" not in R.noduri


# ---------- j. eroarea herdr păstrează motivul ----------
def test_j_eroarea_herdr_pastreaza_motivul(monkeypatch):
    monkeypatch.setattr(graf.subprocess, "run", lambda *a, **k: SimpleNamespace(
        returncode=1, stdout="", stderr="invalid_agent_name: numele începe cu literă mică"))
    args = ["agent", "start", "a-codex-astra-teste-critic1-w19-t11", "--kind", "codex", "--pane", "w19:p11",
            "--timeout", "120000", "--", "--dangerously-bypass-approvals-and-sandbox", "-m", "gpt-6.2-astra",
            "-c", "model_reasoning_effort=high"] + ["--un-flag-foarte-lung-de-umplutura"] * 6
    with pytest.raises(RuntimeError) as e:
        HERDR_REAL(*args)
    assert "invalid_agent_name" in str(e.value)[:200]   # apelanții taie mesajul la 200 de caractere


# ---------- k. verdictul criticului: tolerant la decorații markdown ----------
@pytest.mark.parametrize("text,asteptat", [
    ("APROBAT", True), ("APROBAT\n- observație", True), ("# APROBAT", True), ("**APROBAT**", True),
    ("Verdict: APROBAT cu observații", True), ("\n\n> APROBAT", True), ("`APROBAT`", True),
    ("MODIFICARI\n- x", False), ("**MODIFICĂRI**", False), ("Nu pot aproba: APROBAT ar fi greșit", False),
    ("", False), ("Lucrarea e bună.\nAPROBAT", False)])
def test_k_verdict(text, asteptat):
    assert graf.aprobat(text) is asteptat


def test_k_aprobarea_cu_markdown_nu_e_respingere(m):
    m.fals.critici["a"] = ["**APROBAT**\n- o observație minoră\n"]
    m.scrie([A])
    assert m.run() == 0
    assert m.stare()["noduri"]["a"]["iter"] == 1


# ---------- l. un „gata” scris de un agent rămas de la altă pornire nu păcălește runner-ul ----------
def test_l_gata_de_la_o_pornire_veche_e_ignorat(m):
    vechi = []
    m.fals.tacuti = {"slab", "mediu", "tare"}
    m.fals.dupa_prompt = lambda ctx: vechi.append(ctx.gata) if ctx.agent == "slab" else None
    m.scrie([A])
    assert m.run() == 2                                   # pornirea 1: toți agenții tac

    def orfan(ctx):                                       # pornirea 2: agentul vechi „termină” acum
        if ctx.agent == "slab":
            vechi[0].write_text("GATA\n", encoding="utf-8")
    m.fals.tacuti = {"slab"}
    m.fals.dupa_prompt = orfan
    assert m.run("resume") == 0
    assert not m.ev("verificare_picata")                  # runner-ul nu a luat semnul vechi drept al lui
    assert m.stare()["noduri"]["a"]["agent_final"] == "mediu"


def test_l_starea_se_scrie_atomic(m, monkeypatch):
    m.scrie([A])
    R = graf.Rulare(m.gfile)
    direct, orig = [], Path.write_text

    def spion(self, *a, **k):
        direct.append(self.name)
        return orig(self, *a, **k)
    monkeypatch.setattr(Path, "write_text", spion)
    R.salveaza()
    assert "stare.json" not in direct and "stare_agenti.json" not in direct
    assert json.loads((m.gd / "stare.json").read_text(encoding="utf-8"))["noduri"]["a"]["status"] == "asteapta"


# ---------- m. id-uri de nod valide; `noduri` gol e acceptat ----------
@pytest.mark.parametrize("rau", ["a b", "a~b", "a/b", "a.1", ""])
def test_m_id_de_nod_invalid(m, rau):
    m.scrie([A])
    R = graf.Rulare(m.gfile)
    with pytest.raises(ValueError):
        R.verifica_graf({**R.noduri, rau: dict(A, id=rau)})


def test_m_noduri_gol_e_acceptat(m):
    m.gfile.write_text(f"rulare: {{nume: t, dir: '{m.dir}', echipa: [], critic_final: false, meta: niciodata}}\nnoduri:\n", encoding="utf-8")
    assert graf.Rulare(m.gfile).noduri == {}


# ---------- n. retro: durate, costul Meta-Agentului, avertisment la prea multe reguli ----------
def test_n_retro_are_durate_si_costul_meta(m):
    (m.skill / "templates" / "reguli_planner.md").write_text("".join(f"- regula {i}\n" for i in range(11)), encoding="utf-8")
    m.scrie([A, B], meta="mereu")
    assert m.run() == 0
    retro = (m.gd / "retro.md").read_text(encoding="utf-8")
    import re
    assert re.search(r"\| a \| aprobat \| 1 \| \d+\.\d min \|", retro)                 # durata nodului, ca număr
    assert re.search(r"\| nod_aprobat \| 1 \| continua 1 \| \d+\.\d \|", retro)         # Meta: intervenții, decizii, minute
    assert re.search(r"Total: 1 intervenții, \d+\.\d min", retro)
    assert "`reguli_planner.md`: 11 reguli" in retro


# ---------- o, p. rutarea din agenti.yaml ----------
def _cfg():
    return yaml.safe_load((GRAF / "agenti.yaml").read_text(encoding="utf-8"))


def test_o_lanturile_au_doar_familiile_alese_de_utilizator():
    """Hotărât de utilizator pe 30.11.2026: în lanțuri rămân claude, codex, grok, agy (Gemini) și qwen.
    vibe, opencode și hermes rămân definite, pentru noduri care îi cer explicit cu `agenti: [...]`."""
    cfg = _cfg()
    for tip, lant in cfg["rutare"].items():
        kinds = {cfg["agenti"][a]["kind"] for a in lant}
        assert kinds <= {"claude", "codex", "grok", "agy", "qwen"}, (tip, kinds)
        assert "vibe" not in lant, tip
    assert {"vibe", "grok", "opencode", "hermes"} <= set(cfg["agenti"])
    assert "grok" in cfg["rutare"]["meta"]


def test_o_gemini_si_vibe_sunt_primii_critici_dupa_codex():
    """Hotărât de utilizator pe 24.11.2026, după măsurători: o critică durează în medie 1 min 14 s la codex,
    1 min 01 s la Gemini și sub un minut la vibe."""
    # Claude întâi, hotărât de utilizator pe 27.11.2026 („prefer să fie toate pe claude dacă restul doar stau degeaba”). Criticul e alt model Claude decât builderul; codex, Gemini și qwen rămân rezerve.
    lant = _cfg()["rutare"]["critic"]
    assert lant[:2] == ["claude-sonnet", "claude"]
    assert lant[2:5] == ["codex", "agy-hydrogen", "qwen"]


def test_p_lantul_meta_e_in_ordinea_puterii():
    """Opus 5.5 din Claude-ul utilizatorului primul, apoi codex astra, agy (Gemini), grok. vibe e scos din 30.11.2026."""
    cfg = _cfg()
    assert cfg["rutare"]["meta"] == ["claude-opus-xhigh", "codex-astra", "agy-hydrogen", "grok"]
    opus = cfg["agenti"]["claude-opus-xhigh"]
    assert opus["kind"] == "claude" and "opus" in opus["args"]         # Opus din abonamentul Claude, nu prin agy
    assert "hydrogen" in cfg["agenti"]["agy-hydrogen"]["args"][-1]     # cel mai puternic Gemini din agy


def test_p_claude_e_primul_in_fiecare_lant():
    """Claude întâi, hotărât de utilizator pe 27.11.2026 („prefer să fie toate pe claude dacă restul doar stau degeaba”). Înainte, Claude-ul utilizatorului stătea la urmă; agenții externi rămân acum doar rezervă."""
    cfg = _cfg()
    for tip, lant in cfg["rutare"].items():
        fel = [cfg["agenti"][a]["kind"] == "claude" for a in lant]
        assert fel == sorted(fel, reverse=True), f"lanțul {tip}: un agent extern stă înaintea lui Claude: {lant}"


def test_cand_claude_codex_agy_si_qwen_sunt_epuizati_lucreaza_grok_nu_vibe(m):
    """30.11.2026: vibe nu mai e în lanț. Cu celelalte familii epuizate, nodul îl ia pe grok și nu deschide vibe."""
    import shutil
    shutil.copy(GRAF / "agenti.yaml", m.skill / "agenti.yaml")
    cfg = yaml.safe_load((m.skill / "agenti.yaml").read_text(encoding="utf-8"))
    stare = {a: {"epuizat_pana": "2999-01-01T00:00:00"} for a in cfg["agenti"] if a != "grok"}
    (m.skill / "stare_agenti.json").write_text(json.dumps(stare), encoding="utf-8")
    m.scrie([mecanic("a")])
    assert m.run() == 0
    assert m.stare()["noduri"]["a"]["agent_final"] == "grok"
    assert (m.dir / "a.txt").is_file()
    text = " ".join(" ".join(map(str, a)) for a in m.fals.apeluri)
    assert "vibe" not in text
    assert any(a[0] == "grok" for a in m.fals.prompturi)


def test_cand_si_grok_e_epuizat_nodul_pica_fara_sa_deschida_vibe(m):
    """Control: lanțul nu cade pe vibe nici când grok nu mai poate. Nodul iese eșuat, fără niciun apel către vibe."""
    import shutil
    shutil.copy(GRAF / "agenti.yaml", m.skill / "agenti.yaml")
    cfg = yaml.safe_load((m.skill / "agenti.yaml").read_text(encoding="utf-8"))
    stare = {a: {"epuizat_pana": "2999-01-01T00:00:00"} for a in cfg["agenti"]}
    (m.skill / "stare_agenti.json").write_text(json.dumps(stare), encoding="utf-8")
    m.scrie([mecanic("a")], meta="niciodata")
    assert m.run() == 2
    assert m.stare()["noduri"]["a"]["status"] == "esuat"
    assert not (m.dir / "a.txt").exists()
    text = " ".join(" ".join(map(str, a)) for a in m.fals.apeluri)
    assert "vibe" not in text


# ====================== găsite la revizia de design ======================

# ---------- un nod scos din graf.yaml nu mai ține runner-ul în buclă ----------
def test_nod_scos_din_graf_nu_blocheaza_reluarea(m):
    m.scrie([dict(A, verificare="false", max_iter=1), B])
    assert m.run() == 2
    m.scrie([A])                                          # b a fost scos din plan
    assert m.run("resume") == 0
    assert "b" not in m.stare()["noduri"]


def test_run_fara_descoperirea_modelelor(m):
    m.scrie([A])
    assert graf.Rulare(m.gfile, descopera=False).run() == 0


# ---------- Meta-Agentul fără niciun agent disponibil nu consumă din buget ----------
def test_meta_fara_agent_nu_consuma_bugetul(m):
    m.agenti(rutare={"meta": ["metaa"]})
    m.fals.epuizati = {"metaa"}
    m.scrie([A, B], meta="mereu")
    assert m.run() == 0
    assert m.ev("niciun_agent_disponibil")
    assert m.stare().get("n_meta", 0) == 0


# ---------- textul sarcinii nu e tratat ca șablon ----------
def test_sablonul_nu_inlocuieste_in_textul_sarcinii(m):
    m.scrie([dict(A, brief="Scrie a.txt. Lasă neatins marcajul {{REGULI}} și {{GATA}}.")])
    assert m.run() == 0
    assert "marcajul {{REGULI}} și {{GATA}}" in m.brief("a.1.md")


def test_sarcina_din_yaml_castiga_la_reluare(m):
    m.scrie([dict(A, verificare="false", max_iter=1)], sarcina="sarcina veche")
    assert m.run() == 2
    m.scrie([A], sarcina="sarcina nouă, după discuția cu utilizatorul")
    assert m.run("resume") == 0
    assert m.stare()["sarcina"].startswith("sarcina nouă")


# ---------- aprobarea ține și dacă runner-ul moare între graful nou și oprire ----------
def test_h_repornirea_dupa_graf_nou_tot_cere_aprobare(m):
    m.scrie([dict(_planner(m), verificare="true")], aprobare=True)
    assert m.run() == 3
    plan = yaml.safe_load((m.gd / "plan_efectiv.yaml").read_text(encoding="utf-8"))
    assert "x" in plan and plan["x"]["verificare"] == "test -f x.txt"   # utilizatorul vede planul care va rula
    st = m.stare()
    st.pop("oprire")                                      # ca și cum procesul ar fi murit înainte de oprire
    (m.gd / "stare.json").write_text(json.dumps(st), encoding="utf-8")
    assert m.cli("resume", m.gfile) == 3
    assert m.stare()["noduri"]["x"]["status"] == "asteapta"
    assert m.cli("resume", m.gfile) == 0


# ---------- fiecare încercare are numele ei: istoria nu se suprascrie la reluare ----------
def test_l_istoria_criticilor_ramane_dupa_reluare(m):
    m.fals.critici["a"] = ["MODIFICARI\n- prima obiecție\n"]
    m.scrie([dict(A, max_iter=1)])
    assert m.run() == 2
    assert m.run("resume") == 0
    r = m.gd / "raspunsuri"
    assert (r / "a.critic0.1.md").read_text(encoding="utf-8").startswith("MODIFICARI")
    assert (r / "a.critic0.2.md").read_text(encoding="utf-8").startswith("APROBAT")
    assert (m.gd / "briefs" / "a.1.md").exists() and (m.gd / "briefs" / "a.2.md").exists()
    assert m.stare()["noduri"]["a"]["iter"] == 1          # bugetul de iterații a repornit de la zero


# ---------- după o modificare a Meta-Agentului, o editare în graf.yaml tot ajunge la runner ----------
def _meta_strica_b(m):
    m.fals.meta = [{"decizie": "adapteaza", "motiv": "test", "actiuni": [
        {"actiune": "modifica", "nod": "b", "verificare": "grep -q META b.txt"}]}]
    m.scrie([A, dict(B, max_iter=1)], meta="mereu")
    assert m.run() == 2                                   # verificarea pusă de Meta nu poate trece


def test_editarea_din_yaml_castiga_dupa_o_modificare_meta(m):
    _meta_strica_b(m)
    m.scrie([A, dict(B, max_iter=1, verificare="test -s b.txt")], meta="mereu")   # reparația făcută de mână
    assert m.run("resume") == 0
    assert m.ev("editare_yaml_preluata", nod="b")


def test_modificarea_meta_ramane_cat_timp_yaml_ul_e_neschimbat(m):
    _meta_strica_b(m)
    assert m.run("resume") == 2
    assert m.R.noduri["b"]["verificare"] == "grep -q META b.txt"


# ====================== găsite la proba pe viu ======================

# ---------- un tab abia creat poate să nu fie încă la prompt: pornirea agentului se reîncearcă ----------
def _agent_cu_pornire_herdr(m, monkeypatch, erori):
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    m.agenti(agenti={"lent": {"kind": "grok", "plata": "test", "familie": "zeta", "args": []}},
             rutare={"cod": ["lent", "slab"]})
    m.fals.erori_start["lent"] = erori
    m.scrie([A])
    return m.run()


def test_pornirea_agentului_se_reincearca_cand_shell_ul_nu_e_gata(m, monkeypatch):
    assert _agent_cu_pornire_herdr(m, monkeypatch, ["agent_pane_busy", "agent_pane_busy"]) == 0
    assert not m.ev("pornire_esuata")
    assert m.stare()["noduri"]["a"]["agent_final"] == "lent"


DIALOG = "Update available · 0.171.0 → 0.172.0\n› 1. Update now (runs `sh -c ...`)\n  2. Skip\n  enter continue · esc skip"


def test_dialogul_de_actualizare_de_la_pornire_e_sarit_cu_esc(m, monkeypatch):
    """Pe viu (24.11.2026): codex a pornit în dialogul „Update available”; herdr a răspuns agent_not_ready, runner-ul
    a repornit agentul cu același nume și a primit agent_name_taken, iar nodul a trecut la alt agent."""
    m.fals.banner["lent"] = DIALOG
    assert _agent_cu_pornire_herdr(m, monkeypatch, ["agent_not_ready"]) == 0
    assert m.fals.taste[0] == ("lent", "esc") and ("lent", "enter") not in m.fals.taste
    assert m.ev("actualizare_sarita", agent="lent") and not m.ev("pornire_esuata")
    assert m.stare()["noduri"]["a"]["agent_final"] == "lent"


def test_agentul_blocat_intr_un_dialog_necunoscut_nu_e_repornit_peste_el_insusi(m, monkeypatch):
    m.fals.banner["lent"] = "Alege un model:\n› 1. unu\n  2. doi"
    assert _agent_cu_pornire_herdr(m, monkeypatch, ["agent_not_ready"]) == 0
    e = m.ev("pornire_esuata", nod="a")[0]
    assert "blocat la pornire" in e["err"] and "Alege un model" in e["err"] and "agent_name_taken" not in e["err"]
    assert m.fals.taste == [] and m.stare()["noduri"]["a"]["agent_final"] == "slab"


def test_esc_nu_se_trimite_intr_un_dialog_care_doar_seamana(m, monkeypatch):
    m.fals.banner["lent"] = "Trust this workspace?\n  enter continue · esc skip"
    assert _agent_cu_pornire_herdr(m, monkeypatch, ["agent_not_ready"]) == 0
    assert m.fals.taste == [] and m.stare()["noduri"]["a"]["agent_final"] == "slab"


def test_agentul_care_iese_singur_din_blocaj_e_folosit(m, monkeypatch):
    """agent_not_ready fără dialog rămas pe ecran: agentul ajunge la prompt în timpul așteptării."""
    orig = m.fals._apel

    def apel(a):
        if a[:2] == ("agent", "wait"):
            m.fals.panouri[a[2]]["blocat"] = False
        return orig(a)

    monkeypatch.setattr(m.fals, "_apel", apel)
    assert _agent_cu_pornire_herdr(m, monkeypatch, ["agent_not_ready"]) == 0
    assert not m.ev("pornire_esuata") and m.stare()["noduri"]["a"]["agent_final"] == "lent"


def test_pornirea_care_tot_esueaza_trece_la_agentul_urmator(m, monkeypatch):
    assert _agent_cu_pornire_herdr(m, monkeypatch, ["agent_pane_busy"] * 3) == 0
    assert m.ev("pornire_esuata", nod="a") and m.stare()["noduri"]["a"]["agent_final"] == "slab"


def test_alta_eroare_de_pornire_nu_se_reincearca(m, monkeypatch):
    assert _agent_cu_pornire_herdr(m, monkeypatch, ["invalid_agent_name"]) == 0
    assert m.stare()["noduri"]["a"]["agent_final"] == "slab" and m.fals.erori_start["lent"] == []


# ---------- sarcina nu se retrimite niciodată (skill-ul oficial herdr, 26.11.2026) ----------
def test_promptul_pierdut_nu_se_retrimite_iar_sarcina_se_preda(m):
    """Skill-ul oficial herdr: un prompt care nu pare să fi ajuns nu se trimite din nou orbește. Agentul care n-a
    lucrat deloc e „tăcut”, iar sarcina trece la următorul din lanț."""
    m.fals.pierd_primul = {"slab"}
    m.scrie([dict(A, critic=0)])
    assert m.run() == 0
    assert m.fals.brieful("builder", "a") == ["a.1.md"]          # slab l-a pierdut; „mediu” l-a primit la predare
    assert [(e["de_la"], e["motiv"]) for e in m.ev("predare")] == [("slab", "tacut")]
    assert m.stare()["noduri"]["a"]["agent_final"] == "mediu"


def test_agentul_care_n_a_lucrat_deloc_nu_primeste_nici_ghiontul(m):
    """Așteptarea e chemată direct, într-un singur fir: ceasul virtual e comun tuturor firelor."""
    m.fals.pierd_primul = {"slab"}
    m.scrie([dict(A, critic=0)])
    R = graf.Rulare(m.gfile)
    pane, _ = R.porneste("slab", "slab · a")
    brief, gata = R.scrie_brief("a", 1, 1, ""), R.semn("a.1")
    R.trimite(pane, "slab", f"Citește și execută integral sarcina din {brief}.")   # agentul îl pierde
    t0 = m.ceas.time()
    assert R.asteapta(pane, "slab", gata, 0)[0] == "tacut"
    assert 90 <= m.ceas.time() - t0 < 120                    # nicio retrimitere la 20 s, niciun ghiont la 90 s
    assert m.fals.comenzi == []


def test_ecranul_de_pornire_care_se_misca_nu_tine_loc_de_lucru(m):
    """Pe viu (24.11.2026): ecranul lui grok se mai mișca după pornire. Când herdr îl vede idle și n-a fost văzut
    lucrând, e tăcut, oricât s-ar mișca ecranul; nu primește ghiontul, care e doar pentru cine a lucrat."""
    m.fals.pierd_primul, m.fals.ecran_miscator = {"slab"}, {"slab"}
    m.fals.stare_agent["slab"] = "idle"
    m.scrie([dict(A, critic=0)])
    R = graf.Rulare(m.gfile)
    pane, _ = R.porneste("slab", "slab · a")
    brief, gata = R.scrie_brief("a", 1, 1, ""), R.semn("a.1")
    R.trimite(pane, "slab", f"Citește și execută integral sarcina din {brief}.")
    assert R.asteapta(pane, "slab", gata, 0)[0] == "tacut"
    assert m.fals.comenzi == []


def test_agentul_vazut_lucrand_primeste_un_singur_ghiont_fara_sarcina(m):
    m.fals.tacuti = {"slab"}
    m.scrie([dict(A, critic=0)])
    R = graf.Rulare(m.gfile)
    pane, _ = R.porneste("slab", "slab · a")
    brief, gata = R.scrie_brief("a", 1, 1, ""), R.semn("a.1")
    R.trimite(pane, "slab", f"Citește și execută integral sarcina din {brief}.")
    citiri, orig = [0], m.fals._apel

    def apel(a):                                            # ecranul se mișcă la primele citiri: a lucrat
        if a[:2] == ("pane", "read") and citiri[0] < 3:
            citiri[0] += 1
            m.fals.panouri[pane]["text"] += "lucrez..."
        return orig(a)

    m.fals._apel = apel
    assert R.asteapta(pane, "slab", gata, 0)[0] == "tacut"
    assert len(m.fals.comenzi) == 1 and "creează fișierul" in m.fals.comenzi[0][1]
    assert str(brief) not in m.fals.comenzi[0][1]             # ghiontul nu retrimite sarcina


# ====================== găsite la revizia adversarială a ramurii ======================

# ---------- plan_efectiv.yaml există mereu și spune ce rulează acum ----------
def test_plan_efectiv_exista_si_fara_meta(m):
    m.scrie([dict(A, verificare="false", max_iter=1)])
    assert m.run() == 2
    assert "a" in yaml.safe_load((m.gd / "plan_efectiv.yaml").read_text(encoding="utf-8"))


def test_plan_efectiv_urmeaza_rescrierea_meta_si_apoi_editarea_din_yaml(m):
    _meta_strica_b(m)
    assert yaml.safe_load((m.gd / "plan_efectiv.yaml").read_text(encoding="utf-8"))["b"]["verificare"] == "grep -q META b.txt"
    m.scrie([A, dict(B, max_iter=1, verificare="test -s b.txt")], meta="mereu")
    assert m.run("resume") == 0
    assert yaml.safe_load((m.gd / "plan_efectiv.yaml").read_text(encoding="utf-8"))["b"]["verificare"] == "test -s b.txt"


def test_nod_rescris_de_meta_si_apoi_scos_din_yaml_dispare(m):
    _meta_strica_b(m)
    m.scrie([A], meta="mereu")                             # b a fost scos din plan
    assert m.run("resume") == 0
    assert "b" not in m.stare()["noduri"] and "b" not in m.R.noduri


def test_editarea_unui_nod_deja_aprobat_nu_e_anuntata_ca_preluata(m):
    m.fals.meta = [{"decizie": "adapteaza", "motiv": "test", "actiuni": [
        {"actiune": "modifica", "nod": "b", "verificare": "test -s b.txt"}]}]
    m.scrie([A, B], meta="mereu")
    assert m.run() == 0
    m.scrie([A, dict(B, verificare="grep -q altceva b.txt")], meta="mereu")
    assert m.run("resume") == 0                            # nodul aprobat nu se reia
    assert m.ev("editare_yaml_nod_aprobat", nod="b") and not m.ev("editare_yaml_preluata")


def test_numarul_pornirii_creste_si_la_un_run_nou(m):
    m.scrie([A])
    assert m.run() == 0 and m.stare()["porniri"] == 1
    assert m.run() == 0 and m.stare()["porniri"] == 2      # `run` din nou: stare nouă, dar alt număr de pornire


def test_i_imparte_refuza_nodul_care_ruleaza(m):
    m.scrie([A, mecanic("c")])
    R = graf.Rulare(m.gfile)
    R.stare["noduri"]["c"]["status"] = "ruleaza"
    with pytest.raises(ValueError):
        R.aplica_meta([{"actiune": "imparte", "nod": "c", "noduri": [mecanic("c1")]}], "a")
    assert "c1" not in R.noduri and R.stare["noduri"]["c"]["status"] == "ruleaza"


def test_e_valideaza_si_arata_nu_schimba_starea(m):
    m.scrie([dict(A, verificare="false", max_iter=1), B])
    assert m.run() == 2
    frag = m.gd / "graf_nou" / "a.yaml"
    frag.write_text(yaml.safe_dump([mecanic("z")]), encoding="utf-8")
    inainte = (m.gd / "stare.json").read_text(encoding="utf-8")
    assert m.cli("valideaza", frag) == 0
    assert m.cli("arata", m.gfile) == 0
    assert (m.gd / "stare.json").read_text(encoding="utf-8") == inainte


def test_l_semnul_vechi_al_criticului_de_sistem_e_ignorat(m):
    vechi = []
    m.fals.tacuti = {"jude", "tare", "mediu"}              # pornirea 1: niciun critic de sistem nu răspunde
    m.fals.dupa_prompt = lambda ctx: vechi.append(ctx.gata) if (ctx.fel, ctx.agent) == ("sistem", "jude") else None
    m.scrie([mecanic("n1")], critic_final=True)
    assert m.run() == 2

    def orfan(ctx):                                       # pornirea 2: agentul vechi „termină” abia acum
        if (ctx.fel, ctx.agent) == ("sistem", "jude"):
            vechi[0].write_text("GATA\n", encoding="utf-8")
    m.fals.tacuti, m.fals.dupa_prompt = {"jude"}, orfan
    assert m.run("resume") == 0
    cs = m.stare()["critic_sistem"]
    assert (cs["agent"], cs["aprobat"]) == ("tare", True)


def test_l_doua_rulari_pot_salva_in_acelasi_timp(m):
    m.scrie([A])
    R1, R2 = graf.Rulare(m.gfile), graf.Rulare(m.gfile)
    import threading
    erori = []

    def salveaza(R):
        try:
            for _ in range(300):
                R.salveaza()
        except Exception as e:
            erori.append(repr(e))
    fire = [threading.Thread(target=salveaza, args=(R,)) for R in (R1, R2)]
    [f.start() for f in fire]
    [f.join() for f in fire]
    assert not erori
    assert not [f.name for f in m.skill.iterdir() if f.name.endswith(".tmp")]


def test_g_mesajul_vechi_de_cota_fara_ora_de_reset_ocoleste_agentul_doar_30_de_minute(m):
    import datetime as dt
    m.fals.banner["slab"] = "request was rate limited by server\n"
    m.fals.tacuti = {"slab"}
    m.scrie([A])
    assert m.run() == 0
    pana = dt.datetime.fromisoformat(json.loads((m.skill / "stare_agenti.json").read_text(encoding="utf-8"))["slab"]["epuizat_pana"])
    assert dt.timedelta(minutes=20) < pana - dt.datetime.now() < dt.timedelta(minutes=40)


# ---------- căi herdr pe care agenții de test simpli nu le ating ----------
def test_tabul_de_echipa_e_refolosit_si_contextul_golit_intre_noduri(m):
    m.agenti(agenti={"slab": {"kind": "shell", "plata": "test", "cmd": "fals", "familie": "alfa", "reset": "/clear"}})
    m.scrie([mecanic("n1"), mecanic("n2", "n1")], echipa=["slab"])
    assert m.run() == 0
    assert [t["label"] for t in m.fals.taburi.values()] == ["slab"]      # un singur tab, cel de echipă
    assert ("slab", "/clear") in m.fals.comenzi and m.ev("context_golit", nod="n2")


def test_agentul_blocat_e_predat_dupa_doua_minute(m):
    m.fals.stare_agent["slab"] = "blocked"
    m.fals.tacuti = {"slab"}
    m.scrie([A])
    assert m.run() == 0
    assert m.ev("predare", nod="a")[0]["motiv"] == "blocat"


# ====================== găsite de recenzenți externi (24.11.2026) ======================

# ---------- verdictul criticului de sistem ține doar pentru graful pe care l-a judecat ----------
def _sistem(m):
    return len(m.fals.brieful("sistem", "_sistem"))


def test_nod_adaugat_dupa_verdictul_final_e_judecat_si_el(m):
    m.scrie([A], critic_final=True)
    assert m.run() == 0 and _sistem(m) == 1
    m.scrie([A, B], critic_final=True)                # utilizatorul adaugă un nod și reia rularea
    m.fals.sistem = ["MODIFICARI\n- b.txt nu respectă cerința\n"]
    assert m.run("resume") == 2                       # aprobarea veche nu acoperă nodul nou
    assert _sistem(m) == 2 and (m.dir / "b.txt").exists()


def test_reluarea_fara_nicio_schimbare_nu_mai_cheama_criticul_de_sistem(m):
    m.scrie([A, B], critic_final=True)
    assert m.run() == 0
    assert m.run("resume") == 0 and _sistem(m) == 1


@pytest.mark.parametrize("schimbare", ["nod editat", "nod scos"])
def test_orice_schimbare_a_grafului_cere_un_verdict_nou(m, schimbare):
    m.scrie([A, B], critic_final=True)
    assert m.run() == 0
    m.scrie([dict(A, brief="Scrie a.txt, cu antet."), B] if schimbare == "nod editat" else [A], critic_final=True)
    assert m.run("resume") == 0 and _sistem(m) == 2


def test_sarcina_schimbata_cere_un_verdict_nou(m):
    m.scrie([A], critic_final=True, sarcina="Fă a.txt.")
    assert m.run() == 0
    m.scrie([A], critic_final=True, sarcina="Fă a.txt și un raport complet.")   # criticul judecase față de sarcina veche
    assert m.run("resume") == 0 and _sistem(m) == 2


def test_retro_nu_arata_ca_valabil_un_verdict_care_nu_mai_acopera_graful(m):
    m.scrie([A], critic_final=True)
    assert m.run() == 0
    assert "→ APROBAT" in (m.gd / "retro.md").read_text(encoding="utf-8")
    m.scrie([A, dict(B, verificare="false", max_iter=1)], critic_final=True)    # nod nou, care eșuează
    assert m.run("resume") == 2
    retro = (m.gd / "retro.md").read_text(encoding="utf-8")
    assert "→ APROBAT" not in retro and "nu mai acoperă graful" in retro


def test_nod_refacut_cu_aceeasi_definitie_cere_un_verdict_nou(m):
    m.scrie([A], critic_final=True)
    assert m.run() == 0
    s = m.stare()
    s["noduri"]["a"].update(status="asteapta", iter=0)  # nod pus de mână la refăcut, fără nicio editare în graf.yaml
    (m.gd / "stare.json").write_text(json.dumps(s), encoding="utf-8")
    assert m.run("resume") == 0 and _sistem(m) == 2


def test_starea_veche_fara_amprenta_grafului_e_rejudecata(m):
    m.scrie([A], critic_final=True)
    assert m.run() == 0
    s = m.stare()
    s["critic_sistem"].pop("graf")                    # rulare încheiată cu o versiune dinainte de 0.2.1
    (m.gd / "stare.json").write_text(json.dumps(s), encoding="utf-8")
    assert m.run("resume") == 0 and _sistem(m) == 2


# ---------- `permite_api: false` scris în rulare exclude și excepția din agenti.yaml ----------
@pytest.mark.parametrize("permite,asteptat", [(None, "platit"), (False, "slab"), (True, "platit")])
def test_permite_api_fals_scris_explicit_exclude_si_exceptia(m, permite, asteptat):
    m.agenti(agenti={"platit": {"kind": "shell", "plata": "api", "permis_explicit": "da", "cmd": "fals", "familie": "alfa"}},
             rutare={"mecanic": ["platit", "slab"]})
    m.scrie([mecanic("a")], **({} if permite is None else {"permite_api": permite}))
    assert m.run() == 0
    assert m.stare()["noduri"]["a"]["agent_final"] == asteptat


def test_o_echipa_implicita_are_doar_familiile_alese(m):
    """Fără `rulare.echipa`, runner-ul deschide doar taburile agenților rămași în lanțuri (26.11.2026: fără grok și
    opencode). Altfel ar sta deschise taburi care nu mai primesc nicio sarcină (revizia independentă a PR #35)."""
    rulare = {"nume": "t", "dir": str(m.dir), "critic_final": False, "meta": "niciodata"}
    nod = {"id": "a", "tip": "mecanic", "brief": "x", "iesiri": ["a.txt"], "verificare": "true"}
    m.gfile.write_text(yaml.safe_dump({"rulare": rulare, "noduri": [nod]}, allow_unicode=True), encoding="utf-8")
    assert graf.Rulare(m.gfile).echipa_cfg == ["claude-sonnet", "claude"]   # Claude întâi, hotărât de utilizator pe 27.11.2026 („prefer să fie toate pe claude dacă restul doar stau degeaba”).
