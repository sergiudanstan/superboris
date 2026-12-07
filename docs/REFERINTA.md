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


Codul e în [graf/scripts/competente.py](../graf/scripts/competente.py) și [graf/scripts/memorie_log.py](../graf/scripts/memorie_log.py); procedura pentru Claude, în [graf/SKILL.md](../graf/SKILL.md), secțiunea „Competențe”; specificația formală a skill-ului (identitate, contract de fișiere, criterii de acceptare), în [docs/SPEC_skill.md](../docs/SPEC_skill.md); mecanismul de învățare (memorie negativă + consolidare), în [docs/SPEC_invatare.md](../docs/SPEC_invatare.md); limbajele, formatele și încărcarea progresivă (L0–L4), cu harta conceptelor pe cod, în [docs/planuri/COS_Limbaje_si_Reprezentare_Cognitiva.md](../docs/planuri/COS_Limbaje_si_Reprezentare_Cognitiva.md) (plan; secțiunea „Ce există deja” e verificată).

| Pas | Comandă | Ce garantează |
|---|---|---|
| Memoria episodică | automat la analiză; `graf.py memorie "<sarcina>"` | rulările asemănătoare (din `~/Downloads/*/_graf/` sau `SUPERBORIS_RULARI`) ajung la analiști ca date, pe câte un rând, după garda de secrete și date personale (un episod care nu trece e omis); rulările stricate se sar; `rulare.memorie: false` o oprește |
| Extragerea | `graf.py competenta <graf.yaml> <nume>` | doar dintr-o rulare încheiată, cu toate nodurile aprobate, audit complet și criticul de sistem APROBAT (dacă a rulat); scrie `_graf/competente/<nume>/`: `SKILL.md` (cu `contract` de fișiere în frontmatter), `graf.yaml` (fără `agenti`/`doar`) și `exemplu/` (livrabilele) |
| Validarea | `graf.py valideaza_competenta <candidat> [--ruleaza-comenzi]` | verificările statice întâi; comenzile de verificare ale candidatului rulează doar dacă acestea trec și doar pentru un candidat semnat de `competenta` pe această mașină (HMAC, neschimbat de atunci) sau cu `--ruleaza-comenzi`, niciodată dintr-un agent al runner-ului; deterministă: frontmatter (`name` = folderul), `contract` de fișiere egal cu cel derivat din graf, `scheme` de conținut valid pe exemplu, nicio legare de model, verificare pe fiecare nod, `graf.py valideaza` pe șablon, fiecare verificare trece pe exemplu și măcar una pică pe un folder gol, fără secrete sau date personale |
| Promovarea | `graf.py promoveaza <candidat> "<cine>"` | doar un candidat valid, cu numele celui care aprobă, înregistrat în registru; refuzată dintr-un agent pornit de runner (`INVATARE_OPRIT=1`); că aprobă un om ține de procedură, nu de cod; versiunea crește, proveniența (rularea, ancora jurnalului, hash-ul folderului) intră în `biblioteca/biblioteca.json` |
| Compunerea | `graf.py din_competente <dir> <nume>...` | o rulare nouă din skill-uri validate, cu id-uri `<skill>__<nod>`; un skill modificat după promovare (hash diferit) sau fără hash în registru e refuzat (apără de editări accidentale: hash-ul stă în același repo); un `biblioteca.json` stricat oprește promovarea și compunerea în loc să fie suprascris; `valideaza` prinde două skill-uri care scriu același fișier; dependențele între skill-uri se derivă din contracte, iar interfețele incompatibile (`scheme`) sunt refuzate |
| Măsurarea | automat la finalul rulării compuse; `graf.py biblioteca` | fiecare skill folosit primește folosirea, reușita sau eșecul și minutele, o singură dată pe rulare și sub zăvor între procese: unitatea de evaluare e skill-ul; folosirile pe sarcini noi dau SRL 5, calculat, nu declarat |
| Învățare | automat la finalul rulării; `graf.py invata <graf.yaml>` | dintr-o rulare încheiată: memorie negativă structurată la eșec (păstrează nodurile-rădăcină fără zgomotul `blocat_amonte`, extrage obiecțiile criticului de sistem sau problemele din `audit.json` cu pointer L2 `sursa`, ajunge la analiști o dată pe rulare), propunere de skill la reușită nouă (automat doar propusă, candidatul îl scrie `invata` cerut de om), reutilizare când un skill acoperă deja sarcina; `memorie: false` oprește și scrierea; promovarea rămâne a omului |
| Memorie L1/L2 (istoric) | `graf.py istoric lista\|cauta\|citeste\|sql\|reindex [--proiect DIR \| --global]` | index derivat SQLite FTS5 (`~/.claude/superboris/memorie.db` sau `SUPERBORIS_MEMORIE_DB`, doar stdlib `sqlite3`) peste rulările trecute, `evenimente.jsonl`, `raspunsuri/*.md`, `ANALIZA.md`, `retro.md`, `negative.jsonl` și `biblioteca.json`; FTS5 cu normalizare de diacritice (`unicode61 remove_diacritics 2`); SQL strict read-only (`mode=ro`, `PRAGMA query_only`, authorizer fără scrieri/ATTACH/PRAGMA); cu `--proiect`, izolat în `:memory:` pe acel proiect; filtrează secretele și datele personale la indexare și citire; refuză symlink-uri și path traversal |
| Jurnal L2 (rulare curentă) | `graf.py jurnal descrie\|cauta\|citeste\|sql <graf.yaml> ...` | interogare FTS5 + SQL strict read-only în memorie (`:memory:`, fără scrieri în `_graf/`) peste `evenimente.jsonl`, `raspunsuri/*.md` și `mesaje.jsonl` ale rulării curente; permite Meta-Agentului să vadă dincolo de ultimele 40 de linii din brief |
| Rutare COS L1/L2 | `graf.py cos --db <db> cauta "<q>" \| inspect "<sarcina>"` | păstrează experiența brută (`experience_log` + `experience_fts`) fără a modifica tabela `experience`; `inspect` combină calea rapidă L0 cu candidații L1 și potrivirile FTS5 L2 când rutarea se abține sau are marjă mică |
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

`graf.py valideaza <graf.yaml>` verifică planul fără să pornească agenți: întoarce 0 pentru un plan valid
(chiar dacă are avertismente) și un cod nenul dacă e invalid. Când plannerul publică un fragment, runner-ul
aplică exact nodurile pe care le-a verificat la momentul aplicării. Un fragment deja aplicat nu dublează nodurile.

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
| `contract_de_la` | `{<nod>: "<ce valoare>"}`: nodurile rulează deodată, valoarea trece prin canal (`mesaj`), pornit automat; consumatorul se aprobă doar după ce a citit toate mesajele producătorului (`contract_nesatisfacut`), iar o valoare schimbată după aprobare îl reia (`contract_schimbat`; dacă reluarea nu mai e posibilă, auditul rămâne incomplet până când `resume` revalidează consumatorul și avalul) | — |
| `metrica` | `{comanda, directie: max\|min, runde, stagnare, prag}`: nod de optimizare (ratchet, după skill-ul supergem). Cere `verificare`; după ce poarta trece, `comanda` tipărește `metric: <număr>` (contează ultima linie). O valoare strict mai bună (cu cel puțin `prag`) păstrează ieșirile în `_graf/metrica/<nod>/best/`; una egală, mai slabă sau picată le readuce acolo, fără critic, fără escaladare și fără să consume `max_iter` (`metrica_runda`). După `runde` sau `stagnare` runde la rând fără progres rămâne cea mai bună variantă, poarta o rejudecă și abia apoi o judecă criticul (`metrica_gata`); o modificare cerută de critic care scade metrica se anulează (`metrica_dupa_gata`). Cere `iesiri` care cuprind tot ce schimbă builderul și de care depinde metrica (scrierile din afara lor nu se readuc între runde; `iesiri_stricte` le respinge la final). Programul executat de comandă nu poate fi o ieșire; fișierele numite de comandă care nu sunt ieșiri (evaluatorul, datele lui) se copiază la prima rundă, iar atinse de builder se readuc și runda cade (`metrica_evaluator_atins`). O definiție schimbată a nodului repornește rundele. Meta nu o poate rescrie, iar un nod nou cu `metrica` cere aprobare | — / `max`, 10 runde, stagnare 4, prag 0 |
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
| `livrabil_unic` | un singur livrabil: fără revizia planului doar la cel mult 2 noduri de produs, Meta doar la probleme, fără critic de sistem, buget implicit de 60 de minute de agent; `valideaza` îl propune la ≤ 2 noduri. Din 0.6.7, un `false` scris peste un plan cu un singur livrabil de produs (testele, configurările de test și documentele metodei nu se numără) se suprascrie cu `true`; modul complet cere `complet` plus `modul_complet_cerut: "<citatul utilizatorului>"` | `false` |
| `verificare_obligatorie` | fiecare nod are `verificare` sau `fara_verificare` cu motiv | `false` |
| `iesiri_stricte` | scrierea în afara `iesiri` respinge nodul, nu doar notează; în folderul comun, doar când atribuirea e sigură | `true` |
| `verificare_pe_gol` | verificarea rulează o dată înaintea builderului, ca să prindă porțile vide | `false` |
| `sandbox` | `true` / `strict`: agenții cu intrare în `agenti.yaml` pornesc izolați; `false` lasă auto-aprobarea | `true` |
| `izolare` | `auto`: nodurile paralele în copii separate (experimental) | `niciuna` |
| `memorie_vectoriala` | `true`: memoria (episoade, skill-uri, memoria negativă) caută și după sens: embeddings Ollama (`nomic-embed-text`) în SQLite + sqlite-vec (`~/.claude/superboris/vectori.db`, altă bază cu `SUPERBORIS_VECTOR_DB`; tabelul `embed_cache`, cheia `sha1(model␟document␟text)` ca în orch, deci baza lui orch se poate împărți; cache-ul vechi `vectori` se refolosește doar pentru `nomic-embed-text`), scor `max(Jaccard, (cos − 0,64)/0,36)`; fără Ollama rămâne Jaccard; și `SUPERBORIS_MEMORIE=vectori` | `false` |
| `observare` | `mqtt`: fiecare rând din `evenimente.jsonl` pleacă și pe MQTT după ce e scris pe disc: `superboris/v1/run/<rulare>/ev/<nod>/<ev>` (`{seq, rand}`, QoS 1), `nod/<nid>/stare` și `runner` retained (`runner` are Last Will `offline`); fără broker, rularea e identică; și `SUPERBORIS_OBSERVARE=mqtt`; flow Node-RED în `docs/observare/` | `niciuna` |
| `canal` | `mqtt`: builderii care pot rula deodată își trimit mesaje (`graf.py mesaj`) prin MQTT; cutia poștală e `_graf/mesaje.jsonl`; și `SUPERBORIS_CANAL=mqtt`, broker `SUPERBORIS_MQTT=host:port` (implicit `localhost:1883`) | `niciunul` |
| `transport` | `orch`: agenții Claude pornesc prin API-ul pe socket al herdr (`transport_orch.py`, clientul din `orch_nucleu/`), cu `env` pe tab în loc de linia tastată în shell; și `SUPERBORIS_TRANSPORT=orch`. Așteptarea ia starea din evenimentele herdr (`pane.agent_status_changed`): cât e `working`, nu se mai întreabă herdr, cu verificare directă la 30 s; cu `observare: mqtt`, starea agentului e retained pe `…/agent/<nod>` (nu în jurnal, nu sub `ev/`); promptul și închiderea rămân pe CLI | `herdr` |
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

Nota `_graf/log/<nod>.preluare.<n>.md` pune întâi livrabilele declarate care au fost modificate, apoi celelalte
fișiere de lucru, până la 50 în total. Include ultimele 80 de linii din terminal, ca context. Brieful nodului rămâne
contractul: agentul verifică ce există pe disc și continuă de la prima dovadă lipsă.

Marcajul de final se scrie ca o linie terminată cu newline (de exemplu `echo GATA` sau `echo INTREABA`).
Un fișier gol sau încă în curs de scriere nu este un semnal de final. Linia builderului rămâne verificată
separat înainte de poartă.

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
| `urmareste <graf.yaml> [--durata N]` | (om, cu `observare: mqtt`) evenimentele rulării live de pe broker; verifică pe flux golurile de `seq` și lanțul `prev` (exit 0 întreg, 1 gol sau lanț rupt) |
| `mesaj trimite <graf.yaml> <de> <catre> "<text>"` / `mesaj inbox <graf.yaml> <nod> [--asteapta N] [--toate]` | (agenți, cu `canal: mqtt`) mesaj către un nod paralel / mesajele noi primite (cursor per nod; `--toate` = istoricul), live prin MQTT sau din `_graf/mesaje.jsonl` fără broker (`SUPERBORIS_MQTT=off` sare MQTT); exit 3 = niciun mesaj nou |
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

## Detalii mutate din graf/SKILL.md

Paragrafele de mai jos au stat în `graf/SKILL.md`; dispecerul nu are nevoie de ele pentru a executa pașii. Textul e cel original. Numerele de linie din titluri se referă la `graf/SKILL.md` din commitul de bază `9fc0067`.

### De unde vine metoda (graf/SKILL.md, liniile 13–14)

#### De unde vine metoda
Boris Cherny, care conduce Claude Code: „I don't prompt Claude anymore. I have loops that are running. […] My job is to write loops.” Scara „Prompts → Agents → Loops → Graphs → Agents That Build Agents” și citatele cu „graph” care circulă sub numele lui sunt formulări ale comunității, nu ale lui. Ce a spus, ce nu a spus și ce practici ale echipei Claude Code stau la baza metodei: `docs/REFERINTE.md` din repo.

### Principiile metodei (0.6.0) (graf/SKILL.md, liniile 16–23)

Principiile pe care se sprijină restul (0.6.0: cei patru pași de decizie rapidă, îmbinați în metodă):
1. **Începe cu finalul.** Starea finală (`rulare.succes`) e o propoziție măsurabilă, scrisă de Claude și acceptată de utilizator înainte de orice lucru. Criticul de sistem și `REZUMAT.md` o judecă.
2. **Ce trebuie să fie adevărat.** Fiecare condiție a stării finale e o cerință R cu o poartă executabilă (mai jos, „Verificarea întâi”).
3. **Investiția se declară.** Noduri, minute de agent, cotă, estimate chiar aproximativ; minutele intră în `max_minute_agent`, iar retro-ul le compară.
4. **Impact / efort și lista NU.** Doar lista DA intră în graf; lista NU, de obicei mai lungă, e costul de oportunitate și poarta criticilor.
5. **Acțiunea creează informație.** Un analist de decizie, cel mult 5 întrebări cu ipoteze implicite, un critic de plan, apoi lanțul critic pornește. Nu se așteaptă informația perfectă.
6. **Ce trebuie să fie adevărat ca să nu se repete.** Un nod eșuat lasă în memoria negativă condițiile (obiecțiile criticului sau poarta picată), iar rularea următoare le primește la pasul 2.

### Echipa: taburi inactive, taburi suplimentare, /clear (graf/SKILL.md, liniile 111–113)

- **Taburile care stau degeaba se închid.** Dispecerul evaluează taburile de echipă la fiecare tură: unul liber de peste `rulare.tab_inactiv` secunde (implicit 600; `0` oprește regula) se închide (`tab_inactiv_inchis` în jurnal), iar agentul primește un tab nou dacă mai ajunge la rând.
- Nodurile se dau taburilor echipei. Dacă tabul e ocupat (noduri paralele) sau nodul cere o variantă de model (Opus, Haiku, Luna, Flash…), se deschide un tab suplimentar `<agent> · <nod>`, închis la final. Taburile agenților cu `reset` rămân deschise, dar goale între sarcini.
- **`/clear` între sarcini.** La fiecare sarcină nouă pe un tab care a mai lucrat, runner-ul trimite `reset` din `agenti.yaml`, după ce agentul e idle: `/clear` la toți agenții Claude din `agenti.yaml`. Inclusiv o iterație nouă a aceluiași nod. În sarcină nu se golește: răspunsul la `INTREABA` rămâne în aceeași conversație, iar modelul și efortul nu se schimbă pe tab (cache-ul de prefix rămâne cald). Un agent fără `reset` (azi doar agenții shell de test) e închis între sarcini și se naște altul (`intre_sarcini`). Memoria persistentă nu se golește.

### Ce face sistemul singur (tabelul pe trepte) (graf/SKILL.md, liniile 130–140)

#### Ce face sistemul singur
| Treaptă | Automatizare |
|---|---|
| **Analiză** | trei analiști în paralel pe familii diferite, sinteză cu critic, forma rapoartelor verificată determinist. |
| **Prompts** | briefuri generate din `templates/`. Fiecare agent își vede locul în graf și, dacă există, analiza. |
| **Agents** | La fiecare pornire, modelele se descoperă din aliasurile claude (`agy models` și cache-ul codex nu mai adaugă nimic: nu există agent de bază de acele tipuri). Cele noi intră singure în lanțuri după nume: low/flash/luna/haiku → mecanic; high/astra/opus/pro → cod/critic/planner. Cele care nu mai există se sar, iar cele potrivite de `descoperire.exclude` din `agenti.yaml` nu intră deloc (azi gpt-oss). Vezi `graf.py modele`. |
| **Loops** | builder → `verificare` (exit 0) → critici încrucișați → aprobat. Dacă verificarea sau criticii resping lucrarea, aceasta trece automat la **următorul model, mai puternic**, din lanț, cu feedbackul primit și pornind de la fișierele existente. Criticul următor vede ce au cerut criticii dinainte. |
| **Graphs** | Nodurile independente rulează în paralel, în taburi separate, cel mult `max_taburi`, în folderul rulării; cu `rulare.izolare: auto` (opt-in), fiecare în copia lui. Agenții își pun întrebări între ei prin runner (`CATRE: <rol/agent>`). |
| **Agents That Build Agents** | Meta-Agentul adaptează graful și scrie reguli. Statisticile din `stare_agenti.json` coboară automat în lanț modelele respinse în peste 50% din cazuri pe un tip. La final, un critic de sistem judecă întregul rezultat. |

### Competențe: principiu (graf/SKILL.md, liniile 142–142)

Competențele sunt persistente, agenții sunt efemeri. Ce se păstrează, se măsoară și se compune e skill-ul validat, nu agentul; agenții rămân mecanismul de execuție (critici independenți, context izolat, paralelism, permisiuni separate). Codul e în `scripts/competente.py`; specificația formală a skill-ului, în `docs/SPEC_skill.md`.

### Competențe: problema reală, critici din calitate, escaladarea urcă (graf/SKILL.md, liniile 144–146)

- **Problema reală.** Raportul cerințelor și sinteza au secțiunea obligatorie `## Problema reală`: dacă cererea rezolvă problema din spatele ei și ce ar face-o contraproductivă. O reformulare se leagă de o întrebare Q; planul rămâne pe cererea utilizatorului până răspunde el.
- **Criticii învață din calitatea lor.** Un critic cu peste jumătate din ultimele 10 verdicte fără temei (respingeri fără dovadă după euristica `are_dovada`, aprobări infirmate de alt critic; cel puțin 5 măsurate, `calitate_critic.recente` din `stare_agenti.json`) coboară în lanțul criticilor, ca builderii respinși prea des (`PRAG_CRITIC_FARA_DOVADA`), și iese din penalizare prin verdicte cu temei, aprobările neinfirmate incluse.
- **Escaladarea urcă, nu coboară** (0.7.5). Penalizarea unui builder alege doar primul agent al nodului. După o respingere urmează numai agenți de deasupra celui respins pe scara din `agenti.yaml` (cu `agenti` din nod în față); fără ei, lanțul e epuizat (`lant_epuizat`) și nodul trece la Meta. În rularea five-bar din 02.12.2026, Sonnet penalizat pe `cod` l-a pus pe Opus primul, iar lucrul respins de Opus a ajuns la Sonnet.

### Competențe: validarea rulează comenzile candidatului (graf/SKILL.md, liniile 148–148)

- **Validarea rulează comenzile candidatului.** `valideaza_competenta` (deci și `competenta` și `promoveaza`) face întâi verificările statice și se oprește la prima problemă; abia apoi execută verificările din `graf.yaml`, cu drepturile utilizatorului, și doar pentru un candidat semnat de `graf.py competenta` pe această mașină (`.semnatura`, HMAC cu cheia semnăturii, în afara rulării) și neschimbat de atunci, sau cu `--ruleaza-comenzi`, după ce Claude i-a arătat utilizatorului comenzile; niciodată dintr-un agent pornit de runner. Calea candidatului nu dă încredere: o structură `_graf/competente/` se poate imita. Memoria episodică trece prin aceeași gardă de secrete și date personale ca sarcina; un episod care nu trece e omis, iar omiterea se spune.

### Competențe: compunere, învățare, metamemorie (graf/SKILL.md, liniile 150–152)

- **Compunerea și măsurarea.** `graf.py din_competente <dir> <nume>...` scrie o rulare nouă din skill-uri validate (id-uri `<skill>__<nod>`, `rulare.competente`), cu dependențele între skill-uri derivate din contracte și interfețele incompatibile (`scheme`) refuzate; la finalul ei, fiecare skill folosit își primește folosirea, reușita sau eșecul și minutele, iar folosirile pe sarcini noi (noutate lexicală față de sarcina de origine) dau SRL 5, calculat din registru. `graf.py biblioteca` arată statisticile. `biblioteca/capabilitati.json` e indexul compact (nume, descriere, contract, SRL), generat din registru la fiecare scriere: plannerul îl citește întâi și deschide `SKILL.md` doar pentru skill-ul ales; `graf.py capabilitati` îl regenerează și măsoară tokenii pe niveluri. Avantajul unui skill față de un agent singur se măsoară pe bancă (ablație, linie de bază). `graf/bench/istoric.jsonl` poate fi comis; depozitul nu are încă rânduri, deci comparația nu se poate verifica din git. Nu se inventează rânduri.
- **Învățare.** Runner-ul învață singur la finalul fiecărei rulări (evenimentul `invatare`, secțiunea `## Învățare` din retro); `graf.py invata <graf.yaml>` învață determinist dintr-o rulare încheiată: un eșec scrie memorie negativă structurată (metoda, condițiile, cauza — `negative.jsonl`, primită de analiști în brief), o reușită nouă și eligibilă propune un skill candidat, iar o reușită acoperită deja de un skill întărește reutilizarea. Promovarea rămâne a omului; candidatul trece prin aceleași porți de validare. Automat, consolidarea doar se propune (candidatul îl scrie `graf.py invata`, la cererea utilizatorului); `memorie: false` oprește și scrierea memoriei. Specificația: `docs/SPEC_invatare.md`.
- **Metamemorie și lacune.** Analiștii primesc în brief ce știe sistemul despre sarcină: `acoperit`, `fragil`, `neconsolidat` sau `lacuna`, cu încrederea. `graf.py lacune` arată nevoile recurente fără skill; Claude propune utilizatorului `graf.py invata` pe cele de tip `consolidare`. Asemănarea e lexicală, nu semantică.

### Meta-Agentul (diagrama, când intervine, buget, ce poate face, siguranță) (graf/SKILL.md, liniile 154–174)

#### Meta-Agentul: graful e dinamic, nu prestabilit
```mermaid
flowchart LR
    P[Sarcină] --> N[Analiști] --> A[Planul lui Claude] --> G[Graf de sarcini]
    G --> B[Builder] --> V[Verificare deterministă]
    V -->|pică| B
    V -->|trece| C[Critici încrucișați]
    C -->|modificări| B2[model mai puternic]
    C -->|aprobat| O[Ieșire] --> S[Critic de sistem]
    M[Meta-Agent] -. adaptează graful / reasignează .-> G
    M -. reguli învățate .-> N & A & B & C
```
- **Cine e:** Opus 5.5 din Claude-ul utilizatorului (`claude-opus-xhigh`), la cererea lui. Rezerva e `claude` (Opus). Fiecare intervenție consumă din abonamentul lui: la rulări lungi, `meta: la_probleme` le rărește.
- **Când intervine** (`rulare.meta`):
  - `mereu` (opțional): după fiecare nod aprobat care are noduri în aval, la orice nod eșuat și când criticul de sistem cere modificări;
  - `la_probleme` (implicit): la observațiile reviziei inițiale, eșecuri și corecții cerute de criticul de sistem;
  - `niciodata`: nu intervine.
- **În paralel:** intervențiile lucrează deodată (lacătul ține doar bugetul și aplicarea deciziei, nu tura agentului). Nodurile din aval ale unui nod aprobat așteaptă doar verificarea nodului lor.
- **Buget:** cel mult `max_meta` intervenții pe rulare (implicit 12). Verificările de rutină de după un nod aprobat pot folosi cel mult `max_meta − rezerva_meta` (implicit 3), ca eșecurile și criticul de sistem să aibă mereu buget. O intervenție la care n-a răspuns niciun agent nu se scade.
- **Ce poate face:** scrie în `_graf/meta/<k>.yaml` acțiunile `reia`, `modifica`, `adauga`, `imparte`, `sterge` (pe noduri), `sablon` (regulă învățată pentru builder, critic, planner sau analist, scrisă în `templates/reguli_<rol>.md` și inclusă în toate briefurile viitoare) și `rutare` (reordonează modelele pe un tip; persistent, în `stare_agenti.json`, la `_rutare_meta`).
- **Siguranță:** decizia se validează în întregime (fără cicluri, agenți cunoscuți) înainte de aplicare. Un nod care rulează în alt fir nu poate fi reluat. Abia după ce Meta-Agentul renunță (`opreste`) sau atinge limita, decizia ajunge la Claude sau la utilizator.

### Critic sau analist prea lent; limita adaptivă; agentul ieșit din tab (graf/SKILL.md, liniile 183–185)

- **Un critic sau un analist prea lent e înlocuit.** Dacă un critic (de nod, de plan sau al sintezei) ori un analist lucrează de peste `timp_critic` secunde (implicit 300; `0` în `rulare` oprește regula; se numără doar timpul în care agentul e văzut lucrând, nu și cât stă după un prompt pierdut), runner-ul îi oprește tura și dă critica unui agent din lanțul `rapid` (claude-sonnet, claude), alt agent decât builderul. Agentul oprit nu mai primește critici în rularea aceea, cât există altul. Rămâne pe sarcină dacă niciun agent rapid nu e liber sau dacă tura lui nu se oprește la tastă (`oprire_esuata` în jurnal); un verdict scris chiar în timpul opririi rămâne al lui. Builderii nu au această limită.
- **Limita se adaptează la viteza agenților.** Runner-ul ține minte în `stare_agenti.json` cât a durat fiecare critică și analiză, pe agent. De la trei măsurători în sus, limita devine cel puțin de trei ori mediana celui mai rapid agent din lanțul `rapid` și nu coboară sub `timp_critic` (de două ori `timp_critic` la analiști). Un agent care a scris deja fișierul cerut nu mai e oprit, chiar dacă a trecut de limită. În lanțurile `critic`, `analiza` și `rapid`, agenții măsurați ca lenți (mediana lor trece de `timp_critic` și e de peste trei ori a celui mai rapid) trec la coada lanțului.
- **Agentul ieșit din tab e recunoscut pe loc.** Dacă în tab a rămas doar shell-ul (agentul a ieșit ori a căzut), runner-ul nu mai trimite nimic acolo: sarcina trece la următorul agent, iar tabul de echipă iese din echipă (`tab_fara_agent`).

### Cotă comună, tab fără comandă de golire, dialoguri necunoscute (graf/SKILL.md, liniile 186–188)

- **Cotă comună.** Agenții care consumă același abonament poartă aceeași cheie `cota` în `agenti.yaml` (cei patru agenți Claude: `cota: claude`). Când unul rămâne fără cotă, toți sunt marcați epuizați, deci rularea nu mai redescoperă limita la fiecare variantă.
- **Tabul de echipă al unui agent fără comandă de golire** (azi doar agenții shell de test) nu se refolosește: e închis și înlocuit (`tab_inlocuit` de la altă pornire, `intre_sarcini` în aceeași rulare). Agenții Claude au `reset: /clear`.
- **Dialoguri necunoscute la pornire.** Runner-ul nu actualizează nimic singur (codul știe să sară dialogul de actualizare al lui codex, dar niciun agent din `agenti.yaml` nu e codex). Un agent rămas blocat la pornire într-un dialog necunoscut nu e repornit: sarcina trece la următorul agent, iar jurnalul arată ce era pe ecran.

### Noduri paralele izolate (rulare.izolare) (graf/SKILL.md, liniile 189–189)

- **Noduri paralele izolate (`rulare.izolare`), opt-in și experimental.** Implicit `niciuna`: nodurile paralele lucrează în folderul rulării, ca înainte. Limite cunoscute ale lui `auto` (revizia PR #38, de refăcut): tabul agentului pornește în folderul rulării, iar gărzile (secrete, `protejat`, scrieri în afara `iesiri`) se uită doar în copie; la `resume`, copiile se refac de la zero. Cu `auto`, un nod care poate rula deodată cu un alt nod neterminat (niciunul nu e strămoșul celuilalt) lucrează într-o copie a folderului rulării, `_graf/wt/<nod>/`, fără `_graf`, `.git`, `node_modules`, `.venv` și cache-uri: builderul, criticii, întrebările, instantaneul `protejat`, scanarea de secrete și poarta (și `graf.py verifica`) văd copia, iar brieful spune `Director de lucru: <copia>`. Fișierele temporare, build-urile și fișierele pe jumătate scrise ale vecinilor nu se mai calcă. După aprobare, runner-ul aduce în folderul rulării doar fișierele din `iesiri` (noi, schimbate sau șterse; un folder scris cu `/` intră întreg), apoi șterge copia; nodurile din aval pornesc după asta. Ce a scris nodul în afara `iesiri` rămâne în copie și ajunge la critici ca „scriere în afara iesirilor”. Copia unui nod eșuat rămâne pentru inspecție, numită în `retro.md`; `run` și `resume` șterg copiile vechi. Un graf-lanț nu face nicio copie. Rămân în folderul rulării `integrare`, nodurile care citesc sau scriu tot (`.`), cele fără `iesiri`, analiștii și plannerii. Taburile pornesc tot în folderul rulării (taburile de echipă servesc multe noduri; încrederea agentului și zona de scriere a sandbox-ului sunt ale lui și cuprind copia și `_graf`). Cu `izolare: niciuna`, toate nodurile lucrează în folderul rulării, ca înainte de 0.2.27. Izolarea e prudentă (revizia PR #38): nodul paralel rămâne în folderul rulării, cu `izolare_sarita` și motivul în jurnal, când folderul are `.git`, `node_modules`, `.venv` sau `venv`, când verificarea sau brieful folosesc calea absolută a folderului rulării, când `_graf` e chiar folderul rulării sau când acesta trece de 200 MB. De aceea verificările și briefurile folosesc căi relative.

### Verificarea pe gol și obiecția repetată (graf/SKILL.md, liniile 190–191)

- **Verificarea pe gol (`rulare.verificare_pe_gol: true`), opt-in.** La prima încercare a unui nod cu `verificare` și `iesiri` fără niciun fișier, verificarea rulează o dată înaintea builderului; dacă trece, jurnalul are `verificare_trece_pe_gol`, iar criticii primesc o notă că trebuie să judece ei ieșirile. Costă o verificare în plus pe nod, de aceea e oprită implicit. Garda de eroare repetată (`eroare_repetata`) e mereu activă: două verificări picate la rând cu aceeași ieșire (normalizate doar căile, adresele de memorie, marcajele de timp cu dată și duratele; liniile, contoarele și valorile comparate rămân) trimit nodul la Meta.
- **Obiecția repetată a unui critic** (`obiectie_repetata`) e mereu activă pe nodurile cu `verificare`: când același agent critic respinge a doua oară la rând cu aceeași obiecție (aceleași fișiere și spanuri între backtick-uri), deși verificarea a trecut, un alt critic (nu un builder respins al nodului) dă a doua opinie (`a_doua_opinie`, în `raspunsuri/<nod>.opinie<k>.<nr>.md`) în loc să fie escaladat încă un builder. Dacă aprobă, nodul merge mai departe; dacă o confirmă, obiecția ajunge la builder cu ambele texte; dacă o găsește neîntemeiată, dar vede altă problemă, builderul primește doar problema aceea. O obiecție de securitate nu primește a doua opinie.

### Sandbox (rulare.sandbox) (graf/SKILL.md, liniile 192–192)

- **Sandbox (`rulare.sandbox`).** Implicit `true`. Din 0.5.5 secțiunea `sandbox` din `agenti.yaml` are o singură intrare. Alte tipuri de agent nu mai pornesc deloc (`KINDS_PERMISE` în `graf.py`), deci intrările `nivel: os` și `nivel: partial` nu mai au cui se aplica. Claude are `nivel: permisiuni`: pierde `--dangerously-skip-permissions` și primește `--permission-mode auto` (clasificatorul aprobă sau refuză fără dialog), tot fără jail. Jurnalul scrie `sandbox_partial` pentru `partial` și `permisiuni`, iar retro-ul îi enumeră. Un refuz al clasificatorului nu oprește tura: agentul caută altă cale sau raportează. Agenții shell de test nu au intrare: pornesc, cu `sandbox_neacoperit`. `sandbox: false` lasă flagurile de auto-aprobare și scrie `sandbox_oprit`. Cu `sandbox: strict`, un agent fără intrare nu pornește; Claude poate porni, pentru că are intrare, iar retro-ul tot spune că nu e jail. Taburile de echipă poartă eticheta `<agent> · sandbox` și nu se amestecă cu cele pornite fără sandbox. `graf.py analiza` moștenește opțiunea din `rulare`. `graf.py auto` scrie mereu `sandbox: true` (sau `strict` cu `--sandbox=strict`), chiar și cu `--fara-aprobare`. Cu sandbox, `_graf` trebuie să fie în folderul rulării (altfel runner-ul refuză pornirea), iar un tab de echipă izolat nu se refolosește pentru alt folder. Limită: Claude în `--permission-mode auto` nu e jail de kernel.

### Modele Lean ale gărzilor; scanerul de secrete (graf/SKILL.md, liniile 196–197)

- **Modele Lean ale gărzilor (`graf/lean`).** `verificare_obligatorie`, `iesiri_stricte`, `aprobare_meta` și detectorul de CNP/IBAN au modele în Lean, cu teoreme demonstrate (fără `sorry`), iar `graf/tests/test_lean_*.py` cer ca `graf.py` să dea verdictele modelului pe vectorii din `graf/lean/vectori/`. Cine schimbă una dintre funcțiile modelate schimbă și modelul, apoi regenerează vectorii (`cd graf/lean && lake build && lake exe vectori_meta > vectori/meta.json`, la fel `vectori_graf`, `vectori_date`); altfel testele diferențiale pică. Teoremele sunt despre model; legătura cu codul e doar testul diferențial.
- **Scanerul de secrete** sare peste `__pycache__`, fișierele `.pyc` și binare. Nota de predare către agentul următor arată și ce a produs deja nodul.

### Verificare formală și mutanți (graf/SKILL.md, liniile 208–209)

- **Verificare formală (`formal`).** Implicit la nodurile `cod` cu ieșiri Python sau JS. Se oprește pe nod cu `formal: false`, iar implicitul se oprește cu `rulare.formal: false`. După poartă, verificatorul formal (lanțul `critic`) scrie din cerințe și din `protejat` invarianții, precondițiile și postcondițiile în `_graf/formal/<nod>/proprietati.md`, apoi le codifică în `test_prop_*.py`: cu hypothesis sau z3 dacă există, altfel cu un generator stdlib cu sămânță fixă. Runner-ul le rulează împreună cu analiza statică: `py_compile` și, pentru JS, `node --check` resping o eroare de sintaxă; mypy sau pyright, dacă există, doar raportează (fără configurația proiectului ar respinge cod corect). O proprietate picată respinge lucrarea, iar contraexemplul ajunge în feedback. Proprietățile se îngheață cum le scrie verificatorul (`.inghetat/`, cu hash-urile în jurnal): o proprietate relaxată sau ștearsă de builder e restaurată, iar lucrarea e respinsă; verificatorul scrie o singură dată pe nod; o copie înghețată schimbată și ea e prinsă după hash. Meta le dezgheață doar când schimbă brieful, ieșirile, cerințele sau `protejat`, ori când șterge nodul și îl adaugă din nou. Fără niciun `test_prop_*.py` rezultatul e `formal_fara_proprietati`: trece doar analiza statică, iar auditul îl arată ca avertisment, nu ca dovadă. Proprietățile rulează cu `python -I`, cu folderul de lucru primul pe `sys.path`. Ce unealtă lipsea apare în evenimentul `formal_trecut` (`lipsa`). `graf.py formal <graf.yaml> <nod>` face aceeași verificare.
- **Mutanți (`mutanti`).** Implicit la nodurile `teste_*` și la nodurile `cod` cu teste în `iesiri`, dacă au `verificare`. Din 0.7.5 nu și la nodurile care randează (o ieșire `.mp4`, `.mov`, `.webm`, `.mkv`, `.avi`, `.gif`, `.pdf`, `.png`, `.jpg`, `.webp`, `.svg`): acolo mutanții schimbă culori și grosimi pe care testele nu le văd, iar în rularea five-bar din 02.12.2026 au respins animația cu scorul 0,4. Saltul se scrie `mutanti_sariti` (motivul: nodul randează) și apare la avertismentele auditului; `mutanti: true` pe nod îi pornește. Runner-ul schimbă câte un operator în ieșirile de cod ale nodului (la `teste_*`, și ale dependențelor lui directe): `+`/`-`, `<`/`<=`, `==`/`!=`, `and`/`or`, `True`/`False`, un `return` scos, o constantă +1. Apoi rulează verificarea nodului pe fiecare mutant, în paralel, în copii temporare. Sub `mutanti: {prag: 0.8, max: 40}`, nodul e respins cu lista supraviețuitorilor (fișier:linie, mutația). Mutanții se sar, cu motivul în jurnal (`mutanti_sariti`), când verificarea folosește calea absolută a rulării, când folderul are `node_modules`, `.venv` sau `venv` sau trece de 200 MB, ori când verificarea pică pe copia nemutată (de exemplu cere `.git`). Un salt apare și ca avertisment în audit. Fișierele atinse printr-o legătură simbolică nu se mută. Un nod de teste fără cod de mutat lasă `mutanti_fara_cod`. Constantele flagurilor fără efect (`exist_ok=`, `flush=`, `encoding=`…) nu se mută; `check=`, `text=` și `capture_output=` se mută. Comanda de verificare rulează de până la `max` ori: efectele ei în afara folderului se repetă. `fisiere: [...]` alege explicit codul mutat. `graf.py mutanti <graf.yaml> <nod>`.

## Detalii mutate din superboris/SKILL.md

Numerele de linie din titluri se referă la `superboris/SKILL.md` din commitul de bază `9fc0067`.

### De ce traseul direct (testul din 02.12.2026) (superboris/SKILL.md, liniile 38–39)

De ce: în testul din 02.12.2026 (o fișă de o pagină, evaluator orb, poartă de 100 de puncte), planul a adus +26 de puncte la Sonnet și +12 la Opus, modelul mai puternic +6 peste un plan bun, iar criticul +1. La un livrabil scurt, câștigul e planul; graful costă mai mult decât lucrul.

### De ce planul scurt (superboris/SKILL.md, liniile 59–59)

De ce: pe 02.12.2026 fișa Delta a primit un plan de 3745 de cuvinte, scris în ~8 minute. Builderul a mai luat ~12,5 minute, deci ~20 de minute în total. Cu planul scurt, traseul ajunge la ~15–18 minute; restul e timpul builderului. Planul din testul five-bar avea 417 cuvinte și a obținut nota 96 la evaluatorul orb. Testul e în dosarul local `Test_Plan_Superboris_FiveBar_2026-12-01`, cu `REZULTAT.md` și `_evaluare/NOTE.md`. Sarcinile sunt diferite, deci comparația arată o corelație, nu o cauză.

### Modul rapid în bancă (superboris/SKILL.md, liniile 96–96)

În bancă, o aproximare a lui e strategia `rapid` (`graf.py bench experiment --a lant --b rapid`): ea oprește verificarea formală și mutanții pe toate nodurile. Modul real se măsoară cu `/test-ab --mod rapid`. Devine implicit doar dacă banca arată că trece la fel de des ca modul complet, într-un timp mai scurt.

### Modul rapid: istoric (superboris/SKILL.md, liniile 79–79)

E pentru sarcinile de mărimea unei bănci, cu un singur livrabil și cel mult 3 module. Valoarea măsurată a metodei vine din analiză și din porți, nu din graful lat. În A/B-urile din 01.12.2026, superboris a prins capcana R6 de 2 ori din 2, dar a fost de 2–5 ori mai lent decât plan mode. Ținta e cel mult 1,5 ori timpul lui plan mode, cu primul builder în cel mult 8 minute.

### Viteza planului (0.7.4–0.7.5) (superboris/SKILL.md, liniile 109–113)

- **Viteză (0.7.4).** Bugetul planului e ~10 minute de dispecer. În rularea five-bar din 02.12.2026, planul a luat ~41 de minute, pentru că porțile au fost probate pe implementări de referință scrise pentru fiecare nod.
     - **Porțile:** fiecare se probează pe un caz greșit ieftin (fișier lipsă, ieșire goală, o constantă stricată). O implementare de referință se scrie doar pentru modulul de bază.
     - **Builderii:** nu se fixează Opus pe noduri prin `agenti`. Lanțul implicit pornește pe Sonnet, iar o lucrare respinsă urcă singură la Opus; din 0.7.5 nu mai coboară înapoi la Sonnet nici când penalizarea l-a pus pe Opus primul.
     - **Mutanții:** pe nodurile care randează (film, PDF, imagini) sunt opriți implicit din 0.7.5; planul nu mai scrie `mutanti: false` acolo. Planul bun e scris de Opus; cu el, Sonnet a lucrat de două ori mai repede, cu nota 90.
     - **Criticii:** `critic: 0` pe nodurile cu poartă probată, un singur critic pe ultimul nod (sau pe integrare), care judecă tot rezultatul față de starea finală. `critic_final: false`: criticul ultimului nod ține locul criticului de sistem.

### Culoarea curcubeu (superboris/SKILL.md, liniile 128–128)

Culoarea curcubeu din câmpul de scriere vine din modul din acest folder (`hooks/register.ts`). Se colorează exact ce activează metoda.

