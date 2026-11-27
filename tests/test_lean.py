"""Legătura dintre demonstrațiile Lean (lean/) și runner (graf/scripts/graf.py).

- `Generat.lean` e scris din `TRANZITII` și `PENDING`: dacă rămâne în urma codului, testul pică (fără Lean).
- Cu `lake` în PATH: proiectul compilează fără `sorry`; modelul Lean calculează exact ca `Rulare.trece` și
  `decizie_dependente` pe toate cazurile mici (test diferențial); iar o tranziție nesigură adăugată în tabel face
  demonstrația să pice (perturbare: demonstrația nu trece pe gol).
"""
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import pytest

RADACINA = Path(__file__).resolve().parent.parent
LEAN = RADACINA / "lean"
sys.path.insert(0, str(RADACINA / "graf" / "scripts"))
import graf  # noqa: E402

LAKE = shutil.which("lake")
cere_lean = pytest.mark.skipif(LAKE is None, reason="Lean (lake) nu e instalat")


def test_generat_corespunde_codului():
    r = subprocess.run([sys.executable, str(LEAN / "genereaza.py"), "--verifica"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_generatorul_vede_o_schimbare_in_cod(tmp_path, monkeypatch):
    import importlib.util
    spec = importlib.util.spec_from_file_location("genereaza", LEAN / "genereaza.py")
    gen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gen)
    copie = tmp_path / "graf.py"
    copie.write_text(graf.__file__ and Path(graf.__file__).read_text(encoding="utf-8").replace(
        '"asteapta": {"ruleaza", "blocat", "esuat"}', '"asteapta": {"ruleaza", "blocat", "esuat", "aprobat"}'),
        encoding="utf-8")
    monkeypatch.setattr(gen, "GRAF", copie)
    assert gen.text() != (LEAN / "Superboris" / "Generat.lean").read_text(encoding="utf-8")


def _lake(*args, cwd=LEAN, timeout=600):
    return subprocess.run([LAKE, *args], cwd=cwd, capture_output=True, text=True, timeout=timeout)


@cere_lean
def test_lean_compileaza_fara_sorry():
    r = _lake("build")
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-3000:]
    for f in (LEAN / "Superboris").glob("*.lean"):
        text = f.read_text(encoding="utf-8")
        assert "sorry" not in text and "admit" not in text, f.name


def _trece_python(vechi, nou):
    R = graf.Rulare.__new__(graf.Rulare)
    R.lock = threading.RLock()
    R.stare = {"noduri": {"x": {"status": vechi}}}
    R.log = lambda *a, **k: None
    return R.trece("x", nou)


@cere_lean
def test_modelul_lean_calculeaza_ca_runnerul():
    assert _lake("build").returncode == 0
    r = _lake("env", "lean", "Superboris/Diferential.lean")
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    randuri = [l.split(" ") for l in r.stdout.splitlines() if l[:2] in ("P ", "D ")]
    perechi = [x for x in randuri if x[0] == "P"]
    decizii = [x for x in randuri if x[0] == "D"]
    assert len(perechi) == 36 and len(decizii) == 259 * 5
    for _, vechi, nou, rez in perechi:
        assert _trece_python(vechi, nou) == (rez == "true"), (vechi, nou)
    for _, deps, k, rez in decizii:
        lista = deps.split(",") if deps else []
        assert graf.decizie_dependente(lista, None if k == "-" else int(k)) == rez, (lista, k)


@cere_lean
def test_o_tranzitie_nesigura_strica_demonstratia(tmp_path):
    copie = tmp_path / "lean"
    shutil.copytree(LEAN, copie, ignore=shutil.ignore_patterns(".lake"))
    g = copie / "Superboris" / "Generat.lean"
    text = g.read_text(encoding="utf-8")
    assert "  | .asteapta => [.blocat, .esuat, .ruleaza]" in text
    g.write_text(text.replace("  | .asteapta => [.blocat, .esuat, .ruleaza]",
                              "  | .asteapta => [.aprobat, .blocat, .esuat, .ruleaza]"), encoding="utf-8")
    r = _lake("build", cwd=copie)
    iesire = r.stdout + r.stderr
    assert r.returncode != 0 and "- Superboris.Tranzitii" in iesire, iesire[-2000:]  # doar demonstrația tranzițiilor pică
    assert "- Superboris.Cvorum" not in iesire and "- Superboris.Jurnal" not in iesire
