#!/usr/bin/env python3
"""livrare.py — livrează ramura curentă a acestui repo: verificări, merge, instalare, etichetă, arhivă.

  python3 livrare.py --proba        doar verificările; nu schimbă nimic
  python3 livrare.py [--zip DIR]    verificări, apoi: merge la PR, aducerea copiei instalate la zi (fast-forward),
                                    eticheta v<versiune>, arhiva în DIR, ștergerea worktree-ului și a ramurii

Se rulează din worktree-ul ramurii, care are un PR deschis. Refuză livrarea dacă: lucrul nu e comis și urcat, repo-ul
nu e privat, există fișiere peste 100 MB, diff-ul aduce un secret, testele pică, versiunea nu a crescut sau PR-ul nu
are o revizie independentă făcută după ultimul commit (un comentariu care începe cu „## Revizie independentă”,
scris de un agent care a primit doar diff-ul; vezi .claude/commands/livrare.md).
"""
import json
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO / "graf" / "scripts"))
ANTET_REVIZIE = "## Revizie independentă"
LIMITA = 100 * 1024 * 1024


def sh(*cmd, cwd=REPO):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        sys.exit(f"a eșuat: {' '.join(cmd)}\n{r.stdout}{r.stderr}")
    return r.stdout.strip()


def fisiere_mari(repo=REPO, limita=LIMITA):
    return [f for f in sh("git", "ls-files", cwd=repo).splitlines()
            if (Path(repo) / f).is_file() and (Path(repo) / f).stat().st_size > limita]


def secrete(diff):
    """Rândurile adăugate de diff care arată a secret (același tipar cu care runner-ul scanează nodurile)."""
    from graf import Rulare
    return [l[1:].strip()[:60] for l in diff.splitlines()
            if l.startswith("+") and not l.startswith("+++") and Rulare.SECRET.search(l)]


def revizie_proaspata(comentarii, ultimul_commit):
    """Există o revizie independentă scrisă după ultimul commit? Datele sunt ISO 8601 în UTC, cum le dă gh."""
    return any(c["body"].lstrip().startswith(ANTET_REVIZIE) and c["createdAt"] >= ultimul_commit for c in comentarii)


def versiune(text):
    return json.loads(text)["version"]


def probleme():
    P = []
    if sh("git", "status", "--porcelain"):
        P.append("există schimbări necomise")
    ramura = sh("git", "branch", "--show-current")
    if ramura in ("", "main"):
        sys.exit("livrarea se face de pe o ramură cu PR, nu de pe main")
    sh("git", "fetch", "-q", "origin")
    pr = json.loads(sh("gh", "pr", "view", "--json", "number,state,isDraft,comments,headRefOid,commits"))
    if pr["state"] != "OPEN":
        sys.exit(f"PR #{pr['number']} nu e deschis ({pr['state']})")
    if pr["headRefOid"] != sh("git", "rev-parse", "HEAD"):
        P.append("ramura locală nu e cea urcată pe GitHub (git push)")
    if sh("git", "rev-list", "--count", "HEAD..origin/main") != "0":
        P.append("main a avansat: adu-l în ramură (git merge origin/main) și rulează din nou testele")
    if sh("gh", "repo", "view", "--json", "visibility", "-q", ".visibility") != "PRIVATE":
        P.append("repo-ul nu e privat")
    P += [f"fișier peste 100 MB: {f}" for f in fisiere_mari()]
    P += [f"secret în diff: {s}…" for s in secrete(sh("git", "diff", "origin/main...HEAD"))]
    f = "superboris/.claude-plugin/plugin.json"
    v = versiune((REPO / f).read_text(encoding="utf-8"))
    if v == versiune(sh("git", "show", f"origin/main:{f}")):
        P.append(f"versiunea nu a crescut ({v})")
    if sh("git", "tag", "-l", f"v{v}"):
        P.append(f"eticheta v{v} există deja")
    if not revizie_proaspata(pr["comments"], pr["commits"][-1]["committedDate"]):
        P.append(f"PR-ul nu are o revizie independentă după ultimul commit (comentariu care începe cu „{ANTET_REVIZIE}”)")
    t = subprocess.run([sys.executable, "-B", "-m", "pytest"], cwd=REPO, capture_output=True, text=True, encoding="utf-8")
    print("teste:", (t.stdout.strip().splitlines() or ["fără ieșire"])[-1], flush=True)
    if t.returncode:
        P.append("testele pică")
    return P, pr["number"], ramura, v


def main(a):
    if any(x in a for x in ("-h", "--help")):
        sys.exit(__doc__)
    tinta = None
    if "--zip" in a:
        if a.index("--zip") + 1 >= len(a):
            sys.exit("lipsește folderul de după --zip")
        tinta = Path(a[a.index("--zip") + 1]).expanduser()
    P, pr, ramura, v = probleme()
    if P:
        sys.exit("NU se livrează:\n" + "\n".join(f"- {p}" for p in P))
    if "--proba" in a:
        print(f"gata de livrare: PR #{pr}, v{v}")
        return
    principal = Path(sh("git", "worktree", "list", "--porcelain").splitlines()[0].split(" ", 1)[1])
    if principal == REPO:
        sys.exit("rulează din worktree-ul ramurii, nu din copia instalată")
    if sh("git", "status", "--porcelain", cwd=principal) or sh("git", "branch", "--show-current", cwd=principal) != "main":
        sys.exit(f"copia instalată ({principal}) are schimbări necomise sau nu e pe main; nu am făcut merge")
    sh("gh", "pr", "merge", str(pr), "--merge")
    sh("git", "pull", "-q", "--ff-only", cwd=principal)
    sh("git", "tag", f"v{v}", cwd=principal)
    sh("git", "push", "-q", "origin", f"v{v}", cwd=principal)
    print(f"instalat: v{v} în {principal}")
    if tinta:
        tinta.mkdir(parents=True, exist_ok=True)
        z = tinta / f"superboris-v{v}.zip"
        sh("git", "archive", "--format=zip", "--prefix=superboris/", "-o", str(z), f"v{v}", cwd=principal)
        print(f"arhivă: {z}")
    os.chdir(principal)
    sh("git", "worktree", "remove", str(REPO), cwd=principal)
    sh("git", "branch", "-d", ramura, cwd=principal)
    subprocess.run(["git", "push", "-q", "origin", "--delete", ramura], cwd=principal, capture_output=True)
    print(f"șters: worktree-ul {REPO} și ramura {ramura}")


if __name__ == "__main__":
    main(sys.argv[1:])
