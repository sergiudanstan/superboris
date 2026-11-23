# superboris

Două skill-uri pentru Claude Code care rulează o sarcină ca graf de agenți LLM în taburi herdr:

- **`graf/`** — motorul. `scripts/graf.py` deschide singur taburi cu agenți din mai multe familii de model (codex, grok, agy/Gemini, opencode, qwen, vibe/Mistral, claude) și rulează pe fiecare nod bucla builder → verificare deterministă → critici din altă familie → escaladare la un model mai puternic.
- **`superboris/`** — cuvântul magic. Un hook `UserPromptSubmit` activează metoda când scrii `superboris <sarcina>`, iar un mod colorează cuvântul în câmpul de scriere.

```mermaid
flowchart LR
    S[superboris sarcina] --> AN[Analiști: cerințe, tehnic, risc]
    AN --> SI[Sinteză: ANALIZA.md] --> PL[Claude scrie planul]
    PL --> RV[Doi critici + Meta-Agent] --> AP{Aprobi?}
    AP -->|da| EX[Noduri: builder → verificare → critici]
    EX --> CS[Critic de sistem] --> R[Rezultat + retro]
```

## Instalare

Cerințe: Claude Code, herdr, Python 3 cu PyYAML, și agenții pe care vrei să-i folosești, instalați și autentificați pe abonamentele tale (cei care lipsesc sunt săriți).

```bash
git clone https://github.com/sergiudanstan/superboris.git ~/code/superboris
~/code/superboris/install.sh
```

`install.sh` leagă cele două foldere în `~/.claude/skills` și adaugă hook-ul în `~/.claude/settings.json` (face întâi o copie). Se poate rula de oricâte ori; nu șterge și nu suprascrie nimic.

## Folosire

Într-o sesiune Claude Code deschisă într-un workspace herdr:

| Scrii | Se întâmplă |
|---|---|
| `superboris <sarcina>` | analiză (dacă sarcina o merită), plan, o oprire pentru aprobarea grafului, execuție |
| `superboris auto <sarcina>` | la fel, fără nicio oprire |
| `… cu analiză` / `… fără analiză` | forțează sau sare analiza inițială |
| `/graf resume <folder>` | reia o rulare oprită |

Cuvântul activează metoda doar scris ca atare. Între ghilimele, backtick-uri sau paranteze, într-o cale ori cu sufix (`superboris-ul`) e doar o mențiune.

Rezultatul unei rulări stă în `~/Downloads/<nume>/`, iar tot ce ține de rulare în `_graf/`: `analiza/ANALIZA.md`, `plan_efectiv.yaml`, `briefs/`, `raspunsuri/`, `log/evenimente.jsonl`, `retro.md`.

## Teste

```bash
cd ~/code/superboris && python3 -m pytest -q
```

Testele rulează grafuri întregi pe un herdr fals, cu agenți scriptați: nu deschid taburi și nu consumă cotă. Orice schimbare în `graf.py` sau în hook vine cu testul ei.

## Structură

```
graf/SKILL.md            procedura completă, pentru Claude
graf/scripts/graf.py     runner-ul
graf/agenti.yaml         agenții și lanțurile pe tip de sarcină (slab → puternic)
graf/templates/          briefuri, șabloanele analiștilor, regulile învățate (reguli_*.md)
graf/tests/              rulări întregi cu herdr fals
superboris/              SKILL.md, hook-ul, modul de culori
tests/                   hook-ul, paritatea cu modul, install.sh
docs/REFERINTE.md        ce a spus Boris Cherny, ce nu a spus, practicile din spatele metodei
docs/ANALIZA.md          auditul din 23.11.2026 și ce s-a schimbat în v0.2
```

`graf/stare_agenti.json` și `graf/modele_descoperite.json` sunt stare de rulare și nu intră în git. Regulile învățate de Meta-Agent (`graf/templates/reguli_*.md`) intră: se comit după rulări.

## Politică

Doar abonamente: fără credite API și fără plăți. Reguli de securitate NIS2 și GDPR în toate briefurile (`graf/templates/reguli_securitate.md`). Contextul trimis analiștilor ajunge la modele din afara mașinii: fără secrete și fără date personale.
