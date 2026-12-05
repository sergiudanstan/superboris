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

# settings.json se citește înainte de orice schimbare: dacă nu poate fi citit, nu se leagă nimic
python3 - "$SETTINGS" <<'PY' || exit 1
import json, os, sys
f = sys.argv[1]
if os.path.exists(f):
    try:
        with open(f, encoding="utf-8") as fisier:
            d = json.load(fisier)
        if not isinstance(d, dict) or not isinstance(d.get("hooks", {}), dict):
            raise ValueError("hooks")
        for ev in ("UserPromptSubmit", "Stop", "SessionStart", "PreToolUse"):
            lst = d.get("hooks", {}).get(ev, [])
            if not isinstance(lst, list):
                raise ValueError(ev)
            for g in lst:
                if not isinstance(g, dict):
                    raise ValueError(ev)
                hooks = g.get("hooks", [])
                if not isinstance(hooks, list) or any(
                    not isinstance(h, dict) or not isinstance(h.get("command", ""), str) for h in hooks
                ):
                    raise ValueError(ev)
    except (OSError, ValueError):
        sys.exit(f"refuz:  {f} nu e JSON simplu sau are altă formă decât cea așteptată "
                 "(un element de hook care nu e obiect, sau comentarii?). "
                 "Nu am schimbat nimic. Repară fișierul sau adaugă hook-ul de mână, apoi rulează din nou.")
PY

verifica_tinta() {
        local s="$1" tinta="$2/$1"
        if [ -L "$tinta" ]; then
                if [ "$(readlink "$tinta")" != "$REPO/$s" ]; then
                        echo "refuz:  $tinta e o legătură spre altceva ($(readlink "$tinta")). Mut-o și rulează din nou." >&2
                        exit 1
                fi
        elif [ -e "$tinta" ]; then
                echo "refuz:  $tinta există și nu e o legătură. Mută-l (de exemplu în $tinta.vechi) și rulează din nou." >&2
                exit 1
        fi
}
instaleaza_skill() {
        local s="$1" tinta="$2/$1"
        verifica_tinta "$s" "$2"
        if [ -L "$tinta" ]; then
                echo "ok:     $tinta"
        else
                leaga "$REPO/$s" "$tinta"
                echo "legat:  $tinta -> $REPO/$s"
        fi
}

aliasuri=(superboris-{claude,codex,agy}{,-rex})
locatii=("$CLAUDE/skills")
H="$CLAUDE/skills/herdr"
# Dacă herdr are nevoie de ~/.agents/skills, instalează aliasurile acolo de la prima rulare.
if [ -d "$HOME/.agents" ] || [ "${SUPERBORIS_INSTALL_EXTRA_SKILLS:-0}" = 1 ] ||
        { command -v herdr >/dev/null 2>&1 && [ ! -e "$H" ] && [ ! -L "$H" ]; }; then
        locatii+=("$HOME/.agents/skills")
fi
[ ! -d "$HOME/.gemini" ] && [ "${SUPERBORIS_INSTALL_EXTRA_SKILLS:-0}" != 1 ] || locatii+=("$HOME/.gemini/config/skills")

# Verifică toate destinațiile înainte să creeze vreo legătură.
for s in graf superboris invatare; do verifica_tinta "$s" "$CLAUDE/skills"; done
for loc in "${locatii[@]}"; do
        for s in "${aliasuri[@]}"; do verifica_tinta "$s" "$loc"; done
done
mkdir -p "$CLAUDE/skills"
for s in graf superboris invatare; do instaleaza_skill "$s" "$CLAUDE/skills"; done
for loc in "${locatii[@]}"; do
        mkdir -p "$loc"
        for s in "${aliasuri[@]}"; do instaleaza_skill "$s" "$loc"; done
done

# Cu uv, hook-ul superboris pornește prin `uv run --script`: Python-ul și dependențele vin din antetul PEP 723, nu din
# `python3` din PATH (o versiune nouă din brew vine fără PyYAML). Fără uv rămâne `python3`.
# uv trebuie și să pornească hook-ul (Python 3.10+ găsit sau descărcat), altfel hook-ul ar tăcea la fiecare prompt.
PORNESTE="python3"
# Fără pipe: o probă uv care se termină înainte de citire nu trebuie să facă fallback din cauza SIGPIPE.
if command -v uv >/dev/null 2>&1 && uv run --quiet --script "$REPO/superboris/superboris_hook.py" >/dev/null 2>&1 <<< '{"prompt": ""}'; then
        PORNESTE="uv run --script"
fi
# Hook-urile învățării folosesc doar biblioteca standard: pornesc cu `python3` (~20 ms, fără uv); pe Windows, unde
# python3 poate lipsi sau poate fi doar stub-ul din Microsoft Store, cu primul care chiar rulează (python, apoi py).
PY=python3
case "$(uname -s)" in
MINGW* | MSYS* | CYGWIN*)
        for c in python3 python py; do
                if command -v "$c" >/dev/null 2>&1 && "$c" -c "import sys" >/dev/null 2>&1; then PY="$c"; break; fi
        done
        ;;
esac

python3 - "$SETTINGS" "$PORNESTE" "$PY" <<'PYS'
import json, os, shutil, sys, time
f = os.path.realpath(sys.argv[1])  # dacă settings.json e o legătură (dotfiles), se scrie în fișierul adevărat
hook = "~/.claude/skills/superboris/superboris_hook.py"
comanda, cunoscute = f"{sys.argv[2]} {hook}", {f"python3 {hook}", f"uv run --script {hook}"}
py = sys.argv[3]
exista = os.path.exists(f)
mtime = os.stat(f).st_mtime_ns if exista else None
d = json.load(open(f, encoding="utf-8")) if exista else {}
if not isinstance(d.get("hooks"), dict):
    d["hooks"] = {}
schimbat = False
# 1. hook-ul cuvântului magic: o comandă scrisă de mână (alt Python, altă cale) rămâne cum e; doar formele scrise de
#    install.sh trec pe `comanda`
if not isinstance(d["hooks"].get("UserPromptSubmit"), list):
    d["hooks"]["UserPromptSubmit"] = []
intrari = d["hooks"]["UserPromptSubmit"]
ale_noastre = [h for g in intrari for h in g.get("hooks", []) if "superboris_hook.py" in h.get("command", "")]
de_schimbat = [h for h in ale_noastre if h.get("command") in cunoscute - {comanda}]
if ale_noastre and not de_schimbat:
    print("ok:     hook-ul superboris e deja în", f)
else:
    for h in de_schimbat:
        h["command"] = comanda
    if not ale_noastre:
        intrari.append({"hooks": [{"type": "command", "command": comanda, "timeout": 10}]})
    schimbat = True
    print("schimbat: hook-ul superboris pornește cu", comanda) if de_schimbat else \
        print("adăugat: hook-ul superboris în UserPromptSubmit")
# 2. hook-urile învățării (eveniment, matcher, comanda, script după care se recunoaște hook-ul), cu gardă: dacă ținta
#    legăturii lipsește (copie fără invatare/), ies 0 — exit 2 al lui python ar bloca Stop și ar bloca promptul
dorite = [
    ("Stop", None, f'[ -f "$HOME/.claude/skills/invatare/hook_stop.py" ] && {py} "$HOME/.claude/skills/invatare/hook_stop.py" || exit 0', "invatare/hook_stop.py"),
    ("SessionStart", "startup", f'[ -f "$HOME/.claude/skills/invatare/hook_start.py" ] && {py} "$HOME/.claude/skills/invatare/hook_start.py" || exit 0', "invatare/hook_start.py"),
    ("UserPromptSubmit", None, f'[ -f "$HOME/.claude/skills/invatare/hook_prompt.py" ] && {py} "$HOME/.claude/skills/invatare/hook_prompt.py" || exit 0', "invatare/hook_prompt.py"),
    ("PreToolUse", "Bash|Agent|Task", f'[ -f "$HOME/.claude/skills/invatare/hook_repetare.py" ] && {py} "$HOME/.claude/skills/invatare/hook_repetare.py" || exit 0', "invatare/hook_repetare.py"),
    # garda dispecerului (0.6.7): cât lucrează un agent al grafului, dispecerul nu scrie în folderul rulării
    ("PreToolUse", "Write|Edit|NotebookEdit|Bash", f'[ -f "$HOME/.claude/skills/superboris/garda_dispecer.py" ] && {py} "$HOME/.claude/skills/superboris/garda_dispecer.py" || exit 0', "superboris/garda_dispecer.py"),
]
for ev, matcher, cmd, cheie in dorite:
    if not isinstance(d["hooks"].get(ev), list):
        d["hooks"][ev] = []
    lst = d["hooks"][ev]
    if any(cheie in h.get("command", "") for g in lst for h in g.get("hooks", [])):
        print(f"ok:     hook-ul {cheie} e deja în {ev}")
        continue
    grup = {"hooks": [{"type": "command", "command": cmd, "timeout": 10}]}
    if matcher:
        grup = {"matcher": matcher, **grup}
    lst.append(grup)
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
