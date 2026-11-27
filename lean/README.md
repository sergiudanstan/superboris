# Demonstrații Lean pentru runner-ul superboris

Logica deterministă a lui `graf/scripts/graf.py`, modelată și demonstrată în Lean 4 (fără Mathlib). Lean nu verifică
direct codul Python: demonstrațiile sunt despre un model, iar legătura modelului cu codul o țin patru mecanisme:

1. **Tabelele vin din cod.** `genereaza.py` citește `TRANZITII` și `PENDING` din `graf.py` (cu `ast`, fără să-l
   importe) și scrie `Superboris/Generat.lean`. `tests/test_lean.py` pică dacă fișierul generat rămâne în urma codului.
2. **Funcțiile se compară pe toate cazurile mici.** `Superboris/Diferential.lean` evaluează modelul pe toate cele 36 de
   perechi de stări și pe toate listele de cel mult 3 dependențe cu 5 valori de `cvorum` (1295 de cazuri); testul le
   compară cu `Rulare.trece` și `decizie_dependente` din Python.
3. **Codul chiar folosește funcția modelată și se poartă ca teoremele.** Un test pe sursă cere ca dispecerul
   (`run_o_data`) și `deblocheaza` să folosească rezultatul lui `decizie_dependente`; teste comportamentale cer ca
   `deblocheaza` să elibereze exact nodurile pe care dispecerul nu le-ar bloca și ca `verifica_lant` să se poarte ca
   teoremele despre jurnal (rândul din mijloc, ancora, cele două limite).
4. **Demonstrațiile nu trec pe gol.** Testul perturbă fiecare model (tranziția interzisă `asteapta → aprobat` în
   tabel; cvorumul care nu mai așteaptă dependențele; verificarea jurnalului care uită de `prev`) și cere ca exact
   demonstrația modulului perturbat să nu mai compileze.

## Ce e demonstrat

| Teoremă | Fișier | Spune |
|---|---|---|
| `aprobat_doar_dupa_ruleaza` | `Tranzitii.lean` | varianta slabă: `ruleaza` apare cândva înainte de `aprobat` |
| `aprobat_doar_dupa_ruleaza_de_la_reluare` | `Tranzitii.lean` | pe orice drum de stări acceptat de `trece`, între ultima intrare în `asteapta` și `aprobat` se află `ruleaza` (o reluare cere o nouă rulare) |
| `inainte_de_aprobat`, `inainte_de_coordonare` | `Tranzitii.lean` | `aprobat` se atinge doar din `ruleaza` sau `coordonare`, iar `coordonare` doar din `ruleaza` |
| `refuzate`, `reluare_mereu_permisa` | `Tranzitii.lean` | tranzițiile nesigure sunt refuzate; din orice stare se poate reveni în `asteapta` |
| `cvorum_nu_porneste_inainte` | `Cvorum.lean` | cu `cvorum`, un nod nu pornește cât o dependență e încă în lucru (la momentul deciziei) |
| `cvorum_porneste_cu_toate_aprobate` | `Cvorum.lean` | cu un `cvorum` valid, toate dependențele aprobate pornesc nodul |
| `cvorum_blocheaza_doar_fara_sansa` | `Cvorum.lean` | blocarea vine doar când toate dependențele s-au încheiat și sub k sunt aprobate (o reluare poate debloca nodul) |
| `fara_cvorum_porneste_doar_cu_toate`, `fara_cvorum_porneste_cu_toate` | `Cvorum.lean` | fără `cvorum`, pornirea cere exact toate dependențele aprobate |
| `fara_cvorum_blocheaza_iff` | `Cvorum.lean` | fără `cvorum`, un nod se blochează exact când o dependență a eșuat sau e blocată |
| `asteapta_doar_cu_dependente_in_lucru` | `Cvorum.lean` | cu sau fără `cvorum`, un nod așteaptă doar dacă o dependență e încă în lucru (nu rămâne pe loc) |
| `tranzitii_spec`, `pending_spec` | `Tranzitii.lean`, `Cvorum.lean` | specificația tabelelor generate: o schimbare a lui `TRANZITII` sau `PENDING` în cod trebuie asumată aici |
| `log_pastreaza_lantul` | `Jurnal.lean` | un jurnal scris doar prin `log` trece verificarea (fără alarme false) |
| `modificare_prinsa` | `Jurnal.lean` | un rând modificat singur, în afară de ultimul, rupe lanțul (dacă rândul nou nu are același hash ca cel vechi) |
| `ultimul_rand_nu_e_prins_fara_ancora` | `Jurnal.lean` | limita: ultimul rând poate fi rescris, cu același `prev`, fără ca lanțul să se rupă |
| `cu_ancora_modificare_prinsa` | `Jurnal.lean` | cu ancora `(n, h)` din `stare.json`, orice rând până la al n-lea e prins, inclusiv al n-lea |
| `ancora_intacta_trece` | `Jurnal.lean` | un jurnal intact, cu ancora la zi, trece și verificarea cu ancoră (fără alarme false) |
| `dupa_ancora_nu_e_prins` | `Jurnal.lean` | limita ancorei: un rând scris după ultima salvare nu e acoperit de ea |

Axiome: `Superboris/Axiome.lean` tipărește axiomele celor 21 de teoreme-cheie, iar testul cere cel mult `propext` și
`Quot.sound` (nucleul Lean); un `native_decide` sau o axiomă proprie ar apărea acolo. În plus, testul compilează din
nou fiecare fișier și cere să nu apară `sorry` nicăieri, nici într-o lemă ajutătoare. Enunțurile acestor teoreme sunt
fixate în `Superboris/Enunturi.lean`: o concluzie slăbită sau o ipoteză în plus nu mai trec.

Despre hash nu se presupune injectivitate: niciun hash real nu e injectiv (are mai multe intrări decât valori), iar o
teoremă cu ipoteza aceasta ar fi adevărată, dar fără conținut pentru SHA-256. Fiecare teoremă cere doar ce îi
trebuie: rândul pus în locul altuia nu are același hash ca rândul înlocuit, adică absența unei coliziuni găsite anume.

## Ce nu e demonstrat

- Codul Python însuși: modelul e transcris de mână (în afara tabelelor generate), iar egalitatea cu Python e
  verificată prin testul diferențial pe cazurile mici, nu demonstrată. Testul diferențial include și valori de
  `cvorum` pe care `verifica_graf` le refuză (0, peste numărul dependențelor): sunt comparate, nu și demonstrate.
- Pornirea din altă stare decât `asteapta`: runner-ul creează orice nod în `asteapta`, iar la `resume` întoarce în
  `asteapta` orice nod neîncheiat (păzit de `test_resume_porneste_din_nou_orice_nod_neincheiat`); un `stare.json`
  editat de mână cu un nod `aprobat` nu e acoperit.
- Jurnalul gol: modelul îl socotește valid, iar `verifica_lant` îl raportează ca „fără lanț” (exit 1); teoremele
  despre jurnal privesc jurnale nevide. Pentru jurnal nu există test diferențial: verificarea e transcrisă de mână.
- Teoremele despre cvorum privesc decizia dintr-un moment, nu un invariant pe toată rularea: o dependență
  reprogramată după pornirea nodului nu e acoperită.
- Jurnalul: un singur scriitor, care continuă lanțul din capătul citit la prima scriere; doi runneri pe același
  `_graf/` l-ar bifurca, iar fără `fsync` un crash al sistemului poate lăsa ancora înaintea jurnalului (alarmă falsă).
- **Ancora nu supraviețuiește unei reluări după o tăiere:** dacă, cu runner-ul oprit, cineva taie coada jurnalului,
  `verifica_lant` o vede, dar la `resume` `log` continuă lanțul din fișier și `salveaza` rescrie ancora; după aceea
  `graf.py lant` raportează lanț întreg. Teorema despre ancoră presupune o ancoră care nu e rescrisă după atac. E o
  limită a runner-ului (v0.2.32), de reparat separat.
- Concurența dintre fire, herdr, agenții reali și sistemul de fișiere.
- Rândurile vechi fără `prev` și rândurile rupte de o oprire bruscă din jurnal (tratate în cod și în teste pytest).
- Ștergerea și inserarea de rânduri în jurnal: cer ipoteze în plus despre hash (fără punct fix), nemodelate aici.
- Un atacator care rescrie un rând și recalculează `prev` pentru toate rândurile de după el (și ancora): hash-ul nu are
  cheie, deci lanțul arată o modificare accidentală sau naivă, nu una deliberată; garanția deplină cere ca ultimul
  hash să plece de pe mașină.

## Rulare

```bash
cd lean
lake build                                    # demonstrațiile (exit 0 = toate verificate)
lake env lean Superboris/Diferential.lean     # ieșirea pentru testul diferențial
lake env lean Superboris/Axiome.lean          # axiomele teoremelor-cheie
python3 genereaza.py                          # după o schimbare a lui TRANZITII sau PENDING în graf.py
```

Cere Lean 4 (`brew install elan-init`, apoi `elan toolchain install stable`; versiunea e fixată în
`lean-toolchain`). **Verificarea Lean rulează doar unde e instalat Lean:** fără `lake` în PATH (de exemplu în CI),
testele care cer Lean din `tests/test_lean.py` sunt sărite, iar o demonstrație stricată nu e prinsă acolo. Rulează
oricum, și fără Lean, testul de sincronizare al tabelelor și garda că dispecerul folosește `decizie_dependente`.
