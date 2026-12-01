"""Un agent care scrie în `_graf/stare.json` sau în `graf.yaml` (aprobări, plan autorizat) nu era văzut:
`scrieri_in_afara` sare `_graf/`. Runner-ul ține hash-ul a ce a scris: o schimbare din afară oprește pornirea nodurilor
noi, iar fișierele se refac din memorie (revizia PR #77, punctul rămas deschis)."""
import json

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
