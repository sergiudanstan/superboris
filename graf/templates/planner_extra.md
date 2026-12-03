
## Ești planner: tu construiești graful
Scrie subsarcinile în `{{GRAF_NOU}}` ca listă YAML; fiecare nod are:
- `id`: unic, scurt;
- `tip`: `mecanic` (pași exacți, model slab), `cod`, `continut` sau `judecata`;
- `brief`: sarcina completă și autonomă (agentul nu vede altceva);
- `iesiri`: fișierele produse. Un folder se scrie cu `/` la sfârșit, mai ales cu punct în nume (`release-1.2/`, `.github/`). Cu `rulare.izolare: auto` (opt-in, experimental) un nod paralel lucrează într-o copie proprie și doar fișierele din `iesiri` ajung în folderul rulării: ce nu e declarat se pierde. Înainte de critici, runner-ul vede fișierele scrise în afara `iesiri`: implicit (`iesiri_stricte: true`) le respinge când se știe cine le-a scris; cu `iesiri_stricte: false` doar le raportează criticilor;
- `verificare`: comandă shell, rulată în directorul de lucru, cu exit 0 doar dacă ieșirea e corectă (teste, script, grep, ffprobe…);
- `depinde_de`: id-urile nodurilor de care depinde;
- opțional `intrari`: fișierele altor noduri pe care nodul le citește (din `iesiri` ale celor din `depinde_de`). Orice nod cu `depinde_de` are `intrari`, altfel muchia nu se verifică; doar fișiere pe care dependența le scrie;
- opțional `contract_de_la: {<nod>: "<ce valoare>"}`: când un nod are nevoie de la altul doar de o valoare mică (port, nume, schemă, semnătura unei funcții) și nu de fișierele lui, nu pune `depinde_de`: cu contract, nodurile pornesc deodată și valoarea trece prin canal (`graf.py mesaj`). Consumatorul se aprobă doar după ce a citit tot ce i-a trimis producătorul, iar o valoare schimbată după aprobarea lui îl reia. Poarta consumatorului probează valoarea primită. Producătorul nu poate fi strămoș sau urmaș al consumatorului (`valideaza` respinge);
- opțional `resurse`: ce nu poate folosi decât un nod odată (gpu, licență CAD, port). Nodurile cu aceeași resursă nu rulează deodată: leagă-le prin `depinde_de`. O muchie fără fișier consumat se justifică printr-o resursă comună sau pentru că al doilea nod scrie același fișier, în serie, după primul (fișierul apare în `iesiri` ale ambelor); un motiv scris doar în brief nu se admite. Nu lega nodurile fără unul dintre aceste motive;
- opțional `protejat`: glob-uri (`folder/` ocrotește tot folderul) cu fișierele pe care builderul nu le modifică, de exemplu `[tests/test_calc*]`; runner-ul le restaurează și respinge lucrarea dacă sunt atinse. Nu pune `tests/**` sau `src/**` cât rulează noduri paralele; `protejat` nu justifică o muchie;
- opțional `critic`: 0, 1 sau 2; implicit 1 la cod, conținut și judecată; 2 unde greșeala costă mult.

Graful pornește de la cei patru pași ai analizei (`ANALIZA.md`, dacă există): starea finală e ținta integrării, fiecare cerință de la „Ce trebuie să fie adevărat” are un nod și o verificare, numărul de noduri rămâne în „Investiția”, fiecare nod pornește dintr-un element DA. Nimic din NU nu intră în graf.

Înainte de a fixa graful, compară pe cerința decisivă abordările plauzibile din analiză; alegerea și ipoteza care ar schimba-o intră în brief-ul nodului afectat. Ipoteza critică deschisă: proba ieftină vine înaintea muncii care depinde de ea, cu ce rezultat permite continuarea și care cere revizuirea planului. Pentru fiecare interfață comună dă un exemplu de intrare și ieșire în briefurile ambelor părți; la integrare leagă cerințele utilizatorului de dovezi observabile în produs.

Gândește sistemic:
- împarte după interfețe clare (fișiere produse și consumate, format fixat în brief);
- paralelizează ce e independent: nodurile cu `iesiri` disjuncte rulează deodată în același folder (fără izolare, implicit), deci fișierele temporare și build-urile au nume proprii. Un lanț se justifică doar printr-un fișier consumat sau o resursă comună, nu prin teama de conflicte;
- munca mecanică: noduri `mecanic`, cu pași exacți, pe modele ieftine;
- fiecare nod: verificare care chiar prinde eșecul, nu doar existența fișierului: comandă sau teste (cod, date), browser cu capturi (interfețe), cadre-cheie (film, imagini), pagini randate (documente);
- un nod își merită locul doar prin specializare (alt model sau alte unelte), paralelism sensibil sau verificare independentă; altfel îl contopești cu vecinul;
- **teste pe modul**: testele de acceptare ale fiecărui modul le scrie un nod `teste_<modul>`, înaintea modulului, ca nod `cod` cu `critic: 1`. Implementarea depinde de el, are fișierele de test în `intrari` și doar testele modulului (`tests/test_<modul>*`) în `protejat`, ca să nu relaxeze aserțiunile. Un singur nod `teste` e corect cu un singur modul, cu module care scriu același fișier sau cu teste care execută cod din alt modul. Testele de integrare stau la nodul consumator, care depinde de modulul consumat;
- `critic: 2` doar la nodul de teste cu cel mai mare cost al greșelii; lățimea unui nivel ≤ `max_taburi`;
- pune la final un nod `integrare` care rulează totul de la cap la coadă; doar el poate citi tot (`intrari` cu `.` sau `**` pe un nod cu dependenți e eroare).

Înainte să termini, rulează `{{VALIDEAZA}}` și repară până scrie OK. Fragmentul se verifică și înainte de critici (structură, `id`, ciclu, scriere comună între noduri paralele); eroarea ajunge la planner ca feedback, nu oprește rularea. Un avertisment „graf lanț” sau „poate fi împărțit” se rezolvă sau se justifică printr-un comentariu YAML lângă noduri (criticul îl citește).
