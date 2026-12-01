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


import pytest  # noqa: E402


def nd(i, **kw):
    return {"id": i, "tip": "mecanic", "brief": f"Lucrează la {i}.", "iesiri": [f"{i}.txt"],
            "verificare": f"test -f {i}.txt", "critic": 0, **kw}


def test_meta_nu_sterge_un_nod_in_coordonare_in_alt_fir(m):
    """Un nod în `coordonare` are firul lui viu: ștergerea lui de către Meta (declanșat de alt nod) dădea KeyError."""
    m.scrie([nd("a"), nd("b")])
    R = graf.Rulare(m.gfile)
    R.stare["noduri"]["a"]["status"] = "coordonare"
    with pytest.raises(ValueError, match="sterge"):
        R.aplica_meta([{"actiune": "sterge", "nod": "a"}], "b")
    assert "a" in R.stare["noduri"]


def test_trece_pe_un_nod_sters_nu_arunca(m):
    m.scrie([nd("a")])
    R = graf.Rulare(m.gfile)
    R.stare["noduri"].pop("a")
    assert R.trece("a", "esuat") is False


@pytest.mark.parametrize("camp,val,asteptat", [("depinde_de", "a", ["a"]), ("depinde_de", None, []),
                                               ("agenti", None, [])])
def test_depinde_de_si_agenti_scrise_ca_sir_sau_null(m, camp, val, asteptat):
    """`depinde_de: a` (șir) se itera literă cu literă, iar `null` dădea TypeError neprins."""
    m.scrie([nd("a"), nd("b", **{camp: val})])
    R = graf.Rulare(m.gfile)
    R.verifica_graf(R.noduri)
    assert R.noduri["b"][camp] == asteptat


@pytest.mark.parametrize("absolut", [False, True])
def test_protejat_cu_cale_absoluta(m, absolut):
    """`protejat` cu cale absolută dădea NotImplementedError în `Path.glob`, iar nodul pica înainte de builder."""
    (m.dir / "tests").mkdir()
    (m.dir / "tests" / "t.py").write_text("x\n", encoding="utf-8")
    m.scrie([nd("a")])
    R = graf.Rulare(m.gfile)
    g = str(m.dir / "tests" / "t.py") if absolut else "tests/t.py"
    assert list(R.instantaneu({"id": "a", "protejat": [g]})) == ["tests/t.py"]


import audit  # noqa: E402
import verificare  # noqa: E402


def test_auto_fara_sarcina_nu_porneste_nimic(m):
    """`auto --fara-aprobare` dădea IndexError, iar `auto ""` pornea o rulare reală cu sarcina goală."""
    for argv in (["auto", "--fara-aprobare"], ["auto", "  "]):
        cod = m.cli(*argv)
        assert isinstance(cod, str) and "lipsește sarcina" in cod


def test_mutanti_fisiere_scris_ca_sir(m):
    """`mutanti: {fisiere: a.py}` se itera literă cu literă: zero mutanți, nodul trecea nemăsurat."""
    (m.dir / "a.py").write_text("def f(x):\n    return x + 1\n", encoding="utf-8")
    m.scrie([nd("a", iesiri=["a.py"], verificare="python3 -c \"import a; assert a.f(1) == 2\"")])
    R = graf.Rulare(m.gfile)
    rez = verificare.mutanti(R, R.noduri["a"], {"prag": 0.8, "max": 10, "fisiere": "a.py"})
    assert rez["fisiere"] == ["a.py"] and rez["total"] > 0


def test_iesiri_numite_sare_folderul_scris_fara_slash(m):
    (m.dir / "web").mkdir()
    m.scrie([nd("a", iesiri=["web", ".", "a.txt"])])
    R = graf.Rulare(m.gfile)
    assert audit.iesiri_numite(R, R.noduri["a"]) == ["a.txt"]


def test_contributii_json_stricat_nu_opreste_responsabilitatea(m):
    m.scrie([nd("a")])
    def scrie(ctx):
        (ctx.dir / "a.txt").write_text("x\n", encoding="utf-8")
    m.fals.builderi["a"] = scrie
    assert m.run() == 0
    for continut in ('{"a.txt": "claude"}', '[{"fisier": "a.txt"}]', "[{"):
        (m.gd / "contributii.json").write_text(continut, encoding="utf-8")
        audit.construieste_responsabilitate(m.R)


def test_cota_resets_in_30_mins(m):
    m.scrie([nd("a")])
    R = graf.Rulare(m.gfile)
    import datetime as dt
    R.marcheaza_epuizat("claude", "usage limit " + "reached, resets in 30 mins")
    pana = dt.datetime.fromisoformat(R.sa["claude"]["epuizat_pana"])
    assert dt.timedelta(minutes=25) < pana - dt.datetime.now() < dt.timedelta(minutes=35)
