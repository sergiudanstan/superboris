# Biblioteca de competențe

Skill-urile construite de superboris din rulări reușite, validate determinist și promovate de un om
(`graf.py promoveaza <candidat> "<cine>"`). Fiecare skill are folderul lui: `SKILL.md` (metoda, cerințele, lecțiile;
`versiune`, `provenienta`, `contract` de fișiere `intrari`/`iesiri` și `scheme` de conținut în frontmatter), `graf.yaml`
(șablonul, independent de model) și `exemplu/` (livrabilele și contextul pe care trec verificările; binarele stau în
depozitul local `~/.superboris/exemple`, adresate după sha256 din `exemplu.binare.json`, nu în git). `biblioteca.json` ține versiunile, istoricul promovărilor și statisticile de folosire.

Biblioteca e patrimoniul sistemului: modelele se schimbă, agenții se recreează, competențele validate rămân.
Nu se editează de mână: un skill nou sau o versiune nouă intră doar prin `graf.py promoveaza`, după
`graf.py valideaza_competenta`. Ciclul complet: `graf/SKILL.md`, secțiunea „Competențe”; specificația formală: `docs/SPEC_skill.md`.
