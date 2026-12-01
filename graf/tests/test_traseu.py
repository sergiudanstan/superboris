"""Alegerea automată a traseului (0.7.0). Cerută de utilizator pe 02.12.2026, după testul pe fișa five-bar
(~/Downloads/Test_Plan_Superboris_FiveBar_2026-12-01): planul a adus +12…+26 puncte, criticul peste un plan bun +1,
iar graful complet costă mai mult decât lucrul pe un singur livrabil scurt."""
import json
import subprocess
import sys

import pytest

import graf


@pytest.mark.parametrize("livrabile,module,minute,traseu", [
    (1, 1, 10, "direct"),                        # fișa five-bar: o pagină, un builder, ~3 min
    (1, 1, graf.PRAG_MINUTE_DIRECT, "direct"),   # pragul e inclus
    (1, 1, graf.PRAG_MINUTE_DIRECT + 1, "complet"),
    (1, 2, 10, "complet"),                       # părți care trebuie să se potrivească
    (2, 1, 10, "complet"),                       # mai multe livrabile
])
def test_traseul_dupa_marimea_sarcinii(livrabile, module, minute, traseu):
    t, motiv = graf.alege_traseu(livrabile, module, minute)
    assert t == traseu and motiv


@pytest.mark.parametrize("mod,analiza,traseu", [
    ("rapid", "auto", "rapid"),      # modul rapid rămâne doar la cerere (nu e ales automat)
    ("complet", "auto", "complet"),
    ("auto", "da", "complet"),       # analiza cerută explicit nu se sare
    ("auto", "nu", "direct"),
])
def test_cererea_utilizatorului_bate_marimea(mod, analiza, traseu):
    assert graf.alege_traseu(1, 1, 5, mod=mod, analiza=analiza)[0] == traseu


@pytest.mark.parametrize("args", [(0, 1, 5), (1, 0, 5), (1, 1, 0), (1, 1, 5, "repede"), (1, 1, 5, "auto", "poate")])
def test_intrari_invalide_se_refuza(args):
    with pytest.raises(ValueError):
        graf.alege_traseu(*args)


def test_cli_scrie_json():
    r = subprocess.run([sys.executable, "-B", str(graf.SKILL / "scripts" / "graf.py"), "traseu",
                        "--livrabile", "1", "--module", "1", "--minute", "10"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    o = json.loads(r.stdout)
    assert o["traseu"] == "direct" and o["motiv"]
    for rau in (["--livrabile", "x"], ["--livrabile", "1", "--module", "1"],                 # lipsește --minute
                ["--livrabile", "1", "--module", "1", "--minute", "10", "--livrabile", "3"],  # flag dublat
                ["--livrabile", "1", "--module", "1", "--minute", "1_0"]):                # doar cifre ASCII
        r = subprocess.run([sys.executable, "-B", str(graf.SKILL / "scripts" / "graf.py"), "traseu", *rau],
                           capture_output=True, text=True)
        assert r.returncode != 0 and "traseu:" in r.stderr, (rau, r.stdout)


def test_planul_il_scrie_doar_opus():
    """Cerut de utilizator pe 02.12.2026: „planul cel mai bun îl face un model pe un efort mai mare și pe un nivel
    superior, gen Opus 5.5 … planul nu îl face Sonnet”. Nici ca rezervă la preluare."""
    import yaml
    cfg = yaml.safe_load((graf.SKILL / "agenti.yaml").read_text(encoding="utf-8"))
    for lant in (cfg["rutare"]["planner"], cfg["preluare"]["planner"]):
        assert lant[0] == "claude-opus-xhigh", lant
        assert all("--model" in cfg["agenti"][x]["args"] and "opus" in cfg["agenti"][x]["args"] for x in lant), lant


# ---------- regula ține și la rulare, nu doar în agenti.yaml (revizia PR #101) ----------
A_NOD = {"id": "a", "tip": "mecanic", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt", "critic": 0}
SONNET = {"kind": "shell", "plata": "test", "cmd": "fals", "familie": "gama", "args": ["--model", "sonnet"]}


def test_meta_nu_poate_pune_sonnet_la_planner_sau_analiza(m):
    m.agenti(agenti={"tare": SONNET})
    m.scrie([A_NOD])
    R = graf.Rulare(m.gfile, reia=False)
    R.sa["_rutare_meta"] = {"planner": ["tare", "mediu"], "analiza": ["tare"], "cod": ["tare", "mediu"]}
    assert R.lant({}, "planner") == ["mediu"]
    assert "tare" not in R.lant({}, "analiza")          # doar Sonnet de la Meta: rămâne lanțul din yaml, filtrat
    assert R.lant({}, "cod")[0] == "tare"               # builderii pot fi Sonnet


def test_analistul_lent_nu_e_inlocuit_de_sonnet(m):
    import json
    from test_critic_lent import tine
    m.agenti(agenti={"tare": SONNET})                    # „tare” e primul din lanțul `rapid` de test
    tine(m, "slab", "builder", nod="an_cerinte")
    m.scrie([], sarcina="Fă un modul care adună două numere.", analiza="lentile")
    assert m.cli("analiza", m.gfile) == 0
    ev = [json.loads(l) for l in (m.gd / "analiza" / "log" / "evenimente.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [(e["nod"], e["de_la"]) for e in ev if e["ev"] == "predare"] == [("an_cerinte", "slab")]
    agenti_analiza = {e["agent"] for e in ev if e["ev"] == "aprobat" and e["nod"].startswith("an")}
    assert agenti_analiza and "tare" not in agenti_analiza
