# Jurnal de lucru — paralelism în planuri (v0.2.15)

> **Arhivă.** Lucrul s-a încheiat pe 26.11.2026: PR #23 îmbinat, eticheta și release-ul `v0.2.15`. Ramura și worktree-ul de mai jos nu mai există; cifrele și stările sunt cele de la momentul lor (de exemplu „azi pică 8 teste” e starea de dinainte de 0.2.11).

Ramura `paralelism-plan`, worktree `~/code/superboris-paralelism`. Fișierul ăsta ține ținta, criteriile, ce e făcut și ce
rămâne. Se actualizează la fiecare pas și se recitește înainte de livrare.

## Ținta

Planurile noi rulează în paralel acolo unde munca se împarte, iar o rulare arată singură cât paralelism a avut.
Concret: plannerul nu mai pune un singur nod `teste` de care atârnă tot, `graf.py valideaza` respinge muchiile
`depinde_de` fără fișier consumat și nodurile care pot rula deodată și scriu același fișier, iar jurnalul și retro-ul
arată lățimea grafului și concurența măsurată. Totul merge identic pe macOS și pe Windows.

## De ce (măsurat pe 26.11 din jurnalele a 9 rulări reale)

- Runner-ul e deja paralel (fir pe nod, `max_taburi` 6), dar concurența medie a nodurilor a fost 1,00–1,51.
- În 5 din 6 planuri cu teste, un singur nod `teste` e rădăcina tuturor: 39,7 din 52,6 min de execuție la
  Dashboard_Robot_Paralel. Cauza e regula maker/checker din `graf/templates/planner_extra.md`.
- Planuri lanț (lățime 1 pe fiecare nivel): Dashboard_Robot_Paralel, Quorum_Sensing_LLM, graf_v0_3, graf_v0211.

## Specificația (v2, după revizia din 26.11)

### S1. Teste pe modul (textul plannerului)

- `planner_extra.md` (în locul rândului maker/checker) și `SKILL.md` (pasul 1, rândul cu testele de acceptare, plus
  bulleturile existente din „Maker / checker”, fără bullet nou la final):
  - **teste pe modul:** testele de acceptare le scrie `teste_<modul>`, înaintea modulului, ca nod `cod` cu `critic: 1`.
    Implementarea depinde de el, îi trece fișierele de test în `intrari` și pune în `protejat` doar fișierele de test
    ale modulului (`tests/test_<modul>*`), niciodată `tests/**` sau `src/**` cât rulează noduri paralele;
  - un singur nod `teste` rămâne corect când există un singur modul, când modulele scriu același fișier sau când
    testele unui modul execută cod din altul. Testele de integrare (pagina peste cinematică) stau la nodul care
    consumă și depind de modulul consumat;
  - **muchie = fișier:** pentru fiecare `depinde_de`, nodul trece în `intrari` un fișier al dependenței. Fără fișier,
    ambele noduri primesc aceeași resursă în `resurse` (gpu, licență CAD, port). `intrari` nu se inventează;
  - `critic: 2` doar la nodul de teste cu cel mai mare cost al greșelii; lățimea unui nivel ≤ `max_taburi`.
- `SKILL.md`, pasul 1, înainte de „Apoi `graf.py run`”: Claude rulează `graf.py valideaza <graf.yaml>` și repară
  erorile. Un avertisment „graf lanț” sau „poate fi împărțit” fie se rezolvă, fie primește motivul în `decizii.md`.
- Criticii planului (perspectiva din `revizuieste_planul`) primesc raportul determinist (lățime, erori,
  avertismente) și regula: un nod de teste unic e serializare doar dacă implementările pe care le deblochează sunt
  în fișiere diferite și independente. Nodurile care scriu același fișier sau împart o resursă rămân în serie.
- `brief_meta.md`: câmpurile `intrari` și `resurse` în lista câmpurilor; orice muchie adăugată cere un fișier în
  `intrari` sau o resursă comună.
- `graf_exemplu.yaml`: forma nouă (teste pe modul, `intrari`), trece prin `valideaza` fără avertismente.

### S2. Poarta deterministă

Câmpuri noi, opționale: `intrari` (fișierele produse de alte noduri pe care nodul le citește) și `resurse` (ce nu
poate folosi decât un nod odată). Amândouă intră în `CAMPURI_NOD`, deci apar în `plan_efectiv.yaml`, la critici și
la Meta.

Funcția `probleme_paralelism(noduri, dir, noi=None, exceptii=(), strict=False, max_taburi=None)`, fără efecte, întoarce
`{"erori": [...], "avertismente": [...], "latime": [...]}`:

- **Intrare robustă:** `depinde_de`, `iesiri`, `intrari`, `protejat`, `resurse` pot fi listă, șir sau lipsă (None/șir
  → listă). Funcția nu aruncă pe tipuri ciudate.
- **Normalizarea căii (`norm`):** `\` → `/`; `~` expandat; o cale absolută sub `dir` devine relativă (comparație fără
  majuscule, inclusiv `C:/...`); `posixpath.normpath`; fără `./`; `casefold()`. Suprapunerea se face pe căi
  normalizate: egalitate; `.` acoperă tot; intersecția celor două tipare (`*` trece de `/`, ca în `restaureaza`;
  `?` e un caracter; `[` e literal, ca în rutele Next.js); folder-părinte literal (`web` acoperă `web/index.html`
  și `web/*.html`; un tipar nu e luat drept folder, altfel `src/*.py` și `src/*.js` s-ar suprapune). Același rezultat pe macOS și Windows.
- **Ordinea:** `a` și `b` sunt neordonate dacă niciunul nu e strămoșul celuilalt prin `depinde_de`.
- **Muchiile (regula 1), pentru nodul `n` și fiecare `d` din `depinde_de`, fără muchiile spre nodurile din `exceptii`:**
  - `strict` și `n` fără cheia `intrari` → eroare: „depinde de …, dar nu are `intrari`”. Fără `strict`: un singur
    avertisment pentru toate nodurile de felul ăsta. Nu se aplică grafurilor în care toate nodurile au `tip: analiza`;
  - `d` fără `iesiri` și fără `resurse` → avertisment: muchia nu se poate verifica;
  - dacă `n` are cheia `intrari`: muchia e justificată când `intrari(n) ∪ iesiri(n)` se suprapune cu `iesiri(d)` sau
    când cele două au o resursă comună. Altfel e eroare. `protejat` NU justifică nimic: e doar interdicție de scriere;
  - `intrari` care acoperă tot (`.`, `*`, `**`, `**/*`) pe un nod cu dependenți → eroare: doar un nod final (de
    exemplu integrarea) poate citi tot.
- **Siguranța perechilor neordonate (regula 2):**
  - `iesiri` suprapuse → eroare: scriu același fișier în același timp;
  - `protejat` al unuia suprapus cu `iesiri` ale celuilalt → eroare (incidentul fanuc din 22.11);
  - aceeași resursă → eroare: trebuie legate cu `depinde_de`.
  - `intrari` ale unuia suprapuse cu `iesiri` ale celuilalt → eroare: ar citi un fișier pe jumătate scris (revizia 4);
  - la Meta, perechile cu un nod deja aprobat (și nereluat) nu se judecă: nodul acela nu mai rulează (revizia 4).
- **Avertismente de formă (regula 3):**
  - **graf lanț:** ≥ 3 noduri de lucru (fără cele din `exceptii`), lățimea maximă 1 și cel puțin o muchie care nu e scriere comună sau resursă comună;
  - **poate fi împărțit:** un nod `T` are doi dependenți neordonați ale căror `intrari` folosesc părți nevide și
    disjuncte din `iesiri(T)`. Mesajul spune ce citește fiecare;
  - lățimea maximă > `max_taburi`.
- **Domeniul:** cu `noi` dat, erorile și avertismentele pe noduri se raportează doar pentru nodurile din `noi` și
  pentru perechile care ating un nod din `noi`.
- **`latime`:** câte noduri are fiecare nivel (nivel = 1 + nivelul maxim al dependențelor).

Unde se folosește:

- **`graf.py valideaza <fișier>`:**
  - **graful principal**, când `nume == graf.yaml` sau documentul are cheia `rulare`: se validează nodurile din yaml
    (`R.din_yaml`), cu `strict=True`, `exceptii` = nodurile cu `tip: planner` și `max_taburi` din `rulare`. Un graf
    fără noduri tipărește „OK: 0 noduri (nodurile vin de la planner)”;
  - **fragmentul**, altfel (ca azi, cu plannerul = `f.stem`): `tot` refăcut, `noi` = nodurile fragmentului,
    `exceptii = {f.stem}` ∪ plannerii, `strict=True`.

  Erorile dau `INVALID` (exit ≠ 0, fără traceback), împreună cu avertismentele, ca plannerul să vadă tot dintr-o
  singură rulare. Fără erori, avertismentele se tipăresc după „OK:”, cu exit 0.
- **La rulare** (helperul `forma(declanșator)`, într-un `try/except` care loghează `forma_eroare`): evenimentul
  `forma` se scrie după revizia planului și înainte de poarta de aprobare, după `adauga_graf_nou` (sub lock) și după
  `aplica_meta` cu schimbări. Conține lățimea și erorile și avertismentele, cu `strict=False`, iar `exceptii` sunt
  plannerii plus nodurile care au scris fragmente (`_graf/graf_nou/*.yaml`). Nu oprește niciodată rularea.
  `graf_propus.md` începe cu lățimea și avertismentele, ca utilizatorul să le vadă la aprobare.
- **`aplica_meta`:** după `verifica_graf(tot)`, doar regula 2 (siguranța), pe perechile care ating nodurile adăugate
  sau modificate de decizie. O eroare → `ValueError`, adică `meta_decizie_invalida`, ca la orice decizie invalidă.
  Regula 1 nu se aplică la Meta, ca rulările vechi reluate să nu-și piardă deciziile. Se resping doar hazardurile
  noi: unul care exista deja în graful dinainte (fanuc) nu blochează un `reia` simplu.

### S3. Măsura în retro

Funcția pură `concurenta(evenimente, ids)` lucrează pe ordinea liniilor din jurnal (`log` scrie sub lock), iar `t`
dă doar ponderea de timp:

- **Segmentul:** se deschide la primul `start` cu `nod.split('~')[0] == id` după verdictul anterior și se închide la
  următorul `aprobat`/`esuat`/`eroare` cu `nod == id` (`eroare` = nodul a căzut cu excepție).
- **Evenimentul nou `pornire`** (scris la începutul fiecărui `run()`) închide toate segmentele deschise. Intervalul
  dinaintea lui nu se socotește activ, ca timpul mort al unui runner oprit să nu intre în calcul.
- **Rezultatul:** `minute_nod` (suma segmentelor), `minute_activ` (timpul cu ≥ 1 segment deschis),
  `medie = minute_nod / minute_activ` („-” dacă e 0) și `maxima`.
- **`ids`:** nodurile din `stare["noduri"]` care nu încep cu `_`.
- **În retro**, rândul: „Paralelism: lățime pe nivel […] (graful efectiv, din `self.noduri` după join); concurență
  medie X, maximă Y (Z min-nod în W min cu cel puțin un nod activ)”. Jurnalele vechi, fără `pornire`, se socotesc
  ca o singură pornire.

### S4. Interpretorul din comenzile generate (macOS + Windows)

Comenzile pe care le rulează runner-ul sau plannerul în shell (`verifica_analiza`, `VALIDEAZA`, nodul `plan` din
`auto`) folosesc interpretorul runner-ului în loc de `python3` din PATH (pe macOS 3.15 fără PyYAML, pe Windows
posibil aliasul din WindowsApps). **A intrat în `main` în paralel, prin PR #21 (0.2.11, `python_curent`)**; la
merge s-a păstrat varianta din `main`, iar testele C12 din `test_paralelism.py` o acoperă și pe ea.

## Revizia specificației (26.11, 3 lentile independente, 28 de observații)

Acceptate, cu locul unde au intrat:

| Observația | Unde a intrat |
|---|---|
| dispecerat graf principal / fragment | S2, „Unde se folosește” |
| `protejat` scos din justificarea muchiei (blocant, două lentile) | S2, regula 1 |
| `protejat` × `iesiri` între noduri paralele (blocant) | S2, regula 2 |
| `intrari` în `CAMPURI_NOD` | S2, primul paragraf |
| normalizarea căilor (`~`, absolute, `..`, `\`, majuscule) | S2, „Normalizarea căii” |
| măsura pe segmente și ordinea liniilor | S3 |
| locul evenimentului `forma` și `try/except` | S2, „La rulare” |
| criticii primesc raportul determinist | S1 |
| `valideaza` cerut în pasul 1 din SKILL | S1 |
| Meta trece prin regula 2 | S2, `aplica_meta` |
| `resurse` pentru muchiile fără fișier (GPU, licență) | S2, primul paragraf + regula 1 |
| teste pe modul doar când modulele sunt independente; `critic: 1` | S1 |
| avertismentul „poate fi împărțit” | S2, regula 3 |
| lățimea față de `max_taburi` | S2, regula 3 |
| C8/C9/C10 cu probe care pică pe codul vechi | criteriile de mai jos |
| fără editări în `conftest.py` și în zona `graf.py` 839–1294 a PR-ului #22 | constrângere pentru implementare |

Respinse sau amânate:

- **Intrările „de proză” (cu spații, `<`, `(`) → avertisment: respinsă.** Căile reale au spații (`untitled
  folder`), deci detectorul ar da fals-pozitive.
- **Regula „totul sau nimic” pentru `intrari`: înlocuită.** `valideaza` e strict (orice nod cu `depinde_de` are
  `intrari`), iar rularea rămâne îngăduitoare. Așa grafurile vechi merg ca înainte, iar planurile noi nu pot ocoli
  regula omițând câmpul.
- **`restaureaza` care strică lucrarea unui vecin aprobat: amânată.** Bug vechi, la runtime. Poarta nouă îl previne
  pe planurile validate (regula 2). Rămâne în „Găsite, nefăcute”.

## Criterii de acceptare (fiecare cu proba ei)

| # | Criteriu | Proba |
|---|---|---|
| C1 | S1 e în `planner_extra.md`, `SKILL.md` (pasul 1 + Maker/checker), `brief_meta.md`; vechea formulare „un nod separat, ÎNAINTE de implementare” a dispărut peste tot | grep cu șir de control (un șir care știu că există) + citire |
| C2 | Muchie fără fișier consumat → `INVALID`; cu fișierul în `intrari` → OK; `protejat: [src/**]` nu mai scapă muchia | test care pică pe codul vechi; perturbarea întoarce rezultatul |
| C3 | Muchie justificată prin `intrari` (teste), prin ieșire comună și prin resursă comună → OK | test |
| C4 | Perechi neordonate: `iesiri` comune, `protejat`×`iesiri`, resursă comună → `INVALID`; legate printr-o muchie sau ordonate tranzitiv → OK | test + perturbare |
| C5 | Normalizare: `tests/test_*.py` ⊇ `tests/test_kin.py`; `web/` ⊇ `web/index.html`; `~`, cale absolută sub `dir` (și `C:/...`), `..`, `\`, majuscule → același rezultat ca pe macOS | test cu căi de Windows și de macOS |
| C6 | Avertismente: lanț (≥ 3, lățime 1), „poate fi împărțit”, lățime > `max_taburi`; nu apar pe lanțul de scrieri comune; exit 0 | test |
| C7 | `valideaza` pe `_graf/graf.yaml`, pe `_graf/analiza/graf.yaml`, pe un graf fără noduri și pe fragment (muchia spre planner nejudecată; erorile doar pe nodurile noi): rezultat corect, fără traceback | teste CLI |
| C8 | Grafurile vechi rulează ca înainte (suita veche verde). Pe copiile celor 17 grafuri cu noduri din `~/Downloads` (cu `plan_efectiv.yaml` unde există): `valideaza` nu aruncă excepții, iar erorile sunt doar „fără `intrari`” și hazardurile reale (fanuc: `protejat`×`iesiri`). Helperul `forma` nu aruncă pe niciunul. Perturbare: o copie completată cu `intrari` corecte → OK, una cu `intrari` greșite → `INVALID` | script pe copii (`rulare.dir` mutat pe copie) |
| C9 | Concurența: 2 noduri independente rulează efectiv deodată (builder fals cu `threading.Barrier(2)`, care pică dacă rulează serial) → maximă 2; lanț → 1; test unitar `concurenta` pe evenimente sintetice (pauză după `pornire` nesocotită, nod reluat = două segmente) | teste |
| C10 | Evenimentul `forma` după revizia planului, după `graf_nou` și după `aplica_meta`; `graf_propus.md` începe cu lățimea; criticii planului primesc raportul; `intrari` în `plan_efectiv.yaml`; Meta cu scriere comună → `meta_decizie_invalida` | teste |
| C11 | `graf_exemplu.yaml` trece prin `valideaza` fără avertismente; numele `intrari` și `resurse` apar în `planner_extra.md`, `SKILL.md`, `graf_exemplu.yaml`, `brief_meta.md` și `CAMPURI_NOD` | test mecanic |
| C12 | S4: suita trece și cu `python3` din PATH = Homebrew 3.15 fără PyYAML (azi pică 8 teste) | suita rulată cu PATH-ul obișnuit |
| C13 | Versiunea 0.2.15 (după 0.2.11–0.2.14 din `main`), intrare în `CHANGELOG.md`, secțiune în `docs/ANALIZA.md`, regulile învățate de pe `main` mutate aici | `livrare.py --proba` |
| C14 | Livrare: revizie independentă pe diff, raport pe PR, merge, tag, release GitHub cu arhiva, copia instalată la zi și verde | `gh release view`, `git -C ~/code/superboris log -1`, suita din copia instalată |

Netestabil aici: o rulare pe Windows real. Testele simulează căile de Windows; proba pe o mașină Windows rămâne
la utilizator (sau la o sesiune pe Windows) și se spune ca atare.

## Stare

### Făcut

- [x] Măsurat profilul celor 9 rulări (scriptul `profil_rulari.py` din scratchpad-ul sesiunii).
- [x] Testele de bază pe `main`: 346 trecute, 1 sărit, cu `python3` → 3.13. Cu `python3` = 3.15 din PATH pică 8.
- [x] Worktree + ramură `paralelism-plan` din `origin/main` (c295f10).
- [x] Regulile învățate necomise de pe `main` (1 în `reguli_builder.md`, 3 în `reguli_planner.md`, scrise de Meta pe
      26.11 la dexterous_dashboard) aplicate aici; sha256 al fișierelor de pe `main` notat ca să verific la livrare că
      nu s-au schimbat între timp.
- [x] PR draft #23 deschis cu primul commit (jurnal + reguli).
- [x] Revizia specificației de agenți independenți (3 lentile, 28 de observații, 4 blocante), apoi specificația v2.

### De făcut (în ordine)

1. [x] S2 + S3 + S4 în `graf.py`, cu testele întâi, în `graf/tests/test_paralelism.py` (89 de cazuri; pe codul vechi
       picau 75 din 76 la prima versiune a fișierului).
2. [x] S1 în `planner_extra.md`, `SKILL.md`, `brief_meta.md`, `graf_exemplu.yaml`, `README.md`.
3. [x] Verificare: 3 lentile (12 constatări: 10 reparate cu test, 1 respinsă), critic de completitudine, apoi eu:
       aliasurile de cale în ambele sensuri și avertismentele lângă erori (fiecare cu test care a picat întâi), C8 pe
       copii, suita pe 3 interpretoare.
4. [x] Versiunea 0.2.10+10, secțiunea din `docs/ANALIZA.md` (+ „Ce a rămas” actualizat); după merge-ul lui `main`
       (0.2.11, PR #21) versiunea a devenit 0.2.12, iar după #22 (alt 0.2.12, herdr-oficial) 0.2.13, cu intrare
       în `CHANGELOG.md`.
5. [x] Commit-urile de cod, push (2f01bb6 cod, f031c2e text, 42e69a0 versiune).
6. [x] Revizie independentă, runda 1 (pe 42e69a0): „se poate face merge”, 0 defecte blocante, 7 observații minore,
       toate verificate pe cod și respinse cu motiv (lista e în comentariul de pe PR #23). Runda 2 (pe c3a25ff):
       un defect real, două glob-uri care se intersectează (`src/*.py` și `src/a*`) nu erau văzute ca scriere comună,
       reparat cu test, împreună cu citirea nodurilor sub lock în `raport_forma`; 4 observații minore respinse cu
       motiv; o notă (interpretorul din comenzile generate). Runda 3 judecă diff-ul cu reparațiile.
7. [x] Pe `main`: restaurez cele două fișiere de reguli (după ce verific că sha256 e cel notat), ca `livrare.py` să
       găsească copia instalată curată.
8. [x] `livrare.py --proba`, apoi `livrare.py --zip ~/Downloads/superboris_v0.2` (cu interpretorul care are pytest).
9. [x] Release pe GitHub pe eticheta v0.2.15, cu arhiva.
10. [x] Reverificare finală C1–C12: tabelul de mai jos. C13–C14 sunt pașii de după acest commit (merge, tag,
        release) și au dovada în PR #23, în release-ul v0.2.15 și în raportul final din conversație.

### Reverificare finală (26.11, 15:55, pe 42e69a0)

| # | Rezultat | Dovada |
|---|---|---|
| C1 | trece | șirul vechi „un nod separat” există pe `origin/main` (SKILL.md:55 și :140, planner_extra.md:20), deci grep-ul merge; în HEAD nu mai apare (în afară de aserțiunea testului) |
| C2–C7 | trec | secțiunile C2–C7 din `graf/tests/test_paralelism.py`: verzi; pe codul vechi picau |
| C8 | trece | 29 de cazuri pe copii (20 de foldere + 9 variante `plan_efectiv`): 0 excepții; erori doar „fără `intrari`” și cele 3 hazarduri reale de la fanuc; five-bar cu `intrari` corecte → OK, cu un fișier greșit → `INVALID` |
| C9 | trece | doi builderi ținuți până sosesc amândouă briefurile → maximă 2; testul pică dacă nodurile devin dependente; lanț → 1; teste pe evenimente sintetice |
| C10 | trece | secțiunea C10: `forma` după plan, `graf_nou` și Meta; `graf_propus.md`; raportul la critici; `intrari` în `plan_efectiv.yaml`; Meta respinge doar hazardurile noi |
| C11 | trece | `test_exemplul_si_textele_planului_folosesc_intrari_si_resurse` + câmpurile în `CAMPURI_NOD` |
| C12 | trece | suita cu `python3` = 3.15 (fără PyYAML) în PATH: 435 trecute, 1 sărit (pe `main`: 8 eșecuri); mutația înapoi la `python3` → 17 eșecuri |
| întreg | trece | `test_paralelism.py`: 89 trecute; suita: 435 trecute, 1 sărit, pe 3.13 (cu `python3` 3.15 și 3.13 în PATH) și 3.14 |

Neprobat: Windows real; o rulare cu agenți reali în herdr pe un plan cu teste pe modul (prima rulare reală o va
arăta în `retro.md`, la rândul „Paralelism”).

### Găsite, nefăcute

- `restaureaza` (graf.py ~1650) restaurează la copia veche un fișier scris între timp de un nod vecin deja aprobat,
  deci îi strică lucrarea și respinge nodul curent pe nedrept (reprodus de revizie). Poarta nouă îl previne pe
  planurile validate; reparația la runtime rămâne pentru o rundă separată.

- Comenzile generate de runner conțin calea absolută a interpretorului (`sys.executable`): o rulare reluată pe altă
  mașină sau după dezinstalarea acelui Python are nevoie de verificările regenerate (observație din revizia 2).
- Un tipar care începe cu `*` (`*/a.py`) față de un folder literal (`src`) nu e văzut ca suprapus; regula de folder
  merge doar pentru folderele literale.

- Hook-ul cuvântului magic (`superboris/superboris_hook.py`) se declanșează și pe un mesaj venit de la altă sesiune
  Claude (`<cross-session-message …>`): pe 26.11, ~17:00, mesajul sesiunii de audit („nu ating superboris…”) a dat
  `SUPERBORIS ACTIVAT`, deși utilizatorul nu scrisese nimic. Nu s-a pornit nimic. Filtrul acoperă notificările de
  sarcini și textul lipit, nu și mesajele între sesiuni; reparația, cu test, într-o rundă separată. PR #26 (0.2.14,
  altă sesiune) a acoperit `<agent-message>`, nu și cazul ăsta; ipoteză neprobată: blocul `<system-reminder id=…>`
  se închide cu `</system-reminder id=…>`, iar închiderea cu `id` e recunoscută doar la `pasted_content`.

### Amânat / decizia utilizatorului

- **Meta-Agentul pe drumul critic** (`meta: mereu` ține nodurile din aval; 0,5–9 min pe muchie, ~22 min la fanuc).
  Variante: `meta: la_probleme` implicit sau Meta asincron cu anularea nodurilor din aval. Nu e în runda asta.
- **Worktree pe nod paralel:** după ce planurile chiar devin late.
- **`python3` din PATH e Homebrew 3.15.2 fără PyYAML** (actualizat pe 25.11, 23:15). `graf.py` pornit cu el nu merge.
  S4 repară comenzile generate de runner, dar comanda de pornire din `SKILL.md` (`python3 -u …/graf.py`) rămâne a
  mediului: PyYAML în 3.15 sau ordinea din PATH, decizia utilizatorului.
- **PR #22** (altă sesiune, v0.2.10+9, `herdr-oficial`) e deschis. Conflicte sigure: `plugin.json` și
  `docs/ANALIZA.md`. Dacă #22 intră primul, aduc `origin/main` aici; dacă intră al meu primul, #22 are nevoie de
  `git merge origin/main` și de versiunea +11.

## Jurnal cronologic

Orele sunt cele ale commit-urilor și ale rezultatelor agenților. Până la 16:00, intrările de după 15:00 aveau ore
estimate, nu citite de pe ceas (unele până la 17:20); au fost corectate pe 26.11, la 16:01.

- 2026-11-26 14:47 — worktree creat, regulile învățate aplicate, jurnalul scris.
- 2026-11-26 14:48 — PR draft #23 deschis (commit-ul cu jurnalul și regulile).
- 2026-11-26 14:56 — revizia specificației: 3 lentile, 28 de observații (4 blocante), fără erori de agent.
- 2026-11-26 15:02 — specificația v2 + criteriile C1–C14; utilizatorul cere să meargă pe Windows și pe Mac.
- 2026-11-26 15:03 — commit 7eea7e2 (specificația v2) urcat; implementarea pornită ca workflow `wf_656911b6-d2c`:
  cod + text în paralel, 3 verificatori, reparații, critic de completitudine.
- 2026-11-26 ~15:19 — workflow-ul încheiat: 7 agenți, fără erori; implementare + 12 constatări de verificare.
- 2026-11-26 15:19–15:25 — reparațiile mele: `norm` cu aliasuri în ambele sensuri, avertismentele tipărite și lângă erori,
  justificarea avertismentelor fără `decizii.md` pe fluxul fără analiză. C8 pe copii: 29 de cazuri, 0 excepții, erori
  doar „fără `intrari`” + cele 3 hazarduri reale de la fanuc; perturbarea five-bar întoarce rezultatul. Concurența pe
  jurnale reale: fanuc 1,31 (maximă 3), five-bar 1,16. Suita: 435 trecute, 1 sărit, pe 3.13 (cu `python3` 3.15 și
  3.13 în PATH) și 3.14. Corectură: cifra 1,12 pentru fanuc, spusă de mine utilizatorului din revizie, nu se reproduce;
  măsura nouă dă 1,31 pe jurnalul vechi, fără marcaje `pornire`.
- 2026-11-26 15:27 — revizie independentă, runda 1, pe 42e69a0: „se poate face merge”, 7 observații minore,
  respinse cu motiv după verificare pe cod.
- 2026-11-26 15:29 — reverificare finală C1–C12 (tabelul de mai sus); jurnalul încheiat; urmează runda 2 a reviziei.
- 2026-11-26 15:31–15:35 — revizie independentă, runda 2, pe c3a25ff: un defect real (glob × glob), reparat cu test; la
  reparație, primul fix dădea fals-pozitiv `src/*.py` × `src/*.js` (prins de același test), corectat. Suita: 445
  trecute, 1 sărit, pe 3.13 (cu `python3` 3.15 în PATH) și 3.14; C8 refăcut pe copii, aceleași rezultate.
- 2026-11-26 15:39 — revizie independentă, runda 3, pe 4ee454e: blocant — `main` a avansat cu PR #21 (0.2.11,
  îmbinat de altă sesiune în timpul rundei) și ramura intra în conflict în `graf.py` (aceleași trei comenzi
  generate, reparate și în `main` cu `python_curent`) și `plugin.json`. Plus două reale: folder literal × tipar
  (`web` × `*.html`) nevăzut ca suprapus și `valideaza` pe `graf.yaml` care crea foldere lângă el; două minore
  respinse (mascarea pe pereche la Meta, deja respinsă în runda 2; regulile învățate din PR).
- 2026-11-26 15:45–15:47 — merge `origin/main` (fără rebase, fără force-push): păstrat `python_curent` din `main`, scos
  `python()`; versiunea 0.2.12 + intrare în `CHANGELOG.md` (cerută de `tests/test_versions.py` din `main`); cele două
  reparații, fiecare cu test care a picat întâi. Suita: 453 trecute, 1 sărit, pe 3.13 (cu `python3` 3.15 în PATH) și
  3.14; `check_versions.py`: OK. Mesajul commit-ului 4ee454e a pierdut textul dintre backtick-uri (interpretat de
  shell); rescrierea istoriei cu force-push a fost refuzată de clasificator, deci mesajul corect stă în raportul de pe PR.
- 2026-11-26 15:49 — `main` a avansat iar: PR #22 (herdr-oficial, tot 0.2.12) îmbinat de altă sesiune. Al doilea
  merge `origin/main`: conflicte doar în `CHANGELOG.md` și `docs/ANALIZA.md` (ambele cu o intrare 0.2.12); păstrată
  intrarea lor, a mea devine 0.2.13. Regulile învățate mutate de ambele ramuri apar o singură dată. Suita: 466
  trecute, 1 sărit, pe 3.13 și 3.14; `test_paralelism.py`: 104; `check_versions.py`: OK. Cerut sesiunii de audit
  (sara-a9) să nu îmbine #24 (Dependabot) până intră #23.
- 2026-11-26 15:50 — văzut pe viu: hook-ul cuvântului magic activat de un mesaj între sesiuni (notat la „Găsite,
  nefăcute”); nu s-a pornit nimic.
- 2026-11-26 15:53–15:57 — revizie independentă, runda 4, pe ceda597: niciun blocant; două goluri reale, reparate cu test
  care a picat întâi: citirea fără muchie spre producător (`b` citește ce scrie `a` fără `depinde_de`, poarta zicea
  OK) și Meta respins lângă un nod deja aprobat; plus indicația de reparație în mesajul muchiei doar de ordine. Un
  test vechi al meu număra erorile (2) și a trecut la cele 4 erori anume. Respinse cu motiv: `*.py` × `Makefile`
  (prețul documentat), `iesiri` ca șir (comportament vechi), comentariul despre `restaureaza` (corect). Suita: 469
  trecute, 1 sărit, pe 3.13 și 3.14; C8 pe copii neschimbat. Actions nu rulează pe repo: facturarea contului
  blochează joburile („recent account payments have failed”), deci CI-ul și release.yml pică fără să pornească.
- 2026-11-26 15:58 — revizie independentă, runda 5, pe 8f03a73: niciun blocant, 4 observații minore lăsate pentru
  o rundă viitoare (lista e pe PR #23). Raportul `Revizuit: 8f03a73…` pus pe PR la 15:59.
- 2026-11-26 16:00 — `livrare.py --proba` refuză: `main` avansase cu PR #25 (README, 0.2.13, îmbinat la 15:59 de
  altă sesiune), deci versiunea și eticheta 0.2.13 erau luate. Al treilea merge `origin/main`: conflicte doar în
  `CHANGELOG.md` și `docs/ANALIZA.md`; intrarea lor rămâne 0.2.13, a mea devine 0.2.14. Orele din cronologie,
  estimate până acum, corectate după commit-uri.
- 2026-11-26 16:03 — runda 6 a reviziei, pe 617617b: niciun blocant; raportul pus pe PR; `livrare.py --proba` verde.
- 2026-11-26 16:04 — `livrare.py` refuză: în minutul dintre probă și livrare a intrat PR #26 (hook, 0.2.14, altă
  sesiune). Al patrulea merge `origin/main`, aceleași două fișiere de istoric; versiunea devine 0.2.15.
