# Cinematica five-bar

Robot paralel plan, cinci bare. Originea este la mijlocul bazei. Motoarele stau în
A1 = (−d/2, 0) și A2 = (+d/2, 0). Unghiurile `q1`, `q2` sunt în radiani, de la axa +x,
în sens trigonometric (CCW), întoarse în intervalul (−π, π]. Un unghi aflat la cel mult
1e-12 de −π se întoarce ca +π.

Cotul brațului i este B_i = A_i + l1·(cos q_i, sin q_i). Efectorul P este la distanța l2
de ambele coate.

`directa(q1, q2, p, ramura=+1)` alege intersecția cercurilor (B1, l2) și (B2, l2).
Ramura +1 pune P la stânga vectorului B1→B2 (produsul vectorial pozitiv), ramura −1 la
dreapta. La tangență cele două ramuri coincid. |B1B2| > 2·l2 + 1e-12 sau coate suprapuse
(|B1B2| < 1e-12) ridică `ValueError`.

`inversa(x, y, p, mod=(+1, -1))` întoarce (q1, q2). Componenta mod_i = +1 pune cotul la
stânga vectorului A_i→P, −1 la dreapta. Modul implicit (+1, −1) ține coatele în afară când
P este deasupra bazei. Dacă brațul are cercuri identice (|P − A_i| ≤ 1e-12 și
|l1 − l2| ≤ 1e-12), cotul se pune pe axa bazei, spre exterior: q1 = π, respectiv q2 = 0,
oricare ar fi mod_i.

`in_spatiu_lucru` este adevărat când, pentru ambele brațe,
|l1 − l2| − 1e-12 ≤ |P − A_i| ≤ l1 + l2 + 1e-12.

`singularitati` întoarce o submulțime din {`serie`, `paralela`}. `serie` (tip 1, al
cinematicii inverse): măcar un braț are A_i, B_i și P coliniare. `paralela` (tip 2, al
cinematicii directe): B1, B2 și P sunt coliniare. Dacă coatele se suprapun, rezultatul
este exact {`paralela`}, fără să se calculeze P.

```python
import math
import fivebar_kin as fk
p = fk.Parametri(0.20, 0.25, 0.35)
x, y = fk.directa(2 * math.pi / 3, math.pi / 3, p, ramura=+1)
print(x, y)
```
