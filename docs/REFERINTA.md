# superboris — referință

Partea de referință a [README-ului](../README.md): ce se caută când folosești sau dezvolți sistemul, nu ce se citește prima dată. Principiile și felul în care decurge o rulare sunt în README.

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

## Competențe: memorie și bibliotecă de skill-uri

Experimentul opțional de rutare adaptivă are coadă de experiențe, compilare deterministă și promovare după evaluare separată. [Comenzi și protocol de testare](../docs/COS_adaptive_learning.md).


**Execute → Verify → Remember → Learn → Optimize → Compile → Validate → Evolve.** Runner-ul execută planul și consemnează porțile, deciziile și rezultatul auditului. Memoria păstrează dovezile rulării. Modelul poate propune o metodă reutilizabilă după o reușită sau o corecție după un eșec. Dacă nodul eșuat provine dintr-o competență compusă, memoria negativă identifică acea competență pentru revizie. O corecție se pregătește ca versiune candidată, în afara bibliotecii active.

Validarea reexecută verificările într-un director temporar, pe exemplul candidatului, și cere o probă negativă pe un director gol. Un timeout la proba negativă lasă candidatul neverificat. Promovarea cere o decizie umană și publică o copie a candidatului verificat. Pentru o revizie, evaluatorul trebuie să verifice și cazul concret care a motivat schimbarea. Identitatea independentă a evaluatorului și adecvarea acelui caz se verifică prin revizie umană.


Codul e în [graf/scripts/competente.py](../graf/scripts/competente.py); procedura pentru Claude, în [graf/SKILL.md](../graf/SKILL.md), secțiunea „Competențe”; specificația formală a skill-ului (identitate, contract de fișiere, criterii de acceptare), în [docs/SPEC_skill.md](../docs/SPEC_skill.md); mecanismul de învățare (memorie negativă + consolidare), în [docs/SPEC_invatare.md](../docs/SPEC_invatare.md); limbajele, formatele și încărcarea progresivă (L0–L4), cu harta conceptelor pe cod, în [docs/planuri/COS_Limbaje_si_Reprezentare_Cognitiva.md](../docs/planuri/COS_Limbaje_si_Reprezentare_Cognitiva.md) (plan; secțiunea „Ce există deja” e verificată).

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

Cele două noduri merg în serie, pentru că `doc` citește `calc.py`. O muchie `depinde_de` fără fișier consumat se admite doar prin resursă comună sau când al doilea nod scrie același fișier, în serie, după primul (fișierul apare în `iesiri` ale ambelor noduri); `graf.py valideaza` refuză restul. Un exemplu mai mare, cu noduri paralele: [graf/templates/graf_exemplu.yaml](../graf/templates/graf_exemplu.yaml).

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
| `formal` / `mutanti` | proprietăți formale scrise de alt agent / testul cu mutanți (`{prag, max, fisiere}`) | la `cod` cu Python sau JS / `{prag: 0.8, max: 40}` la `teste_*` și `cod` cu teste, fără nodurile care randează (`.mp4`, `.pdf`, `.png`…) |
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
| `livrabil_unic` | un singur livrabil: fără revizia planului, Meta doar la probleme, fără critic de sistem, buget implicit de 60 de minute de agent; `valideaza` îl propune la ≤ 2 noduri. Din 0.6.7, un `false` scris peste un plan cu un singur livrabil de produs (testele, configurările de test și documentele metodei nu se numără) se suprascrie cu `true`; modul complet cere `complet` plus `modul_complet_cerut: "<citatul utilizatorului>"` | `false` |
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

Lanțurile stau în [graf/agenti.yaml](../graf/agenti.yaml), câte unul pe tip de sarcină, de la slab la puternic. Din 0.5.5 (decizia utilizatorului din 01.12.2026) în `agenti.yaml` sunt doar agenți Claude: `claude-haiku`, `claude-sonnet`, `claude` (Opus), `claude-opus-high` (din 0.7.0) și `claude-opus-xhigh`, toți cu `cota: claude`, plus doi agenți shell folosiți doar în teste. Lanțurile sunt exclusiv Claude. Planul, analiza și Meta-Agentul (`planner`, `analiza`, `meta`) nu ajung niciodată la Sonnet sau Haiku (0.7.0, decizia utilizatorului din 02.12.2026): runner-ul îi scoate din lanț și când vin de la Meta-Agent (`_rutare_meta`), din `agenti` ai unui nod sau din lista `preluare`, iar analistul lent e înlocuit din lanțul `analiza`, nu din `rapid`. Aprobarea unei schimbări de rutare a Meta-Agentului arată încă ordinea propusă, chiar dacă runner-ul o filtrează. Runner-ul pornește doar agenți de tip `claude` (și agenții shell de test): un agent de alt tip, chiar adăugat în `agenti.yaml`, nu e ales și nu e lansat (`KINDS_PERMISE` în `graf.py`).

**Prima verificare.** Înainte de analiză și de orice tab se citesc familiile și cota lor, care acum sunt una singură: Claude. Cota e `epuizat_pana` din `graf/stare_agenti.json`; cheia `cota: claude` marchează tot abonamentul, deci o limită de cont îi marchează epuizați pe toți agenții Claude.

| Tip | Lanțul (primele trepte) |
|---|---|
| `mecanic` | Haiku → Sonnet → Opus |
| `cod` | Sonnet → Opus |
| `continut` | Sonnet → Opus |
| `critic`, `rapid` | Sonnet → Opus |
| `planner` | Opus (xhigh) → Opus; niciodată Sonnet (02.12.2026) |
| `judecata` | Opus → Sonnet |
| `analiza` | Opus (high) → Opus → Opus (xhigh); niciodată Sonnet (02.12.2026) |
| `meta` | Opus (xhigh) → Opus |

- **Escaladare.** O lucrare respinsă trece la următorul agent din lanț, cu feedbackul și, de la a treia încercare, cu istoricul respingerilor.
- **Predare.** Un agent fără tokeni, tăcut, blocat sau care nu pornește își predă sarcina imediat. Preia alt model Claude (`preluare`). La fel când agentul de la rând e deja fără tokeni. Singura familie verificată e Claude. Agenții de pe același abonament sunt ocoliți împreună până la ora de reset citită din mesaj.
- **Criticul e alt model.** Cu `politica.critic_alt_model: true` (implicit), după Sonnet critică Opus, iar auditul trece criticul din aceeași familie la avertismente; cu `false`, criticul vine din altă familie. Obiecția repetată a aceluiași critic primește a doua opinie de la alt critic. Dacă lanțul criticilor, fără builder, are structural mai puțini agenți decât cere `critic`, contează verdictele celor care au judecat; lipsa intră în jurnal (`critici_insuficienti`) și în avertismentele auditului. O lipsă trecătoare (cotă, excludere) sau niciun critic respinge nodul, ca înainte.
- **Strategie învățată.** Un agent respins în peste jumătate din ultimele încercări pe un tip coboară în lanț (doar pentru primul agent al nodului: după o respingere, escaladarea urcă pe scara din `agenti.yaml`); un critic cu peste jumătate din ultimele 10 verdicte fără temei (respingeri fără dovadă, euristică pe text; aprobări infirmate de alt critic; cel puțin 5 măsurate) coboară în lanțul criticilor și iese din penalizare prin verdicte cu temei; un critic mult mai lent decât colegii trece la urmă. Meta-Agentul poate reordona lanțurile (`rutare`), iar scoaterea unui agent din lanț cere aprobare.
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
- **Orchestrare adaptivă (0.5.6, [plan](../docs/planuri/ORCHESTRARE_ADAPTIVA.md)).** `graf.py metrici` dă, din jurnalele rulărilor, profilul agent × rol și agent × competență: rata rezultatelor acceptate, timpul median, minutele pe rezultat acceptat, predările, erorile repetate și opririle pentru aprobare. Cu `rulare.rutare_adaptiva: true`, lanțul builderilor se ordonează după profil (rolurile de judecată rămân pe lanț). Meta-Agentul poate adăuga fără aprobare noduri fără risc. `bench experiment --a lant --b adaptiv` și `bench compara --experiment` compară strategiile (pe cea mai nouă versiune în care au rulat amândouă) și recomandă promovarea doar la câștig fără regresie.
- **Linia de bază.** Pe 28.11.2026, un singur agent (codex, scos din configurație din 0.5.5), cu aceleași briefuri, a trecut toate cele cinci sarcini; graful nu e încă măsurat pe ele. Sarcinile care ar separa graful de un agent singur sunt cele cu specificație incompletă sau multe module care trebuie să se potrivească.
- **Reguli propuse, nu impuse.** Greșelile repetate devin reguli propuse de Meta-Agent; intră în `graf/templates/reguli_<rol>.md` doar după decizia ta (`graf.py reguli_propuse`). `graf.py reguli` și `/curata-reguli` le țin scurte.
- **Nota ta.** `graf.py nota <graf.yaml> <1-5> "<o frază>"`, în `graf/note_rulari.jsonl`; memoria episodică o arată rulărilor asemănătoare.
- **Învățarea sesiunilor (`invatare/`).** Hook-urile semnalează corecturile utilizatorului și greșelile proprii; lecția se scrie în locul potrivit, iar o lecție încălcată din nou urcă pe scara text → pas de procedură → hook sau test, cu acordul tău. Primul mecanism de nivel 3 e `invatare/hook_repetare.py` (L60, din 0.5.9): un hook `PreToolUse` pe Bash, Agent și Task oprește a doua rulare a suitei complete (pytest fără `-k`, `-m`, `--lf` sau căi) sau a doua revizie cu aceeași descriere pe exact același cod (HEAD, diff necomis, fișiere noi cu conținut), în aceeași sesiune; repetarea intenționată trece cu `SUPERBORIS_REPETA=1`. Al doilea (L-dispecer, din 0.6.7) e `superboris/garda_dispecer.py`: un hook `PreToolUse` pe Write, Edit, NotebookEdit și Bash refuză scrierile dispecerului în folderul unei rulări (în afara lui `_graf/`) cât un agent lucrează acolo; agenții (`INVATARE_OPRIT=1`) nu sunt atinși, ocolirea intenționată e `SUPERBORIS_DISPECER_LIBER=1`. Procedura: [invatare/SKILL.md](../invatare/SKILL.md).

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
| `traseu --livrabile N --module M --minute K [--mod …] [--analiza …]` | traseul rulării: `direct`, `rapid` (doar cerut) sau `complet`, în JSON cu motivul |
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

## Dezvoltare

**Teste** (offline, pe un herdr fals cu agenți scriptați; ~1790 de teste, ~1 minut; cu `SUPERBORIS_LEAN=1` și `lake` instalat, se reconstruiesc și se compară și vectorii Lean):

```bash
cd ~/code/superboris
uv run --no-project --with pytest --with pyyaml python -B -m pytest
```

Orice schimbare în `graf.py` sau în hook vine cu testul ei, care pică înainte de schimbare; după orice schimbare, README-ul se reface după starea reală a codului.

**Livrare și release.** Schimbările se fac într-un worktree, pe ramură, cu PR: `~/.claude/skills/graf` și celelalte sunt legături spre copia `main`, deci ce ajunge în `main` e instalat pe loc. În Claude Code, deschis în acest repo, `/livrare`: o revizie independentă a diff-ului (un agent care primește doar diff-ul), raportul ei pe PR, apoi `uv run --script livrare.py --proba` (lucru urcat, repo privat, fără fișiere peste 100 MB, fără secrete în diff, teste, versiune crescută, o revizie a ramurii: a ultimului commit sau a unuia dinaintea reparațiilor ei; o singură revizie pe livrare, a doua doar în cazuri speciale) și `uv run --script livrare.py --zip <folder>` (merge, copia instalată la zi, eticheta `v<versiune>`, arhiva, release-ul GitHub cu notele versiunii din CHANGELOG). Rândurile adăugate de `bench run` în `graf/bench/istoric.jsonl` al copiei instalate nu blochează livrarea dacă ramura le conține deja. [CLAUDE.md](../CLAUDE.md) ține comenzile și capcanele repo-ului.

**CI și versiuni.** `.github/workflows/ci.yml` rulează testele, verifică că `plugin.json` și `CHANGELOG.md` au aceeași versiune și face un audit de securitate; `release.yml` publică release-ul la o etichetă `v*`. Versionarea e SemVer. Actions pe repo-uri private nu pornesc cât timp facturarea contului e blocată, de aceea `CI` și `Release` sunt dezactivate (26.11.2026): verificările se rulează local, iar release-ul îl publică `livrare.py` (din 0.6.8); după deblocare: `gh workflow enable CI && gh workflow enable Release`.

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
docs/                       DECIZIE.md, REFERINTA.md, SPEC_*.md, REFERINTE.md, REPOSITORY_REVIEW.md, COS_adaptive_learning.md, JURNAL_invatare.md, ANALIZA.md (indiciu spre arhivă), planuri/, arhiva/
lean/                       demonstrațiile Lean ale tranzițiilor, cvorum-ului și lanțului jurnalului
```

`graf/stare_agenti.json`, `graf/modele_descoperite.json` și `graf/echipe.json` sunt stare de rulare și nu intră în git. Vezi și [CONTRIBUTING.md](../CONTRIBUTING.md) și [SECURITY.md](../SECURITY.md).
