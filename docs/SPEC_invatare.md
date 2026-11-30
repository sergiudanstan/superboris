# Specificația mecanismului de învățare

**Statut.** A doua problemă de cercetare din direcția COS ([Cognitive_Operating_System.md](Cognitive_Operating_System.md),
[COS_Importanta_memoriei.md](COS_Importanta_memoriei.md)): mecanismul de învățare. Acesta e primul increment **bounded**,
executabil: `competente.invata` + memoria negativă structurată, fiecare cu teste care pică fără el
(`graf/tests/test_competente.py`). Al doilea increment (§6) adaugă învățarea automată la finalul rulării, metamemoria,
detectorul de lacune și generalizarea măsurată (SRL 5). Nu e încă un Memory Engine complet.

## 1. Bucla de învățare, primul pas

COS: experiență → reflecție → abstractizare → memorie procedurală → skill validat. Incrementul acoperă **reflecția
structurată** și **decizia** (consolidare / reutilizare / memorie negativă), determinist, din faptele stării rulării —
nu din interpretarea unui model. Abstractizarea profundă (principii generale) și generalizarea măsurată rămân deschise (§6).

## 2. Reflecția (`reflectie`)

Din starea unei rulări: nodurile aprobate → `{id, metoda (brief), verificare}`; nodurile eșuate/blocate →
`{id, metoda, cauza}`; contextul sarcinii; proveniența (`rulare`, `dir` cu `~`, ancora de jurnal). Fapte, nu interpretare.

## 3. Memoria negativă

- **Stocare:** `negative.jsonl` append-only lângă bibliotecă (`negative_fisier`). O linie = o reflecție cu noduri eșuate.
- **`noteaza_negativa(ref)`:** scrie doar dacă există metode invalidate; fapte din stare, cu proveniență.
- **`negative(sarcina, k)`:** interogare după asemănarea sarcinii (≥ `PRAG_ASEMANARE`); rândurile stricate se sar.
- **`text_negative(neg, g)`:** secțiunea de brief „Ce nu a funcționat (memorie negativă)", cu garda de secrete/date
  personale a lui graf. Integrată în `context_competente` — analiștii o primesc lângă memoria episodică și bibliotecă.
- **Principiu** (documentul memoriei §5): reține metoda, condițiile și cauza; evită repetarea în aceleași condiții, dar
  nu interzice definitiv o metodă — o diferență de context poate face lecția inaplicabilă.

## 4. Decizia de învățare (`invata`)

Pe o rulare încheiată (succes = toate nodurile aprobate + rulare încheiată, ca în `conditii_extragere`):

| Ramură | Condiție | Efect |
|---|---|---|
| `negativa` | nu toate nodurile aprobate / neîncheiată | notează memoria negativă structurată |
| `reutilizare` | reușită + un skill existent se potrivește sarcinii | întărește reutilizarea, nu duplică |
| `consolidare` | reușită nouă + eligibilă (`conditii_extragere`) | propune un skill candidat (`extrage`, nume determinist din sarcină) |
| `consolidare_neeligibila` | reușită nouă dar neeligibilă | întoarce motivele |

Promovarea rămâne a omului (guvernanță): `invata` propune, nu promovează. CLI: `graf.py invata <graf.yaml>`.

## 5. Guvernanță

- Fapte din jurnal/stare, nu halucinații: memoria negativă se scrie din statusul/cauza nodurilor, cu proveniență și
  ancoră de jurnal.
- Garda de secrete/date personale la briefuri (ca memoria episodică).
- Consolidarea nu ocolește porțile de acceptare ale skill-ului (A1–A14, [SPEC_skill.md](SPEC_skill.md)): candidatul
  propus trece prin aceeași validare și promovare umană.
- Memoria se guvernează la fel de riguros ca execuția (documentul memoriei §7): altfel o halucinație temporară devine
  eroare permanentă.

## 6. Al doilea increment: învățarea automată, metamemoria, generalizarea măsurată

Cerut de utilizatoare („cu toți”: cei trei pași următori din primul increment). Fiecare are teste care pică fără el.

### 6.1 Învățarea pornește singură la finalul rulării

Runner-ul (`Rulare.run`, după `noteaza_rulare`) apelează `invata(R, g, automat=True)` și scrie evenimentul `invatare`
în jurnal; retro-ul are secțiunea `## Învățare`. Efectele laterale sunt limitate deliberat:

| Rezultat | Automat (runner) | Manual (`graf.py invata`) |
|---|---|---|
| eșec | scrie memoria negativă | la fel |
| reușită acoperită de un skill | `reutilizare` (doar înregistrat) | la fel |
| reușită nouă, eligibilă | `consolidare_propusa`: numele și comanda, **niciun fișier scris** | scrie candidatul (`extrage`) |

- `rulare.memorie: false` oprește și scrierea, nu doar citirea memoriei: un proiect izolat nu lasă urme în alte proiecte.
- Analiza (`_graf/analiza/`) e consultativă: nu învață din ea.
- O eroare în învățare se notează (`invatare_omisa`) și nu schimbă rezultatul rulării.
- Idempotență: o înregistrare negativă are cheia `dir|final`; un `resume` pe o rulare încheiată nu o mai scrie (sub zăvorul
  bibliotecii, ca statisticile).
- `negative.jsonl` stă lângă bibliotecă, deci în rădăcina repo-ului; e în `.gitignore` (are sarcini și căi din proiecte).

### 6.2 Metamemoria: ce știe sistemul despre o sarcină

`metamemorie(sarcina)` răspunde la „ce știu, ce nu știu și câtă încredere am” din fapte (registru, rulări, memoria
negativă), fără model:

| Stare | Condiție | Trebuie învățat? |
|---|---|---|
| `acoperit` | un skill validat se potrivește și nu pică des | nu: compune-l |
| `fragil` | skill validat cu ≥ 2 folosiri și rata de reușită < `PRAG_INCREDERE` (0,5) | da |
| `neconsolidat` | fără skill, dar rulări asemănătoare reușite | nu, dar e candidat de consolidare |
| `lacuna` | fără skill și nicio rulare asemănătoare reușită | da |

`incredere` = rata de reușită a skill-ului sau, fără skill, a rulărilor asemănătoare. Analiștii primesc secțiunea
„Metamemorie” în brief (`context_competente`) doar când există o experiență cu sarcina; altfel brieful rămâne gol, ca
înainte. CLI: `graf.py lacune "<sarcina>"`.

### 6.3 Detectorul de lacune (SRL 1, Discovered)

`lacune()` grupează rulările de sub rădăcini după asemănarea sarcinii (≥ `PRAG_GRUP` = 0,3, mai strict decât regăsirea)
și raportează nevoile care revin (≥ 2 rulări) fără un skill care să le acopere:

- `consolidare`: au reușit, dar metoda nu e skill. Propunerea e `graf.py invata` pe cea mai recentă reușită.
- `competenta_lipsa`: n-au reușit niciodată. Arată cauzele; propunerea e o analiză nouă sau decizia omului, nu un skill.

CLI: `graf.py lacune`. Detectorul doar propune; promovarea rămâne a omului.

### 6.4 Generalizarea măsurată (SRL 5)

La finalul unei rulări compuse, `noteaza_rulare` măsoară `noutate`: fracția din cuvintele sarcinii care lipsesc din
sarcinile de origine ale skill-urilor compuse (din `graf.yaml` în bibliotecă). Peste `PRAG_NOUTATE` (0,5), folosirea
contează și ca folosire pe o sarcină nouă (`noi_folosiri`, `noi_reusite`). O rulare compusă lăsată cu sarcina implicită
are noutatea 0, deci nu dovedește generalizarea.

`srl(x)` se calculează din registru la fiecare citire, nu se declară: 4 pentru orice skill promovat, 5 după ≥ `MIN_SRL5`
(2) reușite pe sarcini noi cu rata ≥ `PRAG_SRL5` (0,8) pe ele. Un skill care începe să pice pe sarcini noi coboară singur
la 4: e prima retrogradare SRL impusă de cod. `graf.py biblioteca` arată coloanele SRL și „pe sarcini noi”.

## 7. Al treilea increment (v0.2.60): corecția memoriei și asemănarea pe sens

### 7.1 Corecția și vechimea memoriei negative

- **Corecție, nu ștergere.** O reușită adaugă, pentru fiecare lecție dintr-o sarcină asemănătoare (≥ `PRAG_GRUP`) a
  cărei metodă eșuată seamănă cu una care acum a reușit (≥ `PRAG_METODA` = 0,5), un rând de corecție append-only
  (`{"corectie": <cheia lecției>, "noduri": [...], "de": <proveniența reușitei>}`). `negative()` nu mai întoarce metodele
  corectate; lecția rămâne în fișier, cu tot istoricul. O metodă diferită în aceeași sarcină nu corectează lecția.
- **Vechime.** Ponderea unei lecții = asemănare × 0,5^(zile / 90). La 90 de zile cântărește jumătate; când ponderea
  scade sub `PRAG_ASEMANARE`, lecția nu mai intră în brief. Ordinea în brief e după pondere.

### 7.2 Asemănarea pe sens

`asemanare(a, b)` = max(lexicală, pe sens). Cea pe sens folosește embeddings locale (fastembed, modelul multilingv
`paraphrase-multilingual-MiniLM-L12-v2`, rulează pe mașină), cu cosinusul adus pe scara lexicală (0,5 → 0, 0,95 → 1).
Calibrarea e pe cele 25 de sarcini reale din 29.11.2026: rulările five-bar între ele au cosinus 0,66–0,82 (lexical
0,04–0,21), perechile fără legătură în jur de 0,26. Fără fastembed sau offline la prima descărcare, rămâne cea lexicală;
testele o opresc, ca să fie deterministe. `fastembed` e în dependențele `graf.py`: prima rulare îl instalează (uv) și,
la prima asemănare, descarcă modelul (aproximativ 220 MB, în cache-ul local); pe o mașină nouă fără rețea, `uv run --script`
nu poate rezolva dependența, deci prima rulare cere rețea. `noutate` folosește și sensul: o parafrază a sarcinii de origine nu e nouă.

## 8. Limite și pași următori

- Pragurile (0,5 / 0,3 / 0,5 / 2 / 0,8, cosinusul 0,5–0,95, 90 de zile) sunt alese pe puține date; calibrarea cere mai
  multe rulări reale.
- Abstractizarea principiilor generale (nu doar noduri/metode) lipsește.
- Memoria prospectivă rămâne deschisă.
- Experimentul MVP ([EXPERIMENT_MVP.md](EXPERIMENT_MVP.md)) are n mic: arată că bucla merge cap-coadă, nu că memoria
  ajută statistic.
