# Specificația formală a skill-ului

**Statut.** Prima problemă de cercetare din direcția COS ([Cognitive_Operating_System.md](Cognitive_Operating_System.md)):
formalizarea skill-urilor. Aceasta e o specificație **executabilă**: fiecare invariantă și criteriu de acceptare e impus
de cod determinist (`graf/scripts/competente.py`, `graf/scripts/graf.py`) și probat de un test care pică fără el
(`graf/tests/test_competente.py`). Nu e o propunere pur conceptuală și nu o demonstrație de noutate științifică.

## 1. Definiție

Un **skill** e unitatea persistentă de cunoaștere procedurală a sistemului, independentă de model. Formal, un skill e
tuplul:

```
S = ⟨N, V, D, M, G, C, Σ, E, P, σ⟩
```

| Componentă | Nume | Tip / constrângere | Unde stă |
|---|---|---|---|
| N | identitate | `[a-z0-9][a-z0-9-]{1,40}`; = numele folderului = `name` din frontmatter | folder, `SKILL.md` |
| V | versiune | întreg ≥ 0; 0 = candidat, crește monotonic la fiecare promovare | frontmatter `versiune`, registru |
| D | descriere | șir nevid, ≤ 1024 caractere | frontmatter `description` |
| M | metodă | markdown: când se folosește, metoda, cerințe, lecții, exemplu | `SKILL.md` corp |
| G | graf-șablon | graf de noduri fără `agenti`/`doar`; fiecare nod cu `verificare` sau `fara_verificare` | `graf.yaml` |
| C | contract de fișiere | `{intrari: [...], iesiri: [...]}`, derivat din G (§3) | frontmatter `contract`, registru |
| Σ | scheme de conținut | `{fișier: {tip, chei?}}` pentru fișierele de graniță; `tip ∈ {text, json, yaml, binar}` (§3) | frontmatter `scheme`, registru |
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

## 3. Contractul de fișiere și de conținut (C, Σ)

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
(`iesiri` ale unuia = `intrari` ale celuilalt), iar sistemul poate verifica compatibilitatea înainte de rulare (§6).

### Scheme de conținut (Σ)

Peste interfața de fișiere, skill-ul declară opțional `scheme`: pentru fiecare fișier de graniță, un descriptor
`{tip, chei?}`:

- `tip ∈ {text, json, yaml, binar}` — detectat determinist din octeți (`_tip_continut`): json dacă se parsează ca JSON,
  yaml dacă dă un mapping/o listă, text dacă e utf-8, altfel binar.
- `chei` — pentru un mapping json/yaml, cheile de nivel superior (sortate).

La extragere, schemele ieșirilor literale se **inferă din `exemplu/`** (doveada rulării de origine). Validarea impune
(A14): cheile schemei sunt fișiere de graniță, `tip` e valid, iar fiecare ieșire declarată satisface schema pe exemplu
(non-vacu: un exemplu text cu scheme `json` pică). Schemele fac compatibilitatea interfețelor verificabilă la compunere
(§6): consumatorul cere un tip și chei, producătorul trebuie să le garanteze.

E echivalentul funcțional al `input.schema.json` / `output.schema.json` din COS, **la nivel de tip + chei de nivel
superior**. Constrângeri de conținut mai profunde (scheme pe câmpuri, tipuri, intervale) rămân deschise (§9).

Exemplu: nodurile `a` (`iesiri [a.txt]`, `intrari [date.csv]`) și `b` (`iesiri [b.txt]`, `intrari [a.txt]`) dau
`C = {intrari: [date.csv], iesiri: [a.txt, b.txt]}`; dacă `a.txt` e un mapping json cu cheile `x, y`,
`Σ = {a.txt: {tip: json, chei: [x, y]}}`.

## 4. Criterii de acceptare

Un candidat intră în bibliotecă doar dacă trece toate porțile deterministe (listă goală = valid). Fiecare poartă e
non-vacuă: trece pe un exemplu corect și pică pe unul greșit plauzibil. Porțile statice (A1–A9, A14) se evaluează întâi;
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
| A11 | fiecare verificare trece pe `exemplu/`, în starea din momentul nodului ei: fără fișierele produse doar de urmași (o verificare „testele pică fără implementare” trece fără implementare); exemplul are și contextul citit sau protejat de noduri; binarele vin din depozit; versiunile rescrise ulterior vin din instantaneele de la aprobare (`exemplu/.noduri/`) | `valideaza`, `_fisiere_viitoare`, `_pune_binare`, `Rulare.instantaneu_aprobare` | `test_iesirea_rescrisa_de_un_urmas_se_pastreaza_la_aprobare`, `test_verificarea_ruleaza_pe_starea_din_momentul_nodului`, `test_exemplul_include_contextul_pe_care_il_folosesc_verificarile`, `test_binarele_exemplului_stau_in_depozit_nu_in_git` |
| A12 | măcar o verificare pică pe folder gol (non-vacuitate) | `valideaza` | `…` (verificare vidă) |
| A13 | promovarea cere un om (`cine`), nu din agent al runner-ului | `promoveaza` | `test_un_agent_pornit_de_runner_nu_poate_promova` |
| A14 | `scheme` (dacă există): chei = fișiere de graniță, `tip` valid, ieșirile satisfac schema pe exemplu | `valideaza` | `test_schema_care_nu_se_potriveste_cu_exemplul_e_respins`, `test_schema_pentru_un_fisier_care_nu_e_granita_e_respins` |
| A15 | `politica` (dacă există): exact `{buget_minute: întreg > 0, risc: scazut\|mediu\|ridicat}`; extragerea o scrie implicit (2 × durata rulării de origine, minimum 10; risc mediu) | `valideaza`, `_politica_gresita` | `test_politica_skillului_se_aplica_la_compunere` |

## 5. Ciclul de viață și Skill Readiness Level

Stări impuse de cod: `candidat` (extras) → `validat` (promovat de un om) → folosit în rulări compuse → `măsurat`
(statistici). Mapping onest pe SRL-ul din COS (clasificare conceptuală, nu standard consacrat):

| SRL | COS | superboris azi |
|---|---|---|
| 1 Discovered | nevoia identificată | `graf.py lacune`: nevoile recurente fără skill ([SPEC_invatare.md](SPEC_invatare.md) §6.3) |
| 2 Generated | implementare inițială | `competenta` extrage candidatul dintr-o rulare reușită |
| 3 Experimental | funcționează în test | verificările trec pe `exemplu/` |
| 4 Validated | verificări independente | A1–A12 + criticul de sistem al rulării de origine |
| 5 Generalized | probleme noi | `srl` calculat: ≥ 2 reușite pe sarcini noi (noutate lexicală ≥ 0,5), rata ≥ 0,8; proxy lexical, nu semantic (§6.4) |
| 6 Production Ready | criterii operaționale | `srl` calculat: SRL 5 + `politica` validă, media minutelor pe folosire ≤ `buget_minute`, nu e retras; la compunere politica devine `max_minute_agent` și, la risc ridicat, `aprobare` |
| 7 Adaptive | îmbunătățire din experiență | `srl` calculat: SRL 6 + versiunea curentă reușește mai des decât cea dinainte, fiecare cu ≥ 4 folosiri recente (`statistici.recente`, pe versiune) |

Retrogradarea e calculată la fiecare citire (un skill coboară singur când începe să pice). Retragerea: versiunea
curentă cu ≥ 4 folosiri recente și rata de reușită < 0,5 e `retras` și nu se mai compune; o versiune nouă
(`promoveaza`) pornește fără istoric și îl readuce. Retragerea e calculată, nu ștearsă: skill-ul rămâne în bibliotecă.

## 6. Compunerea

`din_competente` (`compune`) construiește o rulare din skill-uri validate: nodurile fiecăruia cu id-ul `<skill>__<nod>`,
dependențele interne rescrise, `rulare.competente` = lista. Invarianți impuse:

- skill necunoscut / nevalidat → refuz;
- fără hash în registru sau `hash ≠ sha_folder(folder)` → refuz (apără de editări după promovare);
- două skill-uri care scriu același fișier → `graf.py valideaza` respinge (coliziune de `iesiri`).

**Dependențe din contracte:** un nod al unui skill consumator care citește (`intrari`) un fișier produs de alt skill
(`iesiri`, potrivit cu `norm`/`suprapuse` din `graf.py`) primește automat o muchie `depinde_de` către nodul producător.
Legătura dintre skill-uri se derivă din interfețe, nu se scrie de mână în plan. Ciclurile și coliziunile rezultate sunt
prinse de `graf.py valideaza` pe graful compus.

**Compatibilitatea interfețelor (C1):** când ambele skill-uri declară scheme pentru fișierul comun, compunerea cere
`_compatibile`: același `tip`, iar `chei` cerute de consumator ⊆ `chei` garantate de producător. O interfață incompatibilă
(text produs vs json cerut, chei lipsă) → refuz cu mesaj. Teste: `test_compunerea_derive_dependenta_din_contracte`,
`test_compunerea_refuza_interfete_incompatibile`, `test_compunerea_accepta_interfete_compatibile_cu_chei_superset`.

**Limite:** schemele se potrivesc pe nume declarate; pentru globuri, inferarea și compatibilitatea de conținut nu se
aplică (lipsește descriptorul). Constrângeri de conținut profunde și compatibilitate la nivel de glob — deschise (§9).

## 7. Registrul

`biblioteca/biblioteca.json`:

```
{ N: { versiune, descriere, stare, contract, scheme,
       statistici: {folosiri, reusite, esuate, minute, notate, ultima},
       istoric: [{versiune, sha256, promovat_de, cand, provenienta}] } }
```

Registru stricat → eroare (nu se suprascrie în tăcere). Scriere sub zăvor între procese; o rulare se notează o singură
dată (cheie `dir|final`, un `resume` pe o rulare încheiată nu o mai numără).

## 8. Decalajul față de skill-package-ul COS

| COS (țintă) | superboris (acum) | Lipsă / direcție |
|---|---|---|
| `manifest.yaml` (identitate, versiune, dependențe) | frontmatter `SKILL.md` + registru | interfața e declarată; dependențele între skill-uri se derivă din contracte la compunere |
| `input.schema.json` / `output.schema.json` | `contract {intrari, iesiri}` + `scheme {tip, chei}` | constrângeri de conținut profunde (câmpuri, tipuri, intervale) lipsă |
| `tools/` `scripts/` | noduri cu `verificare` (comenzi) | nu există pachete de instrumente dedicate per-skill |
| `tests/` benchmark-uri | `exemplu/` + verificări + banca | generalizarea (SRL 5) nedemonstrată sistematic |
| `policies.yaml` | guvernanța din runner (globală) | politici per-skill lipsă |
| `evidence/` | `exemplu/` + `provenienta` + jurnal | dovada validării nu e un artefact structurat separat |
| `performance.json` | `statistici` în registru | echivalent funcțional există |

## 9. Probleme deschise (următoarele incrementuri)

1. **Contract de conținut aprofundat:** scheme pe câmpuri (tipuri, intervale, constrângeri), nu doar `tip` + chei de
   nivel superior; compatibilitate la nivel de glob. (Baza — `tip` + `chei` — e implementată, §3.)
2. **Compunere din contracte — rafinare:** derivarea dependențelor și compatibilitatea `tip`/`chei` sunt implementate
   (§6); lipsesc potrivirea conținutului pe globuri și reconstrucția interfețelor la versiuni noi ale skill-urilor.
3. **Mecanismul de învățare** (a doua problemă de cercetare COS): memoria ca infrastructură centrală
   ([COS_Importanta_memoriei.md](COS_Importanta_memoriei.md)). Primul increment e implementat
   ([SPEC_invatare.md](SPEC_invatare.md)): reflecție structurată, memorie negativă guvernată și consolidare/reutilizare
   deterministă (`invata`); al doilea: învățarea automată la final, metamemoria, detectorul de lacune și generalizarea
   măsurată (SRL 5); al treilea (v0.2.60): corecția și vechimea memoriei negative, asemănarea pe sens (embeddings locale).
   Rămân: abstractizarea principiilor, calibrarea pragurilor pe mai multe date.
4. **Criterii de acceptare operaționale** (a treia problemă): retragerea, politica per skill (buget, risc) și SRL 6–7
   sunt calculate (v0.2.60). Rămân: politici mai bogate (permisiuni, date sensibile), bugete de cost în bani, nu minute.
5. **Detector de lacune:** `graf.py lacune`, pe cuvinte și pe sens; rămâne declanșarea lui automată.
6. **Ieșiri rescrise de urmași:** rezolvat în v0.2.61 pentru rulările noi: runner-ul păstrează la aprobare ieșirile pe care
   le poate rescrie un urmaș (`_graf/instantanee_aprobare/`), iar validarea folosește versiunea nodului. O rulare veche
   (memoriul five-bar, 28.11) nu are instantanee, deci nu trece A11 fără să fie refăcută.