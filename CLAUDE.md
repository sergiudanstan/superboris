# superboris — pentru agenții care lucrează în acest repo

Două skill-uri Claude Code: `graf/` (runner-ul `graf/scripts/graf.py`) și `superboris/` (cuvântul magic). Repo-ul e **privat** și așa rămâne.

## Comenzi

- Toate testele (offline, pe un herdr fals, ~10 s): `python3 -B -m pytest`, cu un Python care are pytest și PyYAML (pe Mac-ul autorului `python3` din Homebrew e 3.15, fără ele: `python3.14 -B -m pytest`)
- Un singur test: `python3 -B -m pytest graf/tests/test_viteza.py -k nume`
- Manifestul modului: `claude plugin validate superboris`
- Regulile învățate: `python3 graf/scripts/graf.py reguli`
- Livrare: `/livrare` (revizie independentă, apoi `livrare.py`); curățarea regulilor: `/curata-reguli`

## Capcane

- `~/.claude/skills/graf` și `…/superboris` sunt legături spre copia `main` a acestui repo: ce ajunge în `main` e instalat pe loc. Se lucrează într-un worktree, pe ramură, cu PR.
- Testele folosesc un ceas virtual împărțit între fire: nu pune limite de sus pe timpul virtual al unei rulări întregi.
- O reparație intră cu un test care pică înainte de ea; „0 schimbări” nu dovedește că o cale merge.
- Fiecare livrare crește versiunea din `superboris/.claude-plugin/plugin.json` și adaugă o secțiune în `docs/ANALIZA.md`.
- Rulările altor sesiuni (`_graf/` din alte foldere) se citesc, nu se ating.
- `graf/stare_agenti.json`, `graf/echipe.json` și `graf/modele_descoperite.json` sunt stare de rulare, nu se comit.
- Fără credite API și fără plăți: agenții merg doar pe abonamente (excepția e în README, la „Politică”).

## Lecții

Când utilizatorul corectează o greșeală care s-ar repeta și la altă sarcină din acest repo, adaugă aici un rând. Șterge rândurile pe care codul sau testele le impun deja.
