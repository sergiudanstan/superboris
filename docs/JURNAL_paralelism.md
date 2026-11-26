# Jurnal de lucru — paralelism în planuri (v0.2.10+10)

Ramura `paralelism-plan`, worktree `~/code/superboris-paralelism`. Fișierul ăsta ține ținta, criteriile, ce e făcut și ce
rămâne. Se actualizează la fiecare pas și se recitește înainte de livrare.

## Ținta

Planurile noi rulează în paralel acolo unde munca se împarte, iar o rulare arată singură cât paralelism a avut.
Concret: plannerul nu mai pune un singur nod `teste` de care atârnă tot, `graf.py valideaza` respinge muchiile
`depinde_de` fără fișier consumat și nodurile care pot rula deodată și scriu același fișier, iar jurnalul și retro-ul
arată lățimea grafului și concurența măsurată.

## De ce (măsurat pe 26.11 din jurnalele a 9 rulări reale)

- Runner-ul e deja paralel (fir pe nod, `max_taburi` 6), dar concurența medie a nodurilor a fost 1,00–1,51.
- În 5 din 6 planuri cu teste, un singur nod `teste` e rădăcina tuturor: 39,7 din 52,6 min de execuție la
  Dashboard_Robot_Paralel. Cauza e regula maker/checker din `graf/templates/planner_extra.md`.
- Planuri lanț (lățime 1 pe fiecare nivel): Dashboard_Robot_Paralel, Quorum_Sensing_LLM, graf_v0_3, graf_v0211.

## Specificația

### S1. Teste pe modul (textul plannerului)

- `planner_extra.md` (regula maker/checker) și `SKILL.md` (principii + secțiunea „Maker / checker”): testele de
  acceptare le scrie câte un nod pe modul, înaintea implementării lui (`teste_<modul>` → `<modul>`). Perechile
  modulelor independente rulează în paralel. Contractul comun stă în brieful fiecărui nod (regula „Contracte”), deci
  perechile pornesc imediat. Un singur nod de teste rămâne corect doar când există un singur modul de implementare.
- Criticii planului (perspectiva din `revizuieste_planul`) primesc și ei regula: un nod de teste de care atârnă
  toate implementările e o serializare.
- `graf_exemplu.yaml` arată forma nouă.

### S2. Poarta deterministă (testul „se poate descrie fără rezultatul celuilalt?”)

Câmp nou, opțional: `intrari` — fișierele produse de alte noduri pe care nodul le citește.

Funcție nouă `probleme_paralelism(noduri, noi=None, exceptii=())` în `graf.py`, fără efecte, care întoarce
`{"erori": [...], "avertismente": [...], "latime": [...]}`:

- **Muchie nejustificată (eroare).** Pentru un nod cu cheia `intrari` și fiecare `d` din `depinde_de` (fără cele din
  `exceptii`): muchia e justificată dacă `intrari ∪ protejat ∪ iesiri` ale nodului se suprapun cu `iesiri` lui `d`.
  Ieșirea comună justifică muchia: e scrierea serializată pe același fișier.
- **Dependența fără `iesiri` (avertisment).** Muchia nu se poate verifica.
- **Nod fără `intrari` cu dependențe (avertisment, un singur rând).** Graf vechi: nu se poate judeca, nu se respinge.
- **Scriere comună în paralel (eroare).** Două noduri neordonate (niciunul nu e strămoșul celuilalt) ale căror
  `iesiri` se suprapun.
- **Graf lanț (avertisment).** Cel puțin 3 noduri și lățimea maximă 1.
- **Suprapunere:** după normalizare (`\` → `/`, fără `./` la început și `/` la sfârșit): egalitate, `fnmatch` într-un
  sens sau în celălalt, ori una e folder-părinte al celeilalte.
- **Domeniul erorilor:** cu `noi` dat, erorile se raportează doar pentru perechile și muchiile care ating un nod
  din `noi`.
- **`latime`:** numărul de noduri pe fiecare nivel (nivel = 1 + nivelul maxim al dependențelor).

Unde se folosește:

- `graf.py valideaza <fragment.yaml>`: ca acum, plus `probleme_paralelism(tot, noi=<fragment>, exceptii={<planner>})`.
  Muchia implicită spre nodul planner nu se judecă. Erorile dau `INVALID` (exit ≠ 0), iar avertismentele se afișează
  cu exit 0.
- `graf.py valideaza <graf.yaml>` (graful principal, nou): `verifica_graf` + `probleme_paralelism(toate)`, cu aceleași
  coduri. Claude îl rulează înainte de `graf.py run`.
- La pornirea execuției (`run_o_data`): evenimentul `forma` în jurnal (lățime, erori, avertismente). Niciodată nu
  oprește rularea, ca grafurile vechi și rulările reluate să meargă ca înainte.

### S3. Măsura în retro

`retro.md` primește rândul de paralelism: lățimea pe nivel, concurența medie și maximă a nodurilor (din intervalele
[primul start, ultimul verdict], cu baleiere exactă, fără eșantionare) și minutele de execuție.

## Criterii de acceptare (fiecare cu proba ei)

| # | Criteriu | Proba |
|---|---|---|
| C1 | Regula maker/checker e „teste pe modul” în `planner_extra.md` și `SKILL.md`; criticii planului o primesc | citire + grep cu șir de control; test pe textul perspectivei |
| C2 | Muchie fără fișier consumat → `INVALID`; cu fișierul în `intrari` → OK | test care pică înainte de cod; perturbarea întoarce rezultatul |
| C3 | Muchie justificată prin `protejat` (maker/checker) și prin ieșire comună → OK | test |
| C4 | Două noduri neordonate cu `iesiri` comune → `INVALID`; legate printr-o muchie → OK; ordonate tranzitiv → OK | test + perturbare |
| C5 | Glob și folder: `tests/test_*.py` acoperă `tests/test_kin.py`, `web/` acoperă `web/index.html` | test |
| C6 | Graf lanț ≥ 3 noduri → avertisment, exit 0; lățimea pe nivel corectă | test |
| C7 | Fragment: muchia implicită spre planner nu e judecată; erorile doar pe nodurile noi | test CLI |
| C8 | Grafurile vechi (fără `intrari`) rulează ca înainte; cele 13 `graf.yaml` reale se încarcă fără excepții | toate testele vechi; scriptul pe copiile celor 13 (nu pe originale) |
| C9 | Evenimentul `forma` apare la pornire; retro-ul arată concurența (2 noduri independente → maximă 2; lanț → 1) | test de rulare cu herdr fals |
| C10 | Documentația (`planner_extra.md`, `SKILL.md`, `graf_exemplu.yaml`) spune exact ce face codul | revizie de consecvență |
| C11 | Versiunea 0.2.10+10 în `plugin.json`, secțiune în `docs/ANALIZA.md`, regulile învățate de pe `main` mutate aici | `livrare.py --proba` |
| C12 | Livrare: revizie independentă pe diff, raport pe PR, merge, tag, release GitHub cu arhiva, copia instalată la zi | `gh release view`, `git -C ~/code/superboris log -1`, testele din copia instalată |

## Stare

### Făcut

- [x] Măsurat profilul celor 9 rulări (scriptul `profil_rulari.py` din scratchpad-ul sesiunii).
- [x] Testele de bază pe `main`: 346 trecute, 1 sărit (cu `python3` → 3.13; vezi mai jos).
- [x] Worktree + ramură `paralelism-plan` din `origin/main` (c295f10).
- [x] Regulile învățate necomise de pe `main` (1 în `reguli_builder.md`, 3 în `reguli_planner.md`, scrise de Meta pe
      26.11 la dexterous_dashboard) aplicate aici; sha256 al fișierelor de pe `main` notat ca să verific la livrare că
      nu s-au schimbat între timp.

### De făcut (în ordine)

1. [ ] Revizia specificației de agenți independenți (3 lentile), apoi specificația corectată.
2. [ ] S2 + S3 în `graf.py`, cu testele întâi (pică înainte, trec după).
3. [ ] S1 în `planner_extra.md`, `SKILL.md`, `graf_exemplu.yaml`.
4. [ ] Verificare: suita întreagă, cele 13 grafuri reale (pe copii), perturbări, consecvența documentației.
5. [ ] Versiunea 0.2.10+10, secțiunea din `docs/ANALIZA.md`.
6. [ ] Commit, push, PR (draft de la primul commit verde).
7. [ ] Revizie independentă (subagent nou, doar diff-ul), reparații, raportul `Revizuit: <sha>` pe PR.
8. [ ] Pe `main`: restaurez cele două fișiere de reguli (după ce verific că sha256 e cel notat), ca `livrare.py` să
       găsească copia instalată curată.
9. [ ] `livrare.py --proba`, apoi `livrare.py --zip ~/Downloads/superboris_v0.2` (cu interpretorul care are pytest).
10. [ ] Release pe GitHub pe eticheta v0.2.10+10, cu arhiva.
11. [ ] Reverificare finală: recitesc fiecare criteriu C1–C12 și scriu dovada lângă el.

### Amânat / decizia utilizatorului

- **Meta-Agentul pe drumul critic** (`meta: mereu` ține nodurile din aval; 0,5–9 min pe muchie, ~22 min la fanuc).
  Variante: `meta: la_probleme` implicit sau Meta asincron cu anularea nodurilor din aval. Nu e în runda asta.
- **Worktree pe nod paralel:** după ce planurile chiar devin late.
- **`python3` din PATH e Homebrew 3.15.2 fără PyYAML** (actualizat pe 25.11, 23:15). `graf.py` nu pornește cu el, iar
  comenzile generate de runner (`python3 graf.py verifica_analiza`, `valideaza`) pică: 8 teste pică cu el, 0 cu 3.13.
  Reparația e în mediul utilizatorului (PyYAML în 3.15 sau ordinea din PATH), deci e decizia lui.
- **PR #22** (altă sesiune, v0.2.10+9, `herdr-oficial`) e deschis. Dacă intră după asta, are nevoie de
  `git merge origin/main` și de versiunea +11.

## Jurnal cronologic

- 2026-11-26 14:46 — worktree creat, regulile învățate aplicate, jurnalul scris.
