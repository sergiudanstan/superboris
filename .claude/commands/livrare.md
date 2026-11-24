---
description: Livrează ramura curentă a skill-urilor graf/superboris — revizie independentă, apoi merge, instalare, etichetă și arhivă
---

Livrează ramura curentă a acestui repo. Pașii, în ordine:

1. **Pregătire.** Lucrul e comis, versiunea din `superboris/.claude-plugin/plugin.json` a crescut, `docs/ANALIZA.md` spune ce s-a schimbat, ramura e urcată și are PR (draft de la primul commit verde).
2. **Revizie independentă.** Pornește un subagent nou și dă-i doar atât: calea worktree-ului, comanda `git diff origin/main...HEAD` și rolul „inginer senior care revizuiește un PR înainte de merge: caută defecte de corectitudine, curse între fire, regresii, probleme de securitate și cod inutil; pentru fiecare, fișierul, linia și un scenariu concret în care se strică; spune și ce a verificat rulând”. Nu-i da rezumatul tău, motivele schimbării sau ce crezi că e în regulă: un revizor care primește concluzia o confirmă.
3. **Reparații.** Verifică fiecare observație pe cod. Pe cele reale le repari, cu test care pică înainte; pe cele respinse le notezi cu motivul. După reparații care schimbă logica, revizia se repetă pe diff-ul nou.
4. **Raportul pe PR.** `gh pr comment <nr> --body-file <fișier>`; comentariul începe cu `## Revizie independentă` și cuprinde ce a găsit revizorul, ce s-a reparat și ce s-a respins. Se scrie după ultimul commit: `livrare.py` refuză o revizie mai veche decât codul.
5. **Livrarea.** `python3 livrare.py --proba`, apoi `python3 livrare.py --zip <folder>` (la utilizatorul acestui repo: `~/Downloads/superboris_v0.2`). Scriptul face merge, aduce copia instalată la zi, pune eticheta, scrie arhiva și șterge worktree-ul.
6. **Raport.** Spune ce versiune e pe GitHub și ce versiune e instalată local.

$ARGUMENTS
