---
name: graf
description: Rulează automat o sarcină ca graf de agenți LLM în herdr, după metoda lui Boris Cherny (Prompts → Agents → Loops → Graphs → Agents That Build Agents). Un agent planner construiește graful, iar runner-ul graf.py deschide singur taburi herdr cu modele codex, agy (Gemini/Claude), grok, opencode, qwen și claude. Pentru fiecare nod rulează bucla builder → verificare → critici încrucișați din altă familie de model, cu perspectivele corectitudine și sistem. Lucrarea respinsă urcă automat la un model mai puternic. La tokeni epuizați, sarcina se predă automat altui agent. Rularea se încheie cu un critic de sistem. Se folosește la „/graf <sarcina>”, „fă asta cu agenții”, „pune agenții la treabă”, „rulează graful” sau „reia graful”.
---

# /graf: sarcina ca graf automat de agenți în herdr

Apelare:
- `/graf <sarcina>`, treapta 1: plannerul face graful, Claude îl arată, iar rularea continuă după „da”.
- `/graf --auto <sarcina>`, treapta 2: totul merge fără oprire; Claude raportează doar rezultatul.
- `/graf resume <folder>`: reia o rulare oprită (după aprobare, întrerupere sau reset de cotă).

## Planul inițial îl face Claude
Claude are tot contextul (memoria, proiectele, regulile utilizatorului), deci scrie el `graf.yaml`. Planul are `rulare.sarcina`, `revizie_plan: true`, `aprobare` și `meta: mereu`, plus noduri cu verificări deterministe și teste protejate.
- La pornire, doi critici din **alte familii decât Anthropic** (corectitudine + sistem) judecă planul.
- Meta-Agentul aplică observațiile corecte, apoi urmează aprobarea (exit 3) și execuția. Pe parcurs, Meta-Agentul poate îmbunătăți planul în continuare.
- `graf.py auto` (planner agent) rămâne ca alternativă.

## Politică obligatorie: cost și securitate
- **Fără credite API, fără plăți.**
  - Agenții cu `plata` diferită de `abonament` în `agenti.yaml` sunt excluși. Exemple: opencode pe DeepSeek API, hermes.
  - Sunt excluși și agenții ale căror unelte ar folosi o cheie API din mediu (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`…), precum și codex dacă nu e logat cu ChatGPT. Excepția se dă doar explicit, cu `rulare.permite_api: true`.
  - Briefurile interzic `/upgrade`, `/connect`, datele de card și conturile plătite.
- **NIS2 / GDPR.**
  - `templates/reguli_securitate.md` intră în toate briefurile: secrete, date, lanț de aprovizionare, privilegiu minim, cod sigur, trasabilitate.
  - Criticii verifică obligatoriu securitatea, iar criticul de sistem verifică și conformitatea.
  - Runner-ul scanează fișierele modificate după secrete (chei, tokenuri, chei private) și respinge lucrarea.
  - Jurnalul `log/evenimente.jsonl` e pista de audit.

## Echipa: pornești doar Claude, restul se deschide singur
- Runner-ul lucrează în workspace-ul herdr al sesiunii Claude (`HERDR_WORKSPACE_ID`), nu într-unul fix.
- La pornire deschide **echipa**: câte un tab numit `codex`, `grok`, `agy`, `opencode`, `qwen` (`rulare.echipa`). Un tab cu același nume care există deja e preluat, iar un agent fără tokeni e sărit.
- Nodurile se dau taburilor echipei. Dacă tabul e ocupat (noduri paralele) sau nodul cere o variantă de model (Opus, Haiku, Luna, Flash…), se deschide un tab suplimentar `<agent> · <nod>`, închis la final. Taburile echipei rămân deschise.
- La nod nou în același tab de echipă, runner-ul golește contextul agenților care au `reset` în `agenti.yaml` (codex `/new`, claude și qwen `/clear`), după ce agentul e idle. Reluările aceluiași nod păstrează conversația. grok, agy și opencode nu au `reset`, deci își păstrează contextul; fiecare brief e oricum autonom.

## Cuvântul magic „superboris”
Scris oriunde într-un mesaj, ca „ultrathink”, activează metoda. Hook-ul `UserPromptSubmit` (`~/.claude/skills/superboris/superboris_hook.py`) injectează instrucțiunea, iar modul din același folder îl colorează în curcubeu. Un mesaj care doar discută metoda nu pornește graful.

## Ce face Claude
1. Rulează în fundal (`run_in_background`), fără polling: `python3 -u ~/.claude/skills/graf/scripts/graf.py auto "<sarcina>" ~/Downloads/<sarcina_scurta> [--fara-aprobare] > ~/Downloads/<sarcina_scurta>/runner.out 2>&1`
   - Sarcina se dă completă, în cuvintele utilizatorului plus contextul pe care îl știe Claude: căi, reguli din memorie, constrângeri.
   - Regulile de proiect din memorie (de exemplu „doar claude/codex/grok” la Adam) se transmit prin `agenti: [...]` plus `doar: true`. Pentru asta Claude scrie el `graf.yaml` și rulează `graf.py run`.
2. **Exit 3** = plannerul a terminat și graful așteaptă aprobare. Claude arată `_graf/graf_propus.md` (mermaid) plus `graf.py status`. După „da” rulează `graf.py resume _graf/graf.yaml`, tot în fundal.
3. **Exit 0** = toate nodurile sunt aprobate și criticul de sistem a dat APROBAT. Claude verifică după CLAUDE.md: rulează testele, se uită la rezultat și abia apoi raportează.
4. **Exit 2** = un nod a epuizat `max_iter`, sau criticul de sistem a cerut modificări. Claude citește `graf.py status`, `_graf/log/evenimente.jsonl`, `_graf/raspunsuri/` și tabul rămas deschis. Repară sau rescrie nodul și dă `resume`. Escaladarea la Claude are loc doar aici.
5. Claude raportează `_graf/retro.md` în 3–5 rânduri. Dacă retro-ul arată o regulă care lipsește din șabloane sau din lanțuri, o adaugă în `templates/` sau `agenti.yaml`.

## Ce face sistemul singur
| Treaptă | Automatizare |
|---|---|
| **Prompts** | briefuri generate din `templates/`. Fiecare agent își vede locul în graf: de la cine primește și cine depinde de el. |
| **Agents** | La fiecare pornire, modelele se descoperă cu `agy models`, din `~/.codex/models_cache.json` și din aliasurile claude. Cele noi intră singure în lanțuri după nume: low/flash/luna/haiku → mecanic; high/astra/opus/pro → cod/critic/planner. Cele care nu mai există se sar. Vezi `graf.py modele`. Fiecare nod primește un tab herdr nou. |
| **Loops** | builder → `verificare` (exit 0) → critici încrucișați → aprobat. Dacă verificarea sau criticii resping lucrarea, aceasta trece automat la **următorul model, mai puternic**, din lanț, cu feedbackul primit și pornind de la fișierele existente. |
| **Graphs** | Nodurile independente rulează în paralel, în taburi separate, cel mult `max_taburi`. Agenții își pun întrebări între ei prin runner (`CATRE: <rol/agent>`). |
| **Agents That Build Agents** | Plannerul construiește graful (`GRAF_NOU`, validat cu `graf.py valideaza`). Statisticile din `stare_agenti.json` coboară automat în lanț modelele respinse în peste 50% din cazuri pe un tip. La final, un critic de sistem judecă întregul rezultat. |

## Meta-Agentul: graful e dinamic, nu prestabilit
```mermaid
flowchart LR
    P[Prompt] --> A[Planner] --> G[Graf de sarcini]
    G --> B[Builder] --> V[Verificare deterministă]
    V -->|pică| B
    V -->|trece| C[Critici încrucișați]
    C -->|modificări| B2[model mai puternic]
    C -->|aprobat| O[Ieșire] --> S[Critic de sistem]
    M[Meta-Agent<br/>Opus 5.5 high] -. adaptează graful / reasignează .-> G
    M -. reguli învățate .-> A & B & C
```
- **Cine e:** Opus 5.5 High prin agy, pe cota Google. Rezervele sunt `claude-opus-xhigh` (Claude-ul tău, effort xhigh), apoi codex-astra (lanțul `meta` din `agenti.yaml`).
- **Când intervine** (`rulare.meta`):
  - `mereu` (implicit): după fiecare nod aprobat care are noduri în aval (care așteaptă verdictul lui), la orice nod eșuat și când criticul de sistem cere modificări;
  - `la_probleme`: doar la eșecuri;
  - `niciodata`: nu intervine.
- **Ce poate face:** scrie în `_graf/meta/<k>.yaml` acțiunile `reia`, `modifica`, `adauga`, `imparte`, `sterge` (pe noduri), `sablon` (regulă învățată pentru builder, critic sau planner, scrisă în `templates/reguli_<rol>.md` și inclusă în toate briefurile viitoare) și `rutare` (reordonează modelele pe un tip; persistent, în `stare_agenti.json`, la `_rutare_meta`).
- **Siguranță:** decizia se validează în întregime (fără cicluri, agenți cunoscuți) înainte de aplicare. Cel mult `max_meta` intervenții pe rulare (implicit 12). Abia după ce Meta-Agentul renunță (`opreste`) sau atinge limita, decizia ajunge la Claude sau la utilizator.

## Verificarea încrucișată (gândire critică și sistemică)
- Criticul e întotdeauna din **altă familie de model** decât builderul (openai / google / anthropic / xai / opencode…). Al doilea critic e din a treia familie.
- Implicit: 1 critic la `cod`, `continut` și `judecata`, sau la orice nod fără verificare; 2 critici la `planner`. Se poate fixa cu `critic: 0|1|2`.
- Primul critic verifică **corectitudinea locală**. Al doilea gândește **sistemic**: interfețe, ce primesc nodurile din aval, moduri de defectare, efecte de ordinul doi.
- **Criticul de sistem** de la final (lanțul `judecata`, altă familie decât builderii) verifică întregul: rezolvă sarcina, interfețele se potrivesc, nu există goluri.

## Maker / checker: testele nu se relaxează
- Testele de acceptare le scrie un nod separat, înainte de implementare. Nodul de implementare le are în `protejat: [glob]`.
- Dacă builderul atinge un fișier protejat, runner-ul îl restaurează, respinge lucrarea și o escaladează (testat cu agentul fals `test_trisor`).
- Criticii respectă **proporționalitatea**: blochează aprobarea doar pentru ce ar da un rezultat greșit la folosirea reală. Restul trece la observații, după APROBAT. Fără regula asta, plannerul intră în spirală de supra-inginerie: observat pe 22.11, 20+ min pentru un script de 50 de linii.

## REGULA DE PREDARE (tokeni epuizați), obligatorie
- Panoul fiecărui agent e citit la fiecare 5 s. Un mesaj nou de tip quota, credits, limit reached, rate limit sau resets in înseamnă „epuizat”. La fel se tratează „blocat” peste 2 min și „tăcut” (idle fără fișierul gata, după un ghiont).
- Agentul e marcat epuizat în `stare_agenti.json` până la ora de reset citită din mesaj (implicit 5 h). Primul agent disponibil din lanț preia sarcina într-un tab nou, cu `log/<nod>.preluare.N.md` (fișierele modificate, ultimele 80 de linii, „continuă, nu reîncepe”).
- Predarea nu consumă din `max_iter`. Când tot lanțul e epuizat, nodul ajunge la Claude (mereu ultimul). Dacă nici Claude nu poate, rularea se oprește curat și se reia cu `resume`.
- Regula se aplică și când Claude dispecerizează manual: verifică `stare_agenti.json` înainte și predă imediat, cu context.

## Fișiere
- `agenti.yaml`: agenții de bază, cu flaguri de auto-aprobare și model, plus lanțurile pe tip, ordonate slab → puternic. Aceeași unealtă apare cu mai multe forțe:
  - claude-haiku / claude-sonnet / claude (opus);
  - codex-luna / codex-terra / codex (sol) / codex-astra;
  - agy-flash / agy (neon) / agy-argon / agy-hydrogen / agy-sonnet / agy-opus. Modelele Claude din agy merg pe cota Google, nu pe a ta.
- `stare_agenti.json`, `modele_descoperite.json`: scrise de runner.
- `templates/`: `brief_builder`, `brief_critic` (cu perspectivă), `brief_sistem`, `brief_raspuns`, `planner_extra` (reguli de gândire sistemică pentru planner) și `graf_exemplu.yaml`.
- O rulare stă în `~/Downloads/<sarcina>/` (rezultatul) și `_graf/`: `graf.yaml`, `briefs/`, `gata/`, `raspunsuri/`, `log/` (`evenimente.jsonl`, `dialog.md`, `preluare`), `stare.json` și `retro.md`.

## Capcane
- Textul dat unui agent nu are voie să conțină mesaje de cotă: runner-ul îl curăță cu `curata()`, altfel apare o predare falsă.
- Nu se folosește `herdr agent prompt --wait --until idle`: opencode trece în `done`. Runner-ul așteaptă fișierul gata.
- Fără flagurile de auto-aprobare, agenții stau `blocked` și sunt predați după 2 min.
- Runner-ul folosește herdr CLI, nu spațiile din herdr.app. Workspace-ul e `rulare.workspace` din `graf.yaml`, altfel `HERDR_WORKSPACE_ID` al sesiunii, altfel `w16` (boris).