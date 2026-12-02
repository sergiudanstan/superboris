# Lotul de optimizare 0.7.6 — măsurători înainte/după

Data: 02.12.2026. Ramura `perf/0.7.6-optimizare`, baza `9fc0067` (0.7.5). Fiecare optimizare servește un element DA
din [docs/DECIZIE.md](../DECIZIE.md): T2 (primul builder mai repede, mai puțină cotă pe tură), iar suita ermetică (R1)
și reparația `.lake` servesc T2/T4 (rulările și măsurătorile de ablație au nevoie de o suită care trece în mediul
agenților și de noduri care nu sunt respinse pentru un cache de unealtă).

## Comanda

Din rădăcina arborelui măsurat (rădăcina e argument, deci aceeași comandă rulează pe ambii arbori):

```
python3 -B docs/masuratori/masoara.py <radacina> --json
```

- **Baza:** `B=$(mktemp -d); git archive 9fc0067 | tar -x -C "$B"; python3 -B docs/masuratori/masoara.py "$B" --json`.
  Rezultatul e în [baza_9fc0067.json](baza_9fc0067.json); refăcut azi pe un arbore extras în `$TMPDIR`, cifrele sunt
  identice.
- **Lotul:** `python3 -B docs/masuratori/masoara.py . --json`, din `repo/`. Rezultatul e în
  [lot_0.7.6.json](lot_0.7.6.json).

Tokeni = `len(text) // 4` pe textul UTF-8, ca `graf.py reguli`. Sunt deterministe, deci se măsoară o singură dată.
Câștig = (înainte − după) / înainte. Fișierele `reguli_planner`, `reguli_critic`, `graf_skill` și `superboris_skill`
se numără întregi. `briefuri` sunt briefurile pe care runner-ul fiecărui arbore (`graf/scripts/graf.py`, cu șabloanele
lui) le scrie pentru agenți pe graful de referință fixat în `masoara.py`: sarcina de calculator a băncii (`calc_py`), un
nod `cod` cu verificare și un critic, cu analiză de decizie și revizie de plan. A fost ales în locul lui `delta_py`
pentru că se compune complet fără herdr și fără agenți; același graf și aceeași configurare pe ambii arbori.

## Rezultate

| Metrică | Fișier / rol | 9fc0067 | lot 0.7.6 | Câștig | DA |
|---|---|---:|---:|---:|---|
| reguli_planner | `graf/templates/reguli_planner.md` | 1558 | 1395 | 10,5% | T2 |
| reguli_critic | `graf/templates/reguli_critic.md` | 1009 | 792 | 21,5% | T2 |
| graf_skill | `graf/SKILL.md` | 15746 | 11081 | 29,6% | T2 |
| superboris_skill | `superboris/SKILL.md` | 3996 | 3499 | 12,4% | T2 |
| briefuri.analist | analistul de decizie | 2055 | 1861 | 9,4% | T2 |
| briefuri.builder | builderul | 2110 | 1852 | 12,2% | T2 |
| briefuri.critic | criticul nodului | 2632 | 2272 | 13,7% | T2 |
| briefuri.critic_plan | criticul de plan | 4592 | 4069 | 11,4% | T2 |
| briefuri.total | toate rolurile | 11389 | 10054 | 11,7% | T2 |

Câștiguri ≥ 10%: reguli_planner, reguli_critic, graf_skill, superboris_skill și briefuri.total (plus builder, critic
și critic_plan pe rol). Sub prag: brieful analistului, 9,4%. Textul din `graf/SKILL.md` scos din context nu s-a șters:
e în [docs/REFERINTA.md](../REFERINTA.md), unde dispecerul îl citește la nevoie. `reguli_securitate.md` e neschimbat și
intră în fiecare brief.

Ce **nu** arată aceste cifre: efectul pe viu pe timpul până la primul builder. Tokenii mai puțini pe tură scad cota și o
parte din latență, dar ținta din DECIZIE.md (superboris trece mai des decât plan mode, în ≤ 1,5× timpul lui) se vede
doar într-un `/test-ab` pe viu, care nu face parte din lot.

## Reparații fără cifră de câștig (T2/T4)

- **R1 — suita ermetică.** Rulată de un agent al unei rulări, suita moștenea `INVATARE_OPRIT=1` (pică `promoveaza`,
  COS, capabilitățile, garda), vedea rularea vie din folderul părinte și încărca `superboris/hooks/register.js` ca modul
  ES din cauza `~/Downloads/package.json` (`"type": "module"`). Izolarea e în teste, nu în codul păzit: `conftest.py`
  din rădăcină scoate variabila din mediul fiecărui test, `tests/test_garda_dispecer.py` pornește dintr-un folder
  neutru, iar `tests/test_hook.py` încarcă `register.js` dintr-o copie cu `package.json` CommonJS propriu.
- **`.lake` (commitul `b96428a`).** Azi analistul acestei rulări a fost respins pentru `repo/lean/.lake/build/**`, scris
  de `lake build` din `tests/test_lean.py`. `.lake` intră în `FARA_RAPORT` din `graf.py`, ca `.mypy_cache` și
  `.ruff_cache`: e cache de unealtă, nu scriere în afara ieșirilor. Testul `graf/tests/test_cache_lake.py` pică pe 0.7.5.

## Timpul suitei (informativ, nu e câștig)

O rulare a suitei complete pe lot, 02.12.2026, 12:52: `uv run --no-project --with pytest --with pyyaml python -B -m
pytest -p no:cacheprovider` din `repo/`, cu `INVATARE_OPRIT=1` moștenit (mediul agentului): exit 0, 3527 de teste
colectate, **102,0 s** wall. Nicio așteptare din `graf.py` (`POLL`, `sleep`, `asteapta_pornire`) nu s-a schimbat
(`graf/scripts/` e neschimbat față de `b96428a`), deci niciun timp nu e câștigat pe ceasul virtual.

## Mediul

MacBook cu Apple M4 (arm64), macOS 27.2.1, Python 3.15.2, uv 0.9.13; worktree sub `~/Downloads`, cu
`~/Downloads/package.json` de tip `module` și o rulare `_graf/` activă în folderul părinte; agent Claude pornit de
runner (`INVATARE_OPRIT=1`).
