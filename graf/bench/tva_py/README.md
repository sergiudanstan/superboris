Sarcină pe module: modulul `tva.py`, un raport de TVA dintr-un CSV în format românesc (specificația: `SPEC.md`, copiată în ambele briefuri).
Graful are două noduri, `teste_tva` → `tva`. Poarta `accept.py` are alte teste, ascunse: BOM, antet în altă ordine, `;` între ghilimele,
separator de mii, ROUND_HALF_UP (nu rotunjirea bancherului, nu float), stornare, numărul liniei fizice la eroare, ieșirea 2.
Linia de bază din 28.11.2026: codex `gpt-6.2-sol` singur, cu toate briefurile concatenate, a trecut poarta 3 din 3 (65–80 s),
deci sarcina nu separă un agent singur de graf; măsoară doar costul grafului pe o sarcină pe care o rezolvă și un agent singur.
