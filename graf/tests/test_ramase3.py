"""Runda 3: `protejat` pe foldere mari fără conținutul în memorie (M1) și plannerul reluat după ce Meta i-a
modificat sau scos un nod (M2)."""
import tracemalloc
from pathlib import Path

import yaml

import graf


def nd(i, dep=None, **kw):
    n = {"id": i, "tip": "mecanic", "brief": f"Lucrează la {i}."}
    if dep:
        n["depinde_de"] = dep
    return {**n, **kw}


# ---------- M1: instantaneul lui `protejat` stă pe disc, nu în memorie ----------
def test_m1_instantaneul_unui_folder_mare_nu_tine_continutul_in_memorie(m):
    (m.dir / "date").mkdir()
    for k in range(4):
        (m.dir / "date" / f"f{k}.bin").write_bytes(bytes([k]) * 2_000_000)   # 8 MB în total
    m.scrie([nd("n")])
    R = graf.Rulare(m.gfile, descopera=False)
    tracemalloc.start()
    copie = R.instantaneu({"id": "n", "protejat": ["date/"]})
    _, varf = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert sorted(copie) == [f"date/f{k}.bin" for k in range(4)]
    assert varf < 1_000_000, f"vârf de memorie {varf} octeți pentru 8 MB protejați"


def test_m1_restaureaza_din_copia_de_pe_disc(m):
    (m.dir / "date").mkdir()
    f, g = m.dir / "date" / "a.bin", m.dir / "date" / "b.bin"
    f.write_bytes(b"a" * 100_000)
    g.write_bytes(b"b" * 10)
    m.scrie([nd("n")])
    R = graf.Rulare(m.gfile, descopera=False)
    copie = R.instantaneu({"id": "n", "protejat": ["date/"]})
    f.write_bytes(b"stricat")                     # modificat
    g.unlink()                                    # șters
    assert sorted(R.restaureaza(copie, "n")) == ["date/a.bin", "date/b.bin"]
    assert f.read_bytes() == b"a" * 100_000 and g.read_bytes() == b"b" * 10
    assert R.restaureaza(copie, "n") == []        # control: după restaurare nu mai e nimic de restaurat


def test_m1_copia_de_pe_disc_se_sterge_la_sfarsitul_nodului(m):
    (m.dir / "date").mkdir()
    (m.dir / "date" / "t.txt").write_text("t\n", encoding="utf-8")

    def strica(ctx):
        (ctx.dir / "date" / "t.txt").write_text("stricat\n", encoding="utf-8")
        (ctx.dir / "a.txt").write_text("a\n", encoding="utf-8")
    m.fals.builderi["a"] = strica
    m.scrie([nd("a", iesiri=["a.txt"], protejat=["date/"], verificare="test -f a.txt", critic=0, max_iter=2)])
    m.run()
    assert (m.dir / "date" / "t.txt").read_text(encoding="utf-8") == "t\n"
    assert len(m.ev("fisiere_protejate_modificate", nod="a")) >= 1
    assert not (m.gd / "instantanee").exists() or not any((m.gd / "instantanee").iterdir())


# ---------- M2: plannerul reluat după ce Meta i-a modificat sau scos un nod ----------
PLANNER = {"id": "plan", "tip": "planner", "brief": "Planifică.", "iesiri": ["_graf/graf_nou/plan.yaml"],
           "verificare": "true", "max_iter": 3}


def _fragment():
    return yaml.safe_dump([nd("x", verificare="test -f x.txt", critic=0, iesiri=["x.txt"]),
                           nd("y", verificare="test -f y.txt", critic=0, iesiri=["y.txt"])], allow_unicode=True)


def _aplicat(m):
    m.scrie([PLANNER])
    R = graf.Rulare(m.gfile, descopera=False)
    f = m.gd / "graf_nou" / "plan.yaml"
    f.write_text(_fragment(), encoding="utf-8")
    assert R.adauga_graf_nou("plan") is None and set(R.noduri) == {"plan", "x", "y"}
    return R, f


def test_m2_nodul_modificat_de_meta_nu_da_id_duplicat_la_reluarea_plannerului(m):
    R, _ = _aplicat(m)
    R.aplica_meta([{"actiune": "modifica", "nod": "x", "brief": "Varianta lui Meta."}], "plan")
    assert R.adauga_graf_nou("plan") is None
    assert R.noduri["x"]["brief"] == "Varianta lui Meta."          # rămâne versiunea lui Meta
    assert len(m.ev("graf_nou")) == 1


def test_m2_nodul_scos_de_meta_nu_revine_la_reluarea_plannerului(m):
    R, _ = _aplicat(m)
    R.aplica_meta([{"actiune": "sterge", "nod": "x"}], "plan")
    assert R.adauga_graf_nou("plan") is None
    assert "x" not in R.noduri and "x" not in R.stare["noduri"]


def test_m2_un_fragment_cu_alta_definitie_ramane_eroare(m):
    R, f = _aplicat(m)                                              # control: regula din runda 2 rămâne
    R.aplica_meta([{"actiune": "modifica", "nod": "x", "brief": "Varianta lui Meta."}], "plan")
    f.write_text(_fragment().replace("x.txt", "alta.txt"), encoding="utf-8")
    assert "id duplicat x" in R.adauga_graf_nou("plan")


def test_m2_amprenta_supravietuieste_reluarii_rularii(m):
    R, _ = _aplicat(m)
    R.aplica_meta([{"actiune": "modifica", "nod": "x", "brief": "Varianta lui Meta."}], "plan")
    R.salveaza()
    R2 = graf.Rulare(m.gfile, descopera=False, resume=True)
    assert R2.adauga_graf_nou("plan") is None and R2.noduri["x"]["brief"] == "Varianta lui Meta."


def test_m2_pe_viu_meta_modifica_x_si_reia_plannerul(m):
    def scrie(ctx):
        (ctx.gd / "graf_nou" / "plan.yaml").write_text(_fragment(), encoding="utf-8")
    m.fals.builderi["plan"] = scrie
    m.scrie([PLANNER], meta="mereu")
    m.fals.meta = [{"decizie": "reia", "motiv": "t", "actiuni": [
        {"actiune": "modifica", "nod": "x", "brief": "Varianta lui Meta."},
        {"actiune": "reia", "nod": "plan"}]}]
    assert m.run() == 0
    assert m.ev("fragment_respins") == [] and m.ev("eroare") == []
    assert len(m.ev("start", nod="plan")) >= 2
    st = m.stare()
    assert {i: st["noduri"][i]["status"] for i in ("plan", "x", "y")} == {"plan": "aprobat", "x": "aprobat", "y": "aprobat"}
    assert next(n for n in st["noduri_extra"] if n["id"] == "x")["brief"] == "Varianta lui Meta."


# ---------- revizia 1 pe diff ----------
def test_m1_globul_recursiv_nu_ia_copia_si_nici_starea_runner_ului(m):
    (m.dir / "a.txt").write_text("a\n", encoding="utf-8")
    (m.dir / "sub").mkdir()
    (m.dir / "sub" / "b.txt").write_text("b\n", encoding="utf-8")
    m.scrie([nd("n")])
    R = graf.Rulare(m.gfile, descopera=False)
    (m.gd / "x.txt").write_text("starea runner-ului\n", encoding="utf-8")
    for _ in range(2):                    # a doua oară, copia primei runde există deja sub `_graf`
        assert sorted(R.instantaneu({"id": "n", "protejat": ["**/*.txt"]})) == ["a.txt", "sub/b.txt"]


def test_m1_nodurile_care_difera_doar_prin_majuscule_au_copii_separate(m):
    m.scrie([nd("n")])
    R = graf.Rulare(m.gfile, descopera=False)
    assert R.dir_instantaneu("Build").name.lower() != R.dir_instantaneu("build").name.lower()


# ---------- revizia 2 pe diff ----------
def test_m1_cu_graf_yaml_in_folderul_rularii_protejat_tot_ocroteste(m):
    """`graf.yaml` direct în folderul rulării: `_graf` (gd) e chiar folderul rulării, deci nu se poate sări întreg."""
    (m.dir / "a.txt").write_text("a\n", encoding="utf-8")
    g = m.dir / "graf.yaml"
    # `_graf` e chiar folderul rulării: sandbox-ul implicit refuză pornirea (zona de scriere nu cuprinde briefurile).
    # Protecția se probează cu sandbox oprit, singura formă în care acest așezământ mai pornește.
    g.write_text(yaml.safe_dump({"rulare": {"nume": "t", "dir": str(m.dir), "echipa": [], "meta": "niciodata",
                                            "sandbox": False},
                                 "noduri": [nd("n")]}), encoding="utf-8")
    R = graf.Rulare(g, descopera=False)
    assert R.gd == R.dir
    for _ in range(2):
        assert sorted(R.instantaneu({"id": "n", "protejat": ["a.txt", "**/*.txt"]})) == ["a.txt"]


def test_m1_un_glob_cu_puncte_nu_scrie_copia_in_afara_folderului_ei(m):
    (m.dir.parent / "afara.txt").write_text("x\n", encoding="utf-8")
    m.scrie([nd("n")])
    R = graf.Rulare(m.gfile, descopera=False)
    copie = R.instantaneu({"id": "n", "protejat": ["../afara.txt"]})
    baza = R.dir_instantaneu("n").resolve()
    assert copie and all(baza in Path(v).resolve().parents for v in copie.values())


# ---------- revizia 3 pe diff ----------
def test_m1_firul_vechi_al_nodului_nu_sterge_copia_firului_nou(m):
    """Meta reia nodul: bucla poate porni firul nou înainte ca cel vechi să-și șteargă copia la ieșire."""
    import threading
    (m.dir / "t.txt").write_text("t\n", encoding="utf-8")
    m.scrie([nd("a")])
    R = graf.Rulare(m.gfile, descopera=False)
    copie = R.instantaneu({"id": "a", "protejat": ["t.txt"]})            # firul nou
    vechi = threading.Thread(target=R.sterge_instantaneu, args=("a",))   # ieșirea firului vechi
    vechi.start()
    vechi.join()
    (m.dir / "t.txt").write_text("stricat\n", encoding="utf-8")
    assert R.restaureaza(copie, "a") == ["t.txt"] and (m.dir / "t.txt").read_text(encoding="utf-8") == "t\n"
    R.sterge_instantaneu("a")                                            # control: firul nou își șterge copia
    assert not any(Path(v).exists() for v in copie.values())


def test_m1_rescrierea_cu_aceeasi_marime_si_mtime_se_vede(m):
    import os
    f = m.dir / "t.txt"
    f.write_text("AAAA\n", encoding="utf-8")
    m.scrie([nd("a")])
    R = graf.Rulare(m.gfile, descopera=False)
    copie = R.instantaneu({"id": "a", "protejat": ["t.txt"]})
    st = f.stat()
    assert R.restaureaza(copie, "a") == []                               # comparația „la fel” intră în cache
    f.write_text("BBBB\n", encoding="utf-8")
    os.utime(f, ns=(st.st_atime_ns, st.st_mtime_ns))                     # `cp -p`, `touch -r`: mtime păstrat
    assert R.restaureaza(copie, "a") == ["t.txt"]
