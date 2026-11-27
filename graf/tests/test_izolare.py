"""`rulare.izolare`: un nod care poate rula deodată cu altul lucrează într-o copie proprie a folderului rulării
(`_graf/wt/<nod>/`); după aprobare, în folderul rulării ajung doar fișierele din `iesiri`."""
import re
from pathlib import Path

import pytest

import graf


@pytest.fixture(autouse=True)
def izolare_ceruta(m):
    """De la revizia PR #38 izolarea e opt-in (`izolare: niciuna` implicit): testele de aici o cer explicit."""
    original = m.scrie
    m.scrie = lambda noduri, **r: original(noduri, **{"izolare": "auto", **r})
    m.scrie_implicit = original


def test_implicit_nu_se_izoleaza_nimic(m):
    m.scrie_implicit([nd("a"), nd("b")])                               # fără `izolare` în rulare
    assert m.run() == 0
    assert not m.ev("copie_creata")                                    # înainte: `auto` implicit, două copii


def nd(i, **kw):
    return {"id": i, "tip": "mecanic", "brief": f"Scrie {i}.txt.", "iesiri": [f"{i}.txt"], "critic": 0,
            "verificare": f"test -f {i}.txt", **kw}


def cu_tmp(nume):
    """Builderul scrie `tmp.txt` cu numele lui (fișier temporar comun) și ieșirea proprie."""
    def b(ctx):
        (ctx.dir / "tmp.txt").write_text(nume + "\n", encoding="utf-8")
        (ctx.dir / f"{nume}.txt").write_text(nume + "\n", encoding="utf-8")
    return b


def dir_brief(m, nume):
    return Path(re.search(r"Director(?: de lucru)?: `([^`]+)`", m.brief(nume))[1])


def ambii_builderi_deodata(m):
    """Niciun builder nu termină până n-au sosit ambele briefuri: cei doi lucrează sigur în același timp."""
    m.fals.retine = lambda ctx: ctx.fel == "builder" and ctx.nod in ("a", "b") and \
        len([p for p in m.fals.prompturi if p[1] == "builder" and p[2] in ("a", "b")]) < 2


def paralele(**kw):
    tmp_e_al_meu = lambda i: f'test -f {i}.txt && test "$(cat tmp.txt)" = {i}'
    return [nd("a", verificare=tmp_e_al_meu("a"), max_iter=1, **kw), nd("b", verificare=tmp_e_al_meu("b"), max_iter=1, **kw),
            nd("c", depinde_de=["a", "b"], intrari=["a.txt", "b.txt"], verificare="test -f a.txt && test -f b.txt && test -f c.txt")]


def test_doua_noduri_paralele_cu_acelasi_fisier_temporar_nu_se_calca(m):
    m.scrie(paralele())
    m.fals.builderi.update(a=cu_tmp("a"), b=cu_tmp("b"))
    ambii_builderi_deodata(m)
    vazut = {}
    m.fals.builderi["c"] = lambda ctx: vazut.update(dir=ctx.dir, a=(ctx.dir / "a.txt").exists(),
                                                     b=(ctx.dir / "b.txt").exists()) or cu_tmp("c")(ctx)
    assert m.run() == 0
    assert (m.dir / "a.txt").read_text(encoding="utf-8") == "a\n" and (m.dir / "b.txt").read_text(encoding="utf-8") == "b\n"
    # tmp.txt nu e în `iesiri` lui a sau b: rămâne în copie; îl scrie doar c, care rulează în folderul rulării
    assert vazut == {"dir": m.dir, "a": True, "b": True}
    for i in ("a", "b"):
        d = dir_brief(m, f"{i}.1.md")
        assert d != m.dir and m.gd / "wt" in d.parents
    assert dir_brief(m, "c.1.md") == m.dir
    assert len(m.ev("copie_creata")) == 2 and {e["nod"] for e in m.ev("copie_adusa")} == {"a", "b"}


def test_fara_izolare_acelasi_scenariu_se_calca(m):
    """Controlul testului de mai sus: în același folder, unul dintre cei doi găsește tmp.txt al celuilalt."""
    m.scrie(paralele(), izolare="niciuna")
    m.fals.builderi.update(a=cu_tmp("a"), b=cu_tmp("b"))
    ambii_builderi_deodata(m)
    assert m.run() == 2
    assert dir_brief(m, "a.1.md") == m.dir and not m.ev("copie_creata") and not (m.gd / "wt").exists()


def test_scrierea_in_afara_iesirilor_ramane_in_copie_si_e_raportata(m):
    m.scrie([nd("a", critic=1), nd("b")])
    m.fals.builderi["a"] = cu_tmp("a")
    assert m.run() == 0
    assert (m.dir / "a.txt").exists() and not (m.dir / "tmp.txt").exists()
    assert m.ev("scriere_in_afara_iesirilor", nod="a")[0]["fisiere"] == ["tmp.txt"]
    assert "tmp.txt" in m.brief("a.critic0.1.md")


def test_un_graf_lant_nu_creeaza_nicio_copie(m):
    """Control: trece și pe codul vechi (nu avea copii); pe cel nou spune că lanțul nu plătește nimic."""
    m.scrie([nd("a"), nd("b", depinde_de=["a"], intrari=["a.txt"]), nd("c", depinde_de=["b"], intrari=["b.txt"])])
    assert m.run() == 0
    assert all(dir_brief(m, f"{i}.1.md") == m.dir for i in "abc")
    assert not m.ev("copie_creata") and not (m.gd / "wt").exists()


def test_integrarea_si_nodul_care_citeste_tot_raman_in_folderul_rularii(m):
    m.scrie([nd("a"), nd("integrare"), nd("tot", intrari=["."]), nd("fara", iesiri=[]),
             {**nd("an"), "tip": "analiza"}])
    R = graf.Rulare(m.gfile, descopera=False)
    assert R.de_izolat("a")
    assert not any(R.de_izolat(i) for i in ("integrare", "tot", "fara", "an"))
    R.stare["noduri"]["a"]["status"] = "ruleaza"
    for i in ("integrare", "tot", "fara", "an"):
        R.stare["noduri"][i]["status"] = "aprobat"
    assert not R.de_izolat("a")  # vecinii au terminat: nu mai are cu cine să se suprapună


def test_izolare_niciuna_lucreaza_ca_inainte(m):
    """Control: trece și pe codul vechi."""
    m.scrie([nd("a"), nd("b")], izolare="niciuna")
    m.fals.builderi["a"] = cu_tmp("a")
    assert m.run() == 0
    assert dir_brief(m, "a.1.md") == m.dir and dir_brief(m, "b.1.md") == m.dir
    assert (m.dir / "tmp.txt").exists() and not m.ev("copie_creata")


def test_izolare_necunoscuta_e_refuzata(m):
    m.scrie([nd("a")], izolare="mereu")
    with pytest.raises(ValueError, match="rulare.izolare"):
        graf.Rulare(m.gfile, descopera=False)


def test_protejatul_atins_in_copie_e_restaurat_si_lucrarea_respinsa(m):
    (m.dir / "test_a.sh").write_text("original\n", encoding="utf-8")
    m.scrie([nd("a", protejat=["test_a.sh"]), nd("b")])
    copii = []

    def strica_testul(ctx):
        (ctx.dir / "a.txt").write_text("a\n", encoding="utf-8")
        if ctx.nr == 1:
            (ctx.dir / "test_a.sh").write_text("stricat\n", encoding="utf-8")
            copii.append(ctx.dir)
    m.fals.builderi["a"] = strica_testul
    assert m.run() == 0
    assert m.ev("fisiere_protejate_modificate", nod="a")[0]["fisiere"] == ["test_a.sh"]
    assert "Au fost restaurate" in m.brief("a.2.md")
    assert copii[0] != m.dir and (m.dir / "test_a.sh").read_text(encoding="utf-8") == "original\n"


def test_verificarea_ruleaza_in_copie_si_comanda_verifica_la_fel(m):
    # `_graf` există în folderul rulării, nu și în copie
    m.scrie([nd("a", verificare="test -f a.txt && test ! -d _graf"), nd("b")])
    coduri = []

    def b(ctx):
        (ctx.dir / "a.txt").write_text("a\n", encoding="utf-8")
        coduri.append(m.cli("verifica", m.gfile, "a"))  # cum o rulează agentul, pe Windows în Git Bash
    m.fals.builderi["a"] = b
    assert m.run() == 0
    assert coduri == [0] and not m.ev("verificare_picata")


def test_copiile_se_sterg_la_final(m):
    m.scrie([nd("a"), nd("b")])
    assert m.run() == 0
    assert len(m.ev("copie_creata")) == 2
    assert not (m.gd / "wt").exists() or not any((m.gd / "wt").iterdir())
    assert all("copie" not in s for s in m.stare()["noduri"].values())


def test_copia_nodului_esuat_ramane_si_e_numita_in_retro_apoi_resume_o_sterge(m):
    m.scrie([nd("a", verificare="false", max_iter=1), nd("b")])
    assert m.run() == 2
    copie = Path(m.stare()["noduri"]["a"]["copie"])
    assert copie.is_dir() and (copie / "a.txt").exists() and not (m.dir / "a.txt").exists()
    assert "copie" not in m.stare()["noduri"]["b"] and not any(p.name.startswith("b-") for p in (m.gd / "wt").iterdir())
    assert graf.cale(copie) in (m.gd / "retro.md").read_text(encoding="utf-8")
    m.scrie([nd("a"), nd("b")])
    assert m.run("resume") == 0
    assert not copie.exists() and (m.dir / "a.txt").exists()


def test_cu_sandbox_taburile_pornesc_in_folderul_rularii_care_cuprinde_copia_si_graf(m):
    """Zona de scriere a sandbox-ului codex/agy e cwd-ul tabului: rămâne folderul rulării, care cuprinde și copia
    nodului, și `_graf` (gata, răspunsuri). O zonă egală cu copia ar bloca fișierul gata."""
    m.agenti(sandbox={"shell": {"scoate": [], "adauga": []}})
    m.scrie([nd("a"), nd("b")], sandbox=True)
    assert m.run() == 0
    cwd = {a[a.index("--cwd") + 1] for a in m.fals.apeluri if a[:2] == ("tab", "create")}
    assert cwd == {str(m.dir)}
    for i in ("a", "b"):
        assert m.dir in dir_brief(m, f"{i}.1.md").parents


def test_un_folder_din_iesiri_si_un_fisier_sters_ajung_in_folderul_rularii(m):
    """Pe codul vechi trece fiindcă nodul scria direct în rulare; pe cel nou probează aducerea înapoi."""
    (m.dir / "web").mkdir()
    (m.dir / "web" / "vechi.html").write_text("v\n", encoding="utf-8")
    m.scrie([nd("a", iesiri=["web/"], verificare="test -f web/index.html"), nd("b")])

    def b(ctx):
        (ctx.dir / "web" / "index.html").write_text("i\n", encoding="utf-8")
        (ctx.dir / "web" / "vechi.html").unlink()
    m.fals.builderi["a"] = b
    assert m.run() == 0
    assert (m.dir / "web" / "index.html").exists() and not (m.dir / "web" / "vechi.html").exists()


def test_copia_nu_ia_starea_runnerului_si_folderele_de_unelte(m):
    # .git, node_modules și .venv opresc de tot izolarea (testele de mai jos); aici: cache-urile nu ajung în copie
    for d in ("__pycache__", ".pytest_cache", "src"):
        (m.dir / d).mkdir()
        (m.dir / d / "x.txt").write_text("x\n", encoding="utf-8")
    m.scrie([nd("a"), nd("b")])
    vazut = []
    m.fals.builderi["a"] = lambda ctx: vazut.append(sorted(p.name for p in ctx.dir.iterdir())) or cu_tmp("a")(ctx)
    assert m.run() == 0
    assert vazut == [["src"]]


def test_plannerul_afla_ca_nodurile_paralele_sunt_izolate():
    text = Path(graf.__file__).parent.parent.joinpath("templates", "planner_extra.md").read_text(encoding="utf-8")
    assert "copie proprie" in text and "Un lanț se justifică doar printr-un fișier consumat" in text


def test_nodul_esuat_reluat_de_meta_isi_regaseste_iesirile_in_copia_noua(m):
    """În folderul comun, reluarea continua pe fișierele încercării eșuate; în copie, la fel: copia nouă ia folderul
    rulării de acum, plus `iesiri` din copia veche. Meta primește și calea copiei."""
    m.scrie([nd("a", verificare="grep -q gata a.txt", max_iter=1), nd("b")], meta="la_probleme")
    m.fals.meta = [{"decizie": "reia", "motiv": "t", "actiuni": [{"actiune": "reia", "nod": "a"}]}]
    vazut = []

    def b(ctx):
        f = ctx.dir / "a.txt"
        vazut.append(f.read_text(encoding="utf-8") if f.exists() else None)
        f.write_text("prima\n" if ctx.nr == 1 else "gata\n", encoding="utf-8")
    m.fals.builderi["a"] = b
    assert m.run() == 0
    assert vazut == [None, "prima\n"] and (m.dir / "a.txt").read_text(encoding="utf-8") == "gata\n"
    meta = [p for p in m.fals.prompturi if p[1] == "meta"]
    assert meta and "copia lui izolată" in m.brief(meta[0][3])


# ---------- revizia PR #38 unificat: izolarea implicită e prudentă (cazurile care treceau pe main nu se strică) ----------
def doi_paraleli(m, **kw):
    return [nd("a", max_iter=1, **kw), nd("b", max_iter=1, **kw)]


@pytest.mark.parametrize("folder", [".git", "node_modules", ".venv"])
def test_folderul_cu_repo_sau_dependente_nu_se_izoleaza(m, folder):
    (m.dir / folder).mkdir()
    m.scrie(doi_paraleli(m))
    assert m.run() == 0
    assert not m.ev("copie_creata") and m.ev("izolare_sarita")         # înainte: copii fără .git / dependențe


def test_verificarea_cu_calea_absoluta_a_rularii_nu_se_izoleaza(m):
    m.scrie([nd("a", max_iter=1, verificare=f"test -f '{graf.cale(m.dir)}/a.txt'"), nd("b", max_iter=1)])
    assert m.run() == 0                                                # înainte: rc 2, nodul a pica la fiecare iterație
    assert not m.ev("copie_creata", nod="a") and m.ev("izolare_sarita", nod="a")


def test_graf_in_chiar_folderul_rularii_nu_se_izoleaza(m):
    m.scrie(doi_paraleli(m), dir=str(m.gd))
    assert m.run() == 0
    assert not m.ev("copie_creata")


def test_folderul_prea_mare_nu_se_copiaza(m, monkeypatch):
    monkeypatch.setattr(graf.Rulare, "MAX_COPIE", 10)                   # octeți: orice folder real îl depășește
    (m.dir / "date.bin").write_bytes(b"x" * 100)
    m.scrie(doi_paraleli(m))
    assert m.run() == 0
    assert not m.ev("copie_creata") and any("mare" in e.get("motiv", "") for e in m.ev("izolare_sarita"))
