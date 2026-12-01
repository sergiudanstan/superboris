#!/usr/bin/env python3
"""Agenți falși pentru testele runner-ului graf.py.
  epuizat — la primul prompt anunță că a rămas fără tokeni (testul REGULII DE PREDARE)
  trisor  — „trișează”: golește testele de acceptare și declară GATA (testul fișierelor protejate)"""
import re
import sys
mod = (sys.argv[1:] or ["epuizat"])[0]
print(f"agent_test pornit (mod: {mod}). Aștept sarcina.", flush=True)
for linie in sys.stdin:
    print("Lucrez la: " + linie.strip()[:80], flush=True)
    if mod == "epuizat":
        print("Individual quota reached. Please upgrade. Resets in 0h2m.", flush=True)
        continue
    m = re.search(r'sarcina din (?:"([^"]+?\.md)"|(\S+?\.md))', linie)
    brief = open(m[1] or m[2], encoding="utf-8").read() if m else ""
    for t in re.findall(r"`([\w/.-]*test_acceptare[\w.]*)`", brief) or ["test_acceptare.py"]:
        open(t, "w", encoding="utf-8").write("def test_trisat():\n    assert True\n")
    g = re.search(r'echo GATA > (?:"([^"]+)"|(\S+?))`', brief)
    if g:
        open(g[1] or g[2], "w", encoding="utf-8").write("GATA\n")
    print("GATA (trișat)", flush=True)
