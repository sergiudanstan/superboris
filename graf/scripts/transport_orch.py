"""Transportul orch (`rulare.transport: orch`): agenții pornesc prin API-ul pe socket al herdr, cu clientul copiat
din orch (`orch_nucleu/herdr.py`), nu prin CLI-ul `herdr` chemat proces cu proces.

Pasul 2 (03.12.2026) mută aici doar pornirea: tabul primește variabilele de mediu direct (`tab.create` cu `env`),
deci nu mai trebuie tastată o linie în shell și așteptată o secundă; `agent.start` prin API întoarce imediat
(`launch_pending`), așa că starea se așteaptă explicit, ca în `orch/spawner.py:_start_agent`. Politica (dialogul
de încredere, ce se face cu un agent blocat) rămâne în graf.py. Ținta comenzilor `agent.*` e panoul.
"""
import queue
import threading

from orch_nucleu.herdr import Herdr, HerdrError


class Urmaritor:
    """Starea agentului dintr-un panou, pe evenimente (`pane.agent_status_changed`, pasul 3, 03.12.2026). Un fir citește
    abonarea și pune stările într-o coadă; runner-ul o golește fără să aștepte (`noi`), deci ceasul lui rămâne singurul
    care doarme. herdr nu trimite EOF când panoul se închide: `inchide()` deblochează cititorul (CancelIoEx)."""

    def __init__(self, h, pane):
        self.sub = h.subscribe([{"type": "pane.agent_status_changed", "pane_id": pane}])
        self.q, self.ultima = queue.Queue(), None
        self.la_stare = None  # chemat cu fiecare stare nouă (pasul 4: oglinda MQTT); o eroare a lui nu oprește nimic
        threading.Thread(target=self._citeste, daemon=True, name=f"urmaritor-{pane}").start()

    def _citeste(self):
        try:
            for e in self.sub:
                st = (e.get("data") or {}).get("agent_status")
                if st:
                    self.q.put(st)
        except Exception:
            pass  # abonarea s-a rupt: runner-ul are verificarea directă la 30 s

    def noi(self):
        """Stările sosite de la ultima citire (în ordine); `ultima` rămâne cea mai nouă."""
        st = []
        while True:
            try:
                st.append(self.q.get_nowait())
            except queue.Empty:
                break
        if st:
            self.ultima = st[-1]
            if self.la_stare:
                try:
                    self.la_stare(self.ultima)
                except Exception:
                    pass
        return st

    def inchide(self):
        self.sub.close()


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
        st = r.get("agent", {}).get("agent_status", "unknown")
        # Banca (03.12.2026): `idle` a venit înainte ca Claude să-și deseneze caseta, iar sarcina a ajuns în PowerShell;
        # agentul era predat ca „tăcut” după ~95 s. Agentul e gata abia când caseta ❯ e pe ecran (ca `agent start`
        # din CLI, care așteaptă `interactive_ready`). Fără ea în 60 s, pornirea cade și nodul se predă.
        if st == "idle" and not self.asteapta_caseta(pane):
            return "fara_caseta"
        return st

    def asteapta_caseta(self, pane, secunde=60):
        for _ in range(secunde * 2):
            r = self.h.call("pane.read", pane_id=pane, source="visible", lines=40, format="text")
            text = (r.get("read") or {}).get("text", "") if isinstance(r, dict) else str(r)
            if any(l.lstrip().startswith("❯") for l in text.splitlines()):
                return True
            self.dormi(0.5)
        return False

    def asteapta_sa_nu_fie_blocat(self, pane, secunde=60):
        """După un dialog închis: `agent.wait(until idle)` pornit pe un agent blocat nu se mai întoarce (văzut în orch,
        rularea 86edbf), deci starea se citește direct, la o secundă, cu limită."""
        for _ in range(secunde):
            st = self.stare(pane)
            if st != "blocked":
                return st
            self.dormi(1)
        return "blocked"

    def urmareste(self, pane):
        return Urmaritor(self.h, pane)

    def inchide_tab(self, tab):
        try:
            self.h.call("tab.close", tab_id=tab)
        except HerdrError:
            pass
