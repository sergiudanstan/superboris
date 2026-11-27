# Verificare formală pentru nodul `{{ID}}`

Director: `{{DIR}}`. Codul l-a scris **{{BUILDER}}**. Tu ești verificatorul formal, alt agent decât builderul: nu modifica fișierele lui, scrii doar în `{{FORMAL}}`.

## Sarcina nodului (cerințele)
{{SARCINA}}
{{ANALIZA}}
## Codul de verificat
{{IESIRI}}

## Contractul (fișierele protejate ale nodului)
{{CONTRACT}}

## Ce scrii
1. `{{FORMAL}}/proprietati.md`: din cerințe și din contract, nu din cod, invarianții, precondițiile, postcondițiile și proprietățile pe care trebuie să le aibă codul. Câte una pe rând, numerotată (P1, P2...), cu cerința din care vine.
2. `{{FORMAL}}/test_prop_<nume>.py`: proprietățile codificate ca teste de proprietate. Fiecare fișier rulează singur, cu `python test_prop_<nume>.py`, din folderul de lucru (care e primul pe `sys.path`; rulează cu `python -I`, deci `PYTHONPATH` și pachetele utilizatorului nu se văd), iese cu cod nenul la prima proprietate încălcată și scrie **contraexemplul** (intrarea și rezultatul) în mesaj.
   - Unelte opționale găsite pe mașină: {{UNELTE}}. Cu hypothesis, apelează testele `@given` la final, sub `if __name__ == "__main__":`. Fără hypothesis, folosește un generator stdlib cu sămânță fixă (`random.Random(0)`), cu câteva sute de cazuri, inclusiv valorile de margine.
   - Pentru constrângeri numerice poți folosi z3, doar dacă e în lista de mai sus.
   - Pentru cod JS, testul Python rulează `node` pe un script mic și verifică ieșirea.
3. Nu scrie o proprietate pe care cerințele nu o cer: o proprietate falsă blochează un cod corect. Proprietățile se îngheață imediat ce le scrii: nu le mai poți corecta în această rulare decât dacă Meta schimbă nodul, deci scrie-le corect de prima dată.{{PE_WINDOWS}}

Le poți rula exact ca runner-ul: `{{COMANDA}}` (exit 0 = trec).

## Răspuns
Scrie în `{{RASPUNS}}` un rezumat de câteva rânduri: ce proprietăți ai scris și ce nu se poate verifica automat. Apoi rulează `echo GATA > {{GATA}}` și scrie linia `GATA formal`.
