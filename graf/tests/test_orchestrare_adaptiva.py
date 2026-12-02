"""Orchestrare adaptivă (v0.2.35): istoricul builderului (R2), garda de eroare repetată (R3) și verificarea care trece
pe gol (R4). Toate rulează pe herdr-ul fals din conftest, cu verificări reale în subprocess.

Contractul pe care îl fixează testele (ANALIZA „Contracte și convenții”, cu decizii.md):
- R2: brieful `<nod>.<nr>.md` are în FEEDBACK, după feedbackul curent, titlul `## Încercări anterioare ale nodului`
  și câte o intrare `### Iterația <it> (<agent>): <fel>` pentru fiecare iterație respinsă (începutul și coada,
  fără rândurile ```, ale
  feedbackului ei); cel mult 3 intrări și 3000 de caractere de la titlu până la capătul istoricului, tăiere din față.
  Brieful iterației 1 nu are titlul.
- R3: `amprenta_eroare(out, *radacini)`: rădăcinile → `<DIR>` în ordinea dată, apoi doar cifrele fără sens → `0` (ore cu
  secunde, durate cu unitate, adrese hex); numerele de linie rămân (decizia utilizatorului după revizia PR #48:
  un fals negativ e inofensiv, un fals pozitiv taie escaladarea), spațiile comprimate,
  litere mici, SHA-256, primele 12 hex. Două `verificare_picata` la rând cu aceeași amprentă → un `eroare_repetata`
  și nodul `esuat` după 2 iterații, cu `ultim_feedback` care începe cu PREFIX; orice alt deznodământ resetează.
- R4: `verificare_trece_pe_gol` când verificarea trece înainte ca builderul să scrie ceva, iar NOTA ajunge în brieful
  criticului la fiecare iterație; ieșirile se judecă prin `fisiere_iesiri` (glob-urile contează).
- R11: evenimentele noi au `motiv` nevid și nu poartă ieșirea verificării; lanțul jurnalului rămâne întreg.
- R12: nicio cheie nouă în `stare.json` față de codul din 83715af, pe același scenariu.

Praguri și puncte „peste contract” (fixate aici, nu în textul contractului):
- capătul istoricului în brief e primul titlu `## ` de după titlul istoricului care nu e `## Verificarea a picat`
  (feedbackurile din intrări încep cu acel titlu); următoarea secțiune din șablon e `## Reguli de cost și securitate`;
- amprenta se calculează pe textul codat UTF-8; comprimarea spațiilor e verificată doar pe spații pe același rând;
- cazul (a) cu ieșire lungă: 120 de linii (> 3000 de caractere); plafonul de caractere: intrări de ~1200 de caractere;
- verificarea pe gol se numără printr-un fișier-contor în care scrie chiar comanda de verificare.
- brieful iterației 2 nu are istoricul: singura lui intrare ar repeta feedbackul curent, iar
  `test_critici_paraleli.py::test_un_singur_critic_care_cere_modificari_ajunge_la_builder` cere o singură secțiune
  „cere modificări” în `a.2.md`; istoricul apare de la două încercări respinse.
"""
import hashlib
import re

import graf

PREFIX = ("Aceeași eroare la două încercări la rând: cauza e probabil în specificație, mediu sau verificare, "
          "nu în builder.")
NOTA = "Atenție: verificarea a trecut și înainte ca builderul să scrie ceva; judecă tu ieșirile."
TITLU = "## Încercări anterioare ale nodului"
MARCAJ = "MARCAJ_SECRET_42"
# verificarea tipărește ieșirea builderului și trece doar dacă prima linie e TRECE
VERIF = "cat out.txt; head -n 1 out.txt | grep -qx TRECE"

# R12: cheile nodului din stare.json scrise de graf.py din 83715af pe aceleași scenarii (măsurate cu `git show`)
CHEI_VECHI_ISTORIC = ["agent_final", "agenti", "final", "iter", "nr", "start", "status"]
# + `cauza` (v0.2.43): cauza terminală a nodului eșuat, singura cheie nouă dorită
CHEI_VECHI_REPETATA = ["agenti", "cauza", "final", "iter", "nr", "start", "status", "ultim_feedback"]


def nd(i, **kw):
    return {"id": i, "tip": "mecanic", "brief": f"Lucrează la {i}.", "iesiri": ["out.txt"], "verificare": VERIF,
            "critic": 0, **kw}


def builder(texte):
    """Builder scriptat: la încercarea `nr` scrie `out.txt` cu texte[nr] (ultimul text se repetă)."""
    def f(ctx):
        t = texte[min(ctx.nr, len(texte)) - 1]
        (ctx.dir / "out.txt").write_text(t if t.endswith("\n") else t + "\n", encoding="utf-8")
    return f


def istoric_din(brief):
    """Textul de la titlul istoricului până la capătul lui (prima secțiune `## ` care nu e un feedback de verificare)."""
    i = brief.index(TITLU)
    m = re.search(r"\n## (?!Verificarea a picat)", brief[i + len(TITLU):])
    return (brief[i:i + len(TITLU) + m.start()] if m else brief[i:]).rstrip()  # rândurile goale sunt ale șablonului


def chei_nod(m, nid):
    return set(m.stare()["noduri"][nid])


# ---------- R2: istoricul builderului ----------
def test_istoric_brief_iteratia_3_are_ambele_esecuri(m):
    m.fals.builderi["a"] = builder(["eroare-alfa: lipsește funcția", "eroare-beta: tipul e greșit", "TRECE"])
    m.scrie([nd("a", max_iter=4)])
    m.run()
    s = m.stare()["noduri"]["a"]
    assert s["status"] == "aprobat" and s["iter"] == 3
    assert TITLU not in m.brief("a.1.md")
    assert TITLU not in m.brief("a.2.md")   # o singură intrare ar repeta feedbackul curent (peste contract)
    b3 = m.brief("a.3.md")
    assert TITLU in b3, "brieful iterației 3 nu are istoricul încercărilor"
    # după feedbackul curent (al iterației 2), apoi intrările iterațiilor 1 și 2, cu textul ambelor eșecuri
    assert b3.index("## Verificarea a picat la iterația 2") < b3.index(TITLU)
    ist = istoric_din(b3)
    agenti = re.findall(r"^### Iterația (\d+) \((\S+)\): (\w+)$", ist, re.M)
    assert [(it, fel) for it, _, fel in agenti] == [("1", "verificare"), ("2", "verificare")]
    pic = {e["iter"]: e["agent"] for e in m.ev("verificare_picata", nod="a")}
    assert [a for _, a, _ in agenti] == [pic[1], pic[2]]
    assert "eroare-alfa" in ist and "eroare-beta" in ist
    # R12: istoricul trăiește doar în memorie, amprenta aprobării este persistentă.
    assert chei_nod(m, "a") <= set(CHEI_VECHI_ISTORIC) | {"definitie_aprobata", "iesiri_aprobate", "intrari_aprobate"}


def test_istoric_plafon_trei_intrari(m):
    cuvinte = ["alfa", "beta", "gama", "delta"]
    m.fals.builderi["a"] = builder([f"eroare-{c}: încercarea {c} nu merge" for c in cuvinte] + ["TRECE"])
    m.scrie([nd("a", max_iter=5, escaladare=False)])
    m.run()
    assert m.stare()["noduri"]["a"]["status"] == "aprobat"
    b5 = m.brief("a.5.md")
    assert TITLU in b5
    ist = istoric_din(b5)
    for it in (2, 3, 4):
        assert f"### Iterația {it} (" in ist
    assert "### Iterația 1 (" not in ist and "eroare-alfa" not in ist
    assert len(ist) <= 3000


def test_istoric_plafon_caractere_taie_din_fata(m):
    def lung(c):
        # 30 de linii de ~80 de caractere; în istoric intră începutul și coada feedbackului, nu mijlocul
        return "\n".join([f"eroare-{c} " + f"{c} " * 18] + [f"rândul {c} " + "x" * 70 for _ in range(20)]
                         + [f"ADANC_{c} nu trebuie să intre în istoric"] + ["y" * 70] * 8)
    m.fals.builderi["a"] = builder([lung(c) for c in ("alfa", "beta", "gama")] + ["TRECE"])
    m.scrie([nd("a", max_iter=4, escaladare=False)])
    m.run()
    b4 = m.brief("a.4.md")
    assert TITLU in b4
    ist = istoric_din(b4)
    assert len(ist) <= 3000
    assert "### Iterația 2 (" in ist and "### Iterația 3 (" in ist and "eroare-gama" in ist
    assert "### Iterația 1 (" not in ist   # tăiat din față: cea mai veche intrare pleacă prima
    assert "ADANC_" not in ist


# ---------- R3: eroarea repetată ----------
def test_repetata_amprenta_normalizeaza(m):
    amp = getattr(graf, "amprenta_eroare")
    wt, rad = "/tmp/rulare/_graf/wt/a", "/tmp/rulare"
    x = amp(f"Eroare  la 0.53s în {wt}/m.py:17", wt, rad)
    y = amp(f"eroare la 0.61s ÎN {rad}/m.py:17", wt, rad)
    assert x == y and re.fullmatch(r"[0-9a-f]{12}", x)
    # copia nodului se înlocuiește înaintea folderului rulării care o conține
    assert x == hashlib.sha256("eroare la 0.0s în <dir>/m.py:17".encode()).hexdigest()[:12]
    assert amp("eroare la modulul alfa", wt, rad) != amp("eroare la modulul beta", wt, rad)


def test_repetata_doar_cifre_opreste_dupa_doua(m):
    texte = [f"Eroare {MARCAJ} în modul.py, linia 17, durata 0.53s", f"Eroare {MARCAJ} în modul.py, linia 17, durata 0.61s"]
    m.fals.builderi["a"] = builder(texte)
    m.scrie([nd("a", max_iter=4)])
    m.run()
    ev = m.ev("eroare_repetata", nod="a")
    assert len(ev) == 1, "două erori identice (până la cifre) la rând nu au oprit bucla"
    s = m.stare()["noduri"]["a"]
    assert s["status"] == "esuat" and s["iter"] == 2
    assert len(m.ev("verificare_picata", nod="a")) == 2
    pic = {e["iter"]: e["agent"] for e in m.ev("verificare_picata", nod="a")}
    e = ev[0]
    assert e["iter"] == 2 and e["agent"] == pic[2] and e["agent_anterior"] == pic[1]
    assert re.fullmatch(r"[0-9a-f]{12}", e["amprenta"]) and e["motiv"].strip()
    assert s["ultim_feedback"].startswith(PREFIX)
    assert len(m.ev("esuat", nod="a")) == 1
    # R11: ieșirea verificării nu ajunge în jurnal, iar lanțul de hash-uri rămâne întreg
    assert MARCAJ not in (m.gd / "log" / "evenimente.jsonl").read_text(encoding="utf-8")
    assert m.cli("lant", m.gfile) == 0
    assert chei_nod(m, "a") <= set(CHEI_VECHI_REPETATA)  # R12: amprenta trăiește doar în memorie


def test_repetata_iesire_lunga_pastreaza_prefixul(m):
    def lung(k):
        return "\n".join(f"test_{i}: aserțiune picată la linia {i}, durata 0.{k}{i}s în suita de acceptare"
                         for i in range(120))
    m.fals.builderi["a"] = builder([lung(3), lung(7)])
    m.scrie([nd("a", max_iter=4)])
    m.run()
    assert len(lung(3)) > 3000
    assert len(m.ev("eroare_repetata", nod="a")) == 1
    s = m.stare()["noduri"]["a"]
    assert s["status"] == "esuat" and s["iter"] == 2
    assert s["ultim_feedback"].startswith(PREFIX) and len(s["ultim_feedback"]) <= 3000


def test_repetata_continut_diferit_neutru(m):
    texte = ["Lipsește funcția alfa", "Tipul greșit în modulul beta", "Importul gama nu se rezolvă"]
    m.fals.builderi["a"] = builder(texte)
    m.scrie([nd("a", max_iter=3)])
    m.run()
    assert m.ev("eroare_repetata") == []
    s = m.stare()["noduri"]["a"]
    assert s["status"] == "esuat" and s["iter"] == 3
    assert len(m.ev("verificare_picata", nod="a")) == 3


def test_repetata_dupa_critic_neutru(m):
    x = "Eroare: funcția alfa întoarce None"
    m.fals.builderi["a"] = builder([x, "TRECE", x])
    m.fals.critici["a"] = ["MODIFICARI\n- încă o dată\n"]
    m.scrie([nd("a", max_iter=3, critic=1)])
    m.run()
    assert m.ev("eroare_repetata") == []   # respingerea criticului a resetat amprenta
    s = m.stare()["noduri"]["a"]
    assert s["status"] == "esuat" and s["iter"] == 3
    assert [e["iter"] for e in m.ev("verificare_picata", nod="a")] == [1, 3]


# ---------- R4: verificarea care trece pe gol ----------
def briefuri_critic(m, nid):
    return [m.brief(b) for b in m.fals.brieful("critic", nid)]


def test_gol_verificare_true_semnalata(m):
    m.fals.critici["a"] = ["MODIFICARI\n- încă o dată\n"]
    m.scrie([nd("a", verificare="true", critic=1, max_iter=3)], verificare_pe_gol=True)
    m.run()
    ev = m.ev("verificare_trece_pe_gol", nod="a")
    assert len(ev) == 1, "verificarea care trece fără ieșiri nu e semnalată"
    assert ev[0]["comanda"] == "true" and ev[0]["motiv"].strip()
    s = m.stare()["noduri"]["a"]
    assert s["status"] == "aprobat" and s["iter"] == 2   # nota nu respinge
    cr = briefuri_critic(m, "a")
    assert len(cr) == 2 and all(NOTA in b for b in cr)   # la iterația 1 și la iterația 2


def test_gol_test_f_neutru(m):
    m.fals.critici["a"] = ["MODIFICARI\n- încă o dată\n"]
    m.scrie([nd("a", verificare="test -f out.txt", critic=1, max_iter=3)], verificare_pe_gol=True)
    m.run()
    assert m.ev("verificare_trece_pe_gol") == []
    assert m.stare()["noduri"]["a"]["status"] == "aprobat"
    cr = briefuri_critic(m, "a")
    assert len(cr) == 2 and not any(NOTA in b for b in cr)


def test_gol_glob_neutru(m):
    (m.dir / "out").mkdir()
    (m.dir / "out" / "a.txt").write_text("deja aici\n", encoding="utf-8")

    def scrie(ctx):
        (ctx.dir / "out" / "b.txt").write_text("b\n", encoding="utf-8")
    m.fals.builderi["a"] = scrie
    m.scrie([nd("a", iesiri=["out/*.txt"], verificare="echo rulare >> contor.log; true", max_iter=2)], verificare_pe_gol=True)
    m.run()
    assert m.stare()["noduri"]["a"]["status"] == "aprobat"
    assert m.ev("verificare_trece_pe_gol") == []
    assert (m.dir / "contor.log").read_text(encoding="utf-8").splitlines() == ["rulare"]  # nicio rulare în plus


# ---------- revizia PR #48 ----------
def test_repetata_progresul_pe_contoare_nu_opreste_bucla(m):
    amp = getattr(graf, "amprenta_eroare")
    # cifrele care contează (câte teste pică, valorile așteptate) rămân; timpii, liniile și adresele nu
    assert amp("FAILED t.py::test_a - 3 failed, 7 passed in 0.53s") != amp("FAILED t.py::test_a - 1 failed, 9 passed in 0.61s")
    assert amp("assert: expected 5 got 6") != amp("assert: expected 7 got 9")
    assert amp("eroare la 2026-11-27 12:03:44, obiect 0x7f3a1c") == amp("eroare la 2026-11-27 12:05:10, obiect 0x7f9b02")
    assert amp("eroare în m.py", "") == amp("eroare în m.py")   # o rădăcină goală nu strică amprenta
    texte = [f"Eroare {MARCAJ}: 3 failed, 7 passed", f"Eroare {MARCAJ}: 1 failed, 9 passed", "TRECE"]
    m.fals.builderi["a"] = builder(texte)
    m.scrie([nd("a", max_iter=4)])
    m.run()
    assert m.ev("eroare_repetata", nod="a") == []                # builderul progresează: bucla merge mai departe
    assert m.stare()["noduri"]["a"]["status"] == "aprobat"


def test_gol_verificarea_pe_gol_nu_e_atribuita_builderului(m):
    (m.dir / "p.txt").write_text("protejat\n", encoding="utf-8")
    m.scrie([{"id": "a", "tip": "mecanic", "brief": "Scrie out.txt.", "iesiri": ["out.txt"], "protejat": ["p.txt"],
              "verificare": "echo verificat >> p.txt", "critic": 0, "max_iter": 2}], verificare_pe_gol=True)
    assert m.run() == 0
    st = m.stare()["noduri"]["a"]
    assert st["status"] == "aprobat" and st["iter"] == 1        # nu „protejat” la iterația 1
    assert m.ev("verificare_trece_pe_gol", nod="a")


# ---------- revizia PR #48, runda 2 ----------
def test_repetata_amprenta_pastreaza_valorile_din_json_si_procente(m):
    amp = getattr(graf, "amprenta_eroare")
    assert amp('{"failed":3,"passed":7}') != amp('{"failed":1,"passed":9}')
    assert amp("coverage 61.2% < 80") != amp("coverage 79.9% < 80")
    assert amp("assert 0.5 == 0.9") != amp("assert 0.7 == 0.9")
    assert amp("FAILED m.py:17 in 0.53s") == amp("FAILED m.py:17 in 1.07s")  # perturbare: durata nu contează


def test_repetata_verificarea_fara_iesire_nu_declanseaza_garda(m):
    m.fals.builderi["a"] = builder(["x", "y", "TRECE"])
    m.scrie([nd("a", max_iter=4, verificare="head -n 1 out.txt | grep -qx TRECE")])  # pică fără să tipărească nimic
    m.run()
    assert m.ev("eroare_repetata", nod="a") == [] and m.stare()["noduri"]["a"]["status"] == "aprobat"


def test_repetata_fara_escaladare_garda_nu_se_aplica(m):
    m.fals.builderi["a"] = builder([f"Eroare {MARCAJ}", f"Eroare {MARCAJ}", "TRECE"])
    m.scrie([nd("a", max_iter=4, escaladare=False)])  # același agent își repară lucrarea, ca analiștii
    m.run()
    assert m.ev("eroare_repetata", nod="a") == [] and m.stare()["noduri"]["a"]["status"] == "aprobat"


# ---------- revizia PR #48, runda 3 ----------
def test_repetata_amprenta_nu_confunda_porturi_si_rapoarte(m):
    amp = getattr(graf, "amprenta_eroare")
    assert amp("connect example.com:443 refused") != amp("connect example.com:80 refused")
    assert amp("expected 3:25 got 3:26") != amp("expected 9:10 got 9:11")
    assert amp("2026-11-27 12:03:44 în m.py:17") == amp("2026-11-27 09:15:02 în m.py:17")  # perturbare: marcajul de timp nu contează


def test_repetata_verificarea_pe_mai_multe_randuri_fara_iesire(m):
    m.fals.builderi["a"] = builder(["x", "y", "TRECE"])
    m.scrie([nd("a", max_iter=4, verificare="true\nhead -n 1 out.txt | grep -qx TRECE")])  # tăcută, pe două rânduri
    m.run()
    assert m.ev("eroare_repetata", nod="a") == [] and m.stare()["noduri"]["a"]["status"] == "aprobat"


def test_repetata_doua_timeouturi_la_rand_opresc_bucla(m, monkeypatch):
    monkeypatch.setattr(graf, "TIMEOUT_VERIFICARE", 0.08)
    m.fals.builderi["a"] = builder(["x"])
    m.scrie([nd("a", max_iter=4, verificare="sleep 5")])
    m.run()
    assert len(m.ev("eroare_repetata", nod="a")) == 1 and m.stare()["noduri"]["a"]["iter"] == 2


# ---------- decizia de după revizia PR #48, runda 4: varianta prudentă ----------
def test_repetata_liniile_diferite_nu_sunt_aceeasi_eroare(m):
    amp = getattr(graf, "amprenta_eroare")
    assert amp('File "<string>", line 5, in <module>\nAssertionError') != amp('File "<string>", line 9, in <module>\nAssertionError')
    assert amp("m.py:17: AssertionError") != amp("m.py:23: AssertionError")


def test_gol_implicit_oprita_nu_ruleaza_verificarea_in_plus(m):
    m.fals.builderi["a"] = builder(["TRECE"])
    m.scrie([nd("a", verificare="echo rulare >> contor.log; head -n 1 out.txt | grep -qx TRECE", critic=0, max_iter=2)])
    assert m.run() == 0
    assert m.ev("verificare_trece_pe_gol", nod="a") == []
    assert (m.dir / "contor.log").read_text(encoding="utf-8").count("rulare") == 1  # doar verificarea de după builder


# ---------- revizia PR #48, runda 5 ----------
def test_istoric_intrarea_pastreaza_coada_si_nu_lasa_bloc_deschis(m):
    def lung(k):
        return "\n".join(f"rândul {i} al încercării {k}" for i in range(80)) + f"\nREZUMAT_{k}: 3 failed"
    m.fals.builderi["a"] = builder([lung(1), lung(2), lung(3), "TRECE"])
    m.scrie([nd("a", max_iter=4)])
    m.run()
    b = m.brief("a.3.md")
    ist = istoric_din(b)
    assert "REZUMAT_1" in ist and "REZUMAT_2" in ist          # coada (rezumatul), nu capul ieșirii
    assert ist.count("```") % 2 == 0                          # niciun bloc de cod rămas deschis


def test_repetata_amprenta_pastreaza_valorile_comparate(m):
    amp = getattr(graf, "amprenta_eroare")
    assert amp("expected 0x10 got 0x20") != amp("expected 0x10 got 0x11")
    assert amp("expected 12:30:00 got 12:45:00") != amp("expected 12:30:00 got 12:30:01")
    assert amp("limit 3 s exceeded") != amp("limit 7 s exceeded")
    # perturbare: zgomotul sigur rămâne normalizat
    assert amp("obiect la 0x7f3a1c9e00, 3 failed in 0.53s") == amp("obiect la 0x7f9b02aa10, 3 failed in 1.20s")
    assert amp("2026-11-27 20:31:55 eroare") == amp("2026-11-27 20:40:02 eroare")


def test_gol_valoarea_optiunii_e_validata(m):
    import pytest
    m.scrie([nd("a")], verificare_pe_gol="true")
    with pytest.raises(ValueError, match="verificare_pe_gol"):
        graf.Rulare(m.gfile)
