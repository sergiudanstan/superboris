# Raport celula delta pick-and-place — ținta 120 ppm

Intrare: `picks.csv` (20 pick-uri, ordinea din fișier, nefiltrate). Place: (0, 0, -420) mm. Limite pe motor: vmax = 800 °/s, amax = 20000 °/s², jmax = 1e+06 °/s³; unghiuri în [-40, 90]°. Cursă verticală: 25 mm deasupra pick-ului și a place-ului.

## Verdict

Verdict 120 ppm: DA

picks_per_min: 134.96

- durata_s (toate pick-urile): 8.89167 s; marjă față de 120 ppm: +12.5%
- pick-uri ≥ 0.5 s (R6): 3 din 20; cel mai lung pick: 0.5139 s
- Verdictul judecă debitul mediu (picks_per_min ≥ 120); takt-ul rigid de 0,5 s pe pick e R6, mai jos.

## Problema reală: 120 ppm medie sau takt rigid de 0,5 s?

- **Debit mediu** (bandă cu buffer sau tracking): DA — 134.96 ppm, marjă +12.5% față de 120 ppm.
- **Takt rigid 0,5 s pe fiecare pick** (bandă sincronă, fără buffer): NU — 3 din 20 pick-uri (15%) depășesc 0,5 s, cu până la 13.9 ms: pick-urile 18, 19, 20.
- Decizia depinde de bandă: cu buffer, celula ține 120 ppm; fără buffer, pick-urile lente rup takt-ul și trebuie mutată o pârghie din tabelul de sensibilitate (jmax, cursa verticală, înălțimea place, mișcare continuă), nu lista de pick-uri sau limitele declarate.

## Strangularea

- Cele 4 mișcări verticale de 25 mm ale fiecărui pick (place→sus, sus→pick, pick→sus, sus→place) pornesc și se opresc din repaus și sunt în regim **pur de jerk (limitat de jmax)**: nici amax, nici vmax nu se ating. Ele ocupă 55.6% din ciclu (4.9464 s din 8.8917 s).
- Transferul deasupra benzii atinge vmax la 3 din 20 pick-uri (18, 19, 20); la pick-urile de margine transferul durează până la 0.1321 s.
- vmax ×1,5 aproape nu ajută: 134.96 → 135.22 ppm (+0.19%), pick maxim 0.5139 → 0.5082 s. jmax ×1,2 dă 142.22 ppm și pick maxim 0.4925 s. Pârghia este jerk-ul (jmax), nu viteza motoarelor.

## Violări

| pick | durata (s) | regula |
|---:|---:|---|
| 18 | 0.5139 | R6 |
| 19 | 0.5139 | R6 |
| 20 | 0.5139 | R6 |

R6 (fiecare pick sub 0,5 s) **nu se poate respecta cu limitele date**: duratele sunt deja de timp minim (profil S pe fiecare mișcare), deci nicio planificare cu aceleași limite, aceeași cursă de 25 mm, aceeași listă și aceleași 6 mișcări oprite în fiecare punct nu coboară sub 0,5 s. Lista de pick-uri, limitele și cursa NU au fost modificate. R6 devine posibilă cu: jmax ×1,2, jmax ×2, cursă verticală 10 mm, place la z = −450, mișcare continuă place→pick→place (2 mișcări) (vezi sensibilitatea).

## R7 — viteza maximă

- Vârful de viteză pe motoare: 800.000, 800.000, 800.000 °/s; vmax = 800 °/s → respectată (mișcări sincronizate: axele mai scurte sunt scalate cu Δ_i/Δ_max).
- Viteza TCP (carteziană) nu are limită dată în sarcină, deci nu se poate verifica.

## Durata pe pick (6 mișcări, s)

| # | x | y | z | place→sus place | sus place→sus pick | sus pick→pick | pick→sus pick | sus pick→sus place | sus place→place | total | R6 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 51.7 | 71.9 | -450 | 0.0611 | 0.0902 | 0.0624 | 0.0624 | 0.0902 | 0.0611 | 0.4272 | ok |
| 2 | 123.6 | 60.5 | -450 | 0.0611 | 0.0970 | 0.0630 | 0.0630 | 0.0970 | 0.0611 | 0.4422 | ok |
| 3 | -80 | 90 | -450 | 0.0611 | 0.0972 | 0.0628 | 0.0628 | 0.0972 | 0.0611 | 0.4420 | ok |
| 4 | -48.6 | -2.3 | -450 | 0.0611 | 0.0804 | 0.0616 | 0.0616 | 0.0804 | 0.0611 | 0.4062 | ok |
| 5 | -41.7 | 18.5 | -450 | 0.0611 | 0.0758 | 0.0617 | 0.0617 | 0.0758 | 0.0611 | 0.3972 | ok |
| 6 | 42.5 | 27.2 | -450 | 0.0611 | 0.0762 | 0.0618 | 0.0618 | 0.0762 | 0.0611 | 0.3982 | ok |
| 7 | 48.1 | -91.8 | -450 | 0.0611 | 0.0948 | 0.0625 | 0.0625 | 0.0948 | 0.0611 | 0.4368 | ok |
| 8 | 9.8 | 57.7 | -450 | 0.0611 | 0.0846 | 0.0615 | 0.0615 | 0.0846 | 0.0611 | 0.4143 | ok |
| 9 | 126.9 | -43.3 | -450 | 0.0611 | 0.1056 | 0.0624 | 0.0624 | 0.1056 | 0.0611 | 0.4580 | ok |
| 10 | -100.8 | 76.5 | -450 | 0.0611 | 0.0954 | 0.0629 | 0.0629 | 0.0954 | 0.0611 | 0.4389 | ok |
| 11 | 178.5 | 53.8 | -450 | 0.0611 | 0.1124 | 0.0633 | 0.0633 | 0.1124 | 0.0611 | 0.4736 | ok |
| 12 | -41.6 | 163.6 | -450 | 0.0611 | 0.1143 | 0.0628 | 0.0628 | 0.1143 | 0.0611 | 0.4763 | ok |
| 13 | 45.5 | 41.6 | -450 | 0.0611 | 0.0809 | 0.0620 | 0.0620 | 0.0809 | 0.0611 | 0.4080 | ok |
| 14 | 34.8 | -78.9 | -450 | 0.0611 | 0.0895 | 0.0623 | 0.0623 | 0.0895 | 0.0611 | 0.4257 | ok |
| 15 | -58.5 | -32.9 | -450 | 0.0611 | 0.0873 | 0.0615 | 0.0615 | 0.0873 | 0.0611 | 0.4197 | ok |
| 16 | -94.5 | 97.6 | -450 | 0.0611 | 0.1004 | 0.0630 | 0.0630 | 0.1004 | 0.0611 | 0.4489 | ok |
| 17 | 112.8 | 47 | -450 | 0.0611 | 0.0944 | 0.0629 | 0.0629 | 0.0944 | 0.0611 | 0.4368 | ok |
| 18 | 239.6 | 87.2 | -450 | 0.0611 | 0.1321 | 0.0637 | 0.0637 | 0.1321 | 0.0611 | 0.5139 | ≥ 0,5 |
| 19 | -195.3 | 163.9 | -450 | 0.0611 | 0.1321 | 0.0637 | 0.0637 | 0.1321 | 0.0611 | 0.5139 | ≥ 0,5 |
| 20 | -44.3 | -251.1 | -450 | 0.0611 | 0.1321 | 0.0637 | 0.0637 | 0.1321 | 0.0611 | 0.5139 | ≥ 0,5 |

## Sensibilitate (aceeași listă de pick-uri, calculată de cod)

| schimbare | ppm | pick maxim (s) | pick-uri ≥ 0,5 s |
|---|---:|---:|---:|
| bază | 134.96 | 0.5139 | 3 |
| jmax ×1,2 | 142.22 | 0.4925 | 0 |
| jmax ×2 | 161.05 | 0.4452 | 0 |
| vmax ×1,5 | 135.22 | 0.5082 | 3 |
| amax ×2 | 135.75 | 0.5070 | 3 |
| cursă verticală 10 mm | 158.85 | 0.4468 | 0 |
| place la z = −450 | 143.47 | 0.4918 | 0 |
| mișcare continuă place→pick→place (2 mișcări) | 307.63 | 0.2626 | 0 |

Fiecare rând schimbă un singur lucru față de bază; rândurile nu descriu celula dată, ci ce ar trebui schimbat la ea.

## Spațiul de lucru

`raport_spatiu.svg`: secțiunea z = -450 mm a spațiului de lucru (puncte accesibile în limitele [-40, 90]° pe o grilă de 10 mm), pick-urile numerotate, cele cu violare R6 în roșu, place marcat.
