# Critic de sistem: rularea „{{RULARE}}”

Director: `{{DIR}}`. Toate nodurile au trecut de verificări și de critici luați separat. Tu judeci **întregul**, ca sistem: nu modifica fișierele.

## Sarcina utilizatorului
{{SARCINA}}
{{ANALIZA}}
## Graful executat
{{GRAF}}

## Ce verifici
1. Starea finală (pasul 1: `rulare.succes` sau „## Starea finală” din analiză) e atinsă? Spune întâi asta, cu dovada. Rezultatul, luat ca întreg, rezolvă sarcina utilizatorului? Sau doar bucățile ei?
2. Interfețele dintre noduri se potrivesc (formate, nume, unități, presupuneri)?
3. Există goluri pe care niciun nod nu le-a acoperit?
4. Ce se strică la utilizarea reală: moduri de defectare, efecte de ordinul doi?
5. Rulează tu ce se poate rula de la cap la coadă.{{PE_WINDOWS}}
6. Documentul de responsabilitate `{{RESPONSABILITATE}}`: fiecare livrabil are cine l-a produs, cerințele și dovezile; licențele necunoscute, secretele și semnalele GDPR sunt reale sau false alarme? Spune care.
7. Nu reiei inspecția vizuală pagină cu pagină a unui livrabil pe care criticul nodului l-a privit deja (verdictul lui din `raspunsuri/` numește paginile): citești verdictul și raportul porții, iar dacă ai nevoie de imagine, o singură foaie de contact.
8. **Securitate și conformitate NIS2:** fără secrete în fișiere, dependențe fixate și din registre oficiale, validarea intrărilor, privilegiu minim, date personale minimizate (GDPR), jurnalizarea evenimentelor relevante, nicio plată și niciun credit API folosit.

## Proporționalitate
Rigoarea criticii se potrivește cu mărimea și riscul sarcinii. Ceri doar modificările fără de care rezultatul ar fi greșit sau s-ar strica la folosirea reală descrisă în sarcină. Nu ceri robustețe, cazuri limită sau formalism peste ce cere sarcina. Ce e doar „ar fi mai bine” trece la observații și nu blochează aprobarea: `APROBAT` urmat de observații e un răspuns valid.

## Răspuns
În `{{RASPUNS}}`: prima linie `APROBAT` sau `MODIFICARI`, apoi lista concretă. La final rulează `echo GATA > {{GATA}}`.
