# Orchestrare adaptivă, evoluția competențelor și meta-învățare

Plan, nu măsurătoare. Scris pe 30.11.2026, după o critică externă a documentației: superboris descrie bine cum se
controlează agenții, dar nu cum devine sistemul mai bun în timp. Diagnosticul e corect pe cod: piesele există
(statistici pe agent, memorie episodică și negativă, bibliotecă de skill-uri, Meta-Agent, bancă), dar nu sunt legate
într-o buclă închisă și măsurată. Banca are 0 rânduri, biblioteca are un singur skill nesemnat, iar rutarea ia primul
agent disponibil dintr-un lanț fix, cu o singură penalizare pentru eșecuri recente.

## Principiul

Codul controlează execuția. Modelele propun soluții. Skill-urile codifică competențe. Memoria păstrează experiența.
Evaluarea măsoară progresul. Orchestratorul adaptează strategia. Omul controlează evoluția permanentă a sistemului.

Nu mai mulți agenți și nu mai multe reguli: capacitatea de a alege și combina competențe, dovedită prin măsurători.

## Cele cinci niveluri, pe codul de azi

| Nivel | Ce face | Unde e azi | Ce lipsește |
|---|---|---|---|
| 1. Execuție | agenți în taburi herdr, unelte, artefacte | `graf.py` (dispecer, taburi, predare) | — |
| 2. Verificare | porți deterministe, critici, critic de sistem, audit | `verificare.py`, `audit.py` | măsura a cât prinde fiecare strat |
| 3. Competențe și memorie | skill-uri, episoade, memorie negativă | `competente.py`, `biblioteca/` | memorie semantică; regăsire pe context; bucla skill-urilor rulată cap-coadă |
| 4. Orchestrare adaptivă | alegerea agentului, a strategiei, a topologiei | lanțuri fixe + `penalizare` + Meta | profiluri de performanță; adaptare a grafului fără aprobare pentru schimbările fără risc |
| 5. Meta-învățare și guvernanță | experimente, promovare, aprobarea schimbărilor permanente | bancă (goală), `invatare/`, aprobare umană | experimente A/B cu promovare la câștig măsurat; separarea adaptării locale de cea globală |

## Etapele, în ordine, fiecare cu criteriul de acceptare

1. **Măsurătoarea.** `graf.py metrici` citește jurnalele rulărilor și dă, pe agent × rol (tip de sarcină): încercări,
   rata rezultatelor acceptate, timpul median al turei, minute-agent pe rezultat acceptat, predări, erori repetate și
   intervenții umane. Acceptare: rulează pe jurnalele reale din `~/Downloads`, iar testele pe jurnale scrise de mână
   dau exact numerele așteptate.
2. **Profilurile și rutarea după performanță.** Profilul agent × rol × model, cu greutate care scade în timp (deriva:
   o lecție veche contează mai puțin; un model schimbat pornește profil nou). Cu `rulare.rutare_adaptiva: true`,
   lanțul unui builder se ordonează după scor (rata acceptată netezită, cu poziția din lanț ca a priori și un bonus de
   explorare pentru agenții puțin încercați). Lanțul fix rămâne a priori și rezervă. Acceptare: teste deterministe pe
   profiluri scrise de mână; implicitul rămâne lanțul până când banca arată câștig.
3. **Adaptarea grafului pe niveluri de risc.** Meta poate, fără aprobare: o etapă intermediară care scrie doar în
   `_graf/` sau în ieșirile deja autorizate, împărțirea unui nod în paralel pe ieșirile lui, schimbarea agentului în
   lanțurile autorizate. Cu aprobare rămân: livrabile noi, buget, securitate, slăbirea verificărilor, ștergeri.
   Acceptare: garda în cod și modelul Lean (`GardaMeta.lean`) dau același verdict pe vectorii regenerați.
4. **Bucla competențelor.** Nodurile pot cere competențe (`competente: [nume]`), iar profilul se ține și pe
   competență; o rulare care se închide singură, cu audit complet, devine candidat prin `graf.py competenta`, apoi
   validare, semnătură umană și promovare. Acceptare: bucla rulată o dată cap-coadă pe o sarcină reală, cu semnătura
   utilizatorului.
5. **Experimente și promovare.** `graf.py bench experiment` rulează două strategii pe aceleași sarcini și promovează
   doar la câștig măsurat (rata acceptată, timp, intervenții), cu sarcini ținute deoparte împotriva optimizării
   indicatorului. Adaptarea locală (în rulare) rămâne liberă; cea globală (`agenti.yaml`, rutare, securitate) trece
   prin PR și om. Acceptare: un experiment real, cu rânduri în `graf/bench/istoric.jsonl`.

## Riscuri cunoscute

- Scorul etapei 2 cântărește doar rata acceptată. Pe jurnalele din 30.11 ar pune Opus înaintea lui Sonnet la `cod`
  și `continut`, deși Sonnet are mai puține minute pe rezultat acceptat (7,1 față de 10,2). Costul intră în scor doar după
  ce un experiment din etapa 5 arată cum să fie cântărit.

- Optimizarea indicatorului: un agent evaluat pe rata acceptată poate prefera sarcini ușoare. Rata se compară pe
  același rol și pe sarcini ținute deoparte, nu global.
- Puține date: un profil cu sub 3 încercări nu mută agentul; decide a priori-ul lanțului.
- Critic din alt model ≠ independență: se măsoară cât prinde criticul peste poartă, nu se presupune.
- Jurnalul cu hash-uri dovedește integritatea lanțului, nu adevărul evenimentelor.
