"""Auditorul de la final are mereu un agent (0.7.5). Auditorul ia lanțul `judecata` fără builderii rulării. În rularea
five-bar din 02.12.2026 builderii au fost `claude` și `claude-sonnet`, adică tot lanțul `judecata`, iar evenimentul
`auditor` a ieșit cu `agent: None`. Lanțul `judecata` trebuie să aibă cel puțin un agent pe care niciun lanț de
builder nu-l conține."""
from pathlib import Path

import yaml

CFG = yaml.safe_load((Path(__file__).resolve().parent.parent / "agenti.yaml").read_text(encoding="utf-8"))


def test_judecata_are_un_agent_care_nu_construieste():
    builderi = {a for t in ("mecanic", "cod", "continut") for a in CFG["rutare"][t]}
    ramasi = [a for a in CFG["rutare"]["judecata"] if a not in builderi]
    assert ramasi, f"lanțul judecata {CFG['rutare']['judecata']} e acoperit de builderi {sorted(builderi)}"
    assert all(a in CFG["agenti"] for a in ramasi)


def test_auditorul_gaseste_agent_cand_builderii_acopera_inceputul_lantului(m):
    m.agenti(rutare={"judecata": ["slab", "jude"]})

    def builder(ctx):
        (ctx.dir / "out.txt").write_text("TRECE\n", encoding="utf-8")
    m.fals.builderi["a"] = builder
    m.scrie([{"id": "a", "tip": "mecanic", "brief": "Lucrează.", "iesiri": ["out.txt"],
              "verificare": "grep -qx TRECE out.txt", "critic": 0}], auditor=True)
    m.run()
    au = m.ev("auditor", nod="_audit")
    assert au and au[-1]["agent"] == "jude"  # `slab` a construit, deci auditează `jude`
