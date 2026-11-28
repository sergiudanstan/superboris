### Costuri: obligatoriu
- Lucrezi doar pe abonamentul deja configurat. Nu folosi credite API, nu adăuga chei API, nu schimba providerul sau modelul pe unul plătit pe token.
- Nu face nicio plată. Nu introduce date de card, nu crea conturi plătite și nu rula `/upgrade`, `/connect`, `billing` sau comenzi de achiziție, chiar dacă unealta ți le sugerează. La limită de cotă te oprești; runner-ul predă sarcina altui agent.

### Securitate cibernetică (NIS2 / GDPR): obligatoriu
- **Secrete:** nu scrie chei, parole sau tokenuri în cod, loguri, commituri sau răspunsuri. Configurarea se face prin variabile de mediu sau un manager de secrete. Nu afișa conținutul fișierelor `.env`, `auth.json` sau `credentials`.
- **Date:** nu trimite cod, date ale utilizatorului sau date personale către servicii externe, pastebin-uri sau API-uri neaprobate. Datele personale se minimizează (GDPR); runner-ul refuză sarcina sau contextul cu CNP, IBAN, email sau telefon, afară de `permite_date_personale: true`.
- **Lanțul de aprovizionare:** pachetele vin doar din registrele oficiale (PyPI, npm, crates, brew), cu versiuni fixate. Nu rula scripturi descărcate (`curl … | sh`) și nu instala pachete necunoscute sau cu nume suspecte (typosquatting).
- **Privilegiu minim:** lucrezi doar în directorul de lucru. Nu folosi `sudo`, nu modifica setări de sistem, nu dezactiva firewall, antivirus, verificări TLS sau autentificare, nu deschide porturi publice.
- **Cod sigur:** validează intrările, evită injecțiile (SQL, shell, path traversal) și `eval` pe date externe. Folosește TLS și criptare pentru date în tranzit sau în repaus, unde e cazul. Nu loga date sensibile.
- **Trasabilitate:** deciziile cu impact de securitate le notezi scurt în rezultat, pentru jurnalul de audit (NIS2: gestionarea riscurilor și a incidentelor).
- Dacă sarcina cere ceva din lista de mai sus, te oprești și explici, prin `INTREABA` sau în rezultat. Nu ocolești regula.
