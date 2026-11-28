"""Revizia zonei „poarta” din graf.py (briefuri, dialog între agenți, izolare, judecată): un test `test_bug_*` pe
fiecare defect găsit și testele de acoperire ale dialogului `INTREABA` (`Rulare.intreaba`).

Contract (pragurile și punctele „peste contract” pe care le fixează testele de aici):
- secretul scris de un nod izolat în copia lui e găsit de scaner exact ca în folderul rulării (`secret_in_cod`
  cu fișierul relativ la copie), iar lucrarea e respinsă o dată;
- un nod a cărui verificare folosește folderul rulării în forma `~/…` rămâne în folderul rulării
  (`izolare_sarita`), ca pentru forma absolută;
- `INTREABA` fără fișierul de întrebare nu dărâmă nodul: nodul continuă (aici: e aprobat), fără evenimentul `eroare`;
- un răspuns nescris (agentul a creat doar fișierul gata) ajunge la builder ca „Nu există răspuns”, nu ca o cale;
- un `id` numeric într-un fragment de graf e refuzat (`ValueError`) sau devine șir, nu intră în graf ca număr;
- `context_graf` nu cade când alt fir adaugă un nod sub `self.lock` (citește nodurile sub zăvor); firul care
  scrie e așteptat cel mult 0,2 s reali;
- `protejat` scris ca șir e un singur glob, ca o listă cu un element: în ambele forme (`t/x.py`, `x.py`) rularea
  iese cu 0, propria ieșire rescrisă rămâne, iar fișierul numit, stricat la iterația 1, e restaurat și raportat exact;
- `id: 7` în graf.yaml e refuzat la pornire cu `ValueError` sau rularea se încheie cu 0; orice altă excepție pică
  testul printr-o aserție;
- verificarea oprită la timeout (aici 0,4 s, cu `ASTEPTARE_DUPA_OPRIRE` = 0,4 s) se întoarce cu `False` și mesajul
  „a depășit” în sub 2 s reale, deși un nepot din altă sesiune (`sleep 4`) ține pipe-ul deschis (doar POSIX);
- un alias al folderului rulării, ca în `norm` (`/private/…` ↔ `/…`), e căutat ca forma rezolvată: nodul rămâne în
  folderul rulării; nodul fără calea rulării e izolat în continuare;
- `text_brief` cu un brief de un rând de 280 de caractere fără `/`, sub semantica `Path.is_file` din Python 3.10–3.13
  (orice `OSError` în afară de ENOENT, ENOTDIR, EBADF, ELOOP e ridicat), întoarce brieful neschimbat; un brief care e
  calea unui fișier existent întoarce conținutul lui;
- în diagrama Mermaid niciun identificator de nod (declarație sau capăt de muchie) nu e `end`, eticheta păstrează
  `end`, fiecare nod e declarat o dată, iar muchia leagă două identificatoare declarate.
"""
import errno
import os
import re
import shlex
import signal
import stat
import sys
import threading
import time
from pathlib import Path

import pytest

import graf

SECRET = "api_" + 'key = "' + "abcdefgh" + '12345678"'   # compus aici, ca fișierul de test să nu arate a secret


def nd(i, **kw):
    return {"id": i, "tip": "mecanic", "brief": f"Scrie {i}.txt.", "iesiri": [f"{i}.txt"], "critic": 0,
            "verificare": f"test -f {i}.txt", **kw}


def prompturi_text(m):
    """Textele trimise agenților (prompturi și mesaje de continuare), în ordine."""
    return [a[3] for a in m.fals.apeluri if a[:2] in (("agent", "prompt"), ("pane", "run"), ("pane", "send-text"))
            and len(a) > 3]


def intreaba_o_data(m, intrebare, nod="a"):
    """Builderul nodului întreabă o dată (scrie `intrebare` în fișierul de întrebare, dacă nu e None), apoi lucrează."""
    pasi = []

    def b(ctx):
        pasi.append(ctx.nr)
        if len(pasi) == 1:
            if intrebare is not None:
                (ctx.gd / "intrebari" / f"{nod}.md").write_text(intrebare, encoding="utf-8")
            return "INTREABA"
        m.fals.construieste(ctx)
    m.fals.builderi[nod] = b
    return pasi


def dialog(m):
    f = m.gd / "log" / "dialog.md"
    return f.read_text(encoding="utf-8") if f.exists() else ""


# ---------- defecte ----------
def test_bug_secret_in_copia_nodului_izolat_e_gasit(m):
    """Un nod izolat lucrează în `_graf/wt/<nod>/`; scanerul de secrete se uită în copie (graf/SKILL.md). Copia e
    sub `_graf`, iar filtrul „în afara _graf” o sărea toată: secretul din ieșire ajungea în folderul rulării."""
    m.scrie([nd("a"), nd("b")], izolare="auto")
    dirs = []

    def a(ctx):
        dirs.append(ctx.dir)
        (ctx.dir / "a.txt").write_text(SECRET if len(dirs) == 1 else "curat\n", encoding="utf-8")
    m.fals.builderi["a"] = a
    assert m.run() == 0
    assert m.gd / "wt" in dirs[0].parents                     # controlul: nodul chiar a lucrat în copie
    assert [e["fisiere"] for e in m.ev("secret_in_cod", nod="a")] == [["a.txt"]]
    assert (m.dir / "a.txt").read_text(encoding="utf-8") == "curat\n"


def test_secret_in_folderul_rularii_e_gasit_si_fara_izolare(m):
    """Controlul testului de mai sus: același nod, în folderul rulării, e prins."""
    m.scrie([nd("a"), nd("b")])
    n = []

    def a(ctx):
        n.append(1)
        (ctx.dir / "a.txt").write_text(SECRET if len(n) == 1 else "curat\n", encoding="utf-8")
    m.fals.builderi["a"] = a
    assert m.run() == 0
    assert [e["fisiere"] for e in m.ev("secret_in_cod", nod="a")] == [["a.txt"]]


def test_bug_verificarea_cu_folderul_rularii_scris_cu_tilda_nu_se_izoleaza(m, monkeypatch):
    """`fara_izolare` promite: nodul a cărui verificare folosește calea absolută a folderului rulării nu se izolează.
    Forma `~/…` e aceeași cale (shell-ul o expandează), și e forma obișnuită a planurilor (`~/Downloads/<sarcina>`)."""
    monkeypatch.setenv("HOME", str(m.dir.parent))
    m.scrie([nd("a", verificare=f"test -f ~/{m.dir.name}/a.txt"), nd("b")], izolare="auto")
    assert m.run() == 0
    assert m.ev("izolare_sarita", nod="a") and not m.ev("copie_creata", nod="a")
    assert m.ev("copie_creata", nod="b")                     # controlul: vecinul fără calea rulării e izolat


def test_bug_intreaba_fara_fisierul_de_intrebare_nu_darama_nodul(m):
    """Agentul scrie INTREABA în fișierul gata, dar întrebarea nu ajunge în `_graf/intrebari/<nod>.md` (cale
    greșită): nodul nu trebuie să cadă cu FileNotFoundError, ci să continue ca la o întrebare fără răspuns."""
    m.scrie([nd("a")])
    pasi = intreaba_o_data(m, None)
    assert m.run() == 0
    assert not m.ev("eroare", nod="a") and len(pasi) == 2
    assert m.stare()["noduri"]["a"]["status"] == "aprobat"


def test_bug_raspuns_nescris_e_spus_builderului_ca_lipsa(m):
    """Agentul întrebat creează fișierul gata fără să scrie răspunsul: builderul află că nu există răspuns, nu
    primește calea unui fișier care nu există."""
    m.scrie([nd("a")])
    intreaba_o_data(m, "CATRE: critic\nCe format?")

    def fara_raspuns(ctx):  # agentul întrebat doar semnează; la orice altă sarcină lucrează normal
        if ctx.fel == "raspuns":
            ctx.gata.write_text("GATA\n", encoding="utf-8")
            m.fals.tacuti.add(ctx.agent)
        else:
            m.fals.tacuti.discard(ctx.agent)
    m.fals.dupa_prompt = fara_raspuns
    assert m.run() == 0
    assert not (m.gd / "raspunsuri" / "a.q1.md").exists()
    assert "(fără răspuns)" in dialog(m)
    cont = [t for t in prompturi_text(m) if "Continuă sarcina" in t or "continuă sarcina" in t]
    assert cont and "Nu există răspuns" in cont[0] and "a.q1.md" not in cont[0]


def test_bug_id_numeric_in_fragment_nu_intra_ca_numar(m):
    """Un `id` numeric (`id: 7`) dintr-un fragment de planner intra în graf ca număr: jurnalul îl scrie ca număr, iar
    retro-ul (`e["nod"].split`) și starea de pe disc (cheile JSON sunt șiruri) cad la sfârșitul rulării."""
    m.scrie([nd("p")])
    r = graf.Rulare(m.gfile, descopera=False)
    f = m.gd / "graf_nou" / "p.yaml"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("- {id: 7, tip: mecanic, brief: Scrie x.txt., iesiri: [x.txt]}\n", encoding="utf-8")
    try:
        noi = r.fragment(f, "p")
    except ValueError:
        return                                               # refuzat, cu mesaj pentru planner: corect
    assert [n["id"] for n in noi] == ["7"]


def test_fragment_cu_id_sir_trece(m):
    """Controlul: același fragment, cu `id` șir, e aplicabil."""
    m.scrie([nd("p")])
    r = graf.Rulare(m.gfile, descopera=False)
    f = m.gd / "graf_nou" / "p.yaml"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("- {id: x7, tip: mecanic, brief: Scrie x.txt., iesiri: [x.txt]}\n", encoding="utf-8")
    assert [(n["id"], n["depinde_de"]) for n in r.fragment(f, "p")] == [("x7", ["p"])]


class NoduriCuFir(dict):
    """Nodurile grafului; la prima parcurgere (prin `items`, `keys`, `values`, `iter`, `dict(...)` sau `copy`), alt fir
    adaugă un nod sub `r.lock`, ca `adauga_graf_nou` (plannerul) în timp ce alt nod își scrie brieful."""
    r = None
    pornit = False

    def _parcurge(self, it):
        for x in it:
            yield x
            if not NoduriCuFir.pornit:
                NoduriCuFir.pornit = True
                t = threading.Thread(target=self.adauga, daemon=True)
                t.start()
                t.join(0.2)

    def items(self):
        return self._parcurge(dict.items(self))

    def keys(self):                                          # și `dict(d)`: cu `__iter__` suprascris, trece pe aici
        return self._parcurge(dict.keys(self))

    def values(self):
        return self._parcurge(dict.values(self))

    def __iter__(self):
        return self._parcurge(dict.__iter__(self))

    def copy(self):
        return dict(self)

    def adauga(self):
        with self.r.lock:
            self[f"nou{len(self)}"] = {"id": "nou", "tip": "mecanic", "brief": "x"}


def test_bug_context_graf_nu_cade_cand_alt_fir_adauga_noduri(m):
    m.scrie([nd("a"), nd("b"), nd("c", depinde_de=["a"])])
    r = graf.Rulare(m.gfile, descopera=False)
    NoduriCuFir.r, NoduriCuFir.pornit = r, False
    r.noduri = NoduriCuFir(r.noduri)
    try:
        text, eroare = r.context_graf("a"), None
    except RuntimeError as e:                                # pe cod: dicționar schimbat în timpul parcurgerii
        text, eroare = "", e
    assert eroare is None
    assert NoduriCuFir.pornit and "| a ← |" in text and "| c |" in text
    assert "nodurile care depind de el: c" in text


def noduri_cu_protejat(m, forma):
    """Patru noduri în lanț, cu `protejat` în `forma` (șir sau listă). `a` și `b` își rescriu ieșirea existentă dinainte
    și nu ating ce e protejat; `c` și `d` strică la iterația 1 fișierul numit în `protejat`."""
    for rel, text in (("a.txt", "vechi a\n"), ("b.txt", "vechi b\n"), ("t/x.py", "x\n"), ("y.py", "y\n"),
                      ("t/z.py", "z\n"), ("w.py", "w\n")):
        (m.dir / rel).parent.mkdir(parents=True, exist_ok=True)
        (m.dir / rel).write_text(text, encoding="utf-8")
    m.scrie([nd("a", protejat=forma("t/x.py")), nd("b", protejat=forma("y.py"), depinde_de=["a"]),
             nd("c", protejat=forma("t/z.py"), depinde_de=["b"]), nd("d", protejat=forma("w.py"), depinde_de=["c"])])

    def rescrie(i):
        def b(ctx):
            (ctx.dir / f"{i}.txt").write_text(f"nou {i}\n", encoding="utf-8")
        return b

    def strica(i, rel):
        def b(ctx):
            (ctx.dir / f"{i}.txt").write_text(f"{i}\n", encoding="utf-8")
            if ctx.nr == 1:
                (ctx.dir / rel).write_text("stricat\n", encoding="utf-8")
        return b
    m.fals.builderi.update(a=rescrie("a"), b=rescrie("b"), c=strica("c", "t/z.py"), d=strica("d", "w.py"))


def verifica_ocrotirea(m):
    try:
        cod, eroare = m.run(), None
    except Exception as e:                                   # pe cod: globul `/**/*` ridică NotImplementedError
        cod, eroare = None, e
    assert eroare is None and cod == 0, f"rularea cade: {eroare!r} (cod {cod})"
    assert not m.ev("eroare")
    for i in "ab":                                           # rescrierea propriei ieșiri existente rămâne
        assert (m.dir / f"{i}.txt").read_text(encoding="utf-8") == f"nou {i}\n"
        assert not m.ev("fisiere_protejate_modificate", nod=i)
    for i, rel, orig in (("c", "t/z.py", "z\n"), ("d", "w.py", "w\n")):   # ocrotirea fișierului numit rămâne
        assert [e["fisiere"] for e in m.ev("fisiere_protejate_modificate", nod=i)] == [[rel]]
        assert (m.dir / rel).read_text(encoding="utf-8") == orig
    assert all(m.stare()["noduri"][i]["status"] == "aprobat" for i in "abcd")


def test_bug_protejat_scris_ca_sir_ocroteste_doar_fisierul_numit(m):
    """`protejat: t/x.py` (șir, nu listă) era parcurs literă cu literă: `/` devenea globul absolut `/**/*`
    (NotImplementedError, nodul cădea), iar `.` ocrotea tot folderul (builderul era restaurat și acuzat la fiecare
    iterație pentru propria ieșire). `probleme_paralelism` și `siguranta_perechi` citesc deja șirul ca un glob."""
    noduri_cu_protejat(m, lambda rel: rel)
    verifica_ocrotirea(m)


def test_protejat_ca_lista_ocroteste_doar_fisierul_numit(m):
    """Controlul: aceleași noduri, cu `protejat` listă."""
    noduri_cu_protejat(m, lambda rel: [rel])
    verifica_ocrotirea(m)


def test_bug_id_numeric_in_graf_yaml_nu_darama_rularea(m):
    """`id: 7` în graf.yaml trecea de `noduri_din_lista` și rularea se încheia cu AttributeError (`e["nod"].split`)
    după ce toată munca se făcuse. Corect: refuzat la pornire (ValueError) sau rularea se încheie cu 0."""
    m.scrie([nd(7)])
    try:
        cod, eroare = m.run(), None
    except ValueError:
        return                                               # refuzat la pornire: corect
    except Exception as e:                                   # pe cod: AttributeError din retro
        cod, eroare = None, e
    assert eroare is None and cod == 0, f"rularea cu `id: 7` cade: {eroare!r} (cod {cod})"


# ---------- acoperire: dialogul INTREABA / CATRE (Rulare.intreaba) ----------
def test_intrebarea_catre_un_rol_primeste_raspuns_de_la_alt_agent(m):
    m.scrie([nd("a")])
    intreaba_o_data(m, "CATRE: cod\nCe nume are funcția?")
    assert m.run() == 0
    rasp = m.gd / "raspunsuri" / "a.q1.md"
    assert rasp.read_text(encoding="utf-8") == "Răspuns de test.\n"
    d = m.ev("dialog", nod="a")
    assert len(d) == 1 and d[0]["de_la"] == "slab" and d[0]["catre"] != "slab"
    assert "Ce nume are funcția?" in dialog(m) and "Răspuns de test." in dialog(m)
    cont = [t for t in prompturi_text(m) if "Continuă sarcina" in t]
    assert cont and graf.cale(rasp) in cont[0]
    assert "Ce nume are funcția?" in m.brief("a.q1.md")       # brieful răspunsului poartă întrebarea


def test_intrebarea_fara_catre_merge_la_critic(m):
    m.scrie([nd("a")])
    intreaba_o_data(m, "Ce format are ieșirea?")
    assert m.run() == 0
    assert [p[0] for p in m.fals.prompturi if p[1] == "raspuns"] == [m.ev("dialog", nod="a")[0]["catre"]]
    assert "lanțul critic" in m.ev("start", nod="a~q1")[0]["rutare"]


def test_intrebarea_catre_un_agent_anume_ajunge_la_el(m):
    m.scrie([nd("a")])
    intreaba_o_data(m, "CATRE: Tare\nE bine așa?")             # numele agentului, fără majuscule semnificative
    assert m.run() == 0
    assert m.ev("dialog", nod="a")[0]["catre"] == "tare"
    assert [p[0] for p in m.fals.prompturi if p[1] == "raspuns"] == ["tare"]


def test_intrebarea_catre_agentul_care_intreaba_ramane_fara_raspuns(m):
    """Agentul țintă e chiar builderul (exclus): nimeni nu răspunde, builderul decide singur."""
    m.scrie([nd("a")])
    intreaba_o_data(m, "CATRE: slab\nÎntreb pe mine?")
    assert m.run() == 0
    assert m.ev("niciun_agent_disponibil", nod="a~q1") and not m.ev("dialog")
    assert not (m.gd / "raspunsuri" / "a.q1.md").exists() and dialog(m) == ""
    cont = [t for t in prompturi_text(m) if "continuă sarcina" in t]
    assert cont and cont[0].startswith("Nu există răspuns")


def test_intrebarea_catre_un_agent_epuizat_trece_la_preluare_si_ramane_fara_raspuns(m):
    """Agentul țintă e fără cotă: sarcina de răspuns se predă; cu `doar` pe el, nu mai e nimeni, deci fără răspuns."""
    m.scrie([nd("a")])
    m.fals.epuizati.add("tare")
    intreaba_o_data(m, "CATRE: tare\nAi cotă?")
    assert m.run() == 0
    assert m.ev("predare", nod="a~q1", de_la="tare")
    assert not m.ev("dialog") and not (m.gd / "raspunsuri" / "a.q1.md").exists()


def test_raspunsul_vechi_nu_ramane_pentru_intrebarea_noua(m, tmp_path):
    """Fișierul de răspuns rămas de la o pornire anterioară se șterge înainte de întrebare: răspunsul citit e cel nou."""
    m.scrie([nd("a")])
    (m.gd / "raspunsuri").mkdir(parents=True, exist_ok=True)
    (m.gd / "raspunsuri" / "a.q1.md").write_text("răspuns vechi\n", encoding="utf-8")
    intreaba_o_data(m, "CATRE: critic\nDin nou?")
    assert m.run() == 0
    assert "răspuns vechi" not in dialog(m) and "Răspuns de test." in dialog(m)


@pytest.mark.parametrize("catre", ["planner", "continut"])
def test_intrebarea_catre_alte_roluri_foloseste_lantul_lor(m, catre):
    m.scrie([nd("a")])
    intreaba_o_data(m, f"CATRE: {catre}\nCum împart?")
    assert m.run() == 0
    assert f"lanțul {catre}" in m.ev("start", nod="a~q1")[0]["rutare"]
    assert re.search(r"\*\*Răspuns:\*\*\nRăspuns de test\.", dialog(m))
    assert Path(m.gd / "briefs" / "a.q1.md").exists()


# ---------- defecte, iterația 8 a Meta ----------
@pytest.mark.skipif(sys.platform == "win32", reason="ramura POSIX a lui `verifica` (killpg)")
def test_bug_verificarea_oprita_nu_asteapta_un_nepot_iesit_din_grup(m, tmp_path, monkeypatch):
    """La depășirea timpului, `killpg` nu ajunge la un nepot pornit în altă sesiune, care ține pipe-ul deschis;
    `communicate()` fără limită aștepta după el cât trăia, iar rularea nu se mai termina."""
    m.scrie([nd("a")])
    r = graf.Rulare(m.gfile, descopera=False)
    monkeypatch.setattr(graf, "ASTEPTARE_DUPA_OPRIRE", 0.4)
    fpid = tmp_path / "nepot.pid"
    py = ("import subprocess, sys; p = subprocess.Popen(['sleep', '4'], start_new_session=True); "
          "open(sys.argv[1], 'w').write(str(p.pid))")
    cmd = f"{shlex.quote(sys.executable)} -c {shlex.quote(py)} {shlex.quote(str(fpid))}; sleep 5"
    t0 = time.monotonic()
    try:
        try:
            ok, mesaj = r.verifica({"id": "a", "verificare": cmd}, cwd=tmp_path, timeout=0.4)
        except Exception as e:                               # orice excepție pică testul printr-o aserție
            raise AssertionError(f"verifica cade: {e!r}")
        durata = time.monotonic() - t0
        assert ok is False and "a depășit" in mesaj
        assert durata < 2, f"verifica s-a întors după {durata:.1f} s"
    finally:
        if fpid.exists() and fpid.read_text().strip():
            try:
                os.kill(int(fpid.read_text()), signal.SIGKILL)
            except (ProcessLookupError, ValueError):
                pass


def alias_dir(d):
    """Aliasul folderului, ca în `norm`: fără `/private` dacă începe cu el, altfel cu `/private` în față."""
    d = graf.cale(d)
    return d[len("/private"):] if d.startswith("/private/") else f"/private{d}"


def test_bug_verificarea_cu_aliasul_folderului_rularii_nu_se_izoleaza(m):
    """`self.dir` e rezolvat; `norm` ia `/tmp/x` și `/private/tmp/x` drept același folder, dar `fara_izolare` căuta
    doar forma rezolvată: nodul a cărui verificare scrie aliasul era izolat și verificarea se uita în folderul real."""
    m.scrie([nd("a"), nd("b")], izolare="auto")
    r = graf.Rulare(m.gfile, descopera=False)
    r.noduri["a"]["verificare"] = f"test -f {alias_dir(r.dir)}/a.txt"
    assert r.fara_izolare("a") is not None


def test_nodul_fara_calea_rularii_e_izolat(m):
    """Controlul: nodul fără calea rulării (în nicio formă) nu are motiv să rămână în folderul rulării."""
    m.scrie([nd("a"), nd("b")], izolare="auto")
    r = graf.Rulare(m.gfile, descopera=False)
    assert r.fara_izolare("b") is None


def is_file_313(self):
    """`Path.is_file` din Python 3.10–3.13: doar aceste erori întorc False, restul (ENAMETOOLONG) se ridică."""
    try:
        return stat.S_ISREG(os.stat(self).st_mode)
    except OSError as e:
        if e.errno in (errno.ENOENT, errno.ENOTDIR, errno.EBADF, errno.ELOOP):
            return False
        raise
    except ValueError:
        return False


def test_bug_brief_lung_de_un_rand_nu_darama_nodul_pe_python_vechi(m, monkeypatch):
    """Un brief de un rând, sub 300 de caractere, cu o bucată fără `/` mai lungă de 255 de octeți: pe Python 3.10–3.13
    `Path.is_file` ridică OSError (ENAMETOOLONG), iar `scrie_brief`, `critici` și `intreaba` cădeau."""
    m.scrie([nd("a")])
    r = graf.Rulare(m.gfile, descopera=False)
    monkeypatch.setattr(graf.Path, "is_file", is_file_313)
    brief = "Scrie " + "x" * 274
    try:
        text = r.text_brief({"brief": brief})
    except OSError as e:
        raise AssertionError(f"text_brief cade: {e!r}")
    assert text == brief


def test_brief_cale_de_fisier_e_citit_pe_python_vechi(m, monkeypatch):
    """Controlul: brieful care e calea unui fișier existent întoarce tot conținutul fișierului."""
    m.scrie([nd("a")])
    r = graf.Rulare(m.gfile, descopera=False)
    monkeypatch.setattr(graf.Path, "is_file", is_file_313)
    f = m.dir / "brief_a.md"
    f.write_text("Sarcina A, pe larg.\nRândul doi.\n", encoding="utf-8")
    assert r.text_brief({"brief": str(f)}) == "Sarcina A, pe larg.\nRândul doi.\n"


def test_bug_nodul_end_nu_strica_diagrama_mermaid(m):
    """`end` e cuvânt rezervat în `flowchart`: un nod cu acest id, folosit ca identificator, face Mermaid să refuze
    toată diagrama din graf_propus.md."""
    m.scrie([nd("a"), nd("end", depinde_de=["a"])])
    r = graf.Rulare(m.gfile, descopera=False)
    bloc = r.mermaid().split("```mermaid", 1)[1].split("```", 1)[0]
    decl = re.findall(r"^\s*(\S+)\[\"(.*?)\"\]\s*$", bloc, re.M)
    muchii = re.findall(r"^\s*(\S+)\s+-->\s+(\S+)\s*$", bloc, re.M)
    ids = [i for i, _ in decl]
    assert "end" not in ids and all("end" not in mu for mu in muchii)
    assert len(ids) == 2 and len(set(ids)) == 2
    eticheta_end = [e for i, e in decl if e.split("<br/>")[0] == "end"]
    eticheta_a = [i for i, e in decl if e.split("<br/>")[0] == "a"]
    assert eticheta_end and eticheta_a
    id_end = [i for i, e in decl if e.split("<br/>")[0] == "end"][0]
    assert muchii == [(eticheta_a[0], id_end)]
