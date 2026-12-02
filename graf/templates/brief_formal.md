# Verificare formală pentru nodul `{{ID}}`

Director: `{{DIR}}`. Codul e al lui **{{BUILDER}}**. Ești verificatorul formal, alt agent: nu modifici fișierele lui; scrii doar în `{{FORMAL}}`.

## Sarcina nodului (cerințele)
{{SARCINA}}
{{ANALIZA}}
## Codul de verificat
{{IESIRI}}

## Contractul (fișierele protejate ale nodului)
{{CONTRACT}}

## Ce scrii
1. `{{FORMAL}}/proprietati.md`: din cerințe și contract, nu din cod, invarianții, pre- și postcondițiile, câte una pe rând (P1, P2...), cu cerința sursă.
2. `{{FORMAL}}/test_prop_<nume>.py`: proprietățile ca teste de proprietate. Fiecare fișier rulează singur, `python test_prop_<nume>.py`, din folderul de lucru (primul pe `sys.path`; `python -I`: fără `PYTHONPATH` și fără pachetele utilizatorului), iese nenul la prima proprietate încălcată și scrie **contraexemplul** (intrare și rezultat) în mesaj.
   - Unelte opționale găsite: {{UNELTE}}. Cu hypothesis, apelează testele `@given` la final, sub `if __name__ == "__main__":`; fără el, generator stdlib cu `random.Random(0)`, câteva sute de cazuri, inclusiv marginile.
   - z3 pentru constrângeri numerice, doar dacă e în listă.
   - Pentru JS, testul Python rulează `node` pe un script mic.
3. Nu scrie proprietăți pe care cerințele nu le cer: una falsă blochează cod corect. Se îngheață imediat ce le scrii (doar Meta, schimbând nodul, le redeschide): scrie-le corect din prima.{{PE_WINDOWS}}

Le rulezi ca runner-ul: `{{COMANDA}}` (exit 0 = trec). Runner-ul cere ca fișierul să ajungă la capăt: fără `sys.exit`, `exit` sau `os._exit` pe ramura de succes (nici `sys.exit(main())`); iese nenul doar la încălcare.

## Răspuns
În `{{RASPUNS}}`, câteva rânduri: ce proprietăți ai scris și ce nu se verifică automat. Apoi `echo GATA > {{GATA}}` și linia `GATA formal`.
