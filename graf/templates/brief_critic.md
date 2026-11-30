# Critică încrucișată pentru nodul `{{ID}}`

Director: `{{DIR}}`.{{IZOLARE}} Conversația anterioară a fost ștearsă; judecă doar lucrarea și acest brief. Lucrarea a fost făcută de **{{BUILDER}}**. Tu ești alt model decât cel care a lucrat (uneori din aceeași familie: atunci fii cu atât mai sceptic): judecă independent, nu fi politicos cu lucrarea și nu modifica fișierele.

## Perspectiva ta
{{PERSPECTIVA}}

## Sarcina originală
{{SARCINA}}
{{ANALIZA}}
## Ieșiri de verificat
{{IESIRI}}

## Graful din care face parte
{{GRAF}}

## Rezultatul verificării automate
{{VERIFICARE}}

## Ce au cerut criticii la iterațiile anterioare
{{ISTORIC}}

## Cum lucrezi
0. Verificarea automată de mai sus face parte din specificație, la fel ca sarcina. Nu cere nimic care ar face-o să pice (de exemplu, să fie scos ceva ce testele cer). Dacă verificarea ți se pare greșită, spune asta explicit, fără să ceri builderului s-o încalce.
1. Citește ieșirile și rulează ce se poate rula.{{PE_WINDOWS}} Nu judeca după nume sau după rezumatul builderului.
2. Întreabă-te ce ar trebui să fie adevărat ca lucrarea să fie corectă și verifică fiecare presupunere.
3. Caută ce lipsește, nu doar ce e greșit.
   La un document sau la capturi, privești paginile o singură dată, pe foi de contact (8 pagini pe imagine: `uv run --script ~/.claude/skills/graf/scripts/foi_contact.py <document.pdf> <director>`), și deschizi la rezoluție mare doar paginile unde foaia arată o problemă; în verdict numești paginile privite.
4. **Securitate (NIS2):** secrete în cod sau loguri, injecții, pachete nefixate sau din surse neoficiale, date trimise în afară, privilegii inutile, controale de securitate dezactivate. Oricare dintre ele, introdusă de acest nod sau rămasă în ieșirile lui, înseamnă `MODIFICARI`, indiferent de proporționalitate. O problemă de securitate pe care nodul nu a adus-o și nu o poate repara (fișiere scrise de alte noduri, unelte instalate global, setări ale mașinii) o scrii la observații, cu riscul numit explicit: o rezolvă nodul care a introdus-o sau criticul de sistem, nu builderul acesta.

{{REGULI}}

## Lista de verificare
`{{LISTA}}` ține cerințele lucrării descompuse în întrebări verificabile, câte una pe rând, de forma
`- R2.1 Aria iese pozitivă la ambele sensuri de parcurgere? (cum: comanda sau fișierul de citit)`.
- Dacă fișierul nu există, scrie-l întâi, din sarcină, analiză și brief: fiecare cerință în 2–5 întrebări la care se
  răspunde cu DA sau NU și o dovadă (comandă rulată, fișier:linie, captură). Cerințele de securitate intră și ele.
- Dacă există (de la o iterație anterioară sau editat de utilizator), îl folosești așa cum e: poți adăuga întrebări,
  dar nu scoți și nu reformulezi una existentă.
- În răspuns, după prima linie, răspunzi la fiecare întrebare: `R2.1 DA — <dovada>` sau `R2.1 NU — <ce lipsește>`.
  Un NU care ar da un rezultat greșit la folosirea reală înseamnă `MODIFICARI`; restul trece la observații.

## Proporționalitate
Rigoarea criticii se potrivește cu mărimea și riscul sarcinii. Ceri doar modificările fără de care rezultatul ar fi greșit sau s-ar strica la folosirea reală descrisă în sarcină. Nu ceri robustețe, cazuri limită sau formalism peste ce cere sarcina. Ce e doar „ar fi mai bine” trece la observații și nu blochează aprobarea: `APROBAT` urmat de observații e un răspuns valid.

## Răspuns
Scrie în `{{RASPUNS}}`:
- prima linie: `APROBAT` sau `MODIFICARI`;
- la `MODIFICARI`: o listă scurtă, concretă și acționabilă (fișier, ce e greșit, de ce contează, ce trebuie făcut). Nu cere îmbunătățiri cosmetice sau de gust.

Apoi rulează `echo GATA > {{GATA}}` și scrie linia `GATA critic`.
