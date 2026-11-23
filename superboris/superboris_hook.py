#!/usr/bin/env python3
"""Hook UserPromptSubmit: „superboris” oriunde în mesaj activează metodologia /graf."""
import json
import re
import sys

try:
    p = json.load(sys.stdin).get("prompt", "")
except Exception:
    sys.exit(0)
if not re.search(r"superboris", p, re.I):
    sys.exit(0)
fara_aprobare = bool(re.search(r"\b(auto|fără aprobare|fara aprobare|direct)\b", p, re.I))
ctx = (
    "SUPERBORIS ACTIVAT. Utilizatorul a scris cuvântul magic „superboris”. Excepție: dacă mesajul nu cere o sarcină de "
    "executat, ci doar discută sau configurează metoda/superboris însuși, nu porni graful și răspunde normal. Altfel: "
    "invocă skill-ul `graf` (Skill tool) și urmează-l. TU (Claude) scrii planul inițial: `~/Downloads/<nume_scurt>/_graf/graf.yaml` "
    "cu `rulare: {sarcina: <sarcina completă>, revizie_plan: true, aprobare: " + ("false" if fara_aprobare else "true") +
    ", meta: mereu, critic_final: true}` și nodurile (fiecare cu verificare deterministă, teste de acceptare protejate, tipuri potrivite), "
    "folosind tot contextul și regulile din memorie. Apoi rulează în fundal `python3 -u ~/.claude/skills/graf/scripts/graf.py run <graf.yaml>`. "
    "Runner-ul deschide singur echipa de taburi (codex, grok, agy, opencode, qwen) în workspace-ul herdr al utilizatorului; doi critici "
    "din alte familii și Meta-Agentul (Opus 5.5 high) revizuiesc planul tău, apoi execuția are bucle builder → verificare → critici "
    "încrucișați, escaladare, predare la tokeni epuizați și critic de sistem. Politică obligatorie: doar abonamente, fără credite API, "
    "fără plăți, reguli de securitate NIS2. "
    + ("Rulează fără oprire pentru aprobare." if fara_aprobare else
       "La exit 3 arată graful revizuit utilizatorului și continuă cu `resume` după „da”.")
)
print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": ctx}}, ensure_ascii=False))
