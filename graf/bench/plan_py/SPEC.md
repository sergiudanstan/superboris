Modulul `plan.py` (doar biblioteca standard) planifică sarcini cu dependențe pe resurse care lucrează pe rând.

API:
- `planifica(sarcini) -> list[dict]`;
- linie de comandă: `python3 plan.py <intrare.json>` citește lista de sarcini și scrie pe stdout JSON-ul
  `{"plan": <lista din planifica>, "durata_totala": <cel mai mare sfârșit, 0 la lista goală>}` și iese cu 0.

Intrarea e o listă de dicționare `{"id": str, "durata": int, "depinde": [id, ...], "resursa": str}`.

Validarea, în ordinea asta, fiecare la primul caz întâlnit în ordinea listei; ridică `ValueError` cu mesajul exact:
1. `id duplicat: X`;
2. `durata invalida: X` dacă `durata` nu e int strict pozitiv (`True`, `2.0` și `"3"` sunt invalide);
3. `dependenta necunoscuta: X -> Y` (Y e prima dependență necunoscută a lui X, în ordinea din `depinde`);
4. `ciclu: A, B, C`: id-urile tuturor sarcinilor care nu pot porni niciodată (cele rămase după eliminarea topologică
   repetată a sarcinilor fără dependențe rămase), sortate crescător, despărțite de `, `.
În linia de comandă, la `ValueError`: mesajul pe stderr, nimic pe stdout, cod de ieșire 2.

Planificarea, în timp întreg, de la 0:
- prioritatea unei sarcini e `rang = durata + max(rang al sarcinilor care depind direct de ea)`, sau `durata` dacă nu
  depinde nimic de ea;
- o sarcină e gata la momentul t dacă toate dependențele ei s-au terminat la cel mult t și nu a pornit încă;
- o resursă rulează o singură sarcină odată; o resursă eliberată la t e liberă la t;
- la fiecare moment t, sarcinile gata se iau în ordinea: rang descrescător, apoi durata descrescătoare, apoi id crescător;
  fiecare pornește la t dacă resursa ei e liberă la t (o sarcină a cărei resursă e ocupată așteaptă, iar următoarele
  din ordine își încearcă resursa lor);
- următorul moment considerat e cel mai mic sfârșit de sarcină mai mare decât t.

Ieșirea: câte un `{"id", "start", "sfarsit", "resursa"}` pe sarcină (`sfarsit = start + durata`), sortate după start,
apoi după id.
