"""Etapa 2 din docs/planuri/ORCHESTRARE_ADAPTIVA.md: rutarea după performanța demonstrată.

Cu `rulare.rutare_adaptiva: true`, lanțul unui builder se ordonează după scor: rata acceptată ponderată în timp,
netezită cu un a priori din poziția în lanț (puțin încercat = decide lanțul), plus un bonus mic de explorare.
Implicit, lanțul rămâne cel fix."""
import datetime as dt
import json

import graf
import metrici

A = {"id": "a", "tip": "mecanic", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt", "critic": 0}


def profil(**randuri):
    return {f"{a}|mecanic": {"agent": a, "rol": "mecanic", "incercari_p": i, "acceptate_p": acc}
            for a, (i, acc) in randuri.items()}


def test_agentul_care_reuseste_urca_in_lant(m):
    m.scrie([A], rutare_adaptiva=True)
    R = graf.Rulare(m.gfile, reia=False)
    R.profil = profil(slab=(10, 0), mediu=(10, 8))
    assert R.lant(A, "mecanic")[0] == "mediu"
    assert m.ev("rutare_adaptiva", tip="mecanic")


def test_putine_incercari_nu_muta_agentul(m):
    m.scrie([A], rutare_adaptiva=True)
    R = graf.Rulare(m.gfile, reia=False)
    R.profil = profil(slab=(1, 0), mediu=(1, 1))
    assert R.lant(A, "mecanic") == ["slab", "mediu", "tare"]


def test_implicit_lantul_ramane_fix(m):
    m.scrie([A])
    R = graf.Rulare(m.gfile, reia=False)
    R.profil = profil(slab=(10, 0), mediu=(10, 8))
    assert R.lant(A, "mecanic") == ["slab", "mediu", "tare"]


def test_tura_noteaza_modelul_iar_metricile_sar_modelul_vechi(tmp_path):
    """Un model schimbat pornește profil nou: turele altui model nu intră în profilul agentului."""
    f = tmp_path / "r" / "_graf" / "log" / "evenimente.jsonl"
    f.parent.mkdir(parents=True)
    f.write_text("".join(json.dumps(e) + "\n" for e in [
        {"t": "2026-11-30T10:00:00", "nod": "a", "ev": "tura", "agent": "x", "tip": "cod", "sec": 5, "model": "vechi"},
        {"t": "2026-11-30T10:01:00", "nod": "b", "ev": "tura", "agent": "x", "tip": "cod", "sec": 5, "model": "nou"},
        {"t": "2026-11-30T10:02:00", "nod": "c", "ev": "tura", "agent": "x", "tip": "cod", "sec": 5}]), encoding="utf-8")
    m = metrici.metrici(metrici.jurnale([tmp_path]), modele={"x": "nou"})
    assert m["profil"]["x|cod"]["incercari"] == 2      # „nou” și tura fără model (jurnal vechi)


def test_runner_scrie_modelul_in_tura(m):
    m.agenti(agenti={"slab": {"kind": "shell", "plata": "test", "cmd": "fals", "familie": "alfa",
                              "args": ["--model", "m1"]}})
    m.scrie([A])
    assert m.run() == 0
    assert m.ev("tura", agent="slab", model="m1")


def test_profilul_se_calculeaza_din_jurnale_la_prima_rutare(m, tmp_path, monkeypatch):
    """Văzut pe viu (01.12.2026): cu profilul necalculat, prima rutare cădea (parametrul `competente` ascundea modulul).
    Calea reală: profilul vine din jurnalele din SUPERBORIS_RULARI, cu competențele nodului."""
    # Jurnal recent: scorul ponderat scade în timp; data calendaristică fixă făcea testul să expire.
    acum = dt.datetime.now()
    tura = (acum - dt.timedelta(minutes=2)).isoformat(timespec="seconds")
    aprobat = (acum - dt.timedelta(minutes=1)).isoformat(timespec="seconds")
    rul = tmp_path / "rulari" / "r" / "_graf" / "log"
    rul.mkdir(parents=True)
    rul.joinpath("evenimente.jsonl").write_text("".join(json.dumps(e) + "\n" for e in (
        [{"t": tura, "nod": f"n{i}", "ev": "tura", "agent": "slab", "tip": "mecanic", "sec": 9,
          "competente": ["c"]} for i in range(5)]
        + [{"t": tura, "nod": f"m{i}", "ev": "tura", "agent": "mediu", "tip": "mecanic", "sec": 9,
            "competente": ["c"]} for i in range(5)]
        + [{"t": aprobat, "nod": f"m{i}", "ev": "aprobat", "agent": "mediu"} for i in range(5)])),
        encoding="utf-8")
    monkeypatch.setenv("SUPERBORIS_RULARI", str(tmp_path / "rulari"))
    m.scrie([{**A, "competente": ["c"]}], rutare_adaptiva=True)
    R = graf.Rulare(m.gfile, reia=False)
    assert R.lant({**A, "competente": ["c"]}, "mecanic")[0] == "mediu"


def test_rolurile_de_judecata_raman_pe_lant(m):
    """Văzut pe viu (01.12.2026): lanțul `judecata` era reordonat după „aprobat”, care la un critic de sistem înseamnă
    îngăduință, nu calitate. Doar builderii (mecanic, cod, continut) se ordonează după profil."""
    m.scrie([A], rutare_adaptiva=True)
    R = graf.Rulare(m.gfile, reia=False)
    R.profil = {"tare|judecata": {"incercari_p": 10, "acceptate_p": 10}, "jude|judecata": {"incercari_p": 10, "acceptate_p": 0}}
    for tip in ("judecata", "planner", "meta"):
        assert R.lant({}, tip) == R.cfg["rutare"][tip], tip


def test_profilul_inghetat_bate_jurnalele(m, tmp_path, monkeypatch):
    f = tmp_path / "profil.json"
    f.write_text(json.dumps({"profil": profil(slab=(10, 0), mediu=(10, 9))}), encoding="utf-8")
    monkeypatch.setenv("SUPERBORIS_PROFIL", str(f))
    m.scrie([A], rutare_adaptiva=True)
    R = graf.Rulare(m.gfile, reia=False)
    assert R.lant(A, "mecanic")[0] == "mediu"


def test_penalizarea_din_rulare_ramane_peste_profil(m):
    """Revizia PR #77: calea adaptivă ieșea înaintea penalizării; un agent respins în această rulare își păstra locul."""
    m.scrie([A], rutare_adaptiva=True)
    R = graf.Rulare(m.gfile, reia=False)
    R.profil = profil(slab=(10, 8), mediu=(10, 2))
    assert R.lant(A, "mecanic")[0] == "slab"
    R.sa.setdefault("slab", {}).setdefault("recente", {})["mecanic"] = [0, 0, 0]
    assert R.lant(A, "mecanic")[-1] == "slab"


def test_turele_de_judecata_nu_intra_in_profilul_competentei(tmp_path):
    """Revizia PR #77: turele de critic pe un nod cu `competente` numărau încercări pe `@c` fără să poată fi acceptate."""
    f = tmp_path / "r" / "_graf" / "log" / "evenimente.jsonl"
    f.parent.mkdir(parents=True)
    ev = [{"t": "2026-11-30T10:00:00", "nod": "a", "ev": "tura", "agent": "x", "tip": "mecanic", "sec": 5, "competente": ["c"]},
          {"t": "2026-11-30T10:01:00", "nod": "a", "ev": "aprobat", "agent": "x"}]
    ev += [{"t": "2026-11-30T10:02:00", "nod": n, "ev": "tura", "agent": "x", "tip": "critic", "sec": 5, "competente": ["c"]}
           for n in ("b", "d")]
    f.write_text("".join(json.dumps(e) + "\n" for e in ev), encoding="utf-8")
    p = metrici.metrici(metrici.jurnale([tmp_path]))["profil"]
    assert (p["x|@c"]["incercari"], p["x|@c"]["acceptate"]) == (1, 1)
    assert p["x|critic"]["incercari"] == 2


def test_aprobat_repetat_fara_tura_noua_nu_se_numara_de_doua_ori(tmp_path):
    """Revizia PR #77: un `aprobat` repetat (reluare) fără tură nouă ducea `acceptate` peste `incercari`."""
    f = tmp_path / "r" / "_graf" / "log" / "evenimente.jsonl"
    f.parent.mkdir(parents=True)
    ev = [{"t": "2026-11-30T10:00:00", "nod": "a", "ev": "tura", "agent": "x", "tip": "mecanic", "sec": 5, "competente": ["c"]},
          {"t": "2026-11-30T10:01:00", "nod": "a", "ev": "aprobat", "agent": "x"},
          {"t": "2026-11-30T10:02:00", "nod": "a", "ev": "aprobat", "agent": "x"}]
    f.write_text("".join(json.dumps(e) + "\n" for e in ev), encoding="utf-8")
    p = metrici.metrici(metrici.jurnale([tmp_path]))["profil"]
    assert (p["x|mecanic"]["incercari"], p["x|mecanic"]["acceptate"]) == (1, 1)
    assert p["x|@c"]["acceptate"] == 1


def test_profil_inghetat_invalid_cade_pe_profilul_viu(m, tmp_path, monkeypatch):
    """Revizia PR #77: un `SUPERBORIS_PROFIL` fără cheia `profil` (sau rămas după un experiment oprit) dădea KeyError
    în `lant`, deci în firul nodului."""
    rau = tmp_path / "p.json"
    rau.write_text("{}", encoding="utf-8")
    monkeypatch.setenv("SUPERBORIS_PROFIL", str(rau))
    monkeypatch.setattr(metrici, "metrici", lambda *a, **k: {"profil": profil(slab=(10, 0), mediu=(10, 8))})
    m.scrie([A], rutare_adaptiva=True)
    R = graf.Rulare(m.gfile, reia=False)
    assert R.lant(A, "mecanic")[0] == "mediu"
    assert m.ev("profil_inghetat_invalid")
