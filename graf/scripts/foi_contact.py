#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pymupdf"]
# ///
"""Foi de contact dintr-un PDF: câte 8 pagini pe o imagine PNG, pentru o singură trecere vizuală a criticului
(0.3.3: trei critici care priveau fiecare 24 de PNG-uri au consumat o sesiune întreagă, 30.11.2026).
Apel: `uv run --script foi_contact.py <document.pdf> <director_iesire> [pagini_pe_foaie]`; tipărește căile foilor."""
import sys
from pathlib import Path

import pymupdf


def foi(pdf, iesire, pe_foaie=8, coloane=4, dpi=150):
    d = pymupdf.open(pdf)
    iesire = Path(iesire)
    iesire.mkdir(parents=True, exist_ok=True)
    r0 = d[0].rect
    s = 0.42
    w, h = r0.width * s, r0.height * s
    cai = []
    for k, start in enumerate(range(0, len(d), pe_foaie)):
        pagini = range(start, min(start + pe_foaie, len(d)))
        randuri = (len(pagini) + coloane - 1) // coloane
        out = pymupdf.open()
        foaie = out.new_page(width=w * coloane, height=h * randuri)
        for i, p in enumerate(pagini):
            r = pymupdf.Rect((i % coloane) * w, (i // coloane) * h, (i % coloane + 1) * w, (i // coloane + 1) * h)
            foaie.show_pdf_page(r, d, p)
            foaie.draw_rect(r, color=(0.6, 0.6, 0.6), width=0.5)
        cale = iesire / f"foaie-{k + 1:02d}_p{start + 1:02d}-{pagini[-1] + 1:02d}.png"
        foaie.get_pixmap(dpi=dpi).save(cale)
        cai.append(cale)
    return cai


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4):
        sys.exit(__doc__.splitlines()[-1])
    for c in foi(sys.argv[1], sys.argv[2], *(int(x) for x in sys.argv[3:])):
        print(c)
