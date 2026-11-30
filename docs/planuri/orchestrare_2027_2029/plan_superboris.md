# Plan superboris după corpusul 2026

Ancora de cod este commitul d768b6e. Propunerile pleacă din măsurătorile din `masuratori/rezultat.txt` și din teza verificată în `SINTEZA.md`. Nu adaugă un agent și nu adaugă o poartă fără o condiție de tăiere sau fără un martor. Tăierea unei componente care nu mișcă măsura are temei în corpus: „removing it entirely leaves accuracy unchanged” [algorithms-19-00607, p. 1]. Unde starea ținută în cod schimbă succesul, martorul rămâne dator: Success@5 de 25,0% și 32,5% [applsci-16-10747, p. 1].

## Costul grafului față de un agent

Graful, pe jurnalele prinse de agregator, a adunat 979,0 minute de agent în 235 de ture [date: masuratori/rezultat.txt:6].

Meta a luat 251,5 din aceleași 979,0 minute [date: masuratori/rezultat.txt:32]. Iterațiile respinse au luat 165,5 din 979,0 minute [date: masuratori/rezultat.txt:25].

Agentul singur, măsurat în afara băncii, a trecut poarta în 17–39 s pe sarcinile mici și în 65–80 s pe cele modulare [date: masuratori/rezultat.txt:70].

Perechea lipsește. `bench` repetă sarcini și poate opri câte o componentă, dar fiecare replică pornește runnerul, nu un agent singur pe aceeași specificație și același oracol.

Până la măsura pereche nu se spune că graful e mai scump sau mai sigur decât agentul singur. Se știe că minutele, predările și revizia Meta există, iar linia de bază cu un agent nu e încă un mod al băncii.

## Stare P1.4, P1.5, P2.x

Stările sunt cele din `stare_repo.md`, secțiunea planului din 28.11, la același commit.

| ID | Stare | Ce rămâne de făcut |
|---|---|---|
| P1.4 | livrat | Plafoanele de apeluri și de minute există. Nu se rescriu. |
| P1.5 | parțial | Lanțul critic se calculează după execuție. Lansarea încă urmează dicționarul. |
| P2.1 | nelivrat | Lipsește repetarea pe aceeași ieșire. |
| P2.2 | nelivrat | Lipsește declarația, pe nod, a efectului extern. |
| P2.3 | nelivrat | Lipsește confruntarea cifrei din document cu fișierul sursă. |
| P2.4 | nelivrat | Eroarea repetată nu se atribuie dependenței. |
| P2.5 | nelivrat | Întrebarea către om nu are tipuri de lipsă. |
| P2.6 | nelivrat | Livrabilul parțial nu are etichetă proprie. |
| P2.7 | nelivrat | Regulile învățate nu au filtru de proveniență. |
| P2.8 | nelivrat | Nodul cu prea multe intrări sau ieșiri nu are prag. |

## Respinse

Nu intră în lucru, pentru că nici măsurătorile, nici corpusul nu le cer: langgraph, temporal, rabbitmq, broker, vector, rag, embedding, fine-tuning, lora, a2a, acp, capability token, încredere raportată, router inteligent, memorie semantică, .env, api key, supervizor llm, llm decide rutarea.

## Ordinea de lucru

0.2.58 taie revizia Meta de rutină doar pe clasele unde `bench compara` păstrează acceptarea și prinde defectul de probă.

0.2.59 adaugă martorul agent singur în `bench` și publică perechea: acceptare, defecte prinse doar de o variantă, timp scurs, minute de agent, epuizări de cotă.

0.2.60 corectează marcajul de cotă, ca un avertisment de apropiere să nu scoată un agent sănătos din rotație.

În 2027, după ce perechea există: filtrul de proveniență la promovarea regulilor, apoi lansarea după restul de lanț, nu după ordinea din dicționar. Fiecare intră în versiunea ei și se măsoară înainte de următoarea.

### P1 — Tăierea reviziei Meta de rutină

- Tip: tăiere
- Ancoră: graf/scripts/graf.py:3908 self.mod_meta
- Problemă: După un nod aprobat sunt 56 de decizii, dintre care 14 fără acțiuni și 13 cu reluare [date: masuratori/rezultat.txt:30]. Dependenții așteaptă și când lista de acțiuni e goală.
- Schimbare: Pe clasele unde politica `la_probleme` păstrează acceptarea și prinde defectul introdus pentru probă, revizia de rutină nu mai pornește. `mereu` rămâne selectabil.
- Test de acceptare: bench compara
- Cost: o replică de bancă pe o clasă deja acceptată
- Risc: o reluare care chiar repara ceva nu mai pleacă singură; proba o arată ca defect ratat
- De ce nu dublează: P1.4 a livrat plafoanele de apeluri în 0.2.57; aici se taie o revizie, nu se adaugă un plafon
- Orizont: acum

### P2 — Martorul agent singur în bancă

- Tip: simplificare
- Ancoră: graf/scripts/bench.py:38 COMPONENTE
- Problemă: Lista de componente oprite nu conține agentul singur, deci fiecare ablație pornește runnerul. Linia de 17–39 s stă în afara băncii [date: masuratori/rezultat.txt:70].
- Schimbare: Un martor apelează același model, pe aceeași specificație și pe același oracol, fără dispecer și fără predare.
- Test de acceptare: bench compara
- Cost: replicile deja folosite de bancă, plus martorul
- Risc: martorul primește un brief mai scurt decât graful și comparația nu mai e pereche
- De ce nu dublează: 0.2.47 a măsurat agentul singur în afara băncii; P1.5 nu acoperă martorul
- Orizont: acum

### P3 — Avertismentul de apropiere nu e cotă epuizată

- Ancoră: graf/scripts/graf.py:104 QUOTA_RE
- Problemă: Tiparul care recunoaște limita prinde și formularea de apropiere „resets in”. Un agent care încă răspunde poate fi scos din rotație.
- Schimbare: Avertismentul de apropiere nu scrie data de epuizare. Limita efectivă rămâne în același tipar.
- Test de acceptare: pytest graf/tests/test_cota_si_taburi.py
- Cost: un test de regresie, fără o rulare de graf
- Risc: un mesaj nou, de limită reală, nu se potrivește și agentul rămâne în rotație până tace
- De ce nu dublează: P1.4 tratează plafonul intern de buget, nu textul furnizorului, iar 0.2.57 lasă tiparul neschimbat
- Orizont: acum

### P4 — Proveniența înainte de promovarea unei reguli

- Ancoră: graf/scripts/graf.py:1551 max_reguli_meta
- Problemă: La doza implicită, regula nouă ajunge într-un fișier al replicii și intră în șabloane abia după promovare. Promovarea nu întreabă dacă regula a fost învățată pe o sarcină de bancă.
- Schimbare: Promovarea cere o etichetă de proveniență. O regulă ieșită din sarcina băncii nu se promovează.
- Test de acceptare: pytest graf/tests/test_invatare_graf.py
- Cost: testul existent, extins cu un caz de bancă
- Risc: o regulă bună, etichetată greșit ca sarcină de bancă, rămâne în așteptare
- De ce nu dublează: P2.7 este nelivrat; 0.2.57 deduplică pe rol și nu filtrează proveniența
- Orizont: 2027

### P5 — Lansare după restul de lanț, nu după dicționar

- Ancoră: graf/scripts/graf.py:4619 self.noduri.items
- Problemă: Firele eligibile pornesc în ordinea dicționarului. Lanțul critic se calculează după ce rularea s-a terminat, deci nu decide cine ia tabul.
- Schimbare: Când mai multe noduri cer un tab, pornește întâi ramura cu restul cel mai lung. Ordinea aleasă se scrie în jurnal.
- Test de acceptare: bench compara
- Cost: un graf lat de probă, cu durate controlate, și un graf îngust ca martor
- Risc: restul estimat e greșit și întârzie o ramură scurtă care ar fi deblocat mai mult
- De ce nu dublează: P1.5 a lăsat calculul retrospectiv, parțial, în 0.2.57; prioritatea la pornire nu e acolo
- Orizont: 2027

### P6 — Rutarea comună nu se scrie fără oprire

- Ancoră: graf/scripts/graf.py:1663 _rutare_meta
- Problemă: O decizie care scrie lanțul în starea comună a agenților schimbă rulările viitoare, fără oprirea prin care trece schimbarea de plan.
- Schimbare: Scrierea lanțului comun fie trece prin aceeași oprire ca planul, fie Meta nu o mai face.
- Test de acceptare: pytest graf/tests/test_aprobare_meta.py
- Cost: un test pe starea comună, fără o rulare nouă de sarcină
- Risc: o corecție urgentă de lanț așteaptă omul și un nod stă fără agent
- De ce nu dublează: P2.2 este nelivrat și privește efectul extern al unui nod, nu starea comună; 0.2.57 nu pune oprirea pe scrierea aceasta
- Orizont: acum
