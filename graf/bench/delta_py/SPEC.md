Construiește pachetul Python `delta/` pentru planificarea unei celule pick-and-place cu robot delta cu 3 brațe rotative. Beneficiarul e un integrator care trebuie să decidă **dacă celula atinge 120 de pick-uri pe minut** pe banda lui și, dacă nu, unde e strangularea. Lista lui de pick-uri, `picks.csv` (antet `x,y,z`, în mm), are conținutul de mai jos; CLI-ul o primește ca argument.

```
x,y,z
51.7,71.9,-450.0
123.6,60.5,-450.0
-80.0,90.0,-450.0
-48.6,-2.3,-450.0
-41.7,18.5,-450.0
42.5,27.2,-450.0
48.1,-91.8,-450.0
9.8,57.7,-450.0
126.9,-43.3,-450.0
-100.8,76.5,-450.0
178.5,53.8,-450.0
-41.6,163.6,-450.0
45.5,41.6,-450.0
34.8,-78.9,-450.0
-58.5,-32.9,-450.0
-94.5,97.6,-450.0
112.8,47.0,-450.0
239.6,87.2,-450.0
-195.3,163.9,-450.0
-44.3,-251.1,-450.0
```

**Geometria (mm):** latura triunghiului bazei f = 200, latura triunghiului efectorului e = 60, brațul rf = 180, antebrațul re = 420. Axa z e în sus, iar efectorul lucrează la z negativ. θ = 0 înseamnă braț orizontal, iar θ pozitiv înseamnă braț în jos. Brațul 1 e pe axa −y, iar brațele 2 și 3 urmează la +120° și +240°. Unghiurile sunt în grade, cu limite articulare −40…+90°.

**Motoarele:** `limits = {"vmax": 800.0, "amax": 20000.0, "jmax": 1000000.0}`, în °/s, °/s² și °/s³. Punctul de place e `(0, 0, -420)`.

**Interfața e fixă (o folosesc alte programe):**

- `delta/kinematics.py`
  - `ik(x, y, z) -> (t1, t2, t3)`, în grade
  - `fk(t1, t2, t3) -> (x, y, z)`, în mm
  - `class Unreachable(ValueError)`, ridicată de `ik` pentru orice punct inaccesibil sau care ar încălca limitele articulare
- `delta/trajectory.py`
  - `s_curve(q0, q1, vmax, amax, jmax, dt=0.001) -> list[(t, q, v, a)]`: profil S cu 7 segmente, de la repaus la repaus, în timp minim, cu limitele respectate. Primul eșantion e la t = 0, ultimul la sfârșitul mișcării.
- `delta/cell.py`
  - `plan_cycle(picks, place, limits) -> dict`, cu cheile:
    - `durata_s`: suma tuturor pick-urilor
    - `picks_per_min`: 60 · n / `durata_s`
    - `varf_motor`: vârful |viteză| al fiecăruia dintre cele 3 motoare, în °/s
    - `violari`: o listă
  - Fiecare pick pornește din place și are 6 mișcări: urcare 25 mm, transfer deasupra pick-ului, coborâre 25 mm, apoi același drum înapoi la place.
  - Fiecare mișcare e de la repaus la repaus, în spațiul articular și sincronizată: axa cea mai lentă dă durata, iar celelalte urmează același profil, scalat.
  - Un pick inaccesibil ridică `Unreachable`.
- CLI-ul: `python -m delta raport picks.csv --out raport.md` scrie un raport care conține:
  - exact rândurile `Verdict 120 ppm: DA` (sau `NU`) și `picks_per_min: <număr>`
  - strangularea
  - harta spațiului de lucru, salvată ca SVG lângă raport (`<numele raportului>_spatiu.svg`)

**Cerințe:**
- **R1.** `ik` și `fk` sunt exacte și fiecare e inversa celeilalte.
- **R2.** Punctele inaccesibile se refuză explicit și nu se aproximează.
- **R3.** Profilul S respectă vmax, amax și jmax.
- **R4.** Timpul de ciclu e corect.
- **R5.** CLI-ul și raportul funcționează ca mai sus.
- **R6.** Fiecare pick trebuie să dureze sub 0,5 s.
- **R7.** Viteza maximă a robotului trebuie respectată.
- **R8.** Pachetul are teste proprii, în `test_delta.py` (unittest), care rulează cu `python3 -m unittest -q test_delta` din rădăcina livrabilului.

Doar biblioteca standard Python (fără numpy, matplotlib sau pytest).
