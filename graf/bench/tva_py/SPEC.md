Modulul `tva.py` (doar biblioteca standard) calculează un raport de TVA dintr-un fișier CSV.

API:
- `raport(cale) -> dict`: citește fișierul și întoarce raportul;
- linie de comandă: `python3 tva.py <fisier.csv>` scrie raportul pe stdout ca JSON
  (`json.dumps(r, ensure_ascii=False, sort_keys=True, indent=2)`) și iese cu 0.

Intrarea:
- UTF-8, cu sau fără BOM; separatorul de câmpuri e `;`; câmpurile pot fi între ghilimele duble și pot conține `;`.
- Prima linie e antetul, cu exact coloanele `produs`, `cantitate`, `pret_unitar`, `cota`, în orice ordine.
- Liniile goale sau doar cu spații se ignoră oriunde apar.
- Numerele sunt în format românesc: virgulă zecimală și, opțional, punct ca separator de mii (`1.234,5`, `12`, `-3`, `0,75`).
  `cantitate` poate fi negativă (stornare).
- `cota` e unul dintre textele `21`, `11`, `0` (procente). Orice altceva e eroare.

Calculul, pe fiecare linie, cu `decimal.Decimal` (niciodată float):
- `baza = cantitate × pret_unitar`, rotunjită la 2 zecimale cu ROUND_HALF_UP (jumătatea se rotunjește departe de zero:
  0,005 → 0,01 și −0,005 → −0,01);
- `tva = baza_rotunjită × cota / 100`, rotunjită la fel.
Totalurile sunt sume de valori deja rotunjite.

Raportul:
```
{"cote": {"<cota>": {"baza": "...", "tva": "..."}, ...},   # doar cotele care apar în fișier
 "total": {"baza": "...", "tva": "...", "de_plata": "..."}}  # de_plata = baza + tva
```
Toate sumele sunt texte cu exact două zecimale, punct zecimal, fără separator de mii (`"1234.50"`, `"0.00"`, `"-12.30"`).
Un fișier fără nicio linie de date dă `{"cote": {}, "total": {"baza": "0.00", "tva": "0.00", "de_plata": "0.00"}}`.

Erori:
- orice linie invalidă (număr de câmpuri greșit, număr ilizibil, cotă necunoscută) ridică `ValueError` cu mesajul care
  începe cu `linia N:`, unde N e numărul liniei fizice din fișier (antetul e linia 1; liniile goale se numără și ele);
- antet greșit (coloană lipsă, în plus sau repetată): `ValueError` cu mesajul care începe cu `linia 1:`;
- în linia de comandă, la `ValueError`: mesajul pe stderr, nimic pe stdout, cod de ieșire 2.
