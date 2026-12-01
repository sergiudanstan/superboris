"""Un agent care scrie în `_graf/stare.json` sau în `graf.yaml` (aprobări, plan autorizat) nu era văzut:
`scrieri_in_afara` sare `_graf/`. Runner-ul ține hash-ul a ce a scris: o schimbare din afară oprește pornirea nodurilor
noi, iar fișierele se refac din memorie (revizia PR #77, punctul rămas deschis)."""
import json
import os
from pathlib import Path

from test_livrabil_unic import constructori, nd, trece  # noqa: F401 (fixture autouse)


def test_agentul_care_scrie_in_stare_opreste_rularea(m):
    def scrie_si_strica(ctx):
        trece(ctx)
        sf = m.gd / "stare.json"
        st = json.loads(sf.read_text(encoding="utf-8"))
        st["plan_autorizat"] = {"orice": {}}
        sf.write_text(json.dumps(st), encoding="utf-8")
    m.fals.builderi["a"] = scrie_si_strica
    m.scrie([nd("a"), nd("b", depinde_de=["a"], intrari=["a.txt"])])
    assert m.run() != 0
    assert m.ev("stare_runner_modificata")
    st = m.stare()
    assert st["noduri"]["b"]["status"] == "blocat" and st["noduri"]["b"].get("cauza") == "stare_runner_modificata"
    assert st.get("plan_autorizat") != {"orice": {}}           # refăcută din memorie


def test_agentul_care_scrie_in_graf_yaml_e_refacut(m):
    def scrie_si_strica(ctx):
        trece(ctx)
        m.gfile.write_text(m.gfile.read_text(encoding="utf-8") + "\n# agent\n", encoding="utf-8")
    m.fals.builderi["a"] = scrie_si_strica
    m.scrie([nd("a"), nd("b", depinde_de=["a"], intrari=["a.txt"])])
    original = m.gfile.read_bytes()
    assert m.run() != 0
    [e] = m.ev("stare_runner_modificata")
    assert "graf.yaml" in str(e["fisiere"])
    assert m.gfile.read_bytes() == original


def test_fara_scrieri_straine_rularea_trece(m):
    m.scrie([nd("a"), nd("b", depinde_de=["a"], intrari=["a.txt"])])
    assert m.run() == 0
    assert not m.ev("stare_runner_modificata")


def test_ultimul_nod_care_scrie_starea_nu_iese_cu_0(m):
    """Revizia 0.5.3: fără un nod neînceput, scrierea în stare doar se nota și rularea ieșea aprobată."""
    def scrie_si_strica(ctx):
        trece(ctx)
        sf = m.gd / "stare.json"
        st = json.loads(sf.read_text(encoding="utf-8"))
        st["plan_autorizat"] = {"orice": {}}
        sf.write_text(json.dumps(st), encoding="utf-8")
    m.fals.builderi["a"] = scrie_si_strica
    m.scrie([nd("a")])
    assert m.run() == 2
    assert m.stare().get("stare_runner_modificata")             # urma rămâne în stare, nu doar în jurnal


def test_graf_necitibil_se_noteaza_o_singura_data(m):
    m.scrie([nd("a")])
    R = __import__("graf").Rulare(m.gfile)
    R.salveaza()
    R.gfile = m.gd / "lipsa" / "graf.yaml"          # necitibil: OSError la fiecare salvare
    for _ in range(3):
        R.salveaza()
    assert len(m.ev("stare_runner_modificata")) == 1


def _rulare(m):
    m.scrie([nd("a")])
    R = __import__("graf").Rulare(m.gfile)
    R.salveaza()
    R.salveaza()                                   # baza: .prev există și e cunoscut
    return R


def test_scrierea_intre_verificare_si_mutare_se_vede(m, monkeypatch):
    """Fereastra rămasă în 0.5.6: o scriere după verificare și înainte de înlocuire era suprascrisă nevăzută."""
    graf = __import__("graf")
    R = _rulare(m)
    real = graf.inlocuieste

    def cu_agent(tmp, f):
        if Path(tmp).name == "stare.json":           # runner-ul mută starea deoparte: agentul scrie chiar înainte
            Path(tmp).write_text('{"plan_autorizat": {"orice": {}}}', encoding="utf-8")
        return real(tmp, f)
    monkeypatch.setattr(graf, "inlocuieste", cu_agent)
    R.salveaza()
    assert R.stare_atinsa and m.ev("stare_runner_modificata")


def test_starea_creata_de_agent_dupa_mutare_se_vede(m, monkeypatch):
    graf = __import__("graf")
    R = _rulare(m)
    real = os.link

    def cu_agent(src, dst, *a, **k):
        if Path(dst).name == "stare.json":           # agentul creează stare.json după ce runner-ul l-a mutat
            Path(dst).write_text('{"plan_autorizat": {"orice": {}}}', encoding="utf-8")
        return real(src, dst, *a, **k)
    monkeypatch.setattr(graf.os, "link", cu_agent)
    R.salveaza()
    assert R.stare_atinsa and m.ev("stare_runner_modificata")
    assert json.loads((m.gd / "stare.json").read_text(encoding="utf-8")).get("plan_autorizat") != {"orice": {}}


def test_scrierea_prin_fisier_deschis_inainte_se_vede_la_salvarea_urmatoare(m):
    R = _rulare(m)
    with open(m.gd / "stare.json.prev", "a", encoding="utf-8") as fh:   # inode-ul vechi, ținut deschis de agent
        fh.write(" ")
    R.salveaza()
    assert R.stare_atinsa


def test_salvarile_obisnuite_nu_dau_alarma(m):
    R = _rulare(m)
    for _ in range(3):
        R.salveaza()
    assert not R.stare_atinsa and not m.ev("stare_runner_modificata")
