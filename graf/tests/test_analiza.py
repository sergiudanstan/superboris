"""Faza de analiză: verificatorul rapoartelor, comanda `graf.py analiza` și trimiterea la analiză din briefuri."""
import json
import os

import pytest

import graf
from conftest import GRAF
from mostre import CERINTE, FEL, MOSTRE, RISC, SINTEZA

A = {"id": "a", "tip": "cod", "brief": "Scrie a.txt (cerința R1).", "iesiri": ["a.txt"], "verificare": "test -f a.txt"}
SARCINA = "Fă un modul Python care adună două numere, cu teste."


# ---------- verificatorul ----------
@pytest.mark.parametrize("nume", sorted(MOSTRE))
def test_mostrele_bune_trec(nume):
    assert graf.probleme_analiza(MOSTRE[nume], FEL[nume]) == []


def test_mostra_fara_diacritice_trece():
    assert graf.probleme_analiza(graf.fara_diacritice(SINTEZA).replace("### r", "### R").replace("### q", "### Q"),
                                 "sinteza") == []


@pytest.mark.parametrize("fel,text,asteptat", [
    ("sinteza", SINTEZA.replace("- Criteriu: add(2, 3) == 5 și add(-1, 1) == 0\n", ""), "R1: lipsește câmpul „criteriu”"),
    ("sinteza", SINTEZA.replace("- Verificare: test dedicat în `test_calc.py`", "- Verificare: TBD"), "R2: lipsește câmpul „verificare”"),
    ("sinteza", SINTEZA.replace("Numere reale, nu doar întregi.", "Vezi {{SARCINA}}."), "marcaje de completat"),
    ("sinteza", SINTEZA.replace("- Verificare: test dedicat în `test_calc.py`", "- Verificare: -"), "R2: lipsește câmpul „verificare”"),
    ("sinteza", SINTEZA.replace("## Contracte și convenții\n`calc.py` expune `add(a, b)`; testele importă din `calc`.\n", ""),
     "lipsește secțiunea „contracte si conventii”"),
    ("sinteza", SINTEZA.replace("## Ipoteze\nNumere reale, nu doar întregi.\n", "## Ipoteze\n"), "secțiunea „ipoteze” e goală"),
    ("sinteza", SINTEZA.replace("- Ipoteză implicită: nu, doar int și float\n", ""), "Q1: lipsește câmpul „ipoteza implicita”"),
    ("sinteza", SINTEZA.replace("### R1", "### X1").replace("### R2", "### X2"), "nicio cerință"),
    ("sinteza", SINTEZA + "".join(f"### Q{k} — Încă o întrebare?\n- Ipoteză implicită: da\n- Schimbă: nimic\n" for k in range(2, 8)),
     "întrebări deschise (maximum 5)"),
    ("sinteza", SINTEZA + "rând\n" * 300, "linii (maximum 300)"),
    ("cerinte", CERINTE + "rând\n" * 200, "linii (maximum 200)"),
    ("risc", RISC.replace("### S1", "### Z1").replace("### S2", "### Z2"), "nicio probă rulată"),
    ("risc", RISC.replace("- Rezultat: pytest 9.0.2\n", ""), "S2: lipsește câmpul „rezultat”"),
    ("risc", RISC.replace("- Prins de: rularea testului pe o implementare greșită plauzibilă, care trebuie să pice\n", ""),
     "K1: lipsește câmpul „prins de”"),
    ("cerinte", "", "fișier gol"),
])
def test_mostrele_gresite_pica_cu_mesajul_potrivit(fel, text, asteptat):
    probleme = graf.probleme_analiza(text, fel)
    assert any(asteptat in p for p in probleme), probleme


def test_cli_verifica_analiza(m, tmp_path, capsys):
    bun, rau = tmp_path / "ANALIZA.md", tmp_path / "rau" / "risc.md"  # un risc.md stricat lângă sinteză ar cere „Limitări”
    rau.parent.mkdir()
    bun.write_text(SINTEZA, encoding="utf-8")
    rau.write_text(RISC.replace("### S1", "### Z1").replace("### S2", "### Z2"), encoding="utf-8")
    assert m.cli("verifica_analiza", bun) == 0
    assert "OK" in capsys.readouterr().out
    assert m.cli("verifica_analiza", rau, "--lentila", "risc") not in (0, None)
    assert m.cli("verifica_analiza", tmp_path / "lipseste.md") not in (0, None)


# ---------- comanda `analiza` ----------
def _analiza(m, **rulare):
    m.scrie([], sarcina=SARCINA, context="Proiectul stă în directorul de lucru.", revizie_plan=True, aprobare=True,
            **rulare)
    return m.cli("analiza", m.gfile)


def _stare_analiza(m):
    return json.loads((m.gd / "analiza" / "stare.json").read_text(encoding="utf-8"))


def test_analiza_ruleaza_echipa_si_iese_cu_0(m):
    assert _analiza(m) == 0
    ad = m.gd / "analiza"
    assert graf.probleme_analiza((ad / "ANALIZA.md").read_text(encoding="utf-8"), "sinteza") == []
    st = _stare_analiza(m)["noduri"]
    assert all(s["status"] == "aprobat" for s in st.values()) and set(st) == {"an_cerinte", "an_tehnic", "an_risc", "analiza"}
    lentile = [st[f"an_{l}"]["agent_final"] for l in ("cerinte", "tehnic", "risc")]
    assert lentile == ["slab", "mediu", "tare"]                 # trei familii de model diferite
    assert st["analiza"]["agent_final"] == "jude"               # sinteza: cel mai puternic agent din lanț
    assert m.fals.brieful("critic", "analiza")                  # sinteza are un critic, din altă familie
    assert not [p for p in m.fals.prompturi if p[1] == "meta"]  # Meta-Agentul nu e chemat la analiză
    assert not (m.gd / "stare.json").exists()                   # rularea principală nu a început
    brief = (ad / "briefs" / "an_cerinte.1.md").read_text(encoding="utf-8")
    assert SARCINA in brief and "Proiectul stă în directorul de lucru." in brief and "{{" not in brief


def test_lentila_fara_tokeni_trece_la_urmatorul_din_lant_nu_la_agentul_altei_lentile(m):
    (m.skill / "stare_agenti.json").write_text(json.dumps({"tare": {"epuizat_pana": "2999-01-01T00:00:00"}}), encoding="utf-8")
    assert _analiza(m) == 0
    st = _stare_analiza(m)["noduri"]
    assert [st[f"an_{l}"]["agent_final"] for l in ("cerinte", "tehnic", "risc")] == ["slab", "mediu", "jude"]


def test_lentila_fara_agentul_ei_nu_ajunge_pe_agentul_alteia(m):
    (m.skill / "stare_agenti.json").write_text(json.dumps({"mediu": {"epuizat_pana": "2999-01-01T00:00:00"}}), encoding="utf-8")
    assert _analiza(m) == 0
    st = _stare_analiza(m)["noduri"]
    # an_tehnic nu-l are pe `mediu`: ia rezerva `jude`, nu pe `tare`, care e al lentilei de risc
    assert [st[f"an_{l}"]["agent_final"] for l in ("cerinte", "tehnic", "risc")] == ["slab", "jude", "tare"]


def test_agenti_yaml_real_vibe_e_a_cincea_familie(m, monkeypatch):
    import shutil
    shutil.copy(GRAF / "agenti.yaml", m.skill / "agenti.yaml")
    m.gfile.write_text(f"rulare: {{nume: t, dir: '{m.dir}', critic_final: false, meta: niciodata}}\nnoduri: []\n", encoding="utf-8")
    R = graf.Rulare(m.gfile)                          # fără `echipa` în yaml: echipa implicită
    # Claude întâi, hotărât de utilizator pe 27.11.2026 („prefer să fie toate pe claude dacă restul doar stau degeaba”). vibe rămâne rezervă în lanțuri, dar nu mai are tab de echipă deschis din oficiu
    assert R.familie("vibe") == "mistral" and "vibe" not in R.echipa_cfg
    for tip in ("mecanic", "cod", "critic", "analiza"):
        assert "vibe" in R.cfg["rutare"][tip], tip
    assert R.disponibil("vibe")                       # plan gratuit: nu e exclus de politica de cost
    lentile = R.cfg["rutare"]["analiza"][:3]
    assert len(set(lentile)) == 3                     # cele trei lentile pornesc pe trei agenți diferiți
    monkeypatch.setenv("MISTRAL_API_KEY", "x")        # cu o cheie API în mediu ar plăti pe token: exclus
    assert not graf.Rulare(m.gfile).disponibil("vibe")


def test_lentila_isi_repara_singura_formatul(m):
    incercari = []

    def risc(ctx):
        incercari.append(ctx.agent)
        (ctx.gd / "risc.md").write_text(RISC if len(incercari) > 1 else "# fără secțiuni\n", encoding="utf-8")
    m.fals.builderi["an_risc"] = risc
    assert _analiza(m) == 0
    assert incercari == ["tare", "tare"]                        # același agent, cu feedbackul verificatorului
    assert "lipsește secțiunea" in (m.gd / "analiza" / "briefs" / "an_risc.2.md").read_text(encoding="utf-8")


def test_lentila_esuata_si_sinteza_fara_limitari_da_exit_2_si_nu_blocheaza_rularea(m):
    def risc(ctx):  # fără `return`: valoarea întoarsă e semnalul „gata” (înainte, nodul cădea pe TypeError)
        (ctx.gd / "risc.md").write_text("# fără secțiuni\n", encoding="utf-8")
    m.fals.builderi["an_risc"] = risc
    assert _analiza(m) == 2                                     # sinteza (cvorum 2/3) nu numește lentila lipsă
    st = _stare_analiza(m)["noduri"]
    assert st["an_risc"]["status"] == "esuat" and st["analiza"]["status"] == "esuat"
    m.scrie([A], sarcina=SARCINA)                               # analiza e consultativă: rularea merge și fără ea
    assert m.cli("run", m.gfile) == 0
    assert "Analiza inițială" not in m.brief("a.1.md")


def test_analiza_refuza_secrete_in_context(m, monkeypatch):
    # Valoarea de probă vine din mediu, asamblată la rulare din bucăți scurte.
    nume = "CHEIE_FALSA_TEST"
    monkeypatch.setenv(nume, "".join(("api", "_", "ke", "y = ", '"', "abc", "def", "gh1234", "5678", '"')))
    cheie_falsa = os.environ[nume]
    m.scrie([], sarcina=SARCINA, context=f"cheia e {cheie_falsa}")
    assert m.cli("analiza", m.gfile) not in (0, 2, None)
    assert not m.fals.prompturi and not (m.gd / "analiza" / "graf.yaml").exists()


def test_analiza_cere_sarcina(m):
    m.scrie([])
    assert m.cli("analiza", m.gfile) not in (0, 2, None)


# ---------- după analiză: planul, briefurile și criticii trimit la ea ----------
def test_dupa_analiza_rularea_trimite_peste_tot_la_ea(m):
    assert _analiza(m) == 0
    m.scrie([A], sarcina=SARCINA, revizie_plan=True, aprobare=True, critic_final=True)
    analiza = (m.gd / "analiza" / "ANALIZA.md").as_posix()  # căile din briefuri au `/` și pe Windows
    assert m.cli("run", m.gfile) == 3                           # planul revizuit așteaptă aprobarea
    plan = m.brief("_plan.critic0.md")
    assert analiza in plan and "trasabilitate" in plan.lower()
    assert "an_cerinte" not in (m.gd / "plan_efectiv.yaml").read_text(encoding="utf-8")   # nodurile analizei nu fac parte din plan
    assert m.cli("resume", m.gfile) == 0
    for brief in ("a.1.md", "a.critic0.1.md", "_sistem.md"):
        assert analiza in m.brief(brief), brief
    assert "îndeplinită" in m.brief("_sistem.md")               # criticul de sistem bifează fiecare cerință
    for f in list((m.gd / "briefs").iterdir()) + list((m.gd / "analiza" / "briefs").iterdir()):
        assert "{{" not in f.read_text(encoding="utf-8"), f.name


def test_deciziile_utilizatorului_apar_langa_analiza(m):
    assert _analiza(m) == 0
    (m.gd / "analiza" / "decizii.md").write_text("Q1: da, și șiruri numerice.\n", encoding="utf-8")
    m.scrie([A], sarcina=SARCINA)
    assert m.cli("run", m.gfile) == 0
    assert (m.gd / "analiza" / "decizii.md").as_posix() in m.brief("a.1.md")


def test_fara_analiza_briefurile_raman_ca_inainte(m):
    m.scrie([A], sarcina=SARCINA, revizie_plan=True, critic_final=True, meta="mereu")
    assert m.cli("run", m.gfile) == 0
    for f in (m.gd / "briefs").iterdir():
        text = f.read_text(encoding="utf-8")
        assert "Analiza inițială" not in text and "{{" not in text, f.name


def test_planul_e_judecat_si_dupa_regulile_plannerului(m):
    (m.skill / "templates" / "reguli_planner.md").write_text("- REGULA_PLANNER_DE_TEST\n", encoding="utf-8")
    m.scrie([A], sarcina=SARCINA, revizie_plan=True)
    assert m.cli("run", m.gfile) == 0
    assert "REGULA_PLANNER_DE_TEST" in m.brief("_plan.critic0.md")
    assert "își merită locul" in m.brief("_plan.critic0.md")    # regula de justificare a nodurilor


# ====================== găsite la revizia adversarială a ramurii ======================

@pytest.mark.parametrize("fel", ["cerinte", "tehnic", "risc", "sinteza"])
def test_scheletul_necompletat_din_sablon_pica(fel):
    import re
    sablon = (GRAF / "templates" / f"analist_{fel}.md").read_text(encoding="utf-8")
    schelet = re.search(r"```\n(.*?)```", sablon, re.S)[1]
    assert "## " in schelet
    assert graf.probleme_analiza(schelet, fel), "un raport care e doar scheletul din brief a trecut"


def test_raportul_cu_etichete_ingrosate_si_valori_pe_mai_multe_linii_trece():
    text = (SINTEZA.replace("## Rezumat", "## **Rezumat**")
            .replace("- Prioritate: obligatoriu", "- **Prioritate:** obligatoriu")
            .replace("- Criteriu: add(2, 3) == 5 și add(-1, 1) == 0", "- **Criteriu**: add(2, 3) == 5 și add(-1, 1) == 0")
            .replace("- Verificare: test dedicat în `test_calc.py`",
                     "- Verificare:\n  ```\n  python3 -m pytest -q test_calc.py\n  ```")
            .replace("### R1 — add întoarce suma", "### **R1 — add întoarce suma**"))
    assert graf.probleme_analiza(text, "sinteza") == []


def test_doar_marcajele_sablonului_sunt_marcaje_de_completat():
    assert graf.probleme_analiza(SINTEZA.replace("Numere reale", "Șablon Jinja cu {{ nume }} și ${{ secrets.X }}; numere reale"),
                                 "sinteza") == []
    assert graf.probleme_analiza(SINTEZA.replace("Numere reale", "{{SARCINA}}"), "sinteza")


def test_cli_verifica_analiza_citeste_optiunea_in_orice_pozitie(m, tmp_path):
    f = tmp_path / "risc.md"
    f.write_text(RISC, encoding="utf-8")
    assert m.cli("verifica_analiza", "--lentila", "risc", f) == 0
    assert m.cli("verifica_analiza", f, "--lentila", "risc") == 0
    assert m.cli("verifica_analiza", f, "--lentila") not in (0, None)   # valoare lipsă: eroare, nu „sinteză”
    assert m.cli("verifica_analiza", f) not in (0, None)                # ca sinteză, raportul de risc nu e valid


def test_analiza_refacuta_nu_accepta_rapoartele_vechi(m):
    assert _analiza(m) == 0
    (m.gd / "analiza" / "decizii.md").write_text("răspunsuri vechi\n", encoding="utf-8")
    for nod in ("an_cerinte", "an_tehnic", "an_risc", "analiza"):
        m.fals.builderi[nod] = lambda ctx: None            # a doua oară agenții nu scriu nimic
    assert _analiza(m) == 2
    ad = m.gd / "analiza"
    assert not (ad / "ANALIZA.md").exists() and not (ad / "decizii.md").exists()
    assert (ad / "arhiva-1" / "ANALIZA.md").exists() and (ad / "arhiva-1" / "decizii.md").exists()


def test_lentilele_pornesc_pe_codex_gemini_si_vibe_iar_agy_sonnet_e_rezerva():
    """Configurația reală (24.11.2026): vibe e gratuit; cerințele, coloana planului, merg la codex; vibe primește
    lentila de risc. Prima rezervă era grok, scos din lanțuri pe 26.11.2026 (lent), de atunci agy-sonnet."""
    import yaml
    cfg = yaml.safe_load((GRAF / "agenti.yaml").read_text(encoding="utf-8"))
    lant = cfg["rutare"]["analiza"]
    # Claude întâi, hotărât de utilizator pe 27.11.2026 („prefer să fie toate pe claude dacă restul doar stau degeaba”).
    assert dict(zip(graf.LENTILE, lant)) == {"cerinte": "claude-sonnet", "tehnic": "claude", "risc": "codex"}
    assert lant[3] == "agy-hydrogen"                           # prima rezervă a oricărei lentile
