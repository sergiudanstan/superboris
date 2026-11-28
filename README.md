# superboris

> **In English, briefly:** Claude Code skills that run a task as a graph of LLM agents in herdr terminal tabs. Three analysts work in parallel, Claude writes the plan, and the runner executes independent nodes in parallel, each as a loop of builder → deterministic check → critic from another model → escalation to a stronger model. Claude models come first (Haiku, Sonnet, Opus); OpenAI codex, Gemini, Mistral and Qwen are fallbacks. Every node state change goes through a fixed transition table, the event log is a hash chain, and the retro measures how busy each agent was. Code nodes also get formal properties written by another agent and mutation testing, and a run exits 0 only with a complete decision audit. Governance is built in: every file and deliverable has an owner, and every decision is audited. CHANGELOG, CONTRIBUTING and SECURITY are in English; the rest of the documentation is in Romanian.

superboris transformă o sarcină scrisă pe un rând într-o rulare de agenți care lucrează **în paralel** acolo unde dependențele o permit și care nu declară „gata” pe cuvânt: fiecare bucată de lucru trece printr-o verificare care iese cu 0 sau nu, apoi printr-un critic care nu e modelul care a scris-o.

**Stare:** repo privat, în folosire de autor; fără licență (proprietar). Versiunea curentă e în `superboris/.claude-plugin/plugin.json`, istoricul în [CHANGELOG.md](CHANGELOG.md), motivele fiecărei schimbări în [docs/ANALIZA.md](docs/ANALIZA.md).

**Cuprins:** [Pe scurt](#pe-scurt) · [Cum decurge o rulare](#cum-decurge-o-rulare) · [Guvernanță](#guvernanță) · [Instalare](#instalare) · [Folosire](#folosire) · [Planul: noduri și opțiuni](#planul-noduri-și-opțiuni) · [Agenți și rutare](#agenți-și-rutare) · [Verificare și audit](#verificare-și-audit) · [Învățare](#învățare) · [Ce rămâne pe disc](#ce-rămâne-pe-disc) · [Comenzi](#comenzi) · [Windows](#windows) · [Politică](#politică) · [De știut înainte de folosire](#de-știut-înainte-de-folosire) · [Dezvoltare](#dezvoltare)

## Pe scurt

În Claude Code, într-un workspace [herdr](#instalare) (un multiplexor de terminal pentru agenți de cod: fiecare agent lucrează într-un tab al lui, iar herdr știe dacă lucrează, așteaptă sau s-a blocat), scrii:

```
superboris fă un dashboard pentru celula delta, cu teste
```

Claude din sesiunea curentă devine dispecerul. O echipă de trei analiști scrie analiza, Claude scrie planul (un graf de noduri), doi critici îl judecă, iar după aprobarea ta runner-ul `graf/scripts/graf.py` deschide singur taburi herdr cu agenți și execută graful.

Câțiva termeni folosiți mai jos: **builderul** e agentul care face lucrarea unui nod; **criticul** e un alt model care o judecă (APROBAT sau MODIFICARI); **Meta-Agentul** e un agent Opus care supraveghează rularea și poate rescrie graful (adaugă, reasignează, reprogramează sau șterge noduri); o **lentilă** e una dintre cele trei perspective ale analizei (cerințe, tehnic, risc); **retro-ul** e raportul de la sfârșitul rulării. Numele câmpurilor și ale stărilor sunt fără diacritice (`iesiri`, `asteapta`). Rezultatul stă în `~/Downloads/<nume>/`, iar tot ce s-a întâmplat (analiza, planul, briefurile, răspunsurile, jurnalul, retro-ul) în `_graf/`.

Repo-ul are trei skill-uri:

| Folder | Ce face |
|---|---|
| `graf/` | motorul: runner-ul `graf.py`, lanțurile de agenți (`agenti.yaml`), șabloanele de brief și regulile învățate |
| `superboris/` | cuvântul magic: un hook `UserPromptSubmit` pornește metoda când scrii `superboris <sarcina>`, iar un mod colorează cuvântul în câmpul de scriere |
| `invatare/` | învățarea recursivă a sesiunilor Claude Code: corecturile și greșelile devin lecții scrise în locul potrivit |

### De ce așa

Metoda pornește de la trei lucruri văzute în lucrul real cu agenți:

1. **O analiză făcută târziu costă cel mai mult.** Primele rulări reale (22.11.2026) au pierdut timp pe întrebări puse în mijlocul lucrului. De aceea analiza vine prima, ca la un analist de business care lucrează înainte de proiect.
2. **Un model care își verifică propria lucrare o aprobă.** De aceea „gata” înseamnă o comandă care iese cu 0 (teste, build, capturi verificate), scrisă și probată înainte de lucru, iar criticul e alt model decât autorul.
3. **Cotele abonamentelor se termină în mijlocul lucrului, iar unii agenți stau degeaba.** De aceea sarcina trece automat la alt agent când unul rămâne fără tokeni sau tace, nodurile independente rulează deodată, iar retro-ul arată cât a lucrat fiecare agent și de ce au stat ceilalți.

Numele vine de la Boris Cherny, care conduce Claude Code: „My job is to write loops.” superboris pune o buclă pe fiecare nod și leagă buclele într-un graf. Ce a spus el și ce i se atribuie greșit: [docs/REFERINTE.md](docs/REFERINTE.md).

## Cum decurge o rulare

```mermaid
flowchart TB
    S(["superboris + sarcina"])
    S --> A1["Analist: cerințe"] & A2["Analist: tehnic"] & A3["Analist: risc"]
    S -.->|"sarcină mică: fără analiză"| PL
    A1 & A2 & A3 --> SI["Sinteză: ANALIZA.md<br/>cvorum 2 din 3"]
    SI --> PL["Claude scrie planul<br/>graf.yaml + reguli"]
    PL --> PV["Verificări probate<br/>+ graf.py valideaza"]
    PV --> C1["Critic plan 1"] & C2["Critic plan 2"]
    C1 & C2 --> MA["Meta-Agent"] --> AP{"Aprobi planul?<br/>(dacă aprobarea e activă)"}
    AP --> NA & NB

    subgraph NA["nod A"]
        BA["builder<br/>fără cotă: alt agent"] --> VA["verificare<br/>formal, mutanți"] --> KA["critici în paralel"]
        KA -.->|"respins: model mai puternic"| BA
    end
    subgraph NB["nod B, în paralel cu A"]
        BB["builder<br/>fără cotă: alt agent"] --> VB["verificare<br/>formal, mutanți"] --> KB["critici în paralel"]
        KB -.->|"respins: model mai puternic"| BB
    end

    NA & NB --> MN["Meta-Agent, dacă e pornit<br/>după nod aprobat sau eșuat"]
    MN --> NC["nod C: depinde de A și B"]
    NC --> CS["Critic de sistem"]
    CS -.->|"respins: Meta poate relua"| MN
    CS --> AU["Audit + auditor<br/>+ responsabilitate"] --> R(["Rezultat + retro.md<br/>exit 0 doar cu audit complet"])
    R -.-> SG["nota și semnătura ta<br/>graf.py nota / semneaza"]
```

1. **Analiza.** Trei analiști lucrează deodată, fiecare pe alt agent din lanțul `analiza` (implicit: cerințele pe Sonnet, partea tehnică pe Opus, riscurile pe codex). Sinteza, cu critic, scrie `_graf/analiza/ANALIZA.md`. Ea pornește și cu două lentile din trei (`cvorum`); lentila lipsă trebuie numită la „## Limitări”, altfel verificarea o respinge. La sarcinile mici analiza se sare; `cu analiză` / `fără analiză` decid explicit.
2. **Planul.** Claude transformă analiza în `_graf/graf.yaml`: noduri cu fișierele lor (`iesiri`), dependențe (`depinde_de`) și, pe fiecare nod, o `verificare`. Fiecare verificare e rulată înainte să intre în plan: pe lucrarea corectă iese 0, pe una greșită dar plauzibilă iese nenul. Poarta de paralelism (`graf.py valideaza`) refuză un plan în care două noduri care pot rula deodată scriu același fișier.
3. **Revizia planului.** Doi critici judecă planul în paralel: fiecare cerință ajunge la un nod și la o verificare, fiecare nod își merită locul, paralelismul e real. Meta-Agentul aplică observațiile corecte. Apoi rularea se oprește pentru aprobarea ta (`superboris auto` nu se oprește).
4. **Execuția.** Nodurile fără dependențe între ele rulează în taburi separate (implicit cel mult 6), iar un nod pornește imediat ce dependențele lui sunt aprobate; nu există o barieră pe nivel. Cu `meta: mereu` (implicit), după fiecare nod aprobat care are noduri în aval, acestea așteaptă întâi verdictul Meta-Agentului; `meta: la_probleme` îl cheamă doar la eșecuri și scurtează așteptarea. Pe fiecare nod rulează bucla: builderul lucrează, verificarea rulează, criticii judecă (mai mulți, în paralel, cu perspective diferite). La nodurile `cod` cu ieșiri Python sau JS, după verificare un alt agent decât builderul scrie proprietăți formale (`test_prop_*.py`), pe care runner-ul le rulează; la nodurile `teste_*` și `cod` cu teste, testele trebuie să omoare cel puțin 80% din mutanții codului (`mutanti`). Lucrarea respinsă trece la următorul model, mai puternic, din lanțul tipului, până la `max_iter`. Meta-Agentul poate adăuga, rescrie, reasigna sau șterge noduri pe parcurs.
5. **Încheierea.** Criticul de sistem judecă tot rezultatul față de sarcina inițială. `_graf/retro.md` arată durata fiecărui nod, escaladările, predările, costul Meta-Agentului și ocuparea agenților. Runner-ul scrie auditul deciziilor (`audit.json`, `audit.md`) și documentul de responsabilitate, iar rularea iese cu 0 doar cu auditul complet. Rularea se încheie cu nota ta (`graf.py nota`) și, înainte de livrare, cu semnătura ta peste livrabile (`graf.py semneaza`).

## Guvernanță

Guvernanța superboris e **built-in**: nu e un strat pus peste agenți, ci e în runner, deterministă, și nu depinde de bunăvoința niciunui model. Are două părți, ownership și audit.

**Ownership: fiecare lucru are un proprietar.**

| Ce | Al cui e | Cum se impune |
|---|---|---|
| Fiecare fișier al rezultatului | al unui singur nod (`iesiri`) | `valideaza` refuză două noduri care pot rula deodată și scriu același fișier; scrierile în afara `iesiri` ajung la critici |
| Testele de acceptare | ale nimănui dintre builderi (`protejat`) | fotografiate înaintea builderului; o atingere e restaurată și respinge iterația |
| Starea unui nod | a runner-ului, nu a unui model | tabelul `TRANZITII`; orice altceva rămâne în jurnal ca `tranzitie_nepermisa` |
| Planul și regulile | ale tale | oprirea pentru aprobarea planului (`aprobare_umana` în audit); Meta-Agentul propune reguli, care intră doar cu decizia ta (`max_reguli_meta: 0`) |
| Livrabilul | al agentului și al modelului care l-au produs, apoi al tău la acceptare | `responsabilitate.md` (hash, agent, model, plată, cerințe acoperite) și semnătura ta cu HMAC (`graf.py semneaza`) |

**Audit: fiecare decizie lasă o urmă verificabilă.**

- Jurnalul `log/evenimente.jsonl` e un lanț de hash-uri; `graf.py lant` prinde un rând modificat, șters, inserat sau o coadă tăiată.
- `_graf/audit.json` și `audit.md` înșiră, în ordine, rutarea cu motivul ei, fiecare verificare cu hash-urile ieșirilor, verdictele criticilor, diff-urile Meta-Agentului, aprobările tale și regulile aplicate. O rulare iese cu 0 doar cu auditul complet (`graf.py audit`).
- Un agent auditor, altul decât builderii, citește auditul și semnalează anomaliile în retro.
- Logica deterministă de sub garanții (tranzițiile, `cvorum`, lanțul jurnalului) e demonstrată în Lean 4.

Detaliile și limitele (ancora jurnalului, cheia semnăturii) sunt la [Verificare și audit](#verificare-și-audit).

## Instalare

> **Înainte de prima rulare:** implicit, agenții lucrează fără sandbox și fără confirmări, pe abonamentele tale. Citește [De știut înainte de folosire](#de-știut-înainte-de-folosire).

Cerințe: Claude Code, herdr, [uv](https://docs.astral.sh/uv/) (sau Python 3.10+ cu PyYAML) și, opțional, agenții externi pe care vrei să-i folosești, instalați și autentificați pe abonamentele tale (cei care lipsesc sunt săriți).

```bash
git clone https://github.com/sergiudanstan/superboris.git ~/code/superboris
~/code/superboris/install.sh
```

`install.sh` leagă `graf`, `superboris` și `invatare` în `~/.claude/skills`, adaugă în `~/.claude/settings.json` hook-ul cuvântului magic și cele trei hook-uri ale învățării (după o copie `settings.json.bak-superboris-<dată>`) și, dacă herdr e instalat, scrie skill-ul lui oficial cu `herdr --skill`. Se poate rula de oricâte ori: nu șterge nimic, nu suprascrie o legătură existentă și aduce la zi doar comanda hook-urilor scrise de el. La final tipărește regulile de adăugat în `permissions.allow` (`Bash(herdr *)` și comanda runner-ului), ca runner-ul să nu ceară confirmare la fiecare pas.

Hook-urile învățării sunt globale, pentru toate sesiunile Claude Code, nu doar pentru cele din herdr; hook-ul `Stop` poate cere, la sfârșitul unei ture, un scurt „retro de învățare” (se oprește cu `INVATARE_OPRIT=1` sau cu fișierul `~/.claude/invatare/oprit`). Modulul care colorează cuvântul `superboris` e pluginul Claude Code din `superboris/` (`.claude-plugin/plugin.json`, `hooks/`): `install.sh` nu îl instalează, se adaugă din Claude Code cu `/plugin`; fără el metoda merge la fel. Cu `uv` în PATH, hook-ul și runner-ul pornesc cu `uv run --script`: Python-ul și pachetele vin din antetul PEP 723 al scriptului, deci o actualizare de `python3` fără PyYAML nu le oprește.

Prima rulare pe o mașină nouă merită făcută într-un repo de probă, cu un graf mic în care o verificare pică intenționat și cu `meta: niciodata` și `max_iter: 2` (altfel Meta-Agentul poate reprograma nodul, iar încercările consumă cotă): nodul trebuie să eșueze, nodurile care depind de el să fie `blocat`, iar rularea să iasă cu 2.

## Folosire

Într-o sesiune Claude Code deschisă într-un workspace herdr:

| Scrii | Se întâmplă |
|---|---|
| `superboris <sarcina>` sau `/superboris <sarcina>` | analiză (dacă sarcina o merită), plan, revizie, o oprire pentru aprobare, execuție |
| `superboris auto <sarcina>` (sau `… fără aprobare`, `--auto`) | la fel, fără nicio oprire |
| `… cu analiză` / `… fără analiză` (`--analiza` / `--fara-analiza`) | forțează sau sare analiza |
| `/graf <sarcina>` | metoda, fără cuvântul magic |
| `/graf resume ~/Downloads/<nume>/_graf/graf.yaml` | reia o rulare oprită (aprobare, întrerupere, reset de cotă) |

Runner-ul pornește doar într-un panou herdr (`HERDR_ENV=1`) și într-un workspace (al sesiunii, sau `rulare.workspace`); altfel refuză, cu mesaj.

Cuvântul activează metoda doar scris ca atare. Între ghilimele, backtick-uri sau paranteze, într-o cale ori cu sufix (`superboris-ul`) e doar o mențiune, iar mesajele altor sesiuni sau ale subagenților nu-l declanșează.

### În timpul rulării

- **Taburi.** Fiecare agent lucrează în tabul lui din workspace-ul herdr curent, etichetat `<agent> · <nod>`; taburile de echipă (`echipa`) rămân deschise și primesc rând pe rând sarcini, iar tabul unui agent fără cotă se închide. Poți intra oricând într-un tab să vezi ce face agentul.
- **Notificări.** herdr anunță, cu sunet, oprirea pentru aprobare (planul e în `_graf/graf_propus.md`) și sfârșitul rulării.
- **Unde e.** `graf.py status <graf.yaml>` arată starea fiecărui nod; fiecare eveniment ajunge în `_graf/log/evenimente.jsonl`. Claude pornește runner-ul cu ieșirea în `~/Downloads/<nume>/runner.out`; pornit de mână, runner-ul scrie în terminal.
- **Aprobarea planului.** La oprirea pentru aprobare (exit 3) planul e în `_graf/graf_propus.md` (lățimea, avertismentele, diagrama) și în `plan_efectiv.yaml`. Aprobi cu `resume`; ca să schimbi ceva, editezi `_graf/graf.yaml` (editarea ta câștigă peste rescrierile Meta-Agentului) și abia apoi dai `resume`.
- **Când un nod eșuează.** După `max_iter` încercări, nodul ajunge la Meta-Agent (dacă `meta` nu e `niciodata`), care îl poate reprograma; altfel devine `esuat`, nodurile care depind de el devin `blocat`, rularea iese cu 2, iar tabul ultimului agent rămâne deschis pentru inspecție. `resume` repune nodurile eșuate și blocate în `asteapta` și lasă neatinse pe cele aprobate.
- **Oprire și reluare.** Claude pornește runner-ul în fundal, fără să răspundă la Ctrl+C (altfel întreruperea unei ture l-ar opri). Se oprește cu `kill -TERM` pe procesul `graf.py run|resume`; taburile agenților rămân deschise, iar `resume` refolosește taburile de echipă. La reluare, nodurile aprobate rămân aprobate, cele în lucru o iau de la capăt. `resume` înseamnă „aprob” doar după o oprire pentru aprobare.

## Planul: noduri și opțiuni

Un plan mic, cu două noduri în serie, așa cum apare în `_graf/graf.yaml` (un exemplu mai mare, cu noduri paralele: [graf/templates/graf_exemplu.yaml](graf/templates/graf_exemplu.yaml)):

```yaml
rulare:
  nume: calculator
  sarcina: Un modul care adună și înmulțește, cu teste.
noduri:
  - id: cod
    tip: cod                          # alege lanțul de agenți din agenti.yaml
    brief: Scrie calc.py cu add și mul, plus test_calc.py cu pytest.
    iesiri: [calc.py, test_calc.py]   # fiecare fișier are un singur nod proprietar
    verificare: python3 -m pytest -q  # „gata” = iese cu 0
    max_iter: 3
  - id: doc
    tip: continut
    depinde_de: [cod]
    intrari: [calc.py]                # ce citește din nodul de care depinde
    brief: Scrie README.md pentru calc.py.
    iesiri: [README.md]
```

### Câmpurile unui nod

| Câmp | Rol | Implicit |
|---|---|---|
| `id` | numele nodului (litere, cifre, `_`, `-`) | obligatoriu |
| `brief` | sarcina, în cuvinte | obligatoriu |
| `tip` | `mecanic`, `cod`, `continut`, `planner`, `judecata`; alege lanțul de agenți | `mecanic` |
| `iesiri` | fișierele (sau globurile, sau folderele cu `/`) pe care le scrie nodul; un fișier are un singur proprietar | — |
| `depinde_de` | nodurile care trebuie aprobate înainte | — |
| `intrari` | fișierele dependențelor pe care le citește; justifică muchia `depinde_de` | — |
| `verificare` | comanda care decide „gata” (exit 0); rulează în Git Bash pe Windows | — |
| `critic` | câți critici judecă nodul (0 = niciunul), fiecare cu altă perspectivă | 1 la `cod`, `continut`, `judecata` și la nodurile fără `verificare`; cel puțin 2 la `planner`; 0 altfel |
| `max_iter` | câte încercări, cu escaladare, înainte de eșec | 4 |
| `escaladare` | `false`: nodul rămâne pe același agent, care își repară lucrarea | `true` |
| `agenti` / `doar` | agenții preferați; cu `doar: true`, numai ei | lanțul tipului |
| `protejat` | fișiere pe care builderul nu are voie să le schimbe (testele de acceptare); o atingere respinge iterația și se restaurează | — |
| `resurse` | resurse comune (un GPU, o licență, un port) care serializează nodurile care le împart | — |
| `cvorum` | numărul minim de dependențe aprobate cu care nodul pornește, după ce toate s-au încheiat | toate |
| `formal` | proprietăți formale scrise de alt agent și rulate după verificare | `true` la `cod` cu ieșiri Python sau JS |
| `mutanti` | testul cu mutanți: `false` sau `{prag, max, fisiere}` | `{prag: 0.8, max: 40}` la `teste_*` și la `cod` cu teste |
| `cerinte` | cerințele acoperite de nod (`R1`, `R2`…), pentru documentul de responsabilitate | id-urile `R…` din brief |

Tipurile de nod (celelalte valori, `critic`, `meta`, `analiza`, sunt interne) aleg lanțul de agenți: `mecanic` pentru sarcini simple și deterministe (fișiere, conversii, comenzi), `cod` pentru programare, `continut` pentru texte, documente și prezentări, `judecata` pentru evaluări și decizii, iar `planner` pentru un nod care propune noduri noi în timpul rulării (un fragment de graf, validat de runner înainte să intre în plan).

### Opțiunile rulării (`rulare:`)

| Opțiune | Rol | Implicit |
|---|---|---|
| `nume`, `dir` | numele și folderul rulării | folderul de deasupra lui `_graf` |
| `sarcina`, `context` | sarcina utilizatorului și contextul știut, pentru analiză și briefuri | — |
| `echipa` | agenții deschiși în taburi de echipă la pornire | `[claude-sonnet, claude]` |
| `max_taburi` | câte noduri rulează deodată | 6 |
| `aprobare` | oprire pentru aprobarea planului | `false` |
| `revizie_plan` | planul trece prin critici și Meta-Agent | `false` |
| `meta` | când intervine Meta-Agentul: `mereu`, `la_probleme`, `niciodata` | `mereu` |
| `max_meta`, `rezerva_meta` | bugetul de intervenții Meta și cât din el se păstrează pentru eșecuri | 12, 3 |
| `critic_final` | criticul de sistem la sfârșit | `true` |
| `timeout_nod` | secunde după care un agent încă la lucru pe o sarcină o predă altuia | 3600 |
| `timp_critic` | după câte secunde un critic încă la lucru e înlocuit cu unul rapid (0 = niciodată) | 300 |
| `sandbox` | `true` / `strict`: agenții pornesc izolați (vezi [De știut](#de-știut-înainte-de-folosire)) | `false` |
| `izolare` | `auto`: nodurile paralele lucrează în copii separate (experimental) | `niciuna` |
| `verificare_pe_gol` | rulează verificarea o dată înaintea builderului, ca să prindă porțile care trec și fără lucrare | `false` |
| `formal`, `mutanti` | `false` oprește valoarea implicită pe toate nodurile (un nod o poate cere explicit) | `true` |
| `auditor` | agentul care citește `audit.md` și semnalează anomalii (nu blochează) | `true` |
| `permite_api` | `false` exclude și excepțiile plătite permise explicit; `true` permite și agenții pe chei API din mediu | excepțiile din `agenti.yaml` rămân |
| `workspace` | workspace-ul herdr în care se deschid taburile | al sesiunii (`HERDR_WORKSPACE_ID`) |
| `max_reguli_meta` | câte reguli scrie Meta-Agentul direct, fără decizia ta | 0 |

## Agenți și rutare

Lanțurile stau în [graf/agenti.yaml](graf/agenti.yaml), câte unul pe tip de sarcină, de la slab la puternic. Din 27.11.2026 toate încep cu Claude, pentru că agenții externi stăteau degeaba; ei rămân rezervă la cota Claude epuizată și la escaladare.

| Tip | Lanțul (primele trepte) |
|---|---|
| `mecanic` | Haiku → Sonnet → Opus → agy-flash → codex-luna → … |
| `cod` | Sonnet → Opus → codex → agy-argon → agy-hydrogen → … |
| `continut` | Sonnet → Opus → agy-sonnet → codex → agy-opus |
| `critic` | Sonnet → Opus → codex → agy-hydrogen → qwen → … |
| `planner` | Opus → Sonnet → codex-astra → agy-opus |
| `judecata` | Opus → Sonnet → agy-opus → codex-astra |
| `analiza` | Sonnet → Opus → codex → agy-hydrogen → vibe → … |
| `meta` | Opus (xhigh) → codex-astra → agy-hydrogen → vibe |

- **Escaladare de calitate.** O lucrare respinsă (verificare picată sau critic MODIFICARI) trece la următorul agent din lanț, cu feedbackul. De la a treia încercare builderul vede și istoricul încercărilor respinse, nu doar ultima respingere.
- **Predare.** Un agent care rămâne fără tokeni, tace, se blochează sau nu pornește își predă sarcina imediat, cu un fișier de preluare (ce a făcut până acolo). Preia întâi Claude (`preluare` în `agenti.yaml`), apoi următorul din lanț. Ora de reset a cotei e citită din mesajul agentului; până atunci agentul e ocolit, iar agenții de pe același abonament sunt ocoliți împreună.
- **Criticul e alt model.** Cu `politica.critic_alt_model: true` (implicit), după Sonnet critică Opus; cu `false`, criticul vine din altă familie de model decât builderul și decât ceilalți critici.
- **Rutare după rezultate.** Un agent respins în peste jumătate din ultimele (cel puțin 3, cel mult 10) încercări pe un tip coboară la coada lanțului acelui tip. Un critic mult mai lent decât colegii trece și el la urmă, iar unul care depășește `timp_critic` e înlocuit din lanțul `rapid`.
- **Modele noi.** La pornire runner-ul descoperă modelele disponibile (agy, codex, aliasurile claude) și le pune singur în lanțuri după nume (`graf.py modele` arată ce a găsit).

## Verificare și audit

Ce garantează runner-ul, fără să creadă pe cuvânt niciun agent:

| Garanție | Cum |
|---|---|
| „Gata” e o comandă, nu o părere | `verificare` iese cu 0, rulată de runner, cu timeout; pe Windows în Git Bash, la fel pentru agenți (`graf.py verifica`) |
| Testele de acceptare nu se ating | fișierele `protejat` sunt fotografiate înaintea builderului și restaurate dacă se schimbă |
| Fără secrete în ieșiri | scanarea de secrete respinge iterația care le scrie |
| Paralelism fără coliziuni | `valideaza` refuză două noduri concurente care scriu același fișier; scrierile în afara `iesiri` ajung la critici |
| Starea e decisă de cod | tabelul `TRANZITII`; `tranzitie_nepermisa` în jurnal pentru orice altceva |
| Bucla se oprește la aceeași eroare | două verificări picate la rând cu aceeași ieșire (căi, adrese, marcaje de timp și durate normalizate; liniile, contoarele și valorile comparate nu) opresc nodul (`eroare_repetata`) și îl trimit la Meta |
| Verificarea nu trece degeaba | opțional (`verificare_pe_gol`), o verificare care trece înainte ca builderul să scrie ceva e semnalată criticilor |
| Rezultatul răspunde sarcinii | criticul de sistem judecă tot, la final |
| Codul respectă proprietăți scrise de altcineva | `formal`: alt agent decât builderul scrie invarianți și pre/postcondiții ca `test_prop_*.py`; o proprietate picată respinge lucrarea cu contraexemplul; proprietățile se îngheață imediat (cu hash în jurnal), iar una relaxată sau ștearsă e restaurată și lucrarea respinsă; analiza statică respinge doar erorile de sintaxă |
| Testele prind greșeli | `mutanti`: mutanți de operator în codul nodului, rulați în copii prin verificarea lui; sub prag (implicit 80%, cel mult 40 de mutanți) nodul e respins cu mutanții supraviețuitori (fișier:linie) |
| Fiecare decizie are un motiv scris | `_graf/audit.json` / `audit.md`: rutarea cu motivul ei, fiecare verificare cu hash-urile ieșirilor, verdictele, diff-urile Meta-Agentului, aprobările tale; `run` iese cu 0 doar cu auditul complet; un agent auditor semnalează anomalii, fără să blocheze |
| Se știe cine răspunde de livrabil | `_graf/responsabilitate.md`: hash, agent, model și plată, cerințele acoperite, licențele dependențelor, scanarea de secrete, semnale GDPR (mascate), declarația de conținut generat de AI; semnătura ta (`graf.py semneaza`) poartă un HMAC cu o cheie din afara folderului rulării |
| Jurnalul nu a fost atins | fiecare rând din `log/evenimente.jsonl` poartă hash-ul rândului anterior; `graf.py lant` iese cu 1 la un rând modificat, șters, inserat sau la o coadă tăiată față de `stare.json` |

**Demonstrații Lean.** Logica deterministă de sub garanțiile de mai sus (tranzițiile, decizia de pornire cu și fără `cvorum`, lanțul jurnalului) e demonstrată în Lean 4, în [lean/](lean/README.md), iar testele leagă modelul de cod: tabelele se generează din `graf.py`, funcțiile se compară pe toate cazurile mici, iar o perturbare a modelului strică demonstrația. Verificarea Lean rulează doar unde e instalat Lean.

Limita jurnalului: cine rescrie tot și recalculează și ancora din `stare.json` trece; garanția deplină cere ca ultimul hash (tipărit de `graf.py lant`) să plece de pe mașină, de exemplu într-un PR. Limita semnăturii e asemănătoare: un agent fără sandbox, cu drepturile tale, poate citi cheia (`~/.claude/superboris/semnatura.key`); garanția deplină cere semnarea în afara mașinii (GPG).

### Starea unui nod

Starea nu o decide un model. Un LLM poate propune (Meta-Agentul poate reprograma un nod), dar orice schimbare trece prin tabelul `TRANZITII` din runner, iar o tranziție din afara lui nu se aplică și rămâne în jurnal ca `tranzitie_nepermisa`. Un nod ajunge `aprobat` doar după ce a rulat.

```mermaid
stateDiagram-v2
    direction LR
    [*] --> asteapta
    asteapta --> ruleaza: dependențe aprobate
    asteapta --> blocat: dependență eșuată
    ruleaza --> aprobat: verificare 0, critic APROBAT
    ruleaza --> coordonare: pasul Meta
    ruleaza --> esuat: excepție
    coordonare --> aprobat: rămâne aprobat
    coordonare --> esuat: fără reprogramare
    aprobat --> [*]
    esuat --> [*]
    blocat --> [*]
```

Din orice stare se poate reveni în `asteapta`: o reluare cu `resume`, o reprogramare a Meta-Agentului sau o dependență refăcută. Altfel sunt permise doar drumurile din schemă, plus `asteapta` → `esuat` pentru o excepție apărută după o reprogramare. Un nod trece prin `coordonare` când Meta-Agentul trebuie să decidă: după o aprobare care are noduri în aval sau după ce nodul și-a epuizat încercările (inclusiv prin garda de eroare repetată). Cu `cvorum`, „dependențe aprobate” înseamnă cel puțin k aprobate, iar restul încheiate.

### Retro și ocupare

`_graf/retro.md` are, pe lângă tabelul nodurilor, o secțiune **Ocupare**: minutele de lucru ale fiecărui agent și procentul lor din fereastra de lucru (pe porniri, fără opririle pentru aprobare), lanțul critic al grafului (cel mai lung drum prin `depinde_de`) și un verdict:

- rularea a ținut cât lanțul critic și agenții au lucrat în nodurile lui: așteptarea vine din dependențe, deci mai mult paralelism cere alt plan, nu alt dispecer;
- rularea a ținut cât lanțul critic, dar agenții au lucrat mai puțin de jumătate din el: timpul s-a pierdut în verificări, critici sau runner;
- rularea a ținut cu cel puțin un sfert mai mult decât lanțul critic: timpul s-a pierdut în afara dependențelor (agenți lenți, predări, critici).

„Ținut cât lanțul critic” înseamnă că lanțul critic e cel puțin 80% din fereastra de lucru.

Urmează costul Meta-Agentului pe declanșator, predările, escaladările, agenții epuizați sau coborâți în lanț și nota ta.

## Învățare

- **Reguli propuse, nu impuse.** Greșelile repetate dintr-o rulare devin reguli propuse de Meta-Agent în `_graf/reguli_propuse.md`. Intră în `graf/templates/reguli_<rol>.md` (citite de fiecare brief al rolului) doar după decizia ta: `graf.py reguli_propuse <graf.yaml> --accepta N --respinge M`. Când un fișier de reguli crește peste 10 reguli sau ~1500 de tokeni, `graf.py reguli` îl marchează, iar `/curata-reguli` le contopește fără să piardă cerințe (cu o verificare independentă, cerință cu cerință).
- **Nota ta.** `graf.py nota <graf.yaml> <1-5> "<o frază>"`, păstrată pe versiune în `graf/note_rulari.jsonl`.
- **Banca de evaluare.** `graf.py bench run` rulează sarcinile de referință (`calc_py`, `patrulater_html`, `nota_md` și, pe module, `tva_py`, `plan_py`) cu agenți reali și o poartă de acceptare independentă; `graf.py bench compara` semnalează o regresie față de versiunea anterioară (exit 1). `/livrare` o consultă înainte de etichetă.
- **Învățarea sesiunilor (`invatare/`).** Hook-urile `Stop`, `SessionStart` și `UserPromptSubmit` semnalează corecturile utilizatorului și greșelile proprii; Claude scrie lecția în locul potrivit (`~/CLAUDE.md`, memorie, `reguli_<rol>.md` sau skill-ul `invatare`), iar o lecție care se încalcă din nou urcă pe scara text → pas de procedură → hook sau test, cu acordul tău pentru treptele 2 și 3. Hook-urile nu apelează modele. Întrerupător: fișierul `~/.claude/invatare/oprit` sau `INVATARE_OPRIT=1`; agenții porniți de `graf.py` rulează oricum cu `INVATARE_OPRIT=1`. Procedura: [invatare/SKILL.md](invatare/SKILL.md).

## Ce rămâne pe disc

```
~/Downloads/<nume>/              rezultatul
└── _graf/
    ├── graf.yaml                planul
    ├── graf_propus.md           planul supus aprobării (la exit 3)
    ├── plan_efectiv.yaml        planul după rescrierile Meta-Agentului
    ├── analiza/                 rapoartele lentilelor, ANALIZA.md, decizii.md
    ├── briefs/                  briefurile trimise agenților (<nod>.<nr>.md)
    ├── raspunsuri/              verdictele criticilor
    ├── gata/, intrebari/, meta/ semnalele agenților, întrebările dintre ei, deciziile Meta-Agentului
    ├── log/evenimente.jsonl     jurnalul, lanț de hash-uri
    ├── log/dialog.md            întrebările și răspunsurile dintre agenți
    ├── formal/<nod>/            proprietățile formale și copia lor înghețată
    ├── audit.json, audit.md     auditul deciziilor
    ├── responsabilitate.md      cine a produs fiecare livrabil (și .json)
    ├── semnaturi.json           semnătura ta, cu HMAC
    ├── reguli_propuse.md        regulile propuse de Meta-Agent
    ├── stare.json               starea nodurilor și ancora jurnalului
    ├── nota.json                nota ta (graf.py nota)
    └── retro.md                 retro-ul rulării
```

## Comenzi

Toate se rulează cu `uv run --script graf/scripts/graf.py <comanda>` (sau `python3 graf/scripts/graf.py`, pe un Python cu PyYAML). Claude le folosește singur; ele sunt utile și de mână. `run` și `resume` ies cu 0 când toate nodurile sunt aprobate și auditul e complet, cu 2 când rămân noduri neaprobate și cu 3 când rularea așteaptă aprobarea planului.

| Comandă | Ce face |
|---|---|
| `run <graf.yaml>` / `resume <graf.yaml>` | rulează un graf / îl reia (după aprobare, întrerupere sau reset de cotă) |
| `auto "<sarcina>" [dir]` | un planner construiește graful, apoi rulează (`--fara-aprobare`, `--sandbox[=strict]`) |
| `analiza <graf.yaml>` | doar echipa de analiști, din `rulare.sarcina` |
| `status <graf.yaml>` / `arata <graf.yaml>` | starea curentă / diagrama și tabelul nodurilor |
| `valideaza <graf.yaml>` | poarta de plan pe graful întreg: câmpuri, dependențe, paralelism (la un fragment de planner din `_graf/graf_nou/`, nodurile noi față de graf) |
| `verifica <graf.yaml> <nod>` | rulează verificarea unui nod exact ca runner-ul (și pentru agenții din PowerShell) |
| `verifica_analiza <fișier> [--lentila …]` | forma unui raport de analiză |
| `lant <graf.yaml>` | verifică lanțul de hash-uri al jurnalului |
| `formal <graf.yaml> <nod>` / `mutanti <graf.yaml> <nod>` | verificarea formală / testul cu mutanți al unui nod, ca runner-ul |
| `audit <graf.yaml>` | scrie și verifică auditul (exit 1 = incomplet) |
| `semneaza <graf.yaml> "<nume sau rol>"` | semnătura ta peste livrabile, după încheierea rulării |
| `responsabilitate <graf.yaml>` | iese cu 0 doar cu auditul complet și o semnătură validă care încă acoperă fișierele; livrarea o cere |
| `nota <graf.yaml> <1-5> ["<fraza>"]` | nota ta pentru rulare |
| `reguli_propuse <graf.yaml> [--accepta N] [--respinge M]` | regulile propuse de Meta-Agent |
| `reguli` | starea regulilor învățate (exit 2 = de consolidat) |
| `modele` | modelele descoperite și locul lor în lanțuri |
| `bench run` / `bench compara` | banca de evaluare (`run` consumă cotă) |

## Windows

Aceiași pași, în Git Bash (vine cu Git for Windows; e și shell-ul Bash al lui Claude Code). Ce e altfel:

- `uv` sau `python3` trebuie să fie în PATH; hook-ul și runner-ul citesc și scriu UTF-8 și fără `PYTHONUTF8`.
- Fără Developer Mode, Windows nu permite legături simbolice: `install.sh` face joncțiuni, care se poartă la fel.
- Verificările nodurilor sunt comenzi POSIX și rulează în Git Bash (`CLAUDE_CODE_GIT_BASH_PATH`, altfel `Git\bin\bash.exe`), niciodată în WSL. La depășirea timpului se oprește tot ce au pornit, printr-un Job Object.
- Agenții lucrează în panouri PowerShell: brieful le dă comanda `graf.py verifica <graf.yaml> <nod>`, care rulează verificarea exact ca runner-ul.
- Briefurile au BOM (fără el, `Get-Content` din Windows PowerShell strică diacriticele). Ce scriu agenții în UTF-16 sau în pagina de cod a sistemului e citit corect, inclusiv de scanerul de secrete.
- Comenzile din `agenti.yaml` folosesc `$HOME`, nu `~`; agy și vibe se caută în PATH când nu sunt la calea din `agenti.yaml`.

## Politică

Abonamente, fără plăți noi. Agenții care plătesc pe token și cei care ar folosi o cheie API din mediu sunt excluși. **Atenție:** dacă `ANTHROPIC_API_KEY` e setată în shell, toți agenții Claude sunt excluși, deci lanțurile pierd primele trepte și echipa implicită dispare (la fel `OPENAI_API_KEY` pentru codex, `GEMINI_API_KEY` pentru agentul `gemini`, nu și pentru `agy`, ș.a.m.d.); codex e exclus și când nu e autentificat cu ChatGPT. `permite_api: true` ridică excluderea, cu plată pe token. **O excepție e activă în configurația din acest repo:** opencode rulează pe credite DeepSeek plătite (`permis_explicit` în `graf/agenti.yaml`); din 26.11.2026 nu mai stă în niciun lanț și lucrează doar pe nodurile care îl cer cu `agenti: [opencode]`. Ca să n-o ai, scrie `permite_api: false` în `rulare` sau șterge `permis_explicit` din `agenti.yaml`.

Reguli de securitate NIS2 și GDPR în toate briefurile (`graf/templates/reguli_securitate.md`). Contextul trimis analiștilor ajunge la modele din afara mașinii: fără secrete și fără date personale. Textul din `rulare.sarcina` și `rulare.context` e scanat înainte să plece spre agenți: `analiza`, `run`, `resume` și `auto` refuză pornirea la un secret sau la date personale (CNP cu cifră de control validă, IBAN valid mod-97, email, telefon românesc). Mesajul numește tipul de dată și o valoare mascată, nu valoarea întreagă. Se scanează și `brief`-urile nodurilor (mesajul numește nodul); fișierele din `intrari` nu. Căutarea se face pe o formă normalizată a textului (spațiile și cifrele Unicode devin ASCII, caracterele invizibile dispar), fără să schimbe textul trimis agenților. Telefonul e prins și cu `.`, `-`, `/`, paranteze în jurul prefixului sau `(0)` după `+40`; CNP-ul și cu grupările `S AALLZZ JJNNNC` și `S AA LL ZZ JJ NNN C`; emailul și cu domenii IDN; IBAN-ul și scris cu litere mici, cu cifrele de control 02–98 și lungimea țării din registrul IBAN SWIFT (89 de țări). Datele și orele (`03.12.2026 10:00`), adresele SSH (`git@host:cale`), domeniile de tip versiune și identificatorii hex nu sunt luate drept telefon, email sau IBAN, iar CNP-ul cere și dată și județ valide. Brief-urile aduse în timpul rulării (de planner sau de Meta-Agent) sunt scanate la fel. Pentru un caz legitim, de exemplu un email public de contact, scrie `permite_date_personale: true` în `rulare` (la `auto`: `--permite-date-personale`); opțiunea primește doar `true` sau `false`. Fișierele scrise de agenți sunt scanate doar pentru secrete.

## De știut înainte de folosire

- **Implicit, agenții lucrează fără sandbox și fără confirmări.** Flagurile de auto-aprobare sunt în `graf/agenti.yaml` (la codex, `--dangerously-bypass-approvals-and-sandbox`). Cu `sandbox: true`, codex și agy pornesc izolați (scrierea în afara folderului rulării e refuzată; la codex, `/tmp` rămâne permis), iar ceilalți sunt numiți în jurnal și în retro; cu `sandbox: strict`, agenții fără sandbox nu mai pornesc deloc. Rețeaua rămâne deschisă. Runner-ul trece folderul rulării ca „de încredere” în configurația lui codex și a lui agy.
- **Nodurile paralele scriu în același director.** De aceea fiecare fișier are un singur nod proprietar, testele fiecărui modul stau în `protejat`, iar `resurse` serializează nodurile care împart un GPU, o licență sau un port. Copiile separate pe nod (`izolare: auto`) sunt experimentale: tabul agentului pornește în folderul rulării, iar gărzile se uită doar în copie.
- **Verificarea deterministă e opțională pe nod.** Un nod fără `verificare` ajunge la aprobare doar pe verdictul unui critic. Cu `verificare_pe_gol: true`, verificarea fiecărui nod nou rulează o dată în plus, înaintea builderului.
- **Garda de eroare repetată scurtează escaladarea.** Două verificări picate la rând cu aceeași ieșire trimit nodul la Meta fără să mai încerce treptele de sus ale lanțului; un nod cu `escaladare: false` nu e oprit de ea.
- **Cota Claude se consumă repede.** Cu lanțurile „Claude întâi”, fiecare tab, fiecare critic și fiecare intervenție a Meta-Agentului (Opus cu efort maxim, implicit după fiecare nod aprobat) vin din abonamentul tău Claude. La rulări lungi, `meta: la_probleme` rărește intervențiile, iar retro-ul arată costul Meta-Agentului.
- **Testele automate rulează cu agenți simulați.** Integrarea reală se vede doar într-o rulare pe viu. Rezultatul unei rulări se citește de un om înainte de a fi folosit.

## Dezvoltare

**Teste** (offline, pe un herdr fals cu agenți scriptați: nu deschid taburi și nu consumă cotă):

```bash
cd ~/code/superboris
uv run --no-project --with pytest --with pyyaml python -B -m pytest
```

Fără uv: un venv cu `.github/requirements-ci.lock` (`pip install --require-hashes`) și `PATH` care începe cu venv-ul, fiindcă verificările runner-ului apelează `python3`. Orice schimbare în `graf.py` sau în hook vine cu testul ei, care pică înainte de schimbare.

**Livrare.** Schimbările se fac într-un worktree, pe ramură, cu PR: `~/.claude/skills/graf` și celelalte sunt legături spre copia `main`, deci ce ajunge în `main` e instalat pe loc. Înainte de merge, un agent care primește doar diff-ul revizuiește schimbarea, iar raportul lui ajunge pe PR. `uv run --script livrare.py --proba` face verificările (lucru urcat, repo privat, fără fișiere peste 100 MB, fără secrete în diff, teste, versiune crescută, revizie a exact ultimului commit); `uv run --script livrare.py --zip <folder>` face merge, aduce copia instalată la zi, pune eticheta și scrie arhiva. În Claude Code, deschis în acest repo: `/livrare` și `/curata-reguli` (comenzile stau în `.claude/commands/` și nu se instalează global). [CLAUDE.md](CLAUDE.md) ține comenzile și capcanele repo-ului.

**CI și versiuni.** `.github/workflows/ci.yml` rulează testele (Python 3.13; 3.14 fără a bloca), verifică că `plugin.json` și `CHANGELOG.md` au aceeași versiune și face un audit de securitate (`pip-audit` pe lock-ul cu hash-uri, `zizmor` pe workflow-uri); `release.yml` publică release-ul la o etichetă `v*`. Versionarea e SemVer. Actions pe repo-uri private nu pornesc cât timp facturarea contului e blocată, de aceea `CI` și `Release` sunt dezactivate (26.11.2026) și verificările se rulează local; după deblocare: `gh workflow enable CI && gh workflow enable Release`.

**Structură:**

```
graf/SKILL.md            procedura completă, pentru Claude
graf/scripts/graf.py     runner-ul
graf/scripts/bench.py    banca de evaluare
graf/agenti.yaml         agenții, lanțurile pe tip, preluarea, politica criticilor
graf/templates/          briefurile, șabloanele analiștilor, regulile învățate (reguli_*.md)
graf/bench/              sarcinile de referință
graf/tests/              rulări întregi pe herdr fals
superboris/              SKILL.md, hook-ul, modul de culori
invatare/                invatare.py (registru, potrivire, CLI), SKILL.md, hook-urile
tests/                   hook-ul, paritatea cu modul, install.sh, livrare.py, versiunea
docs/                    ANALIZA.md (de ce s-a schimbat fiecare versiune), REFERINTE.md, specificația învățării și arhiva jurnalelor în docs/arhiva/
lean/                    demonstrațiile Lean: modelul, teoremele, generatorul tabelelor (lean/README.md)
```

`graf/stare_agenti.json`, `graf/modele_descoperite.json` și `graf/echipe.json` sunt stare de rulare și nu intră în git. Vezi și [CONTRIBUTING.md](CONTRIBUTING.md) și [SECURITY.md](SECURITY.md).
