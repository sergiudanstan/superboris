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
    """Control: cu `iesiri_stricte: false` scris explicit, nodul cu scriere în afara `iesiri` trece la critic."""
    m.scrie([nd("a")], izolare="niciuna", iesiri_stricte=False)
    m.fals.builderi["a"] = cu_strain("a")
    assert m.run() == 0
    assert not m.ev("scriere_in_afara_respinsa") and not m.ev("scriere_in_afara_nerespinsa")
    assert m.ev("scriere_in_afara_iesirilor", nod="a") and len(criticii(m, "a")) == 1


def test_iesiri_stricte_necunoscut_e_refuzat(m):
    m.scrie([nd("a")], iesiri_stricte="poate")
    with pytest.raises(ValueError):
        graf.Rulare(m.gfile, descopera=False)


def test_artefactul_portii_se_recunoaste_si_fara_o_ora_noua(m, monkeypatch):
    import os
    from datetime import datetime

    verifica = graf.Rulare.verifica

    def poarta(self, n, *args, **kwargs):
        ok, out = verifica(self, n, *args, **kwargs)
        if n.get("id") == "a":
            f = self.dir / "acoperire.xml"
            f.write_text("acoperire", encoding="utf-8")
            ora = datetime.fromisoformat(self.stare["noduri"]["a"]["start"]).timestamp()
            os.utime(f, (ora, ora))  # aceeași oră ca la pornire, înainte de poartă
        return ok, out

    monkeypatch.setattr(graf.Rulare, "verifica", poarta)
    m.scrie([nd("a")], izolare="niciuna", iesiri_stricte=True)
    assert m.run() == 0
    assert (m.dir / "acoperire.xml").is_file()
    assert not m.ev("scriere_in_afara_respinsa", nod="a")


def test_verificarea_care_scrie_artefacte_nu_e_vina_builderului(m):
    """Revizia PR #50: `scrieri_in_afara` rula după verificare, deci raportul scris de comanda de verificare
    (coverage, build) făcea respingere pe nedrept. Fișierul de după pornirea verificării nu se socotește."""
    m.scrie([nd("a", verificare="test -f a.txt && echo acoperire > acoperire.xml")], izolare="niciuna", iesiri_stricte=True)
    assert m.run() == 0
    assert (m.dir / "acoperire.xml").exists()
    assert not m.ev("scriere_in_afara_respinsa") and not m.ev("scriere_in_afara_iesirilor")


def test_scrierea_builderului_se_respinge_chiar_cu_verificare_care_scrie(m):
    """Control: limita de sus nu lasă builderul nepedepsit; strain.txt (scris înainte de verificare) tot se respinge."""
    m.scrie([nd("a", verificare="test -f a.txt && echo acoperire > acoperire.xml")], izolare="niciuna", iesiri_stricte=True)
    m.fals.builderi["a"] = cu_strain("a", o_singura_data=True)
    assert m.run() == 0
    assert m.ev("scriere_in_afara_respinsa", nod="a")[0]["fisiere"] == ["strain.txt"]


def test_marcajul_izolat_se_sterge_cand_nodul_reporneste_in_folderul_comun(m):
    """Revizia PR #50: `izolat` rămânea pe viață; după `reia` în folderul comun, nodul nu mai conta ca vecin."""
    m.scrie([nd("a"), nd("b")], izolare="auto", iesiri_stricte=True)
    R = graf.Rulare(m.gfile)
    R.pregateste_copie("a")
    assert R.stare["noduri"]["a"]["izolat"] is True
    R.sterge_copia("a")
    R.izolare = "niciuna"
    R.stare["noduri"]["a"]["status"] = "ruleaza"
    R.stare["noduri"]["a"]["start"] = "2000-01-01T00:00:00"
    R.stare["noduri"]["b"].update(status="ruleaza", start="2000-01-01T00:00:01")
    R.reseteaza_izolarea("a")
    assert not R.stare["noduri"]["a"].get("izolat")
    assert "alt nod (`a`" in (R.atribuire_nesigura("b") or "")


def test_mesajul_nu_cere_stergerea_unui_fisier_existent_fara_git(m):
    m.scrie([nd("a")], izolare="niciuna", iesiri_stricte=True)
    m.fals.builderi["a"] = cu_strain("a", o_singura_data=True)
    assert m.run() == 0
    brief = m.brief("a.2.md")
    assert "NU-l șterge" in brief and "Șterge-le" not in brief


def test_mesajul_in_folder_git_separa_noile_de_cele_urmarite(m):
    import subprocess
    (m.dir / "existent.txt").write_text("original\n", encoding="utf-8")
    g = lambda *a: subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", *a], cwd=m.dir, check=True,
                                  capture_output=True)
    g("init", "-q")
    g("add", "existent.txt")
    g("commit", "-q", "-m", "x")
    m.scrie([nd("a")], izolare="niciuna", iesiri_stricte=True)
    incercari = []

    def b(ctx):
        incercari.append(ctx.nr)
        (ctx.dir / "a.txt").write_text("a\n", encoding="utf-8")
        if len(incercari) == 1:
            (ctx.dir / "existent.txt").write_text("stricat\n", encoding="utf-8")
            (ctx.dir / "nou.txt").write_text("n\n", encoding="utf-8")
        else:
            (ctx.dir / "nou.txt").unlink(missing_ok=True)
            g("checkout", "--", "existent.txt")
    m.fals.builderi["a"] = b
    assert m.run() == 0
    brief = m.brief("a.2.md")
    assert "git checkout -- existent.txt" in brief and "Fișiere noi (nou.txt)" in brief
    assert "NU le șterge" in brief and "Șterge-le" not in brief


def test_ce_scrie_verificarea_pe_gol_nu_e_vina_builderului(m):
    """Unirea cu 0.2.35: `verificare_pe_gol` rulează verificarea o dată, înaintea builderului. Un fișier scris doar
    atunci (aici `lipsa.txt`, când ieșirea încă lipsește) cădea între pornirea nodului și verificarea de după builder,
    deci `iesiri_stricte` îl punea pe seama builderului și respingea nodul pe nedrept."""
    m.scrie([nd("a", verificare="test -f a.txt || touch lipsa.txt; test -f a.txt")], izolare="niciuna",
            iesiri_stricte=True, verificare_pe_gol=True)
    assert m.run() == 0
    assert (m.dir / "lipsa.txt").exists()  # martor: verificarea pe gol chiar a rulat și a scris fișierul
    assert not m.ev("scriere_in_afara_respinsa") and not m.ev("scriere_in_afara_iesirilor")


def test_artefactul_portii_pe_gol_cu_mtime_rotunjit(m, monkeypatch):
    import os
    from datetime import datetime

    verifica = graf.Rulare.verifica

    def poarta(self, n, *args, **kwargs):
        ok, out = verifica(self, n, *args, **kwargs)
        f = self.dir / "lipsa.txt"
        if f.exists() and not (self.dir / "a.txt").exists():
            ora = datetime.fromisoformat(self.stare["noduri"]["a"]["start"]).timestamp()
            os.utime(f, (ora, ora))  # ceasul sistemului de fișiere poate rămâne înaintea porții
        return ok, out

    monkeypatch.setattr(graf.Rulare, "verifica", poarta)
    m.scrie([nd("a", verificare="test -f a.txt || touch lipsa.txt; test -f a.txt")], izolare="niciuna",
            iesiri_stricte=True, verificare_pe_gol=True)
    assert m.run() == 0
    assert (m.dir / "lipsa.txt").is_file()
    assert not m.ev("scriere_in_afara_respinsa", nod="a")


def test_builderul_care_rescrie_artefactul_portii_pe_gol_e_respins(m):
    m.scrie([nd("a", max_iter=1, verificare="test -f a.txt || touch lipsa.txt; test -f a.txt")],
            izolare="niciuna", iesiri_stricte=True, verificare_pe_gol=True)

    def builder(ctx):
        (ctx.dir / "a.txt").write_text("a\n", encoding="utf-8")
        (ctx.dir / "lipsa.txt").write_text("modificat de builder", encoding="utf-8")

    m.fals.builderi["a"] = builder
    assert m.run() == 2
    assert m.ev("scriere_in_afara_respinsa", nod="a")[0]["fisiere"] == ["lipsa.txt"]


def test_iesiri_stricte_respinge_scrierea_in_iesirea_unui_urmas_nepornit(m):
    m.scrie([nd("a", max_iter=1), nd("b", depinde_de=["a"])], izolare="niciuna", iesiri_stricte=True)

    def builder(ctx):
        (ctx.dir / "a.txt").write_text("a\n", encoding="utf-8")
        (ctx.dir / "b.txt").write_text("scris prematur\n", encoding="utf-8")

    m.fals.builderi["a"] = builder
    cod = m.run()
    assert m.ev("scriere_in_afara_respinsa", nod="a")[0]["fisiere"] == ["b.txt"]
    assert cod == 2
    assert not m.ev("start", nod="b")


def test_scanarea_accepta_iesirea_vecinului_doar_in_fereastra_lui(m):
    import datetime as dt
    import os

    m.scrie([nd("a"), nd("b")], izolare="niciuna")
    R = graf.Rulare(m.gfile)
    start = dt.datetime(2026, 1, 1, 12)
    R.stare["noduri"]["b"].update(status="aprobat", start=start.isoformat(timespec="microseconds"),
                                  final=(start + dt.timedelta(seconds=1)).isoformat(timespec="microseconds"))
    p = m.dir / "b.txt"
    p.write_text("b\n", encoding="utf-8")
    for decalaj, afara in [(-0.5, ["b.txt"]), (0.5, []), (1.5, ["b.txt"])]:
        mt = start.timestamp() + decalaj
        os.utime(p, (mt, mt))
        assert R.scrieri_in_afara(R.noduri["a"], (start - dt.timedelta(seconds=1)).isoformat()) == afara


def test_atribuirea_tine_cont_de_suprapunere_si_pentru_noduri_inrudite(m):
    m.scrie([nd("a"), nd("f"), nd("b", depinde_de=["a", "f"]), nd("d"),
             nd("c", depinde_de=["b", "d"], cvorum=1)], izolare="niciuna")
    R = graf.Rulare(m.gfile)
    R.stare["noduri"]["a"].update(status="ruleaza", start="2026-01-01T12:00:00.000000")
    R.stare["noduri"]["c"].update(status="ruleaza", start="2026-01-01T12:00:01.000000")
    assert "alt nod (`c`" in R.atribuire_nesigura("a")
