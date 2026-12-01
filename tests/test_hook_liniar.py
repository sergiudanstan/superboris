"""Teste de acceptare pentru R6 (ANALIZA.md): filtrarea blocurilor de sistem parcurge textul în timp liniar.

CONTRACT (R6 + brieful `teste_hook`), cu fiecare prag pe care testul îl recunoaște:
- Un test parametrizat, un caz pe tag: tagul deschis și neînchis, repetat de 5.000 de ori, urmat de
  „superboris test”. `citeste()` trebuie să dureze sub 0,1 s — `time.perf_counter()`, cea mai bună din
  3 măsurători, după un apel de încălzire; dacă încălzirea trece deja de 1 s, testul pică direct cu
  assert (nu mai așteaptă cele 3 măsurători). Rezultatul trebuie să fie exact cel de la b16fca6:
  None pentru `<task-notification> `, `<agent-message> `, `<cross-session-message from="x"> `
  (tagul neînchis cu aceste nume taie tot ce urmează), iar dictul de activare
  {aprobare: True, din_aprobare: None, analiza: "auto", din_analiza: None} pentru `<system-reminder> `,
  `<pasted_content> `, `<local-command-stdout> `, `<command-name> `, `<cross-session-message> `
  fără from= (un tag neînchis cu aceste nume nu taie nimic azi).
- Creștere aproape liniară: timpul la 10.000 de repetări de `<task-notification> ` e sub
  3 × timpul la 5.000 + 0,02 s (algoritmul pătratic de azi dă raportul ~4, pe care pragul îl prinde;
  4× nu l-ar prinde).
- Procesul hook-ului pornit cu `subprocess` (`sys.executable`, JSON UTF-8 pe stdin, forma din
  tests/test_hook.py) pe un prompt cu 20.000 de `<task-notification> ` neînchise urmate de
  „superboris test” se încheie sub 10 s, cu exit 0 și stdout gol; `timeout=30` la subprocess, iar la
  TimeoutExpired testul pică cu assert, nu cu excepție.
- Controale (trec și pe codul de bază): „superboris fă un dashboard” activează (stdout JSON cu
  hookSpecificOutput); un bloc închis `<task-notification>…superboris…</task-notification>` urmat de
  text fără cuvânt tace; un bloc închis urmat de „superboris fă X” activează.
- Diferențial (control, trece pe bază): `curata()` nouă == copia literală de la b16fca6 (funcția, cu
  BLOCURI și COD de atunci) pe un corpus determinist: `random.Random(0)`, 2.000 de șiruri de până la
  ~40 de jetoane. Jetoane: deschideri și închideri pentru fiecare nume din BLOCURI (plus
  command-a/command-b nepereche, pentru backreferința \\1, și numele lungi command-a-x și
  local-command-stdout-x, al căror \\1 revine la numele mai scurt tăiat la cratimă când închiderea
  lungă lipsește), variante cu majuscule, cu atribute (și pe eticheta de închidere) și fără `>`,
  forme cu from="x", nume cu sufix (`<task-notification-x>`), backtick simplu și triplu, linii noi,
  text cu și fără „superboris” și textele „İstanbul”/„Straße”, a căror lower()/casefold() schimbă
  lungimea textului. La prima diferență, mesajul de assert arată șirul.
- Poarta: cel puțin 9 teste (fiecare caz parametrizat contează), cel puțin 3 pică pe bază, toate
  prin aserțiune.

Peste contract (alegeri fixate aici, pentru că brieful lasă textele concrete deschise):
- mesajele de control sunt „superboris fă un dashboard”, blocul închis
  `<task-notification>\\n<result>superboris în bloc\\n</task-notification>\\ncontinuă cu rezumatul`
  și `<task-notification>\\n<result>gata\\n</task-notification>\\nsuperboris fă X`;
- corpusul diferențial folosește ca instanțe ale familiei `local-command-[a-z-]+`/`command-[a-z-]+`:
  local-command-stdout, command-name, command-a, command-b (alegere fixată aici), plus numele lungi
  command-a-x și local-command-stdout-x și, la jetoanele text, „İstanbul” și „Straße”: împreună prind
  implementările liniare greșite plauzibile — numele luat o singură dată, cel mai lung, fără
  revenirea \\1 la numele tăiat la cratimă, și căutarea pe textul pliat cu lower()/casefold() cu
  tăierea originalului la indicii pliați;
- în testul de liniaritate fiecare mărime se cronometrează o dată, după o încălzire la 2.000 de
  repetări (semnalul e de ~1–5 s pe bază, mult peste zgomot).
"""
import importlib.util
import json
import random
import re
import subprocess
import sys
import time
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parent.parent / "superboris" / "superboris_hook.py"
spec = importlib.util.spec_from_file_location("superboris_hook_liniar", HOOK)
hook = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hook)

ACTIV = {"aprobare": True, "din_aprobare": None, "analiza": "auto", "din_analiza": None}
REPETARI = 5000
PRAG_MS = 0.1
PRAG_INCALZIRE = 1.0

# tagul deschis și neînchis; None = citeste() tace, dict = activează (comportamentul de la b16fca6)
TAGURI = [
    pytest.param("<task-notification> ", None, id="task-notification"),
    pytest.param("<agent-message> ", None, id="agent-message"),
    pytest.param('<cross-session-message from="x"> ', None, id="cross-session-message-from"),
    pytest.param("<system-reminder> ", ACTIV, id="system-reminder"),
    pytest.param("<pasted_content> ", ACTIV, id="pasted_content"),
    pytest.param("<local-command-stdout> ", ACTIV, id="local-command-stdout"),
    pytest.param("<command-name> ", ACTIV, id="command-name"),
    pytest.param("<cross-session-message> ", ACTIV, id="cross-session-message-fara-from"),
]


# cazurile adverse găsite la revizia independentă (27.11.2026): o închidere străină la final face și varianta „regex doar
# până la ultima închidere” pătratică (1,4 s), iar familia command-… cu multe cratime e cea mai scumpă formă găsită
ADVERSE = [
    pytest.param("<task-notification> ", "</system-reminder> superboris test", id="neinchise-plus-inchidere-straina"),
    pytest.param("<command-a-b-c-d-e-f> ", "superboris test", id="familia-command-cu-cratime"),
]


@pytest.mark.parametrize("tag, coada", ADVERSE)
def test_cazuri_adverse_sub_100ms_si_ca_la_b16fca6(tag, coada):
    """Același prag de 0,1 s pe intrările cele mai scumpe găsite; rezultatul e cel al lui curata() de la b16fca6
    (comparat pe 300 de repetări: copia veche e pătratică și ar ține suita zeci de secunde la 5.000)."""
    p = tag * REPETARI + coada
    hook.citeste(p)  # încălzirea
    timpi = []
    for _ in range(3):
        t0 = time.perf_counter()
        hook.citeste(p)
        timpi.append(time.perf_counter() - t0)
    assert min(timpi) < PRAG_MS, f"cea mai bună din 3 măsurători e {min(timpi):.3f} s, peste pragul de {PRAG_MS} s"
    mic = tag * 300 + coada
    assert hook.curata(mic) == curata_veche(mic)

@pytest.mark.parametrize("tag, asteptat", TAGURI)
def test_tag_neinchis_5000_sub_100ms(tag, asteptat):
    """5.000 de taguri neînchise + „superboris test”: sub 0,1 s și exact răspunsul de la b16fca6."""
    p = tag * REPETARI + "superboris test"
    t0 = time.perf_counter()
    hook.citeste(p)  # încălzirea
    incalzire = time.perf_counter() - t0
    assert incalzire < PRAG_INCALZIRE, (
        f"încălzirea pe {tag!r} × {REPETARI} a durat deja {incalzire:.2f} s "
        f"(> {PRAG_INCALZIRE} s): filtrarea blocurilor e pătratică, nu liniară")
    timpi, rezultat = [], None
    for _ in range(3):
        t0 = time.perf_counter()
        rezultat = hook.citeste(p)
        timpi.append(time.perf_counter() - t0)
    assert min(timpi) < PRAG_MS, (
        f"cea mai bună din 3 măsurători pe {tag!r} × {REPETARI} e {min(timpi):.3f} s, "
        f"peste pragul de {PRAG_MS} s (R6: sub 100 ms la 5.000 de taguri neînchise)")
    # cheile adăugate după b16fca6 (`mod`, 0.6.4) nu țin de filtrarea blocurilor: se compară doar cele vechi
    assert (rezultat is None if asteptat is None else
            {k: rezultat[k] for k in asteptat} == asteptat and rezultat.get("mod") == "complet"), (
        f"citeste() pe {tag!r} × {REPETARI} + „superboris test” întoarce {rezultat!r}, "
        f"dar la b16fca6 întorcea {asteptat!r}")


def test_crestere_aproape_liniara():
    """La dublarea intrării (5.000 → 10.000) timpul crește sub 3× + 0,02 s, nu ~4× cum face azi."""
    def cronometreaza(n):
        p = "<task-notification> " * n + "superboris test"
        t0 = time.perf_counter()
        hook.citeste(p)
        return time.perf_counter() - t0
    cronometreaza(2000)  # încălzire
    t_5000, t_10000 = cronometreaza(REPETARI), cronometreaza(2 * REPETARI)
    assert t_10000 < 3 * t_5000 + 0.02, (
        f"timpul la 10.000 de repetări ({t_10000:.3f} s) nu e sub 3 × timpul la 5.000 "
        f"({t_5000:.3f} s) + 0,02 s: creșterea e pătratică (raport {(t_10000 / t_5000):.2f}), nu liniară")


def _hook(stdin):
    """Procesul hook-ului, ca în tests/test_hook.py, dar cu timeout de siguranță."""
    return subprocess.run([sys.executable, "-B", str(HOOK)], input=stdin, capture_output=True,
                          text=True, encoding="utf-8", timeout=30)


def test_proces_la_20000_de_taguri_sub_10s():
    """Invocarea UserPromptSubmit pe 20.000 de taguri neînchise: sub 10 s, exit 0, stdout gol."""
    p = "<task-notification> " * 20000 + "superboris test"
    t0 = time.perf_counter()
    try:
        r = _hook(json.dumps({"prompt": p}))
    except subprocess.TimeoutExpired:
        assert False, "procesul hook-ului n-a murit în 30 s la 20.000 de taguri neînchise"
    durata = time.perf_counter() - t0
    assert durata < 10, (
        f"invocarea hook-ului pe 20.000 de taguri neînchise a durat {durata:.1f} s, peste "
        f"pragul de 10 s din R6")
    assert r.returncode == 0, f"hook-ul a ieșit cu {r.returncode}, nu 0: {r.stderr[-300:]!r}"
    assert r.stdout == "", f"hook-ul trebuia să tacă (mesaj de sistem), a scris: {r.stdout[:300]!r}"


def test_control_prompt_uman_activeaza():
    """Control: promptul uman „superboris fă un dashboard” activează metoda."""
    r = _hook(json.dumps({"prompt": "superboris fă un dashboard"}))
    assert r.returncode == 0, r.stderr[-300:]
    d = json.loads(r.stdout)["hookSpecificOutput"]
    assert d["hookEventName"] == "UserPromptSubmit" and "SUPERBORIS ACTIVAT" in d["additionalContext"], r.stdout


def test_control_bloc_inchis_cu_cuvant_tace():
    """Control: bloc închis care conține „superboris”, urmat de text fără cuvânt — hook-ul tace."""
    p = "<task-notification>\n<result>raport despre superboris, bloc închis</result>\n" \
        "</task-notification>\ncontinuă cu rezumatul"
    r = _hook(json.dumps({"prompt": p}))
    assert (r.returncode, r.stdout) == (0, ""), (r.returncode, r.stdout[:300], r.stderr[-300:])


def test_control_bloc_inchis_apoi_text_uman_activeaza():
    """Control: bloc închis (fără cuvânt) urmat de „superboris fă X” — hook-ul activează."""
    p = "<task-notification>\n<result>gata</result>\n</task-notification>\nsuperboris fă X"
    r = _hook(json.dumps({"prompt": p}))
    assert r.returncode == 0, r.stderr[-300:]
    assert "hookSpecificOutput" in r.stdout and "SUPERBORIS ACTIVAT" in r.stdout, r.stdout


# ——— copie literală din `git show b16fca6:superboris/superboris_hook.py` (referința diferențialului) ———
COD = r"```[\s\S]*?```|`[^`\n]*`"
BLOCURI = r"task-notification|agent-message|cross-session-message|system-reminder|pasted_content|local-command-[a-z-]+|command-[a-z-]+"


def curata_veche(p):
    """Textul scris de utilizator: fără blocurile generate de sistem; codul e înlocuit cu spații."""
    # eticheta de închidere poate purta și ea atribute: textul lipit vine ca <pasted_content id="x">…</pasted_content id="x">
    p = re.sub(rf"<({BLOCURI})\b[^>]*>.*?</\1\b[^>]*>", " ", p, flags=re.S | re.I)
    # bloc rămas neînchis: tot ce urmează
    p = re.sub(r"<(task-notification|agent-message)\b.*", " ", p, flags=re.S | re.I)
    p = re.sub(COD, lambda m: " " * len(m[0]), p)
    # cross-session-message neînchis, doar cu from= și doar în afara codului (eticheta goală sau citată între backtick-uri,
    # pomenită de un om, nu taie nimic; proza fără backtick-uri cu forma completă rămâne tratată ca mesaj între sesiuni)
    return re.sub(r"<cross-session-message\s[^>]*\bfrom=.*", " ", p, flags=re.S | re.I)


# instanțe ale numelor din BLOCURI (familiile local-command-[a-z-]+ și command-[a-z-]+); command-a/command-b
# rămân nepereche între ele, iar numele lungi command-a-x/local-command-stdout-x revin prin \1 la numele
# mai scurt tăiat la cratimă când închiderea lungă lipsește
NUME_BLOCURI = ["task-notification", "agent-message", "cross-session-message", "system-reminder",
                "pasted_content", "local-command-stdout", "command-name", "command-a", "command-b",
                "command-a-x", "local-command-stdout-x"]


def _jetoane():
    jet = []
    for n in NUME_BLOCURI:
        jet += [f"<{n}>", f"</{n}>"]                      # deschidere și închidere (command-a/command-b rămân nepereche)
        jet += [f"<{n.upper()}>", f"</{n.capitalize()}>"]  # variante cu majuscule
        jet += [f'<{n} id="x">', f'</{n} id="x">']        # atribute, și pe eticheta de închidere
        jet += [f"<{n}", f"</{n}"]                        # fără >
    jet += ['<cross-session-message from="x">', '</cross-session-message from="x">',
            '<agent-message from="y">', "<task-notification-x>", "</task-notification-x>",
            "<Task-Notification-X>"]
    jet += ["`text`", "`superboris`", "```\nsuperboris în cod\n```", "```\ncod obișnuit\n```",
            "`<task-notification>`"]
    jet += ["\n", "\n\n"]
    jet += ["superboris", "superboris fă un dashboard", "  superboris  ", "raport despre superboris",
            "text obișnuit", "İstanbul", "Straße", "ce oră e?", "rezumă te rog", " "]
    return jet


def _corpus():
    """2.000 de șiruri deterministe (random.Random(0)), de până la ~40 de jetoane."""
    rng = random.Random(0)
    jet, legaturi = _jetoane(), ["", " ", "\n", "\n\n"]
    siruri = []
    for _ in range(2000):
        piese = [rng.choice(jet) for _ in range(rng.randint(1, 40))]
        siruri.append("".join(piesa + (rng.choice(legaturi) if i < len(piese) - 1 else "")
                               for i, piesa in enumerate(piese)))
    return siruri


def test_curata_la_fel_cu_b16fca6():
    """Control diferențial: curata() nouă taie exact ca la b16fca6, pe corpusul determinist."""
    for s in _corpus():
        nou, vechi = hook.curata(s), curata_veche(s)
        assert nou == vechi, f"curata() diferă față de b16fca6 pe {s!r}: nou={nou!r}, vechi={vechi!r}"
