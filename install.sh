#!/usr/bin/env bash
# Instalează skill-urile `graf` și `superboris` din acest repo pentru Claude Code:
#   1. leagă cele două foldere în ~/.claude/skills (legături simbolice spre repo; pe Windows, joncțiuni
#      când Windows nu permite legături simbolice);
#   2. înregistrează hook-ul cuvântului magic în ~/.claude/settings.json (cu o copie de siguranță);
#   3. dacă herdr e instalat și skill-ul lui oficial lipsește, îl scrie cu `herdr --skill` și îl leagă.
# Se poate rula de oricâte ori: a doua oară nu mai schimbă nimic. Nu șterge și nu suprascrie nimic.
set -euo pipefail
# fișierele și mesajele sunt UTF-8; pe Windows Python ar folosi altfel cp1252 (diacriticele din settings.json, „adăugat”)
export PYTHONUTF8=1

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Pe Windows (Git Bash), `ln -s` fără Developer Mode copiază folderul în loc să-l lege: copia n-ar mai primi
# schimbările din repo. Se încearcă o legătură simbolică adevărată, apoi o joncțiune (nu cere drepturi de admin).
leaga() {
        case "$(uname -s)" in
        MINGW* | MSYS* | CYGWIN*)
                MSYS=winsymlinks:nativestrict ln -s "$1" "$2" 2>/dev/null ||
                        T="$(cygpath -w "$2")" R="$(cygpath -w "$1")" powershell.exe -NoProfile -NonInteractive \
                                -Command 'New-Item -ItemType Junction -Path $env:T -Target $env:R | Out-Null'
                [ -L "$2" ] || { echo "refuz:  nu am putut lega $2 (nici legătură simbolică, nici joncțiune)." >&2; exit 1; }
                ;;
        *) ln -s "$1" "$2" ;;
        esac
}
CLAUDE="$HOME/.claude"
SETTINGS="$CLAUDE/settings.json"
mkdir -p "$CLAUDE/skills"

# settings.json se citește înainte de orice schimbare: dacă nu poate fi citit, nu se leagă nimic
python3 - "$SETTINGS" <<'PY' || exit 1
import json, os, sys
f = sys.argv[1]
if os.path.exists(f):
    try:
        d = json.load(open(f))
        assert isinstance(d, dict) and isinstance(d.get("hooks") or {}, dict)
        assert isinstance((d.get("hooks") or {}).get("UserPromptSubmit") or [], list)
    except (ValueError, AssertionError):
        sys.exit(f"refuz:  {f} nu e JSON simplu sau are altă formă decât cea așteptată (comentarii?). "
                 "Nu am schimbat nimic. Repară fișierul sau adaugă hook-ul de mână, apoi rulează din nou.")
PY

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
        leaga "$REPO/$s" "$tinta"
        echo "legat:  $tinta -> $REPO/$s"
done

# Cu uv, scripturile pornesc prin `uv run --script`: Python-ul și dependențele vin din antetul PEP 723, nu din
# `python3` din PATH (o versiune nouă din brew vine fără PyYAML). Fără uv rămâne `python3`.
# uv trebuie și să pornească hook-ul (Python 3.10+ găsit sau descărcat), altfel hook-ul ar tăcea la fiecare prompt.
PORNESTE="python3"
if command -v uv >/dev/null 2>&1 && echo '{"prompt": ""}' | uv run --quiet --script "$REPO/superboris/superboris_hook.py" >/dev/null 2>&1; then
        PORNESTE="uv run --script"
fi

python3 - "$SETTINGS" "$PORNESTE" <<'PY'
import json, os, shutil, sys, time
f = os.path.realpath(sys.argv[1])  # dacă settings.json e o legătură (dotfiles), se scrie în fișierul adevărat
hook = "~/.claude/skills/superboris/superboris_hook.py"
comanda, cunoscute = f"{sys.argv[2]} {hook}", {f"python3 {hook}", f"uv run --script {hook}"}
exista = os.path.exists(f)
d = json.load(open(f)) if exista else {}
if not isinstance(d.get("hooks"), dict):
    d["hooks"] = {}
if not isinstance(d["hooks"].get("UserPromptSubmit"), list):
    d["hooks"]["UserPromptSubmit"] = []
intrari = d["hooks"]["UserPromptSubmit"]
ale_noastre = [h for g in intrari for h in g.get("hooks", []) if "superboris_hook.py" in h.get("command", "")]
# o comandă scrisă de mână (alt Python, altă cale) rămâne cum e; doar formele scrise de install.sh trec pe `comanda`
de_schimbat = [h for h in ale_noastre if h.get("command") in cunoscute - {comanda}]
if ale_noastre and not de_schimbat:
    print("ok:     hook-ul superboris e deja în", f)
else:
    if exista:
        copie = f"{f}.bak-superboris-{time.strftime('%Y%m%d-%H%M%S')}"
        shutil.copy2(f, copie)
        print("copie: ", copie)
    for h in de_schimbat:
        h["command"] = comanda
    if not ale_noastre:
        intrari.append({"hooks": [{"type": "command", "command": comanda, "timeout": 10}]})
    tmp = f + ".tmp"
    with open(tmp, "w") as g:
        json.dump(d, g, indent=2, ensure_ascii=False)
        g.write("\n")
    if exista:
        shutil.copymode(f, tmp)  # aceleași drepturi ca fișierul de dinainte
    os.replace(tmp, f)
    print("schimbat: hook-ul UserPromptSubmit pornește cu", comanda, "în", f) if de_schimbat else \
        print("adăugat: hook-ul UserPromptSubmit în", f)
PY

# skill-ul oficial herdr, etalonul runner-ului: scris de `herdr --skill` în ~/.agents/skills/herdr și legat în
# ~/.claude/skills, ca Claude să-l încarce înainte de rulare. Un skill herdr deja instalat nu e atins.
if command -v herdr >/dev/null 2>&1; then
        H="$CLAUDE/skills/herdr"
        if [ -e "$H" ] || [ -L "$H" ]; then
                echo "ok:     $H"
        else
                S="$HOME/.agents/skills/herdr"
                if [ ! -f "$S/SKILL.md" ]; then
                        mkdir -p "$S"
                        if herdr --skill >"$S/SKILL.md.tmp" 2>/dev/null && [ -s "$S/SKILL.md.tmp" ]; then
                                mv "$S/SKILL.md.tmp" "$S/SKILL.md"
                                echo "scris:  $S/SKILL.md (herdr --skill)"
                        else
                                rm -f "$S/SKILL.md.tmp"
                                rmdir "$S" 2>/dev/null || true
                                echo "atenție: herdr --skill nu merge cu acest herdr (actualizează-l); skill-ul herdr nu e instalat"
                        fi
                fi
                if [ -f "$S/SKILL.md" ]; then
                        leaga "$S" "$H"
                        echo "legat:  $H -> $S"
                fi
        fi
fi

lipsa=""
command -v herdr >/dev/null 2>&1 || lipsa="$lipsa herdr"
if [ "$PORNESTE" = python3 ]; then
        python3 -c "import yaml" 2>/dev/null || lipsa="$lipsa PyYAML(pip install pyyaml; sau instalează uv)"
fi
[ -z "$lipsa" ] || echo "atenție: lipsesc:$lipsa"

# fără uv, SKILL-urile pornesc runner-ul cu `python3 -u`, care cere regula lui
[ "$PORNESTE" = python3 ] && PERMISIUNE_U=$',\n  "Bash(python3 -u ~/.claude/skills/graf/scripts/graf.py *)"' || PERMISIUNE_U=""

cat <<TXT

Gata. Deschide o sesiune nouă de Claude Code într-un workspace herdr și scrie: superboris <sarcina>

Opțional, ca runner-ul să nu ceară permisiuni la fiecare pas, adaugă în ~/.claude/settings.json, la
permissions.allow:
  "Bash(herdr *)",
  "Bash($PORNESTE ~/.claude/skills/graf/scripts/graf.py *)"$PERMISIUNE_U
Agenții folosiți (codex, grok, agy, opencode, qwen, vibe) trebuie instalați și autentificați pe abonamentele
tale; cei care lipsesc sunt săriți. Lista și lanțurile sunt în graf/agenti.yaml.
TXT
