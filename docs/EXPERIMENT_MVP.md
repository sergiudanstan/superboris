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
| Comanda rulată | `graf.py bench cos --sarcina tva_py --memorie <exp>/mem --dir <exp>/evaluare --istoric <exp>/istoric.jsonl` (`experiment/ruleaza_evaluare.sh`) |
| Cod | copie înghețată a ramurii `cos/pasi-urmatori`, în `~/code/superboris-experiment` |

## Rezultate

Rularea de învățare `plan_py`, consemnată ca v0.2.58 în `invatare.jsonl`, a ieșit cu 0 și a trecut poarta
independentă. Am rulat din nou poarta pe o copie a livrabilelor și pe un folder gol: codurile de ieșire au fost
0, respectiv 1. Skill-ul promovat în biblioteca izolată se validează și generează un graf valid cu două noduri.

### Evaluarea din 29.11 (v0.2.59)

Înregistrată atunci în `istoric.jsonl`, cu `critic_plan=1` doar ca argument cerut. Runner-ul aplică oricum
minimum doi critici pe un nod `planner`.

| Braț | Minute | Cod runner | Acceptare | Unde s-a oprit |
|---|---:|---:|---|---|
| `fara_memorie` | 19,78 | 2 | eșuată | Niciun planner disponibil după încercările de preluare |
| `biblioteca` | 15,77 | 2 | eșuată | Niciun planner disponibil după încercările de preluare |
| `cos` | 74,63 | 2 | eșuată | Criticul de sistem a aprobat planul revizuit. A lipsit verdictul criticului de corectitudine |

### Evaluarea din 30.11, 10:23–11:13 (doi critici pe plan)

Reluarea din `experiment/ruleaza_evaluare.sh`, după resetul cotei Codex. `istoric.jsonl` are cele trei rânduri
cu `critic_plan=2` și `accept=false`. Comanda `bench cos` a ieșit cu 0: a înregistrat brațele. Fiecare runner a
ieșit cu 2. La reverificare, `accept.py` a ieșit cu 1 în fiecare director: lipsește `tva.py`.

| Braț | Minute | Cod runner | Acceptare | Unde s-a oprit |
|---|---:|---:|---|---|
| `fara_memorie` | 46,15 | 2 | eșuată | Planul a trecut poarta `valideaza` de șase ori. Criticul de corectitudine l-a aprobat; criticul de sistem (Codex) l-a respins de fiecare dată pe goluri din specificație: ghilimele neînchise în CSV, `ROUND_HALF_UP` față de `HALF_EVEN`, precizia la sume mari. După a treia respingere lanțul de planneri s-a terminat. Meta a dezghețat planul; bucla a continuat până la limita de 5 ore a lui Claude (reset 15:00) și până la cota lui Codex. Vibe, luat la urmă, a tăcut. |
| `biblioteca` | 1,90 | 2 | eșuată | Claude era deja epuizat până la 15:00. Niciun planner nu a pornit. Meta a căzut pe vibe, care a tăcut. |
| `cos` | 1,87 | 2 | eșuată | Aceleași condiții ca `biblioteca`: niciun planner, meta pe vibe, tăcere. |

Întrebarea experimentului rămâne fără răspuns. `biblioteca` și `cos` nu au primit un planner, deci memoria nu a
avut ce ajuta. `fara_memorie` a ajuns cel mai departe și tot la plan s-a oprit, pe respingeri reale ale
criticului de sistem, apoi pe cotă. Registrul izolat nu a înregistrat o folosire a skill-ului promovat într-un
graf executat. Proba de reutilizare cere o evaluare care trece poarta independentă.

## Limite

- n = 1 pe braț. Reluarea cere o echipă de planificare și revizie disponibilă în toate brațele, cu aceeași
  configurație. `--repeta N` adaugă repetări după ce brațele ajung la execuție.
- Sarcinile băncii sunt mici: linia de bază din 28.11 (un agent singur) a trecut `tva_py` 3 din 3, deci poarta probabil
  nu separă brațele; diferențele se văd mai degrabă în timp, iterații și agenți.
