# Experimentul MVP (COS §9): fără memorie / skill-uri statice / COS

**Întrebarea.** Ajută memoria sistemului (skill-uri validate, rulări anterioare, memorie negativă, metamemorie) la o
sarcină nouă, cu același model și aceeași sarcină? COS §9 cere trei brațe și separarea experiențelor de învățare de
setul de evaluare.

## Protocol

| | |
|---|---|
| Învățare | sarcina băncii `plan_py` (modul Python + teste, graful fix al băncii), rulată cu agenți reali; skill-ul `modul-python-cu-teste` extras din ea, validat și promovat într-o bibliotecă izolată a experimentului |
| Evaluare | sarcina băncii `tva_py` (alt modul, aceeași formă: întâi testele, apoi modulul), dată lui `graf.py auto` cu specificația ei; plannerul construiește graful, runner-ul îl execută; judecă poarta ascunsă `accept.py` |
| Brațe | `fara_memorie`: plannerul nu primește nimic; `biblioteca`: doar skill-urile validate potrivite; `cos`: tot ce știe sistemul (metamemorie, rulări, memorie negativă, skill-uri) |
| Separare | memoria vine din `experiment/mem` (`SUPERBORIS_RULARI`, `SUPERBORIS_BIBLIOTECA`), nu din `~/Downloads`; rulările evaluării stau în `experiment/evaluare`, în afara memoriei, deci nu se contaminează între brațe |
| Comanda rulată | `graf.py bench cos --sarcina tva_py --memorie <exp>/mem --critic-plan 1 --dir <exp>/evaluare --istoric <exp>/istoric.jsonl` (`experiment/ruleaza_evaluare.sh`) |
| Cod | copie înghețată a ramurii `cos/pasi-urmatori`, în `~/code/superboris-experiment` |

## Rezultate

Rularea de învățare `plan_py`, consemnată ca v0.2.58 în `invatare.jsonl`, a ieșit cu 0 și a trecut poarta
independentă. Am rulat din nou poarta pe o copie a livrabilelor și pe un folder gol: codurile de ieșire au fost
0, respectiv 1. Skill-ul promovat în biblioteca izolată se validează și generează un graf valid cu două noduri.

Evaluarea `tva_py` este consemnată ca v0.2.59 în `istoric.jsonl`. Câmpul `critic_plan=1` consemnează argumentul
cerut. Runner-ul aplică minimum doi critici pentru un nod `planner`.

| Braț | Minute | Cod runner | Acceptare | Unde s-a oprit |
|---|---:|---:|---|---|
| `fara_memorie` | 19,78 | 2 | eșuată | Niciun planner disponibil după încercările de preluare |
| `biblioteca` | 15,77 | 2 | eșuată | Niciun planner disponibil după încercările de preluare |
| `cos` | 74,63 | 2 | eșuată | Criticul de sistem a aprobat planul revizuit. A lipsit verdictul criticului de corectitudine |

Cele trei brațe s-au oprit la planificare. La reverificare, `accept.py` a ieșit cu 1 în fiecare director deoarece
lipsea `tva.py`. Codul 0 al comenzii `bench cos` confirmă înregistrarea celor trei rezultate. Registrul izolat a
rămas cu zero folosiri ale skill-ului promovat. Proba de reutilizare cere o evaluare care execută graful și trece
poarta independentă.

## Limite

- n = 1 pe braț. Reluarea cere o echipă de planificare și revizie disponibilă în toate brațele, cu aceeași
  configurație. `--repeta N` adaugă repetări după ce brațele ajung la execuție.
- Sarcinile băncii sunt mici: linia de bază din 28.11 (un agent singur) a trecut `tva_py` 3 din 3, deci poarta probabil
  nu separă brațele; diferențele se văd mai degrabă în timp, iterații și agenți.
