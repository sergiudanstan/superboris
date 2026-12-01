"""0.5.11: REZUMAT.md comprimat (forma verificată, abaterea în avertismentele auditului), paralelismul realizat față de
cel planificat, buclele pe nod și memoria scrisă de rulare (format, git) în retro."""
import json
import subprocess

import graf

BUN = """Verdict: Celula atinge 135 ppm, deci 120 ppm e DA. Strangularea sunt pick-urile de la marginea spațiului.
Cauza principală a riscului: R6 cere 0,5 s pe fiecare pick, imposibil la r = 255 mm (încredere: 90%)
Opțiuni:
1. Mută cele 3 pick-uri spre centru: 0,47 s fiecare.
2. Reformulează R6 ca medie: trece cu 0,445 s.
3. Motoare cu amax 25000: margine la 0,49 s.
4. Lasă R6 neîndeplinită și notează excepția în contract.
Dovezi: raport.md, _graf/retro.md
"""


def nd(i, dep=None, **kw):
    n = {"id": i, "tip": "cod", "brief": f"Lucrează la {i}."}
    if dep:
        n["depinde_de"] = dep
    return {**n, **kw}


def dovezi(tmp_path):
    (tmp_path / "raport.md").write_text("x", encoding="utf-8")
    (tmp_path / "_graf").mkdir(exist_ok=True)
    (tmp_path / "_graf" / "retro.md").write_text("x", encoding="utf-8")
    return tmp_path


# ---------- forma lui REZUMAT.md ----------
def test_rezumatul_bun_nu_are_probleme(tmp_path):
    assert graf.probleme_rezumat(BUN, dovezi(tmp_path)) == []


def test_peste_120_de_cuvinte(tmp_path):
    p = graf.probleme_rezumat(BUN + "cuvânt " * 60, dovezi(tmp_path))
    assert any("cuvinte" in x for x in p), p


def test_verdictul_cu_trei_propozitii(tmp_path):
    text = BUN.replace("marginea spațiului.", "marginea spațiului. A treia propoziție. A patra.")
    assert any("propoziții" in x for x in graf.probleme_rezumat(text, dovezi(tmp_path)))


def test_verdictul_lipsa(tmp_path):
    text = "\n".join(l for l in BUN.splitlines() if not l.startswith("Verdict"))
    assert any("Verdict" in x for x in graf.probleme_rezumat(text, dovezi(tmp_path)))


def test_cauza_fara_incredere_sau_cu_incredere_imposibila(tmp_path):
    d = dovezi(tmp_path)
    assert any("încredere" in x for x in graf.probleme_rezumat(BUN.replace(" (încredere: 90%)", ""), d))
    assert any("încredere" in x for x in graf.probleme_rezumat(BUN.replace("90%", "150%"), d))


def test_trei_optiuni_nu_patru(tmp_path):
    text = BUN.replace("4. Lasă R6 neîndeplinită și notează excepția în contract.\n", "")
    assert any("opțiuni" in x for x in graf.probleme_rezumat(text, dovezi(tmp_path)))


def test_dovada_inexistenta_e_numita(tmp_path):
    p = graf.probleme_rezumat(BUN.replace("raport.md", "nu_exista.md"), dovezi(tmp_path))
    assert any("nu_exista.md" in x for x in p), p


# ---------- comanda și auditul ----------
def test_comanda_rezumat_si_avertismentul_din_audit(m):
    m.scrie([nd("a", iesiri=["a.txt"], verificare="test -f a.txt", critic=0)])
    assert m.run() == 0
    assert m.cli("rezumat", m.gfile) == 1                       # lipsește
    (m.dir / "REZUMAT.md").write_text(BUN.replace("raport.md", "a.txt").replace(" (încredere: 90%)", ""),
                                      encoding="utf-8")
    assert m.cli("rezumat", m.gfile) == 1
    audit_md = (m.gd / "audit.md").read_text(encoding="utf-8")
    assert "REZUMAT.md:" in audit_md and "încredere" in audit_md
    (m.dir / "REZUMAT.md").write_text(BUN.replace("raport.md", "a.txt"), encoding="utf-8")
    assert m.cli("rezumat", m.gfile) == 0
    assert "REZUMAT.md:" not in (m.gd / "audit.md").read_text(encoding="utf-8")


# ---------- retro: paralelism realizat, bucle, memorie ----------
def test_retro_compara_paralelismul_realizat_cu_cel_planificat(m):
    m.scrie([nd("a", iesiri=["a.txt"], verificare="test -f a.txt", critic=0),
             nd("b", ["a"], intrari=["a.txt"], iesiri=["b.txt"], verificare="test -f b.txt", critic=0)])
    assert m.run() == 0
    text = (m.gd / "retro.md").read_text(encoding="utf-8")
    assert "realizat 1 din 1 planificate în paralel" in text, text[:800]


def test_retro_are_buclele_pe_nod(m):
    m.scrie([nd("a", iesiri=["a.txt"], verificare="test -f a.txt", critic=0)])
    assert m.run() == 0
    text = (m.gd / "retro.md").read_text(encoding="utf-8")
    assert "## Bucle pe nod" in text
    assert "| a | 1 | 0 | 0 | 0 | 0 | 0 |" in text, text[text.find("## Bucle"):][:600]


def test_retro_are_memoria_scrisa_cu_formatul_si_git(m):
    m.scrie([nd("a", iesiri=["a.txt"], verificare="test -f a.txt", critic=0)])
    assert m.run() == 0
    text = (m.gd / "retro.md").read_text(encoding="utf-8")
    sec = text[text.find("## Memorie"):]
    assert "## Memorie" in text and "evenimente.jsonl" in sec and "| jsonl |" in sec, sec[:800]


def test_starea_git_a_unui_fisier_de_memorie(tmp_path):
    repo = tmp_path / "repo"
    (repo / "biblioteca").mkdir(parents=True)
    git = ["git", "-c", "user.email=t@t", "-c", "user.name=t", "-C", str(repo)]
    subprocess.run(git + ["init", "-q"], check=True)
    (repo / ".gitignore").write_text("negative.jsonl\n", encoding="utf-8")
    (repo / "biblioteca" / "vechi.md").write_text("a\n", encoding="utf-8")
    subprocess.run(git + ["add", "-A"], check=True)
    subprocess.run(git + ["commit", "-qm", "b"], check=True)
    (repo / "biblioteca" / "vechi.md").write_text("b\n", encoding="utf-8")
    (repo / "biblioteca" / "nou.md").write_text("c\n", encoding="utf-8")
    (repo / "negative.jsonl").write_text("{}\n", encoding="utf-8")
    afara = tmp_path / "afara.md"
    afara.write_text("d\n", encoding="utf-8")
    assert graf.stare_git(repo / "biblioteca" / "vechi.md", repo) == "în git, modificat necomis"
    assert graf.stare_git(repo / "biblioteca" / "nou.md", repo) == "nou, necomis"
    assert graf.stare_git(repo / "negative.jsonl", repo) == "ignorat intenționat"
    assert graf.stare_git(afara, repo) == "în afara repo-ului"
    subprocess.run(git + ["add", "biblioteca/vechi.md"], check=True)
    subprocess.run(git + ["commit", "-qm", "c"], check=True)
    assert graf.stare_git(repo / "biblioteca" / "vechi.md", repo) == "în git"


# ---------- revizia PR #90: forme scrise des de un LLM ----------
def test_dovezi_cu_punct_final_si_cale_cu_spatiu_intre_backticks(tmp_path):
    d = dovezi(tmp_path)
    (d / "raport final.md").write_text("x", encoding="utf-8")
    text = BUN.replace("Dovezi: raport.md, _graf/retro.md", "Dovezi: `raport final.md`, _graf/retro.md.")
    assert graf.probleme_rezumat(text, d) == []


def test_eticheta_ingrosata_fara_diacritice_si_numerotare_cu_paranteza(tmp_path):
    text = (BUN.replace("Verdict:", "**Verdict:**").replace("Opțiuni:", "Optiuni:")
            .replace("1. ", "1) ").replace("2. ", "2) ").replace("3. ", "3) ").replace("4. ", "4) "))
    assert graf.probleme_rezumat(text, dovezi(tmp_path)) == []


def test_abrevierile_nu_sunt_propozitii(tmp_path):
    text = BUN.replace("Strangularea sunt", "Cf. raport, strangularea sunt")
    assert graf.probleme_rezumat(text, dovezi(tmp_path)) == []


def test_rezumat_refuzat_cat_rularea_nu_s_a_incheiat(m):
    m.scrie([nd("a", iesiri=["a.txt"], verificare="test -f a.txt", critic=0)])
    assert m.run() == 0
    s = m.stare()
    s.pop("final", None)
    (m.gd / "stare.json").write_text(json.dumps(s), encoding="utf-8")
    assert m.cli("rezumat", m.gfile) == 2


# ---------- a doua revizie: regresii ale reparației ----------
def test_dovezi_ingrosat_sau_in_lista(tmp_path):
    d = dovezi(tmp_path)
    assert graf.probleme_rezumat(BUN.replace("Dovezi:", "**Dovezi:**"), d) == []
    assert graf.probleme_rezumat(BUN.replace("Dovezi:", "- Dovezi:"), d) == []


def test_verdict_cu_propozitii_fara_majuscula_ramane_respins(tmp_path):
    d = dovezi(tmp_path)
    for v in ("Verdict: DA. 3 motive. 4 motive. 5 motive.", "Verdict: x. si y. apoi z."):
        text = "\n".join(v if l.startswith("Verdict") else l for l in BUN.splitlines())
        assert any("propoziții" in x for x in graf.probleme_rezumat(text, d)), v


def test_al_doilea_rand_cauza_valid_ajunge(tmp_path):
    text = BUN.replace("Cauza principală", "Cauza x:\nCauza principală")
    assert graf.probleme_rezumat(text, dovezi(tmp_path)) == []


def test_optiuni_in_lista_cu_liniuta(tmp_path):
    text = BUN.replace("\n1. ", "\n- 1. ").replace("\n2. ", "\n- 2. ").replace("\n3. ", "\n- 3. ").replace("\n4. ", "\n- 4. ")
    assert graf.probleme_rezumat(text, dovezi(tmp_path)) == []


def test_abrevieri_obisnuite_in_verdict(tmp_path):
    d = dovezi(tmp_path)
    for v in ("Verdict: Cauza e X. Fix-ul ia aprox. 2 ore.", "Verdict: Cauza e X. Durează min. 5 ore.",
              "Verdict: Merge, e.g. așa. Clar."):
        text = "\n".join(v if l.startswith("Verdict") else l for l in BUN.splitlines())
        assert graf.probleme_rezumat(text, d) == [], v


# ---------- cifrele despre mutanți față de jurnal (0.6.7) ----------
def jurnal_mutanti(d, omorati=6, total=6):
    (d / "_graf" / "log").mkdir(parents=True, exist_ok=True)
    e = {"t": "2026-12-01T22:40:43", "nod": "calc", "ev": "mutanti_trecut", "omorati": omorati, "total": total}
    (d / "_graf" / "log" / "evenimente.jsonl").write_text(json.dumps(e) + "\n", encoding="utf-8")
    return d


def test_cifra_de_mutanti_care_nu_e_in_jurnal_e_abatere(tmp_path):
    d = jurnal_mutanti(dovezi(tmp_path))
    p = graf.probleme_rezumat(BUN.replace("Celula", "Testele omoară 17/17 mutanți; celula", 1), d)
    assert len(p) == 1 and "17/17" in p[0] and "calc: 6/6" in p[0]


def test_cifra_de_mutanti_potrivita_trece(tmp_path):
    d = jurnal_mutanti(dovezi(tmp_path))
    for f in ("omoară 6/6 mutanți", "omoară 6 din 6 mutanți", "mutanți omorâți 6/6"):
        assert graf.probleme_rezumat(BUN.replace("Celula", f + "; celula", 1), d) == [], f


def test_mutanti_fara_eveniment_e_abatere_iar_fara_graf_nu_se_aplica(tmp_path):
    d = dovezi(tmp_path)
    text = BUN.replace("Celula", "Testele omoară 17/17 mutanți; celula", 1)
    (d / "_graf" / "log").mkdir()
    (d / "_graf" / "log" / "evenimente.jsonl").write_text("", encoding="utf-8")
    assert any("17/17" in x for x in graf.probleme_rezumat(text, d))
    (d / "_graf" / "log" / "evenimente.jsonl").unlink()
    (d / "_graf" / "log").rmdir()
    assert not any("mutanți" in x for x in graf.probleme_rezumat(text, d))


def test_mutantii_supravietuitori_nu_sunt_cifra_de_omorati(tmp_path):
    """Revizia PR #96: „2 din 17 mutanți au supraviețuit” nu afirmă 2/17 omorâți."""
    d = jurnal_mutanti(dovezi(tmp_path), omorati=15, total=17)
    for f in ("2 din 17 mutanți au supraviețuit", "2/17 mutanți supraviețuiesc", "2 din 17 mutanți scapă"):
        assert graf.probleme_rezumat(BUN.replace("Celula", f + "; celula", 1), d) == [], f


def test_mutanti_omorati_cu_doua_puncte(tmp_path):
    """Revizia PR #96 (runda 3): „Mutanți omorâți: 6/6” e o afirmație ca oricare alta."""
    d = jurnal_mutanti(dovezi(tmp_path))
    assert graf.probleme_rezumat(BUN.replace("Celula", "Mutanți omorâți: 6/6; celula", 1), d) == []
    p = graf.probleme_rezumat(BUN.replace("Celula", "Mutanți omorâți: 17/17; celula", 1), d)
    assert len(p) == 1 and "17/17" in p[0]
