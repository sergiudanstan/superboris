"""Detectorul de date personale (CNP, IBAN, email, telefon) pe textul care pleacă spre agenți: analiza, run, auto."""
import pytest

import graf

A = {"id": "a", "tip": "cod", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt"}


def cnp(baza="180010112345"):
    """CNP de test: 12 cifre inventate + cifra de control calculată aici."""
    c = sum(int(x) * int(p) for x, p in zip(baza, "279146358279")) % 11
    return baza + str(1 if c == 10 else c)


def iban(banca="TEST", cont="1234567890123456"):
    """IBAN românesc de test, cu cifrele de control mod-97 calculate aici."""
    rest = int((banca + cont + "RO00").translate({ord(c): str(ord(c) - 55) for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"})) % 97
    return f"RO{98 - rest:02d}{banca}{cont}"


CNP, IBAN = cnp(), iban()
CNP_GRESIT = CNP[:-1] + str((int(CNP[-1]) + 1) % 10)
IBAN_GRESIT = IBAN[:2] + f"{(int(IBAN[2:4]) % 98) + 1:02d}" + IBAN[4:]


def tipuri(text):
    return [t for t, _ in graf.date_personale(text)]


def test_cnp_valid_prins_si_mascat():
    (tip, masca), = graf.date_personale(f"Clientul are CNP {CNP}.")
    assert tip == "CNP" and masca == CNP[:2] + "…" and CNP not in masca


def test_cnp_cu_control_gresit_nu_e_prins():
    assert tipuri(f"număr de serie {CNP_GRESIT}") == []


def test_iban_valid_prins_si_cu_spatii():
    assert tipuri(f"cont {IBAN}") == ["IBAN"]
    assert tipuri("cont " + " ".join(IBAN[i:i + 4] for i in range(0, len(IBAN), 4))) == ["IBAN"]


def test_iban_cu_control_gresit_nu_e_prins():
    assert tipuri(f"cont {IBAN_GRESIT}") == []


def test_email_prins():
    assert tipuri("scrie la ion.popescu@exemplu.ro azi") == ["email"]


@pytest.mark.parametrize("tel", ["0721 234 567", "0721.234.567", "0721234567", "+40 721 234 567", "0040721234567",
                                 "+40721-234-567"])
def test_telefon_romanesc_prins(tel):
    assert tipuri(f"sună la {tel}.") == ["telefon"]


def test_text_fara_date_personale_trece():
    text = ("Fă un modul care adună numere, versiunea 1.2.3, data 2026-11-27, 4096 de octeți, "
            "id 1234567890123, port 8080, utilizator@gazda fără domeniu.")
    assert graf.date_personale(text) == []


# ---------- punctele de intrare ----------
def test_analiza_refuza_date_personale_in_sarcina(m):
    m.scrie([], sarcina=f"Verifică clientul cu CNP {CNP}")
    cod = m.cli("analiza", m.gfile)
    assert cod not in (0, 2, None) and "CNP" in cod and CNP not in cod and "permite_date_personale" in cod
    assert not m.fals.prompturi and not (m.gd / "analiza" / "graf.yaml").exists()


def test_analiza_refuza_date_personale_in_context(m):
    m.scrie([], sarcina="Fă ceva.", context="Contact: ion.popescu@exemplu.ro")
    cod = m.cli("analiza", m.gfile)
    assert cod not in (0, 2, None) and "email" in cod and "ion.popescu@exemplu.ro" not in cod
    assert not m.fals.prompturi


def test_run_refuza_date_personale_in_sarcina_si_in_context(m):
    for camp in ("sarcina", "context"):
        m.scrie([A], **{"sarcina": "Fă a.txt.", "context": "Fără nimic.", camp: f"cont {IBAN}"})
        cod = m.cli("run", m.gfile)
        assert cod not in (0, 2, 3, None) and "IBAN" in cod and IBAN not in cod
        assert not m.fals.prompturi


def test_resume_refuza_la_fel(m):
    m.scrie([A], sarcina="telefon 0721 234 567")
    cod = m.cli("resume", m.gfile)
    assert cod not in (0, 2, 3, None) and "telefon" in cod and not m.fals.prompturi


def test_auto_refuza_inainte_sa_scrie_graful(m, tmp_path):
    cod = m.cli("auto", "Scrie lui ion@exemplu.ro", tmp_path / "proiect", "--fara-aprobare")
    assert cod not in (0, None) and "email" in cod
    assert not (tmp_path / "proiect" / "_graf" / "graf.yaml").exists()


def test_permite_date_personale_ocoleste_run_si_analiza(m):
    m.scrie([A], sarcina="Fă a.txt, contact public: contact@exemplu.ro", permite_date_personale=True)
    assert m.cli("run", m.gfile) == 0
    assert m.fals.prompturi
    m.scrie([], sarcina="Contact public: contact@exemplu.ro", permite_date_personale=True)
    assert m.cli("analiza", m.gfile) in (0, 2)
    g = (m.gd / "analiza" / "graf.yaml").read_text(encoding="utf-8")
    assert "permite_date_personale: true" in g   # rularea analizei nu refuză textul a doua oară


def test_auto_cu_flag_ocoleste(m, tmp_path, monkeypatch):
    monkeypatch.setattr(graf.Rulare, "run", lambda self: 0)
    assert m.cli("auto", "Scrie lui ion@exemplu.ro", tmp_path / "proiect", "--fara-aprobare",
                 "--permite-date-personale") == 0
    assert "permite_date_personale: true" in (tmp_path / "proiect" / "_graf" / "graf.yaml").read_text(encoding="utf-8")


# ---------- revizia PR #50: fals pozitive și opțiunea ----------
@pytest.mark.parametrize("text", [
    "ședința e pe 03.12.2026 10:00 CET", "termen 08.12.2026 09", "pe 03/12/2026 10:00", "la 03-12-2026 1234 de lei",
    "id 0722123456789 în log", "serie 07221234567 8", "pe 03.12.2026 0722"])
def test_data_sau_cifre_lipite_nu_sunt_telefon(text):
    assert "telefon" not in tipuri(text)


@pytest.mark.parametrize("tel", ["0722 123 456", "+40 722 123 456", "0264.123.456", "0040722123456"])
def test_telefon_real_prins_si_langa_o_data(tel):
    assert tipuri(f"sună la {tel}.") == ["telefon"]
    assert tipuri(f"pe 03.12.2026 10:00 sună la {tel}, mulțumesc") == ["telefon"]


@pytest.mark.parametrize("text", [
    "clone git@github.com:org/repo.git", "remote user@host:cale/repo", "versiunea foo@2.0.beta", "pachet@1.2.3",
    "x@v2.0.1", "adresa git@github.com", "a@b.c1"])
def test_ssh_versiuni_si_git_nu_sunt_email(text):
    assert tipuri(text) == []


def test_email_real_prins_si_cu_doua_puncte_dupa():
    assert tipuri("scrie la ion.popescu@exemplu.ro: mulțumesc") == ["email"]
    assert tipuri("Contact: ion.popescu@mail.exemplu.ro.") == ["email"]


@pytest.mark.parametrize("baza", [
    "180131112345",   # luna 13
    "180000112345",   # luna 00
    "180013212345",   # ziua 32
    "180023012345",   # 30 februarie
    "180043112345",   # 31 aprilie
    "180010199123",   # județ 99
    "180010100123",   # județ 00
    "180010149123", "180010150123", "180010153123"])   # județe 49, 50, 53
def test_cnp_cu_control_bun_dar_data_sau_judet_invalide_nu_e_prins(baza):
    assert tipuri(f"nr {cnp(baza)}") == []


@pytest.mark.parametrize("baza", [
    "180010112345", "180022912345",   # 29 februarie 1980 (an bisect)
    "180010101123", "180010146123", "180010147123", "180010148123", "180010151123", "180010152123",
    "512031512345",                   # S=5 (născut 2000+)
    "912010112345"])                  # S=9 (străin cu CNP)
def test_cnp_real_prins(baza):
    assert tipuri(f"nr {cnp(baza)}") == ["CNP"]


def test_cnp_februarie_29_nebisect_nu_e_prins():
    assert tipuri(f"nr {cnp('185022912345')}") == []   # 1985 nu e an bisect


def test_fals_pozitive_cnp_pe_10000_de_timestamp_uri_in_ms_sub_1_la_suta():
    ts = [1_700_000_000_000 + k * 7_919_003 for k in range(10_000)]
    prinse = sum(1 for t in ts if tipuri(str(t)) == ["CNP"])
    assert prinse < 100, f"{prinse} din 10000 prinse"


@pytest.mark.parametrize("valoare", ["false", "true", "da", 1, 0, None])
def test_permite_date_personale_nebool_e_refuzat(m, valoare):
    m.scrie([A], sarcina="Fă a.txt.", permite_date_personale=valoare)
    with pytest.raises(ValueError, match="permite_date_personale"):
        graf.Rulare(m.gfile, descopera=False)


def test_permite_date_personale_nebool_e_refuzat_si_la_analiza(m):
    m.scrie([], sarcina="Fă ceva.", permite_date_personale="false")
    cod = m.cli("analiza", m.gfile)
    assert cod not in (0, 2, None) and "permite_date_personale" in str(cod)


def test_run_refuza_date_personale_din_brief_si_numeste_nodul(m):
    b = dict(A, id="b", iesiri=["b.txt"], verificare="test -f b.txt", brief="Scrie lui ion.popescu@exemplu.ro.")
    m.scrie([A, b], sarcina="Fă a.txt.")
    cod = m.cli("run", m.gfile)
    assert cod not in (0, 2, 3, None) and "email" in cod and "`b`" in cod and "ion.popescu@exemplu.ro" not in cod
    assert not m.fals.prompturi


def test_brief_cu_date_personale_trece_cu_permite(m):
    b = dict(A, brief="Contact public: contact@exemplu.ro.")
    m.scrie([b], sarcina="Fă a.txt.", permite_date_personale=True)
    assert m.cli("run", m.gfile) == 0 and m.fals.prompturi


def iban_cu_control(cd, banca="TEST"):
    """IBAN RO cu exact cifrele de control `cd` și restul mod 97 egal cu 1 (căutare pe conturi: ~3/97 le au pentru 00, 01, 02)."""
    for n in range(100000):
        cont = f"{n:016d}"
        v = int((banca + cont + "RO" + cd).translate({ord(c): str(ord(c) - 55) for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"}))
        if v % 97 == 1:
            return f"RO{cd}{banca}{cont}"
    raise AssertionError(cd)


def test_iban_cu_litere_mici_sau_mixte_e_prins():
    for forma in (IBAN.lower(), IBAN[:2].lower() + IBAN[2:], IBAN[:2] + IBAN[2:].lower()):
        assert tipuri(f"cont {forma}") == ["IBAN"], forma
        assert tipuri("cont " + " ".join(forma[i:i + 4] for i in range(0, len(forma), 4))) == ["IBAN"], forma
    assert graf.iban_valid(IBAN.lower()) and graf.iban_valid(IBAN.swapcase())


def test_iban_cu_litere_mici_si_control_gresit_nu_e_prins():
    assert tipuri(f"cont {IBAN_GRESIT.lower()}") == []


@pytest.mark.parametrize("cd", ["00", "01", "99"])
def test_iban_cu_control_in_afara_lui_02_98_nu_e_valid(cd):
    """ISO 13616: cifrele de control sunt 02-98, chiar dacă restul mod 97 iese 1."""
    ib = iban_cu_control(cd)
    assert not graf.iban_valid(ib)
    assert tipuri(f"cont {ib}") == []


@pytest.mark.parametrize("cd", ["02", "97", "98"])
def test_iban_cu_control_la_marginile_02_98_e_valid(cd):
    ib = iban_cu_control(cd)
    assert graf.iban_valid(ib)
    assert tipuri(f"cont {ib}") == ["IBAN"]


# IBAN-uri de exemplu din registrul SWIFT (publice, nu sunt ale unei persoane); MT are litere în BBAN
IBAN_REALE = ["RO49AAAA1B31007593840000", "DE89370400440532013000", "FR1420041010050500013M02606",
              "GB29NWBK60161331926819", "IT60X0542811101000000123456", "NL91ABNA0417164300",
              "CH9300762011623852957", "MT84MALT011000012345MTLCAST001S"]


@pytest.mark.parametrize("ib", IBAN_REALE)
def test_iban_real_din_registru_e_prins_si_cu_litere_mici_si_grupat(ib):
    for forma in (ib, ib.lower(), ib[:2].lower() + ib[2:]):
        assert graf.iban_valid(forma), forma
        assert tipuri(f"cont {forma}") == ["IBAN"], forma
        grupat = " ".join(forma[i:i + 4] for i in range(0, len(forma), 4))
        assert tipuri(f"cont {grupat}") == ["IBAN"], grupat


def test_identificator_hex_in_litere_mici_nu_e_iban():
    """`aa057164c7712f97b` (din tests/test_hook.py) are mod 97 egal cu 1, dar `AA` nu e cod de țară IBAN."""
    assert int("".join(str(int(x, 36)) for x in "aa057164c7712f97b"[4:] + "aa057164c7712f97b"[:4])) % 97 == 1
    assert tipuri("commit aa057164c7712f97b") == []
    assert not graf.iban_valid("aa057164c7712f97b")


def test_cod_de_tara_necunoscut_nu_e_iban():
    ib = "ZZ" + IBAN[2:]  # lungime bună pentru RO, restul mod 97 recalculat mai jos
    ib = iban_cu_control("98", banca="TEST").replace("RO", "ZZ")
    cd = 98 - int((ib[4:] + "ZZ00").translate({ord(c): str(ord(c) - 55) for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"})) % 97
    ib = f"ZZ{cd:02d}{ib[4:]}"
    assert int("".join(str(int(x, 36)) for x in ib[4:] + ib[:4])) % 97 == 1
    assert not graf.iban_valid(ib) and tipuri(f"cont {ib}") == []


@pytest.mark.parametrize("cont", [15, 17, 14, 18])
def test_iban_ro_cu_lungime_gresita_nu_e_iban(cont):
    """RO are 24 de caractere; 23, 25 etc. cu mod 97 corect sunt refuzate (tabelul țară -> lungime se aplică tuturor)."""
    ib = iban("TEST", "1" * cont)
    assert len(ib) == 8 + cont and int("".join(str(int(x, 36)) for x in ib[4:] + ib[:4])) % 97 == 1
    assert not graf.iban_valid(ib) and tipuri(f"cont {ib}") == []
    assert tipuri(f"cont {ib.lower()}") == []


def test_tabelul_de_lungimi_are_89_de_tari_si_valorile_cunoscute():
    t = graf.DP_IBAN_LUNGIMI
    assert len(t) == 89 and all(15 <= n <= 33 for n in t.values())
    assert (t["RO"], t["DE"], t["FR"], t["GB"], t["IT"], t["NL"], t["CH"], t["MT"], t["NO"], t["RU"]) == \
        (24, 22, 27, 22, 27, 18, 21, 31, 15, 33)


# ---------- revizia 2 independentă: ocoliri ale detectorului ----------
@pytest.mark.parametrize("tel", [
    "0722.12.34.56", "0722-12-34-56",             # grupe de câte două cifre: nu sunt dată
    "0722/123456", "(0722) 123 456", "+40 (0)722123456", "+40(0)722 123 456",
    "0722 123 456", "0722 123 456", "0722 123 456",   # NBSP, NNBSP, thin space
    "0722‑123‑456", "0722–123–456",                              # cratime Unicode
    "０７２２１２３４５６",                  # cifre pe lățime completă
    "0722123456-0733123456",                      # două numere lipite
    "0722123456/7"])                              # interior/variantă: numărul de 10 cifre rămâne
def test_telefon_ocolit_prins(tel):
    assert tipuri(f"sună la {tel}.") == ["telefon"], tel


@pytest.mark.parametrize("text", [
    "0722123456-2026", "0722123456/2026", "0722123456.5", "0722123456-12-2026", "factura 0722123456/12.2026",
    "03.12.2026 10:00 și 04.12.12 11", "mâine 08.12.2026 09"])
def test_numar_lipit_de_an_sau_data_nu_e_telefon(text):
    assert "telefon" not in tipuri(text), text


def test_textul_dat_agentilor_nu_e_modificat_de_normalizare():
    text = "tel 0722 123 456"
    graf.date_personale(text)
    assert text == "tel 0722 123 456"


@pytest.mark.parametrize("forma", [
    "{0} {1} {2}", "{0}-{1}-{2}", "{0}- {1}- {2}", "{0} - {1} - {2}",
    "{3} {4} {5} {6} {7} {8} {9}", "{3}-{4}-{5}-{6}-{7}-{8}-{9}"])
def test_cnp_cu_separatori_prins(forma):
    c = cnp("180010122114")
    parti = [c[0], c[1:7], c[7:], c[0], c[1:3], c[3:5], c[5:7], c[7:9], c[9:12], c[12]]
    # {3}..{9}: S AA LL ZZ JJ NNN C
    text = forma.format(*parti)
    assert tipuri(f"nr {text} în fișă") == ["CNP"], text


@pytest.mark.parametrize("text", [
    "1 800101 221145", "1-800101-221145",                    # control greșit
    "1 801301 221144", "1-800132-221144", "1 800101 991144",   # luna 13, ziua 32, județ 99
    "1 800101-221144", "1-800101 221144",                      # separatori diferiți
    "1  800101  221144", "18 00101 221144", "1 8001 01 221144",  # grupări neobișnuite
    "1_800101_221144", "1.800101.221144"])
def test_cnp_cu_separatori_nevalid_sau_neobisnuit_nu_e_prins(text):
    assert "CNP" not in tipuri(f"nr {text}"), text


@pytest.mark.parametrize("email", ["ion@exämple.ro", "ion@münchen.de", "ion@exämple.рф", "ion@例え.jp", "ion@mail.exämple.ro",
                                   "ion.popescu@universität.at"])
def test_email_cu_domeniu_idn_prins(email):
    assert tipuri(f"scrie la {email} azi") == ["email"], email


@pytest.mark.parametrize("text", ["x@é.2", "foo@2.0.beta", "user@host:cale", "git@exämple.ro", "pachet@1.2.3"])
def test_email_idn_nu_aduce_fals_pozitive(text):
    assert "email" not in tipuri(text), text


# ---------- revizia finală: timp liniar, secrete, IBAN cu cratime ----------
def _rep(unit, n):
    return (unit * (n // len(unit) + 1))[:n]


def _adversariale(n):
    return {
        "token": "a" * n, "cifre": "1" * n, "email_a@": _rep("a@", n), "email_puncte": _rep("a.", n) + "@x",
        "email_lung": "a" * (n // 2) + "@" + "b" * (n // 2 - 4) + ".ro", "email_etichete": "a@" + _rep("b.", n),
        "email_domeniu": "a@" + "b" * n, "tel_0722": _rep("0722 ", n), "tel_cratime": _rep("0722-", n),
        "tel_spatii": "0722" + " " * n, "cratime_1": _rep("1-", n), "spatiu_1": _rep("1 ", n),
        "base64": __import__("base64").b64encode(bytes(range(256)) * (n // 256 + 1)).decode()[:n],
        "date": _rep("12.12.12 ", n), "date_prefix": _rep("0722.12.12 ", n), "date_slash": _rep("1/1/1/", n),
        "iban": _rep("RO49 AAAA ", n), "iban_cratime": _rep("RO-49-AAAA-", n), "litere_cifre": _rep("AB12", n),
        "cnp_grupat": _rep("1 800101 ", n), "paranteze": _rep("(0", n), "prefixe": _rep("+40 ", n),
        "unicode": _rep("ă ٣", n), "puncte": "." * n, "cratime": "-" * n,
        "secret_sk": _rep("sk-", n), "secret_begin": _rep("-----BEGIN ", n), "secret_parola": _rep("password ", n),
        "secret_ghp": _rep("ghp_", n)}


@pytest.mark.parametrize("nume", list(_adversariale(1000)))
def test_detectorul_e_liniar_pe_intrari_adversariale(nume):
    """Garda rulează pe sarcină, context și fiecare brief (sub `self.lock` la `adauga_graf_nou`): un text de câteva zeci
    de KB nu are voie să o blocheze. Înainte, email-ul și `_fara_date` erau pătratice (40 KB = 30 s)."""
    import time
    text = _adversariale(100_000)[nume]
    t0 = time.perf_counter()
    graf.refuz_date_personale(text, "t")
    assert time.perf_counter() - t0 < 1.0, nume


def test_adresele_nu_se_ascund_in_spatele_unui_prefix_lung():
    assert tipuri("a" * 500 + "ion@exemplu.ro") == ["email"]
    assert tipuri("x" * 100_000 + " ion@exemplu.ro " + "y" * 100_000) == ["email"]


@pytest.mark.parametrize("forma", [
    "{cc}{cd}-{g}", "{cc}-{cd}-{g}", "{cc} {cd} {g}", "{cc} {cd}-{g}"])
def test_iban_cu_cratime_sau_spatiu_dupa_cod_prins(forma):
    grupe = {"-": "-".join(IBAN[4 + i:8 + i] for i in range(0, len(IBAN) - 4, 4)),
             " ": " ".join(IBAN[4 + i:8 + i] for i in range(0, len(IBAN) - 4, 4))}
    sep = "-" if forma.endswith("-{g}") else " "
    text = forma.format(cc=IBAN[:2], cd=IBAN[2:4], g=grupe[sep])
    for t in (text, text.lower()):
        assert tipuri(f"cont {t} azi") == ["IBAN"], t


def test_iban_cu_cratime_si_control_gresit_nu_e_prins():
    gresit = IBAN_GRESIT
    assert tipuri("cont " + "-".join(gresit[i:i + 4] for i in range(0, len(gresit), 4))) == []
    assert tipuri(f"cont {gresit[:2]} {gresit[2:4]} {gresit[4:8]} {gresit[8:12]} {gresit[12:16]} {gresit[16:20]}") == []


SK = "sk-" + "ant-api03-" + "Ab1Cd2Ef3G" * 3   # compus aici, ca fișierul să nu arate a secret


@pytest.mark.parametrize("permite", [False, True])
@pytest.mark.parametrize("camp", ["sarcina", "context"])
@pytest.mark.parametrize("cmd", ["run", "resume"])
def test_run_si_resume_refuza_secrete_in_sarcina_si_context_chiar_cu_permite(m, cmd, camp, permite):
    m.scrie([A], **{"sarcina": "Fă a.txt.", "context": "Fără nimic.", camp: f"cheia mea {SK}",
                    "permite_date_personale": permite})
    cod = m.cli(cmd, m.gfile)
    assert cod not in (0, 2, 3, None) and "cheie" in cod and SK not in cod and "nu acoperă secretele" in cod
    assert not m.fals.prompturi


@pytest.mark.parametrize("permite", [False, True])
def test_run_refuza_secret_din_brief_chiar_cu_permite(m, permite):
    b = dict(A, id="b", iesiri=["b.txt"], verificare="test -f b.txt", brief=f"Folosește {SK} la apel.")
    m.scrie([A, b], sarcina="Fă a.txt.", permite_date_personale=permite)
    cod = m.cli("run", m.gfile)
    assert cod not in (0, 2, 3, None) and "`b`" in cod and SK not in cod
    assert not m.fals.prompturi


@pytest.mark.parametrize("flag", [[], ["--permite-date-personale"]])
def test_auto_refuza_secret_inainte_sa_scrie_graful(m, tmp_path, flag):
    cod = m.cli("auto", f"Apelează API-ul cu {SK}", tmp_path / "proiect", "--fara-aprobare", *flag)
    assert cod not in (0, None) and "cheie" in cod and SK not in cod
    assert not (tmp_path / "proiect" / "_graf" / "graf.yaml").exists()


@pytest.mark.parametrize("permite", [False, True])
def test_brief_adus_de_meta_cu_secret_e_refuzat_chiar_cu_permite(m, permite):
    m.scrie([A], permite_date_personale=permite)
    R = graf.Rulare(m.gfile, descopera=False)
    with pytest.raises(ValueError, match="cheie, parolă sau token"):
        R.verifica_campuri_meta("adauga", {"brief": f"cheia {SK}"}, "x")
    assert R.verifica_campuri_meta("adauga", {"brief": "nimic secret"}, "x") is None


def test_mesajul_de_refuz_spune_cum_se_ocolesc_datele_personale_dar_nu_secretele():
    msg = graf.refuz_date_personale("sună la 0722 123 456", "run")
    assert "telefon" in msg and "permite_date_personale: true" in msg and "--permite-date-personale" in msg
    assert graf.refuz_date_personale("sună la 0722 123 456", "run", permite=True) is None
    assert graf.refuz_date_personale(f"cheie {SK}", "run", permite=True) is not None


def test_hash_de_provenienta_nu_se_confunda_cu_telefonul():
    text = "provenienta:\n  jurnal: " + "0312345678" + "ab" * 27
    assert "telefon" not in tipuri(text)
    assert "telefon" in tipuri("jurnal: 0312345678")


# sha256(str(k)) reale care, scrise în text (nu în `jurnal:`), treceau drept telefon și CNP valid
HASH_TEL = "0258177156a9969969739bb1fd01f8fa55490e292db9888db4517cc9ea742f7e"
HASH_CNP = "a0eccd16d37ee6033c6f1090518264167f29a2f8430b7409314025d3f97cae88"


@pytest.mark.parametrize("text", [f"commit {HASH_TEL} ok", f"sha256={HASH_CNP}", f'{{"h": "{HASH_CNP}"}}',
                                  f"jurnal: {HASH_CNP}", f"md5 {HASH_TEL[:32]}"])
def test_hash_hex_complet_nu_e_date_personale_nicaieri(text):
    assert not tipuri(text), text


def test_hash_hex_nu_ascunde_telefonul_sau_cnp_de_langa_el():
    assert sorted(tipuri(f"{HASH_TEL} sună la 0722 123 456 / CNP 1960101123456 {HASH_CNP}")) == ["CNP", "telefon"]


@pytest.mark.parametrize("prefix", ["0x", "id_", "sha_"])
def test_hash_hex_cu_prefix_lipit_nu_e_date_personale(prefix):
    assert not tipuri(prefix + HASH_TEL) and not tipuri(prefix + HASH_CNP)


@pytest.mark.parametrize("separator", ["​", "­", "‍"])
@pytest.mark.parametrize("valoare,tip", [("0722123456", "telefon"), ("1960101123456", "CNP")])
def test_date_separate_de_hex_prin_caracter_invizibil_raman_prinse(separator, valoare, tip):
    """Revizia Codex a lui 0.8.2: normalizarea scotea caracterul invizibil înainte de ștergerea hash-urilor, deci
    telefonul sau CNP-ul se lipea de literele hex și dispărea odată cu „hash-ul”. Hash-urile se șterg din textul brut."""
    assert tip in tipuri(f"x {valoare}{separator}{'a' * 32} y"), (valoare, separator)


def test_numar_cu_an_lipit_de_hex_ramane_ca_inainte_de_0_8_2():
    """`0722123456/2026` nu e telefon (an după bară); cu un rest hex lipit de an, 0.8.2 ștergea „2026…” ca hash și
    raporta telefonul. Un hash care începe cu cifră după `cifră/` sau `cifră-` continuă numărul, nu e token separat."""
    assert "telefon" not in tipuri("0722123456/2026")
    assert "telefon" not in tipuri("0722123456/2026" + "a" * 32)
    assert "telefon" not in tipuri("0722123456-2026" + "b" * 40)
