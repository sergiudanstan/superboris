Sarcină pe module: modulul `plan.py`, planificarea sarcinilor cu dependențe pe resurse care lucrează pe rând (specificația: `SPEC.md`, copiată în ambele briefuri).
Graful are două noduri, `teste_plan` → `plan`. Poarta `accept.py` compară cu o implementare de referință: un exemplu calculat de mână,
erorile cu mesaj exact, linia de comandă și 300 de grafuri aleatoare cu sămânță fixă (rangul, ordinea la egalitate, resursa eliberată la t).
Linia de bază din 28.11.2026: codex `gpt-6.2-sol` singur, cu toate briefurile concatenate, a trecut poarta 3 din 3 (69–75 s),
deci sarcina nu separă un agent singur de graf; măsoară doar costul grafului pe o sarcină pe care o rezolvă și un agent singur.
