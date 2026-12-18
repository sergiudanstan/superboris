#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pytest", "pyyaml"]
# ///
"""livrare.py — livrează ramura curentă a acestui repo: verificări, merge, instalare, etichetă, arhivă.

  uv run --script livrare.py --proba        doar verificările; nu schimbă nimic (sau python3 livrare.py …)
  uv run --script livrare.py [--zip DIR]    verificări, apoi: merge la PR, aducerea copiei instalate la zi (fast-forward),
                                    eticheta v<versiune>, arhiva în DIR, ștergerea worktree-ului și a ramurii

Se rulează din worktree-ul ramurii, care are un PR deschis. Refuză livrarea dacă: lucrul nu e comis și urcat, există
fișiere peste 100 MB, diff-ul aduce un secret, testele pică, versiunea nu a crescut sau PR-ul nu are o revizie
independentă a ramurii: un comentariu care începe cu „## Revizie independentă” și conține rândul „Revizuit: <sha>”
(al ultimului commit sau al unui commit al ramurii, dinaintea reparațiilor cerute de revizie),
scris după ce un agent care a primit doar diff-ul l-a citit (vezi .claude/commands/livrare.md). O revizie pe livrare;
a doua doar în cazuri speciale. Scriptul verifică doar că revizia poartă un sha al ramurii; că a scris-o alt agent ține de
procedură. Dacă livrarea se oprește după merge, aceeași comandă (cu același --zip), rulată din nou din worktree, o termină.
"""
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO / "graf" / "scripts"))
ANTET_REVIZIE = "## Revizie independentă"
LIMITA = 100 * 1024 * 1024
MANIFEST = "superboris/.claude-plugin/plugin.json"
# un test în curs (/test-ab) fixează copia instalată: o livrare care ar muta-o îi strică măsurătoarea
FIXARE = Path(os.environ.get("SUPERBORIS_FIXARE", Path.home() / ".claude" / "superboris-fixat.json"))
ISTORIC = "graf/bench/istoric.jsonl"   # `bench run` din copia instalată îi adaugă rânduri: intră în git prin ramură


def sh(*cmd, cwd=REPO):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        sys.exit(f"a eșuat: {' '.join(cmd)}\n{r.stdout}{r.stderr}")
    return r.stdout.strip()


def fisiere_mari(repo=REPO, limita=LIMITA):
    # -z: fără el git pune între ghilimele și escapează numele non-ASCII („arhivă.bin”), care nu mai sunt găsite
    return [f for f in sh("git", "ls-files", "-z", cwd=repo).split("\0") if f
            if (Path(repo) / f).is_file() and (Path(repo) / f).stat().st_size > limita]


def secrete(diff):
    """Rândurile adăugate de diff care arată a secret (același tipar cu care runner-ul scanează nodurile)."""
    from graf import Rulare
    return [l[1:].strip()[:60] for l in diff.splitlines()
            if l.startswith("+") and not l.startswith("+++ ") and Rulare.SECRET.search(l)]


def revizuit(comentarii, sha, din_ramura=None):
    """Există o revizie independentă a acestui cod? Revizia poartă sha-ul commit-ului citit de revizor: e bun cel de
    acum sau, cu `din_ramura` (predicat: commit al ramurii, strămoș al lui HEAD), unul de dinainte de reparațiile ei.
    O livrare are o singură revizie; a doua e opțională, pentru cazuri speciale (vezi .claude/commands/livrare.md)."""
    for c in comentarii:
        if not c["body"].lstrip().startswith(ANTET_REVIZIE):
            continue
        for m in re.finditer(r"(?m)^Revizuit: ([0-9a-f]{40})\s*$", c["body"]):
            if m.group(1) == sha or (din_ramura is not None and din_ramura(m.group(1))):
                return True
    return False


def din_ramura(sha, cwd=REPO):
    """`sha` e un commit al ramurii: strămoș al lui HEAD, dar nu și al lui origin/main (nu codul altcuiva)."""
    def stramos(a, b):
        return subprocess.run(["git", "merge-base", "--is-ancestor", a, b], cwd=cwd, capture_output=True).returncode == 0
    return stramos(sha, "HEAD") and not stramos(sha, "origin/main")


def versiune(text):
    return json.loads(text)["version"]


def ordine(v):
    return [int(x) for x in re.findall(r"\d+", v)]


def principal():
    """Copia instalată: worktree-ul principal al repo-ului."""
    return Path(sh("git", "rev-parse", "--path-format=absolute", "--git-common-dir")).parent.resolve()


def argumente(a):
    """(proba, folderul arhivei sau None); None dacă argumentele nu sunt cele cunoscute."""
    proba, a = "--proba" in a, [x for x in a if x != "--proba"]
    if not a:
        return proba, None
    if len(a) == 2 and a[0] == "--zip" and not a[1].startswith("-"):
        return proba, Path(a[1]).expanduser().resolve()
    return None


def istoric_nepreluat(inst, ramura=REPO):
    """None dacă istoricul băncii din copia instalată are doar rânduri adăugate pe care ramura le conține deja
    (`ramura=None`, după merge: doar rânduri adăugate); altfel motivul pentru care schimbarea lui blochează livrarea."""
    diff = sh("git", "diff", "-U0", "HEAD", "--", ISTORIC, cwd=inst).splitlines()   # și ce e pus în index
    if any(l.startswith("-") and not l.startswith("--- ") for l in diff):
        return f"{ISTORIC} din copia instalată are rânduri șterse sau schimbate"
    noi = [l[1:] for l in diff if l.startswith("+") and not l.startswith("+++ ")]
    if ramura is None:
        return None
    f = Path(ramura) / ISTORIC
    ale_ramurii = set(f.read_text(encoding="utf-8").splitlines()) if f.exists() else set()
    if any(r not in ale_ramurii for r in noi):
        return f"{ISTORIC} din copia instalată are rânduri de bancă pe care ramura nu le are: copiază-le în ramură"


def aduce_la_zi(inst):
    """Fast-forward al copiei instalate peste rândurile adăugate de bancă în istoric: se păstrează, istoricul se pune
    la HEAD, iar după pull rândurile pe care `main` nu le are se adaugă înapoi la coadă. Niciun rând nu se pierde."""
    f = Path(inst) / ISTORIC
    locale = f.read_text(encoding="utf-8").splitlines() if f.exists() else []
    sh("git", "checkout", "-q", "HEAD", "--", ISTORIC, cwd=inst)
    sh("git", "pull", "-q", "--ff-only", cwd=inst)
    din_main = f.read_text(encoding="utf-8").splitlines() if f.exists() else []
    lipsa = [r for r in locale if r not in set(din_main)]
    if lipsa:
        with f.open("a", encoding="utf-8") as o:
            o.write("".join(r + "\n" for r in lipsa))


def fixare(f=None, acum=None):
    """Motivul pentru care copia instalată nu se mută acum, sau None. Fișierul îl scrie /test-ab la pregătire
    ({"commit", "motiv", "expira": secunde epoch}) și îl șterge la evaluare; după `expira` nu mai blochează."""
    f = Path(f or FIXARE)
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
        expira = float(d["expira"])
    except FileNotFoundError:
        return None
    except (OSError, ValueError, KeyError, TypeError):
        return f"{f} nu se poate citi: instalarea e tratată ca fixată; șterge-l dacă nu rulează niciun test"
    if (time.time() if acum is None else acum) > expira:
        return None
    return (f"instalarea e fixată pe {str(d.get('commit', '?'))[:8]} pentru {d.get('motiv', 'un test')} până la "
            f"{time.strftime('%d.%m %H:%M', time.localtime(expira))}: livrează după test sau șterge {f}")


def instalata_curata(inst, ramura=REPO):
    if inst == REPO:
        return "rulează din worktree-ul ramurii, nu din copia instalată"
    if (motiv := istoric_nepreluat(inst, ramura)):
        return motiv
    if (sh("git", "status", "--porcelain", "--", ".", f":(exclude){ISTORIC}", cwd=inst)
            or sh("git", "branch", "--show-current", cwd=inst) != "main"):
        return f"copia instalată ({inst}) are schimbări necomise sau nu e pe main"
    if sh("git", "rev-list", "--count", "origin/main..main", cwd=inst) != "0":
        return f"copia instalată ({inst}) are commit-uri care nu sunt pe GitHub"


def probleme(pr, tinta):
    P = []
    if pr.get("baseRefName") != "main":
        P.append(f"PR-ul țintește {pr.get('baseRefName') or 'o bază lipsă'}, nu main")
    if sh("git", "status", "--porcelain"):
        P.append("există schimbări necomise")
    cap = sh("git", "rev-parse", "HEAD")
    if pr["headRefOid"] != cap:
        P.append("ramura locală nu e cea urcată pe GitHub (git push)")
    if sh("git", "rev-list", "--count", "HEAD..origin/main") != "0":
        P.append("main a avansat: adu-l în ramură (git merge origin/main) și rulează din nou testele")
    P += [f"fișier peste 100 MB: {f}" for f in fisiere_mari()]
    P += [f"secret în diff: {s}…" for s in secrete(sh("git", "diff", "--no-color", "--no-ext-diff", "origin/main...HEAD"))]
    v, veche = versiune((REPO / MANIFEST).read_text(encoding="utf-8")), versiune(sh("git", "show", f"origin/main:{MANIFEST}"))
    if ordine(v) <= ordine(veche):
        P.append(f"versiunea nu a crescut ({veche} → {v})")
    if sh("git", "tag", "-l", f"v{v}") or sh("git", "ls-remote", "--tags", "origin", f"v{v}"):
        P.append(f"eticheta v{v} există deja")
    if not revizuit(pr["comments"], cap, din_ramura):
        P.append(f"PR-ul nu are o revizie independentă a acestei ramuri (comentariu care începe cu „{ANTET_REVIZIE}” "
                 f"și conține rândul „Revizuit: <sha>”, cu sha-ul lui HEAD ({cap}) sau al unui commit al ramurii)")
    P += [x for x in [instalata_curata(principal()), fixare()] if x]
    d = tinta and next(d for d in [tinta, *tinta.parents] if d.exists())
    if tinta and not (d.is_dir() and os.access(d, os.W_OK)):   # un fișier cu numele folderului: mkdir ar pica după merge
        P.append(f"nu pot scrie arhiva în {tinta}")
    t = subprocess.run([sys.executable, "-B", "-m", "pytest"], cwd=REPO, capture_output=True, text=True, encoding="utf-8")
    print("teste:", (t.stdout.strip().splitlines() or ["fără ieșire"])[-1], flush=True)
    if t.returncode:
        P.append("testele pică")
    return P


def note_versiune(changelog, v):
    """Secțiunea `## [v]` din CHANGELOG, fără antet: textul release-ului GitHub (gol dacă lipsește)."""
    m = re.search(rf"^## \[{re.escape(v)}\][^\n]*\n(.*?)(?=^## \[|\Z)", changelog, re.M | re.S)
    return m.group(1).strip() if m else ""


def incheie(nr, ramura, tinta):
    """Tot ce vine după merge. Fiecare pas poate fi repetat, deci o livrare oprită la mijloc se termină la a doua rulare."""
    inst = principal()
    necurata = instalata_curata(inst, None)   # rândurile băncii scrise după merge nu mai au cum să fie în ramură
    if necurata:
        sys.exit(f"PR-ul e îmbinat, dar {necurata}. Repară și rulează din nou aceeași comandă.")
    commit = (json.loads(sh("gh", "pr", "view", str(nr), "--json", "mergeCommit"))["mergeCommit"] or {}).get("oid")
    if not commit:
        sys.exit("PR-ul e îmbinat, dar GitHub nu arată încă commit-ul de merge. Rulează din nou aceeași comandă.")
    if (fix := fixare()):   # PR-ul s-a îmbinat altfel: copia instalată rămâne pe loc până se termină testul
        sys.exit(f"PR-ul e îmbinat, dar {fix}. Rulează din nou aceeași comandă după test.")
    aduce_la_zi(inst)
    sh("git", "merge-base", "--is-ancestor", commit, "main", cwd=inst)
    v = versiune(sh("git", "show", f"{commit}:{MANIFEST}", cwd=inst))
    if not sh("git", "tag", "-l", f"v{v}", cwd=inst):
        sh("git", "tag", f"v{v}", commit, cwd=inst)
    if sh("git", "rev-parse", f"v{v}^{{commit}}", cwd=inst) != commit:
        sys.exit(f"eticheta v{v} există și arată spre alt commit decât cel de merge ({commit[:8]}); nu am urcat-o")
    sh("git", "push", "-q", "origin", f"v{v}", cwd=inst)
    print(f"instalat: v{v} în {inst}")
    if tinta:
        tinta.mkdir(parents=True, exist_ok=True)
        z = tinta / f"superboris-v{v}.zip"
        sh("git", "archive", "--format=zip", "--prefix=superboris/", "-o", str(z), f"v{v}", cwd=inst)
        print(f"arhivă: {z}")
    if subprocess.run(["gh", "release", "view", f"v{v}"], cwd=inst, capture_output=True).returncode:
        note = note_versiune(sh("git", "show", f"{commit}:CHANGELOG.md", cwd=inst), v) or f"v{v}"
        sh("gh", "release", "create", f"v{v}", "--verify-tag", "--title", f"v{v}", "--notes", note,
           *([str(z)] if tinta else []), cwd=inst)
    print(f"release: v{v} pe GitHub")
    os.chdir(inst)
    sh("git", "worktree", "remove", str(REPO), cwd=inst)
    if subprocess.run(["git", "branch", "-d", ramura], cwd=inst, capture_output=True).returncode:
        print(f"ramura locală {ramura} a rămas (git nu o vede îmbinată): șterge-o cu `git branch -D {ramura}`")
    subprocess.run(["git", "push", "-q", "origin", "--delete", ramura], cwd=inst, capture_output=True)
    print(f"șters: worktree-ul {REPO} și ramura {ramura}")


def main(a):
    if a in (["-h"], ["--help"]):
        print(__doc__)
        return
    arg = argumente(a)
    if arg is None:
        sys.exit(__doc__)
    proba, tinta = arg
    ramura = sh("git", "branch", "--show-current")
    if ramura in ("", "main"):
        sys.exit("livrarea se face de pe o ramură cu PR, nu de pe main")
    sh("git", "fetch", "-q", "origin")
    pr = json.loads(sh("gh", "pr", "view", "--json",
                       "number,state,isDraft,comments,headRefOid,baseRefName"))
    if pr.get("baseRefName") != "main":
        sys.exit(f"PR #{pr['number']} țintește {pr.get('baseRefName') or 'o bază lipsă'}, nu main")
    if pr["state"] == "MERGED" and not proba:
        print(f"PR #{pr['number']} e deja îmbinat: termin livrarea")
        return incheie(pr["number"], ramura, tinta)
    if pr["state"] != "OPEN":
        sys.exit(f"PR #{pr['number']} nu e deschis ({pr['state']})")
    P = probleme(pr, tinta)
    if P:
        sys.exit("NU se livrează:\n" + "\n".join(f"- {p}" for p in P))
    if proba:
        print(f"gata de livrare: PR #{pr['number']}" + (" (draft: livrarea îl marchează gata de revizie)" if pr["isDraft"] else ""))
        return
    if pr["isDraft"]:
        sh("gh", "pr", "ready", str(pr["number"]))
    baza = sh("gh", "pr", "view", str(pr["number"]), "--json", "baseRefName", "--jq", ".baseRefName")
    if baza != "main":
        sys.exit(f"PR #{pr['number']} țintește {baza or 'o bază lipsă'}, nu main")
    # squash: `main` cere commituri semnate, iar GitHub semnează commit-ul de squash; prin API, pentru că `gh pr merge`
    # refuză uneori cu „base branch policy prohibits” deși verificările sunt verzi. `sha` = doar commit-ul revizuit:
    # dacă ramura s-a mișcat între verificări și merge, GitHub refuză
    sh("gh", "api", "-X", "PUT", f"repos/{{owner}}/{{repo}}/pulls/{pr['number']}/merge", "-f", "merge_method=squash",
       "-f", f"sha={pr['headRefOid']}")
    incheie(pr["number"], ramura, tinta)


if __name__ == "__main__":
    main(sys.argv[1:])
