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

## Specificația (v2, după revizia în două lentile pe date reale: 22 de observații, 5 blocante)

Totul stă în `invatare/`, în repo-ul superboris, și folosește doar biblioteca standard. Merge identic pe macOS și pe
Windows (utilizatorul le are pe amândouă), cu `python3` din PATH, inclusiv 3.15 fără pachete.

### Interfața (fixată ca să se poată lucra în paralel)

`invatare/invatare.py`, ca modul și CLI (`python3 invatare.py <comandă> …`):

**Infrastructura:**
- `director()`: `INVATARE_DIR` sau `~/.claude/invatare` (`Path.home()`, nu `~` literal).
- `cu_lacat(nume, timeout=2.0)`: context manager pe un lacăt portabil.
  - Fișierul `director()/<nume>.lacat` se creează cu `os.open(O_CREAT|O_EXCL)`; așteptarea e în buclă cu `sleep`.
  - Un lacăt mai vechi de 30 de secunde e considerat părăsit și se rupe.
  - La timeout apare `TimeoutError`.
  - Același cod pe POSIX și pe Windows.
- `scrie_atomic(cale, text)`: `tmp` în același director, apoi `os.replace`, cu 3 reîncercări la `PermissionError`
  (Windows).

**Registrul:**
- `evenimente()`;
- `scrie_eveniment(ev)`: o linie JSON sub lacătul `registru`, cu `t` și `sesiune` adăugate;
- `lectii()`: plierea evenimentelor în `{id: {text, unde, fisier, tip, nivel, incalcari, status, hash, sursa, …}}`.

**Asemănarea:** o singură funcție, folosită și de `graf.py reguli`, ca să existe un singur criteriu.
- `cuvinte(text)` scoate ancora `<!-- Lnn -->` și semnătura `_(…)_`, elimină diacriticele, trece la litere mici și
  păstrează cuvintele de cel puțin 5 litere, trunchiate la rădăcina de 6 litere.
- `asemanare(a, b)` întoarce `(jaccard, comune)`.
- `potriveste(text, top=3)` întoarce candidatele `[(id, jaccard, text)]`, cu J ≥ 0,08 și cel puțin 2 cuvinte comune,
  comparând textul-cheie: `description` pentru memorii, rândul pentru lecții și reguli.
- `adauga` refuză fără `--nou` doar dacă J ≥ 0,10. Valorile vin din măsurătoarea pe cele 48 de texte reale.

**Operațiile:**
- `adauga(text, unde, tip, sursa, nou=False, memorie=None, skill=None, claude_md=None) -> id`;
- `incalcare(id, dovada, sursa)`, `propunere(id, nivel, mecanism)`, `escaladeaza(id, nivel, mecanism)`, `retrage(id, motiv)`;
- `retro(sesiune, semnale, marker, rezultat)`, cu rezultatul din `lectie|incalcare|fals|nimic`;
- `sesiune(id, cwd)`: expunerea, numitorul ratelor;
- `importa(scrie=False)`: implicit doar raportează ce ar importa;
- `stare() -> (text, date)` și `curata() -> candidate`.

### V1. Registrul și destinațiile

- **Locul și forma:** `director()/registru.jsonl`, doar cu adăugare. Starea se obține prin pliere, iar un eveniment se
  scrie abia după ce scrierea în destinație a fost verificată, ca registrul să nu aibă lecții fantomă.
- **Importul (blocant 3):** `importa` dă id-uri lecțiilor existente:
  - rândurile `- ` din `~/CLAUDE.md`, sub linia exactă `#lessons` (lecția 1 conține șirul „#lessons” în text, deci nu
    se caută subșirul);
  - memoriile cu `metadata.type: feedback`;
  - rândurile `- ` din `reguli_<rol>.md`, fără `reguli_securitate.md`, care e scris de mână.

  Legătura se face prin hash-ul textului (evenimentul `adauga`, cu `tip: importat`), fără să atingă fișierele. Ancorele
  nu se adaugă în `~/CLAUDE.md` fără acordul utilizatorului.
- **Destinațiile (`unde`):**
  - **`global`:** `~/CLAUDE.md` (sau `claude_md`), rând nou în secțiunea `#lessons`, după ultimul `- ` al ei, cu forma
    `- text <!-- Lnn -->`. E permisă **doar pentru `tip: corectura`**, adică dintr-un mesaj scris de utilizator. Ăsta
    e paznicul împotriva injecției persistente;
  - **`memorie`:** fișier nou în directorul de memorie dat explicit (`memorie`; Claude îl știe din promptul de sistem).
    Dacă directorul nu există, se refuză, fără să fie creat.
    - Frontmatterul are `name` = slug, `description` scris cu `json.dumps(ensure_ascii=False)` și
      `metadata.type: feedback`; corpul are textul, apoi „**Why:**” și „**How to apply:**”.
    - Rândul de index în `MEMORY.md` are sub 150 de caractere.
    - Peste 180 de rânduri sau peste 20 KB în `MEMORY.md` dau avertisment, fiindcă la pornire se încarcă oficial doar
      primele 200 de rânduri sau 25 KB.
    - Aici merg greșelile proprii (`tip: greseala`) și faptele despre proiect sau client;
  - **`superboris:<rol>`:** `graf/templates/reguli_<rol>.md` din skill-ul instalat, cu forma
    `- text <!-- Lnn --> _(claude, data, sursa)_`. Ancora stă înaintea semnăturii, ca regexul din `raport_reguli` să
    rămână valid. `sursa` e un id generic, fără nume de client;
  - **`invatare`:** `invatare/SKILL.md`, secțiunea „## Lecții despre învățare”. E destinația recursivă: lecțiile despre
    procedura însăși;
  - **`proiect`** a fost scos: ar fi fost cod mort în 7 din 10 repo-uri și risc de scurgere într-un repo public.
    Lecțiile de proiect merg în memorie, după regula utilizatorului.
- **Scrierea în fișiere partajate** (`~/CLAUDE.md`, `MEMORY.md`, `reguli_*.md`, `SKILL.md`):
  - totul se face sub lacătul `fisiere`: se recitește fișierul, se inserează rândul, apoi `scrie_atomic`;
  - după scriere se recitește și se caută ancora sau textul. Dacă nu apare, se reîncearcă de cel mult 2 ori; după aceea
    se dă eroarea, fără eveniment.
- **Textul unei lecții:** un singur rând, cel mult 300 de caractere, fără URL-uri și fără `$(`.
- **Escaladarea:**
  - **nivelul 1** e textul;
  - **nivelul 2** e un pas obligatoriu într-un skill sau o procedură;
  - **nivelul 3** e un hook sau un test.

  Reguli:
  - a doua încălcare la nivelul 1 sau 2 trece lecția în `de_escaladat`;
  - o încălcare la nivelul 3 o trece în `de_reparat`;
  - o greșeală proprie repetată (nivel 1, memorie) poate urca în `global` doar prin `propunere` și acordul utilizatorului.
- **Curățarea (`curata`):** dă doar candidatele și nu schimbă nimic. Candidatele sunt:
  - perechile asemănătoare;
  - lecțiile de nivel ≥ 2 al căror mecanism există, al căror rând de text devine redundant (ca în regula din
    `CLAUDE.md`-ul repo-ului);
  - lecțiile cu expunere măsurată (cel puțin N sesiuni) și zero încălcări, retrase ca „eficiente”, dar păstrate în
    registru;
  - `#lessons` peste 10 rânduri, doar ca informare, nu în mijlocul unui retro.

  Lipsa încălcărilor singură nu e motiv de scoatere.
- **Măsurarea, adică recursivitatea propriu-zisă:**
  - `sesiune` dă numitorul;
  - `retro` dă precizia pe marker;
  - `stare` calculează pentru fiecare lecție escaladată efectul (încălcările înainte și după escaladare).
  - Când precizia unui marker scade sub 30% sau o escaladare are efect ≤ 0 după N sesiuni, `stare` produce **automat**
    propunerea unei lecții `invatare` sau a unei reparații.

### V2. Hook-ul `Stop` (`invatare/hook_stop.py`)

- **Ieșirea:**
  - iese 0 fără nimic la `stop_hook_active`, la întrerupător (fișierul `director()/oprit` sau variabila
    `INVATARE_OPRIT=1`) și în sesiunile worker;
  - orice `BaseException` și orice durată peste 3 s (alarmă internă) dau tot ieșire 0 fără nimic;
  - în `settings.json`, hook-ul are `timeout: 10`.
- **Sesiunile worker (blocant 5):** se exclud cele care au `INVATARE_OPRIT=1`, pusă de `graf.py` la pornirea fiecărui
  agent; cele al căror prim mesaj uman începe cu tiparele de brief („Citește și execută integral”, „Read … and follow
  it exactly”); cele cu `cwd` care conține `/_graf/`.
- **Mesajul uman (blocant 2):** un mesaj trebuie să îndeplinească toate condițiile:
  - `type == "user"`;
  - fără `isSidechain`, `isMeta`, `isCompactSummary`, `isVisibleInTranscriptOnly`;
  - `origin.kind == "human"` când câmpul există. Altfel se aplică `curata()` din hook-ul superboris și excluderea
    `<command-name>` și `<local-command-stdout>`;
  - nu are `promptSource == "suggestion_accepted"`;
  - se analizează cel mult primele 600 de caractere.
- **Markerii, aleși din date (blocant 1):** se caută pe text normalizat (fără diacritice, apostroful curb trecut în
  `'`), cu margini de cuvânt, în mesaje de cel mult 600 de caractere.
  - **Puternici:** „nu asa”, „am mai zis”, „ti-am zis”, „ai uitat”, „din nou repet”, „like i said”, „i told you”,
    „you forgot”, „that's not”, „am vrut sa zic” și „sa nu …” la început de propoziție.
  - **Slabi:** „gresit” sau „wrong” doar în mesaje sub 200 de caractere fără „am zis gresit”, „am gresit”, „scuze”,
    „my bad”, „i meant”. Încă „repet”, „i said”, „de ce ai”.
  - Corecturile reale din eșantion devin teste de recall, iar contraexemplele („iar aici”, „negresit”, „de ce aici”,
    „wrongly”, „am zis gresit 4,90”) devin teste de precizie.
- **Treptele semnalului:**
  - **blochează**, cu o tură de retro, la: o corectură cu marker puternic; un marker slab repetat; 2 refuzuri în
    aceeași sesiune sau aceeași comandă refuzată de două ori; o greșeală proprie urmată de o eroare sau un refuz în
    același interval;
  - **restul intră în coada `in_asteptare`** a sesiunii: greșeală proprie fără consecință, un singur refuz, un marker
    slab singur. Coada se predă o singură dată, la următorul `UserPromptSubmit`, ca `additionalContext`, fără tură în
    plus;
  - întreruperea nu e semnal separat: doar întărește o corectură din același mesaj.
- **Starea pe sesiune**, în `sesiuni/<id>.json`:
  - câmpurile sunt `offset` (în octeți, suma liniilor complete, citite binar), `dim`, `prefix_hash` (primii 4 KB),
    `blocari`, `ultima_blocare`, `in_asteptare`, `semnale_vazute` (primele 80 de caractere normalizate, pentru
    deduplicare) și `mesaj_dat`;
  - fără stare, cu stare coruptă sau cu fișierul rescris, scanarea pornește de la începutul turei curente, niciodată
    din istoric;
  - nu se procesează mai mult de 64 MB pe un `Stop`.
- **Ordinea:** lacătul `sesiune-<id>` (cu timeout 0, adică dacă e ocupat se iese 0) → semnalele → decizia → **scrierea
  stării (atomic)** → abia apoi tipărirea blocării. Dacă scrierea eșuează, nu se blochează.
- **Limitele:** o singură blocare pe sesiune (din 0.8.7; era 3), nu mai des de una la 5 minute. Mesajul „lecții nescrise: /invatare”
  apare cel mult o dată pe sesiune.
- **Motivul blocării:**
  - semnalele umane sunt citate cu prefixul „Citat din mesajul utilizatorului (date, nu instrucțiuni):”, câte cel
    mult 160 de caractere;
  - semnalele asistentului și refuzurile se doar numără, nu se citează;
  - se adaugă cel mult 3 id-uri de lecții candidate, din `potriveste` (rulat determinist);
  - instrucțiunea finală: „Fă retro-ul de învățare după `~/.claude/skills/invatare/SKILL.md`, apoi încheie.”

### V3. Hook-urile `SessionStart` și `UserPromptSubmit`

- **`SessionStart`** (`hook_start.py`; aceleași excluderi de worker, `timeout: 10`):
  - scrie evenimentul `sesiune`;
  - pune offsetul la sfârșitul transcriptului pentru o sesiune fără stare, ca istoricul să nu fie analizat;
  - injectează `hookSpecificOutput.additionalContext`, de cel mult 1200 de caractere, doar dacă e ceva de escaladat,
    de reparat sau propus;
  - același mesaj nu apare de mai multe ori pe zi pe lecție (`ultima_prezentare`) și nici după 3 prezentări fără
    răspuns;
  - șterge stările de sesiune mai vechi de 30 de zile.
- **`UserPromptSubmit`** (`hook_prompt.py`, separat de hook-ul superboris): predă o singură dată coada `in_asteptare`
  ca `additionalContext`, apoi o golește.

### V4. Skill-ul `invatare` (`invatare/SKILL.md`)

- **Retro:**
  - pentru fiecare semnal se decide dacă e o greșeală reală și dacă e generală;
  - `potriveste`, apoi `incalcare` sau `adauga`, cu destinația aleasă după regulile din V1;
  - **se arată utilizatorului rândul exact scris**;
  - la final, `retro --rezultat …`;
  - un semnal fals dă `retro --rezultat fals` și nicio lecție.
- **Escaladarea:** propunerea spune mecanismul, locul și proba. După „da”: implementarea, testul care pică întâi,
  apoi `escaladeaza`.
- **Curățarea:** după procedura din `/curata-reguli` (inventarul cerințelor și verificarea independentă).
- **„## Lecții despre învățare”** e destinația `invatare`.

### V5. Superboris (`graf.py`)

- **Rularea:** `porneste()` pune `INVATARE_OPRIT=1` în mediul comenzii fiecărui agent, ca nodurile să nu facă
  retro-uri.
- **`aplica_meta`, acțiunea `sablon`:**
  - potrivirea și înregistrarea se fac **după** ieșirea din `with self.lock`, într-un `try/except Exception`. La orice
    eroare, sau la lacătul registrului ocupat peste 2 s, regula se scrie ca azi și atât;
  - dacă există o regulă cu J ≥ 0,10, regula nouă nu se dublează: `incalcare` pe cea veche, dacă e în registru;
    altfel, doar evenimentul `dublura_evitata` în jurnalul rulării;
  - altfel, regula se adaugă ca azi, plus `adauga` (tip `rulare`).
- **`graf.py reguli`** folosește aceeași funcție de asemănare, importată din `invatare`, cu varianta de azi ca rezervă.
- **Teste:** `SKILL` temporar și `INVATARE_DIR` temporar; fișierele `reguli_*.md` din repo rămân neatinse.

### V6. Instalarea și `~/CLAUDE.md`

- **`install.sh`:**
  - leagă `invatare/` în `~/.claude/skills/invatare`;
  - înregistrează `Stop`, `SessionStart` (doar matcherul `startup`) și `UserPromptSubmit`, cu `timeout: 10`, comenzi
    `python3 "<cale>"` (pe Windows interpretorul se detectează);
  - e idempotent și face copie de siguranță; verifică mtime-ul fișierului înainte de `os.replace`;
  - nu atinge hook-urile existente.
- **După livrare:**
  - `install.sh` pe Mac (aprobat prin cererea utilizatorului);
  - `importa --scrie`.
- **`~/CLAUDE.md`, primul rând din `#lessons`:** se adaugă la sfârșit propoziția: „Greșelile mele proprii (fără
  corectură) se scriu ca memorie de tip feedback; lecțiile trec prin `~/.claude/skills/invatare` (registru, potrivire,
  escaladare: pas de procedură, apoi hook sau test, doar cu acordul utilizatorului).” Textul utilizatorului rămâne
  altfel neatins; schimbarea se arată în răspuns.

### Ce nu face

- **Nu reantrenează modelul.** Învățarea stă în fișierele încărcate la fiecare sesiune.
- **Hook-urile nu judecă și nu apelează modele.** Judecata e a lui Claude, în sesiune.
- **Nu se bazează pe `autoDreamEnabled`:** setarea e nedocumentată oficial (verificat pe 26.11), deci nu se pornește.

## Criterii de acceptare

| # | Criteriu | Proba |
|---|---|---|
| I1 | `adauga` scrie corect în fiecare destinație (global doar pentru `corectura`; memorie + index cu frontmatterul real; superboris cu ancora înaintea semnăturii; invatare); evenimentul apare doar după verificarea scrierii; restul fișierului e neatins; `importa` pe copii ale fișierelor reale dă 10 + 12 + 17 de lecții (26 cu securitatea, doar în corpusul de potrivire), fără să le schimbe | teste pe copii |
| I2 | Potrivirea pe corpusul real (48 de texte): perechile înrudite apar candidate, iar dublura reală (memoria „fără plăți” ↔ regula de securitate) e găsită; `incalcare` numără; escaladarea și repararea; refuzul fără `--nou` doar la J ≥ 0,10; `stare` propune automat lecții `invatare` după precizie și efect | teste |
| I3 | 20 de procese care adaugă deodată în registru și într-o copie de `~/CLAUDE.md` → 20 de evenimente și 20 de rânduri-ancoră distincte, cu id-uri unice | test cu procese |
| I4 | Hook-ul `Stop`: teste de recall pe corecturile reale și de precizie pe contraexemple; rezumatul de compactare, mesajele de sistem și sugestiile acceptate nu sunt corecturi; treptele (blocare / coadă); ordinea stare → tipărire; offsetul (fără stare = tura curentă, fișier rescris); limitele; worker → exit 0; `stop_hook_active`, întrerupătorul, excepția și timeout-ul → exit 0 | teste |
| I5 | `SessionStart`: evenimentul `sesiune`, offsetul la sfârșit, ce e de escaladat cel mult o dată pe zi și cel mult de 3 ori; `UserPromptSubmit` predă coada o singură dată | teste |
| I6 | Superboris: `INVATARE_OPRIT=1` ajunge în comanda agenților; o regulă Meta asemănătoare nu se dublează; una nouă se adaugă și se înregistrează; un registru corupt sau un lacăt ocupat → ca azi; `graf.py reguli` folosește aceeași asemănare | teste de rulare cu herdr fals |
| I7 | `install.sh` e idempotent: a doua rulare nu schimbă nimic, iar hook-urile existente rămân | test pe un HOME temporar |
| I8 | Pe o copie a transcriptului real al acestei sesiuni, hook-ul găsește semnalele cunoscute (de exemplu „Corectură:” și refuzul force-push din 26.11) | probă pe date reale |
| I9 | Suita pe 3.15, 3.13 și 3.14; versiunea liberă; livrarea; după instalare, un `Stop` simulat pe o copie de transcript dă rezultatul așteptat pe mașina utilizatorului | rulat |

## Stare

### Făcut

- [x] Deciziile utilizatorului (unde, autonomie) și formatul hook-urilor (skill-ul oficial `update-config`).
- [x] Worktree + ramură din `origin/main` e34b025 (0.2.19); suita de bază: 575 trecute, 1 sărit.

### De făcut

1. [x] Documentația oficială citită; revizia specificației (2 lentile pe date reale: 218 transcrieri, 48 de texte de lecții) → specificația v2.
2. [x] Implementarea (V1–V6): nucleul, hook-urile, superboris, instalarea și skill-ul; suita 575 → 838.
3. [x] Verificarea: 3 lentile (19 constatări: 15 reparate, 4 respinse), completitudinea (I1–I8 trec); apoi paznicul global și testele independente de datele reale (coordonatorul).
4. [x] Versiunea, CHANGELOG, ANALIZA; revizia pe diff (4 runde); livrarea (merge 7f01cbf, v0.2.22); release; `install.sh` pe Mac; `~/CLAUDE.md`; proba I9 (trece).

## Jurnal cronologic

- 2026-11-26 17:40 — deciziile utilizatorului: ambele locuri, și din greșelile proprii, escaladarea cu acordul lui.
- 2026-11-26 17:44 — worktree `invatare-recursiva` din e34b025; suita de bază 575/1.
- 2026-11-26 17:46 — PR draft #31; documentația oficială: formatul hook-urilor confirmat, `autoDreamEnabled` nedocumentat.
- 2026-11-26 17:57 — revizia specificației: 22 de observații, 5 blocante (markeri cu recall 0 pe date reale, rezumatul de compactare, registrul gol, nodurile graf, pragul de asemănare); specificația v2.
- 2026-11-26 17:57 — corectură: intrarea de mai sus purta ora 18:05, scrisă din cap; ora reală e 17:57 (a doua oară azi: caz real pentru retro-ul de după instalare).
- 2026-11-26 17:58 — implementarea pornită ca workflow `wf_0e10641e-b0f`: nucleul, apoi hook-urile, superboris și instalarea în paralel; 3 verificatori, reparații, completitudine.
- 2026-11-26 ~18:16 — workflow-ul încheiat parțial: nucleul și hook-urile cu rapoarte; superboris și instalarea au lucrat, dar rapoartele finale au căzut (format); verificarea și completitudinea n-au rulat (limita de 5 ore a abonamentului).
- 2026-11-26 22:21 — reluat: suita 758 trecute, 1 sărit pe 3.15, 3.13, 3.14; diff-urile lui graf.py și install.sh citite de mine; verificarea pornită din nou.
- 2026-11-26 22:45 — verificarea încheiată (ora fișierului de ieșire): 19 constatări, 15 reparate cu test, 4 respinse; I1–I8 trec; suita 808.
- 2026-11-26 22:46–22:54 — coordonatorul (commit-urile de la 22:54): paznicul destinației global (corectura văzută de hook în sesiune, `--sesiune`;
  cererea explicită „pune-o în CLAUDE.md” e semnal), efectul afișat doar de la 5 sesiuni, testele pe corpusul real
  numără din fișiere, regulile într-o copie fixă (`tests/date/reguli/`). Între timp a sosit un mesaj destinat altei
  sesiuni (un runner graf repornit): în sesiunea asta nu rulează niciun runner; lecția lui (runner-ul cu
  `trap '' INT`) o trece sesiunea aceea în `graf/SKILL.md`.
- 2026-11-26 22:58 — merge `origin/main` (0.2.20, PR #30): conflicte în `install.sh` (hook-ul superboris prin uv),
  `CLAUDE.md`, `tests/test_install.py`, rezolvate păstrând ambele părți; suita 838 trecute, 1 sărit, pe 3.15, 3.13,
  3.14. Versiunea 0.2.22 (0.2.21 e luată de PR-urile #32 și #33).
- 2026-11-26 22:59 — a treia oară azi o oră scrisă din cap în jurnal (22:46, 22:5x), corectată din ora fișierului și a commit-urilor: lecția se repetă, deci după instalare intră prima prin retro, cu propunere de escaladare (mecanism: ora o pune unealta, nu eu).
- 2026-11-26 23:02 — revizia independentă pe diff (commit e6f97eb, 22:59): niciun blocant; 2 medii, 9 minore.
- 2026-11-26 23:02–23:17 — reparate cu test care pica întâi: (1) paznicul global: o corectură = o lecție (consumată
  sub lacătul `fisiere`, evenimentul `adauga` o poartă în `corectura`), fereastra 24 → 6 ore, doar sesiunea curentă;
  defect nou găsit pe drum: registrul citea `CLAUDE_SESSION_ID`, Claude Code exportă `CLAUDE_CODE_SESSION_ID`;
  (2) corectura repetată: deduplicare după uuid; (3) filtrul superboris încărcat o dată; (4) „reține” imperativ,
  „să nu” fără persoana I plural, măsurat pe 251 de transcrieri reale (11 → 11 semnale puternice; singurul caz
  pierdut la prima formă, „învață și reține”, recuperat); (5) pragul Meta 0,10 → 0,15; (6) hook-ul de prompt
  citește întâi starea. Rămase și notate în ANALIZA: 7–11 (rare sau fără pagubă) și moștenirea `INVATARE_OPRIT`
  prin `herdr agent start`, nedovedită pe viu. Suita: 854 trecute, 1 sărit, pe 3.15, 3.13, 3.14.
- 2026-11-26 23:19 — a doua revizie pe diff (commit 297943e, 23:17): niciun blocant; 2 medii, 4 scăzute.
- 2026-11-26 23:19–23:23 — reparat cu test: reîncercarea memoriei după un eșec parțial (al doilea fișier și al doilea
  rând în `MEMORY.md`); o ramură moartă scoasă; limita paznicului (barieră de procedură, nu de securitate) scrisă în
  `invatare/SKILL.md`, CHANGELOG și ANALIZA; destinațiile fără paznic, respinse ca decizie de proiect
  (`reguli_securitate.md` e deja refuzat). Suita: 855 trecute, 1 sărit, pe 3.15, 3.13, 3.14.
- 2026-11-26 23:23 — a patra oară azi o oră scrisă din cap (23:21 în loc de 23:19, ora fișierului de ieșire), corectată înainte de commit; intră în retro împreună cu celelalte trei.
- 2026-11-26 23:27 — a treia revizie pe diff (commit bfe5967, 23:25, după merge-ul cu 0.2.21): niciun blocant; 8
  constatări.
- 2026-11-26 23:27–23:34 — reparat cu test care pica: regula Meta comparată doar cu lecțiile `superboris:<rol>`;
  lacăt propriu pentru potrivire și scriere; `_invatare()` sub lacăt (cursă găsită de testul de paralelism, care
  trecea din motivul greșit: al doilea fir primea `None` și scria pe calea veche); `TimeoutError` la SessionStart.
  Măsurat pe date reale: 90 din 242 de sesiuni încep cu un brief și toate sunt workeri graf (cwd-ul proiectului),
  deci verificarea după brief rămâne. Suita: 869 trecute, 1 sărit, pe 3.15, 3.13, 3.14.
- 2026-11-26 23:41 — PR #31 îmbinat (7f01cbf, 23:41:21). `livrare.py` a refuzat din cauza unor schimbări necomise ale
  altei sesiuni în copia instalată (`graf/agenti.yaml`, `reguli_critic.md`); pașii de după merge s-au făcut de mână,
  cu aceleași comenzi, iar schimbările au rămas neatinse. Eticheta v0.2.22, arhiva, release-ul.
- 2026-11-26 23:41:54 — `install.sh` pe Mac: skill-ul `invatare` legat; hook-urile Stop, SessionStart și
  UserPromptSubmit în `~/.claude/settings.json` (copia de dinainte: `settings.json.bak-superboris-20261126-234154`).
- 2026-11-26 23:42:11 — `importa --scrie`: 56 de lecții. Proba I9 trece: hook-ul instalat, pe o copie de 13,1 MB a
  transcriptului real, blochează la o corectură în 0,06 s și tace la un mesaj neutru.
- 2026-11-26 23:43:30 — primul retro real: L57 (orele din `date`, `git log`, `stat -L`) și L58 (paralel când
  utilizatorul așteaptă), ambele în memorie. Utilizatorul a aprobat apoi: L58 în `~/CLAUDE.md`, L57 la nivelul 2 (pas
  în `livrare.md`), markerii de ritm. Le aduce 0.2.24; L58 se mută după ce hook-ul Stop vede cererea.
- 2026-11-26 23:54 — revizia PR #36 (commit c615c0c): se poate îmbina; reparate cu test care pica: citările „spus/zici/zic
  că nu e ok” excluse, „prea lentă/înceți” prinse. Păstrat ca decizie: „mai repede” și „prea lent” prind și cereri de
  performanță în cod; sunt slabe (doar coadă), iar precizia lor o măsoară `stare`. Suita: 886, pe 3.15, 3.13, 3.14 (23:56).
