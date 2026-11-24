"""Raportul regulilor învățate: câte sunt, cât ocupă, care par înrudite; retro-ul îl arată când e ceva de făcut."""
import graf


def scrie(d, nume, reguli):
    (d / nume).write_text("# Reguli\n\n" + "\n".join(f"- {r}" for r in reguli) + "\n", encoding="utf-8")


def test_putine_reguli_scurte_nu_cer_nimic(tmp_path):
    scrie(tmp_path, "reguli_builder.md", ["Rulează testele înainte de GATA.", "Nu atinge fișierele protejate."])
    randuri, de_facut = graf.raport_reguli(tmp_path)
    assert de_facut == [] and randuri == ["- `reguli_builder.md`: 2 reguli, ~15 tokeni"]


def test_peste_zece_reguli_se_cere_consolidare(tmp_path):
    scrie(tmp_path, "reguli_critic.md", [f"Regula numărul {i} despre altceva{i}." for i in range(11)])
    assert graf.raport_reguli(tmp_path)[1] == ["reguli_critic.md"]


def test_reguli_putine_dar_lungi_cer_si_ele_consolidare(tmp_path):
    scrie(tmp_path, "reguli_planner.md", ["cuvânt " * 500, "altceva " * 500])
    randuri, de_facut = graf.raport_reguli(tmp_path)
    assert de_facut == ["reguli_planner.md"] and "de consolidat" in randuri[0]


def test_regulile_de_securitate_nu_intra_in_raport(tmp_path):
    scrie(tmp_path, "reguli_securitate.md", [f"Regula {i}." for i in range(30)])
    assert graf.raport_reguli(tmp_path) == ([], [])


def test_perechile_inrudite_sunt_aratate_iar_cele_straine_nu(tmp_path):
    scrie(tmp_path, "reguli_builder.md", [
        "Testele protejate nu scriu capturi sub globul protejat. _(meta, 2026-11-22, fanucur)_",
        "Livrabilele web nu încarcă resurse externe. _(meta, 2026-11-22, fanucur)_",
        "Nodurile paralele nu scriu capturi sub globul protejat al testelor. _(meta, 2026-11-22, fanucur)_"])
    randuri, _ = graf.raport_reguli(tmp_path)
    inrudite = [r for r in randuri if "înrudite" in r]
    assert len(inrudite) == 1 and "regula 1" in inrudite[0] and "regula 3" in inrudite[0]


def test_semnatura_regulii_nu_face_doua_reguli_inrudite(tmp_path):
    scrie(tmp_path, "reguli_builder.md", [
        "Contractele stau în brief. _(meta, 2026-11-22, fanucur, delta-dash; contopite 2026-11-24)_",
        "Browserul pornește offline. _(meta, 2026-11-22, fanucur, delta-dash; contopite 2026-11-24)_"])
    assert not [r for r in graf.raport_reguli(tmp_path)[0] if "înrudite" in r]
