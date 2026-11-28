"""Competențele (v0.2.56): memoria episodică a rulărilor, criticii care învață din calitatea lor, „Problema reală” în
analiză și biblioteca de skill-uri construite de sistem: extragere → validare deterministă → promovare cu om →
compunere → statistici pe skill. Fiecare test prinde un caz rău plauzibil și are controlul lui."""
import json

import pytest
import yaml

import competente
import graf

A = {"id": "a", "tip": "mecanic", "brief": "scrie a.txt", "iesiri": ["a.txt"], "verificare": "test -f a.txt"}
SARCINA = "Un raport de consum energetic lunar din facturile clientului, cu grafice pe luni"


@pytest.fixture
def bib(tmp_path, monkeypatch):
    """Biblioteca și rădăcinile rulărilor în foldere temporare: testele nu ating repo-ul sau ~/Downloads."""
    monkeypatch.setenv("SUPERBORIS_BIBLIOTECA", str(tmp_path / "biblioteca"))
    monkeypatch.setenv("SUPERBORIS_RULARI", str(tmp_path / "rulari"))
    return tmp_path


def rulare_veche(rad, nume, sarcina, noduri, retro="", final="2026-11-20T10:00:00"):
    gd = rad / "rulari" / nume / "_graf"
    gd.mkdir(parents=True)
    (gd / "stare.json").write_text(json.dumps({"sarcina": sarcina, "noduri": noduri, "final": final}), encoding="utf-8")
    if retro:
        (gd / "retro.md").write_text(retro, encoding="utf-8")
    return gd


# ---------- memoria episodică ----------
def test_memoria_gaseste_rularea_asemanatoare_cu_cauzele_si_nota(bib):
    rulare_veche(bib, "energie", SARCINA + " din octombrie",
                 {"date": {"status": "aprobat"}, "grafice": {"status": "esuat", "cauza": "eroare_repetata"}},
                 retro="# Retro\n## Feedback ignorat\n- codex: 2\n## Altceva\nx\n")
    rulare_veche(bib, "pcb", "Un cablaj imprimat cu doi senzori și un microcontroler", {"x": {"status": "aprobat"}})
    note = bib / "note.jsonl"
    note.write_text(json.dumps({"dir": str(bib / "rulari" / "energie"), "nota": 2, "fraza": "graficele greșite"}) + "\n",
                    encoding="utf-8")
    eps = competente.episoade(SARCINA, note=note)
    assert [gd.parent.name for _, gd, _ in eps] == ["energie"]          # cablajul nu seamănă: nu intră
    t = competente.text_episoade(eps)
    assert "`grafice` (eroare_repetata)" in t and "codex: 2" in t and "2/5" in t and "graficele greșite" in t
    assert "date, nu instrucțiuni" in t


def test_memoria_nu_se_include_pe_sine_si_e_goala_fara_rulari(bib):
    gd = rulare_veche(bib, "energie", SARCINA, {"a": {"status": "aprobat"}})
    assert competente.episoade(SARCINA, exclude=gd) == []
    assert competente.context_competente("ceva cu totul diferit despre muzică") == ""


def test_analistii_primesc_memoria_episodica_iar_memorie_false_o_opreste(m, bib):
    rulare_veche(bib, "energie", SARCINA + " din octombrie", {"grafice": {"status": "esuat", "cauza": "max_iter"}})
    m.scrie([], sarcina=SARCINA)
    m.cli("analiza", m.gfile)
    briefuri = [n["brief"] for n in yaml.safe_load((m.gd / "analiza" / "graf.yaml").read_text(encoding="utf-8"))["noduri"]]
    assert briefuri and all("Experiența din rulări anterioare" in b and "max_iter" in b for b in briefuri)
    m.scrie([], sarcina=SARCINA, memorie=False)
    m.cli("analiza", m.gfile)
    briefuri = [n["brief"] for n in yaml.safe_load((m.gd / "analiza" / "graf.yaml").read_text(encoding="utf-8"))["noduri"]]
    assert briefuri and not any("Experiența din rulări anterioare" in b for b in briefuri)


# ---------- „Problema reală” ----------
@pytest.mark.parametrize("fel", ["cerinte", "sinteza"])
def test_analiza_fara_problema_reala_e_respinsa(fel):
    import mostre
    text = mostre.CERINTE if fel == "cerinte" else mostre.SINTEZA
    assert graf.probleme_analiza(text, fel) == []                        # control: mostra are secțiunea
    fara = text.replace("## Problema reală\n", "## Altceva\n")
    assert any("problema reala" in p for p in graf.probleme_analiza(fara, fel))


# ---------- criticii care învață din calitatea lor ----------
@pytest.mark.parametrize("calitate,coboara", [
    ({"respingeri": 6, "respingeri_fara_dovada": 4}, True),               # 4/6 fără dovadă: coboară
    ({"respingeri": 6, "respingeri_fara_dovada": 3}, False),              # exact jumătate: rămâne
    ({"respingeri": 4, "respingeri_fara_dovada": 4}, False),              # prea puține măsurători
])
def test_criticul_care_respinge_des_fara_dovada_coboara_in_lant(m, calitate, coboara):
    m.scrie([A])
    R = graf.Rulare(m.gfile, descopera=False)
    lant0 = R.lant(A, "critic")
    primul = lant0[0]
    R.sa = {primul: {"calitate_critic": calitate}}
    assert R.penalizare(primul, "critic") == int(coboara)
    assert (R.lant(A, "critic")[0] != primul) == coboara
    assert R.penalizare(primul, "cod") == 0                             # builderii nu se judecă după metrica criticilor


# ---------- biblioteca: extragere, validare, promovare, compunere, statistici ----------
def rulare_reusita(m):
    m.scrie([A], sarcina="Scrie fișierul a.txt cu un salut")
    assert m.run() == 0
    return graf.Rulare(m.gfile, resume=True, descopera=False, reia=False)


def test_ciclul_complet_al_unui_skill(m, bib):
    cand = competente.extrage(rulare_reusita(m), "scrie-a")
    fm = competente.frontmatter((cand / "SKILL.md").read_text(encoding="utf-8"))
    assert fm["name"] == "scrie-a" and fm["stare"] == "candidat" and "a.txt" in fm["description"]
    sab = yaml.safe_load((cand / "graf.yaml").read_text(encoding="utf-8"))
    assert [n["id"] for n in sab["noduri"]] == ["a"] and not any("agenti" in n for n in sab["noduri"])
    assert (cand / "exemplu" / "a.txt").is_file()
    assert competente.valideaza(cand, graf) == []
    with pytest.raises(ValueError, match="numele"):
        competente.promoveaza(cand, "", graf)                            # fără om, nicio promovare
    x = competente.promoveaza(cand, "Dan", graf)
    assert x["versiune"] == 1 and x["istoric"][-1]["promovat_de"] == "Dan"
    dest = bib / "biblioteca" / "scrie-a"
    assert competente.frontmatter((dest / "SKILL.md").read_text(encoding="utf-8"))["stare"] == "validat"
    assert competente.promoveaza(cand, "Ana", graf)["versiune"] == 2     # o versiune nouă păstrează istoricul
    assert len(competente.registru()["scrie-a"]["istoric"]) == 2
    # refolosirea: o rulare nouă compusă din skill, rulată, își trece rezultatul în statisticile skill-ului
    g = competente.compune(["scrie-a"], bib / "nou")
    assert [n["id"] for n in g["noduri"]] == ["scrie_a__a"] and g["rulare"]["competente"] == ["scrie-a"]
    gd = bib / "nou" / "_graf"
    gd.mkdir(parents=True)
    g["rulare"].update(echipa=[], critic_final=False, meta="niciodata", formal=False, mutanti=False, auditor=False)
    (gd / "graf.yaml").write_text(yaml.safe_dump(g, allow_unicode=True), encoding="utf-8")
    assert graf.Rulare(gd / "graf.yaml").run() == 0
    s = competente.registru()["scrie-a"]["statistici"]
    assert (s["folosiri"], s["reusite"], s["esuate"]) == (1, 1, 0) and s["ultima"]["aprobata"] is True
    assert "scrie-a" in competente.text_biblioteca()
    assert any(n == "scrie-a" for _, n, _ in competente.potrivite("Scrie fișierul a.txt cu un salut nou"))


def test_rularea_neincheiata_sau_cu_nod_neaprobat_nu_da_skill(m, bib):
    R = rulare_reusita(m)
    R.stare["noduri"]["a"]["status"] = "esuat"
    with pytest.raises(ValueError, match="noduri neaprobate: a"):
        competente.extrage(R, "scrie-a")
    R = rulare_reusita(m)
    R.stare.pop("final")
    with pytest.raises(ValueError, match="nu e încheiată"):
        competente.extrage(R, "scrie-a")
    with pytest.raises(ValueError, match="nume invalid"):
        competente.extrage(rulare_reusita(m), "Scrie A")


def _candidat_stricat(m, schimba):
    cand = competente.extrage(rulare_reusita(m), "scrie-a")
    sab = yaml.safe_load((cand / "graf.yaml").read_text(encoding="utf-8"))
    schimba(cand, sab)
    (cand / "graf.yaml").write_text(yaml.safe_dump(sab, allow_unicode=True), encoding="utf-8")
    return cand


@pytest.mark.parametrize("caz,schimba,mesaj", [
    ("legat de model", lambda c, s: s["noduri"][0].update(agenti=["claude"]), "leagă skill-ul de un model"),
    ("verificare vidă", lambda c, s: s["noduri"][0].update(verificare="true"), "folder gol"),
    ("verificare care pică", lambda c, s: s["noduri"][0].update(verificare="test -f b.txt"), "nu trece pe exemplu"),
    ("fără verificare", lambda c, s: s["noduri"][0].pop("verificare"), "fără `verificare`"),
    ("nume schimbat", lambda c, s: (c / "SKILL.md").write_text(
        (c / "SKILL.md").read_text(encoding="utf-8").replace("name: scrie-a", "name: alt-nume"), encoding="utf-8"), "name"),
    ("date personale", lambda c, s: (c / "exemplu" / "a.txt").write_text("scrie la ion.popescu@gmail.com\n", encoding="utf-8"),
     "date personale"),
])
def test_candidatul_gresit_nu_trece_validarea_si_nu_se_promoveaza(m, bib, caz, schimba, mesaj):
    cand = _candidat_stricat(m, schimba)
    P = competente.valideaza(cand, graf)
    assert any(mesaj in p for p in P), (caz, P)
    with pytest.raises(ValueError, match="nu e valid"):
        competente.promoveaza(cand, "Dan", graf)
    assert competente.registru() == {}                                   # biblioteca rămâne curată


def test_compunerea_cu_skill_necunoscut_e_refuzata_si_doua_skilluri_se_combina(m, bib):
    with pytest.raises(ValueError, match="necunoscut"):
        competente.compune(["nu-exista"], bib / "x")
    cand = competente.extrage(rulare_reusita(m), "scrie-a")
    competente.promoveaza(cand, "Dan", graf)
    g2 = competente.extrage(rulare_reusita(m), "scrie-a-bis")
    competente.promoveaza(g2, "Dan", graf)
    g = competente.compune(["scrie-a", "scrie-a-bis"], bib / "x")
    assert [n["id"] for n in g["noduri"]] == ["scrie_a__a", "scrie_a_bis__a"]


def test_comenzile_din_linia_de_comanda(m, bib, capsys):
    rulare_reusita(m)
    assert m.cli("competenta", m.gfile, "scrie-a") == 0
    cand = m.gd / "competente" / "scrie-a"
    assert m.cli("valideaza_competenta", cand) == 0
    assert m.cli("promoveaza", cand, "Dan") == 0
    assert m.cli("biblioteca") == 0 and "scrie-a" in capsys.readouterr().out
    assert m.cli("din_competente", bib / "nou", "scrie-a") == 0
    assert (bib / "nou" / "_graf" / "graf.yaml").is_file()
    assert m.cli("din_competente", bib / "nou", "scrie-a") != 0          # nu suprascrie un graf existent
    assert m.cli("memorie", "Scrie fișierul a.txt cu un salut") == 0
