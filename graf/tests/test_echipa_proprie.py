"""Runner-ul refolosește doar taburile de echipă deschise de el. Găsit pe viu (24.11.2026): două rulări în
același spațiu herdr își luau una alteia taburile, iar un tab „codex” al utilizatorului a fost preluat și golit."""
import json
import subprocess
import sys
import threading


import graf

A = {"id": "a", "tip": "mecanic", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt"}
CU_RESET = {"kind": "shell", "plata": "test", "cmd": "fals", "familie": "alfa", "reset": "/clear"}


def etichete(m):
    return sorted(t["label"] for t in m.fals.taburi.values())


def test_un_tab_cu_acelasi_nume_care_nu_e_al_runnerului_nu_e_atins(m):
    m.agenti(agenti={"slab": CU_RESET})
    strain = m.fals("tab", "create", "--workspace", "wT", "--label", "slab", "--cwd", "/acasa")   # sesiunea omului
    pane = m.fals.panouri[strain["root_pane"]["pane_id"]]
    m.scrie([A], echipa=["slab"])
    assert m.run() == 0
    assert not m.ev("preluat") and m.R.echipa["slab"]["tab"] != strain["tab"]["tab_id"]
    assert pane["text"] == "" and not pane.get("primit") and m.fals.comenzi == []   # niciun prompt, nicio golire
    assert etichete(m) == ["slab", "slab · t"]             # echipa și-a deschis tabul ei, cu numele rulării


def test_doua_rulari_in_acelasi_spatiu_au_echipe_separate(m, tmp_path):
    tab_altei, pane = m.tab_echipa("slab", dir_=tmp_path / "alta_rulare")   # ținut de o rulare care lucrează (proces viu)
    m.scrie([A], echipa=["slab"])
    assert m.run() == 0
    assert m.R.echipa["slab"]["tab"] != tab_altei and not m.ev("preluat")
    assert not m.fals.panouri[pane].get("primit")


def test_taburile_unei_rulari_incheiate_sunt_refolosite_si_golite(m, tmp_path):
    incheiat = subprocess.Popen([sys.executable, "-c", "pass"])
    incheiat.wait()
    m.agenti(agenti={"slab": CU_RESET})
    tab, _ = m.tab_echipa("slab", dir_=tmp_path / "rulare_veche", pid=incheiat.pid)
    m.scrie([A], echipa=["slab"])
    assert m.run() == 0
    assert m.R.echipa["slab"]["tab"] == tab and m.ev("preluat", agent="slab")
    assert m.fals.comenzi == [("slab", "/clear")]
    assert json.loads((m.skill / "echipe.json").read_text(encoding="utf-8"))[tab]["dir"] == str(m.dir)   # de acum e al acestei rulări


def test_doua_rulari_pornite_deodata_nu_iau_acelasi_tab_ramas_liber(m, tmp_path):
    incheiat = subprocess.Popen([sys.executable, "-c", "pass"])
    incheiat.wait()
    m.agenti(agenti={"slab": CU_RESET})   # un tab fără comandă de golire nu se refolosește, deci nu e de împărțit
    tab, _ = m.tab_echipa("slab", dir_=tmp_path / "rulare_veche", pid=incheiat.pid)
    rulari = []
    for nume in ("unu", "doi"):
        d = tmp_path / nume / "_graf"
        d.mkdir(parents=True)
        # sandbox pornit nu refolosește un tab din alt folder; proba de cursă e pe opt-out
        (d / "graf.yaml").write_text(
            f"rulare: {{nume: {nume}, echipa: [slab], meta: niciodata, critic_final: false, sandbox: false}}\n"
            "noduri: []\n", encoding="utf-8")
        rulari.append(graf.Rulare(d / "graf.yaml"))
    fire = [threading.Thread(target=R.formeaza_echipa) for R in rulari]
    for f in fire:
        f.start()
    for f in fire:
        f.join()
    taburi = [R.echipa["slab"]["tab"] for R in rulari]
    assert len(set(taburi)) == 2 and taburi.count(tab) == 1


def test_tabul_de_echipa_ramas_fara_agent_e_inlocuit(m):    # agentul lipsă se vede la golire (fără reset, tabul vechi nici nu se refolosește)
    m.agenti(agenti={"slab": CU_RESET})
    tab, pane = m.tab_echipa("slab")
    m.fals.morti = {pane}
    m.scrie([A], echipa=["slab"])
    assert m.run() == 0
    assert not m.ev("eroare") and "slab" not in m.R.nu_pornesc      # nodul nu cade, agentul nu e scos din joc
    assert m.stare()["noduri"]["a"]["agent_final"] == "slab" and m.ev("tab_fara_agent", agent="slab")
    assert tab not in [e["tab"] for e in m.R.echipa.values()]


# ---------- agentul a ieșit din tab: a rămas shell-ul (văzut pe viu, 24.11.2026, la agy) ----------
TUI = {"kind": "vibe", "lansare": "tui", "exe": "fals", "plata": "test", "familie": "zeta", "asteapta_pornire": 1,
       "reset": "/clear"}


def test_agentul_iesit_in_timpul_sarcinii_e_predat_pe_loc_si_nimic_nu_ajunge_in_shell(m):
    """Pe viu: agy a ieșit în timpul analizei; runner-ul i-a scris mai departe, iar shell-ul a executat ghiontul
    („zsh: command not found: Dacă”). Predarea a venit abia după 4–8 minute de tăcere."""
    m.agenti(agenti={"tui1": TUI}, rutare={"mecanic": ["tui1", "slab"]})
    m.fals.tacuti = {"tui1"}

    def iese(ctx):                                          # primește sarcina și cade imediat
        if ctx.agent == "tui1":
            m.fals.iesiti.add(next(p for p, v in m.fals.panouri.items() if v is ctx.pane))

    m.fals.dupa_prompt = iese
    t0 = m.ceas.time()
    m.scrie([A])
    R = graf.Rulare(m.gfile)
    pane, tab = R.porneste("tui1", "tui1 · a")
    brief, gata = R.scrie_brief("a", 1, 1, ""), R.semn("a.1")
    R.trimite(pane, "tui1", f"Citește și execută integral sarcina din {brief}.")
    assert R.asteapta(pane, "tui1", gata, 0, brief)[0] == "inchis"
    assert m.ceas.time() - t0 < 30 and m.fals.in_shell == []


def test_nodul_trece_la_alt_agent_cand_agentul_iese(m):
    m.agenti(agenti={"tui1": TUI}, rutare={"mecanic": ["tui1", "slab"]})
    m.fals.tacuti = {"tui1"}
    m.fals.dupa_prompt = lambda ctx: ctx.agent == "tui1" and m.fals.iesiti.add(
        next(p for p, v in m.fals.panouri.items() if v is ctx.pane))
    m.scrie([A])
    assert m.run() == 0
    assert [(e["de_la"], e["motiv"]) for e in m.ev("predare")] == [("tui1", "inchis")]
    assert m.stare()["noduri"]["a"]["agent_final"] == "slab" and m.fals.in_shell == []


def test_tabul_de_echipa_din_care_agentul_a_iesit_nu_primeste_nimic(m):
    """Pe viu: taburile `agy` și `codex` preluate la o reluare aveau doar shell-ul în ele."""
    m.agenti(agenti={"tui1": TUI}, rutare={"mecanic": ["tui1", "slab"]})
    tab, pane = m.tab_echipa("tui1")
    m.fals.iesiti = {pane}
    m.scrie([A], echipa=["tui1"])
    assert m.run() == 0
    assert m.fals.in_shell == [] and m.ev("tab_fara_agent", agent="tui1")
    assert m.stare()["noduri"]["a"]["agent_final"] == "tui1"            # agentul lucrează într-un tab nou


def test_verificari_terminale_simultane(m, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor

    m.scrie([])
    r = graf.Rulare(m.gfile)
    r.echipa = {a: {"pane": a, "tab": a, "ocupat": None} for a in ("slab", "mediu")}
    sincron = threading.Barrier(2, timeout=3)

    def stare(pane, agent):
        assert r.echipa[agent]["ocupat"] == agent
        sincron.wait()
        return "idle"

    monkeypatch.setattr(r, "status_pane", stare)
    with ThreadPoolExecutor(2) as pool:
        rezultate = list(pool.map(lambda a: r.ia_tab_echipa(a, a), ("slab", "mediu")))
    assert rezultate == [("slab", "slab"), ("mediu", "mediu")]
