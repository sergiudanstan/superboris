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
    assert m.run() == 0
    s = m.stare()["noduri"]["a"]
    assert s["status"] == "aprobat" and s["iter"] == 2, "a doua opinie nu a scurtat bucla"
    assert len(m.ev("escaladare", nod="a")) == 1                 # un singur builder schimbat, nu trei
    (e,) = m.ev("obiectie_repetata", nod="a")
    assert e["critic"] == "jude" and e["iter"] == 2 and e["similaritate"] >= graf.PRAG_OBIECTIE and e["motiv"].strip()
    (o,) = m.ev("a_doua_opinie", nod="a")
    assert o["verdict"] == "aprobat" and o["contra"] == "jude" and o["motiv"].strip()
    assert o["critic"] not in ("jude", s["agent_final"])          # alt agent decât criticul și builderul
    (aprobare,) = m.ev("aprobat", nod="a")
    (efectiv,) = m.ev("critic_efectiv", nod="a", nr=aprobare["nr"])
    assert efectiv["ok"] and efectiv["a_doua_opinie"] and efectiv["loc"] == o["loc"] and efectiv["nr"] == o["nr"]
    (b,) = opinii(m)
    text = m.brief(b)
    assert "## A doua opinie, cerută de runner" in text and "`build/prev/p01.png`" in text
    jurnal = (m.gd / "log" / "evenimente.jsonl").read_text(encoding="utf-8")
    assert "Previzualizare_proiect.pdf" not in jurnal            # textul criticului nu ajunge în jurnal
    assert m.cli("lant", m.gfile) == 0
    assert set(s) <= {"agent_final", "agenti", "definitie_aprobata", "final", "iesiri_aprobate", "intrari_aprobate", "iter", "nr", "start", "status"}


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
    m.fals.critici["a"] = [OBIECTIE_1, OBIECTIE_2, OBIECTIE_2]
    m.scrie([nd("a", max_iter=4)])
    m.run()
    (o,) = m.ev("a_doua_opinie", nod="a")
    assert o["verdict"] == "indisponibil" and o["critic"] is None
    s = m.stare()["noduri"]["a"]
    assert s["status"] == "esuat" and len(m.ev("escaladare", nod="a")) == 3  # escaladarea obișnuită
    # (o singură încercare: a treia respingere identică nu mai caută degeaba alt critic)


def test_obiectie_ancore_si_pe_un_singur_rand():
    x = graf.ancore_obiectie("MODIFICARI: `x.py`, `y.py` și `z.py` nu sunt în contract")
    assert {"x.py", "y.py", "z.py"} <= x and "modificari" not in " ".join(x)


def test_obiectie_a_doua_opinie_vede_ambele_respingeri_si_lista_ei(m):
    # aceleași fișiere pot purta o problemă nouă: judecătorul vede și respingerea anterioară, ca s-o deosebească
    m.agenti(rutare={"critic": ["jude", "tare", "mediu", "slab"]})
    m.fals.critici["a"] = [OBIECTIE_1, OBIECTIE_2]
    m.scrie([nd("a", max_iter=4)])
    m.run()
    (b,) = opinii(m)
    text = m.brief(b)
    sectiune = text.split("### Respingerea anterioară\n", 1)[1]
    anterioara, acum = sectiune.split("### Respingerea de acum\n", 1)
    assert "Scrierile suplimentare nu sunt în contract" in anterioara   # respingerea de la iterația 1
    assert "Actualizează `scripts/export_cad.sh`" in acum               # respingerea de acum
    assert "problemă nouă" in text
    critic = m.brief(m.fals.brieful("critic", "a")[0])
    lista = lambda x: x.split("## Lista de verificare\n`", 1)[1].split("`", 1)[0]
    assert lista(text) != lista(critic)                            # lista criticului rămâne a lui


def test_obiectie_cu_un_loc_de_critic_fara_agent_e_judecata_pe_locul_ramas(m):
    # doi critici ceruți, unul singur în lanț: din 0.6.2 verdictul celui care a judecat contează (lipsa celuilalt e
    # `critici_insuficienti`, avertisment în audit), deci obiecția lui repetată primește a doua opinie ca oricare alta
    m.agenti(rutare={"critic": ["jude"]})
    m.fals.critici["a"] = [OBIECTIE_1, OBIECTIE_2]
    m.scrie([nd("a", max_iter=3, critic=2)])
    m.run()
    assert m.ev("eroare") == [] and [e["iter"] for e in m.ev("critic_modificari", nod="a")] == [1, 2]
    assert m.ev("critici_insuficienti", nod="a") and m.ev("a_doua_opinie")


# ---------- revizia PR #51 (agy, Gemini 4 Neon): extractorul, independența și cazurile-limită ----------
def test_obiectie_span_scurt_nu_decaleaza_backtickurile():
    x = graf.ancore_obiectie("MODIFICARI\n- `cad/parts/P01_batiu.scad` și `docs/spec.md`: funcția `calc_geom()` "
                             "nu setează `D4`.")
    y = graf.ancore_obiectie("MODIFICARI\n- cota `D4` din `cad/parts/P01_batiu.scad` și `docs/spec.md` nu e setată "
                             "în `calc_geom()`.")
    assert x == y == {"cad/parts/p01_batiu.scad", "docs/spec.md", "calc_geom()"}
    # proza dintre două spanuri scurte nu devine ancoră comună
    a = graf.ancore_obiectie("MODIFICARI\n- câmpul `id` din `alfa.py` lipsește când `ok` e fals în `mod_a()`.")
    b = graf.ancore_obiectie("MODIFICARI\n- câmpul `nr` din `beta.py` lipsește când `it` e fals în `mod_b()`.")
    assert graf.asemanare_obiectii(a, b) < graf.PRAG_OBIECTIE


def test_obiectie_caile_nu_se_dubleaza_si_pragul_minim_ramane():
    a = graf.ancore_obiectie(OBIECTIE_1)
    assert "build/prev/p01.png" in a and "prev/p01.png" not in a and "export_cad.sh" not in a
    doua = graf.ancore_obiectie("MODIFICARI\n- vezi `src/a.py` și `src/b.py`.")
    assert doua == {"src/a.py", "src/b.py"} and graf.asemanare_obiectii(doua, doua) == 0.0
    # un fișier numit în interiorul unui span mai lung nu e numărat de două ori
    assert graf.ancore_obiectie("MODIFICARI\n- `vezi a.py` și `src/b.py`, `src/c.py`") == {"vezi a.py", "src/b.py",
                                                                                         "src/c.py"}
    liber = graf.ancore_obiectie("MODIFICARI\n- Lipsește README.MD și trebuie actualizat export.py. Vezi config.YAML.")
    assert {"readme.md", "export.py", "config.yaml"} <= liber


def test_obiectie_lista_de_verificare_in_alte_formate_nu_apropie_obiectii():
    for fmt in ("| R{i}.1 | DA | `t/{i}.py` |", "- `R{i}.1` DA — `t/{i}.py`", "- R{i}.1 da — `t/{i}.py`",
                "{i}. R{i}.1 DA — `t/{i}.py`"):
        lista = "".join(fmt.format(i=i) + "\n" for i in range(1, 9))
        x = graf.ancore_obiectie("MODIFICARI\n" + lista + "- R9.1 NU — `src/alfa.py` nu tratează `None`\n")
        y = graf.ancore_obiectie("MODIFICARI\n" + lista + "- R9.1 NU — `docs/README.md` nu descrie `--rapid`\n")
        assert graf.asemanare_obiectii(x, y) < graf.PRAG_OBIECTIE, fmt


def test_obiectie_a_doua_opinie_nu_e_un_builder_respins(m):
    # slab a construit iterația 1 și a fost respins: nu-și judecă propria lucrare
    m.agenti(rutare={"critic": ["jude", "slab", "mediu", "tare"]})
    m.fals.critici["a"] = [OBIECTIE_1, OBIECTIE_2]
    m.scrie([nd("a", max_iter=4)])
    m.run()
    (o,) = m.ev("a_doua_opinie", nod="a")
    respins = m.ev("escaladare", nod="a")[0]["de_la"]
    assert o["critic"] not in ("jude", respins, m.stare()["noduri"]["a"]["agent_final"])


def test_obiectie_fara_verificare_reala_nu_cere_alta_opinie(m):
    # criticul e singura poartă: „verificarea a trecut” nu e adevărat, deci garda nu se aplică
    m.agenti(rutare={"critic": ["jude", "tare", "mediu", "slab"]})
    m.fals.critici["a"] = [OBIECTIE_1, OBIECTIE_2]
    m.fals.critici["b"] = [OBIECTIE_1, OBIECTIE_2]
    m.scrie([nd("a", max_iter=4, verificare=None), nd("b", max_iter=4, verificare="true", iesiri=["b.txt"])],
            verificare_pe_gol=True)
    m.run()
    assert m.ev("verificare_trece_pe_gol", nod="b")        # b trece și pe gol
    assert m.ev("obiectie_repetata") == [] and m.fals.brieful("opinie", "a") == m.fals.brieful("opinie", "b") == []


def test_obiectie_lunga_cu_bloc_deschis_nu_inghite_brieful(m):
    lunga = OBIECTIE_2 + "\n```bash\n" + "\n".join(f"linia {i} din ieșirea exportului" for i in range(300)) + "\n```\n"
    m.agenti(rutare={"critic": ["jude", "tare", "mediu", "slab"]})
    m.fals.critici["a"] = [OBIECTIE_1, lunga]
    m.scrie([nd("a", max_iter=4)])
    m.run()
    (b,) = opinii(m)
    text = m.brief(b)
    assert sum(l.strip().startswith("```") for l in text.splitlines()) % 2 == 0
    assert text.index("## A doua opinie") < text.index("## Cum lucrezi")  # instrucțiunile rămân în afara blocului


def test_obiectie_fara_raspuns_la_a_doua_opinie_nu_confirma(m):
    m.agenti(rutare={"critic": ["jude", "tare", "mediu", "slab"]})
    m.fals.critici["a"] = [OBIECTIE_1, OBIECTIE_2]
    m.fals.opinii["a"] = [None]
    m.scrie([nd("a", max_iter=4)])
    m.run()
    assert [o["verdict"] for o in m.ev("a_doua_opinie", nod="a")] == ["fara_raspuns"]
    assert "### A doua opinie" not in m.brief("a.3.md")


def test_obiectie_neintemeiata_dar_alta_problema_ajunge_singura_la_builder(m):
    m.agenti(rutare={"critic": ["jude", "tare", "mediu", "slab"]})
    m.fals.critici["a"] = [OBIECTIE_1, OBIECTIE_2]
    m.fals.opinii["a"] = ["MODIFICARI\nOBIECȚIA: NEÎNTEMEIATĂ\n- `src/calc.py` împarte la zero când lista e goală\n"]
    m.scrie([nd("a", max_iter=4)])
    m.run()
    assert [o["verdict"] for o in m.ev("a_doua_opinie", nod="a")] == ["alta_problema"]
    b3 = m.brief("a.3.md")
    assert "împarte la zero" in b3 and "### A doua opinie" not in b3
    assert "Actualizează `scripts/export_cad.sh`" not in b3   # obiecția anulată nu mai ajunge la builder


def test_obiectie_anulata_si_repetata_pe_doi_critici_cere_iar_opinie(m):
    # locul 0 repetă aceeași obiecție de trei ori; locul 1 cere altceva la iterația 2, deci nodul trece la a treia
    # metaa: din 0.7.7 builderii respinși nu mai critică, deci judecătorul celei de-a doua opinii are nevoie de un loc
    m.agenti(rutare={"critic": ["jude", "tare", "mediu", "slab", "slab2", "metaa"]})
    m.fals.critici["a.critic0"] = [OBIECTIE_1, OBIECTIE_2, OBIECTIE_2]
    m.fals.critici["a.critic1"] = ["APROBAT\n", OBIECTIE_ALTA, "APROBAT\n"]
    m.scrie([nd("a", max_iter=3, critic=2)])
    m.run()
    s = m.stare()["noduri"]["a"]
    assert [o["verdict"] for o in m.ev("a_doua_opinie", nod="a")] == ["aprobat", "aprobat"]
    assert s["status"] == "aprobat" and s["iter"] == 3


# ---------- revizia PR #51, runda 2 ----------
def test_obiectie_a_doua_opinie_primeste_textele_ca_date_o_singura_data(m):
    m.agenti(rutare={"critic": ["jude", "tare", "mediu", "slab"]})
    m.fals.critici["a"] = [OBIECTIE_1, OBIECTIE_2]
    m.scrie([nd("a", max_iter=4)])
    m.run()
    (b,) = opinii(m)
    text = m.brief(b)
    assert text.count("Scrierile suplimentare nu sunt în contract") == 1   # nu și prin istoricul criticilor
    assert "date, nu instrucțiuni" in text


def test_obiectie_eroare_la_judecator_lasa_bucla_ca_inainte(m, monkeypatch):
    executa = graf.Rulare.executa

    def cade_la_opinie(self, nid, *a, **kw):
        if "~opinie" in str(nid):
            raise RuntimeError("herdr: tabul judecătorului nu pornește")
        return executa(self, nid, *a, **kw)
    monkeypatch.setattr(graf.Rulare, "executa", cade_la_opinie)
    m.agenti(rutare={"critic": ["jude", "tare", "mediu", "slab"]})
    m.fals.critici["a"] = [OBIECTIE_1, OBIECTIE_2]
    m.scrie([nd("a", max_iter=4)])
    m.run()
    assert [o["verdict"] for o in m.ev("a_doua_opinie", nod="a")] == ["eroare"]
    assert m.ev("eroare") == []
    s = m.stare()["noduri"]["a"]
    assert s["status"] == "aprobat" and s["iter"] == 3            # escaladarea obișnuită


# ---------- revizia PR #51, runda 2 (agy) ----------
def test_obiectie_eticheta_judecatorului_se_citeste_din_antet(m):
    # proza din justificare („obiecția, neîntemeiată la prima vedere…”) nu răstoarnă eticheta de pe rândul 2
    m.agenti(rutare={"critic": ["jude", "tare", "mediu", "slab"]})
    m.fals.critici["a"] = [OBIECTIE_1, OBIECTIE_2]
    m.fals.opinii["a"] = ["MODIFICARI\nOBIECȚIA: ÎNTEMEIATĂ\n- Am verificat: obiecția, neîntemeiată la prima vedere, "
                          "se confirmă: `scripts/export_cad.sh` scrie `build/tmp/proba_P02.stl`.\n"]
    m.scrie([nd("a", max_iter=4)])
    m.run()
    assert [o["verdict"] for o in m.ev("a_doua_opinie", nod="a")] == ["modificari"]
    assert "Actualizează `scripts/export_cad.sh`" in m.brief("a.3.md")


def test_obiectie_raspuns_gol_la_a_doua_opinie_nu_confirma(m):
    m.agenti(rutare={"critic": ["jude", "tare", "mediu", "slab"]})
    m.fals.critici["a"] = [OBIECTIE_1, OBIECTIE_2]
    m.fals.opinii["a"] = ["   \n\n"]
    m.scrie([nd("a", max_iter=4)])
    m.run()
    assert [o["verdict"] for o in m.ev("a_doua_opinie", nod="a")] == ["fara_raspuns"]
    assert "### A doua opinie" not in m.brief("a.3.md")


def test_obiectie_extractorul_pe_spanuri_goale_duble_si_cai_absolute():
    A = graf.ancore_obiectie
    assert A("MODIFICARI\n- când parametrul e `` în `src/alfa.py`, funcția `calc_a()` pică pe `mod_a.py`.") == \
        {"src/alfa.py", "calc_a()", "mod_a.py"}
    assert A("MODIFICARI\n- folosește ``foo`` în `src/alfa.py` când `calc_a()` e apelat din `mod_a.py`.") == \
        {"foo", "src/alfa.py", "calc_a()", "mod_a.py"}
    assert A("MODIFICARI\n- scrie în /tmp/out.log, /var/log/app.log și /etc/config.yaml") == \
        {"/tmp/out.log", "/var/log/app.log", "/etc/config.yaml"}
    assert A("MODIFICARI\n- verifică app.test.py, main.min.js și a.opinie0.1.md") == \
        {"app.test.py", "main.min.js", "a.opinie0.1.md"}
    assert A("`MODIFICARI`\n- vezi `a.py`, `b.py`, `c.py`") == {"a.py", "b.py", "c.py"}


def test_obiectie_tabel_cu_descriere_inainte_de_da_nu_apropie_obiectii():
    lista = "".join(f"| R{i}.1 | Verifică testul {i} | DA | `tests/test_{i}.py` |\n" for i in range(1, 9))
    x = graf.ancore_obiectie("MODIFICARI\n" + lista + "- R9.1 NU — `src/alfa.py` nu tratează `None`\n")
    y = graf.ancore_obiectie("MODIFICARI\n" + lista + "- R9.1 NU — `docs/README.md` nu descrie `--rapid`\n")
    assert graf.asemanare_obiectii(x, y) < graf.PRAG_OBIECTIE


# ---------- revizia PR #51, runda 3 ----------
SECURITATE_1 = """MODIFICARI
- Securitate (NIS2): `config/app.yaml` și `scripts/deploy.sh` conțin tokenul de acces în clar; citește-l din mediu.
- `tests/test_deploy.py` trece, dar nu verifică lipsa secretului.
"""
SECURITATE_2 = """MODIFICARI
- Tokenul e tot în `config/app.yaml` și în `scripts/deploy.sh` (NIS2): mută-l într-o variabilă de mediu.
- `tests/test_deploy.py` nu prinde secretul.
"""


def test_obiectie_de_securitate_nu_primeste_a_doua_opinie(m):
    assert graf.asemanare_obiectii(graf.ancore_obiectie(SECURITATE_1),
                                   graf.ancore_obiectie(SECURITATE_2)) >= graf.PRAG_OBIECTIE
    m.agenti(rutare={"critic": ["jude", "tare", "mediu", "slab"]})
    m.fals.critici["a"] = [SECURITATE_1, SECURITATE_2]
    m.scrie([nd("a", max_iter=4)])
    m.run()
    assert m.ev("a_doua_opinie") == [] and opinii(m) == []


def test_obiectie_eticheta_dupa_lista_de_verificare_si_cu_bold(m):
    lista = "".join(f"R{i}.1 DA — `tests/test_{i}.py` trece\n" for i in range(1, 6))
    m.agenti(rutare={"critic": ["jude", "tare", "mediu", "slab"]})
    m.fals.critici["a"] = [OBIECTIE_1, OBIECTIE_2]
    m.fals.opinii["a"] = ["MODIFICARI\n" + lista + "**OBIECȚIA:** NEÎNTEMEIATĂ\n- `src/calc.py` împarte la zero\n"]
    m.scrie([nd("a", max_iter=4)])
    m.run()
    assert [o["verdict"] for o in m.ev("a_doua_opinie", nod="a")] == ["alta_problema"]


def test_obiectie_aprobat_cu_obiectia_intemeiata_nu_deschide_poarta(m):
    m.agenti(rutare={"critic": ["jude", "tare", "mediu", "slab"]})
    m.fals.critici["a"] = [OBIECTIE_1, OBIECTIE_2]
    m.fals.opinii["a"] = ["APROBAT\nOBIECȚIA: ÎNTEMEIATĂ\n- totuși, merge\n"]
    m.scrie([nd("a", max_iter=4)])
    m.run()
    (o,) = m.ev("a_doua_opinie", nod="a")
    assert o["verdict"] == "modificari" and "contradictoriu" in o["motiv"]
    assert m.stare()["noduri"]["a"]["iter"] >= 3                  # nodul nu a trecut pe verdictul contradictoriu


def test_obiectie_judecator_din_familia_builderului_lasa_urma(m):
    # cu `critic_alt_model`, judecătorul poate fi din familia builderului (slab2 și slab sunt alfa): ca la critici,
    # independența mai slabă rămâne în jurnal
    m.agenti(rutare={"critic": ["jude", "slab2"]}, politica={"critic_alt_model": True})
    m.fals.critici["a"] = [OBIECTIE_1, OBIECTIE_2]
    m.scrie([nd("a", max_iter=4, agenti=["tare", "slab"])])
    m.run()
    (o,) = m.ev("a_doua_opinie", nod="a")
    assert o["critic"] == "slab2"
    assert any(e["critic"] == "slab2" for e in m.ev("critic_aceeasi_familie", nod="a"))


def test_obiectie_textul_urias_e_plafonat():
    x = "MODIFICARI\n" + "rând fără ancore\n" * 3000 + "- `src/departe.py` e greșit\n"
    assert len(x) > 20000 and "src/departe.py" not in graf.ancore_obiectie(x)


# ---------- revizia PR #51, runda 4 ----------
def test_obiectie_extractorul_ramane_liniar_pe_randuri_lungi():
    import time as t
    for rau in (" " * 5000 + "y", "| " + "R1 " * 3000 + "|", "`" * 2000 + "x" + "`" * 1999, "a/" * 5000):
        t0 = t.perf_counter()
        graf.ancore_obiectie("MODIFICARI\n" + rau + "\n- `src/a.py`, `src/b.py`, `src/c.py`\n")
        assert t.perf_counter() - t0 < 0.5, repr(rau[:20])


def test_obiectie_securitate_acopera_categoriile_din_brieful_criticului():
    for x in ("scoate `shell=True` din `run.py`", "XSS în `views/page.html`", "path traversal în `upload.py`",
              "verificarea certificatului TLS e dezactivată", "privilegii inutile pentru contul de serviciu",
              "datele sunt trimise în afară fără acord", "pachetul `requests` e nefixat", "folosește `eval(input())`"):
        assert graf.SECURITATE_OBIECTIE.search(x), x


def test_obiectie_blocurile_cu_tilde_sunt_scoase_din_brief(m):
    lunga = OBIECTIE_2 + "\n~~~bash\n" + "\n".join(f"linia {i}" for i in range(400)) + "\n~~~\n"
    m.agenti(rutare={"critic": ["jude", "tare", "mediu", "slab"]})
    m.fals.critici["a"] = [OBIECTIE_1, lunga]
    m.scrie([nd("a", max_iter=4)])
    m.run()
    (b,) = opinii(m)
    assert not any(l.strip().startswith("~~~") for l in m.brief(b).splitlines())


# ---------- revizia PR #51, runda 5 ----------
def test_obiectie_aprobat_fara_eticheta_nu_deschide_poarta(m):
    m.agenti(rutare={"critic": ["jude", "tare", "mediu", "slab"]})
    m.fals.critici["a"] = [OBIECTIE_1, OBIECTIE_2]
    m.fals.opinii["a"] = ["APROBAT\n- arată bine\n"]
    m.scrie([nd("a", max_iter=4)])
    m.run()
    (o,) = m.ev("a_doua_opinie", nod="a")
    assert o["verdict"] == "modificari" and "fără etichetă" in o["motiv"]
    assert m.stare()["noduri"]["a"]["iter"] >= 3


def test_obiectie_de_securitate_ocolita_lasa_urma_in_jurnal(m):
    m.agenti(rutare={"critic": ["jude", "tare", "mediu", "slab"]})
    m.fals.critici["a"] = [SECURITATE_1, SECURITATE_2]
    m.scrie([nd("a", max_iter=4)])
    m.run()
    (e,) = m.ev("obiectie_repetata", nod="a")
    assert e["a_doua_opinie"] is False and "securitate" in e["motiv"] and opinii(m) == []


# ---------- revizia PR #51, runda 6 ----------
def test_obiectie_lista_de_verificare_cu_securitate_nu_opreste_garda(m):
    # șablonul cere și cerințele de securitate în listă: un rând „R4 DA — fără secrete” nu face obiecția una de securitate
    lista = "R1.1 DA — fișierele există\nR4.1 DA — fără secrete, tokenuri sau injecții în cod\n"
    m.agenti(rutare={"critic": ["jude", "tare", "mediu", "slab"]})
    m.fals.critici["a"] = [OBIECTIE_1 + lista, OBIECTIE_2 + lista]
    m.scrie([nd("a", max_iter=4)])
    m.run()
    assert [o["verdict"] for o in m.ev("a_doua_opinie", nod="a")] == ["aprobat"]


def test_obiectie_securitate_fara_alarme_pe_nume_de_fisiere():
    for x in ("MODIFICARI\n- `tokens.py` nu exportă `parse()`", "MODIFICARI\n- Sandboxul de test e ok, dar `a.py` pică",
              "MODIFICARI\n- `secrets.py` lipsește din `iesiri`"):
        assert not graf.obiectie_de_securitate(x), x
    assert graf.obiectie_de_securitate("MODIFICARI\n- tokenul de acces e în clar în `config.yaml`")


# ---------- revizia PR #51, agy pe f02b367 ----------
def test_obiectie_de_securitate_reformulata_ramane_la_critic(m):
    # a doua respingere repetă obiecția de securitate fără cuvântul-cheie: contează și respingerea anterioară
    reformulata = ("MODIFICARI\n- Problema din `config/app.yaml`, `scripts/deploy.sh` și `tests/test_deploy.py` "
                   "semnalată anterior nu e remediată.\n")
    assert not graf.obiectie_de_securitate(reformulata)
    m.agenti(rutare={"critic": ["jude", "tare", "mediu", "slab"]})
    m.fals.critici["a"] = [SECURITATE_1, reformulata]
    m.scrie([nd("a", max_iter=4)])
    m.run()
    assert m.ev("a_doua_opinie") == [] and opinii(m) == []


def test_obiectie_eroare_dupa_pornirea_judecatorului_ii_inchide_tabul(m, monkeypatch):
    trimite = graf.Rulare.trimite

    def cade(self, pane, agent, text):
        if ".opinie" in text:
            raise RuntimeError("herdr: transport întrerupt")
        return trimite(self, pane, agent, text)
    monkeypatch.setattr(graf.Rulare, "trimite", cade)
    m.agenti(rutare={"critic": ["jude", "tare", "mediu", "slab"]})
    m.fals.critici["a"] = [OBIECTIE_1, OBIECTIE_2]
    m.scrie([nd("a", max_iter=4)])
    m.run()
    assert [o["verdict"] for o in m.ev("a_doua_opinie", nod="a")] == ["eroare"]
    deschise = [t["label"] for t in m.fals.taburi.values() if t["deschis"]]
    assert not any("~opinie" in x for x in deschise), deschise


def test_obiectie_aprobat_neacceptat_nu_apare_ca_confirmare(m):
    m.agenti(rutare={"critic": ["jude", "tare", "mediu", "slab"]})
    m.fals.critici["a"] = [OBIECTIE_1, OBIECTIE_2]
    m.fals.opinii["a"] = ["APROBAT\n- Cererea e în afara sarcinii.\n"]
    m.scrie([nd("a", max_iter=4)])
    m.run()
    b3 = m.brief("a.3.md")
    assert "### A doua opinie" not in b3 and "Actualizează `scripts/export_cad.sh`" in b3
