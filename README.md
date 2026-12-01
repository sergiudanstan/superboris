# superboris

> **In English, briefly:** Claude Code skills that run a task as a graph of LLM agents in herdr terminal tabs, and that keep what they learn as a library of validated, model-independent skills. Between tasks the runner sends `/clear` so the next task does not pay for the previous one; an agent with no such command is killed and born again. Within a task the chat stays, so the prompt cache stays warm. Episodic memory, the skill library and agent statistics accumulate across those deaths. Every run follows four decision steps: begin with the end (a measurable success sentence the human accepts), what must be true (requirements with executable gates), the investment (nodes, agent minutes, quota) and impact vs effort with a YES list and a larger NO list. One decision analyst writes them (three lenses on request, with episodic and negative memory), Claude writes the plan from the YES list, and the runner executes independent nodes in parallel, each as a loop of builder → deterministic check → critic from another model → escalation to a stronger model. Every node state change goes through a fixed transition table, the event log is a hash chain, approval is bound to the gate that checked the same bytes, and a run exits 0 only with a complete decision audit. A successful run can be distilled into a skill candidate, validated deterministically, promoted only by a named human, composed into new runs and measured per skill. CHANGELOG, CONTRIBUTING and SECURITY are in English; the rest of the documentation is in Romanian.

**Teza.** Orchestratorul ideal nu e cel care controlează cel mai strict agenții, ci cel care maximizează inteligența colectivă a sistemului, păstrând garanții verificabile de siguranță, cost și responsabilitate. Competențele sunt persistente, agenții sunt efemeri: valoarea sistemului e patrimoniul de competențe validate pe care l-a acumulat, nu modelul folosit sau numărul de agenți. Modelele se înlocuiesc, agenții se recreează; biblioteca de skill-uri și experiența rulărilor rămân.

**Stare:** repo privat, în folosire de autor; fără licență (proprietar). Versiunea curentă e **0.6.0** (`superboris/.claude-plugin/plugin.json`). Istoricul recent e în [CHANGELOG.md](CHANGELOG.md); versiunile de până la 0.2.58 stau în [CHANGELOG-archive.md](CHANGELOG-archive.md). Jurnalul lung de motive, până la 0.2.62, e arhivat în [docs/arhiva/ANALIZA.md](docs/arhiva/ANALIZA.md). Recenzia externă: [docs/REPOSITORY_REVIEW.md](docs/REPOSITORY_REVIEW.md). Direcția COS și proiecția 2027–2029 sunt planuri, în [docs/planuri/](docs/planuri/README.md), nu un sistem măsurat.

**Cuprins:** [Pe scurt](#pe-scurt) · [Principii](#principii) · [Cum decurge o rulare](#cum-decurge-o-rulare) · [Competențe](#competențe-memorie-și-bibliotecă-de-skill-uri) · [Guvernanță](#guvernanță) · [Instalare](#instalare) · [Folosire](#folosire) · [Planul](#planul-noduri-și-opțiuni) · [Agenți și rutare](#agenți-și-rutare) · [Verificare și audit](#verificare-și-audit) · [Măsurare](#măsurare-și-învățare) · [Ce rămâne pe disc](#ce-rămâne-pe-disc) · [Comenzi](#comenzi) · [Windows](#windows) · [Politică](#politică) · [De știut](#de-știut-înainte-de-folosire) · [Dezvoltare](#dezvoltare)

## Pe scurt

În Claude Code, într-un workspace [herdr](#instalare) (un multiplexor de terminal pentru agenți de cod: fiecare agent lucrează într-un tab al lui, iar herdr știe dacă lucrează, așteaptă sau s-a blocat), scrii:

```
superboris fă un dashboard pentru celula delta, cu teste
```

Claude din sesiunea curentă devine dispecerul și urmează cei patru pași de decizie: scrie starea finală (ce înseamnă „gata”, măsurabil) și ți-o arată; un analist de decizie scrie ce trebuie să fie adevărat, investiția și lista DA / lista NU, pornind de la ce au învățat rulările asemănătoare de dinainte. Claude scrie planul (un graf de noduri) doar din lista DA, un critic îl judecă, iar după aprobarea ta runner-ul `graf/scripts/graf.py` deschide singur taburi herdr cu agenți și execută graful. O rulare reușită se poate transforma într-un skill nou al sistemului, validat și promovat de tine.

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

Avantajul unui skill compus față de un agent singur se măsoară pe bancă (linie de bază, ablație). `graf/bench/istoric.jsonl` are primele rânduri reale: experimentul A/B din 01.12.2026 (`lant` față de `adaptiv`, pe `nota_md`), cu verdictul „rămâne lant” (2 rulări pe parte nu ajung), și o rulare `calc_py` pe 0.5.7 (trece, 5,3 min, o iterație). Singurul skill din bibliotecă, `fivebar-cinematica`, nu a fost extras de `graf.py competenta` și nu e semnat (`biblioteca/STARE.md`).

## /clear între sarcini

Regula e impusă de runner, nu de obiceiul agentului.

| | Ce se întâmplă |
|---|---|
| În sarcină | Conversația rămâne. Cache-ul de prefix acoperă ce e identic de la începutul cererii. Nu se trimite `/clear` la `INTREABA`. Modelul și efortul nu se schimbă pe același tab: sunt alese în lanț, înainte de naștere. |
| Între sarcini | `/clear`. O iterație nouă a aceluiași nod e tot o sarcină nouă: feedbackul stă în brief, nu în chatul vechi. Cache-ul se rupe o dată. Contextul nou e brief-ul, nu transcriptul de dinainte. |
| Golirea, pe viu | `/clear` pleacă fără `--wait` (nu pornește o tură; cu `--wait`, herdr aștepta 5,4 s la fiecare sarcină) și doar după ce tura veche s-a oprit. Dacă agentul încă lucrează sau stă la un dialog, nu se golește nimic: tabul moare (`context_negolit`) și sarcina următoare naște un tab nou. Probat pe 30.11.2026 cu Claude: după `/clear` sesiunea nouă conține doar brief-ul ei. |
| Fără comandă de golire | Tabul moare (`tab_inchis`, motiv `intre_sarcini`) și sarcina următoare naște un tab gol. Azi: doar agenții de test; agenții Claude din `agenti.yaml` au `/clear`. |
| După o predare | Agentul tăcut, blocat sau peste timp nu rămâne în echipă: tabul lui se închide, ca să nu scrie târziu în lucrarea predată altuia. Un `run` nou în același folder mută fragmentele vechi ale plannerului în `_graf/graf_nou/vechi/`, iar tabul de echipă al unei rulări vii din același folder nu se ia. La finalul unei rulări cu sandbox, taburile ei de echipă se închid (`echipa_inchisa`): un tab izolat e legat de folderul lui și ar rămâne orfan. |
| Memoria | Nu e chatul. `stare_agenti.json`, episoadele, biblioteca și lecțiile rămân și cresc. Adaptarea (cine coboară în lanț, cine preia) citește de acolo. |
| Dispecerul | Aceeași regulă în sesiunea Claude care pornește graful: `/clear` între sarcini fără legătură, `/compact` înainte de o pauză lungă, cât cache-ul e încă cald. Nu în mijlocul unei rulări. |

Măsura din workshop-ul Claude Code (Lydia Hallie): aceeași trei sarcini, cu `/clear` între ele, au folosit cam jumătate din tokenii unei singure sesiuni care căra sarcina întâi până la a treia. Cache-ul ieftinește prefixul, nu îl face gratuit.

## Cum decurge o rulare

```mermaid
flowchart TB
    S(["superboris + sarcina"])
    S --> P1["① Starea finală<br/>rulare.succes, arătată ție"]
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
    CP --> MA["Meta-Agent: aplică observațiile"] --> AP{"Aprobi planul?"}
    AP --> NA & NB

    subgraph NA["nod A"]
        BA["builder<br/>fără tokeni: preia Claude"] --> VA["poarta R<br/>formal, mutanți"] --> KA["critic: alt model<br/>lista NU = în afara scopului"]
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
    R -.-> SK["reușită: skill candidat → validare<br/>→ promovare de tine → biblioteca/"]
    R -.-> NEG["eșec: ce trebuie să fie adevărat<br/>ca să nu se repete → memoria negativă"]
    NEG -.->|"rularea următoare, pasul ②"| MEM
```

**Prima verificare, înainte de pași.** Din 0.5.5 singura familie e Claude: se citește `epuizat_pana` pentru grupul de cotă `claude`. Când cota Claude e epuizată, rularea se oprește curat, fiindcă nu mai există altă familie care să preia. Detaliul e la [Agenți și rutare](#agenți-și-rutare).

1. **Starea finală (pasul ①).** Claude scrie în `rulare.succes` o propoziție măsurabilă (ce comandă iese cu 0, ce se vede, ce număr se atinge) și ți-o arată în primul mesaj. Nu așteaptă răspunsul ca să pornească analiza; o corectură a ta intră în `graf.yaml` înainte de plan. `succes` intră în amprenta aprobării, iar `graf.py valideaza` avertizează când lipsește.
2. **Analiza de decizie (pașii ②–④).** Un analist de decizie (cel mai puternic agent din lanțul `analiza`, cu un critic) primește rulările anterioare asemănătoare (rezultatul, nodurile eșuate cu cauza și condițiile ca să nu se repete, feedbackul ignorat, nota ta) și skill-urile validate potrivite. Scrie `ANALIZA.md` în cei patru pași: `## Starea finală` (cu problema reală), `## Ce trebuie să fie adevărat` (cerințele R cu criteriu și verificare, riscurile cu ce le prinde), `## Investiția`, `## Impact / efort` (tabel 2×2, `### DA`, `### NU`). La sarcinile mari, `analiza: lentile` pornește echipa de trei lentile în paralel (cerințe, tehnic, risc), iar sinteza lor scrie aceeași formă și pornește și cu două lentile din trei (`cvorum`), numind lentila lipsă la „## Limitări”. La sarcinile mici analiza se sare.
3. **Planul, din lista DA.** Claude transformă analiza în `_graf/graf.yaml` (sau compune skill-uri validate cu `graf.py din_competente`): fiecare nod pornește de la un element DA, nimic de pe lista NU nu intră, iar minutele din „Investiția” merg în `max_minute_agent`. Nodurile au fișierele lor (`iesiri`), dependențe și o `verificare` probată pe o lucrare corectă și pe una greșită dar plauzibilă. `graf.py valideaza` refuză coliziunile de fișiere între noduri paralele și verificările vide.
   Planul compară abordările plauzibile, identifică ipoteza care ar schimba alegerea și descrie interfețele prin exemple.
4. **Revizia planului și execuția.** Un critic judecă planul din ambele perspective (trasabilitate DA → nod → poartă, lista NU respectată, fiecare nod își merită locul); doi critici în paralel doar peste 6 noduri sau cu `revizie_plan: complet`. Meta-Agentul aplică observațiile corecte, apoi rularea se oprește pentru aprobarea ta (poți cere explicit „fără aprobare”). Nodurile independente rulează în taburi separate (implicit cel mult 6), fiecare pornind imediat ce dependențele lui sunt aprobate. Între sarcini, inclusiv o iterație nouă a aceluiași nod, runner-ul cere o conversație nouă cu `/clear`. Pe fiecare nod: builderul lucrează, verificarea rulează (plus proprietăți formale scrise de alt agent și testul cu mutanți la cod), criticii judecă în paralel. Un agent rămas fără tokeni e preluat de alt model Claude din `preluare`, care continuă munca, nu o reia; un tab de echipă liber de peste 10 minute (`tab_inactiv`) se închide. Lucrarea respinsă trece la următorul model, mai puternic; o obiecție repetată a aceluiași critic primește a doua opinie; o iterație respinsă din nou cu aceleași ieșiri e marcată „feedback ignorat”. La un eșec, Meta-Agentul adaptează graful din lista DA, nu adaugă lucru de pe lista NU. În modul implicit `la_probleme`, aprobarea eliberează dependențele fără încă o tură Meta.
5. **Încheierea.** Criticul de sistem spune întâi dacă starea finală e atinsă, apoi judecă tot rezultatul față de sarcină. Runner-ul scrie auditul și documentul de responsabilitate; rularea iese cu 0 doar cu auditul complet. `retro.md` arată nodurile, buclele pe fiecare nod, paralelismul realizat față de cel planificat, escaladările, predările, ocuparea agenților, eșecurile pe cauză, bugetul, evaluabilitatea cerințelor, calitatea criticilor și memoria scrisă de rulare. Claude scrie apoi `REZUMAT.md` (cel mult 120 de cuvinte: verdict în 1–2 propoziții, întâi față de starea finală, cauza principală cu procentul de încredere, 4 opțiuni, dovezile ca simple căi), îl verifică cu `graf.py rezumat` și în chat raportează doar rezumatul: viteza de citire a omului e strangularea, restul e dovadă. Urmează nota ta (`graf.py nota`), semnătura ta peste livrabile (`graf.py semneaza`) și, dacă rularea o merită, un skill nou.

## Competențe: memorie și bibliotecă de skill-uri

Experimentul opțional de rutare adaptivă are coadă de experiențe, compilare deterministă și promovare după evaluare separată. [Comenzi și protocol de testare](docs/COS_adaptive_learning.md).


**Execute → Verify → Remember → Learn → Optimize → Compile → Validate → Evolve.** Runner-ul execută planul și consemnează porțile, deciziile și rezultatul auditului. Memoria păstrează dovezile rulării. Modelul poate propune o metodă reutilizabilă după o reușită sau o corecție după un eșec. Dacă nodul eșuat provine dintr-o competență compusă, memoria negativă identifică acea competență pentru revizie. O corecție se pregătește ca versiune candidată, în afara bibliotecii active.

Validarea reexecută verificările într-un director temporar, pe exemplul candidatului, și cere o probă negativă pe un director gol. Un timeout la proba negativă lasă candidatul neverificat. Promovarea cere o decizie umană și publică o copie a candidatului verificat. Pentru o revizie, evaluatorul trebuie să verifice și cazul concret care a motivat schimbarea. Identitatea independentă a evaluatorului și adecvarea acelui caz se verifică prin revizie umană.


Codul e în [graf/scripts/competente.py](graf/scripts/competente.py); procedura pentru Claude, în [graf/SKILL.md](graf/SKILL.md), secțiunea „Competențe”; specificația formală a skill-ului (identitate, contract de fișiere, criterii de acceptare), în [docs/SPEC_skill.md](docs/SPEC_skill.md); mecanismul de învățare (memorie negativă + consolidare), în [docs/SPEC_invatare.md](docs/SPEC_invatare.md); limbajele, formatele și încărcarea progresivă (L0–L4), cu harta conceptelor pe cod, în [docs/planuri/COS_Limbaje_si_Reprezentare_Cognitiva.md](docs/planuri/COS_Limbaje_si_Reprezentare_Cognitiva.md) (plan; secțiunea „Ce există deja” e verificată).

| Pas | Comandă | Ce garantează |
|---|---|---|
| Memoria episodică | automat la analiză; `graf.py memorie "<sarcina>"` | rulările asemănătoare (din `~/Downloads/*/_graf/` sau `SUPERBORIS_RULARI`) ajung la analiști ca date, pe câte un rând, după garda de secrete și date personale (un episod care nu trece e omis); rulările stricate se sar; `rulare.memorie: false` o oprește |
| Extragerea | `graf.py competenta <graf.yaml> <nume>` | doar dintr-o rulare încheiată, cu toate nodurile aprobate, audit complet și criticul de sistem APROBAT (dacă a rulat); scrie `_graf/competente/<nume>/`: `SKILL.md` (cu `contract` de fișiere în frontmatter), `graf.yaml` (fără `agenti`/`doar`) și `exemplu/` (livrabilele) |
| Validarea | `graf.py valideaza_competenta <candidat> [--ruleaza-comenzi]` | verificările statice întâi; comenzile de verificare ale candidatului rulează doar dacă acestea trec și doar pentru un candidat semnat de `competenta` pe această mașină (HMAC, neschimbat de atunci) sau cu `--ruleaza-comenzi`, niciodată dintr-un agent al runner-ului; deterministă: frontmatter (`name` = folderul), `contract` de fișiere egal cu cel derivat din graf, `scheme` de conținut valid pe exemplu, nicio legare de model, verificare pe fiecare nod, `graf.py valideaza` pe șablon, fiecare verificare trece pe exemplu și măcar una pică pe un folder gol, fără secrete sau date personale |
| Promovarea | `graf.py promoveaza <candidat> "<cine>"` | doar un candidat valid, cu numele celui care aprobă, înregistrat în registru; refuzată dintr-un agent pornit de runner (`INVATARE_OPRIT=1`); că aprobă un om ține de procedură, nu de cod; versiunea crește, proveniența (rularea, ancora jurnalului, hash-ul folderului) intră în `biblioteca/biblioteca.json` |
| Compunerea | `graf.py din_competente <dir> <nume>...` | o rulare nouă din skill-uri validate, cu id-uri `<skill>__<nod>`; un skill modificat după promovare (hash diferit) sau fără hash în registru e refuzat (apără de editări accidentale: hash-ul stă în același repo); un `biblioteca.json` stricat oprește promovarea și compunerea în loc să fie suprascris; `valideaza` prinde două skill-uri care scriu același fișier; dependențele între skill-uri se derivă din contracte, iar interfețele incompatibile (`scheme`) sunt refuzate |
| Măsurarea | automat la finalul rulării compuse; `graf.py biblioteca` | fiecare skill folosit primește folosirea, reușita sau eșecul și minutele, o singură dată pe rulare și sub zăvor între procese: unitatea de evaluare e skill-ul; folosirile pe sarcini noi dau SRL 5, calculat, nu declarat |
| Învățare | automat la finalul rulării; `graf.py invata <graf.yaml>` | dintr-o rulare încheiată: memorie negativă structurată la eșec (ajunge la analiști, o dată pe rulare), propunere de skill la reușită nouă (automat doar propusă, candidatul îl scrie `invata` cerut de om), reutilizare când un skill acoperă deja sarcina; `memorie: false` oprește și scrierea; promovarea rămâne a omului |
| Indexul L1 și lizibilitatea | automat la fiecare scriere a registrului; `graf.py capabilitati` | `biblioteca/capabilitati.json`: numele, descrierea, contractul de fișiere și SRL-ul fiecărui skill, generat din `biblioteca.json` (nu se editează de mână; un test prinde desincronizarea); comanda îl regenerează și estimează tokenii (caractere/4) pentru index, manifest și tot folderul skill-ului, plus reducerea față de citirea tuturor skill-urilor |
| Metamemorie și lacune | automat în brief; `graf.py lacune ["<sarcina>"]` | ce știe sistemul despre sarcină (acoperit / fragil / neconsolidat / lacună, cu încredere) și nevoile recurente pe care nu le acoperă niciun skill; proxy lexical |

Biblioteca stă în repo, versionată în git (`biblioteca.json` apare la prima promovare; căile din casa ta se scriu cu `~`, legăturile simbolice nu intră în exemplu): e patrimoniul sistemului. Memoria episodică citește rulările din toate proiectele de sub `~/Downloads`: garda oprește secretele și datele personale, nu și numele de clienți sau detaliile comerciale, care pot ajunge în briefurile altui proiect. Pentru proiecte care nu trebuie să se vadă între ele, `memorie: false` sau o rădăcină proprie (`SUPERBORIS_RULARI`). Nu se editează de mână; un skill nou intră doar prin `promoveaza`, după validare. Extragerea scrie metoda determinist, din plan, analiză și retro.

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

## Instalare

> **Înainte de prima rulare:** implicit, agenții lucrează fără sandbox și fără confirmări, pe abonamentele tale. Citește [De știut înainte de folosire](#de-știut-înainte-de-folosire).

Cerințe: Claude Code, herdr, [uv](https://docs.astral.sh/uv/) (sau Python 3.10+ cu PyYAML) și, opțional, agenții externi pe care vrei să-i folosești, instalați și autentificați pe abonamentele tale (cei care lipsesc sunt săriți). Lean 4 (`lake`) e opțional: fără el, testele care reconstruiesc modelele sunt sărite.

```bash
git clone https://github.com/sergiudanstan/superboris.git ~/code/superboris
~/code/superboris/install.sh
```

`install.sh` leagă `graf`, `superboris` și `invatare` în `~/.claude/skills`, adaugă în `~/.claude/settings.json` hook-ul cuvântului magic și cele trei hook-uri ale învățării (după o copie `settings.json.bak-superboris-<dată>`) și, dacă herdr e instalat, scrie skill-ul lui oficial cu `herdr --skill`. Se poate rula de oricâte ori: nu șterge nimic, nu suprascrie o legătură existentă și aduce la zi doar comanda hook-urilor scrise de el. La final tipărește regulile de adăugat în `permissions.allow` (`Bash(herdr *)` și comanda runner-ului).

Hook-urile învățării sunt globale; hook-ul `Stop` poate cere, la sfârșitul unei ture, un scurt „retro de învățare” (se oprește cu `INVATARE_OPRIT=1` sau cu fișierul `~/.claude/invatare/oprit`). Modul care colorează cuvântul `superboris` e pluginul din `superboris/` și se adaugă din Claude Code cu `/plugin`; fără el metoda merge la fel. Cu `uv` în PATH, hook-ul și runner-ul pornesc cu `uv run --script`: Python-ul și pachetele vin din antetul PEP 723.

Prima rulare pe o mașină nouă merită făcută într-un repo de probă, cu un graf mic în care o verificare pică intenționat, `meta: niciodata` și `max_iter: 2`: nodul trebuie să eșueze, nodurile care depind de el să fie `blocat`, iar rularea să iasă cu 2.

## Folosire

Într-o sesiune Claude Code deschisă într-un workspace herdr:

| Scrii | Se întâmplă |
|---|---|
| `superboris <sarcina>` sau `/superboris <sarcina>` | analiză (dacă sarcina o merită), plan, revizie, o oprire pentru aprobare, execuție |
| `superboris auto <sarcina>` (sau `… fără aprobare`, `--auto`) | la fel, fără nicio oprire |
| `… cu analiză` / `… fără analiză` | forțează sau sare analiza |
| `/graf <sarcina>` | metoda, fără cuvântul magic |
| `/graf resume ~/Downloads/<nume>/_graf/graf.yaml` | reia o rulare oprită (aprobare, întrerupere, reset de cotă) |

Runner-ul pornește doar într-un panou herdr (`HERDR_ENV=1`); altfel refuză, cu mesaj. Cuvântul activează metoda doar scris ca atare: între ghilimele, backtick-uri sau paranteze, într-o cale ori cu sufix e doar o mențiune.

### În timpul rulării

- **Taburi.** Fiecare agent lucrează în tabul lui, etichetat `<agent> · <nod>`; taburile de echipă primesc sarcini pe rând, tabul unui agent fără cotă, tăcut, blocat sau peste timp se închide, iar un tab de echipă care stă degeaba peste `tab_inactiv` secunde (implicit 600) se închide și el.
- **Notificări.** herdr anunță, cu sunet, oprirea pentru aprobare și sfârșitul rulării.
- **Unde e.** `graf.py status <graf.yaml>` arată starea fiecărui nod; fiecare eveniment ajunge în `_graf/log/evenimente.jsonl`.
- **Aprobarea.** La exit 3, planul e în `_graf/graf_propus.md` și în `plan_efectiv.yaml`. Aprobi cu `resume`; ca să schimbi ceva, editezi `_graf/graf.yaml` (editarea ta câștigă peste rescrierile Meta-Agentului) și apoi dai `resume`.
- **Când un nod eșuează.** După `max_iter` încercări, nodul ajunge la Meta-Agent, care îl poate reprograma; altfel devine `esuat` (cu `cauza` în stare și în retro), nodurile din aval devin `blocat`, rularea iese cu 2.
- **Oprire și reluare.** Runner-ul pornit de Claude nu răspunde la Ctrl+C; se oprește cu `kill -TERM`. La `resume`, nodurile aprobate rămân aprobate. O coadă a jurnalului tăiată între porniri rămâne dovedită (`jurnal_rupt`) și face auditul incomplet.

## Planul: noduri și opțiuni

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

Cele două noduri merg în serie, pentru că `doc` citește `calc.py`. O muchie `depinde_de` fără fișier consumat se admite doar prin resursă comună sau când al doilea nod scrie același fișier, în serie, după primul (fișierul apare în `iesiri` ale ambelor noduri); `graf.py valideaza` refuză restul. Un exemplu mai mare, cu noduri paralele: [graf/templates/graf_exemplu.yaml](graf/templates/graf_exemplu.yaml).

### Câmpurile unui nod

| Câmp | Rol | Implicit |
|---|---|---|
| `id` | numele nodului (litere, cifre, `_`, `-`) | obligatoriu |
| `brief` | sarcina, în cuvinte | obligatoriu |
| `tip` | `mecanic`, `cod`, `continut`, `planner`, `judecata`; alege lanțul de agenți | `mecanic` |
| `iesiri` | fișierele (globuri, foldere cu `/`) pe care le scrie nodul; un fișier numit întreg trebuie să existe la aprobare | — |
| `depinde_de` / `intrari` | nodurile care trebuie aprobate înainte / fișierele lor pe care le citește | — |
| `verificare` | comanda care decide „gata” (exit 0) | — |
| `fara_verificare` | motivul concret pentru care nodul nu poate avea o comandă (cerut de `verificare_obligatorie`) | — |
| `critic` | câți critici judecă nodul, fiecare cu altă perspectivă | 1 la `cod`, `continut`, `judecata` și la nodurile fără `verificare`; 2 la `planner` |
| `max_iter` / `escaladare` | încercări cu escaladare înainte de eșec / `false`: rămâne pe același agent | 4 / `true` |
| `agenti` / `doar` | agenții preferați; cu `doar: true`, numai ei | lanțul tipului |
| `protejat` | fișiere pe care builderul nu are voie să le schimbe | — |
| `resurse` | resurse comune (GPU, licență, port) care serializează nodurile | — |
| `cvorum` | numărul minim de dependențe aprobate cu care nodul pornește | toate |
| `formal` / `mutanti` | proprietăți formale scrise de alt agent / testul cu mutanți (`{prag, max, fisiere}`) | la `cod` cu Python sau JS / `{prag: 0.8, max: 40}` la `teste_*` și `cod` cu teste |
| `cerinte` | cerințele acoperite (`R1`, `R2`…), pentru acoperire și responsabilitate | id-urile `R…` din brief |
| `competente` | skill-urile pe care le exercită nodul (listă de nume; `din_competente` le pune singur). Tura le notează, `graf.py metrici` dă profilul agent × competență (`agent|@nume`), iar `rutare_adaptiva` îl folosește când are cel puțin 3 încercări |

### Opțiunile rulării (`rulare:`)

| Opțiune | Rol | Implicit |
|---|---|---|
| `nume`, `dir`, `sarcina`, `context` | numele, folderul, sarcina și contextul știut | — |
| `succes` | pasul 1: starea finală, o propoziție măsurabilă acceptată de tine; ajunge la criticii planului, la Meta-Agent și la criticul de sistem, intră în amprenta aprobării; `valideaza` avertizează când lipsește | — |
| `analiza` | `decizie`: un analist scrie foaia de decizie în cei patru pași; `lentile`: echipa de trei lentile și sinteza | `decizie` |
| `echipa`, `max_taburi`, `workspace` | agenții deschiși la pornire, câte noduri deodată, workspace-ul herdr | `[claude-sonnet, claude]`, 6, al sesiunii |
| `aprobare`, `revizie_plan` | oprire pentru aprobarea planului (revizie sau fragment de planner) / planul trece prin critici și Meta: `true` = un critic (doi peste 6 noduri), `complet` = doi | `true` (cheia lipsă oprește), `false` |
| `meta`, `max_meta`, `rezerva_meta` | când intervine Meta-Agentul (`mereu`, `la_probleme`, `niciodata`) și bugetul lui | `la_probleme`, 12, 3 |
| `aprobare_meta` | schimbările Meta peste planul aprobat așteaptă „da”-ul tău | vezi `graf/SKILL.md` |
| `critic_final`, `auditor` | criticul de sistem la sfârșit / agentul care citește `audit.md` | `true` |
| `timeout_nod`, `timp_critic` | secunde până la predare / până la înlocuirea unui critic lent | 3600, 300 |
| `tab_inactiv` | secunde după care un tab de echipă liber se închide (0 = niciodată); agentul primește un tab nou dacă mai ajunge la rând | 600 |
| `rutare_adaptiva` | lanțul builderilor ordonat după performanța demonstrată (rata acceptată din jurnale, ponderată în timp, cu lanțul ca a priori și un bonus de explorare); sub 3 încercări decide lanțul; decizia apare în jurnal (`rutare_adaptiva`). Opt-in până când banca arată câștig; măsurătoarea: `graf.py metrici` | false |
| `max_apeluri`, `max_minute_agent` | bugetul de apeluri și de minute de agent; `buget_80` și `buget_epuizat` în jurnal, „Buget și eficiență” în retro | fără buget |
| `livrabil_unic` | un singur livrabil: fără revizia planului, Meta doar la probleme, fără critic de sistem, buget implicit de 60 de minute de agent; `valideaza` îl propune la ≤ 2 noduri | `false` |
| `verificare_obligatorie` | fiecare nod are `verificare` sau `fara_verificare` cu motiv | `false` |
| `iesiri_stricte` | scrierea în afara `iesiri` respinge nodul, nu doar notează; în folderul comun, doar când atribuirea e sigură | `true` |
| `verificare_pe_gol` | verificarea rulează o dată înaintea builderului, ca să prindă porțile vide | `false` |
| `sandbox` | `true` / `strict`: agenții cu intrare în `agenti.yaml` pornesc izolați; `false` lasă auto-aprobarea | `true` |
| `izolare` | `auto`: nodurile paralele în copii separate (experimental) | `niciuna` |
| `formal`, `mutanti` | `false` oprește valoarea implicită pe toate nodurile | `true` |
| `permite_api`, `permite_date_personale` | agenți pe chei API / date personale în sarcină și briefuri (secretele refuză oricum) | `false` |
| `memorie` | `proiect` (și `true`): doar folderul rulării; `global`: și `~/Downloads`; `false`: oprită | `proiect` |
| `competente` | skill-urile din care e compusă rularea (scris de `din_competente`) | — |
| `max_reguli_meta` | câte reguli scrie Meta-Agentul fără decizia ta | 0 |

## Agenți și rutare

Lanțurile stau în [graf/agenti.yaml](graf/agenti.yaml), câte unul pe tip de sarcină, de la slab la puternic. Din 0.5.5 (decizia utilizatorului din 01.12.2026) în `agenti.yaml` sunt doar agenți Claude: `claude-haiku`, `claude-sonnet`, `claude` (Opus) și `claude-opus-xhigh`, toți cu `cota: claude`, plus doi agenți shell folosiți doar în teste. Lanțurile sunt exclusiv Claude. Runner-ul pornește doar agenți de tip `claude` (și agenții shell de test): un agent de alt tip, chiar adăugat în `agenti.yaml`, nu e ales și nu e lansat (`KINDS_PERMISE` în `graf.py`).

**Prima verificare.** Înainte de analiză și de orice tab se citesc familiile și cota lor, care acum sunt una singură: Claude. Cota e `epuizat_pana` din `graf/stare_agenti.json`; cheia `cota: claude` marchează tot abonamentul, deci o limită de cont îi marchează epuizați pe toți agenții Claude.

| Tip | Lanțul (primele trepte) |
|---|---|
| `mecanic` | Haiku → Sonnet → Opus |
| `cod` | Sonnet → Opus |
| `continut` | Sonnet → Opus |
| `critic`, `rapid` | Sonnet → Opus |
| `planner`, `judecata` | Opus → Sonnet |
| `analiza` | Sonnet → Opus → Opus (xhigh) |
| `meta` | Opus (xhigh) → Opus |

- **Escaladare.** O lucrare respinsă trece la următorul agent din lanț, cu feedbackul și, de la a treia încercare, cu istoricul respingerilor.
- **Predare.** Un agent fără tokeni, tăcut, blocat sau care nu pornește își predă sarcina imediat. Preia alt model Claude (`preluare`). La fel când agentul de la rând e deja fără tokeni. Singura familie verificată e Claude. Agenții de pe același abonament sunt ocoliți împreună până la ora de reset citită din mesaj.
- **Criticul e alt model.** Cu `politica.critic_alt_model: true` (implicit), după Sonnet critică Opus, iar auditul trece criticul din aceeași familie la avertismente; cu `false`, criticul vine din altă familie. Obiecția repetată a aceluiași critic primește a doua opinie de la alt critic.
- **Strategie învățată.** Un agent respins în peste jumătate din ultimele încercări pe un tip coboară în lanț; un critic cu peste jumătate din ultimele 10 verdicte fără temei (respingeri fără dovadă, euristică pe text; aprobări infirmate de alt critic; cel puțin 5 măsurate) coboară în lanțul criticilor și iese din penalizare prin verdicte cu temei; un critic mult mai lent decât colegii trece la urmă. Meta-Agentul poate reordona lanțurile (`rutare`), iar scoaterea unui agent din lanț cere aprobare.
- **Modele noi.** La pornire, runner-ul descoperă modelele disponibile și le pune singur în lanțuri după nume (`graf.py modele`).

## Verificare și audit

| Garanție | Cum |
|---|---|
| „Gata” e o comandă, nu o părere | `verificare` iese cu 0, rulată de runner, cu timeout; `valideaza` semnalează verificările vide (linter de non-vacuitate) |
| Testele de acceptare nu se ating | fișierele `protejat` sunt fotografiate și restaurate dacă se schimbă |
| Fără secrete în ieșiri, fără date personale spre modele | scanarea de secrete respinge iterația; sarcina, contextul și briefurile sunt scanate pentru CNP, IBAN, email, telefon |
| Paralelism fără coliziuni | `valideaza` refuză două noduri concurente pe același fișier; `iesiri_stricte` respinge scrierile în afara lor |
| Starea e decisă de cod | tabelul `TRANZITII`; `tranzitie_nepermisa` în jurnal |
| Bucla se oprește la aceeași eroare | două verificări picate la rând cu aceeași ieșire opresc nodul (`eroare_repetata`); feedbackul ignorat e marcat și numărat |
| Codul respectă proprietăți scrise de altcineva | `formal`: alt agent scrie invarianți ca `test_prop_*.py`, înghețați cu hash; `mutanti`: testele trebuie să omoare pragul de mutanți |
| Aprobarea acoperă ce a verificat poarta | ultima poartă trecută e a iterației aprobate și are aceleași hash-uri ale ieșirilor; un fișier numit în `iesiri` și lipsă la aprobare face auditul incomplet |
| Fiecare decizie are un motiv scris | `_graf/audit.json` / `audit.md`: rutarea, verificările cu hash-uri, verdictele, diff-urile Meta, aprobările tale; `run` iese cu 0 doar cu auditul complet |
| Se știe cine răspunde de livrabil | `_graf/responsabilitate.md`: hash, agent, model, plată, cerințe, licențe, semnale GDPR, declarația de conținut AI, contribuțiile din afara buclei; semnătura ta cu HMAC |
| Jurnalul nu a fost atins | lanț de hash-uri în `log/evenimente.jsonl`; `graf.py lant` prinde un rând modificat, șters, inserat sau o coadă tăiată, inclusiv una tăiată între porniri (`jurnal_rupt` în `stare.json`) |

Limita jurnalului: cine rescrie tot și recalculează și ancora din `stare.json` trece; garanția deplină cere ca ultimul hash să plece de pe mașină. Limita semnăturii: un agent fără sandbox, cu drepturile tale, poate citi cheia (`~/.claude/superboris/semnatura.key`); garanția deplină cere semnarea în afara mașinii.

### Starea unui nod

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

Din orice stare se poate reveni în `asteapta` (reluare, reprogramare Meta, dependență refăcută). Cu `cvorum`, „dependențe aprobate” înseamnă cel puțin k aprobate, iar restul încheiate.

### Retro

`_graf/retro.md` are tabelul nodurilor, linia de **Paralelism** (lățimea planificată pe nivel, concurența medie și maximă, „realizat X din Y planificate în paralel”) și secțiunile: **Bucle pe nod** (turele builderului, verificările picate, respingerile criticilor, escaladările, erorile repetate, feedbackul ignorat: adâncimea vine din buclă, nu dintr-un arbore de subagenți), **Ocupare** (minutele fiecărui agent, lanțul critic și verdictul: dependențe, timp pierdut în noduri sau în afara lor), **Eșecuri pe cauză**, **Feedback ignorat**, **Buget și eficiență** (apeluri, minute de agent, noduri aprobate pe agent-oră, risipa pe iterații respinse), **Evaluabilitate** (cerințe acoperite de verificări deterministe față de doar critici), **Calitatea criticilor**, **Diferențe față de planul aprobat**, **Memorie** (fiecare fișier de memorie scris de la începutul rulării, formatul lui și unde stă față de git: în git, modificat necomis, ignorat intenționat, nou sau în afara repo-ului), plus costul Meta-Agentului, predările, escaladările și nota ta.

## Măsurare și învățare

**Durata predărilor în 0.4.0.** Dispecerul este trezit la terminarea unui nod. Runner-ul caută semnul de finalizare imediat și apoi la fiecare secundă, iar interogările terminalelor rezervate unor agenți diferiți pot rula simultan.

Pe un lanț de trei noduri cu builderi simulați (două secunde de lucru fiecare), durata execuției a scăzut de la **36,10 s** pe `7eb99c8` la **18,10 s** pe `6d281d3`. Ambele rulări au aprobat toate nodurile, au trimis de două ori `/clear` și au folosit `meta: la_probleme`. Predările, așteptarea semnului de finalizare și resetările au folosit timp real. Restul întârzierilor terminalului au fost simulate. Timpul de planificare, latența modelelor reale și calitatea livrabilului necesită o măsurare separată.

- **Banca de evaluare.** `graf.py bench run [--repeta N]` rulează sarcinile de referință cu agenți reali și o poartă de acceptare ascunsă: trei mici (`calc_py`, `patrulater_html`, `nota_md`) și trei pe module (`tva_py`, `plan_py` și `delta_py`, cu porți probate pe soluții de referință și pe variante greșite). `delta_py` e o celulă pick-and-place cu robot delta (cinematică, profil S, timp de ciclu, CLI cu hartă SVG), cu specificație incompletă și două capcane neanunțate (o cerință pe fiecare pick imposibilă la marginea spațiului de lucru și o „viteză maximă” ambiguă): genul de sarcină pe care README-ul o numește mai jos ca fiind cea care ar separa graful de un agent singur. `bench compara` semnalează o regresie față de versiunea anterioară (exit 1), cu prag de zgomot la repetări; `bench ablatie --componenta critic|formal|mutanti|escaladare|meta` arată ce aduce fiecare strat.
- **Orchestrare adaptivă (0.5.6, [plan](docs/planuri/ORCHESTRARE_ADAPTIVA.md)).** `graf.py metrici` dă, din jurnalele rulărilor, profilul agent × rol și agent × competență: rata rezultatelor acceptate, timpul median, minutele pe rezultat acceptat, predările, erorile repetate și opririle pentru aprobare. Cu `rulare.rutare_adaptiva: true`, lanțul builderilor se ordonează după profil (rolurile de judecată rămân pe lanț). Meta-Agentul poate adăuga fără aprobare noduri fără risc. `bench experiment --a lant --b adaptiv` și `bench compara --experiment` compară strategiile (pe cea mai nouă versiune în care au rulat amândouă) și recomandă promovarea doar la câștig fără regresie.
- **Linia de bază.** Pe 28.11.2026, un singur agent (codex, scos din configurație din 0.5.5), cu aceleași briefuri, a trecut toate cele cinci sarcini; graful nu e încă măsurat pe ele. Sarcinile care ar separa graful de un agent singur sunt cele cu specificație incompletă sau multe module care trebuie să se potrivească.
- **Reguli propuse, nu impuse.** Greșelile repetate devin reguli propuse de Meta-Agent; intră în `graf/templates/reguli_<rol>.md` doar după decizia ta (`graf.py reguli_propuse`). `graf.py reguli` și `/curata-reguli` le țin scurte.
- **Nota ta.** `graf.py nota <graf.yaml> <1-5> "<o frază>"`, în `graf/note_rulari.jsonl`; memoria episodică o arată rulărilor asemănătoare.
- **Învățarea sesiunilor (`invatare/`).** Hook-urile semnalează corecturile utilizatorului și greșelile proprii; lecția se scrie în locul potrivit, iar o lecție încălcată din nou urcă pe scara text → pas de procedură → hook sau test, cu acordul tău. Primul mecanism de nivel 3 e `invatare/hook_repetare.py` (L60, din 0.5.9): un hook `PreToolUse` pe Bash, Agent și Task oprește a doua rulare a suitei complete (pytest fără `-k`, `-m`, `--lf` sau căi) sau a doua revizie cu aceeași descriere pe exact același cod (HEAD, diff necomis, fișiere noi cu conținut), în aceeași sesiune; repetarea intenționată trece cu `SUPERBORIS_REPETA=1`. Procedura: [invatare/SKILL.md](invatare/SKILL.md).

## Ce rămâne pe disc

```
~/Downloads/<nume>/              rezultatul
└── _graf/
    ├── graf.yaml, plan_efectiv.yaml, graf_propus.md   planul, cel efectiv, cel supus aprobării
    ├── analiza/                 ANALIZA.md (foaia de decizie), decizii.md, rapoartele lentilelor
    ├── briefs/, raspunsuri/     briefurile trimise agenților, verdictele criticilor
    ├── gata/, intrebari/, meta/ semnalele agenților, întrebările dintre ei, deciziile Meta
    ├── log/evenimente.jsonl     jurnalul, lanț de hash-uri (log/dialog.md: întrebările dintre agenți)
    ├── formal/<nod>/            proprietățile formale și copia lor înghețată
    ├── audit.json, audit.md     auditul deciziilor
    ├── responsabilitate.md      cine a produs fiecare livrabil (și .json); contributii.json, semnaturi.json
    ├── competente/<nume>/       skill candidat extras din rulare (SKILL.md, graf.yaml, exemplu/)
    ├── stare.json               starea nodurilor, cauza eșecurilor, ancora jurnalului
    └── retro.md, nota.json      retro-ul și nota ta
~/Downloads/<nume>/REZUMAT.md     rezumatul comprimat, singurul text raportat în chat
```

## Comenzi

Toate se rulează cu `uv run --script graf/scripts/graf.py <comanda>`. `run` și `resume` ies cu 0 când toate nodurile sunt aprobate și auditul e complet, cu 2 când rămân noduri neaprobate și cu 3 când rularea așteaptă aprobarea.

| Comandă | Ce face |
|---|---|
| `run` / `resume <graf.yaml>` | rulează un graf / îl reia |
| `auto "<sarcina>" [dir]` | un planner construiește graful, apoi rulează (`--fara-aprobare`, `--sandbox[=strict]`, `--permite-date-personale`) |
| `analiza <graf.yaml>` | doar echipa de analiști |
| `respinge_meta <graf.yaml> ["motiv"]` | respinge schimbarea Meta care așteaptă aprobarea |
| `status` / `arata <graf.yaml>` | starea curentă / diagrama și tabelul nodurilor |
| `valideaza <graf.yaml>` | poarta de plan: câmpuri, dependențe, paralelism, acoperirea cerințelor, verificări vide |
| `verifica <graf.yaml> <nod>` | rulează verificarea unui nod exact ca runner-ul |
| `verifica_analiza <fișier> [--lentila …]` | forma unui raport de analiză |
| `formal` / `mutanti <graf.yaml> <nod>` | verificarea formală / testul cu mutanți al unui nod |
| `audit` / `lant <graf.yaml>` | auditul deciziilor / lanțul de hash-uri al jurnalului |
| `semneaza <graf.yaml> "<nume>"` / `responsabilitate <graf.yaml>` | semnătura ta / documentul de responsabilitate (exit 0 doar cu audit complet și semnătură) |
| `nota <graf.yaml> <1-5> ["<fraza>"]` | nota ta pentru rulare |
| `rezumat <graf.yaml>` | forma lui `REZUMAT.md` (≤120 cuvinte, verdict, cauză cu % încredere, 4 opțiuni, dovezi care există); abaterile intră în avertismentele auditului; exit 0 / 1 |
| `memorie "<sarcina>"` | rulările anterioare asemănătoare și skill-urile potrivite |
| `competenta <graf.yaml> <nume>` / `valideaza_competenta <candidat> [--ruleaza-comenzi]` | extrage un skill candidat / îl validează |
| `promoveaza <candidat> "<cine>"` / `din_competente <dir> <nume>...` / `biblioteca` / `capabilitati` | promovează în bibliotecă / compune o rulare nouă / skill-urile și statisticile lor / indexul L1 regenerat și tokenii pe niveluri |
| `reguli_propuse <graf.yaml> [--accepta N] [--respinge M]` / `reguli` | regulile propuse de Meta / starea regulilor |
| `modele` | modelele descoperite și locul lor în lanțuri |
| `bench run` / `bench ablatie` / `bench compara` | banca de evaluare (`run` și `ablatie` consumă cotă) |

## Windows

Aceiași pași, în Git Bash. Ce e altfel: `uv` sau `python3` în PATH; `install.sh` face joncțiuni în loc de legături simbolice; verificările rulează în Git Bash, niciodată în WSL, oprite la timeout printr-un Job Object; agenții lucrează în panouri PowerShell, iar brieful le dă `graf.py verifica <graf.yaml> <nod>`; briefurile au BOM; comenzile din `agenti.yaml` folosesc `$HOME`.

## Politică

Abonamente, fără plăți noi. Agenții care plătesc pe token și cei care ar folosi o cheie API din mediu sunt excluși. **Atenție:** dacă `ANTHROPIC_API_KEY` e setată în shell, toți agenții Claude sunt excluși, iar cu ei nu mai rămâne niciun agent de rulat. `permite_api: true` ridică excluderea, cu plată pe token. Din 0.5.5 nu mai există nicio excepție `permis_explicit` (opencode a fost scos din `graf/agenti.yaml`).

Reguli NIS2 și GDPR în toate briefurile (`graf/templates/reguli_securitate.md`). Sarcina, contextul și briefurile (inclusiv cele aduse de planner, de Meta-Agent sau dintr-un skill) sunt scanate înainte să plece spre agenți: secretele refuză mereu, datele personale (CNP valid, IBAN valid mod-97, email, telefon românesc) refuză pornirea, cu tipul și o valoare mascată în mesaj; `permite_date_personale: true` le permite pentru un caz legitim. Un skill candidat cu secrete sau date personale nu trece validarea.

## De știut înainte de folosire

- **Implicit, aprobarea oprește** (revizia planului sau un fragment de planner; `superboris auto` și `--auto` nu mai sar peste ea: opt-out-ul e „fără aprobare” sau `--fara-aprobare`). **Sandbox-ul e pornit.** Singura intrare de sandbox din `agenti.yaml` e Claude, care pierde `--dangerously-skip-permissions` și pornește cu `--permission-mode auto`: clasificatorul Claude Code aprobă sau refuză fiecare acțiune fără să oprească tura; e mod de permisiuni, nu jail de kernel. (`acceptEdits`, folosit întâi, oprea la fiecare comandă bash: criticul a stat 2 min 47 s la dialog și nodul a fost predat.) Alt tip de agent nu pornește deloc (`KINDS_PERMISE`); agenții shell de test pornesc cu `sandbox_neacoperit`. `sandbox: strict` îi lasă pe dinafară; Claude poate porni, iar retro-ul spune că nu e jail. Tot cu `strict`, comenzile de verificare scrise de agenți (planner, Meta, mutanți) și proprietățile formale nu rulează: refuzul e în jurnal (`refuz_strict`) și în retro; comenzile scrise de om rulează cu drepturile runner-ului. Aliasurile Claude împart cota contului (`cota: claude`): o limită de cont îi marchează pe toți, una pe model doar pe cel care a primit-o. `izolare` rămâne `niciuna`: în folderul comun, o scriere în afara `iesiri` e respinsă doar când se știe cine a scris-o.
- **Nodurile paralele scriu în același director.** De aceea fiecare fișier are un singur proprietar și testele stau în `protejat`; `izolare: auto` e experimentală.
- **Verificarea deterministă e opțională pe nod**, dacă nu ceri `verificare_obligatorie: true`.
- **`/clear` între sarcini, nu în mijlocul lor.** O sesiune lungă re-trimite sarcina veche la fiecare tură. Cache-ul face prefixul ieftin, nu gratuit, și expiră (cam o oră pe abonament, cam cinci minute pe API). După pauză, transcriptul vechi se citește la preț întreg. `/clear` rupe cache-ul o dată, pe un brief mic. În sarcină nu se schimbă modelul și nici efortul: alegerea stă în lanț, înainte de tab. Toți agenții Claude din `agenti.yaml` au `/clear`; agenții shell de test, fără `reset`, au tabul închis între sarcini.
- **Cota Claude se consumă repede.** Cu lanțurile „Claude întâi”, fiecare critic și fiecare intervenție Meta vin din abonamentul tău; `meta: la_probleme`, `livrabil_unic: true` la un singur livrabil și bugetele (`max_apeluri`, `max_minute_agent`) le țin în frâu. Un singur coordonator scrie în jurnal și în ieșiri: altfel rularea se oprește (`scriitor_strain`); o ieșire schimbată după poartă se reverifică înainte de aprobare. La fel, dacă un agent scrie în `_graf/stare.json` sau în `graf.yaml`, runner-ul le reface, nu mai pornește noduri noi și iese cu 2 (`stare_runner_modificata`); planul se schimbă după ce rularea s-a oprit.
- **Testele automate rulează cu agenți simulați.** Integrarea reală se vede doar într-o rulare pe viu; rezultatul se citește de un om înainte de folosire, iar un skill se promovează doar după ce l-a văzut un om.

## Dezvoltare

**Teste** (offline, pe un herdr fals cu agenți scriptați; ~1790 de teste, ~1 minut; cu `SUPERBORIS_LEAN=1` și `lake` instalat, se reconstruiesc și se compară și vectorii Lean):

```bash
cd ~/code/superboris
uv run --no-project --with pytest --with pyyaml python -B -m pytest
```

Orice schimbare în `graf.py` sau în hook vine cu testul ei, care pică înainte de schimbare; după orice schimbare, README-ul se reface după starea reală a codului.

**Livrare și release.** Schimbările se fac într-un worktree, pe ramură, cu PR: `~/.claude/skills/graf` și celelalte sunt legături spre copia `main`, deci ce ajunge în `main` e instalat pe loc. În Claude Code, deschis în acest repo, `/livrare`: o revizie independentă a diff-ului (un agent care primește doar diff-ul), raportul ei pe PR, apoi `uv run --script livrare.py --proba` (lucru urcat, repo privat, fără fișiere peste 100 MB, fără secrete în diff, teste, versiune crescută, revizie a exact ultimului commit) și `uv run --script livrare.py --zip <folder>` (merge, copia instalată la zi, eticheta `v<versiune>`, arhiva). Rândurile adăugate de `bench run` în `graf/bench/istoric.jsonl` al copiei instalate nu blochează livrarea dacă ramura le conține deja. [CLAUDE.md](CLAUDE.md) ține comenzile și capcanele repo-ului.

**CI și versiuni.** `.github/workflows/ci.yml` rulează testele, verifică că `plugin.json` și `CHANGELOG.md` au aceeași versiune și face un audit de securitate; `release.yml` publică release-ul la o etichetă `v*`. Versionarea e SemVer. Actions pe repo-uri private nu pornesc cât timp facturarea contului e blocată, de aceea `CI` și `Release` sunt dezactivate (26.11.2026): verificările se rulează local, iar release-ul se publică cu `gh release create`; după deblocare: `gh workflow enable CI && gh workflow enable Release`.

**Structură:**

```
graf/SKILL.md               procedura completă, pentru Claude
graf/scripts/graf.py        runner-ul
graf/scripts/competente.py  memoria episodică și biblioteca de skill-uri
graf/scripts/audit.py       auditul deciziilor și responsabilitatea
graf/scripts/verificare.py  verificarea formală și mutanții
graf/scripts/bench.py       banca de evaluare (repetări, ablații)
graf/agenti.yaml            agenții, lanțurile pe tip, preluarea, politica criticilor
graf/templates/             briefurile, șabloanele analiștilor, regulile învățate (reguli_*.md)
graf/bench/                 sarcinile de referință și porțile lor
graf/lean/                  modelele Lean ale gărzilor și vectorii testelor diferențiale
graf/tests/                 rulări întregi pe herdr fals
biblioteca/                 skill-urile validate, biblioteca.json și indexul generat capabilitati.json
superboris/                 SKILL.md, hook-ul, modul de culori
invatare/                   invatare.py (registru, potrivire, CLI), SKILL.md, hook-urile
tests/                      hook-ul, paritatea cu modul, install.sh, livrare.py, versiunea, Lean
docs/                       ANALIZA.md, REFERINTE.md, PLAN_articole_2026-11-28.md, REPOSITORY_REVIEW.md, arhiva/
lean/                       demonstrațiile Lean ale tranzițiilor, cvorum-ului și lanțului jurnalului
```

`graf/stare_agenti.json`, `graf/modele_descoperite.json` și `graf/echipe.json` sunt stare de rulare și nu intră în git. Vezi și [CONTRIBUTING.md](CONTRIBUTING.md) și [SECURITY.md](SECURITY.md).
