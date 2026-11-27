"""Cerute de utilizator pe 27.11.2026, după comparația cu condițiile unui orchestrator care învață:
- Meta-Agentul nu își mai schimbă singur regulile de bază: implicit (`max_reguli_meta: 0`) tot ce propune așteaptă în
  `_graf/reguli_propuse.md`, iar `graf.py reguli_propuse` le arată și le acceptă sau le respinge, una câte una;
- la finalul unei rulări, utilizatorul dă o notă (1–5) și o frază: `graf.py nota`, care o păstrează în stare,
  în `note_rulari.jsonl` (lângă stare_agenti.json) și, dacă e cazul, în registrul invatare."""
import json
from pathlib import Path

import pytest

import graf

A = {"id": "a", "tip": "mecanic", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt", "critic": 0}
R1 = "Capturile de ecran se fac după ce fonturile s-au încărcat complet."
R2 = "Un fișier CSV exportat declară separatorul zecimal în antet."


@pytest.fixture(autouse=True)
def fara_registru(monkeypatch):
    monkeypatch.setattr(graf, "_invatare", lambda: None)


def reguli(m, rol="builder"):
    return (m.skill / "templates" / f"reguli_{rol}.md").read_text(encoding="utf-8")


# ---------- regulile Meta doar prin aprobare ----------
def test_implicit_meta_nu_scrie_nicio_regula_de_baza(m):
    m.scrie([A])
    R = graf.Rulare(m.gfile, reia=False)
    inainte = reguli(m)
    R.regula_meta("builder", R1, "a")
    assert reguli(m) == inainte                                    # înainte: se scria direct (doza era 2)
    assert R1 in (m.gd / "reguli_propuse.md").read_text(encoding="utf-8")


def test_reguli_propuse_le_listeaza_numerotate(m, capsys):
    m.scrie([A])
    R = graf.Rulare(m.gfile, reia=False)
    R.regula_meta("builder", R1, "a")
    R.regula_meta("critic", R2, "a")
    assert m.cli("reguli_propuse", m.gfile) == 0
    out = capsys.readouterr().out
    assert "1. [builder]" in out and R1 in out and "2. [critic]" in out and R2 in out


def test_acceptarea_muta_regula_in_fisierul_rolului_si_respingerea_o_scoate(m):
    m.scrie([A])
    R = graf.Rulare(m.gfile, reia=False)
    R.regula_meta("builder", R1, "a")
    R.regula_meta("critic", R2, "a")
    inainte_c = reguli(m, "critic")
    assert m.cli("reguli_propuse", m.gfile, "--accepta", "1", "--respinge", "2") == 0
    assert R1 in reguli(m) and "aprobată" in reguli(m).splitlines()[-1]
    assert reguli(m, "critic") == inainte_c                         # respinsa nu ajunge în briefuri
    assert (m.gd / "reguli_propuse.md").read_text(encoding="utf-8").strip() == ""
    jurnal = [json.loads(l) for l in (m.gd / "reguli_propuse.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [(j["decizie"], j["rol"]) for j in jurnal] == [("acceptata", "builder"), ("respinsa", "critic")]


def test_un_numar_inexistent_nu_schimba_nimic(m):
    m.scrie([A])
    R = graf.Rulare(m.gfile, reia=False)
    R.regula_meta("builder", R1, "a")
    inainte = (m.gd / "reguli_propuse.md").read_text(encoding="utf-8")
    assert m.cli("reguli_propuse", m.gfile, "--accepta", "7") == 2
    assert (m.gd / "reguli_propuse.md").read_text(encoding="utf-8") == inainte and R1 not in reguli(m)


# ---------- nota utilizatorului ----------
def test_nota_se_pastreaza_in_stare_si_in_istoricul_notelor(m):
    m.scrie([A])
    assert m.run() == 0
    assert m.cli("nota", m.gfile, "4", "bun, dar prea lent pentru un HTML simplu") == 0
    # în fișierul ei: stare.json îl rescrie runner-ul din memorie, deci nota ar dispărea la următorul `salveaza`
    assert json.loads((m.gd / "nota.json").read_text(encoding="utf-8"))["nota"] == 4
    note = [json.loads(l) for l in (m.skill / "note_rulari.jsonl").read_text(encoding="utf-8").splitlines()]
    assert note[-1]["nota"] == 4 and note[-1]["rulare"] == "t" and "prea lent" in note[-1]["fraza"]
    assert note[-1]["versiune"]                                     # versiunea superboris la care s-a dat nota


@pytest.mark.parametrize("gresit", ["0", "6", "patru", "3.5"])
def test_nota_in_afara_intervalului_e_refuzata(m, gresit):
    m.scrie([A])
    assert m.run() == 0
    assert m.cli("nota", m.gfile, gresit) == 2
    assert not (m.skill / "note_rulari.jsonl").exists()


def test_retro_cere_nota(m):
    m.scrie([A])
    assert m.run() == 0
    retro = (m.gd / "retro.md").read_text(encoding="utf-8")
    assert "## Nota ta" in retro and "graf.py nota" in retro


# ---------- un nod aprobat, oprit în timpul pasului Meta, nu se reia la resume (văzut pe viu în patrulater_html) ----------
B = {"id": "b", "tip": "mecanic", "brief": "Scrie b.txt.", "iesiri": ["b.txt"], "verificare": "test -f b.txt",
     "critic": 0, "depinde_de": ["a"], "intrari": ["a.txt"]}


def test_aprobarea_e_pe_disc_inainte_de_pasul_meta(m, monkeypatch):
    vazut = {}

    def meta(self, declansator, nid, text):
        vazut[declansator] = json.loads((m.gd / "stare.json").read_text(encoding="utf-8"))["noduri"][nid]
        return False
    monkeypatch.setattr(graf.Rulare, "meta", meta)
    m.scrie([A, B], meta="mereu")
    assert m.run() == 0
    assert vazut["nod_aprobat"].get("aprobat_in_asteptare", {}).get("agent")   # înainte: nimic pe disc


def test_resume_nu_reia_nodul_aprobat_ramas_in_coordonare(m):
    m.scrie([A, B])
    assert m.run() == 0
    st = json.loads((m.gd / "stare.json").read_text(encoding="utf-8"))
    st["noduri"]["a"].update(status="coordonare", aprobat_in_asteptare={"agent": "slab", "final": "x"})
    st["noduri"]["b"].update(status="asteapta", iter=0)
    (m.gd / "stare.json").write_text(json.dumps(st), encoding="utf-8")
    porniri = len(m.ev("start", nod="a"))
    assert m.run("resume") == 0
    assert len(m.ev("start", nod="a")) == porniri                    # înainte: nodul a pornea din nou
    assert m.stare()["noduri"]["a"]["status"] == "aprobat" and m.stare()["noduri"]["b"]["status"] == "aprobat"


def test_nodul_reprogramat_de_meta_pierde_marcajul_de_aprobare(m, monkeypatch):
    def meta(self, declansator, nid, text):
        if declansator == "nod_aprobat":
            self.stare["noduri"][nid]["status"] = "asteapta"          # Meta reia chiar acest nod
            self.oprire_meta = True
        return True
    monkeypatch.setattr(graf.Rulare, "meta", meta)
    m.scrie([dict(A, max_iter=1), B], meta="mereu")
    R = graf.Rulare(m.gfile)
    n = R.noduri["a"]
    R.stare["noduri"]["a"].update(iter=0, status="ruleaza")          # cum îl pornește dispecerul
    R.nod("a")                                                       # aprobat → Meta îl reia → rămâne „asteapta”
    assert not [e for e in m.ev() if e["ev"] == "tranzitie_nepermisa"]  # a trecut prin `coordonare`
    assert R.stare["noduri"]["a"]["status"] == "asteapta"
    assert "aprobat_in_asteptare" not in R.stare["noduri"]["a"]       # altfel un resume l-ar da drept aprobat


def test_aceeasi_propunere_nu_se_scrie_de_doua_ori(m):
    m.scrie([A])
    R = graf.Rulare(m.gfile, reia=False)
    R.regula_meta("builder", R1, "a")
    R.regula_meta("builder", R1, "b")                              # înainte: apărea de două ori în reguli_propuse.md
    assert (m.gd / "reguli_propuse.md").read_text(encoding="utf-8").count(R1) == 1


def test_un_rol_necunoscut_nu_lasa_reguli_scrise_pe_jumatate(m):
    """Revizia PR #38 unificat: un rol necunoscut în mijlocul listei ieșea cu 2 după ce regulile dinainte fuseseră
    deja scrise, iar propunerile rămâneau, deci o nouă comandă le dubla."""
    m.scrie([A])
    R = graf.Rulare(m.gfile, reia=False)
    R.regula_meta("builder", R1, "a")
    with open(m.gd / "reguli_propuse.md", "a", encoding="utf-8") as f:
        f.write("- [inventat] O regulă pentru un rol care nu există. _(meta, 2026-11-27, t)_\n")
    inainte = reguli(m)
    assert m.cli("reguli_propuse", m.gfile, "--accepta", "1", "--accepta", "2") == 2
    assert reguli(m) == inainte and R1 in (m.gd / "reguli_propuse.md").read_text(encoding="utf-8")


def test_regula_meta_pe_mai_multe_randuri_ramane_o_singura_propunere(m):
    m.scrie([A])
    R = graf.Rulare(m.gfile, reia=False)
    R.regula_meta("builder", "linia unu\n  linia doi", "a")
    propuse = (m.gd / "reguli_propuse.md").read_text(encoding="utf-8").splitlines()
    assert len(propuse) == 1 and "linia unu linia doi" in propuse[0]       # înainte: rândul 2 era „format necunoscut”


def test_reguli_propuse_si_runnerul_scriu_sub_acelasi_lacat_de_fisier(m, monkeypatch):
    """Între procese, _LACAT_REGULI (threading) nu apără nimic: comanda și runner-ul folosesc un lacăt pe fișier."""
    m.scrie([A])
    R = graf.Rulare(m.gfile, reia=False)
    R.regula_meta("builder", R1, "a")
    vazut = []
    real = graf.lacat_fisier
    monkeypatch.setattr(graf, "lacat_fisier", lambda f, **kw: vazut.append(Path(f).name) or real(f, **kw))
    R.regula_meta("critic", R2, "a")
    assert m.cli("reguli_propuse", m.gfile, "--respinge", "1") == 0
    assert vazut == ["reguli_propuse.md.lock", "reguli_propuse.md.lock"]


def test_lacatul_ocupat_nu_tine_firele_runnerului_si_nu_arunca(m, monkeypatch):
    """Revizia 5: lacătul pe fișier se lua sub self.lock (toate firele așteptau 10 s), iar TimeoutError nu era prins."""
    m.scrie([A])
    R = graf.Rulare(m.gfile, reia=False)
    vazut = {}

    def ocupat(f, **kw):
        vazut["sub_self_lock"] = R.lock._is_owned()                   # înainte: True (celelalte fire așteptau)
        raise TimeoutError("ocupat")
    monkeypatch.setattr(graf, "lacat_fisier", ocupat)
    R.regula_meta("builder", R1, "a")                                 # înainte: TimeoutError necapturat
    assert vazut == {"sub_self_lock": False}
    assert m.ev("propunere_neinscrisa") and not m.ev("regula_amanata")   # neînscrisă: nu e „propusă” în fișier


# ---------- revizia 6 a PR #38 (amânate în această ramură) ----------
def test_lacatul_pe_windows_trece_peste_permissionerror(m, monkeypatch, tmp_path):
    """Pe Windows, `os.open(O_CREAT|O_EXCL)` pe un lacăt în curs de ștergere dă PermissionError, nu FileExistsError."""
    real, apeluri = graf.os.open, []

    def deschide(f, *a, **k):
        apeluri.append(f)
        if len(apeluri) == 1:
            raise PermissionError(13, "Access is denied")
        return real(f, *a, **k)
    monkeypatch.setattr(graf.os, "open", deschide)
    with graf.lacat_fisier(tmp_path / "x.lock"):                     # înainte: PermissionError urca
        pass
    assert len(apeluri) == 2


def test_regula_neinscrisa_nu_e_numarata_ca_propusa(m, monkeypatch):
    m.scrie([A])
    R = graf.Rulare(m.gfile, reia=False)
    monkeypatch.setattr(graf, "lacat_fisier", lambda f, **kw: (_ for _ in ()).throw(TimeoutError("ocupat")))
    R.regula_meta("builder", R1, "a")
    assert not R.stare.get("reguli_amanate")                          # înainte: numărată, deși nu e în fișier
    assert R.stare.get("reguli_neinscrise")


def test_lacatul_care_nu_se_poate_crea_deloc_se_opreste_la_timeout(m, monkeypatch, tmp_path):
    """Revizia PR #42: cu PermissionError permanent și fișierul inexistent, `stat` dădea FileNotFoundError, iar
    `continue` sărea peste timeout și somn: buclă infinită la 100% CPU."""
    apeluri = []

    def mereu(f, *a, **k):
        apeluri.append(f)
        if len(apeluri) > 5000:
            raise AssertionError("buclă fără sfârșit")
        raise PermissionError(13, "Access is denied")
    monkeypatch.setattr(graf.os, "open", mereu)
    with pytest.raises(TimeoutError):
        with graf.lacat_fisier(tmp_path / "x.lock", asteapta=0.5):
            pass
    assert len(apeluri) < 100                                       # dormea între încercări, nu se învârtea


def test_comanda_de_validare_cu_spatii_se_poate_rula_in_powershell(m, monkeypatch):
    monkeypatch.setattr(graf, "WINDOWS", True)
    monkeypatch.setattr(graf.sys, "executable", "C:/Users/Nume Prenume/py/python.exe")
    assert graf.comanda_exe(graf.sys.executable).startswith('& "C:/Users/Nume Prenume/py/python.exe"')
    monkeypatch.setattr(graf, "WINDOWS", False)                      # în bash, `&` ar fi rulat în fundal
    assert graf.comanda_exe(graf.sys.executable) == '"C:/Users/Nume Prenume/py/python.exe"'


def test_doua_rulari_pastreaza_termenul_de_epuizare_cel_mai_lung():
    """Revizia PR #42: la `epuizat` câștiga ultima rulare care scria; un termen mai scurt îl ștergea pe cel mai lung."""
    sa = {}
    graf.Rulare.aplica_delta(sa, ("epuizat", "codex", "2026-11-29T11:34:00", "reset la 29"))
    graf.Rulare.aplica_delta(sa, ("epuizat", "codex", "2026-11-27T13:00:00", "implicit 5 h"))
    assert sa["codex"]["epuizat_pana"] == "2026-11-29T11:34:00" and sa["codex"]["mesaj"] == "reset la 29"


# ---------- Claude întâi (27.11.2026: „prefer să fie toate pe claude dacă restul doar stau degeaba”) ----------
SONNET = {"kind": "shell", "plata": "test", "cmd": "fals", "familie": "anthropic"}


def test_criticul_e_alt_model_claude_cand_politica_o_permite(m):
    m.agenti(agenti={"sonnet": SONNET, "opus": SONNET}, rutare={"cod": ["sonnet"], "critic": ["sonnet", "opus", "mediu"]},
             politica={"critic_alt_model": True})
    m.scrie([dict(A, tip="cod", critic=1)])
    assert m.run() == 0
    assert m.ev("critic_aprobat", critic="opus")                     # nu builderul, dar tot Claude
    assert m.ev("critic_aceeasi_familie", critic="opus", builder="sonnet")


def test_fara_politica_criticul_ramane_din_alta_familie(m):
    m.agenti(agenti={"sonnet": SONNET, "opus": SONNET}, rutare={"cod": ["sonnet"], "critic": ["sonnet", "opus", "mediu"]},
             politica={"critic_alt_model": False})
    m.scrie([dict(A, tip="cod", critic=1)])
    assert m.run() == 0
    assert m.ev("critic_aprobat", critic="mediu") and not m.ev("critic_aceeasi_familie")


def test_configuratia_reala_pune_claude_primul_si_echipa_doar_claude():
    import yaml
    cfg = yaml.safe_load((Path(graf.__file__).parent.parent / "agenti.yaml").read_text(encoding="utf-8"))
    for tip in ("mecanic", "cod", "continut", "critic", "planner", "judecata", "analiza", "rapid"):
        assert cfg["rutare"][tip][0].startswith("claude"), tip
    assert cfg["politica"]["critic_alt_model"] is True


def test_echipa_implicita_e_doar_claude(m):
    import yaml
    m.scrie([A])
    g = yaml.safe_load(m.gfile.read_text(encoding="utf-8"))
    g["rulare"].pop("echipa")                                          # ca într-un graf scris fără `echipa`
    m.gfile.write_text(yaml.safe_dump(g, allow_unicode=True), encoding="utf-8")
    assert graf.Rulare(m.gfile, reia=False).echipa_cfg == ["claude-sonnet", "claude"]


def test_brieful_criticului_nu_ii_spune_ca_e_din_alta_familie():
    """Revizia PR #42: cu `politica.critic_alt_model` criticul poate fi tot Claude; brieful îi spunea altceva."""
    t = (Path(graf.__file__).parent.parent / "templates" / "brief_critic.md").read_text(encoding="utf-8")
    assert "Tu ești un model din altă familie" not in t and "alt model decât cel care a lucrat" in t
