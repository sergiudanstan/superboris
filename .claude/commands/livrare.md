---
description: Livrează ramura curentă a skill-urilor graf/superboris — revizie independentă, apoi merge, instalare, etichetă și arhivă
---

Livrează ramura curentă a acestui repo. Pașii, în ordine:

1. **Pregătire.** Lucrul e comis, versiunea din `superboris/.claude-plugin/plugin.json` a crescut, `docs/ANALIZA.md` spune ce s-a schimbat, ramura e urcată și are PR (draft de la primul commit verde). Orele scrise în jurnal (`docs/JURNAL_*.md`) și în raportul pentru PR se compară, înainte de commit, cu `git log --format='%h %ad' --date=format:%H:%M` și, pentru ieșirile unei rulări, cu `stat -L`: o oră care nu se potrivește se ia din sursă, nu din cap.
2. **Revizie independentă.** Pornește un subagent nou și dă-i doar atât: calea worktree-ului, comanda `git diff origin/main...HEAD` și rolul „inginer senior care revizuiește un PR înainte de merge: caută defecte de corectitudine, curse între fire, regresii, probleme de securitate și cod inutil; pentru fiecare, fișierul, linia și un scenariu concret în care se strică; spune și ce a verificat rulând”. Nu-i da rezumatul tău, motivele schimbării sau ce crezi că e în regulă: un revizor care primește concluzia o confirmă.
3. **Reparații.** Verifică fiecare observație pe cod. Pe cele reale le repari, cu test care pică înainte; pe cele respinse le notezi cu motivul. Orice commit făcut după revizie cere o revizie nouă a diff-ului rezultat: `livrare.py` acceptă doar revizia ultimului commit.
4. **Raportul pe PR.** `gh pr comment <nr> --body-file <fișier>`. Comentariul începe cu `## Revizie independentă`, are pe un rând separat `Revizuit: <sha-ul întreg al ultimului commit>` și cuprinde ce a găsit revizorul la fiecare rundă, ce s-a reparat și ce s-a respins.
5. **Banca de evaluare.** Istoricul comun e cel al copiei instalate, `~/code/superboris/graf/bench/istoric.jsonl` (o bancă rulată din worktree îl primește cu `--istoric`). Dacă are rânduri pentru versiunea din `plugin.json` (`grep -q '"versiune": "<versiune>"' <istoric>`), rulează `python3 -B graf/scripts/graf.py bench compara --istoric <istoric>`. Exit 1 = regresie: release-ul se oprește până o explică utilizatorul, iar explicația lui intră în raportul de pe PR. Exit 2 (nimic de comparat) nu oprește. `bench run` nu e obligatoriu: rulează agenți reali și consumă cotă.
6. **Livrarea.** `uv run --script livrare.py --proba`, apoi `uv run --script livrare.py --zip <folder>` (la utilizatorul acestui repo: `~/Downloads/superboris_v0.2`). Scriptul marchează PR-ul draft ca gata, face merge, aduce copia instalată la zi, pune eticheta pe commit-ul de merge, scrie arhiva și șterge worktree-ul. Dacă se oprește după merge, aceeași comandă (cu același `--zip`), rulată din nou din worktree, termină restul. Scriptul verifică doar că raportul poartă sha-ul ultimului commit; că l-a scris un agent separat ține de pașii 2–4.
7. **Raport.** Spune ce versiune e pe GitHub și ce versiune e instalată local.

**Rezultatul unei rulări** (un folder cu `_graf/`, livrat utilizatorului sau mai departe, nu ramura acestui repo) se livrează doar cu `python3 -B graf/scripts/graf.py responsabilitate <folder>/_graf/graf.yaml` ieșit cu 0. Asta cere un audit complet și o semnătură umană care acoperă fișierele de acum (`graf.py semneaza <graf.yaml> "<nume sau rol>"`). Semnătura o dă omul, nu agentul.

$ARGUMENTS
