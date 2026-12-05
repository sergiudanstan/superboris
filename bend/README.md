# Bend — tranzițiile unui nod

Primul model Bend al repo-ului, acceptat de utilizator pe 05.12.2026. Nu schimbă runner-ul Python și nu înlocuiește
modelele Lean. Cere Bend 2.0.40 (versiunea verificată) și Python 3.10+ pentru generator.

## Fișiere și contract

- `../LAWS.bend`: specificația fixată, **nu** se generează din implementare. Schimbarea unei legi cere acordul
  omului, nu se folosește ca să facă o dovadă stricată să treacă.
- `../PROOF.bend`: demonstrațiile celor cinci legi, prin analiza exhaustivă a celor șase stări, și certificatul
  `tabel_direct` despre toate cele 36 de apeluri `permis`, independent de constructorul de rânduri.
- `generat.bend`: stările, egalitatea și muchiile din `TRANZITII`, citite cu AST din `graf/scripts/graf.py`, fără
  importul runner-ului. Generatorul nu atinge legile sau dovezile.
- `tranzitii.bend`: condiția lui `Rulare.trece`: identitate, reluare în `asteapta` sau muchie din tabel.
- `vectori.bend`: cele 36 de rezultate, în ordinea `aprobat, asteapta, blocat, coordonare, esuat, ruleaza`,
  comparate de `tests/test_bend.py` cu metoda Python reală. Calculele independente ale rândurilor și celulelor
  folosesc apeluri paralele echilibrate; tipărirea rămâne secvențială. Nu se pretinde un câștig de viteză pe 36 de booleeni.

## Ce e demonstrat

| Lege | Afirmație |
|---|---|
| `tabel` | Toate cele 36 de tranziții coincid cu matricea fixată în `LAWS.bend`. |
| `reluare` | Din orice stare se poate reveni în `asteapta`. |
| `identitate` | Orice stare poate rămâne aceeași. |
| `inainte_de_aprobat` | Predecesorul este `ruleaza`, `coordonare` sau chiar `aprobat` (identitate). |
| `inainte_de_coordonare` | Predecesorul este `ruleaza` sau chiar `coordonare`. |

Dovezile sunt despre **model**, nu despre întreg codul Python. Testul diferențial leagă modelul de Python pentru
exact toate perechile celor șase stări ale unui nod existent. Nu acoperă stări necunoscute, noduri șterse, câmpurile
auxiliare, jurnalul sau concurența. Nu sunt demonstrații despre drumuri de lungime arbitrară ori despre ultima
reluare: acelea rămân în `lean/Superboris/Tranzitii.lean`. Mutanții din teste trebuie să strice demonstrațiile:
`asteapta → aprobat` adăugată, reluare eliminată, identitate eliminată, o lege lăsată fără dovadă, un predicat greșit
ascuns de un constructor de rânduri falsificat.

## Comenzi (din rădăcina repo-ului)

```bash
# Dacă instalarea locală nu este deja în PATH:
export PATH="$HOME/.bend/bin:$PATH"
bend guide
uv run --no-project python bend/genereaza.py             # după o schimbare a TRANZITII
uv run --no-project python bend/genereaza.py --verifica  # exit 1 dacă modelul nu e sincronizat
bend PROOF.bend                                         # obligatoriu înainte de commit
bend bend/vectori.bend                                  # șase rânduri a câte șase valori 0/1
uv run --no-project --with pytest --with pyyaml python -B -m pytest tests/test_bend.py
```

Poarta cere `ALL PROOFS CHECK`, fără `SOME PROOFS FAIL`, și exit 0. Un fișier `PROOF.bend` cu o lege deschisă nu
este acceptat. Suita completă rămâne comanda din `../CLAUDE.md`: testele de sincronizare rulează și fără Bend;
cele de demonstrații, vectori și mutanți sunt sărite dacă `bend` lipsește din PATH. CI nu instalează Bend.

Verificarea opțională prin nucleul BendTT demonstrat în Lean cere **Lean 4.34**, nu versiunea proiectelor Lean
existente. Se izolează numai pentru această comandă, fără schimbarea lui `lean/lean-toolchain` sau a versiunii implicite:

```bash
elan toolchain install leanprover/lean4:v4.34.0
ELAN_TOOLCHAIN=leanprover/lean4:v4.34.0 bend PROOF.bend --verdict
```

Testul opțional de nucleu folosește toolchain-ul deja instalat (sau `BENDTT`, un nucleu construit separat), nu îl
descarcă. Celelalte teste Bend nu cer Lean. Nu se publică nimic pe BendHub: repo-ul rămâne privat.
