"""Analiza liniei de Bash: preprocesare (heredoc), tokeni, substituții și ținte."""
import os
import re
import shlex
from itertools import islice, product
from pathlib import Path

from .cod import literali, scrie_cod, tinte_cod
from .comenzi import SCRIE, tinte_comanda
from .imbricate import IMBRICATE, MARC, comenzi_imbricate
from .interpretor import cod_interpretor, e_interpretor
from .scripturi import COMENZI_SCRIPT, tinte_executabil, tinte_script
from .variabile import ATRIBUIRI, Mediu, expandeaza

PUNCT = ";&|()<>"
_META = " \t\n" + PUNCT


def _citeste_eticheta(cmd, i):
    """De la i: eticheta heredoc (cu ghilimele eventuale). Intoarce (tag, pozitie_dupa)."""
    n = len(cmd)
    tag = []
    while i < n and cmd[i] not in _META:
        c = cmd[i]
        if c in "'\"":
            j = cmd.find(c, i + 1)
            if j < 0:
                j = n
            tag.append(cmd[i + 1:j])
            i = j + 1
        elif c == "\\" and i + 1 < n:
            tag.append(cmd[i + 1])
            i += 2
        else:
            tag.append(c)
            i += 1
    return "".join(tag), i


def _in_aritmetica(cmd, i):
    """`<<` la poziția `i` stă într-o expresie aritmetică (`$((1<<3))`, `(( x << 2 ))`) de pe aceeași linie."""
    linie = cmd[cmd.rfind("\n", 0, i) + 1:i]
    return linie.rfind("((") > linie.rfind("))")


def preproceseaza(cmd):
    out = []
    corpuri = []
    asteapta = []  # (tag, taie_tab) in ordinea aparitiei
    n = len(cmd)
    i = 0
    q = None  # None, "'" sau '"'
    while i < n:
        c = cmd[i]
        if q == "'":
            out.append(c)
            if c == "'":
                q = None
            i += 1
        elif c == "\\" and i + 1 < n:
            if cmd[i + 1] == "\n":
                out.append(" ")  # continuare de linie
            else:
                out.append(cmd[i:i + 2])
            i += 2
        elif q == '"':
            out.append(c)
            if c == '"':
                q = None
            i += 1
        elif c in "'\"":
            q = c
            out.append(c)
            i += 1
        elif c == "#" and (i == 0 or cmd[i - 1] in _META and cmd[i - 1] not in "<>"):
            j = cmd.find("\n", i)
            j = n if j < 0 else j
            out.append(cmd[i:j])
            i = j
        elif cmd.startswith("<<<", i):
            out.append("<<<")
            i += 3
        elif cmd.startswith("<<", i) and not _in_aritmetica(cmd, i):
            j = i + 2
            taie = False
            if j < n and cmd[j] == "-":
                taie = True
                j += 1
            k = j
            while k < n and cmd[k] in " \t":
                k += 1
            tag, fin = _citeste_eticheta(cmd, k)
            if (tag == "" and fin == k) or not re.fullmatch(r"[A-Za-z_][\w.-]*", tag):   # `1<<3`: nu e etichetă
                out.append(cmd[i:j])  # << fara eticheta: nu e heredoc
                i = j
                continue
            asteapta.append((tag, taie))
            out.append(cmd[i:fin])
            i = fin
        elif c == "\n":
            out.append("\n")
            i += 1
            for tag, taie in asteapta:
                linii = []
                while i < n:
                    j = cmd.find("\n", i)
                    linie = cmd[i:n if j < 0 else j]
                    i = n if j < 0 else j + 1
                    cmp = linie.lstrip("\t") if taie else linie
                    if cmp == tag:
                        break
                    linii.append(linie)
                corpuri.append("\n".join(linii))
            asteapta = []
        else:
            out.append(c)
            i += 1
    return "".join(out), corpuri


_PARTI = re.compile(r"&>>?|[<>]+[&|]?|&&|\|\||\|&|\||&|;|\n|\(|\)")
_SEP = {"\n": ";"}


def _fara_comentarii(cmd):
    """Scoate `# ...` pana la newline (nu si newline-ul), doar cand `#` e la inceput de cuvant, in afara ghilimelelor."""
    out, i, n, q = [], 0, len(cmd), None
    inceput = True
    while i < n:
        c = cmd[i]
        if q:
            out.append(c)
            if q == '"' and c == "\\" and i + 1 < n:
                i += 1
                out.append(cmd[i])
            elif c == q:
                q = None
            inceput = False
        elif c == "\\" and i + 1 < n:
            out.append(c + cmd[i + 1])
            i += 1
            inceput = False
        elif c in "'\"":
            q = c
            out.append(c)
            inceput = False
        elif c == "#" and inceput:
            while i < n and cmd[i] != "\n":
                i += 1
            continue
        else:
            out.append(c)
            inceput = c in " \t\r\n" or c in PUNCT
        i += 1
    return "".join(out)


def _imparte(tok):
    """Un token de punctuatie lipita -> separatori/redirectii canonice. Fara newline si cu `<`/`>` ramane neschimbat
    (ca la tokenizarea veche, ex. `<(`)."""
    if "\n" not in tok and re.search("[<>]", tok):
        return [tok]
    return [_SEP.get(m, m) for m in _PARTI.findall(tok)]


def tokeni(cmd):
    try:
        lx = shlex.shlex(_fara_comentarii(cmd), posix=True, punctuation_chars=PUNCT + "\n")
        lx.whitespace_split = True
        lx.whitespace = " \t\r"
        lx.commenters = ""
        brut = list(lx)
    except ValueError:   # ghilimele neînchise: comanda nu se poate citi
        return None
    t = []
    for x in brut:
        if x and all(c in PUNCT + "\n" for c in x):
            t += _imparte(x)
        else:
            t.append(x)
    return t


SEPARATORI = {";", "&&", "||", "|", "|&", "&", "(", ")"}
PREFIXE = {"sudo", "env", "command", "nohup", "exec", "time", "builtin"}
# cuvintele cheie ale compuselor shell: comanda următoare e tot în poziție de comandă (`if true; then touch f; fi`)
CHEI = {"if", "then", "else", "elif", "do", "while", "until", "!", "{", "}", "fi", "done", "esac"}
PLAFON_BASH = 200_000  # caractere: peste, comanda nu se analizează și contează ca scriere în cwd
ADANCIME_BASH = 8      # recursie: `bash -c`, substituții, scripturi care rulează scripturi
# opțiunile cu valoare ale prefixelor (`sudo -u me cp …`); `env -C DIR` mută cwd-ul, `time -o F` scrie F
VAL_PREFIX = {"sudo": {"-u", "-g", "-C", "-h", "-p", "-U", "-r", "-t", "-D", "-R", "-T"}, "env": {"-u", "-C", "-S", "-P"},
              "time": {"-f", "-o"}, "command": set(), "nohup": set(), "exec": {"-a"}, "builtin": set()}
VARIANTE = 16  # combinații de expansiuni ale argumentelor unei comenzi, cel mult (restul se ignoră)
ATRIBUIRE = re.compile(r"(\w+)=(.*)")
_NUME_VAR = re.compile(r"\w+")


def substitutii(cmd):
    """Comenzile din `$( … )` și din backticks, în afara ghilimelelor simple (și în ghilimele duble), pentru recursie."""
    rez, i, q = [], 0, None
    while i < len(cmd):
        c = cmd[i]
        if q == "'":
            q = None if c == "'" else q
        elif c == "\\":
            i += 1
        elif c == "'" and q is None:
            q = "'"
        elif c == '"':
            q = None if q == '"' else '"'
        elif c == "`":
            j = cmd.find("`", i + 1)
            if j < 0:
                break
            rez.append(cmd[i + 1:j])
            i = j
        elif cmd.startswith("$(", i) and not cmd.startswith("$((", i):
            d, j = 1, i + 2
            while j < len(cmd) and d:
                d += {"(": 1, ")": -1}.get(cmd[j], 0)
                j += 1
            rez.append(cmd[i + 2:j - 1])
            i = j - 1
        i += 1
    return rez


def tinte_bash(cmd, cwd, adancime=0, mediu=None):
    """Căile (absolute) pe care o comandă Bash pare să le scrie: țintele redirecționărilor, argumentele comenzilor care
    scriu (`tinte_comanda`) și ce scrie codul inline al unui interpretor (`tinte_grup`). Newline-ul separă comenzile;
    corpurile heredoc devin stdin-ul comenzii lor. O țintă relativă se rezolvă față de cwd-ul inițial și față de cel
    de după `cd`/`pushd` (un `cd` eșuat lasă comanda în cwd-ul vechi); `( … )` își păstrează cwd-ul și variabilele.
    `mediu` (`Mediu`) ține variabilele cunoscute; recursia și subshell-ul primesc o copie."""
    # ce nu se analizează (prea adânc, prea mare, ghilimele neînchise) contează conservator ca scriere în cwd:
    # refuz doar dacă cwd-ul e într-o rulare activă
    if adancime > ADANCIME_BASH or len(cmd) > PLAFON_BASH:
        return [str(Path(cwd))]
    mediu = Mediu(cwd=cwd) if mediu is None else mediu
    if mediu.cwd is None:
        mediu.cwd = cwd
    cmd, corpuri = preproceseaza(cmd)
    sub = [x for c in substitutii(cmd) for x in tinte_bash(c, cwd, adancime + 1, mediu.copie())]   # `"$(touch f)"`, `` `rm f` ``
    t = tokeni(cmd)
    if t is None:
        return [str(Path(cwd))]
    # descriptorul din fața unei redirecționări (`2>`, `2>&1`) nu e cuvânt; cel de după `>&` (`>&1`) rămâne, e ținta lui
    t = [x for i, x in enumerate(t) if not (x.isdigit() and t[i + 1:i + 2] and t[i + 1][0] in "<>"
                                            and not (i and t[i - 1].endswith("&")))]
    cur = anterior = Path(cwd)   # `anterior`: ținta lui `cd -`
    stiva, tinte, k = [], [], 0
    cmd_poz, grup, sari, cd_pend = True, None, False, False
    decl, pentru = False, None   # `export X=v`; `for NUME in CUVINTE` ([nume, în-lista?, valori])
    comanda, produc = [], None   # tokenii comenzii curente; textul comenzii din stânga unui `|`
    pref, pref_val = None, None  # prefixul curent (`sudo`, `env`…) și opțiunea lui care așteaptă valoarea

    def adauga(lista, baza):
        for x in lista:
            if x:
                tinte.append(str(Path(baza, os.path.expanduser(x))))

    def grupa():
        """Țintele grupului curent, pentru fiecare combinație de expansiuni ale argumentelor."""
        nume, alt, stdin, prod = grup
        for a in islice(product(*alt), VARIANTE):
            adauga(tinte_grup([nume, list(a), stdin, prod], cur, adancime, mediu), cur)

    for i, x in enumerate(t):
        if sari:
            sari = False
        elif x in SEPARATORI:
            if grup:
                grupa()
            produc = shlex.join(comanda) if x in ("|", "|&") and comanda else None
            if cd_pend:   # `cd` fără argument: în $HOME
                cur, anterior = Path(os.path.expanduser("~")), cur
            grup, cmd_poz, cd_pend, comanda, decl = None, True, False, [], False
            pref, pref_val = None, None
            if pentru:
                if pentru[0] and pentru[1]:
                    mediu.leaga_bucla(pentru[0], pentru[2])
                pentru = None
            if x == "(":
                stiva.append((cur, mediu))
                mediu = mediu.copie()
            elif x == ")" and stiva:
                cur, mediu = stiva.pop()
        elif x in ("<<", "<<-", "<<<"):    # heredoc: corpul următor; here-string: cuvântul următor
            sari = True
            corp = t[i + 1] if x == "<<<" and i + 1 < len(t) else (corpuri[k] if k < len(corpuri) else None)
            k += x != "<<<"
            if grup is not None:
                grup[2] = corp
        elif re.fullmatch(r"[<>&]*[<>][<>&|]*", x):  # redirecționare: cuvântul următor e ținta, afară de un descriptor
            sari = True
            if ">" in x and i + 1 < len(t) and not re.fullmatch(r"\d+|-", t[i + 1]):
                adauga(expandeaza(t[i + 1], mediu), cur)
        elif pentru is not None:
            if pentru[0] is None:
                pentru[0] = x
            elif not pentru[1]:
                pentru[1] = x == "in"
            else:
                pentru[2] += expandeaza(x, mediu)
        elif cd_pend:
            comanda.append(x)
            if x == "-":   # `cd -`: înapoi în cwd-ul dinainte
                cur, anterior, cd_pend = anterior, cur, False
            elif not x.startswith("-"):
                cur, anterior, cd_pend = Path(cur, os.path.expanduser(expandeaza(x, mediu)[0])), cur, False
        elif cmd_poz:
            if pref_val:   # valoarea unei opțiuni de prefix
                if pref_val == ("env", "-C"):
                    cur = Path(cur, os.path.expanduser(x))
                elif pref_val == ("time", "-o"):
                    adauga([x], cur)
                pref_val = None
                continue
            if pref and x.startswith("-") and len(x) > 1:   # `sudo -n`, `env -i`, `time -p`, `env -C DIR`, `-uroot`
                o = x[:2]
                if o in VAL_PREFIX.get(pref, ()) and len(x) == 2:
                    pref_val = (pref, o)
                elif pref == "env" and o == "-C":
                    cur = Path(cur, os.path.expanduser(x[2:]))
                elif pref == "time" and o == "-o":
                    adauga([x[2:]], cur)
                continue
            x = x[1:] if x.startswith("\\") and len(x) > 1 else x   # `\cp` ocolește doar aliasurile
            if x in PREFIXE or x in CHEI:
                pref = x if x in PREFIXE else None
                continue
            pref = None
            if x == "for":
                pentru = [None, False, []]
                continue
            if x in ATRIBUIRI:
                decl = True
                continue
            atribuire = ATRIBUIRE.fullmatch(x)
            if atribuire:
                mediu.atribuie(*atribuire.groups())
                continue
            if decl and (x.startswith("-") or _NUME_VAR.fullmatch(x)):
                continue   # `declare -x`, `export D` (fără valoare)
            cmd_poz = False
            orig = x
            x = x.rsplit("/", 1)[-1] if "/" in x and not x.endswith("/") else x   # `/usr/bin/cp` = `cp`
            comanda = [x]
            if x != orig and x not in SCRIE and x not in IMBRICATE and x not in COMENZI_SCRIPT and not e_interpretor(x):
                grup = [EXECUTABIL + orig, [], None, produc]   # `./x.sh a b`, `/cale/x.py`: scriptul rulat direct, cu argumentele
                continue
            if x in ("cd", "pushd"):
                cd_pend = True
            elif x in SCRIE or x in IMBRICATE or x in COMENZI_SCRIPT or x == "sed" or e_interpretor(x):
                grup = [x, [], None, produc]
        else:
            comanda.append(x)
            if grup:
                grup[1].append(expandeaza(x, mediu))
    if grup:
        grupa()
    return list(dict.fromkeys(tinte + sub))


EXECUTABIL = "\x00exec:"   # marcajul grupului unui fișier rulat direct


def tinte_grup(grup, cwd, adancime, mediu=None):
    """Țintele unei comenzi `[nume, argumente, stdin, producator]` (`producator`: comanda din stânga unui pipe).
    Comenzile care rulează alte comenzi (`eval`, `xargs`, `find -exec/-delete`, `timeout`…) se parsează recursiv
    (`comenzi_imbricate`; `xargs` adaugă argumente necunoscute din stdin: ținta e cwd-ul). La interpretoare, codul
    inline (`cod_interpretor`): shell-ul recursiv; la python/node/ruby/perl, dacă codul scrie (`scrie_cod`), țintele
    sunt argumentele-țintă literale ale apelurilor de scriere și comenzile pe care le lansează (`tinte_cod`), iar o
    țintă din variabilă (`incert`) întoarce la literalii care arată a cale și la argumente; `perl -i` scrie fișierele
    lui. Un interpretor fără cod inline și `make`/`npm`/`uv`… rulează un script sau o rețetă (`tinte_script`). Restul:
    `tinte_comanda`."""
    nume, a, stdin, producator = grup
    mediu = Mediu() if mediu is None else mediu
    if nume.startswith(EXECUTABIL):
        return tinte_executabil(nume[len(EXECUTABIL):], str(cwd), adancime + 1, a)
    if nume in IMBRICATE:
        rez = []
        for c, d in comenzi_imbricate(nume, a, producator):
            rez += tinte_bash(c.replace(MARC, "."), str(Path(cwd, d) if d else cwd), adancime + 1, mediu.copie())
        return rez
    if nume in COMENZI_SCRIPT:
        return tinte_script(nume, a, str(cwd), adancime)
    if not e_interpretor(nume):
        return tinte_comanda([nume, a])
    ci = cod_interpretor(nume, a, stdin)
    if not ci:
        return tinte_script(nume, a, str(cwd), adancime)
    if ci["familie"] == "shell":
        return tinte_bash(ci["cod"], str(cwd), adancime + 1, mediu.copie())
    rez = list(ci["argumente"]) if ci["pe_loc"] else []
    if scrie_cod(ci["cod"], ci["familie"]):
        tc = tinte_cod(ci["cod"], ci["familie"])
        rez += tc["tinte"]
        for c in tc["comenzi"]:
            rez += tinte_bash(c, str(cwd), adancime + 1, mediu.copie())
        if tc["incert"]:
            atribuite = {m.group(2) for m in re.finditer(r"\b\w+\s*=\s*[rbuRBU]?(['\"])([^'\"\n]+)\1", ci["cod"])}
            rez += [x for x in literali(ci["cod"])
                    if "/" in x or re.search(r"\w\.\w{1,8}$", x) or x in atribuite or Path(cwd, x).exists()]
            rez += list(ci["argumente"])
    return rez
