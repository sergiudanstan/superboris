# superboris

> **In English, briefly:** two Claude Code skills that run a task as a graph of LLM agents from several model families (OpenAI codex, Gemini, Grok, Mistral, Qwen, DeepSeek, Claude) in herdr terminal tabs. An analyst team writes the analysis first, Claude writes the plan, and the runner executes each node as a loop of builder → deterministic check → critics from a different model family → escalation to a stronger model. CHANGELOG, CONTRIBUTING and SECURITY are in English; the rest of the documentation is in Romanian.

Două skill-uri pentru Claude Code care rulează o sarcină ca graf de agenți LLM în taburi herdr:

- **`graf/`** — motorul. `scripts/graf.py` deschide singur taburi cu agenți din mai multe familii de model (codex, agy/Gemini, qwen, vibe/Mistral, claude) și rulează pe fiecare nod bucla builder → verificare deterministă → critici din altă familie → escaladare la un model mai puternic.
- **`superboris/`** — cuvântul magic. Un hook `UserPromptSubmit` activează metoda când scrii `superboris <sarcina>`, iar un mod colorează cuvântul în câmpul de scriere.

**Stare:** repo privat, în folosire de autor; fără licență (proprietar). Versiunea curentă e în `superboris/.claude-plugin/plugin.json`, istoricul în [CHANGELOG.md](CHANGELOG.md).

## Ce face, pe scurt

Scrii o sarcină pe un rând, de exemplu `superboris fă un dashboard pentru celula delta, cu teste`. Sarcina nu o rezolvă un singur model, într-o singură conversație, ci o echipă de agenți din familii diferite de model: codex (OpenAI), agy (Gemini), grok (xAI), vibe (Mistral), qwen, opencode (DeepSeek) și claude (Anthropic). Agenții sunt deschiși automat în taburi herdr, pe mașina ta, pe abonamentele tale; singura excepție e opencode, care rulează pe credite DeepSeek plătite (vezi [Politică](#politică)). Claude din sesiunea curentă e dispecerul: scrie planul, iar runner-ul `graf/scripts/graf.py` îl execută, verifică fiecare bucată și predă mai departe ce nu trece.

Rezultatul e un folder în `~/Downloads/<nume>/` cu lucrarea, plus `_graf/`, unde se vede tot ce s-a întâmplat: analiza, planul, briefurile, răspunsurile, jurnalul și retro-ul.

## De ce așa

Metoda pornește de la trei lucruri văzute în lucrul cu agenți:

1. **Primele două rulări reale (22.11.2026) au pierdut timp pe o analiză făcută târziu, în mijlocul lucrului.** De aceea analiza vine prima, ca la un analist de business care lucrează câteva zile înainte de proiect.
2. **Un model care își verifică propria lucrare o aprobă.** De aceea, acolo unde nodul are `verificare`, „gata” înseamnă o comandă care iese cu 0 (teste, build, capturi verificate), scrisă înainte de lucru, iar criticul vine din altă familie de model decât autorul.
3. **Cotele abonamentelor se termină în mijlocul lucrului.** De aceea, când un agent rămâne fără tokeni, sarcina trece automat la altul, pe abonamente, nu pe plăți la token (cu excepția opencode, de mai sus).

Numele vine de la Boris Cherny, care conduce Claude Code: „My job is to write loops.” superboris pune o buclă pe fiecare nod și leagă buclele într-un graf. Ce a spus el și ce i se atribuie greșit: [docs/REFERINTE.md](docs/REFERINTE.md).

## Cum decurge o rulare

```mermaid
flowchart LR
    S[superboris sarcina] --> AN[Analiști: cerințe, tehnic, risc]
    AN --> SI[Sinteză: ANALIZA.md] --> PL[Claude scrie planul]
    PL --> RV[Doi critici + Meta-Agent] --> AP{Aprobi?}
    AP -->|da| EX[Noduri: builder → verificare → critici]
    EX --> CS[Critic de sistem] --> R[Rezultat + retro]
```

1. **Analiza.** Trei analiști lucrează în paralel, pe trei familii de model; implicit, cerințele pe codex, partea tehnică pe Gemini și riscurile pe vibe (un agent epuizat sau prea lent e înlocuit din lanțul `analiza`). O sinteză cu critic produce `_graf/analiza/ANALIZA.md`. La sarcinile mici analiza se sare; `cu analiză` / `fără analiză` hotărăsc explicit.
2. **Planul.** Claude transformă analiza în `_graf/graf.yaml`: noduri, adică bucăți de lucru cu fișierele lor (`iesiri`), dependențele dintre ele (`depinde_de`) și, pe fiecare nod, o `verificare`. Claude rulează fiecare verificare înainte s-o pună în plan: pe lucrarea corectă trebuie să iasă 0, pe una greșită dar plauzibilă, nenul.
3. **Revizia planului.** Doi critici din alte familii decât Anthropic judecă planul: fiecare cerință trebuie să ajungă la un nod și la o verificare, iar fiecare nod trebuie să-și merite locul. Meta-Agentul aplică observațiile corecte. Apoi rularea se oprește pentru aprobarea ta (la `superboris auto`, nu se oprește).
4. **Execuția.** Nodurile independente rulează în paralel (implicit până la 6 taburi). Pe fiecare nod: builderul lucrează, verificarea rulează, apoi unul sau mai mulți critici din altă familie judecă lucrarea. Ce e respins se reia imediat pe următorul model, mai puternic, din lanțul nodului (`graf/agenti.yaml`, de la slab la puternic), până la `max_iter` încercări. Un agent care nu merge (tace, rămâne fără tokeni, nu pornește) e înlocuit imediat de Claude, Sonnet sau Opus după tip (`preluare` în `agenti.yaml`). Un critic prea lent e înlocuit cu unul rapid; pragul de „lent” se adaptează la viteza măsurată a fiecărui agent. Meta-Agentul poate adăuga, rescrie sau reasigna noduri pe parcurs. Cu `rulare.aprobare_meta` (implicit activă când e activă aprobarea grafului, deci nu la `auto`; se oprește cu `aprobare_meta: false`), schimbările lui care depășesc planul aprobat nu se aplică singure: noduri noi, agenți din afara planului, alte `iesiri`, `protejat`, `verificare` sau `tip`, un `critic` mai mic, `fara_verificare` nou sau schimbat, `doar` scos, `escaladare` repornită, `cvorum` schimbat (libere rămân `brief`, `max_iter`, `intrari`, `resurse` și `depinde_de`). Nodurile scrise de planner intră în plan odată ce omul aprobă graful. La o astfel de schimbare, rularea se oprește ca la aprobarea grafului (exit 3, `graf_propus.md` arată acțiunile), `resume` le aprobă, iar `graf.py respinge_meta <graf.yaml> "motiv"` le respinge și îi dă Meta-Agentului refuzul ca feedback; o aprobare care nu se mai poate aplica ajunge și ea la Meta-Agent și în `retro.md`. `aplica_meta` e atomic: totul se validează pe copii, iar graful se schimbă o singură dată, la sfârșit, sau deloc; un câmp `null` unde se așteaptă listă și un brief cu date personale refuză schimbarea, la fel brief-urile din fragmentele plannerului. `escaladare` cere aprobare doar când acțiunea o repornește explicit. După ce omul a aprobat graful, un fragment de planner adăugat în timpul rulării intră direct în planul autorizat, fără o a doua aprobare: `aprobare_meta` păzește schimbările Meta-Agentului, nu pe ale plannerului. `retro.md` arată mereu diferențele față de planul aprobat, inclusiv la `auto`.
5. **Încheierea.** Criticul de sistem judecă tot rezultatul față de sarcina inițială. `_graf/retro.md` arată durata pe nod, escaladările, predările și timpul consumat de Meta-Agent, iar greșelile repetate devin reguli scrise (`graf/templates/reguli_*.md`), citite la următorul plan.

Un nod, așa cum apare în plan (exemplul complet: `graf/templates/graf_exemplu.yaml`):

```yaml
- id: cod
  tip: cod                          # alege lanțul de agenți din agenti.yaml
  brief: Scrie calc.py cu add și mul, plus test_calc.py cu pytest.
  iesiri: [calc.py, test_calc.py]   # fiecare fișier are un singur nod proprietar
  verificare: python3 -m pytest -q  # „gata” = iese cu 0
  critic: true                      # apoi îl judecă alt model
  max_iter: 3
```

Agenții lucrează implicit fără sandbox și fără confirmări; citește [De știut înainte de folosire](#de-știut-înainte-de-folosire) înainte de prima rulare.

## Instalare

Cerințe: Claude Code, herdr, [uv](https://docs.astral.sh/uv/) (sau Python 3.10+ cu PyYAML), și agenții pe care vrei să-i folosești, instalați și autentificați pe abonamentele tale (cei care lipsesc sunt săriți).

```bash
git clone https://github.com/sergiudanstan/superboris.git ~/code/superboris
~/code/superboris/install.sh
```

`install.sh` leagă cele două foldere în `~/.claude/skills` și adaugă hook-ul în `~/.claude/settings.json` (face întâi o copie). Dacă herdr e instalat și skill-ul lui oficial lipsește, îl scrie cu `herdr --skill` și îl leagă în `~/.claude/skills/herdr`: Claude îl încarcă înainte de fiecare rulare. Se poate rula de oricâte ori; nu șterge și nu suprascrie nimic. Cu `uv` în PATH, hook-ul pornește cu `uv run --script`: Python-ul și pachetele vin din antetul PEP 723 al scriptului, iar SKILL-urile pornesc runner-ul la fel, deci o versiune nouă de `python3` din Homebrew, venită fără PyYAML, nu-l mai oprește; un hook vechi scris de `install.sh` cu `python3` trece pe `uv`.


### Windows

Aceiași pași, în Git Bash (vine cu Git for Windows; e și shell-ul Bash al lui Claude Code). Ce e altfel:

- `uv` sau `python3` trebuie să fie în PATH (`python3` îl pune Python install manager); hook-ul și runner-ul citesc și scriu UTF-8 și fără `PYTHONUTF8`.
- Fără Developer Mode, Windows nu permite legături simbolice: `install.sh` face joncțiuni, care se poartă la fel (ce aduce `git pull` în repo ajunge direct în skill).
- Verificările nodurilor sunt comenzi POSIX și rulează în Git Bash (`CLAUDE_CODE_GIT_BASH_PATH`, altfel `Git\bin\bash.exe`), niciodată în WSL (nici prin lansatorul `bash.exe` din `WindowsApps`). La depășirea timpului se oprește tot ce au pornit, printr-un Job Object.
- Agenții lucrează în panouri PowerShell, unde o verificare POSIX nu poate fi rulată direct: brieful le dă comanda `graf.py verifica <graf.yaml> <nod>`, care o rulează exact ca runner-ul.
- Briefurile au BOM (fără el, `Get-Content` din Windows PowerShell strică diacriticele). Ce scriu agenții în UTF-16 (`>` din Windows PowerShell) sau în pagina de cod a sistemului (`Set-Content`) e citit corect, și de scanerul de secrete.
- Panourile herdr pornesc în PowerShell: comenzile din `agenti.yaml` folosesc `$HOME`, nu `~` (Windows PowerShell nu extinde `~` pentru programe). agy și vibe se caută în PATH când nu sunt la calea din `agenti.yaml`.

## Folosire

Într-o sesiune Claude Code deschisă într-un workspace herdr:

| Scrii | Se întâmplă |
|---|---|
| `superboris <sarcina>` | analiză (dacă sarcina o merită), plan, o oprire pentru aprobarea grafului, execuție |
| `superboris auto <sarcina>` | la fel, fără nicio oprire |
| `… cu analiză` / `… fără analiză` | forțează sau sare analiza inițială |
| `/graf resume <folder>` | reia o rulare oprită |

Cuvântul activează metoda doar scris ca atare. Între ghilimele, backtick-uri sau paranteze, într-o cale ori cu sufix (`superboris-ul`) e doar o mențiune.

Rezultatul unei rulări stă în `~/Downloads/<nume>/`, iar tot ce ține de rulare în `_graf/`: `analiza/ANALIZA.md`, `plan_efectiv.yaml`, `briefs/`, `raspunsuri/`, `log/evenimente.jsonl`, `retro.md`.

## Învățare

`invatare/` (doar biblioteca standard Python) face ca sesiunile Claude Code să învețe din corecturile utilizatorului și din greșelile proprii: lecția se scrie în locul potrivit (`~/CLAUDE.md`, memorie, `reguli_<rol>.md` sau skill-ul `invatare`), iar una care se încalcă din nou urcă pe scara text → pas de procedură → hook sau test, cu acordul tău pentru treptele 2 și 3. `install.sh` leagă skill-ul în `~/.claude/skills/invatare` și înregistrează hook-urile `Stop`, `SessionStart` și `UserPromptSubmit`. Procedura e în `invatare/SKILL.md`, registrul în `~/.claude/invatare/registru.jsonl`.

**Întrerupător:** creează fișierul `~/.claude/invatare/oprit` sau pornește sesiunea cu `INVATARE_OPRIT=1`: hook-urile ies fără să facă nimic. Agenții pornați de `graf.py` rulează oricum cu `INVATARE_OPRIT=1`. Hook-urile nu apelează modele; judecata e a lui Claude, în sesiune.

## Teste

```bash
cd ~/code/superboris
python3 -m venv .venv
.venv/bin/pip install --require-hashes -r .github/requirements-ci.lock
PATH="$PWD/.venv/bin:$PATH" python -B -m pytest
```

Cu uv, fără venv: `uv run --no-project --with pytest --with pyyaml python -B -m pytest`. Altfel, `PATH` trebuie să înceapă cu venv-ul: comenzile de verificare ale runner-ului apelează `python3`, iar acela are nevoie de PyYAML (altfel testele analizei pică cu codul 2). Pe un Python care are deja PyYAML, `python3 -m pytest -q` ajunge.

Testele rulează grafuri întregi pe un herdr fals, cu agenți scriptați: nu deschid taburi și nu consumă cotă. Orice schimbare în `graf.py` sau în hook vine cu testul ei.

### Verificare formală (Lean)

Gărzile din 0.2.36 au modele în Lean 4 (`graf/lean/`, doar Lean core, fără Mathlib), cu teoreme demonstrate fără `sorry`, `admit` sau axiome proprii:

- **Garda Meta** (`GardaMeta.lean`): o intervenție a Meta-Agentului care nu cere aprobare nu dă mai multă autoritate decât planul autorizat (noduri, agenți, `iesiri`, `protejat`, `verificare`, `tip`, `cvorum`, `critic`, dependențe), pe orice secvență de intervenții; aprobarea umană restabilește invariantul; un refuz lasă planul neschimbat; cu `aprobare_meta: false` nu se cere nimic; `aplica_meta` e atomic (o decizie invalidă nu schimbă nimic). Testul diferențial compară și aplicarea, nu doar garda: Python e mai strict decât modelul în 12 din 1042 de cazuri, toate la regula de paralelism, nemodelată.
- **CNP și IBAN** (`DatePersonale.lean`): specificația CNP-ului ca propoziții separate (lungime, cifre, dată cu ani bisecți și secol după prima cifră, județ, cifră de control), inclusiv în forma grupată; caracterizarea exactă a substituțiilor de o cifră pe care cifra de control nu le prinde (doar coliziunea de rest 1 ↔ 10); densitatea fals pozitivelor pe șiruri de 13 cifre (≈ 0,18 %); la IBAN, restul mod 97 incremental egal cu valoarea numerică, nicio substituție de o cifră și nicio transpoziție adiacentă care să păstreze un IBAN valid (inclusiv peste frontiera rearanjării), invarianța la majuscule, cifrele de control 02–98 și lungimea pe țară; tabelul de țări din `graf.py` e cerut identic cu cel din Lean.
- **Verificarea obligatorie și ieșirile stricte** (`Graf.lean`): un graf acceptat cu `verificare_obligatorie` are în fiecare nod `verificare`, `fara_verificare` nevid sau un tip scutit cu ieșiri doar în `_graf`; un nod respins pentru scriere în folderul comun nu a avut vecini neînrudiți activi în fereastra lui, deci nu se pedepsește nodul greșit; un fișier atins doar de comanda de verificare nu e atribuit builderului la nicio iterație, iar unul scris de builder rămâne al lui chiar dacă verificarea îl rescrie; un fișier creat de builder după pornirea nodului nu poate trece drept „readus”, oricâte commituri ar face; cu opțiunea oprită nu se respinge nimic.

Teoremele sunt despre model. Legătura cu codul Python e un test diferențial: generatoarele Lean (`lake exe vectori_meta`, `vectori_graf`, `vectori_date`) scriu în `graf/lean/vectori/` cazuri cu verdictul modelului, iar `graf/tests/test_lean_*.py` cer ca `graf.py` să dea același verdict, offline, fără Lean instalat. Fiecare test a fost probat cu o perturbare a codului Python, care l-a făcut să pice. Modelarea și cele două revizii independente au găsit defecte reale, toate reparate cu un test care pica înainte: la atribuirea scrierilor, `final` rămas la reluare, `start` cu precizie de o secundă, artefactele unei verificări picate, plafonul de 20 aplicat înaintea filtrării git, un fișier străin comis de builder și unul rescris de verificare; la garda Meta, agenții autorizați pierduți la o aprobare, `depinde_de` scos fără aprobare, `aplica_meta` neatomic (`[reia b, sterge b]` bloca rularea) și un fals pozitiv la `escaladare`; la IBAN, literele mici nedetectate și lipsa registrului de țări. Telefonul și emailul din detectorul de date personale nu au model formal.

```bash
cd graf/lean && lake build                     # demonstrațiile
lake exe vectori_meta > vectori/meta.json      # după o schimbare în model (la fel vectori_graf, vectori_date)
SUPERBORIS_LEAN=1 uv run --no-project --with pytest --with pyyaml python -B -m pytest graf/tests/test_lean_garzi.py
```

## CI și versiuni

`.github/workflows/ci.yml` rulează testele (Python 3.13; 3.14 fără a bloca merge-ul), verificarea că `plugin.json` și `CHANGELOG.md` au aceeași versiune și un job `security audit` (`pip-audit` pe `.github/requirements-ci.lock`, cu hash-uri, plus `zizmor` pe workflow-uri). La o etichetă `v*`, `release.yml` refuză publicarea dacă eticheta, manifestul și changelog-ul nu coincid, apoi creează release-ul GitHub cu o arhivă a sursei. Atestările de proveniență nu sunt disponibile pentru repo-uri private pe planul GitHub Free și nu se produc. Dependabot propune lunar actualizări grupate. Versionarea e SemVer; eticheta o pune `livrare.py` (vezi mai jos). Notă: Actions pe repo-uri private nu pornesc cât timp facturarea contului e blocată, de aceea workflow-urile `CI` și `Release` sunt dezactivate (26.11.2026) și verificările se rulează local. După deblocare: `gh workflow enable CI && gh workflow enable Release`.

Vezi și [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md) și [CHANGELOG.md](CHANGELOG.md).

## Livrare

Schimbările la skill se fac într-un worktree, pe ramură, cu PR. Înainte de merge, un agent care primește doar diff-ul revizuiește schimbarea, iar raportul lui ajunge pe PR. `uv run --script livrare.py --proba` face verificările (lucru urcat, repo privat, fără fișiere peste 100 MB, fără secrete în diff, teste, versiune crescută, revizie independentă a exact ultimului commit); `uv run --script livrare.py --zip <folder>` face apoi merge, aduce copia instalată la zi, pune eticheta și scrie arhiva. În Claude Code, pașii sunt comanda `/livrare`; curățarea regulilor învățate e `/curata-reguli`. `CLAUDE.md` ține comenzile și capcanele repo-ului.

## Structură

```
graf/SKILL.md            procedura completă, pentru Claude
graf/scripts/graf.py     runner-ul
graf/agenti.yaml         agenții și lanțurile pe tip de sarcină (slab → puternic)
graf/templates/          briefuri, șabloanele analiștilor, regulile învățate (reguli_*.md)
graf/tests/              rulări întregi cu herdr fals
superboris/              SKILL.md, hook-ul, modul de culori
invatare/                invatare.py (registru, asemănare, CLI), SKILL.md, hook-urile învățării
tests/                   hook-ul, paritatea cu modul, install.sh, livrare.py, versiunea
.github/                 CI, release, Dependabot, lock-ul cu hash-uri
docs/REFERINTE.md        ce a spus Boris Cherny, ce nu a spus, practicile din spatele metodei
docs/ANALIZA.md          auditul din 23.11.2026 și ce s-a schimbat de la v0.2 încoace
docs/JURNAL_*.md         jurnalele de lucru ale schimbărilor mari (arhivă după livrare)
```

`graf/stare_agenti.json`, `graf/modele_descoperite.json` și `graf/echipe.json` sunt stare de rulare și nu intră în git. Regulile învățate de Meta-Agent (`graf/templates/reguli_*.md`) intră: se comit după rulări.

## Politică

Abonamente, fără plăți noi. Agenții care plătesc pe token și cei care ar folosi o cheie API din mediu sunt excluși. **O excepție e activă în configurația din acest repo:** opencode rulează pe credite DeepSeek plătite (`permis_explicit` în `graf/agenti.yaml`); din 26.11.2026 nu mai stă în niciun lanț (era lent) și lucrează doar pe nodurile care îl cer cu `agenti: [opencode]`. Ca să n-o ai, scrie `permite_api: false` în `rulare` sau șterge `permis_explicit` din `agenti.yaml`.

Reguli de securitate NIS2 și GDPR în toate briefurile (`graf/templates/reguli_securitate.md`). Contextul trimis analiștilor ajunge la modele din afara mașinii: fără secrete și fără date personale. Textul din `rulare.sarcina` și `rulare.context` e scanat înainte să plece spre agenți: `analiza`, `run`, `resume` și `auto` refuză pornirea la un secret sau la date personale (CNP cu cifră de control validă, IBAN valid mod-97, email, telefon românesc). Mesajul numește tipul de dată și o valoare mascată, nu valoarea întreagă. Se scanează și `brief`-urile nodurilor (mesajul numește nodul); fișierele din `intrari` nu. Căutarea se face pe o formă normalizată a textului (spațiile și cifrele Unicode devin ASCII, caracterele invizibile dispar), fără să schimbe textul trimis agenților. Telefonul e prins și cu `.`, `-`, `/`, paranteze în jurul prefixului sau `(0)` după `+40`; CNP-ul și cu grupările `S AALLZZ JJNNNC` și `S AA LL ZZ JJ NNN C`; emailul și cu domenii IDN; IBAN-ul și scris cu litere mici, cu cifrele de control 02–98 și lungimea țării din registrul IBAN SWIFT (89 de țări). Datele și orele (`03.12.2026 10:00`), adresele SSH (`git@host:cale`), domeniile de tip versiune și identificatorii hex nu sunt luate drept telefon, email sau IBAN, iar CNP-ul cere și dată și județ valide. Brief-urile aduse în timpul rulării (de planner sau de Meta-Agent) sunt scanate la fel. Pentru un caz legitim, de exemplu un email public de contact, scrie `permite_date_personale: true` în `rulare` (la `auto`: `--permite-date-personale`); opțiunea primește doar `true` sau `false`. Fișierele scrise de agenți sunt scanate doar pentru secrete.

## De știut înainte de folosire

- **Implicit, agenții lucrează fără sandbox și fără confirmări.** Cu `sandbox: true` în `rulare`, codex și agy pornesc izolați (scrierea în afara folderului rulării e refuzată; la codex, `/tmp` rămâne permis); cu `sandbox: strict`, toți ceilalți agenți (claude, grok, vibe, opencode, qwen, gemini, hermes) nu mai pornesc deloc. Rețeaua: la codex, sandbox-ul o închide explicit (`-c sandbox_workspace_write.network_access=false`, care bate `network_access = true` din `~/.codex/config.toml`, sursa lui `curl` 200 la proba din 24.11; neprobat încă pe viu cu agentul); la agy e închisă implicit în sandbox, dar regulile `command(...)` din `permissions.allow` ale utilizatorului rulează comanda în afara lui, cu rețea. Agenții fără sandbox au rețea. Flagurile de auto-aprobare sunt în `graf/agenti.yaml` (la codex, `--dangerously-bypass-approvals-and-sandbox`). Runner-ul trece folderul rulării ca „de încredere” în configurația lui codex și a lui agy.
- **Nodurile paralele scriu în același director.** O modificare greșită a unui agent poate atinge munca altuia; de aceea fiecare fișier are un singur nod proprietar, iar testele fiecărui modul (`tests/test_<modul>*`) stau în `protejat` la implementarea modulului; câmpul `intrari` leagă fiecare muchie `depinde_de` de un fișier, iar `resurse` serializează nodurile care împart un gpu, o licență sau un port; o muchie se justifică și prin faptul că al doilea nod scrie același fișier, în serie, după primul (fișierul apare în `iesiri` ale ambelor noduri). Fișierele scrise în afara `iesiri` sunt raportate criticilor. Cu `rulare.iesiri_stricte: true` (implicit `false`) sunt și respinse, fără critic, iar iterația urcă pe lanț ca la o verificare picată: mereu în copia izolată a nodului, iar în folderul comun doar când atribuirea e sigură, adică niciun alt nod neînrudit n-a rulat acolo în fereastra lui; altfel rămâne raportul către critici, cu motivul în jurnal (`scriere_in_afara_nerespinsa`) și în `retro.md`. Un fișier pe care builderul nu l-a atins și pe care îl scrie doar comanda de `verificare` (sau verificarea pe gol) nu se socotește al builderului, iar un fișier scris de builder rămâne al lui și dacă verificarea îl rescrie (`black .`, `ruff --fix`). „Readus” înseamnă existent la commitul de la pornirea nodului și identic cu el, deci un fișier străin pe care builderul îl comite nu scapă; mesajul cere ștergerea doar pentru fișierele noi, iar un fișier existent se readuce la conținutul de dinainte (`git checkout -- <f>` într-un folder git), nu se șterge.
- **Verificarea deterministă e opțională pe nod.** Un nod fără `verificare` ajunge la aprobare doar pe verdictul unui critic. Cu `rulare.verificare_obligatorie: true` (implicit `false`), orice nod de lucru (`mecanic`, `cod`, `continut`) trebuie să aibă `verificare` sau `fara_verificare: "<motiv>"`; altfel e refuzat la `graf.py valideaza` (graf și fragmente), la pornire și la nodurile adăugate ori rescrise de Meta-Agent. Motivul apare în jurnal și în `retro.md`; `planner`, `analiza`, `judecata`, `critic` și `meta` sunt scutite doar cât timp `iesiri` lor sunt în `_graf` (plan, analiză, rapoarte); dacă declară un fișier de lucru ca ieșire, cer `verificare` sau `fara_verificare` ca nodurile de lucru.
- **Testele automate rulează cu agenți simulați.** Integrarea reală se vede doar într-o rulare pe viu.

Prima rulare pe o mașină nouă merită făcută într-un repo de probă, cu un graf mic în care o verificare eșuează intenționat: nodul trebuie respins, iar nodurile care depind de el trebuie blocate. Rezultatul unei rulări se citește de un om înainte de a fi folosit.
