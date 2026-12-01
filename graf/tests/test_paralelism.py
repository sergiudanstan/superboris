"""Paralelism în planuri: poarta deterministă (`probleme_paralelism`), măsura din retro (`concurenta`), evenimentul
`forma` și interpretorul din comenzile generate. Căile de Windows se simulează cu șiruri (`C:\\...`), nu cu o mașină Windows."""
import shlex
import sys
from pathlib import Path, PureWindowsPath

import pytest
import yaml

import graf


def nd(i, dep=None, **kw):
    n = {"id": i, "tip": "cod", "brief": f"Lucrează la {i}."}
    if dep:
        n["depinde_de"] = dep
    return {**n, **kw}


def P(noduri, dir_="/proj", **kw):
    return graf.probleme_paralelism({n["id"]: n for n in noduri}, dir_, **kw)


# ---------- C2: muchie = fișier ----------
def test_muchie_fara_fisier_consumat_e_eroare_si_cu_intrari_e_ok():
    a = nd("a", iesiri=["a.py"])
    r = P([a, nd("b", ["a"], intrari=["x.py"], iesiri=["b.py"])], strict=True)
    assert len(r["erori"]) == 1 and "b depinde de a" in r["erori"][0]
    assert P([a, nd("b", ["a"], intrari=["a.py"], iesiri=["b.py"])], strict=True)["erori"] == []  # perturbare


def test_protejat_nu_justifica_muchia():
    a = nd("a", iesiri=["src/a.py"])
    b = nd("b", ["a"], intrari=[], iesiri=["b.py"], protejat=["src/**"])
    assert P([a, b], strict=True)["erori"], "protejat: [src/**] nu trebuie să scape muchia"
    assert not P([a, dict(b, intrari=["src/a.py"])], strict=True)["erori"]


def test_strict_cere_intrari_iar_fara_strict_e_un_singur_avertisment():
    noduri = [nd("a", iesiri=["a.py"]), nd("b", ["a"]), nd("c", ["a"])]
    assert len(P(noduri, strict=True)["erori"]) == 2 and all("`intrari`" in e for e in P(noduri, strict=True)["erori"])
    r = P(noduri)
    assert r["erori"] == [] and sum("fără `intrari`" in w for w in r["avertismente"]) == 1


def test_grafurile_de_analiza_nu_cer_intrari():
    noduri = [nd("an1", tip="analiza", iesiri=["x.md"]), nd("an2", ["an1"], tip="analiza", iesiri=["y.md"])]
    assert P(noduri, strict=True) == {"erori": [], "avertismente": [], "latime": [1, 1]}


def test_muchia_spre_un_nod_fara_iesiri_se_avertizeaza_nu_se_respinge():
    r = P([nd("a"), nd("b", ["a"], intrari=["a.py"], iesiri=["b.py"])], strict=True)
    assert r["erori"] == [] and any("nu se poate verifica" in w for w in r["avertismente"])


def test_intrari_care_acopera_tot_pe_un_nod_cu_dependenti_e_eroare():
    for tot in (".", "*", "**", "**/*"):
        noduri = [nd("a", iesiri=["a.py"]), nd("b", ["a"], intrari=[tot], iesiri=["b.py"]), nd("c", ["b"], intrari=["b.py"])]
        assert any("acoperă tot" in e for e in P(noduri, strict=True)["erori"]), tot
    final = [nd("a", iesiri=["a.py"]), nd("integrare", ["a"], intrari=["**"], iesiri=["i.py"])]
    assert P(final, strict=True)["erori"] == []  # nodul final poate citi tot


def test_exceptiile_scot_muchiile_spre_plannerii_si_domeniul_limiteaza_erorile():
    noduri = [nd("plan", tip="planner"), nd("x", ["plan"]), nd("v1", iesiri=["v.py"]), nd("v2", ["v1"])]
    assert P(noduri, strict=True, exceptii={"plan"}, noi={"x"})["erori"] == []
    r = P(noduri, strict=True, exceptii={"plan"}, noi={"x", "v2"})
    assert len(r["erori"]) == 1 and "v2" in r["erori"][0]


# ---------- C3: ce justifică o muchie ----------
def test_muchie_justificata_prin_intrari_iesire_comuna_sau_resursa():
    a = nd("a", iesiri=["model.py"], resurse=["gpu"])
    assert not P([a, nd("b", ["a"], intrari=["model.py"])], strict=True)["erori"]
    assert not P([a, nd("b", ["a"], intrari=[], iesiri=["model.py"])], strict=True)["erori"]   # extinde același fișier
    assert not P([a, nd("b", ["a"], intrari=[], resurse=["gpu"])], strict=True)["erori"]
    assert P([a, nd("b", ["a"], intrari=[], resurse=["port"])], strict=True)["erori"]          # perturbare: altă resursă


# ---------- C4: perechi neordonate ----------
def test_perechi_neordonate_nu_scriu_acelasi_lucru():
    scriu = P([nd("a", iesiri=["web/app.js"]), nd("b", iesiri=["web/app.js"])])
    assert len(scriu["erori"]) == 1 and "scriu același fișier" in scriu["erori"][0]
    prot = P([nd("a", protejat=["tests/**"]), nd("b", iesiri=["tests/test_x.py"])])   # incidentul fanuc din 22.11
    assert len(prot["erori"]) == 1 and "a are în `protejat`" in prot["erori"][0]
    assert len(P([nd("b", protejat=["tests/**"]), nd("a", iesiri=["tests/test_x.py"])])["erori"]) == 1  # și invers
    res = P([nd("a", resurse=["GPU"]), nd("b", resurse=["gpu"])])
    assert len(res["erori"]) == 1 and "aceeași resursă" in res["erori"][0]


def test_perechile_legate_sau_ordonate_tranzitiv_sunt_ok():
    a, c = nd("a", iesiri=["f.py"], resurse=["gpu"]), nd("c", ["b"], intrari=["g.py"], iesiri=["f.py"], resurse=["gpu"])
    b = nd("b", ["a"], intrari=["f.py"], iesiri=["g.py"])
    assert P([a, b, c], strict=True)["erori"] == []                       # a și c ordonate prin b
    c_liber = dict(c, depinde_de=[])
    erori = P([a, b, c_liber], strict=True)["erori"]                      # perturbare: c scos din lanț
    assert len(erori) == 4                                                # scrierea, resursa și citirile în ambele sensuri
    for text in ("a și c pot rula deodată și scriu același fișier", "a și c pot rula deodată și au aceeași resursă",
                 "c citește ce scrie b", "b citește ce scrie c"):
        assert any(text in e for e in erori), text


def test_regula_2_nu_arunca_pe_cicluri_si_dependente_inexistente():
    r = P([nd("a", ["b"]), nd("b", ["a"]), nd("c", ["nu_exista"])])
    assert r["erori"] == [] or isinstance(r["erori"], list)


# ---------- C5: normalizarea căilor, la fel pe macOS și pe Windows ----------
@pytest.mark.parametrize("dir_", ["/Users/sara/proj", "C:\\Users\\Sara\\proj", "C:/Users/Sara/proj"])
@pytest.mark.parametrize("x, y", [
    ("tests/test_*.py", "tests/test_kin.py"),
    ("web/", "web/index.html"),
    ("web", "web\\index.html"),
    ("src\\a.py", "./src/a.py"),
    ("SRC/A.PY", "src/a.py"),
    ("web/../src/a.py", "src/a.py"),
    (".", "orice/fisier.txt"),
    ("tests\\*", "tests/sub/x.py"),
])
def test_normalizare_acelasi_rezultat_pe_toate_sistemele(dir_, x, y):
    assert graf.suprapuse(graf.norm(x, dir_), graf.norm(y, dir_)), (x, y)
    assert P([nd("a", iesiri=[x]), nd("b", iesiri=[y])], dir_)["erori"], (x, y)
    assert not graf.suprapuse(graf.norm("src/a.py", dir_), graf.norm("src/b.py", dir_))   # perturbare


@pytest.mark.parametrize("dir_, abs_", [
    ("/Users/sara/proj", "/Users/sara/proj/src/a.py"),
    ("/Users/sara/proj/", "/Users/sara/proj/src/a.py"),
    ("C:\\Users\\Sara\\proj", "C:\\users\\sara\\PROJ\\src\\a.py"),
    ("C:\\Users\\Sara\\proj", "c:/Users/Sara/proj/src/a.py"),
])
def test_calea_absoluta_de_sub_dir_devine_relativa(dir_, abs_):
    assert graf.norm(abs_, dir_) == "src/a.py"
    assert graf.norm("/alt/loc/src/a.py", dir_) != "src/a.py"                              # perturbare: din afara dir
    assert graf.norm("C:/Users/Sara/proj2/src/a.py", "C:\\Users\\Sara\\proj") != "src/a.py"  # nu doar prefix de șir


def test_tilda_se_expandeaza(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    d = tmp_path / "proj"
    assert graf.norm("~/proj/src/a.py", d) == "src/a.py"
    assert graf.norm("~\\proj\\src\\a.py", d) == "src/a.py"
    assert graf.norm("~/alt/a.py", d) != "src/a.py"


def test_campuri_de_orice_tip_nu_arunca():
    noduri = {"a": {"id": "a", "iesiri": "a.py", "intrari": None, "protejat": ("x/**",), "resurse": "gpu", "depinde_de": None},
              "b": {"id": "b", "depinde_de": "a", "intrari": "a.py", "iesiri": 5},
              "c": {"id": "c", "iesiri": {"x": 1}, "intrari": [None, "", "  "], "resurse": 3.5},
              "d": "nu e dict"}
    r = graf.probleme_paralelism(noduri, "/proj", strict=True, max_taburi=2)
    assert set(r) == {"erori", "avertismente", "latime"}
    assert graf.lista("a") == ["a"] and graf.lista(None) == [] and graf.lista(["a", None, " "]) == ["a"]


# ---------- C6: avertismente de formă ----------
def lant(n=3, **cu):
    return [nd(f"n{k}", [f"n{k - 1}"] if k else None, iesiri=[f"f{k}.py"], intrari=[f"f{k - 1}.py"] if k else [], **cu)
            for k in range(n)]


def test_graf_lant_se_avertizeaza_dar_nu_se_respinge():
    r = P(lant(3), strict=True)
    assert r["erori"] == [] and r["latime"] == [1, 1, 1] and any("graf lanț" in w for w in r["avertismente"])
    assert not any("graf lanț" in w for w in P(lant(2), strict=True)["avertismente"])          # sub 3 noduri
    assert not any("graf lanț" in w for w in P([nd("a", iesiri=["f.py"]), nd("b", iesiri=["f.py"], depinde_de=["a"], intrari=[]),
                                                  nd("c", ["b"], iesiri=["f.py"], intrari=[])], strict=True)["avertismente"])  # lanț de scrieri comune
    lat = [nd("a", iesiri=["a.py"]), nd("b", ["a"], intrari=["a.py"], iesiri=["b.py"]), nd("c", ["a"], intrari=["a.py"], iesiri=["c.py"])]
    assert not any("graf lanț" in w for w in P(lat, strict=True)["avertismente"])               # lățime 2


def test_lantul_de_resurse_comune_nu_se_avertizeaza():
    assert not any("graf lanț" in w for w in P(lant(3, resurse=["gpu"]), strict=True)["avertismente"])


def test_nod_care_poate_fi_impartit():
    t = nd("teste", iesiri=["tests/test_kin.py", "tests/test_web.py"])
    a = nd("kin", ["teste"], intrari=["tests/test_kin.py"], iesiri=["kin.py"])
    b = nd("web", ["teste"], intrari=["tests/test_web.py"], iesiri=["web.py"])
    w = [x for x in P([t, a, b], strict=True)["avertismente"] if "poate fi împărțit" in x]
    assert len(w) == 1 and "kin citește tests/test_kin.py" in w[0] and "web citește tests/test_web.py" in w[0]
    # perturbare: citesc aceeași parte -> nu se mai împarte
    assert not [x for x in P([t, a, dict(b, intrari=["tests/test_kin.py"])], strict=True)["avertismente"] if "împărțit" in x]
    # perturbare: ordonați între ei -> nu se mai împarte
    assert not [x for x in P([t, a, dict(b, depinde_de=["teste", "kin"])], strict=True)["avertismente"] if "împărțit" in x]


def test_latimea_peste_max_taburi_si_latime_pe_nivel():
    noduri = [nd("r", iesiri=["r.py"])] + [nd(f"x{k}", ["r"], intrari=["r.py"], iesiri=[f"x{k}.py"]) for k in range(4)] \
        + [nd("fin", [f"x{k}" for k in range(4)], intrari=["x0.py"], iesiri=["fin.py"])]
    r = P(noduri, strict=True, max_taburi=3)
    assert r["latime"] == [1, 4, 1] and any("max_taburi 3" in w for w in r["avertismente"])
    assert not any("max_taburi" in w for w in P(noduri, strict=True, max_taburi=4)["avertismente"])


# ---------- C7: valideaza (CLI) ----------
def test_valideaza_graful_principal(m, capsys):
    a = nd("a", iesiri=["a.py"])
    m.scrie([a, nd("b", ["a"], intrari=["a.py"], iesiri=["b.py"]), nd("c", ["a"], intrari=["a.py"], iesiri=["c.py"])])
    assert m.cli("valideaza", m.gfile) == 0
    assert capsys.readouterr().out.startswith("OK: 3 noduri valide")
    m.scrie([a, nd("b", ["a"], intrari=["altceva.py"], iesiri=["b.py"])])                       # perturbare
    cod = m.cli("valideaza", m.gfile)
    assert isinstance(cod, str) and cod.startswith("INVALID:") and "b depinde de a" in cod


def test_valideaza_graful_principal_cere_intrari_pe_orice_muchie(m):
    m.scrie([nd("a", iesiri=["a.py"]), nd("b", ["a"])])
    cod = m.cli("valideaza", m.gfile)
    assert isinstance(cod, str) and cod.startswith("INVALID:") and "nu are `intrari`" in cod


def test_valideaza_graful_principal_nu_judeca_muchiile_spre_planner(m):
    m.scrie([nd("plan", tip="planner", iesiri=["_graf/graf_nou/plan.yaml"]), nd("x", ["plan"], iesiri=["x.py"])])
    assert m.cli("valideaza", m.gfile) == 0


def test_valideaza_graf_fara_noduri(m, capsys):
    m.scrie([])
    assert m.cli("valideaza", m.gfile) == 0
    assert "OK: 0 noduri (nodurile vin de la planner)" in capsys.readouterr().out


def test_valideaza_graful_de_analiza_fara_intrari_si_fara_avertismente(m, capsys):
    for mod, n in (("lentile", 4), ("decizie", 1)):
        m.scrie([], sarcina="Un modul care adună două numere.", analiza=mod)
        g = graf.graf_analiza(m.gfile)
        assert g == m.gd / "analiza" / "graf.yaml"
        assert m.cli("valideaza", g) == 0
        iesire = capsys.readouterr().out
        assert f"OK: {n} noduri valide" in iesire and "AVERTISMENT" not in iesire


def test_valideaza_fragmentul_judeca_doar_nodurile_noi(m, capsys):
    m.scrie([nd("plan", tip="planner"), nd("vechi", iesiri=["v.py"]), nd("vechi2", ["vechi"])])     # vechi2 ar fi invalid, dar nu e nou
    frag = m.gd / "graf_nou" / "plan.yaml"
    frag.parent.mkdir(exist_ok=True)
    nou = nd("nou", verificare="test -f n.py", iesiri=["n.py"])      # muchia implicită spre planner nu se judecă
    frag.write_text(yaml.safe_dump([nou]), encoding="utf-8")
    assert m.cli("valideaza", frag) == 0
    assert "OK: 1 noduri valide" in capsys.readouterr().out
    frag.write_text(yaml.safe_dump([dict(nou, depinde_de=["vechi"])]), encoding="utf-8")            # perturbare: muchie reală, fără intrari
    cod = m.cli("valideaza", frag)
    assert isinstance(cod, str) and cod.startswith("INVALID:") and "nou depinde de vechi" in cod and "vechi2" not in cod
    frag.write_text(yaml.safe_dump([dict(nou, depinde_de=["vechi"], intrari=["v.py"])]), encoding="utf-8")
    assert m.cli("valideaza", frag) == 0


def test_valideaza_fragmentul_respinge_scrierea_comuna_cu_un_nod_existent(m):
    m.scrie([nd("plan", tip="planner"), nd("vechi", iesiri=["web/app.js"])])
    frag = m.gd / "graf_nou" / "plan.yaml"
    frag.parent.mkdir(exist_ok=True)
    frag.write_text(yaml.safe_dump([nd("nou", verificare="true", iesiri=["web/app.js"])]), encoding="utf-8")
    cod = m.cli("valideaza", frag)
    assert isinstance(cod, str) and "scriu același fișier" in cod


def test_valideaza_avertismentele_se_tiparesc_dupa_ok_cu_exit_0(m, capsys):
    m.scrie(lant(3, verificare="true"))
    assert m.cli("valideaza", m.gfile) == 0
    linii = capsys.readouterr().out.splitlines()
    assert linii[0].startswith("OK:") and linii[1].startswith("AVERTISMENT: graf lanț")


def test_valideaza_arata_avertismentele_si_langa_erori(m):
    """Plannerul vede tot dintr-o singură rulare: lanțul se semnalează și când graful are deja erori."""
    noduri = lant(3, verificare="true")
    del noduri[1]["intrari"]                                    # eroare: n1 depinde de n0 fără `intrari`
    m.scrie(noduri)
    iesire = str(m.cli("valideaza", m.gfile))
    assert iesire.startswith("INVALID:") and "nu are `intrari`" in iesire and "AVERTISMENT: graf lanț" in iesire


def test_valideaza_fisier_inexistent_sau_stricat_nu_da_traceback(m, tmp_path):
    assert str(m.cli("valideaza", tmp_path / "nu_exista.yaml")).startswith("INVALID:")
    m.scrie([nd("a", brief="")])
    assert str(m.cli("valideaza", m.gfile)).startswith("INVALID:")


# ---------- C9: concurența măsurată ----------
def ev(ev_, nod, minute_):
    return {"t": f"2026-11-26T10:{minute_:02d}:00", "nod": nod, "ev": ev_}


def test_concurenta_pe_evenimente_sintetice():
    e = [ev("start", "a", 0), ev("start", "b", 1), ev("start", "a~critic0", 2), ev("aprobat", "a", 2),
         ev("aprobat", "b", 3)]
    c = graf.concurenta(e, ["a", "b"])
    assert (c["maxima"], c["minute_nod"], c["minute_activ"]) == (2, 4.0, 3.0) and c["medie"] == pytest.approx(4 / 3)


def test_pauza_de_dinaintea_unei_porniri_nu_se_socoteste_activa():
    e = [ev("start", "a", 0), ev("pornire", "_graf", 30), ev("start", "a", 32), ev("aprobat", "a", 33)]
    c = graf.concurenta(e, ["a"])
    assert c["minute_nod"] == 1.0 and c["minute_activ"] == 1.0 and c["maxima"] == 1
    fara = graf.concurenta([e[0], e[2], e[3]], ["a"])            # perturbare: fără `pornire`, timpul mort intră în calcul
    assert fara["minute_nod"] == 33.0


def test_nodul_reluat_face_doua_segmente():
    e = [ev("start", "a", 0), ev("esuat", "a", 1), ev("start", "a", 5), ev("start", "a~critic0", 5),
         ev("aprobat", "a", 6)]
    c = graf.concurenta(e, ["a"])
    assert c["minute_nod"] == 2.0 and c["minute_activ"] == 2.0 and c["maxima"] == 1


def test_concurenta_fara_nicio_activitate_da_cratima_si_ignora_ce_nu_e_in_ids():
    assert graf.concurenta([], ["a"]) == {"minute_nod": 0.0, "minute_activ": 0.0, "maxima": 0, "medie": "-"}
    e = [ev("start", "_plan~critic0", 0), ev("start", "z", 1), ev("aprobat", "z", 2)]
    assert graf.concurenta(e, ["a"])["maxima"] == 0


def citeste_retro(m):
    return (m.gd / "retro.md").read_text(encoding="utf-8")


def test_doua_noduri_independente_ruleaza_efectiv_deodata(m):
    """Răspunsul primului builder e ținut pe loc până sosește și brieful celuilalt: un runner care le rulează serial
    (sau ține un lock cât durează promptul) nu mai trimite al doilea prompt, deci testul nu trece."""
    sosite = set()

    def retine(ctx):
        if ctx.fel != "builder":
            return False
        sosite.add(ctx.nod)
        return len(sosite) < 2

    m.fals.retine = retine
    m.fals.stare_agent = {"slab": "working"}
    m.scrie([nd("a", iesiri=["a.txt"], verificare="test -f a.txt", critic=0),
             nd("b", iesiri=["b.txt"], verificare="test -f b.txt", critic=0)])
    assert m.run() == 0
    assert sosite == {"a", "b"}
    text = citeste_retro(m)
    assert "Paralelism: lățime pe nivel [2]" in text and "maximă 2" in text


def test_lantul_are_concurenta_maxima_1(m):
    m.scrie([nd("a", iesiri=["a.txt"], verificare="test -f a.txt", critic=0),
             nd("b", ["a"], intrari=["a.txt"], iesiri=["b.txt"], verificare="test -f b.txt", critic=0)])
    assert m.run() == 0
    assert "lățime pe nivel [1, 1]" in citeste_retro(m) and "maximă 1" in citeste_retro(m)


def test_fiecare_run_scrie_pornire_si_jurnalul_vechi_fara_pornire_se_citeste(m):
    m.scrie([nd("a", iesiri=["a.txt"], verificare="test -f a.txt", critic=0)])
    assert m.run() == 0
    assert len(m.ev("pornire")) == 1 and m.ev("pornire")[0]["nod"] == "_graf"
    m.run("resume")
    assert len(m.ev("pornire")) == 2
    f = m.gd / "log" / "evenimente.jsonl"
    f.write_text("".join(l + "\n" for l in f.read_text(encoding="utf-8").splitlines() if '"pornire"' not in l), encoding="utf-8")
    R = graf.Rulare(m.gfile, resume=True)
    R.retro()
    assert "Paralelism:" in citeste_retro(m)


# ---------- C10: forma, graf_propus, raportul pentru critici, Meta ----------
def test_forma_dupa_revizia_planului_si_planul_efectiv_are_intrari(m):
    m.scrie([nd("a", iesiri=["a.txt"], verificare="test -f a.txt", resurse=["gpu"]),
             nd("b", ["a"], intrari=["a.txt"], iesiri=["b.txt"], verificare="test -f b.txt")],
            sarcina="Două fișiere.", revizie_plan="complet")
    assert m.run() == 0
    f = m.ev("forma")
    assert f and f[0]["declansator"] == "plan" and f[0]["latime"] == [1, 1] and f[0]["erori"] == []
    ordine = [(e["nod"], e["ev"]) for e in m.ev()]
    assert ordine.index(("_graf", "forma")) > max(i for i, e in enumerate(ordine) if e[0] == "_plan")
    plan = yaml.safe_load((m.gd / "plan_efectiv.yaml").read_text(encoding="utf-8"))
    assert plan["b"]["intrari"] == ["a.txt"] and plan["a"]["resurse"] == ["gpu"]


def test_criticii_planului_primesc_raportul_determinist(m):
    m.scrie([nd("a", iesiri=["f.txt"], verificare="true"), nd("b", iesiri=["f.txt"], verificare="true")],
            sarcina="Două noduri pe același fișier.", revizie_plan="complet")
    with pytest.raises(SystemExit, match="scriu același fișier"):
        m.run()
    assert not m.ev("start", nod="a") and not m.ev("start", nod="b")
    for k in (0, 1):
        brief = m.brief(f"_plan.critic{k}.md")
        assert "Raportul determinist" in brief and "lățime pe nivel [2]" in brief and "scriu același fișier" in brief
        assert "serializare doar dacă implementările" in brief


def test_forma_dupa_graf_nou_si_graf_propus_incepe_cu_latimea(m):
    def planner(ctx):
        f = ctx.gd / "graf_nou" / "plan.yaml"
        f.write_text(yaml.safe_dump([
            nd("x", verificare="test -f x.txt", iesiri=["x.txt"]), nd("y", verificare="test -f y.txt", iesiri=["y.txt"])]),
            encoding="utf-8")
    m.fals.builderi["plan"] = planner
    m.scrie([{"id": "plan", "tip": "planner", "brief": "Planifică.", "iesiri": ["_graf/graf_nou/plan.yaml"],
              "critic": 0, "verificare": "test -f _graf/graf_nou/plan.yaml"}], aprobare=True)
    assert m.run() == 3
    f = m.ev("forma", declansator="graf_nou")
    assert f and f[0]["latime"] == [1, 2] and f[0]["erori"] == []
    propus = (m.gd / "graf_propus.md").read_text(encoding="utf-8")
    assert propus.startswith("Lățime pe nivel: [1, 2]") and "```mermaid" in propus


def test_graf_propus_arata_avertismentele(m):
    m.scrie(lant(3, verificare="true", critic=0), aprobare=True, revizie_plan=True, sarcina="Lanț.")
    assert m.run() == 3
    propus = (m.gd / "graf_propus.md").read_text(encoding="utf-8")
    assert propus.startswith("Lățime pe nivel: [1, 1, 1]") and "avertisment: graf lanț" in propus


def test_forma_nu_opreste_rularea_cand_raportul_arunca(m, monkeypatch):
    def rupt(*a, **k):
        raise RuntimeError("defect")
    monkeypatch.setattr(graf, "probleme_paralelism", rupt)
    m.scrie([nd("a", iesiri=["a.txt"], verificare="test -f a.txt", critic=0)])
    assert m.run() == 0
    assert m.ev("forma_eroare") and not m.ev("forma")


def test_forma_dupa_aplica_meta_cu_schimbari(m):
    m.scrie([nd("a", iesiri=["a.txt"], verificare="test -f a.txt")])
    R = graf.Rulare(m.gfile)
    assert R.aplica_meta([{"actiune": "adauga", "noduri": [nd("c", ["a"], intrari=["a.txt"], iesiri=["c.txt"])]}], "a")
    f = m.ev("forma", declansator="meta")
    assert f and f[0]["latime"] == [1, 1]
    assert not R.aplica_meta([{"actiune": "continua"}], "a") and len(m.ev("forma", declansator="meta")) == 1


def test_meta_cu_scriere_comuna_e_decizie_invalida(m):
    m.scrie([nd("a", iesiri=["a.txt"], verificare="test -f a.txt")])
    R = graf.Rulare(m.gfile)
    noi = [nd("x", iesiri=["web/app.js"]), nd("y", iesiri=["web/app.js"])]
    with pytest.raises(ValueError, match="scriu același fișier"):
        R.aplica_meta([{"actiune": "adauga", "noduri": noi}], "a")
    assert set(R.noduri) == {"a"}                                      # nimic aplicat
    ok = [nd("x", iesiri=["web/app.js"]), nd("y", ["x"], iesiri=["web/app.js"])]
    assert R.aplica_meta([{"actiune": "adauga", "noduri": ok}], "a") and "y" in R.noduri   # perturbare: legate -> trece


def test_meta_nu_aplica_regula_1_si_nu_judeca_perechile_vechi(m):
    """Rulările vechi reluate își păstrează deciziile: muchie fără `intrari` și o pereche veche cu hazard nu o opresc."""
    m.scrie([nd("a", iesiri=["f.txt"]), nd("b", iesiri=["f.txt"]), nd("c", iesiri=["c.txt"])])
    R = graf.Rulare(m.gfile)
    assert R.aplica_meta([{"actiune": "adauga", "noduri": [nd("d", ["c"], iesiri=["d.txt"])]}], "c")


def test_decizia_meta_cu_scriere_comuna_se_logheaza_ca_invalida(m):
    noi = [nd("x", iesiri=["web/app.js"], verificare="true", critic=0), nd("y", iesiri=["web/app.js"], verificare="true", critic=0)]
    m.fals.meta = [{"decizie": "adapteaza", "motiv": "test", "actiuni": [{"actiune": "adauga", "noduri": noi}]}]
    m.scrie([nd("a", iesiri=["a.txt"], verificare="test -f a.txt", critic=0),
             nd("z", ["a"], intrari=["a.txt"], iesiri=["z.txt"], verificare="test -f z.txt", critic=0)], meta="mereu")
    assert m.run() == 0
    inv = m.ev("meta_decizie_invalida")
    assert inv and "scriu același fișier" in inv[0]["err"]
    assert "x" not in m.stare()["noduri"]


# ---------- C11: câmpurile noi ----------
def test_intrari_si_resurse_sunt_campuri_de_nod(m):
    assert {"intrari", "resurse"} <= set(graf.Rulare.CAMPURI_NOD)
    m.scrie([nd("a", iesiri=["a.txt"]), nd("b", ["a"], intrari=["a.txt"], resurse=["gpu"])])
    R = graf.Rulare(m.gfile)
    plan = yaml.safe_load(R.plan_yaml())
    assert plan["b"]["intrari"] == ["a.txt"] and plan["b"]["resurse"] == ["gpu"]
    R.aplica_meta([{"actiune": "modifica", "nod": "b", "intrari": ["a.txt", "b.txt"], "resurse": ["port"]}], "a")
    assert R.noduri["b"]["intrari"] == ["a.txt", "b.txt"] and R.noduri["b"]["resurse"] == ["port"]
    assert yaml.safe_load(R.plan_yaml())["b"]["resurse"] == ["port"]


# ---------- C12: interpretorul din comenzile generate ----------
def interpretor():
    return shlex.quote(graf.cale(sys.executable))


def test_comenzile_generate_folosesc_interpretorul_curent(m, monkeypatch):
    m.scrie([], sarcina="Un modul care adună două numere.")
    g = yaml.safe_load(graf.graf_analiza(m.gfile).read_text(encoding="utf-8"))
    for n in g["noduri"]:
        assert n["verificare"].startswith(interpretor() + " "), n["verificare"]
    m.scrie([{"id": "plan", "tip": "planner", "brief": "Planifică."}])
    brief = graf.citeste_text(graf.Rulare(m.gfile).scrie_brief("plan", 1, 1, ""))
    assert f"{interpretor()} {shlex.quote(graf.cale(graf.SCRIPT))} valideaza " in brief
    assert "`python3 " not in brief


def test_nodul_plan_din_auto_foloseste_interpretorul_curent(m, monkeypatch, tmp_path):
    monkeypatch.setattr(graf.Rulare, "run", lambda self: 0)
    with pytest.raises(SystemExit):
        graf.main(["auto", "sarcina de test", str(tmp_path / "proiect"), "--fara-aprobare"])
    g = yaml.safe_load((tmp_path / "proiect" / "_graf" / "graf.yaml").read_text(encoding="utf-8"))
    assert g["noduri"][0]["verificare"].startswith(interpretor() + " ")


@pytest.mark.parametrize("exe, asteptat", [
    ("C:\\Program Files\\Python313\\python.exe", "'C:/Program Files/Python313/python.exe'"),
    ("C:\\Python313\\python.exe", "C:/Python313/python.exe"),
    ("/opt/un loc/bin/python3.13", "'/opt/un loc/bin/python3.13'"),
])
def test_interpretorul_cu_spatii_sau_de_windows_ajunge_corect_in_comanda(m, monkeypatch, exe, asteptat):
    monkeypatch.setattr(graf.sys, "executable", exe)
    monkeypatch.setattr(graf, "cale", lambda p: PureWindowsPath(p).as_posix() if "\\" in str(p) else str(p))
    m.scrie([], sarcina="Un modul care adună două numere.")
    g = yaml.safe_load(graf.graf_analiza(m.gfile).read_text(encoding="utf-8"))
    assert g["noduri"][0]["verificare"].startswith(asteptat + " ")
    assert shlex.split(g["noduri"][0]["verificare"])[0] == asteptat.strip("'")


# ---------- reparațiile din verificarea independentă ----------
def test_nodul_cazut_cu_exceptie_inchide_segmentul():
    """`nod_sigur` loghează `eroare`, nu `esuat`: segmentul nu rămâne deschis până la următoarea `pornire`."""
    e = [ev("start", "a", 0), ev("eroare", "a", 1), ev("start", "c", 1), ev("aprobat", "c", 11)]
    c = graf.concurenta(e, ["a", "c"])
    assert (c["minute_nod"], c["minute_activ"], c["maxima"]) == (11.0, 11.0, 1)


def test_ceasul_dat_inapoi_nu_da_minute_negative():
    e = [ev("start", "a", 10), ev("aprobat", "a", 5)]
    c = graf.concurenta(e, ["a"])
    assert c["minute_nod"] >= 0 and c["minute_activ"] >= 0


def test_meta_reia_fara_campuri_nu_judeca_perechea_veche_in_conflict(m):
    m.scrie([nd("a", iesiri=["f.txt"]), nd("b", iesiri=["f.txt"])])
    R = graf.Rulare(m.gfile)
    R.stare["noduri"]["a"]["status"] = "esuat"
    assert R.aplica_meta([{"actiune": "reia", "nod": "a"}], "b") is not None
    with pytest.raises(ValueError, match="scriu același fișier"):                    # perturbare: hazard nou
        R.aplica_meta([{"actiune": "adauga", "noduri": [nd("c", iesiri=["f.txt"])]}], "b")


def test_meta_reia_nu_judeca_hazardul_protejat_preexistent(m):
    """Hazard vechi `protejat` × `iesiri` (fanuc): un `reia` simplu nu e respins, unul care îl creează de la zero da."""
    m.scrie([nd("l", iesiri=["l.py"], protejat=["tests/**"]), nd("t", iesiri=["tests/t.py"]), nd("z", iesiri=["z.py"])])
    R = graf.Rulare(m.gfile)
    R.stare["noduri"]["l"]["status"] = "esuat"
    assert R.aplica_meta([{"actiune": "reia", "nod": "l"}], "t") is not None
    with pytest.raises(ValueError, match="protejat"):
        R.aplica_meta([{"actiune": "adauga", "noduri": [nd("w", iesiri=["tests/w.py"])]}], "t")


@pytest.mark.parametrize("cale, dir_", [
    ("/tmp/x/a.py", "/private/tmp/x"),                    # macOS: dir rezolvat prin /private
    ("/c/Users/x/proj/a.py", "C:/Users/x/proj"),          # Git Bash pe Windows
    ("/C/Users/X/Proj/A.py", "C:\\Users\\x\\proj"),
    ("/private/tmp/x/a.py", "/tmp/x"),                    # invers: dir nerezolvat, calea scrisă rezolvată
    ("C:/Users/x/proj/a.py", "/c/Users/x/proj"),          # invers: dir în forma Git Bash
])
def test_norm_recunoaste_aliasurile_de_cale(cale, dir_):
    assert graf.norm(cale, dir_) == "a.py"
    r = graf.probleme_paralelism({"a": {"iesiri": ["a.py"]}, "b": {"depinde_de": ["a"], "intrari": [cale], "iesiri": ["b.py"]}},
                                 dir_, strict=True)
    assert r["erori"] == []


def test_norm_radacina_egala_cu_dir_e_punct():
    assert graf.norm("/", "/") == "." and graf.norm("C:\\", "C:\\") == "."
    assert graf.norm("/a/b", "/") == "a/b"


def test_lantul_nu_numara_plannerul_exceptat():
    plan = nd("plan", tip="planner")
    a = nd("a", ["plan"], iesiri=["a.py"], intrari=[])
    b = nd("b", ["a"], iesiri=["b.py"], intrari=["a.py"])
    r = P([plan, a, b], noi={"a", "b"}, exceptii={"plan"}, strict=True)
    assert not any("graf lanț" in w for w in r["avertismente"]) and r["latime"] == [1, 1, 1]
    c = nd("c", ["b"], iesiri=["c.py"], intrari=["b.py"])                                         # perturbare: 3 noduri de lucru
    assert any("graf lanț" in w for w in P([plan, a, b, c], noi={"a", "b", "c"}, exceptii={"plan"}, strict=True)["avertismente"])


# ---------- C11: textul și exemplul planului ----------
def test_exemplul_si_textele_planului_folosesc_intrari_si_resurse(m, tmp_path, capsys):
    radacina = Path(__file__).resolve().parents[1]                                    # `graf.SKILL` e mutat de fixture
    sablon = radacina / "templates"
    g = yaml.safe_load((sablon / "graf_exemplu.yaml").read_text(encoding="utf-8"))
    g["rulare"]["dir"] = str(tmp_path)
    f = tmp_path / "graf.yaml"
    f.write_text(yaml.safe_dump(g, allow_unicode=True), encoding="utf-8")
    assert m.cli("valideaza", f) == 0
    ies = capsys.readouterr().out
    assert ies.startswith("OK:") and "AVERTISMENT" not in ies
    for fisier in (sablon / "planner_extra.md", radacina / "SKILL.md", sablon / "graf_exemplu.yaml", sablon / "brief_meta.md"):
        text = fisier.read_text(encoding="utf-8")
        assert "intrari" in text and "resurse" in text, fisier.name
    assert "`resursa`" not in (sablon / "planner_extra.md").read_text(encoding="utf-8")
    assert "un nod separat, ÎNAINTE de implementare" not in (radacina / "SKILL.md").read_text(encoding="utf-8")


# ---------- revizia independentă, runda 2 ----------
@pytest.mark.parametrize("a, b, se_suprapun", [
    ("src/*.py", "src/a*", True),              # amândouă acoperă src/a.py
    ("tests/test_*.py", "tests/*_api.py", True),
    ("src/*.py", "src/*.js", False),           # niciun fișier nu se termină și în .py, și în .js
    ("web", "web/*.html", True),               # folder literal față de un tipar din el
    ("src/a.py", "src/*.js", False),           # fișierul nu e luat drept folder
    ("app/[id]/p.tsx", "app/i/p.tsx", False),  # `[` e literal (rutele Next.js), nu clasă de caractere
    ("app/[id]/p.tsx", "app/[id]/p.tsx", True),
    ("web", "webx/a", False),
])
def test_suprapuse_intersecteaza_doua_tipare(a, b, se_suprapun):
    assert graf.suprapuse(a, b) is se_suprapun and graf.suprapuse(b, a) is se_suprapun


def test_doua_globuri_care_se_intersecteaza_sunt_scriere_comuna():
    r = P([nd("a", iesiri=["src/*.py"]), nd("b", iesiri=["src/a*"])])
    assert any("scriu același fișier" in e for e in r["erori"])
    r = P([nd("a", protejat=["tests/test_*.py"], iesiri=["a.py"]), nd("b", iesiri=["tests/*_api.py"])])
    assert any("are în `protejat`" in e for e in r["erori"])
    r = P([nd("a", iesiri=["src/*.py"]), nd("b", ["a"], intrari=["src/a*"], iesiri=["b.py"])], strict=True)
    assert r["erori"] == []                    # muchia e justificată: b citește ce scrie a


def test_raport_forma_citeste_nodurile_sub_lock(m):
    m.scrie([nd("a", iesiri=["a.py"])])
    R = graf.Rulare(m.gfile, descopera=False)

    class Pazit(dict):                          # nodurile se citesc doar ținând lock-ul rulării
        def items(self):
            assert R.lock._is_owned(), "self.noduri citit fără lock"
            return super().items()

        def __iter__(self):
            assert R.lock._is_owned(), "self.noduri citit fără lock"
            return super().__iter__()

    R.noduri = Pazit(R.noduri)
    assert R.raport_forma() is not None


# ---------- revizia independentă, runda 3 ----------
@pytest.mark.parametrize("a, b, se_suprapun", [
    ("web", "*.html", True),                   # web/index.html e scris de amândouă
    ("src/sub", "src/*.py", True),             # src/sub/x.py
    ("src/a.py", "src/*.js", False),           # numele cu punct e fișier, nu folder
    ("web", "webx/*.html", False),
])
def test_folderul_literal_fata_de_un_tipar(a, b, se_suprapun):
    assert graf.suprapuse(a, b) is se_suprapun and graf.suprapuse(b, a) is se_suprapun
    r = P([nd("x", iesiri=[a]), nd("y", iesiri=[b])])
    assert any("scriu același fișier" in e for e in r["erori"]) is se_suprapun


def test_valideaza_pe_graful_principal_nu_creeaza_foldere(m, tmp_path):
    curat = tmp_path / "curat"
    curat.mkdir()
    g = curat / "graf.yaml"
    g.write_text(yaml.safe_dump({"rulare": {"dir": str(curat)}, "noduri": lant(2, verificare="true")},
                                allow_unicode=True), encoding="utf-8")
    assert m.cli("valideaza", g) == 0
    assert sorted(p.name for p in curat.iterdir()) == ["graf.yaml"]


# ---------- revizia independentă, runda 4 ----------
def test_citirea_fara_muchie_spre_producator_e_eroare():
    """`b` citește ce scrie `a`, dar nu depinde de el: ar rula deodată și ar citi un fișier pe jumătate scris."""
    r = P([nd("a", iesiri=["calc.py"]), nd("b", intrari=["calc.py"], iesiri=["README.md"])], strict=True)
    assert any("b citește ce scrie a" in e for e in r["erori"]) and r["latime"] == [2]
    r = P([nd("a", iesiri=["calc.py"]), nd("b", ["a"], intrari=["calc.py"], iesiri=["README.md"])], strict=True)
    assert r["erori"] == []                    # perturbare: cu muchia, totul e în regulă


def test_muchia_doar_de_ordine_primeste_indicatia_de_reparatie():
    r = P([nd("a", iesiri=["x.py"]), nd("b", ["a"], intrari=["x.py"], iesiri=["b.md"]),
           nd("c", ["b"], intrari=["x.py"], iesiri=["c.py"])], strict=True)
    assert any("c depinde de b" in e and "strămoș" in e for e in r["erori"])


def test_meta_nu_respinge_scrierea_peste_un_nod_deja_aprobat(m):
    """Un nod aprobat nu mai rulează: Meta poate adăuga un nod care îi repară ieșirea fără să fie respins."""
    m.scrie([nd("readme", iesiri=["README.md"]), nd("z", iesiri=["z.py"])])
    R = graf.Rulare(m.gfile)
    R.stare["noduri"]["readme"]["status"] = "aprobat"
    assert R.aplica_meta([{"actiune": "adauga", "noduri": [nd("fix", iesiri=["README.md"])]}], "z") is not None
    m.scrie([nd("readme", iesiri=["README.md"]), nd("z", iesiri=["z.py"])])  # perturbare: readme încă rulează
    R = graf.Rulare(m.gfile)
    with pytest.raises(ValueError, match="scriu același fișier"):
        R.aplica_meta([{"actiune": "adauga", "noduri": [nd("fix", iesiri=["README.md"])]}], "z")


def test_skill_cere_revizia_independenta_in_paralel_din_primul_minut():
    """Lecția L60 urcată la nivelul 2 (aprobată de utilizator, 30.11.2026): când utilizatorul așteaptă, tot ce e
    independent pornește în paralel. În procedura lui Claude e un pas obligatoriu, nu doar un rând de text."""
    from pathlib import Path
    skill = (Path(__file__).resolve().parents[1] / "SKILL.md").read_text(encoding="utf-8")
    pas = skill.split("## Ce face Claude", 1)[1].split("\n## ", 1)[0]
    assert "1b. **În paralel, din primul minut.**" in pas
    assert "în același mesaj" in pas and "revizia independentă" in pas


@pytest.mark.parametrize("comanda", ["run", "resume"])
def test_dispecerul_refuza_coliziunile_inainte_de_a_porni_noduri(m, comanda):
    a = nd("a", iesiri=["comun.txt"], verificare="true", critic=0)
    b = dict(a, id="b")
    if comanda == "resume":
        m.scrie([dict(a, iesiri=["a.txt"]), dict(b, iesiri=["b.txt"])])
        graf.Rulare(m.gfile, reia=False).salveaza()
    m.scrie([a, b])
    assert "scriu același fișier" in m.cli("valideaza", m.gfile)
    assert "scriu același fișier" in m.cli(comanda, m.gfile)
    assert not m.ev("start")


@pytest.mark.parametrize("cvorum, sigur", [(1, False), (2, True), (None, True)])
def test_ordinea_prin_nod_blocat_inaintea_cvorumului(m, cvorum, sigur):
    a = nd("a", iesiri=["comun.txt"], verificare="true", critic=0)
    f = nd("f", iesiri=["f.txt"], verificare="true", critic=0)
    b = nd("b", ["a", "f"], intrari=["comun.txt", "f.txt"], iesiri=["b.txt"], verificare="true", critic=0)
    d = nd("d", iesiri=["d.txt"], verificare="true", critic=0)
    c = nd("c", ["b", "d"], intrari=["b.txt", "d.txt"], iesiri=["comun.txt"], verificare="true", critic=0)
    if cvorum is not None:
        c["cvorum"] = cvorum
    m.scrie([a, f, b, d, c])
    rezultat = m.cli("valideaza", m.gfile)
    if sigur:
        assert rezultat == 0
    else:
        assert "a și c pot rula deodată și scriu același fișier" in rezultat
        assert "a și c pot rula deodată și scriu același fișier" in m.cli("run", m.gfile)
        assert not m.ev("start")
