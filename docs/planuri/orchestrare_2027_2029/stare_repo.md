# Starea superboris la d768b6e (v0.2.57)

## Stare plan 28.11

| ID | Stare | Dovadă la commitul analizat | Căutare în cod și control |
|---|---|---|---|
| P1.4 | livrat | Pe arhiva commitului, 37 teste trecute [date: masuratori/teste_r8.txt:3], exit=0 [date: masuratori/teste_r8.txt:4]. Plafoanele de apeluri și minute sunt opționale și validate la inițializare. La 80% se reduce intervenția Meta, iar la epuizare se blochează pornirile noi. [repo: graf/scripts/graf.py:1470] [repo: graf/scripts/graf.py:1539] [repo: graf/scripts/graf.py:1545] [repo: graf/scripts/graf.py:1755] [repo: graf/scripts/graf.py:4631] | `grep -n 'def buget_verifica' graf/scripts/graf.py` |
| P1.5 | parțial | Lanțul critic se calculează retrospectiv. Singura utilizare a funcției este în raportul de ocupare. Dispecerul parcurge nodurile în ordinea din dicționar, verifică dependențele și pornește firele eligibile în acea ordine. Ordinea de obținere a unui tab de către fire poate varia. [repo: graf/scripts/graf.py:1450] [repo: graf/scripts/graf.py:4706] [repo: graf/scripts/graf.py:4619] [repo: graf/scripts/graf.py:4638] | `grep -n 'lant_critic' graf/scripts/graf.py` · `grep -nF 'for nid, n in list(self.noduri.items())' graf/scripts/graf.py` |
| P2.1 | nelivrat | Verificarea livrabilului produce un singur verdict pe această cale. Proba separată pe director gol testează altă proprietate. Lipsește repetarea pe aceeași ieșire pentru detectarea instabilității. [repo: graf/scripts/graf.py:3793] [repo: graf/scripts/graf.py:3713] | `grep -n 'verificare_dubla' graf/scripts` · `grep -n 'def verificare_pe_gol' graf/scripts/graf.py` |
| P2.2 | nelivrat | Aprobarea Meta acoperă schimbări de plan. Lipsește declarația pe nod a țintei externe, a condiției de oprire și a revenirii, cu aprobare înainte de execuție. [repo: graf/scripts/graf.py:1528] | `grep -n 'efect_extern' graf/scripts` · `grep -n 'self.aprobare_meta' graf/scripts/graf.py` |
| P2.3 | nelivrat | După poartă se pot verifica proprietăți și mutanți. Utilitarul nu oferă confruntarea cifrelor dintr-un document cu fișierul sursă. [repo: graf/scripts/verificare.py:610] | `grep -n 'fidelitate_numerica' graf/scripts` · `grep -n 'def dupa_poarta' graf/scripts/verificare.py` |
| P2.4 | nelivrat | Repetarea amprentei închide iterațiile cu o cauză locală. Această ramură nu reverifică dependența aprobată pentru a atribui eșecul amontelui. [repo: graf/scripts/graf.py:3889] [repo: graf/scripts/graf.py:3893] | `grep -nF 'cauza = "amonte"' graf/scripts/graf.py` · `grep -n 'eroare_repetata' graf/scripts/graf.py` |
| P2.5 | nelivrat | Dialogul citește destinatarul și transmite întrebarea ca text liber. Lipsesc tipurile de informație absentă și frecvențele lor în retro. [repo: graf/scripts/graf.py:2826] [repo: graf/scripts/graf.py:2834] | `grep -n 'lipsuri_tipizate' graf/scripts` · `grep -n 'def intreaba' graf/scripts/graf.py` |
| P2.6 | nelivrat | Starea terminală reține cauza eșecului. Lipsește eticheta care ar permite identificarea separată a unui livrabil parțial. [repo: graf/scripts/graf.py:3938] | `grep -n 'deficit_rezidual' graf/scripts` · `grep -nF 'self.trece(nid, "esuat"' graf/scripts/graf.py` |
| P2.7 | nelivrat | Regulile propuse de Meta trec prin deduplicare pe rol. Lipsește filtrul de proveniență care ar împiedica învățarea din sarcinile băncii. [repo: graf/scripts/graf.py:4227] | `grep -n 'scurgere_banca' graf/scripts` · `grep -n 'def regula_meta' graf/scripts/graf.py` |
| P2.8 | nelivrat | Avertismentul de împărțire folosește consumatori cu intrări disjuncte. Un nod cu multe cerințe sau ieșiri nu primește un avertisment doar prin depășirea unui prag numeric. [repo: graf/scripts/graf.py:1167] | `grep -n 'nod_zeu' graf/scripts` · `grep -n 'poate fi împărțit' graf/scripts/graf.py` |

## Măsurători din rulări

- Eșantionul cuprinde 28 de jurnale și 21 de retrospective din 28 de proiecte anterioare. Selecția folosește ora ultimei modificări a fiecărui fișier. [date: masuratori/rezultat.txt:2]
- Doar 5 proiecte au înregistrat evenimente de tură. Cele 235 de ture însumează 979,0 minute de agent. Toate ponderile de timp de mai jos folosesc numai turele observate. [date: masuratori/rezultat.txt:6]
- Pentru 42 de noduri de lucru, mediana este 9,2 minute de agent și maximul 70,5. Fiecare nod cumulează turele proprii și ale rolurilor asociate, inclusiv la reluare. [date: masuratori/rezultat.txt:17]
- La nivel de pornire a runnerului, inclusiv reluări separate, 16 porniri au ture măsurate. Mediana este 25,8 minute de agent, iar maximul 191,4. [date: masuratori/rezultat.txt:18]
- Cumulând pornirile aceluiași proiect, mediana crește la 197,8 minute de agent pe proiect și maximul la 307,5. [date: masuratori/rezultat.txt:72]
- Iterațiilor respinse le revin 165,5 din 979,0 minute de agent (16,9%), conform regulii din retro, care atribuie turele nodului și ale criticilor lui la respingere. [date: masuratori/rezultat.txt:25] [repo: graf/scripts/graf.py:4771]
- Meta a consumat 251,5 minute de agent (25,7%). [date: masuratori/rezultat.txt:32] Dintre 56 de decizii după aprobarea unui nod, 14 au avut lista acțiunilor goală și 13 au cerut o reluare. O decizie poate conține mai multe acțiuni. [date: masuratori/rezultat.txt:30]
- Intervalul dintre startul și decizia Meta după aprobarea unui nod are mediana de 4,5 minute și maximul de 23,6 minute. Însumarea intervalelor paralele nu măsoară întârzierea întregului graf. [date: masuratori/rezultat.txt:33]
- Epuizarea cotei explică 67 din 110 predări (60,9%). [date: masuratori/rezultat.txt:36] Predările pe cotă apar în 11 proiecte. [date: masuratori/rezultat.txt:38]
- Criticii au dat 125 de aprobări și 84 de respingeri din 209 verdicte (40,2% respingeri). [date: masuratori/rezultat.txt:41] Pentru codex, distribuția este de 1 aprobare și 17 respingeri din 18 verdicte. Selecția sarcinilor diferă între agenți. [date: masuratori/rezultat.txt:47]
- În 73 din 84 de respingeri lipsește referința la fișierul verdictului. [date: masuratori/rezultat.txt:50] Dintre cele 21 de retrospective, niciuna nu publică numărătoarea explicită. [date: masuratori/rezultat.txt:73] Rata obiecțiilor efectiv lipsite de dovadă rămâne necunoscută în acest eșantion. Codul stabilește dacă există dovadă examinând verdictul și ieșirile. [repo: graf/scripts/graf.py:3089]
- Din 69 de execuții de poartă jurnalizate cu rezultat și durată, 7 au picat. Durata mediană este de 18,4 secunde. [date: masuratori/rezultat.txt:55]
- Dintre cele 58 de noduri cu durată numerică în tabelul retrospectiv, 8 au depășit o iterație (13,8%). [date: masuratori/rezultat.txt:64] Numai 2 retrospective publică raportul dintre durata rulării și lanțul critic, ambele cu valoarea 2,0. Cauza diferenței cere un experiment de planificare. [date: masuratori/rezultat.txt:67]

## Linia de bază cu un agent

Pe 28.11, codex (`gpt-6.2-sol`) a trecut cele trei sarcini mici la fiecare dintre cele două încercări. Pe sarcinile modulare `tva_py` și `plan_py`, a primit toate briefurile concatenate și a trecut ambele porți în fiecare dintre cele trei replici. [repo: docs/ANALIZA.md:515]

Duratele agentului singur au fost 17–39 s pentru sarcinile mici și 65–80 s pentru cele modulare. [date: masuratori/rezultat.txt:70]

Lipsește măsurarea pereche cu graful. Rămân necunoscute diferențele de calitate dincolo de poartă, defectele prinse exclusiv de fiecare variantă, diferența de timp și consumul comparativ de cotă. Timpii agentului singur nu permit calcularea unei accelerări a grafului.

Banca repetă sarcini și poate dezactiva separat criticul, verificarea formală, mutanții, escaladarea și Meta. Toate aceste variante pornesc runnerul. Lipsește un mod „agent singur” care să apeleze direct același model pe aceeași specificație, cu aceleași intrări și același oracol extern `accept.py`. [repo: graf/scripts/bench.py:38] [repo: graf/scripts/bench.py:70] [repo: graf/scripts/bench.py:121]

Pentru comparație, se alternează variantele pe fiecare sarcină, în directoare curate, cu bugete comparabile și același număr de replici. Se păstrează separat acceptarea, defectele confirmate de oracol, timpul scurs, minutele cumulate de agent, apelurile și epuizările de cotă. Acestea din urmă documentează presiunea asupra abonamentului, fără estimări de tokeni.

## Candidați

### C1 — Adăugarea agentului singur ca martor în bancă

- Ancoră: graf/scripts/bench.py:103 ruleaza
- Problemă: Fiecare variantă existentă pornește graful. Chiar și cu o componentă oprită, măsurarea include dispecerul și costul predărilor. [repo: graf/scripts/bench.py:121]
- Măsură: Pe aceleași sarcini și aceiași mutanți cunoscuți, se compară acceptarea, defectele detectate exclusiv, mediana și dispersia duratelor, apoi minutele de agent pe livrabil acceptat.

### C2 — Prioritate deterministă pentru ramura care întârzie finalul

- Ancoră: graf/scripts/graf.py:4619 self.noduri.items
- Problemă: Când nodurile eligibile concurează pentru taburi, ordinea declarării decide ordinea lansării firelor. Raportul de ocupare calculează lanțul critic abia după execuție. [repo: graf/scripts/graf.py:4619] [repo: graf/scripts/graf.py:4706]
- Măsură: Se permută ordinea declarării într-un graf lat cu durate controlate. Se compară așteptarea până la obținerea tabului pe ramura lungă și durata totală. Un graf îngust servește drept control.

### C3 — Tăierea reviziei Meta de rutină pe clase de sarcini validate

- Ancoră: graf/scripts/graf.py:3908 self.mod_meta
- Problemă: Dependenții așteaptă decizia Meta. După aprobări s-au observat 14 decizii fără acțiuni, dar și 13 decizii cu reluare. Acest amestec cere o probă pe clasă de sarcini înainte de schimbarea implicitului. [date: masuratori/rezultat.txt:30] [repo: graf/scripts/graf.py:3909]
- Măsură: Se compară politicile existente `mereu` și `la_probleme` pe sarcini de aceeași clasă. Se taie revizia de rutină numai în clasele unde scad minutele și întârzierea aval, cu aceeași acceptare și fără pierderea detecției defectelor introduse pentru probă.

### C4 — Verificarea cifrelor la sursă pentru livrabile documentare

- Ancoră: graf/scripts/verificare.py:610 dupa_poarta
- Problemă: Straturile standard de după poartă examinează proprietăți și mutanți ai codului. Pentru documente, autorul porții trebuie să scrie confruntarea valorii, unității și sursei. [repo: graf/scripts/verificare.py:614] [repo: graf/scripts/verificare.py:623]
- Măsură: Se probează un utilitar opțional pe un tabel corect și pe copii cu valoare, unitate sau rând sursă schimbate. Se numără defectele detectate, alarmele pe rotunjiri permise și minutele de revizie evitate.

### C5 — Atribuirea unei erori repetate dependenței care a produs-o

- Ancoră: graf/scripts/graf.py:3889 eroare_repetata
- Problemă: La aceeași amprentă, runnerul închide nodul curent fără a revalida intrarea. În jurnale apare un singur eveniment de eroare repetată, deci beneficiul operațional este încă incert. [repo: graf/scripts/graf.py:3892] [date: masuratori/rezultat.txt:56]
- Măsură: Se introduce pe rând un defect în intrarea amonte și în ieșirea locală. Se verifică atribuirea cauzei, penalizările eronate și apelurile economisite, incluzând timpul reverificării.

### C6 — Protejarea băncii de reguli învățate din propriile sarcini

- Ancoră: graf/scripts/graf.py:1551 max_reguli_meta; graf/scripts/graf.py:4264 propune; graf/scripts/graf.py:4273 reguli_propuse.md
- Problemă: Cele cinci sarcini ale băncii nu setează `max_reguli_meta`, deci rămâne implicit 0. O regulă nouă nu se scrie în șabloane: `propune` o pune în `reguli_propuse.md`, în directorul replicii, și intră în șabloane doar după promovare. [repo: graf/scripts/graf.py:1551] [repo: graf/scripts/graf.py:4264] [repo: graf/scripts/graf.py:4273] Protecția aceasta nu filtrează proveniența. Dacă limita este configurată peste zero, scrierea în șabloane este directă. O propunere promovată din bancă intră la fel, fără o verificare că s-a născut din sarcina băncii.
- Măsură: Pe replici cu aceeași stare inițială se compară două căi rămase. Cu limita 0, propunerea rămâne în directorul replicii până la promovare. Cu limita peste zero, sau după promovarea propunerii, se numără regulile ajunse în șabloane care provin din sarcina băncii. Câștigul este absența lor pe sarcini ținute deoparte.
