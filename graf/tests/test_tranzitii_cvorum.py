"""v0.2.34: tranzițiile de stare ale nodurilor trec printr-un singur tabel verificat de cod (`TRANZITII`, `trece`), iar
un nod cu `cvorum: k` pornește când cel puțin k dependențe sunt aprobate și restul s-au încheiat (sinteza analizei
pornește cu 2 din 3 lentile și numește lentila lipsă la „## Limitări”)."""
import json
import re

import pytest

import graf
from conftest import GRAF
from mostre import SINTEZA

A = {"id": "a", "tip": "cod", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt"}
B = {"id": "b", "tip": "mecanic", "depinde_de": ["a"], "intrari": ["a.txt"], "brief": "Scrie b.txt.",
     "iesiri": ["b.txt"], "verificare": "test -f b.txt"}
SARCINA = "Fă un modul Python care adună două numere, cu teste."


# ---------- tranziții ----------
def test_aprobarea_fara_rulare_e_refuzata_si_ramane_in_jurnal(m):
    m.scrie([A, B])
    R = graf.Rulare(m.gfile)
    assert R.stare["noduri"]["b"]["status"] == "asteapta"
    assert R.trece("b", "aprobat") is False                   # nu se sare peste rulare
    assert R.stare["noduri"]["b"]["status"] == "asteapta"
    assert m.ev("tranzitie_nepermisa", nod="b") == [{**m.ev("tranzitie_nepermisa")[0], "de_la": "asteapta", "la": "aprobat"}]
    assert R.trece("b", "ruleaza") is True and R.trece("b", "aprobat", final="x") is True  # perturbare: drumul corect
    assert R.stare["noduri"]["b"]["final"] == "x"
    assert R.trece("b", "ruleaza") is False                   # un nod aprobat nu repornește decât prin `asteapta`
    assert R.trece("b", "asteapta", iter=0) is True           # reluare sau reprogramare: din orice stare


@pytest.mark.parametrize("vechi,nou", [("esuat", "aprobat"), ("blocat", "ruleaza"), ("coordonare", "ruleaza"),
                                       ("aprobat", "esuat"), ("asteapta", "coordonare")])
def test_tranzitiile_nepermise(m, vechi, nou):
    m.scrie([A])
    R = graf.Rulare(m.gfile)
    R.stare["noduri"]["a"]["status"] = vechi
    assert R.trece("a", nou) is False and R.stare["noduri"]["a"]["status"] == vechi


def test_rularile_obisnuite_nu_au_tranzitii_nepermise(m):
    m.fals.critici["a"] = ["MODIFICARI\n- lipsește antetul\n"]   # respingere, escaladare, apoi aprobare
    m.scrie([A, B, {**A, "id": "c", "iesiri": ["c.txt"], "verificare": "false", "max_iter": 2},
             {**B, "id": "d", "depinde_de": ["c"], "intrari": ["c.txt"], "iesiri": ["d.txt"]}])
    assert m.run() == 2                                         # c eșuează, d e blocat
    st = m.stare()["noduri"]
    assert (st["a"]["status"], st["b"]["status"], st["c"]["status"], st["d"]["status"]) == \
        ("aprobat", "aprobat", "esuat", "blocat")
    assert m.ev("tranzitie_nepermisa") == []
    assert m.run("resume") == 2 and m.ev("tranzitie_nepermisa") == []  # reluarea trece prin `asteapta`


def test_nicio_stare_nu_se_scrie_ocolind_trece():
    cod = (GRAF / "scripts" / "graf.py").read_text(encoding="utf-8")
    directe = [l.strip() for l in cod.splitlines()
               if re.search(r'\["status"\]\s*=[^=]|\bupdate\(status=', l) and "status=status" not in l]
    assert directe == [], directe  # stările noi (`"status": "asteapta"` la creare) nu sunt tranziții


def test_resume_porneste_din_nou_orice_nod_neincheiat(m):
    # invariantul pe care se sprijină `Drum.init` din lean/Superboris/Tranzitii.lean: la reluare, orice nod neîncheiat
    # se întoarce în `asteapta` (altfel un nod rămas `ruleaza` ar ține rularea pe loc la nesfârșit)
    m.scrie([A, B])
    assert m.run() == 0
    sf = m.gd / "stare.json"
    st = json.loads(sf.read_text(encoding="utf-8"))
    for i, s in (("a", "ruleaza"), ("b", "coordonare")):
        st["noduri"][i]["status"] = s
    sf.write_text(json.dumps(st), encoding="utf-8")
    R = graf.Rulare(m.gfile, resume=True)
    assert R.stare["noduri"]["a"]["status"] == R.stare["noduri"]["b"]["status"] == "asteapta"


# ---------- cvorum ----------
def _analiza(m):
    m.scrie([], sarcina=SARCINA, context="Proiectul stă în directorul de lucru.", analiza="lentile")
    return m.cli("analiza", m.gfile)


def _stare_analiza(m):
    return json.loads((m.gd / "analiza" / "stare.json").read_text(encoding="utf-8"))


def _lentila_stricata(m, *lentile):
    # builderul fals ia valoarea întoarsă drept semnalul „gata”: funcțiile întorc None, nu numărul scris de write_text
    for l in lentile:
        def scrie(ctx, l=l):
            (ctx.gd / f"{l}.md").write_text("# fără secțiuni\n", encoding="utf-8")
        m.fals.builderi[f"an_{l}"] = scrie


def _sinteza(text):
    def scrie(ctx):
        (ctx.gd / "ANALIZA.md").write_text(text, encoding="utf-8")
    return scrie


def test_sinteza_porneste_cu_doua_din_trei_lentile_si_numeste_lentila_lipsa(m):
    _lentila_stricata(m, "risc")
    m.fals.builderi["analiza"] = _sinteza(SINTEZA + "\n## Limitări\n- Lentila risc a lipsit: riscurile nu sunt analizate.\n")
    assert _analiza(m) == 0                                     # analiza e utilizabilă, cu limitări declarate
    st = _stare_analiza(m)["noduri"]
    assert st["an_risc"]["status"] == "esuat" and st["analiza"]["status"] == "aprobat"
    ev = [json.loads(l) for l in (m.gd / "analiza" / "log" / "evenimente.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [e["lipsa"] for e in ev if e["ev"] == "cvorum"] == [["an_risc"]]


def test_sinteza_fara_limitari_cand_lipseste_o_lentila_e_respinsa(m):
    _lentila_stricata(m, "risc")
    m.fals.builderi["analiza"] = _sinteza(SINTEZA)            # nu spune că riscurile lipsesc
    assert _analiza(m) == 2
    assert _stare_analiza(m)["noduri"]["analiza"]["status"] == "esuat"
    brief = (m.gd / "analiza" / "briefs" / "analiza.2.md").read_text(encoding="utf-8")
    assert "Limitări" in brief and "risc" in brief              # feedbackul verificării spune ce lipsește


def test_sub_cvorum_sinteza_e_blocata(m):
    _lentila_stricata(m, "risc", "tehnic")
    assert _analiza(m) == 2
    st = _stare_analiza(m)["noduri"]
    assert st["analiza"]["status"] == "blocat" and not (m.gd / "analiza" / "ANALIZA.md").exists()


def test_cu_toate_lentilele_limitarile_nu_se_cer(tmp_path):
    from mostre import MOSTRE
    for nume, text in MOSTRE.items():
        (tmp_path / nume).write_text(text, encoding="utf-8")
    assert graf.probleme_limitari(tmp_path / "ANALIZA.md") == []
    (tmp_path / "tehnic.md").unlink()
    p = graf.probleme_limitari(tmp_path / "ANALIZA.md")
    assert len(p) == 1 and "tehnic" in p[0]                     # perturbare: lentila lipsă trebuie numită
    (tmp_path / "ANALIZA.md").write_text(SINTEZA + "\n## Limitări\n- tehnic: lipsă.\n", encoding="utf-8")
    assert graf.probleme_limitari(tmp_path / "ANALIZA.md") == []


def test_sinteza_singura_intr_un_folder_fara_lentile_nu_cere_limitari(tmp_path):
    (tmp_path / "ANALIZA.md").write_text(SINTEZA, encoding="utf-8")
    assert graf.probleme_limitari(tmp_path / "ANALIZA.md") == []


@pytest.mark.parametrize("k", [0, 3, "2", True])
def test_cvorum_invalid_e_refuzat(m, k):
    m.scrie([A, {**A, "id": "x", "iesiri": ["x.txt"]}, {**B, "depinde_de": ["a", "x"], "cvorum": k}])
    with pytest.raises(ValueError, match="cvorum"):
        graf.Rulare(m.gfile).verifica_graf(graf.Rulare(m.gfile).noduri)


def test_cvorum_pe_un_graf_obisnuit(m):
    m.scrie([{**A, "verificare": "false", "max_iter": 1}, {**A, "id": "x", "iesiri": ["x.txt"]},
             {**B, "depinde_de": ["a", "x"], "intrari": ["a.txt", "x.txt"], "cvorum": 1}])
    assert m.run() == 2                                         # a eșuează, dar b pornește pe x
    st = m.stare()["noduri"]
    assert (st["a"]["status"], st["x"]["status"], st["b"]["status"]) == ("esuat", "aprobat", "aprobat")
    assert m.ev("cvorum", nod="b")[0]["lipsa"] == ["a"]


# ---------- revizia PR #46 ----------
def test_resume_reface_sinteza_aprobata_pe_cvorum(m):
    _lentila_stricata(m, "risc")
    m.fals.builderi["analiza"] = _sinteza(SINTEZA + "\n## Limitări\n- Lentila risc a lipsit.\n")
    assert _analiza(m) == 0
    del m.fals.builderi["an_risc"]                              # agentul reparat: lentila trece la reluare
    m.fals.builderi["analiza"] = _sinteza(SINTEZA)              # cu toate lentilele, fără limitări
    assert m.cli("resume", m.gd / "analiza" / "graf.yaml") == 0
    st = _stare_analiza(m)["noduri"]
    assert st["an_risc"]["status"] == st["analiza"]["status"] == "aprobat"
    assert "Limitări" not in (m.gd / "analiza" / "ANALIZA.md").read_text(encoding="utf-8")  # sinteza refăcută


def test_analiza_respinsa_omisa_din_briefuri_se_vede_in_jurnal(m):
    ad = m.gd / "analiza"
    ad.mkdir(parents=True)
    (ad / "ANALIZA.md").write_text(SINTEZA.replace("## Ipoteze", "## Altceva"), encoding="utf-8")
    m.scrie([A], sarcina=SARCINA)
    assert m.run() == 0
    assert "Analiza inițială" not in m.brief("a.1.md")
    om = m.ev("analiza_omisa")
    assert len(om) == 1 and "ipoteze" in " ".join(om[0]["probleme"])  # o dată pe rulare, nu la fiecare brief


def test_limitarile_numesc_lentila_ca_cuvant_intreg(tmp_path):
    from mostre import MOSTRE
    for nume, text in MOSTRE.items():
        (tmp_path / nume).write_text(text, encoding="utf-8")
    (tmp_path / "risc.md").unlink()
    (tmp_path / "ANALIZA.md").write_text(SINTEZA + "\n## Limitări\n- Riscurile de implementare rămân de văzut.\n",
                                         encoding="utf-8")
    assert graf.probleme_limitari(tmp_path / "ANALIZA.md")         # „riscurile” nu numește lentila `risc`
    (tmp_path / "ANALIZA.md").write_text(SINTEZA + "\n## Limitări\n- Lentila Risc a lipsit.\n", encoding="utf-8")
    assert graf.probleme_limitari(tmp_path / "ANALIZA.md") == []


# ---------- revizia PR #46, runda 2 ----------
def test_deblocheaza_stie_de_cvorum(m):
    x = {**A, "id": "x", "iesiri": ["x.txt"]}
    y = {**A, "id": "y", "iesiri": ["y.txt"]}
    s = {**B, "id": "s", "depinde_de": ["a", "x", "y"], "intrari": ["a.txt"], "cvorum": 2}
    m.scrie([A, x, y, s])
    R = graf.Rulare(m.gfile)
    for i, st in (("a", "aprobat"), ("x", "esuat"), ("y", "aprobat"), ("s", "blocat")):
        R.stare["noduri"][i]["status"] = st                    # a refăcut de Meta și aprobat; x tot eșuat
    R.deblocheaza()
    assert R.stare["noduri"]["s"]["status"] == "asteapta"       # 2 din 3: cvorum atins
    R.stare["noduri"]["y"]["status"] = "esuat"
    R.stare["noduri"]["s"]["status"] = "blocat"
    R.deblocheaza()
    assert R.stare["noduri"]["s"]["status"] == "blocat"         # perturbare: 1 din 3 nu ajunge


def test_cacheul_analizei_vede_si_rapoartele_lentilelor(m):
    from mostre import MOSTRE
    ad = m.gd / "analiza"
    ad.mkdir(parents=True)
    for nume, text in MOSTRE.items():
        (ad / nume).write_text(text, encoding="utf-8")
    bun = (ad / "risc.md").read_text(encoding="utf-8")
    (ad / "risc.md").write_text("# fără secțiuni\n", encoding="utf-8")
    m.scrie([A])
    R = graf.Rulare(m.gfile)
    assert R.ref_analiza("builder") == ""                       # risc invalid, sinteza fără „Limitări”
    (ad / "risc.md").write_text(bun, encoding="utf-8")          # lentila refăcută; ANALIZA.md neatinsă
    assert "Analiza inițială" in R.ref_analiza("builder")


# ---------- revizia PR #46, runda 3 ----------
@pytest.mark.parametrize("text,trece", [("Lentila tehnică lipsește.", True), ("Raportul tehnic lipsește.", True),
                                        ("Lentila `tehnic` a căzut.", True), ("Lipsesc rapoartele de cerințe și tehnice.", True),
                                        ("Aspectele tehnice rămân de văzut.", False), ("Niciuna.", False)])
def test_limitarile_accepta_formele_firesti_ale_numelui(tmp_path, text, trece):
    from mostre import MOSTRE
    for nume, t in MOSTRE.items():
        (tmp_path / nume).write_text(t, encoding="utf-8")
    (tmp_path / "tehnic.md").unlink()
    (tmp_path / "ANALIZA.md").write_text(SINTEZA + f"\n## Limitări\n- {text}\n", encoding="utf-8")
    assert (graf.probleme_limitari(tmp_path / "ANALIZA.md") == []) is trece


def test_exceptia_intr_un_nod_reprogramat_il_da_esuat_nu_il_reia_la_nesfarsit(m, monkeypatch):
    m.scrie([A])
    R = graf.Rulare(m.gfile)
    def cade(self, nid):
        raise RuntimeError("cădere după reprogramare")
    monkeypatch.setattr(graf.Rulare, "nod", cade)
    R.nod_sigur("a")                                            # nodul e `asteapta` (Meta l-a reprogramat)
    assert R.stare["noduri"]["a"]["status"] == "esuat" and not m.ev("tranzitie_nepermisa")
