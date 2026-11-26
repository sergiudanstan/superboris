# Jurnal de lucru — învățare recursivă (Claude Code + superboris)

Ramura `invatare-recursiva`, worktree `~/code/superboris-invatare`, pornită din `origin/main` e34b025 (0.2.19).
Orele din cronologie sunt citite cu `date` sau din commit-uri.

## Ținta

Sesiunile mele Claude Code și rulările superboris învață recursiv:
1. fiecare corectură a utilizatorului și fiecare greșeală proprie devine o lecție, în locul potrivit;
2. o lecție care se repetă urcă pe o scară de mecanisme tot mai stricte (text → pas într-o procedură → hook sau test),
   cu acordul utilizatorului pentru treptele 2 și 3;
3. sistemul își măsoară lecțiile și se curăță;
4. procedura de învățare primește la rândul ei lecții despre ea însăși.

**Decizii ale utilizatorului (26.11, 17:40):**
- un singur sistem, și pentru sesiunile mele, și pentru superboris;
- învăț și din greșelile mele, nu doar din corecturi;
- lecțiile le scriu singur, iar hook-urile și testele de escaladare doar cu acordul lui.

**De ce „recursiv”:** pe 26.11 regula scrisă „paralelizează ce e independent” exista, dar n-a ținut. Concurența a rămas
1,00–1,51 până când regula a devenit poartă în cod. O lecție scrisă care se încalcă din nou e semnalul că trebuie urcată
la un mecanism, nu rescrisă.

## Specificația

Toată partea nouă stă în `invatare/`, în repo-ul superboris, și folosește doar biblioteca standard Python. Merge cu
orice `python3`, inclusiv 3.15 fără pachete, identic pe macOS și Windows.

### V1. Registrul (`invatare/invatare.py`, modul + CLI)

- **Locul:** `~/.claude/invatare/registru.jsonl`, schimbabil cu `INVATARE_DIR` (pentru teste). E stare de rulare și nu
  se comite.
- **Forma: un jurnal de evenimente, doar cu adăugare.** O linie JSON sub 4 KB, scrisă sub lacăt de fișier (`fcntl` pe
  POSIX, `msvcrt` pe Windows), pentru că mai multe sesiuni scriu deodată. Starea se calculează plierea evenimentelor;
  nu există un al doilea fișier care să se poată desincroniza.
- **Evenimentele:**
  - `adauga` {id, text, unde, fisier, tip: corectura|greseala|rulare, sursa, nivel: 1};
  - `incalcare` {id, dovada, sursa};
  - `propunere` {id, nivel_tinta, mecanism};
  - `escaladare` {id, nivel, mecanism: calea};
  - `retrage` {id, motiv};
  - `contopire` {ids, id_nou}.
- **Id-uri și ancore:** id-urile sunt `L1`, `L2`… În fișierul-destinație, rândul lecției se încheie cu ancora invizibilă
  `<!-- Lnn -->`, ca lecția să poată fi găsită.
- **Destinații (`--unde`):**
  - `global` → `~/CLAUDE.md`, secțiunea `#lessons` (rând nou „- text <!-- Lnn -->”; calea se schimbă cu
    `INVATARE_CLAUDE_MD`);
  - `proiect` → `CLAUDE.md` din rădăcina repo-ului curent, secțiunea „## Lecții”. Dacă fișierul sau secțiunea lipsește,
    se refuză cu un mesaj clar;
  - `memorie` → fișier nou în directorul de memorie al proiectului (din `--memorie <dir>` sau calculat din cwd:
    `~/.claude/projects/<cwd cu „/” → „-”>/memory`), cu frontmatter (`name`, `description`, `metadata.type: feedback`),
    plus rândul de index în `MEMORY.md`;
  - `superboris:<rol>` → `graf/templates/reguli_<rol>.md` din skill-ul instalat (`~/.claude/skills/graf` sau `--skill`),
    cu semnătura `_(claude, data, sursa)_`;
  - `invatare` → `invatare/SKILL.md`, secțiunea „## Lecții despre învățare”. Asta e recursivitatea: procedura își scrie
    singură lecțiile.
- **Potrivirea (`potriveste <text>`):**
  - se caută lecțiile active asemănătoare, cu aceeași euristică precum `graf.py reguli`: cuvinte de cel puțin 5 litere,
    fără diacritice, iar o pereche e asemănătoare de la 4 cuvinte comune sau Jaccard ≥ 0,5;
  - `adauga` refuză să scrie peste o candidată fără `--nou`. Decizia e a lui Claude: lecție nouă sau `incalcare <id>`.
- **Escaladarea:**
  - a doua încălcare a unei lecții de nivel 1 o trece în „de_escaladat”;
  - nivelul 2 e un pas obligatoriu într-un skill sau într-o procedură, nivelul 3 un hook sau un test (mecanism determinist);
  - o încălcare la nivelul 3 înseamnă că mecanismul are o gaură și trece lecția în „de_reparat”;
  - `escaladeaza <id> --nivel N --mecanism <cale>` se înregistrează doar după acordul utilizatorului.
- **Curățarea (`curata`)** dă candidatele, fără să schimbe nimic: perechi asemănătoare, lecții fără încălcări de peste 90
  de zile, `#lessons` peste 10 rânduri (regula utilizatorului) și reguli superboris peste 10 pe fișier. Contopirea o face
  Claude, cu inventarul cerințelor și verificarea independentă din `/curata-reguli`.
- **Statisticile (`stare`):**
  - lecțiile pe nivel și pe destinație, rata de încălcare pe nivel, lista de escaladat și de reparat, ultimele 5 evenimente;
  - o rată mare de încălcare la nivelul 1 devine o propunere de lecție `invatare`, adică procedura se schimbă.

### V2. Hook-ul `Stop` (`invatare/hook_stop.py`)

- **Intrarea** (pe stdin, după documentația oficială code.claude.com/docs/en/hooks.md): `session_id`, `transcript_path`,
  `cwd`, `permission_mode`, `hook_event_name`, `stop_hook_active`, `last_assistant_message`. `Stop` rulează doar pentru
  agentul principal (subagenții au `SubagentStop`, deci workflow-urile nu-l declanșează) și nu rulează la o întrerupere a
  utilizatorului: întreruperea se vede în transcript la următorul `Stop`. Claude Code are oricum o limită de 8 continuări
  la rând din hook-uri `Stop`.
- **Iese 0, fără nimic, când:**
  - `stop_hook_active` e adevărat;
  - există fișierul `~/.claude/invatare/oprit` (întrerupătorul);
  - transcriptul lipsește;
  - apare orice excepție (fail-open: un hook stricat nu are voie să încurce o sesiune).
- **Ce citește:** liniile transcriptului de la ultimul offset procesat. Starea pe sesiune stă în
  `~/.claude/invatare/sesiuni/<session_id>.json`: offsetul, numărul de blocări și ora ultimei blocări.
- **Semnalele:**
  - **corecturi ale utilizatorului**, doar din mesaje scrise de om. Se exclud `tool_result`, `<system-reminder>`,
    `<task-notification>`, `<cross-session-message>`, `<agent-message>`, `[SYSTEM NOTIFICATION`, `<pasted_content>`;
    filtrul refolosește `curata()` din `superboris_hook.py`, dacă se poate importa. Markerii, în RO și EN, fără diacritice:
    „gresit”, „nu e bine”, „nu e corect”, „nu asa”, „am mai zis”, „ti-am zis”, „de ce ai”, „iar ai”, „ai uitat”,
    „wrong”, „that's not”, „i told you”, „you forgot”, „why did you”. Se adaugă întreruperea `[Request interrupted by user`;
  - **greșeli proprii** în textul asistentului: „greșeala mea”, „am greșit”, „corectură:”, „my mistake”, „i was wrong”;
  - **acțiuni refuzate**: un `tool_result` cu „Permission for this action was denied” sau „denied by the Claude Code auto
    mode classifier”;
  - erorile obișnuite de unelte (exit 1) **nu** sunt semnale: sunt prea dese.
- **Cu semnale noi:**
  - se tipărește `{"decision": "block", "reason": "…"}`. Motivul conține cel mult 5 semnale, citate în câte cel mult 160 de
    caractere, și instrucțiunea: „Fă retro-ul de învățare după `~/.claude/skills/invatare/SKILL.md` (pașii «Retro»),
    apoi încheie.”;
  - se salvează offsetul la sfârșitul transcriptului și se numără blocarea.
- **Limite:** cel mult 3 blocări pe sesiune; după aceea doar `systemMessage` „lecții nescrise: /invatare”. Nicio blocare
  la mai puțin de 5 minute după cea dinainte.

### V3. Hook-ul `SessionStart` (`invatare/hook_start.py`)

- **Ce injectează:** un `hookSpecificOutput.additionalContext` scurt (cel mult 1200 de caractere; limita oficială e
  10.000), doar dacă e ceva de făcut. Hook-ul rulează și la reluare și la fork, deci mesajul e o stare, nu un cumul:
  - lecții de escaladat sau de reparat (id, textul scurt, numărul de încălcări);
  - o curățare datorată;
  - propuneri în așteptare.
- **Altfel:** nimic. Orice excepție duce la ieșire 0, fără nimic.

### V4. Skill-ul `invatare` (`invatare/SKILL.md`, legat în `~/.claude/skills/invatare`)

- **Retro** (la blocarea hook-ului sau la `/invatare`). Pentru fiecare semnal:
  - e o greșeală reală? se generalizează?
  - `potriveste`, apoi `incalcare` sau `adauga`, cu destinația aleasă după reguli:
    - global = ar ajuta și la alte sarcini;
    - proiect = ține de repo;
    - memorie = un fapt despre utilizator, proiect sau client;
    - superboris = despre rulări;
    - invatare = despre procedura de învățare.
  - se formulează eșecul general, nu incidentul (regula existentă din `~/CLAUDE.md`);
  - un semnal fals nu dă nicio lecție.
- **Escaladarea:**
  - propunerea către utilizator spune ce mecanism, unde și cum se verifică;
  - după „da”: implementarea, testul care pică înainte, apoi `escaladeaza`.
- **Curățarea:** procedura cu inventarul cerințelor și verificarea independentă, preluată din `/curata-reguli`.
- **„## Lecții despre învățare”:** destinația `invatare`.

### V5. Superboris (`graf.py`, `aplica_meta`, acțiunea `sablon`)

- **Înainte să adauge regula Meta în `reguli_<rol>.md`:** se apelează `potriveste` pe regulile din fișierul acela.
  - Dacă o regulă asemănătoare există, regula nouă nu se adaugă. Se înregistrează `incalcare` pe cea veche, cu dovada
    „motivul Meta + rularea”.
  - Altfel, regula se adaugă ca azi și se înregistrează `adauga` (tip `rulare`).
- **Fără modulul `invatare`** (importul eșuează): comportamentul rămâne exact cel de azi.

### V6. Instalarea

- **`install.sh`:**
  - leagă `invatare/` ca skill;
  - înregistrează în `~/.claude/settings.json` hook-urile `Stop` și `SessionStart`, idempotent, cu copie de siguranță,
    ca la hook-ul superboris;
  - nu atinge hook-urile existente.
- **Pe Mac, după livrare,** rulez `install.sh`, ceea ce schimbă `~/.claude/settings.json`. E aprobat prin cererea
  utilizatorului.
- **`~/CLAUDE.md`** (secțiunea „Self-Learning”): regula se actualizează. Lecțiile se scriu și din greșelile proprii, prin
  `invatare.py`; escaladarea la hook sau test se face cu acordul utilizatorului. E fișierul utilizatorului, așa că se
  schimbă la livrare și se spune.

### Ce nu face

- Nu reantrenează modelul. Învățarea stă în fișierele încărcate la fiecare sesiune (`CLAUDE.md`, memoria, skill-urile,
  regulile superboris).
- Hook-ul nu judecă și nu face apeluri la modele; doar semnalează. Judecata e a lui Claude, în sesiune, cu contextul
  întreg și fără consum în plus.
- Nu se bazează pe `autoDreamEnabled`: setarea există în schema `settings.json`, dar nu e documentată oficial
  (verificat pe 26.11 în code.claude.com/docs: memory, settings-reference). Nu se pornește și nu se presupune ce face.
  Memoria automată oficială (implicit pornită) rămâne cum e; `curata` doar propune candidații de contopire.

## Criterii de acceptare

| # | Criteriu | Proba |
|---|---|---|
| I1 | `adauga` scrie rândul cu ancora în locul corect al fiecărei destinații (global, proiect, memorie + index, superboris, invatare); registrul primește evenimentul; restul fișierului rămâne neatins | teste pe copii |
| I2 | Potrivire: o lecție asemănătoare apare candidată, una diferită nu; `incalcare` numără; a 2-a încălcare la nivelul 1 → de_escaladat; o încălcare la nivelul 3 → de_reparat; `adauga` refuză peste o candidată fără `--nou` | teste |
| I3 | 20 de procese care adaugă deodată → 20 de evenimente valide, cu id-uri unice | test cu procese |
| I4 | Hook-ul `Stop` blochează pe transcripte sintetice cu corectură RO/EN, întrerupere, greșeală proprie sau refuz; nu blochează fără semnale, cu `stop_hook_active`, cu întrerupătorul, pe semnale deja procesate sau după 3 blocări; o excepție dă exit 0; mesajele generate de sistem nu sunt corecturi | teste |
| I5 | `SessionStart` arată ce e de escaladat; fără nimic de făcut nu tipărește nimic | teste |
| I6 | Superboris: o regulă Meta asemănătoare nu se dublează și dă o încălcare; o regulă nouă se adaugă și se înregistrează; fără modul, ca azi | teste de rulare cu herdr fals |
| I7 | `install.sh` e idempotent: a doua rulare nu schimbă nimic, iar hook-urile existente rămân | test pe un HOME temporar |
| I8 | Pe o copie a transcriptului real al acestei sesiuni, hook-ul găsește semnalele cunoscute (de exemplu „Corectură:” și refuzul force-push din 26.11) | probă pe date reale |
| I9 | Suita pe 3.15, 3.13 și 3.14; versiunea liberă; livrarea; după instalare, un `Stop` simulat pe o copie de transcript dă rezultatul așteptat pe mașina utilizatorului | rulat |

## Stare

### Făcut

- [x] Deciziile utilizatorului (unde, autonomie) și formatul hook-urilor (skill-ul oficial `update-config`).
- [x] Worktree + ramură din `origin/main` e34b025 (0.2.19); suita de bază: 575 trecute, 1 sărit.

### De făcut

1. [~] Documentația oficială citită (hook-uri, memorie; `autoDreamEnabled` nedocumentat). Revizia specificației urmează.
2. [ ] Implementarea (V1–V6), cu testele întâi.
3. [ ] Verificarea: suitele, transcriptul real (I8), perturbări.
4. [ ] Versiunea, CHANGELOG, ANALIZA; revizia pe diff; livrarea; release; `install.sh` pe Mac; `~/CLAUDE.md`; proba I9.

## Jurnal cronologic

- 2026-11-26 17:40 — deciziile utilizatorului: ambele locuri, și din greșelile proprii, escaladarea cu acordul lui.
- 2026-11-26 17:44 — worktree `invatare-recursiva` din e34b025; suita de bază 575/1.
- 2026-11-26 17:46 — PR draft #31; documentația oficială: formatul hook-urilor confirmat, `autoDreamEnabled` nedocumentat.
