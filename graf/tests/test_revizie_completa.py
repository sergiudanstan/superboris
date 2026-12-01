"""Bug-uri găsite la revizia completă din 01.12.2026, fiecare cu testul care pica înainte de reparație."""
import graf
from mostre import CERINTE


def test_comentariu_shell_in_blocul_de_cod_nu_inchide_cerinta():
    """`# …` dintr-un bloc de cod al câmpului „Verificare” închidea blocul R1: câmpurile de după se pierdeau."""
    linie = "- Verificare: suită de teste: `python3 -m pytest -q test_calc.py | tail -1` arată „passed”"
    assert linie in CERINTE
    cod = "- Verificare:\n```bash\n# rulează testele\npython3 -m pytest -q test_calc.py\n```"
    assert graf.probleme_analiza(CERINTE.replace(linie, cod, 1), "cerinte") == []


import bench  # noqa: E402  (graf/scripts e pe sys.path în suită)


def test_bench_timpul_nu_compara_o_rulare_picata():
    """O rulare tăiată de cotă (respinsă) nu intră în timpul median: altfel „REGRESIE” falsă la timp."""
    vechi = [{"sarcina": "s", "minute": 10, "accept": True, "iteratii": {"a": 1}}]
    nou = [{"sarcina": "s", "minute": 40, "accept": False, "iteratii": {"a": 1}}]
    _, regresii, _ = bench.analiza(vechi, nou)
    assert not any("timpul median" in r for r in regresii)
    assert any("acceptare" in r for r in regresii)


def test_bench_istoric_cu_rand_trunchiat(tmp_path):
    p = tmp_path / "istoric.jsonl"
    p.write_text('{"versiune": "0.1", "sarcina": "s", "minute": 1, "accept": true}\n{"versiune":"0.2","sa', encoding="utf-8")
    assert [r["versiune"] for r in bench.citeste_istoric(p)] == ["0.1"]
