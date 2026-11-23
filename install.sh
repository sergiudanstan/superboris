#!/usr/bin/env bash
# Instalează skill-urile `graf` și `superboris` din acest repo pentru Claude Code:
#   1. leagă cele două foldere în ~/.claude/skills (legături simbolice spre repo);
#   2. înregistrează hook-ul cuvântului magic în ~/.claude/settings.json (cu o copie de siguranță).
# Se poate rula de oricâte ori: a doua oară nu mai schimbă nimic. Nu șterge și nu suprascrie nimic.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CLAUDE="$HOME/.claude"
mkdir -p "$CLAUDE/skills"

for s in graf superboris; do
        tinta="$CLAUDE/skills/$s"
        if [ -L "$tinta" ]; then
                if [ "$(readlink "$tinta")" = "$REPO/$s" ]; then
                        echo "ok:     $tinta"
                        continue
                fi
                echo "refuz:  $tinta e o legătură spre altceva ($(readlink "$tinta")). Mut-o și rulează din nou." >&2
                exit 1
        elif [ -e "$tinta" ]; then
                echo "refuz:  $tinta există și nu e o legătură. Mută-l (de exemplu în $tinta.vechi) și rulează din nou." >&2
                exit 1
        fi
        ln -s "$REPO/$s" "$tinta"
        echo "legat:  $tinta -> $REPO/$s"
done

python3 - "$CLAUDE/settings.json" <<'PY'
import json, os, shutil, sys, time
f = sys.argv[1]
comanda = "python3 ~/.claude/skills/superboris/superboris_hook.py"
d = json.load(open(f)) if os.path.exists(f) else {}
intrari = d.setdefault("hooks", {}).setdefault("UserPromptSubmit", [])
if any("superboris_hook.py" in h.get("command", "") for g in intrari for h in g.get("hooks", [])):
    print("ok:     hook-ul superboris e deja în", f)
else:
    if os.path.exists(f):
        copie = f"{f}.bak-superboris-{time.strftime('%Y%m%d-%H%M%S')}"
        shutil.copy2(f, copie)
        print("copie: ", copie)
    intrari.append({"hooks": [{"type": "command", "command": comanda, "timeout": 10}]})
    tmp = f + ".tmp"
    with open(tmp, "w") as g:
        json.dump(d, g, indent=2, ensure_ascii=False)
        g.write("\n")
    os.replace(tmp, f)
    print("adăugat: hook-ul UserPromptSubmit în", f)
PY

lipsa=""
command -v herdr >/dev/null 2>&1 || lipsa="$lipsa herdr"
python3 -c "import yaml" 2>/dev/null || lipsa="$lipsa PyYAML(pip install pyyaml)"
[ -z "$lipsa" ] || echo "atenție: lipsesc:$lipsa"

cat <<'TXT'

Gata. Deschide o sesiune nouă de Claude Code într-un workspace herdr și scrie: superboris <sarcina>

Opțional, ca runner-ul să nu ceară permisiuni la fiecare pas, adaugă în ~/.claude/settings.json, la
permissions.allow:
  "Bash(herdr *)",
  "Bash(python3 ~/.claude/skills/graf/scripts/graf.py *)",
  "Bash(python3 -u ~/.claude/skills/graf/scripts/graf.py *)"
Agenții folosiți (codex, grok, agy, opencode, qwen, vibe) trebuie instalați și autentificați pe abonamentele
tale; cei care lipsesc sunt săriți. Lista și lanțurile sunt în graf/agenti.yaml.
TXT
