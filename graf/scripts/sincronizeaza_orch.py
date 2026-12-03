"""Copia clientului herdr din orch (stratul de transport sub superboris, decizia utilizatorului din 03.12.2026).

Apel: python sincronizeaza_orch.py <repo_orch>   (de exemplu C:/WORK/orchestrator-mqtt)

Copiază fișierele din FISIERE în `orch_nucleu/` și scrie `orch_nucleu/ORIGINE.json`: commitul sursă și sha256-ul
fiecărui fișier, calculat pe text cu capetele de linie unificate (git poate pune CRLF la checkout pe Windows).
`graf/tests/test_orch_nucleu.py` pică dacă o copie diferă de hash-ul notat: copia nu se editează de mână.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

FISIERE = {"src/orch/herdr.py": "herdr.py"}
DEST = Path(__file__).resolve().parent / "orch_nucleu"


def amprenta(text):
    return hashlib.sha256(text.replace("\r\n", "\n").encode("utf-8")).hexdigest()


def main(argv):
    if len(argv) != 1:
        print(__doc__)
        return 2
    sursa = Path(argv[0]).resolve()
    commit = subprocess.run(["git", "-C", str(sursa), "rev-parse", "HEAD"], capture_output=True, text=True)
    murdar = subprocess.run(["git", "-C", str(sursa), "status", "--porcelain", "--", *FISIERE],
                            capture_output=True, text=True).stdout.strip()
    if commit.returncode or murdar:
        print(f"refuz: {sursa} nu e un repo git curat pentru {list(FISIERE)} (copia trebuie să vină dintr-un commit)")
        return 1
    DEST.mkdir(exist_ok=True)
    hashuri = {}
    for rel, nume in FISIERE.items():
        text = (sursa / rel).read_text(encoding="utf-8").replace("\r\n", "\n")
        (DEST / nume).write_text(text, encoding="utf-8", newline="\n")
        hashuri[nume] = amprenta(text)
    (DEST / "ORIGINE.json").write_text(json.dumps(
        {"repo": "orchestrator-mqtt", "commit": commit.stdout.strip(), "fisiere": FISIERE, "sha256": hashuri},
        indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"copiat {list(hashuri)} din {commit.stdout.strip()[:7]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
