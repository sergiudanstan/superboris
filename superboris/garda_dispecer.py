#!/usr/bin/env python3
"""Hook PreToolUse (Write, Edit, NotebookEdit, Bash): garda dispecerului.

Cât lucrează un agent al unui graf (o rulare cu un nod `ruleaza`/`coordonare`, stare proaspătă), dispecerul (sesiunea
Claude care orchestrează) nu scrie în folderul rulării în afara lui `_graf/`: runner-ul i-ar atribui scrierea agentului
(`scrieri_in_afara`) și i-ar respinge lucrarea (A/B calc_py și AB_delta, 01.12.2026). Scrierea e refuzată cu mesaj clar;
dispecerul scrie în scratchpad sau după ce agenții termină. Agenții înșiși (INVATARE_OPRIT=1 în panoul pornit de graf.py)
nu sunt atinși. Ocolire intenționată: SUPERBORIS_DISPECER_LIBER=1.

Doar biblioteca standard. Orice excepție sau intrare neînțeleasă dă ieșire 0, fără nimic (hook-ul nu blochează din eroare).
Pentru Bash garda e euristică: se uită la comenzile care scriu (redirecționări, tee, cp, mv, mkdir, touch, rm, sed -i/-I,
dd of=, git care schimbă arborele, …), pe fiecare linie, urmărește `cd`/`pushd`, subshell-urile și variabilele shell
(`X=v`, `export`, `for f in a b`, `$X`, `${X:-d}`), parsează recursiv `bash -c`/`sh -c`, heredoc-urile și `xargs` (cu
producătorul din stânga pipe-ului: `find /tmp | xargs rm` e permis), iar la codul inline al unui interpretor
(`python3 -c`, `node -e`, `ruby -e`, `perl -e`/`-i`) ia ținte din apelurile de scriere, cu constantele propagate prin
variabile. Citește și scripturile rulate din fișiere (python, node, ruby, perl, shell, `./x.sh` cu shebang, `make`,
`npm`/`pnpm`/`yarn run`), până la 300 KB. Nu vede căile construite la rulare (intrare, rețea, `$(…)`): refuzul ei e o
plasă, nu o garanție.

Codul e în pachetul `garda/` de alături; acest fișier e punctul de intrare al hook-ului (calea din settings.json).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# re-export: testele încarcă acest fișier cu importlib și folosesc numele de mai jos
from garda import (ACTIVE, PLAFON, PROASPAT, activa, cod_interpretor, comenzi_imbricate, decide, e_interpretor,  # noqa: E402,F401
                   literali, main, preproceseaza, radacina_rularii, scrie_cod, stari_rulare, tinte_bash, tinte_cod,
                   tinte_comanda, tinte_grup, tokeni)
from garda.bash import ADANCIME_BASH  # noqa: E402,F401

if __name__ == "__main__":
    main()
