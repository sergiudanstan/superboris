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
| Comanda | `graf.py bench cos --sarcina tva_py --memorie <exp>/mem --dir <exp>/evaluare --istoric <exp>/istoric.jsonl` (`experiment/ruleaza_experiment.sh`) |
| Cod | copie înghețată a ramurii `cos/pasi-urmatori`, în `~/code/superboris-experiment` |

## Rezultate

(completat după rulare)

## Limite

- n = 1 pe braț: experimentul arată că bucla merge cap-coadă (învățare → skill promovat → memorie la planner →
  rezultat judecat de o poartă independentă), nu că memoria ajută statistic. `--repeta N` dă mai multe rulări.
- Sarcinile băncii sunt mici: linia de bază din 28.11 (un agent singur) a trecut `tva_py` 3 din 3, deci poarta probabil
  nu separă brațele; diferențele se văd mai degrabă în timp, iterații și agenți.
