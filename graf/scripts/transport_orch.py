"""Transportul orch (`rulare.transport: orch`): agenții pornesc prin API-ul pe socket al herdr, cu clientul copiat
din orch (`orch_nucleu/herdr.py`), nu prin CLI-ul `herdr` chemat proces cu proces.

Pasul 2 (03.12.2026) mută aici doar pornirea: tabul primește variabilele de mediu direct (`tab.create` cu `env`),
deci nu mai trebuie tastată o linie în shell și așteptată o secundă; `agent.start` prin API întoarce imediat
(`launch_pending`), așa că starea se așteaptă explicit, ca în `orch/spawner.py:_start_agent`. Politica (dialogul
de încredere, ce se face cu un agent blocat) rămâne în graf.py. Ținta comenzilor `agent.*` e panoul.
"""
from orch_nucleu.herdr import Herdr, HerdrError


class TransportOrch:
    def __init__(self, dormi, client=None):
        # pauzele trec prin ceasul runner-ului: în teste e cel virtual (o pauză reală ar opri suita)
        self.dormi = dormi
        self.h = client or Herdr()

    def deschide_tab(self, ws, eticheta, cwd, env):
        t = self.h.call("tab.create", workspace_id=ws, label=eticheta, cwd=cwd, env=env, focus=False)
        return t["root_pane"]["pane_id"], t["tab"]["tab_id"]

    def stare(self, pane):
        return self.h.call("agent.get", target=pane).get("agent", {}).get("agent_status", "unknown")

    def porneste_agent(self, nume, kind, pane, args, timeout_ms=120000):
        """Pornește agentul și întoarce starea lui după pornire (`idle` sau `blocked`). Shell-ul unui tab nou poate
        să nu fie încă la prompt: se reîncearcă doar cât agentul nu e înregistrat în panou; odată înregistrat,
        comanda nu se mai trimite (altfel s-ar tasta de mai multe ori)."""
        for i in range(20):
            try:
                self.h.call("agent.start", name=nume, kind=kind, pane_id=pane, args=list(args), timeout_ms=timeout_ms)
                break
            except HerdrError:
                try:
                    self.stare(pane)
                    break  # pornirea a fost acceptată, doar n-a ajuns încă gata
                except HerdrError:
                    pass
                if i == 19:
                    raise
                self.dormi(0.5)
        r = self.h.call("agent.wait", target=pane, until=["idle", "blocked"], timeout_ms=timeout_ms)
        return r.get("agent", {}).get("agent_status", "unknown")

    def asteapta_sa_nu_fie_blocat(self, pane, secunde=60):
        """După un dialog închis: `agent.wait(until idle)` pornit pe un agent blocat nu se mai întoarce (văzut în orch,
        rularea 86edbf), deci starea se citește direct, la o secundă, cu limită."""
        for _ in range(secunde):
            st = self.stare(pane)
            if st != "blocked":
                return st
            self.dormi(1)
        return "blocked"

    def inchide_tab(self, tab):
        try:
            self.h.call("tab.close", tab_id=tab)
        except HerdrError:
            pass
