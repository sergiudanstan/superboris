"""`bench run --repeta N` și pragul de zgomot din `bench compara`."""
import importlib
import json

import pytest

from test_bench import rand, scrie_istoric


@pytest.fixture
def bench(tmp_path, monkeypatch):
    b = importlib.import_module("bench")
    monkeypatch.setattr(b, "ISTORIC", tmp_path / "istoric.jsonl")
    return b


def seria(versiune, accept, minute, sarcina="calc_py"):
    return [rand(versiune, sarcina, accept=a, minute=x) for a, x in zip(accept, minute)]


# ---------- run --repeta ----------
def test_run_repeta_scrie_n_randuri_pe_sarcina(bench, tmp_path, monkeypatch):
    monkeypatch.setenv("HERDR_ENV", "1")
    monkeypatch.setattr(bench, "BENCH", tmp_path / "banca")
    for s in ("a", "b"):
        (tmp_path / "banca" / s).mkdir(parents=True)
        (tmp_path / "banca" / s / "graf.yaml").write_text("x: 1")
        (tmp_path / "banca" / s / "accept.py").write_text("")
    apeluri = []

    def fals(graf, sarcina, baza, **kw):
        apeluri.append(sarcina)
        return rand("9.9.9", sarcina)

    assert bench.run(None, istoric=tmp_path / "i.jsonl", repeta=3, ruleaza_fn=fals) == 0
    assert apeluri == ["a"] * 3 + ["b"] * 3
    assert len((tmp_path / "i.jsonl").read_text().splitlines()) == 6


def test_run_fara_repeta_ruleaza_o_data(bench, tmp_path, monkeypatch):
    monkeypatch.setenv("HERDR_ENV", "1")
    monkeypatch.setattr(bench, "BENCH", tmp_path / "banca")
    (tmp_path / "banca" / "a").mkdir(parents=True)
    (tmp_path / "banca" / "a" / "graf.yaml").write_text("x: 1")
    (tmp_path / "banca" / "a" / "accept.py").write_text("")
    n = []
    assert bench.run(None, istoric=tmp_path / "i.jsonl", ruleaza_fn=lambda *a, **k: n.append(1) or rand("9.9.9", "a")) == 0
    assert len(n) == 1


def test_repeta_invalid_e_refuzat(bench):
    assert "--repeta" in str(bench.main(["run", "--repeta", "0"]))
    assert "--repeta" in str(bench.main(["run", "--repeta", "abc"]))


# ---------- pragul de zgomot la acceptare ----------
def test_o_singura_rulare_pastreaza_comportamentul_vechi(bench):
    scrie_istoric(bench.ISTORIC, [rand("1.0.0", "s"), rand("1.0.1", "s", accept=False)])
    assert bench.main(["compara"]) == 1


def test_zgomotul_unei_rulari_din_trei_nu_e_regresie(bench, capsys):
    scrie_istoric(bench.ISTORIC, seria("1.0.0", [1, 1, 1], [2, 2, 2]) + seria("1.0.1", [1, 1, 0], [2, 2, 2]))
    assert bench.main(["compara"]) == 0          # 3/3 -> 2/3: o rulare căzută e în zgomot
    assert "REGRESIE" not in capsys.readouterr().out


def test_scaderea_clara_de_acceptare_cu_repetari_e_regresie(bench, capsys):
    scrie_istoric(bench.ISTORIC, seria("1.0.0", [1, 1, 1], [2, 2, 2]) + seria("1.0.1", [1, 0, 0], [2, 2, 2]))
    assert bench.main(["compara"]) == 1          # 3/3 -> 1/3
    assert "acceptare" in capsys.readouterr().out


def test_scadere_mare_dar_cu_rata_noua_peste_jumatate_nu_e_regresie(bench):
    scrie_istoric(bench.ISTORIC, seria("1.0.0", [1] * 5, [2] * 5) + seria("1.0.1", [1, 1, 1, 0, 0], [2] * 5))
    assert bench.main(["compara"]) == 0          # 5/5 -> 3/5: scădere 0,4 > 0,2, dar noua rată 0,6 >= 0,5
    scrie_istoric(bench.ISTORIC, seria("1.0.0", [1] * 5, [2] * 5) + seria("1.0.1", [1, 1, 0, 0, 0], [2] * 5))
    assert bench.main(["compara"]) == 1          # 5/5 -> 2/5


def test_scaderea_de_o_rulare_cu_rata_sub_jumatate_nu_depaseste_zgomotul(bench):
    # 2/4 -> 1/4: scăderea 0,25 nu depășește 1/n_min = 0,25
    scrie_istoric(bench.ISTORIC, seria("1.0.0", [1, 1, 0, 0], [2] * 4) + seria("1.0.1", [1, 0, 0, 0], [2] * 4))
    assert bench.main(["compara"]) == 0


# ---------- timp: mediana ȘI cuartilele ----------
def test_timp_cu_mediana_mare_dar_cuartile_suprapuse_nu_e_regresie(bench, capsys):
    scrie_istoric(bench.ISTORIC, seria("1.0.0", [1] * 5, [1, 2, 3, 4, 5]) + seria("1.0.1", [1] * 5, [1, 2, 5, 6, 7]))
    assert bench.main(["compara"]) == 0          # mediana 3 -> 5 (+67%), dar Q1 nou (2) < Q3 vechi (4)
    assert "REGRESIE" not in capsys.readouterr().out


def test_timp_cu_mediana_mare_si_cuartile_separate_e_regresie(bench):
    scrie_istoric(bench.ISTORIC, seria("1.0.0", [1] * 5, [2.0, 2.1, 2.2, 2.3, 2.4]) + seria("1.0.1", [1] * 5, [4.0, 4.1, 4.2, 4.3, 4.4]))
    assert bench.main(["compara"]) == 1


def test_timp_cu_n_mic_pastreaza_pragul_vechi_si_scrie_n_mic(bench, capsys):
    scrie_istoric(bench.ISTORIC, seria("1.0.0", [1, 1], [2.0, 2.0]) + seria("1.0.1", [1, 1], [4.0, 4.0]))
    assert bench.main(["compara"]) == 1
    out = capsys.readouterr().out
    assert "n mic" in out


def test_tabelul_arata_n_si_dispersia(bench, capsys):
    scrie_istoric(bench.ISTORIC, seria("1.0.0", [1] * 4, [1, 2, 3, 4]) + seria("1.0.1", [1] * 4, [1, 2, 3, 4]))
    bench.main(["compara"])
    out = capsys.readouterr().out
    assert "IQR" in out and "4 / 4" in out


# ---------- control nul ----------
def test_aceeasi_versiune_comparata_cu_ea_insasi_nu_da_regresie(bench, capsys):
    seria_ = seria("1.0.0", [1, 0, 1, 1, 0], [2, 5, 3, 9, 4])
    scrie_istoric(bench.ISTORIC, seria_ + [dict(r, versiune="1.0.1") for r in seria_])
    assert bench.main(["compara"]) == 0
    assert "Fără regresie" in capsys.readouterr().out
    assert bench.analiza(seria_, seria_)[1] == []
