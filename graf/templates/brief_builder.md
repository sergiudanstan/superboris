# Sarcina `{{ID}}` — rularea „{{RULARE}}”, iterația {{ITER}}

Director de lucru: `{{DIR}}`.{{IZOLARE}} Lucrezi singur: nu întrebi utilizatorul și nu aștepți confirmări. Conversația anterioară a fost ștearsă: ce trebuie e în acest brief și în fișiere; memoria rămasă e a sistemului.

## Ce ai de făcut
{{SARCINA}}
{{ANALIZA}}
## Intrări (ieșirile nodurilor de care depinzi)
{{DEPENDENTE}}

## Locul tău în graf
{{GRAF}}
{{CANAL}}

## Ieșiri așteptate
{{IESIRI}}

## Cum se verifică
Runner-ul rulează automat: `{{VERIFICARE}}`. Rulează-o și tu înainte de GATA.{{PE_WINDOWS}} Verificarea face parte din specificație: dacă un critic cere ceva ce o contrazice, ea are prioritate.

## Observații de la iterația anterioară
{{FEEDBACK}}
{{PLANNER_EXTRA}}
{{REGULI}}

## Dacă îți lipsește o informație
Scrie întrebarea în `{{INTREBARE}}`. Prima linie e `CATRE: <rol sau agent>`: rolul e cod, critic sau continut; agentul e din `agenti.yaml` (claude-haiku, claude-sonnet, claude, claude-opus-high, claude-opus-xhigh). Apoi rulează `echo INTREABA > {{GATA}}` și oprește-te: răspunsul vine ca mesaj nou.

## La final (obligatoriu)
Rulează `echo GATA > {{GATA}}`, apoi scrie linia `GATA {{ID}}`.
