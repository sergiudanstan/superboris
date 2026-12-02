"""R2/R4 (0.7.6): `docs/masuratori/masoara.py` măsoară tokenii regulilor, ai SKILL.md și ai briefurilor compuse de
runner-ul arborelui dat.

Contract (brieful nodului `masurare`): `python3 masoara.py <radacina> --json` tipărește pe stdout doar
{"radacina", "tokeni": {reguli_planner, reguli_critic, graf_skill, superboris_skill: int,
"briefuri": {<rol>: int, ..., "total": int}}}, cu tokeni = len(text) // 4 pe fișierele întregi; iese nenul pe un
arbore fără fișierele măsurate; nu scrie nimic în <radacina>.
Peste contract, fixate aici:
- rolurile din `briefuri` sunt exact analist, builder, critic, critic_plan (fiecare > 100 de tokeni);
- arborele fără fișiere iese cu 2;
- sonda: 400 de caractere ASCII adăugate la `brief_builder.md` (în copia tmp) cresc cu exact 100 `builder` și
  `analist` (runner-ul compune și brieful analistului din `brief_builder.md`), deci `total` cu 200, și nu schimbă
  criticii și nici cifrele de fișiere.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
M = REPO / "docs" / "masuratori" / "masoara.py"
FISIERE = {"reguli_planner": "graf/templates/reguli_planner.md", "reguli_critic": "graf/templates/reguli_critic.md",
           "graf_skill": "graf/SKILL.md", "superboris_skill": "superboris/SKILL.md"}
ROLURI = {"analist", "builder", "critic", "critic_plan"}
SONDA = "\n" + "x" * 399  # 400 de caractere = 100 de tokeni


def masoara(rad):
    return subprocess.run([sys.executable, "-B", str(M), str(rad), "--json"], capture_output=True, text=True,
                          timeout=120)


def json_din(p):
    assert p.returncode == 0, p.stderr[-2000:]
    return json.loads(p.stdout)  # stdout e doar JSON-ul (jurnalul runner-ului merge pe stderr)


def forma(d):
    assert set(d) == {"radacina", "tokeni"}
    k = d["tokeni"]
    assert set(k) == set(FISIERE) | {"briefuri"}
    assert all(type(k[c]) is int and k[c] > 0 for c in FISIERE)
    b = k["briefuri"]
    assert set(b) == ROLURI | {"total"}
    assert all(type(b[r]) is int and b[r] > 100 for r in ROLURI), b
    assert b["total"] == sum(b[r] for r in ROLURI)


def instantaneu(rad):
    return {str(p.relative_to(rad)): p.read_bytes() for p in sorted(rad.rglob("*")) if p.is_file()}


@pytest.fixture(scope="module")
def copie(tmp_path_factory):
    """Copia arborelui cu ce citește măsurătoarea (graf/, superboris/), fără cache-uri și build-uri Lean."""
    d = tmp_path_factory.mktemp("arbore")
    ign = shutil.ignore_patterns(".lake", "__pycache__", ".pytest_cache", "stare_agenti.json*", "echipe.json",
                                 "modele_descoperite.json")
    for sub in ("graf", "superboris"):
        shutil.copytree(REPO / sub, d / sub, ignore=ign)
    return d


@pytest.fixture(scope="module")
def pe_copie(copie):
    return json_din(masoara(copie))


def test_forma_si_fisierele_intregi(copie, pe_copie):
    forma(pe_copie)
    for c, p in FISIERE.items():
        assert pe_copie["tokeni"][c] == len((copie / p).read_text(encoding="utf-8")) // 4, c


def test_determinist_si_nu_scrie_in_radacina(copie, pe_copie):
    inainte = instantaneu(copie)
    assert json_din(masoara(copie))["tokeni"] == pe_copie["tokeni"]
    assert instantaneu(copie) == inainte


def test_aceleasi_cifre_pe_repo_si_pe_copie(pe_copie):
    """Rădăcina, căile temporare și interpretorul devin marcaje: cifrele nu depind de unde stă arborele."""
    assert json_din(masoara(REPO))["tokeni"] == pe_copie["tokeni"]


def test_arbore_gol_iese_nenul(tmp_path):
    p = masoara(tmp_path)
    assert p.returncode == 2 and not p.stdout.strip()


def test_arbore_fara_un_fisier_iese_nenul(tmp_path, copie):
    d = tmp_path / "t"
    shutil.copytree(copie, d)
    (d / "superboris" / "SKILL.md").unlink()
    assert masoara(d).returncode == 2


def test_sablonul_de_brief_schimba_briefurile(tmp_path, copie, pe_copie):
    """Sonda: se măsoară briefurile compuse de runner din șabloane, nu un fișier fix."""
    d = tmp_path / "t"
    shutil.copytree(copie, d)
    f = d / "graf" / "templates" / "brief_builder.md"
    f.write_text(f.read_text(encoding="utf-8") + SONDA, encoding="utf-8")
    dupa = json_din(masoara(d))["tokeni"]
    inainte = pe_copie["tokeni"]
    for r in ("builder", "analist"):  # nodul de analiză e rulat tot cu `brief_builder.md`
        assert dupa["briefuri"][r] == inainte["briefuri"][r] + 100, r
    assert dupa["briefuri"]["total"] == inainte["briefuri"]["total"] + 200
    for r in ("critic", "critic_plan"):
        assert dupa["briefuri"][r] == inainte["briefuri"][r], r
    assert {c: dupa[c] for c in FISIERE} == {c: inainte[c] for c in FISIERE}


def test_reguli_securitate_ajung_in_fiecare_brief(tmp_path, copie, pe_copie):
    """Toate cele patru roluri primesc `reguli_securitate.md` prin runner: o sondă acolo le mută pe toate."""
    d = tmp_path / "t"
    shutil.copytree(copie, d)
    f = d / "graf" / "templates" / "reguli_securitate.md"
    f.write_text(f.read_text(encoding="utf-8") + SONDA, encoding="utf-8")
    dupa = json_din(masoara(d))["tokeni"]["briefuri"]
    for r in ROLURI:
        assert dupa[r] >= pe_copie["tokeni"]["briefuri"][r] + 100, r


def test_baza_9fc0067_are_aceeasi_forma():
    forma(json.loads((REPO / "docs" / "masuratori" / "baza_9fc0067.json").read_text(encoding="utf-8")))
