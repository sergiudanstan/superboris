"""Contractele între noduri paralele (`contract_de_la`, 0.7.12): B pornește deodată cu A și primește prin canal doar
valoarea de care are nevoie, în loc să aștepte cu `depinde_de` toată lucrarea lui A. B se aprobă doar după ce a citit
toate mesajele lui A; dacă A schimbă valoarea după aprobarea lui B, B se reia."""
import threading
import time

import pytest

import audit
import canal
import graf

A = {"id": "a", "tip": "mecanic", "brief": "scrie a.txt", "iesiri": ["a.txt"]}


def B(**k):
    return {"id": "b", "tip": "mecanic", "brief": "scrie b.txt", "iesiri": ["b.txt"],
            "contract_de_la": {"a": "portul serverului"}, **k}


def test_poarta_contractelor():
    ok = {"a": A, "b": B()}
    assert graf.probleme_contract(ok) == []
    assert graf.probleme_plan(ok)["erori"] == []
    strabun = {"a": A, "b": B(depinde_de=["a"])}
    assert any("depinde" in e for e in graf.probleme_plan(strabun)["erori"])
    urmas = {"a": {**A, "depinde_de": ["b"]}, "b": B()}
    assert any("depinde" in e for e in graf.probleme_contract(urmas))
    assert any("nu există" in e for e in graf.probleme_contract({"b": B()}))
    assert any("dicționar" in e for e in graf.probleme_contract({"a": A, "b": B(contract_de_la=["a"])}))
    assert any("dicționar" in e for e in graf.probleme_contract({"a": A, "b": B(contract_de_la={"a": " "})}))


def test_contract_cu_urmas_e_refuzat_la_incarcare(m):
    m.scrie([{**A, "depinde_de": ["b"]}, B()])
    with pytest.raises(ValueError, match="contractul de la a"):
        m.run()


def test_briefurile_spun_cine_da_si_cine_primeste(m, monkeypatch):
    monkeypatch.delenv("SUPERBORIS_CANAL", raising=False)
    m.scrie([A, B()])  # fără `canal: mqtt`: contractul pornește singur canalul
    R = graf.Rulare(m.gfile)
    assert R.canal == "niciunul" and R.canal_activ()
    ta = R.scrie_brief("a", 1, 1, "").read_text(encoding="utf-8")
    tb = R.scrie_brief("b", 1, 1, "").read_text(encoding="utf-8")
    assert "### Contracte pe care le dai" in ta and "către `b`: portul serverului" in ta
    assert "### Contracte pe care le primești" in tb and "`a`: portul serverului" in tb
    assert "Contracte pe care le primești" not in ta and "Contracte pe care le dai" not in tb


def _producator(valoare):
    trimis = []

    def a(ctx):
        if not trimis:  # valoarea se trimite o dată; o iterație nouă a producătorului nu o repetă
            trimis.append(1)
            canal.trimite(ctx.gd, "a", "b", valoare)
        (ctx.dir / "a.txt").write_text(valoare + "\n", encoding="utf-8")
    return a


def _consumator(apeluri, citeste=lambda k: True):
    def b(ctx):
        apeluri.append(ctx.brief)
        if citeste(len(apeluri)):
            for _ in range(200):  # producătorul rulează deodată: valoarea sosește după un timp
                got = canal.inbox(ctx.gd, "b")
                if got:
                    (ctx.dir / "b.txt").write_text(got[-1]["text"] + "\n", encoding="utf-8")
                    return
                time.sleep(0.02)
        (ctx.dir / "b.txt").write_text("ghicit\n", encoding="utf-8")
    return b


def test_nodurile_ruleaza_deodata_si_contractul_ajunge(m, monkeypatch):
    monkeypatch.setenv("SUPERBORIS_MQTT", "off")
    apeluri = []
    m.fals.builderi.update(a=_producator("PORT=8080"), b=_consumator(apeluri))
    m.scrie([A, B()])
    assert m.run() == 0
    assert (m.dir / "b.txt").read_text(encoding="utf-8").strip() == "PORT=8080"
    # herdr-ul fals rulează builderii pe rând: dacă b a lucrat înaintea lui a, poarta l-a trimis înapoi, iar valoarea
    # finală e tot cea din contract (cu agenți reali, ei lucrează deodată: proba reală din 03.12.2026)
    assert all(e["nod"] == "b" for e in m.ev("contract_nesatisfacut"))


def _trimite_inainte_de_b(m, valoare):
    """Valoarea lui a e în cutie înainte ca b să lucreze (o rulare nouă mută cutia veche deoparte, deci nu înainte de run)."""
    def dupa(ctx):
        if ctx.nod == "b" and ctx.fel == "builder" and not canal.citeste(ctx.gd, "b"):
            canal.trimite(ctx.gd, "a", "b", valoare)
    m.fals.dupa_prompt = dupa


def test_consumatorul_care_nu_citeste_nu_se_aproba(m, monkeypatch):
    monkeypatch.setenv("SUPERBORIS_MQTT", "off")
    _trimite_inainte_de_b(m, "PORT=8080")
    apeluri = []
    m.fals.builderi["b"] = _consumator(apeluri, citeste=lambda k: k >= 2)  # prima dată ghicește
    m.scrie([A, B(max_iter=1)])  # runda de citit mesaje nu consumă bugetul: și cu o singură iterație se aprobă
    assert m.run() == 0
    e, = m.ev("contract_nesatisfacut")
    assert e["nod"] == "b" and "necitite" in e["mesaj"]
    assert len(apeluri) == 2 and "## Contractele nu sunt încheiate" in apeluri[1]
    assert not any(x["ev"] == "escaladare" for x in m.ev(nod="b"))  # nu e vina builderului


def _trimite_la(monkeypatch, nod, status, valoare):
    """Producătorul schimbă valoarea exact când `nod` ajunge în `status` (ordinea, fără fire ținute în builder)."""
    vechi, trimis = graf.Rulare.trece, []
    critici_initiali = graf.Rulare.critici
    schimbat = threading.Event()

    def critici(self, nid, *args, **kwargs):
        # Producătorul publică după schimbare, indiferent de ordinea firelor din test.
        if nid == "a":
            assert schimbat.wait(timeout=5), f"{nod} nu a ajuns la {status}"
        return critici_initiali(self, nid, *args, **kwargs)

    def trece(self, nid, st, **k):
        rez = vechi(self, nid, st, **k)
        if (nid, st) == (nod, status) and not trimis:
            trimis.append(1)
            canal.trimite(self.gd, "a", "b", valoare)
            schimbat.set()
        return rez
    monkeypatch.setattr(graf.Rulare, "trece", trece)
    monkeypatch.setattr(graf.Rulare, "critici", critici)
    return trimis


def test_contract_schimbat_dupa_aprobare_reia_consumatorul(m, monkeypatch):
    monkeypatch.setenv("SUPERBORIS_MQTT", "off")
    apeluri = []
    _trimite_inainte_de_b(m, "PORT=8080")  # prima valoare e deja în cutie: b se aprobă din prima iterație
    m.fals.builderi["b"] = _consumator(apeluri)
    trimis = _trimite_la(monkeypatch, "b", "aprobat", "PORT=9090")
    m.scrie([A, B()])
    assert m.run() == 0 and trimis
    assert m.ev("contract_schimbat", producator="a")
    assert len(apeluri) == 2 and "Contractul de la `a` s-a schimbat" in apeluri[1]
    assert (m.dir / "b.txt").read_text(encoding="utf-8").strip() == "PORT=9090"


def test_contract_schimbat_cu_avalul_pornit_ajunge_in_audit(m, monkeypatch):
    monkeypatch.setenv("SUPERBORIS_MQTT", "off")
    C = {"id": "c", "tip": "mecanic", "brief": "scrie c.txt", "iesiri": ["c.txt"], "depinde_de": ["b"]}
    _trimite_inainte_de_b(m, "PORT=8080")
    m.fals.builderi["b"] = _consumator([])
    trimis = _trimite_la(monkeypatch, "c", "ruleaza", "PORT=9090")
    m.scrie([A, B(), C])
    assert m.run() == 2 and trimis
    assert m.ev("contract_schimbat_tarziu", producator="a") and not m.ev("contract_schimbat")
    raport = audit.construieste(m.R)
    assert not raport["complet"]
    assert any("consumatorul și avalul trebuie revalidate" in x for x in raport["probleme"])
    assert m.cli("resume", m.gfile) == 0
    assert (m.dir / "b.txt").read_text(encoding="utf-8").strip() == "PORT=9090"
    assert all(len(m.ev("aprobat", nod=nid)) == 2 for nid in ("b", "c"))
    assert m.cli("audit", m.gfile) == 0


def test_reluarea_consumatorului_are_bugetul_intreg(m, monkeypatch):
    """Revizia #115: fără `iter=0`, un consumator cu `max_iter: 1` reluat pica pe loc cu `max_iter`."""
    monkeypatch.setenv("SUPERBORIS_MQTT", "off")
    apeluri = []
    _trimite_inainte_de_b(m, "PORT=8080")
    m.fals.builderi["b"] = _consumator(apeluri)
    _trimite_la(monkeypatch, "b", "aprobat", "PORT=9090")
    m.scrie([A, B(max_iter=1)])
    assert m.run() == 0 and m.ev("contract_schimbat", producator="a") and len(apeluri) == 2


def test_producatorul_cazut_fara_contract_opreste_consumatorul_repede(m, monkeypatch):
    monkeypatch.setenv("SUPERBORIS_MQTT", "off")
    apeluri = []
    m.fals.builderi["b"] = _consumator(apeluri, citeste=lambda k: False)
    m.fals.critici["a"] = ["MODIFICARI\n- nu"] * 6  # a nu se aprobă și nu trimite nimic
    m.scrie([A, B()])
    assert m.run() == 2
    assert m.stare()["noduri"]["b"]["cauza"] == "contract_esuat" and len(apeluri) == 1


def test_contract_schimbat_intre_poarta_si_aprobare_reia_consumatorul(m, monkeypatch):
    """Revizia #115: o valoare nouă sosită după poartă, înainte de `aprobat`, nu se pierde."""
    import verificare
    monkeypatch.setenv("SUPERBORIS_MQTT", "off")
    apeluri, trimis = [], []
    _trimite_inainte_de_b(m, "PORT=8080")
    m.fals.builderi["b"] = _consumator(apeluri)
    vechi = verificare.ingheata

    def ingheata(R, nid):
        if nid == "b" and not trimis:
            trimis.append(1)
            canal.trimite(R.gd, "a", "b", "PORT=9090")
        return vechi(R, nid)
    monkeypatch.setattr(verificare, "ingheata", ingheata)
    m.fals.critici["a"] = ["MODIFICARI\n- mai lucrează"]
    m.scrie([A, B()])
    assert m.run() == 0 and trimis
    assert m.ev("contract_schimbat", la="aprobare") and len(apeluri) == 2
    assert (m.dir / "b.txt").read_text(encoding="utf-8").strip() == "PORT=9090"


def test_rularea_noua_muta_cutia_veche_iar_resume_o_pastreaza(m, monkeypatch):
    monkeypatch.setenv("SUPERBORIS_MQTT", "off")
    m.scrie([A])
    canal.trimite(m.gd, "a", "b", "vechi")
    graf.Rulare(m.gfile, resume=True)
    assert canal.citeste(m.gd, "b")
    graf.Rulare(m.gfile)
    assert not canal.citeste(m.gd, "b") and list((m.gd / "mesaje.vechi").glob("*/mesaje.jsonl"))


def test_inbox_toate_muta_cursorul(tmp_path, monkeypatch):
    monkeypatch.setenv("SUPERBORIS_MQTT", "off")
    canal.trimite(tmp_path, "a", "b", "x")
    assert [x["text"] for x in canal.inbox(tmp_path, "b", toate=True)] == ["x"]
    assert canal._noi(tmp_path, "b")[1] == []  # văzut: poarta contractului nu-l mai crede necitit
