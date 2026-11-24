"""Taburile echipei se deschid în același timp: pornirea unui agent (agy, vibe) are așteptări fixe de ~12 s."""
import threading

import graf

A = {"id": "a", "tip": "cod", "brief": "Scrie a.txt.", "iesiri": ["a.txt"], "verificare": "test -f a.txt"}


def echipa(m, agenti):
    m.scrie([A], echipa=agenti)
    m.R = graf.Rulare(m.gfile, resume=False)
    return m.R


def porneste_cu_bariera(monkeypatch, n, esueaza=()):
    """Înlocuiește `porneste`: fiecare apel așteaptă la barieră până sosesc `n` apeluri deodată.
    Pe codul secvențial bariera expiră (BrokenBarrierError), deci pornirea eșuează."""
    bariera, in_zbor, maxim, lock = threading.Barrier(n, timeout=5), [0], [0], threading.Lock()
    real = graf.Rulare.porneste

    def porneste(self, agent, eticheta):
        with lock:
            in_zbor[0] += 1
            maxim[0] = max(maxim[0], in_zbor[0])
        try:
            bariera.wait()
            if agent in esueaza:
                raise RuntimeError("nu pornește")
            return real(self, agent, eticheta)
        finally:
            with lock:
                in_zbor[0] -= 1

    monkeypatch.setattr(graf.Rulare, "porneste", porneste)
    return maxim


def test_taburile_echipei_se_deschid_in_acelasi_timp(m, monkeypatch):
    maxim = porneste_cu_bariera(monkeypatch, 3)
    R = echipa(m, ["slab", "mediu", "tare"])
    R.formeaza_echipa()
    assert maxim[0] == 3
    assert list(R.echipa) == ["slab", "mediu", "tare"] and not R.nu_pornesc
    assert len(m.ev("deschis")) == 3 and not m.ev("pornire_esuata")


def test_un_agent_care_nu_porneste_nu_opreste_ceilalti(m, monkeypatch):
    porneste_cu_bariera(monkeypatch, 3, esueaza={"mediu"})
    R = echipa(m, ["slab", "mediu", "tare"])
    R.formeaza_echipa()
    assert list(R.echipa) == ["slab", "tare"] and R.nu_pornesc == {"mediu"}
    assert [e["agent"] for e in m.ev("pornire_esuata")] == ["mediu"]
    assert "nu pornește" in m.ev("pornire_esuata")[0]["err"]
    assert sorted(e["agent"] for e in m.ev("deschis")) == ["slab", "tare"]


def test_preluat_si_sarit_ca_inainte(m, monkeypatch):
    from graf import herdr
    t = herdr("tab", "create", "--workspace", "w16", "--label", "mediu", "--cwd", str(m.dir))
    deschise = []
    real = graf.Rulare.porneste
    monkeypatch.setattr(graf.Rulare, "porneste",
                        lambda self, a, e: deschise.append(a) or real(self, a, e))
    R = echipa(m, ["slab", "mediu", "tare"])
    R.sa["tare"] = {"epuizat_pana": "2999-01-01T00:00:00"}
    R.formeaza_echipa()
    assert deschise == ["slab"]
    assert R.echipa["mediu"]["tab"] == t["tab"]["tab_id"] and R.echipa["mediu"]["ocupat"] is None
    assert m.ev("preluat")[0]["agent"] == "mediu"
    assert m.ev("sarit")[0]["agent"] == "tare" and "epuizat" in m.ev("sarit")[0]["motiv"]
    assert list(R.echipa) == ["slab", "mediu"] and not R.nu_pornesc


def test_ordinea_echipei_urmeaza_rulare_echipa(m, monkeypatch):
    """Primul din listă termină ultimul; cel preluat e la mijloc; echipa rămâne în ordinea din rulare."""
    from graf import herdr
    herdr("tab", "create", "--workspace", "w16", "--label", "mediu", "--cwd", str(m.dir))
    gata = threading.Event()
    real = graf.Rulare.porneste

    def porneste(self, agent, eticheta):
        if agent == "slab":
            assert gata.wait(5)  # „slab” termină după „tare”
        r = real(self, agent, eticheta)
        if agent == "tare":
            gata.set()
        return r

    monkeypatch.setattr(graf.Rulare, "porneste", porneste)
    R = echipa(m, ["slab", "mediu", "tare", "jude"])
    R.formeaza_echipa()
    assert list(R.echipa) == ["slab", "mediu", "tare", "jude"]
