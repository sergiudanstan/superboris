#!/usr/bin/env bash
# Instalează skill-urile `graf`, `superboris` și `invatare` din acest repo pentru Claude Code:
#   1. leagă cele trei foldere în ~/.claude/skills (legături simbolice spre repo; pe Windows, joncțiuni
#      când Windows nu permite legături simbolice);
#   2. înregistrează în ~/.claude/settings.json hook-ul cuvântului magic și hook-urile învățării (Stop,
#      SessionStart cu matcher `startup`, UserPromptSubmit), cu timeout 10 și o copie de siguranță;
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
# fără invatare/ în repo (o copie veche sau parțială) nu se leagă nimic: hook-urile ar arăta spre un fișier lipsă
if [ ! -f "$REPO/invatare/hook_stop.py" ]; then
        echo "refuz:  $REPO/invatare/hook_stop.py lipsește (repo fără folderul invatare/). Nu am schimbat nimic." >&2
        exit 1
fi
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
        for ev in ("UserPromptSubmit", "Stop", "SessionStart"):
            assert isinstance((d.get("hooks") or {}).get(ev) or [], list)
    except (ValueError, AssertionError):
        sys.exit(f"refuz:  {f} nu e JSON simplu sau are altă formă decât cea așteptată (comentarii?). "
                 "Nu am schimbat nimic. Repară fișierul sau adaugă hook-ul de mână, apoi rulează din nou.")
PY

for s in graf superboris invatare; do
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

# interpretorul din comenzile hook-urilor: `python3`; pe Windows, unde python3 poate lipsi sau poate fi doar
# stub-ul din Microsoft Store, primul care chiar rulează (python, apoi py)
PY=python3
case "$(uname -s)" in
MINGW* | MSYS* | CYGWIN*)
        for c in python3 python py; do
                if command -v "$c" >/dev/null 2>&1 && "$c" -c "import sys" >/dev/null 2>&1; then PY="$c"; break; fi
        done
        ;;
esac

python3 - "$SETTINGS" "$PY" <<'PYS'
import json, os, shutil, sys, time
f = os.path.realpath(sys.argv[1])  # dacă settings.json e o legătură (dotfiles), se scrie în fișierul adevărat
py = sys.argv[2]
exista = os.path.exists(f)
mtime = os.stat(f).st_mtime_ns if exista else None
d = json.load(open(f, encoding="utf-8")) if exista else {}
if not isinstance(d.get("hooks"), dict):
    d["hooks"] = {}
# (eveniment, matcher, comanda, script după care se recunoaște hook-ul); hook-urile învățării au gardă: dacă ținta
# legăturii lipsește (copie fără invatare/), ies 0 — exit 2 al lui python ar bloca Stop și ar bloca promptul
dorite = [
    ("UserPromptSubmit", None, "python3 ~/.claude/skills/superboris/superboris_hook.py", "superboris_hook.py"),
    ("Stop", None, f'[ -f "$HOME/.claude/skills/invatare/hook_stop.py" ] && {py} "$HOME/.claude/skills/invatare/hook_stop.py" || exit 0', "invatare/hook_stop.py"),
    ("SessionStart", "startup", f'[ -f "$HOME/.claude/skills/invatare/hook_start.py" ] && {py} "$HOME/.claude/skills/invatare/hook_start.py" || exit 0', "invatare/hook_start.py"),
    ("UserPromptSubmit", None, f'[ -f "$HOME/.claude/skills/invatare/hook_prompt.py" ] && {py} "$HOME/.claude/skills/invatare/hook_prompt.py" || exit 0', "invatare/hook_prompt.py"),
]
schimbat = False
for ev, matcher, comanda, cheie in dorite:
    if not isinstance(d["hooks"].get(ev), list):
        d["hooks"][ev] = []
    intrari = d["hooks"][ev]
    if any(cheie in h.get("command", "") for g in intrari for h in g.get("hooks", [])):
        print(f"ok:     hook-ul {cheie} e deja în {ev}")
        continue
    grup = {"hooks": [{"type": "command", "command": comanda, "timeout": 10}]}
    if matcher:
        grup = {"matcher": matcher, **grup}
    intrari.append(grup)
    schimbat = True
    print(f"adăugat: hook-ul {cheie} în {ev}")
if schimbat:
    if exista:
        copie = f"{f}.bak-superboris-{time.strftime('%Y%m%d-%H%M%S')}"
        shutil.copy2(f, copie)
        print("copie: ", copie)
    tmp = f + ".tmp"
    with open(tmp, "w", encoding="utf-8") as g:
        json.dump(d, g, indent=2, ensure_ascii=False)
        g.write("\n")
    if exista:
        shutil.copymode(f, tmp)  # aceleași drepturi ca fișierul de dinainte
    if (os.stat(f).st_mtime_ns if exista else None) != mtime:
        os.remove(tmp)
        sys.exit(f"refuz:  {f} s-a schimbat în timpul instalării (alt proces l-a scris). Nu l-am atins; rulează din nou.")
    os.replace(tmp, f)
    print("scris:  ", f)
PYS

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
