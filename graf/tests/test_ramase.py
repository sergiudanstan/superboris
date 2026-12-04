"""Runda 2 (ce a rămas după paralelism): `restaureaza` și vecinii paraleli (R2), fragmentele de planner verificate
înaintea aprobării (R3), `id` lipsă sau duplicat și folderul scris cu `/` (R4), scrierea în afara ieșirilor (R5).
Căile de Windows se simulează cu șiruri (`out\\b.txt`), nu cu o mașină Windows."""
import pytest
import yaml

import graf


def nd(i, dep=None, **kw):
    n = {"id": i, "tip": "mecanic", "brief": f"Lucrează la {i}."}
    if dep:
        n["depinde_de"] = dep
    return {**n, **kw}


def P(noduri, dir_="/proj", **kw):
    return graf.probleme_paralelism({n["id"]: n for n in noduri}, dir_, **kw)


# ---------- R2: `restaureaza` și vecinii paraleli ----------
def _curent_langa_vecin(m, stari, iesire, protejat, fisier="out/b.txt", vecin_stramos=False, sterge=False):
    """Nodul `curent` (protejează `protejat`) și un nod `vecin` care declară `iesire`. `stari` = starea fiecărui nod
    din jurul lui, pusă înainte de pornire. Builderul lui `curent` scrie fișierul vecinului (sau îl șterge), apoi
    propria ieșire. Întoarce (Rulare, conținutul fișierului după nod)."""
    f = m.dir / fisier
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("original\n", encoding="utf-8")

    def builder(ctx):
        if sterge:
            f.unlink()
        else:
            f.write_text("scris de vecin\n", encoding="utf-8")
        (ctx.dir / "c.txt").write_text("ok\n", encoding="utf-8")
    m.fals.builderi["curent"] = builder
    noduri = [nd("curent", dep=["vecin"] if vecin_stramos else None, iesiri=["c.txt"], protejat=protejat, verificare="test -f c.txt",
                 critic=0, max_iter=2),
              nd("vecin", iesiri=[iesire])]
    m.scrie(noduri, izolare="niciuna")  # ocrotirea din `restaureaza` e a nodurilor care lucrează în același folder
    R = graf.Rulare(m.gfile, descopera=False)
    R.formeaza_echipa()
    for i, stare in stari.items():
        R.stare["noduri"][i]["status"] = stare
    R.stare["noduri"]["curent"]["status"] = "ruleaza"
    R.nod("curent")
    return R, f.read_text(encoding="utf-8") if f.exists() else None


@pytest.mark.parametrize("stare, ocrotit", [
    ("ruleaza", True),      # control: trece și pe codul vechi
    ("aprobat", True),
    ("coordonare", True),
    ("esuat", True),
    ("asteapta", False),    # control: trece și pe codul vechi (nu pornise: nu e al lui)
    ("blocat", False),      # control
])
def test_r2_fisierul_vecinului_dupa_starea_lui(m, stare, ocrotit):
    R, continut = _curent_langa_vecin(m, {"vecin": stare}, "out/b.txt", ["out/*"])
    s = R.stare["noduri"]["curent"]["status"]
    if ocrotit:
        assert continut == "scris de vecin\n" and s == "aprobat"
        assert [e["fisier"] for e in m.ev("protejat_scris_de_nod_paralel", nod="curent")] == ["out/b.txt"]
    else:
        assert continut == "original\n" and s == "esuat"
        assert m.ev("protejat_scris_de_nod_paralel") == []
        assert len(m.ev("fisiere_protejate_modificate", nod="curent")) == 2   # respins la ambele iterații


@pytest.mark.parametrize("iesire, fisier, protejat", [
    ("out", "out/b.txt", ["out/*"]),
    ("out/", "out/b.txt", ["out/*"]),
    ("./out/b.txt", "out/b.txt", ["out/*"]),
    ("Out/B.txt", "out/b.txt", ["out/*"]),
    ("app/[id]/page.tsx", "app/[id]/page.tsx", ["app/*/*.tsx"]),
    ("out\\b.txt", "out/b.txt", ["out/*"]),
    ("out/*", "out/b.txt", ["out/*"]),                  # control: trece și pe codul vechi (fnmatch trece peste `/`)
    ("out/**/*.txt", "out/b.txt", ["out/*"]),           # `**/` înseamnă zero sau mai multe foldere
    ("out/**/*.txt", "out/sub/b.txt", ["out/*"]),
    ("**/*.txt", "b.txt", ["*.txt"]),
])
def test_r2_formele_de_cale_ale_vecinului_sunt_ocrotite(m, iesire, fisier, protejat):
    R, continut = _curent_langa_vecin(m, {"vecin": "ruleaza"}, iesire, protejat, fisier)
    assert continut == "scris de vecin\n" and R.stare["noduri"]["curent"]["status"] == "aprobat"


def test_r2_calea_absoluta_sub_dir_e_ocrotita(m):
    R, continut = _curent_langa_vecin(m, {"vecin": "ruleaza"}, f"{m.dir}/out/b.txt", ["out/*"])
    assert continut == "scris de vecin\n" and R.stare["noduri"]["curent"]["status"] == "aprobat"


def test_r2_iesire_care_acopera_tot_ocroteste_tot(m):
    R, continut = _curent_langa_vecin(m, {"vecin": "aprobat"}, ".", ["out/*"])
    assert continut == "scris de vecin\n"


def test_r2_un_tipar_al_vecinului_nu_ocroteste_alte_fisiere(m):
    """`Makefile` nu e al vecinului care scrie `*.py` (euristica de folder din `suprapuse` ar fi zis că da)."""
    R, continut = _curent_langa_vecin(m, {"vecin": "aprobat"}, "*.py", ["out/*"])
    assert continut == "original\n" and R.stare["noduri"]["curent"]["status"] == "esuat"


@pytest.mark.parametrize("stare_stramos", ["aprobat", "ruleaza"])
def test_r2_ce_scrie_un_stramos_se_restaureaza(m, stare_stramos):
    """Pe codul vechi pică doar `ruleaza` (un strămoș aprobat nu era ocrotit). Rândul `aprobat` e de control."""
    R, continut = _curent_langa_vecin(m, {"vecin": stare_stramos}, "out/b.txt", ["out/*"], vecin_stramos=True)
    assert continut == "original\n" and R.stare["noduri"]["curent"]["status"] == "esuat"


def test_r2_stramosul_tranzitiv_nu_e_ocrotit_si_vecinul_neinrudit_da(m):
    f = m.dir / "out" / "b.txt"
    f.parent.mkdir(parents=True)
    f.write_text("original\n", encoding="utf-8")

    def builder(ctx):
        f.write_text("scris\n", encoding="utf-8")
        (ctx.dir / "c.txt").write_text("ok\n", encoding="utf-8")
    m.fals.builderi["curent"] = builder
    m.scrie([nd("anc", iesiri=["out/b.txt"]), nd("mijloc", dep=["anc"], iesiri=["m.txt"]),
             nd("curent", dep=["mijloc"], iesiri=["c.txt"], protejat=["out/*"], verificare="test -f c.txt", critic=0,
                max_iter=2)])
    R = graf.Rulare(m.gfile, descopera=False)
    R.formeaza_echipa()
    R.stare["noduri"]["anc"]["status"] = "ruleaza"
    R.stare["noduri"]["mijloc"]["status"] = "aprobat"
    assert R.stramosi("curent") == {"mijloc", "anc"} and R.stramosi("anc") == set()
    R.stare["noduri"]["curent"]["status"] = "ruleaza"
    R.nod("curent")
    assert f.read_text(encoding="utf-8") == "original\n" and R.stare["noduri"]["curent"]["status"] == "esuat"


def test_r2_stramosii_nu_se_blocheaza_pe_cicluri(m):
    m.scrie([nd("a", dep=["b"]), nd("b", dep=["a"]), nd("c", dep=["a"])])
    R = graf.Rulare(m.gfile, descopera=False)
    assert R.stramosi("c") == {"a", "b"} and R.stramosi("a") == {"b"}


def test_r2_fisierul_sters_de_vecin_nu_reapare(m):
    R, continut = _curent_langa_vecin(m, {"vecin": "aprobat"}, "out/b.txt", ["out/*"], sterge=True)
    assert continut is None and R.stare["noduri"]["curent"]["status"] == "aprobat"


def test_r2_restaureaza_citeste_nodurile_si_starile_sub_lock(m):
    m.scrie([nd("a", iesiri=["a.txt"]), nd("b", iesiri=["b.txt"])])
    R = graf.Rulare(m.gfile, descopera=False)

    class Pazit(dict):
        def _verifica(self):
            assert R.lock._is_owned(), "citit fără lock"

        def items(self):
            self._verifica()
            return super().items()

        def __iter__(self):
            self._verifica()
            return super().__iter__()

        def get(self, *a):
            self._verifica()
            return super().get(*a)

        def __getitem__(self, k):
            self._verifica()
            return super().__getitem__(k)

    R.noduri, R.stare["noduri"] = Pazit(R.noduri), Pazit(R.stare["noduri"])
    (m.dir / "a.txt").write_text("x\n", encoding="utf-8")
    (m.dir / "copia.txt").write_text("x\n", encoding="utf-8")
    assert R.restaureaza({"a.txt": m.dir / "copia.txt"}, "a") == []


@pytest.mark.parametrize("intrare", ["shared", "shared/", "shared\\"])
def test_r2_instantaneu_ia_folderul_ca_folder_cu_tot_ce_e_in_el(m, intrare):
    (m.dir / "shared" / "sub").mkdir(parents=True)
    (m.dir / "shared" / "a.txt").write_text("a\n", encoding="utf-8")
    (m.dir / "shared" / "sub" / "b.txt").write_text("b\n", encoding="utf-8")
    (m.dir / "alt.txt").write_text("alt\n", encoding="utf-8")
    m.scrie([nd("n")])
    R = graf.Rulare(m.gfile, descopera=False)
    assert sorted(R.instantaneu({"protejat": [intrare]})) == ["shared/a.txt", "shared/sub/b.txt"]


# ---------- R3: fragmentele de planner ----------
PLANNER = {"id": "plan", "tip": "planner", "brief": "Planifică.", "iesiri": ["_graf/graf_nou/plan.yaml"],
           "verificare": "true", "max_iter": 3}


def _frati(ies_x, ies_y, dep_x=None, dep_y=None):
    x = nd("x", verificare=f"test -f {ies_x}", critic=0, iesiri=[ies_x])
    y = nd("y", verificare=f"test -f {ies_y}", critic=0, iesiri=[ies_y])
    if dep_x:
        x["depinde_de"] = dep_x
    if dep_y:
        y["depinde_de"] = dep_y
    return x, y


def _fragment_text(x, y):
    return yaml.safe_dump([x, y], allow_unicode=True)


def _planner_cu(m, *variante, **rulare):
    """Plannerul scrie pe rând fragmentele din `variante` (a n-a încercare, ultima se repetă). `verificare: true`:
    se probează R3, nu `valideaza`."""
    incercari = []

    def scrie(ctx):
        incercari.append(ctx.nr)
        text = variante[min(len(incercari), len(variante)) - 1]
        (ctx.gd / "graf_nou" / "plan.yaml").write_text(text, encoding="utf-8")
    m.fals.builderi["plan"] = scrie
    m.scrie([PLANNER], **rulare)
    return incercari


def test_r3_fratii_cu_aceeasi_iesire_sunt_respinsi_apoi_fragmentul_reparat_intra(m):
    prost = _fragment_text(*_frati("dup.txt", "dup.txt"))
    bun = _fragment_text(*_frati("x.txt", "y.txt"))
    _planner_cu(m, prost, bun)
    assert m.run() == 0
    resp = m.ev("fragment_respins", nod="plan")
    assert len(resp) == 1 and "scriu același fișier" in resp[0]["mesaj"]
    assert "## Fragmentul de graf e respins la iterația 1" in m.brief("plan.2.md")
    assert "scriu același fișier" in m.brief("plan.2.md") and "valideaza" in m.brief("plan.2.md")
    st = m.stare()["noduri"]
    assert {i: st[i]["status"] for i in ("plan", "x", "y")} == {"plan": "aprobat", "x": "aprobat", "y": "aprobat"}
    assert m.ev("eroare") == []


@pytest.mark.parametrize("prost", [
    "noduri: [x\n  - y:",                                                             # YAML rupt
    "- unu\n- doi\n",                                                                 # listă de șiruri
    yaml.safe_dump([nd("x", ["y"], iesiri=["x.txt"]), nd("y", ["x"], iesiri=["y.txt"])]),   # ciclu
    yaml.safe_dump([dict(nd("x"), id=["x", "y"])]),                                   # `id` listă
    yaml.safe_dump([nd("x", iesiri=["x.txt"]), dict(nd("y"), depinde_de=5)]),         # `depinde_de` număr
], ids=["yaml_rupt", "sir", "ciclu", "id_lista", "depinde_numar"])
def test_r3_fragmentul_stricat_da_feedback_nu_exceptie(m, prost):
    bun = _fragment_text(*_frati("x.txt", "y.txt"))
    _planner_cu(m, prost, bun)
    assert m.run() == 0
    assert len(m.ev("fragment_respins", nod="plan")) == 1 and m.ev("eroare") == []
    assert "## Fragmentul de graf e respins la iterația 1" in m.brief("plan.2.md")
    assert m.stare()["noduri"]["x"]["status"] == "aprobat"


def test_r3_fragmentul_nu_intra_in_graf_cat_e_respins(m):
    prost = _fragment_text(*_frati("dup.txt", "dup.txt"))
    _planner_cu(m, prost)           # același fragment prost la fiecare încercare
    assert m.run() == 2
    assert len(m.ev("fragment_respins", nod="plan")) == 2        # câte un agent din lanțul plannerului
    st = m.stare()
    assert "x" not in st["noduri"] and st["noduri_extra"] == [] and m.ev("graf_nou") == []


def test_r3_cursa_cu_meta_fragmentul_valid_la_verificare_invalid_la_aprobare(m):
    """Între verificare și aprobare Meta adaugă un nod care scrie aceeași ieșire: aprobarea întoarce eroarea ca feedback."""
    prost_acum = _fragment_text(*_frati("x.txt", "y.txt"))
    bun_dupa = _fragment_text(*_frati("x2.txt", "y.txt"))
    _planner_cu(m, prost_acum, bun_dupa)

    def intrus(ctx):
        if ctx.fel == "critic" and ctx.nod == "plan" and "intrus" not in m.R.noduri:
            m.R.noduri["intrus"] = nd("intrus", iesiri=["x.txt"])
            m.R.stare["noduri"]["intrus"] = {"status": "asteapta", "iter": 0, "agenti": []}
    m.fals.dupa_prompt = intrus
    assert m.run() == 0
    assert len(m.ev("fragment_respins", nod="plan", la="aprobare")) == 1
    assert "## Fragmentul de graf e respins la aprobare" in m.brief("plan.2.md")
    assert m.ev("eroare") == [] and m.stare()["noduri"]["x"]["status"] == "aprobat"


def test_r3_meta_reia_plannerul_cu_acelasi_fragment_fara_eroare_de_duplicat(m):
    bun = _fragment_text(*_frati("x.txt", "y.txt"))
    _planner_cu(m, bun, meta="mereu")
    m.fals.meta = [{"decizie": "reia", "motiv": "t", "actiuni": [{"actiune": "reia", "nod": "plan"}]}]
    assert m.run() == 0
    assert m.ev("eroare") == [] and m.ev("esuat") == [] and m.ev("fragment_respins") == []
    assert len(m.ev("graf_nou")) == 1                      # a doua oară nu s-a adăugat nimic
    assert len(m.ev("start", nod="plan")) >= 2             # plannerul chiar a rulat din nou
    st = m.stare()
    assert st["noduri"]["plan"]["status"] == "aprobat" and {"x", "y"} <= {n["id"] for n in st["noduri_extra"]}
    assert [n["id"] for n in st["noduri_extra"]].count("x") == 1


def test_r3_aplica_fragmentul_parsat_o_singura_data(m, monkeypatch):
    m.scrie([PLANNER])
    R = graf.Rulare(m.gfile, descopera=False)
    (m.gd / "graf_nou" / "plan.yaml").write_text(_fragment_text(*_frati("x.txt", "y.txt")), encoding="utf-8")
    citea, citiri = R.fragment, []

    def fragment(*args):
        noduri = citea(*args)
        citiri.append(noduri)
        return noduri

    monkeypatch.setattr(R, "fragment", fragment)
    assert R.adauga_graf_nou("plan") is None
    [validate] = citiri
    assert {n["id"] for n in validate} == {"x", "y"}
    assert all(R.noduri[n["id"]] is n for n in validate)


def test_r3_nod_identic_se_sare_iar_cu_alta_definitie_e_eroare(m):
    m.scrie([PLANNER])
    R = graf.Rulare(m.gfile, descopera=False)
    f = m.gd / "graf_nou" / "plan.yaml"
    f.write_text(_fragment_text(*_frati("x.txt", "y.txt")), encoding="utf-8")
    assert R.adauga_graf_nou("plan") is None and set(R.noduri) == {"plan", "x", "y"}
    assert R.adauga_graf_nou("plan") is None
    assert len(m.ev("graf_nou")) == 1 and len(R.stare["noduri_extra"]) == 2
    f.write_text(_fragment_text(*_frati("alta.txt", "y.txt")), encoding="utf-8")
    eroare = R.adauga_graf_nou("plan")
    assert "id duplicat x (există în graf cu altă definiție)" in eroare
    assert R.noduri["x"]["iesiri"] == ["x.txt"] and len(R.stare["noduri_extra"]) == 2


def test_r3_verifica_fragment_judeca_doar_perechile_cu_nodurile_noi(m):
    """Un nod aprobat nu mai rulează: perechea cu el nu se judecă. Unul neaprobat da."""
    m.scrie([PLANNER, nd("vechi", iesiri=["x.txt"])])
    R = graf.Rulare(m.gfile, descopera=False)
    (m.gd / "graf_nou").mkdir(exist_ok=True)
    (m.gd / "graf_nou" / "plan.yaml").write_text(_fragment_text(*_frati("x.txt", "y.txt")), encoding="utf-8")
    noi, mesaj = R.verifica_fragment("plan")
    assert noi is None and "scriu același fișier" in mesaj
    R.stare["noduri"]["vechi"]["status"] = "aprobat"
    noi, mesaj = R.verifica_fragment("plan")
    assert {n["id"] for n in noi} == {"x", "y"} and not mesaj


def test_r3_verifica_fragment_citeste_nodurile_sub_lock(m):
    m.scrie([PLANNER, nd("z", iesiri=["z.txt"])])
    R = graf.Rulare(m.gfile, descopera=False)
    (m.gd / "graf_nou" / "plan.yaml").write_text(_fragment_text(*_frati("x.txt", "y.txt")), encoding="utf-8")

    class Pazit(dict):                          # nodurile se citesc doar ținând lock-ul rulării
        def _verifica(self):
            assert R.lock._is_owned(), "self.noduri citit fără lock"

        def items(self):
            self._verifica()
            return super().items()

        def __iter__(self):
            self._verifica()
            return super().__iter__()

        def __getitem__(self, k):
            self._verifica()
            return super().__getitem__(k)

        def __contains__(self, k):
            self._verifica()
            return super().__contains__(k)

        def get(self, *a):
            self._verifica()
            return super().get(*a)

    R.noduri = Pazit(R.noduri)
    noi, mesaj = R.verifica_fragment("plan")
    assert {n["id"] for n in noi} == {"x", "y"} and not mesaj


# ---------- R4: id lipsă sau duplicat, folderul scris cu `/`, mesajul regulii 1 ----------
def test_r4_valideaza_id_lipsa_da_pozitia(m):
    m.scrie([nd("a", iesiri=["a.txt"]), {"tip": "mecanic", "brief": "fără id"}])
    cod = m.cli("valideaza", m.gfile)
    assert isinstance(cod, str) and cod.startswith("INVALID") and "poziția 2" in cod and "`id`" in cod


def test_r4_valideaza_id_duplicat_da_pozitiile(m):
    m.scrie([nd("a", iesiri=["a.txt"]), nd("b", iesiri=["b.txt"]), nd("a", iesiri=["c.txt"])])
    cod = m.cli("valideaza", m.gfile)
    assert isinstance(cod, str) and cod.startswith("INVALID") and "id duplicat a la pozițiile 1 și 3" in cod


def test_r4_run_si_resume_din_linia_de_comanda_dau_INVALID_nu_traceback(m):
    m.scrie([nd("a"), nd("a")])
    for cmd in ("run", "resume"):
        cod = m.cli(cmd, m.gfile)
        assert isinstance(cod, str) and cod.startswith("INVALID: id duplicat a la pozițiile 1 și 2"), cod
    m.scrie([nd("a"), {"brief": "x"}])
    cod = m.cli("run", m.gfile)
    assert isinstance(cod, str) and cod.startswith("INVALID:") and "poziția 2 nu are `id`" in cod


def test_r4_run_si_resume_dau_eroare_pe_id_duplicat_sau_lipsa(m):
    m.scrie([nd("a"), nd("a")])
    for cmd in ("run", "resume"):
        with pytest.raises(ValueError, match="id duplicat a la pozițiile 1 și 2"):
            m.run(cmd)
    m.scrie([nd("a"), {"brief": "x"}])
    with pytest.raises(ValueError, match="poziția 2 nu are `id`"):
        m.run()


def test_r4_status_arata_si_verifica_merg_mai_departe_ca_azi(m):
    """Control: pe codul vechi trece și el. Doar `run` și `resume` refuză."""
    m.scrie([nd("a", verificare="true"), nd("a")])
    R = graf.Rulare(m.gfile, resume=True, descopera=False, reia=False)
    assert list(R.noduri) == ["a"]
    assert m.cli("status", m.gfile) == 0


@pytest.mark.parametrize("a, b, se_suprapun", [
    ("web/", "web", True),               # control: trece și pe codul vechi
    ("release-1.2/", "*.md", True),      # folderul cu punct, scris cu `/`
    (".github/", "*.yml", True),
    ("web/", "webx/a", False),           # control
    ("src/a.py", "src/*.js", False),     # fără `/`, numele cu punct rămâne fișier
])
def test_r4_folderul_scris_cu_slash(a, b, se_suprapun):
    na, nb = graf.norm(a, "/proj"), graf.norm(b, "/proj")
    assert graf.suprapuse(na, nb) is se_suprapun and graf.suprapuse(nb, na) is se_suprapun
    r = P([nd("x", iesiri=[a]), nd("y", iesiri=[b])])
    assert any("scriu același fișier" in e for e in r["erori"]) is se_suprapun


def test_r4_norm_pastreaza_slash_doar_pe_calea_literala():
    assert graf.norm("web/", "/proj") == "web/" and graf.norm("web\\", "/proj") == "web/"
    assert graf.norm("/proj/web/", "/proj") == "web/" and graf.norm("web", "/proj") == "web"
    assert graf.norm("./", "/proj") == "." and graf.norm("src/*/", "/proj") == "src/*"
    assert graf.norm("C:\\proj\\web\\", "C:\\proj") == "web/"


def test_r4_nodul_cu_intrari_care_acopera_tot_e_depistat_si_cu_slash():
    r = P([nd("a", iesiri=["a.py"]), nd("b", ["a"], intrari=["./"], iesiri=["b.py"]),
           nd("c", ["b"], intrari=["b.py"], iesiri=["c.py"])], strict=True)
    assert any("acoperă tot" in e for e in r["erori"])


def test_k5_mesajul_regulii_1_numeste_scrierea_in_serie():
    r = P([nd("a", iesiri=["x.py"]), nd("b", ["a"], intrari=["z.py"], iesiri=["b.py"])], strict=True)
    assert len(r["erori"]) == 1 and "scrie același fișier, în serie" in r["erori"][0]


def test_k5_scrierea_in_serie_justifica_muchia():
    r = P([nd("a", iesiri=["x.py"]), nd("b", ["a"], intrari=["z.py"], iesiri=["x.py"])], strict=True)
    assert r["erori"] == []


# ---------- R5: scrierea în afara ieșirilor declarate ----------
def _scrie_extra(*fisiere, creeaza=("a.txt",)):
    def builder(ctx):
        for f in (*creeaza, *fisiere):
            (ctx.dir / f).parent.mkdir(parents=True, exist_ok=True)
            (ctx.dir / f).write_text("x\n", encoding="utf-8")
    return builder


def test_r5_fisierul_nedeclarat_apare_in_jurnal_si_la_critic(m):
    m.fals.builderi["a"] = _scrie_extra("stray.txt", "sub/alt.txt")
    m.scrie([nd("a", iesiri=["a.txt"], verificare="test -f a.txt", critic=1)])
    assert m.run() == 0
    e = m.ev("scriere_in_afara_iesirilor", nod="a")
    assert len(e) == 1 and e[0]["fisiere"] == ["stray.txt", "sub/alt.txt"]
    brief = m.brief("a.critic0.1.md")
    assert ("Fișiere modificate în afara ieșirilor nodului, fără o ieșire vecină plauzibilă: stray.txt, sub/alt.txt — "
            "judecă dacă nodul a scris unde nu trebuia.") in brief
    assert m.stare()["noduri"]["a"]["status"] == "aprobat"          # fără respingere automată


def test_r5_doar_fisiere_declarate_nu_raporteaza_nimic(m):
    m.fals.builderi["a"] = _scrie_extra(creeaza=("a.txt", "out/x.txt"))
    m.scrie([nd("a", iesiri=["a.txt", "out/"], verificare="test -f a.txt", critic=1)])
    assert m.run() == 0
    assert m.ev("scriere_in_afara_iesirilor") == []
    assert "Fișiere modificate în afara ieșirilor nodului" not in m.brief("a.critic0.1.md")


def test_r5_iesirea_vecinului_scrisa_in_copie_ramane_in_raport(m):
    m.fals.builderi["a"] = _scrie_extra("b.txt", "stray.txt")
    m.scrie([nd("a", iesiri=["a.txt"], verificare="test -f a.txt", critic=1),
             nd("b", iesiri=["b.txt"], verificare="test -f b.txt", critic=0)], izolare="auto")
    assert m.run() == 0
    assert [e["fisiere"] for e in m.ev("scriere_in_afara_iesirilor", nod="a")] == [["b.txt", "stray.txt"]]


def test_r5_nodul_fara_iesiri_nu_raporteaza(m):
    m.fals.builderi["a"] = _scrie_extra("stray.txt", creeaza=())
    m.scrie([nd("a", verificare="true", critic=1)])
    assert m.run() == 0
    assert m.ev("scriere_in_afara_iesirilor") == []
    assert "Fișiere modificate în afara ieșirilor nodului" not in m.brief("a.critic0.1.md")


def test_r5_cache_si_foldere_de_unelte_nu_se_raporteaza_si_lista_are_cel_mult_20(m):
    unelte = ["__pycache__/x.pyc", ".pytest_cache/c", "node_modules/p/i.js", ".venv/b", "venv/b", ".mypy_cache/m",
              ".ruff_cache/r", ".git/HEAD", "sub/.DS_Store", ".DS_Store"]
    multe = [f"f{k:02d}.txt" for k in range(25)]
    m.fals.builderi["a"] = _scrie_extra(*unelte, *multe)
    m.scrie([nd("a", iesiri=["a.txt"], verificare="test -f a.txt", critic=1)])
    assert m.run() == 0
    fisiere = m.ev("scriere_in_afara_iesirilor", nod="a")[0]["fisiere"]
    assert fisiere == multe[:20]


def test_r5_fisierele_de_consola_ale_rularii_nu_se_raporteaza(m):
    """`graf.py run … > runner.out` (SKILL.md pasul 2) scrie tot timpul în folderul rulării."""
    m.fals.builderi["a"] = _scrie_extra("runner.out", "analiza.out", "rulare.log", "stray.txt")
    m.scrie([nd("a", iesiri=["a.txt"], verificare="test -f a.txt", critic=1)])
    assert m.run() == 0
    assert m.ev("scriere_in_afara_iesirilor", nod="a")[0]["fisiere"] == ["stray.txt"]


@pytest.mark.parametrize("iesire, fisier", [("out/**/*.txt", "out/a.txt"), ("out/**/*.txt", "out/x/a.txt"),
                                            ("**/*.py", "a.py"), ("src/**/*.py", "src/a.py")])
def test_r5_tiparul_cu_dublu_asterisc_potriveste_si_nivelul_de_baza(m, iesire, fisier):
    m.fals.builderi["a"] = _scrie_extra(creeaza=("a.txt", fisier))
    m.scrie([nd("a", iesiri=["a.txt", iesire], verificare="test -f a.txt", critic=1)])
    assert m.run() == 0
    assert m.ev("scriere_in_afara_iesirilor") == []


def test_r2_instantaneu_cu_punct_nu_ia_starea_runner_ului(m):
    m.scrie([nd("a", iesiri=["a.txt"], protejat=["./"], critic=0, max_iter=2)])
    (m.dir / "a.py").write_text("x\n", encoding="utf-8")
    (m.dir / "__pycache__").mkdir()
    (m.dir / "__pycache__" / "c.pyc").write_bytes(b"x")
    R = graf.Rulare(m.gfile, descopera=False)
    for g in (["."], ["./"]):
        copie = R.instantaneu({"protejat": g})
        assert "a.py" in copie and not any(k.startswith(("_graf/", "__pycache__/")) for k in copie), sorted(copie)
    m.fals.builderi["a"] = _scrie_extra()
    assert m.run() == 0 and m.stare()["noduri"]["a"]["status"] == "aprobat"


# ---------- verificarea coordonatorului: `**/` și în poarta statică (regula 2) ----------
@pytest.mark.parametrize("a, b, se_suprapun", [
    ("src/**/*.py", "src/a.py", True),         # `**/` = zero sau mai multe foldere, ca la R2 și R5
    ("**/*.py", "a.py", True),
    ("out/**/*.txt", "out/a.txt", True),
    ("src/**/*.py", "src/x/y/a.py", True),
    ("src/**/*.py", "src/a.js", False),
    ("src/**/*.py", "lib/a.py", False),
])
def test_suprapuse_trateaza_dublu_asterisc_ca_zero_sau_mai_multe_foldere(a, b, se_suprapun):
    assert graf.suprapuse(graf.norm(a), graf.norm(b)) is se_suprapun
    assert graf.suprapuse(graf.norm(b), graf.norm(a)) is se_suprapun


def test_regula_2_vede_scrierea_comuna_prin_dublu_asterisc():
    r = graf.probleme_paralelism({"a": {"iesiri": ["src/**/*.py"]}, "b": {"iesiri": ["src/a.py"]}}, "/p")
    assert any("scriu același fișier" in e for e in r["erori"])
