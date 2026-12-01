# Ce a spus Boris Cherny și ce practici stau la baza metodei

Adunat pe 23.11.2026. **Cum a fost verificat:** prin surse secundare care se confirmă între ele și prin fragmente de căutare. Înregistrările video nu au fost transcrise și postările de pe X nu au fost deschise direct, cu o excepție: textul sfatului 13/, lipit de utilizator. Unde o afirmație vine dintr-o singură compilație, scrie asta. Două pagini nu au putut fi citite automat (403): articolul Towards Data Science despre „graph engineering” și articolul The New Stack despre bucle.

## 1. Ce a spus

**Bucle, nu prompturi.** Acquired Unplugged, prezentat de WorkOS, 2 iunie 2026 ([video](https://www.youtube.com/watch?v=RkQQ7WEor7w)); baza de cunoștințe loop-engineering indică aceeași idee și la Sequoia AI Ascent 2026. Cuvintele lui, așa cum le redă [OfficeChai](https://officechai.com/ai/i-now-just-write-loops-to-prompt-claude-code-claude-code-creator-boris-cherny/):

> „Now it's actually leveled up, I think, again, to the next wave of abstraction where I don't prompt Claude anymore. I have loops that are running. They're the ones that are prompting Claude and figuring out what to do. My job is to write loops.”

Cele trei etape pe care le descrie: completare automată în IDE, apoi „five, ten Claudes in parallel” promptați de mână, apoi bucle.

**Verificarea e cea mai importantă** (firul de pe X din 2 ianuarie 2026, sfatul 13/, text integral):

> „A final tip: probably the most important thing to get great results out of Claude Code -- give Claude a way to verify its work. If Claude has that feedback loop, it will 2-3x the quality of the final result. Claude tests every single change I land to claude.ai/code using the Claude Chrome extension. It opens a browser, tests the UI, and iterates until the code works and the UX feels good. Verification looks different for each domain. It might be as simple as running a bash command, or running a test suite, or testing the app in a browser or phone simulator. Make sure to invest in making this rock-solid.”

**Buclele pe care le rulează** (29 martie 2026, din compilația [howborisusesclaudecode.com](https://howborisusesclaudecode.com/)): `/loop 5m /babysit`, `/loop 30m /slack-feedback`, `/loop /post-merge-sweeper`, `/loop 1h /pr-pruner`.

**Fiecare greșeală devine regulă scrisă** (din aceeași compilație): „Every single time Claude makes a mistake, I don't tell it to do it differently. I tell it to write it to the CLAUDE.md, or make a skill, or something.” (8 iunie 2026) și „a rejected PR is a failure of automation” (15 iulie 2026).

**Mulți agenți care decid ce se construiește.** Rezumatul [WorkOS](https://workos.com/blog/boris-cherny-claude-code-acquired-interview-takeaways) vorbește de „hundreds of Claude instances” care citesc GitHub, Slack și X; el spune că azi doar o parte din idei sunt bune.

## 2. Ce nu a spus

| Circulă ca citat al lui | Ce se știe |
|---|---|
| „You're not supposed to write code anymore. You're supposed to build a graph that writes itself.” | Postare virală. Răspunsul lui: „I did not use the word "graph", nor am I talking about graphs in this video. Please don't attribute words to me that I did not say. I do encourage people to watch the video!” ([X](https://x.com/bcherny/status/2083782540570279992)) |
| „I'm not prompting my agents anymore, I'm building graphs and loops so they can build the agents for me.” | [AI Hype Audit](https://schreiergroup.com/hype-audit/head-of-claude-code-graphs-loops/), august 2026: partea cu buclele e reală; „graphs” și „build the agents for me” au fost adăugate. |
| Scara „Prompts → Agents → Loops → Graphs → Agents That Build Agents” | Nu apare în nicio sursă primară sau oficială. E o formulare a comunității. |

„Graph engineering” e o etichetă a comunității din vara lui 2026 pentru tipare pe care Anthropic le publicase deja. Ghidul [DataCamp](https://www.datacamp.com/tutorial/graph-engineering-guide) atribuie scara Prompt → Context → Harness → Loop → Graph unei postări a lui Mike Masson (iulie 2026) și ideea de „flow engineering” lui Itamar Friedman (2024).

Numele skill-ului rămâne. Metoda se sprijină pe ce a spus el despre bucle și verificare și pe practicile de mai jos, nu pe citatele cu „graph”.

## 3. Ce face echipa Claude Code la nivelul „graf”

- **Fluxuri dinamice** (28 mai 2026; [documentație](https://code.claude.com/docs/en/workflows.md)): formă de orchestrator, nu echipă de egali. Pentru fiecare sarcină: implementator → doi verificatori → reparator, până trec verificatorii.
- **„A Harness for Every Task”** (Thariq și Sid Bidasaria, iunie 2026, din compilație): trei moduri de eșec (agentul se oprește prea devreme, autorul se notează singur cu blândețe, scopul se pierde după compactare) și șase tipare, între care verificarea adversarială („The verifier is never the author”) și turneul („comparative judgment is more reliable than absolute scoring”).
- **„Finding Your Unknowns”** (Thariq, 3 iulie 2026, din compilație): ce știi, ce știi că nu știi, ce știe utilizatorul dar n-a spus, ce nu știe nimeni; o trecere de „puncte oarbe”; „Interview me one question at a time about anything ambiguous, prioritize questions where my answer would change the architecture”; planul începe cu deciziile cel mai probabil de schimbat; abaterile se notează pe parcurs.
- **Bune practici oficiale** ([documentație](https://code.claude.com/docs/en/best-practices.md)): „Give Claude something it can run that comes back pass or fail”; „Interview me until you could write the spec, then write it to SPEC.md”; un recenzent cu context proaspăt ajută, un agent care se recenzează singur nu.
- **Bucle în Claude Code**: `/loop` ([sarcini programate](https://code.claude.com/docs/en/scheduled-tasks.md)), `/goal` (condiția de oprire o judecă un model separat, [documentație](https://code.claude.com/docs/en/goal.md)), rutine în cloud, hook-uri `Stop`.
- **Anthropic, „Building effective agents”** ([articol](https://www.anthropic.com/engineering/building-effective-agents)): cinci tipare (înlănțuire, rutare, paralelizare, orchestrator cu lucrători, evaluator cu optimizator) și regula „find the simplest solution possible, and only increasing complexity when needed”. Articolul despre [sistemul de cercetare cu mai mulți agenți](https://www.anthropic.com/engineering/multi-agent-research-system): agenții consumă de vreo 4 ori mai mulți tokeni decât o conversație, sistemele cu mai mulți agenți de vreo 15 ori.
- **Ghiduri de „graph engineering”** ([DataCamp](https://www.datacamp.com/tutorial/graph-engineering-guide), [Analytics Vidhya](https://www.analyticsvidhya.com/blog/2026/07/graph-engineering/)): un nod se justifică doar prin specializare, paralelism sau verificare independentă („If you cannot point at one of them for every node you added, delete the node”); contracte explicite între noduri; un singur proprietar pe câmp; plafon la reîncercări; potrivirea verdictului pe prefix e fragilă.
- **O observație din afară** ([postarea lui Aakash Gupta](https://www.linkedin.com/posts/aagupta_boris-cherny-built-claude-code-he-says-he-share-7484118334272282624-DEmC/)): partea grea e să scrii „gata” înainte să pornească bucla; „arată bine” e o părere, „toți cei 6 concurenți acoperiți, nicio sursă mai veche de 7 zile” e o poartă.

## 4. De la practică la metodă

| Practică | În superboris | Ce lipsește încă |
|---|---|---|
| Dă-i agentului cum să-și verifice lucrul; verificarea diferă pe domenii | `verificare` pe fiecare nod; analiza cere pentru fiecare cerință criteriu și verificare potrivită domeniului; Claude verifică rezultatul final (teste, browser, cadre, pagini) | verificările vizuale le scriu tot agenții: calitatea lor depinde de plan |
| „Gata” scris ca poartă înaintea lucrului; interviu și specificație întâi | faza de analiză (`graf.py analiza`): trei lentile, sinteză, cel mult cinci întrebări cu ipoteză implicită | analiza nu se actualizează singură când cerințele se schimbă pe parcurs |
| Cine verifică nu e autorul | critici din altă familie de model; criticul de sistem din altă familie decât builderii | — |
| Criticul vede istoria, nu doar ultima variantă | criticul primește cererile criticilor dinainte | — |
| Un nod își merită locul | regulă pentru Claude și pentru criticii planului | nu e verificată automat |
| Fiecare greșeală devine regulă; ce nu se folosește se taie | Meta-Agentul scrie reguli în `templates/reguli_*.md`; retro-ul avertizează peste 10 reguli; regulile sunt în git | consolidarea o face Claude de mână |
| Plafonează costul; pornește simplu | `max_iter`, `max_meta` cu rezervă pentru eșecuri, costul Meta în retro, analiză proporțională, `max_apeluri` și `max_minute_agent` (v0.2.44) | tokenii agenților pe abonament nu se văd, deci plafonul e pe apeluri și minute |
| Agenți în paralel, fiecare în copia lui de lucru | noduri paralele în taburi separate | izolare cu `git worktree` pe nod |
| Bucle care rulează singure pe un interval | o rulare e un graf cu sfârșit; urmărirea o face Claude | bucle permanente de tip `/loop … /babysit` peste rulări |

## 5. Surse

Citite: [OfficeChai](https://officechai.com/ai/i-now-just-write-loops-to-prompt-claude-code-claude-code-creator-boris-cherny/) · [WorkOS](https://workos.com/blog/boris-cherny-claude-code-acquired-interview-takeaways) · [relatare aproape cuvânt cu cuvânt a interviului](https://note.com/ai_eng_tech/n/nf59ff466336f?hl=en) · [Pebblous](https://blog.pebblous.ai/blog/loop-engineering/en/) · [AI Hype Audit](https://schreiergroup.com/hype-audit/head-of-claude-code-graphs-loops/) · [baza de cunoștințe loop-engineering](https://github.com/cocodedk/loop-engineering) · [howborisusesclaudecode.com](https://howborisusesclaudecode.com/) · [rico.codes](https://rico.codes/loops-not-prompts) (eseul lui Rico Kahler, nu cuvintele lui Cherny) · [postarea lui Aakash Gupta](https://www.linkedin.com/posts/aagupta_boris-cherny-built-claude-code-he-says-he-share-7484118334272282624-DEmC/) · [DataCamp](https://www.datacamp.com/tutorial/graph-engineering-guide) · [Analytics Vidhya](https://www.analyticsvidhya.com/blog/2026/07/graph-engineering/) · documentația Claude Code și articolele Anthropic legate mai sus.

Din fragmente de căutare, nedeschise: [răspunsul lui Cherny pe X](https://x.com/bcherny/status/2083782540570279992) și postările virale la care răspunde.

Necitite (acces automat refuzat): [Towards Data Science, „Graph Engineering for AI Agents”](https://towardsdatascience.com/graph-engineering-for-ai-agents-from-prompts-and-loops-to-workflows/) · [The New Stack, „loop engineering”](https://thenewstack.io/loop-engineering/).

## 6. Literatura despre orchestrarea agenților (28.11.2026)

30 de articole din 2026–2027 (15 ScienceDirect, 15 MDPI), citite pentru v0.2.44. Planul, verdictele de soliditate și ce s-a luat din fiecare: [PLAN_articole_2026-11-28.md](planuri/PLAN_articole_2026-11-28.md) (fișele pe articol: `~/Downloads/superboris_articole_2026-11-28/fise/`, în afara repo-ului). **Cum a fost verificat:** cele 15 MDPI și 7 ScienceDirect în acces deschis au fost citite integral (CIE fără §3.3–3.5); 8 ScienceDirect fără acces instituțional doar din rezumat, iar nicio schimbare nu se sprijină doar pe ele.

Ce a intrat în v0.2.44 și de unde:

| Schimbare | Sursa principală |
|---|---|
| acoperirea cerințelor în `valideaza`, evaluabilitatea în retro | SafeMachine (Adv. Eng. Informatics, 2027, S147403462601013X); Zhang et al., ISPRS IJGI 15(10) 447 |
| linterul de verificări care trec mereu | IDCA, Informatics 13(12) 206; GEOSANTE BOT, MAKE 8(11) 393 |
| `feedback_ignorat` | Agentic EEG + MCP, Sensors 26(20) 6472 |
| cauza eșecului pe nod | IDCA; Hierarchical MAS for IoT, IoT 7(4) 101 |
| `bench --repeta`, pragul de zgomot | ED-triage-agent (IJMI, 2026, S1386505626003928); compliance-driven agentic RAG (IJIM DI, 2026, S266709682600073X) |
| `bench ablatie` | PublicAgent (Digital Eng., 2026, S2950550X26000488); ARGUS, Computers 15(10) 680 |
| calitatea criticilor ca metrică | IJIM DI (judecătorii LLM variază de la 0,34 la 0,98 pe aceeași metrică); MARS, Future Internet 18(8) 409 |
| bugetul pe apeluri și minute de agent | CARE (Comput. Hum. Behav. Rep., 2026, S2451958826003271); survey Future Internet 18(6) 326 |

Ce confirmă literatura din ce exista deja: verificarea executabilă ca adevăr (PoCForge, ARGUS), arbitrul determinist în locul încrederii raportate de model (IJIM: erorile au încredere peste 0,8), analiza proporțională (GEOSANTE și IJIM: orchestrarea pierde la întrebările simple). Ce nu se ia: protocoale MCP/A2A între agenți, RAG și grafuri de cunoștințe, supervizor LLM pentru rutare, praguri de încredere, scoruri compuse.
