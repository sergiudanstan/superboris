"""Revizia funcțiilor de la nivel de modul din graf.py (zona „pur”, rularea superboris_revizie, 28.11.2026).

Fiecare `test_bug_*` reproduce un defect găsit la revizie și fixează comportamentul corect, fără să depindă de
cum e reparat; testele fără prefix sunt controale care trec și pe codul de bază.

Peste contract (comportamente fixate aici pe care docstring-urile le lasă deschise):
- un rând rupt la coada jurnalului în mijlocul unui caracter UTF-8 se tratează ca orice rând scris pe jumătate:
  `evenimente_jurnal` îl sare, `capat_jurnal` îl numără, `verifica_lant` întoarce (False, mesaj), fără excepție;
- același nume în NFC și în NFD e același fișier (macOS: APFS nu face diferența), deci poarta îl vede ca scriere comună;
- pe POSIX, `linie_tui` dă o linie pe care shell-ul o desparte exact în [executabil, *argumente]; fără spații,
  linia rămâne cea de azi (`~/.local/bin/agy` neschimbat, vezi test_portabilitate.py);
- „Verdict — APROBAT” (linie de dialog, U+2014) e o etichetă ca „Verdict:” sau „Verdict –”.
- între etichetă și separator pot sta decorații `*`, `_`, `` ` `` și spații („**Verdict**: APROBAT”).
"""
import json
import shlex
import unicodedata

import graf


def jurnal_rupt(f):
    """Un jurnal cu un rând întreg și un al doilea tăiat în mijlocul lui „ș” (doi octeți în UTF-8)."""
    r1 = json.dumps({"t": "2026-11-28T10:00:00", "nod": "a", "ev": "start", "prev": graf.ZERO}, ensure_ascii=False)
    r2 = json.dumps({"t": "2026-11-28T10:01:00", "nod": "a", "ev": "notă", "motiv": "ș", "prev": graf.hash_rand(r1)},
                    ensure_ascii=False).encode("utf-8")
    f.write_bytes((r1 + "\n").encode("utf-8") + r2[:r2.index("ș".encode("utf-8")) + 1])
    return json.loads(r1)


def test_bug_jurnal_rupt_in_mijlocul_unui_caracter_utf8(tmp_path):
    # oprire bruscă în timpul unui rând cu diacritice: docstring-urile promit că rândul rupt se sare sau se raportează;
    # azi decodarea strictă aruncă UnicodeDecodeError, deci `resume` (primul `log` citește capătul), `status` și
    # `graf.py lant` cad cu traceback
    f = tmp_path / "evenimente.jsonl"
    primul = jurnal_rupt(f)
    rez = {}
    for nume, fn in (("ev", graf.evenimente_jurnal), ("capat", graf.capat_jurnal), ("lant", graf.verifica_lant)):
        try:
            rez[nume] = fn(f)
        except UnicodeDecodeError as e:
            rez[nume] = f"UnicodeDecodeError: {e}"
    assert rez["ev"] == [primul], rez
    assert isinstance(rez["capat"], dict) and rez["capat"]["linii"] == 2, rez
    assert isinstance(rez["lant"], tuple) and rez["lant"][0] is False, rez


def test_jurnal_intreg_cu_diacritice_ramane_legat(tmp_path):
    # control: fără rând rupt, lanțul cu diacritice e întreg
    f = tmp_path / "evenimente.jsonl"
    r1 = json.dumps({"t": "2026-11-28T10:00:00", "nod": "ă", "ev": "start", "prev": graf.ZERO}, ensure_ascii=False)
    r2 = json.dumps({"t": "2026-11-28T10:01:00", "nod": "ă", "ev": "notă ș", "prev": graf.hash_rand(r1)}, ensure_ascii=False)
    f.write_text(r1 + "\n" + r2 + "\n", encoding="utf-8")
    assert len(graf.evenimente_jurnal(f)) == 2
    assert graf.capat_jurnal(f) == {"linii": 2, "h": graf.hash_rand(r2)}
    assert graf.verifica_lant(f)[0] is True


def test_bug_poarta_nu_vede_acelasi_fisier_in_nfc_si_nfd(tmp_path):
    # `norm` promite că două scrieri ale aceluiași fișier se compară egal pe macOS; pe APFS „raport_ș.md” în NFC și
    # în NFD e un singur fișier, dar două noduri neordonate care îl scriu așa trec azi poarta de paralelism
    nfc = unicodedata.normalize("NFC", "raport_ș.md")
    nfd = unicodedata.normalize("NFD", "raport_ș.md")
    assert nfc != nfd
    noduri = {"x": {"iesiri": [nfc]}, "y": {"iesiri": [nfd]}}
    assert graf.siguranta_perechi(noduri, str(tmp_path)), "iesiri suprapuse nevăzute"


def test_fisiere_diferite_cu_diacritice_nu_se_suprapun(tmp_path):
    # control: nume diferite, cu diacritice, nu dau eroare
    noduri = {"x": {"iesiri": ["raport_ș.md"]}, "y": {"iesiri": ["raport_ț.md"]}}
    assert graf.siguranta_perechi(noduri, str(tmp_path)) == []


def test_bug_agent_tui_intr_o_cale_cu_spatii_pe_posix(tmp_path, monkeypatch):
    # exe din agenti.yaml (sau din PATH) cu spații: linia tastată în panou trebuie să cheme exact executabilul;
    # azi shell-ul o rupe la spații („…/dir” devine comanda) și agentul nu pornește
    monkeypatch.setattr(graf, "WINDOWS", False)
    exe = tmp_path / "dir cu spatii" / "vibe"
    exe.parent.mkdir()
    exe.write_text("", encoding="utf-8")
    linie = graf.linie_tui(str(exe), ["--model", "x"])
    assert shlex.split(linie) == [str(exe), "--model", "x"], linie


def test_bug_verdict_cu_linie_de_dialog_e_aprobare():
    # docstring: o etichetă „Verdict:” nu schimbă verdictul; cu „–” sau „-” merge, cu „—” (U+2014, forma cea mai
    # des scrisă de modele) aprobarea era citită ca MODIFICARI: încă o iterație și escaladare fără motiv
    assert graf.aprobat("Verdict — APROBAT\n\nObservații: nimic.")
    assert not graf.aprobat("Verdict — MODIFICARI\n- testul lipsește")


def test_bug_verdict_cu_eticheta_decorata_e_aprobare():
    # decorația închide eticheta înaintea separatorului: azi aprobarea e citită ca MODIFICARI
    assert graf.aprobat("**Verdict**: APROBAT")
    assert graf.aprobat("**Verdict** — APROBAT")
    assert graf.aprobat("__Decizie__: APROBAT")
    assert not graf.aprobat("**Verdict**: MODIFICARI")
    assert not graf.aprobat("**Verdict** — MODIFICARI")


def test_verdict_cu_etichete_deja_acceptate():
    # control: formele acceptate azi rămân
    assert graf.aprobat("Verdict: APROBAT") and graf.aprobat("**Decizie – APROBAT**") and graf.aprobat("# APROBAT")
    assert not graf.aprobat("Verdict: MODIFICARI") and not graf.aprobat("NEAPROBAT") and not graf.aprobat("")
