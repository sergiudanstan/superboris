# Cognitive Operating System (COS)
## Limbaje, formate și reprezentare cognitivă optimizată pentru AI

Pentru un **Cognitive Operating System (COS)**, trebuie făcută distincția între limbajul în care este implementat orchestratorul și limbajul prin care sistemul își reprezintă competențele, memoria și strategiile.

Python nu trebuie neapărat eliminat, dar nici nu trebuie să reprezinte toate componentele sistemului. Dacă obiectivul este ca un LLM să poată citi, înțelege, modifica și extinde rapid orchestratorul, arhitectura trebuie proiectată pentru două categorii de utilizatori: **oameni și modele AI**.

## 1. Ce limbaj ar trebui să utilizăm?

| Limbaj / format | Viteză de execuție | Ușurință de interpretare pentru LLM | Utilizare în COS |
|---|---|---|---|
| Python | Medie | Foarte bună | Raționament, AI, experimentare |
| Rust | Foarte ridicată | Bună, dar mai complexă | Kernel, securitate, runtime |
| Go | Ridicată | Foarte bună | Orchestrare, concurență, servicii |
| TypeScript | Ridicată pentru operații I/O | Foarte bună | Interfețe, API, MCP |
| Markdown | Nu se execută direct | Foarte bună | Cunoaștere și skill-uri |
| YAML | Nu se execută direct | Foarte bună | Configurații și politici |
| JSON | Depinde de runtime | Foarte bună | Stări, contracte, comunicare |
| DSL propriu | Depinde de runtime | Bună dacă este simplu și documentat | Workflow-uri cognitive |
| WebAssembly | Ridicată | Slabă în forma compilată | Execuția portabilă a competențelor |

Evaluările sunt calitative, nu rezultate ale unor benchmark-uri. Viteza cu care un LLM înțelege codul depinde mai mult de numărul de tokeni, claritatea structurii și complexitatea semantică decât de viteza de execuție a limbajului respectiv.

**Aș păstra Python pentru dezvoltarea cognitivă și aș lua în considerare Rust pentru nucleul operațional matur.**

## 2. Arhitectura propusă

```mermaid
flowchart TD
    A["Cognitive Representation Layer<br/>Markdown · YAML · Skill DSL"] --> B["Cognitive Intelligence Layer<br/>Python · LLM · Memory · Learning"]
    B --> C["Intermediate Representation<br/>JSON · Typed Skill Graph"]
    C --> D["Execution & Governance Kernel<br/>Rust / Go / Python"]
    D --> E["Compiled Skills<br/>Python · Native binaries · WebAssembly"]
    E --> F["External World<br/>MCP · API · Hardware · Applications"]
```

Ideea este să separăm reprezentarea inteligenței de execuția acesteia.

LLM-ul nu trebuie să citească întregul cod Python sau Rust al orchestratorului pentru a înțelege ce poate face sistemul. Trebuie să citească o reprezentare semantică, compactă și standardizată a capabilităților acestuia.

## 3. Un format nativ pentru inteligența artificială

Propunem conceptul de **AI-Native Cognitive Representation (ACR)**. În loc să descriem funcționalitatea sistemului exclusiv prin cod sursă, fiecare componentă ar avea o reprezentare declarativă.

Exemplu de skill:

```yaml
id: robot.kinematics.inverse
version: 1.2.0

purpose: Calculate inverse kinematics

inputs:
  robot_model: urdf
  target_pose: pose_6d

outputs:
  joint_positions: float_array

requires:
  - robot.model.loader
  - numerical.solver

execution:
  type: deterministic
  language: python
  entrypoint: solve.py

validation:
  - joint_limits
  - forward_kinematics_error

memory:
  store_success: true
  store_failure: true

permissions:
  hardware_control: false
```

LLM-ul poate înțelege rapid:

- ce face competența;
- când trebuie utilizată;
- ce informații necesită;
- ce alte competențe utilizează;
- cum se verifică rezultatul;
- ce permisiuni are.

Nu mai trebuie să citească implementarea algoritmului decât dacă trebuie să o modifice sau să investigheze comportamentul acesteia.

## 4. LLM-ul nu trebuie să citească tot sistemul

Să presupunem că orchestratorul ajunge să aibă 100.000 de linii de cod și 1.000 de skill-uri. Nu vrem ca modelul să analizeze întreaga arhitectură pentru fiecare sarcină.

Propunem cinci niveluri de acces la cunoaștere:

| Nivel | Componentă | Descriere |
|---|---|---|
| L0 | System Manifest | Identitatea sistemului și arhitectura generală |
| L1 | Capability Index | Catalog compact al competențelor disponibile |
| L2 | Skill Manifest | Contractul și descrierea competenței selectate |
| L3 | Implementation | Codul sursă și detaliile de implementare |
| L4 | Evidence & Memory | Teste, experiențe, incidente și rezultate experimentale |

```mermaid
flowchart TD
    L0[System Manifest] --> L1[Capability Index]
    L1 --> L2[Skill Manifest]
    L2 --> L3[Implementation]
    L2 --> L4[Evidence and Memory]
```

Modelul încarcă informația la nivelul de detaliu necesar sarcinii. Acest principiu, numit *progressive disclosure*, poate reduce semnificativ cantitatea de context transmisă modelului.

## 5. Un limbaj propriu pentru orchestrarea competențelor

Propunem un limbaj declarativ simplu, numit provizoriu **Cognitive Skill Language (CSL)**.

```yaml
goal: design_motor_controller

workflow:
  - use: motor.identification
    output: motor_model

  - use: controller.pid.design
    input: motor_model
    output: controller

  - use: simulation.closed_loop
    input: controller
    output: results

  - verify:
      - stability
      - overshoot
      - settling_time

  - on_failure:
      use: controller.optimization

  - on_success:
      consolidate: procedural_memory
```

LLM-ul nu mai generează de fiecare dată un program Python complet. Generează o **strategie cognitivă executabilă**, utilizând competențele existente.

Runtime-ul interpretează această strategie, verifică dependențele, aplică politicile de securitate și execută codul asociat.

Același workflow ar putea utiliza skill-uri implementate în Python, Rust, C++, MATLAB sau JavaScript. Exemplul CSL este o schiță conceptuală, nu o specificație de limbaj deja implementată.

## 6. Compilarea inteligenței

```mermaid
flowchart TD
    A["Natural Language: obiectivul utilizatorului"] --> B["Cognitive Planner: LLM generează strategia"]
    B --> C["Cognitive Skill Language: strategie declarativă"]
    C --> D["Cognitive Intermediate Representation: graf tipizat și verificabil"]
    D --> E["Execution Runtime: execuție controlată"]
    E --> F["Skill Consolidation: strategie validată și reutilizabilă"]
```

Exact cum un compilator transformă un limbaj de nivel înalt în instrucțiuni executabile, COS ar transforma intenția umană într-un graf executabil de competențe.

Ulterior, dacă strategia funcționează și este validată, aceasta poate deveni un skill nou, fără să fie necesară regenerarea strategiei de către LLM.

## 7. Structura optimizată pentru citirea de către AI

```text
cognitive-os/
│
├── AGENTS.md
├── ARCHITECTURE.md
├── SYSTEM.yaml
├── CAPABILITIES.json
│
├── specifications/
│   ├── skill.schema.json
│   ├── memory.schema.json
│   ├── workflow.schema.json
│   └── governance.schema.json
│
├── cognitive/
│   ├── planner/
│   ├── reasoning/
│   └── learning/
│
├── skills/
│   ├── index.json
│   ├── atomic/
│   ├── composite/
│   └── meta/
│
├── memory/
│   ├── semantic/
│   ├── episodic/
│   ├── procedural/
│   └── negative/
│
├── runtime/
├── kernel/
├── compiler/
├── governance/
├── tests/
└── benchmarks/
```

| Fișier | Rol |
|---|---|
| `AGENTS.md` | Instrucțiuni pentru modelele AI care dezvoltă sistemul |
| `ARCHITECTURE.md` | Explicația arhitecturii |
| `SYSTEM.yaml` | Descrierea declarativă a sistemului |
| `CAPABILITIES.json` | Inventarul capabilităților |
| `SKILL.md` | Metodologia unei competențe |
| `manifest.yaml` | Contractul executabil al competenței |
| `schema.json` | Reguli de validare automată |

Ideal, catalogul competențelor și descrierile interfețelor trebuie generate automat din sursele autoritative, pentru a evita contradicțiile dintre documentație și implementare.

## 8. Trebuie să folosim formate binare pentru a accelera AI-ul?

Nu neapărat. Trebuie separate eficiența procesării de către calculator și eficiența citirii de către LLM.

| Format | Utilizare optimă |
|---|---|
| Markdown | Citire semantică de către LLM |
| YAML | Descrierea competențelor |
| JSON | Schimb de date și validare |
| SQLite | Memorie persistentă |
| Apache Arrow | Procesarea datelor structurate |
| MessagePack | Serializare compactă între componente |
| Protocol Buffers | Comunicare tipizată între servicii |
| WebAssembly | Execuție compilată și portabilă |

Un format binar poate fi mai eficient pentru calculator, dar nu este implicit mai eficient pentru LLM. Pentru AI contează reprezentarea textuală care ajunge efectiv în context și modul în care aceasta este tokenizată.

## 9. Ce facem dacă orchestratorul este deja scris în Python?

Nu îl rescriem imediat. Adoptăm o strategie incrementală:

| Etapa | Acțiune |
|---|---|
| 1 | Păstrăm implementarea Python funcțională |
| 2 | Extragem contractele componentelor în JSON Schema |
| 3 | Construim registrul semantic al competențelor |
| 4 | Introducem încărcarea progresivă a contextului |
| 5 | Introducem limbajul declarativ CSL |
| 6 | Construim reprezentarea intermediară cognitivă |
| 7 | Măsurăm blocajele reale de performanță |
| 8 | Migrăm în Rust doar componentele care justifică acest lucru |
| 9 | Compilăm skill-urile repetitive unde este posibil |

Etapele 1–4 și 6 există deja în superboris, iar etapa 5 e acoperită de `graf.yaml` (vezi „Ce există deja în superboris”). Etapele 7–9 rămân recomandări: nicio profilare nu arată încă un blocaj care să ceară Rust sau compilare.

## 10. Ce optimizăm efectiv?

Propunem o metrică conceptuală: **Cognitive Readability** — lizibilitatea cognitivă a unui sistem software pentru modelele AI.

| Indicator | Obiectiv |
|---|---|
| Tokens to Understand | Câți tokeni sunt necesari pentru înțelegerea unei componente |
| Tokens to Modify | Câți tokeni sunt necesari pentru modificarea ei |
| Context Amplification | Cât context suplimentar trebuie încărcat |
| Time to Implement | Timpul necesar implementării unei funcționalități |
| First-Pass Success | Rata implementărilor corecte din prima |
| Skill Reusability | Gradul de reutilizare a competențelor |
| Model Portability | Capacitatea mai multor LLM-uri de a lucra cu sistemul |

Aceste metrici ar putea fi evaluate experimental, folosind același model pe reprezentări diferite ale aceleiași arhitecturi.

## Ce există deja în superboris

Documentul a fost scris fără codul orchestratorului. Harta de mai jos pune fiecare concept lângă implementarea lui din repo; fiecare referință între backtick-uri e verificată de `tests/test_doc_cos.py`, deci harta pică odată cu codul pe care îl descrie.

| Concept din document | În superboris | Stare |
|---|---|---|
| L0 System Manifest | `CLAUDE.md`, `README.md`, `graf/SKILL.md` | există, ca text, nu ca SYSTEM.yaml |
| L1 Capability Index | `capabilitati()` generează indexul din registru la fiecare `scrie_registru()`; `graf.py capabilitati` îl regenerează | există de la această versiune |
| L2 Skill Manifest (ACR) | frontmatter-ul `SKILL.md` din `biblioteca/`: `contract`, `scheme`, `provenienta`; specificația `docs/SPEC_skill.md` | există; manifestul e frontmatter, nu un manifest.yaml separat |
| L3 Implementation | `graf.yaml` și exemplul skill-ului, rulate din nou de `valideaza()` | există |
| L4 Evidence & Memory | `episoade()` (memoria episodică), `negative_fisier()` (memoria negativă), `invata()`, auditul `construieste()` | există |
| CSL (workflow declarativ) | `graf.yaml`: noduri cu `intrari`, `iesiri`, `verificare`, `depinde_de`, verificat de `graf.py valideaza` | există; **decizie: `graf.yaml` este CSL-ul**, nu se inventează alt limbaj |
| *verify* | `verificare` pe fiecare nod, criticii încrucișați, criticul de sistem | există |
| *on_failure* | escaladarea la un model mai puternic și Meta-Agentul (`aplica_meta`) | există |
| *on_success: consolidate* | `graf.py competenta`, `graf.py promoveaza`, `invata()` | există; promovarea o aprobă un om |
| Cognitive IR (graf tipizat) | `compune()`: muchii derivate din contracte, interfețe verificate de `_compatibile()` | există |
| Guvernanță, kernel | `TRANZITII` (stările nodurilor), modelele Lean din `graf/lean/`, `verificare_obligatorie` | există, în Python + Lean |
| *permissions* | `protejat`, `sandbox`, `iesiri_stricte` | parțial: pe nod și pe rulare, nu în manifestul skill-ului |
| Cognitive Readability | `lizibilitate()`: Tokens to Understand pe L1–L3, în `graf.py capabilitati` | primul indicator; ceilalți șase nu sunt măsurați |
| Rust, WebAssembly, formate binare | — | nu: fără profilare care să le ceară |

Ce rămâne deschis, în ordinea în care ar conta: permisiunile în manifestul skill-ului, restul indicatorilor de lizibilitate (măsurați pe bancă, cu același model pe reprezentări diferite) și un SYSTEM.yaml generat, doar dacă L0 în text se dovedește prea scump de citit.

## Probă pe un skill promovat

Pe o copie a bibliotecii izolate din experimentul COS, comanda `graf.py capabilitati` a măsurat skill-ul
`modul-python-cu-teste` la 78 de tokeni estimați în intrarea L1, 423 în manifest și 6.804 în folderul complet.
Indexul întreg, cu metadatele sale, are 122 de tokeni estimați. Estimarea folosește caractere/4.

Pentru sarcinile de bancă `plan_py` și `tva_py`, aceeași bibliotecă a selectat același skill înainte și după
schimbare. Textul care prezintă competența în brief a crescut de la circa 111 la 150 de tokeni pe fiecare
sarcină, inclusiv instrucțiunea și calea către index. Indexul reduce volumul de citit când este folosit
drept catalog. Comparația briefurilor măsoară textul oferit agentului, iar citirea efectivă a fișierelor
și consumul total de tokeni rămân de măsurat într-o rulare.

## Recomandare pentru COS

| Tehnologie | Componentă | Rol |
|---|---|---|
| Python | Cognitive Engine | Inteligență, cercetare și dezvoltare |
| Rust | Execution Kernel | Execuție performantă și control operațional |
| Markdown + YAML | Cognitive Representation | Reprezentarea semantică a competențelor |
| JSON Schema | Formal Interfaces | Contracte și verificări automate |
| CSL | Cognitive Language | Compoziția declarativă a competențelor |
| SQLite | Memory Engine | Experiență și cunoaștere persistentă |
| WebAssembly | Compiled Capabilities | Execuție portabilă pentru skill-urile compatibile |

Adevărata oportunitate nu este să găsim un limbaj de programare pe care LLM-ul îl citește mai repede, ci să construim o arhitectură în care LLM-ul **nu mai trebuie să citească atât de mult cod**.

În programarea tradițională, codul este scris pentru a fi executat de calculator și înțeles de programator. În programarea cognitivă, sistemul trebuie să fie proiectat astfel încât să poată fi înțeles, extins și reorganizat și de inteligența artificială.

> **Code is for execution. Skills are for capabilities. Memory is for learning. Cognitive representation is for reasoning.**
