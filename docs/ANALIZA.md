# Analiza skill-ului și ce s-a schimbat în v0.2

Audit făcut pe 23.11.2026, la o zi după ce skill-ul a fost construit. Dovezile: cele două rulări reale din 22.11 (`~/Downloads/fanuc-ur-cell/_graf`, `~/Downloads/Dashboard_Robot_Paralel/_graf`), transcrierile sesiunilor de construcție, citirea integrală a codului și reproducerea fiecărui defect într-un test. Designul a fost revăzut apoi de un agent independent, care a mai găsit două defecte.

## 1. Ce au arătat rulările reale

| | fanuc-ur-cell | Dashboard robot paralel |
|---|---|---|
| Noduri / durată | 10 / 6 h 24 min | 3 / 1 h 22 min |
| Rezultat | nodul `integrare` eșuat; criticul de sistem n-a rulat | aprobat |
| Timp în Meta-Agent | 81 min (21 %), 12 intervenții din 12 | 18 min (22 %), 4 intervenții |
| Nodul cel mai scump | `film` 119 min, `interfata` 116 min, `roboti` 87 min | `teste` 40 min (48 % din rulare) |

Unde s-a dus timpul:
1. **Criterii de acceptare vizuale lipsă.** Filmul a fost înregistrat cu panoul arătând „HOLD” pe toată durata și cu o vedere care tăia robotul. Nicio verificare n-a prins asta. Aproximativ 70 de minute de refăcut.
2. **Convenții nepotrivite între noduri.** Originea pieselor la bază în loc de centru, piese cu susul în jos, coliziuni. Testele verificau doar numere. 87 de minute, 4 iterații.
3. **O țintă de performanță aflată pe parcurs.** Ciclul de 353 s a dus la o revizie a specificației în mijlocul rulării. Aproximativ 35 de minute, plus refaceri în aval.
4. **Fezabilitate aflată târziu.** Discul plin 97 % a fost descoperit după 4 h 17 min. La fel limitele de timp ale comenzilor, browserul lipsă pentru teste și modulele ES blocate pe `file://`.
5. **Contracte de test greșite sau slabe.** Nodul testelor de acceptare a fost gâtuirea în ambele rulări.
6. **Critici care se contrazic sau cer lucruri din afara sarcinii.** `integrare` a picat de două ori pe o cerere pe care nodul n-o putea rezolva.

Toate cele 28 de obiecții ale criticilor de plan au fost despre cerințe, contracte, verificare sau fezabilitate: muncă de analiză, făcută după ce planul exista deja. De aici faza de analiză de dinaintea planului.

## 2. Faza de analiză

`graf.py analiza <graf.yaml>` rulează o echipă de trei analiști în paralel, pe trei familii de model, apoi o sinteză cu critic. Fiecare lentilă răspunde la una dintre problemele de mai sus:

| Lentilă | Răspunde la |
|---|---|
| cerințe | 1 și 3: fiecare cerință are criteriu măsurabil și verificare potrivită domeniului (pentru vizual: ce se vede în care cadru); țintele numerice lipsă devin întrebări |
| tehnic | 2: contractele și convențiile dintre părți, un proprietar pe fișier, pachete de lucru cu verificare care nu trece pe ieșire veche |
| risc | 4 și 5: probe rulate acum pe mașină, pre-mortem, riscuri legate de verificarea care le prinde, lecțiile aplicabile din regulile învățate |
| sinteză | 6: „în afara scopului” și cerințele numerotate dau criticilor o măsură comună |

Analiza e consultativă (nu blochează rularea), proporțională (se sare la sarcinile mici) și verificată determinist ca formă (`graf.py verifica_analiza`). Șabloanele analiștilor au fost scrise de un panou: trei seturi din unghiuri diferite, trei judecători, o sinteză.

## 3. Defecte găsite și reparate

Fiecare are un test care pica înainte și trece acum (`graf/tests/test_reparatii.py`, `tests/test_hook.py`).

**Cuvântul magic**
| Defect | Dovadă |
|---|---|
| Activa la orice apariție: între ghilimele, într-o cale, într-o notificare de sarcină în fundal | reprodus pe 11 mesaje; a pornit de două ori în timpul auditului, pe rapoartele unor subagenți |
| Cuvinte obișnuite („auto-refresh”, „direct”) opreau aprobarea | reprodus |
| Trei descrieri diferite ale metodei (hook, două SKILL.md) | `superboris/SKILL.md` cerea `graf.py auto`, hook-ul cerea altceva |

**Runner**
| Defect | Dovadă |
|---|---|
| `status` arăta nodurile eșuate ca „asteapta iter=0” | fanuc: `integrare` era `esuat iter=2` pe disc |
| `resume` după un verdict de sistem respins ieșea cu 0 | cod + test |
| Criticul de sistem venea din familia builderului | Dashboard: codex a construit toate nodurile, codex-astra a dat verdictul |
| Bugetul Meta se termina înaintea eșecurilor | fanuc: 11 din 12 intervenții pe verificări de rutină |
| Criticii nu vedeau cererile criticilor dinainte | oscilație în ambele rulări |
| Un agent deja fără cotă era „tăcut”, nu „epuizat” | fanuc: 2 × 3,5 min și o revizie Meta pierdută |
| Verificarea care depășea timpul omora nodul și lăsa tabul ocupat | cod + test cu proces real |
| `resume` aproba graful și când runner-ul nu se oprise pentru aprobare | cod + test |
| Editările din `graf.yaml` erau ignorate după o rescriere Meta | fanuc: 8 din 8 noduri rescrise |
| Un nod scos din `graf.yaml` lăsa runner-ul în buclă | test |
| Meta-Agentul putea relua un nod care rula în alt fir | cod + test |
| Un „gata” scris de un agent rămas de la altă pornire încheia sarcina curentă | fanuc: 4 reporniri, un verdict suprascris |
| Istoria criticilor se suprascria la reluare | Dashboard |
| Erorile herdr își pierdeau motivul | fanuc: 9 porniri eșuate fără cauză în jurnal |
| Verdictul cu decorații markdown era respingere | test |
| Clauza de securitate a criticului bloca noduri pentru probleme ale altor noduri | fanuc: `integrare` |
| Recenzentul implicit al lui codex era cel mai slab model; Claude-ul utilizatorului era prima rezervă a Meta-Agentului | Dashboard; limita săptămânală atinsă pe 22.11 |

## 4. Revizia ramurii

Înainte de îmbinare, ramura a fost revăzută de cinci agenți independenți (mașina de stări, analiza, cuvântul magic, calitatea testelor, documentația). Fiecare constatare a trebuit reprodusă de un al doilea agent: 30 confirmate, 4 respinse. Cele confirmate au fost reparate, fiecare cu test, cu trei excepții trecute mai jos. Printre ele: antetul YAML al `superboris/SKILL.md` era invalid, un raport care era doar scheletul din brief trecea verificarea, iar `--auto-refresh` oprea aprobarea.

Proba pe viu a fazei de analiză a mai scos două defecte pe care testele cu herdr fals nu le puteau vedea: un agent pornit imediat după crearea tabului putea fi pierdut pentru toată rularea, iar un agent care își pierdea primul prompt era trezit abia după 90 de secunde.

### Proba pe viu, în cifre (23–24.11)

Sarcină mică, aleasă intenționat: un convertor de temperaturi cu teste. Folderele probelor au fost șterse pe 24.11.2026; cifrele de mai jos sunt cele măsurate atunci.

| Etapă | Durată | Ce s-a văzut |
|---|---|---|
| Analiza (`graf.py analiza`) | 13 min 39 s | grok, Gemini ×2 și codex-astra; toate cele patru rapoarte valide din prima; criticul sintezei a aprobat cu observații utile. Din timp, 90 s au fost promptul pierdut de grok și 5,6 min criticul sintezei. |
| Revizia planului | 12 min 20 s | Ambii critici au găsit două goluri reale în verificarea scrisă de Claude (ignora codul de ieșire) și au respins un nod din afara sarcinii; Meta-Agentul l-a șters și a întărit verificarea. Criticul sistemic (grok) a durat singur 10 minute. |
| Execuția | 6 min | Un nod (codex), un critic (grok), apoi criticul de sistem din altă familie (Gemini), care a bifat cele cinci cerințe cu dovadă. |

Rezultatul a fost verificat separat: 46 de teste trec, ancorele din analiză dau ieșirea cerută, iar cu offsetul Kelvin stricat într-o copie pică 15 teste. Pentru o sarcină atât de mică, cele 32 de minute sunt prea mult: de aceea analiza e proporțională și se sare la sarcinile banale. Agentul vibe a fost probat separat: cinci sarcini mici duse la capăt, patru în 21–56 s și una în 5,5 min, fără cauză identificată; golirea contextului cu `/clear` între noduri a mers.

### v0.2.1 (24.11.2026)

| Schimbare | De ce | Cum s-a verificat |
|---|---|---|
| Cei doi critici ai planului rulează în același timp, pe agenți diferiți și, cât există alternativă, din familii diferite | revizia planului dura cât amândoi la rând | teste; pe viu au pornit în aceeași secundă (codex și grok) |
| Un critic care lucrează de peste 5 minute e oprit și înlocuit cu codex sau claude (`timp_critic`, lanțul `rapid`) | cerut de utilizator; vezi duratele de mai jos | teste; tastele de oprire probate pe viu la grok (Ctrl+C), codex și vibe (Esc) |
| Verdictul criticului de sistem ține doar pentru graful judecat | recenzent extern: după un nod adăugat, `resume` ieșea cu succes pe aprobarea veche | test care reproduce cazul |
| `permite_api: false` scris în rulare exclude și excepția opencode | recenzenți externi: excepția rămânea activă | test |
| Textul lipit nu mai activează cuvântul magic | văzut pe viu: o recenzie lipită conținea cuvântul | test cu forma reală a blocului lipit |

Cât a durat o critică, pe agent, în rulările reale din 22–24.11:

| Agent | Minute pe critică |
|---|---|
| grok | 9,9 · 10,7 · 12,2 · 12,3 · 12,3 · 14,5 · 14,6 · 18,9 (și 2,8 la un nod mic); pe 24.11 lucra încă după 13,5 |
| opencode | 1,2 – 9,3 |
| codex | 0,6 – 3,2 |
| claude | 2,4 – 2,6 |
| Gemini (agy) | 0,8 – 1,3 |

Pilot pe integrarea reală, într-un repo de probă, cu codex pornit în sandbox (`workspace-write`, fără flagul de ocolire): un nod cu verificare care eșuează intenționat a fost respins, nodul care depinde de el a rămas blocat și n-a pornit, nodul independent a fost aprobat, iar rularea a ieșit cu 2. Scrierea în afara repo-ului a fost refuzată de sandbox.

**v0.2.2 (24.11.2026)**, după o a doua recenzie independentă: verdictul criticului de sistem ține acum și de textul sarcinii; `retro.md` nu mai arată ca valabil un verdict care nu mai acoperă graful; un critic lent a cărui tură nu se oprește la tastă rămâne pe sarcină, iar un verdict scris chiar în timpul opririi rămâne al lui. La înlocuire, un agent rapid din aceeași familie cu builderul e acceptat doar când niciunul din altă familie nu e liber.

**v0.2.3 (24.11.2026):** Gemini (`agy-hydrogen`) a intrat în lanțul `rapid`, înaintea Claude-ului: a fost cel mai rapid critic din rulările reale, iar la un nod construit de codex și la cei doi critici ai planului păstrează critica într-o altă familie de model.

**v0.2.4 (24.11.2026):** lentilele analizei pornesc pe codex (cerințe), Gemini (tehnic) și vibe (risc); grok a trecut rezervă. În proba cu robotul five-bar, grok a stat peste 5 minute pe lentila de cerințe, iar claude a scris-o apoi în 1 min 12 s. vibe, gratuit, n-a mai fost încercat ca analist: forma raportului e verificată automat, iar sinteza are critic.

Înlocuirea unui critic lent n-a fost încă văzută într-o rulare întreagă pe viu: sunt probate pe viu pornirea în paralel și oprirea turei, iar restul e acoperit de teste pe herdr fals.

## 5. Ce a rămas

- **Izolare cu `git worktree` pentru noduri paralele** în același repo. Azi nodurile paralele împart directorul.
- **Doi critici pe același nod** (`critic: 2`, nodurile de tip planner) rulează încă pe rând; doar cei doi critici ai planului scris de Claude rulează în paralel.
- **Un tab de echipă preluat de la o rulare anterioară** nu e golit înainte de prima sarcină: agentul pornește cu conversația veche. Golirea se face doar între nodurile aceleiași rulări.
- **Permisiunile agenților** rămân largi (fără sandbox, fără confirmări). Un mod de pilot cu sandbox există doar ca probă făcută de mână, nu ca opțiune a runner-ului.
- **Regulile învățate** (12 la planner după o zi) trebuie contopite; retro-ul avertizează, dar consolidarea e manuală.
- **`meta: mereu`** rămâne implicit. Retro-ul arată acum costul Meta-Agentului pe declanșator; decizia se ia după primele rulări cu analiză.
- **Agenții orfani** de după o repornire nu mai pot păcăli runner-ul, dar pot încă edita fișierele proiectului până termină.
- **Starea agenților** (`stare_agenti.json`) e comună tuturor rulărilor și se rescrie întreagă: două rulări simultane își pot pierde una alteia marcajele de cotă.
- **Opțiunile din mesaj** („fără analiză”, „no approval”) se citesc oriunde apar în text, nu doar lângă cuvântul magic. Hook-ul spune din ce expresie a citit fiecare opțiune, iar Claude verifică dacă asta voia să spună.
- **Hook-ul și modul de culori** dau același răspuns pe mesajele scrise de om care au fost testate; pe intrări exotice (blocuri de sistem tastate de mână, litere Unicode rare) pot diferi.
- **Un mesaj cu zeci de mii de taguri de sistem neînchise** face hook-ul lent; în cel mai rău caz expiră și nu activează nimic.

## 6. Cum se vede dacă analiza ajută

Prima rulare reală cu analiză se compară cu cele două de mai sus, pe cifrele din `retro.md`:
- obiecțiile criticilor de plan (erau 15 și 13);
- intervențiile Meta de tip „adaptează” după noduri aprobate (erau 8 din 10 la fanuc);
- iterațiile nodului de teste (3 și 4);
- reporniri neplanificate ale runner-ului (4 la fanuc);
- minutele analizei față de minutele câștigate.
