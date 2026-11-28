---
name: graf
description: Rulează automat o sarcină ca graf de agenți LLM în herdr. Întâi o echipă de analiști (cerințe, tehnic, risc) scrie analiza, apoi Claude scrie planul din ea, iar runner-ul graf.py deschide singur taburi herdr, cu Claude întâi și codex, agy (Gemini), qwen, vibe (Mistral) ca rezervă. Pentru fiecare nod rulează bucla builder → verificare → critic (alt model decât builderul). Lucrarea respinsă urcă automat la un model mai puternic. La tokeni epuizați, sarcina se predă automat altui agent. Rularea se încheie cu un critic de sistem. Se folosește la „/graf &lt;sarcina&gt;”, „fă asta cu agenții”, „pune agenții la treabă”, „rulează graful” sau „reia graful”.
---

# /graf: sarcina ca graf automat de agenți în herdr

Apelare:
- `/graf <sarcina>`: analiză (dacă sarcina o merită) → planul lui Claude → revizia planului → aprobarea ta → execuție.
- `/graf --auto <sarcina>`: la fel, fără nicio oprire; Claude raportează doar rezultatul.
- `/graf resume <folder>`: reia o rulare oprită (după aprobare, întrerupere sau reset de cotă).

## De unde vine metoda
Boris Cherny, care conduce Claude Code: „I don't prompt Claude anymore. I have loops that are running. […] My job is to write loops.” Scara „Prompts → Agents → Loops → Graphs → Agents That Build Agents” și citatele cu „graph” care circulă sub numele lui sunt formulări ale comunității, nu ale lui. Ce a spus, ce nu a spus și ce practici ale echipei Claude Code stau la baza metodei: `docs/REFERINTE.md` din repo.

Principiile pe care se sprijină restul:
- **Verificarea întâi.** Fiecare cerință și fiecare nod au o verificare potrivită domeniului: comandă, suită de teste, browser cu capturi, cadre-cheie, pagini randate. „Gata” se scrie ca poartă înainte de lucru, nu se judecă la sfârșit după impresie.
- **Cine verifică nu e autorul.** Criticul e alt model decât builderul: implicit alt model Claude (`politica.critic_alt_model`), iar cu `false` dintr-o altă familie de model.
- **Un nod își merită locul** doar prin specializare, paralelism care se simte sau verificare independentă. Sarcina mică rămâne un nod sau două.
- **Fiecare greșeală devine regulă scrisă** (`templates/reguli_*.md`), iar regulile se consolidează când se înmulțesc.

## Pasul 0: analiza inițială (echipa de analiști)
**Când.** Proporțional: la orice sarcină de mărimea unui proiect (mai multe livrabile, părți care trebuie să se potrivească, rezultat vizual, lucru de peste o oră). Se sare la sarcinile banale sau pur mecanice. Utilizatorul o poate forța în ambele sensuri: „cu analiză”, „fără analiză”.

**Cum.** Claude scrie `~/Downloads/<nume_scurt>/_graf/graf.yaml` doar cu secțiunea `rulare` și `noduri: []`, apoi rulează în fundal `uv run --script ~/.claude/skills/graf/scripts/graf.py analiza <graf.yaml>`. `uv` ia Python-ul și PyYAML din antetul PEP 723 al scriptului, nu din `python3` din PATH; unde `uv` lipsește, merge `python3 -u …` cu un Python care are PyYAML.
```yaml
rulare:
  sarcina: |      # cuvintele utilizatorului, complete
  context: |      # ce știe doar Claude: căi, constrângeri, preferințe, proiecte de refolosit
  revizie_plan: true
  aprobare: true  # false la --auto
  meta: mereu
  critic_final: true
noduri: []
```
`context` ajunge la modele din afara mașinii: doar ce ține de sarcină, fără secrete, fără date personale și fără ce e marcat în memorie „nu se publică”. Runner-ul refuză să pornească dacă vede ceva ce arată a cheie sau parolă.

| Nod | Rol | Scrie în `_graf/analiza/` |
|---|---|---|
| `an_cerinte` | ce și de ce | `cerinte.md`: cerințe R1…, fiecare cu criteriu măsurabil și verificare; în afara scopului; spus și dedus; cel mult 5 întrebări, fiecare cu ipoteză implicită |
| `an_tehnic` | partea de proiect | `tehnic.md`: ce există deja, opțiuni și recomandare, contracte și convenții, pachete de lucru, „merită graf?” |
| `an_risc` | mașina și eșecul | `risc.md`: pre-mortem, puncte oarbe, probe rulate acum (disc, unelte, browser), riscuri legate de verificarea care le prinde, lecțiile aplicabile |
| `analiza` | sinteza + un critic | `ANALIZA.md`: specificația din care se scrie planul |

Lentilele rulează în paralel, fiecare pe alt agent (lanțul `rutare.analiza` din `agenti.yaml`: claude-sonnet, claude, codex). Forma rapoartelor o verifică `graf.py verifica_analiza`.

**După.** Exit 0 = `ANALIZA.md` e gata; sinteza pornește și cu 2 din 3 lentile (`cvorum`), iar atunci numește lentila lipsă la „## Limitări”, pe care Claude le spune utilizatorului. Exit 2 = analiza e incompletă: Claude citește ce există (`graf.py status _graf/analiza/graf.yaml`, rapoartele lentilelor) și fie o reia (`graf.py resume _graf/analiza/graf.yaml`), fie merge mai departe fără ea. Analiza e consultativă: nu blochează rularea. Un `ANALIZA.md` care nu trece verificarea (scris de mână, de o versiune veche, cu o lentilă lipsă nenumită) nu ajunge în briefuri: runner-ul tipărește și scrie în jurnal `analiza_omisa` cu problemele, iar Claude i le spune utilizatorului.
1. Claude citește `ANALIZA.md` critic. El are memoria utilizatorului, analiștii nu: ce e greșit corectează în `_graf/analiza/decizii.md`.
2. Întrebările deschise (Q1…): în modul cu aprobare, Claude îi pune utilizatorului doar pe cele al căror răspuns schimbă planul. Restul devin ipoteze. În `--auto` nu întreabă nimic.
3. Răspunsurile, ipotezele adoptate și corecturile se scriu în `_graf/analiza/decizii.md`. Briefurile trimit la ambele fișiere.

## Pasul 1: planul îl scrie Claude, din analiză
Claude are tot contextul (memoria, proiectele, regulile utilizatorului), deci scrie el nodurile în `graf.yaml`.
- Înainte citește `templates/planner_extra.md` și `templates/reguli_planner.md` (regulile învățate din rulările anterioare).
- Briefurile citează cerințele pe care le livrează (R1, R2…). Testele de acceptare se scriu din criteriile analizei, pe modul: un nod `teste_<modul>` înaintea fiecărui modul (excepțiile sunt la „Maker / checker”).
- Contractele și convențiile din analiză (formate, unități, origini, nume) se copiază în brieful fiecărui nod care le atinge. Un fișier are un singur proprietar.
- Fiecare verificare se rulează înainte să intre în plan: pe un exemplu corect iese 0, pe unul greșit plauzibil iese nenul.
- `cvorum: k` pe un nod cu mai multe dependențe: pornește când cel puțin k sunt aprobate și celelalte s-au încheiat (eșuate sau blocate), cu evenimentul `cvorum` și lista celor lipsă; nodul trebuie să spună în ieșirea lui ce lipsește. Sub k, nodul e blocat. Stările nodurilor se schimbă doar prin tabelul `TRANZITII` din `graf.py`: o tranziție nepermisă nu se aplică și lasă `tranzitie_nepermisa` în jurnal.
- Fiecare nod cu `depinde_de` are `intrari` (fișierele dependenței pe care le citește); `resurse` (gpu, licență, port) leagă nodurile care nu pot rula deodată. Muchia fără fișier consumat se admite doar prin resursă comună sau când al doilea nod scrie același fișier, în serie, după primul (fișierul apare în `iesiri` ale ambelor noduri).
- Înainte de rulare: `graf.py valideaza <graf.yaml>`. Erorile (`INVALID`, exit nenul) sunt muchie fără fișier consumat, fără resursă comună și fără scriere în serie, sau fără `intrari`, `intrari` care acoperă tot pe un nod cu dependenți, `iesiri` comune, `protejat` peste `iesiri` ale unui nod neordonat și resursă comună între noduri neordonate; se repară înainte de rulare. Avertismentele („graf lanț”, „poate fi împărțit”, lățime peste `max_taburi`, muchie care nu se poate verifica, noduri cu `depinde_de` fără `intrari`) nu opresc rularea: „graf lanț” și „poate fi împărțit” se rezolvă prin împărțirea nodurilor sau primesc motivul în `_graf/analiza/decizii.md` (Claude creează fișierul dacă rularea n-a avut analiză).
- Un folder se scrie cu `/` la sfârșit (mai ales cu punct în nume); în `protejat`, `folder/` ocrotește tot folderul.
- Apoi `graf.py run <graf.yaml>`. Doi critici (corectitudine + sistem), doi agenți diferiți, judecă planul în același timp; implicit primul e claude-sonnet, iar al doilea vine din altă familie (codex), pentru că doi critici paraleli nu primesc aceeași familie cât există alternativă: trasabilitatea cerință → nod → verificare, regulile plannerului și dacă fiecare nod își merită locul. Meta-Agentul aplică observațiile corecte.
- **Exit 3** = planul așteaptă aprobarea. Claude arată `_graf/plan_efectiv.yaml` (nodurile așa cum vor rula, cu rescrierile Meta-Agentului) și `_graf/graf_propus.md`. După „da”: `graf.py resume <graf.yaml>`.
- `graf.py auto "<sarcina>"` (un agent planner construiește graful) rămâne ca alternativă; dacă există `_graf/analiza/ANALIZA.md`, plannerul o primește în brief.

## Politică obligatorie: cost și securitate
- **Fără credite API, fără plăți.**
  - Agenții cu `plata` diferită de `abonament` în `agenti.yaml` sunt excluși (exemplu: hermes). Singura excepție e opencode pe creditele DeepSeek ale utilizatorului, permis explicit de el (`permis_explicit` în `agenti.yaml`). `permite_api: false` scris în `rulare` o oprește și pe ea.
  - Sunt excluși și agenții ale căror unelte ar folosi o cheie API din mediu (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`…), precum și codex dacă nu e logat cu ChatGPT. Excepția se dă doar explicit, cu `rulare.permite_api: true`.
  - Briefurile interzic `/upgrade`, `/connect`, datele de card și conturile plătite.
- **NIS2 / GDPR.**
  - `templates/reguli_securitate.md` intră în toate briefurile: secrete, date, lanț de aprovizionare, privilegiu minim, cod sigur, trasabilitate.
  - Criticii verifică obligatoriu securitatea. Ce a introdus nodul judecat blochează aprobarea; ce vine din alte noduri sau din mediu se scrie la observații și ajunge la criticul de sistem, care verifică și conformitatea întregului.
  - Runner-ul scanează fișierele modificate după secrete (chei, tokenuri, chei private) și respinge lucrarea.
  - Jurnalul `log/evenimente.jsonl` e pista de audit.

## Herdr: întâi skill-ul oficial
Skill-ul oficial herdr (`~/.claude/skills/herdr`, scris de `herdr --skill`, pus de `install.sh`) e etalonul: unde runner-ul se abate de la el, runner-ul greșește. Excepțiile alese de utilizator: pornirea lui codex și câte un tab pe agent (topologia grafului).
- **Înainte de orice rulare**, Claude încarcă skill-ul `herdr` și verifică `test "${HERDR_ENV:-}" = 1`. În afara unui panou herdr nu pornește nimic și îi spune utilizatorului.
- `herdr status`: versiunile clientului și ale serverului. O comandă herdr nouă se folosește doar dacă serverul o are. După un update herdr, skill-ul oficial se regenerează cu `herdr --skill`.
- `herdr integration status --outdated-only`: integrările prin care agenții își raportează starea (`working`, `idle`, `blocked`), pe care se sprijină runner-ul. Runner-ul le verifică și el la pornire și notează în jurnal `integrari_herdr` cu comanda de reparare, pentru agenții instalați pe mașină. Claude le arată utilizatorului și rulează `herdr integration install <agent>` doar cu acordul lui, pentru că rescrie configurația agentului.
- Runner-ul anunță prin `herdr notification show` oprirea pentru aprobare (sunetul `request`) și sfârșitul rulării (`done`).

## Echipa: pornești doar Claude, restul se deschide singur
- Runner-ul lucrează în workspace-ul herdr al sesiunii Claude (`HERDR_WORKSPACE_ID`), nu într-unul fix.
- La pornire deschide **echipa**: implicit doar `claude-sonnet` și `claude` (`rulare.echipa`; din 27.11.2026, la cererea utilizatorului: taburile agenților externi stăteau degeaba). Agenții externi primesc tab doar când ajung la rând, ca rezervă. Taburile noi se deschid în același timp, iar un agent fără tokeni e sărit. Runner-ul refolosește doar taburile de echipă deschise de el (le ține minte în `echipe.json`): pe ale aceleiași rulări și pe ale rulărilor al căror proces s-a încheiat, golite înainte de prima sarcină (la agenții cu `reset`). Un tab cu același nume pe care nu l-a deschis el, de exemplu sesiunea ta de codex, nu e atins: echipa își deschide tabul ei, numit `codex · <rulare>`. Două rulări în același spațiu au echipe separate. Dacă agentul dintr-un tab de echipă a ieșit, tabul e scos din echipă (`tab_fara_agent` în jurnal) și agentul primește unul nou.
- Nodurile se dau taburilor echipei. Dacă tabul e ocupat (noduri paralele) sau nodul cere o variantă de model (Opus, Haiku, Luna, Flash…), se deschide un tab suplimentar `<agent> · <nod>`, închis la final. Taburile echipei rămân deschise.
- La nod nou în același tab de echipă, runner-ul golește contextul agenților care au `reset` în `agenti.yaml` (codex `/new`; claude, qwen și vibe `/clear`), după ce agentul e idle. Reluările aceluiași nod păstrează conversația. grok, agy și opencode nu au `reset`, deci își păstrează contextul; fiecare brief e oricum autonom.

## Cuvântul magic „superboris”
Scris ca atare într-un mesaj, ca „ultrathink”, activează metoda. Hook-ul `UserPromptSubmit` (`~/.claude/skills/superboris/superboris_hook.py`) citește opțiunile din mesaj, iar modul din același folder îl colorează în curcubeu. Nu activează: o mențiune între ghilimele, backtick-uri sau paranteze, o cale, o formă cu sufix sau un text generat de sistem. Procedura e în skill-ul `superboris`.

## Ce face Claude
1. **Analiza** (pasul 0), dacă sarcina o merită. Rulează în fundal (`run_in_background`) și e urmărită pe jurnal, nu doar la ieșire.
2. **Planul** (pasul 1) și runner-ul, tot în fundal, cu SIGINT ignorat: `( trap '' INT; exec python3 -u …/graf.py run <graf.yaml> > ~/Downloads/<nume_scurt>/runner.out 2>&1 )`. Altfel întreruperea turei lui Claude oprește și runner-ul (văzut pe viu pe 26.11.2026). Ignorarea se moștenește: nici runner-ul, nici verificările pornite de el nu mai răspund la Ctrl+C; runner-ul se oprește cu `kill -TERM <pid>` (procesul `graf.py run|resume`), apoi `resume`.
   - Regulile de proiect din memorie (de exemplu „doar claude/codex/grok” la Adam) se transmit prin `agenti: [...]` plus `doar: true` pe noduri.
3. **Exit 3** = aprobare (vezi pasul 1). După „da”: `resume`.
4. **Exit 0** = toate nodurile sunt aprobate și criticul de sistem a dat APROBAT. Claude verifică el însuși, după domeniu, și abia apoi raportează: rulează testele; un livrabil web îl deschide în Chrome (extensia) și îi folosește interfața; la film și imagini privește cadre-cheie; la documente privește paginile randate.
5. **Exit 2** = un nod a epuizat `max_iter`, sau criticul de sistem a cerut modificări. Claude citește `graf.py status` (arată starea reală), `_graf/log/evenimente.jsonl`, `_graf/raspunsuri/` și tabul rămas deschis.
   - Definiția după care rulează acum fiecare nod e în `_graf/plan_efectiv.yaml`. Ca să repare un nod, Claude îl editează în `graf.yaml` (pornind de la varianta din `plan_efectiv.yaml`) și dă `resume`: editarea din `graf.yaml` câștigă peste rescrierea Meta-Agentului.
   - Escaladarea la Claude are loc doar aici.
6. **Retro.** Claude raportează `_graf/retro.md` în 3–5 rânduri, cu costul Meta-Agentului și verdictul din „Ocupare” (dacă agenții au stat din cauza dependențelor sau a timpului pierdut în noduri), și cere nota utilizatorului (1–5 și o frază): `graf.py nota <graf.yaml> <1-5> "<fraza>"`, păstrată pe versiune în `note_rulari.jsonl`. Regulile propuse de Meta-Agent (`_graf/reguli_propuse.md`; implicit `max_reguli_meta: 0`, deci Meta nu își scrie singur regulile de bază) i se arată utilizatorului cu `graf.py reguli_propuse <graf.yaml>` și intră doar cele acceptate: `--accepta N`, `--respinge M`. Dacă retro-ul arată o regulă care lipsește, o adaugă în `templates/`; când retro-ul avertizează că un fișier `reguli_<rol>.md` a trecut de 10 reguli sau de ~1500 de tokeni, le contopește pe cele înrudite după procedura `/curata-reguli` din repo (`graf.py reguli` arată starea și perechile care par înrudite; un agent separat verifică apoi, cerință cu cerință, că nimic nu s-a slăbit). O corectură a utilizatorului care s-ar repeta și la altă sarcină devine și ea regulă în `templates/reguli_<rol>.md`, nu doar una învățată de Meta-Agent. Schimbările din `templates/` și `agenti.yaml` se comit în repo (`~/code/superboris`). După o schimbare de comportament a runner-ului (cod, șabloane, reguli, rutare), Claude propune banca de evaluare (`graf.py bench run`, cu agenți reali, deci cu cotă), apoi `graf.py bench compara`: exit 1 e o regresie față de versiunea anterioară.

## Ce face sistemul singur
| Treaptă | Automatizare |
|---|---|
| **Analiză** | trei analiști în paralel pe familii diferite, sinteză cu critic, forma rapoartelor verificată determinist. |
| **Prompts** | briefuri generate din `templates/`. Fiecare agent își vede locul în graf și, dacă există, analiza. |
| **Agents** | La fiecare pornire, modelele se descoperă cu `agy models`, din `~/.codex/models_cache.json` și din aliasurile claude. Cele noi intră singure în lanțuri după nume: low/flash/luna/haiku → mecanic; high/astra/opus/pro → cod/critic/planner. Cele care nu mai există se sar, iar cele potrivite de `descoperire.exclude` din `agenti.yaml` nu intră deloc (azi gpt-oss). Vezi `graf.py modele`. |
| **Loops** | builder → `verificare` (exit 0) → critici încrucișați → aprobat. Dacă verificarea sau criticii resping lucrarea, aceasta trece automat la **următorul model, mai puternic**, din lanț, cu feedbackul primit și pornind de la fișierele existente. Criticul următor vede ce au cerut criticii dinainte. |
| **Graphs** | Nodurile independente rulează în paralel, în taburi separate, cel mult `max_taburi`, în folderul rulării; cu `rulare.izolare: auto` (opt-in), fiecare în copia lui. Agenții își pun întrebări între ei prin runner (`CATRE: <rol/agent>`). |
| **Agents That Build Agents** | Meta-Agentul adaptează graful și scrie reguli. Statisticile din `stare_agenti.json` coboară automat în lanț modelele respinse în peste 50% din cazuri pe un tip. La final, un critic de sistem judecă întregul rezultat. |

## Meta-Agentul: graful e dinamic, nu prestabilit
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
- **Cine e:** Opus 5.5 din Claude-ul utilizatorului (`claude-opus-xhigh`), la cererea lui. Rezervele vin în ordinea puterii: codex-astra, Gemini (`agy-hydrogen`), vibe. E singurul lanț în care Claude-ul utilizatorului nu e ultimul, deci fiecare intervenție consumă din abonamentul lui: la rulări lungi, `meta: la_probleme` le rărește.
- **Când intervine** (`rulare.meta`):
  - `mereu` (implicit): după fiecare nod aprobat care are noduri în aval, la orice nod eșuat și când criticul de sistem cere modificări;
  - `la_probleme`: doar la eșecuri;
  - `niciodata`: nu intervine.
- **În paralel:** intervențiile lucrează deodată (lacătul ține doar bugetul și aplicarea deciziei, nu tura agentului). Nodurile din aval ale unui nod aprobat așteaptă doar verificarea nodului lor.
- **Buget:** cel mult `max_meta` intervenții pe rulare (implicit 12). Verificările de rutină de după un nod aprobat pot folosi cel mult `max_meta − rezerva_meta` (implicit 3), ca eșecurile și criticul de sistem să aibă mereu buget. O intervenție la care n-a răspuns niciun agent nu se scade.
- **Ce poate face:** scrie în `_graf/meta/<k>.yaml` acțiunile `reia`, `modifica`, `adauga`, `imparte`, `sterge` (pe noduri), `sablon` (regulă învățată pentru builder, critic, planner sau analist, scrisă în `templates/reguli_<rol>.md` și inclusă în toate briefurile viitoare) și `rutare` (reordonează modelele pe un tip; persistent, în `stare_agenti.json`, la `_rutare_meta`).
- **Siguranță:** decizia se validează în întregime (fără cicluri, agenți cunoscuți) înainte de aplicare. Un nod care rulează în alt fir nu poate fi reluat. Abia după ce Meta-Agentul renunță (`opreste`) sau atinge limita, decizia ajunge la Claude sau la utilizator.

## Verificarea încrucișată (gândire critică și sistemică)
- Un critic care scrie doar marcajul GATA, fără verdict, e înlocuit o dată de alt agent (`critic_fara_verdict`); abia două la rând fără verdict contează ca MODIFICARI.
- Criticul e întotdeauna **alt agent** decât builderul. Cu `politica.critic_alt_model: true` din `agenti.yaml` (implicit din 27.11.2026, odată cu „Claude întâi”) poate fi din aceeași familie: Opus critică ce a scris Sonnet, iar jurnalul notează `critic_aceeasi_familie`, deci independența mai slabă se vede. Cu `false` revine regula veche: criticul e din altă familie de model, al doilea din a treia. Rezervele lanțului `critic` sunt codex, Gemini și qwen; grok și opencode nu mai sunt în lanțuri din 26.11.2026 (erau lenți).
- Implicit: 1 critic la `cod`, `continut` și `judecata`, sau la orice nod fără verificare; 2 critici la `planner`. Se poate fixa cu `critic: 0|1|2`. Doi critici ai aceluiași nod lucrează în același timp, ca cei doi critici ai planului.
- Primul critic verifică **corectitudinea locală**. Al doilea gândește **sistemic**: interfețe, ce primesc nodurile din aval, moduri de defectare, efecte de ordinul doi.
- Dacă rularea are analiză, criticii judecă față de cerințele ei. Ce nu cere nici sarcina, nici analiza trece la observații.
- **Criticul de sistem** de la final (lanțul `judecata`, alt agent decât builderii; din altă familie doar cu `politica.critic_alt_model: false`) verifică întregul și, dacă există analiză, bifează fiecare cerință: îndeplinită sau neîndeplinită, cu dovadă. Verdictul lui ține doar pentru ce a judecat: o sarcină rescrisă ori un nod adăugat, editat, scos sau refăcut după aceea îl anulează, iar `resume` îl cere din nou.
- **Un critic sau un analist prea lent e înlocuit.** Dacă un critic (de nod, de plan sau al sintezei) ori un analist lucrează de peste `timp_critic` secunde (implicit 300; `0` în `rulare` oprește regula; se numără doar timpul în care agentul e văzut lucrând, nu și cât stă după un prompt pierdut), runner-ul îi oprește tura și dă critica unui agent din lanțul `rapid` (claude-sonnet, claude, codex, codex-astra, agy-hydrogen adică Gemini; Claude întâi din 27.11.2026), alt agent decât builderul. Agentul oprit nu mai primește critici în rularea aceea, cât există altul. Rămâne pe sarcină dacă niciun agent rapid nu e liber sau dacă tura lui nu se oprește la tastă (`oprire_esuata` în jurnal); un verdict scris chiar în timpul opririi rămâne al lui. Builderii nu au această limită.
- **Limita se adaptează la viteza agenților.** Runner-ul ține minte în `stare_agenti.json` cât a durat fiecare critică și analiză, pe agent. De la trei măsurători în sus, limita devine cel puțin de trei ori mediana celui mai rapid agent din lanțul `rapid` și nu coboară sub `timp_critic` (de două ori `timp_critic` la analiști). Un agent care a scris deja fișierul cerut nu mai e oprit, chiar dacă a trecut de limită. În lanțurile `critic`, `analiza` și `rapid`, agenții măsurați ca lenți (mediana lor trece de `timp_critic` și e de peste trei ori a celui mai rapid) trec la coada lanțului.
- **Agentul ieșit din tab e recunoscut pe loc.** Dacă în tab a rămas doar shell-ul (agentul a ieșit ori a căzut), runner-ul nu mai trimite nimic acolo: sarcina trece la următorul agent, iar tabul de echipă iese din echipă (`tab_fara_agent`).
- **Cotă comună.** Agenții care consumă același abonament poartă aceeași cheie `cota` în `agenti.yaml` (cele patru variante codex: `cota: chatgpt`). Când unul rămâne fără cotă, toți sunt marcați epuizați, deci rularea nu mai redescoperă limita la fiecare variantă.
- **Tabul de echipă al unui agent fără comandă de golire** (grok, agy, opencode) nu se mai refolosește de la altă pornire: e închis și înlocuit cu unul nou (`tab_inlocuit`), ca agentul să nu pornească pe o conversație veche.
- **Dialogul de actualizare al lui codex** („Update available”) e sărit cu Esc la pornire; runner-ul nu actualizează nimic singur. Un agent rămas blocat la pornire într-un dialog necunoscut nu e repornit: sarcina trece la următorul agent, iar jurnalul arată ce era pe ecran.
- **Noduri paralele izolate (`rulare.izolare`), opt-in și experimental.** Implicit `niciuna`: nodurile paralele lucrează în folderul rulării, ca înainte. Limite cunoscute ale lui `auto` (revizia PR #38, de refăcut): tabul agentului pornește în folderul rulării, iar gărzile (secrete, `protejat`, scrieri în afara `iesiri`) se uită doar în copie; la `resume`, copiile se refac de la zero. Cu `auto`, un nod care poate rula deodată cu un alt nod neterminat (niciunul nu e strămoșul celuilalt) lucrează într-o copie a folderului rulării, `_graf/wt/<nod>/`, fără `_graf`, `.git`, `node_modules`, `.venv` și cache-uri: builderul, criticii, întrebările, instantaneul `protejat`, scanarea de secrete și poarta (și `graf.py verifica`) văd copia, iar brieful spune `Director de lucru: <copia>`. Fișierele temporare, build-urile și fișierele pe jumătate scrise ale vecinilor nu se mai calcă. După aprobare, runner-ul aduce în folderul rulării doar fișierele din `iesiri` (noi, schimbate sau șterse; un folder scris cu `/` intră întreg), apoi șterge copia; nodurile din aval pornesc după asta. Ce a scris nodul în afara `iesiri` rămâne în copie și ajunge la critici ca „scriere în afara iesirilor”. Copia unui nod eșuat rămâne pentru inspecție, numită în `retro.md`; `run` și `resume` șterg copiile vechi. Un graf-lanț nu face nicio copie. Rămân în folderul rulării `integrare`, nodurile care citesc sau scriu tot (`.`), cele fără `iesiri`, analiștii și plannerii. Taburile pornesc tot în folderul rulării (taburile de echipă servesc multe noduri; încrederea codex/agy și zona de scriere a sandbox-ului sunt ale lui și cuprind copia și `_graf`). Cu `izolare: niciuna`, toate nodurile lucrează în folderul rulării, ca înainte de 0.2.27. Izolarea e prudentă (revizia PR #38): nodul paralel rămâne în folderul rulării, cu `izolare_sarita` și motivul în jurnal, când folderul are `.git`, `node_modules`, `.venv` sau `venv`, când verificarea sau brieful folosesc calea absolută a folderului rulării, când `_graf` e chiar folderul rulării sau când acesta trece de 200 MB. De aceea verificările și briefurile folosesc căi relative.
- **Verificarea pe gol (`rulare.verificare_pe_gol: true`), opt-in.** La prima încercare a unui nod cu `verificare` și `iesiri` fără niciun fișier, verificarea rulează o dată înaintea builderului; dacă trece, jurnalul are `verificare_trece_pe_gol`, iar criticii primesc o notă că trebuie să judece ei ieșirile. Costă o verificare în plus pe nod, de aceea e oprită implicit. Garda de eroare repetată (`eroare_repetata`) e mereu activă: două verificări picate la rând cu aceeași ieșire (normalizate doar căile, adresele de memorie, marcajele de timp cu dată și duratele; liniile, contoarele și valorile comparate rămân) trimit nodul la Meta.
- **Obiecția repetată a unui critic** (`obiectie_repetata`) e mereu activă pe nodurile cu `verificare`: când același agent critic respinge a doua oară la rând cu aceeași obiecție (aceleași fișiere și spanuri între backtick-uri), deși verificarea a trecut, un alt critic (nu un builder respins al nodului) dă a doua opinie (`a_doua_opinie`, în `raspunsuri/<nod>.opinie<k>.<nr>.md`) în loc să fie escaladat încă un builder. Dacă aprobă, nodul merge mai departe; dacă o confirmă, obiecția ajunge la builder cu ambele texte; dacă o găsește neîntemeiată, dar vede altă problemă, builderul primește doar problema aceea. O obiecție de securitate nu primește a doua opinie.
- **Sandbox (`rulare.sandbox`).** Implicit agenții pornesc cu flagurile de auto-aprobare din `agenti.yaml`, fără izolare. Cu `sandbox: true`, agenții al căror kind are intrare în secțiunea `sandbox` din `agenti.yaml` (azi codex și toate variantele agy) pornesc izolați: scrierea în afara folderului rulării e refuzată (la codex, `/tmp` rămâne permis). Ceilalți lucrează ca înainte; fiecare e numit în jurnal când pornește (`sandbox_neacoperit`) și în `retro.md`, la „Sandbox”. Cu `sandbox: strict`, un agent fără sandbox nu pornește deloc, nici dacă e numit direct într-un nod sau pus în lanț de Meta-Agent: rămân codex și agy (trei familii de model: OpenAI, Google, Anthropic prin agy), deci criticii din altă familie rămân posibili, dar Meta-Agentul nu mai poate fi Opus din Claude-ul utilizatorului; un nod care cere doar agenți fără sandbox eșuează, cu motivul în jurnal. Taburile de echipă poartă eticheta `<agent> · sandbox` și nu se amestecă cu cele pornite fără sandbox. `graf.py analiza` moștenește opțiunea din `rulare`; la `graf.py auto` se dă cu `--sandbox` sau `--sandbox=strict`. Cu sandbox, `_graf` trebuie să fie în folderul rulării (altfel runner-ul refuză pornirea), iar un tab de echipă izolat nu se refolosește pentru alt folder. Limite: un codex în sandbox nu poate face `git commit` (`.git` e protejat); rețeaua rămâne deschisă (probat: `curl` a răspuns 200 din ambele); un nod care instalează ceva în afara folderului rulării va eșua.
- **Scanerul de secrete** sare peste `__pycache__`, fișierele `.pyc` și binare. Nota de predare către agentul următor arată și ce a produs deja nodul.

## Maker / checker: testele nu se relaxează
- **Teste pe modul.** Testele de acceptare ale unui modul le scrie `teste_<modul>`, înaintea modulului, ca nod `cod` cu `critic: 1`. Implementarea depinde de el, primește fișierele de test în `intrari` și are în `protejat` doar testele modulului (`tests/test_<modul>*`), niciodată `tests/**` sau `src/**` cât rulează noduri paralele. Un singur nod `teste` rămâne corect când există un singur modul, când modulele scriu același fișier sau când testele unui modul execută cod din altul; testele de integrare stau la nodul care consumă, cu `depinde_de` pe modulul consumat. `critic: 2` doar la nodul de teste cu cel mai mare cost al greșelii.
- Scrierea în afara `iesiri`: după verificare și înainte de critici, runner-ul raportează criticilor fișierele modificate în timpul nodului care nu apar în `iesiri` niciunui nod; nu respinge automat.
- Fragmentul unui planner (`graf.py auto`) se verifică înainte de critici; eroarea ajunge la planner ca feedback.
- Dacă builderul atinge un fișier protejat, runner-ul îl restaurează, respinge lucrarea și o escaladează (testat cu agentul fals `test_trisor`).
- Criticii respectă **proporționalitatea**: blochează aprobarea doar pentru ce ar da un rezultat greșit la folosirea reală. Restul trece la observații, după APROBAT. Fără regula asta, plannerul intră în spirală de supra-inginerie: observat pe 22.11, 20+ min pentru un script de 50 de linii.

## Verificare automată
Patru straturi, după poartă și la finalul rulării. Fiecare are o parte deterministă, în runner (nu poate fi convinsă), și una de agent, din afara builderului (cu regula criticilor: alt agent, iar altă familie doar cu `politica.critic_alt_model: false`). Codul e în `scripts/verificare.py` și `scripts/audit.py`.
- **Verificare formală (`formal`).** Implicit la nodurile `cod` cu ieșiri Python sau JS. Se oprește pe nod cu `formal: false`, iar implicitul se oprește cu `rulare.formal: false`. După poartă, verificatorul formal (lanțul `critic`) scrie din cerințe și din `protejat` invarianții, precondițiile și postcondițiile în `_graf/formal/<nod>/proprietati.md`, apoi le codifică în `test_prop_*.py`: cu hypothesis sau z3 dacă există, altfel cu un generator stdlib cu sămânță fixă. Runner-ul le rulează împreună cu analiza statică: `py_compile` și, pentru JS, `node --check` resping o eroare de sintaxă; mypy sau pyright, dacă există, doar raportează (fără configurația proiectului ar respinge cod corect). O proprietate picată respinge lucrarea, iar contraexemplul ajunge în feedback. Proprietățile se îngheață cum le scrie verificatorul (`.inghetat/`, cu hash-urile în jurnal): o proprietate relaxată sau ștearsă de builder e restaurată, iar lucrarea e respinsă; verificatorul scrie o singură dată pe nod; o copie înghețată schimbată și ea e prinsă după hash. Meta le dezgheață doar când schimbă brieful, ieșirile, cerințele sau `protejat`, ori când șterge nodul și îl adaugă din nou. Fără niciun `test_prop_*.py` rezultatul e `formal_fara_proprietati`: trece doar analiza statică, iar auditul îl arată ca avertisment, nu ca dovadă. Proprietățile rulează cu `python -I`, cu folderul de lucru primul pe `sys.path`. Ce unealtă lipsea apare în evenimentul `formal_trecut` (`lipsa`). `graf.py formal <graf.yaml> <nod>` face aceeași verificare.
- **Mutanți (`mutanti`).** Implicit la nodurile `teste_*` și la nodurile `cod` cu teste în `iesiri`, dacă au `verificare`. Runner-ul schimbă câte un operator în ieșirile de cod ale nodului (la `teste_*`, și ale dependențelor lui directe): `+`/`-`, `<`/`<=`, `==`/`!=`, `and`/`or`, `True`/`False`, un `return` scos, o constantă +1. Apoi rulează verificarea nodului pe fiecare mutant, în paralel, în copii temporare. Sub `mutanti: {prag: 0.8, max: 40}`, nodul e respins cu lista supraviețuitorilor (fișier:linie, mutația). Mutanții se sar, cu motivul în jurnal (`mutanti_sariti`), când verificarea folosește calea absolută a rulării, când folderul are `node_modules`, `.venv` sau `venv` sau trece de 200 MB, ori când verificarea pică pe copia nemutată (de exemplu cere `.git`). Un salt apare și ca avertisment în audit. Fișierele atinse printr-o legătură simbolică nu se mută. Un nod de teste fără cod de mutat lasă `mutanti_fara_cod`. Constantele flagurilor fără efect (`exist_ok=`, `flush=`, `encoding=`…) nu se mută; `check=`, `text=` și `capture_output=` se mută. Comanda de verificare rulează de până la `max` ori: efectele ei în afara folderului se repetă. `fisiere: [...]` alege explicit codul mutat. `graf.py mutanti <graf.yaml> <nod>`.
- **Auditul deciziilor.** La final, `_graf/audit.json` și `audit.md` cuprind, în ordine cronologică:
  - fiecare decizie de rutare, cu motivul ei: poziția în lanț, agenții săriți și de ce, preluarea de către Claude, escaladarea, predarea;
  - fiecare poartă: comanda, codul de ieșire, durata și sha256 al ieșirilor;
  - fiecare verdict de critic, cu fișierul lui;
  - diff-urile de plan ale Meta-Agentului;
  - aprobările umane;
  - regulile aplicate.

  `graf.py audit <graf.yaml>` iese cu 1 dacă un nod aprobat nu are start, poartă trecută, critic aprobat sau `critic: 0`, aprobare cu hash-uri, ori dacă un fișier s-a schimbat după aprobare. Un nod din aval poate rescrie un fișier doar dacă îl declară în `iesiri`. **Rularea iese cu 0 doar cu un audit complet.** Auditorul (lanțul `judecata`, alt agent decât builderii; `rulare.auditor: false` îl oprește) citește `audit.md` și scrie anomaliile în `raspunsuri/_audit.md`. Anomaliile apar în retro, dar nu blochează rularea.
- **Responsabilitate.** `_graf/responsabilitate.md` și `.json` conțin, pentru fiecare livrabil:
  - sha256;
  - cine l-a produs: agentul, modelul, furnizorul și plata;
  - cerințele acoperite (`cerinte: [R1, R2]` pe nod, sau id-urile `R<n>` din brief) și dovezile.

  Documentul mai conține licențele dependențelor declarate (necunoscută = semnalată), scanerul de secrete, semnalele GDPR (e-mail, telefon, CNP valid; euristic, nimic nu pleacă din mașină) și declarația de conținut generat de AI (AI Act art. 50). Criticul de sistem îl verifică. `graf.py semneaza <graf.yaml> "<nume sau rol>"` înregistrează acceptarea umană: cine, când și hash-urile acceptate. **Înainte să predai utilizatorului un rezultat de rulare ca livrat, `graf.py responsabilitate <graf.yaml>` trebuie să iasă cu 0**: audit complet și o semnătură care acoperă fișierele de acum. Semnătura o dă omul, nu tu. Responsabilitatea pentru livrare rămâne a omului care semnează. `semnaturi.json` e un fișier simplu din `_graf/`: orice proces cu acces la folder poate scrie o semnătură, deci semnătura dovedește acceptarea doar cât folderul e al omului.

## REGULA DE PREDARE (tokeni epuizați), obligatorie
- Panoul fiecărui agent e citit la fiecare 5 s. Un mesaj nou de tip quota, credits, limit reached, rate limit sau resets in înseamnă „epuizat”. La fel se tratează „blocat” peste 2 min și „tăcut”: 90 s fără să fi fost văzut lucrând (sarcina nu se retrimite niciodată, ca în skill-ul oficial herdr) sau idle fără fișierul gata după un singur ghiont. Un agent tăcut care are deja pe ecran un mesaj de cotă e tot „epuizat”: rămăsese fără tokeni înainte să primească sarcina.
- Agentul e marcat epuizat în `stare_agenti.json` până la ora de reset citită din mesaj (implicit 5 h). **Preia imediat Claude** (secțiunea `preluare` din `agenti.yaml`, hotărâtă de utilizator pe 26.11.2026): Sonnet, apoi Opus; la judecată, planner și analiză, Opus întâi; la Meta-Agent, Opus effort xhigh, apoi Opus. Preia și la nodurile cu `doar: true` (eveniment `preluare_in_afara_listei`). Un critic e alt agent decât builderul (din altă familie doar cu `politica.critic_alt_model: false`); dacă ambii Claude sunt epuizați sau ocupați, preia primul agent disponibil din lanț. Preluarea e tot într-un tab nou, cu `log/<nod>.preluare.N.md` (fișierele modificate, ultimele 80 de linii, „continuă, nu reîncepe”).
- Tot predare e și înlocuirea unui critic prea lent (motivul `lent`, vezi „Verificarea încrucișată”); în `retro.md` apare la „Predări”.
- Predarea nu consumă din `max_iter`. Același Claude preia și după o pornire eșuată (`pornire_esuata`). Un agent ieșit din tabul lui de echipă nu e „căzut”: primește un tab nou, iar Claude preia doar dacă nici acolo nu merge. Un Claude oprit ca lent nu preia critici; criticul lent și lucrarea respinsă urcă pe lanțurile lor (`rapid`, escaladarea), nu pe aici. Dacă nici Claude nu poate, rularea se oprește curat și se reia cu `resume`.
- Regula se aplică și când Claude dispecerizează manual: verifică `stare_agenti.json` înainte și predă imediat, cu context.

## Fișiere
- `agenti.yaml`: agenții de bază, cu flaguri de auto-aprobare și model, plus lanțurile pe tip, ordonate slab → puternic. Aceeași unealtă apare cu mai multe forțe:
  - claude-haiku / claude-sonnet / claude (opus);
  - codex-luna / codex-terra / codex (sol) / codex-astra;
  - agy-flash / agy (neon) / agy-argon / agy-hydrogen / agy-sonnet / agy-opus. Modelele Claude din agy merg pe cota Google, nu pe a ta.
  - `vibe` (Mistral Vibe, plan gratuit) rulează modelul activ din `~/.vibe/config.toml`; pornește ca TUI, prin panou (herdr nu are kind `vibe`). agy pornește prin `herdr agent start`, ca ceilalți.
- `stare_agenti.json`, `modele_descoperite.json`, `echipe.json` (taburile de echipă deschise de runner): scrise de runner (nu intră în git).
- `templates/`: `brief_builder`, `brief_critic` (cu perspectivă și istoric), `brief_sistem`, `brief_meta`, `brief_raspuns`, `brief_formal`, `brief_audit`, `planner_extra`, `analist_{cerinte,tehnic,risc,sinteza}`, regulile `reguli_*` și `graf_exemplu.yaml`.
- Jurnalul `log/evenimente.jsonl` e un lanț de hash-uri (`prev` = SHA-256 al rândului anterior, ancora în `stare.json`): `graf.py lant <graf.yaml>` iese cu 0 dacă e întreg, cu 1 dacă un rând a fost modificat, șters, inserat sau coada tăiată. Jurnalul se citește, nu se editează.
- O rulare stă în `~/Downloads/<sarcina>/` (rezultatul) și `_graf/`: `graf.yaml`, `plan_efectiv.yaml`, `analiza/` (rapoartele, `ANALIZA.md`, `decizii.md` și rularea analizei), `briefs/`, `gata/`, `raspunsuri/`, `log/` (`evenimente.jsonl`, `dialog.md`, `preluare`), `stare.json`, `retro.md`, `formal/<nod>/` (proprietățile), `audit.md`/`.json`, `responsabilitate.md`/`.json` și `semnaturi.json`.
- Fiecare încercare a unui nod are numărul ei în numele fișierelor (`teste.3.md`, `teste.critic0.3.md`): istoria nu se suprascrie la reluare.
- `tests/` (în repo): rulări întregi cu herdr fals, fără cotă. `uv run --no-project --with pytest --with pyyaml python -B -m pytest` din `~/code/superboris` (fără uv: `python3 -m pytest -q`, cu PyYAML și pytest). Orice schimbare în `graf.py` vine cu testul ei.

## Capcane
- Textul dat unui agent nu are voie să conțină mesaje de cotă: runner-ul îl curăță cu `curata()`, altfel apare o predare falsă. Din același motiv, un agent nu se pune să afișeze `stare_agenti.json`.
- Nu se folosește `herdr agent prompt --wait --until idle`: opencode trece în `done`. Runner-ul așteaptă fișierul gata.
- Fără flagurile de auto-aprobare, agenții stau `blocked` și sunt predați după 2 min.
- Runner-ul folosește herdr CLI, nu spațiile din herdr.app. Workspace-ul e `rulare.workspace` din `graf.yaml`, altfel `HERDR_WORKSPACE_ID` al sesiunii, altfel `w16` (boris).
- Pe Windows verificările rulează în Git Bash, iar agenții stau în panouri PowerShell: o comandă se probează în Bash-ul lui Claude Code (e Git Bash) sau cu `graf.py verifica <graf.yaml> <nod>`, care o rulează exact ca runner-ul. Briefurile le spun agenților același lucru.
- `resume` înseamnă „aprob” doar după o oprire cu exit 3. După un eșec sau o întrerupere, un graf încă neaprobat se oprește din nou la aprobare.
