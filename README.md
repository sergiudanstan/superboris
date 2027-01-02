# superboris

[![CI](https://github.com/sergiudanstan/superboris/actions/workflows/ci.yml/badge.svg)](https://github.com/sergiudanstan/superboris/actions/workflows/ci.yml) [![CodeQL](https://github.com/sergiudanstan/superboris/actions/workflows/codeql.yml/badge.svg)](https://github.com/sergiudanstan/superboris/actions/workflows/codeql.yml) [![Latest release](https://img.shields.io/github/v/release/sergiudanstan/superboris)](https://github.com/sergiudanstan/superboris/releases/latest) [![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**Graph-based multi-agent orchestration for Claude, Codex and AGY, with deterministic gates and auditable execution.**

[Install](#instalare) · [Choose model and transport](#alegi-familia-și-transportul-din-numele-skill-ului) · [Offline tests](#testare-locală) · [Security](SECURITY.md) · [Releases](https://github.com/sergiudanstan/superboris/releases)

> **In English, briefly:** Claude Code skills that run a task as a graph of LLM agents in herdr terminal tabs, and that keep what they learn as a library of validated, model-independent skills. Between tasks the runner sends `/clear` so the next task does not pay for the previous one; an agent with no such command is killed and born again. Within a task the chat stays, so the prompt cache stays warm. Episodic memory, the skill library and agent statistics accumulate across those deaths. Every run follows four decision steps: begin with the end (a measurable success sentence the human accepts), what must be true (requirements with executable gates), the investment (nodes, agent minutes, quota) and impact vs effort with a YES list and a larger NO list. One decision analyst writes them (three lenses on request, with episodic and negative memory), Claude writes the plan from the YES list, and the runner executes independent nodes in parallel, each as a loop of builder → deterministic check → critic from another model → escalation to a stronger model. Every node state change goes through a fixed transition table, the event log is a hash chain, approval is bound to the gate that checked the same bytes, and a run exits 0 only with a complete decision audit. A small task (one deliverable, at most 2 modules and 45 agent minutes) takes a direct route instead: plan, one builder, the gate. Before anything touches disk, `run` and `resume` check the herdr pane and the whole `rulare:` configuration, and the task and every brief are scanned for secrets and personal data. A node with a `metrica` keeps a round only when the measured number improves (ratchet), and the critic judges the best variant. A successful run can be distilled into a skill candidate, validated deterministically, promoted only by a named human, composed into new runs and measured per skill. CHANGELOG, CONTRIBUTING and SECURITY are in English; the rest of the documentation is in Romanian.

**Teza.** Orchestratorul ideal nu e cel care controlează cel mai strict agenții, ci cel care maximizează inteligența colectivă a sistemului, păstrând garanții verificabile de siguranță, cost și responsabilitate. Competențele sunt persistente, agenții sunt efemeri: valoarea sistemului e patrimoniul de competențe validate pe care l-a acumulat, nu modelul folosit sau numărul de agenți. Modelele se înlocuiesc, agenții se recreează; biblioteca de skill-uri și experiența rulărilor rămân.

**Stare:** repo public din 18.12.2026, în folosire de autor, licență [MIT](LICENSE). Versiunea curentă este **0.8.11**
(`superboris/.claude-plugin/plugin.json`): atribuirea corectă a artefactelor verificării pe gol chiar și cu timestamp rotunjit, documentație corectată și teste reproductibile, cu corpus sintetic și jurnale recente. Înainte: 0.8.10, hook-ul `Stop` al învățării nu mai blochează, doar pune semnalele în coadă
și anunță `/invatare`; 0.8.9, `livrare.py` face merge prin squash, semnat de GitHub; 0.8.8, `livrare.py`
nu mai refuză un repo public; 0.8.7, hook-ul `Stop` al
învățării blochează cel mult o dată pe sesiune; 0.8.6, reparațiile auditului de 100 de scenarii al porților (o ieșire declarată
lipsă pică poarta, o dependență repetată e refuzată, o ștergere în afara `iesiri` e prinsă, valorile explicite
invalide nu mai cad pe implicit) și ale reviziei Codex. Înainte: 0.8.2, un hash hex complet nu mai trece drept telefon
sau CNP în detectoarele de date personale; 0.8.1, `run` și `resume` verifică panoul herdr înainte de orice efect pe
disc, iar cele trei comenzi împart aceeași verificare a configurației; 0.8.0, nodurile cu metrică (după skill-ul
supergem). Diagrama de la [Cum decurge o rulare](#cum-decurge-o-rulare) arată starea 0.8.6. Modificările sunt în [CHANGELOG.md](CHANGELOG.md), iar contractul CLI și YAML
este în [docs/REFERINTA.md](docs/REFERINTA.md). [Studiul de optimizare 0.7.6](docs/masuratori/optimizare_0.7.6.md)
și [recenzia externă](docs/REPOSITORY_REVIEW.md) sunt referințe istorice. Direcția COS și proiecția 2027–2029 sunt
în [docs/planuri/](docs/planuri/README.md), nu rezultate măsurate ale acestei versiuni.

**Cuprins:** [Pe scurt](#pe-scurt) · [Principii](#principii) · [Cum decurge o rulare](#cum-decurge-o-rulare) · [Guvernanță](#guvernanță) · [Competențe](#competențe) · [Instalare](#instalare) · [Folosire](#folosire) · [Politică](#politică) · [De știut înainte de folosire](#de-știut-înainte-de-folosire) · [Referință completă](docs/REFERINTA.md)

## Pe scurt

În Claude Code, într-un workspace [herdr](#instalare) (un multiplexor de terminal pentru agenți de cod: fiecare agent lucrează într-un tab al lui, iar herdr știe dacă lucrează, așteaptă sau s-a blocat), scrii:

```
superboris fă un dashboard pentru celula delta, cu teste
```

Claude din sesiunea curentă devine dispecerul și urmează cei patru pași de decizie: scrie starea finală (ce înseamnă „gata”, măsurabil) și ți-o arată; un analist de decizie scrie ce trebuie să fie adevărat, investiția și lista DA / lista NU, pornind de la ce au învățat rulările asemănătoare de dinainte. Claude scrie planul (un graf de noduri) doar din lista DA, un critic îl judecă, iar după aprobare (sub superboris, din 0.7.4, o dă Claude după ce citește planul; tu doar cu „cu aprobarea mea”) runner-ul `graf/scripts/graf.py` deschide singur taburi herdr cu agenți și execută graful. O rulare reușită se poate transforma într-un skill nou al sistemului, validat și promovat de tine.

Câțiva termeni: **builderul** face lucrarea unui nod; **criticul** e un alt model care o judecă (APROBAT sau MODIFICARI); **Meta-Agentul** supraveghează rularea și poate rescrie graful în limitele gărzilor; **foaia de decizie** e `ANALIZA.md`, scrisă în cei patru pași (starea finală, ce trebuie să fie adevărat, investiția, impact/efort cu listele DA și NU); o **lentilă** e o perspectivă a analizei extinse (cerințe, tehnic, risc, cu `analiza: lentile`); **retro-ul** e raportul de la sfârșit; un **skill** al bibliotecii e o metodă validată (graf-șablon cu verificări, independent de model). Numele câmpurilor și ale stărilor sunt fără diacritice (`iesiri`, `asteapta`). Rezultatul stă în `~/Downloads/<nume>/`, iar tot ce s-a întâmplat în `_graf/`.

Repo-ul are trei skill-uri Claude Code și biblioteca:

| Folder | Ce face |
|---|---|
| `graf/` | motorul: runner-ul `graf.py`, lanțurile de agenți (`agenti.yaml`), șabloanele de brief, regulile învățate, banca de evaluare, modelele Lean ale gărzilor |
| `superboris/` | cuvântul magic: un hook `UserPromptSubmit` pornește metoda când scrii `superboris <sarcina>`, iar un mod colorează cuvântul în câmpul de scriere |
| `invatare/` | învățarea recursivă a sesiunilor Claude Code: corecturile și greșelile devin lecții scrise în locul potrivit |
| `biblioteca/` | skill-urile construite de sistem din rulări reușite, validate și promovate de un om, cu versiuni și statistici |

## Principii

Din 0.6.0 metoda urmează cei patru pași ai deciziei rapide: întâi finalul, apoi ce trebuie să fie adevărat, apoi investiția, apoi impactul față de efort, cu o listă NU mai lungă decât lista DA. Fiecare pas e pus pe mecanismul care îi făcea deja o parte din treabă; doar ce lipsea e nou.

| Principiu | Unde stă în superboris |
|---|---|
| 1. **Începe cu finalul.** Succesul se definește înainte de lucru și se cade de acord asupra lui. | `rulare.succes`: o propoziție măsurabilă scrisă de Claude și arătată ție la pornire; secțiunea `## Starea finală` din analiză (cu „problema reală”); criticul de sistem și `REZUMAT.md` judecă față de ea; intră în amprenta aprobării |
| 2. **Ce trebuie să fie adevărat.** Condițiile fără de care finalul nu se atinge. | `## Ce trebuie să fie adevărat`: cerințele R, fiecare cu o poartă executabilă probată pe un exemplu corect și pe unul greșit; criticul e alt model decât builderul; riscurile, cu ce le prinde |
| 3. **Investiția se declară**, chiar aproximativ. | `## Investiția`: noduri, minute de agent, cotă; minutele intră în `max_minute_agent`, retro-ul le compară cu ce s-a cheltuit; garanțiile rămân proporționale |
| 4. **Impact / efort și lista NU.** Resursele sunt finite: ce nu se face e costul de oportunitate. | `## Impact / efort`: tabel 2×2, `### DA`, `### NU`; nodurile pornesc doar din DA; criticul de plan, Meta-Agentul și auditorul resping lucrul de pe lista NU |
| 5. **Acțiunea creează informație.** Nu aștepta informația perfectă. | un analist de decizie în loc de trei lentile și o sinteză (`analiza: lentile` le readuce), cel mult 5 întrebări cu ipoteze implicite, un critic de plan (doi peste 6 noduri sau cu `revizie_plan: complet`); agenții se nasc și mor (`/clear` între sarcini), memoria se acumulează |
| 6. **Ce trebuie să fie adevărat ca să nu se repete.** Greșelile făcute devreme sunt avantajul. | un nod eșuat lasă în memoria negativă condițiile (obiecțiile ultimului critic care l-a respins sau poarta picată), iar rularea următoare le primește la pasul 2; o reușită devine skill candidat, validat și promovat de un om |

Codul decide ce e permis, modelele propun ce urmează: starea unui nod trece doar prin tabelul `TRANZITII`, iar fiecare decizie a Meta-Agentului e validată înainte să se aplice ([Guvernanță](#guvernanță)).

Avantajul unui skill compus față de un agent singur se măsoară pe bancă (linie de bază, ablație). `graf/bench/istoric.jsonl` are primele rânduri reale: experimentul A/B din 01.12.2026 (`lant` față de `adaptiv`, pe `nota_md`), cu verdictul „rămâne lant” (2 rulări pe parte nu ajung), și o rulare `calc_py` pe 0.5.7 (trece, 5,3 min, o iterație). Biblioteca are trei skill-uri; `delta-celula` (01.12.2026) e primul extras de `graf.py competenta` dintr-o rulare care s-a închis singură și a trecut poarta ascunsă a băncii (`biblioteca/STARE.md`).

## Cum decurge o rulare

```mermaid
flowchart TB
    S(["superboris + sarcina"]) --> TR{"graf.py traseu<br/>după mărimea sarcinii"}
    TR -->|"1 livrabil, ≤ 2 module, ≤ 45 min"| DIR["Traseul direct<br/>plan Opus → un builder → poarta"]
    TR -->|"altfel, sau complet cerut"| P1["① Starea finală<br/>rulare.succes, arătată ție"]
    P1 --> MEM["Memorie episodică și negativă<br/>+ skill-uri potrivite"]
    MEM --> AD["Analistul de decizie<br/>(3 lentile cu analiza: lentile)"]
    P1 -.->|"sarcină mică: fără analiză"| PL
    subgraph DEC["ANALIZA.md: cei patru pași"]
        direction LR
        D1["① Starea finală"] --> D2["② Ce trebuie să fie adevărat<br/>R1… cu poartă executabilă"] --> D3["③ Investiția<br/>noduri, minute, cotă"] --> D4["④ Impact / efort<br/>lista DA · lista NU"]
    end
    AD --> DEC
    DEC --> PL["Claude scrie planul doar din DA<br/>graf.yaml + graf.py valideaza"]
    PL --> CP["Critic de plan<br/>doi peste 6 noduri sau complet"]
    CP --> AP{"Aprobarea planului<br/>Claude sub superboris"}
    AP --> PF["Pornire: panou herdr + configurația rulare<br/>secrete și date personale scanate<br/>refuz = nimic schimbat pe disc"]
    PF --> NA
    PF -->|"în paralel; canal MQTT și<br/>contract_de_la, opționale"| NB

    subgraph NA["nod A"]
        BA["builder<br/>fără tokeni: preia alt Claude"] --> VA["poarta R<br/>formal, mutanți"]
        VA --> MT{"nod cu metrică?"}
        MT -->|"da: runda păstrată doar dacă e mai bună"| BA
        MT -->|"nu, sau rundele s-au terminat"| KA["critic: alt model<br/>lista NU = în afara scopului"]
        KA -.->|"respins: model mai puternic"| BA
    end
    subgraph NB["nod B, în paralel cu A"]
        BB["builder"] --> VB["poarta R"] --> KB["critic"]
        KB -.->|"respins: model mai puternic"| BB
    end

    NA & NB -->|aprobate| NC["nod C: depinde de A și B"]
    NA & NB -.->|eșec| MN["Meta-Agent: adaptează din DA,<br/>nu adaugă din NU"]
    NC --> CS["Critic de sistem<br/>starea finală e atinsă?"]
    CS --> AU["Audit + responsabilitate<br/>exit 0 doar cu audit complet"] --> R(["Rezultat + REZUMAT.md<br/>verdictul față de starea finală"])
    DIR --> RD(["Rezultat + REZUMAT.md<br/>fără graf și fără audit de rulare"])
    R -.-> SK["reușită: skill candidat → validare<br/>→ promovare de tine → biblioteca/"]
    R -.-> NEG["eșec: ce trebuie să fie adevărat<br/>ca să nu se repete → memoria negativă"]
    NEG -.->|"rularea următoare, pasul ②"| MEM
    J[("_graf/log/evenimente.jsonl<br/>lanț de hash-uri · MQTT opțional")] -.- NA
```

**Prima verificare, înainte de pași.** Din 0.5.5 singura familie e Claude: se citește `epuizat_pana` pentru grupul de cotă `claude`. Când cota Claude e epuizată, rularea se oprește curat, fiindcă nu mai există altă familie care să preia. Detaliul e la [Agenți și rutare](docs/REFERINTA.md#agenți-și-rutare).

0. **Traseul (din 0.7.0).** `graf.py traseu` alege după mărimea sarcinii, estimată de Claude: la un singur livrabil de cel mult 2 module și 45 de minute de agent, traseul **direct** (planul scris de Opus, un builder, poarta executabilă, fără graf, fără analiză și fără critici de plan); altfel traseul **complet**, cu pașii de mai jos. `superboris complet` și `superboris rapid` forțează traseul.
1. **Starea finală (pasul ①).** Claude scrie în `rulare.succes` o propoziție măsurabilă (ce comandă iese cu 0, ce se vede, ce număr se atinge) și ți-o arată în primul mesaj. Nu așteaptă răspunsul ca să pornească analiza; o corectură a ta intră în `graf.yaml` înainte de plan. `succes` intră în amprenta aprobării, iar `graf.py valideaza` avertizează când lipsește.
2. **Analiza de decizie (pașii ②–④).** Un analist de decizie (cel mai puternic agent din lanțul `analiza`; fără critic din 0.7.4, pentru că planul o citește critic) primește rulările anterioare asemănătoare (rezultatul, nodurile eșuate cu cauza și condițiile ca să nu se repete, feedbackul ignorat, nota ta) și skill-urile validate potrivite. Scrie `ANALIZA.md` în cei patru pași: `## Starea finală` (cu problema reală), `## Ce trebuie să fie adevărat` (cerințele R cu criteriu și verificare, riscurile cu ce le prinde), `## Investiția`, `## Impact / efort` (tabel 2×2, `### DA`, `### NU`). La sarcinile mari, `analiza: lentile` pornește echipa de trei lentile în paralel (cerințe, tehnic, risc), iar sinteza lor scrie aceeași formă și pornește și cu două lentile din trei (`cvorum`), numind lentila lipsă la „## Limitări”. La sarcinile mici analiza se sare.
3. **Planul, din lista DA.** Claude transformă analiza în `_graf/graf.yaml` (sau compune skill-uri validate cu `graf.py din_competente`): fiecare nod pornește de la un element DA, nimic de pe lista NU nu intră, iar minutele din „Investiția” merg în `max_minute_agent`. Nodurile au fișierele lor (`iesiri`), dependențe și o `verificare` probată pe o lucrare corectă și pe una greșită dar plauzibilă. `graf.py valideaza` refuză coliziunile de fișiere între noduri paralele și verificările vide.
   Planul compară abordările plauzibile, identifică ipoteza care ar schimba alegerea și descrie interfețele prin exemple.
4. **Revizia planului și execuția.** Un critic judecă planul din ambele perspective (trasabilitate DA → nod → poartă, lista NU respectată, fiecare nod își merită locul); doi critici în paralel doar peste 6 noduri sau cu `revizie_plan: complet`. Rularea se oprește pentru aprobare, pe care sub superboris o dă Claude (din 0.7.4; jurnalul o scrie `aprobare_dispecer`, iar auditul o arată la avertismente); observațiile corecte ale criticului le aplică întâi dispecerul (Claude, deja în sesiune), din `_graf/observatii_plan.md`, nu un Meta-Agent nou. Doar „fără aprobare” lasă Meta-Agentul să le aplice. Înainte de orice efect pe disc (din 0.8.1), `run` și `resume` verifică panoul herdr (`HERDR_ENV=1`) și spațiul lui, iar `valideaza`, `run` și `resume` trec prin aceeași verificare a opțiunilor `rulare:`: o valoare greșită sau un panou lipsă oprește pornirea fără să arhiveze fragmente ori să șteargă copii de lucru. Sarcina, contextul și fiecare brief sunt scanate pentru secrete și date personale înainte să plece spre agenți (din 0.8.2, un hash hex complet nu mai e luat drept telefon sau CNP). Nodurile independente rulează în taburi separate (implicit cel mult 6), fiecare pornind imediat ce dependențele lui sunt aprobate. Între sarcini, inclusiv o iterație nouă a aceluiași nod, runner-ul cere o conversație nouă cu `/clear`. Pe fiecare nod: builderul lucrează, verificarea rulează (plus proprietăți formale scrise de alt agent și testul cu mutanți la cod, nu și la nodurile care randează), criticii judecă în paralel. Un nod cu `metrica` (din 0.8.0) rulează întâi runde scurte după poartă: fiecare rundă e păstrată doar dacă numărul măsurat e strict mai bun, altfel ieșirile revin la cea mai bună variantă, fără critic între runde; criticul judecă la sfârșit varianta cea mai bună, iar o modificare cerută de el care scade metrica e anulată. Un agent rămas fără tokeni e preluat de alt model Claude din `preluare`, care continuă munca, nu o reia; un tab de echipă liber de peste 10 minute (`tab_inactiv`) se închide. Lucrarea respinsă trece la următorul model, mai puternic, și nu coboară sub cel respins nici când penalizarea a schimbat ordinea; o obiecție repetată a aceluiași critic primește a doua opinie; o iterație respinsă din nou cu aceleași ieșiri e marcată „feedback ignorat”. La un eșec, Meta-Agentul adaptează graful din lista DA, nu adaugă lucru de pe lista NU. În modul implicit `la_probleme`, aprobarea eliberează dependențele fără încă o tură Meta.
5. **Încheierea.** Criticul de sistem spune întâi dacă starea finală e atinsă, apoi judecă tot rezultatul față de sarcină. Runner-ul scrie auditul și documentul de responsabilitate; rularea iese cu 0 doar cu auditul complet. `retro.md` arată nodurile, buclele pe fiecare nod, paralelismul realizat față de cel planificat, escaladările, predările, ocuparea agenților, eșecurile pe cauză, bugetul, evaluabilitatea cerințelor, calitatea criticilor și memoria scrisă de rulare. Claude scrie apoi `REZUMAT.md` (cel mult 120 de cuvinte: verdict în 1–2 propoziții, întâi față de starea finală, cauza principală cu procentul de încredere, 4 opțiuni, dovezile ca simple căi), îl verifică cu `graf.py rezumat` și în chat raportează doar rezumatul: viteza de citire a omului e strangularea, restul e dovadă. Urmează nota ta (`graf.py nota`), semnătura ta peste livrabile (`graf.py semneaza`) și, dacă rularea o merită, un skill nou.

## Guvernanță

Guvernanța e **built-in**: e în runner, deterministă, și nu depinde de bunăvoința niciunui model.

| Ce | Al cui e | Cum se impune |
|---|---|---|
| Fiecare fișier al rezultatului | al unui singur nod (`iesiri`) | `valideaza` refuză două noduri concurente care scriu același fișier; cu `iesiri_stricte: true`, o scriere în afara `iesiri` respinge nodul direct |
| Testele de acceptare | ale nimănui dintre builderi (`protejat`) | fotografiate înaintea builderului; o atingere e restaurată și respinge iterația |
| Starea unui nod | a runner-ului | tabelul `TRANZITII`; orice altceva rămâne în jurnal ca `tranzitie_nepermisa` |
| Planul aprobat | al tău | oprirea pentru aprobare; cu `aprobare_meta`, o schimbare a Meta-Agentului peste planul aprobat (noduri noi cu risc: orice cheie în afara `id`, `tip`, `brief`, `agenti`, `iesiri`, `critic`, `max_iter`, `intrari`, `resurse`, `depinde_de`, `competente` (de pildă `verificare`, care e o comandă shell), `iesiri` în afara `_graf/noduri/<id>/` (la `imparte`, și ale nodului împărțit; căile cu `\`, `~`, `:` sau absolute au risc), `tip` altul decât `mecanic` sau `continut`, id care începe cu `_` sau coincide la `casefold` cu al unui nod existent, agenți neautorizați, fără `iesiri`, câmpuri-listă care nu sunt liste, `critic` în afara 1..3 sau `max_iter` în afara 1..8; activarea lui `formal` pe un nod existent cere aprobare; `iesiri`, `protejat`, `verificare` schimbate, scoaterea agenților din lanț…) așteaptă din nou „da”-ul tău; un nod nou fără risc se aplică fără aprobare (`graf.py respinge_meta` la refuz) |
| Regulile și skill-urile | ale tale | Meta-Agentul propune reguli (`max_reguli_meta: 0`), un skill intră în bibliotecă doar prin `promoveaza "<cine>"` |
| Livrabilul | al agentului și al modelului care l-au produs, apoi al tău | `responsabilitate.md` (hash, agent, model, plată, cerințe acoperite, contribuțiile din afara buclei din `contributii.json`) și semnătura ta cu HMAC |

Gărzile `verificare_obligatorie`, `iesiri_stricte`, `aprobare_meta` și detectorul de date personale au modele în Lean, cu teoreme demonstrate, iar testele diferențiale cer ca `graf.py` să dea verdictele modelului ([graf/lean/](graf/lean/)). Logica tranzițiilor, a `cvorum` și a lanțului jurnalului e demonstrată separat, în [lean/](lean/README.md).

Tranzițiile au și un [model Bend](bend/README.md): cinci legi în `LAWS.bend`, dovezi în `PROOF.bend`, tabel generat din Python și test diferențial pe toate cele 36 de perechi de stări. Nu schimbă runner-ul și nu demonstrează codul Python; `bend PROOF.bend` este poarta înainte de commit. Bend este opțional pentru folosire și pentru suita Python: fără el se verifică sincronizarea tabelului, iar demonstrațiile sunt sărite.

## Competențe

Experiența rulărilor se păstrează în afara chatului: memoria episodică (rulările asemănătoare ajung la analist), memoria negativă (metodele eșuate, cu condițiile ca să nu se repete), biblioteca de skill-uri (`biblioteca/`, validate determinist și promovate doar de un om, cu `graf.py promoveaza`) și rutarea adaptivă între skill-uri (`cos.py`, experiment activ). Pașii, comenzile și garanțiile: [docs/REFERINTA.md](docs/REFERINTA.md#competențe-memorie-și-bibliotecă-de-skill-uri).

## Instalare

> **Înainte de prima rulare:** configurația implicită activează `sandbox: true` și `aprobare: true`. Sandbox-ul Claude este un mod de permisiuni, nu izolare la nivel de kernel; agenții folosesc cota abonamentelor configurate. Citește [De știut înainte de folosire](#de-știut-înainte-de-folosire).

Cerințe: Claude Code, herdr, [uv](https://docs.astral.sh/uv/) (sau Python 3.10+ cu PyYAML) și, opțional, agenții externi pe care vrei să-i folosești, instalați și autentificați pe abonamentele tale (cei care lipsesc sunt săriți). Lean 4 (`lake`) e opțional: fără el, testele care reconstruiesc modelele sunt sărite.

```bash
git clone https://github.com/sergiudanstan/superboris.git ~/code/superboris
~/code/superboris/install.sh
```

`install.sh` leagă `graf`, `superboris` și `invatare` în `~/.claude/skills`, adaugă în `~/.claude/settings.json` hook-ul cuvântului magic, hook-urile învățării și garda dispecerului (`superboris/garda_dispecer.py`, din 0.6.7; codul e în pachetul `superboris/garda/`: Bash, comenzi, `xargs`, git, variabile shell, scripturi, `make`/`npm` și constantele din codul inline) (după o copie `settings.json.bak-superboris-<dată>`) și, dacă herdr e instalat, scrie skill-ul lui oficial cu `herdr --skill`. Dacă un eveniment de hook pe care îl modifică (inclusiv `PreToolUse`) are o structură invalidă, instalatorul se oprește înainte să creeze legături sau să scrie setările. Se poate rula de oricâte ori: nu șterge nimic, nu suprascrie o legătură existentă și aduce la zi doar comanda hook-urilor scrise de el. La final tipărește regulile de adăugat în `permissions.allow` (`Bash(herdr *)` și comanda runner-ului).

Hook-urile învățării sunt globale; hook-ul `Stop` pune corecturile în coadă și afișează o dată „lecții nescrise: /invatare”; retro-ul îl pornești tu cu `/invatare`, pentru că o tură cerută de hook ar reciti tot contextul. Învățarea se oprește cu `INVATARE_OPRIT=1` sau cu fișierul `~/.claude/invatare/oprit`. Modul care colorează cuvântul `superboris` e pluginul din `superboris/` și se adaugă din Claude Code cu `/plugin`; fără el metoda merge la fel. Cu `uv` în PATH, hook-ul și runner-ul pornesc cu `uv run --script`: Python-ul și pachetele vin din antetul PEP 723.

Prima rulare pe o mașină nouă merită făcută într-un repo de probă, cu un graf mic în care o verificare pică intenționat, `meta: niciodata` și `max_iter: 2`: nodul trebuie să eșueze, nodurile care depind de el să fie `blocat`, iar rularea să iasă cu 2. Pentru asta există și proba rapidă cu consum minim de tokeni [graf/proba_smoke/](graf/proba_smoke/README.md) (`--dry-run`, `--fara-critic`, `--cu-metrica`, `--test-esec`, `--test-trisor`).

## Folosire

Într-o sesiune Claude Code deschisă într-un workspace herdr:

| Scrii | Se întâmplă |
|---|---|
| `superboris <sarcina>` sau `/superboris <sarcina>` | traseul se alege după mărimea sarcinii (`graf.py traseu`, din 0.7.0): **direct** la un livrabil de cel mult 2 module și 45 de minute (planul scris de Opus 5.5, un builder, poarta executabilă, fără graf), altfel **complet**: analiză (dacă sarcina o merită), plan, revizie, o oprire pentru aprobare, execuție |
| `superboris complet <sarcina>` (sau `--complet`, „în mod complet”) | traseul complet, fără alegere automată |
| `superboris auto <sarcina>` (sau `--auto`) | traseu automat; aprobarea rămâne activă. Folosește explicit `fără aprobare` sau `--fara-aprobare` numai dacă dorești să o dezactivezi. |
| `superboris rapid <sarcina>` (sau `--rapid`, „în mod rapid”) | analiza scrisă de Claude, cel mult 3 noduri, fără revizia planului și fără critic de sistem; pentru sarcinile cu un singur livrabil (vezi `superboris/SKILL.md`, „Modul rapid”) |
| `… cu analiză` / `… fără analiză` | forțează sau sare analiza |
| `/graf <sarcina>` | metoda, fără cuvântul magic |
| `/graf resume ~/Downloads/<nume>/_graf/graf.yaml` | reia o rulare oprită (aprobare, întrerupere, reset de cotă) |

Runner-ul pornește doar într-un panou herdr (`HERDR_ENV=1`); altfel refuză, cu mesaj. Cuvântul activează metoda doar scris ca atare: între ghilimele, backtick-uri sau paranteze, într-o cale ori cu sufix e doar o mențiune.

### În timpul rulării

- **Dovezi directe.** Planificatorul cere ca porțile pentru observarea obligatorie să refuze și un raport bine formatat, dacă lipsește dovada cerută. Runnerul execută poarta din plan; nu poate determina singur dacă o comandă arbitrară verifică suficient.
- **Taburi.** Fiecare agent lucrează în tabul lui, etichetat `<agent> · <nod>`; taburile de echipă primesc sarcini pe rând, tabul unui agent fără cotă, tăcut, blocat sau peste timp se închide, iar un tab de echipă care stă degeaba peste `tab_inactiv` secunde (implicit 600) se închide și el.
- **Notificări.** herdr anunță, cu sunet, oprirea pentru aprobare și sfârșitul rulării.
- **Unde e.** `graf.py status <graf.yaml>` arată starea fiecărui nod; fiecare eveniment ajunge în `_graf/log/evenimente.jsonl`.
- **Canal între agenți (opțional, din 0.7.9).** Cu `rulare.canal: mqtt`, builderii care pot rula deodată își trimit mesaje în timpul lucrului (`graf.py mesaj trimite` / `mesaj inbox --asteapta N`), fără să aștepte ca celălalt să termine. Mesajul ajunge live prin MQTT (Mosquitto pe `localhost:1883`) și rămâne în `_graf/mesaje.jsonl`; fără broker, inbox-ul citește fișierul. Oprit implicit.
- **Observare live (opțional, din 0.7.12).** Cu `rulare.observare: mqtt`, fiecare eveniment al rulării pleacă și pe MQTT după ce e scris în jurnal; starea nodurilor și prezența runner-ului (cu Last Will) sunt retained. `graf.py urmareste <graf.yaml>` le arată în terminal și verifică lanțul de hash-uri pe flux; `docs/observare/node-red-flow.json` e un tablou Node-RED. Brokerul doar transportă: fără el, rularea e identică. Oprită implicit.
- **Contracte între noduri paralele (din 0.7.12).** `contract_de_la: {<nod>: "<ce valoare>"}` în locul lui `depinde_de`, când un nod are nevoie de la altul doar de o valoare mică: pornesc deodată, valoarea trece prin canal, iar consumatorul se aprobă doar după ce a citit-o; o valoare schimbată după aprobare îl reia.
- **Contractul întâi (regulă de plan, din 0.7.13).** Când noduri paralele trebuie să se potrivească pe o interfață (schema unui API, tipuri, semnături, formatul unui fișier comun), Claude o scrie și o commit-uiește în bază înainte de rulare, sau o dă unui nod mic `mecanic` de care depind ceilalți; fișierul ei e în `intrari` și `protejat` la nodurile paralele.
- **Noduri cu metrică (din 0.8.0, după skill-ul supergem).** `metrica: {comanda, directie, runde}` pe un nod al cărui rezultat e un număr continuu: după ce poarta trece, runner-ul păstrează doar rundele strict mai bune și revine la cea mai bună variantă după celelalte (ratchet), fără critic și fără escaladare între runde; criticul judecă la final cea mai bună variantă. Regula de plan pentru livrabilele cu cifre (poarta recalculează valorile cheie pe altă cale) și cerința criticului pentru afirmațiile globale și limite vin din același test A/B (04.12.2026).
- **Ce a adus memoria.** Analiza pune în jurnal `memorie_folosita`: rulările, skill-urile și memoria negativă găsite, cu scorul, metoda (jaccard sau vectori) și ce a intrat în brief.
- **Transport orch (opțional, pasul 2 din 03.12.2026).** Cu `rulare.transport: orch` (sau `SUPERBORIS_TRANSPORT=orch`), agenții Claude pornesc prin API-ul pe socket al herdr, cu clientul copiat din orch (`graf/scripts/orch_nucleu/`): tabul primește variabilele de mediu direct, fără linia tastată în shell. Cât agentul lucrează, starea vine pe evenimente herdr (`pane.agent_status_changed`), nu din cereri la 5 s; o verificare directă la 30 s prinde un panou închis fără eveniment. Cu `observare: mqtt`, starea fiecărui agent e publicată retained pe `superboris/v1/run/<rulare>/agent/<nod>` (`working`, …, la final `terminat` cu rezultatul), separat de evenimentele numerotate din `ev/`. Evenimentul `start` notează `pornire_sec` și `transport` pentru orice tab abia pornit. Implicit `herdr` (CLI).
- **Memorie vectorială (opțional, din 0.7.9).** Cu `rulare.memorie_vectoriala: true`, rulările anterioare, skill-urile și memoria negativă se găsesc și când sarcina e spusă cu alte cuvinte (embeddings locale Ollama, SQLite + sqlite-vec); fără Ollama, memoria rămâne pe cuvinte comune. Cache-ul de vectori are cheia lui orch (model, tip, text), deci `SUPERBORIS_VECTOR_DB=~/.orch/state.db` împarte embeddings-urile cu orch. Oprită implicit.
- **Aprobarea.** La exit 3, planul e în `_graf/graf_propus.md` și în `plan_efectiv.yaml`. Aprobi cu `resume`; ca să schimbi ceva, editezi `_graf/graf.yaml` (editarea ta câștigă peste rescrierile Meta-Agentului) și apoi dai `resume`.
- **Când un nod eșuează.** După `max_iter` încercări, nodul ajunge la Meta-Agent, care îl poate reprograma; altfel devine `esuat` (cu `cauza` în stare și în retro), nodurile din aval devin `blocat`, rularea iese cu 2.
- **Oprire și reluare.** Runner-ul pornit de Claude nu răspunde la Ctrl+C; se oprește cu `kill -TERM`. Din 0.8.4, la SIGTERM sau SIGHUP închide blocurile Rex și taburile herdr ale agenților care lucrau (taburile de echipă libere rămân pentru reluare), scrie `oprit` în `stare.json`, ca garda dispecerului să nu mai blocheze folderul, și jurnalizează `oprit_semnal`; un agent rămas neînchis apare la avertismentele auditului. La `resume`, nodurile aprobate rămân aprobate. O coadă a jurnalului tăiată între porniri rămâne dovedită (`jurnal_rupt`) și face auditul incomplet.

## Politică

Abonamente, fără plăți noi. Agenții care plătesc pe token și cei care ar folosi o cheie API din mediu sunt excluși. **Atenție:** dacă `ANTHROPIC_API_KEY` e setată în shell, toți agenții Claude sunt excluși, iar cu ei nu mai rămâne niciun agent de rulat. `permite_api: true` ridică excluderea, cu plată pe token. Din 0.5.5 nu mai există nicio excepție `permis_explicit` (opencode a fost scos din `graf/agenti.yaml`).

Reguli NIS2 și GDPR în toate briefurile (`graf/templates/reguli_securitate.md`). Sarcina, contextul și briefurile (inclusiv cele aduse de planner, de Meta-Agent sau dintr-un skill) sunt scanate înainte să plece spre agenți: secretele refuză mereu, datele personale (CNP valid, IBAN valid mod-97, email, telefon românesc) refuză pornirea, cu tipul și o valoare mascată în mesaj; `permite_date_personale: true` le permite pentru un caz legitim. Un skill candidat cu secrete sau date personale nu trece validarea.

## De știut înainte de folosire

- **Implicit, aprobarea oprește** (revizia planului sau un fragment de planner; `superboris auto` și `--auto` nu mai sar peste ea: opt-out-ul e „fără aprobare” sau `--fara-aprobare`). **Sandbox-ul e pornit.** Singura intrare de sandbox din `agenti.yaml` e Claude, care pierde `--dangerously-skip-permissions` și pornește cu `--permission-mode auto`: clasificatorul Claude Code aprobă sau refuză fiecare acțiune fără să oprească tura; e mod de permisiuni, nu jail de kernel. (`acceptEdits`, folosit întâi, oprea la fiecare comandă bash: criticul a stat 2 min 47 s la dialog și nodul a fost predat.) Alt tip de agent nu pornește deloc (`KINDS_PERMISE`); agenții shell de test pornesc cu `sandbox_neacoperit`. `sandbox: strict` îi lasă pe dinafară; Claude poate porni, iar retro-ul spune că nu e jail. Tot cu `strict`, comenzile de verificare scrise de agenți (planner, Meta, mutanți) și proprietățile formale nu rulează: refuzul e în jurnal (`refuz_strict`) și în retro; comenzile scrise de om rulează cu drepturile runner-ului. Aliasurile Claude împart cota contului (`cota: claude`): o limită de cont îi marchează pe toți, una pe model doar pe cel care a primit-o. `izolare` rămâne `niciuna`: în folderul comun, o scriere în afara `iesiri` e respinsă doar când se știe cine a scris-o.
- **Nodurile paralele scriu în același director.** De aceea fiecare fișier are un singur proprietar și testele stau în `protejat`; `izolare: auto` e experimentală.
- **Verificarea deterministă e opțională pe nod**, dacă nu ceri `verificare_obligatorie: true`.
- **`/clear` între sarcini, nu în mijlocul lor.** O sesiune lungă re-trimite sarcina veche la fiecare tură. Cache-ul face prefixul ieftin, nu gratuit, și expiră (cam o oră pe abonament, cam cinci minute pe API). După pauză, transcriptul vechi se citește la preț întreg. `/clear` rupe cache-ul o dată, pe un brief mic. În sarcină nu se schimbă modelul și nici efortul: alegerea stă în lanț, înainte de tab. Toți agenții Claude din `agenti.yaml` au `/clear`; agenții shell de test, fără `reset`, au tabul închis între sarcini.
- **Cota Claude se consumă repede.** Cu lanțurile „Claude întâi”, fiecare critic și fiecare intervenție Meta vin din abonamentul tău; `meta: la_probleme`, `livrabil_unic: true` la un singur livrabil (din 0.6.7 impus de cod: testele și documentele metodei nu se numără ca livrabile) și bugetele (`max_apeluri`, `max_minute_agent`) le țin în frâu. Un singur coordonator scrie în jurnal și în ieșiri: altfel rularea se oprește (`scriitor_strain`); o ieșire schimbată după poartă se reverifică înainte de aprobare. La fel, dacă un agent scrie în `_graf/stare.json` sau în `graf.yaml`, runner-ul le reface, nu mai pornește noduri noi și iese cu 2 (`stare_runner_modificata`); planul se schimbă după ce rularea s-a oprit.
- **Testele automate rulează cu agenți simulați.** Integrarea reală se vede doar într-o rulare pe viu; rezultatul se citește de un om înainte de folosire, iar un skill se promovează doar după ce l-a văzut un om.

## Testare locală

Suita de regresie folosește agenți simulați, fără apeluri LLM reale. Din rădăcina unui checkout separat, cu Python 3.13 și Node.js disponibile:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --require-hashes -r .github/requirements-ci.lock
python -B -m pytest
python .github/scripts/check_versions.py
bash -n install.sh
```

Lean și Bend sunt opționale; verificările lor pot fi sărite dacă instrumentele nu sunt disponibile. Testarea simulată nu confirmă disponibilitatea modelelor, autentificarea sau comportamentul terminalelor pe o mașină reală.

## Referință

Detaliile care nu se citesc la prima folosire stau în [docs/REFERINTA.md](docs/REFERINTA.md): `/clear` între sarcini, competențele pas cu pas, câmpurile nodurilor și opțiunile `rulare:`, agenții și rutarea, verificarea și auditul, măsurarea, ce rămâne pe disc, comenzile, Windows și dezvoltarea. Decizia despre direcția repo-ului, scrisă în cei patru pași: [docs/DECIZIE.md](docs/DECIZIE.md).

### Alegi familia și transportul din numele skill-ului

După `bash install.sh`, pornește o sesiune nouă în client. Scrie, de exemplu,
`superboris-agy-rex pregătește un raport de inventar` ca mesaj de lucru, sau invocă
explicit skill-ul (în Claude Code / Antigravity: `/superboris-agy-rex`; în Codex: `$superboris-agy-rex`).

| În Herdr | Exclusiv în Rex | Familie |
|---|---|---|
| `superboris-claude` | `superboris-claude-rex` | Claude |
| `superboris-codex` | `superboris-codex-rex` | Codex, modelul configurat în CLI |
| `superboris-agy` | `superboris-agy-rex` | Antigravity CLI, Gemini 4 Neon |

Instalatorul adaugă și aliasurile în locațiile Codex și Antigravity existente. Dacă pregătește `~/.agents/skills` pentru skill-ul oficial herdr, instalează acolo și cele șase aliasuri din prima rulare.
`SUPERBORIS_INSTALL_EXTRA_SKILLS=1 bash install.sh` creează explicit ambele locații.

Aliasul fixează transportul și familia tuturor **agenților runner-ului**, inclusiv
plannerul, analiștii, criticii și înlocuitorii. Nu schimbă modelul conversației din
care ai pornit comanda. În Herdr, pornește dintr-un panou Herdr. Pentru Rex, pornește
serverul Rex local și asigură-te că `rex` este în PATH (pe macOS găsim și CLI-ul
inclus în Rex Server). Rex execută fiecare tură într-un bloc propriu cu CLI-ul local;
nu apelează Herdr, tmux sau alt multiplexer. Lipsa serverului/agentului ori o eroare
nu schimbă profilul. CLI-ul agentului trebuie instalat și autentificat.

Merge și direct din terminal, fără un client de chat:

```sh
uv run --script ~/.claude/skills/graf/scripts/graf.py superboris-codex-rex "sarcina" "/cale/folder-nou"
```

Pentru un graf existent, setează `rulare.profil: superboris-codex-rex` (sau aliasul
ales). Analiza derivată și un `resume` citesc profilul din graf, fără să depindă de
variabilele sesiunii. La oprirea de aprobare, verifică planul și continuă cu
`graf.py resume /cale/_graf/graf.yaml`. `superboris` fără sufix păstrează traseul vechi.
