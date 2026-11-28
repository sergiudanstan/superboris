# Jurnal de lucru — ce a rămas după paralelism (runda 2)

> **Arhivă.** Lucrul s-a încheiat pe 26.11.2026: PR #27 îmbinat (cu raportul reviziei independente pe PR), eticheta și release-ul `v0.2.17`. Ramura și worktree-ul de mai jos nu mai există. Unde scrie că 0.2.16 e a PR-ului #28, e starea de atunci: 0.2.16 a rămas nefolosit, iar PR #28 a fost livrat ca 0.2.18.

Ramura `ramase-runda2`, worktree `~/code/superboris-ramase`, pornită din `origin/main` 024477a (0.2.15 + #24).
Metoda e aceeași ca în `docs/JURNAL_paralelism.md`. Orele din cronologie sunt citite cu `date` sau din commit-uri.

## Ținta

Se închid patru puncte rămase după 0.2.15:
1. hook-ul cuvântului magic să tacă la mesajele între sesiuni;
2. `restaureaza` să nu mai strice lucrarea unui nod paralel deja terminat;
3. un fragment de planner nevalidat să nu mai intre în graf la rulare;
4. observațiile minore din reviziile 5–7.

Worktree-ul pe nod paralel nu se face fără acordul utilizatorului (vezi „Amânat”).

## Specificația (v2, după revizia în două lentile: 22 de observații)

Expresia-cheie care trebuie să apară identic în text și în cod (K5): **„scrie același fișier, în serie”**.

### R1. Hook-ul și mesajele între sesiuni (`superboris/superboris_hook.py`, `tests/test_hook.py`)

**Cauza**, găsită în transcriere: mesajul altei sesiuni ajunge la hook ca prompt (`queued_command`, originea `peer`), în forma
`<cross-session-message from="uds:/tmp/cc-socks/9692.sock" from-name="sara-a9" from-mode="prompting"> De acord: nu ating superboris (nici #24, nici alt PR) până nu-mi scrii că #23 e îmbinat. </cross-session-message>`.
Pe alt drum de livrare vine cu preambulul „Another Claude session sent a message:” și cu paragraful final „This came from
another Claude session — not typed by your user…”. `BLOCURI` nu are eticheta, deci cuvântul rămâne gol și activează.

**Reparația:**
- doar `cross-session-message` intră în `BLOCURI` (fără wildcard, ca la `agent-message`);
- în regula pentru blocul neînchis intră doar cu atributul `from=`: `<cross-session-message\s[^>]*\bfrom=.*`. Un om
  care pomenește eticheta goală (`<cross-session-message>`) și apoi scrie cuvântul magic e activat în continuare.

**Teste:**
- tac: forma exactă din transcriere; forma cu preambul și coadă; forma neînchisă (cu preambul și cu `from=`);
- activează (`DA`): proza unui om care pomenește eticheta goală, în backticks sau nu, urmată de „superboris fă …”; un
  mesaj al omului scris după un mesaj de la altă sesiune.

Modulul de culori nu se schimbă: anunță doar la originea `composer` sau `bridge`.

### R2. `restaureaza` și vecinii paraleli (`graf.py`)

**Ce e R2:** e plasă de siguranță. Pe un plan validat, regula 2 (din `valideaza` și din R3) interzice deja perechea
„`protejat` al unuia × `iesiri` ale unui nod neordonat”. R2 acoperă rulările vechi, grafurile nevalidate și deciziile
Meta lângă noduri aprobate.

**Defectul**, reprodus pe codul de azi: sunt ocrotite doar fișierele vecinilor cu starea `ruleaza`. În plus, potrivirea
`fnmatch` pe căi neprelucrate ratează folderele (`out`, `out/`), `./`, majusculele, căile absolute și rutele `[id]`. Un
vecin `aprobat`, `coordonare` sau `esuat` își vede fișierul readus la copia de la start, iar nodul curent e respins de
patru ori pentru fișiere pe care nu le-a atins.

**Reparația:**
- **metodă nouă `stramosi(nid)`:** strămoșii prin `depinde_de`, cu protecție la cicluri, ca în `siguranta_perechi`;
- **vecinul care se ocrotește:** orice nod care nu e strămoș al lui `nid` și a cărui stare nu e `asteapta` sau `blocat`.
  Clauza „descendent” se scoate: un descendent nu poate porni înaintea nodului curent;
- **potrivirea canonică (`al_vecinului`):** `r = norm(rel, dir)`, `x = norm(g, dir).rstrip("/")` pentru `g` din
  `lista(iesiri)`. Fișierul e al vecinului dacă `x == "."`, `r == x`, `_intersectie(r, x)` sau `x` fără `*`/`?` și
  `r.startswith(x + "/")`. Nu se folosește `suprapuse`, a cărei euristică de folder ar ocroti `Makefile` față de `*.py`;
- **sub lock:** nodurile și stările se copiază sub `self.lock`, ca în `raport_forma`;
- **fișierul șters de vecin:** dacă fișierul lipsește acum și e al unui vecin, nu se recreează; iese din copie.

**Limite rămase** (notate, nereparate):
- scrierile nedeclarate ale vecinului nu sunt ocrotite;
- nu se desparte scrierea nodului curent de a vecinului pe același fișier (asta previne regula 2);
- la reluarea unei rulări, copia se ia din disc.

**Teste** (test nou de rulare, ca testul de incident fanuc, care azi nu există):
- **matrice pe starea vecinului:** `ruleaza`, `aprobat`, `coordonare`, `esuat` → fișierul vecinului rămâne, nodul
  curent e aprobat, iar evenimentul `protejat_scris_de_nod_paralel` apare. `asteapta`, `blocat` → restaurat, nodul
  curent respins. Pe codul vechi pică doar `aprobat`, `coordonare` și `esuat`; celelalte rânduri sunt de control;
- **strămoș** (direct și tranzitiv) `aprobat` sau `ruleaza` → restaurat;
- **formele de cale:** `out`, `out/`, `./out/b.txt`, `Out/B.txt`, `app/[id]/page.tsx`, `out/*` → ocrotite;
- **fișierul șters de vecin** nu reapare.

**`instantaneu` (tint5):** o intrare din `protejat` care e folder sau se termină cu `/` se ia ca `folder/**`. Azi
`protejat: [tests/]` nu ocrotește nimic. Test cu `shared` și `shared/`.

### R3. Fragmentele de planner verificate înaintea aprobării (`graf.py`)

**Azi:** pe fluxul `graf.py auto`, verificarea nodului `plan` e chiar `valideaza` pe fragment. Un planner cu altă
verificare își vede însă fragmentul citit abia după aprobare: structura greșită aruncă în firul nodului (`esuat` fără
feedback), iar regula 2 nu se aplică.

**Reparația:**
- **`verifica_fragment(nid)` → `(ok, mesaj)`:**
  - sub `self.lock`, `fragment()` plus regula 2 doar pe perechile care ating nodurile noi, cu
    `ignora = {noduri aprobate} | {nid}`. Plannerul nu rulează odată cu nodurile lui, iar nodurile aprobate nu mai
    rulează. Diferența față de `valideaza` (care judecă și perechile cu noduri aprobate) e deliberată;
  - orice excepție (YAML rupt, listă de șiruri, `id` listă, `depinde_de` număr) devine un mesaj scris pentru planner,
    cu tipul erorii, nu o excepție în fir;
  - elementele care nu sunt mapări se resping cu un mesaj clar;
  - `depinde_de` și `iesiri` se normalizează cu `lista()` înainte de `verifica_graf`.
- **Locul în `nod()`:** în ramura finală, imediat după `ok, out = self.verifica(n)`, dacă `ok` și fișierul
  `graf_nou/<nid>.yaml` există. Ramură proprie înaintea lui `elif not ok`:
  - evenimentul `fragment_respins`;
  - `stat(..., "verificari_picate")`;
  - feedbackul „## Fragmentul de graf e respins la iterația {it}\n{mesaj}\nRepară fragmentul, apoi rulează `valideaza`.”;
  - escaladare ca de obicei.
- **La aprobare, `adauga_graf_nou`:** refă aceeași verificare sub lock și **întoarce textul erorii** în loc să arunce.
  Dacă Meta a schimbat graful între timp, `nod()` primește feedbackul „## Fragmentul de graf e respins la aprobare”,
  escaladează și continuă bucla. Nodul se aprobă doar fără eroare.
- **`fragment()` idempotent:** un nod identic cu cel deja din graf (după `setdefault`) se sare, fiindcă e deja aplicat.
  Același `id` cu altă definiție dă eroarea „id duplicat X (există în graf cu altă definiție)”. Fără noduri noi nu se
  scrie nimic și nu se loghează `graf_nou`. Fișierul rămâne pe disc: e ieșirea plannerului.

**Teste** (plannerul are `verificare: "true"`, ca să se probeze R3, nu `valideaza`):
- doi frați cu aceeași ieșire → `fragment_respins`; la încercarea a doua, fragmentul reparat → nodurile intră;
- YAML rupt, listă de șiruri, ciclu → feedback, nu excepție;
- cursa cu Meta (fragmentul valid la verificare, invalid la aprobare) → feedback la aprobare;
- Meta `reia` pe planner cu același fragment → nicio eroare de duplicat;
- testul `Pazit` (citire sub lock) pe noul cod.

### R4. Observațiile minore (`graf.py`, text)

- **(r5#1, tint10) Scrierea în serie justifică muchia.** Expresia-cheie apare în mesajul regulii 1 din `graf.py`, în
  `planner_extra.md` și în `SKILL.md`. În `planner_extra.md` se corectează cele două fraze care spuneau contrariul:
  „O muchie fără fișier consumat se justifică doar printr-o resursă comună” și „Fără fișier, ambele noduri primesc
  aceeași resursă”.
- **(r5#2, r5#3, tint3) Funcția `noduri_din_lista(lista)`:** parcurge lista cu poziția și aruncă
  `ValueError("nodul de la poziția {k} nu are `id`")` sau `ValueError("id duplicat {i} la pozițiile {j} și {k}")`.
  O folosesc `valideaza` (→ `INVALID`) și `Rulare.__init__`. Acolo aruncă doar cu `reia=True` (`run`, `resume`);
  `status`, `arata` și `verifica` merg mai departe ca azi.
- **(r5#4, r6#1, tint4) Folderul scris cu `/`:**
  - `norm` păstrează `/` final pe o cale literală care se termina cu `/` sau `\` (nu pe `.` și nu pe tipare);
  - `suprapuse` scoate `/` înainte de comparații și, când a fost explicit, aplică regula de folder fără condiția „fără
    punct în ultimul nume”. Astfel `web/` ≡ `web`, `release-1.2/` × `*.md` și `.github/` × `*.yml` se suprapun, iar
    `web/` × `webx/a` nu;
  - `_acopera_tot` primește calea fără `/` final;
  - textul plannerului: un folder se scrie cu `/` la sfârșit, mai ales când numele are punct. La `protejat`, `folder/`
    ocrotește tot folderul (R2, `instantaneu`).

### R5. Scrierea în afara ieșirilor declarate (`graf.py`)

Alternativa aprobată de utilizator în locul worktree-ului.

- **Când:** după ce verificarea și fragmentul au trecut, înaintea criticilor. Se iau fișierele din folderul rulării
  modificate de la pornirea nodului (`mtime ≥ s["start"]`).
- **Ce se exclude:**
  - folderele `_graf`, `.git`, `__pycache__`, `.pytest_cache`, `node_modules`, `.venv`, `venv`, `.mypy_cache`,
    `.ruff_cache` și fișierele `.DS_Store`;
  - fișierele din `iesiri` ale oricărui nod (potrivire canonică, ca la R2);
  - totul, dacă nodul nu are `iesiri`: nu e nimic de comparat.
- **Ce rămâne:** cel mult 20 de fișiere, care intră în evenimentul `scriere_in_afara_iesirilor` și se adaugă la ieșirea
  verificării pe care o văd criticii: „Fișiere modificate în timpul nodului, care nu apar în `iesiri` niciunui nod: … —
  judecă dacă nodul a scris unde nu trebuia.”
- **Fără respingere automată:** după ora modificării nu se poate ști care dintre două noduri paralele a scris fișierul.

**Teste:**
- un fișier nedeclarat → evenimentul și textul din brieful criticului;
- doar fișiere declarate → nimic;
- fișierul declarat al unui nod paralel → nu apare;
- un nod fără `iesiri` → nimic.

### Ordinea și conflictele

Versiunea, CHANGELOG-ul și ANALIZA se fac ultimele, după `git fetch` și comparația cu `origin/main`, chiar înainte de
`livrare.py --proba`. Proba se repetă dacă `main` s-a mișcat.

## Criterii de acceptare

| # | Criteriu | Proba |
|---|---|---|
| K1 | Mesajul între sesiuni (forma exactă din transcriere, închisă și neînchisă) nu activează hook-ul; mesajul omului cu cuvântul gol îl activează | `tests/test_hook.py`: pică înainte, trece după |
| K2 | `restaureaza` nu atinge fișierele unui vecin pornit, în toate formele de cale; restaurează ce scrie un strămoș; `protejat: [folder/]` ocrotește | matricea de stări + formele de cale (pică pe codul vechi doar rândurile marcate) |
| K3 | Fragmentul greșit (scriere comună, YAML rupt, tip greșit, ciclu) dă `fragment_respins` și feedback, nu excepție; cel reparat intră; cursa cu Meta și `reia` pe planner merg | teste de rulare cu herdr fals, plannerul cu `verificare: "true"` |
| K4 | `id` duplicat sau lipsă → `INVALID` cu poziția la `valideaza` și eroare la `run`; `web/` ≡ `web`; `release-1.2/` × `*.md` suprapuse; `web/` × `webx/a` nu | teste |
| K5 | Expresia „scrie același fișier, în serie” în mesajul regulii 1, `planner_extra.md` și `SKILL.md`; frazele contrare au dispărut; convenția cu `/` e scrisă | test mecanic pe text și pe mesaj |
| K9 | R5: fișierul nedeclarat apare în jurnal și la critici; cel declarat (al oricui) nu; nodul fără `iesiri` nu raportează | teste |
| K6 | Suita trece pe Python 3.15 (`python3` din PATH), 3.13 și 3.14; `check_versions.py` trece | rulat |
| K7 | Versiunea următoare liberă după `main` (0.2.17; 0.2.16 e luată de PR #28), CHANGELOG, `docs/ANALIZA.md` | `livrare.py --proba` |
| K8 | Revizie independentă pe diff (cât e nevoie), raport pe PR, merge, tag, release cu arhiva, copia instalată la zi | `gh release view`, suita din copia instalată |

## Stare

### Făcut

- [x] Cauza R1 găsită în transcriere (`queued_command` cu originea `peer`), nu presupusă.
- [x] Worktree + ramură `ramase-runda2` din `origin/main` 024477a; suita de bază: 472 trecute, 1 sărit, pe 3.13 și 3.15.

### De făcut

1. [x] Revizia specificației (2 lentile, 22 de observații, 1 blocant), apoi specificația v2 (+ R5, cerut de utilizator).
2. [x] R1 (hook + teste), R2–R5 (`graf.py` + `test_ramase.py`), textul (+ `test_text_ramase.py`), cu testele întâi:
       pe codul vechi pică 50 din cele 128 de teste noi și ale hook-ului; matricea K2 are rânduri de control.
3. [x] Verificare: 3 lentile, 11 constatări (7 reparate cu test, 4 respinse cu motiv), critic de completitudine;
       apoi eu: `**/` și în poarta statică (regula 2), cu test care a picat întâi. Suita: 559 trecute, 1 sărit, pe
       3.15, 3.13 și 3.14. Copiile grafurilor reale: 0 excepții, aceleași 3 hazarduri fanuc.
4. [x] Versiunea 0.2.17 (0.2.16 e a PR-ului #28, doar documentație), CHANGELOG, ANALIZA; PR draft #27 de la primul commit.
5. [x] Revizie independentă pe diff, raport pe PR, `livrare.py`, release (confirmate pe GitHub; reverificarea K1–K8 nu e consemnată în acest jurnal).

### Limite rămase (notate, nereparate)

- R2: scrierile nedeclarate ale vecinului nu sunt ocrotite; scrierea nodului curent și a vecinului pe același fișier nu
  se despart; la reluarea unei rulări, copia se ia din disc.
- R5: `s["start"]` e pornirea nodului, deci la iterațiile următoare apar și fișierele scrise la cele anterioare;
  fișierele de consolă sunt sărite doar la rădăcina rulării.
- R1: forme de mesaj între sesiuni neîntâlnite în transcrieri (fără `from=`, preambul fără etichetă) încă activează;
  forma reală are mereu `from=` primul.
- Windows real: neprobat (`os.walk`/`mtime` pe NTFS, litera de unitate); căile sunt simulate în teste.

### Amânat / decizia utilizatorului

- **Worktree pe nod paralel:** utilizatorul a acceptat (16:37) alternativa propusă, R5, în locul lui. Motivele:
  - folderele rulărilor (`~/Downloads/<sarcina>`) de obicei nu sunt repo-uri git;
  - ar cere reîmbinarea rezultatelor după aprobare;
  - codex în sandbox nu poate face `git commit`;
  - regula 2 împiedică deja scrierea în același fișier de către noduri paralele.

  Alternativa propusă: o „îngrădire a scrierii”. După fiecare nod se verifică dacă a modificat doar fișierele din
  `iesiri` lui.
- **Soluția durabilă pentru Python** (PEP 723 + `uv run`, ca superboris să nu depindă de `python3` din PATH): propusă,
  necerută încă.

## Jurnal cronologic

- 2026-11-26 16:31 — cauza R1 găsită în transcriere; copia instalată adusă la `origin/main` (doar #24, CI).
- 2026-11-26 16:34 — worktree `ramase-runda2` din 024477a; suita de bază verde pe 3.13 și 3.15.
- 2026-11-26 16:35 — PR draft #27; revizia specificației pornită (2 lentile).
- 2026-11-26 16:37 — utilizatorul: „rezolvă toate” → R1–R4 + R5 (îngrădirea scrierii) în locul worktree-ului.
- 2026-11-26 16:45 — revizia specificației: 22 de observații (blocant: potrivirea fnmatch în `restaureaza`); specificația v2.
- 2026-11-26 16:47 — implementarea pornită ca workflow `wf_f581f399-b52`: hook, `graf.py` (R2–R5), text, în paralel; apoi 3 verificatori, reparații, completitudine.
- 2026-11-26 ~17:07 — workflow-ul încheiat (8 agenți, fără erori): implementarea, 11 constatări de verificare, 7 reparate.
- 2026-11-26 17:10 — verificarea mea: `src/**/*.py` × `src/a.py` scăpa de regula 2 (`**/` reparat doar în `in_iesiri`);
  reparat în `suprapuse` cu test care a picat întâi. Suita: 559 trecute, 1 sărit, pe 3.15, 3.13, 3.14; grafurile
  reale pe copii neschimbate.
- 2026-11-26 17:13 — versiunea 0.2.17 (PR #28 deschis de altă sesiune își luase 0.2.16), CHANGELOG, ANALIZA; suita 559/1 pe 3.15, 3.13, 3.14.
- 2026-11-26 17:15 — revizia pe diff, runda 1, pe 5148c30: niciun blocant; formularea despre hook din CHANGELOG/ANALIZA îngustată (eticheta goală sau în backtick-uri); observația `web/` × `web` în avertismentul „poate fi împărțit” respinsă (mulțimile comparate vin din aceeași listă `iesiri`).
