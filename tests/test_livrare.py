"""Verificările din livrare.py care nu cer rețea: revizia proaspătă, secretele din diff, fișierele mari, versiunea."""
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
import livrare  # noqa: E402


@pytest.fixture(autouse=True)
def _fara_fixarea_reala(tmp_path, monkeypatch):
    """Cât rulează un `/test-ab`, `~/.claude/superboris-fixat.json` există; testele nu-l citesc (revizia PR #96)."""
    monkeypatch.setattr(livrare, "FIXARE", tmp_path / "superboris-fixat.json")

SHA = "a" * 40


def com(text):
    return {"body": text, "createdAt": "2026-11-24T09:00:00Z"}


def test_revizia_trebuie_sa_fie_a_exact_acestui_commit():
    alt = com(f"## Revizie independentă\nRevizuit: {'b' * 40}\nfără probleme")
    bun = com(f"## Revizie independentă\n\nRevizuit: {SHA}\n\nfără probleme")
    assert not livrare.revizuit([], SHA)
    assert not livrare.revizuit([alt, com("arată bine")], SHA)
    assert livrare.revizuit([alt, bun], SHA)


def test_o_singura_revizie_acopera_reparatiile_de_dupa_ea():
    """0.7.3: o livrare are o singură revizie; reparațiile făcute după ea (commit-uri noi pe ramură) nu cer o rundă
    nouă. Revizia unui commit din afara ramurii (de pe main, sau necunoscut) nu ține loc de revizie."""
    vechi = "c" * 40
    rev = com(f"## Revizie independentă\nRevizuit: {vechi}\nreparat după: …")
    assert livrare.revizuit([rev], SHA, din_ramura=lambda s: s == vechi)
    assert not livrare.revizuit([rev], SHA, din_ramura=lambda s: False)
    assert not livrare.revizuit([rev], SHA)


def test_din_ramura_pe_un_repo_git_real(tmp_path):
    """Commit-urile ramurii (de după origin/main) sunt acceptate; origin/main, un commit străin și un sha inexistent, nu."""
    def git(*a):
        return subprocess.run(["git", *a], cwd=tmp_path, capture_output=True, text=True, check=True).stdout.strip()
    git("init", "-q", "-b", "main")
    git("config", "user.email", "t@t")
    git("config", "user.name", "t")
    (tmp_path / "f").write_text("1")
    git("add", "f")
    git("commit", "-qm", "c1")
    baza = git("rev-parse", "HEAD")
    git("update-ref", "refs/remotes/origin/main", baza)   # origin/main = c1; ramura = c2, c3
    for i in (2, 3):
        (tmp_path / "f").write_text(str(i))
        git("commit", "-qam", f"c{i}")
    mijloc, cap = git("rev-parse", "HEAD~1"), git("rev-parse", "HEAD")
    git("checkout", "-q", "-b", "strain", baza)
    (tmp_path / "g").write_text("x")
    git("add", "g")
    git("commit", "-qm", "strain")
    strain = git("rev-parse", "HEAD")
    git("checkout", "-q", cap)
    assert livrare.din_ramura(mijloc, tmp_path) and livrare.din_ramura(cap, tmp_path)
    assert not livrare.din_ramura(baza, tmp_path)          # e și pe origin/main
    assert not livrare.din_ramura(strain, tmp_path)        # nu e strămoș al lui HEAD
    assert not livrare.din_ramura("d" * 40, tmp_path)      # nu există


def test_o_mentiune_in_text_nu_tine_loc_de_revizie():
    assert not livrare.revizuit([com(f"urmează ## Revizie independentă\nRevizuit: {SHA}")], SHA)
    assert not livrare.revizuit([com(f"## Revizie independentă\nnu am Revizuit: {SHA}")], SHA)
    assert not livrare.revizuit([com(f"## Revizie independentă\nRevizuit: {SHA}0")], SHA)


def test_versiunea_trebuie_sa_creasca_nu_doar_sa_difere():
    assert livrare.ordine("0.2.10+4") > livrare.ordine("0.2.10+3")
    assert livrare.ordine("0.2.11") > livrare.ordine("0.2.10+4")
    assert not livrare.ordine("0.2.9") > livrare.ordine("0.2.10")


def test_secretul_se_cauta_doar_in_randurile_adaugate():
    cheie = "sk-ant-" + "a" * 30
    diff = f"--- a/x.py\n+++ b/x.py\n-vechi = '{cheie}'\n context\n+nou = 1\n"
    assert livrare.secrete(diff) == []
    assert len(livrare.secrete(diff + f"+cheie = '{cheie}'\n")) == 1
    assert len(livrare.secrete(f"+++cheie = '{cheie}'\n")) == 1  # un rând adăugat care începe cu ++, nu un antet


def test_fisierele_mari_urmarite_de_git_sunt_gasite(tmp_path):
    for c in (["init", "-q"], ["config", "user.email", "t@t"], ["config", "user.name", "t"]):
        subprocess.run(["git", *c], cwd=tmp_path, check=True)
    (tmp_path / "mic.txt").write_text("ab")
    (tmp_path / "mare.bin").write_text("x" * 50)
    (tmp_path / "neurmarit.bin").write_text("x" * 50)
    subprocess.run(["git", "add", "mic.txt", "mare.bin"], cwd=tmp_path, check=True)
    assert livrare.fisiere_mari(tmp_path, limita=10) == ["mare.bin"]


def test_versiunea_se_citeste_din_manifest():
    assert livrare.versiune('{"name": "superboris", "version": "0.2.10+4"}') == "0.2.10+4"


def test_argumentele_necunoscute_nu_pornesc_o_livrare(tmp_path):
    assert livrare.argumente([]) == (False, None)
    assert livrare.argumente(["--proba"]) == (True, None)
    assert livrare.argumente(["--zip", str(tmp_path), "--proba"]) == (True, tmp_path.resolve())
    for gresit in (["--prova"], ["--zip"], ["--zip", "--proba"], ["--zip", "a", "b"], ["x"]):
        assert livrare.argumente(gresit) is None, gresit


def test_folderul_arhivei_devine_cale_absoluta():
    assert livrare.argumente(["--zip", "relativ"])[1].is_absolute()


def test_livrarea_cere_orele_din_jurnal_comparate_cu_git_log():
    """L57 la nivelul 2, aprobat de utilizator pe 26.11.2026: orele din jurnal se compară cu `git log` înainte de commit."""
    t = (Path(__file__).resolve().parent.parent / ".claude" / "commands" / "livrare.md").read_text(encoding="utf-8")
    pregatire = t.split("1. **Pregătire.**", 1)[1].split("\n2. ", 1)[0]
    assert "git log" in pregatire and "jurnal" in pregatire.lower()



def test_randurile_bancii_din_copia_instalata_nu_blocheaza_livrarea_daca_ramura_le_are(tmp_path):
    """01.12.2026: `bench run` din copia instalată adaugă un rând în istoric.jsonl (urmărit în git), iar livrarea
    refuza apoi copia „cu schimbări necomise”. Rândurile adăugate se tolerează doar dacă ramura livrată le conține."""
    inst, ramura = tmp_path / "inst", tmp_path / "ramura"
    for d in (inst, ramura):
        (d / "graf" / "bench").mkdir(parents=True)
    for c in (["init", "-q", "-b", "main"], ["config", "user.email", "t@t"], ["config", "user.name", "t"]):
        subprocess.run(["git", *c], cwd=inst, check=True)
    ist = inst / livrare.ISTORIC
    ist.write_text('{"r": 1}\n')
    subprocess.run(["git", "add", "-A"], cwd=inst, check=True)
    subprocess.run(["git", "commit", "-qm", "x"], cwd=inst, check=True)
    ist.write_text('{"r": 1}\n{"r": 2}\n')                       # rândul nou al băncii
    (ramura / livrare.ISTORIC).write_text('{"r": 1}\n')
    assert "istoric" in (livrare.istoric_nepreluat(inst, ramura) or "")
    (ramura / livrare.ISTORIC).write_text('{"r": 1}\n{"r": 2}\n')
    assert livrare.istoric_nepreluat(inst, ramura) is None
    ist.write_text('{"r": 2}\n')                                  # un rând șters nu e o bancă: rămâne refuzat
    assert livrare.istoric_nepreluat(inst, ramura)


def test_copia_instalata_cu_randuri_de_banca_preluate_e_curata(tmp_path):
    """Calea întreagă din `instalata_curata` (status --porcelain, ramura, origin), nu doar comparația rândurilor."""
    remote, inst, ramura = tmp_path / "remote.git", tmp_path / "inst", tmp_path / "ramura"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(remote)], check=True)
    subprocess.run(["git", "clone", "-q", str(remote), str(inst)], check=True, capture_output=True)
    for c in (["config", "user.email", "t@t"], ["config", "user.name", "t"], ["checkout", "-q", "-b", "main"]):
        subprocess.run(["git", *c], cwd=inst, check=True, capture_output=True)
    (inst / "graf" / "bench").mkdir(parents=True)
    (ramura / "graf" / "bench").mkdir(parents=True)
    (inst / livrare.ISTORIC).write_text('{"r": 1}\n')
    subprocess.run(["git", "add", "-A"], cwd=inst, check=True)
    subprocess.run(["git", "commit", "-qm", "x"], cwd=inst, check=True)
    subprocess.run(["git", "push", "-q", "origin", "main"], cwd=inst, check=True, capture_output=True)
    (inst / livrare.ISTORIC).write_text('{"r": 1}\n{"r": 2}\n')
    (ramura / livrare.ISTORIC).write_text('{"r": 1}\n{"r": 2}\n')
    assert livrare.instalata_curata(inst, ramura) is None
    (inst / "alt.txt").write_text("x")                              # orice altă schimbare blochează în continuare
    assert "necomise" in livrare.instalata_curata(inst, ramura)


def test_aducerea_la_zi_trece_peste_randurile_bancii_si_nu_pierde_niciunul(tmp_path):
    """Pasul de după merge: fast-forward cu istoricul modificat local. Rândurile pe care `main` le are vin prin merge,
    cele pe care nu le are (scrise între timp, ori doar în copia instalată) rămân adăugate la coadă, nu se pierd."""
    remote, inst, alt = tmp_path / "remote.git", tmp_path / "inst", tmp_path / "alt"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(remote)], check=True)
    for d in (inst, alt):
        subprocess.run(["git", "clone", "-q", str(remote), str(d)], check=True, capture_output=True)
        for c in (["config", "user.email", "t@t"], ["config", "user.name", "t"]):
            subprocess.run(["git", *c], cwd=d, check=True)
    (inst / "graf" / "bench").mkdir(parents=True)
    (inst / livrare.ISTORIC).write_text('{"r": 1}\n')
    for c in (["checkout", "-q", "-b", "main"], ["add", "-A"], ["commit", "-qm", "x"], ["push", "-q", "origin", "main"]):
        subprocess.run(["git", *c], cwd=inst, check=True, capture_output=True)
    subprocess.run(["git", "pull", "-q", "origin", "main"], cwd=alt, check=True, capture_output=True)
    (alt / livrare.ISTORIC).write_text('{"r": 1}\n{"r": 2}\n')      # merge-ul PR-ului aduce rândul 2
    for c in (["commit", "-qam", "y"], ["push", "-q", "origin", "HEAD:main"]):
        subprocess.run(["git", *c], cwd=alt, check=True, capture_output=True)
    (inst / livrare.ISTORIC).write_text('{"r": 1}\n{"r": 2}\n{"r": 3}\n')   # 3: scris după merge
    livrare.aduce_la_zi(inst)
    assert livrare.sh("git", "rev-parse", "HEAD", cwd=inst) == livrare.sh("git", "rev-parse", "origin/main", cwd=inst)
    assert (inst / livrare.ISTORIC).read_text().splitlines() == ['{"r": 1}', '{"r": 2}', '{"r": 3}']


def test_instalarea_fixata_de_un_test_blocheaza_livrarea_pana_expira(tmp_path):
    # 01.12.2026: trei livrări au mutat copia instalată în timpul unui /test-ab (0.6.1 → 0.6.4), iar măsurătoarea s-a pierdut
    import json
    f = tmp_path / "superboris-fixat.json"
    assert livrare.fixare(f, acum=1000) is None                      # fără fișier: livrarea merge
    f.write_text(json.dumps({"commit": "26f9a18f", "motiv": "test A/B calc 20261201-2016", "expira": 2000}))
    motiv = livrare.fixare(f, acum=1000)
    assert motiv and "26f9a18f" in motiv and "test A/B calc" in motiv and str(f) in motiv
    assert livrare.fixare(f, acum=2001) is None                      # expirată: nu mai blochează
    f.write_text("{nu e json")
    assert "nu se poate citi" in livrare.fixare(f, acum=1000)        # stricată: tratată ca fixată, cu mesaj


def test_fixarea_se_verifica_inainte_de_merge_si_inainte_de_aducerea_la_zi():
    import inspect
    assert "fixare()" in inspect.getsource(livrare.probleme)
    assert "fixare()" in inspect.getsource(livrare.incheie)


def test_release_ul_github_are_notele_versiunii_din_changelog():
    """01.12.2026: livrările 0.5.11–0.6.7 au pus doar eticheta; ultimul release GitHub rămăsese v0.5.10."""
    import inspect
    cl = "# Changelog\n\n## [Unreleased]\n\n## [0.6.8] - 2026-12-02\n\n### Fixed\n- garda.\n\n## [0.6.7] - 2026-12-01\n- vechi\n"
    assert livrare.note_versiune(cl, "0.6.8") == "### Fixed\n- garda."
    assert livrare.note_versiune(cl, "0.6.7") == "- vechi"
    assert livrare.note_versiune(cl, "0.6.9") == "" and livrare.note_versiune(cl, "0.6") == ""
    sursa = inspect.getsource(livrare.incheie)                       # pas repetabil: release-ul existent nu se refă
    assert '"release", "view"' in sursa and '"release", "create"' in sursa and "--verify-tag" in sursa
