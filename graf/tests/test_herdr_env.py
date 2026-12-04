"""Runner-ul respectă skill-ul oficial herdr (~/.claude/skills/herdr/SKILL.md): orice control herdr începe cu
HERDR_ENV=1 și se oprește în afara unui panou herdr, taburile de fundal se deschid cu --no-focus, iar fără
spațiul de lucru (rulare.workspace / HERDR_WORKSPACE_ID) nu se alege tăcut un workspace străin."""
import pytest

A = {"id": "a", "tip": "mecanic", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt"}


def tab_create(m):
    return [a for a in m.fals.apeluri if a[:2] == ("tab", "create")]


def test_in_afara_herdr_runner_ul_nu_porneste(m, monkeypatch):
    monkeypatch.delenv("HERDR_ENV", raising=False)
    m.scrie([A])
    with pytest.raises(SystemExit, match="herdr"):
        m.run()
    assert not tab_create(m)


def test_fara_spatiu_de_lucru_nu_se_alege_w16(m, monkeypatch):
    monkeypatch.setenv("HERDR_ENV", "1")
    monkeypatch.delenv("HERDR_WORKSPACE_ID", raising=False)
    m.scrie([A])
    with pytest.raises(SystemExit, match="HERDR_WORKSPACE_ID"):
        m.run()
    assert not tab_create(m)


def test_taburile_se_deschid_fara_focus(m):
    m.scrie([A])
    assert m.run() == 0
    create = tab_create(m)
    assert create and all("--no-focus" in a for a in create)


def contine_fisiere(radacina):
    return {p.relative_to(radacina): p.read_bytes() if p.is_file() else None
            for p in radacina.rglob("*")}


@pytest.mark.parametrize("cmd", ("run", "resume"))
@pytest.mark.parametrize("lipseste,mesaj", (("HERDR_ENV", "panou herdr"),
                                           ("HERDR_WORKSPACE_ID", "spațiul herdr")))
def test_cli_refuzul_pornirii_lasa_folderul_intact(m, monkeypatch, cmd, lipseste, mesaj):
    import graf

    m.scrie([A])
    # Un run nou ar arhiva fragmentele și mesajele, un resume ar șterge copia de lucru.
    for nume in ("graf_nou/vechi.yaml", "mesaje.jsonl", "wt/lucru.txt"):
        f = m.gfile.parent / nume
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("de păstrat", encoding="utf-8")
    initial = contine_fisiere(m.gfile.parent)
    monkeypatch.delenv(lipseste)
    with pytest.raises(SystemExit, match=mesaj):
        graf.main([cmd, str(m.gfile)])
    assert contine_fisiere(m.gfile.parent) == initial
    assert not tab_create(m)


@pytest.mark.parametrize("cmd", ("valideaza", "run", "resume"))
@pytest.mark.parametrize("cheie,valoare", (("sandbox", "typo"), ("verificare_obligatorie", "true"),
                                          ("observare", "http"), ("max_taburi", 0)))
def test_toate_intrarile_cli_refuza_aceeasi_configuratie_invalida(m, cmd, cheie, valoare):
    import graf

    m.scrie([A], **{cheie: valoare})
    initial = contine_fisiere(m.gfile.parent)
    with pytest.raises(SystemExit, match=rf"INVALID: rulare\.{cheie}:"):
        graf.main([cmd, str(m.gfile)])
    assert contine_fisiere(m.gfile.parent) == initial
