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
| „superboris rapid”, `--rapid`, „mod rapid”, „fast mode” | **modul rapid** (secțiunea de mai jos) |

Analiză proporțională: rulează la orice sarcină de mărimea unui proiect (mai multe livrabile, părți care trebuie să se potrivească, rezultat vizual, lucru de peste o oră) și se sare la sarcinile banale, pur mecanice sau cu un singur livrabil (un document, oricât de lung, un script, o pagină). La un singur livrabil de produs, `graf.yaml` are `livrabil_unic: true`; testele, configurarea lor și documentele metodei nu se numără ca livrabile, iar un `livrabil_unic: false` scris de dispecer peste un astfel de plan e suprascris de runner (vezi skill-ul graf).

## Modul rapid (0.6.4)

E pentru sarcinile de mărimea unei bănci, cu un singur livrabil și cel mult 3 module. Valoarea măsurată a metodei vine din analiză și din porți, nu din graful lat. În A/B-urile din 01.12.2026, superboris a prins capcana R6 de 2 ori din 2, dar a fost de 2–5 ori mai lent decât plan mode. Ținta e cel mult 1,5 ori timpul lui plan mode, cu primul builder în cel mult 8 minute.

1. **Analiza o scrie Claude, fără analiști**, în cel mult 5 minute, în `_graf/analiza/ANALIZA.md`. Conține:
   - starea finală;
   - „Problema reală”;
   - fiecare cerință contradictorie, ambiguă sau imposibilă, cu calculul care o arată;
   - lista DA și lista NU.

   Cât scrie analiza, Claude nu scrie altceva în folderul rulării. Garda e mecanism, nu doar regulă: hook-ul `garda_dispecer.py` (PreToolUse, instalat de `install.sh`) refuză scrierile dispecerului în folderul rulării cât un nod lucrează; scrie în scratchpad.
2. **Planul are cel mult 3 noduri**: testele, implementarea și, dacă e nevoie, integrarea. Opțiunile rulării:
   - `revizie_plan: false`, `critic_final: false`, `meta: la_probleme`;
   - `formal` și `mutanti` doar pe modulul de bază (`formal: false` și `mutanti: false` pe celelalte noduri);
   - `critic: 0` pe nodurile cu poartă probată, iar un singur critic pe ultimul nod, care judecă tot rezultatul față de analiză;
   - `aprobare`, ca în mesaj.
3. **Poarta fiecărui nod** se probează pe o lucrare corectă și pe una greșită dar plauzibilă, înainte de `run`, ca în modul complet.
4. **Încheierea**: `REZUMAT.md` și `graf.py rezumat`, ca în modul complet.

În bancă, o aproximare a lui e strategia `rapid` (`graf.py bench experiment --a lant --b rapid`): ea oprește verificarea formală și mutanții pe toate nodurile. Modul real se măsoară cu `/test-ab --mod rapid`. Devine implicit doar dacă banca arată că trece la fel de des ca modul complet, într-un timp mai scurt.

## Prima verificare

Înainte de pașii de mai jos se citesc familiile și cota lor, adică cota familiei Claude, singura din 0.5.5 (`epuizat_pana` din `graf/stare_agenti.json`; grupul `cota: claude`). Un agent fără cotă e preluat de alt model Claude (`preluare` din `agenti.yaml`). Lanțurile de putere rămân cele din `graf/agenti.yaml`.

## Pașii
0. **herdr.** Încarcă skill-ul `herdr` și verifică `HERDR_ENV`, `herdr status` și integrările agenților, ca în skill-ul graf („Herdr: întâi skill-ul oficial”). În afara herdr nu pornești nimic.
1. **Starea finală și analiza** (pașii de decizie 1 și 2). Scrie în `rulare.succes` o propoziție măsurabilă și, în modul cu aprobare, arat-o utilizatorului („Starea finală: … De acord?”) fără să aștepți răspunsul ca să pornești. Analiza, dacă nu se sare (vezi tabelul și regula de mai sus; dacă se sare, treci la pasul 3 și scrie acolo `graf.yaml` întreg): scrie `~/Downloads/<nume_scurt>/_graf/graf.yaml` cu `rulare: {sarcina, succes, context, revizie_plan: true, aprobare: <true|false>, meta: la_probleme, critic_final: true}` și `noduri: []`. Implicit scrie analiza un singur analist de decizie; `analiza: lentile` pornește echipa de trei lentile. Rulează în fundal `uv run --script ~/.claude/skills/graf/scripts/graf.py analiza <graf.yaml>` (fără uv: `python3 -u …`) și urmărește jurnalul.
   - `context` = ce știi doar tu și ține de sarcină (căi, constrângeri, preferințe). Ajunge la modele din afara mașinii: fără secrete, fără date personale, fără ce e marcat în memorie „nu se publică”.
   - Numele folderului nu conține cuvântul magic.
2. **După analiză.** Citește critic `_graf/analiza/ANALIZA.md`. În modul cu aprobare, pune utilizatorului doar întrebările al căror răspuns schimbă planul; restul devin ipoteze. Scrie răspunsurile, ipotezele și corecturile tale în `_graf/analiza/decizii.md`. Dacă analiza a ieșit cu 2, vezi ce există și decide: o reiei sau continui fără ea.
3. **Investiția, impact/efort și planul** (pașii de decizie 3 și 4). Nodurile pornesc doar din lista DA a analizei; lista NU nu intră în graf; minutele din „## Investiția” merg în `rulare.max_minute_agent`. Citește `templates/planner_extra.md` și `templates/reguli_planner.md` din skill-ul graf. Scrie nodurile în `graf.yaml`: briefuri care citează cerințele (R1…), teste de acceptare din criterii, verificare potrivită domeniului pe fiecare nod, contractele copiate în briefuri, un proprietar pe fișier. Un nod își merită locul doar prin specializare, paralelism care se simte sau verificare independentă.
   - Înainte de execuție, rulează `graf.py valideaza <graf.yaml>` pe planul complet. Repară erorile semnalate și repetă verificarea. În decizii.md consemnează de ce ai ales abordarea, ce ipoteză ar schimba-o și unde se verifică rezultatul integrat.
4. **Rularea.** `uv run --script ~/.claude/skills/graf/scripts/graf.py run <graf.yaml>`, în fundal. Runner-ul deschide singur echipa de taburi în workspace-ul herdr al sesiunii: implicit claude-sonnet și claude; ceilalți agenți Claude din lanț primesc tab doar când ajung la rând. Între sarcini trimite `/clear`; un agent fără comandă (azi doar agenții shell de test) e închis și se naște altul. În sarcină conversația rămâne. Memoria persistentă (episoade, bibliotecă, statistici) se acumulează. Un critic de plan (doi cu `revizie_plan: complet` sau peste 6 noduri, pe agenți diferiți) și Meta-Agentul revizuiesc planul.
5. **Codurile de ieșire.**
   - 3: arată `_graf/plan_efectiv.yaml` și `_graf/graf_propus.md`; după „da”, `graf.py resume <graf.yaml>`.
   - 0: verifică tu rezultatul, după domeniu (teste rulate, pagina deschisă și folosită în Chrome, cadre privite, pagini randate), apoi scrie `REZUMAT.md` (verdictul spune întâi dacă starea finală e atinsă) și raportează doar conținutul lui (forma și `graf.py rezumat` în `graf/SKILL.md`, pasul 6).
   - 2: citește `graf.py status`, jurnalul și răspunsurile criticilor; repară nodul în `graf.yaml` și dă `resume`.

Politică obligatorie: doar abonamente, fără credite API și fără plăți (din 0.5.5 nu mai există nicio excepție: opencode a fost scos din `agenti.yaml`); regulile de securitate NIS2 și GDPR din `templates/reguli_securitate.md`.

Culoarea curcubeu din câmpul de scriere vine din modul din acest folder (`hooks/register.ts`). Se colorează exact ce activează metoda.
