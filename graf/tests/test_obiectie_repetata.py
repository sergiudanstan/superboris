"""Garda de obiecție repetată (v0.2.37): același critic respinge a doua oară la rând cu aceeași obiecție, deși
verificarea automată a trecut, iar runner-ul cere o a doua opinie în loc să escaladeze încă un builder.

Cazul real din care vine (Robot_FiveBar_Proiect_Executie, nodul `cad`, 27.11.2026): un critic a cerut de trei ori
la rând să dispară fișierele scrise în afara `iesiri` (previzualizări și loguri ale exportului), cu testele verzi.
Trei builderi au fost escaladați, nodul a ajuns `esuat`, iar Meta a găsit lucrarea corectă pe fond. Obiecțiile de
mai jos sunt parafraze ale acelor trei răspunsuri, cu alte nume de fișiere.

Rutarea criticului e fixată pe `jude`, ca același critic să judece fiecare iterație, oricare ar fi builderul.
"""
import graf

OBIECTIE_1 = """MODIFICARI
- Nodul a generat fișiere care nu fac parte din lista declarată de ieșiri (`iesiri`):
  - `Previzualizare_proiect.pdf`
  - `build/prev/p01.png`, `build/prev/p02.png`, `build/prev/prev.tex`
  - logurile din `build/tmp/` (`export_a.log`, `render_a.log`)
  - `build/tmp/proba_P02.stl`
- Scrierile suplimentare nu sunt în contract. Scrie doar în `cad/parts`, `cad/stl` și `scripts/export_cad.sh`.

Observație: testele trec (`tests/test_cad.py`, 20 passed).
"""
OBIECTIE_2 = """MODIFICARI
- Elimină generarea fișierelor neautorizate în timpul exportului: `Previzualizare_proiect.pdf`, toate fișierele din
  `build/prev/` (`build/prev/p01.png`, `build/prev/p02.png`, `build/prev/prev.tex`) și logurile din `build/tmp/`.
- Actualizează `scripts/export_cad.sh` ca să curețe outputurile suplimentare, de exemplu `build/tmp/proba_P02.stl`.

Observație: `tests/test_cad.py` trece (20 passed).
"""
# același critic, pe aceleași ieșiri, dar altă problemă: progres, nu buclă
OBIECTIE_ALTA = """MODIFICARI
- `cad/lib/cumparate.scad` (rândurile 19–20) și `cad/parts/P01_batiu.scad`: cota pilotului `D4` nu are sursă.
  Caută înălțimea în desenul `docs/surse_componente.md` (C03) sau marchează „presupusă, de confirmat”.
"""
CONFIRMARE = """MODIFICARI
- Obiecția e întemeiată: `scripts/export_cad.sh` scrie `build/tmp/proba_P02.stl`, pe care îl citește nodul `desene`.
"""


def nd(i, **kw):
    return {"id": i, "tip": "cod", "brief": f"Lucrează la {i}.", "iesiri": ["out.txt"], "verificare": "test -f out.txt",
            "critic": 1, **kw}


def opinii(m):
    return m.fals.brieful("opinie", "a")


# ---------- ancorele și pragul ----------
def test_obiectie_ancore_si_prag_pe_cazul_real():
    a, b, c = (graf.ancore_obiectie(x) for x in (OBIECTIE_1, OBIECTIE_2, OBIECTIE_ALTA))
    assert graf.asemanare_obiectii(a, b) >= graf.PRAG_OBIECTIE   # parafraza aceleiași obiecții
    assert graf.asemanare_obiectii(a, c) < graf.PRAG_OBIECTIE    # aceleași ieșiri, altă problemă
    assert "modificari" not in a and "build/prev/p01.png" in a   # verdictul nu e ancoră, căile sunt


def test_obiectie_lista_de_verificare_nu_apropie_obiectii_diferite():
    lista = "".join(f"- R{i}.1 DA — `tests/test_{i}.py` trece, `src/m{i}.py:12`\n" for i in range(1, 9))
    x = "MODIFICARI\n" + lista + "- R9.1 NU — `src/alfa.py` nu tratează `None` în `calc()`\n"
    y = "MODIFICARI\n" + lista + "- R9.1 NU — `docs/README.md` nu descrie opțiunea `--rapid`\n"
    ax, ay = graf.ancore_obiectie(x), graf.ancore_obiectie(y)
    assert graf.asemanare_obiectii(ax, ay) < graf.PRAG_OBIECTIE
    assert "tests/test_1.py" not in ax                            # rândurile DA nu intră


def test_obiectie_prea_putine_ancore_nu_se_compara():
    x = graf.ancore_obiectie("MODIFICARI\n- `a.py` e greșit\n")
    assert graf.asemanare_obiectii(x, x) == 0.0


# ---------- în buclă ----------
def test_obiectie_repetata_a_doua_opinie_aproba_fara_alt_builder(m):
    m.agenti(rutare={"critic": ["jude", "tare", "mediu", "slab"]})
    m.fals.critici["a"] = [OBIECTIE_1, OBIECTIE_2]
    m.scrie([nd("a", max_iter=4)])
    m.run()
    s = m.stare()["noduri"]["a"]
    assert s["status"] == "aprobat" and s["iter"] == 2, "a doua opinie nu a scurtat bucla"
    assert len(m.ev("escaladare", nod="a")) == 1                 # un singur builder schimbat, nu trei
    (e,) = m.ev("obiectie_repetata", nod="a")
    assert e["critic"] == "jude" and e["iter"] == 2 and e["similaritate"] >= graf.PRAG_OBIECTIE and e["motiv"].strip()
    (o,) = m.ev("a_doua_opinie", nod="a")
    assert o["verdict"] == "aprobat" and o["contra"] == "jude" and o["motiv"].strip()
    assert o["critic"] not in ("jude", s["agent_final"])          # alt agent decât criticul și builderul
    (b,) = opinii(m)
    text = m.brief(b)
    assert "## A doua opinie, cerută de runner" in text and "`build/prev/p01.png`" in text
    jurnal = (m.gd / "log" / "evenimente.jsonl").read_text(encoding="utf-8")
    assert "Previzualizare_proiect.pdf" not in jurnal            # textul criticului nu ajunge în jurnal
    assert m.cli("lant", m.gfile) == 0
    assert set(s) <= {"agent_final", "agenti", "final", "iter", "nr", "start", "status"}  # nimic persistent nou


def test_obiectie_confirmata_ajunge_la_builder_si_nu_cere_alta_opinie(m):
    m.agenti(rutare={"critic": ["jude", "tare", "mediu", "slab"]})
    m.fals.critici["a"] = [OBIECTIE_1, OBIECTIE_2, OBIECTIE_2]
    m.fals.opinii["a"] = [CONFIRMARE]
    m.scrie([nd("a", max_iter=4)])
    m.run()
    s = m.stare()["noduri"]["a"]
    # ca înainte: obiecția era reală, cei trei builderi din lanțul `cod` sunt respinși, nodul merge la Meta
    assert s["status"] == "esuat" and len(m.ev("escaladare", nod="a")) == 3
    assert [o["verdict"] for o in m.ev("a_doua_opinie", nod="a")] == ["modificari"]
    assert len(opinii(m)) == 1                                   # a treia respingere identică: fără altă opinie
    b3 = m.brief("a.3.md")
    assert "A doua opinie (" in b3 and "confirmă" in b3 and "proba_P02.stl" in b3


def test_obiectie_diferita_la_acelasi_critic_neutru(m):
    m.agenti(rutare={"critic": ["jude", "tare"]})
    m.fals.critici["a"] = [OBIECTIE_1, OBIECTIE_ALTA]
    m.scrie([nd("a", max_iter=4)])
    m.run()
    assert m.ev("obiectie_repetata") == [] and opinii(m) == []
    assert m.stare()["noduri"]["a"]["iter"] == 3


def test_obiectie_aceeasi_la_critici_diferiti_neutru(m):
    # builderul trece de la slab la mediu, iar criticul de la mediu la jude: două critici independente care spun
    # același lucru au confirmat deja obiecția
    m.agenti(rutare={"critic": ["mediu", "jude"]})
    m.fals.critici["a"] = [OBIECTIE_1, OBIECTIE_2]
    m.scrie([nd("a", max_iter=4)])
    m.run()
    critici = [e["critic"] for e in m.ev("critic_modificari", nod="a")]
    assert critici[0] != critici[1]
    assert m.ev("obiectie_repetata") == [] and opinii(m) == []


def test_obiectie_dupa_verificare_picata_se_reseteaza(m):
    def builder(ctx):
        if ctx.nr != 2:  # a doua încercare uită ieșirea: verificarea pică între cele două critici
            (ctx.dir / "out.txt").write_text("ok\n", encoding="utf-8")
        else:
            (ctx.dir / "out.txt").unlink(missing_ok=True)
    m.agenti(rutare={"critic": ["jude", "tare"]})
    m.fals.builderi["a"] = builder
    m.fals.critici["a"] = [OBIECTIE_1, OBIECTIE_2]
    m.scrie([nd("a", max_iter=4)])
    m.run()
    assert [e["iter"] for e in m.ev("critic_modificari", nod="a")] == [1, 3]
    assert m.ev("obiectie_repetata") == [] and opinii(m) == []


def test_obiectie_fara_alt_critic_bucla_merge_ca_inainte(m):
    m.agenti(rutare={"critic": ["jude"]})
    m.fals.critici["a"] = [OBIECTIE_1, OBIECTIE_2]
    m.scrie([nd("a", max_iter=4)])
    m.run()
    (o,) = m.ev("a_doua_opinie", nod="a")
    assert o["verdict"] == "indisponibil" and o["critic"] is None
    s = m.stare()["noduri"]["a"]
    assert s["status"] == "aprobat" and s["iter"] == 3            # escaladarea obișnuită
