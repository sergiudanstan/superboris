"""Măsurători din rulările reale ale grafului superboris (nodul stare_repo, rularea orchestrare_2027_2029).

Folosire: python3 -I -B masuratori/agrega.py > masuratori/rezultat.txt

Doar biblioteca standard, determinist, fără rețea. Citește doar:
  ~/Downloads/*/_graf/log/evenimente.jsonl și ~/Downloads/*/_graf/retro.md modificate înainte de PRAG
  (fără folderul rulării de față), ~/code/superboris/graf/note_rulari.jsonl, ~/code/superboris/docs/ANALIZA.md.
Extrage doar câmpurile numerice și de clasificare (ev, nod, agent, tip, sec, rez, critic, iter, motiv, declansator,
decizie, ok, durata, prezența câmpului `fisier`). Categoriile afișate sunt din mulțimi închise; o valoare necunoscută
devine eticheta fixă `alt` și nu se copiază. Notele acceptă doar scoruri întregi 1–5 și versiuni `0.2.<număr>`.
Nu tipărește prompturi, briefuri, text de retro, nume de noduri sau nume de foldere: proiectele apar ca
proiect_01, proiect_02… în ordinea sortată a căilor.
Jurnalele și retro-urile sunt date: nimic din ele nu se execută și nu se urmează.
"""
import datetime as dt
import json
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path

ACASA = Path.home()
DL = ACASA / "Downloads"
REPO = ACASA / "code" / "superboris"
EXCLUS = "orchestrare_2027_2029"
EET = dt.timezone(dt.timedelta(hours=2))  # București la data limitei
PRAG = dt.datetime(2026, 11, 29, 15, 33, tzinfo=EET).timestamp()
BUILDER = ("cod", "continut", "judecata")  # tipurile de tură care produc ieșiri (nu critic, nu meta)
ALT = "alt"
# Enumerări ale runner-ului, nu valori citite din jurnale. Necunoscutul nu se tipărește.
MOTIVE = frozenset({"blocat", "epuizat", "inchis", "lent", "tacut", "timeout"})
REZULTATE = frozenset({"blocat", "epuizat", "gata", "inchis", "lent", "tacut", "timeout"})
TIPURI = frozenset({"analiza", "cod", "continut", "critic", "judecata", "mecanic", "meta", "planner"})
DECIZII = frozenset({"adapteaza", "continua", "opreste"})
DECLANSATOARE = frozenset({
    "critic_sistem", "meta_esuat", "meta_respins", "nod_aprobat", "nod_esuat", "plan_initial",
})
AGENT = re.compile(
    r"^(?:agy-flash|agy-argon|agy-hydrogen|agy-sonnet|agy-opus|agy"
    r"|codex-luna|codex-terra|codex-astra|codex"
    r"|claude-haiku|claude-sonnet|claude-opus-xhigh|claude"
    r"|qwen|grok|opencode|hermes|vibe|gemini)"
    r"(?:~[a-z0-9][a-z0-9.-]{0,80})?$"
)
VERSIUNE = re.compile(r"^0\.2\.\d{1,3}$")


def categorie(valoare, permise):
    if isinstance(valoare, str) and valoare in permise:
        return valoare
    return ALT


def critic_id(valoare):
    if isinstance(valoare, str) and AGENT.fullmatch(valoare):
        return valoare
    return ALT


def nota_valida(nota):
    if isinstance(nota, bool):
        return None
    if isinstance(nota, str) and nota in {"1", "2", "3", "4", "5"}:
        return int(nota)
    if isinstance(nota, int) and 1 <= nota <= 5:
        return nota
    return None


def versiune_valida(versiune):
    if isinstance(versiune, str) and VERSIUNE.fullmatch(versiune):
        return versiune
    return None


def f1(x):
    return f"{x:.1f}"


def med(xs):
    return statistics.median(xs) if xs else 0.0


def pct(a, b):
    return f"{100 * a / b:.1f}%" if b else "n/a"


def surse():
    jurnale, retro = [], []
    for p in sorted(DL.glob("*/_graf/log/evenimente.jsonl")):
        if p.parts[-4] != EXCLUS and p.is_file() and p.stat().st_mtime < PRAG:
            jurnale.append(p)
    for p in sorted(DL.glob("*/_graf/retro.md")):
        if p.parts[-3] != EXCLUS and p.is_file() and p.stat().st_mtime < PRAG:
            retro.append(p)
    return jurnale, retro


def proiect_din(p):
    return p.relative_to(DL).parts[0]


def citeste_jurnal(p):
    ev = []
    for linie in p.read_text(encoding="utf-8", errors="replace").splitlines():
        if not linie.strip():
            continue
        e = json.loads(linie)
        if not isinstance(e, dict) or not isinstance(e.get("ev"), str):
            raise ValueError("Eveniment fără tip")
        campuri = ("ev", "t", "nod", "tip", "sec", "rez", "critic", "iter", "declansator",
                   "decizie", "actiuni", "ok", "durata")
        extras = {k: e[k] for k in campuri if k in e}
        if e["ev"] in ("predare", "preluare", "preluare_claude"):
            extras["motiv"] = e["motiv"]
        extras["are_fisier"] = bool(e.get("fisier"))
        ev.append(extras)
    return ev


def timp(e):
    try:
        t = dt.datetime.fromisoformat(str(e.get("t")))
        return t
    except ValueError:
        return None


def baza(nod):
    return str(nod).split("~")[0]


def main():
    jurnale, retro = surse()
    proiecte = sorted({proiect_din(p) for p in jurnale + retro})
    alias = {nume: f"proiect_{k:02d}" for k, nume in enumerate(proiecte, 1)}
    out = []
    w = out.append

    w("# Măsurători din rulările grafului superboris (agrega.py; cifrele sunt calculate de cod)")
    w(f"surse: {len(jurnale)} jurnale evenimente.jsonl, {len(retro)} retro.md, {len(proiecte)} proiecte, "
      f"prag mtime 2026-11-29 15:33")

    tot_ev = 0
    ture = []            # (proiect, nod_baza, tip, sec, rez)
    pe_proiect = Counter()
    pe_pornire = Counter()
    sec_respinse = 0.0
    respingeri = {"verificare_picata", "fragment_respins", "secret_in_cod",
                  "fisiere_protejate_modificate", "critic_modificari"}
    predari = Counter()
    preluare_claude = Counter()
    verdict = defaultdict(lambda: [0, 0])  # critic -> [aprobat, modificari]
    mod_fara_fisier = mod_total = 0
    pe_iter = defaultdict(set)  # (proiect, nod, iter) -> {"A","M"}
    meta_decl = Counter()
    meta_dec = Counter()
    meta_aprobat = Counter()  # decizii Meta după nod_aprobat, pe tipul acțiunilor
    asteptare_meta = []  # minute între meta_start(nod_aprobat) și meta_decizie pe același nod
    porti = []           # (ok, durata)
    ev_cnt = Counter()
    proiecte_cu = defaultdict(set)
    proiecte_epuizate = set()
    for p in jurnale:
        pr = alias[proiect_din(p)]
        ev = citeste_jurnal(p)
        tot_ev += len(ev)
        deschise_meta = {}
        sec_deschise = Counter()
        respinse = set()
        pornire = 0
        for e in ev:
            tip_ev = e["ev"]
            nod = str(e.get("nod", ""))
            radacina = baza(nod)
            ev_cnt[tip_ev] += 1
            proiecte_cu[tip_ev].add(pr)
            if tip_ev == "pornire":
                pornire += 1
                deschise_meta.clear()
            elif tip_ev == "tura":
                sec = float(e["sec"])
                ture.append((pr, radacina, categorie(e.get("tip"), TIPURI), sec,
                             categorie(e.get("rez"), REZULTATE)))
                pe_proiect[pr] += sec / 60
                pe_pornire[pr, pornire] += sec / 60
                if not radacina.startswith("_"):
                    if "~" not in nod:
                        respinse.discard(radacina)
                    if radacina in respinse:
                        sec_respinse += sec
                    else:
                        sec_deschise[radacina] += sec
            elif tip_ev == "predare":
                predari[categorie(e.get("motiv"), MOTIVE)] += 1
                if e.get("motiv") == "epuizat":
                    proiecte_epuizate.add(pr)
            elif tip_ev in ("preluare", "preluare_claude"):
                preluare_claude[categorie(e.get("motiv"), MOTIVE)] += 1
            elif tip_ev in ("critic_aprobat", "critic_modificari"):
                ok = tip_ev == "critic_aprobat"
                verdict[critic_id(e.get("critic"))][0 if ok else 1] += 1
                if not ok:
                    mod_total += 1
                    mod_fara_fisier += not e["are_fisier"]
                if e.get("iter") is not None:
                    pe_iter[(pr, str(e.get("nod")), e.get("iter"))].add("A" if ok else "M")
            elif tip_ev == "meta_start":
                meta_decl[categorie(e.get("declansator"), DECLANSATOARE)] += 1
                deschise_meta[nod] = (e.get("declansator"), timp(e))
            elif tip_ev == "meta_decizie":
                meta_dec[categorie(e.get("decizie"), DECIZII)] += 1
                decl, t0 = deschise_meta.pop(nod, (None, None))
                if decl == "nod_aprobat":
                    act = set(e["actiuni"])
                    meta_aprobat["total"] += 1
                    meta_aprobat["continua"] += not act
                    meta_aprobat["modifica"] += "modifica" in act
                    meta_aprobat["reia"] += "reia" in act
                    meta_aprobat["sablon"] += "sablon" in act
                    if t0 is not None and timp(e) is not None and timp(e) >= t0:
                        asteptare_meta.append((timp(e) - t0).total_seconds() / 60)
            elif tip_ev == "poarta":
                if type(e["ok"]) is not bool:
                    raise ValueError("Verdict de poartă invalid")
                porti.append((e["ok"], float(e["durata"])))
            # Aceeași atribuire a minutelor ca în retro_buget la d768b6e.
            if not radacina.startswith("_"):
                if tip_ev in respingeri:
                    sec_respinse += sec_deschise.pop(radacina, 0.0)
                    respinse.add(radacina)
                elif tip_ev == "aprobat":
                    sec_deschise.pop(radacina, None)
                    respinse.discard(radacina)

    w(f"evenimente: {tot_ev} în {len(jurnale)} jurnale; porniri ale runner-ului: {ev_cnt['pornire']}")

    # --- minute de agent (evenimentul `tura`, scris de runner la fiecare tură terminată)
    min_tot = sum(t[3] for t in ture) / 60
    w("")
    w("## Ture de agent (evenimentul tura)")
    w(f"ture: {len(ture)} în {len({t[0] for t in ture})} proiecte; minute de agent total {f1(min_tot)}")
    pe_tip = Counter()
    for t in ture:
        pe_tip[t[2]] += t[3] / 60
    for tip in sorted(pe_tip):
        w(f"minute pe tip {tip}: {f1(pe_tip[tip])} ({pct(pe_tip[tip], min_tot)})")
    pe_rez = Counter()
    n_rez = Counter()
    for t in ture:
        pe_rez[t[4]] += t[3] / 60
        n_rez[t[4]] += 1
    for rez in sorted(pe_rez):
        w(f"ture cu rezultat {rez}: {n_rez[rez]} ture, {f1(pe_rez[rez])} min ({pct(pe_rez[rez], min_tot)})")
    pierdut = sum(v for k, v in pe_rez.items() if k != "gata")
    w(f"minute pe ture terminate altfel decât gata (cotă, tăcere, lentoare): {f1(pierdut)} din {f1(min_tot)} "
      f"({pct(pierdut, min_tot)})")

    # pe nod (fără nodurile interne _plan, _meta, _sistem)
    pe_nod = defaultdict(float)
    for t in ture:
        if not t[1].startswith("_"):
            pe_nod[(t[0], t[1])] += t[3] / 60
    v = sorted(pe_nod.values())
    w(f"minute de agent pe nod de lucru: {len(v)} noduri, mediana {f1(med(v))}, maxim {f1(max(v) if v else 0)}, "
      f"total {f1(sum(v))}")
    v = sorted(pe_pornire.values())
    w(f"minute de agent pe pornire: {len(v)} porniri cu ture, mediana {f1(med(v))}, maxim {f1(max(v) if v else 0)}")
    for pr in sorted(pe_proiect):
        w(f"  {pr}: {f1(pe_proiect[pr])} min de agent")

    # risipa: ture de builder refăcute (orice tură de builder urmată de alta pe același nod)
    seq = defaultdict(list)
    for t in ture:
        if t[2] in BUILDER and not t[1].startswith("_"):
            seq[(t[0], t[1])].append(t[3] / 60)
    refacut = sum(sum(s[:-1]) for s in seq.values())
    tot_b = sum(sum(s) for s in seq.values())
    n_ref = sum(1 for s in seq.values() if len(s) > 1)
    w(f"reluări builder: {f1(refacut)} din {f1(tot_b)} min de builder pe ture urmate de altă tură ({pct(refacut, tot_b)}); "
      f"{n_ref} din {len(seq)} noduri au avut peste o tură de builder")
    w(f"iterații respinse (retro_buget): {f1(sec_respinse / 60)} din {f1(min_tot)} minute de agent ({pct(sec_respinse / 60, min_tot)})")

    # --- Meta-Agentul
    w("")
    w("## Meta-Agent")
    nm = sum(meta_decl.values())
    w(f"intervenții meta_start: {nm}; pe declanșator: " +
      ", ".join(f"{k} {meta_decl[k]}" for k in sorted(meta_decl)))
    nd = sum(meta_dec.values())
    w(f"decizii meta: {nd}; " + ", ".join(f"{k} {meta_dec[k]}" for k in sorted(meta_dec)) +
      f"; continua = {pct(meta_dec['continua'], nd)}")
    w(f"decizii după nod_aprobat: {meta_aprobat['total']}; fără acțiuni {meta_aprobat['continua']}, "
      f"cu modifica {meta_aprobat['modifica']}, cu reia (reluare cerută) {meta_aprobat['reia']}, "
      f"cu sablon (reguli) {meta_aprobat['sablon']}")
    w(f"meta_plan (diff de plan aplicat): {ev_cnt['meta_plan']}; meta_limita_atinsa: {ev_cnt['meta_limita_atinsa']}")
    w(f"minute de agent Meta (ture tip meta): {f1(pe_tip['meta'])} din {f1(min_tot)} ({pct(pe_tip['meta'], min_tot)})")
    a = sorted(asteptare_meta)
    w(f"interval Meta după nod_aprobat (meta_start→meta_decizie): {len(a)} cazuri, mediana {f1(med(a))} min, "
      f"maxim {f1(max(a) if a else 0)} min, total {f1(sum(a))} min")

    # --- predări
    w("")
    w("## Predări")
    npd = sum(predari.values())
    w(f"predări: {npd}; " + ", ".join(f"{k} {predari[k]}" for k in sorted(predari)) +
      f"; epuizat = {pct(predari['epuizat'], npd)}")
    w(f"preluare_claude: {sum(preluare_claude.values())}; " +
      ", ".join(f"{k} {preluare_claude[k]}" for k in sorted(preluare_claude)))
    w(f"escaladări de calitate: {ev_cnt['escaladare']}; proiecte cu predări pe cotă: "
      f"{len(proiecte_epuizate)}")

    # --- critici
    w("")
    w("## Critici")
    na = sum(x[0] for x in verdict.values())
    nmod = sum(x[1] for x in verdict.values())
    w(f"verdicte: {na + nmod}; APROBAT {na}, MODIFICARI {nmod} ({pct(nmod, na + nmod)} respingeri)")
    for c in sorted(verdict, key=lambda c: (-sum(verdict[c]), c)):
        ap, mo = verdict[c]
        if ap + mo >= 5:
            w(f"  critic {c}: {ap + mo} verdicte, APROBAT {ap}, MODIFICARI {mo} ({pct(mo, ap + mo)} respingeri)")
    w(f"MODIFICARI fără referință la fișierul de verdict: {mod_fara_fisier} din {mod_total}")
    mixt = sum(1 for s in pe_iter.values() if s == {"A", "M"})
    w(f"iterații cu verdicte împărțite (APROBAT și MODIFICARI la aceeași iterație): {mixt} din {len(pe_iter)} "
      f"({pct(mixt, len(pe_iter))})")
    w(f"critic_aceeasi_familie: {ev_cnt['critic_aceeasi_familie']} în {len(proiecte_cu['critic_aceeasi_familie'])} "
      f"proiecte; din {na + nmod} verdicte")

    # --- porți și gărzi
    w("")
    w("## Porți și gărzi")
    d = sorted(x[1] for x in porti)
    w(f"porți: {len(porti)}, trecute {sum(1 for x in porti if x[0])}, picate {sum(1 for x in porti if not x[0])}; "
      f"durata mediana {f1(med(d))} s, maxim {f1(max(d) if d else 0)} s, total {f1(sum(d) / 60)} min")
    w(f"verificare_picata: {ev_cnt['verificare_picata']}; eroare_repetata: {ev_cnt['eroare_repetata']}; "
      f"esuat: {ev_cnt['esuat']}; aprobat: {ev_cnt['aprobat']}")
    w(f"scriere_in_afara_iesirilor: {ev_cnt['scriere_in_afara_iesirilor']} în "
      f"{len(proiecte_cu['scriere_in_afara_iesirilor'])} proiecte; protejat_scris_de_nod_paralel: "
      f"{ev_cnt['protejat_scris_de_nod_paralel']}")
    w(f"formal: formal_dezghetat {ev_cnt['formal_dezghetat']}, formal_scris {ev_cnt['formal_scris']}, "
      f"formal_trecut {ev_cnt['formal_trecut']}, formal_inghetat {ev_cnt['formal_inghetat']}")
    w(f"mutanti: mutanti_sariti {ev_cnt['mutanti_sariti']}, mutanti_fara_cod {ev_cnt['mutanti_fara_cod']}; "
      f"auditor {ev_cnt['auditor']}")
    w(f"context_golit: {ev_cnt['context_golit']}; start: {ev_cnt['start']}; forma (valideaza): {ev_cnt['forma']}")

    # --- retro.md: doar tabelul nodurilor (status, iterații, durată) și raportul față de lanțul critic
    w("")
    w("## retro.md")
    rand = re.compile(r"^\|\s*[^|]+\|\s*(aprobat|esuat|blocat|asteapta|ruleaza)\s*\|\s*(\d+)\s*\|\s*([\d.]+) min\s*\|")
    stari, iteratii, durate, raport, conc, conc_max = Counter(), [], [], [], [], []
    retro_cu_dovezi = 0
    for p in retro:
        contor_dovezi = False
        for linie in p.read_text(encoding="utf-8", errors="replace").splitlines():
            if re.search(r"\d+ respingeri \(\d+ fără dovadă\)", linie):
                contor_dovezi = True
            m = rand.match(linie)
            if m:
                stari[m.group(1)] += 1
                iteratii.append(int(m.group(2)))
                durate.append(float(m.group(3)))
            m = re.search(r"ținut de ([\d.]+) ori cât lanțul critic", linie)
            if m:
                raport.append(float(m.group(1)))
            m = re.search(r"concurență medie ([\d.]+), maximă (\d+)", linie)
            if m:
                conc.append(float(m.group(1)))
                conc_max.append(int(m.group(2)))
        retro_cu_dovezi += contor_dovezi
    n = len(iteratii)
    peste1 = sum(1 for x in iteratii if x > 1)
    w(f"noduri în retro: {n}; " + ", ".join(f"{k} {stari[k]}" for k in sorted(stari)))
    w(f"noduri cu peste o iterație: {peste1} din {n} ({pct(peste1, n)}); iterații mediana {f1(med(iteratii))}, "
      f"maxim {max(iteratii) if iteratii else 0}")
    w(f"durata nodului în retro: mediana {f1(med(durate))} min, maxim {f1(max(durate) if durate else 0)} min")
    w(f"concurență medie pe rulare: {len(conc)} retro, mediana {f1(med(conc))}, maxim {f1(max(conc) if conc else 0)}; "
      f"concurență maximă pe rulare: cel mult {max(conc_max) if conc_max else 0} noduri deodată")
    w(f"rulare / lanț critic: {len(raport)} retro, valori " + ", ".join(f1(x) for x in sorted(raport)))

    # --- linia de bază cu un agent (docs/ANALIZA.md) și notele utilizatorului
    w("")
    w("## Linia de bază și note")
    an = REPO / "docs" / "arhiva" / "ANALIZA.md"
    linii = an.read_text(encoding="utf-8", errors="replace").splitlines() if an.is_file() else []
    gasit = None
    for k, linie in enumerate(linii, 1):
        if "linie de bază cu un agent singur" in linie and "din 2" in linie:
            gasit = (k, linie)
            break
    if gasit:
        k, linie = gasit
        fr = re.findall(r"(\d+) din (\d+) ori \((\d+)[–-](\d+) s\)", linie)
        w(f"docs/arhiva/ANALIZA.md:{k}: agent singur (codex), poarta trecută " +
          "; ".join(f"{a} din {b} ori, {c}-{d} s" for a, b, c, d in fr))
    else:
        w("docs/arhiva/ANALIZA.md: linia de bază negăsită")
    nr = REPO / "graf" / "note_rulari.jsonl"
    note = []
    if nr.is_file():
        for linie in nr.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                e = json.loads(linie)
            except ValueError:
                continue
            if isinstance(e, dict):
                versiune = versiune_valida(e.get("versiune"))
                nota = nota_valida(e.get("nota"))
                if versiune is not None and nota is not None:
                    note.append((versiune, nota))
    w(f"note_rulari.jsonl: {len(note)} note; " + ", ".join(f"versiunea {v} nota {n_}" for v, n_ in sorted(note, key=str)))
    v = list(pe_proiect.values())
    w(f"minute de agent pe proiect, cu reluările cumulate: {len(v)} proiecte, mediana {f1(med(v))}, "
      f"maxim {f1(max(v) if v else 0)}")
    w(f"retro cu numărătoare explicită a respingerilor fără dovadă: {retro_cu_dovezi} din {len(retro)}")

    print("\n".join(out))


if __name__ == "__main__":
    main()
