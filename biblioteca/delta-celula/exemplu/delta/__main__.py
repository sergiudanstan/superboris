"""CLI: python -m delta raport <picks.csv> --out <raport.md>  (scrie si <raport fara .md>_spatiu.svg)."""
import argparse
import csv
import math
import os
import sys
from xml.sax.saxutils import escape

from .cell import CURSA_MM, LIMITA_PICK_S, durata_miscare, plan_cycle, traseu
from .kinematics import THETA_MAX, THETA_MIN, Unreachable, ik
from .trajectory import faze

LIMITS = {"vmax": 800.0, "amax": 20000.0, "jmax": 1000000.0}   # grade/s, grade/s^2, grade/s^3 (sarcina)
PLACE = (0.0, 0.0, -420.0)                                       # mm (sarcina)
TINTA_PPM = 120.0
Z_SECTIUNE = -450.0
VERTICALE = (0, 2, 3, 5)   # indicii miscarilor verticale in cele 6 miscari ale unui pick
NUME_MISCARI = ("place→sus place", "sus place→sus pick", "sus pick→pick",
                "pick→sus pick", "sus pick→sus place", "sus place→place")


class EroareIntrare(Exception):
    pass


def citeste_picks(cale):
    try:
        with open(cale, newline="", encoding="utf-8") as f:
            rd = csv.DictReader(f)
            if rd.fieldnames is None or [c.strip() for c in rd.fieldnames] != ["x", "y", "z"]:
                raise EroareIntrare("%s: antetul trebuie sa fie exact x,y,z" % cale)
            picks = []
            for n, rand in enumerate(rd, 2):
                try:
                    p = tuple(float(rand[c]) for c in ("x", "y", "z"))
                except (TypeError, ValueError):
                    raise EroareIntrare("%s, linia %d: valori numerice invalide %r" % (cale, n, rand)) from None
                if not all(math.isfinite(v) for v in p):
                    raise EroareIntrare("%s, linia %d: valori nefinite %r" % (cale, n, p))
                picks.append(p)
    except OSError as exc:
        raise EroareIntrare("nu pot citi %s: %s" % (cale, exc.strerror or exc)) from None
    if not picks:
        raise EroareIntrare("%s nu contine niciun pick" % cale)
    return picks


def regim(qa, qb, limits):
    d = max(abs(b - a) for a, b in zip(qa, qb))
    _, tc, tv = faze(d, limits["vmax"], limits["amax"], limits["jmax"])
    return "vmax" if tv > 1e-12 else ("amax" if tc > 1e-12 else "jerk")


def plan_continuu(picks, place, limits):
    """Varianta de sensibilitate: place -> pick -> place, 2 miscari sincronizate."""
    qp = ik(*place)
    durate = []
    for pick in picks:
        q = ik(*pick)
        durate.append(durata_miscare(qp, q, limits)[0] + durata_miscare(q, qp, limits)[0])
    return durate


def sensibilitate(picks):
    def lim(**k):
        d = dict(LIMITS)
        for nume, factor in k.items():
            d[nume] = LIMITS[nume] * factor
        return d

    variante = [
        ("bază", LIMITS, PLACE, CURSA_MM),
        ("jmax ×1,2", lim(jmax=1.2), PLACE, CURSA_MM),
        ("jmax ×2", lim(jmax=2.0), PLACE, CURSA_MM),
        ("vmax ×1,5", lim(vmax=1.5), PLACE, CURSA_MM),
        ("amax ×2", lim(amax=2.0), PLACE, CURSA_MM),
        ("cursă verticală 10 mm", LIMITS, PLACE, 10.0),
        ("place la z = −450", LIMITS, (PLACE[0], PLACE[1], -450.0), CURSA_MM),
    ]
    rez = []
    for nume, lm, pl, cursa in variante:
        try:
            dp = plan_cycle(picks, pl, lm, cursa)["durate_pick"]
        except Unreachable:   # varianta cere un punct inaccesibil: rândul se marchează, raportul de bază rămâne
            dp = None
        rez.append((nume, dp))
    rez.append(("mișcare continuă place→pick→place (2 mișcări)", plan_continuu(picks, PLACE, LIMITS)))
    return [(nume, None, None, None) if dp is None else
            (nume, 60.0 * len(dp) / sum(dp), max(dp), sum(1 for x in dp if x >= LIMITA_PICK_S))
            for nume, dp in rez]


def raport_md(csv_nume, picks, r, sens, svg_nume):
    n = len(picks)
    ppm = r["picks_per_min"]
    durate = r["durate_pick"]
    dm = r["durate_miscari"]
    viol = r["violari"]
    vert = sum(m[i] for m in dm for i in VERTICALE)
    pondere_vert = vert / r["durata_s"]
    regimuri_vert, transfer_vmax = set(), []
    for i, p in enumerate(picks, 1):
        tr = traseu(p, PLACE)
        for j in VERTICALE:
            regimuri_vert.add(regim(tr[j], tr[j + 1], LIMITS))
        if regim(tr[1], tr[2], LIMITS) == "vmax":
            transfer_vmax.append(i)
    sd = {s[0]: s for s in sens}
    baza = sd["bază"]
    vm15 = sd["vmax ×1,5"]
    jm12 = sd["jmax ×1,2"]

    L = []
    L.append("# Raport celula delta pick-and-place — ținta 120 ppm")
    L.append("")
    L.append("Intrare: `%s` (%d pick-uri, ordinea din fișier, nefiltrate). Place: (%g, %g, %g) mm. "
             "Limite pe motor: vmax = %g °/s, amax = %g °/s², jmax = %g °/s³; unghiuri în [%g, %g]°. "
             "Cursă verticală: %g mm deasupra pick-ului și a place-ului." % (
                 csv_nume, n, PLACE[0], PLACE[1], PLACE[2], LIMITS["vmax"], LIMITS["amax"], LIMITS["jmax"],
                 THETA_MIN, THETA_MAX, CURSA_MM))
    L.append("")
    L.append("## Verdict")
    L.append("")
    L.append("Verdict 120 ppm: %s" % ("DA" if ppm >= TINTA_PPM else "NU"))
    L.append("")
    L.append("picks_per_min: %.2f" % ppm)
    L.append("")
    L.append("- durata_s (toate pick-urile): %.5f s; marjă față de 120 ppm: %+.1f%%" % (
        r["durata_s"], (ppm / TINTA_PPM - 1.0) * 100.0))
    L.append("- pick-uri ≥ %g s (R6): %d din %d; cel mai lung pick: %.4f s" % (
        LIMITA_PICK_S, len(viol), n, max(durate)))
    L.append("- Verdictul judecă debitul mediu (picks_per_min ≥ 120); takt-ul rigid de 0,5 s pe pick e R6, mai jos.")
    L.append("")
    L.append("## Problema reală: 120 ppm medie sau takt rigid de 0,5 s?")
    L.append("")
    L.append("- **Debit mediu** (bandă cu buffer sau tracking): %s — %.2f ppm, marjă %+.1f%% față de 120 ppm." % (
        "DA" if ppm >= TINTA_PPM else "NU", ppm, (ppm / TINTA_PPM - 1.0) * 100.0))
    if viol:
        depasire = max(v["durata_s"] for v in viol) - LIMITA_PICK_S
        L.append("- **Takt rigid 0,5 s pe fiecare pick** (bandă sincronă, fără buffer): NU — %d din %d pick-uri "
                 "(%.0f%%) depășesc 0,5 s, cu până la %.1f ms: pick-urile %s." % (
                     len(viol), n, 100.0 * len(viol) / n, depasire * 1000.0,
                     ", ".join(str(v["pick"]) for v in viol)))
    else:
        L.append("- **Takt rigid 0,5 s pe fiecare pick**: DA — niciun pick nu atinge 0,5 s.")
    L.append("- Decizia depinde de bandă: cu buffer, celula ține 120 ppm; fără buffer, pick-urile lente rup takt-ul "
             "și trebuie mutată o pârghie din tabelul de sensibilitate (jmax, cursa verticală, înălțimea place, "
             "mișcare continuă), nu lista de pick-uri sau limitele declarate.")
    L.append("")
    L.append("## Strangularea")
    L.append("")
    reg_txt = ", ".join(sorted(regimuri_vert))
    L.append("- Cele 4 mișcări verticale de %g mm ale fiecărui pick (place→sus, sus→pick, pick→sus, sus→place) "
             "pornesc și se opresc din repaus și sunt în regim **%s**%s. Ele ocupă %.1f%% din ciclu (%.4f s din "
             "%.4f s)." % (
                 CURSA_MM, "pur de jerk (limitat de jmax)" if regimuri_vert == {"jerk"} else reg_txt,
                 ": nici amax, nici vmax nu se ating" if regimuri_vert == {"jerk"} else "",
                 pondere_vert * 100.0, vert, r["durata_s"]))
    if transfer_vmax:
        L.append("- Transferul deasupra benzii atinge vmax la %d din %d pick-uri (%s); la pick-urile de margine "
                 "transferul durează până la %.4f s." % (
                     len(transfer_vmax), n, ", ".join(map(str, transfer_vmax)), max(m[1] for m in dm)))
    else:
        L.append("- Niciun transfer nu atinge vmax.")
    L.append("- vmax ×1,5 aproape nu ajută: %.2f → %.2f ppm (%+.2f%%), pick maxim %.4f → %.4f s. "
             "jmax ×1,2 dă %.2f ppm și pick maxim %.4f s. Pârghia este jerk-ul (jmax), nu viteza motoarelor." % (
                 baza[1], vm15[1], (vm15[1] / baza[1] - 1.0) * 100.0, baza[2], vm15[2], jm12[1], jm12[2]))
    L.append("")
    L.append("## Violări")
    L.append("")
    if viol:
        L.append("| pick | durata (s) | regula |")
        L.append("|---:|---:|---|")
        for v in viol:
            L.append("| %d | %.4f | %s |" % (v["pick"], v["durata_s"], v["regula"]))
        L.append("")
        posibile = [s[0] for s in sens if s[3] == 0 and s[1] is not None]
        L.append("R6 (fiecare pick sub 0,5 s) **nu se poate respecta cu limitele date**: duratele sunt deja de timp "
                 "minim (profil S pe fiecare mișcare), deci nicio planificare cu aceleași limite, aceeași cursă de "
                 "%g mm, aceeași listă și aceleași 6 mișcări oprite în fiecare punct nu coboară sub 0,5 s. Lista de pick-uri, limitele și cursa NU au fost modificate. "
                 "R6 devine posibilă cu: %s (vezi sensibilitatea)." % (CURSA_MM, ", ".join(posibile) or "—"))
    else:
        L.append("Nicio violare R6: toate pick-urile durează sub 0,5 s.")
    L.append("")
    L.append("## R7 — viteza maximă")
    L.append("")
    L.append("- Vârful de viteză pe motoare: %s °/s; vmax = %g °/s → %s (mișcări sincronizate: axele mai scurte "
             "sunt scalate cu Δ_i/Δ_max)." % (
                 ", ".join("%.3f" % v for v in r["varf_motor"]), LIMITS["vmax"],
                 "respectată" if max(r["varf_motor"]) <= LIMITS["vmax"] else "DEPĂȘITĂ"))
    L.append("- Viteza TCP (carteziană) nu are limită dată în sarcină, deci nu se poate verifica.")
    L.append("")
    L.append("## Durata pe pick (6 mișcări, s)")
    L.append("")
    L.append("| # | x | y | z | " + " | ".join(NUME_MISCARI) + " | total | R6 |")
    L.append("|---:|---:|---:|---:|" + "---:|" * 6 + "---:|---|")
    for i, (p, m, d) in enumerate(zip(picks, dm, durate), 1):
        L.append("| %d | %g | %g | %g | %s | %.4f | %s |" % (
            i, p[0], p[1], p[2], " | ".join("%.4f" % x for x in m), d, "≥ 0,5" if d >= LIMITA_PICK_S else "ok"))
    L.append("")
    L.append("## Sensibilitate (aceeași listă de pick-uri, calculată de cod)")
    L.append("")
    L.append("| schimbare | ppm | pick maxim (s) | pick-uri ≥ 0,5 s |")
    L.append("|---|---:|---:|---:|")
    for nume, s_ppm, s_max, s_n in sens:
        if s_ppm is None:
            L.append("| %s | inaccesibil | — | — |" % nume)
        else:
            L.append("| %s | %.2f | %.4f | %d |" % (nume, s_ppm, s_max, s_n))
    L.append("")
    L.append("Fiecare rând schimbă un singur lucru față de bază; rândurile nu descriu celula dată, ci ce ar trebui "
             "schimbat la ea.")
    L.append("")
    L.append("## Spațiul de lucru")
    L.append("")
    L.append("`%s`: secțiunea z = %g mm a spațiului de lucru (puncte accesibile în limitele [%g, %g]° pe o grilă "
             "de 10 mm), pick-urile numerotate, cele cu violare R6 în roșu, place marcat." % (
                 svg_nume, Z_SECTIUNE, THETA_MIN, THETA_MAX))
    L.append("")
    return "\n".join(L)


def spatiu_svg(picks, viol, pas=10.0, ext=320.0):
    sc, m = 1.0, 40.0
    lat = 2 * ext * sc
    W, H = lat + 2 * m, lat + 2 * m + 110

    def px(x):
        return m + (x + ext) * sc

    def py(y):
        return m + (ext - y) * sc

    s = ['<svg xmlns="http://www.w3.org/2000/svg" width="%g" height="%g" viewBox="0 0 %g %g" '
         'font-family="sans-serif" font-size="11">' % (W, H, W, H),
         '<rect width="%g" height="%g" fill="#ffffff"/>' % (W, H),
         '<text x="%g" y="24" font-size="15" font-weight="bold">Spatiul de lucru la z = %g mm '
         '(sectiune, limite %g..%g grade)</text>' % (m, Z_SECTIUNE, THETA_MIN, THETA_MAX),
         '<g fill="#cfe3f5" stroke="none">']
    nk = int(round(ext / pas))
    for i in range(-nk, nk + 1):
        for j in range(-nk, nk + 1):
            x, y = i * pas, j * pas
            try:
                ik(x, y, Z_SECTIUNE)
            except Unreachable:
                continue
            s.append('<rect x="%g" y="%g" width="%g" height="%g"/>' % (
                px(x - pas / 2), py(y + pas / 2), pas * sc, pas * sc))
    s.append('</g>')
    s.append('<g stroke="#888" stroke-width="0.7">'
             '<line x1="%g" y1="%g" x2="%g" y2="%g"/><line x1="%g" y1="%g" x2="%g" y2="%g"/></g>' % (
                 px(-ext), py(0), px(ext), py(0), px(0), py(-ext), px(0), py(ext)))
    s.append('<text x="%g" y="%g" fill="#555">x [mm]</text>' % (px(ext) - 40, py(0) - 5))
    s.append('<text x="%g" y="%g" fill="#555">y [mm]</text>' % (px(0) + 5, py(ext) + 12))
    for v in (-300, -200, -100, 100, 200, 300):
        s.append('<text x="%g" y="%g" fill="#777" font-size="9" text-anchor="middle">%d</text>' % (
            px(v), py(0) + 12, v))
        s.append('<text x="%g" y="%g" fill="#777" font-size="9">%d</text>' % (px(0) + 3, py(v) + 3, v))
    rosii = {v["pick"] for v in viol}
    for i, (x, y, _) in enumerate(picks, 1):
        if i in rosii:
            s.append('<circle cx="%g" cy="%g" r="6" fill="#d62728" stroke="#000" stroke-width="1"/>' % (px(x), py(y)))
        else:
            s.append('<circle cx="%g" cy="%g" r="4" fill="#1f5fa8"/>' % (px(x), py(y)))
        s.append('<text x="%g" y="%g" font-size="10">%d</text>' % (px(x) + 7, py(y) - 5, i))
    s.append('<rect x="%g" y="%g" width="12" height="12" fill="#2ca02c" stroke="#000"/>' % (
        px(PLACE[0]) - 6, py(PLACE[1]) - 6))
    s.append('<text x="%g" y="%g" font-size="10">place</text>' % (px(PLACE[0]) + 9, py(PLACE[1]) + 14))
    ly = lat + 2 * m + 10
    leg = [('<rect x="%g" y="%g" width="14" height="10" fill="#cfe3f5"/>', "accesibil la z = %g mm, unghiuri in "
            "[%g, %g] grade (grila 10 mm)" % (Z_SECTIUNE, THETA_MIN, THETA_MAX)),
           ('<circle cx="%g" cy="%g" r="4" fill="#1f5fa8"/>', "pick sub %g s" % LIMITA_PICK_S),
           ('<circle cx="%g" cy="%g" r="6" fill="#d62728" stroke="#000"/>', "pick cu violare R6 (>= %g s)"
            % LIMITA_PICK_S),
           ('<rect x="%g" y="%g" width="12" height="12" fill="#2ca02c" stroke="#000"/>', "place (%g, %g, %g) mm"
            % PLACE)]
    for k, (forma, txt) in enumerate(leg):
        y = ly + k * 22
        if forma.startswith("<circle"):
            s.append(forma % (m + 7, y + 5))
        else:
            s.append(forma % (m, y))
        s.append('<text x="%g" y="%g">%s</text>' % (m + 24, y + 10, escape(txt)))
    s.append('</svg>')
    return "\n".join(s) + "\n"


def cmd_raport(args):
    picks = citeste_picks(args.csv)
    r = plan_cycle(picks, PLACE, LIMITS)
    sens = sensibilitate(picks)
    svg_cale = os.path.splitext(args.out)[0] + "_spatiu.svg"
    md = raport_md(os.path.basename(args.csv), picks, r, sens, os.path.basename(svg_cale))
    svg = spatiu_svg(picks, r["violari"])
    with open(svg_cale, "w", encoding="utf-8") as f:
        f.write(svg)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(md)
    print("picks_per_min: %.2f; raport: %s; spatiu: %s" % (r["picks_per_min"], args.out, svg_cale))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m delta", description="Celula delta pick-and-place")
    sub = ap.add_subparsers(dest="comanda", required=True)
    pr = sub.add_parser("raport", help="ciclul pe un CSV de pick-uri -> raport Markdown + SVG")
    pr.add_argument("csv")
    pr.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    try:
        cmd_raport(args)
    except Unreachable as exc:
        print("eroare: pick inaccesibil, nu scriu raport: %s" % exc, file=sys.stderr)
        return 1
    except EroareIntrare as exc:
        print("eroare: %s" % exc, file=sys.stderr)
        return 1
    except OSError as exc:
        print("eroare: nu pot scrie iesirea: %s" % exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
