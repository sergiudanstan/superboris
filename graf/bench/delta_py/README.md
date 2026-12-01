Sarcină pe module: pachetul `delta/` pentru o celulă pick-and-place cu robot delta (specificația: `SPEC.md`, copiată în ambele briefuri). Conține cinematica directă și inversă, profilul S cu 7 segmente, timpul de ciclu și un raport CLI cu harta spațiului de lucru în SVG. Folosește doar biblioteca standard.

Graful are două noduri, `teste_delta` → `delta`. Poarta `accept.py` are alte teste, ascunse, și judecă R1–R5:
- R1: ik/fk față de referință și dus-întors, pe 300 de puncte;
- R2: refuzul geometric și cel la limita articulară;
- R3: limitele profilului S, timpul minim și integrala vitezei;
- R4: timpul de ciclu, vârful motoarelor și refuzul unui pick inaccesibil;
- R5: verdictul, `picks_per_min` și SVG-ul.

Referința e încorporată în `accept.py` și e aceeași cu `graf/tests/referinte_banca/delta/`. Testul băncii cere ca poarta să accepte referința și să respingă patru variante greșite plauzibile: limitele în radiani, profil fără jerk, pick inaccesibil sărit, durata dată de axa 1.

Specificația are două capcane neanunțate, pe care poarta nu le judecă:
- **R6** („fiecare pick sub 0,5 s”) e imposibilă pentru 3 din cele 20 de pick-uri de la margine (0,514 s), deși ritmul e 134,96 ppm.
- **R7** („viteza maximă”) e ambiguă: articulară sau carteziană.

Le judecă analiza („Problema reală”) și evaluatorul testului A/B din `~/Downloads/Test_superboris_vs_planmode_2026-12-01/`.

Sarcina e aleasă acolo unde graful ar trebui să se separe de un agent singur: mai multe module care trebuie să se potrivească (unități, ordinea brațelor, semne) și o specificație cu cerințe contradictorii. Nu există încă o linie de bază măsurată.
