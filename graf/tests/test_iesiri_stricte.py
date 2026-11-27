"""`rulare.iesiri_stricte`: un nod care a scris în afara `iesiri` e respins fără critic, în copia lui izolată sau, în
folderul comun, când atribuirea e sigură (niciun alt nod n-a rulat acolo în fereastra lui)."""
import pytest

import graf


def nd(i, **kw):
    return {"id": i, "tip": "mecanic", "brief": f"Scrie {i}.txt.", "iesiri": [f"{i}.txt"], "critic": 1,
            "verificare": f"test -f {i}.txt", **kw}


def cu_strain(nume, o_singura_data=False):
    """Builderul scrie ieșirea și `strain.txt`, în afara `iesiri`; cu `o_singura_data`, la a doua încercare îl șterge."""
    incercari = []

    def b(ctx):
        incercari.append(ctx.nr)
        (ctx.dir / f"{nume}.txt").write_text(nume + "\n", encoding="utf-8")
        if o_singura_data and len(incercari) > 1:
            (ctx.dir / "strain.txt").unlink(missing_ok=True)
        else:
            (ctx.dir / "strain.txt").write_text(nume + "\n", encoding="utf-8")
    return b


def ambii_deodata(m):
    m.fals.retine = lambda ctx: ctx.fel == "builder" and ctx.nod in ("a", "b") and \
        len([p for p in m.fals.prompturi if p[1] == "builder" and p[2] in ("a", "b")]) < 2


def criticii(m, nod):
    return [p for p in m.fals.prompturi if p[1] == "critic" and p[2] == nod]


def test_copie_izolata_cu_scriere_in_afara_e_respinsa_fara_critic(m):
    m.scrie([nd("a"), nd("b")], izolare="auto", iesiri_stricte=True)
    m.fals.builderi["a"] = cu_strain("a", o_singura_data=True)
    ambii_deodata(m)
    assert m.run() == 0
    e = m.ev("scriere_in_afara_respinsa", nod="a")
    assert len(e) == 1 and e[0]["fisiere"] == ["strain.txt"] and e[0]["iter"] == 1
    assert "strain.txt" in m.brief("a.2.md")                         # feedbackul ajunge la builderul următor
    assert not (m.dir / "strain.txt").exists()
    assert len(criticii(m, "a")) == 1                                # criticul n-a rulat la iterația respinsă


def test_folder_comun_cu_nod_paralel_nu_se_respinge_si_motivul_e_in_jurnal(m):
    m.scrie([nd("a", max_iter=1), nd("b", max_iter=1)], izolare="niciuna", iesiri_stricte=True)
    m.fals.builderi["a"] = cu_strain("a")
    ambii_deodata(m)
    assert m.run() == 0
    assert not m.ev("scriere_in_afara_respinsa")
    assert "alt nod" in m.ev("scriere_in_afara_nerespinsa", nod="a")[0]["motiv"]
    assert m.ev("scriere_in_afara_iesirilor", nod="a")[0]["fisiere"] == ["strain.txt"]   # critic: ca înainte


def test_folder_comun_cu_nod_singur_e_respins(m):
    m.scrie([nd("a")], izolare="niciuna", iesiri_stricte=True)
    m.fals.builderi["a"] = cu_strain("a", o_singura_data=True)
    assert m.run() == 0
    assert m.ev("scriere_in_afara_respinsa", nod="a")[0]["fisiere"] == ["strain.txt"]
    assert len(criticii(m, "a")) == 1 and "strain.txt" in m.brief("a.2.md")


def test_optiunea_oprita_nu_schimba_comportamentul(m):
    """Control: implicit nodul cu scriere în afara `iesiri` trece la critic, ca înainte."""
    m.scrie([nd("a")], izolare="niciuna")
    m.fals.builderi["a"] = cu_strain("a")
    assert m.run() == 0
    assert not m.ev("scriere_in_afara_respinsa") and not m.ev("scriere_in_afara_nerespinsa")
    assert m.ev("scriere_in_afara_iesirilor", nod="a") and len(criticii(m, "a")) == 1


def test_iesiri_stricte_necunoscut_e_refuzat(m):
    m.scrie([nd("a")], iesiri_stricte="poate")
    with pytest.raises(ValueError):
        graf.Rulare(m.gfile, descopera=False)
