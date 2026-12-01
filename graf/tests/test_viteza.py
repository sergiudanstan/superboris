"""Runner-ul se adaptează la viteza fiecărui agent: modelele nu lucrează la fel de repede (cerut de utilizator,
24.11.2026). Ține minte cât durează fiecare agent pe fiecare fel de sarcină, își potrivește limita după asta și nu
oprește pe cineva care și-a scris deja rezultatul."""
import json
import re
from pathlib import Path

import pytest

A = {"id": "a", "tip": "cod", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt"}
SARCINA = "Fă un modul care adună două numere."


def tine(m, agent, fel, cat=None, nod=None):
    """Agentul lucrează la sarcinile de felul `fel` fără să răspundă: mereu, sau `cat` secunde virtuale de la primire."""
    vechi, sosit = m.fals.retine or (lambda ctx: False), {}

    def retine(ctx):
        if vechi(ctx):
            return True
        if not (ctx.fel == fel and ctx.agent == agent and nod in (None, ctx.nod)):
            return False
        t0 = sosit.setdefault(ctx.brief_path, m.ceas.time())
        return cat is None or m.ceas.time() - t0 < cat

    m.fals.retine = retine


def istoric(m, **durate):
    """Scrie în stare_agenti.json duratele deja măsurate: istoric(m, tare={"critic": [60, 60, 60]})."""
    (m.skill / "stare_agenti.json").write_text(json.dumps({a: {"durate": d} for a, d in durate.items()}), encoding="utf-8")


def ruleaza(m, *noduri, **rulare):
    m.scrie(list(noduri) or [A], **rulare)
    assert m.run() == 0
    return [(e["nod"], e["de_la"], e["motiv"]) for e in m.ev("predare")], [e["critic"] for e in m.ev("critic_aprobat")]


# ---------- nu se oprește cine și-a scris deja rezultatul ----------
def test_criticul_care_si_a_scris_verdictul_nu_e_oprit(m):
    """Pe viu: vibe a fost oprit la 312 s cu raportul scris, la o ultimă corectură; înlocuitorul l-a refăcut în 400 s."""
    def scrie_verdictul_din_prima_clipa(ctx):
        if (ctx.fel, ctx.agent) == ("critic", "mediu"):
            Path(re.search(r"`([^`\s]*/raspunsuri/[^`\s]+)`", ctx.brief)[1]).write_text("APROBAT\n", encoding="utf-8")

    m.fals.dupa_prompt = scrie_verdictul_din_prima_clipa
    tine(m, "mediu", "critic", 700)                         # mai are de încheiat: semnul „gata” vine abia la 700 s
    assert ruleaza(m) == ([], ["mediu"])


def test_raportul_ramas_de_la_incercarea_dinainte_nu_tine_loc_de_rezultat(m):
    from mostre import MOSTRE

    def cerinte(ctx):                                       # prima încercare lasă un raport fără secțiuni
        (ctx.gd / "cerinte.md").write_text("# fără secțiuni\n" if ctx.nr == 1 else MOSTRE["cerinte.md"], encoding="utf-8")

    m.fals.builderi["an_cerinte"] = cerinte
    # la a doua încercare „slab” lucrează fără sfârșit: fișierul vechi există, dar nu l-a scris acum
    m.fals.retine = lambda ctx: (ctx.fel, ctx.nod, ctx.nr, ctx.agent) == ("builder", "an_cerinte", 2, "slab")
    m.scrie([], sarcina=SARCINA, analiza="lentile")
    assert m.cli("analiza", m.gfile) == 0
    ev = [json.loads(l) for l in (m.gd / "analiza" / "log" / "evenimente.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [(e["nod"], e["de_la"], e["motiv"]) for e in ev if e["ev"] == "predare"] == [("an_cerinte", "slab", "lent")]


# ---------- limita ține de felul sarcinii și de cât le ia celorlalți ----------
def test_analistul_are_de_doua_ori_timpul_unui_critic(m):
    tine(m, "slab", "builder", 450, nod="an_cerinte")       # 450 s: peste limita criticilor (300), sub a analiștilor (600)
    m.scrie([], sarcina=SARCINA, analiza="lentile")
    assert m.cli("analiza", m.gfile) == 0
    ev = [json.loads(l) for l in (m.gd / "analiza" / "log" / "evenimente.jsonl").read_text(encoding="utf-8").splitlines()]
    assert not [e for e in ev if e["ev"] == "predare"]


def test_limita_creste_cand_si_agentii_rapizi_au_nevoie_de_mult(m):
    istoric(m, tare={"critic": [200, 210, 190]})            # cel mai rapid înlocuitor are nevoie de ~200 s pe o critică
    tine(m, "mediu", "critic", 450)                         # 450 s < 3 × 200 s: nu merită oprit
    assert ruleaza(m) == ([], ["mediu"])


def test_fara_istoric_limita_ramane_cea_din_rulare(m):
    tine(m, "mediu", "critic", 450)
    assert ruleaza(m) == ([("a~critic0", "mediu", "lent")], ["tare"])


# ---------- runner-ul ține minte duratele ----------
def test_duratele_se_tin_minte_pe_agent_si_pe_fel_de_sarcina(m):
    tine(m, "mediu", "critic", 100)
    ruleaza(m)
    sa = json.loads((m.skill / "stare_agenti.json").read_text(encoding="utf-8"))
    # secunde în care a fost văzut lucrând (ceasul de test e comun firelor, deci numărul e mai mic decât cele 100 s)
    assert 10 <= sa["mediu"]["durate"]["critic"][-1] <= 105
    assert sa["slab"]["durate"]["cod"] == [1]              # builderul a răspuns pe loc


def test_agentul_oprit_ca_lent_ramane_in_istoric_cu_timpul_la_care_a_fost_oprit(m):
    tine(m, "mediu", "critic")
    ruleaza(m)
    sa = json.loads((m.skill / "stare_agenti.json").read_text(encoding="utf-8"))
    assert sa["mediu"]["durate"]["critic"][-1] >= 300


# ---------- cei mult mai lenți decât colegii trec la urmă (doar la critici și analiști) ----------
def test_criticul_masurat_mult_mai_lent_e_lasat_la_urma(m):
    istoric(m, mediu={"critic": [900, 840, 870]}, tare={"critic": [60, 70, 65]})
    assert ruleaza(m) == ([], ["tare"])                     # lanțul e [slab, mediu, tare, jude]; builderul e slab


@pytest.mark.parametrize("durate", [[150, 160, 170], [400]])  # nu de trei ori mai lent; sau o singură măsurătoare
def test_criticul_putin_mai_lent_isi_pastreaza_locul(m, durate):
    istoric(m, mediu={"critic": durate}, tare={"critic": [60, 70, 65]})
    assert ruleaza(m) == ([], ["mediu"])


def test_ordinea_builderilor_si_a_meta_agentului_nu_tine_de_viteza(m):
    istoric(m, slab={"cod": [900, 900, 900], "meta": [900, 900, 900]}, mediu={"cod": [10, 10, 10]},
            metaa={"meta": [900, 900, 900]}, tare={"meta": [10, 10, 10]})
    m.scrie([A, dict(A, id="b", iesiri=["b.txt"], verificare="test -f b.txt", depinde_de=["a"])], meta="mereu")
    assert m.run() == 0
    assert m.stare()["noduri"]["a"]["agent_final"] == "slab"   # lanțul builderilor e scară de escaladare, nu clasament
    assert m.ev("meta_decizie")[0]["agent"] == "metaa"         # ordinea Meta-Agentului e hotărâtă de utilizator
