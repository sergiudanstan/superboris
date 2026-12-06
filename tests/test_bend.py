"""Modelul Bend: sincronizare mereu; demonstrații și 36 de perechi când bend e în PATH."""
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import pytest

RADACINA = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADACINA / "graf" / "scripts"))
import graf

BEND = shutil.which("bend")
cere_bend = pytest.mark.skipif(BEND is None, reason="Bend nu e în PATH")
STARI = ("aprobat", "asteapta", "blocat", "coordonare", "esuat", "ruleaza")
DOVADA_RELUARE = "def Laws.reluare(s):\n  match s:\n" + "".join(
    f"    case G.{s.capitalize()}{{}}:\n      {{==}}\n" for s in STARI)


def generator():
    spec = importlib.util.spec_from_file_location("genereaza_bend", RADACINA / "bend" / "genereaza.py")
    gen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gen)
    return gen


def test_bend_generat_corespunde_codului():
    r = subprocess.run([sys.executable, str(RADACINA / "bend" / "genereaza.py"), "--verifica"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_bend_generatorul_vede_schimbarea(tmp_path, monkeypatch):
    gen = generator()
    copie = tmp_path / "graf.py"
    copie.write_text('TRANZITII = {"asteapta": {"ruleaza", "blocat"}}\n', encoding="utf-8")
    monkeypatch.setattr(gen, "GRAF", copie)
    vechi = gen.text()
    copie.write_text('TRANZITII = {"asteapta": {"blocat", "ruleaza"}}\n', encoding="utf-8")
    assert gen.text() == vechi  # ordinea setului nu schimbă modelul
    copie.write_text('TRANZITII = {"asteapta": {"blocat", "ruleaza", "aprobat"}}\n', encoding="utf-8")
    assert gen.text() != vechi
    assert "case Asteapta{} Aprobat{}:" in gen.text()


def verifica(*args, cwd=RADACINA, env=None):
    return subprocess.run([BEND, *args], cwd=cwd, env=env, capture_output=True, text=True, timeout=120)


def dovezi_valide(r):
    text = r.stdout + r.stderr
    return r.returncode == 0 and "ALL PROOFS CHECK" in text and "SOME PROOFS FAIL" not in text


@cere_bend
def test_bend_demonstratiile_trec():
    r = verifica("PROOF.bend")
    assert dovezi_valide(r), r.stdout + r.stderr


@cere_bend
@pytest.mark.skipif(not os.environ.get("BENDTT") and not
                    (Path(os.environ.get("ELAN_HOME", Path.home() / ".elan")) / "toolchains" /
                     "leanprover--lean4---v4.34.0" / "bin" / "lean").is_file(),
                    reason="BendTT cere Lean 4.34 sau BENDTT")
def test_bend_demonstratiile_trec_si_prin_nucleu():
    env = {**os.environ, "ELAN_TOOLCHAIN": "leanprover/lean4:v4.34.0"}
    r = verifica("PROOF.bend", "--verdict", env=env)
    assert dovezi_valide(r), r.stdout + r.stderr


@cere_bend
def test_bend_modelul_calculeaza_ca_runnerul():
    r = verifica("bend/vectori.bend")
    assert r.returncode == 0, r.stdout + r.stderr
    valori = re.findall(r"^[01](?: [01]){5}$", r.stdout, re.M)
    assert len(valori) == 6, r.stdout
    for vechi, rand in zip(STARI, valori):
        for nou, rezultat in zip(STARI, rand.split()):
            rulare = graf.Rulare.__new__(graf.Rulare)
            rulare.lock = threading.RLock()
            rulare.stare = {"noduri": {"x": {"status": vechi}}}
            rulare.log = lambda *a, **k: None
            permis = rulare.trece("x", nou)
            assert permis == (rezultat == "1"), (vechi, nou)
            assert rulare.stare["noduri"]["x"]["status"] == (nou if permis else vechi)


@pytest.fixture
def copie_bend(tmp_path):
    for nume in ("LAWS.bend", "PROOF.bend"):
        shutil.copy2(RADACINA / nume, tmp_path / nume)
    shutil.copytree(RADACINA / "bend", tmp_path / "bend", ignore=shutil.ignore_patterns("__pycache__"))
    return tmp_path


@pytest.mark.parametrize("fisier,vechi,nou", [
    ("bend/generat.bend", "    case Asteapta{} Blocat{}:\n      True{}",
     "    case Asteapta{} Blocat{}:\n      True{}\n    case Asteapta{} Aprobat{}:\n      True{}"),
    ("bend/tranzitii.bend", "G.asteapta(nou) ||", "False{} ||"),
    ("bend/tranzitii.bend", "G.egale(vechi, nou) ||", "False{} ||"),
    ("PROOF.bend", DOVADA_RELUARE, ""),
], ids=["aprobare-fara-rulare", "fara-reluare", "fara-identitate", "lege-deschisa"])
@cere_bend
def test_bend_perturbarea_strica_demonstratia(copie_bend, fisier, vechi, nou):
    tmp_path = copie_bend
    f = tmp_path / fisier
    text = f.read_text(encoding="utf-8")
    assert text.count(vechi) == 1
    f.write_text(text.replace(vechi, nou), encoding="utf-8")
    r = verifica("PROOF.bend", cwd=tmp_path)
    assert not dovezi_valide(r), r.stdout + r.stderr
    assert "SOME PROOFS FAIL" in r.stdout + r.stderr, r.stdout + r.stderr


@cere_bend
def test_bend_un_rand_fals_nu_poate_masca_predicatul(copie_bend):
    tabel = copie_bend / "bend" / "generat.bend"
    sursa = tabel.read_text(encoding="utf-8")
    muchie = "    case Ruleaza{} Esuat{}:\n      True{}\n"
    assert sursa.count(muchie) == 1
    tabel.write_text(sursa.replace(muchie, ""), encoding="utf-8")
    # Modelul falsifică rândurile după specificație, ascunzând predicatul greșit de vectori.
    specificatie = (copie_bend / "LAWS.bend").read_text(encoding="utf-8")
    rand_fals = specificatie.split("def specificatie", 1)[1].split("\nlaw tabel:", 1)[0]
    model = copie_bend / "bend" / "tranzitii.bend"
    text = model.read_text(encoding="utf-8")
    model.write_text(text.split("def rand", 1)[0] + "def rand" + rand_fals, encoding="utf-8")
    r = verifica("PROOF.bend", cwd=copie_bend)
    assert not dovezi_valide(r), "Un rand fals a ascuns permis(ruleaza, esuat) = False"
    assert "SOME PROOFS FAIL" in r.stdout + r.stderr, r.stdout + r.stderr
