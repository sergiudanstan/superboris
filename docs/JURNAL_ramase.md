# Jurnal de lucru — ce a rămas după paralelism (runda 2)

Ramura `ramase-runda2`, worktree `~/code/superboris-ramase`, pornită din `origin/main` 024477a (0.2.15 + #24).
Metoda e aceeași ca în `docs/JURNAL_paralelism.md`. Orele din cronologie sunt citite cu `date` sau din commit-uri.

## Ținta

Se închid patru puncte rămase după 0.2.15:
1. hook-ul cuvântului magic să tacă la mesajele între sesiuni;
2. `restaureaza` să nu mai strice lucrarea unui nod paralel deja terminat;
3. un fragment de planner nevalidat să nu mai intre în graf la rulare;
4. observațiile minore din reviziile 5–7.

Worktree-ul pe nod paralel nu se face fără acordul utilizatorului (vezi „Amânat”).

## Specificația

### R1. Hook-ul și mesajele între sesiuni

**Cauza**, găsită în transcrierea sesiunii, nu presupusă: un mesaj de la altă sesiune ajunge la hook ca prompt de sine
stătător, cu originea `peer`:

`<cross-session-message from="uds:…" from-name="sara-a9" from-mode="prompting"> De acord: nu ating superboris (nici #24, nici alt PR) până nu-mi scrii că #23 e îmbinat. </cross-session-message>`

`BLOCURI` din `superboris/superboris_hook.py` nu are eticheta asta, așa că a rămas cuvântul gol și metoda s-a activat.
Ipoteza mea dinainte (închiderea `</system-reminder id=…>`) era greșită: regula acceptă deja atribute în închidere.

**Reparația:**
- `cross-session-[a-z-]+` intră în `BLOCURI`, ca să acopere și anunțurile înrudite;
- `cross-session-message` intră și în regula pentru blocul rămas neînchis, ca la `task-notification` și `agent-message`.

**Teste** (`tests/test_hook.py`): forma exactă de mai sus tace; aceeași formă, neînchisă, tace; un mesaj scris de om cu
cuvântul gol se activează în continuare.

**Neschimbat:** modulul de culori (`hooks/register.ts`) colorează doar ce scrie omul în câmpul de text și anunță doar
la mesajele cu originea `composer` sau `bridge`. De aceea nu primește mesajele între sesiuni.

### R2. `restaureaza` și nodurile paralele terminate

**Defectul** (reprodus de revizia din 26.11): `restaureaza` nu restaurează fișierele din `iesiri` ale nodurilor cu starea
`ruleaza`. Un nod paralel care s-a terminat (`aprobat`) cât builderul curent lucra are fișierele readuse la copia de
la start. Așa i se strică lucrarea aprobată, iar nodul curent e respins pentru fișiere pe care nu le-a atins.

**Reparația:** nu se restaurează un fișier din `iesiri` ale unui nod care **putea rula în același timp** cu nodul
curent (nu e nici strămoș, nici descendent prin `depinde_de`) și **a pornit deja** (starea nu e `asteapta` și nici
`blocat`). Fișierele strămoșilor rămân protejate; ăsta e rostul lui `protejat` (testele scrise de `teste_<modul>`).

**Teste:**
- vecinul paralel aprobat în timpul lucrului: fișierul lui rămâne cu conținutul nou, iar nodul curent nu e respins;
- perturbare: același fișier scris de un strămoș e restaurat și numărat ca atins;
- testul existent din incidentul fanuc rămâne verde.

### R3. Fragmentele de planner verificate înaintea aprobării

**Azi:** `adauga_graf_nou` citește fragmentul abia după aprobare, iar o eroare de structură aruncă în firul nodului. Regula 2
(siguranța perechilor) nu se aplică deloc la rulare.

**Reparația:** în bucla nodului, după ce verificarea a trecut și înaintea criticilor, dacă există `graf_nou/<nid>.yaml`:
- **structura** (`fragment()`: id, cicluri, dependențe) și **regula 2** se verifică doar pe perechile care ating
  nodurile noi. Nodurile deja aprobate nu se judecă (ca la Meta);
- **o eroare** se tratează ca o verificare picată: feedbackul spune ce să repare, iar lucrarea urcă la modelul următor,
  ca de obicei. Regula 1 (`intrari` obligatorii) rămâne doar în `valideaza`, ca rulările vechi să meargă.

**Teste:** un planner care scrie doi frați cu aceeași ieșire e respins cu mesajul regulii 2; la încercarea următoare,
cu fragmentul reparat, nodurile intră în graf. Un fragment cu un ciclu dă feedback, nu excepție în fir.

### R4. Observațiile minore

**Se repară:**
- (r5#1) Textul plannerului (`planner_extra.md`, `SKILL.md`) spune că o muchie se justifică și prin scrierea în serie
  a aceluiași fișier.
- (r5#2) `valideaza` pe `graf.yaml` respinge un `id` duplicat; azi al doilea îl înlocuia pe primul fără niciun semn.
- (r5#3) Un nod fără `id` dă un mesaj clar, cu poziția lui, nu `INVALID: 'id'`.
- (r5#4, r6#1) Folderul scris cu `/` la sfârșit (`release-1.2/`, `.github/`) e folder sigur în regula de suprapunere,
  chiar dacă numele are punct. Convenția apare și în textul plannerului.

**Rămân respinse, cu motivul din PR #23:**
- `casefold` pe Linux (deliberat, pentru același rezultat pe macOS și Windows);
- `*.py` × `Makefile` (prețul prudenței);
- `iesiri` scris ca șir (comportament vechi);
- mascarea pe pereche la Meta (perechea era deja nesigură);
- excepția nodurilor care au scris fragmente la `forma` (intenționată).

## Criterii de acceptare

| # | Criteriu | Proba |
|---|---|---|
| K1 | Mesajul între sesiuni (forma exactă din transcriere, închisă și neînchisă) nu activează hook-ul; mesajul omului cu cuvântul gol îl activează | `tests/test_hook.py`: pică înainte, trece după |
| K2 | `restaureaza` nu atinge fișierele unui vecin paralel pornit; restaurează în continuare ce scrie un strămoș | test nou + perturbare; testul fanuc existent verde |
| K3 | Fragmentul cu scriere comună sau cu structură greșită e respins ca verificare picată, cu feedback; cel reparat intră | test de rulare cu herdr fals |
| K4 | `valideaza`: `id` duplicat → `INVALID`; nod fără `id` → mesaj cu poziția; `release-1.2/` × `*.md` → suprapuse | teste |
| K5 | Textul plannerului: scrierea în serie justifică muchia; folderul se scrie cu `/` | test mecanic pe text |
| K6 | Suita trece pe Python 3.15 (`python3` din PATH), 3.13 și 3.14; `check_versions.py` trece | rulat |
| K7 | Versiunea următoare după `main` (azi 0.2.15 → 0.2.16), CHANGELOG, `docs/ANALIZA.md` | `livrare.py --proba` |
| K8 | Revizie independentă pe diff (cât e nevoie), raport pe PR, merge, tag, release cu arhiva, copia instalată la zi | `gh release view`, suita din copia instalată |

## Stare

### Făcut

- [x] Cauza R1 găsită în transcriere (`queued_command` cu originea `peer`), nu presupusă.
- [x] Worktree + ramură `ramase-runda2` din `origin/main` 024477a; suita de bază: 472 trecute, 1 sărit, pe 3.13 și 3.15.

### De făcut

1. [ ] Revizia specificației (lentile independente), apoi specificația corectată.
2. [ ] R1 (hook + teste), R2–R4 (`graf.py` + teste + text), cu testele întâi.
3. [ ] Verificare: suita pe 3.15/3.13/3.14, perturbări, consecvența documentației.
4. [ ] Versiunea, CHANGELOG, ANALIZA; commit-uri, push, PR draft de la primul commit verde.
5. [ ] Revizie independentă pe diff, raport pe PR, `livrare.py`, release, reverificare K1–K8.

### Amânat / decizia utilizatorului

- **Worktree pe nod paralel:** nu se face fără acordul utilizatorului. Motivele:
  - folderele rulărilor (`~/Downloads/<sarcina>`) de obicei nu sunt repo-uri git;
  - ar cere reîmbinarea rezultatelor după aprobare;
  - codex în sandbox nu poate face `git commit`;
  - regula 2 împiedică deja scrierea în același fișier de către noduri paralele.

  Alternativa propusă: o „îngrădire a scrierii”. După fiecare nod se verifică dacă a modificat doar fișierele din
  `iesiri` lui.
- **Soluția durabilă pentru Python** (PEP 723 + `uv run`, ca superboris să nu depindă de `python3` din PATH): propusă,
  necerută încă.

## Jurnal cronologic

- 2026-11-26 16:31 — cauza R1 găsită în transcriere; copia instalată adusă la `origin/main` (doar #24, CI).
- 2026-11-26 16:34 — worktree `ramase-runda2` din 024477a; suita de bază verde pe 3.13 și 3.15.
