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

**v0.2.5 (24.11.2026): proba pe viu a criticului lent și ce a scos la iveală.** Graf mic, limita coborâtă la 60 s ca un critic real să fie sigur prins lucrând.

| Proba | Ce s-a văzut |
|---|---|
| 1, pe v0.2.4 | Regula acționează: grok oprit cu Ctrl+C, critica trecută la Gemini într-un tab nou, `predare … lent` în jurnal. **Defect:** grok pierduse primul prompt, a început abia după ghiontul de la 90 s și a fost oprit după 5,1 s de lucru. Limita se măsura de la trimiterea sarcinii. |
| 2, pe codul reparat | grok oprit după 1 min 5 s de lucru, codex după 1 min 8 s („Conversation interrupted”). Înlocuitori pe agenți și familii diferite: Gemini (verdict în 67 s) și codex-astra (36 s); înlocuitorul nu mai are limită. Tabul lui codex, preluat de la proba dinainte, a fost golit înainte de prima sarcină. La nod, critica a mers la vibe (56 s): grok și codex, opriți mai devreme, n-au mai fost întrebați. Exit 0, 5 teste trec. |
| 3, echipă nouă și doi critici pe nod | Cele trei taburi (codex, grok, vibe) au fost gata în aceeași secundă, la 13 s de la pornire. Cei doi critici ai nodului au pornit în aceeași secundă; vibe a aprobat în 36 s, grok în 62 s. grok pierduse iar primul prompt: retrimiterea a venit după ~25 s, nu după 90. Exit 0. |

Reparat după proba 1: limita numără doar timpul în care agentul e văzut lucrând, iar promptul pierdut la pornire se retrimite după 20 s și când ecranul de pornire se mai mișcă. În rularea cu robotul five-bar, cu limita pusă la 180 s, grok a fost predat ca lent după 183 s și a preluat Gemini.

Tot în v0.2.5, din ce au măsurat și scris patru agenți Claude: taburile echipei se deschid în același timp (52 s pe rând pentru cinci agenți în rularea five-bar); doi critici ai aceluiași nod lucrează în paralel; un analist prea lent e înlocuit ca un critic (grok a stat 5 min 34 s pe o lentilă, iar coordonatorul a oprit runner-ul de mână); un tab de echipă preluat de la altă pornire e golit înainte de prima sarcină.

**v0.2.6 (24.11.2026):** în rularea five-bar, opencode n-a putut fi oprit ca critic lent (`oprire_esuata`): la un singur Esc scrie „esc again to interrupt” și lucrează mai departe. Probat pe un tab separat: două Esc trimise împreună îl opresc. `intrerupe` din `agenti.yaml` poate fi acum și o listă de taste.

**v0.2.8 (24.11.2026):** în lanțul `critic`, Gemini (`agy-hydrogen`) și vibe stau acum înaintea lui grok, la hotărârea utilizatorului. La un nod construit de codex critica merge la Gemini; cei doi critici ai planului pornesc pe codex și Gemini.

**v0.2.9 (24.11.2026):** lanțul Meta-Agentului e în ordinea puterii, la hotărârea utilizatorului: Opus 5.5 (prin agy), codex-astra, grok, Gemini (`agy-hydrogen`), vibe, opencode; Claude-ul utilizatorului rămâne ultima rezervă. Opus rămâne primul, deci și costul lui de timp măsurat mai jos.

**v0.2.10 (24.11.2026):** primul în lanțul Meta-Agentului e Opus 5.5 din Claude-ul utilizatorului (`claude-opus-xhigh`), nu Opus prin agy: utilizatorul a precizat că asta voia. `agy-opus` nu mai e în lanțul `meta`. Pe 22.11, cu Meta-Agentul rulând pe Claude-ul utilizatorului, abonamentul a atins limita săptămânală în aceeași seară.

**v0.2.10+1 (24.11.2026), din rulările de pe viu.** Patru rulări mergeau deodată în trei spații herdr; două dintre ele în același spațiu.

| Ce s-a văzut | Ce face runner-ul acum |
|---|---|
| A doua rulare din același spațiu a „preluat” taburile de echipă în care lucra prima și a trimis o golire de context în tabul unui analist aflat în lucru. | Fiecare rulare își ține echipa ei. Taburile deschise de runner sunt notate în `echipe.json`; se refolosesc doar ale aceleiași rulări și ale rulărilor al căror proces s-a încheiat. |
| Un tab numit `codex`, care era sesiunea utilizatorului, a fost preluat după nume, golit și folosit. | Un tab pe care nu l-a deschis runner-ul nu e atins, oricum s-ar numi; echipa își deschide tabul ei, `codex · <rulare>`. |
| În tabul preluat nu mai era niciun agent: primul nod a căzut cu o excepție, iar a doua rulare a scos agentul din joc pentru tot restul ei. | Tabul de echipă rămas fără agent iese din echipă (`tab_fara_agent`), iar agentul primește un tab nou. |

Taburile de echipă deschise de versiunile dinainte nu sunt în registru, deci nu mai sunt refolosite: rămân deschise până le închide cineva.

**v0.2.10+2 (24.11.2026), tot din rulările de pe viu.** Șapte rulări au fost urmărite, fără nicio intervenție în ele.

| Ce s-a văzut | Ce face runner-ul acum |
|---|---|
| Agenții nu au aceeași viteză: vibe, ca analist de risc, a fost oprit ca „lent” în patru rulări din patru; o dată era aproape gata, la 312 s. | Limita se adaptează: runner-ul ține minte duratele pe agent, limita e cel puțin de trei ori mediana celui mai rapid agent, iar un agent care a scris deja fișierul cerut nu mai e oprit. Agenții măsurați ca lenți trec la coada lanțurilor `critic`, `analiza` și `rapid`. |
| TUI-ul agy a ieșit, iar îndemnurile runner-ului au fost executate de zsh. | Agentul ieșit din tab e recunoscut pe loc; într-un shell nu mai ajunge nimic. |
| codex și-a atins limita de 5 ore, iar fiecare rulare a redescoperit-o pe fiecare variantă de model. | Cheia `cota` leagă agenții de pe același abonament: unul epuizat îi marchează pe toți. |
| opencode a pornit un nod pe o conversație veche, de 682 de mii de tokeni. | Tabul de echipă al unui agent fără comandă de golire e închis și înlocuit, nu refolosit. |
| Scanerul de secrete a oprit o rulare din cauza unui fișier `.pyc`. | Scanerul sare peste cache și binare. |
| Agentul care prelua un nod nu știa ce făcuse deja cel dinainte. | Nota de predare arată ce a produs nodul. |

**v0.2.10+4 (24.11.2026), trei goluri față de practicile echipei Claude Code.**

| Gol | Ce există acum |
|---|---|
| Livrarea skill-ului se făcea de mână (de vreo 12 ori într-o zi). | `livrare.py`: verificări, merge, instalare, etichetă, arhivă, curățenie. |
| Schimbările la skill erau revizuite doar de autorul lor. | Comanda `/livrare` cere un revizor care primește doar diff-ul; `livrare.py` refuză un PR al cărui raport de revizie nu poartă sha-ul ultimului commit (că revizorul e alt agent ține de procedură, scriptul nu o poate dovedi). |
| Curățarea regulilor învățate era manuală, iar retro-ul număra doar regulile. | `graf.py reguli` arată numărul, mărimea în tokeni și perechile care par înrudite; retro-ul le arată când un fișier trece de 10 reguli sau de ~1500 de tokeni; `/curata-reguli` cere inventarul cerințelor și o verificare independentă, cerință cu cerință. |

Perechile înrudite se găsesc după cuvinte comune. Pe cele 12 reguli de dinaintea contopirii din 24.11 (commit `86edc45`), primele trei perechi după scor au fost dintre cele contopite apoi de mână, dar scorurile sunt mici (0,11–0,12): e un indiciu pentru cine curăță, nu o decizie.

**v0.2.10+5 (24.11.2026): sandbox pentru agenți.** `rulare.sandbox: true | strict`. Flagurile au fost probate pe viu, câte o comandă pe agent, cu un folder de lucru și unul vecin, ambele sub `~/Downloads`:

| Agent | Flaguri | Scriere în folderul de lucru | Scriere în folderul vecin |
|---|---|---|---|
| codex | `--sandbox workspace-write -a never` | reușește | refuzată (`operation not permitted`) |
| agy | `--sandbox` (cu auto-aprobarea păstrată) | reușește | refuzată (`operation not permitted`) |

Prima probă a pus folderul vecin sub `/tmp` și ambele scrieri au reușit: la codex, `/tmp` rămâne permis în `workspace-write`. Un codex în sandbox nu a putut face `git add` (`.git/index.lock`), deci nodurile care comit nu merg în sandbox pe codex. Rețeaua rămâne deschisă în ambele (`curl` spre un site public a răspuns 200). qwen nu a putut fi probat (cotă săptămânală epuizată), gemini nu a răspuns în 170 s; au rămas neacoperite. Designul (secțiunea `sandbox` pe kind, `scoate`/`adauga`, anunțul agenților neacoperiți) vine din contractul scris de sesiunea v0.2.11, a cărei rulare s-a oprit înainte de execuție; modul `strict` e în plus. Revizia independentă a găsit că `strict` excludea agenții o singură dată, la pornire: un agent numit direct într-un nod, pus în lanț de Meta-Agent sau cu cota revenită pornea totuși fără sandbox. Acum excluderea e în `disponibil()`, cu o a doua poartă chiar la lansare. A doua rundă de revizie a găsit că `graf.py analiza` și `auto` nu duceau opțiunea mai departe și că un tab izolat al unui folder putea fi refolosit în altul; ambele sunt reparate. Tot atunci s-a probat că la agy `--add-dir` nu lărgește zona de scriere, deci cu sandbox `_graf` trebuie să stea în folderul rulării.

**v0.2.10+6 (24.11.2026), din prima rulare întreagă cu sandbox.** Rularea `proba-sandbox` (`sandbox: strict`, echipa codex + agy, trei noduri plus revizia planului și criticul de sistem) a arătat un defect care nu ținea de sandbox: `codex-astra` și `codex-luna` nu au pornit, cu eroarea herdr `agent_name_taken`. Cauza, reprodusă pe viu: codex pornise în dialogul „Update available” (Update now / Skip / Skip until next version) și rămăsese blocat; herdr a răspuns `agent_not_ready`, runner-ul a repornit agentul cu același nume, iar numele era deja al agentului blocat. A doua eroare o ascundea pe prima.

| Ce s-a văzut | Ce face runner-ul acum |
|---|---|
| Dialogul de actualizare al lui codex bloca pornirea. | Îl sare cu Esc (`actualizare_sarita` în jurnal). Nu alege niciodată „Update now”: ar rula un script descărcat din rețea. |
| Agentul blocat la pornire era repornit peste el însuși. | După `agent_not_ready` nu mai urmează o a doua pornire: runner-ul așteaptă ca agentul să ajungă la prompt, iar dacă nu ajunge, eroarea spune ce e pe ecran. |

Calea cu Esc nu a putut fi probată pe viu după reparație: la încercările următoare dialogul nu a mai apărut. Tasta vine din textul dialogului („esc skip”).

**v0.2.10+8 (24.11.2026).** Un test adus de 0.2.10+7, scris pe Windows, pica pe macOS: simula Windows cu o cale scrisă cu `\`, pe care `Path` de pe macOS nu o desparte. Testul folosește acum o cale cu `/`; codul runner-ului e neschimbat.

Cât durează o critică, din toate rulările măsurate: codex 1 min 14 s, Gemini 1 min 01 s, vibe 46–56 s, opencode 4 min 08 s, grok 14 min 02 s. Meta-Agentul: 6 min 35 s pe Opus față de 1 min 19 s pe codex-astra la verificările de rutină.

**v0.2.10+3 (24.11.2026): Windows.** Instalat pe un Windows 11 cu herdr 0.9.5 (panouri PowerShell), Git Bash și Python 3.14. Pe macOS comportamentul rămâne același.

| Ce s-a văzut | Ce face acum |
|---|---|
| Hook-ul cădea la fiecare „superboris”: Python scria răspunsul în cp1252, unde nu există „ț”. Runner-ul nici nu pornea: `import fcntl`. | Hook-ul și runner-ul citesc și scriu UTF-8 (fișiere, ieșire, herdr). Zăvorul registrului e `msvcrt.locking` pe Windows, `flock` în rest. |
| `os.kill(pid, 0)`, întrebarea „mai trăiește rularea care ține tabul?”, oprește procesul pe Windows. | Pe Windows se întreabă prin `OpenProcess`, fără să atingă procesul. |
| herdr dă shell-ul ca `C:\WINDOWS\…\powershell.exe`: agentul ieșit din tab nu era recunoscut. | Numele se ia fără cale și fără `.exe`; `powershell`, `pwsh` și `cmd` sunt shelluri. |
| Căile cu `\` din briefuri ajung stricate la un agent care lucrează în Git Bash (`echo GATA > C:\Users\…`). | Căile date agenților și comenzilor au `/`. |
| Cheia scrisă în `~/.codex/config.toml` (`[projects."C:\Users\…"]`) e TOML invalid: `\U` e o secvență de escape. | Pe Windows cheia e scrisă ca de codex însuși: șir literal, cu litere mici. |
| O verificare oprită la timeout lăsa în viață procesele MSYS (`sleep`), care țineau runner-ul în așteptare. | Verificarea rulează în Git Bash, într-un Job Object: la timeout se oprește tot. |
| `ln -s` din Git Bash, fără Developer Mode, copiază folderul în loc să-l lege. | `install.sh` face o legătură simbolică dacă poate, altfel o joncțiune; niciodată o copie. |

**v0.2.10+7 (24.11.2026): prima rulare pe viu pe Windows.** O probă mică (`proba_windows`: un nod care trebuie aprobat, unul cu verificarea greșită intenționat, unul dependent de el) a rulat cu agenți reali în panouri PowerShell. Echipa s-a deschis, iar codex și Gemini (agy) au judecat planul în același timp, în 1–2 minute. După aprobare: `numara` aprobat în 2,9 minute (opencode, verificare în Git Bash, critic codex în 40 s), `cade` respins exact la comparația greșită intenționat, `raport` blocat, exit 2. Builderul și-a rulat singur verificarea cu `graf.py verifica`.

| Ce s-a văzut | Ce face acum |
|---|---|
| Criticul Gemini a rulat `bash` din panoul lui PowerShell și a nimerit în WSL (lansatorul din `Microsoft\WindowsApps`), apoi a judecat toate verificările ca stricate; în PowerShell nici `test` nu există. codex a găsit singur Git Bash. | Briefurile spun pe Windows unde rulează verificările și dau comanda `graf.py verifica <graf.yaml> <nod>`, care o rulează exact ca runner-ul. Runner-ul nu ia niciodată un lansator WSL drept Git Bash. |
| `echo GATA > fișier` din Windows PowerShell scrie UTF-16 cu BOM. Runner-ul citea fișierul gata al builderului ca UTF-8: nodul cădea cu `UnicodeDecodeError` (reprodus pe codul din 0.2.10+3). | Fișierele scrise de agenți se citesc după BOM, apoi ca UTF-8, apoi în pagina de cod a sistemului. |
| Un fișier UTF-16 trecea de scanerul de secrete drept binar. | Scanerul citește UTF-16 cu BOM; pe Windows, și fișierele din pagina de cod a sistemului (`Set-Content`). |
| `Get-Content` din Windows PowerShell citea un brief fără BOM cu diacriticele stricate (probat pe mașină; PowerShell 7 le citește bine). | Fișierele scrise pentru agenți au BOM pe Windows. |
| O cale cu spații (`C:\Users\Nume Prenume\…`) ar fi rupt pornirea agy/vibe și comanda de validare dată plannerului. | Agentul TUI pornește cu `& "…"`; căile din comenzile generate stau între ghilimele. |
| Planul scris de Claude avea verificări prea slabe (treceau un script fără rând nou la sfârșit sau cu cod de ieșire nenul): le-au prins ambii critici. | Regulă nouă în `reguli_planner.md`, cu ce e altfel pe Windows (`$(...)` taie doar `\r\n` de la sfârșit; `bash` din PATH-ul unui agent poate fi WSL). |
| La revizia independentă: un fișier UTF-16 trunchiat (agent oprit la jumătatea unui `>`) scăpa de scanerul de secrete; în modul UTF-8 al Python, rezerva pentru `Set-Content` ar fi citit UTF-8 în loc de pagina ANSI. | Scanerul decodează UTF-16 cu înlocuire; rezerva folosește `locale.getencoding()`. |

**v0.2.12 (26.11.2026): herdr ca în skill-ul oficial.** Runner-ul a fost comparat cu skill-ul oficial herdr (`herdr --skill`, herdr 0.9.5), iar acolo unde se abătea, s-a aliniat la el. Proba pe viu dinainte: qwen, codex și opencode porniți cu `agent start`, întrebați cu `agent prompt --wait` și citiți cu `agent read`. Toți au răspuns corect.

| Ce s-a văzut | Ce face acum |
|---|---|
| agy pornea ca TUI (`pane run` + `send-text`, o pauză fixă de 12 s), pe motiv că herdr nu-i vede starea. Pe viu, agy pornit direct e recunoscut (`agent: agy, idle`), iar `prompt --wait` întoarce în 9 s. Ce îl ascundea era aliasul `agy` (wrapper-ul `agy_click.py`), care îl pune sub Python: `agent start` expira. | agy pornește cu `agent start --kind agy`, ca ceilalți. În panoul lui, înainte, `unalias agy` (nu pe Windows). |
| Într-un folder neîncrezut, agy arată „Do you trust the contents of this project?”, iar herdr îl raportează `idle`, nu `blocked`. | `incredere_agy` rămâne înainte de pornire. Dacă dialogul apare totuși, pornirea cade și agentul nu primește nimic. opencode nu cere încredere (probat în folder nou). |
| Sarcina se retrimitea dacă în 20 s nu se vedea lucru, apoi din nou în ghiontul de la 90 s („dacă nu ai primit sarcina…”). Skill-ul oficial interzice retrimiterea: un prompt fără activitate nu dovedește că n-a ajuns. | Sarcina se trimite o dată, cu `agent prompt --wait --timeout 15000`. `agent_prompt_stalled` se notează (`prompt_fara_activitate`) și nu se retrimite nimic. Un agent care n-a fost văzut lucrând în 90 s e `tacut`, iar sarcina se predă. Ghiontul („creează fișierul gata”) îl primește doar cine a lucrat. |
| Un ecran care se mișcă (ecranul de pornire) ținea agentul „activ” chiar când herdr îl vedea `idle`: fără retrimiterea de la 20 s, nodul ar fi stat până la timeout. | Când herdr spune `idle` sau `done`, starea lui bate mișcarea ecranului. |
| Citirea, starea și oprirea turei mergeau prin panou (`pane read --source recent`, `pane get`, `pane send-keys`). | Pentru agenții recunoscuți: `agent read --source recent-unwrapped`, `agent get`, `agent send-keys`. Panoul rămâne pentru teste (`shell`), pentru vibe (herdr nu are kind `vibe`) și ca rezervă când agentul a ieșit. |
| `agent wait --until idle --until done` înainte de golirea contextului. | `agent wait` simplu (implicit idle, done sau blocked). |
| La revizia independentă: acceptarea dialogului de încredere (`down` + `enter`, scrisă pentru claude) ar fi ajuns și la agy, unde `down` mută selecția de pe „Yes, I trust this folder”. | Tastele se trimit doar lui claude. |
| La a doua revizie independentă: agy și grok pot fi idle cât lucrează în fundal (o spune și skill-ul oficial). Cu regula „idle bate ecranul”, un agent care încă lucra ar fi fost predat ca tăcut. | Mișcarea ecranului se ignoră doar la un agent nevăzut niciodată lucrând. `prompt --wait` reușit înseamnă că agentul a fost văzut lucrând: tura scurtă fără fișierul gata primește ghiontul, nu predarea. |
| La a treia revizie independentă: un `unalias` refuzat de herdr ar fi oprit pornirea lui agy; un agent intrat într-un dialog chiar înainte de ghiont (herdr refuză promptul cu `agent_blocked`) ar fi oprit nodul cu o excepție. | `unalias` e doar curățenie (`check=False`). La `agent_blocked`, ghiontul se consideră folosit, iar regula de 2 minute pentru „blocat” decide. |
| Tot de la testul rundei a treia: cu starea `unknown`, „văzut lucrând” se citea doar din ecran, iar semnalul de la `prompt --wait` se pierdea. | Un agent e văzut lucrând dacă herdr l-a văzut (`working` sau `prompt --wait`) sau, când starea nu e idle/done, dacă i s-a mișcat ecranul. |

Neschimbat, după decizia utilizatorului: pornirea lui codex (încrederea în `config.toml`, Esc pe dialogul de actualizare). La fel au rămas taburile câte unul pe agent, care sunt topologia cerută de graf, și acceptarea dialogului de încredere al lui claude, autorizată pe 22.11.

**v0.2.13 (26.11.2026): explicația de pe prima pagină.** Doar documentație, fără schimbări de cod. README-ul începea direct cu instalarea, iar cine deschidea repo-ul nu afla ce face metoda și de ce. Acum are, înaintea instalării, trei secțiuni: „Ce face, pe scurt”, „De ce așa” (cele trei observații din rulări: analiza târzie, autorul care își aprobă lucrarea, cotele epuizate) și „Cum decurge o rulare” (cei cinci pași și un nod din `graf_exemplu.yaml`). Faptele au fost verificate pe `graf/SKILL.md`, `graf/agenti.yaml` și `graf.py`. Revizia independentă a prins patru formulări greșite în prima variantă, reparate: escaladarea are loc la fiecare respingere, nu după încercările permise; excepția opencode (credite DeepSeek) lipsea de pe prima pagină; la revizia planului judecă cei doi critici, iar Meta-Agentul aplică; proba verificării o face Claude, runner-ul n-o impune. A doua revizie a mai cerut patru precizări, făcute: motivul analizei legat de rulările din 22.11, „gata” = comandă doar unde nodul are `verificare`, retro-ul arată durate și timp, nu bani, analiștii sunt pe codex/Gemini/vibe doar implicit.

**v0.2.14 (26.11.2026): hook-ul tace la rapoartele subagenților.** În timpul livrării 0.2.13, raportul unui subagent revizor a ajuns la Claude ca prompt (`Another Claude session sent a message:` + `<agent-message from="…">…</agent-message>`). Pentru că menționa cuvântul, hook-ul a activat metoda și a citit „fără aprobare” ca opțiune. Claude n-a pornit nimic, pentru că mesajul nu era al utilizatorului. Acum `agent-message` e printre blocurile generate de sistem, iar un bloc rămas neînchis e tăiat până la capăt, ca `task-notification`. Testele noi pică pe 0.2.13 și trec acum; textul scris de utilizator după un astfel de bloc activează în continuare.

**v0.2.15 (26.11.2026): paralelism în planuri.** Runner-ul pornea deja în paralel orice nod cu dependențele aprobate, dar planurile ieșeau lanțuri. În jurnalele a 9 rulări reale, concurența medie a nodurilor a fost 1,00–1,51. În 5 din 6 planuri cu teste, un singur nod `teste` era rădăcina tuturor (39,7 din 52,6 min de execuție la Dashboard_Robot_Paralel). Regula scrisă („paralelizează ce e independent”) exista deja în `planner_extra.md` și nu ajungea: runda o face verificabilă în cod. Ținta, specificația, criteriile C1–C14 și dovezile sunt în `docs/JURNAL_paralelism.md`.

| Schimbare | De ce | Cum s-a verificat |
|---|---|---|
| Teste pe modul: `teste_<modul>` → `<modul>`, `protejat` doar cu testele modulului; un singur nod `teste` doar la un singur modul, la fișiere comune sau când testele cer cod din alt modul | nodul `teste` unic serializa tot planul | textul plannerului, al SKILL-ului și al criticilor planului; `graf_exemplu.yaml` în forma nouă, validat de test |
| Câmpurile `intrari` și `resurse`; `graf.py valideaza` acceptă și `graf.yaml` întreg; muchie fără fișier consumat sau resursă comună, scriere comună, `protejat` peste `iesiri`, citire a unui fișier scris de un nod neordonat și resursă comună între noduri neordonate → `INVALID`; lanț, „poate fi împărțit” și lățime peste `max_taburi` → avertisment | testul „se poate descrie fără rezultatul celuilalt?”, aplicat de mașină, nu de planner | teste care pică pe codul vechi; pe copiile celor 20 de foldere `_graf` din `~/Downloads` (29 de cazuri cu `plan_efectiv.yaml`): 0 excepții, erori doar „fără `intrari`” și cele 3 hazarduri reale `protejat`×`iesiri` de la fanuc; five-bar completat cu `intrari` corecte → OK, cu un fișier greșit → `INVALID` |
| Comparația căilor identică pe macOS și Windows (`\`, `~`, căi absolute, `..`, majuscule, `/private/tmp` ↔ `/tmp`, `C:/` ↔ `/c/`); două tipare se suprapun dacă există o cale potrivită de amândouă (`src/*.py` și `src/a*`), `[` e literal (rutele Next.js) | utilizatorul lucrează pe ambele; revizia 2 a găsit că două glob-uri care se intersectează scăpau de regula scrierii comune | teste cu căi Windows simulate și cu perechi de tipare; Windows real neprobat |
| Evenimentul `forma` (după revizia planului, după `graf_nou`, după Meta), lățimea în `graf_propus.md`, raportul determinist la criticii planului; Meta respinge doar hazardurile noi de scriere comună | ca poarta să ajungă la cei care decid planul | teste |
| `retro.md` arată concurența măsurată pe segmente (evenimentul nou `pornire`, ordinea liniilor din jurnal) | intervalele brute dădeau 1,58 la fanuc; segmentele dau 1,31 (jurnal vechi, fără `pornire`) | test cu doi builderi ținuți până sosesc amândouă briefurile (pică pe un runner serial); teste pe evenimente sintetice |
| Comenzile generate (`verifica_analiza`, `VALIDEAZA`, nodul `plan` din `auto`) folosesc interpretorul runner-ului: reparația a intrat în `main` în paralel, prin 0.2.11 (`python_curent`); la merge s-a păstrat varianta din `main` | pe macOS `python3` era 3.15 fără PyYAML, pe Windows poate fi aliasul din WindowsApps | testele C12 din `test_paralelism.py` o acoperă și pe ea: cu `python3` = 3.15 în PATH, suita trece (pe `main` dinaintea lui 0.2.11: 8 eșecuri) |

Specificația a trecut întâi prin trei lentile independente (28 de observații, 4 blocante, între care: `protejat` justifica orice muchie spre nodul de teste, deci poarta nu prindea tocmai tiparul măsurat). Implementarea a trecut prin alte trei (12 constatări: 10 reparate cu test, 1 respinsă ca nereproductibilă în repo) și printr-un critic de completitudine, apoi prin patru runde de revizie independentă pe diff (runda 2: glob × glob; runda 3: folder × tipar și `valideaza` fără efecte; runda 4: citirea fără muchie spre producător și deciziile Meta lângă noduri deja aprobate; toate reparate cu test). Suita, la livrarea 0.2.15: 346 → 469 de teste (cu cele aduse de 0.2.11 și 0.2.12), verzi pe Python 3.13 (cu `python3` 3.15 și 3.13 în PATH) și 3.14.

**v0.2.17 (26.11.2026): ce a rămas după 0.2.15.** Ținta, specificația R1–R5, criteriile K1–K9 și dovezile sunt în `docs/JURNAL_ramase.md`. Versiunea 0.2.16 a rămas nefolosită (vezi v0.2.18).

| Schimbare | De ce | Cum s-a verificat |
|---|---|---|
| Hook-ul tace la `<cross-session-message from=…>` | pe 26.11 mesajul altei sesiuni („nu ating superboris…”) a activat metoda; în transcriere, mesajul ajunge la hook ca prompt de sine stătător, cu originea `peer` (ipoteza inițială, cu `</system-reminder id=…>`, era greșită) | forma exactă din transcriere, cu preambul și coadă, închisă și neînchisă: tace; omul care pomenește eticheta goală sau citată între backtick-uri și scrie cuvântul: activează (forma completă cu `from=`, în proză, taie restul mesajului, ca la `agent-message`) |
| `restaureaza` ocrotește vecinii porniți (nu doar pe cei care rulează), cu potrivire canonică a căilor; fișierul șters de vecin nu reapare; `protejat: [folder/]` ocrotește tot folderul | un vecin aprobat își vedea lucrarea readusă la copia veche, iar nodul curent era respins de patru ori | matrice pe starea vecinului și pe formele căii (pe codul vechi pică doar rândurile `aprobat`, `coordonare`, `esuat` și formele netratate), strămoși direcți și tranzitivi |
| Fragmentul plannerului se verifică înaintea criticilor și la aprobare: eroarea e feedback, nu excepție în fir | un fragment greșit trecea de critici și cădea abia la aprobare, cu plannerul `esuat` fără explicație | scriere comună, YAML rupt, tipuri greșite, ciclu, cursa cu Meta, `reia` pe planner |
| Scrierile în afara `iesiri` ale oricărui nod ajung în jurnal și la critici | în locul worktree-ului pe nod (folderele rulărilor nu sunt de obicei repo-uri git), cu acordul utilizatorului | fișier nedeclarat raportat; cel declarat (al oricui), fișierele de consolă și nodul fără `iesiri`: nimic |
| `id` duplicat sau lipsă → eroare cu poziția; `/` final = folder explicit; `**/` = zero sau mai multe foldere și în poarta statică | minore din reviziile 5–7; `**/` l-a găsit verificarea coordonatorului | teste pe `valideaza`, `run`, `resume`, `suprapuse`; copiile grafurilor reale: neschimbate |

Specificația a trecut întâi prin două lentile independente (22 de observații, între care: potrivirea `fnmatch` din `restaureaza` ar fi lăsat neocrotiți vecinii în 6 din 9 forme de cale, iar un test „existent” cerut de criterii nu exista). Implementarea a trecut prin trei lentile (11 constatări: 7 reparate cu test, 4 respinse cu motiv) și printr-un critic de completitudine. Suita: 472 → 559 de teste, verzi pe Python 3.15, 3.13 și 3.14.

**v0.2.18 (26.11.2026): ordine în repo.** Doar documentație și GitHub, fără schimbări de cod. Numărul 0.2.16, rezervat pentru acest PR, a rămas nefolosit, pentru că 0.2.17 a fost livrat înaintea lui. Un audit independent, făcut ca de un evaluator din afară, a găsit și s-a reparat: release-uri lipsă pentru `v0.2.12`–`v0.2.14` (create, cu arhiva `git archive` a etichetei; `v0.2.11` și-a primit arhiva); `delete_branch_on_merge` oprit și repo-ul fără topic-uri (reparate în setări); două ramuri vechi deja îmbinate (`windows-port`, `windows-pe-viu`, șterse cu acordul autorului); workflow-urile `CI` și `Release`, care picau în 3 s la fiecare commit din cauza facturării (dezactivate până la deblocare); jurnalele paralelismului și ale rundei 2 lăsate cu pași nebifați și o cifră de teste fără dată. README-ul are acum un rezumat în engleză, iar CONTRIBUTING spune pe față că protecția lui `main` nu e disponibilă pe planul Free și cum se face release-ul cât timp Actions nu pornesc.

**v0.2.19 (26.11.2026): herdr la maximum.** Utilizatorul a observat că repo-ul nu știe de skill-urile herdr. Comparat cu herdr 0.9.5: codul vorbea cu herdr ca în skill-ul oficial (din 0.2.12), dar skill-urile graf și superboris nu încărcau skill-ul oficial, nu verificau `HERDR_ENV` și `herdr status`, iar integrările de stare ale agenților nu erau verificate deloc. Pe Mac, cele ale lui grok (v2 < v3), agy (antigravity-cli, v3 < v4) și qwen (v1 < v2) erau învechite, deși exact pe starea lor se sprijină runner-ul (tăcut, lent, blocat). Au fost actualizate cu acordul utilizatorului (copii ale hook-urilor vechi în `~/.claude/backups/herdr-integrari-2026-11-26`). Dacă de aici veneau promptul „pierdut” al lui grok și agy idle în fundal, se vede doar la o rulare pe viu. Acum runner-ul notează integrările învechite la pornire, anunță aprobarea și sfârșitul prin `herdr notification show`, iar `install.sh` pune skill-ul oficial. Probă pe herdr-ul real: parsarea prinde cele 18 rânduri ale lui `integration status`, iar notificarea apare (`shown: true`). hermes e în `agenti.yaml`, dar nu e instalat pe Mac: integrarea lui lipsă nu se semnalează. Izolarea nodurilor paralele cu `herdr worktree` vine separat, cu plan.

**v0.2.20 (26.11.2026): cele trei rămase după 0.2.17.** (0.2.19 e PR-ul #29.)

| Schimbare | De ce | Cum s-a verificat |
|---|---|---|
| Copia lui `protejat` stă pe disc (`_graf/instantanee/<nod>/`), comparată fișier cu fișier, ștearsă la sfârșitul nodului | `protejat: [folder/]` ținea în memorie tot folderul; bun la teste, nu la date mari | vârful de memorie la 8 MB protejați: sub 1 MB (pe codul vechi, peste 8 MB); restaurarea fișierului modificat și a celui șters; copia ștearsă după nod; numele folderului nu iese din `_graf` |
| Runner-ul ține amprenta definiției aplicate din fiecare fragment (`stare.din_fragment`); aceeași definiție se sare, versiunea lui Meta rămâne | un planner reluat după ce Meta i-a modificat un nod primea „id duplicat” în loc să meargă mai departe; unul scos de Meta ar fi revenit | Meta modifică / scoate nodul, apoi plannerul e reluat (direct și pe viu, cu `reia`); după `resume`; control: o definiție nouă rămâne eroare |
| Antet PEP 723 în `graf.py` (PyYAML), hook și `livrare.py` (pytest, PyYAML); SKILL-urile pornesc runner-ul cu `uv run --script`; `install.sh` pune hook-ul pe uv | `python3` din PATH e Homebrew, iar o versiune minoră nouă vine fără PyYAML și runner-ul nu mai pornește | `graf.py valideaza` și hook-ul rulate prin uv cu un PATH fără `python3`; pe `graf.py` fără antet, testul pică pe `No module named 'yaml'`; offline (`UV_OFFLINE=1`) și pe 3.10; instalarea cu și fără uv, hook vechi mutat, comandă scrisă de mână lăsată |

Revizia 1 pe diff: un glob recursiv (`**/*.txt`) își copia propria copie de sub `_graf` la nesfârșit (`File name too long`); acum nicio intrare din `protejat` nu ia `_graf`, nici starea runner-ului, pe care `**/*` o lua și pe codul vechi. Tot de acolo, folderul copiei poartă un sufix din amprenta id-ului, ca `Build` și `build` să nu-și șteargă copiile pe APFS. Ambele au acum test, care a picat întâi. Respinse: copia ștearsă de un builder care golește `_graf` (atunci se pierd și starea, și fișierele `gata`, nu doar protecția); același nod, identic, venit din fragmentele a doi planneri e sărit (așa era și înainte, pentru că e identic cu cel din graf); hook-ul prin uv măsurat: 65 ms, față de 21 ms cu `python3`.

Revizia 2 pe diff (după îmbinarea lui 0.2.19): cu `graf.yaml` direct în folderul rulării (`_graf` = folderul rulării), excluderea lui `_graf` din revizia 1 lăsa `protejat` fără nimic; acum se sare mereu doar folderul copiilor, iar `_graf` doar când e subfolder. Copiile sunt numerotate, deci un `protejat` cu `..` nu mai scrie în afara folderului lor. `install.sh` trece hook-ul pe uv doar dacă uv chiar îl pornește (altfel hook-ul ar tăcea la fiecare prompt). Toate trei, cu test care a picat întâi. Lăsate: dependențele din antet nu sunt fixate pe versiune și hash (CI-ul are `requirements-ci.lock`; uv ia ultimul PyYAML la prima rulare, apoi din cache); CI nu are uv, deci testele cu uv se sar acolo; `filecmp` cu aceeași mărime și același `mtime` (încercat, fără caz concret; reparat în revizia 3).

Revizia 3 pe diff: o cursă reală, găsită la citire. Când Meta reia nodul, bucla poate porni firul nou înainte ca cel vechi să ajungă la ștergerea copiei, iar cel vechi o ștergea pe a celui nou (`FileNotFoundError` la restaurare, nod `esuat`); acum fiecare fir are folderul lui, iar copiile rămase de la un proces oprit se șterg la pornirea execuției. Tot de acolo: cache-ul lui `filecmp` (după mărime și `mtime`) se golește la fiecare restaurare, deci o rescriere cu `mtime` păstrat (`cp -p`) se vede; fără uv, `install.sh` sugerează și regula pentru `python3 -u`. Toate trei, cu test care a picat întâi. Lăsat: mesajul când un nod scos de Meta lipsește unui nod din același fragment reluat (eroarea „dependență necunoscută” e corectă, doar nu spune că Meta l-a scos).

Suita: 559 → 597 de teste (cu 0.2.18 și 0.2.19 îmbinate), verzi pe Python 3.15 (`python3`), apoi pe 3.13, 3.14 și 3.10 prin `uv run --no-project --with pytest --with pyyaml` (pe 3.10 se sare testul antetului PEP 723: `tomllib` apare în 3.11).

**v0.2.21 (26.11.2026): Claude preia când un agent nu merge.** La proba pe viu a integrărilor (`~/Downloads/proba_integrari_herdr`), qwen și agy au mers din prima, iar grok, pornit odată cu ei, a dat `prompt_fara_activitate` și apoi „tăcut”; nodul lui, cu `doar: true`, a picat fără rezervă. Utilizatorul a cerut ca în asemenea cazuri să preia Claude, cu Opus sau Sonnet, imediat, și la nodurile cu listă impusă. Acum o predare din motive de „nu merge” (tăcut, epuizat, blocat, închis, pornire eșuată) încearcă întâi lista `preluare` din `agenti.yaml`, apoi lanțul. Regula familiilor rămâne strictă la critici. Abaterea de la „Claude-ul utilizatorului stă la urmă” e voită și limitată la preluare. Testele noi (8) pică pe 0.2.20.

**v0.2.22 (26.11.2026): învățare recursivă.** Al treilea skill, `invatare/`, cerut de utilizator („recursive learning implementat în tine aici”): un singur sistem pentru sesiunile Claude Code și pentru superboris; lecții și din greșelile proprii; hook-urile și testele de escaladare doar cu acordul utilizatorului. Ținta, specificația, criteriile I1–I9 și dovezile sunt în `docs/JURNAL_invatare.md`. Versiunea 0.2.21 e PR-ul #33.

| Schimbare | De ce | Cum s-a verificat |
|---|---|---|
| Registru de lecții cu patru destinații și scara text → pas de procedură → hook/test | pe 26.11 regula scrisă „paralelizează ce e independent” n-a ținut până n-a devenit poartă în cod: o lecție încălcată din nou trebuie urcată, nu rescrisă | teste pe copii ale fișierelor reale; 20 de procese simultane: 20 de ancore distincte |
| Hook-ul `Stop`: markeri aleși din transcrieri reale, câmpurile structurate ale transcriptului, trepte (blocare / coadă), fail-open | markerii scriși din cap prindeau 0 din corecturile reale; rezumatul de compactare și nodurile graf dădeau fals-pozitive | 218 transcrieri reale măsurate (pe loc, fără copiere); recall și precizie pe cazurile reale ca teste |
| Paznicul destinației `~/CLAUDE.md`: o corectură văzută de hook în sesiunea curentă autorizează o singură lecție, în 6 ore | revizia de siguranță: altfel un text din pagini sau unelte ajungea în fișierul încărcat de toate sesiunile, declarat „corectura”; revizia pe diff: o singură corectură autoriza oricâte lecții, 24 de ore, din orice sesiune | teste: fără corectură văzută, una de 7 ore, alta din altă sesiune, a doua lecție din aceeași corectură, 6 procese pe 2 corecturi → exact 2 lecții |
| Măsurarea: expunere, precizie pe marker, efectul escaladărilor; propuneri automate de lecții despre procedura de învățare | fără numitor, „recursiv” rămânea pe hârtie | teste pe evenimente; efectul nu se afișează ca cifră sub 5 sesiuni |
| Meta-Agentul nu mai dublează o regulă; `graf.py reguli` cu aceeași asemănare | regulile repetate erau dovezi de încălcare pierdute | rulări cu herdr fals; fișierele din repo neatinse |

Specificația a trecut prin două lentile independente pe date reale (22 de observații, 5 blocante), implementarea prin trei lentile (19 constatări: 15 reparate cu test, 4 respinse) și printr-un critic de completitudine; coordonatorul a mai adăugat paznicul global (respins inițial de reparator ca „decizie de specificație”) și testele care nu mai depind de numărul lecțiilor reale. Revizia independentă pe diff (11 constatări: 2 medii, 9 minore) a dus la șase reparații, fiecare cu test care pica: o corectură = o lecție, în 6 ore, doar din sesiunea curentă (registrul căuta id-ul în `CLAUDE_SESSION_ID`, dar Claude Code îl pune în `CLAUDE_CODE_SESSION_ID`); corectura repetată se numără din nou (deduplicare după uuid-ul mesajului, nu după text); filtrul superboris se încarcă o dată pe proces; „reține” doar ca imperativ și „să nu” fără persoana I plural (pe 251 de transcrieri reale: aceleași 11 semnale puternice ca înainte); pragul de dublură al regulilor Meta urcă la 0,15; hook-ul de prompt nu mai citește transcriptul când n-are nimic de predat. A doua rundă (6 constatări, niciun blocant): paznicul global e o barieră de procedură, nu de securitate (un model cu Bash poate scrie singur starea sesiunii), acum spus în `invatare/SKILL.md` și în CHANGELOG; destinațiile `memorie`, `superboris:<rol>` și `invatare` fără paznic, respinsă ca decizie de proiect (primesc text scris de model, ca memoria Claude Code și regulile Meta-Agentului; `reguli_securitate.md` e refuzat); reîncercarea unei lecții de memorie după un eșec parțial lua alt slug (al doilea fișier și al doilea rând în `MEMORY.md`), reparată cu test; o ramură moartă scoasă; restul notate mai jos. A treia rundă (8 constatări, niciun blocant): regula Meta se compara cu tot registrul, deci o lecție globală sau a altui rol, asemănătoare, o arunca și primea o încălcare pe care n-o făcuse nimeni (reparat: doar lecțiile `superboris:<rol>`); potrivirea ieșise de sub lacăt, iar două noduri Meta cu aceeași regulă o scriau de două ori (reparat: lacăt propriu, nu `self.lock`); testul acestei curse a găsit încă una, `_invatare()` care punea `None` în cache înaintea importului (reparat: sub lacăt); un `TimeoutError` la pornirea sesiunii oprea restul pornirii (reparat). Respinsă cu date: sesiunile care încep cu un brief sunt tratate ca workeri — din 242 de sesiuni reale, 90 încep așa și toate sunt workeri graf, cu cwd-ul proiectului (nu `/_graf/`), deci fără această verificare ar fi fost luate drept sesiuni umane. Suita: 575 → 869 de teste (cu cele aduse de 0.2.20), verzi pe Python 3.15, 3.13 și 3.14. Pe parcurs a căzut limita de 5 ore a abonamentului: verificarea a fost reluată după.

**v0.2.24 (26.11.2026): ritmul ca semnal și orele verificate la livrare.** După livrarea 0.2.22, două urmări ale primului retro real, cu acordul utilizatorului. Versiunea 0.2.23 e rezervată PR-ului din ramura `optimizare`.

| Schimbare | De ce | Cum s-a verificat |
|---|---|---|
| Markeri slabi pentru nemulțumirea de ritm („nu e ok”, „prea încet/lent”, „mai repede”) | corectura „span more agents, lucrează mai repede, nu e ok, prea încet lucrezi” n-a fost prinsă de hook | pe 1024 de mesaje umane reale: 9 potriviri, 8 cereri de ritm sau de repartizare a agenților; a noua („ai zis că nu e ok”) e o citare, deci citările (zis/spus/zici/zic că) sunt excluse; și formele flexionate („prea lentă”); teste de recall și contraexemple |
| Pas obligatoriu în `livrare.md`, la „Pregătire”: orele din jurnal și din raportul pe PR se compară cu `git log` înainte de commit | lecția L57: o oră scrisă din cap, de 4 ori pe 26.11 | test care pica: pasul există în „Pregătire” |

Markerii sunt slabi, nu puternici: un semnal de ritm intră în coadă și se predă la promptul următor, fără o tură de retro în plus (o tură în plus ar încetini și mai mult).

**v0.2.25 (27.11.2026): optimizare și verificare.** Ramura `optimizare`, făcută de graful de agenți în rularea `graf_optimizare` și îmbinată cu main la 68d13f4. Versiunea 0.2.23, pe care 0.2.24 o rezervase ramurii, rămâne nefolosită: main a livrat întâi 0.2.24, iar versiunea nu coboară. Scanerul de secrete și nota de predare parcurg folderul rulării cu `os.walk`, fără să coboare în `.git`, `node_modules`, cache-uri și `_graf` (înainte: `rglob("*")` peste tot); un secret împreună cu un fișier protejat modificat dau acum ambele evenimente (`secret_in_cod`, `fisiere_protejate_modificate`); retro-ul sare liniile goale din jurnal; `stare_agenti.json` se fuzionează sub zăvorul `graf/stare_agenti.json.lock` (fiecare rulare recitește fișierul și aplică doar schimbările ei, deci contorii a două rulări simultane se adună). Hook-ul scoate blocurile de sistem în timp liniar: `citeste()` pe 5.000 de `<system-reminder> ` neînchise urmate de „superboris test” scade de la 1,27 s la 0,015 s, iar pe 20.000 de la 19,7 s la 0,064 s (la `<task-notification> `: 1,38 s → 0,0025 s și 21,7 s → 0,011 s), cu același rezultat; măsurat cu Python 3.15, cel mai bun din 3 rulări la 5.000, vechiul hook fiind `git show b16fca6:superboris/superboris_hook.py` scris în afara repo-ului. Regulile plannerului sunt contopite din 14 în 4, iar brieful builderului numește toți agenții la care poate ajunge o întrebare (`CATRE:`). grok și opencode au ieșit din lanțurile din `agenti.yaml` (commit 5fbdaab): erau lenți (o critică dura 14 min la grok, față de circa un minut la codex, Gemini și vibe). Suita: 886 de teste trec și 1 e sărit pe origin/main 68d13f4 (exportat cu `git archive origin/main | tar -x -C <folder temporar>`), iar acum 918 trec și 1 e sărit, cu `/opt/homebrew/opt/python@3.15/bin/python3.15 -B -m pytest -o addopts= -q -p no:cacheprovider`.

## 5. Ce a rămas

- **Învățarea n-a închis încă bucla pe date reale**: registrul pornește la instalare; primele încălcări, escaladări și măsurători vin din sesiunile următoare. Detectarea unei încălcări repetate depinde de retro (Claude o recunoaște, cu candidatele date de hook), nu e automată.
- **Paznicul global nu leagă textul lecției de corectură**: o corectură reală autorizează o singură lecție, dar textul îl scrie modelul, deci un model păcălit în timpul retro-ului poate folosi acea unică autorizare. Registrul păstrează citatul corecturii lângă lecție, pentru control.
- **Un crash între scrierea lecției și evenimentul ei** lasă în `~/CLAUDE.md` sau în memorie un rând cu ancoră, dar fără lecție în registru; `importa --scrie` îl leagă. Fără `CLAUDE_CODE_SESSION_ID` (comanda rulată de mână, dintr-un terminal), paznicul nu poate verifica sesiunea curentă și acceptă `--sesiune`-ul dat.
- **Paznicul global e o barieră de procedură, nu de securitate**: oprește calea „text din unelte declarat corectură”, nu un model care scrie singur `~/.claude/invatare/sesiuni/<id>.json`. Între procese ale aceluiași utilizator nu există o graniță mai tare; ce rămâne e permisiunea lui Claude Code pentru scrierea fișierelor.
- **Rămase din revizia PR #31 (rare sau fără pagubă)**: lacătul nu se reîmprospătează, deci un proces viu care ține `fisiere` peste 30 s (disc blocat) îl poate pierde; SessionStart scrie fără lacăt (un duplicat posibil la două porniri simultane cu același id) și numără doar `startup`, nu `resume` sau `clear`, deci numitorul ratelor e subestimat; ruperea unui lacăt părăsit are fereastra clasică de cursă între doi așteptători; restaurarea după o verificare eșuată poate suprascrie o editare a utilizatorului făcută în aceeași clipă; `graf.py` ține minte lipsa modulului `invatare` până la sfârșitul rulării; `install.sh` se oprește cu traceback, fără să scrie nimic, pe un `settings.json` cu hook-uri care nu sunt obiecte. Nedovedit pe viu: că agentul pornit cu `herdr agent start` moștenește `INVATARE_OPRIT` din shell-ul panoului (rămân excluderile după `/_graf/` și după brief).
- **Hook-urile învățării nu au rulat încă pe Windows**: lacătul portabil și căile sunt probate doar simulat; `$HOME` în comanda hook-ului presupune un shell de tip sh.
- **agy pe Windows** pornește acum cu `agent start --kind agy`, care cheamă `agy` din PATH, nu `%LOCALAPPDATA%\agy\bin`. Nu a fost probat pe Windows.
- **Sesiunile agy deschise de om prin aliasul `agy`** rămân invizibile pentru herdr (`agent list` nu le arată): wrapper-ul `agy_click.py` e procesul din prim-plan.
- **Izolare cu `git worktree` pentru noduri paralele**: nefăcută, la decizia utilizatorului (26.11). Nodurile paralele împart directorul; din 0.2.15 `valideaza` respinge scrierile comune, iar din 0.2.17 runner-ul raportează criticilor scrierile în afara `iesiri`. Scrierile nedeclarate ale unui vecin rămân neocrotite.
- **0.2.15 și 0.2.17 nu au rulat încă pe Windows real**: căile de Windows sunt simulate în teste; `os.walk` și `mtime` din raportul scrierilor (R5) sunt neprobate pe NTFS.
- **Dependențele din antetul PEP 723 nu sunt fixate** (`pyyaml`, `pytest`, fără versiune și hash), iar CI nu are uv: căile prin uv se probează doar local.
- **Fără uv**, comanda de rezervă din SKILL (`python3 -u …/graf.py`) folosește tot `python3` din PATH, care trebuie să aibă PyYAML. Pe Windows, uv nu a fost probat.
- **Comenzile generate conțin calea absolută a interpretorului** (din 0.2.11; prin uv, Python-ul mediului din cache-ul uv): o rulare reluată pe altă mașină, după dezinstalarea acelui Python sau după `uv cache clean` are nevoie de verificările regenerate.
- **Pe Windows, pe viu, s-a văzut doar drumul obișnuit** (proba din 24.11.2026: echipă, critici de plan în paralel, aprobare, builder, verificare în Git Bash, critic, nod respins, nod blocat). Nu au fost încă văzute pe viu: predarea la cotă epuizată, înlocuirea unui critic lent, întrebările între agenți, Meta-Agentul, criticul de sistem, analiza inițială și două rulări în același timp.
- **O probă cu eșec intenționat intră în statisticile agentului**: după proba de pe Windows, opencode a coborât în lanțul `mecanic` (o verificare picată și un nod eșuat la o aprobare); numerele au fost scoase de mână din `stare_agenti.json`.
- **grok, agy și opencode nu au comandă de golire a contextului**: în aceeași rulare, tabul lor de echipă își păstrează conversația de la un nod la altul. De la altă pornire, tabul e înlocuit (din 0.2.10+2).
- **Tasta de oprire a lui agy** nu a fost probată pe viu.
- **Taburile agenților din afara echipei** (Meta-Agentul, înlocuitorii, variantele de model) se deschid de fiecare dată din nou: 6–13 s la fiecare folosire.
- **Jurnalul nu are evenimente de sfârșit pentru builder și verificare**: duratele pe agent se deduc din fișierele `gata`, deci `retro.md` nu le poate arăta.
- **Sandbox-ul acoperă doar codex și agy** (`rulare.sandbox`, din 0.2.10+5); e oprit implicit. qwen, gemini și grok au flag de sandbox, dar neprobat; claude, vibe și opencode nu au. Rețeaua rămâne deschisă. Nicio rulare întreagă cu sandbox nu a fost făcută încă pe viu: probate sunt doar flagurile, pe câte o comandă.
- **Consolidarea regulilor învățate** o face tot un om sau Claude, după `/curata-reguli`; runner-ul doar arată ce e de făcut. Nu se știe automat care regulă „nu se mai reproduce”.
- **`meta: mereu`** rămâne implicit. Retro-ul arată acum costul Meta-Agentului pe declanșator; decizia se ia după primele rulări cu analiză. Măsurat pe 26.11 din jurnalele reale: nodurile din aval așteaptă verdictul Meta 0,5–9 min pe muchie, ~22 min pe drumul critic la fanuc.
- **Agenții orfani** de după o repornire nu mai pot păcăli runner-ul, dar pot încă edita fișierele proiectului până termină.
- **Starea agenților** (`stare_agenti.json`) e comună tuturor rulărilor; din 0.2.25 se fuzionează sub zăvorul `graf/stare_agenti.json.lock`, deci două rulări simultane nu-și mai pierd marcajele de cotă și contorii. Zăvorul nu acoperă alte procese care scriu fișierul fără runner (o editare de mână, un script): scrierea lor poate fi suprascrisă sau poate suprascrie.
- **Opțiunile din mesaj** („fără analiză”, „no approval”) se citesc oriunde apar în text, nu doar lângă cuvântul magic. Hook-ul spune din ce expresie a citit fiecare opțiune, iar Claude verifică dacă asta voia să spună.
- **Hook-ul și modul de culori** dau același răspuns pe mesajele scrise de om care au fost testate; pe intrări exotice (blocuri de sistem tastate de mână, litere Unicode rare) pot diferi.
- **Un mesaj cu zeci de mii de taguri de sistem neînchise** nu mai face hook-ul lent: din 0.2.25 scoaterea blocurilor e liniară (`citeste()` pe 20.000 de taguri neînchise: 0,064 s, față de 19,7 s înainte).
- **Verdictul criticului**: `aprobat()` din `graf/scripts/graf.py` decide pe prima linie nevidă, deci un titlu markdown deasupra lui APROBAT (de exemplu „# Răspuns pentru `teste_runner`”) e citit ca MODIFICARI. În rularea `graf_optimizare`, pe 26.11.2026, asta a escaladat degeaba nodul `teste_runner` (o iterație în plus, 23:55:06 → 23:59:28). `test_k_verdict` cere azi ca textul dinaintea verdictului să însemne respingere, deci sărirea titlurilor markdown rămâne de hotărât într-o rundă următoare.

## 6. Cum se vede dacă analiza ajută

Prima rulare reală cu analiză se compară cu cele două de mai sus, pe cifrele din `retro.md`:
- obiecțiile criticilor de plan (erau 15 și 13);
- intervențiile Meta de tip „adaptează” după noduri aprobate (erau 8 din 10 la fanuc);
- iterațiile nodului de teste (3 și 4);
- reporniri neplanificate ale runner-ului (4 la fanuc);
- minutele analizei față de minutele câștigate.

**v0.2.25 (27.11.2026): skill-ul herdr încărcat odată cu superboris.** La cererea utilizatorului, după rularea de test `patrulater_html`: hook-ul cuvântului magic și `superboris/SKILL.md` cer și skill-ul oficial `herdr`, ca orchestrarea să urmeze regulile lui. Intră și două reguli ale plannerului învățate pe 25.11 (`oferte_ai_chimica`), rămase până acum doar în copia instalată.

| Schimbare | De ce | Cum s-a verificat |
|---|---|---|
| Hook-ul și `superboris/SKILL.md` cer skill-ul `herdr` (în herdr, după verificarea opțiunilor) | comenzile herdr din rulare trebuie să respecte skill-ul oficial (ID-uri din JSON, `--no-focus`, închiderea doar a taburilor proprii) | `tests/test_hook.py::test_contextul_cere_si_skill_ul_herdr_dupa_verificarea_optiunilor_si_doar_in_herdr` (pică pe textul vechi); ieșirea hook-ului citită pe un prompt real |
| Regulile „Documente” și „Aprobare și decizii” în `reguli_planner.md` | învățate în rularea `oferte_ai_chimica`, nu ajunseseră în repo | erau necomise în working tree-ul copiei instalate (`git diff`), lipsă din `origin/main` |

**v0.2.26 (27.11.2026): ce a arătat rularea de test `patrulater_html` și două idei din articole.** Rularea reală pe Windows (codex fără cotă, grok și vibe ieșiți din taburi) a scos patru defecte. Utilizatorul a cerut două reguli: tabul agentului căzut se închide imediat, iar când un agent cade preia Claude. Din cele opt articole trimise de utilizator s-au luat doar ideile necesare: doza de reguli sintetice și lista de verificare descompusă. Rutarea Pareto, gruparea ierarhică a regulilor și al treilea critic la dezacord au rămas pe dinafară. Dezacordul se rezolvă deja conservator, prin MODIFICARI.

| Schimbare | De ce | Cum s-a verificat |
|---|---|---|
| Tabul agentului epuizat/ieșit se închide după predare | rămânea deschis și ocupa memorie (16 GB, rulări cu ~10 taburi) | `test_tabul_de_echipa_al_agentului_epuizat_e_inchis_imediat` |
| `agent_not_running` → predare | critica planului a căzut cu RuntimeError la grok | `test_agentul_care_nu_mai_ruleaza_intr_un_tab_suplimentar_e_predat_nu_cade_nodul` |
| Ora de reset absolută, pe rândul următor | codex ocolit 5 h în loc de ~2 zile | `test_ora_de_reset_scrisa_ca_data_absoluta_pe_doua_randuri` (ecranul real) |
| Claude preia și la criticii planului | cerut de utilizator; familia anthropic era exclusă strict | `test_criticul_planului_cazut_e_preluat_de_claude_chiar_daca_planul_e_al_lui_claude` |
| Doza de reguli Meta pe rulare | regulile sintetice degradează baza de reguli fără o limită | `test_peste_doza_regulile_meta_asteapta_in_reguli_propuse` |
| Lista de verificare per critic | cerințe descompuse, refolosite între iterații, editabile | `test_criticul_primeste_lista_lui_de_verificare_aceeasi_la_fiecare_iteratie` |
| Revizia PR #38: tabul de echipă al agentului care nu mai rulează se închide; data de reset invalidă sau trecută e ignorată | tabul rămânea orfan (exact cazul grok din echipă); `ValueError` făcea nodul să cadă | `test_tabul_de_echipa_al_agentului_care_nu_mai_ruleaza_e_inchis`, `test_o_data_de_reset_invalida_sau_trecuta_nu_strica_nodul` (3 cazuri; pică fără reparație) |
| Herdr-ul fals recunoaște pregătirea panoului pe Windows | 19 teste picau doar pe Windows | suita: de la 26 la 7 eșecuri pe Windows, cele 7 existau și pe main |


**v0.2.27 (27.11.2026): noduri paralele izolate.** Utilizatorul vrea câștig de timp din paralelism, dar rularea de test `patrulater_html` a ieșit lanț (lățimea [1, 1]): toate nodurile lucrau în același folder, iar conflictele se evitau doar prin „un fișier, un proprietar”, `protejat` și avertismente. Un agent care scrie fișiere temporare, rulează un build sau atinge un fișier vecin strica munca nodului paralel, iar poarta putea pica fals pe fișierele pe jumătate scrise ale vecinilor (regulă deja învățată în `reguli_planner.md`). De acum fiecare nod care poate rula deodată cu altul lucrează într-o copie proprie.

Decizia: **copie a folderului rulării în `_graf/wt/<nod>/`**, nu `git worktree add` și nici `herdr worktree create`.
- `git worktree` cere un repo și un commit: ieșirile dependențelor, analiza și fișierele utilizatorului sunt de obicei necomise, deci ar trebui copiate oricum, iar folderele rulărilor (Downloads, proiecte noi) des nu sunt repo-uri. Ar fi două mecanisme în loc de unul. Ar lăsa și ramuri și intrări în `.git/worktrees` de curățat în repo-ul utilizatorului.
- `herdr worktree create` deschide un workspace herdr pe fiecare worktree: e prea greu pentru un nod și ar muta taburile de echipă, care servesc multe noduri.
- Copie, nu hardlink: pe Windows și pe macOS multe unelte rescriu fișierul pe loc, iar cu hardlink ar schimba și originalul. `copy2` păstrează ora modificării, deci scanările „modificat în nod” (secrete, scrieri în afara `iesiri`, preluare) rămân corecte. Fără `_graf`, `.git`, `node_modules`, `.venv`, cache-uri (lista `FARA_RAPORT`).
- Copia stă sub `_graf`, deci sub folderul rulării când `_graf` e acolo: zona de scriere a sandbox-ului codex (`workspace-write` pe cwd) și a lui agy o cuprinde deja, iar fișierele `gata` și răspunsurile din `_graf` rămân scriibile. De aceea taburile pornesc tot în folderul rulării: o zonă egală cu copia ar bloca `gata`, iar agy cere încredere pe cale exactă, deci un cwd nou ar opri pornirea la dialogul de încredere. Agentul află din brief că lucrează în copie (`Director de lucru`, plus o frază care cere `cd` acolo).
- `auto` izolează un nod doar dacă există un alt nod neterminat (`asteapta`, `ruleaza`, `coordonare`) care nu-i e nici strămoș, nici urmaș. E lățimea nivelului > 1 din brief, plus cazul nivelurilor vecine care se suprapun în timp (un nod de pe nivelul 2 care pornește cât încă lucrează un frate de pe nivelul 1). Un graf-lanț nu plătește nimic.

| Schimbare | De ce | Cum s-a verificat |
|---|---|---|
| `rulare.izolare: auto \| niciuna`; copia în `_graf/wt/<nod>/` pentru nodurile care se pot suprapune | fișierele temporare și build-urile vecinilor nu se mai calcă | `test_doua_noduri_paralele_cu_acelasi_fisier_temporar_nu_se_calca` (pică pe codul vechi), cu controlul `test_fara_izolare_acelasi_scenariu_se_calca` |
| După aprobare, doar `iesiri` trec în rulare (noi, schimbate, șterse; folderele cu `/`), înainte de nodurile din aval | aval vede ieșirile dependențelor; restul copiei nu murdărește rularea | același test (nodul din aval vede `a.txt` și `b.txt`, `tmp.txt` nu ajunge), `test_un_folder_din_iesiri_si_un_fisier_sters_ajung_in_folderul_rularii` |
| Scrierile în afara `iesiri` din copie se raportează criticilor (față de `iesiri` proprii) | nu mai ajung nicăieri: o ieșire uitată se pierde | `test_scrierea_in_afara_iesirilor_ramane_in_copie_si_e_raportata`; `test_r5_fisierul_declarat_al_unui_nod_paralel_nu_apare[auto]` |
| Builder, critici, întrebări, `protejat`, secrete, poarta și `graf.py verifica` lucrează în copie | poarta judecă munca nodului, nu a vecinilor | `test_verificarea_ruleaza_in_copie_si_comanda_verifica_la_fel`, `test_protejatul_atins_in_copie_e_restaurat_si_lucrarea_respinsa` |
| Graf-lanț, `integrare`, `intrari: [.]`, nod fără `iesiri`, analiști, planneri: fără copie | nu au cu cine se suprapune sau citesc ori scriu tot | `test_un_graf_lant_nu_creeaza_nicio_copie` (control), `test_integrarea_si_nodul_care_citeste_tot_raman_in_folderul_rularii` |
| Copiile se șterg la aprobare și la final; a nodului eșuat rămâne, numită în retro; `run`/`resume` le șterg pe cele vechi | inspecție după eșec, fără gunoi pe disc | `test_copiile_se_sterg_la_final`, `test_copia_nodului_esuat_ramane_si_e_numita_in_retro_apoi_resume_o_sterge` |
| Cu sandbox, taburile rămân în folderul rulării (cuprinde copia și `_graf`) | zona de scriere egală cu copia ar bloca `gata` | `test_cu_sandbox_taburile_pornesc_in_folderul_rularii_care_cuprinde_copia_si_graf` |
| `izolare: niciuna` = comportamentul de dinainte; testele R2 (ocrotirea fișierelor vecinului în același folder) rulează pe ea | mecanismul vechi rămâne pentru cine îl alege | `test_izolare_niciuna_lucreaza_ca_inainte`, `test_r2_*` cu `izolare="niciuna"` |
| `planner_extra.md` și avertismentul „graf lanț” împing spre lățime; regula învățată despre poarta paralelă trimite la izolare | cu izolarea, nodurile cu `iesiri` disjuncte se paralelizează fără teamă; un lanț se justifică doar printr-un fișier consumat | `test_plannerul_afla_ca_nodurile_paralele_sunt_izolate` |

Rămâne deschis: nicio rulare pe viu cu izolare încă; o verificare sau un brief care scrie calea absolută a folderului rulării ocolește copia; un nod care are nevoie de `node_modules`/`.venv` le instalează în copie (costă timp, ar putea fi o legătură doar-citire); copierea unui folder mare la fiecare iterație reluată de Meta costă disc.

**v0.2.28 (27.11.2026): banca de evaluare.** Cerută de utilizator: superboris învață din rulări (reguli Meta, lecții, statistici pe agenți), dar fără o măsură fixă nu se vede dacă o regulă sau o schimbare de cod strică rezultatele, deci sistemul poate „învăța” zgomot. Banca e un set mic de sarcini de referință, rulate ca o rulare obișnuită și judecate de o poartă care nu e verificarea nodului: runner-ul poate aproba o lucrare pe care poarta o respinge. Runner-ul rulează în același proces, ca `graf.py run`: așa merge și pe herdr-ul fals din teste, fără cotă, și nu depinde de ce `python3` e în PATH.

| Schimbare | De ce | Cum s-a verificat |
|---|---|---|
| Sarcinile `calc_py`, `patrulater_html`, `nota_md` în `graf/bench/`, fiecare cu `graf.yaml`, `accept.py` și README | trei domenii (cod, pagină interactivă, document), mici ca o rulare să coste puțin; poarta are teste pe care builderul nu le vede | `test_poarta_accepta_un_rezultat_corect` și `test_poarta_respinge_un_rezultat_gresit_plauzibil` (împărțire întreagă, modul lipsă, CDN, 3 vârfuri, secțiune lipsă, tabel fără separator), `test_poarta_html_respinge_aria_gresita_in_browser` (Playwright), `test_sarcina_de_referinta_e_un_graf_mic_si_valid` (`graf.py valideaza`) |
| Poarta HTML trage și un vârf în browser | brieful cere vârfuri trăgabile; aria corectă doar la încărcare nu dovedește interacțiunea | exemplul corect trece cu Chromium, cel cu aria înmulțită cu 2 pică |
| `graf.py bench run` | o rulare nouă pe sarcină, poarta după ea, un rând în `graf/bench/istoric.jsonl` | `test_bench_run_ruleaza_sarcina_si_scrie_randul_in_istoric`, `test_bench_run_cu_poarta_picata_scrie_accept_fals_si_iese_cu_1`, `test_bench_run_in_afara_herdr_nu_scrie_nimic` (herdr fals) |
| Metricile citite după nume din `stare.json` și `evenimente.jsonl` | pozițiile se schimbă de la o versiune la alta | `test_metricile_se_citesc_dupa_nume_din_stare_si_jurnal` (chei amestecate), `test_metricile_unei_rulari_fara_graf_sunt_goale` |
| `graf.py bench compara` | regresie: sarcină care trecea și pică, timp median peste +50%, mai multe iterații în total; exit 1 / 0 / 2 | cele șase teste `test_compara_*`, inclusiv pragul de +47% (trece) față de +53% (pică) și ordinea semver 0.2.10 > 0.2.9 |
| `--istoric F` la `run` și `compara` | livrarea se face din worktree, iar istoricul comun e al copiei instalate; fără opțiune, worktree-ul ar avea doar versiunea nouă și n-ar avea cu ce compara | `test_compara_citeste_istoricul_dat_cu_optiunea_istoric` (scris după cod, nu a picat întâi) |
| `/livrare` rulează `bench compara` înainte de etichetă, dacă istoricul are versiunea curentă | o regresie oprește release-ul până o explică utilizatorul; `bench run` rămâne la alegere, consumă cotă | citit în `.claude/commands/livrare.md`; `graf/SKILL.md` cere banca după o schimbare de comportament a runner-ului |

**v0.2.29 (27.11.2026): Meta propune, omul decide; nota utilizatorului; aprobarea nu se pierde la resume.** Utilizatorul a comparat superboris cu condițiile unui orchestrator care învață și a cerut implementarea lor una câte una, fiecare cu o probă. Versiunile 0.2.27 și 0.2.28 sunt ale ramurilor paralele `noduri-izolate` și `banca-evaluare`.

| Schimbare | De ce | Cum s-a verificat |
|---|---|---|
| `max_reguli_meta: 0` implicit; `graf.py reguli_propuse` listează, acceptă și respinge | orchestratorul nu își modifică singur regulile de bază fără aprobarea utilizatorului | `test_implicit_meta_nu_scrie_nicio_regula_de_baza`, `test_acceptarea_muta_regula_in_fisierul_rolului_si_respingerea_o_scoate`, `test_un_numar_inexistent_nu_schimba_nimic` |
| `graf.py nota` și secțiunea „Nota ta” din retro | feedback uman scurt, măsurabil pe versiune, alături de verificările automate | `test_nota_se_pastreaza_in_stare_si_in_istoricul_notelor`, `test_nota_in_afara_intervalului_e_refuzata` (0, 6, „patru”, 3.5), `test_retro_cere_nota` |
| Aprobarea pe disc înainte de pasul Meta; `resume` nu reia nodul aprobat | văzut pe viu: nodul `teste` aprobat a fost refăcut de la zero după oprire | `test_aprobarea_e_pe_disc_inainte_de_pasul_meta`, `test_resume_nu_reia_nodul_aprobat_ramas_in_coordonare`, `test_nodul_reprogramat_de_meta_pierde_marcajul_de_aprobare` (pică fără reparație) |
| Testele căii „Meta are voie să scrie” primesc `max_reguli_meta` explicit | implicitul s-a schimbat; logica de dublură rămâne testată | `graf/tests/test_invatare_graf.py` |
| Revizia PR #38 unificat: izolarea prudentă (`izolare_sarita` cu motiv) pentru `.git`/`node_modules`/`.venv`, cale absolută, `_graf` = folderul rulării, peste 200 MB; symlinkuri păstrate; `reguli_propuse` validează înainte de scriere | cu `auto` implicit, grafuri care treceau pe main picau sau lucrau pe repo-ul real | `test_folderul_cu_repo_sau_dependente_nu_se_izoleaza` (3), `test_verificarea_cu_calea_absoluta_a_rularii_nu_se_izoleaza`, `test_graf_in_chiar_folderul_rularii_nu_se_izoleaza`, `test_folderul_prea_mare_nu_se_copiaza`, `test_un_rol_necunoscut_nu_lasa_reguli_scrise_pe_jumatate` (toate pică fără reparație) |
| Revizia PR #38, runda 4 (decizia utilizatorului: opt-in acum, refacere după): `izolare: niciuna` implicit; regula Meta pe un rând; lacăt pe fișier pentru `reguli_propuse.md`; `nota.json`; pragul de iterații din `bench` | izolarea avea o problemă de proiectare (tabul în folderul rulării, gărzile doar în copie; `resume` pierdea munca), respinsă de trei ori | `test_implicit_nu_se_izoleaza_nimic`, `test_regula_meta_pe_mai_multe_randuri_ramane_o_singura_propunere`, `test_reguli_propuse_si_runnerul_scriu_sub_acelasi_lacat_de_fisier`, `test_nota_se_pastreaza_in_stare_si_in_istoricul_notelor`, `test_compara_mai_multe_iteratii_in_total_e_regresie` (toate pică fără reparație) |
| Revizia PR #38, runda 5: lacătul pe fișier în afara lui `self.lock`, `TimeoutError` prins; textele care mai spuneau „`auto` implicit” corectate | un lacăt rămas ținea toate firele 10 s și apoi oprea firul nodului; plannerul primea o premisă falsă | `test_lacatul_ocupat_nu_tine_firele_runnerului_si_nu_arunca` (pică pe codul vechi) |

**v0.2.30 (27.11.2026): `optimizare` și `windows-audit`, unite într-o singură ramură.** La cererea utilizatorului (mai puține ramuri), după livrarea 0.2.29: `optimizare` (PR #35) a fost unită întreagă; din `windows-audit` (lucru necomis din 24.11) s-a adus doar commit-ul de lucru, salvat întâi ca să nu se piardă; se adaugă reparațiile amânate din revizia a șasea a PR #38.

| Schimbare | De ce | Cum s-a verificat |
|---|---|---|
| `optimizare`: hook liniar, stare sub zăvor, traversări fără .git/node_modules, reguli contopite (14 → 4), lanțuri fără grok/opencode | rularea din 27.11 a arătat aceleași probleme (grok și vibe căzuți, rulări lente) | testele ramurii (`test_optimizare_graf.py`, `test_hook_liniar.py`); conflictele cu izolarea rezolvate: traversarea rapidă în folderul de lucru al nodului |
| `windows-audit`: TUI viu după copiii shell-ului, ghilimele duble, verificarea prin mediu, așteptare după oprire | vibe luat drept ieșit; căi cu spații; verificări care dădeau alt rezultat decât în terminal | `graf/tests/test_portabilitate.py` (comenzile fragile rulate identic cu un script de referință) |
| `lacat_fisier` și `PermissionError`; regula neînscrisă nu e numărată ca propusă; docstring-ul lui `nota` | revizia 6 a PR #38 | `test_lacatul_pe_windows_trece_peste_permissionerror`, `test_regula_neinscrisa_nu_e_numarata_ca_propusa` (pică fără reparație) |
| Lecția L2 (plan proporțional la sarcina mică) în `reguli_planner.md` | retro-ul de învățare din 27.11, scrisă în copia instalată | `invatare` L2, ancora `<!-- L2 -->` |
| Revizia PR #42: bucla fără somn din `lacat_fisier`; `& "…"` pentru comanda de validare în PowerShell; termenul de epuizare cel mai lung câștigă; afirmația falsă despre folderele cu spații scoasă | lacăt imposibil = 100% CPU la nesfârșit; ParserError în PowerShell; o rulare ștergea termenul real al alteia | `test_lacatul_care_nu_se_poate_crea_deloc_se_opreste_la_timeout`, `test_comanda_de_validare_cu_spatii_se_poate_rula_in_powershell`, `test_doua_rulari_pastreaza_termenul_de_epuizare_cel_mai_lung` (pică fără reparație) |
| Claude întâi: lanțuri, echipa implicită `claude-sonnet` + `claude`, `politica.critic_alt_model` | utilizatorul: taburile externe stăteau degeaba; în rularea din 27.11 Claude a preluat de fiecare dată | `test_criticul_e_alt_model_claude_cand_politica_o_permite`, `test_fara_politica_criticul_ramane_din_alta_familie`, `test_configuratia_reala_pune_claude_primul_si_echipa_doar_claude`, `test_echipa_implicita_e_doar_claude`; 6 teste ale deciziilor vechi actualizate la cea nouă |

**v0.2.32 (27.11.2026): ocupare, lanț de hash-uri, rutare pe rezultatele recente.** Utilizatorul a adus o conversație cu Gemini despre orchestrare: agenți care stau în timp ce lucrează unul singur, rutare către modelul potrivit, verificare și audit pentru agenți tot mai autonomi. Majoritatea ideilor existau deja (lanțuri pe tip, critici din altă familie, porți, învățare). Broker de mesaje, bază vectorială și `.env` cu chei API nu s-au luat: pe o mașină, cu herdr și abonamente, adaugă servicii fără câștig și contrazic politica de cost. S-au închis trei goluri. Ramura paralelă `verificare-automata` (0.2.31) are `graf.py audit` (completitudinea: start, poartă, critic, aprobare, hash-ul ieșirilor) și poate apela `verifica_lant`.

| Schimbare | De ce | Cum s-a verificat |
|---|---|---|
| `prev` (SHA-256 al rândului anterior) în `evenimente.jsonl`, ancora `jurnal` în `stare.json`, `graf.py lant` | jurnalul se putea modifica fără urmă; auditul unei rulări autonome cere un jurnal în care o schimbare se vede | `test_lant_prinde_randul_modificat_sters_inserat_si_coada_taiata` (4 stricări → exit 1; jurnalul refăcut → exit 0), `test_jurnalul_vechi_fara_prev_se_continua_si_reluarea_nu_rupe_lantul`, `test_separatorul_unicode_din_text_nu_rupe_lantul` (U+2028 și U+0085: `splitlines` ar fi rupt rândul) |
| Evenimentul `tura` și secțiunea „Ocupare” din retro (minute pe agent, fereastra pe porniri, lanțul critic, verdict) | „concurența medie” măsura nodurile, nu agenții: nu se vedea cine stă și de ce | `test_ocupare_reuneste_turele_pe_agent_si_sare_peste_opririle_dintre_porniri`, `test_lant_critic_e_drumul_cel_mai_lung_prin_depinde_de` (cu perturbare), `test_verdictul_ocuparii_desparte_dependentele_de_timpul_pierdut_in_noduri`: prima formă a verdictului dădea „din dependențe” pentru un nod de 40 min în care agentul lucrase 2, și a fost corectată |
| Fereastra `recente` (ultimele 10) în `penalizare` | docstring-ul spunea „ultimele ≥3 încercări”, dar contoarele erau de o viață: un agent care s-a îndreptat rămânea la coada lanțului | `test_agentul_indreptat_nu_ramane_penalizat_pe_viata` (penalizat cu 6 rele din 9, nepenalizat după încă 4 aprobări), `test_fara_fereastra_decid_contoarele_vechi_iar_esuate_nu_intra_in_ea` |
| Revizia independentă a PR #43, runda 1: `esuate` în fereastră; durata nodului pe porniri; rândul rupt de o oprire bruscă; retro și Meta prin `evenimente_jurnal`/`randuri_jurnal` | un agent care cade des scăpa de penalizare; după o oprire de 3 h verdictul spunea „dependențe”; rândul rupt se lipea de următorul și oprea retro-ul | `test_nodurile_esuate_intra_in_fereastra_ca_in_contoarele_vechi`, `test_durata_nodului_din_lantul_critic_nu_numara_oprirea_dintre_porniri`, `test_randul_scris_pe_jumatate_la_o_oprire_bruscă_nu_strica_reluarea`, `test_retro_si_meta_citesc_jurnalul_cu_separatori_unicode` (toate pică fără reparație). Respinse: `prev` din `kw` (niciun apelant), tura nelogată când `trimite` aruncă mai departe (nodul cade oricum), `memo` pe cicluri (doar grafuri invalide), costul rândului `tura` (Meta primește jurnalul fără hash-uri) |
| Revizia independentă, runda 2: `eroare` închide nodul în lanțul critic; jurnalul fără niciun `prev` = „fără lanț” (exit 1); `stare.json` stricat = exit 1 cu mesaj; evenimente fără `t`/`ev` sărite; durate negative la ora de iarnă → 0 | lanțul critic ieșea 480 min la o fereastră de 0,5 min; un jurnal cu `prev` șters peste tot trecea drept întreg; comanda de audit cădea tocmai pe starea atinsă | `test_nodul_cazut_cu_eroare_se_inchide_in_lantul_critic`, `test_jurnalul_fara_niciun_prev_nu_e_declarat_intreg`, `test_lant_cu_stare_stricata_iese_cu_1_si_mesaj` (3 forme), `test_evenimentele_fara_t_sau_ev_si_ora_care_merge_inapoi_nu_strica_ocuparea` (toate pică fără reparație). Respinse: `predari` în fereastră (agentul fără cotă e ocolit prin `epuizat_pana`, nu prin penalizare), ramura `cm > f` (o verificare după ultima tură o face legitimă), zăvor de proces pe jurnal (doi runneri pe același `_graf/` nu sunt un caz suportat; notat în CHANGELOG) |

**v0.2.34 (27.11.2026): tranziții deterministe și cvorum la analiști.** Utilizatorul a adus a doua propunere de arhitectură (agent de investigare a incidentelor: plan de control determinist, contracte de predare, capability tokens, cvorum la eșec parțial, praguri de încredere) și a cerut ce trebuie pentru un repo mai bun. Comparată cu superboris: dovezile cu hash sunt în `verificare-automata` (0.2.33) și în lanțul din 0.2.32; capability tokens nu au punct de impunere la agenți CLI cu shell complet (echivalentul e `iesiri`/`protejat`/`sandbox: strict`); încrederea autoraportată nu e calibrată, deci rămâne exit 0 + critic din alt model; Temporal sau LangGraph ar dubla `stare.json` + `resume`. S-au luat două goluri reale.

| Schimbare | De ce | Cum s-a verificat |
|---|---|---|
| `TRANZITII` + `trece`, toate cele 10 locuri care scriau `status` trec prin el | stările se schimbau direct în zece locuri, fără o regulă care să spună ce e permis; un nod putea ajunge `aprobat` fără să ruleze | `test_aprobarea_fara_rulare_e_refuzata_si_ramane_in_jurnal`, `test_tranzitiile_nepermise` (5 perechi), `test_nicio_stare_nu_se_scrie_ocolind_trece` (static), `test_rularile_obisnuite_nu_au_tranzitii_nepermise`; suita întreagă rulată cu `--basetemp` și jurnalele căutate după `tranzitie_nepermisa`: una singură în afara testelor de tranziții, din `test_nodul_reprogramat_de_meta…`, care chema `nod()` pe un nod `asteapta`; testul pornește acum din `ruleaza` |
| `cvorum` pe nod; sinteza analizei cu `cvorum: 2`; `## Limitări` obligatorie lângă o lentilă lipsă | sinteza depindea de toate trei lentilele: una căzută pe tot lanțul oprea analiza | `test_sinteza_porneste_cu_doua_din_trei_lentile_si_numeste_lentila_lipsa`, `test_sinteza_fara_limitari_cand_lipseste_o_lentila_e_respinsa`, `test_sub_cvorum_sinteza_e_blocata` (control), `test_cvorum_invalid_e_refuzat` (0, peste numărul dependențelor, șir, bool), `test_cvorum_pe_un_graf_obisnuit` |
| `ref_analiza` trimite doar la o sinteză care trece verificarea | cu cvorum, o sinteză respinsă rămâne mai des pe disc, iar briefurile o citau | `test_lentila_esuata_si_sinteza_fara_limitari_da_exit_2_si_nu_blocheaza_rularea` (pica înainte: „Analiza inițială” apărea în brief) |
| Revizia independentă a PR #46, runda 1: sinteza aprobată pe cvorum se reface la `resume`; `analiza_omisa` în jurnal, verificarea o dată pe versiunea fișierului; lentila numită ca cuvânt întreg; exit 0 doar pentru lentile lipsă | după reluare, ANALIZA.md păstra „Limitări” pentru o lentilă trecută; o analiză respinsă dispărea din briefuri fără semnal; „riscurile” trecea drept „risc” | `test_resume_reface_sinteza_aprobata_pe_cvorum`, `test_analiza_respinsa_omisa_din_briefuri_se_vede_in_jurnal`, `test_limitarile_numesc_lentila_ca_cuvant_intreg` (toate pică fără reparație). Respinse: `asteapta` din `ruleaza` (Meta reprogramează și noduri în lucru, ca înainte), câmpurile pierdute la o tranziție refuzată (refuzul e deja o eroare în jurnal), alte forme de scriere a `status` în testul static (codul nu le folosește) |
| Revizia independentă a PR #46, runda 2: `deblocheaza` cu cvorum; cheia cache-ului analizei cuprinde rapoartele lentilelor; `analiza_omisa` în SKILL | un nod blocat sub cvorum rămânea blocat după ce Meta refăcea o dependență; o lentilă refăcută nu era văzută în aceeași rulare | `test_deblocheaza_stie_de_cvorum` (cu perturbare 1 din 3), `test_cacheul_analizei_vede_si_rapoartele_lentilelor` (ambele pică fără reparație). Respinse: poarta „Limitări” verifică numirea, nu sensul (așa e prezentată); `### Limitări` și `##` din blocuri de cod (fără impact); valoarea întoarsă de `trece` neverificată (cursa Meta × fir viu e veche, acum refuzul e măcar în jurnal); două titluri `Fixed` (ca la 0.2.29) |
| Revizia independentă a PR #46, runda 3: lentila numită exact sau ca rădăcină după „lentila”/„raportul”; `asteapta` → `esuat` permisă | reparația din runda 1 (cuvânt întreg) respingea „lentila tehnică lipsește”, deci cvorumul nu mai ajuta; o excepție într-un nod reprogramat îl relua la nesfârșit | `test_limitarile_accepta_formele_firesti_ale_numelui` (6 forme, 2 de control respinse), `test_exceptia_intr_un_nod_reprogramat_il_da_esuat_nu_il_reia_la_nesfarsit` (pică fără reparație). Respinse: sensul limitării (poarta verifică numirea), avertisment pe stderr (evenimentul se tipărește deja), costul sintezei refăcute la `resume` (intenționat) |

**v0.2.35 (27.11.2026): orchestrare adaptivă: trei gărzi pe bucla nodului.** Claude a citit 30 de articole MDPI despre fluxuri de agenți și orchestrare adaptivă (sinteza și notele sunt în `surse/` din folderul rulării `superboris_optimizare_adaptiva`) și le-a pus față în față cu zece slăbiciuni ale runner-ului. Majoritatea dovezilor sunt slabe (sondaje, simulări, benchmarkuri mici scrise de autori), așa că s-au ales doar trei gărzi mici pe bucla din `nod`, ieftine și fără rutare nouă: builderul vede ce s-a încercat deja, două erori identice la rând nu mai consumă tot `max_iter`, iar o verificare care trece fără nicio ieșire e semnalată criticilor. Garda de eroare repetată și istoricul sunt active implicit, verificarea pe gol e opt-in (`rulare.verificare_pe_gol: true`, după revizia PR #48); toate trăiesc doar în memorie (nicio cheie nouă în `stare.json`) și lasă neschimbate lanțurile din `agenti.yaml`.

| Optimizare | Slăbiciunea | Dovada | Cum s-a verificat |
|---|---|---|---|
| Istoricul builderului (`text_istoric_builder`): de la a treia încercare, după două respingeri, brieful are `## Încercări anterioare ale nodului` (cel mult 3 intrări, 3000 de caractere, tăiere din față); brieful încercării a doua are doar feedbackul curent, ca înainte | 6 | 26 (10.3390/analytics5040042): o reîncercare care doar reeșantionează nu e autocorectare, încercarea următoare are nevoie de informație nouă, dovadă slabă: sondaj; 21 (10.3390/fi18060326), dovadă slabă: sondaj narativ; 05 (10.3390/electronics15112475): reflecție plafonată la N ≤ 3, dovadă slabă: benchmark mic al autorilor, un model 8B pe un GPU | `test_istoric_brief_iteratia_3_are_ambele_esecuri`, `test_istoric_plafon_trei_intrari`, `test_istoric_plafon_caractere_taie_din_fata` |
| Garda de eroare repetată (`amprenta_eroare`): două verificări picate la rând cu aceeași amprentă (normalizate doar căile, adresele de memorie, marcajele de timp cu dată, duratele după „in/took/la”, spațiile și majusculele; contoarele, liniile și valorile comparate rămân) scriu `eroare_repetata` (doar amprenta și `motiv`, fără ieșirea brută) și trimit nodul pe traseul obișnuit de eșec, la Meta; orice alt deznodământ resetează amprenta | 5, 6 | 21 (10.3390/fi18060326): plafoane ferme pe bucle și reîncercări la fiecare pas adaptiv, dovadă slabă: sondaj; 05 (10.3390/electronics15112475): plafon de reflecție cu prag de îmbunătățire, dovadă slabă: benchmark mic al autorilor; 26 (10.3390/analytics5040042), dovadă slabă: sondaj | `test_repetata_amprenta_normalizeaza`, `test_repetata_doar_cifre_opreste_dupa_doua`, `test_repetata_iesire_lunga_pastreaza_prefixul`, `test_repetata_continut_diferit_neutru`, `test_repetata_dupa_critic_neutru` |
| Verificarea pe gol (`verificare_pe_gol`, opt-in cu `rulare.verificare_pe_gol: true`): o dată, doar la prima încercare a nodului și doar dacă niciun fișier nu se potrivește cu `iesiri`, verificarea rulează înainte de builder; dacă trece, `verificare_trece_pe_gol` în jurnal și o notă în brieful criticului la fiecare iterație; nu respinge nimic | 7 | 07 (10.3390/app162110828): verificator determinist înainte de execuție, dovadă slabă: benchmark sintetic de 60 de sarcini scris de autori; 20 (10.3390/aieng1010005): diferența la nivel de octet a prins o derivă pe care verificarea vizuală o scăpase, dovadă moderată: trei benchmarkuri externe, rezultate doar în supliment | `test_gol_verificare_true_semnalata`, `test_gol_test_f_neutru`, `test_gol_glob_neutru` |

Respinse sau amânate:
- rutarea după dificultate (slăbiciunile 1, 4) — ar cere semnale de dificultate pe care runner-ul nu le are, iar câștigul e măsurat pe un singur domeniu sau cu latență mai mare (19: 10.3390/ai7100395; 23: 10.3390/electronics15040720; 24: 10.3390/info17060539, cost −37,4% dar latență de la 9,19 s la 24,03 s; 30: 10.3390/electronics15091845)
- bugetul pe rulare (slăbiciunea 3) — runner-ul lucrează pe abonamente fără contabilitate de tokeni pe apel; formula de buget și scara de degradare vin dintr-un singur articol (25: 10.3390/s26092733)
- caching-ul rezultatelor (slăbiciunea 9) — nodurile LLM nu sunt deterministe, iar pentru pașii deterministi un LRU simplu a făcut cât cel ierarhic (06: 10.3390/make8020030, 76,9% față de 76,5%); se reia când există pași deterministi repetați
- routerele învățate (kNN, XGBoost, ponderi) — cer date etichetate și dependențe noi, iar acuratețea raportată e pe un singur domeniu (23: 10.3390/electronics15040720; 30: 10.3390/electronics15091845)
- agregarea criticilor diferită de unanimitate (slăbiciunea 8) — un judecător independent pe perechi cere încă un apel la fiecare dezacord, iar încrederea autoraportată nu a ajutat la vot (22: 10.3390/app16104914; 16: 10.3390/electronics15081661)
- rațiunea rutării în jurnal — o adaugă PR #45 (verificare-automata) la evenimentul start

Revizia independentă a PR #48: amprenta normalizează doar cifrele fără sens (ore, durate, `fișier:linie`, `linia N`, adrese), iar verificarea pe gol rulează înaintea instantaneului fișierelor protejate (`test_repetata_progresul_pe_contoare_nu_opreste_bucla`, `test_gol_verificarea_pe_gol_nu_e_atribuita_builderului`, ambele pică fără reparație). Respinse: oprirea la aceeași eroare dată de doi agenți diferiți (cel mai clar semn că problema e în specificație sau mediu; Meta primește nodul), intrarea ultimei respingeri repetată în istoric (tokeni, nu corectitudine), nota „pe gol” pierdută după `resume`.

Revizia independentă a PR #48, runda 2: zecimalele și `:N` se normalizează doar ca durate cu unitate și `fișier.ext:linie`; garda nu se aplică unei verificări fără ieșire și nodurilor cu `escaladare: false` (`test_repetata_amprenta_pastreaza_valorile_din_json_si_procente`, `test_repetata_verificarea_fara_iesire_nu_declanseaza_garda`, `test_repetata_fara_escaladare_garda_nu_se_aplica`, toate pică fără reparație). Respinsă: ora de start reluată după verificarea pe gol (verificarea obișnuită de după builder scrie aceleași fișiere).

Revizia independentă a PR #48, runda 3: ieșirea verificării se citește dintre ``` (o comandă pe mai multe rânduri păcălea verificarea „fără ieșire”), două timeout-uri la rând opresc bucla, iar `fișier.ext:linie` cere o extensie de sursă și orele cer secunde (`test_repetata_amprenta_nu_confunda_porturi_si_rapoarte`, `test_repetata_verificarea_pe_mai_multe_randuri_fara_iesire`, `test_repetata_doua_timeouturi_la_rand_opresc_bucla`, toate pică fără reparație). Respinsă: un opt-out pentru verificarea pe gol (verificarea rulează oricum la fiecare iterație; rularea în plus are loc doar când ieșirile lipsesc, deci nu strică lucrul builderului; o verificare cu deploy e o greșeală de plan).

Revizia independentă a PR #48, runda 4, și decizia utilizatorului: patru runde la rând au găsit cazuri noi în amprentă, deci se aplică principiul „un fals negativ e inofensiv, un fals pozitiv taie escaladarea”. Numerele de linie nu se mai normalizează (`line 5` → `line 9` e progres), iar verificarea pe gol e opt-in (`rulare.verificare_pe_gol: true`), fiindcă altfel fiecare nod nou plătea o verificare în plus (`test_repetata_liniile_diferite_nu_sunt_aceeasi_eroare`, `test_gol_implicit_oprita_nu_ruleaza_verificarea_in_plus`, ambele pică fără schimbare; testele care cereau liniile normalizate au fost aliniate la decizie). Asta modifică D1 al rulării (gărzile active implicit) pentru verificarea pe gol.

Revizia independentă a PR #48, runda 5: intrarea din istoric păstrează începutul și coada feedbackului, fără rândurile ``` (un bloc rămas deschis înghițea secțiunile de după istoric); amprenta normalizează doar zgomotul sigur (adrese de ≥ 6 cifre hex, marcaje de timp cu dată, durate după „in/took/la”), deci `expected 0x10`, `limit 3 s` și orele comparate rămân; `rulare.verificare_pe_gol` se validează ca true/false (`test_istoric_intrarea_pastreaza_coada_si_nu_lasa_bloc_deschis`, `test_repetata_amprenta_pastreaza_valorile_comparate`, `test_gol_valoarea_optiunii_e_validata`, toate pică fără reparație). Respinse: oprirea la aceeași eroare de la doi agenți diferiți, intrarea repetată din istoric, nota pierdută la `resume` și efectele unei verificări opt-in pe gol (documentate).

**v0.2.36 (27.11.2026): patru gărzi din revizia externă a metodei.** Utilizatorul a adus o critică a superboris (securitate, confidențialitate, fiabilitate, control uman). Comparată cu codul: faptele erau corecte, dar repovesteau „De știut înainte de folosire” și omiteau gărzile existente (secrete la pornire și în fișiere, `protejat` restaurat, `izolare: auto`, reguli Meta propuse, nu aplicate). Au rămas patru goluri reale, închise aici de patru sesiuni Claude în paralel, fiecare în worktree-ul ei, reunite pe o ramură. Rețeaua deschisă în sandbox nu s-a atins: depinde de ce oferă codex și agy.

| Schimbare | De ce | Cum s-a verificat |
|---|---|---|
| `rulare.verificare_obligatorie` + câmpul `fara_verificare` | un nod fără `verificare` trecea doar pe verdictul unui critic | `graf/tests/test_verificare_obligatorie.py` (10 din 12 picau înainte; implicitul și scutirea tipurilor treceau, ca martor) |
| `rulare.iesiri_stricte`, `atribuire_nesigura` | scrierile în afara `iesiri` erau doar raportate | `graf/tests/test_iesiri_stricte.py` (4 din 5 picau înainte; martorul cu opțiunea oprită trecea) |
| `rulare.aprobare_meta`, `graf.py respinge_meta`, „Diferențe față de planul aprobat” în retro | Meta-Agentul putea extinde planul după aprobare, fără om | `graf/tests/test_aprobare_meta.py` (5 din 7 picau înainte; cele 2 pentru `auto` și oprirea explicită fixează comportamentul păstrat) |
| Detector de date personale (CNP, IBAN, email, telefon) la `analiza`/`run`/`resume`/`auto` | detectorul prindea doar secrete; datele personale plecau la modele externe | `graf/tests/test_date_personale.py` (19 din 19 picau înainte; CNP și IBAN generate în test, cu control greșit ca martor) |
