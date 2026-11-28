"""Revizia zonei „echipa” din graf.py (stare, agenți, taburi), rularea superboris_revizie, 28.11.2026.

Fiecare `test_bug_*` reproduce un defect găsit la citire și pică pe b59dc61 printr-o aserție; testele fără prefix
sunt de control și trec și înainte, și după reparație.

Contract (pragurile și punctele fixate aici, peste ce spun docstring-urile):
- ora de reset se ia din cel mai nou mesaj de cotă de pe ecran (ultimul în ordinea rândurilor), ca `mesaj`;
- o oră de reset imposibilă („24:00”) nu ridică excepție: agentul e ocolit cu termenul implicit, în viitor;
- `incredere_codex` creează `config.toml` când folderul `~/.codex` există și fișierul lipsește; fără `~/.codex`
  (codex neinstalat) nu creează nimic;
- un rând de jurnal tăiat în mijlocul unui caracter UTF-8 nu oprește `log`: rândul nou se adaugă după el;
- o dată de reset („resets Nov 28 at 8am”) trecută de cel mult o săptămână e un mesaj vechi și nu mută termenul cu un
  an: termenul rămâne la cel mult 7 zile de acum, iar 29 februarie nu ridică excepție; o dată trecută de mai mult de
  o săptămână („resets Jan 2”, văzut pe 30 decembrie) e anul viitor, iar o dată viitoare se ia exact;
- `incredere_codex` lasă `~/.codex/config.toml` citibil de TOML pentru orice cale (`'` pe Windows, `"` și `\\` pe
  POSIX), cu cheia `str(dir).lower()` pe Windows și `str(dir)` pe POSIX; o cheie scrisă de codex în forma de azi
  (`[projects."<dir>"]` pe POSIX, `[projects.'<dir cu litere mici>']` pe Windows) e recunoscută, fișierul rămâne neschimbat.
"""
import datetime as dt
import json
import types

import pytest

import graf

AN = dt.date.today().year + 1   # date de reset în anul viitor: testele nu expiră
# mesajele de cotă se compun din bucăți: un agent care afișează acest fișier ar fi altfel marcat epuizat de
# detectorul runner-ului (G6, văzut pe viu în rularea superboris_revizie, 28.11.2026)
LIMITA = "You've hit your usage " + "limit."
ATINSA = "Usage limit " + "reached."
A = {"id": "a", "tip": "mecanic", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt", "critic": 0}


def rulare(m):
    m.scrie([A])
    return graf.Rulare(m.gfile, reia=False)


# ---------- Rulare.marcheaza_epuizat ----------
def test_bug_ora_de_reset_din_ultimul_mesaj_de_cota(m):
    """Pe ecran rămâne un mesaj de cotă mai vechi (sau text afișat de agent) deasupra celui nou: termenul trebuie
    citit din ultimul, același din care se salvează `mesaj`. Înainte: termenul era al primului mesaj."""
    R = rulare(m)
    ecran = (f"{LIMITA} Try again at Nov 29th, {AN} 11:34 AM.\n" + "lucru\n" * 20 +
             f"{LIMITA} Try again at Dec 2nd, {AN} 3:00 PM.\n")
    R.marcheaza_epuizat("slab", ecran)
    assert R.sa["slab"]["mesaj"].endswith(f"Dec 2nd, {AN} 3:00 PM.")
    assert R.sa["slab"]["epuizat_pana"] == f"{AN}-12-02T15:00:00"


def test_bug_ora_de_reset_din_ultimul_mesaj_ora_claude(m):
    """E1 pe ramura `ora`, mesaj claude („They reset at 2:48 AM”): termenul e al ultimului mesaj, nu al primului."""
    R = rulare(m)
    R.marcheaza_epuizat("slab", f"{LIMITA} They reset at 2:48 AM.\n" + "lucru\n" * 20 +
                        f"{LIMITA} They reset at 4:15 AM.\n")
    assert R.sa["slab"]["epuizat_pana"].endswith("T04:15:00")


def test_bug_ora_de_reset_din_ultimul_mesaj_ora_codex(m):
    """E1 pe ramura `ora`, mesaj codex („Try again at 9:35 PM”): termenul e al ultimului mesaj, nu al primului."""
    R = rulare(m)
    R.marcheaza_epuizat("slab", f"{LIMITA} Try again at 9:35 PM.\n" + "lucru\n" * 20 +
                        f"{LIMITA} Try again at 11:05 PM.\n")
    assert R.sa["slab"]["epuizat_pana"].endswith("T23:05:00")


def test_bug_ora_de_reset_din_ultimul_mesaj_zi_fara_data(m):
    """E1 pe ramura `zi` fără dată („resets 3am”): termenul e al ultimului mesaj, nu al primului."""
    R = rulare(m)
    R.marcheaza_epuizat("slab", f"{LIMITA} Your limit resets 3am.\n" + "lucru\n" * 20 +
                        f"{LIMITA} Your limit resets 5am.\n")
    assert R.sa["slab"]["epuizat_pana"].endswith("T05:00:00")


def test_bug_ora_de_reset_din_ultimul_mesaj_zi_cu_data(m):
    """E1 pe ramura `zi` cu dată („resets Nov 25 at 12pm”): termenul e data ultimului mesaj."""
    luni = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
    d1, d2 = (dt.date.today() + dt.timedelta(days=n) for n in (10, 20))   # în viitor, deci fără salt de an în plus
    R = rulare(m)
    R.marcheaza_epuizat("slab", f"{LIMITA} It resets {luni[d1.month - 1]} {d1.day} at 1pm.\n" +
                        "lucru\n" * 20 + f"{LIMITA} It resets {luni[d2.month - 1]} {d2.day} at 3pm.\n")
    assert R.sa["slab"]["epuizat_pana"] == f"{d2.isoformat()}T15:00:00"


def test_bug_ora_de_reset_24_00_nu_strica_nodul(m):
    """„resets at 24:00” e o oră pe care `datetime` n-o primește. Ramura datei absolute o prinde deja (ora 24);
    ramura orei simple ridica ValueError, deci executa cădea în loc să predea sarcina."""
    R = rulare(m)
    eroare = None
    try:
        R.marcheaza_epuizat("slab", f"{ATINSA} Your limit resets at 24:00.\n")
    except ValueError as e:
        eroare = e
    assert eroare is None, f"marcheaza_epuizat a ridicat {eroare!r}"
    assert dt.datetime.fromisoformat(R.sa["slab"]["epuizat_pana"]) > dt.datetime.now()


def test_ora_de_reset_valida_se_citeste_mai_departe(m):
    """Control: ora simplă validă e citită ca înainte."""
    R = rulare(m)
    R.marcheaza_epuizat("slab", f"{ATINSA} Your limit resets at 23:59.\n")
    assert R.sa["slab"]["epuizat_pana"].endswith("T23:59:00")


def ceas_fix(monkeypatch, acum):
    """Ceasul fix doar pentru graf: `graf.dt` devine un spațiu de nume cu `datetime.now()` fix; restul e real."""
    class Fix(dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(acum.year, acum.month, acum.day, acum.hour, acum.minute)
    monkeypatch.setattr(graf, "dt", types.SimpleNamespace(datetime=Fix, timedelta=dt.timedelta, date=dt.date))


def test_bug_data_de_reset_trecuta_nu_ocoleste_agentul_un_an(m, monkeypatch):
    """E5: un mesaj vechi „resets Nov 28 at 8am”, văzut pe 28 noiembrie la 17:00, ocolea agentul până în 2027;
    pe 29 februarie 2028, același mesaj ridica ValueError din `replace(year=2029)`. Fiecare caz pe alt agent,
    pentru că termenul cel mai lung câștigă."""
    R = rulare(m)
    for agent, acum, text in (("slab", dt.datetime(2026, 11, 28, 17), "It resets Nov 28 at 8am."),
                              ("slab2", dt.datetime(2028, 2, 29, 10), "It resets Feb 29 at 8am.")):
        ceas_fix(monkeypatch, acum)
        eroare = None
        try:
            R.marcheaza_epuizat(agent, f"{LIMITA} {text}\n")
        except ValueError as e:
            eroare = e
        assert eroare is None, f"marcheaza_epuizat a ridicat {eroare!r} la {acum}"
        pana = dt.datetime.fromisoformat(R.sa[agent]["epuizat_pana"])
        assert acum < pana <= acum + dt.timedelta(days=7), f"{text} la {acum} dă {pana}"


def test_data_de_reset_din_ianuarie_vazuta_in_decembrie_e_anul_viitor(m, monkeypatch):
    """Control E5: trecerea de an și o dată viitoare se citesc exact."""
    R = rulare(m)
    for agent, acum, text, asteptat in (
            ("slab", dt.datetime(2026, 12, 30, 10), "It resets Jan 2 at 8am.", "2027-01-02T08:00:00"),
            ("slab2", dt.datetime(2026, 11, 28, 17), "It resets Dec 2 at 8am.", "2026-12-02T08:00:00")):
        ceas_fix(monkeypatch, acum)
        R.marcheaza_epuizat(agent, f"{LIMITA} {text}\n")
        assert R.sa[agent]["epuizat_pana"] == asteptat


# ---------- Rulare.incredere_codex ----------
def test_bug_codex_fara_config_toml_primeste_folderul_de_incredere(m, tmp_path):
    """Codex instalat (~/.codex există), dar fără config.toml (încă n-a fost acceptat niciun folder): funcția ieșea
    tăcut, iar codex se oprea la „Trust this folder?” și pornirea pica, exact ce promite docstring-ul că previne."""
    tomllib = pytest.importorskip("tomllib")
    codex = tmp_path / "acasa" / ".codex"
    codex.mkdir(parents=True)
    R = rulare(m)
    R.incredere_codex()
    cfg = codex / "config.toml"
    assert cfg.is_file(), "config.toml n-a fost creat"
    cheie = str(R.dir).lower() if graf.WINDOWS else str(R.dir)
    assert tomllib.loads(cfg.read_text(encoding="utf-8"))["projects"][cheie] == {"trust_level": "trusted"}


def test_fara_codex_instalat_nu_se_creeaza_nimic(m, tmp_path):
    """Control: fără ~/.codex nu se scrie nimic în folderul de acasă."""
    R = rulare(m)
    R.incredere_codex()
    assert not (tmp_path / "acasa" / ".codex").exists()


# ---------- Rulare.log ----------
def test_bug_jurnal_rupt_in_mijlocul_unui_caracter(m):
    """`log` promite că „rândul rupt de o oprire bruscă rămâne rândul lui”. Tăiat în mijlocul unei diacritice
    (2 octeți în UTF-8), jurnalul nu se mai putea citi: UnicodeDecodeError la primul `log`, deci la orice eveniment."""
    R = rulare(m)
    f = m.gd / "log" / "evenimente.jsonl"
    rupt = '{"t": "x", "nod": "a", "ev": "motiv ă'.encode("utf-8")[:-1]
    f.write_bytes(rupt)
    eroare = None
    try:
        R.log("a", "dupa_oprire")
    except UnicodeDecodeError as e:
        eroare = e
    assert eroare is None, f"log a ridicat {eroare!r}"
    octeti = f.read_bytes()
    assert octeti.startswith(rupt + b"\n")                       # rândul rupt rămâne, pe rândul lui
    assert json.loads(octeti.split(b"\n")[1])["ev"] == "dupa_oprire"


def test_bug_cale_cu_apostrof_sau_ghilimele_nu_strica_config_toml(m, tmp_path, monkeypatch):
    """E6: cheia TOML nu era escapată. Pe Windows (șir literal) un `'` în cale, pe POSIX un `"` sau `\\`, dădeau un
    ~/.codex/config.toml pe care TOML nu-l mai putea citi, deci codex nu mai pornea în niciun proiect."""
    tomllib = pytest.importorskip("tomllib")
    cfg = tmp_path / "acasa" / ".codex" / "config.toml"
    cfg.parent.mkdir(parents=True)
    R = rulare(m)
    for windows, nume in ((True, "John's proiect"), (False, 'a"b'), (False, "a\\q")):
        cfg.write_text('model = "x"\n', encoding="utf-8")
        monkeypatch.setattr(graf, "WINDOWS", windows)
        R.dir = tmp_path / nume
        R.dir.mkdir(exist_ok=True)
        R.incredere_codex()
        R.incredere_codex()
        try:
            d = tomllib.loads(cfg.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as e:
            d = None
            eroare = e
        assert d is not None, f"config.toml stricat pentru {nume!r} (WINDOWS={windows}): {eroare}"
        cheie = str(R.dir).lower() if windows else str(R.dir)
        assert d["model"] == "x"
        assert d["projects"][cheie] == {"trust_level": "trusted"}


def test_cheia_scrisa_de_codex_e_recunoscuta(m, tmp_path, monkeypatch):
    """Control E6: pentru o cale obișnuită, cheia în forma în care o scrie codex azi e recunoscută și fișierul
    rămâne neschimbat (fără tabel dublat)."""
    cfg = tmp_path / "acasa" / ".codex" / "config.toml"
    cfg.parent.mkdir(parents=True)
    R = rulare(m)
    R.dir = tmp_path / "proiect"
    for windows, cheie in ((False, f'[projects."{R.dir}"]'), (True, f"[projects.'{str(R.dir).lower()}']")):
        text = f'model = "x"\n\n{cheie}\ntrust_level = "trusted"\n'
        cfg.write_text(text, encoding="utf-8")
        monkeypatch.setattr(graf, "WINDOWS", windows)
        R.incredere_codex()
        assert cfg.read_text(encoding="utf-8") == text
