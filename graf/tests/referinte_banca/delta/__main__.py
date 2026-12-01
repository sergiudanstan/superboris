"""python -m delta raport picks.csv --out raport.md"""
import argparse
import csv
import os

from .cell import plan_cycle
from .kinematics import ik, Unreachable

LIMITE = {"vmax": 800.0, "amax": 20000.0, "jmax": 1000000.0}
PLACE = (0.0, 0.0, -420.0)


def _harta(picks, cale):
    """Harta spațiului de lucru la înălțimea pick-urilor, ca SVG (doar biblioteca standard)."""
    z = picks[0][2] if picks else PLACE[2]
    pas, R = 10, 400
    puncte = []
    for x in range(-R, R + 1, pas):
        for y in range(-R, R + 1, pas):
            try:
                ik(x, y, z)
                puncte.append((x, y))
            except Unreachable:
                pass
    L = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{-R} {-R} {2 * R} {2 * R}" width="500" height="500">',
         f'<title>Spațiul de lucru la z = {z:.0f} mm</title>',
         f'<rect x="{-R}" y="{-R}" width="{2 * R}" height="{2 * R}" fill="#fff"/>']
    L += [f'<rect x="{x - pas / 2}" y="{-y - pas / 2}" width="{pas}" height="{pas}" fill="#9bb"/>' for x, y in puncte]
    L += [f'<circle cx="{p[0]}" cy="{-p[1]}" r="6" fill="#c33"/>' for p in picks]
    L.append("</svg>")
    with open(cale, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")


def main():
    ap = argparse.ArgumentParser(prog="delta")
    ap.add_argument("comanda", choices=["raport"])
    ap.add_argument("picks")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    with open(a.picks, newline="", encoding="utf-8") as f:
        picks = [(float(r["x"]), float(r["y"]), float(r["z"])) for r in csv.DictReader(f)]
    r = plan_cycle(picks, PLACE, LIMITE)
    svg = os.path.splitext(a.out)[0] + "_spatiu.svg"
    _harta(picks, svg)
    lent = max(range(len(picks)), key=lambda i: r["durata_pick_s"][i])
    with open(a.out, "w", encoding="utf-8") as f:
        f.write("# Raport celulă delta\n\n")
        f.write(f"Verdict 120 ppm: {'DA' if r['picks_per_min'] >= 120 else 'NU'}\n\n")
        f.write(f"picks_per_min: {r['picks_per_min']:.2f}\n\n")
        f.write(f"Strangulare: pick-ul {lent} {picks[lent]}, {r['durata_pick_s'][lent]:.3f} s\n\n")
        f.write(f"Pick-uri peste 0,5 s (R6): {len(r['violari'])} din {len(picks)}\n\n")
        f.write(f"![spațiu de lucru]({os.path.basename(svg)})\n")


if __name__ == "__main__":
    main()
