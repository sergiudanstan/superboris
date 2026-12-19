"""Hook-urile de învățare (Stop, SessionStart, UserPromptSubmit): I4, I5 și proba I8 pe transcriptul real."""
import itertools
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

DIR = Path(__file__).resolve().parent.parent / "invatare"
sys.path.insert(0, str(DIR))
import hook_prompt as HP  # noqa: E402
import hook_start as HS  # noqa: E402
import hook_stop as H  # noqa: E402
import invatare as I  # noqa: E402

BLOCARI_IMPLICIT = H.BLOCARI_MAX  # citit înainte ca fixture-ul să-l schimbe

TRANSCRIPT_REAL = Path.home() / ".claude/projects/-Users-sara/5103c6c6-2fb8-4770-93ac-933dad13f941.jsonl"
SID = "s1"


@pytest.fixture(autouse=True)
def mediu(tmp_path, monkeypatch):
    monkeypatch.setattr(H, "BLOCARI_MAX", 1)  # testele de mai jos verifică retro-ul cerut; implicitul e 0
    monkeypatch.setenv("INVATARE_DIR", str(tmp_path / "inv"))
    monkeypatch.delenv("INVATARE_OPRIT", raising=False)
    monkeypatch.delenv("INVATARE_SESIUNE", raising=False)
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID", raising=False)
    return tmp_path


# ---------------------------------------------------------------- transcripte sintetice în formatul real

_UUID = itertools.count(1)


def uman(text, **extra):
    """Un mesaj uman în formatul real; ca în transcriptele reale, fiecare are alt uuid."""
    d = {"parentUuid": None, "isSidechain": False, "promptId": "p", "type": "user",
         "message": {"role": "user", "content": text}, "uuid": f"u{next(_UUID)}", "timestamp": "2026-11-26T10:00:00Z",
         "permissionMode": "auto", "origin": {"kind": "human"}, "promptSource": "typed", "userType": "external",
         "cwd": "/Users/x/proiect", "sessionId": SID}
    d.update(extra)
    return d


def asistent(text, **extra):
    d = {"isSidechain": False, "type": "assistant", "userType": "external", "cwd": "/Users/x/proiect",
         "message": {"role": "assistant", "model": "m", "content": [{"type": "text", "text": text}]}}
    d.update(extra)
    return d


def tool_use(id, comanda):
    return {"isSidechain": False, "type": "assistant", "cwd": "/Users/x/proiect",
            "message": {"role": "assistant", "content": [{"type": "tool_use", "id": id, "name": "Bash",
                                                          "input": {"command": comanda}}]}}


REFUZ = ("Permission for this action was denied by the Claude Code auto mode classifier. Reason: [Destructive or "
         "Unwanted Actions]. If you have other tasks that don't depend on this action, continue working")


def rezultat(id, text="ok", eroare=False):
    return {"isSidechain": False, "type": "user", "userType": "external", "cwd": "/Users/x/proiect",
            "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": id, "content": text,
                                                     "is_error": eroare}]},
            "toolUseResult": text if eroare else {"stdout": text}}


def refuz(id):
    return rezultat(id, REFUZ, True)


def scrie(cale, linii, mod="w"):
    with open(cale, mod, encoding="utf-8", newline="\n") as f:
        for l in linii:
            f.write(json.dumps(l, ensure_ascii=False) + "\n")
    return cale


@pytest.fixture
def tr(tmp_path):
    return tmp_path / "t.jsonl"


def stop(tr, sid=SID, **extra):
    return H.ruleaza({"session_id": sid, "transcript_path": str(tr), "cwd": "/Users/x/proiect",
                      "hook_event_name": "Stop", **extra})


def stare(sid=SID):
    return json.loads(H.cale_stare(sid).read_text(encoding="utf-8"))


def blocheaza(o):
    return o is not None and o.get("decision") == "block"


# ---------------------------------------------------------------- markeri: recall și precizie

PUTERNICE = ["nu așa, fă-l cu ancora înaintea semnăturii", "Ți-am zis să nu atingi fișierul", "Am mai zis asta ieri",
             "ai uitat testele", "Din nou repet: fără commit", "Like I said, use pathlib", "I told you not to push",
             "You forgot the import", "That’s not what I asked", "Am vrut să zic altceva", "Fă testul. Să nu comiți nimic.",
             "Să nu schimbi nimic din ~/.claude",
             "ok, reține că folosim Word", "Să nu mai faci push pe main",           # revizia PR #31: tot puternice
             "învață și reține ce s-a lucrat azi"]                                  # singurul caz real afectat
CONTRAEXEMPLE = ["iar aici avem un tabel", "rezultatul e negresit", "de ce aici și nu acolo", "do it wrongly",
                 "am zis greșit 4,90, e 4,95", "Am greșit eu, scuze", "my bad, i meant the other file",
                 "ai uitatul meu", "wrongdoing nu e subiectul", "repetat de două ori în text", "totul bine, mulțumesc",
                 "x " * 150 + "greșit",
                 # revizia PR #31: „reține” la mijlocul frazei și „să nu” la persoana I plural nu sunt corecturi
                 "Ce reține acest cod din cache?", "Să nu uităm că avem și testele, ok?"]


@pytest.mark.parametrize("t", PUTERNICE)
def test_recall_marker_puternic(t):
    assert H.clasifica(t) == "puternic"


@pytest.mark.parametrize("t", CONTRAEXEMPLE)
def test_precizie_contraexemple(t):
    assert H.clasifica(t) is None


@pytest.mark.parametrize("t", ["asta e greșit", "this is wrong", "repet cerința", "i said use tabs", "de ce ai șters"])
def test_marker_slab(t):
    assert H.clasifica(t) == "slab"


def test_mesaj_lung_nu_se_analizeaza():
    assert H.clasifica("nu așa " + "x" * 700) is None


def test_intreruperea_intareste_doar_o_corectura_din_acelasi_mesaj():
    assert H.clasifica("[Request interrupted by user]\nasta e greșit") == "puternic"
    assert H.clasifica("[Request interrupted by user]") is None


@pytest.mark.parametrize("t", PUTERNICE[:3])
def test_corectura_blocheaza(tr, t):
    scrie(tr, [uman("fă ceva"), asistent("gata"), uman(t), asistent("scuze")])
    assert blocheaza(stop(tr))


# ---------------------------------------------------------------- ce nu e mesaj uman

NEUMANE = {
    "compactare": uman("nu așa, ai uitat tot", isCompactSummary=True),
    "compactare_fara_camp": uman("This session is being continued from a previous conversation. nu asa", origin=None),
    "meta": uman("nu așa", isMeta=True),
    "sidechain": uman("nu așa", isSidechain=True),
    "doar_transcript": uman("nu așa", isVisibleInTranscriptOnly=True),
    "peer": uman("nu așa", origin={"kind": "peer", "from": "x"}, promptSource="system"),
    "notificare": uman("<task-notification>ai uitat</task-notification>",
                       origin={"kind": "task-notification"}, promptSource="system"),
    "sugestie": uman("nu așa", promptSource="suggestion_accepted"),
    "comanda": {k: v for k, v in uman("<command-name>/x</command-name> nu așa").items() if k != "origin"},
    "stdout": {k: v for k, v in uman("<local-command-stdout>ai uitat</local-command-stdout>").items() if k != "origin"},
    "system_reminder": {k: v for k, v in uman("<system-reminder>nu așa, ai uitat</system-reminder>").items()
                        if k != "origin"},
    "rezultat_unealta": rezultat("t1", "nu așa, ai uitat"),
}


@pytest.mark.parametrize("nume", sorted(NEUMANE))
def test_nu_e_corectura(tr, nume):
    scrie(tr, [uman("fă ceva"), NEUMANE[nume]])
    assert stop(tr) is None
    assert stare()["in_asteptare"] == []


def test_fara_origin_se_aplica_rezerva():
    d = {k: v for k, v in uman("nu așa").items() if k not in ("origin", "promptSource")}
    assert H.mesaj_uman(d) == "nu așa"
    assert H.mesaj_uman(uman("nu așa", origin={"kind": "human"}, promptSource="queued")) == "nu așa"


def test_mesaj_lista_de_blocuri_text():
    d = uman("x")
    d["message"]["content"] = [{"type": "text", "text": "nu așa"}]
    assert H.mesaj_uman(d) == "nu așa"


# ---------------------------------------------------------------- treptele

def test_slab_singur_intra_in_coada(tr):
    scrie(tr, [uman("a"), asistent("b"), uman("asta e greșit"), asistent("ok")])
    assert stop(tr) is None
    s = stare()
    assert [x["tip"] for x in s["in_asteptare"]] == ["slab"] and s["blocari"] == 0


def test_slab_repetat_blocheaza(tr):
    scrie(tr, [uman("a"), uman("asta e greșit")])
    assert stop(tr) is None
    scrie(tr, [uman("și asta e wrong")], "a")
    assert blocheaza(stop(tr))


def test_un_refuz_in_coada_doua_blocheaza(tr):
    scrie(tr, [uman("a"), tool_use("t1", "git push --force"), refuz("t1")])
    assert stop(tr) is None
    assert stare()["in_asteptare"] == [{"tip": "refuz", "n": 1}]
    scrie(tr, [tool_use("t2", "rm -rf x"), refuz("t2")], "a")
    assert blocheaza(stop(tr))


def test_aceeasi_comanda_refuzata_de_doua_ori_blocheaza(tr):
    scrie(tr, [uman("a"), tool_use("t1", "git push --force"), refuz("t1"),
               tool_use("t2", "git push --force"), refuz("t2")])
    assert blocheaza(stop(tr))


def test_greseala_proprie_fara_consecinta_in_coada(tr):
    scrie(tr, [uman("a"), asistent("**Greșelile mele:**\n- am uitat testul"), asistent("gata")])
    assert stop(tr) is None
    assert [x["tip"] for x in stare()["in_asteptare"]] == ["greseala"]


@pytest.mark.parametrize("urmare", [[tool_use("t1", "pytest"), rezultat("t1", "Exit code 1", True)],
                                    [tool_use("t1", "rm x"), refuz("t1")]])
def test_greseala_urmata_de_eroare_sau_refuz_blocheaza(tr, urmare):
    scrie(tr, [uman("a"), asistent("Corectură: am rulat în directorul greșit")] + urmare)
    assert blocheaza(stop(tr))


def test_eroare_fara_greseala_nu_e_semnal(tr):
    scrie(tr, [uman("a"), tool_use("t1", "ls"), rezultat("t1", "Exit code 1", True), asistent("gata")])
    assert stop(tr) is None and stare()["in_asteptare"] == []


def test_greseala_dupa_eroare_nu_blocheaza(tr):
    scrie(tr, [uman("a"), tool_use("t1", "ls"), rezultat("t1", "Exit code 1", True),
               asistent("Greșelile mele: am uitat calea")])
    assert stop(tr) is None


def test_aceeasi_greseala_nu_se_numara_de_doua_ori(tr):
    scrie(tr, [uman("a"), asistent("Greșelile mele: am uitat calea")])
    stop(tr)
    scrie(tr, [asistent("Greșelile mele: am uitat calea")], "a")
    stop(tr)
    assert len(stare()["in_asteptare"]) == 1


# ---------------------------------------------------------------- motivul blocării

def test_motivul_blocarii(tr):
    for i, t in enumerate(["Rând de lecție: nu rescrie istoria repo-ului privat fără acord explicit",
                           "Rând de lecție: nu rescrie istoria repo-ului privat din nou",
                           "Rând de lecție: nu rescrie istoria repo-ului privat acum", "Altceva complet diferit aici"]):
        I.scrie_eveniment({"ev": "adauga", "id": f"L{i + 1}", "text": t, "unde": "global", "tip": "corectura",
                           "sursa": "x", "hash": I.hash_text(t)})
    cuv = "nu așa, nu rescrie istoria repo-ului privat fără acord explicit " + "z" * 300
    scrie(tr, [uman("a"), uman(cuv), asistent("TEXT-SECRET-AL-ASISTENTULUI: Greșelile mele: x"),
               tool_use("t1", "SECRET-CMD"), refuz("t1")])
    o = stop(tr)
    r = o["reason"]
    assert o["decision"] == "block"
    linii = r.splitlines()
    assert linii[-1] == "Fă retro-ul de învățare după `~/.claude/skills/invatare/SKILL.md`, apoi încheie."
    citate = [l for l in linii if l.startswith(H.PREFIX_CITAT)]
    assert len(citate) == 1 and len(citate[0]) <= len(H.PREFIX_CITAT) + 1 + 2 + H.CITAT_MAX
    assert "TEXT-SECRET" not in r and "SECRET-CMD" not in r and "1 greșeli proprii" in r and "1 refuzuri" in r
    cand = [l for l in linii if l.startswith("Lecții candidate")][0]
    ids = cand.split(": ")[1].rstrip(".").split(", ")
    assert 1 <= len(ids) <= 3 and "L1" in ids and "L4" not in ids


# ---------------------------------------------------------------- starea, offsetul, ordinea

def test_fara_stare_doar_tura_curenta(tr):
    scrie(tr, [uman("nu așa, istoric vechi"), asistent("ok"), uman("fă altceva"), asistent("gata")])
    assert stop(tr) is None
    assert stare()["in_asteptare"] == []


def test_campurile_starii_si_offset_in_octeti(tr):
    scrie(tr, [uman("fă ceva cu ăâîșț"), asistent("gata ăâîșț")])
    assert stop(tr) is None
    s = stare()
    dim = tr.stat().st_size
    assert s["offset"] == dim == s["dim"] and dim > len(tr.read_text(encoding="utf-8"))
    for k in ("prefix_hash", "blocari", "ultima_blocare", "in_asteptare", "semnale_vazute", "mesaj_dat"):
        assert k in s
    # a doua rulare scanează doar ce e nou: istoricul cu marker nu se mai citește
    scrie(tr, [uman("ok bine")], "a")
    assert stop(tr) is None and stare()["offset"] == tr.stat().st_size


def test_linia_incompleta_nu_se_consuma(tr):
    scrie(tr, [uman("a")])
    stop(tr)
    linie = json.dumps(uman("nu așa"), ensure_ascii=False)
    with open(tr, "a", encoding="utf-8", newline="\n") as f:
        f.write(linie[:40])
    assert stop(tr) is None
    with open(tr, "a", encoding="utf-8", newline="\n") as f:
        f.write(linie[40:] + "\n")
    assert blocheaza(stop(tr))


def test_stare_corupta_porneste_din_tura_curenta(tr):
    scrie(tr, [uman("nu așa, vechi"), asistent("ok"), uman("acum bine")])
    H.cale_stare(SID).parent.mkdir(parents=True)
    H.cale_stare(SID).write_text("{nu e json", encoding="utf-8")
    assert stop(tr) is None
    assert stare()["offset"] == tr.stat().st_size


def test_fisier_rescris_porneste_din_tura_curenta(tr):
    scrie(tr, [uman("a" * 5000), asistent("ok")])
    stop(tr)
    scrie(tr, [uman("b" * 20), asistent("nu așa, istoric"), uman("c"), asistent("fin")])
    assert stop(tr) is None
    assert stare()["offset"] == tr.stat().st_size
    scrie(tr, [uman("d")])  # mai scurt decât offsetul
    assert stop(tr) is None


def test_limita_de_64_mb(tr, monkeypatch):
    monkeypatch.setattr(H, "SCAN_MAX", 600)
    scrie(tr, [uman("fă x"), asistent("a" * 2000), uman("ai uitat testele")])
    assert blocheaza(stop(tr))
    scrie(tr, [uman("nu așa, vechi")] + [asistent("z" * 1500)] * 3 + [uman("bine")], "a")
    assert stop(tr) is None  # prefixul peste limită e sărit


def test_starea_se_scrie_inainte_de_blocare(tr, monkeypatch):
    scrie(tr, [uman("a"), uman("nu așa")])
    vazut = {}
    orig = H.salveaza_stare

    def spion(sid, s):
        vazut["blocari"] = s["blocari"]
        orig(sid, s)
    monkeypatch.setattr(H, "salveaza_stare", spion)
    assert blocheaza(stop(tr))
    assert vazut["blocari"] == 1 and stare()["blocari"] == 1


def test_stare_nescrisa_nu_blocheaza(tr, monkeypatch):
    scrie(tr, [uman("a"), uman("nu așa")])

    def pica(sid, s):
        raise OSError("disc plin")
    monkeypatch.setattr(H, "salveaza_stare", pica)
    assert stop(tr) is None


def test_lacat_ocupat_iese_fara_nimic(tr):
    scrie(tr, [uman("a"), uman("nu așa")])
    with I.cu_lacat(f"sesiune-{SID}", 1):
        assert stop(tr) is None
    assert blocheaza(stop(tr))


# ---------------------------------------------------------------- limitele

def test_limite_1_pe_sesiune_la_5_minute_mesaj_o_data(tr, monkeypatch):
    t = [time.time()]
    monkeypatch.setattr(I, "acum", lambda: __import__("datetime").datetime.fromtimestamp(
        t[0], __import__("datetime").timezone.utc))
    scrie(tr, [uman("a"), uman("nu așa unu")])
    assert blocheaza(stop(tr))
    t[0] += 60
    scrie(tr, [uman("nu așa doi")], "a")
    assert stop(tr) == {"systemMessage": "lecții nescrise: /invatare"}  # sub 5 minute
    t[0] += 30
    scrie(tr, [uman("nu așa trei")], "a")
    assert stop(tr) is None  # mesajul o singură dată
    assert len(stare()["in_asteptare"]) == 2  # semnalele nu se pierd
    t[0] += 301
    scrie(tr, [uman("nu așa nr 4")], "a")
    assert stop(tr) is None and stare()["blocari"] == 1  # o singură tură de retro pe sesiune
    assert len(stare()["in_asteptare"]) == 3


# ---------------------------------------------------------------- excluderi

def test_stop_hook_active(tr):
    scrie(tr, [uman("a"), uman("nu așa")])
    assert stop(tr, stop_hook_active=True) is None
    assert not H.cale_stare(SID).exists()


def test_intrerupator_fisier_si_variabila(tr, monkeypatch, mediu):
    scrie(tr, [uman("a"), uman("nu așa")])
    (mediu / "inv").mkdir()
    (mediu / "inv" / "oprit").write_text("", encoding="utf-8")
    assert stop(tr) is None
    (mediu / "inv" / "oprit").unlink()
    monkeypatch.setenv("INVATARE_OPRIT", "1")
    assert stop(tr) is None
    monkeypatch.delenv("INVATARE_OPRIT")
    assert blocheaza(stop(tr))


@pytest.mark.parametrize("brief", ["Citește și execută integral /tmp/brief.md", "Citeste si executa integral x",
                                   "Read /Users/x/_graf/n1/brief.md and follow it exactly."])
def test_worker_dupa_primul_mesaj(tr, brief):
    scrie(tr, [uman(brief), asistent("ok"), uman("nu așa")])
    assert stop(tr) is None
    assert not H.cale_stare(SID).exists()


def test_worker_dupa_cwd(tr):
    scrie(tr, [uman("a"), uman("nu așa")])
    assert stop(tr, cwd="/Users/x/proiect/_graf/run1/n2") is None
    assert stop(tr, cwd="C:\\Users\\x\\_graf\\run1") is None


def test_brief_dupa_primul_mesaj_nu_exclude(tr):
    scrie(tr, [uman("fă x"), uman("Citește și execută integral y"), uman("nu așa")])
    assert blocheaza(stop(tr))


def _subproces(cod, intrare, mediu, timeout=15):
    env = {**os.environ, **mediu, "PYTHONDONTWRITEBYTECODE": "1"}
    return subprocess.run([sys.executable, "-B", "-c", cod], input=intrare, capture_output=True, text=True, env=env,
                          timeout=timeout, encoding="utf-8")


def _cu_patch(corp):
    return (f"import sys; sys.path.insert(0, {str(DIR)!r}); import hook_stop as H; {corp}; H.main()")


def test_exceptia_si_baseexception_dau_zero_fara_nimic(mediu):
    for corp in ("H.ruleaza = lambda i: 1/0", "H.ruleaza = lambda i: (_ for _ in ()).throw(KeyboardInterrupt())",
                 "H.ruleaza = lambda i: sys.exit(5)"):
        r = _subproces(_cu_patch(corp), "{}", {"INVATARE_DIR": str(mediu / "inv")})
        assert (r.returncode, r.stdout) == (0, "")
    r = _subproces(_cu_patch("pass"), "nu e json", {"INVATARE_DIR": str(mediu / "inv")})
    assert (r.returncode, r.stdout) == (0, "")


def test_timeout_intern_de_3_secunde(mediu):
    t0 = time.time()
    r = _subproces(_cu_patch("H.ruleaza = lambda i: __import__('time').sleep(30)"), "{}",
                   {"INVATARE_DIR": str(mediu / "inv")})
    assert (r.returncode, r.stdout) == (0, "") and 2.5 < time.time() - t0 < 10


def test_implicit_corectura_nu_blocheaza_doar_coada_si_mesaj(tr, monkeypatch):
    # fiecare blocare e o tură în plus care recitește tot contextul: implicit, retro-ul îl pornește omul cu /invatare
    monkeypatch.setattr(H, "BLOCARI_MAX", BLOCARI_IMPLICIT)
    scrie(tr, [uman("a"), uman("nu așa, altfel")])
    assert stop(tr) == {"systemMessage": "lecții nescrise: /invatare"}
    s = stare()
    assert s["blocari"] == 0 and [x["tip"] for x in s["in_asteptare"]] == ["puternic"]
    scrie(tr, [uman("ai uitat testele")], "a")
    assert stop(tr) is None and len(stare()["in_asteptare"]) == 2  # mesajul o singură dată, semnalele rămân


def test_main_tipareste_blocarea(tr, mediu):
    scrie(tr, [uman("a"), uman("nu așa")])
    inp = json.dumps({"session_id": SID, "transcript_path": str(tr), "cwd": "/x"})
    r = _subproces(_cu_patch("H.BLOCARI_MAX = 1"), inp, {"INVATARE_DIR": str(mediu / "inv")})
    assert r.returncode == 0 and json.loads(r.stdout)["decision"] == "block"
    # a doua rulare: starea scrisă, nimic nou
    r = _subproces(_cu_patch("H.BLOCARI_MAX = 1"), inp, {"INVATARE_DIR": str(mediu / "inv")})
    assert (r.returncode, r.stdout) == (0, "")


# ---------------------------------------------------------------- SessionStart (I5)

def start(tr, sid=SID, **extra):
    return HS.ruleaza({"session_id": sid, "transcript_path": str(tr), "cwd": "/Users/x/proiect",
                       "hook_event_name": "SessionStart", "source": "startup", **extra})


def lectie_de_escaladat(id="L1"):
    I.scrie_eveniment({"ev": "adauga", "id": id, "text": "Paralelizează ce e independent", "unde": "global",
                       "tip": "corectura", "sursa": "x", "hash": I.hash_text("Paralelizează ce e independent")})
    for _ in range(2):
        I.scrie_eveniment({"ev": "incalcare", "id": id, "dovada": "d", "sursa": "x"})


def test_start_scrie_sesiunea_o_singura_data(tr):
    scrie(tr, [uman("vechi")])
    start(tr)
    start(tr)
    assert [e["id"] for e in I.evenimente() if e["ev"] == "sesiune"] == [SID]
    assert [e for e in I.evenimente() if e["ev"] == "sesiune"][0]["sesiune"] == SID


def test_start_pune_offsetul_la_sfarsit(tr):
    scrie(tr, [uman("nu așa, istoric"), asistent("ok"), uman("ai uitat")])
    start(tr)
    assert stare()["offset"] == tr.stat().st_size
    assert stop(tr) is None  # istoricul nu se analizează
    scrie(tr, [uman("nu așa acum")], "a")
    assert blocheaza(stop(tr))


def test_start_cu_registrul_ocupat_initializeaza_totusi_starea(tr, monkeypatch):
    """Revizia PR #31, runda 3: TimeoutError din `I.sesiune` (registrul ocupat 2 s) oprea pe tăcute tot restul pornirii."""
    scrie(tr, [uman("a"), asistent("b")])
    monkeypatch.setattr(I, "sesiune", lambda *a, **k: (_ for _ in ()).throw(TimeoutError("registru")))
    start(tr)
    assert stare()["offset"] == tr.stat().st_size


def test_start_nu_atinge_starea_existenta(tr):
    scrie(tr, [uman("a")])
    stop(tr)
    s0 = stare()
    scrie(tr, [uman("b")], "a")
    start(tr)
    assert stare() == s0


def test_start_fara_transcript(tr):
    assert start(tr) is None and stare()["offset"] == 0


def test_start_nu_injecteaza_fara_nimic_de_facut(tr):
    scrie(tr, [uman("a")])
    assert start(tr) is None


def test_start_context_o_data_pe_zi_si_de_cel_mult_3_ori(tr, monkeypatch):
    import datetime
    zi = [datetime.datetime(2026, 11, 26, 10, tzinfo=datetime.timezone.utc)]
    monkeypatch.setattr(I, "acum", lambda: zi[0])
    scrie(tr, [uman("a")])
    lectie_de_escaladat()
    o = start(tr)
    c = o["hookSpecificOutput"]["additionalContext"]
    assert o["hookSpecificOutput"]["hookEventName"] == "SessionStart" and "L1" in c and len(c) <= 1200
    assert start(tr, sid="s2") is None  # aceeași zi
    for n in (2, 3):
        zi[0] += datetime.timedelta(days=1)
        assert start(tr, sid=f"z{n}") is not None
    zi[0] += datetime.timedelta(days=1)
    assert start(tr, sid="z4") is None  # 3 prezentări fără răspuns
    # după escaladare statusul se schimbă: un mesaj nou apare
    I.scrie_eveniment({"ev": "escaladare", "id": "L1", "nivel": 3, "mecanism": "hook"})
    I.scrie_eveniment({"ev": "incalcare", "id": "L1", "dovada": "d", "sursa": "x"})
    assert "L1" in start(tr, sid="z5")["hookSpecificOutput"]["additionalContext"]


def test_start_context_cel_mult_1200(tr):
    scrie(tr, [uman("a")])
    for i in range(1, 60):
        lectie_de_escaladat(f"L{i}")
    c = start(tr)["hookSpecificOutput"]["additionalContext"]
    assert len(c) <= 1200


def test_start_sterge_starile_vechi(tr, mediu):
    scrie(tr, [uman("a")])
    d = mediu / "inv" / "sesiuni"
    d.mkdir(parents=True)
    vechi, nou = d / "vechi.json", d / "nou.json"
    vechi.write_text("{}", encoding="utf-8")
    nou.write_text("{}", encoding="utf-8")
    t = time.time() - 31 * 86400
    os.utime(vechi, (t, t))
    os.utime(nou, (time.time() - 29 * 86400,) * 2)
    start(tr)
    assert not vechi.exists() and nou.exists()


def test_start_worker_si_intrerupator(tr, monkeypatch):
    scrie(tr, [uman("a")])
    monkeypatch.setenv("INVATARE_OPRIT", "1")
    assert start(tr) is None
    assert not any(e["ev"] == "sesiune" for e in I.evenimente())
    monkeypatch.delenv("INVATARE_OPRIT")
    assert start(tr, cwd="/x/_graf/r/n") is None
    assert not any(e["ev"] == "sesiune" for e in I.evenimente())


# ---------------------------------------------------------------- UserPromptSubmit (I5)

def prompt(sid=SID, **extra):
    return HP.ruleaza({"session_id": sid, "cwd": "/Users/x/proiect", "prompt": "salut",
                       "hook_event_name": "UserPromptSubmit", **extra})


def test_prompt_preda_coada_o_singura_data(tr):
    scrie(tr, [uman("a"), uman("asta e greșit"), tool_use("t1", "x"), refuz("t1"),
               asistent("Greșelile mele: am uitat")])
    assert stop(tr) is None
    assert len(stare()["in_asteptare"]) == 3
    o = prompt()
    c = o["hookSpecificOutput"]["additionalContext"]
    assert o["hookSpecificOutput"]["hookEventName"] == "UserPromptSubmit"
    assert H.PREFIX_CITAT in c and "asta e greșit" in c and "1 greșeli proprii" in c and "1 refuzuri" in c
    assert stare()["in_asteptare"] == []
    assert prompt() is None


def test_prompt_da_sesiunea_pentru_lectia_globala(tr, monkeypatch):
    monkeypatch.setattr(H, "BLOCARI_MAX", BLOCARI_IMPLICIT)  # calea implicită: fără blocare, doar coada
    scrie(tr, [uman("a"), uman("asta e greșit")])
    stop(tr)
    c = prompt()["hookSpecificOutput"]["additionalContext"]
    assert f"--sesiune {SID}" in c


def test_prompt_fara_stare_sau_coada_goala(tr):
    assert prompt() is None
    scrie(tr, [uman("a")])
    stop(tr)
    assert prompt() is None


def test_prompt_worker_si_intrerupator(tr, monkeypatch):
    scrie(tr, [uman("a"), uman("asta e greșit")])
    stop(tr)
    monkeypatch.setenv("INVATARE_OPRIT", "1")
    assert prompt() is None
    monkeypatch.delenv("INVATARE_OPRIT")
    assert prompt(cwd="/x/_graf/r") is None
    assert prompt() is not None


def test_prompt_nu_citeste_transcriptul_cand_coada_e_goala(tr, monkeypatch):
    """Revizia PR #31: hook-ul de prompt citea până la 256 KB din transcript la fiecare prompt, înainte să vadă că nu
    are nimic de predat."""
    scrie(tr, [uman("a")])
    stop(tr)
    citiri = []
    monkeypatch.setattr(H, "este_worker", lambda *a, **k: citiri.append(a) or False)
    assert prompt(transcript_path=str(tr)) is None and citiri == []
    scrie(tr, [uman("asta e greșit")], mod="a")                 # perturbare: cu ceva în coadă, verificarea rulează
    stop(tr)
    citiri.clear()
    assert prompt(transcript_path=str(tr)) is not None and len(citiri) == 1


def test_prompt_nu_preda_daca_golirea_pica(tr, monkeypatch):
    scrie(tr, [uman("a"), uman("asta e greșit")])
    stop(tr)
    monkeypatch.setattr(H, "salveaza_stare", lambda *a: (_ for _ in ()).throw(OSError("x")))
    assert prompt() is None
    monkeypatch.undo()


# ---------------------------------------------------------------- I8: transcriptul real (copie)

@pytest.mark.skipif(not TRANSCRIPT_REAL.is_file(), reason="transcriptul real lipsește pe această mașină")
def test_transcriptul_real_I8(tr, mediu):
    shutil.copy(TRANSCRIPT_REAL, tr)
    # fără stare, hook-ul vede doar tura curentă; pentru proba pe tot transcriptul se scanează de la început
    brut = tr.read_bytes()
    linii, _ = H._linii_complete(brut)
    ev = H.semnale(linii)
    tipuri = [e[0] for e in ev]
    assert tipuri.count("r") >= 1, "refuzul (force-push) nu a fost găsit"
    assert tipuri.count("a") >= 1, "greșelile proprii marcate nu au fost găsite"
    # hook-ul întreg pe copie, cu stare nouă, nu cade și scrie starea
    o = stop(tr, sid="real")
    assert o is None or "decision" in o or "systemMessage" in o
    assert stare("real")["offset"] > 0
    # întregul transcript, prin stare goală cu offset 0
    s = H.stare_goala()
    s["prefix_hash"] = H.prefix_hash(tr, 0)
    H.salveaza_stare("real2", s)
    o2 = stop(tr, sid="real2")
    assert blocheaza(o2) or stare("real2")["in_asteptare"]


# ---------------------------------------------------------------- reparații după verificarea independentă

def test_greseala_mea_de_multe_ori_intr_un_bloc_nu_e_patratica():
    bloc = "greseala mea. " * 6000                      # 84 KB, 6000 de potriviri: înainte 35 s
    t0 = time.time()
    ev = H.semnale([json.dumps(asistent(bloc)).encode()])
    assert time.time() - t0 < 1.0
    assert 1 <= len(ev) <= H.POTRIVIRI_MAX and all(e[0] == "a" for e in ev)


def test_text_fara_marker_nu_se_normalizeaza_inutil():
    t0 = time.time()
    H.semnale([json.dumps(asistent("x" * 20_000_000)).encode()])
    assert time.time() - t0 < 0.8


def test_greseala_cu_diacritice_tot_se_gaseste_dupa_prefiltru():
    ev = H.semnale([json.dumps(asistent("Am văzut. Greșeala mea: n-am rulat testele.")).encode()])
    assert [e[0] for e in ev] == ["a"]
    ev = H.semnale([json.dumps(asistent("Corectură: a fost altfel.")).encode()])
    assert [e[0] for e in ev] == ["a"]


def test_limita_de_timp_pe_scanare_salveaza_offsetul_liniei_procesate(tr, monkeypatch):
    scrie(tr, [uman("a"), asistent("b"), asistent("c"), asistent("d")])
    monkeypatch.setattr(H, "SCAN_LIMITA_S", -1.0)
    assert stop(tr) is None
    s = stare()
    prima = len(json.dumps(uman("a"), ensure_ascii=False).encode()) + 1
    assert s["offset"] == prima < tr.stat().st_size
    monkeypatch.setattr(H, "SCAN_LIMITA_S", 2.0)           # a doua rulare reia de unde a rămas
    stop(tr)
    assert stare()["offset"] == tr.stat().st_size


def test_json_adanc_imbricat_sare_doar_linia(tr):
    adanc = '{"type":"assistant","message":' + "[" * 100000 + "]" * 100000 + "}\n"
    with open(tr, "w", encoding="utf-8") as f:
        f.write(json.dumps(uman("fă ceva")) + "\n" + adanc + json.dumps(uman("nu așa")) + "\n")
    assert blocheaza(stop(tr))
    assert stare()["offset"] == tr.stat().st_size


def test_alarma_elibereaza_lacatul_inainte_de_iesire(mediu, monkeypatch):
    iesiri = []
    monkeypatch.setattr(H.os, "_exit", lambda c: iesiri.append(c))
    lacat = mediu / "inv" / "sesiune-x.lacat"
    for modul in (H, HP, HS):
        with I.cu_lacat("sesiune-x"):
            assert lacat.exists()
            modul._iesire_alarma()
            assert not lacat.exists()
    assert iesiri == [0, 0, 0]


def test_alarma_din_main_lasa_lacatul_liber(mediu):
    cod = ("import sys; sys.path.insert(0, %r); import hook_stop as H, invatare as I; H.LIMITA_S = 0.3\n"
           "def r(i):\n  I.cu_lacat('sesiune-x').__enter__(); __import__('time').sleep(30)\n"
           "H.ruleaza = r; H.main()" % str(DIR))
    r = _subproces(cod, "{}", {"INVATARE_DIR": str(mediu / "inv")})
    assert r.returncode == 0 and not (mediu / "inv" / "sesiune-x.lacat").exists()


def test_respingerea_planului_nu_e_refuz(tr):
    plan = {"isSidechain": False, "type": "assistant", "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": "p1", "name": "ExitPlanMode", "input": {"plan": "x"}}]}}
    plan2 = json.loads(json.dumps(plan).replace('"p1"', '"p2"'))
    respins = "The user doesn't want to proceed with this tool use. The tool use was rejected"
    scrie(tr, [uman("fă un plan"), plan, rezultat("p1", respins, True), plan2, rezultat("p2", respins, True),
               asistent("ok")])
    assert stop(tr) is None
    s = stare()
    assert s["refuzuri"] == 0 and s["blocari"] == 0 and s["in_asteptare"] == []


def test_refuzul_altei_unelte_ramane_refuz(tr):
    scrie(tr, [uman("a"), tool_use("b1", "ls"), refuz("b1"), tool_use("b2", "pwd"), refuz("b2")])
    assert blocheaza(stop(tr))


RECALL_NOU = ["Nu te autorizez să faci plăți online", "Vreau să memorezi asta pe viitor", "Ține minte: fără commit direct",
              "Reține că folosim Word", "Pe viitor verifică întâi origin", "please remember to run the tests",
              "From now on use pathlib", "don't ever push to main"]


@pytest.mark.parametrize("t", RECALL_NOU)
def test_recall_cereri_de_memorare_si_interdictii(t):
    assert H.clasifica(t) == "puternic"


@pytest.mark.parametrize("t", ["nu vreau să-l văd așa", "nu mă tot pune să repet", "de ce nu e ultima variantă?"])
def test_recall_nemultumiri_slabe(t):
    assert H.clasifica(t) in ("slab", "puternic")


# nemulțumirea de ritm, măsurată pe 1024 de mesaje umane reale (26.11.2026): 9 potriviri, 8 cereri de ritm sau de
# repartizare a agenților; a noua citează un răspuns („ai zis că nu e ok”) și e contraexemplu
@pytest.mark.parametrize("t", ["span more agents, lucreaza mai repede, nu e ok, prea incet lucrezi",
                               "grok e prea încet, dă-i tot la un claude",
                               "folosește mai mulți agenți claude ca să terminăm mai repede implementarea",
                               "nu e ok cum arată acum", "e prea lent așa",
                               "e prea lentă funcția", "sunt prea înceți agenții"])          # revizia #36: și formele flexionate
def test_recall_nemultumirea_de_ritm(t):
    assert H.clasifica(t) == "slab"


@pytest.mark.parametrize("t", ["ai testat deja și ai zis că nu e ok", "totul e ok", "merge repede acum", "e ok așa?",
                               "ai spus că nu e ok", "zici că nu e ok"])                      # revizia #36: și alte citări
def test_ritm_contraexemple(t):
    assert H.clasifica(t) is None


@pytest.mark.parametrize("t", ["înainte de a citi, rulează testele", "aici pe viitoarea ramură nu avem nimic",
                               "reținerea la sursă e de 10%", "nu e nevoie de memorie aici"])
def test_contraexemple_noile_markeri(t):
    assert H.clasifica(t) is None


# ------------------------------------------------------------------ paznicul global: hook-ul notează corectura văzută

def test_hook_noteaza_corectura_umana_si_da_sesiunea_in_motiv():
    s = H.stare_goala()
    ev = [("u", "puternic", "nu asa, am mai zis de doua ori")]
    s2, iesire = H.decide(s, ev, 1_000_000.0, "sesiunea-x")
    assert iesire and iesire.get("decision") == "block"
    assert "sesiunea-x" in iesire["reason"] and "--sesiune" in iesire["reason"]
    assert s2["corecturi_umane"] and s2["corecturi_umane"][-1]["t"] == 1_000_000.0
    s3, _ = H.decide(H.stare_goala(), [("a", "greseala mea x")], 1_000_000.0, "sesiunea-x")   # perturbare: fără om
    assert not s3.get("corecturi_umane")



@pytest.mark.parametrize("mesaj, notat", [
    ("da, pune-o în CLAUDE.md", True),
    ("scrie asta în CLAUDE.md, te rog", True),
    ("ok, add this to CLAUDE.md", True),
    ("da", False),
    ("ok, merge mai departe", False),
])
def test_cererea_explicita_de_a_pune_lectia_in_claude_md_e_semnal_puternic(mesaj, notat):
    """Acordul pentru urcarea unei greșeli proprii în ~/CLAUDE.md se dă în chat; hook-ul îl vede ca mesaj uman."""
    tip = H.clasifica(mesaj) if hasattr(H, "clasifica") else None
    s2, _ = H.decide(H.stare_goala(), [("u", "puternic", mesaj)] if tip == "puternic" else [], 1_000_000.0, "s")
    assert bool(s2.get("corecturi_umane")) is notat


# ---------------------------------------------------------------- revizia PR #31

def test_aceeasi_corectura_repetata_mai_tarziu_se_numara(tr):
    """„nu așa” scris a doua oară în sesiune era înghițit de deduplicarea după text, deși repetarea e tocmai dovada
    încălcării; acum se deduplică după id-ul mesajului (uuid), care rămâne același doar la o recitire."""
    scrie(tr, [uman("nu asa"), asistent("bine")])
    assert blocheaza(stop(tr))
    scrie(tr, [asistent("refac"), uman("nu asa"), asistent("bine")], mod="a")
    stop(tr)                                                    # în pauza de 5 minute: în coadă, nu blocare
    s = stare()
    assert len(s["corecturi_umane"]) == 2 and [x["text"] for x in s["in_asteptare"]] == ["nu asa"]


def test_aceeasi_linie_recitita_dupa_o_stare_invalida_nu_se_numara_de_doua_ori(tr):
    scrie(tr, [uman("nu asa"), asistent("bine")])
    assert blocheaza(stop(tr))
    s = stare()
    s["prefix_hash"] = "altul"                                  # stare invalidă: se recitește tura curentă
    H.cale_stare(SID).write_text(json.dumps(s), encoding="utf-8")
    stop(tr)
    assert len(stare()["corecturi_umane"]) == 1 and stare()["in_asteptare"] == []


def test_corecturile_din_acelasi_stop_au_id_uri_diferite():
    """Paznicul global folosește corecturile una câte una, iar cele văzute în același Stop au același `t`."""
    ev = [("u", "puternic", "nu asa", "u:m1"), ("u", "puternic", "am mai zis", "u:m2")]
    s2, _ = H.decide(H.stare_goala(), ev, 1_000_000.0, "s")
    assert [c.get("id") for c in s2["corecturi_umane"]] == ["u:m1", "u:m2"]


def test_filtrul_superboris_se_incarca_o_singura_data(monkeypatch):
    """Fără origin.kind, rezerva încărca superboris_hook.py la fiecare mesaj (de ~90 de ori mai lent)."""
    incarcari = []
    real = H.importlib.util.spec_from_file_location
    monkeypatch.setattr(H.importlib.util, "spec_from_file_location",
                        lambda *a, **k: incarcari.append(a) or real(*a, **k))
    monkeypatch.setattr(H, "_CURATA", [], raising=False)
    fara = {k: v for k, v in uman("x").items() if k not in ("origin", "promptSource")}
    for i in range(30):
        assert H.mesaj_uman({**fara, "message": {"role": "user", "content": f"mesaj {i}"}}) == f"mesaj {i}"
    assert len(incarcari) <= 1
