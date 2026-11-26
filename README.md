# superboris

Două skill-uri pentru Claude Code care rulează o sarcină ca graf de agenți LLM în taburi herdr:

- **`graf/`** — motorul. `scripts/graf.py` deschide singur taburi cu agenți din mai multe familii de model (codex, grok, agy/Gemini, opencode, qwen, vibe/Mistral, claude) și rulează pe fiecare nod bucla builder → verificare deterministă → critici din altă familie → escaladare la un model mai puternic.
- **`superboris/`** — cuvântul magic. Un hook `UserPromptSubmit` activează metoda când scrii `superboris <sarcina>`, iar un mod colorează cuvântul în câmpul de scriere.

**Stare:** repo privat, în folosire de autor; fără licență (proprietar). Versiunea curentă e în `superboris/.claude-plugin/plugin.json`, istoricul în [CHANGELOG.md](CHANGELOG.md).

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

### Windows

Aceiași pași, în Git Bash (vine cu Git for Windows; e și shell-ul Bash al lui Claude Code). Ce e altfel:

- `python3` trebuie să fie în PATH (îl pune Python install manager); hook-ul și runner-ul citesc și scriu UTF-8 și fără `PYTHONUTF8`.
- Fără Developer Mode, Windows nu permite legături simbolice: `install.sh` face joncțiuni, care se poartă la fel (ce aduce `git pull` în repo ajunge direct în skill).
- Verificările nodurilor sunt comenzi POSIX și rulează în Git Bash (`CLAUDE_CODE_GIT_BASH_PATH`, altfel `Git\bin\bash.exe`), niciodată în WSL (nici prin lansatorul `bash.exe` din `WindowsApps`). La depășirea timpului se oprește tot ce au pornit, printr-un Job Object.
- Agenții lucrează în panouri PowerShell, unde o verificare POSIX nu poate fi rulată direct: brieful le dă comanda `graf.py verifica <graf.yaml> <nod>`, care o rulează exact ca runner-ul.
- Briefurile au BOM (fără el, `Get-Content` din Windows PowerShell strică diacriticele). Ce scriu agenții în UTF-16 (`>` din Windows PowerShell) sau în pagina de cod a sistemului (`Set-Content`) e citit corect, și de scanerul de secrete.
- Panourile herdr pornesc în PowerShell: comenzile din `agenti.yaml` folosesc `$HOME`, nu `~` (Windows PowerShell nu extinde `~` pentru programe). agy și vibe se caută în PATH când nu sunt la calea din `agenti.yaml`.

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
cd ~/code/superboris
python3 -m venv .venv
.venv/bin/pip install --require-hashes -r .github/requirements-ci.lock
PATH="$PWD/.venv/bin:$PATH" python -B -m pytest
```

`PATH` trebuie să înceapă cu venv-ul: comenzile de verificare ale runner-ului apelează `python3`, iar acela are nevoie de PyYAML (altfel testele analizei pică cu codul 2). Pe un Python care are deja PyYAML, `python3 -m pytest -q` ajunge.

Testele rulează grafuri întregi pe un herdr fals, cu agenți scriptați: nu deschid taburi și nu consumă cotă. Orice schimbare în `graf.py` sau în hook vine cu testul ei.

## CI și versiuni

`.github/workflows/ci.yml` rulează testele (Python 3.13; 3.14 fără a bloca merge-ul), verificarea că `plugin.json` și `CHANGELOG.md` au aceeași versiune și un job `security audit` (`pip-audit` pe `.github/requirements-ci.lock`, cu hash-uri, plus `zizmor` pe workflow-uri). La o etichetă `v*`, `release.yml` refuză publicarea dacă eticheta, manifestul și changelog-ul nu coincid, apoi creează release-ul GitHub cu o arhivă a sursei. Atestările de proveniență nu sunt disponibile pentru repo-uri private pe planul GitHub Free și nu se produc. Dependabot propune lunar actualizări grupate. Versionarea e SemVer; eticheta o pune `livrare.py` (vezi mai jos). Notă: Actions pe repo-uri private nu pornesc cât timp facturarea contului e blocată; verificările se rulează local.

Vezi și [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md) și [CHANGELOG.md](CHANGELOG.md).

## Livrare

Schimbările la skill se fac într-un worktree, pe ramură, cu PR. Înainte de merge, un agent care primește doar diff-ul revizuiește schimbarea, iar raportul lui ajunge pe PR. `python3 livrare.py --proba` face verificările (lucru urcat, repo privat, fără fișiere peste 100 MB, fără secrete în diff, teste, versiune crescută, revizie independentă a exact ultimului commit); `python3 livrare.py --zip <folder>` face apoi merge, aduce copia instalată la zi, pune eticheta și scrie arhiva. În Claude Code, pașii sunt comanda `/livrare`; curățarea regulilor învățate e `/curata-reguli`. `CLAUDE.md` ține comenzile și capcanele repo-ului.

## Structură

```
graf/SKILL.md            procedura completă, pentru Claude
graf/scripts/graf.py     runner-ul
graf/agenti.yaml         agenții și lanțurile pe tip de sarcină (slab → puternic)
graf/templates/          briefuri, șabloanele analiștilor, regulile învățate (reguli_*.md)
graf/tests/              rulări întregi cu herdr fals
superboris/              SKILL.md, hook-ul, modul de culori
tests/                   hook-ul, paritatea cu modul, install.sh, livrare.py, versiunea
.github/                 CI, release, Dependabot, lock-ul cu hash-uri
docs/REFERINTE.md        ce a spus Boris Cherny, ce nu a spus, practicile din spatele metodei
docs/ANALIZA.md          auditul din 23.11.2026 și ce s-a schimbat de la v0.2 încoace
```

`graf/stare_agenti.json`, `graf/modele_descoperite.json` și `graf/echipe.json` sunt stare de rulare și nu intră în git. Regulile învățate de Meta-Agent (`graf/templates/reguli_*.md`) intră: se comit după rulări.

## Politică

Abonamente, fără plăți noi. Agenții care plătesc pe token și cei care ar folosi o cheie API din mediu sunt excluși. **O excepție e activă în configurația din acest repo:** opencode rulează pe credite DeepSeek plătite (`permis_explicit` în `graf/agenti.yaml`) și e primul în lanțul sarcinilor mecanice. Ca să n-o ai, scrie `permite_api: false` în `rulare` sau șterge `permis_explicit` din `agenti.yaml`.

Reguli de securitate NIS2 și GDPR în toate briefurile (`graf/templates/reguli_securitate.md`). Contextul trimis analiștilor ajunge la modele din afara mașinii: fără secrete și fără date personale.

## De știut înainte de folosire

- **Implicit, agenții lucrează fără sandbox și fără confirmări.** Cu `sandbox: true` în `rulare`, codex și agy pornesc izolați (scrierea în afara folderului rulării e refuzată; la codex, `/tmp` rămâne permis); cu `sandbox: strict`, toți ceilalți agenți (claude, grok, vibe, opencode, qwen, gemini, hermes) nu mai pornesc deloc. Rețeaua rămâne deschisă. Flagurile de auto-aprobare sunt în `graf/agenti.yaml` (la codex, `--dangerously-bypass-approvals-and-sandbox`). Runner-ul trece folderul rulării ca „de încredere” în configurația lui codex și a lui agy.
- **Nodurile paralele scriu în același director.** O modificare greșită a unui agent poate atinge munca altuia; de aceea fiecare fișier are un singur nod proprietar, iar testele fiecărui modul (`tests/test_<modul>*`) stau în `protejat` la implementarea modulului; câmpul `intrari` leagă fiecare muchie `depinde_de` de un fișier, iar `resurse` serializează nodurile care împart un gpu, o licență sau un port.
- **Verificarea deterministă e opțională pe nod.** Un nod fără `verificare` ajunge la aprobare doar pe verdictul unui critic.
- **Testele automate rulează cu agenți simulați.** Integrarea reală se vede doar într-o rulare pe viu.

Prima rulare pe o mașină nouă merită făcută într-un repo de probă, cu un graf mic în care o verificare eșuează intenționat: nodul trebuie respins, iar nodurile care depind de el trebuie blocate. Rezultatul unei rulări se citește de un om înainte de a fi folosit.
