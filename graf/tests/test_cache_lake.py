"""0.7.6: `.lake` (cache-ul de build al lui Lean/lake) e cache de unealtă, ca `.mypy_cache` și `.ruff_cache`.

Pe 02.12.2026, analistul rulării de optimizare a rulat suita completă, `tests/test_lean.py` a făcut `lake build`
în `repo/lean/.lake/build/`, iar runner-ul a respins analiza pentru „scriere în afara ieșirilor”: o tură de agent
pierdută pe un artefact de build ignorat de git. Testul pică pe 0.7.5 (`.lake` lipsea din `FARA_RAPORT`).
"""


def _builder(*fisiere):
    def builder(ctx):
        for f in fisiere:
            (ctx.dir / f).parent.mkdir(parents=True, exist_ok=True)
            (ctx.dir / f).write_text("x\n", encoding="utf-8")
    return builder


def test_cache_lake_nu_e_scriere_in_afara_iesirilor(m):
    m.fals.builderi["a"] = _builder("a.txt", "lean/.lake/build/ir/Superboris.c", ".lake/config.olean", "stray.txt")
    m.scrie([{"id": "a", "tip": "mecanic", "brief": "Lucrează la a.", "iesiri": ["a.txt"],
              "verificare": "test -f a.txt", "critic": 1}])
    assert m.run() == 0
    assert [e["fisiere"] for e in m.ev("scriere_in_afara_iesirilor", nod="a")] == [["stray.txt"]]  # sonda: restul se vede
