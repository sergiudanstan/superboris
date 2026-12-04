"""Teste de acceptare pentru reparațiile runner-ului: cerințele R4 și R5 din ANALIZA.md, cu
corecturile din decizii.md. Scrise pe codul de bază (b16fca6): testele de regresie pică pe bază prin
aserțiune (ele sunt specificația reparației) și trebuie să treacă pe versiunea reparată; cele de
control fixează comportamentul care trebuie păstrat și trec și pe bază.

Contract recunoscut de aceste teste (pragurile după care se judecă):
- R4a: `Rulare.scaneaza_secrete(start_iso)` și `Rulare.scrie_preluare(nid, agent, txt, motiv)` nu
  coboară în folderele `.git`, `node_modules`, `__pycache__`, `.pytest_cache` (oriunde în arbore)
  și nici în folderul `_graf` al rulării (`m.gd`). Proba înregistrează căile primite de `os.scandir`
  (prin el trec `Path.rglob`, `Path.walk`, `os.walk` și `os.fwalk`), verifică prezența rădăcinii
  `m.dir` și a subfolderului normal `sub/` în `vazute` (ca sonda să nu treacă pe gol) și compară pe
  `Path.parts` relativ la rădăcină, nu pe sufixe de șir.
- R4b: `.venv`, `venv`, `.mypy_cache` și `.ruff_cache` rămân scanabile. Un secret din `cfg.py`
  și din fiecare dintre aceste foldere respinge nodul, iar `secret_in_cod` enumeră toate căile.
  Un secret doar din folderele excluse nu e semnalat; nota de predare listează
  fișierele normale modificate (inclusiv din cele patru foldere scanabile, fără dubluri) și nu pe cele din folderele tăiate.
- R4c: o ieșire declarată în afara `dir` (`../afara/rap.md`, `../_graf/analiza/x.md`), existentă și
  modificată de la `start`, apare în nota de predare (fără `ValueError` la relativizare; o ieșire
  declarată inexistentă sau cu `mtime < start` nu apare, iar o ieșire din `dir` nu apare de două
  ori); o ieșire declarată sub `_graf`-ul rulării (`_graf/analiza/x.md`, sub `m.gd`), scrisă în nod,
  rămâne în notă și după tăierea lui `_graf` din R4a.
- R4d: secret într-un fișier scanabil și modificare a unui fișier din `protejat` în aceeași iterație:
  nodul e respins la iterația aceea, fișierul protejat e restaurat la conținutul de dinainte, iar
  jurnalul conține AMBELE evenimente — `secret_in_cod` (cu `fisiere` conținând calea fișierului cu
  secret) și `fisiere_protejate_modificate` (cu calea fișierului protejat); nicio valoare a
  secretului în jurnal.
- R4e: `Rulare.retro()` pe un `evenimente.jsonl` cu linii goale (la început, între evenimente și la
  final) regenerează același `retro.md` ca pe fișierul fără linii goale (nu aruncă `JSONDecodeError`).
- R5: două obiecte `graf.Rulare` pe același `SKILL`, din foldere de rulare diferite, pornite din
  aceeași stare:
  - imediat după `salveaza()` în ambele ordini (`A` apoi `B`, `B` apoi `A`), starea citită de pe
    disc este JSON valid, adună contorii din `stat` (`3 + 1 + 1 == 5`), păstrează subcâmpurile
    neatinse (`verificari_picate == 7`) și cheile neatinse (`VECHI`), păstrează în `durate` toate
    măsurătorile noi ale ambelor rulări — fără dubluri la resalvare când valorile sunt distincte
    (`sorted(durate[AG]["critic"]) == [10, 40, 50]`), dar păstrând măsurătorile egale între rulări
    și față de baza inițială (`[40]` + `40` + `40` → `[40, 40, 40]`) —, trunchiază la ultimele 8
    când lista inițială avea deja 8 valori (`[1..8]` + `40` + `50` → `sorted == [3, 4, 5, 6, 7, 8, 40, 50]`)
    și păstrează `epuizat_pana` + `mesaj` atât pe `AG` (marcat de `B`, în timp ce `A` îi schimbă
    `stat`/`durate`), cât și pe `ALT` (marcat de `A`);
  - `stat` și `durate` se îmbină pe orice `tip` și `cheie`, inclusiv pe cele absente din starea inițială;
  - după `salveaza()`, `Rulare.sa` e starea îmbinată de pe disc (vede și schimbările celeilalte rulări);
  - apeluri `salveaza()` repetate fără schimbări noi (în ambele ordini) lasă `stare_agenti.json`
    identic cu starea citită imediat după primele salvări;
  - după `salveaza()` există `m.skill / "stare_agenti.json.lock"`, iar `salveaza()` ia efectiv
    `graf.zavor` exclusiv pe acest fișier (așteaptă 0,2 s cât zăvorul e ținut, se deblochează sub
    5 s la eliberare), păstrându-i inode-ul stabil; citirea și îmbinarea se fac sub `zavor` (o
    cheie nouă și un contor scrise pe disc cât timp zăvorul era ținut se păstrează și se adună cu
    delta lui `salveaza()`);
  - scriere atomică prin `inlocuieste`: eșecul înlocuirii fișierului comun se propagă și lasă
    conținutul anterior identic, octet cu octet;
  - rutarea `_rutare_meta` stabilită de `aplica_meta()` rămâne în memoria rulării după salvare
    și pe disc după salvarea altei rulări, împreună cu actualizarea independentă a contorului.
    Îmbinarea se face pe tip: ruta inițială pentru `critic` și rutele stabilite separat pentru
    `judecata` și `analiza` coexistă după salvare și după resalvarea fără modificări.
"""
import json
import os
import threading
from pathlib import Path

import graf
import yaml

A = {"id": "a", "tip": "mecanic", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt"}
SECRET = "api_" + 'key = "' + "abcdefgh" + '12345678"'   # compus aici, ca fișierul de test să nu arate a secret
EXCLUSE = {"__pycache__", ".pytest_cache", "node_modules", ".git"}   # singurele foldere tăiate la traversare


def cu_builder(m, scrie):
    def builder(ctx):
        m.fals.construieste(ctx)
        scrie(ctx.dir)
    m.fals.builderi["a"] = builder


def gunoaie(d):
    """Fișiere în folderele excluse (inclusiv imbricate sub `sub/`), plus un fișier normal în `sub/`."""
    for rel in (".git/objects/aa/x", "node_modules/x/m.js", "sub/__pycache__/t.pyc", ".pytest_cache/v/c"):
        f = d / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("x", encoding="utf-8")
    (d / "sub" / "curat.py").write_text("x = 1\n", encoding="utf-8")


def cale_scandir(p):
    """Calea rezolvată primită de `os.scandir` (șir, PathLike, bytes, None sau descriptor int)."""
    if p is None:
        return Path(".").resolve()
    if isinstance(p, int):
        if not graf.WINDOWS:
            import fcntl
            if hasattr(fcntl, "F_GETPATH"):
                raw = fcntl.fcntl(p, fcntl.F_GETPATH, bytes(1024)).split(b"\0", 1)[0]
                return Path(os.fsdecode(raw)).resolve()
        proc = Path(f"/proc/self/fd/{p}")
        return proc.resolve() if proc.exists() else None
    return Path(os.fsdecode(p)).resolve()


def inregistreaza_scandir(monkeypatch):
    """Căile rezolvate primite de os.scandir (prin el trec Path.rglob, os.walk și os.fwalk)."""
    vazute, orig = [], os.scandir

    def scandir(p=".", *a, **kw):
        vazute.append(cale_scandir(p))
        return orig(p, *a, **kw)

    monkeypatch.setattr(os, "scandir", scandir)
    return vazute


def coborari_interzise(q, radacina, graf_dir):
    """Folderele interzise în care coboară calea scanată, sau None dacă e în afara arborelui. Compară pe
    `Path.parts` relativ la rădăcină, nu pe sufixe de șir: căile din rglob au `/` la final."""
    if q is None:
        return None
    try:
        rel = q.relative_to(Path(radacina).resolve())
    except ValueError:
        return None
    raue = set(EXCLUSE & set(rel.parts))
    gd = Path(graf_dir).resolve()
    if q == gd or gd in q.parents:
        raue.add("_graf")
    return sorted(raue)


def verifica_fara_coborari(vazute, m):
    vizitate = {p for p in vazute if p is not None}
    assert {m.dir.resolve(), (m.dir / "sub").resolve()} <= vizitate, (
        f"sonda os.scandir nu a văzut traversarea arborelui ({m.dir} și {m.dir / 'sub'}): {vazute[:8]}")
    raue = [(p, coborari_interzise(p, m.dir, m.gd)) for p in vazute]
    gasite = [(str(p), r) for p, r in raue if r]
    assert not gasite, f"os.scandir a coborât în foldere excluse: {gasite[:8]}"


# ---------- R4a: traversarea (pe bază pică: rglob intră în toate folderele) ----------

def test_scanarea_de_secrete_nu_coboara_in_folderele_excluse(m, monkeypatch):
    m.scrie([A])
    assert m.run() == 0
    gunoaie(m.dir)
    vazute = inregistreaza_scandir(monkeypatch)
    assert m.R.scaneaza_secrete(m.stare()["noduri"]["a"]["start"]) == []   # tăierea nu strică scanarea
    verifica_fara_coborari(vazute, m)


def test_nota_de_predare_nu_coboara_in_folderele_excluse(m, monkeypatch):
    m.scrie([A])
    assert m.run() == 0
    gunoaie(m.dir)
    vazute = inregistreaza_scandir(monkeypatch)
    nota = m.R.scrie_preluare("a", "slab", "text", "epuizat").read_text(encoding="utf-8")
    randuri = nota.splitlines()
    assert randuri.count("- a.txt") == 1 and "- sub/curat.py" in randuri   # fișierele normale rămân o singură dată
    verifica_fara_coborari(vazute, m)


# ---------- R4b: comportament păstrat (controale, trec și pe bază) ----------

def test_secret_in_livrabil_si_in_venv_respinge_nodul(m):
    fisiere = {"cfg.py", ".venv/lib/x.py", "venv/lib/y.py", ".mypy_cache/z.py", ".ruff_cache/z.py"}

    def scrie(d):
        for rel in sorted(fisiere):
            f = d / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(SECRET, encoding="utf-8")
    cu_builder(m, scrie)
    m.scrie([A])
    assert m.run() == 2
    ev = m.ev("secret_in_cod", nod="a")
    assert ev and set(ev[0]["fisiere"]) == fisiere
    assert len(m.fals.brieful("builder", "a")) >= 2                       # respins la iterația aceea


def test_secret_doar_in_foldere_excluse_nu_e_semnalat(m):
    def scrie(d):
        for rel in (".git/objects/aa/t.txt", "__pycache__/x.pyc", ".pytest_cache/v.txt",
                    "node_modules/m.js", "sub/__pycache__/y.py"):
            f = d / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(SECRET, encoding="utf-8")
    cu_builder(m, scrie)
    m.scrie([A])
    assert m.run() == 0
    assert not m.ev("secret_in_cod") and len(m.fals.brieful("builder", "a")) == 1


def test_nota_de_predare_ignora_folderele_excluse(m):
    ies = "_graf/analiza/raport.md"
    m.scrie([dict(A, iesiri=[ies], verificare="true")])
    assert m.run() == 0
    gunoaie(m.dir)
    incluse = ("src/bun.py", ".venv/lib/bun.py", "venv/lib/bun.py", ".mypy_cache/y.py", ".ruff_cache/z.py")
    for rel in incluse:
        fisier = m.dir / rel
        fisier.parent.mkdir(parents=True, exist_ok=True)
        fisier.write_text("x", encoding="utf-8")
    nota = m.R.scrie_preluare("a", "slab", "text", "epuizat").read_text(encoding="utf-8")
    randuri = nota.splitlines()
    for rel in (ies, *incluse):
        assert randuri.count(f"- {rel}") == 1, rel
    for rau in (".git", "node_modules", "__pycache__", ".pytest_cache"):
        assert rau not in nota


def test_predarea_prioritizeaza_livrabilul_intr_un_director_aglomerat(m):
    iesire = "_graf/analiza/raport.md"
    m.scrie([dict(A, iesiri=[iesire], verificare="true")])
    assert m.run() == 0
    for i in range(60):
        (m.dir / f"intermediar-{i:02}.txt").write_text("x", encoding="utf-8")
    nota = m.R.scrie_preluare("a", "slab", "context", "epuizat").read_text(encoding="utf-8")
    fisiere = [r for r in nota.splitlines() if r.startswith("- ")]
    assert len(fisiere) == 50 and fisiere[0] == f"- {iesire}"


# ---------- R4c: ieșirile declarate în afara `dir` și sub `_graf` ----------

def test_iesirea_declarata_in_afara_dirului_ajunge_in_nota(m):
    afara = m.dir.parent / "afara"
    afara.mkdir(parents=True, exist_ok=True)
    (m.dir.parent / "_graf" / "analiza").mkdir(parents=True, exist_ok=True)
    vechi = afara / "vechi.md"
    vechi.write_text("dinainte de nod\n", encoding="utf-8")
    os.utime(vechi, (1_000_000, 1_000_000))

    def builder(ctx):
        (ctx.dir / "a.txt").write_text("ok\n", encoding="utf-8")
        (ctx.dir / "../afara/rap.md").write_text("raport nou\n", encoding="utf-8")
        (ctx.dir / "../_graf/analiza/x.md").write_text("sinteză\n", encoding="utf-8")

    m.fals.builderi["a"] = builder
    m.scrie([dict(A, iesiri=["a.txt", "../afara/rap.md", "../_graf/analiza/x.md",
                             "../afara/nescris.md", "../afara/vechi.md"], verificare="true")])
    assert m.run() == 0
    assert (m.dir / "../afara/rap.md").is_file() and (m.dir / "../_graf/analiza/x.md").is_file()
    try:
        nota, eroare = m.R.scrie_preluare("a", "slab", "text", "epuizat").read_text(encoding="utf-8"), None
    except Exception as e:
        nota, eroare = "", e
    assert eroare is None, f"scrie_preluare a ridicat excepție pentru o ieșire în afara dir: {eroare!r}"
    assert "afara/rap.md" in nota and "_graf/analiza/x.md" in nota
    assert "nescris.md" not in nota and "vechi.md" not in nota
    assert nota.splitlines().count("- a.txt") == 1


def test_iesirea_declarata_sub_graf_ramine_in_nota(m):
    ies = "_graf/analiza/x.md"
    m.scrie([dict(A, iesiri=[ies], verificare="true")])
    assert m.run() == 0 and (m.dir / ies).is_file()    # scrisă în nod, sub _graf-ul rulării
    nota = m.R.scrie_preluare("a", "slab", "text", "epuizat").read_text(encoding="utf-8")
    assert f"- {ies}" in nota                           # tăierea lui _graf nu are voie s-o scoată


# ---------- R4d: secret și fișier protejat în aceeași iterație ----------

def test_secret_si_fisier_protejat_in_aceeasi_iteratie(m):
    inainte = "conținut protejat de dinainte\n"
    (m.dir / "protejat.txt").write_text(inainte, encoding="utf-8")
    vazut_la_intrare = []

    def scrie(d):
        vazut_la_intrare.append((d / "protejat.txt").read_text(encoding="utf-8"))
        (d / "cfg.py").write_text(SECRET, encoding="utf-8")
        (d / "protejat.txt").write_text("stricat de builder\n", encoding="utf-8")

    cu_builder(m, scrie)
    m.scrie([dict(A, protejat=["protejat.txt"])])
    assert m.run() == 2
    assert (m.dir / "protejat.txt").read_text(encoding="utf-8") == inainte   # protejatul restaurat
    assert len(vazut_la_intrare) >= 2 and all(v == inainte for v in vazut_la_intrare)
    secrete, protejate = m.ev("secret_in_cod", nod="a"), m.ev("fisiere_protejate_modificate", nod="a")
    assert secrete, "lipsește evenimentul secret_in_cod"
    assert "cfg.py" in secrete[0]["fisiere"]
    assert protejate, "lipsește evenimentul fisiere_protejate_modificate"
    assert "protejat.txt" in protejate[0]["fisiere"]
    assert len(m.fals.brieful("builder", "a")) >= 2     # nodul e respins la iterația aceea
    jurnal = (m.gd / "log" / "evenimente.jsonl").read_text(encoding="utf-8")
    assert SECRET not in jurnal and SECRET.split('"')[1] not in jurnal   # nicio valoare a secretului în jurnal


# ---------- R4e: retro() la linii goale în jurnal ----------

def test_retro_aceleasi_rezultate_cu_linii_goale(m):
    m.scrie([A])
    assert m.run() == 0
    m.R.retro()
    retro_md = m.gd / "retro.md"
    r1 = retro_md.read_text(encoding="utf-8")
    retro_md.unlink()
    f = m.gd / "log" / "evenimente.jsonl"
    f.write_text("\n" + "\n\n".join(f.read_text(encoding="utf-8").splitlines()) + "\n\n", encoding="utf-8")
    try:
        m.R.retro()                                     # linii goale la început, între evenimente și la final
        r2, eroare = retro_md.read_text(encoding="utf-8"), None
    except Exception as e:
        r2, eroare = None, e
    assert eroare is None, f"retro() nu a digerat liniile goale: {eroare!r}"
    assert r2 == r1


# ---------- R5: stare_agenti.json comun mai multor rulări ----------

AG, ALT, VECHI = "tare", "jude", "metaa"   # AG: statistici/durate în A, marcaj de cotă în B; ALT: marcat în A


def rulare_pe(m, folder):
    """Un graf.Rulare pe alt folder de rulare, pe același SKILL: același stare_agenti.json."""
    gd = folder / "_graf"
    gd.mkdir(parents=True, exist_ok=True)
    (gd / "graf.yaml").write_text(yaml.safe_dump(
        {"rulare": {"nume": "t", "dir": str(folder), "echipa": [], "critic_final": False, "meta": "niciodata"},
         "noduri": []}, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return graf.Rulare(gd / "graf.yaml")


def citeste_stare_agenti(m):
    saf = m.skill / "stare_agenti.json"
    try:
        stare, eroare = json.loads(saf.read_text(encoding="utf-8")), None
    except Exception as e:
        stare, eroare = {}, e
    assert eroare is None, f"stare_agenti.json nu mai e JSON valid: {eroare!r}"
    return stare


def scriitori_independenti(m):
    """Două rulări pornite din aceeași stare: Ra adună statistici și durate pentru AG și îl marchează pe
    ALT; Rb adună statistici și durate pentru același AG și îl marchează pe AG."""
    cfg = yaml.safe_load((m.skill / "agenti.yaml").read_text(encoding="utf-8"))["agenti"]
    assert not (cfg[AG].get("cota") and cfg[ALT].get("cota") and cfg[AG]["cota"] == cfg[ALT]["cota"])
    initial = {AG: {"stat": {"cod": {"aprobate": 3, "verificari_picate": 7}}, "durate": {"critic": [10]}},
               VECHI: {"epuizat_pana": "2031-05-05T05:05:05", "mesaj": "cotă veche, neatinsă"}}
    (m.skill / "stare_agenti.json").write_text(json.dumps(initial), encoding="utf-8")
    Ra, Rb = rulare_pe(m, m.dir.parent / "rulare_a"), rulare_pe(m, m.dir.parent / "rulare_b")
    assert Ra.sa == Rb.sa == initial           # ambele citesc aceeași stare inițială
    Ra.stat(AG, "cod", "aprobate")
    Ra.tine_minte_durata(AG, "critic", 40)
    Ra.marcheaza_epuizat(ALT, "usage limit reached")
    Rb.stat(AG, "cod", "aprobate")
    Rb.tine_minte_durata(AG, "critic", 50)
    Rb.marcheaza_epuizat(AG, "usage limit reached")
    asteptat = {"pana_ag": Rb.sa[AG]["epuizat_pana"], "pana_alt": Ra.sa[ALT]["epuizat_pana"]}
    return Ra, Rb, initial, asteptat


def verifica_starea_comuna(m, primul, al_doilea, initial, asteptat):
    """Salvează în ordinea cerută de test, citește IMEDIAT starea de pe disc și o verifică integral, apoi
    verifică faptul că salvări repetate fără schimbări noi (în ambele ordini) lasă fișierul neschimbat."""
    primul.salveaza()
    al_doilea.salveaza()
    stare = citeste_stare_agenti(m)
    cod = stare.get(AG, {}).get("stat", {}).get("cod", {})
    assert cod.get("aprobate") == 5, (
        f"contorul stat[{AG}][cod][aprobate]: {cod.get('aprobate')} ≠ 5 (inițial 3, +1 din fiecare rulare)")
    assert cod.get("verificari_picate") == 7, f"subcâmp neatins schimbat: {cod}"
    durate = stare.get(AG, {}).get("durate", {}).get("critic", [])
    assert sorted(durate) == [10, 40, 50], f"durate[{AG}][critic] incorecte (lipsă sau dubluri): {durate}"
    assert stare.get(AG, {}).get("epuizat_pana") == asteptat["pana_ag"] and (
        stare[AG].get("mesaj") == "usage limit reached"), (
        f"{AG} nu a păstrat marcajul de cotă lângă stat/durate: {stare.get(AG)}")
    assert stare.get(ALT, {}).get("epuizat_pana") == asteptat["pana_alt"] and (
        stare[ALT].get("mesaj") == "usage limit reached"), (
        f"{ALT}, marcat de cealaltă rulare, lipsește sau e incomplet: {stare.get(ALT)}")
    assert stare.get(VECHI) == initial[VECHI], f"cheie neatinsă schimbată: {stare.get(VECHI)}"
    assert (m.skill / "stare_agenti.json.lock").exists(), "zăvorul stare_agenti.json.lock lipsește"

    for r in (primul, al_doilea, al_doilea, primul):
        r.salveaza()
        dupa = citeste_stare_agenti(m)
        assert dupa == stare, f"salveaza() repetat fără schimbări a alterat starea: {dupa} ≠ {stare}"
        assert r.sa == stare, "Rulare.sa după salveaza() nu e starea îmbinată de pe disc"


def test_starea_comuna_suporta_salvarea_intai_a(m):
    Ra, Rb, initial, asteptat = scriitori_independenti(m)
    verifica_starea_comuna(m, Ra, Rb, initial, asteptat)


def test_starea_comuna_suporta_salvarea_intai_b(m):
    Ra, Rb, initial, asteptat = scriitori_independenti(m)
    verifica_starea_comuna(m, Rb, Ra, initial, asteptat)


def test_starea_comuna_imbina_stat_si_durate_pe_orice_tip_si_cheie(m):
    initial = {AG: {
        "stat": {"cod": {"aprobate": 3, "esuate": 2}, "critic": {"respins_de_critic": 1}},
        "durate": {"critic": [10], "analiza": [10]},
    }}
    (m.skill / "stare_agenti.json").write_text(json.dumps(initial), encoding="utf-8")
    ra = rulare_pe(m, m.dir.parent / "rulare_a")
    rb = rulare_pe(m, m.dir.parent / "rulare_b")
    for r in (ra, rb):
        r.stat(AG, "cod", "aprobate")
        r.stat(AG, "cod", "esuate")
        r.stat(AG, "critic", "respins_de_critic")
        r.stat(AG, "mecanic", "predari")
        for tip in ("critic", "analiza", "planner"):
            r.tine_minte_durata(AG, tip, 40)

    ra.salveaza()
    rb.salveaza()
    stare = citeste_stare_agenti(m)
    assert stare.get(AG, {}).get("stat") == {
        "cod": {"aprobate": 5, "esuate": 4}, "critic": {"respins_de_critic": 3}, "mecanic": {"predari": 2},
    }
    assert stare.get(AG, {}).get("durate") == {"critic": [10, 40, 40], "analiza": [10, 40, 40], "planner": [40, 40]}

    for r in (ra, rb):
        r.salveaza()
        assert citeste_stare_agenti(m) == stare
        assert r.sa == stare, "Rulare.sa după salveaza() nu e starea îmbinată de pe disc"


def test_starea_agentilor_ramane_intacta_daca_inlocuirea_esueaza(m, monkeypatch):
    saf = m.skill / "stare_agenti.json"
    initial = {AG: {"stat": {"cod": {"aprobate": 3}}}}
    saf.write_text(json.dumps(initial) + "\n", encoding="utf-8")
    inainte = saf.read_bytes()
    ra = rulare_pe(m, m.dir.parent / "rulare_a")
    ra.stat(AG, "cod", "aprobate")
    inlocuieste = graf.inlocuieste
    eroare = RuntimeError("înlocuirea stării agenților a eșuat")

    def esueaza_la_starea_agentilor(tmp, destinatie):
        if destinatie == saf:
            raise eroare
        return inlocuieste(tmp, destinatie)

    monkeypatch.setattr(graf, "inlocuieste", esueaza_la_starea_agentilor)
    prinsa = None
    try:
        ra.salveaza()
    except RuntimeError as exc:
        prinsa = exc
    assert saf.read_bytes() == inainte
    assert prinsa is eroare


def test_starea_comuna_pastreaza_rutarea_meta_si_statistica(m):
    initial = {AG: {"stat": {"cod": {"aprobate": 3}}}}
    (m.skill / "stare_agenti.json").write_text(json.dumps(initial), encoding="utf-8")
    ra = graf.Rulare(m.scrie([A]))
    rb = rulare_pe(m, m.dir.parent / "rulare_b")
    assert ra.sa == rb.sa == initial

    rutare = {"judecata": [ALT, AG]}
    ra.aplica_meta([{"actiune": "rutare", "tip": "judecata", "ordine": [ALT, AG]}], "a")
    rb.stat(AG, "cod", "aprobate")
    ra.salveaza()
    assert ra.sa.get("_rutare_meta") == rutare
    assert citeste_stare_agenti(m).get("_rutare_meta") == rutare

    rb.salveaza()
    stare = citeste_stare_agenti(m)
    assert stare.get("_rutare_meta") == rutare
    assert stare.get(AG, {}).get("stat", {}).get("cod", {}).get("aprobate") == 4


def test_starea_comuna_imbina_rutarea_meta_pe_tip(m):
    initial = {"_rutare_meta": {"critic": ["mediu"]}, AG: {"stat": {"cod": {"aprobate": 3}}}}
    (m.skill / "stare_agenti.json").write_text(json.dumps(initial), encoding="utf-8")
    ra = rulare_pe(m, m.dir.parent / "rulare_a")
    rb = rulare_pe(m, m.dir.parent / "rulare_b")
    assert ra.sa == rb.sa == initial

    ra.aplica_meta([{"actiune": "rutare", "tip": "judecata", "ordine": [ALT, AG]}], "a")
    rb.aplica_meta([{"actiune": "rutare", "tip": "analiza", "ordine": [ALT]}], "b")
    for rulare in (ra, rb):
        rulare.stat(AG, "cod", "aprobate")
        rulare.salveaza()

    stare = citeste_stare_agenti(m)
    assert stare.get("_rutare_meta") == {"critic": ["mediu"], "judecata": [ALT, AG], "analiza": [ALT]}
    assert stare.get(AG, {}).get("stat", {}).get("cod", {}).get("aprobate") == 5
    for rulare in (ra, rb):
        rulare.salveaza()
        assert citeste_stare_agenti(m) == stare


def test_starea_comuna_pastreaza_ultimele_opt_durate(m):
    initial = {AG: {"durate": {"critic": [1, 2, 3, 4, 5, 6, 7, 8]}}}
    (m.skill / "stare_agenti.json").write_text(json.dumps(initial), encoding="utf-8")
    Ra, Rb = rulare_pe(m, m.dir.parent / "rulare_a"), rulare_pe(m, m.dir.parent / "rulare_b")
    Ra.tine_minte_durata(AG, "critic", 40)
    Rb.tine_minte_durata(AG, "critic", 50)
    Ra.salveaza()
    Rb.salveaza()
    stare = citeste_stare_agenti(m)
    durate = stare.get(AG, {}).get("durate", {}).get("critic", [])
    assert len(durate) == 8 and sorted(durate) == [3, 4, 5, 6, 7, 8, 40, 50], (
        f"durate[{AG}][critic] nu a păstrat exact ultimele 8 valori la îmbinare: {durate}")
    Ra.salveaza()
    Rb.salveaza()
    assert citeste_stare_agenti(m) == stare


def test_starea_comuna_pastreaza_duratele_egale(m):
    initial = {AG: {"durate": {"critic": [40]}}}
    (m.skill / "stare_agenti.json").write_text(json.dumps(initial), encoding="utf-8")
    Ra, Rb = rulare_pe(m, m.dir.parent / "rulare_a"), rulare_pe(m, m.dir.parent / "rulare_b")
    Ra.tine_minte_durata(AG, "critic", 40)
    Rb.tine_minte_durata(AG, "critic", 40)
    Ra.salveaza()
    Rb.salveaza()
    stare = citeste_stare_agenti(m)
    durate = stare.get(AG, {}).get("durate", {}).get("critic", [])
    assert durate == [40, 40, 40], (
        f"durate[{AG}][critic] a pierdut măsurători cu valori egale la îmbinare: {durate}")
    Ra.salveaza()
    Rb.salveaza()
    assert citeste_stare_agenti(m) == stare


def test_zavorul_starii_agentilor_blocheaza_concurenta(m):
    Ra = rulare_pe(m, m.dir.parent / "rulare_a")
    Ra.stat(AG, "cod", "aprobate")
    zavor_path, saf = m.skill / "stare_agenti.json.lock", m.skill / "stare_agenti.json"
    terminat, erori = threading.Event(), []

    def salveaza_in_fir():
        try:
            Ra.salveaza()
        except BaseException as e:
            erori.append(e)
        finally:
            terminat.set()

    strain = {"epuizat_pana": "2030-01-01T00:00:00", "mesaj": "scris sub zăvor"}
    with open(zavor_path, "a+", encoding="utf-8") as lf, graf.zavor(lf):
        ino_inainte = os.fstat(lf.fileno()).st_ino
        fir = threading.Thread(target=salveaza_in_fir, daemon=True)
        fir.start()
        tinut = not terminat.wait(0.2)
        disc = json.loads(saf.read_text(encoding="utf-8")) if saf.exists() else {}
        disc[VECHI] = strain
        disc.setdefault(AG, {}).setdefault("stat", {}).setdefault("cod", {})["aprobate"] = 2
        saf.write_text(json.dumps(disc), encoding="utf-8")
    deblocat = terminat.wait(5)
    fir.join(timeout=1)
    assert not erori, f"salveaza() sub contestație de zăvor a ridicat: {erori!r}"
    assert tinut, "salveaza() nu a așteptat eliberarea zăvorului pe stare_agenti.json.lock"
    assert deblocat, "salveaza() nu s-a deblocat după eliberarea zăvorului pe stare_agenti.json.lock"
    assert zavor_path.exists() and zavor_path.stat().st_ino == ino_inainte, (
        "inode-ul lui stare_agenti.json.lock nu a rămas stabil")
    stare = citeste_stare_agenti(m)
    assert stare.get(VECHI) == strain and stare.get(AG, {}).get("stat", {}).get("cod", {}).get("aprobate") == 3, (
        f"salveaza() nu a citit și îmbinat starea sub zăvor: {stare}")
