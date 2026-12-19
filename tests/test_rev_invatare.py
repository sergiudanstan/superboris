"""Revizia `rev_invatare` (superboris_revizie): defectele găsite în invatare/ și în hook-ul superboris, plus acoperirea
hook-urilor de prompt și de pornire (R6), măsurată pe procesele hook-urilor pornite ca subprocese.

CONTRACT (praguri fixate aici):
- `test_bug_surogat_izolat_opreste_hookul_stop`: un mesaj uman cu un surogat UTF-16 izolat (`\\ud83d`, emoji tăiat la
  jumătate) și cu un marker puternic („nu așa”) dă, prin procesul hook-ului Stop, o blocare JSON pe stdout și starea
  sesiunii scrisă; pe codul vechi starea nu se putea scrie (UnicodeEncodeError), deci nicio blocare și niciun offset.
- `test_bug_cross_session_neinchis_e_patratic`: 5.000 de deschideri `<cross-session-message x ` fără `>` și fără
  `from=`, urmate de „superboris test”: `citeste()` sub 0,5 s (cea mai bună din 3, după încălzire), cu activare.
- `test_bug_deschideri_fara_eticheta_patratice`: `<system-reminder ` repetat, cu o singură `>` la capăt, urmat de
  „superboris test”: activează, iar `_scoate_blocuri()` pe 40.000 de repetări durează sub 20 × timpul pe 5.000
  + 0,01 s (cea mai bună din 3, după încălzire; liniar dă ~8×, codul vechi ~45×).
- `test_bug_cale_windows_si_acolade_nu_activeaza`: `citeste()` dă None pe `C:\\code\\superboris`, `..\\superboris`,
  `{superboris}` și `‹superboris›`; „superboris fă X” și „**superboris** fă X” activează în continuare. Controlul
  (fără prefix, sărit fără node): `potriviri` din superboris/hooks/register.ts dă 0 potriviri pe cele patru forme și
  una pe fiecare formă de control.
- Diferențial (control, trece și pe bază): `curata()` == formele vechi cu re.sub pe un corpus determinist
  (`random.Random(1)`, 1.500 de șiruri).
- Acoperire: procesele `hook_prompt.py` și `hook_start.py` primesc JSON pe stdin și ies cu 0; se verifică stdout-ul și
  fișierele de stare scrise.
"""
import importlib.util
import json
import os
import random
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

RAD = Path(__file__).resolve().parent.parent
DIR = RAD / "invatare"
sys.path.insert(0, str(DIR))
import hook_prompt as HP  # noqa: E402
import hook_stop as H  # noqa: E402
import invatare as I  # noqa: E402

_spec = importlib.util.spec_from_file_location("superboris_hook_rev", RAD / "superboris" / "superboris_hook.py")
S = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(S)

SID = "rev1"
ACTIV = {"aprobare": True, "din_aprobare": None, "analiza": "auto", "din_analiza": None, "mod": "auto", "din_mod": None,
         "aprobator": "claude", "din_aprobator": None}


@pytest.fixture(autouse=True)
def mediu(tmp_path, monkeypatch):
    monkeypatch.setenv("INVATARE_DIR", str(tmp_path / "inv"))
    monkeypatch.delenv("INVATARE_OPRIT", raising=False)
    monkeypatch.delenv("INVATARE_SESIUNE", raising=False)
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID", raising=False)
    return tmp_path


def uman(text, uuid):
    return {"type": "user", "uuid": uuid, "isSidechain": False, "origin": {"kind": "human"},
            "message": {"role": "user", "content": text}}


def scrie(cale, linii):
    # json.dumps cu ensure_ascii=True: surogatul izolat ajunge în fișier ca \\ud83d, ca în transcriptele scrise de Node
    cale.write_text("".join(json.dumps(l) + "\n" for l in linii), encoding="utf-8")
    return cale


def hook(nume, intrare, mediu):
    """Procesul hook-ului, ca în Claude Code: JSON pe stdin, mediul curent (deci și coverage-ul subproceselor)."""
    env = {**os.environ, "INVATARE_DIR": str(mediu / "inv"), "PYTHONDONTWRITEBYTECODE": "1"}
    env.pop("INVATARE_OPRIT", None)
    return subprocess.run([sys.executable, "-B", str(DIR / nume)], input=intrare, capture_output=True, text=True,
                          encoding="utf-8", env=env, timeout=30)


def cel_mai_bun(f, n=3):
    f()
    t = []
    for _ in range(n):
        t0 = time.perf_counter()
        f()
        t.append(time.perf_counter() - t0)
    return min(t)


# ---------------------------------------------------------------- defecte

def test_bug_surogat_izolat_opreste_hookul_stop(mediu):
    tr = scrie(mediu / "transcript cu spații.jsonl",
               [uman("fă raportul", "u1"), uman("nu așa, ai tăiat emoji-ul \ud83d", "u2")])
    inp = json.dumps({"session_id": SID, "transcript_path": str(tr), "cwd": str(mediu)})
    r = hook("hook_stop.py", inp, mediu)
    assert r.returncode == 0
    assert r.stdout.strip(), "hook-ul Stop a ieșit fără mesaj: starea cu surogatul nu s-a putut scrie"
    assert json.loads(r.stdout) == {"systemMessage": "lecții nescrise: /invatare"}
    s = json.loads((mediu / "inv" / "sesiuni" / f"{SID}.json").read_text(encoding="utf-8"))
    assert s["offset"] == tr.stat().st_size and len(s["in_asteptare"]) == 1


def test_bug_cross_session_neinchis_e_patratic():
    p = "<cross-session-message x " * 5000 + " superboris test"
    assert S.citeste(p) == ACTIV
    t = cel_mai_bun(lambda: S.citeste(p))
    assert t < 0.5, f"citeste() a durat {t:.2f} s pe {len(p)} caractere"


def test_bug_deschideri_fara_eticheta_patratice():
    def p(n):
        return "<system-reminder " * n + "> superboris test"
    assert S.citeste(p(5000)) == ACTIV
    mic, mare = (cel_mai_bun(lambda: S._scoate_blocuri(p(n))) for n in (5000, 40000))
    # 8× mai mult text: liniar ~8×, pătratic ~45× (măsurat pe b59dc61)
    assert mare < 20 * mic + 0.01, f"5.000 de deschideri: {mic:.4f} s, 40.000: {mare:.4f} s"


CALI_WINDOWS = [r"repară testul din C:\code\superboris", r"..\superboris", "{superboris}", "‹superboris›"]
CONTROL_ACTIV = ["superboris fă X", "**superboris** fă X"]


def test_bug_cale_windows_si_acolade_nu_activeaza():
    for m in CALI_WINDOWS:
        assert S.citeste(m) is None, m
    for m in CONTROL_ACTIV:
        assert S.citeste(m) == ACTIV, m


@pytest.mark.skipif(not shutil.which("node"), reason="node lipsește")
def test_register_ts_nu_coloreaza_cai_windows_si_acolade(tmp_path):
    mesaje = CALI_WINDOWS + CONTROL_ACTIV
    script = tmp_path / "proba.mjs"
    script.write_text(
        f"const m = await import({json.dumps((RAD / 'superboris' / 'hooks' / 'register.ts').as_uri())});\n"
        f"const mesaje = {json.dumps(mesaje, ensure_ascii=False)};\n"
        "console.log(JSON.stringify(mesaje.map((t) => m.potriviri(t))));\n", encoding="utf-8")
    r = subprocess.run(["node", str(script)], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr[-800:]
    assert [len(g) for g in json.loads(r.stdout)] == [0] * len(CALI_WINDOWS) + [1] * len(CONTROL_ACTIV)


# ---------------------------------------------------------------- controale

def _curata_veche(p):
    """curata() cu expresiile re.sub de la b59dc61 pentru tagurile neînchise (blocurile închise, prin _scoate_blocuri)."""
    p = S._scoate_blocuri(p)
    p = re.sub(r"<(task-notification|agent-message)\b.*", " ", p, flags=re.S | re.I)
    p = re.sub(S.COD, lambda m: " " * len(m[0]), p)
    return re.sub(r"<cross-session-message\s[^>]*\bfrom=.*", " ", p, flags=re.S | re.I)


def _scoate_vechi(p):
    return re.sub(rf"<({S.BLOCURI})\b[^>]*>.*?</\1\b[^>]*>", " ", p, flags=re.S | re.I)


JETOANE = ["<cross-session-message ", "<cross-session-message\n", "<Cross-Session-Message\t", "<cross-session-messagex ",
           'from="a"', "FROM=", "xfrom=", " from=", "from =", ">", "<", "</cross-session-message>", "<system-reminder ",
           "<system-reminder>", "</system-reminder>", "<command-name ", "</command-name>", "<pasted_content id=1>",
           "</pasted_content id=1>", "<task-notification", "`", "```", "\n", " ", "superboris", "text", "ſ", "İ"]


def test_curata_egal_cu_formele_vechi_pe_corpus():
    rnd = random.Random(1)
    for _ in range(1500):
        p = "".join(rnd.choice(JETOANE) for _ in range(rnd.randint(1, 30)))
        assert S.curata(p) == _curata_veche(p), repr(p)
        assert S._scoate_blocuri(p) == _scoate_vechi(p), repr(p)


def test_cross_session_cu_from_tot_taie_restul():
    assert S.citeste('<cross-session-message x="1" from="uds:/s"> superboris fă X') is None
    assert S.citeste('<cross-session-message x> y from="a" superboris') == ACTIV  # from= după >: nu e eticheta


def test_surogatul_nu_ajunge_in_citat_sau_in_chei():
    assert H._citat("a \ud83d b") == "a � b"
    assert "\ud800" not in H.norm("x\ud800y")


# ---------------------------------------------------------------- acoperirea hook-urilor (R6), prin procese

def lectie_de_escaladat():
    I.scrie_eveniment({"ev": "adauga", "id": "L1", "text": "Rulează în paralel ce e independent", "unde": "global",
                       "tip": "corectura", "sursa": "x"})
    for _ in range(2):
        I.scrie_eveniment({"ev": "incalcare", "id": "L1", "dovada": "d", "sursa": "x"})


def _stare(mediu):
    return json.loads((mediu / "inv" / "sesiuni" / f"{SID}.json").read_text(encoding="utf-8"))


def _coada(mediu, tr):
    """Un Stop real (în proces) lasă în coadă un semnal slab, de predat la promptul următor."""
    scrie(tr, [uman("a", "u1"), uman("asta e greșit", "u2")])
    assert H.ruleaza({"session_id": SID, "transcript_path": str(tr), "cwd": str(mediu)}) is None
    assert len(_stare(mediu)["in_asteptare"]) == 1


def test_procesul_prompt_preda_coada_si_o_goleste(mediu):
    tr = mediu / "t.jsonl"
    _coada(mediu, tr)
    inp = json.dumps({"session_id": SID, "transcript_path": str(tr), "cwd": str(mediu), "prompt": "salut"})
    r = hook("hook_prompt.py", inp, mediu)
    assert r.returncode == 0
    o = json.loads(r.stdout)["hookSpecificOutput"]
    assert o["hookEventName"] == "UserPromptSubmit" and "„asta e greșit”" in o["additionalContext"]
    assert _stare(mediu)["in_asteptare"] == []
    r = hook("hook_prompt.py", inp, mediu)                       # a doua oară: nimic de predat
    assert (r.returncode, r.stdout) == (0, "")


@pytest.mark.parametrize("intrare", ["nu e json", "[]", '{"session_id": "../../x"}', ""])
def test_procesul_prompt_iese_zero_pe_intrari_stricate(mediu, intrare):
    r = hook("hook_prompt.py", intrare, mediu)
    assert (r.returncode, r.stdout) == (0, "")
    assert not (mediu / "x").exists()


def test_prompt_cu_lacatul_ocupat_pastreaza_coada(mediu, monkeypatch):
    tr = mediu / "t.jsonl"
    _coada(mediu, tr)

    def ocupat(*a, **k):
        raise TimeoutError("ocupat")
    monkeypatch.setattr(I, "cu_lacat", ocupat)
    assert HP.ruleaza({"session_id": SID, "cwd": str(mediu)}) is None
    assert len(_stare(mediu)["in_asteptare"]) == 1               # nepredată, deci nici golită


def test_prompt_coada_golita_intre_timp_nu_preda_de_doua_ori(mediu, monkeypatch):
    tr = mediu / "t.jsonl"
    _coada(mediu, tr)
    incarca = H.incarca_stare
    apeluri = []

    def a_doua_oara_goala(sid):
        apeluri.append(sid)
        s = incarca(sid)
        if len(apeluri) > 1:                                     # alt prompt a predat coada între cele două citiri
            s["in_asteptare"] = []
        return s
    monkeypatch.setattr(H, "incarca_stare", a_doua_oara_goala)
    assert HP.ruleaza({"session_id": SID, "cwd": str(mediu)}) is None and len(apeluri) == 2


def test_procesul_start_inregistreaza_si_injecteaza(mediu):
    tr = scrie(mediu / "t.jsonl", [uman("vechi", "u1")])
    lectie_de_escaladat()
    inp = json.dumps({"session_id": SID, "transcript_path": str(tr), "cwd": str(mediu), "source": "startup"})
    r = hook("hook_start.py", inp, mediu)
    assert r.returncode == 0
    o = json.loads(r.stdout)["hookSpecificOutput"]
    assert o["hookEventName"] == "SessionStart" and "L1 (repetată)" in o["additionalContext"]
    assert _stare(mediu)["offset"] == tr.stat().st_size
    assert [e["id"] for e in I.evenimente() if e["ev"] == "sesiune"] == [SID]
    pr = json.loads((mediu / "inv" / "prezentari.json").read_text(encoding="utf-8"))
    assert pr["L1:de_escaladat"]["prezentari"] == 1
    r = hook("hook_start.py", inp, mediu)                        # aceeași zi: nu se mai prezintă
    assert (r.returncode, r.stdout) == (0, "")


@pytest.mark.parametrize("intrare", ["nu e json", "null", '{"session_id": ""}'])
def test_procesul_start_iese_zero_pe_intrari_stricate(mediu, intrare):
    r = hook("hook_start.py", intrare, mediu)
    assert (r.returncode, r.stdout) == (0, "")
    assert not (mediu / "inv" / "registru.jsonl").exists()


def test_start_prezentari_corupte_se_iau_de_la_zero(mediu):
    import hook_start as HS
    tr = scrie(mediu / "t.jsonl", [uman("a", "u1")])
    lectie_de_escaladat()
    (mediu / "inv" / "prezentari.json").write_text("[1, 2]", encoding="utf-8")
    o = HS.ruleaza({"session_id": SID, "transcript_path": str(tr), "cwd": str(mediu)})
    assert "L1" in o["hookSpecificOutput"]["additionalContext"]
    assert json.loads((mediu / "inv" / "prezentari.json").read_text(encoding="utf-8"))["L1:de_escaladat"]
