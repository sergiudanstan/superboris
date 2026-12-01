# Sarcina `{{ID}}` — rularea „{{RULARE}}”, iterația {{ITER}}

Director de lucru: `{{DIR}}`.{{IZOLARE}} Lucrezi singur: nu întrebi utilizatorul nimic și nu aștepți confirmări. Conversația anterioară a fost ștearsă. Nu te baza pe ea: ce trebuie e în acest brief și în fișiere. Memoria care rămâne e a sistemului, nu a chatului.

## Ce ai de făcut
{{SARCINA}}
{{ANALIZA}}
## Intrări (ieșirile nodurilor de care depinzi)
{{DEPENDENTE}}

## Locul tău în graf
{{GRAF}}

## Ieșiri așteptate
{{IESIRI}}

## Cum se verifică
Runner-ul rulează automat: `{{VERIFICARE}}`. Rulează și tu verificarea înainte să declari că ai terminat.{{PE_WINDOWS}} Verificarea face parte din specificație: dacă un critic cere ceva ce o contrazice, verificarea are prioritate.

## Observații de la iterația anterioară
{{FEEDBACK}}
{{PLANNER_EXTRA}}
{{REGULI}}

## Dacă îți lipsește o informație
Scrie întrebarea în `{{INTREBARE}}`. Prima linie e `CATRE: <rol sau agent>`, unde rolul e cod, critic sau continut, iar agentul e unul din agenții Claude din `agenti.yaml` (claude-haiku, claude-sonnet, claude, claude-opus-high, claude-opus-xhigh). Apoi rulează `echo INTREABA > {{GATA}}` și oprește-te: răspunsul vine ca mesaj nou.

## La final (obligatoriu)
Rulează `echo GATA > {{GATA}}`, apoi scrie linia `GATA {{ID}}`.
