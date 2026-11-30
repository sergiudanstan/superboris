"""Test diferențial: funcțiile din graf.py dau același verdict ca modelul Lean (`graf/lean/Superboris/Graf.lean`)
pe vectorii din `graf/lean/vectori/graf.json` (generați de `lake exe vectori_graf`). Offline, fără Lean.

Acoperă: `verifica_graf` cu `verificare_obligatorie` (a), `atribuire_nesigura` (b), clasificarea unui fișier de
`scrieri_in_afara` (c1) și decizia din `nod()` (`judeca_afara`, c2). La coadă, testele găurilor găsite la modelare
(fiecare a picat înaintea reparației)."""
import datetime as dt
import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

import graf

VECTORI = json.loads((Path(__file__).resolve().parent.parent / "lean" / "vectori" / "graf.json").read_text(encoding="utf-8"))
AZI = dt.datetime(2026, 11, 27, 10, 0, 0)


def cazuri(k):
    return VECTORI[k]


def iso(s):
    return (AZI + dt.timedelta(seconds=s)).isoformat(timespec="seconds")


@pytest.fixture
def R(m):
    m.scrie([{"id": "a", "tip": "mecanic", "brief": "x", "iesiri": ["a.txt"], "verificare": "true"}])
    return graf.Rulare(m.gfile)


def test_sunt_destule_cazuri():
    assert sum(len(v) for v in VECTORI.values()) >= 1000
    assert set(VECTORI) == {"a", "b", "c1", "c2"} and all(len(v) >= 200 for v in VECTORI.values())


def test_a_verificare_obligatorie(R):
    gd = str(R.gd)
    rau = []
    for c in cazuri("a"):
        noduri = {}
        for i, n in enumerate(c[1]):
            n = json.loads(json.dumps(n).replace("$GD", gd).replace("$DIR", str(R.dir)))
            n = {{"t": "tip", "o": "iesiri", "v": "verificare", "f": "fara_verificare"}[k]: v for k, v in n.items()}
            n.update(id=f"n{i}", brief="x")
            noduri[n["id"]] = n
        R.verificare_obligatorie = bool(c[0])
        try:
            R.verifica_graf(noduri)
            ok = True
        except ValueError as e:
            assert "verificare" in str(e), (c, e)  # nicio altă regulă nu trebuie să pice pe aceste noduri
            ok = False
        if ok != bool(c[2]):
            rau.append(c)
    assert not rau, rau[:3] if False else [dict(x[0]) for x in rau[:2]] if False else rau[:3]


def test_b_atribuire_nesigura(R):
    rau = []
    for c in cazuri("b"):
        noduri, nid, start, nesigur = c
        R.noduri = {f"n{i}": {"id": f"n{i}", "depinde_de": [f"n{d}" for d in n[0]]} for i, n in enumerate(noduri)}
        stare = {}
        for i, (deps, status, final, izolat, copie) in enumerate(noduri):
            s = {"izolat": bool(izolat)}
            if status:
                s["status"] = status
            if final is not None:
                s["final"] = iso(final)
            if copie:
                s["copie"] = "/x"
            stare[f"n{i}"] = s
        stare[f"n{nid}"]["start"] = iso(start) if start is not None else None
        R.stare["noduri"] = stare
        motiv = R.atribuire_nesigura(f"n{nid}")
        gasit = None if motiv is None else int(motiv.split("`")[1][1:])
        if gasit != nesigur:
            rau.append((c, motiv))
    assert not rau, rau[:3] if False else [dict(x[0]) for x in rau[:2]] if False else rau[:3]


class Instante:
    """Ora (ms de la AZI) ca float exact așa cum o întoarce `stat` după `utime`: egalitățile din model rămân egalități."""

    def __init__(self, dir_):
        self.p, self.k, self.t0 = dir_ / "_sonda", {}, AZI.timestamp()

    def __call__(self, ms):
        if ms not in self.k:
            self.p.write_text("")
            ns = int(self.t0 * 1e9) + ms * 1_000_000 - 100_000 * 1_000_000
            os.utime(self.p, ns=(ns, ns))
            self.k[ms] = self.p.stat().st_mtime
        return self.k[ms]


def test_c1_clasificarea_unui_fisier(R, tmp_path):
    w = tmp_path / "sonda"
    w.mkdir()
    ins = Instante(w)
    R.dir_lucru = lambda nid: R.dir
    nume = {"nu": "x.txt", "ds": ".DS_Store", "log": "run.log", "pyc": "mod.pyc"}
    def precis(t):
        return dt.datetime.fromtimestamp(t).isoformat(timespec="microseconds")

    rau = []
    for (areIesiri, start, pana, areIgnora, mt, filtru, inIesiri, ignorat, raportat, nou, deBuilder,
         inVecin, inceputVecin, finalVecin) in cazuri("c1"):
        c = dict(areIesiri=areIesiri, start=100_000 + 250 * start, mt=100_000 + 250 * mt, inIesiri=inIesiri,
                 pana=None if pana is None else 100_000 + 250 * pana, areIgnora=areIgnora,
                 ignorat=None if ignorat is None else 100_000 + 250 * ignorat,
                 ignora_nou=None if nou is None else 100_000 + 250 * nou, clasa="raportat" if raportat else "-")
        f = nume[("nu", "ds", "log", "pyc")[filtru]]
        p = R.dir / f
        p.write_text("")
        ns = int(ins.t0 * 1e9) + (c["mt"] - 100_000) * 1_000_000
        os.utime(p, ns=(ns, ns))
        n = {"id": "a", "iesiri": [f if c["inIesiri"] else "alt.txt"] if c["areIesiri"] else []}
        R.noduri = {"a": n, "b": {"iesiri": [f if inVecin else "b.txt"]}}
        vecin = {"status": "asteapta"}
        if inceputVecin is not None:
            vecin.update(status="ruleaza", start=precis(ins(100_000 + 250 * inceputVecin)))
            if finalVecin is not None:
                vecin.update(status="aprobat", final=precis(ins(100_000 + 250 * finalVecin)))
        R.stare["noduri"]["b"] = vecin
        ignora = None
        if c["areIgnora"]:
            ignora = {} if c["ignorat"] is None else {f: ins(c["ignorat"])}
        pana = None if c["pana"] is None else ins(c["pana"])
        try:
            r = R.scrieri_in_afara(n, iso((c["start"] - 100_000) // 1000), pana, ignora, start_ts=ins(c["start"]),
                                   ale_builderului={f} if deBuilder else None)
        finally:
            p.unlink()
        clasa = "raportat" if r == [f] else None
        nou = None if ignora is None or f not in ignora else ignora[f]
        asteptat_nou = None if c["ignora_nou"] is None else ins(c["ignora_nou"])
        if c["areIgnora"] and c["areIesiri"]:
            nou_ok = nou == asteptat_nou
        else:
            nou_ok = True
        if (c["clasa"] == "raportat") != (clasa == "raportat") or r not in ([], [f]) or not nou_ok:
            rau.append((c, r, nou))
    assert not rau, rau[:3] if False else [dict(x[0]) for x in rau[:2]] if False else rau[:3]


def test_c2_decizia_din_nod(R, tmp_path, monkeypatch):
    rau = []
    for strict, copie, gitOk, startA, (_, bst, bfin, biz, _), cifre, vl in cazuri("c2"):
        afara = [f"f{i:02d}.txt" for i in range(len(cifre))]
        bits = [int(x) for x in cifre]
        la_start = {f for f, x in zip(afara, bits) if x >= 2}
        diferite = {f for f, x in zip(afara, bits) if x % 2 == 0}
        c = {"copie": copie, "verdict": {"r": "respins", "p": "raportat", "i": "ignorat"}[vl]}
        R.iesiri_stricte = bool(strict)
        R.git_start = {"a": "sha0"}
        R.noduri = {"a": {"id": "a"}, "b": {"id": "b"}}
        sb = {"izolat": bool(biz)}
        if bst:
            sb["status"] = bst
        if bfin is not None:
            sb["final"] = iso(bfin)
        R.stare["noduri"] = {"a": {"status": "ruleaza", "start": iso(startA)}, "b": sb}
        if copie:
            R.stare["noduri"]["a"]["copie"] = str(tmp_path / "copie")
        git = R.dir / ".git"
        if gitOk:
            git.mkdir(exist_ok=True)
        elif git.exists():
            git.rmdir()

        def fals(cmd, **kw):
            if cmd[1] == "ls-tree":
                out = "".join(f"{f}\0" for f in afara if f in la_start)
            else:                                                  # git diff --name-only -z <sha0>
                out = "".join(f"{f}\0" for f in afara if f in diferite and f in la_start)
            return SimpleNamespace(returncode=0, stdout=out)
        monkeypatch.setattr(graf.subprocess, "run", fals)
        filtrat, respins = R.judeca_afara("a", afara, bool(c["copie"]))[:2]
        verdict = "ignorat" if not filtrat else "respins" if respins else "raportat"
        if verdict != c["verdict"]:
            rau.append((c, verdict))
    assert not rau, rau[:3] if False else [dict(x[0]) for x in rau[:2]] if False else rau[:3]


# ---- găurile găsite la modelare; fiecare test a picat pe codul de dinainte de reparație ----

def nd(i, **kw):
    return {"id": i, "tip": "mecanic", "brief": f"Scrie {i}.txt.", "iesiri": [f"{i}.txt"], "critic": 1,
            "verificare": f"test -f {i}.txt", **kw}


def test_final_vechi_nu_ascunde_un_nod_reluat(R):
    """`reia`/`resume` lasă `final` de la încercarea veche: nodul reluat părea încheiat și vecinul era respins pe nedrept."""
    R.noduri = {"j": {"id": "j"}, "k": {"id": "k"}}
    R.stare["noduri"] = {"j": {"status": "asteapta"}, "k": {"status": "ruleaza", "start": iso(10)}}
    assert R.trece("j", "ruleaza")
    assert R.trece("j", "aprobat", final=iso(5))
    R.trece("j", "asteapta", iter=0)
    assert R.trece("j", "ruleaza")
    assert "`j`" in (R.atribuire_nesigura("k") or "")


def test_start_exact_nu_pune_pe_seama_nodului_un_fisier_scris_inainte(R):
    """Fișier scris la x,4 s, nodul pornit la x,8 s: `start` trunchiat la secundă îl socotea al nodului."""
    n = {"id": "a", "iesiri": ["a.txt"]}
    p = R.dir / "strain.txt"
    p.write_text("")
    t = AZI.timestamp() + 0.4
    os.utime(p, (t, t))
    assert R.scrieri_in_afara(n, iso(0)) == ["strain.txt"]                 # fără ora exactă: vechiul comportament
    assert R.scrieri_in_afara(n, iso(0), start_ts=t + 0.4) == []
    assert R.scrieri_in_afara(n, iso(0), start_ts=t - 0.1) == ["strain.txt"]


def test_nod_trece_ora_exacta_a_pornirii(m):
    m.scrie([nd("a")], izolare="niciuna", iesiri_stricte=True)
    antes = time.time()
    (m.dir / "vechi.txt").write_text("de dinainte")                      # scris chiar înainte de pornire
    os.utime(m.dir / "vechi.txt", (antes, antes))
    assert m.run() == 0
    assert not m.ev("scriere_in_afara_respinsa") and not m.ev("scriere_in_afara_iesirilor")


def test_artefactul_unei_verificari_picate_nu_e_al_builderului(m):
    """Verificarea care pică scrie `esec.txt`; la iterația următoare trece fără să-l rescrie: nu e vina builderului."""
    m.scrie([nd("a", verificare="test -f a.txt || { echo x > esec.txt; exit 1; }")], izolare="niciuna",
            iesiri_stricte=True)

    def b(ctx):
        if ctx.nr > 1:
            (ctx.dir / "a.txt").write_text("a\n", encoding="utf-8")
    m.fals.builderi["a"] = b
    assert m.run() == 0
    assert (m.dir / "esec.txt").exists()
    assert not m.ev("scriere_in_afara_respinsa")


@pytest.mark.skipif(shutil.which("git") is None, reason="fără git")
def test_plafonul_de_20_nu_ascunde_o_scriere_straina(m):
    """25 de fișiere urmărite, atinse și identice cu HEAD (ca după `git checkout`), plus un fișier străin nou:
    plafonul de 20 se aplica înaintea filtrării git și fișierul străin dispărea din raport."""
    git = lambda *a: subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", *a], cwd=m.dir, check=True,
                                    capture_output=True)
    git("init", "-q")
    for i in range(25):
        (m.dir / f"f{i:02d}.txt").write_text(f"{i}\n")
    git("add", "f00.txt", *[f"f{i:02d}.txt" for i in range(25)])
    git("commit", "-q", "-m", "init")
    m.scrie([nd("a")], izolare="niciuna", iesiri_stricte=True)

    def b(ctx):
        (ctx.dir / "a.txt").write_text("a\n", encoding="utf-8")
        for i in range(25):
            p = ctx.dir / f"f{i:02d}.txt"
            t = time.time()
            os.utime(p, (t, t))
        if ctx.nr == 1:
            (ctx.dir / "zz_strain.txt").write_text("x\n", encoding="utf-8")
        else:
            (ctx.dir / "zz_strain.txt").unlink(missing_ok=True)
    m.fals.builderi["a"] = b
    assert m.run() == 0
    assert m.ev("scriere_in_afara_respinsa", nod="a")[0]["fisiere"] == ["zz_strain.txt"]


# ---- runda 3: HEAD de la pornirea nodului și fișierele builderului rescrise de verificare ----

def _git(dir_, *a):
    return subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", *a], cwd=dir_, check=True,
                          capture_output=True, text=True)


def _repo(m, **fisiere):
    _git(m.dir, "init", "-q")
    for nume, txt in fisiere.items():
        (m.dir / nume).write_text(txt)
    _git(m.dir, "add", *fisiere)
    _git(m.dir, "commit", "-q", "-m", "init")


@pytest.mark.skipif(shutil.which("git") is None, reason="fără git")
def test_fisier_strain_comis_de_builder_nu_scapa_de_garda(m):
    """Builderul scrie `stray.py` în afara `iesiri`, apoi `git add` + `git commit`: față de HEAD-ul curent ar fi „urmărit
    și identic”; față de HEAD-ul de la pornirea nodului nu exista, deci rămâne scriere străină."""
    _repo(m, **{"vechi.txt": "v\n"})
    m.scrie([nd("a")], izolare="niciuna", iesiri_stricte=True)

    def b(ctx):
        (ctx.dir / "a.txt").write_text("a\n", encoding="utf-8")
        if ctx.nr == 1:
            (ctx.dir / "stray.py").write_text("x = 1\n", encoding="utf-8")
            _git(ctx.dir, "add", "stray.py")
            _git(ctx.dir, "commit", "-q", "-m", "strain")
        else:
            (ctx.dir / "stray.py").unlink(missing_ok=True)
    m.fals.builderi["a"] = b
    assert m.run() == 0
    assert m.ev("scriere_in_afara_respinsa", nod="a")[0]["fisiere"] == ["stray.py"]


@pytest.mark.skipif(shutil.which("git") is None, reason="fără git")
def test_fisier_existent_schimbat_si_comis_ramane_raportat(m):
    _repo(m, **{"vechi.txt": "v\n"})
    m.scrie([nd("a")], izolare="niciuna", iesiri_stricte=True)

    def b(ctx):
        (ctx.dir / "a.txt").write_text("a\n", encoding="utf-8")
        if ctx.nr == 1:
            (ctx.dir / "vechi.txt").write_text("schimbat\n", encoding="utf-8")
            _git(ctx.dir, "commit", "-q", "-a", "-m", "schimbat")
        else:
            _git(ctx.dir, "checkout", "-q", "HEAD~1", "--", "vechi.txt")
    m.fals.builderi["a"] = b
    assert m.run() == 0
    assert m.ev("scriere_in_afara_respinsa", nod="a")[0]["fisiere"] == ["vechi.txt"]
    assert not m.ev("scriere_in_afara_respinsa", iter=2)                  # readus la starea de la start: iese din raport


def test_fisierul_builderului_rescris_de_verificare_ramane_al_lui(m):
    """Builderul scrie `stray.py`, iar verificarea (`black .`, `ruff --fix`) îl rescrie: `mt >= pana` îl făcea artefact."""
    m.scrie([nd("a", verificare="test -f a.txt && test -f stray.py && echo formatat > stray.py")],
            izolare="niciuna", iesiri_stricte=True)

    def b(ctx):
        (ctx.dir / "a.txt").write_text("a\n", encoding="utf-8")
        if ctx.nr == 1:
            (ctx.dir / "stray.py").write_text("x=1\n", encoding="utf-8")
    m.fals.builderi["a"] = b
    m.run()
    assert m.ev("scriere_in_afara_respinsa", nod="a", iter=1)[0]["fisiere"] == ["stray.py"]
