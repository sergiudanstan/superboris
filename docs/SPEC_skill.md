# Specificația formală a skill-ului

**Statut.** Prima problemă de cercetare din direcția COS ([Cognitive_Operating_System.md](Cognitive_Operating_System.md)):
formalizarea skill-urilor. Aceasta e o specificație **executabilă**: fiecare invariantă și criteriu de acceptare e impus
de cod determinist (`graf/scripts/competente.py`, `graf/scripts/graf.py`) și probat de un test care pică fără el
(`graf/tests/test_competente.py`). Nu e o propunere pur conceptuală și nu o demonstrație de noutate științifică.

## 1. Definiție

Un **skill** e unitatea persistentă de cunoaștere procedurală a sistemului, independentă de model. Formal, un skill e
tuplul:

```
S = ⟨N, V, D, M, G, C, E, P, σ⟩
```

| Componentă | Nume | Tip / constrângere | Unde stă |
|---|---|---|---|
| N | identitate | `[a-z0-9][a-z0-9-]{1,40}`; = numele folderului = `name` din frontmatter | folder, `SKILL.md` |
| V | versiune | întreg ≥ 0; 0 = candidat, crește monotonic la fiecare promovare | frontmatter `versiune`, registru |
| D | descriere | șir nevid, ≤ 1024 caractere | frontmatter `description` |
| M | metodă | markdown: când se folosește, metoda, cerințe, lecții, exemplu | `SKILL.md` corp |
| G | graf-șablon | graf de noduri fără `agenti`/`doar`; fiecare nod cu `verificare` sau `fara_verificare` | `graf.yaml` |
| C | contract de fișiere | `{intrari: [...], iesiri: [...]}`, derivat din G (§3) | frontmatter `contract`, registru |
| E | evidență | livrabilele rulării de origine (≤ 2 MB, fără legături simbolice) | `exemplu/` |
| P | proveniență | `{rulare, dir (cu ~), final, jurnal (ancora hash)}`; la promovare `promovat_de`, `cand` | frontmatter `provenienta`, registru `istoric` |
| σ | semnătură | HMAC-SHA256 peste hash-ul conținutului (injectiv, cu bitul de execuție); cheia în afara rulării | `.semnatura` (doar la candidat, nu în bibliotecă) |

Identitatea unui skill e `(N, V, hash-ul conținutului)`. Hash-ul (`sha_folder`) și semnătura îl fac verificabil și
transferabil: aceleași competențe pot fi mutate între mașini și modele fără să-și piardă identitatea. Modelele se
înlocuiesc, agenții se recreează; `S` rămâne.

## 2. Independența de model

`G` nu conține `agenti` sau `doar` (`CAMPURI_AGENT`). Rutarea alege agenții la rulare, din lanțurile `agenti.yaml`.
Un skill care numește un model e respins static (A5). Aceasta e condiția necesară pentru teza COS: valoarea stă în `S`,
nu în modelul folosit.

## 3. Contractul de fișiere (C)

Contractul e interfața skill-ului, derivată determinist din graf — funcție pură `contract_graf`, fără disc:

```
iesiri(S)  = sortat( ⋃_{n ∈ G} iesiri(n) )
intrari(S) = sortat( { f ∈ ⋃_{n ∈ G} intrari(n) : f ∉ iesiri(S) } )
```

- `iesiri` = tot ce scrie skill-ul (uniunea `iesiri` ale nodurilor).
- `intrari` = ce cere din afară (contextul rulării sau alt skill); ce e produs în interior nu e intrare externă.

Declarațiile se normalizează ca `lista` din `graf.py` (șir = un fișier; listă = mai multe), se sortează și se deduplică.
Globurile rămân în forma declarată; potrivirea lor (suprapunere, acoperire) se face la compunere și rulare, nu în
contract.

**Invariantă:** `C = contract_graf(G)`. Validarea o impune (A7): un contract lipsă sau care nu mai corespunde grafului
respinge candidatul. Prinde drift-ul dintre interfața declarată și execuție — o editare a grafului fără actualizarea
contractului.

**De ce:** contractul face skill-ul compozabil fără să-i citească metoda. Două skill-uri se pot lega prin interfețe
(`iesiri` ale unuia = `intrari` ale celuilalt), iar sistemul poate verifica compatibilitatea înainte de rulare. E pasul
de la „șablon de graf” la „competență cu interfață” — echivalentul funcțional al `input.schema.json` / `output.schema.json`
din COS, **la nivel de fișier**. Contractul de conținut (tipuri, scheme) e o problemă deschisă (§9).

Exemplu: nodurile `a` (`iesiri [a.txt]`, `intrari [date.csv]`) și `b` (`iesiri [b.txt]`, `intrari [a.txt]`) dau
`C = {intrari: [date.csv], iesiri: [a.txt, b.txt]}`.

## 4. Criterii de acceptare

Un candidat intră în bibliotecă doar dacă trece toate porțile deterministe (listă goală = valid). Fiecare poartă e
non-vacuă: trece pe un exemplu corect și pică pe unul greșit plauzibil. Porțile statice (A1–A9) se evaluează întâi;
un candidat respins static nu-și rulează comenzile (A10–A12) — codul venit din afară nu rulează înainte de a fi citit
și semnat.

| # | Predicat | Cod | Test (în `graf/tests/test_competente.py`) |
|---|---|---|---|
| A1 | `SKILL.md` există, frontmatter YAML valid | `valideaza` | `test_ciclul_complet_al_unui_skill` |
| A2 | `name` = folder, `nume_valid` | `valideaza` | `test_candidatul_gresit…` (nume schimbat) |
| A3 | `description` nevid, ≤ 1024 | `valideaza` | frontmatter |
| A4 | `graf.yaml` citibil, cu noduri | `valideaza` | `test_candidatul_gresit…` |
| A5 | niciun nod cu `agenti`/`doar` | `valideaza` | `…` (legat de model) |
| A6 | fiecare nod: `verificare` sau `fara_verificare` | `valideaza` | `…` (fără verificare) |
| A7 | `contract` prezent și = `contract_graf(G)` | `valideaza` | `test_candidatul_fara_contract_e_respins`, `test_contractul_care_nu_mai_corespunde_grafului_e_respins` |
| A8 | fără secrete / date personale în orice fișier | `valideaza` → `refuz_date_personale` | `…` (date personale) |
| A9 | `graf.py valideaza` acceptă șablonul | `valideaza` (subproces) | `test_candidatul_gresit…` |
| A10 | comenzile rulează doar pentru candidat semnat sau `--ruleaza-comenzi`; niciodată din agent al runner-ului | `valideaza`, `semnat` | `test_candidatul_din_afara_unei_rulari…`, `test_un_agent_pornit_de_runner_nu_ruleaza…` |
| A11 | fiecare verificare trece pe `exemplu/` | `valideaza` | `…` (verificare care pică) |
| A12 | măcar o verificare pică pe folder gol (non-vacuitate) | `valideaza` | `…` (verificare vidă) |
| A13 | promovarea cere un om (`cine`), nu din agent al runner-ului | `promoveaza` | `test_un_agent_pornit_de_runner_nu_poate_promova` |

## 5. Ciclul de viață și Skill Readiness Level

Stări impuse de cod: `candidat` (extras) → `validat` (promovat de un om) → folosit în rulări compuse → `măsurat`
(statistici). Mapping onest pe SRL-ul din COS (clasificare conceptuală, nu standard consacrat):

| SRL | COS | superboris azi |
|---|---|---|
| 1 Discovered | nevoia identificată | lipsește detectorul automat de lacune (roadmap v0.4) |
| 2 Generated | implementare inițială | `competenta` extrage candidatul dintr-o rulare reușită |
| 3 Experimental | funcționează în test | verificările trec pe `exemplu/` |
| 4 Validated | verificări independente | A1–A12 + criticul de sistem al rulării de origine |
| 5 Generalized | probleme noi | parțial: compunerea și banca măsoară; generalizarea pe sarcini noi nu e încă dovedită sistematic |
| 6 Production Ready | criterii operaționale | nu e impus (lipsesc politici per-skill, bugete de siguranță dedicate) |
| 7 Adaptive | îmbunătățire din experiență | nu e impus (optimizer / retirement lipsă; statisticile se acumulează, dar nu retrag skill-uri) |

Retrogradarea / retragerea (regresii SRL) nu e implementată: un skill promovat rămâne până la o versiune nouă;
statisticilor le lipsesc praguri de retragere. Problemă deschisă (§9).

## 6. Compunerea

`din_competente` (`compune`) construiește o rulare din skill-uri validate: nodurile fiecăruia cu id-ul `<skill>__<nod>`,
dependențele interne rescrise, `rulare.competente` = lista. Invarianți impuse:

- skill necunoscut / nevalidat → refuz;
- fără hash în registru sau `hash ≠ sha_folder(folder)` → refuz (apără de editări după promovare);
- două skill-uri care scriu același fișier → `graf.py valideaza` respinge (coliziune de `iesiri`).

**Limită actuală:** compunerea alătură subgrafurile; legăturile între skill-uri (`iesiri` ale unuia → `intrari` ale
altuia) nu se derivă încă automat din contracte. Contractul (§3) e baza pentru această derivare — următorul increment.

## 7. Registrul

`biblioteca/biblioteca.json`:

```
{ N: { versiune, descriere, stare, contract,
       statistici: {folosiri, reusite, esuate, minute, notate, ultima},
       istoric: [{versiune, sha256, promovat_de, cand, provenienta}] } }
```

Registru stricat → eroare (nu se suprascrie în tăcere). Scriere sub zăvor între procese; o rulare se notează o singură
dată (cheie `dir|final`, un `resume` pe o rulare încheiată nu o mai numără).

## 8. Decalajul față de skill-package-ul COS

| COS (țintă) | superboris (acum) | Lipsă / direcție |
|---|---|---|
| `manifest.yaml` (identitate, versiune, dependențe) | frontmatter `SKILL.md` + registru | contractul adaugă interfața; dependențele explicite între skill-uri lipsă |
| `input.schema.json` / `output.schema.json` | `contract {intrari, iesiri}` (nivel fișier) | contractul de conținut (tipuri, scheme) nu există |
| `tools/` `scripts/` | noduri cu `verificare` (comenzi) | nu există pachete de instrumente dedicate per-skill |
| `tests/` benchmark-uri | `exemplu/` + verificări + banca | generalizarea (SRL 5) nedemonstrată sistematic |
| `policies.yaml` | guvernanța din runner (globală) | politici per-skill lipsă |
| `evidence/` | `exemplu/` + `provenienta` + jurnal | dovada validării nu e un artefact structurat separat |
| `performance.json` | `statistici` în registru | echivalent funcțional există |

## 9. Probleme deschise (următoarele incrementuri)

1. **Contract de conținut:** scheme ale fișierelor (tipuri, constrângeri), nu doar nume — echivalentul real al
   `input/output.schema.json`.
2. **Compunere din contracte:** derivarea automată a dependențelor între skill-uri și verificarea compatibilității
   interfețelor înainte de rulare.
3. **Mecanismul de învățare** (a doua problemă de cercetare COS): cum se consolidează experiența în skill-uri noi
   (gap detector, synthesizer, consolidator) și cum se măsoară generalizarea (SRL 5).
4. **Criterii de acceptare operaționale** (a treia problemă): praguri de retragere / regresie, politici per-skill,
   bugete de siguranță (SRL 6–7).
5. **Detector de lacune:** identificarea automată a competențelor lipsă (roadmap v0.4).