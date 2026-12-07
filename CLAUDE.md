# superboris — pentru agenții care lucrează în acest repo

Trei skill-uri Claude Code: `graf/` (runner-ul `graf/scripts/graf.py`), `superboris/` (cuvântul magic) și `invatare/` (învățarea recursivă). Repo-ul e **privat** și așa rămâne.

## Starea finală

Până la 01.03.2027, pe banca superboris și judecat de poarta ascunsă (`/test-ab`), superboris trece mai des decât plan mode din Claude Code, în cel mult 1,5× timpul lui median. Foaia de decizie a repo-ului, cu listele DA și NU, e [docs/DECIZIE.md](docs/DECIZIE.md): fiecare PR numește elementul DA pe care îl servește; ce nu servește niciunul trece pe lista NU.

## Comenzi

- Toate testele (offline, pe un herdr fals, cu demonstrațiile Lean dacă `lake` e instalat, 98,9 s pentru 3541 de teste, o rulare pe 02.12.2026): `uv run --no-project --with pytest --with pyyaml python -B -m pytest`
  (sau `python3 -B -m pytest`, pe un Python care are PyYAML și pytest, de exemplu `python3.14`)
- Un singur test: același început, cu `graf/tests/test_viteza.py -k nume` la coadă
- Numărătorile de teste (trecute, picate, sărite) se citesc din `--junitxml=<fișier temporar>`, nu din linia de sumar: `pytest.ini` are deja `-q`, iar un `-q` în plus o ascunde (lecția L71)
- Manifestul modului: `claude plugin validate superboris`
- Regulile învățate: `uv run --script graf/scripts/graf.py reguli` (exit 2 = un fișier de reguli e de consolidat)
- Învățare (registru în `~/.claude/invatare`, în teste `INVATARE_DIR` temporar): `python3 invatare/invatare.py stare`, `lectii`, `potriveste "<text>"`, `cauta "<termen>" [--toate]`, `l0`, `curata`, `importa` (doar raportează fără `--scrie`); procedura: `invatare/SKILL.md`
- Banca de evaluare: `uv run --script graf/scripts/graf.py bench compara` (exit 0 = fără regresie, 1 = regresie, 2 = fără date: `graf/bench/istoric.jsonl` poate intra în git, are primele rânduri reale din experimentul A/B din 01.12.2026); `bench run` rulează agenți reali, deci cotă, doar la cerere. Nu se inventează rânduri.
- Competențe (memorie L0/L1/L2 și bibliotecă): `uv run --script graf/scripts/graf.py memorie "<sarcina>"`, `istoric lista|cauta|citeste|sql|reindex`, `jurnal descrie|cauta|citeste|sql <graf.yaml>`, `biblioteca`, `competenta`, `valideaza_competenta`, `promoveaza`, `din_competente`; biblioteca e `biblioteca/` (în git), indexul derivat L2 stă în afara repo-ului (`SUPERBORIS_MEMORIE_DB`), în teste `SUPERBORIS_BIBLIOTECA` și `SUPERBORIS_RULARI` temporare
- Livrare: `/livrare` (revizie independentă, apoi `livrare.py`); curățarea regulilor: `/curata-reguli`
- Bend (primul model: tranzițiile): `bend guide` înainte de lucru; `uv run --no-project python bend/genereaza.py` după schimbarea lui `TRANZITII`; `bend PROOF.bend` obligatoriu înainte de commit. `LAWS.bend` păstrează regulile acceptate de om și nu se schimbă fără acordul lui; codul și `PROOF.bend` le satisfac. Apelurile independente se paralelizează când este posibil. Detalii și nucleul opțional: [bend/README.md](bend/README.md). Fără `bend` în PATH, testele de demonstrații se sar, nu cele de sincronizare.
- Demonstrațiile Lean: `cd lean && lake build`; după o schimbare a lui `TRANZITII` sau `PENDING` în graf.py, `python3 lean/genereaza.py` (altfel `tests/test_lean.py` pică); ce e demonstrat și ce nu: `lean/README.md`
- Lean (modelele gărzilor, `graf/lean`, Lean core fără Mathlib): `cd graf/lean && lake build`; vectorii se regenerează cu `lake exe vectori_date > vectori/date.json` (la fel `vectori_meta`, `vectori_graf`); reconstruirea și compararea vectorilor în suită: `SUPERBORIS_LEAN=1` în fața comenzii de teste

## Capcane

- `graf.py`, hook-ul și `livrare.py` își declară Python-ul și pachetele în antetul PEP 723: cine adaugă un `import` din afara bibliotecii standard îl trece și acolo (`tests/test_uv.py`).
- `~/.claude/skills/graf`, `…/superboris` și `…/invatare` sunt legături spre copia `main` a acestui repo: ce ajunge în `main` e instalat pe loc. Se lucrează într-un worktree, pe ramură, cu PR. Cât rulează un `/test-ab`, `~/.claude/superboris-fixat.json` fixează copia instalată și `livrare.py` refuză livrarea (`SUPERBORIS_FIXARE` în teste).
- Testele folosesc un ceas virtual împărțit între fire: nu pune limite de sus pe timpul virtual al unei rulări întregi.
- O reparație intră cu un test care pică înainte de ea; „0 schimbări” nu dovedește că o cale merge.
- Versiunea din `superboris/.claude-plugin/plugin.json` crește când se schimbă comportamentul unei rulări, într-un lot, nu la fiecare commit. Aceeași versiune intră în `CHANGELOG.md`. `docs/ANALIZA.md` e un indiciu spre arhivă; nu se mai prelungește la fiecare livrare. Documentele din `docs/planuri/` sunt planuri, nu măsurători.
- Rulările altor sesiuni (`_graf/` din alte foldere) se citesc, nu se ating.
- `graf/stare_agenti.json`, `graf/echipe.json` și `graf/modele_descoperite.json` sunt stare de rulare, nu se comit.
- Fără credite API și fără plăți: agenții merg doar pe abonamente (excepția e în README, la „Politică”).
- O schimbare în `date_personale`/`iban_valid`/CNP, `actiuni_peste_plan`/`aplica_meta`, `verifica_graf` (verificarea obligatorie) sau `atribuire_nesigura`/`scrieri_in_afara` se face și în modelul Lean (`graf/lean/Superboris/`), cu vectorii regenerați: testele `graf/tests/test_lean_*.py` pică la orice divergență. Teoremele sunt despre model; legătura cu codul e doar testul diferențial.

## Lecții

Când utilizatorul corectează o greșeală care s-ar repeta și la altă sarcină din acest repo, adaugă aici un rând. Șterge rândurile pe care codul sau testele le impun deja.

- După orice schimbare în repo, README-ul se reface la final după starea reală a codului (comenzi, bancă, versiune, ce face fiecare strat), în același commit sau PR.
- Un eveniment nou de politică care slăbește o garanție (critic neindependent, strat de verificare sărit) intră și în `avertismente` din `audit.py`, nu doar în cronologie: omul care semnează citește avertismentele.
- O comandă rulată din copia instalată care scrie un fișier urmărit în git blochează `livrare.py` (copie „necurată”): fie fișierul se tolerează explicit acolo, cu test, fie comanda scrie în afara repo-ului.
