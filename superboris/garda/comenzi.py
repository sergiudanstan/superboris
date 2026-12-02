"""Țintele de scriere ale comenzilor obișnuite (`cp`, `mv`, `sed -i`, `git`, `curl`, …)."""
import os
import re

SCRIE = {"tee", "cp", "mv", "mkdir", "touch", "rm", "rmdir", "ln", "install", "dd", "truncate", "chmod", "rsync", "patch",
         "unlink", "mktemp", "awk", "gawk", "curl", "wget", "tar", "unzip", "git", "gzip", "gunzip", "bzip2", "bunzip2",
         "xz", "unxz", "zstd", "zip", "shred", "mkfifo", "mknod", "pip", "pip3", "cargo"}
_TINTA = {"-t", "--target-directory"}
# flagurile urmate de o valoare care nu e țintă (`truncate -s 0`, `sed -e EXPR`); `-t DIR` e ținta lui cp/mv/ln/install
VALORI = {"cp": _TINTA | {"-S", "--suffix"}, "mv": _TINTA | {"-S", "--suffix"}, "ln": _TINTA | {"-S", "--suffix"},
          "install": _TINTA | {"-m", "-o", "-g", "-S", "--mode", "--owner", "--group", "--suffix"},
          "truncate": {"-s", "-r", "--size", "--reference"},
          "sed": {"-e", "-f", "--expression", "--file", "-l", "--line-length"},
          "chmod": {"--reference"},  # F e fișierul de referință (citit), nu ținta
          "rsync": {"-e", "--rsh"}, "touch": {"-t", "-d", "-r", "--date", "--reference"}, "patch": {"-i", "--input", "-p", "-d", "--directory", "-o", "--output"}}
EXPR = {"-e", "-f", "--expression", "--file"}  # sed: expresia dată prin flag (atunci toate poziționalele sunt fișiere)
# comenzile GNU cu getopt_long, care acceptă orice prefix unic al unei opțiuni lungi (`--targ` = `--target-directory`);
# rsync (popt) nu face abrevieri. Opțiunile lungi cunoscute: cele din VALORI, plus cele de mai jos (fără valoare separată)
GNU = {"cp", "mv", "ln", "install", "truncate", "sed", "touch", "patch", "chmod", "tar"}
LUNGI = {"sed": {"--in-place"}, "install": {"--directory"},
         "tar": {"--extract", "--get", "--create", "--append", "--update", "--list", "--to-stdout", "--file", "--directory"}}
MOD = re.compile(r"-[rwxXstugoa0-7,+=-]+")  # chmod: `-x`, `-rwx`, `-x,g+w` sunt modul, nu flaguri


def lung_intreg(nume, lung):
    """Opțiunea lungă întreagă pe care o abreviază `lung` (`cp --targ` → `--target-directory`), dacă e prefixul unei
    singure opțiuni cunoscute a comenzii GNU `nume`; altfel `lung` neschimbat (un prefix ambiguu GNU îl refuză oricum)."""
    cunoscute = {f for f in VALORI.get(nume, ()) if f.startswith("--")} | LUNGI.get(nume, set())
    if nume not in GNU or lung in cunoscute or len(lung) < 3:
        return lung
    potrivite = [f for f in cunoscute if f.startswith(lung)]
    return potrivite[0] if len(potrivite) == 1 else lung


def _valoare(a, i, x, j):
    """Valoarea unui flag scurt din grupul `x` (la poziția j): restul grupului sau argumentul următor; (valoare, i nou)."""
    val = x[j + 1:]
    if not val and i + 1 < len(a):
        i += 1
        val = a[i]
    return val, i


def _unlink(a):
    return [x for x in a if not x.startswith("-")] if "--" not in a else a[a.index("--") + 1:]


def _mktemp(a):
    """`mktemp [-d] [-p DIR] [TEMPLATE]`: șablonul (sub DIR, dacă e dat); fără argumente scrie în tmp (nimic)."""
    poz, d, i, tmpdir = [], "", 0, False
    while i < len(a):
        x = a[i]
        if x == "--":
            poz += a[i + 1:]
            break
        if x.startswith("--"):
            lung, egal, val = x.partition("=")
            if lung in ("--tmpdir", "--tmp"):
                if egal:
                    d = val
                else:
                    tmpdir = True
        elif x.startswith("-") and len(x) > 1:
            for j, c in enumerate(x[1:], 1):
                if c == "p":
                    d, i = _valoare(a, i, x, j)
                    break
                if c == "t":
                    tmpdir = True
        else:
            poz.append(x)
        i += 1
    if d:
        return [os.path.join(d, poz[0])] if poz else [d]
    return [] if tmpdir else poz[:1]


def _awk(a):
    """`awk -i inplace … fișiere`: fișierele (după program; cu `-f`/`-e` toate poziționalele); plus fișierele în care
    scrie programul inline (`print … > "f"`)."""
    poz, inplace, prog, i = [], False, False, 0
    while i < len(a):
        x = a[i]
        if x == "--":
            poz += a[i + 1:]
            break
        if x.startswith("--"):
            lung, egal, val = x.partition("=")
            if lung in ("--include", "--source", "--file", "--exec", "--load", "--assign", "--field-separator") and not egal and i + 1 < len(a):
                i += 1
                val = a[i]
            inplace |= lung == "--include" and val.startswith("inplace")
            prog |= lung in ("--file", "--source", "--exec")
        elif x.startswith("-") and len(x) > 1:
            for j, c in enumerate(x[1:], 1):
                if c in "FvfieElW":
                    val, i = _valoare(a, i, x, j)
                    inplace |= c == "i" and val.startswith("inplace")
                    prog |= c in "feE"
                    break
        else:
            poz.append(x)
        i += 1
    # programul inline poate scrie el însuși: `print … > "f"`, `>> "f"`, `printf … > "f"`
    din_program = [] if prog or not poz else re.findall(r'>>?\s*"([^"\n]+)"', poz[0])
    if not inplace:
        return din_program
    poz = poz if prog else poz[1:]
    return din_program + [x for x in poz if not re.fullmatch(r"[A-Za-z_]\w*=.*", x)]


def _curl(a):
    """`curl -o F`, `-O` (numele din URL, în cwd → "."), `--output-dir D`, plus `-D`/`-c` (fișiere scrise)."""
    out, dirs, ofiles, dot, i = [], "", [], False, 0
    while i < len(a):
        x = a[i]
        if x.startswith("--"):
            lung, egal, val = x.partition("=")
            if lung in ("--output", "--output-dir", "--dump-header", "--cookie-jar") and not egal and i + 1 < len(a):
                i += 1
                val = a[i]
            if lung == "--output":
                ofiles.append(val)
            elif lung == "--output-dir":
                dirs = val
            elif lung in ("--dump-header", "--cookie-jar"):
                out.append(val)
            elif lung in ("--remote-name", "--remote-name-all"):
                dot = True
        elif x.startswith("-") and len(x) > 1 and x != "-":
            for j, c in enumerate(x[1:], 1):
                if c == "O":
                    dot = True
                elif c in "oDc":
                    val, i = _valoare(a, i, x, j)
                    (ofiles if c == "o" else out).append(val)
                    break
                elif c in "AbCdeEFHKmPQrTtuUwxXyYz":
                    _, i = _valoare(a, i, x, j)
                    break
        i += 1
    res = [os.path.join(dirs, f) for f in ofiles if f != "-"] + out
    if dot:
        res.append(dirs or ".")
    return res


def _wget(a):
    """`wget -O F` (`-O -` nimic), `-P DIR`, fără ele cwd; jurnalul `-o`/`-a` e și el scris."""
    doc, pre, log, i = None, "", [], 0
    while i < len(a):
        x = a[i]
        if x.startswith("--"):
            lung, egal, val = x.partition("=")
            if lung in ("--output-document", "--directory-prefix", "--output-file", "--append-output") and not egal and i + 1 < len(a):
                i += 1
                val = a[i]
            if lung == "--output-document":
                doc = val
            elif lung == "--directory-prefix":
                pre = val
            elif lung in ("--output-file", "--append-output"):
                log.append(val)
        elif x.startswith("-") and len(x) > 1 and x != "-":
            for j, c in enumerate(x[1:], 1):
                if c in "OPoaeTtwUQiBlIXD":
                    val, i = _valoare(a, i, x, j)
                    if c == "O":
                        doc = val
                    elif c == "P":
                        pre = val
                    elif c in "oa":
                        log.append(val)
                    break
        i += 1
    if doc is not None:
        return ([] if doc == "-" else [doc]) + log
    return [pre or "."] + log


def _tar(a):
    """`tar x…` → `-C D` sau "."; `tar c…f ARH` (și r/u) → arhiva; `t` nimic. Prima grupă poate fi fără `-` (`tar xf a`)."""
    mod = set()
    arh, dirs, i, vechi = None, [], 0, not (a and a[0].startswith("-"))
    cu_val = []                                  # flagurile cu valoare dintr-o grupă veche, în ordinea lor
    while i < len(a):
        x = a[i]
        if x.startswith("--"):
            lung, egal, val = x.partition("=")
            lung = lung_intreg("tar", lung)
            if lung in ("--file", "--directory") and not egal and i + 1 < len(a):
                i += 1
                val = a[i]
            if lung == "--file":
                arh = val
            elif lung == "--directory":
                dirs.append(val)
            elif lung in ("--extract", "--get"):
                mod.add("x")
            elif lung in ("--create", "--append", "--update"):
                mod.add("c")
            elif lung == "--to-stdout":
                mod.add("O")
        elif (x.startswith("-") and len(x) > 1) or (vechi and i == 0):
            g = x if x.startswith("-") else "-" + x
            for j, c in enumerate(g[1:], 1):
                if c in "xcru":
                    mod.add("x" if c == "x" else "c")
                elif c == "O":
                    mod.add("O")
                if c in "fCbLNTXIKVgHMF" and not (vechi and i == 0):
                    val, i = _valoare(a, i, g, j)
                    if c == "f":
                        arh = val
                    elif c == "C":
                        dirs.append(val)
                    break
                if c in "fC" and vechi and i == 0:
                    cu_val.append(c)
            if vechi and i == 0:                 # `tar xf a -C D`: valorile vin din argumentele următoare, în ordine
                for c in cu_val:
                    if i + 1 < len(a):
                        i += 1
                        if c == "f":
                            arh = a[i]
                        else:
                            dirs.append(a[i])
        i += 1
    res = []
    if "x" in mod and "O" not in mod:
        res += dirs or ["."]
    if "c" in mod and arh and arh != "-":
        res.append(arh)
    return res


def _unzip(a):
    """`unzip a.zip [-d D]` → D sau "."; `-l`/`-t`/`-p`/`-v`/`-z`/`-c` nu extrag pe disc."""
    d, cit, i = None, False, 0
    while i < len(a):
        x = a[i]
        if x.startswith("-") and len(x) > 1:
            for j, c in enumerate(x[1:], 1):
                if c == "d":
                    d, i = _valoare(a, i, x, j)
                    break
                if c in "ltpvzcZ":
                    cit = True
                if c == "x" or c == "P" or c == "Z":
                    break
        i += 1
    return [] if cit else [d or "."]


_GIT_VAL = {"-c", "--git-dir", "--work-tree", "--namespace", "--super-prefix", "--config-env", "--exec-path"}


def _fara_valori(r, val):
    """Poziționalele unui git/subcomandă, fără flaguri și fără valorile separate ale celor din `val`."""
    rez, i = [], 0
    while i < len(r):
        if r[i] in val:
            i += 1
        elif not r[i].startswith("-"):
            rez.append(r[i])
        i += 1
    return rez


_GIT_SCRIE = {"apply", "am", "pull", "merge", "rebase", "cherry-pick", "revert"}  # mereu "." (clean și reset au propriile reguli)


def _grup(x):
    """Literele unui grup de flaguri scurte (`-fb` → "fb"); "" pentru un flag lung sau un pozițional."""
    return x[1:] if x.startswith("-") and not x.startswith("--") else ""


def _sfarsit(r):
    """Împarte argumentele la primul `--`: (înainte, după); după e None fără `--`."""
    return (r[:r.index("--")], r[r.index("--") + 1:]) if "--" in r else (r, None)


def _checkout(r, aici, cai):
    """`checkout -b X` fără punct de pornire nu schimbă arborele; `-- f` și `ref -- f` ating doar f; restul schimbă arborele."""
    avant, dupa = _sfarsit(r)
    poz, creat, flaguri, pf, i = [], False, False, False, 0
    while i < len(avant):
        x = avant[i]
        if x in ("-b", "-B", "--orphan"):
            creat, i = True, i + 1
        elif x.startswith("--orphan="):
            creat = True
        elif x.startswith("--pathspec-from-file"):
            pf = True
            i += "=" not in x
        elif x.startswith("-") and len(x) > 1:
            flaguri = True
            g = _grup(x)
            for j, c in enumerate(g):
                if c in "bB":   # `-bX` (valoare lipită) sau `-fb X`
                    creat = True
                    i += j == len(g) - 1
                    break
        else:
            poz.append(x)
        i += 1
    if pf:
        return aici()
    if dupa is not None:
        return cai(dupa) or aici()
    if creat:
        return aici() if poz else []
    return aici() if poz or flaguri else []


def _switch(r, aici):
    """`switch -c X` fără punct de pornire nu schimbă arborele; `switch X` îl schimbă."""
    poz, creat, i = [], False, 0
    while i < len(r):
        x = r[i]
        if x in ("-c", "-C", "--create", "--force-create", "--orphan"):
            creat, i = True, i + 1
        elif x.startswith(("--create=", "--force-create=", "--orphan=")):
            creat = True
        elif x.startswith("-") and len(x) > 1:
            g = _grup(x)
            for j, c in enumerate(g):
                if c in "cC":
                    creat = True
                    i += j == len(g) - 1
                    break
        else:
            poz.append(x)
        i += 1
    return aici() if poz else []


def _restore(r, aici, cai):
    """`restore --staged f` atinge doar indexul; altfel fișierele date (sau "." fără ele)."""
    avant, dupa = _sfarsit(r)
    fis, staged, lucru, pf, i = list(dupa or []), False, False, False, 0
    while i < len(avant):
        x = avant[i]
        if x in ("-s", "--source"):
            i += 1
        elif x.startswith("--pathspec-from-file"):
            pf = True
            i += "=" not in x
        elif x.startswith("--"):
            staged |= x.startswith("--st")
            lucru |= x.startswith("--w") or x.startswith("--p")   # --worktree, --patch
        elif x.startswith("-") and len(x) > 1:
            g = _grup(x)
            for j, c in enumerate(g):
                if c == "s":
                    i += j == len(g) - 1
                    break
                staged |= c == "S"
                lucru |= c in "Wp"
        else:
            fis.append(x)
        i += 1
    if staged and not lucru:
        return []
    return aici() if pf else (cai(fis) or aici())


def _rm_mv(r, aici, cai):
    """`rm --cached`/`-n` și `mv -n` nu ating fișierele; altfel toate poziționalele (`mv a b` → a, b)."""
    avant, dupa = _sfarsit(r)
    fis, i = list(dupa or []), 0
    while i < len(avant):
        x = avant[i]
        if x.startswith("--pathspec-from-file"):
            return aici()
        if x.startswith("--"):
            if x.startswith("--ca") or x.startswith("--dr"):   # --cached, --dry-run
                return []
        elif x.startswith("-") and len(x) > 1:
            if "n" in _grup(x):
                return []
        else:
            fis.append(x)
        i += 1
    return cai(fis) or aici()


def _git(a):
    """`git` care scrie în arbore: ținta e "." (sub `-C DIR`) sau fișierele date; `init`/`clone` au folderul lor; citirile,
    indexul, ramurile și `checkout -b`/`switch -c` fără punct de pornire nu scriu fișiere."""
    baza, i, lucru = [], 0, []
    while i < len(a) and a[i].startswith("-"):
        x = a[i]
        if x == "-C" and i + 1 < len(a):
            i += 1
            baza.append(a[i])
        elif x.startswith("-C") and len(x) > 2:
            baza.append(x[2:])
        elif x in _GIT_VAL:
            i += 1
        elif x.startswith("--work-tree="):
            lucru.append(x.partition("=")[2])
        i += 1
    if i >= len(a):
        return []
    sub, r = a[i], a[i + 1:]
    poz = [x for x in r if not x.startswith("-")]
    pre = os.path.join(*baza) if baza else ""

    def aici(*c):
        return [os.path.join(pre, *(c or (".",)))]

    def cai(fis):
        return [os.path.join(pre, f) for f in fis]
    if sub == "checkout":
        return _checkout(r, aici, cai)
    if sub == "switch":
        return _switch(r, aici)
    if sub == "restore":
        return _restore(r, aici, cai)
    if sub in ("rm", "mv"):
        return _rm_mv(r, aici, cai)
    if sub in _GIT_SCRIE:
        if sub == "apply" and any(x in ("--check", "--stat", "--numstat", "--summary") for x in r):
            return []
        return aici()
    if sub == "clean":
        return [] if any(x in ("-n", "--dry-run") or (x[:1] == "-" and x[1:2] != "-" and "n" in x) for x in r) else aici()
    if sub == "reset":
        return aici() if any(x.startswith(("--ha", "--me", "--ke")) for x in r) else []
    if sub == "stash":
        sa = r[0] if r and not r[0].startswith("-") else "push"
        return [] if sa in ("list", "show", "drop", "clear", "create", "store") else aici()
    if sub == "init":
        return aici(poz[0]) if poz else aici()
    if sub == "clone":
        return aici(poz[1]) if len(poz) > 1 else aici()
    if sub == "worktree":
        act = poz[:1]
        if act == ["add"]:
            p = _fara_valori(r, {"-b", "-B", "--reason"})
            return aici(p[1]) if len(p) > 1 else []
        if act in (["remove"], ["move"]):
            p = _fara_valori(r, {"--reason"})
            return [os.path.join(pre, x) for x in p[1:]] or aici()
        return aici() if act == ["prune"] else []
    if sub == "submodule":
        p = _fara_valori(r, {"-b", "--branch", "--name", "--depth", "--reference", "-j", "--jobs"})
        if p[:1] == ["add"]:
            return aici(p[2]) if len(p) > 2 else (aici(p[1]) if len(p) > 1 else aici())
        if p[:1] == ["foreach"]:
            return aici()
        if p[:1] in (["update"], ["init"], ["deinit"], ["sync"]):
            return [os.path.join(pre, x) for x in p[1:]] or aici()
        return aici() if not p else []
    return []


def _poz(a):
    """Argumentele poziționale (fără flaguri; după `--` toate)."""
    if "--" in a:
        i = a.index("--")
        return [x for x in a[:i] if not x.startswith("-")] + a[i + 1:]
    return [x for x in a if not x.startswith("-")]


def _comprimare(a):
    """`gzip/bzip2/xz f` scriu `f.gz` lângă `f` și șterg `f`: fișierele; `-c`/`-t`/`-l`/stdout: nimic; `-d` la fel (în loc)."""
    if any(x.startswith("-") and not x.startswith("--") and set(x[1:]) & set("ctl") for x in a) or \
            any(x in ("--stdout", "--to-stdout", "--test", "--list") for x in a):
        return []
    return _poz(a)


def _zip(a):
    """`zip ARH fișiere`: arhiva; `-d`/`-u`/`-m` (mută fișierele în arhivă): și fișierele."""
    p = _poz(a)
    muta = any(x.startswith("-") and not x.startswith("--") and "m" in x for x in a)
    return (p if muta else p[:1]) if p else []


def _pip(a):
    """`pip install -t DIR` / `--target DIR` / `--prefix DIR` / `--root DIR`: DIR; `pip install -e .`: cwd-ul (egg-info)."""
    if not a or a[0] not in ("install", "download", "wheel"):
        return []
    for i, x in enumerate(a):
        for o in ("-t", "--target", "--prefix", "--root", "-d", "--dest", "-w", "--wheel-dir"):
            if x == o and i + 1 < len(a):
                return [a[i + 1]]
            if x.startswith(o + "=") and o.startswith("--"):
                return [x.split("=", 1)[1]]
    return ["."] if "-e" in a or "--editable" in a or a[0] != "install" else []


def _uv_sync(a):
    """`uv sync|lock|venv|add|remove|pip install`: `.venv`, `uv.lock`, `pyproject.toml` în cwd (sau `--directory DIR`)."""
    baza = "."
    for i, x in enumerate(a):
        if x in ("--directory", "--project") and i + 1 < len(a):
            baza = a[i + 1]
        elif x.startswith(("--directory=", "--project=")):
            baza = x.split("=", 1)[1]
    if a and a[0] in ("sync", "lock", "add", "remove", "venv", "init"):
        return [baza]
    if a[:2] == ["pip", "install"]:
        return [baza]
    return []


def _cargo(a):
    """`cargo build|test|run|install|clean|fmt|fix|update|add|new|init`: cwd-ul (`target/`, `Cargo.lock`, sursele)."""
    return ["."] if a and a[0] in ("build", "b", "test", "t", "run", "r", "install", "clean", "fmt", "fix", "update",
                                   "add", "remove", "new", "init", "bench", "doc") else []


EXTRA = {"unlink": _unlink, "mktemp": _mktemp, "awk": _awk, "gawk": _awk, "curl": _curl, "wget": _wget,
         "tar": _tar, "unzip": _unzip, "git": _git, "gzip": _comprimare, "gunzip": _comprimare, "bzip2": _comprimare,
         "bunzip2": _comprimare, "xz": _comprimare, "unxz": _comprimare, "zstd": _comprimare, "zip": _zip,
         "shred": _poz, "mkfifo": _poz, "mknod": lambda a: _poz(a)[:1], "pip": _pip, "pip3": _pip, "cargo": _cargo}


# sed: flagul `w F` al comenzii `s/…/…/` și comanda `w F` (la început, după `;`, `}` sau după o adresă)
_SED_S_W = re.compile(r"s([^\\\n])(?:\\.|(?!\1).)*\1(?:\\.|(?!\1).)*\1[gpIiMme0-9]*w\s+([^;\n]+)")
_SED_W = re.compile(r"(?:^|[;\n{}])\s*(?:\d+|\$|/(?:\\.|[^/])*/)?(?:,(?:\d+|\$|/(?:\\.|[^/])*/))?\s*w\s+([^;\n]+)")

def tinte_comanda(grup):
    """Țintele de scriere ale unei comenzi din SCRIE (sau sed), din argumentele ei. La dd doar `of=`; la cp/ln/install/
    rsync ținta e `-t DIR` (și `-rt DIR`, `-tDIR`, `--target-directory=DIR`) sau ultimul argument; la mv și sursele
    (dispar din folder); la sed doar cu `-i` (și `-ni`), fără expresie (afară de `-e`/`-f`) și fără valoarea lui `-l N`;
    la chmod fără mod (primul pozițional, sau `-x`, `-rwx`, `-x,g+w`, care sunt modul, nu flaguri; cu un mod dat așa
    ori cu `--reference`, toate poziționalele sunt fișiere). La comenzile GNU (vezi GNU) o opțiune lungă abreviată
    (`--targ`, `--expr=`, `--in-pl`, `--ref=`) contează ca opțiunea întreagă, dacă prefixul e unic (`lung_intreg`)."""
    if not grup:
        return []
    nume, a = grup
    if nume == "dd":
        return [x[3:] for x in a if x.startswith("of=")]
    if nume in EXTRA:
        return EXTRA[nume](a)
    poz, flaguri, tinta, i, dpatch, opatch = [], [], [], 0, [], []
    expr = pe_loc = mod = dirs = False   # sed: expresia dată prin -e/-f; -i prezent; chmod: modul dat ca `-x`
    val_ok = VALORI.get(nume, ())
    while i < len(a):
        x = a[i]
        if x == "--":
            poz += a[i + 1:]
            break
        if not (x.startswith("-") and len(x) > 1):
            poz.append(x)
        elif nume == "chmod" and not x.startswith("--") and MOD.fullmatch(x):
            mod = True
        elif x.startswith("--"):   # flag lung: `--nume=valoare` sau `--nume valoare`, poate abreviat (`--targ`)
            lung, egal, val = x.partition("=")
            lung = lung_intreg(nume, lung)
            flaguri.append(lung)
            pe_loc |= lung == "--in-place"
            dirs |= nume == "install" and lung == "--directory"
            if lung in val_ok and not egal and i + 1 < len(a):
                i += 1
                val = a[i]
            if lung in val_ok:
                expr |= lung in EXPR
                if lung in _TINTA:
                    tinta.append(val)
                if nume == "patch" and lung == "--directory":
                    dpatch.append(val)
                if nume == "patch" and lung == "--output":
                    opatch.append(val)
        else:                      # flaguri scurte lipite (`-rt DIR`, `-tDIR`, `-ni`): primul care cere o valoare
            flaguri.append(x)      # o ia din restul grupului sau din argumentul următor
            for j, c in enumerate(x[1:], 1):
                if nume == "sed" and c in "iI":   # `-I` (BSD) = `-i`; restul e sufixul copiei; macOS: sufixul gol
                    pe_loc = True
                    # sufix separat: '' sau unul care începe cu '.' (un script sed cu '.' la început e invalid în GNU)
                    if j == len(x) - 1 and a[i + 1:i + 2] and (a[i + 1] == "" or a[i + 1][0] == "."):
                        i += 1
                    break
                dirs |= nume == "install" and c == "d"
                if "-" + c in val_ok:
                    val = x[j + 1:]
                    if not val and i + 1 < len(a):
                        i += 1
                        val = a[i]
                    expr |= "-" + c in EXPR
                    if "-" + c in _TINTA:
                        tinta.append(val)
                    if nume == "patch" and c == "d":
                        dpatch.append(val)
                    if nume == "patch" and c == "o":
                        opatch.append(val)
                    break
        i += 1
    if nume == "sed":
        # comanda `w FIȘIER` (și `s/…/…/w FIȘIER`) din expresie scrie fișierul, cu sau fără -i
        exprs = [x for j, x in enumerate(a) if j and a[j - 1] in ("-e", "--expression")] or poz[:1 if not expr else 0]
        scrise = [m.group(m.lastindex).strip() for e in exprs for rx in (_SED_S_W, _SED_W) for m in rx.finditer(e)]
        return scrise + ((poz if expr else poz[1:]) if pe_loc else [])
    if nume == "mv":
        return tinta + poz
    if nume == "install" and dirs:      # `install -d D…`: toate poziționalele sunt foldere create
        return poz
    if nume == "patch":                 # fără fișier pozițional scrie în arborele curent (`-d DIR` îl mută)
        d = dpatch[-1] if dpatch else ""
        if opatch:                      # `-o OUT`: scrie doar OUT, fișierul pozițional e citit
            return [os.path.join(d, opatch[-1])]
        return [os.path.join(d, poz[0])] if poz else [d or "."]
    if nume in ("cp", "ln", "install", "rsync"):
        return tinta or (poz[-1:] if len(poz) > 1 else [])
    if nume == "chmod":
        return poz if mod or "--reference" in flaguri else poz[1:]
    return poz
