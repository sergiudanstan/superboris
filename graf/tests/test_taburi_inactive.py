"""Taburile de echipă care au terminat și stau degeaba se închid (cerut de utilizator pe 29.11.2026: „de multe ori nu
se întâmplă nimic, pentru că unele taburi au terminat și pe urmă stăteau degeaba”). Dispecerul le evaluează la fiecare
tură: un tab liber de peste `tab_inactiv` secunde se închide; agentul primește un tab nou dacă mai ajunge la rând."""
import graf

A = {"id": "a", "tip": "mecanic", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt",
     "critic": 0, "agenti": ["slab"], "doar": True}


def inchise(m):
    return [x[2] for x in m.fals.apeluri if x[:2] == ("tab", "close")]


def rulare_cu_echipa(m, **rulare):
    m.scrie([A], **rulare)
    R = graf.Rulare(m.gfile, descopera=False)
    R.echipa = {"slab": {"pane": "p1", "tab": "t1", "ocupat": None}, "mediu": {"pane": "p2", "tab": "t2", "ocupat": "x"}}
    return R


def test_tabul_liber_peste_prag_se_inchide_iar_cel_ocupat_ramane(m):
    R = rulare_cu_echipa(m, tab_inactiv=60)
    R.inchide_taburi_inactive()                         # prima observație pornește ceasul, nu închide
    assert inchise(m) == [] and "slab" in R.echipa
    graf.time.sleep(61)
    R.inchide_taburi_inactive()
    assert inchise(m) == ["t1"] and "slab" not in R.echipa
    assert "mediu" in R.echipa                          # tabul care lucrează nu se atinge
    assert m.ev("tab_inactiv_inchis", agent="slab", tab="t1")


def test_ceasul_porneste_din_nou_cand_tabul_primeste_o_sarcina(m):
    R = rulare_cu_echipa(m, tab_inactiv=60)
    R.inchide_taburi_inactive()
    graf.time.sleep(50)
    R.echipa["slab"]["ocupat"] = "a"                    # a primit lucru: inactivitatea se anulează
    R.inchide_taburi_inactive()
    R.echipa["slab"]["ocupat"] = None
    R.inchide_taburi_inactive()
    graf.time.sleep(30)                                 # 80 s de la prima observație, dar doar 30 de inactivitate
    R.inchide_taburi_inactive()
    assert inchise(m) == []


def test_tab_inactiv_zero_opreste_regula(m):
    R = rulare_cu_echipa(m, tab_inactiv=0)
    R.inchide_taburi_inactive()
    graf.time.sleep(10_000)
    R.inchide_taburi_inactive()
    assert inchise(m) == [] and "slab" in R.echipa


def test_in_rulare_tabul_de_echipa_nefolosit_se_inchide(m):
    m.scrie([A], echipa=["slab", "mediu"], tab_inactiv=1)   # nodul cere doar `slab`: tabul lui `mediu` stă degeaba
    m.fals.dupa_prompt = lambda ctx: m.ceas.sleep(10)       # builderul ocupă timpul necesar expirării
    assert m.run() == 0
    assert m.ev("tab_inactiv_inchis", agent="mediu")
