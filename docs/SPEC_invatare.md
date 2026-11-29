# Specificația mecanismului de învățare (primul increment)

**Statut.** A doua problemă de cercetare din direcția COS ([Cognitive_Operating_System.md](Cognitive_Operating_System.md),
[COS_Importanta_memoriei.md](COS_Importanta_memoriei.md)): mecanismul de învățare. Acesta e primul increment **bounded**,
executabil: `competente.invata` + memoria negativă structurată, fiecare cu teste care pică fără el
(`graf/tests/test_competente.py`). Nu e încă un Memory Engine complet; e prima verigă deterministă a buclei de învățare.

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

## 6. Limite și pași următori

- `invata` e invocabil (CLI), nu încă auto-declanșat la finalul fiecărei rulări; memoria negativă ajunge la analiști
  după un `invata` pe rulare.
- Abstractizarea principiilor generale (nu doar noduri/metode) și metamemoria (detectorul de lacune) lipsă.
- Generalizarea măsurată (SRL 5), uitarea/corecția guvernată, memoria prospectivă — deschise.
- Memoria negativă nu are încă praguri de expirare/corecție: o lecție veche poate deveni inaplicabilă.