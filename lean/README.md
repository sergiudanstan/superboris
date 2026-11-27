# Demonstrații Lean pentru runner-ul superboris

Logica deterministă a lui `graf/scripts/graf.py`, modelată și demonstrată în Lean 4 (fără Mathlib). Lean nu verifică
direct codul Python: demonstrațiile sunt despre un model, iar legătura modelului cu codul o țin trei mecanisme:

1. **Tabelele vin din cod.** `genereaza.py` citește `TRANZITII` și `PENDING` din `graf.py` (cu `ast`, fără să-l
   importe) și scrie `Superboris/Generat.lean`. `tests/test_lean.py` pică dacă fișierul generat rămâne în urma codului.
2. **Funcțiile se compară pe toate cazurile mici.** `Superboris/Diferential.lean` evaluează modelul pe toate cele 36 de
   perechi de stări și pe toate listele de cel mult 3 dependențe cu 5 valori de `cvorum` (1295 de cazuri); testul le
   compară cu `Rulare.trece` și `decizie_dependente` din Python.
3. **Demonstrațiile nu trec pe gol.** Testul adaugă în tabel tranziția interzisă `asteapta → aprobat` și cere ca
   demonstrația tranzițiilor să nu mai compileze.

## Ce e demonstrat

| Teoremă | Fișier | Spune |
|---|---|---|
| `aprobat_doar_dupa_ruleaza` | `Tranzitii.lean` | pe orice drum de stări acceptat de `trece`, `aprobat` e precedat de `ruleaza` |
| `refuzate`, `reluare_mereu_permisa` | `Tranzitii.lean` | tranzițiile nesigure sunt refuzate; din orice stare se poate reveni în `asteapta` |
| `cvorum_nu_porneste_inainte` | `Cvorum.lean` | cu `cvorum`, un nod nu pornește cât o dependență e încă în lucru |
| `cvorum_porneste_cu_toate_aprobate` | `Cvorum.lean` | cu un `cvorum` valid, toate dependențele aprobate pornesc nodul |
| `cvorum_blocheaza_doar_fara_sansa` | `Cvorum.lean` | blocarea vine doar când toate dependențele s-au încheiat și sub k sunt aprobate |
| `fara_cvorum_porneste_doar_cu_toate`, `fara_cvorum_porneste_cu_toate` | `Cvorum.lean` | fără `cvorum`, pornirea cere exact toate dependențele aprobate |
| `deblocare_consecventa` | `Cvorum.lean` | `deblocheaza` și dispecerul folosesc aceeași decizie: un nod eliberat nu e blocat la loc |
| `log_pastreaza_lantul` | `Jurnal.lean` | un jurnal scris doar prin `log` trece verificarea (fără alarme false) |
| `modificare_prinsa` | `Jurnal.lean` | orice rând modificat, în afară de ultimul, rupe lanțul |
| `ultimul_rand_nu_e_prins_fara_ancora` | `Jurnal.lean` | limita: ultimul rând poate fi rescris fără ancoră |
| `cu_ancora_orice_modificare_prinsa` | `Jurnal.lean` | cu ancora din `stare.json`, orice rând modificat e prins |

Axiome folosite: doar `propext` și `Quot.sound` (nucleul Lean); fără `sorry`, `admit` sau axiome proprii. Pentru
lanțul de hash-uri, singura ipoteză e că funcția de hash nu are coliziuni (`Injectiv`), ca pentru SHA-256.

## Ce nu e demonstrat

- Codul Python însuși: modelul e transcris de mână (în afara tabelelor generate), iar egalitatea cu Python e
  verificată prin testul diferențial pe cazurile mici, nu demonstrată.
- Concurența dintre fire, herdr, agenții reali și sistemul de fișiere.
- Rândurile vechi fără `prev` și rândurile rupte de o oprire bruscă din jurnal (tratate în cod și în teste pytest).
- Ștergerea și inserarea de rânduri în jurnal: cer ipoteze în plus despre hash (fără punct fix), nemodelate aici.

## Rulare

```bash
cd lean
lake build                                    # demonstrațiile (exit 0 = toate verificate)
lake env lean Superboris/Diferential.lean     # ieșirea pentru testul diferențial
python3 genereaza.py                          # după o schimbare a lui TRANZITII sau PENDING în graf.py
```

Cere Lean 4 (`brew install elan-init`, apoi `elan toolchain install stable`; versiunea e fixată în
`lean-toolchain`). Fără `lake` în PATH, testele care cer Lean din `tests/test_lean.py` sunt sărite, iar testul de
sincronizare al tabelelor rulează oricum.
