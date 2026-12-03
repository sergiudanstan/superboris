"""Ham de test pentru graf.py: un herdr fals și agenți scriptați.

Rulările întregi merg în secunde, fără taburi reale și fără cotă:
- `HerdrFals` înlocuiește funcția `graf.herdr` (taburi, panouri, prompturi);
- la fiecare prompt, „agentul” citește brieful și scrie pe loc ieșirile, răspunsul și fișierul gata;
- `graf.SKILL` arată spre o copie temporară a șabloanelor, cu agenți de test din familii diferite;
- timpul e virtual (`Ceas`): `sleep(s)` avansează ceasul cu `s`, deci tăcerile de 90 s durează milisecunde.
"""
import json
import os
import re
import shutil
import sys

# Fără .pyc lângă teste: mostrele de secrete din ele ar declanșa scanarea de secrete a runner-ului.
sys.dont_write_bytecode = True
import threading
import time as _time
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

GRAF = Path(__file__).resolve().parent.parent  # folderul skill-ului graf
sys.path.insert(0, str(GRAF / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import graf  # noqa: E402
from mostre import MOSTRE  # noqa: E402

HERDR_REAL = graf.herdr

AGENTI = """
agenti:
  slab:  {kind: shell, plata: test, cmd: fals, familie: alfa}
  slab2: {kind: shell, plata: test, cmd: fals, familie: alfa}
  mediu: {kind: shell, plata: test, cmd: fals, familie: beta}
  tare:  {kind: shell, plata: test, cmd: fals, familie: gama}
  jude:  {kind: shell, plata: test, cmd: fals, familie: delta}
  metaa: {kind: shell, plata: test, cmd: fals, familie: omega}
rutare:
  mecanic:  [slab, mediu, tare]
  cod:      [slab, mediu, tare]
  continut: [mediu, tare]
  critic:   [slab, mediu, tare, jude]
  planner:  [tare, mediu]
  judecata: [jude, tare, mediu]
  meta:     [metaa, tare]
  analiza:  [slab, mediu, tare, jude]
  rapid:    [tare, jude]
"""


class Ceas:
    """Timp virtual, comun tuturor firelor. Peste 6 ore virtuale ridică o eroare: un runner care
    nu se mai oprește devine un test picat, nu un pytest agățat."""

    def __init__(self):
        self.t = self.t0 = 1_000_000.0
        self._l = threading.Lock()

    def sleep(self, s):
        with self._l:
            self.t += s
            if self.t - self.t0 > 6 * 3600:
                raise RuntimeError("ceas virtual: 6 ore fără sfârșit (buclă infinită?)")
        _time.sleep(0.001 if threading.current_thread() is threading.main_thread() and s == 2 else 0.00003)

    def time(self):
        with self._l:
            return self.t


_VERIFICA_ORIG = graf.Rulare.verifica


def _verifica_rapid(self, n, cwd=None, timeout=None):
    cmd = n.get("verificare")
    if cmd and (refuz := self.refuz_strict(n)):
        return refuz
    if cmd == "true":
        return True, "Comanda: `true` (exit 0)\n```\n\n```"
    if cmd == "false":
        return False, "Comanda: `false` (exit 1)\n```\n\n```"
    m = isinstance(cmd, str) and re.fullmatch(r"test -([fs]) ([A-Za-z0-9_./-]+)", cmd)
    if m and not graf.WINDOWS:
        p = Path(cwd or self.dir_lucru(n.get("id", "_"))) / m[2]
        ok = p.is_file() and (m[1] == "f" or p.stat().st_size > 0)
        return ok, f"Comanda: `{cmd}` (exit {0 if ok else 1})\n```\n\n```"
    if isinstance(cmd, str) and "verifica_analiza " in cmd and not graf.WINDOWS:
        import shlex
        tok = shlex.split(cmd)
        if len(tok) in (4, 6) and tok[2] == "verifica_analiza":
            f = Path(tok[3]).expanduser()
            fel = tok[5] if len(tok) == 6 and tok[4] == "--lentila" else "sinteza"
            if fel in graf.SECTIUNI_ANALIZA:
                prob = graf.probleme_analiza(graf.citeste_text(f), fel) if f.is_file() else [f"fișierul nu există: {f}"]
                if fel == "sinteza" and f.is_file():
                    prob += graf.probleme_limitari(f)
                if prob:
                    out = "INVALID:\n" + "\n".join(f"- {x}" for x in prob)
                    return False, f"Comanda: `{cmd}` (exit 1)\n```\n{out}\n```"
                out = f"OK: raport de analiză valid ({fel})"
                return True, f"Comanda: `{cmd}` (exit 0)\n```\n{out}\n```"
    return _VERIFICA_ORIG(self, n, cwd=cwd, timeout=timeout)


def fel_brief(nume):
    """(fel, nod, număr) după numele fișierului de brief."""
    for tipar, fel in ((r"_meta\.(\d+)\.md", "meta"), (r"_plan\.critic(\d+)\.md", "critic_plan")):
        m = re.fullmatch(tipar, nume)
        if m:
            return fel, "_meta" if fel == "meta" else "_plan", int(m[1])
    if nume == "_sistem.md":
        return "sistem", "_sistem", 0
    if nume == "_audit.md":
        return "audit", "_audit", 0
    for tipar, fel in ((r"(.+)\.critic\d+\.(\d+)\.md", "critic"), (r"(.+)\.opinie\d+\.(\d+)\.md", "opinie"),
                       (r"(.+)\.formal\.(\d+)\.md", "formal"),
                       (r"(.+)\.q(\d+)\.md", "raspuns"),
                       (r"(.+)\.(\d+)\.md", "builder")):
        m = re.fullmatch(tipar, nume)
        if m:
            return fel, m[1], int(m[2])
    raise AssertionError(f"brief necunoscut: {nume}")


class HerdrFals:
    """Înlocuitor pentru `graf.herdr(*a, raw=False, check=True)`."""

    def __init__(self):
        self.l = threading.RLock()
        self.n = 0
        self.taburi = {}      # tab_id -> {"label", "pane", "deschis"}
        self.panouri = {}     # pane_id -> {"agent", "text", "tab", "pornit"}
        self.prompturi = []   # (agent, fel, nod, numele briefului)
        self.critici = {}     # nod (sau "_plan") -> listă de răspunsuri, consumate în ordine; apoi APROBAT;
                              # cheia "<nod>.critic<k>" dă răspunsurile unui singur loc de critic (critici paraleli)
        self.opinii = {}      # nod -> răspunsurile celei de-a doua opinii (obiecția repetată); apoi APROBAT cu
                              # OBIECȚIA: NEÎNTEMEIATĂ;
                              # None = agentul termină fără să scrie răspunsul
        self.plan = {}        # indexul criticului de plan (0, 1) -> răspunsul lui; are întâietate față de `critici`
        self.sistem = []      # răspunsurile criticului de sistem; apoi APROBAT
        self.audit = []       # răspunsurile auditorului; apoi FARA_ANOMALII
        self.meta = []        # deciziile Meta-Agentului (dict sau text YAML); apoi „continua”
        self.builderi = {}    # nod -> funcție(ctx); implicit: creează ieșirile declarate
        self.epuizati = set()  # agenți care răspund cu un mesaj de cotă
        self.tacuti = set()    # agenți care nu răspund deloc
        self.fara_verdict = set()  # agenți care, ca critici, scriu doar GATA, fără fișierul de verdict (agy gpt-oss, 28.11.2026)
        self.banner = {}       # agent -> text deja pe ecran la deschiderea tabului
        self.dupa_prompt = None  # funcție(ctx), chemată după fiecare prompt recunoscut
        self.erori_start = {}    # agent -> listă de coduri de eroare date, pe rând, la `agent start`
        self.pierd_primul = set()  # agenți care pierd primul mesaj primit (ecran de întâmpinare)
        self.fara_activitate = set()  # agenți la care `agent prompt --wait` dă agent_prompt_stalled (promptul ajunge)
        self.fara_enter = set()  # agenți la care primul prompt rămâne netrimis în caseta `❯` (Enter pierdut, 03.12.2026)
        self.enter_tarziu = set()  # la fel, dar textul apare pe ecran abia la a doua citire (văzut pe viu, 03.12.2026)
        self.caseta_tarzie = {}  # agent -> câte citiri API ale ecranului până apare caseta ❯; un prompt trimis înainte
                                 # se pierde în shell (văzut în bancă pe transportul orch, 03.12.2026); -1 = niciodată
        self.stare_agent = {}    # agent -> starea raportată de herdr (implicit „unknown”)
        self.comenzi = []        # (agent, text) pentru mesajele care nu sunt sarcini (ex. comanda de reset)
        self.taste = []          # (agent, tastă) pentru tastele trimise (ex. oprirea turei unui agent lent)
        self.surzi = set()       # agenți a căror tură nu se oprește la tasta de oprire
        self.dublu = set()       # agenți care se opresc doar la două taste de oprire trimise împreună (ca opencode)
        self.integrari = ""     # textul lui `herdr integration status`
        self.morti = set()       # panouri în care agentul nu mai există: orice mesaj trimis acolo dă agent_not_found
        self.iesiti = set()      # panouri din care agentul a ieșit: a rămas shell-ul, care ar executa orice text primit
        self.nu_ruleaza = set()  # agenți la care `agent prompt` dă agent_not_running (văzut pe viu la grok, 27.11.2026)
        self.in_shell = []       # (panou, text): ce a ajuns într-un shell rămas fără agent
        self.shell = "zsh"       # argv0 al shell-ului rămas (pe Windows herdr dă calea întreagă, cu .exe)
        self.ca_shell = set()    # agenți vii pe care herdr îi raportează ca shell (pe Windows: un TUI necunoscut lui, ca vibe)
        self.cu_pid = False      # process-info spune și pid-ul shell-ului din panou, ca herdr-ul adevărat
        self.codare = "utf-8"    # codarea în care agenții scriu gata și răspunsurile („utf-16”: `>` din Windows PowerShell)
        self.ecran_miscator = set()  # agenți al căror ecran se schimbă la fiecare citire până primesc o sarcină (pornire)
        self.termina_la_oprire = set()  # agenți care își termină răspunsul chiar când primesc tasta de oprire
        self.retine = None       # funcție(ctx) -> True cât timp răspunsul la acel prompt trebuie ținut pe loc
        self._retinute = []      # (ctx, răspunde) pentru răspunsurile ținute; se dau la primul apel herdr de după
        self.apeluri = []        # argumentele fiecărui apel herdr, în ordine

    # ----- protocolul herdr -----
    def __call__(self, *a, raw=False, check=True, timeout=None):
        with self.l:
            self.apeluri.append(a)
            try:
                r = self._apel(a)
            except RuntimeError:
                if check:
                    raise
                r = None  # ca `graf.herdr(..., check=False)`: eroarea herdr nu urcă
            for x in [x for x in self._retinute if not self.retine(x[0])]:
                self._retinute.remove(x)
                x[1]()
            if getattr(self, "api", None):
                self.api.notifica()
        return ("" if r is None else r) if raw else (r or {})

    def _opt(self, a, nume):
        return a[a.index(nume) + 1] if nume in a else None

    def _apel(self, a):
        c = a[:2]
        if c == ("integration", "status"):
            return self.integrari
        if c in (("agent", "read"), ("agent", "get"), ("agent", "send-keys")):
            # ca herdr: comenzile `agent` cer un agent în panou; altfel sunt cele de panou
            if a[2] in self.morti or a[2] in self.iesiti:
                raise RuntimeError('herdr: {"error":{"code":"agent_not_found","message":"agent target %s not found"}}' % a[2])
            r = self._apel(("pane",) + a[1:])
            return {"agent": r["pane"]} if c[1] == "get" else r
        if c == ("agent", "prompt") and self.panouri.get(a[2], {}).get("agent") in self.nu_ruleaza:
            raise RuntimeError('herdr: {"error":{"code":"agent_not_running","message":"agent is no longer running '
                               'in the target pane"},"id":"cli:agent:prompt"}')
        if c == ("agent", "prompt") and self.panouri.get(a[2], {}).get("agent") in self.fara_enter | self.enter_tarziu:
            p = self.panouri[a[2]]
            p["caseta"] = a[3]  # textul stă în caseta de input; tura pornește abia la Enter
            if p["agent"] in self.enter_tarziu:  # textul apare pe ecran abia la a doua citire
                self.enter_tarziu.discard(p["agent"])
                p["caseta_ascunsa"] = 2
            else:
                self.fara_enter.discard(p["agent"])
                p["text"] += f"\n❯ {a[3]}\n"
            raise RuntimeError('herdr: {"error":{"code":"agent_prompt_stalled","message":"no agent activity"}}')
        if c == ("agent", "prompt") and self.panouri.get(a[2], {}).get("agent") in self.fara_activitate:
            self._prompt(self.panouri[a[2]], a[3])
            raise RuntimeError('herdr: {"error":{"code":"agent_prompt_stalled","message":"no agent activity"}}')
        if c == ("tab", "create"):
            self.n += 1
            tab, pane, label = f"wT:t{self.n}", f"wT:p{self.n}", self._opt(a, "--label")
            agent = label.split(" · ")[0]
            self.taburi[tab] = {"label": label, "pane": pane, "deschis": True}
            self.panouri[pane] = {"agent": agent, "text": self.banner.get(agent, ""), "tab": tab, "pornit": False}
            return {"root_pane": {"pane_id": pane}, "tab": {"tab_id": tab}}
        if c == ("tab", "list"):
            return {"tabs": [{"label": t["label"], "tab_id": i} for i, t in self.taburi.items() if t["deschis"]]}
        if c == ("pane", "list"):
            return {"panes": [{"tab_id": i, "pane_id": t["pane"]} for i, t in self.taburi.items() if t["deschis"]]}
        if c == ("tab", "close"):
            if a[2] in self.taburi:
                self.taburi[a[2]]["deschis"] = False
            return {}
        if c == ("pane", "get"):
            p = self.panouri.get(a[2])
            if not p or not self.taburi[p["tab"]]["deschis"]:
                raise RuntimeError("pane inexistent")
            lucreaza = any(x[0].pane is p for x in self._retinute)   # are un răspuns ținut pe loc: e în lucru
            return {"pane": {"agent_status": p.get("stare") or ("working" if lucreaza else
                                                               self.stare_agent.get(p["agent"], "unknown"))}}
        if c == ("pane", "read"):
            p = self.panouri[a[2]]
            if p.get("caseta_ascunsa"):
                p["caseta_ascunsa"] -= 1
                if not p["caseta_ascunsa"] and p.get("caseta"):
                    p["text"] += f"\n❯ {p['caseta']}\n"
            if p["agent"] in self.ecran_miscator and not p.get("primit"):
                p["text"] += "."
            return p["text"]
        if c == ("pane", "process-info"):
            pane = self._opt(a, "--pane")
            agent = self.panouri[pane]["agent"]
            info = {"foreground_processes": [{"argv0": self.shell if pane in self.iesiti or agent in self.ca_shell
                                              else agent}]}
            if self.cu_pid:
                info["shell_pid"] = self.pid_shell(pane)
            return {"process_info": info}
        if c in (("pane", "run"), ("agent", "prompt"), ("pane", "send-text")) and a[2] in self.iesiti:
            self.in_shell.append((a[2], a[3]))
            return ""
        if c in (("pane", "run"), ("agent", "prompt"), ("pane", "send-text")) and a[2] in self.morti:
            raise RuntimeError('herdr: {"error":{"code":"agent_not_found","message":"agent target %s not found"}}' % a[2])
        if c == ("pane", "run"):
            p = self.panouri[a[2]]
            if a[3].startswith("unalias ") or a[3] == graf.pregatire_panou():  # pregătirea panoului (pe Windows doar
                return ""                                              # `$env:INVATARE_OPRIT=…`): nu pornește nimic
            if not p["pornit"]:
                p["pornit"] = True  # prima comandă e pornirea agentului
                p["comanda"] = a[3]
            else:
                self._prompt(p, a[3])
            return ""
        if c in (("agent", "prompt"), ("pane", "send-text")):
            self._prompt(self.panouri[a[2]], a[3])
            return ""
        if c == ("pane", "send-keys"):
            p = self.panouri[a[2]]
            self.taste += [(p["agent"], k) for k in a[3:]]
            if "enter" in a[3:] and p.get("caseta"):  # Enter trimite textul rămas în caseta de input
                t = p.pop("caseta")
                p["text"] = p["text"].replace(f"\n❯ {t}\n", "\n❯ \n")
                self._prompt(p, t)
            if p.get("blocat") and "esc" in a[3:] and "esc skip" in p["text"]:  # dialogul se închide cu Esc
                p["blocat"], p["text"] = False, ""
            if p.get("blocat") and "enter" in a[3:] and "trust this folder" in p["text"]:  # încrederea: Enter
                p["blocat"], p["text"] = False, ""
                # după dialog, Claude își termină pornirea: caseta apare abia după câteva citiri (`caseta_tarzie`)
                p["caseta_peste"] = self.caseta_tarzie.get(p["agent"], 0)
                if not p["caseta_peste"]:
                    p["text"] += "\n❯ \n"
            opriri = [k for k in a[3:] if k in ("esc", "ctrl+c")]
            if len(opriri) >= (2 if p["agent"] in self.dublu else 1) and p["agent"] not in self.surzi:  # tura se oprește
                ale_lui = [x for x in self._retinute if x[0].pane is p]
                self._retinute = [x for x in self._retinute if x[0].pane is not p]
                if p["agent"] in self.termina_la_oprire:
                    for x in ale_lui:
                        x[1]()
                p["stare"] = "done"
            return {}
        if c == ("agent", "start"):
            p = self.panouri[self._opt(a, "--pane")]
            if p["pornit"]:  # ca herdr: numele e deja al agentului pornit în panou, chiar dacă stă într-un dialog
                raise RuntimeError('herdr: {"error":{"code":"agent_name_taken","message":"agent name is already used; '
                                   'candidates: pane_id=%s status=Blocked"}}' % a[a.index("--pane") + 1])
            erori = self.erori_start.get(p["agent"], [])
            if erori:
                cod = erori.pop(0)
                if cod == "agent_not_ready":  # agentul a pornit, dar e blocat într-un dialog de pornire
                    p["pornit"] = p["blocat"] = True
                mesaj = "agent target pane is not an available shell" if cod == "agent_pane_busy" else f"eroare {cod}"
                raise RuntimeError(f'herdr: {{"error":{{"code":"{cod}","message":"{mesaj}"}}}}')
            p["pornit"] = True
            p["comanda"] = " ".join(a[a.index("--") + 1:])
        if c == ("agent", "wait") and self.panouri.get(a[2], {}).get("blocat"):
            raise RuntimeError('herdr: {"error":{"code":"timeout","message":"timed out waiting for agent state"}}')
        return {}  # agent wait / send-keys

    @staticmethod
    def pid_shell(pane):
        """Pid-ul (inventat, stabil) al shell-ului din panou: „wT:p3” → 1003."""
        return 1000 + int(pane.rsplit("p", 1)[1])

    # ----- agentul scriptat -----
    def _prompt(self, p, text):
        # o cale cu spații vine între ghilimele duble (vezi graf.cale_cmd)
        m = re.search(r'(?:sarcina din|execută integral) (?:"([^"]+?\.md)"|(\S+?\.md))', text)
        if not m:
            self.comenzi.append((p["agent"], text))  # comandă de reset
            return
        if p["agent"] in self.pierd_primul:
            self.pierd_primul.discard(p["agent"])
            return
        if p.get("caseta_peste", 0) != 0:  # Claude încă nu și-a desenat caseta: textul a ajuns în shell
            return
        p["primit"] = True
        p.pop("stare", None)     # o sarcină nouă: agentul lucrează din nou
        bp = Path(m[1] or m[2])
        brief = bp.read_text(encoding="utf-8")
        fel, nod, nr = fel_brief(bp.name)
        agent = p["agent"]
        self.prompturi.append((agent, fel, nod, bp.name))
        g = re.search(r'echo GATA > (?:"([^"]+)"|(\S+?))`', brief)
        gata = Path(g[1] or g[2])
        dir_ = Path(re.search(r"Director(?: de lucru)?: `([^`]+)`", brief)[1])
        ctx = SimpleNamespace(agent=agent, fel=fel, nod=nod, nr=nr, brief=brief, brief_path=bp, gata=gata, dir=dir_,
                              gd=bp.parent.parent, pane=p)
        if self.dupa_prompt:
            self.dupa_prompt(ctx)
        if agent in self.tacuti:
            return

        def raspunde():
            if agent in self.epuizati:
                p["text"] += "\nIndividual quota reached. Please upgrade. Resets in 0h2m.\n"
                return
            semn = "GATA"
            if fel == "builder":
                semn = self.builderi.get(nod, self.construieste)(ctx) or "GATA"
            else:
                # prima cale absolută dintre backtick-uri care trece prin raspunsuri/ sau meta/ (poate avea spații)
                rasp = Path(re.search(r"`((?:[A-Za-z]:)?/[^`\n]*/(?:raspunsuri|meta)/[^`\n]+)`", brief)[1])
                text = self._raspuns(fel, nod, ctx)
                if text is not None and not (fel == "critic" and agent in self.fara_verdict):
                    rasp.write_text(text, encoding=self.codare)
            gata.write_text(semn + "\n", encoding=self.codare)
            p["text"] += f"\n{semn} {nod}\n"

        if self.retine and self.retine(ctx):
            self._retinute.append((ctx, raspunde))
        else:
            raspunde()

    def _raspuns(self, fel, nod, ctx):
        if fel == "critic_plan" and ctx.nr in self.plan:
            return self.plan[ctx.nr]
        loc = re.search(r"\.(critic\d+)\.", ctx.brief_path.name)
        if fel == "critic" and loc and f"{nod}.{loc[1]}" in self.critici:
            lista = self.critici[f"{nod}.{loc[1]}"]
            return lista.pop(0) if lista else "APROBAT\n"
        if fel in ("critic", "critic_plan"):
            lista = self.critici.get(nod, [])
            return lista.pop(0) if lista else "APROBAT\n"
        if fel == "opinie":
            lista = self.opinii.get(nod, [])
            return lista.pop(0) if lista else "APROBAT\nOBIECȚIA: NEÎNTEMEIATĂ\n"
        if fel == "sistem":
            return self.sistem.pop(0) if self.sistem else "APROBAT\n"
        if fel == "audit":
            return self.audit.pop(0) if self.audit else "FARA_ANOMALII\n"
        if fel == "meta":
            d = self.meta.pop(0) if self.meta else {"decizie": "continua", "motiv": "ok", "actiuni": []}
            d = d(ctx) if callable(d) else d
            return d if isinstance(d, str) else yaml.safe_dump(d, allow_unicode=True, sort_keys=False)
        return "Răspuns de test.\n"

    @staticmethod
    def construieste(ctx):
        """Builderul implicit: creează fișierele din „Ieșiri așteptate”."""
        linie = re.search(r"## Ieșiri așteptate\n(.*)", ctx.brief)[1]
        for rel in (x.strip() for x in linie.split(",")):
            if rel and not rel.startswith("("):
                f = ctx.dir / rel
                f.parent.mkdir(parents=True, exist_ok=True)
                if f.parent.name == "analiza" and f.name in MOSTRE:
                    f.write_text(MOSTRE[f.name], encoding="utf-8")  # raport de analiză valid
                elif not f.exists():
                    f.write_text("ok\n", encoding="utf-8")

    def brieful(self, fel, nod):
        """Numele briefurilor trimise pentru (fel, nod), în ordine."""
        return [b for _, f, n, b in self.prompturi if (f, n) == (fel, nod)]


class Mediu:
    def __init__(self, tmp, fals, skill):
        self.fals, self.skill = fals, skill
        self.dir = tmp / "lucru"
        self.gd = self.dir / "_graf"
        self.gd.mkdir(parents=True)
        self.gfile = self.gd / "graf.yaml"
        self.R = None

    def scrie(self, noduri, **rulare):
        # verificarea automată cu agenți (formal, mutanți, auditor) e oprită implicit, ca `critic_final`: o pornesc
        # testele care o urmăresc
        # Cheile lipsă, în afara testelor, pornesc gărzile (`Rulare`: aprobare, iesiri_stricte, sandbox).
        # Suita le scrie oprite, ca să rămână pe comportamentul pe care îl descrie fiecare test vechi.
        # Implicitul real, fără aceste chei, e în `test_guarduri_implicite.py`.
        r = {"nume": "t", "dir": str(self.dir), "echipa": [], "critic_final": False, "meta": "niciodata",
             "formal": False, "mutanti": False, "auditor": False, "aprobare": False,
             "sandbox": False, "iesiri_stricte": False, **rulare}
        self.gfile.write_text(yaml.safe_dump({"rulare": r, "noduri": noduri}, allow_unicode=True, sort_keys=False), encoding="utf-8")
        return self.gfile

    def run(self, cmd="run"):
        """Ca `graf.py run|resume`, fără linia de comandă."""
        self.R = graf.Rulare(self.gfile, resume=cmd != "run")
        return self.R.run()

    def cli(self, *argv):
        """Ca `graf.py <argv>`; întoarce codul de ieșire."""
        try:
            graf.main([str(x) for x in argv])
        except SystemExit as e:
            return e.code
        return 0

    def tab_echipa(self, agent, dir_=None, pid=None):
        """Un tab de echipă deschis mai devreme de runner: există în herdr și în registrul `echipe.json`.
        Implicit e al acestei rulări; `dir_` îl dă altei rulări, iar `pid` spune ce proces o ține (viu sau nu)."""
        t = self.fals("tab", "create", "--workspace", "wT", "--label", agent, "--cwd", str(self.dir))
        tab, pane = t["tab"]["tab_id"], t["root_pane"]["pane_id"]
        self.fals.panouri[pane]["pornit"] = True
        f = self.skill / "echipe.json"
        reg = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
        reg[tab] = {"agent": agent, "ws": "wT", "dir": str(dir_ or self.dir), "pid": pid or os.getpid()}
        f.write_text(json.dumps(reg), encoding="utf-8")
        return tab, pane

    def ev(self, nume=None, **filtru):
        f = self.gd / "log" / "evenimente.jsonl"
        ev = [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines()] if f.exists() else []
        return [e for e in ev if (nume is None or e["ev"] == nume) and all(e.get(k) == v for k, v in filtru.items())]

    def stare(self):
        return json.loads((self.gd / "stare.json").read_text(encoding="utf-8"))

    def brief(self, nume):
        return (self.gd / "briefs" / nume).read_text(encoding="utf-8")

    def agenti(self, **schimbari):
        """Rescrie agenti.yaml al skill-ului de test (ex.: rutare={'judecata': [...]})."""
        cfg = yaml.safe_load((self.skill / "agenti.yaml").read_text(encoding="utf-8"))
        for cheie, val in schimbari.items():
            cfg.setdefault(cheie, {}).update(val)
        (self.skill / "agenti.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")


@pytest.fixture(autouse=True)
def _toate_kind_urile(monkeypatch):
    """În producție pornesc doar agenții Claude (`KINDS_PERMISE`). Testele mecanismelor generice (ieșiri, dialoguri,
    sandbox pe kind) folosesc agenți falși de alt kind, deci aici lista se lărgește; testul gărzii o restrânge la loc."""
    monkeypatch.setattr(graf, "KINDS_PERMISE", graf.KINDS_PERMISE | {"agy", "codex", "grok", "qwen", "vibe", "gemini",
                                                                     "hermes", "opencode", "pi"})


@pytest.fixture(autouse=True)
def _biblioteca_temporara(tmp_path, monkeypatch):
    """Rulările întregi învață la final (`competente.invata`): memoria negativă se scrie lângă bibliotecă, deci
    biblioteca stă într-un folder temporar, nu în repo."""
    monkeypatch.setenv("SUPERBORIS_BIBLIOTECA", str(tmp_path / "biblioteca"))


class SubFals:
    """Abonarea falsă: evenimentele vin printr-o coadă; `close()` deblochează cititorul, ca CancelIoEx."""

    def __init__(self, api, pane):
        import queue
        self.api, self.pane, self.q, self.closed, self.ultima = api, pane, queue.Queue(), False, None

    def __iter__(self):
        while True:
            e = self.q.get()
            if e is None:
                return
            yield e

    def close(self):
        self.closed = True
        self.q.put(None)


class HerdrApiFals:
    """API-ul pe socket al herdr (`orch_nucleu.herdr.Herdr.call`, transportul orch) peste HerdrFals: aceleași panouri,
    aceleași erori, ca testele să ruleze pe ambele transporturi. Apelurile ajung în `fals.apeluri` în forma CLI."""

    def __init__(self, fals):
        self.fals, self.env, self.metode = fals, {}, []
        self.abonari = []  # abonările deschise la `pane.agent_status_changed`, ca SubFals

    def subscribe(self, subscriptions):
        s = SubFals(self, subscriptions[0]["pane_id"])
        self.abonari.append(s)
        self.notifica()
        return s

    def notifica(self):
        """Ca herdr: o abonare primește un eveniment la fiecare schimbare a stării agentului din panoul ei."""
        for s in [s for s in self.abonari if not s.closed]:
            try:
                st = self.fals._apel(("pane", "get", s.pane))["pane"]["agent_status"]
            except Exception:
                continue  # panou închis: herdr nu trimite nimic (nici EOF)
            if st != s.ultima:
                s.ultima = st
                s.q.put({"event": "pane.agent_status_changed", "data": {"pane_id": s.pane, "agent_status": st}})

    def call(self, method, **p):
        from orch_nucleu.herdr import HerdrError
        self.metode.append(method)
        f = self.fals
        try:
            if method == "tab.create":
                r = f("tab", "create", "--workspace", p["workspace_id"], "--label", p["label"], "--cwd", p["cwd"])
                self.env[r["root_pane"]["pane_id"]] = dict(p.get("env") or {})
                return r
            if method == "tab.close":
                return f("tab", "close", p["tab_id"])
            if method == "agent.start":
                r = f("agent", "start", p["name"], "--kind", p["kind"], "--pane", p["pane_id"], "--", *p.get("args", []))
                pane = f.panouri[p["pane_id"]]
                pane["caseta_peste"] = f.caseta_tarzie.get(pane["agent"], 0)
                if not pane["caseta_peste"]:
                    pane["text"] += "\n❯ \n"
                return r
            if method == "pane.read":
                pane = f.panouri[p["pane_id"]]
                if pane.get("caseta_peste", 0) > 0:
                    pane["caseta_peste"] -= 1
                    if not pane["caseta_peste"]:
                        pane["text"] += "\n❯ \n"
                return {"read": {"text": pane["text"]}}
            pane = f.panouri.get(p.get("target"))
            if method in ("agent.get", "agent.wait"):
                if not pane or not pane["pornit"] or p["target"] in f.morti:  # ca herdr: niciun agent în panou
                    raise RuntimeError('herdr: {"error":{"code":"agent_not_found","message":"agent target not found"}}')
                if pane.get("blocat"):
                    st = "blocked"
                elif method == "agent.get":
                    st = f("pane", "get", p["target"])["pane"]["agent_status"]
                else:
                    st = "idle"  # agent.wait(until idle|blocked) se întoarce când agentul e gata
                return {"agent": {"agent_status": st}}
        except RuntimeError as e:
            m = re.search(r'"code":"([^"]+)"', str(e))
            raise HerdrError(method, {"code": m[1] if m else "fals", "message": str(e)}) from e
        raise AssertionError(f"metodă API neacoperită de fals: {method}")


@pytest.fixture
def m(tmp_path, monkeypatch):
    skill = tmp_path / "skill"
    shutil.copytree(GRAF / "templates", skill / "templates")
    (skill / "agenti.yaml").write_text(AGENTI, encoding="utf-8")
    fals = HerdrFals()
    monkeypatch.setattr(graf, "SKILL", skill)
    monkeypatch.setattr(graf, "herdr", fals)
    fals.api = HerdrApiFals(fals)
    monkeypatch.setattr(graf, "client_orch", lambda: fals.api)
    ceas = Ceas()
    monkeypatch.setattr(graf, "time", ceas)
    monkeypatch.setattr(graf.Rulare, "descopera", lambda self: setattr(
        self, "descoperite", {"disponibile": {}, "invalide": [], "adaugate": []}))
    monkeypatch.setattr(graf.Rulare, "verifica", _verifica_rapid)
    monkeypatch.setenv("HERDR_WORKSPACE_ID", "wT")
    monkeypatch.setenv("HERDR_ENV", "1")  # runner-ul pornește doar într-un panou herdr (skill-ul oficial)
    for cheie in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "XAI_API_KEY", "GEMINI_API_KEY", "DASHSCOPE_API_KEY",
                  "MISTRAL_API_KEY"):
        monkeypatch.delenv(cheie, raising=False)  # politica de cost exclude agenții cu cheie API în mediu
    monkeypatch.setenv("HOME", str(tmp_path / "acasa"))  # nimic din ~/.codex, ~/.gemini sau ~/.local nu e atins
    monkeypatch.setenv("USERPROFILE", str(tmp_path / "acasa"))  # pe Windows `~` vine din USERPROFILE, nu din HOME
    mediu = Mediu(tmp_path, fals, skill)
    mediu.ceas = ceas
    return mediu
