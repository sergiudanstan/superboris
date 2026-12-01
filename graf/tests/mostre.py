"""Rapoarte de analiză valide, în formatul cerut de `graf.py verifica_analiza`.
Le scrie agentul fals din teste și tot ele sunt probele „corecte” pentru verificator."""

CERINTE = """# Cerințe — calculator

## Scop
Un modul Python care adună două numere, pentru exercițiile de laborator.
## Problema reală
Cererea e problema reală: modulul lipsește și e cerut direct.

## Livrabile
- `calc.py` cu funcția `add`
- `test_calc.py`

## Cerințe
### R1 — add întoarce suma
- Prioritate: obligatoriu
- Criteriu: add(2, 3) == 5 și add(-1, 1) == 0
- Verificare: suită de teste: `python3 -m pytest -q test_calc.py | tail -1` arată „passed”
- Sursă: utilizator

### R2 — mesaj clar la intrări greșite
- Prioritate: dorit
- Criteriu: add("a", 1) ridică TypeError cu numele argumentului
- Verificare: test dedicat în `test_calc.py`
- Sursă: dedus (un modul de laborator primește des intrări greșite)

## Nefuncționale
Python 3, fără dependențe în afara bibliotecii standard.

## În afara scopului
Interfață grafică, alte operații.

## Spus și dedus
Spus: „adună două numere”. Dedus: numere reale, nu doar întregi.

## Întrebări deschise
### Q1 — Trebuie acceptate și șiruri numerice, de tipul "2"?
- Ipoteză implicită: nu, doar int și float
- Schimbă: validarea intrărilor și două teste
"""

TEHNIC = """# Analiză tehnică — calculator

## Existent
Directorul de lucru e gol (`ls -la` arată doar `_graf`). Nu există cod de refolosit.

## Opțiuni
1. O funcție simplă într-un singur fișier.
2. O clasă `Calculator` cu metode.

## Recomandare
Opțiunea 1: sarcina cere o singură operație.

## Contracte și convenții
`calc.py` expune `add(a, b)`; `test_calc.py` importă din `calc`. Un singur proprietar pe fișier.

## Decizii care se pot schimba
Tipurile acceptate (vezi întrebarea despre șiruri).

## Pachete de lucru
1. Scrie testele de acceptare.
2. Scrie funcția.

## Merită graf
Nu: două pachete mici, fără paralelism real. Un singur nod cu verificare ajunge.
"""

RISC = """# Riscuri și calitate — calculator

## Pre-mortem
Rularea a eșuat fiindcă testele verificau doar că fișierul există.

## Puncte oarbe
Nimeni n-a întrebat ce se întâmplă cu valorile float foarte mari.

## Probe
### S1 — spațiu pe disc
- Comandă: `df -h ~ | tail -1`
- Rezultat: 7.1Gi liberi

### S2 — pytest disponibil
- Comandă: `python3 -m pytest --version`
- Rezultat: pytest 9.0.2

## Riscuri
### K1 — testul trece pe gol
- Impact: mare
- Prins de: rularea testului pe o implementare greșită plauzibilă, care trebuie să pice

## Lecții aplicabile
Verificarea compară conținutul exact, nu existența fișierului.

## Securitate și conformitate
Fără date personale, fără rețea, fără pachete noi.

## Strategia de verificare
Suită de teste rulată de nod și de critic; nimic vizual.
"""

SINTEZA = """# Analiza inițială — calculator

## Rezumat
Un modul mic, `calc.py`, cu funcția `add` și teste. Un singur nod ajunge.
## Starea finală
`python3 -m pytest -q test_calc.py` trece pe `calc.py`, iar `add` adună numere reale.
Cererea e problema reală: modulul lipsește și e cerut direct.

## Ce trebuie să fie adevărat
### R1 — add întoarce suma
- Prioritate: obligatoriu
- Criteriu: add(2, 3) == 5 și add(-1, 1) == 0
- Verificare: suită de teste: `python3 -m pytest -q test_calc.py | tail -1` arată „passed”
- Sursă: utilizator

### R2 — mesaj clar la intrări greșite
- Prioritate: dorit
- Criteriu: add("a", 1) ridică TypeError cu numele argumentului
- Verificare: test dedicat în `test_calc.py`
- Sursă: dedus de analistul de cerințe; păstrat ca „dorit”

Risc: testul care trece pe gol — prins de proba pe o implementare greșită.

## Investiția
Un nod, cam 5 minute de agent, o iterație.

## Impact / efort
| | efort mic | efort mare |
|---|---|---|
| impact mare | R1, R2 | — |
| impact mic | — | interfață grafică |

### DA
- R1 și R2, într-un singur nod cu verificare.
### NU
- Interfață grafică.
- Alte operații decât adunarea.

## Existent și constrângeri
Director gol; Python 3.14 și pytest 9 instalate; 7.1Gi liberi pe disc.

## Contracte și convenții
`calc.py` expune `add(a, b)`; testele importă din `calc`.

## Întrebări deschise
### Q1 — Trebuie acceptate și șiruri numerice, de tipul "2"?
- Ipoteză implicită: nu, doar int și float
- Schimbă: validarea intrărilor și două teste

## Ipoteze
Numere reale, nu doar întregi.
"""

# forma de dinainte de 0.6.0 (o rulare reluată după actualizare o păstrează)
SINTEZA_V05 = """# Analiza inițială — calculator

## Rezumat
Un modul mic, `calc.py`, cu funcția `add` și teste. Un singur nod ajunge.
## Problema reală
Cererea e problema reală: modulul lipsește și e cerut direct.

## Cerințe
### R1 — add întoarce suma
- Prioritate: obligatoriu
- Criteriu: add(2, 3) == 5 și add(-1, 1) == 0
- Verificare: suită de teste: `python3 -m pytest -q test_calc.py | tail -1` arată „passed”
- Sursă: utilizator

### R2 — mesaj clar la intrări greșite
- Prioritate: dorit
- Criteriu: add("a", 1) ridică TypeError cu numele argumentului
- Verificare: test dedicat în `test_calc.py`
- Sursă: dedus de analistul de cerințe; păstrat ca „dorit”

## În afara scopului
Interfață grafică, alte operații.

## Existent și constrângeri
Director gol; Python 3.14 și pytest 9 instalate; 7.1Gi liberi pe disc.

## Abordare
O funcție într-un fișier. Nu merită graf: un nod cu verificare.

## Contracte și convenții
`calc.py` expune `add(a, b)`; testele importă din `calc`.

## Riscuri și probe
Testul care trece pe gol: se probează pe o implementare greșită. Probele de disc și pytest au trecut.

## Întrebări deschise
### Q1 — Trebuie acceptate și șiruri numerice, de tipul "2"?
- Ipoteză implicită: nu, doar int și float
- Schimbă: validarea intrărilor și două teste

## Ipoteze
Numere reale, nu doar întregi.
"""

MOSTRE = {"cerinte.md": CERINTE, "tehnic.md": TEHNIC, "risc.md": RISC, "ANALIZA.md": SINTEZA}
FEL = {"cerinte.md": "cerinte", "tehnic.md": "tehnic", "risc.md": "risc", "ANALIZA.md": "sinteza"}
