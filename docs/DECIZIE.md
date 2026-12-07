# superboris — foaia de decizie a repo-ului

Cei patru pași de decizie (aceiași pe care îi urmează o rulare, vezi [README](../README.md#principii)), aplicați direcției repo-ului. Fiecare PR numește elementul din lista DA pe care îl servește; ce nu servește niciunul intră pe lista NU. Foaia se reface când starea finală se atinge sau când datele o contrazic.

## 1. Starea finală

Acceptată de utilizator pe 01.12.2026, până la 01.03.2027:

> Pe banca superboris, judecat de poarta ascunsă a băncii (`/test-ab`), superboris trece mai des decât plan mode din Claude Code, în cel mult 1,5× timpul lui median.

Măsura: 6 sarcini (`calc_py`, `tva_py`, `plan_py`, `delta_py`, `nota_md`, `patrulater_html`), cel puțin 2 rulări pe parte și pe sarcină. Decid numerele dintr-o singură tabelă de scor, nu impresia.

Problema reală: până azi nicio măsurătoare nu arată că superboris bate un agent singur. În A/B-ul din 01.12.2026 pe `delta_py`, plan mode a terminat în ~23 de minute, iar superboris a pornit primul builder abia la minutul 37 (trei analiști, doi critici de plan, Meta-Agentul).

## 2. Ce trebuie să fie adevărat

| | Condiția | Unde e azi |
|---|---|---|
| T1 | O tabelă de scor care se completează singură: fiecare A/B adaugă un rând (sarcina, partea, versiunea, poarta ascunsă, timpul total, timpul până la primul builder, rundele de revizie, nota). | `/test-ab` scrie `EVALUARE_auto.md` pe fiecare rulare; nimic nu le adună. |
| T2 | Primul builder pornește în cel mult ~8 minute pe o sarcină de mărimea lui `delta_py`. | 0.6.0: un analist de decizie și un critic de plan, implicit. Pe `delta_py` nemăsurat încă pe viu. Traseul direct (0.7.0), măsurat pe fișa Delta (02.12.2026): planul ~8 minute, deci primul builder după ≥ ~8 minute (plus poarta și proba ei), builderul ~12,5 minute, ~20 de minute în total; 0.7.1 scurtează planul. |
| T3 | Rularea decide în cei patru pași: stare finală, condiții cu poartă, investiție, DA/NU. | 0.6.0, livrat. |
| T4 | Fiecare strat își merită locul: ablațiile arată ce aduc criticul, verificarea formală cu mutanții și revizia planului. | Fără rânduri de ablație. |
| T5 | Repo-ul e ieftin de schimbat: README scurt, referința separată, fără indicii moarte, fără proceduri care se contrazic. | 0.6.1. |

## 3. Investiția

| Lucrare | Cod | Cotă și timp |
|---|---|---|
| T1 tabela de scor + A/B-ul din 01.12 încheiat (poarta ascunsă și evaluatorul orb pe ambele părți) | ~o jumătate de sesiune | ~20 min de agenți |
| T2 un `/test-ab` pe `delta_py` cu 0.6.x | — | ~1 h pe pereche |
| T4 campania pe bancă (24 de rulări) + ablațiile | aproape deloc | cel mai mare cost: ~1 h pe pereche, în loturi, pe săptămâni |

## 4. Impact / efort

| | efort mic | efort mare |
|---|---|---|
| **impact mare** | T1 tabela de scor; A/B-ul pe 0.6.x | campania pe bancă și ablațiile |
| **impact mic** | curățenia documentelor (0.6.1) | împărțirea lui `graf.py`, contopirea arborilor de teste și a proiectelor Lean |

### DA
- Modelul Bend al tranzițiilor (decizia utilizatorului din 05.12.2026): `LAWS.bend`, `PROOF.bend` și test diferențial pe toate cele 36 de perechi, fără rescrierea runner-ului Python sau înlocuirea modelelor Lean. Criteriu: legile trec, o tranziție nesigură le strică, iar suita existentă nu regresează.
- T1: tabela de scor și încheierea A/B-ului din 01.12.2026.
- T2: un `/test-ab` pe `delta_py` cu 0.6.x, ca să se vadă timpul până la primul builder.
- T4: campania pe bancă, în loturi, cu ablații; după 12 rânduri, dacă superboris nu conduce la rata de trecere, se revine la pasul 1 cu datele.
- Canalul agent ↔ agent prin MQTT și memoria vectorială, ca în „Prezentare Orchestrator” (decizia utilizatorului din 02.12.2026). Criteriu: oprite implicit, deci `bench compara` fără regresie; pornite, o rulare reală pe Windows și una pe macOS în care două noduri paralele își trimit o valoare pe care altfel n-ar avea-o.
- Observarea live prin MQTT (`rulare.observare: mqtt`) și evenimentul `memorie_folosita`, după `mqtt-ai-agent-orchestration.md` (decizia utilizatorului din 03.12.2026: „MQTT transportă evenimentele, jurnalul păstrează adevărul”). Criteriu: oprită implicit, deci `bench compara` fără regresie; pornită, fluxul de pe broker are atâtea evenimente câte rânduri are jurnalul, iar un broker oprit la mijlocul rulării nu schimbă jurnalul și nici stările.
- Contractele între noduri paralele (`contract_de_la`), ca graful să nu serializeze prin `depinde_de` nodurile care își datorează doar o valoare (decizia utilizatorului din 03.12.2026: „MQTT în paralel, fă așa”). Criteriu: o rulare reală în care consumatorul primește valoarea prin canal; apoi, pe bancă, timpul median al unei sarcini cu contract față de planul ei serial.
- orch (`C:\WORK\orchestrator-mqtt`) ca strat de transport și coordonare sub superboris: agenți efemeri în taburi herdr, starea lor pe evenimente, MQTT și sqlite-vec; superboris păstrează planul și verificarea (decizia utilizatorului din 03.12.2026). Criteriu: în spatele lui `rulare.transport: orch`, implicit `herdr` până când `bench compara` nu arată regresie; măsurat pe latența de pornire a agentului și pe predările false (`tacut`, `prompt_fara_activitate`). Nu schimbă raportul față de plan mode: acela ține de T2.
- Supergem în graf (decizia utilizatorului din 04.12.2026, după A/B-ul pe analiza de singularități five-bar, câștigat de varianta supergem la corectitudine și completitudine, pierdut la onestitatea afirmațiilor): nodul cu `metrica` (ratchet), regula de plan pentru livrabilele cu cifre și cerința criticului pentru afirmații globale și limite. Criteriu: oprit implicit (doar nodurile care declară `metrica`), deci `bench compara` fără regresie; pornit, o rulare reală în care un nod cu `metrica` urcă metrica peste prima variantă și termină pe cea mai bună.
- Rutarea adaptivă între skill-uri (`graf/scripts/cos.py`, [COS_adaptive_learning.md](COS_adaptive_learning.md)) rămâne direcție activă, prin decizia utilizatorului din 01.12.2026. Prima treaptă: o bază `SUPERBORIS_COS_DB` și două folosiri verificate ale aceluiași skill, pe sarcini diferite; păstrează experiența brută (`experience_log` + `experience_fts`) pentru fallback L1/L2.
- Memoria L1/L2 peste jurnalele imuabile (`graf/scripts/memorie_log.py`: `graf.py istoric`, `graf.py jurnal`, L1 high-scent în `competente.py`, `invatare.py cauta|l0`), în sprijinul T4 (ablație: Jaccard open-loop vs `vectori.py` vs L1 scent + FTS5/SQL closed-loop, fără dependențe externe și păstrând T2 sub 8 minute prin limitarea la 1–2 interogări țintite).

### NU
- Împărțirea lui `graf.py` în module.
- Contopirea lui `tests/` cu `graf/tests/` și a lui `lean/` cu `graf/lean/`.
- Gărzi, evenimente de audit sau teoreme Lean noi peste ce cere `CLAUDE.md` când se schimbă o funcție păzită.
- Pista de articole (`planuri/PLAN_articole_2026-11-28.md`).
- Întoarcerea la agenți din alte familii decât Claude.
- Mai mult de o rundă de revizie pe lot.
- Daemon de „dreaming” / consolidare offline cu LLM în wiki-uri de proză pentru modele de frontieră (rezultatele pe Continual Learning Bench arată câștig 0 sau negativ față de căutarea directă în jurnalele brute; consolidarea în `superboris` rămâne deterministă, în skill-uri executabile și mecanisme nivel 2/3).
