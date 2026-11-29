---
name: modul-python-cu-teste
description: Un modul Python plan.py care planifică sarcini cu dependențe pe resurse
  care lucrează pe rând.
versiune: 1
stare: validat
contract:
  intrari: []
  iesiri:
  - plan.py
  - test_plan.py
scheme:
  plan.py:
    tip: text
  test_plan.py:
    tip: text
politica:
  buget_minute: 30
  risc: mediu
provenienta:
  rulare: bench_plan_py
  dir: ~/Downloads/superboris_pasi_urmatori_2026-11-29/experiment/mem/rulari/plan_py-20261129-202852
  final: '2026-11-29T20:43:45'
  jurnal: 8fd4a2c266d231cbec02dd56b616223eb8b4fb68ec674b1d7691d57951a6ef6d
---

# modul-python-cu-teste

Skill construit de superboris dintr-o rulare reușită. Metoda e independentă de model: rutarea alege agenții la rulare.

## Când se folosește
Un modul Python plan.py care planifică sarcini cu dependențe pe resurse care lucrează pe rând.

## Metoda (graful din `graf.yaml`)
1. `teste_plan` (cod): Scrie test_plan.py cu unittest din biblioteca standard: teste de acceptare pentru plan.py (încă inexistent),
   - verificare: `python3 -m unittest -q test_plan 2>&1 | grep -q "No module named 'plan'"`
2. `plan` (cod): Scrie plan.py după specificația de mai jos, astfel încât test_plan.py să treacă. Nu modifica testele.
   - verificare: `python3 -m unittest -q test_plan`
   - depinde de: teste_plan

## Lecții din rularea de origine
- claude-sonnet: 1

## Exemplul
`exemplu/` are livrabilele rulării de origine: verificările nodurilor trec pe ele (validarea o arată din nou la fiecare promovare).
Fișiere: plan.py, test_plan.py

## Cum se folosește
`graf.py din_competente <dir> modul-python-cu-teste` scrie o rulare nouă din acest graf; se poate compune cu alte skill-uri validate.
