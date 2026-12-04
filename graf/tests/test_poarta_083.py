"""Regresiile din 0.8.3: auditul porților pe 0.8.2 (cazurile 03E06, 01G10, 07S04, 02C10) și revizia Codex a lui
0.8.2 (`workspace` invalid, `auto` și `analiza` care scriau pe disc înainte de verificarea panoului herdr).
Fiecare test pica pe 0.8.2."""
import pytest

import graf


def nod(i="a", **kw):
    return dict(id=i, tip="mecanic", brief=f"Construiește {i}.", iesiri=[f"{i}.txt"],
                verificare=f"test -s {i}.txt", critic=0, max_iter=1, escaladare=False) | kw


def statusuri(m):
    return {k: v["status"] for k, v in m.stare()["noduri"].items()}


def builderi(m, nid):
    return [p for p in m.fals.prompturi if p[1:3] == ("builder", nid)]


def scrie(nume, text):
    def build(ctx):
        (ctx.dir / nume).write_text(text)
    return build


def continut(radacina):
    return {p.relative_to(radacina): p.read_bytes() if p.is_file() else None for p in radacina.rglob("*")}


# 03E06: o poartă verde care nu privește ieșirea declarată aproba nodul fără fișier și pornea avalul
def test_iesirea_declarata_lipsa_respinge_poarta_si_nu_porneste_avalul(m):
    m.fals.builderi["a"] = lambda ctx: None
    m.scrie([nod(verificare="test -d ."), nod("z", depinde_de=["a"], intrari=["a.txt"])], max_taburi=1)
    rc = m.run()
    assert statusuri(m)["a"] != "aprobat" and not builderi(m, "z") and rc != 0, (rc, statusuri(m))
    picate = [e for e in m.ev("poarta") if not e.get("ok")]
    assert picate, m.ev("poarta")


def test_iesirea_declarata_prezenta_trece_ca_inainte(m):
    m.fals.builderi["a"] = scrie("a.txt", "gata")
    m.scrie([nod(verificare="test -d ."), nod("z", depinde_de=["a"], intrari=["a.txt"])], max_taburi=1)
    assert m.run() == 0 and statusuri(m) == {"a": "aprobat", "z": "aprobat"}


# 01G10: o dependență repetată se număra de două ori spre cvorum
@pytest.mark.parametrize("cmd", ("valideaza", "run"))
def test_dependenta_repetata_e_refuzata(m, cmd):
    m.scrie([nod(), nod("c"), nod("b", depinde_de=["a", "a", "c"], cvorum=2)])
    rc = m.cli(cmd, m.gfile)
    assert isinstance(rc, str) and "repetat" in rc.casefold(), rc
    assert not m.fals.prompturi


# 07S04: ștergerea unui fișier existent, în afara `iesiri`, nu era văzută de `iesiri_stricte`
def test_stergerea_unui_fisier_in_afara_iesirilor_e_prinsa(m):
    (m.dir / "side.txt").write_text("înainte")

    def build(ctx):
        (ctx.dir / "a.txt").write_text("candidat")
        (ctx.dir / "side.txt").unlink()
    m.fals.builderi["a"] = build
    m.scrie([nod()], iesiri_stricte=True, max_taburi=1)
    rc = m.run()
    assert rc != 0 and statusuri(m)["a"] != "aprobat", (rc, statusuri(m))
    assert any("side.txt" in e.get("fisiere", []) for e in m.ev("scriere_in_afara_iesirilor"))


def test_stergerea_facuta_de_poarta_nu_e_a_builderului(m):
    """Un artefact vechi pe care îl șterge comanda de verificare (curățenie) nu e o scriere a builderului."""
    (m.dir / "vechi.tmp").write_text("de șters de poartă")
    m.fals.builderi["a"] = scrie("a.txt", "candidat")
    m.scrie([nod(verificare="rm -f vechi.tmp && test -s a.txt")], iesiri_stricte=True, max_taburi=1)
    assert m.run() == 0 and statusuri(m)["a"] == "aprobat"
    assert not m.ev("scriere_in_afara_iesirilor")


# 02C10 și cheile-surori: o valoare explicită de alt tip trecea tăcut la implicit
@pytest.mark.parametrize("cheie,valoare", (("observare", []), ("canal", []), ("transport", ""), ("observare", False)))
@pytest.mark.parametrize("cmd", ("valideaza", "run", "resume"))
def test_valoare_explicita_invalida_nu_cade_tacut_pe_implicit(m, monkeypatch, cmd, cheie, valoare):
    for v in ("SUPERBORIS_OBSERVARE", "SUPERBORIS_CANAL", "SUPERBORIS_TRANSPORT"):
        monkeypatch.delenv(v, raising=False)
    m.scrie([nod()], **{cheie: valoare})
    initial = continut(m.gfile.parent)
    rc = m.cli(cmd, m.gfile)
    assert isinstance(rc, str) and f"INVALID: rulare.{cheie}:" in rc, rc
    assert continut(m.gfile.parent) == initial and not m.fals.prompturi


# Codex 2: `workspace: true` trecea de verificarea de pornire, iar `resume` ștergea apoi `_graf/wt/`
@pytest.mark.parametrize("valoare", (True, "", 7, ["w"]))
@pytest.mark.parametrize("cmd", ("valideaza", "run", "resume"))
def test_workspace_invalid_e_refuzat_fara_efecte(m, cmd, valoare):
    m.scrie([nod()], workspace=valoare)
    f = m.gfile.parent / "wt" / "neterminat.txt"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("de păstrat")
    initial = continut(m.gfile.parent)
    rc = m.cli(cmd, m.gfile)
    assert isinstance(rc, str) and "INVALID: rulare.workspace:" in rc, rc
    assert continut(m.gfile.parent) == initial


# Codex 3: `auto` și `analiza` scriau pe disc înainte să verifice panoul herdr
@pytest.mark.parametrize("lipseste", ("HERDR_ENV", "HERDR_WORKSPACE_ID"))
def test_auto_refuza_in_afara_herdr_fara_sa_scrie(m, monkeypatch, tmp_path, lipseste):
    monkeypatch.delenv(lipseste)
    tinta = tmp_path / "auto_rulare"
    (tinta / "_graf").mkdir(parents=True)
    (tinta / "_graf" / "graf.yaml").write_text("de păstrat", encoding="utf-8")
    initial = continut(tinta)
    with pytest.raises(SystemExit, match="herdr"):
        graf.main(["auto", "fă un fișier text", str(tinta)])
    assert continut(tinta) == initial and not m.fals.prompturi


@pytest.mark.parametrize("lipseste", ("HERDR_ENV", "HERDR_WORKSPACE_ID"))
def test_analiza_refuza_in_afara_herdr_fara_sa_scrie(m, monkeypatch, lipseste):
    m.scrie([nod()], sarcina="fă un fișier text")
    monkeypatch.delenv(lipseste)
    initial = continut(m.gfile.parent)
    with pytest.raises(SystemExit, match="herdr"):
        graf.main(["analiza", str(m.gfile)])
    assert continut(m.gfile.parent) == initial and not m.fals.prompturi


def test_iesirea_uitata_de_builder_pica_poarta_si_nodul_nu_se_aproba(m):
    """Scenariul din test_audit.py (builderul uită `rezultat.txt`, poarta nu-l cere), acum oprit de runner."""
    m.fals.builderi["a"] = scrie("a.txt", "ok\n")
    m.scrie([nod(iesiri=["a.txt", "rezultat.txt"])])
    assert m.run() != 0 and statusuri(m)["a"] != "aprobat" and not m.ev("aprobat", nod="a")
    assert any("rezultat.txt" in str(e) for e in m.ev("verificare_picata")) or m.ev("poarta")


@pytest.mark.parametrize("izolare", ("auto", "niciuna"))
@pytest.mark.parametrize("gol", (False, True))
def test_folder_numit_fara_bara_in_copia_nodului_nu_e_iesire_lipsa(m, izolare, gol):
    """Revizia PR #130: cu `izolare: auto`, folderul există doar în copia nodului până la aprobare; regula auditului
    îl căuta în folderul rulării, îl lua drept fișier și pica poarta unui nod corect."""
    def build(ctx):
        (ctx.dir / "out").mkdir()
        if not gol:
            (ctx.dir / "out" / "x.txt").write_text("1")
    m.fals.builderi["a"] = build
    m.scrie([nod(iesiri=["out"], verificare="test -d out"), nod("b", verificare="true", iesiri=["b.txt"])],
            izolare=izolare, max_taburi=2)
    m.fals.builderi["b"] = scrie("b.txt", "b")
    m.run()
    assert statusuri(m)["a"] == "aprobat", (statusuri(m), m.ev("poarta"))
