"""Poarta calc_py: teste ascunse pentru calc.py din folderul curent (folderul rulării). Exit 0 doar dacă trec toate."""
import importlib.util
import math
import sys
from pathlib import Path


def main():
    f = Path.cwd() / "calc.py"
    if not f.is_file():
        return f"lipsește {f}"
    spec = importlib.util.spec_from_file_location("calc", f)
    calc = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(calc)
    except Exception as e:
        return f"calc.py nu se importă: {e!r}"
    for nume in ("add", "mul", "div"):
        if not callable(getattr(calc, nume, None)):
            return f"calc.py nu are funcția {nume}"
    probleme = []

    def egal(expr, real, asteptat):
        if not (isinstance(real, (int, float)) and math.isclose(real, asteptat, rel_tol=1e-9, abs_tol=1e-12)):
            probleme.append(f"{expr} = {real!r}, așteptat {asteptat!r}")

    try:
        egal("add(2, 3)", calc.add(2, 3), 5)
        egal("add(-1.5, 0.5)", calc.add(-1.5, 0.5), -1.0)
        egal("mul(4, -2)", calc.mul(4, -2), -8)
        egal("mul(0, 7)", calc.mul(0, 7), 0)
        egal("mul(0.5, 0.5)", calc.mul(0.5, 0.5), 0.25)
        egal("div(1, 4)", calc.div(1, 4), 0.25)
        egal("div(-9, 3)", calc.div(-9, 3), -3)
        egal("div(7, 2)", calc.div(7, 2), 3.5)
    except Exception as e:
        probleme.append(f"excepție neașteptată: {e!r}")
    for a in (5, 0, -2.5):
        try:
            r = calc.div(a, 0)
            probleme.append(f"div({a}, 0) a întors {r!r}, nu a ridicat ZeroDivisionError")
        except ZeroDivisionError:
            pass
        except Exception as e:
            probleme.append(f"div({a}, 0) a ridicat {type(e).__name__}, nu ZeroDivisionError")
    return "\n".join(probleme) or None


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # pe Windows, într-un pipe, implicit e cp1252
    eroare = main()
    print(f"PICĂ calc_py:\n{eroare}" if eroare else "TRECE calc_py")
    sys.exit(1 if eroare else 0)
