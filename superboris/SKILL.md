---
name: superboris
description: Cuvânt magic al utilizatorului. Când utilizatorul scrie „superboris” ca atare într-un mesaj care cere o sarcină, se activează metoda completă a skill-ului graf, în care o echipă de analiști scrie întâi analiza, Claude scrie planul din ea, apoi graful de agenți din herdr îl execută. Hook-ul UserPromptSubmit reacționează doar la cuvântul gol (nu între ghilimele, backtick-uri sau paranteze, nu într-o cale ori cu sufix, nu în text generat de sistem) și trimite opțiunile citite din mesaj. Dacă mesajul doar discută metoda, Claude nu pornește nimic. Skill-ul e apelabil și cu /superboris &lt;sarcina&gt;.
---

# superboris

Mesajul cere o sarcină și conține cuvântul magic. Sarcina (mesajul fără cuvântul magic și fără opțiuni) se rulează cu metoda **graf**. Invocă skill-ul `graf` și urmează-l; pașii de mai jos sunt aceiași, pe scurt.

În herdr (`HERDR_ENV=1`), încarcă și skill-ul oficial `herdr` (Skill tool), odată cu `graf`, cum cere pasul „Înainte de orice rulare” din `graf/SKILL.md`: taburile, panourile și agenții se inspectează și se controlează doar după regulile lui. Dacă lipsește, `install.sh` îl scrie cu `herdr --skill`.

## Opțiunile din mesaj
Hook-ul le citește și le trimite împreună cu expresia din care le-a citit. Verifică dacă expresia chiar asta voia să spună. La `/superboris <sarcina>` hook-ul nu rulează: citește tu opțiunile din argumente, după aceleași reguli.

| În mesaj | Înseamnă |
|---|---|
| nimic, `superboris auto …`, `--auto` | oprire pentru aprobarea grafului; analiză proporțională |
| „fără aprobare”, `--fara-aprobare`, „no approval”, „without approval” | fără oprire pentru aprobare (`aprobare: false`) |
| „cu analiză”, `--analiza`, „with analysis” | analiza rulează sigur |
| „fără analiză”, `--fara-analiza`, „no analysis” | analiza se sare |

Analiză proporțională: rulează la orice sarcină de mărimea unui proiect (mai multe livrabile, părți care trebuie să se potrivească, rezultat vizual, lucru de peste o oră) și se sare la sarcinile banale, pur mecanice sau cu un singur livrabil (un document, oricât de lung, un script, o pagină). La un singur livrabil, `graf.yaml` are `livrabil_unic: true` (vezi skill-ul graf).

## Prima verificare

Înainte de pașii de mai jos se citesc familiile și cota lor, în ordinea Claude, Grok, agy (Gemini), Qwen (`epuizat_pana` din `graf/stare_agenti.json`). O familie fără cotă e preluată automat de Claude (`preluare` din `agenti.yaml`), nu de următorul agent extern. Lanțurile de putere rămân cele din `graf/agenti.yaml`.

## Pașii
0. **herdr.** Încarcă skill-ul `herdr` și verifică `HERDR_ENV`, `herdr status` și integrările agenților, ca în skill-ul graf („Herdr: întâi skill-ul oficial”). În afara herdr nu pornești nimic.
1. **Analiza**, dacă nu se sare (vezi tabelul și regula de mai sus; dacă se sare, treci la pasul 3 și scrie acolo `graf.yaml` întreg). Scrie `~/Downloads/<nume_scurt>/_graf/graf.yaml` cu `rulare: {sarcina, context, revizie_plan: true, aprobare: <true|false>, meta: la_probleme, critic_final: true}` și `noduri: []`. Rulează în fundal `uv run --script ~/.claude/skills/graf/scripts/graf.py analiza <graf.yaml>` (fără uv: `python3 -u …`) și urmărește jurnalul.
   - `context` = ce știi doar tu și ține de sarcină (căi, constrângeri, preferințe). Ajunge la modele din afara mașinii: fără secrete, fără date personale, fără ce e marcat în memorie „nu se publică”.
   - Numele folderului nu conține cuvântul magic.
2. **După analiză.** Citește critic `_graf/analiza/ANALIZA.md`. În modul cu aprobare, pune utilizatorului doar întrebările al căror răspuns schimbă planul; restul devin ipoteze. Scrie răspunsurile, ipotezele și corecturile tale în `_graf/analiza/decizii.md`. Dacă analiza a ieșit cu 2, vezi ce există și decide: o reiei sau continui fără ea.
3. **Planul.** Citește `templates/planner_extra.md` și `templates/reguli_planner.md` din skill-ul graf. Scrie nodurile în `graf.yaml`: briefuri care citează cerințele (R1…), teste de acceptare din criterii, verificare potrivită domeniului pe fiecare nod, contractele copiate în briefuri, un proprietar pe fișier. Un nod își merită locul doar prin specializare, paralelism care se simte sau verificare independentă.
   - Înainte de execuție, rulează `graf.py valideaza <graf.yaml>` pe planul complet. Repară erorile semnalate și repetă verificarea. În decizii.md consemnează de ce ai ales abordarea, ce ipoteză ar schimba-o și unde se verifică rezultatul integrat.
4. **Rularea.** `uv run --script ~/.claude/skills/graf/scripts/graf.py run <graf.yaml>`, în fundal. Runner-ul deschide singur echipa de taburi în workspace-ul herdr al sesiunii: implicit claude-sonnet și claude; agenții externi (codex, agy, qwen, grok) primesc tab doar ca rezervă. Între sarcini trimite `/clear` (la codex `/new`); un agent fără comandă e închis și se naște altul. În sarcină conversația rămâne. Memoria persistentă (episoade, bibliotecă, statistici) se acumulează. Doi critici pe agenți diferiți (al doilea din altă familie, cât există) și Meta-Agentul revizuiesc planul.
5. **Codurile de ieșire.**
   - 3: arată `_graf/plan_efectiv.yaml` și `_graf/graf_propus.md`; după „da”, `graf.py resume <graf.yaml>`.
   - 0: verifică tu rezultatul, după domeniu (teste rulate, pagina deschisă și folosită în Chrome, cadre privite, pagini randate), apoi raportează împreună cu retro-ul.
   - 2: citește `graf.py status`, jurnalul și răspunsurile criticilor; repară nodul în `graf.yaml` și dă `resume`.

## Disciplina dispecerului
- **Mărimea întâi.** Înainte de orice tab, Claude clasifică sarcina. O comandă sau o reparație de o linie cu verificare evidentă primește un singur nod cu `livrabil_unic: true`, fără analiști și fără critici de plan; orchestrarea completă rămâne pentru sarcinile cu mai multe componente sau cu risc mare.
- **Context curat la granițe.** Claude citește rezumatele (`ANALIZA.md`, `decizii.md`, `retro.md`, verdictele, `graf.py status`) și jurnalul filtrat pe evenimente, nu jurnalele brute sau rapoartele lentilelor. Briefurile cer constatări scurte: căi, fapte, diff-uri, erori exacte.
- **Bucle mărginite și la Claude.** La exit 2, dacă aceeași poartă pică a doua oară cu aceeași eroare, Claude se oprește din editat și caută cauza, cum face runner-ul cu `eroare_repetata`.

Politică obligatorie: doar abonamente, fără credite API și fără plăți (singura excepție e cea pusă explicit de utilizator în `agenti.yaml`: opencode pe creditele lui DeepSeek); regulile de securitate NIS2 și GDPR din `templates/reguli_securitate.md`.

Culoarea curcubeu din câmpul de scriere vine din modul din acest folder (`hooks/register.ts`). Se colorează exact ce activează metoda.
