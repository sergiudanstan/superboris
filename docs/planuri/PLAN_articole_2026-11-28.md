# Plan de actualizare superboris din literatura despre orchestrarea agenților (28.11.2026)

Sursa: 30 de articole din 2026–2027, 15 de pe ScienceDirect și 15 de pe MDPI, din lista adusă de utilizator. Fișele, câte una pe articol, sunt în `~/Downloads/superboris_articole_2026-11-28/fise/`. Repo-ul a fost comparat cu `main` la 1328071 (v0.2.42, egal cu `origin/main` după `git fetch`) și cu PR-urile deschise #50, #51 și #55.

## 1. Cum s-a citit

| Sursa | Text integral | Doar rezumat |
|---|---|---|
| MDPI (15) | 15: PDF-uri din `mdpi-res.com`, citite tot, fără bibliografie. La Smart Cities 9(10) 174, discuția a fost parcursă selectiv. | — |
| ScienceDirect (15) | 7 articole open access, citite din pagină. CIE (digital twin) e citit în cea mai mare parte, fără §3.3–3.5 (ingestia datelor). | 8 fără acces instituțional: AGRACE, Governed LangGraph, PoCForge, toxicitate cardiovasculară, MAKA, AquaAgent, radioterapie, geotehnică |

Fișele „doar rezumat” sunt marcate ca atare. Nicio idee din plan nu se sprijină doar pe un rezumat.

## 2. Concluzia

- **Niciun articol nu aduce o dovadă care să schimbe arhitectura.** Majoritatea au n mic, nu au baseline, iar benchmarkul și evaluatorul sunt scrise de autori. Câteva își anulează singure rezultatul: GeoFloodAgent are diferență nulă (Holm p = 1,0), iar CIE are corelații de ±1 prin construcție. Două articole nu folosesc deloc LLM-uri: HARMONY e o simulare Mesa, iar „Avoiding God Agents” tratează un motor de joc.
- **Unde dovezile sunt bune, ele susțin ce face deja superboris.** Verificarea executabilă ca adevăr (PoCForge, ARGUS, cu ablația verificării) e echivalentul lui „gata = exit 0”. Un arbitru determinist e mai bun decât încrederea raportată de LLM (IJIM: erorile au încredere peste 0,8), ceea ce confirmă respingerea pragurilor de încredere. Orchestrarea agentică pierde la întrebările simple (GEOSANTE, IJIM pe setul public), ceea ce confirmă regulile despre analiza proporțională și despre nodul care trebuie să-și merite locul.
- **Ce lipsește în superboris e măsurarea, nu mecanismul.** Ideea care apare cel mai des (în 8 articole) e evaluarea riguroasă: replici, varianță, ablații, control nul. Urmează golurile mici și deterministe din `valideaza`, `audit` și `retro`. Ambele direcții se potrivesc cu principiul de guvernare („nu cei cu cei mai mulți agenți, ci cei care îi guvernează eficient”).

## 3. Ce există deja (nu se reface)

| Idee din articole | Unde e deja |
|---|---|
| Trasabilitate trigger → comandă → jurnal (CIE, AquaAgent, CARE) | lanțul de hash-uri `graf.py lant`, `audit.json`, hash-urile ieșirilor |
| Scrierea în afara ieșirilor ca poartă (IDCA) | PR #50: `rulare.iesiri_stricte` (azi pe `main` e doar notă pentru critici, `graf.py:2998`) |
| Verificare obligatorie pe nod | PR #50: `rulare.verificare_obligatorie` |
| A doua opinie la obiecția unui critic (IJIM, Urban AI OS) | PR #51 |
| Verificare care trece pe gol | `verificare_pe_gol` (opt-in, `graf.py:2903`) |
| Oprire la eroare repetată | `eroare_repetata`, pe amprenta erorii (`graf.py:3022`) |
| Timeout pe nod (Priority-Driven MAS) | `timeout_nod` |
| Avertisment „nod care poate fi împărțit” (God Agents) | `probleme_paralelism` (`graf.py:897`) |
| Mediana pe mai multe rulări în bancă | `bench.py rezumat/compara`: mediană și majoritate pe toate rulările dintr-o versiune, dar fără număr minim de replici și fără prag de zgomot |
| Om în buclă (ED-triage, CARE, Governed LangGraph) | oprirea pentru aprobarea planului, `semneaza`, `max_reguli_meta: 0` |

**Ordinea de lucru:** propunerile care ating `valideaza` sau `scrieri_in_afara` se încep după îmbinarea PR #50, altfel conflictul e sigur. Restul pot porni din `main` acum.

## 4. Propuneri

Fiecare propunere are un test offline în `graf/tests/`. După fiecare PR se rulează toată suita (`pytest`, 346+ teste). Un test e acceptat doar dacă pică pe codul de dinainte, pentru că o rulare cu „0 modificări” nu dovedește nimic.

### P0: goluri mici și deterministe (cost mic, fără schimbări în TRANZITII sau Lean)

**P0.1 Poarta de acoperire a cerințelor în `valideaza`.** *(SafeMachine, GeoFloodAgent, IoT)*
- Fiecare `R<n>` din `ANALIZA.md` („## Cerințe”) trebuie să apară în `cerinte:` la cel puțin un nod. Dacă nodurile care o acoperă n-au `verificare`, se emite avertismentul „acoperită doar de critic”.
- Retro-ul primește **evaluabilitatea**: procentul de cerințe acoperite de o verificare deterministă, față de cele judecate doar de critici.
- Azi trasabilitatea cerință → nod o judecă doar criticii planului (LLM), iar `audit.py:561` scrie doar „(nedeclarate)”.
- Test: un plan cu R3 neacoperit e refuzat, iar aceeași analiză cu R3 acoperit trece.

**P0.2 Linter de non-vacuitate pentru `verificare`.** *(IDCA, GEOSANTE)*
- `valideaza` avertizează la comenzi constante (`true`, `exit 0`, `echo …` fără test), la comenzi care nu pomenesc nicio cale din `iesiri` sau un test din `protejat`, și la `|| true` / `; exit 0` la final.
- Completează `verificare_pe_gol`, care costă o rulare în plus. Linterul e static și gratuit.
- Test: cele trei forme dau avertisment; `pytest tests/test_x.py` cu `iesiri: [x.py]` nu dă.

**P0.3 Semnalul `feedback_ignorat`.** *(EEG/MCP)*
- Dacă după o respingere ieșirile nodului au aceleași hash-uri ca la iterația respinsă, se scrie evenimentul `feedback_ignorat`. Builderul primește un feedback explicit („n-ai schimbat nimic”), iar iterația se numără la `penalizare`.
- Azi `eroare_repetata` compară doar amprenta erorii, nu ieșirile.
- Loc: bucla din `nod()`, lângă `eroare_repetata`, plus `audit.py::_intrare` și retro.
- Test: un builder fals care nu scrie nimic după respingere declanșează evenimentul.

**P0.4 Poarta schimbată de Meta-Agent devine vizibilă.** *(NIDS: planuri executabile de la 65% la 100% când schema e impusă)*
- Când `aplica_meta` (`graf.py:3216`) schimbă `verificare` pe un nod deja picat, se scrie evenimentul `poarta_modificata` cu hash-ul vechi și cel nou. Auditul îl listează separat, iar criticul de sistem îl vede.
- `verificare` e azi în `CAMPURI_NOD`, dar nu e în setul care dezgheață proprietățile (`brief`, `iesiri`, `cerinte`, `protejat`). Trebuie decis explicit dacă intră.
- Test: o acțiune Meta care slăbește verificarea apare în `audit.md`.

**P0.5 Cauza terminală tipizată pe nod eșuat.** *(IDCA, IoT)*
- Câmpul `cauza` în `stare.json` și în audit, cu o singură valoare din: `max_iter`, `eroare_repetata`, `timeout`, `cota`, `blocat_amonte`, `meta_limita`.
- Starea rămâne `esuat`, deci `TRANZITII` și demonstrațiile Lean nu se ating.
- Retro-ul grupează eșecurile pe cauză.
- Test: câte un scenariu pe fiecare cauză.

**P0.6 Integritate referențială în audit.** *(CIE)*
- `audit.py::construieste` verifică trei lucruri:
  - iterația evenimentului `poarta` (`graf.py:2969`) e cea aprobată;
  - ordinea în timp e start < poartă < critic < aprobat;
  - fiecare `declansator` din `meta()` (`graf.py:3166`) indică un eveniment existent în jurnal.
- O nepotrivire face auditul incomplet.
- Risc: fals pozitiv la `resume`. Testul trebuie să acopere o reluare.

### P1: măsurare, adică „bench” ca instrument de decizie (cost mediu, consumă cotă)

**P1.1 `bench run --repeta N` și pragul de zgomot.** *(ED-triage: până la 10 puncte între rulări la temperatura 0; GEOSANTE; NIDS; IJIM: 5 rulări cu IC 95%)*
- `compara` declară regresie doar când diferența depășește dispersia dintre replici: rata de acceptare pe N ≥ 3 și timpul cu IQR.
- Raportul arată și dispersia planului: Jaccard pe noduri și muchii între replici.
- Controlul nul: aceeași versiune comparată cu ea însăși trebuie să dea „fără regresie”.
- Test: un istoric sintetic cu zgomot nu dă regresie, iar o scădere reală dă.

**P1.2 `bench ablatie`.** *(PublicAgent, ARGUS Tab. 4, Network, IJIM)*
- Rulează aceleași sarcini, cu câte o componentă oprită pe rând: critic, `formal`, `mutanti`, escaladare, Meta (`meta: niciodata`).
- Raportul arată ce poartă a prins singură un defect. Răspunde la întrebarea „își merită fiecare strat costul?”, care e principiul de guvernare aplicat pe repo.
- Se rulează rar (la o versiune minoră), pentru că e scump pe cotă.

**P1.3 Calitatea criticilor, ca măsurătoare și nu ca poartă.** *(IJIM: judecătorii LLM variază de la 0,34 la 0,98 pe aceeași metrică; Urban AI OS)*
- Pentru fiecare agent critic se numără:
  - aprobările urmate de un eșec în aval sau de respingerea criticului de sistem (fals APROBAT);
  - respingerile urmate de aprobarea aceleiași ieșiri, nemodificate, de alt critic (fals MODIFICARI).
- Rezultatul merge în `stare_agenti.json`, lângă `recente`, și în retro.
- O verificare automată cere ca fiecare observație MODIFICARI să citeze o dovadă (fișier, linie sau comandă), cum cere `brief_critic.md` doar în text.
- Rezultatul poate alimenta `penalizare` și regula „model slab → îl scot din rotație” cu date, nu cu impresii.

**P1.4 Buget de rulare pe ce se poate măsura.** *(CARE, IDCA, Network, survey 00326)*
- Pe abonamente, tokenii agenților CLI nu sunt observabili, deci un plafon de tokeni ar fi o estimare. Se măsoară ce e sigur: apeluri de agent (builder, critic, Meta) și minute de agent pe nod și pe rulare.
- Opțiuni opt-in: `rulare.max_apeluri` și `rulare.max_minute_agent`, implicit dezactivate. La 80% din buget, Meta-Agentul trece automat pe `la_probleme`. La 100%, nodurile care n-au pornit devin `blocat` cu `cauza: buget`, prin P0.5.
- Retro-ul arată munca aprobată pe agent-minut și risipa (minute pe iterații respinse). E metrica din principiul de guvernare.
- Acoperă lipsa recunoscută în README („fără plafon de tokeni pe rulare”), cu o unitate care se poate măsura.

**P1.5 Prioritate la pornire când lățimea depășește `max_taburi`.** *(Priority-Driven MAS: în simulare, succesul crește de la 0,52 la 0,93)*
- Selecția nodurilor gata de pornire (semaforul de la `graf.py:1171`) alege întâi nodurile de pe lanțul critic, adică cel mai lung drum rămas până la final.
- Cost mic. Câștigul apare doar la planuri late.
- Prioritatea o decide codul. Preempțiunea decisă de un LLM nu se preia.

### P2: opt-in sau mai târziu

| # | Ce | Din | Notă |
|---|---|---|---|
| P2.1 | `verificare_dubla`: verificarea rulează de două ori la aprobare; rezultate diferite înseamnă `verificare_instabila` | CIE, UBEM | se refolosește normalizarea din `amprenta_eroare` |
| P2.2 | `efect_extern: {tinta, oprire, rollback}` pe nod, cu aprobare umană per nod | Systems, Network, radioterapie | pentru noduri care ating rețea, git push sau servicii; agenții CLI au shell complet, deci e o poartă de plan, nu de execuție |
| P2.3 | Verificator de fidelitate numerică pentru noduri de document: fiecare număr din livrabil trebuie regăsit într-o ieșire sursă | MAKA, AquaAgent | ca utilitar în `verificare.py`, folosit în `verificare:` |
| P2.4 | Atribuire pe dependențe: la `eroare_repetata` se reverifică amontele; dacă pică, `cauza: amonte`, fără penalizarea builderului | IoT | rar, pentru că un nod pornește doar după aprobarea amontelui |
| P2.5 | Lipsuri declarate tipizate (`intrebari/<nod>.md` cu schemă); frecvența lor în retro ca indicator de calitate a planului | IoT (8,7% din generări) | |
| P2.6 | Livrabil „best effort” etichetat (`deficit_rezidual`) la nod `esuat` | ARGUS | starea rămâne `esuat` |
| P2.7 | Gardă contra scurgerii bancă → reguli: o regulă învățată nu poate cita sarcini din `bench` | ED-triage | |
| P2.8 | Avertisment pe „nod-zeu” după numărul de `cerinte` sau `iesiri` | God Agents | valoare mică |

## 5. Ce nu se preia și de ce

- **Protocoale MCP, A2A, ANP sau ACP între agenți** (survey 00326, ARGUS, EEG): agenții sunt CLI-uri în herdr pe aceeași mașină și coordonarea prin fișiere e deja auditabilă. Un protocol ar adăuga o frontieră care nu există.
- **RAG, grafuri de cunoștințe, bază vectorială** (AGRACE, GEOSANTE, SafeMachine): au fost deja respinse pe 27.11; nu e nevoie de servicii în plus.
- **Supervizor LLM care decide ruta, topologii învățate, preempțiune decisă de LLM** (CARE, Governed LangGraph, Priority-Driven): contrazic principiul „LLM-ul propune, codul decide” (`TRANZITII`).
- **Praguri de încredere și scoruri compuse** (Urban AI OS, MARS readiness, Resilience Index din CIE): încrederea LLM nu e calibrată (IJIM o arată direct). Calibrarea rămâne doar ca măsurătoare în retro (P1.3).
- **Fine-tuning, LoRA, modele mici locale** (Priority-Driven): superboris merge pe abonamente.
- **LangGraph sau alt framework** (ED-triage, Governed): `stare.json` + `resume` țin deja starea.

## 6. Ordinea propusă

1. **v0.2.44, din `main`:** P0.3, P0.5, P0.6, adică semnale și audit, fără conflict cu #50.
2. **v0.2.45, după #50:** P0.1, P0.2, P0.4, adică `valideaza` și Meta.
3. **v0.2.46:** P1.4 buget + P1.5 prioritate, adică metrica de eficiență din principiul de guvernare.
4. **v0.3.0:** P1.1–P1.3, adică banca cu replici și ablații, apoi o rulare de ablație pe cele 3 sarcini de referință, care decide ce strat rămâne implicit.
5. P2 doar la cerere.

Fiecare pas: ramură nouă, PR draft de la primul commit verde, `CHANGELOG.md`, motivul în `docs/ANALIZA.md`, sursa în `docs/REFERINTE.md`.

## 7. Articolele, pe scurt

Soliditate: B = bună, M = medie, S = slabă, N = nulă sau nerelevantă. Lectură: I = integral, R = doar rezumat.

| # | Articol | Lectură | Soliditate | Ce se ia |
|---|---|---|---|---|
| SD1 | Adaptive agentic security KG (EAAI, 2027) | R | S (BERTScore) | — |
| SD2 | Semantic & traceable DT MAS orchestration (CIE, 2027) | I* | S (tautologic, sintetic) | P0.6, P2.1 |
| SD3 | Governed multi-agent RL, LangGraph (ESWA, 2027) | R | ? | rata intervenției umane în retro |
| SD4 | Climate-aware agentic UBEM (AEI, 2027) | I | S pe partea LLM | P2.1 |
| SD5 | PoCForge (ASOC, 2027) | R | ? (cifre contradictorii între rezumat și highlights) | confirmă „gata = verificare executabilă” |
| SD6 | SafeMachine (AEI, 2027) | I | S (10 scenarii sintetice) | P0.1 |
| SD7 | Cardiovascular toxicity, LLM-orchestrated (Water Res., 2027) | R | N (review) | — |
| SD8 | Compliance-driven agentic RAG (IJIM DI, 2026) | I | M (5 rulări, IC 95%, ablații) | P1.1, P1.3; confirmă respingerea încrederii |
| SD9 | Physics-grounded MAS (J. Manuf. Syst., 2026) | R | ? (media +22,9 pp, mediana +8) | P2.3 |
| SD10 | PublicAgent (Digital Eng., 2026) | I | M−/S (judecător LLM, fără IC) | P1.2 |
| SD11 | ED-triage-agent (IJMI, 2026) | I | M+ (test extern, CI, nedeterminism) | P1.1, P2.7 |
| SD12 | AquaAgent-OSPy (CEA, 2026) | R | S (pilot) | P2.3 |
| SD13 | Verifiable radiotherapy pipeline (IJROBP, 2026) | R | ? | P2.2 |
| SD14 | Agent-orchestrated geotechnical LLM (Autom. Constr., 2026) | R | ? | — |
| SD15 | Public administration HITL orchestration (CHB Rep., 2026) | I | S (70% autoestimat) | P1.4 |
| M1 | Intent-Driven LLM Agent Ecosystems (Informatics 13, 206) | I | S/M (LLM simulat) | P0.2, P0.5, P1.4 |
| M2 | GEOSANTE BOT (MAKE 8, 393) | I | M/S (McNemar, n = 572) | P1.1; confirmă analiza proporțională |
| M3 | Hierarchical MAS for IoT (IoT 7, 101) | I | B pe măsurători (1408 configurații, κ = 0,87), fără baseline | P0.1, P0.5, P2.4, P2.5 |
| M4 | Avoiding God Agents (Software 5, 48) | I | N (motor de joc, fără LLM) | P2.8 |
| M5 | HARMONY, Smart Cities (9, 174) | I† | N (simulare Mesa, fără LLM) | — |
| M6 | LLM-Orchestrated NIDS evasion (Appl. Sci. 16, 10178) | I | M/B metodologic, îngust | P0.4, P1.1 |
| M7 | Agentic EEG + MCP (Sensors 26, 6472) | I | S/M (n = 8) | P0.3 |
| M8 | Hybrid DT for power CPS (Systems 14, 1271) | I | S (n = 1) | P2.2 |
| M9 | Agentic network monitoring (Network 6, 87) | I | S/M (tabele contradictorii) | P1.2, P1.4, P2.2 |
| M10 | ARGUS (Computers 15, 680) | I | M/S (ablația verificării curată, n = 16) | P1.2, P2.6 |
| M11 | Runtime acceptance vs contract alignment (IJGI 15, 447) | I | S (rezultat nul) | P0.1, taxonomia pe 4 celule în P1.1 |
| M12 | Urban AI OS (Electronics 15, 3820) | I | S/M (praguri alese pe datele de test) | P1.3 doar ca metrică |
| M13 | Priority-Driven Hierarchical MAS (Appl. Sci. 16, 8250) | I | mixtă (simulare bună, studiu cu utilizatori nesemnificativ) | P1.5 |
| M14 | MARS readiness scoring (Future Internet 18, 409) | I | S (un singur evaluator) | P1.3 (dovada la DA) |
| M15 | Survey LLM multi-agent orchestration (Future Internet 18, 326) | I | narativ; doar §7.6 are RCT-uri | P1.4 |

\* fără §3.3–3.5. † discuția a fost parcursă selectiv.

**Corecturi la rezumatul lipit în chat** (făcut din abstracte): HARMONY nu e un orchestrator LLM multimodal; „Avoiding God Agents” nu e un studiu despre sisteme multi-agent cu LLM; auditul CIE pe circa 9.700 de înregistrări verifică legături scrise chiar de codul evaluat; la PoCForge, 51,0% / 89,1% din rezumat nu se potrivesc cu 52,5% / 100% din highlights.
