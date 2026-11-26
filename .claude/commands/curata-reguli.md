---
description: Curăță regulile învățate (graf/templates/reguli_*.md) — contopește ce e înrudit, scoate ce nu mai e de folos, fără să slăbească nicio cerință
---

Regulile învățate intră în fiecare brief; când se înmulțesc, se diluează. Curățarea, în ordine:

1. `uv run --script graf/scripts/graf.py reguli` arată, pe fișier, câte reguli sunt, cât ocupă și care perechi par înrudite (indiciu după cuvinte comune, nu o judecată). Exit 2 înseamnă că un fișier a trecut de 10 reguli sau de ~1500 de tokeni.
2. **Inventarul cerințelor.** Înainte de orice editare, scrie pentru fiecare regulă veche lista cerințelor ei, una pe rând (o regulă lungă are mai multe). Acesta e etalonul.
3. **Propunerea**, într-un worktree: contopește regulile cu același subiect sub un titlu scurt; scoate o regulă doar dacă e dublată de alta, dacă runner-ul o impune acum singur (numește funcția) sau dacă modelele de azi nu mai greșesc acolo (numește rularea care o arată). „Pare evidentă” nu e motiv. Păstrează semnătura `_(cine, data, rularea)_` și adaugă `contopite <data>`.
4. **Verificare independentă, cerință cu cerință.** Un subagent nou primește doar inventarul de la pasul 2 și fișierul nou și răspunde, pentru fiecare cerință: păstrată întocmai / slăbită / lipsă, cu citatul din fișierul nou. Nu primește motivele contopirii.
5. Orice cerință slăbită sau lipsă fără motiv scris se repune. La contopirea din 24.11.2026 (12 → 7) verificarea a găsit două.
6. Testele trec, apoi livrarea obișnuită (`/livrare`), cu inventarul și verdictul verificării în descrierea PR-ului.

$ARGUMENTS
