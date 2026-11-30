"""Implicitul unei rulări fără chei: aprobarea oprește, ieșirile stricte resping, sandbox-ul e pornit,
memoria episodic nu mătură ~/Downloads."""
import json
import os
import subprocess
import sys
from pathlib import Path

import yaml

import competente
import graf


def test_cheia_lipsa_opreste_pentru_aprobare_si_porneste_garzile(m):
    """Un graf scris de mână nu oprește singur: oprirea e la revizia planului sau la fragmentul unui planner.
    Cheile lipsă tot pornesc gărzile, iar revizia planului iese cu 3."""
    m.gfile.write_text(yaml.safe_dump({
        "rulare": {"nume": "t", "dir": str(m.dir), "echipa": [], "revizie_plan": True, "meta": "niciodata",
                   "sarcina": "Scrie a.txt."},
        "noduri": [{"id": "a", "tip": "mecanic", "brief": "x", "iesiri": ["a.txt"],
                    "verificare": "test -f a.txt", "critic": 0}]}), encoding="utf-8")
    R = graf.Rulare(m.gfile)
    assert R.aprobare is True and R.iesiri_stricte is True and R.sandbox is True and R.izolare == "niciuna"
    assert R.memorie_scope == "proiect"
    assert m.run() == 3
    assert m.ev("asteapta_aprobare")


def test_scrierea_in_afara_iesirilor_e_respinsa_fara_sa_ceri_garda(m):
    m.scrie([{"id": "a", "tip": "mecanic", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "critic": 0,
              "verificare": "test -f a.txt", "max_iter": 1}])
    g = yaml.safe_load(m.gfile.read_text(encoding="utf-8"))
    del g["rulare"]["iesiri_stricte"]  # cheia lipsă e implicitul: respinge
    m.gfile.write_text(yaml.safe_dump(g, allow_unicode=True, sort_keys=False), encoding="utf-8")

    def scrie(ctx):
        (ctx.dir / "a.txt").write_text("ok\n")
        (ctx.dir / "alt.txt").write_text("x\n")

    m.fals.builderi["a"] = scrie
    assert m.run() == 2
    assert m.ev("scriere_in_afara_respinsa", nod="a")


def test_memoria_implicita_nu_citeste_un_proiect_vecin(tmp_path, monkeypatch):
    monkeypatch.delenv("SUPERBORIS_RULARI", raising=False)
    vecin = tmp_path / "altul"
    gd = vecin / "_graf"
    gd.mkdir(parents=True)
    (gd / "stare.json").write_text(json.dumps({"sarcina": "raport de consum energetic lunar",
                                              "noduri": {"a": {"status": "esuat", "cauza": "max_iter"}},
                                              "final": "2026-11-20T10:00:00"}), encoding="utf-8")
    assert competente.episoade("raport de consum energetic lunar") == []
    assert competente.radacini_rulari(tmp_path / "proiectul-meu") == [tmp_path / "proiectul-meu"]
    # folderul proiectului e chiar rădăcina: `_graf` stă în el, nu cu un nivel mai jos
    proiect = tmp_path / "proiectul-meu"
    (proiect / "_graf").mkdir(parents=True)
    (proiect / "_graf" / "stare.json").write_text(json.dumps({
        "sarcina": "raport de consum energetic lunar",
        "noduri": {"a": {"status": "esuat", "cauza": "max_iter"}},
        "final": "2026-11-20T10:00:00"}), encoding="utf-8")
    gasit = competente.episoade("raport de consum energetic lunar",
                                radacini=competente.radacini_rulari(proiect))
    assert [p.parent.name for _, p, _ in gasit] == ["proiectul-meu"]
    assert competente.lacune() == []


def test_lacune_din_folderul_curent_vede_rulariile_lui(tmp_path, monkeypatch):
    """`graf.py lacune` fără argumente citește folderul curent, nu discul întreg și nu nimic."""
    monkeypatch.delenv("SUPERBORIS_RULARI", raising=False)
    stare = json.dumps({"sarcina": "raport de consum energetic lunar",
                        "noduri": {"a": {"status": "esuat", "cauza": "max_iter"}},
                        "final": "2026-11-20T10:00:00"})
    for nume in ("una", "doua"):
        gd = tmp_path / nume / "_graf"
        gd.mkdir(parents=True)
        (gd / "stare.json").write_text(stare, encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k != "SUPERBORIS_RULARI"}
    r = subprocess.run([sys.executable, "-B", str(Path(graf.__file__)), "lacune"],
                       cwd=tmp_path, env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert "competenta_lipsa" in r.stdout
    assert competente.radacini_rulari(global_=True) == [Path.home() / "Downloads"]
    assert competente.scope_memorie(True) == "proiect" and competente.scope_memorie("global") == "global"
    assert competente.scope_memorie(False) is None
