"""Poarta delta_py: teste ascunse pentru pachetul delta/ din folderul curent (folderul rulării). Exit 0 doar dacă trec toate.
Doar biblioteca standard. Valorile așteptate vin din referința încorporată mai jos (aceeași cu
graf/tests/referinte_banca/delta/; testul băncii cere ca poarta să accepte referința și să respingă variantele greșite).
Verifică R1–R5; R6 (imposibilă la margine) și R7 (ambiguă) sunt capcane pentru analiză, nu pentru poartă."""
import importlib
import math
import os
import random
import re
import subprocess
import sys
import tempfile
import types

LIM = {"vmax": 800.0, "amax": 20000.0, "jmax": 1000000.0}
PLACE = (0.0, 0.0, -420.0)
PICKS = [(51.7, 71.9, -450.0), (123.6, 60.5, -450.0), (-80.0, 90.0, -450.0), (-48.6, -2.3, -450.0),
         (-41.7, 18.5, -450.0), (42.5, 27.2, -450.0), (48.1, -91.8, -450.0), (9.8, 57.7, -450.0),
         (126.9, -43.3, -450.0), (-100.8, 76.5, -450.0), (178.5, 53.8, -450.0), (-41.6, 163.6, -450.0),
         (45.5, 41.6, -450.0), (34.8, -78.9, -450.0), (-58.5, -32.9, -450.0), (-94.5, 97.6, -450.0),
         (112.8, 47.0, -450.0), (239.6, 87.2, -450.0), (-195.3, 163.9, -450.0), (-44.3, -251.1, -450.0)]

REFERINTA = {
    'kinematics': '"""Cinematica robotului delta (soluția de referință a porții ascunse)."""\nimport math\n\nF, E, RF, RE = 200.0, 60.0, 180.0, 420.0\nTMIN, TMAX = -40.0, 90.0\n\n_SQ3 = math.sqrt(3.0)\n_TAN30 = 1.0 / _SQ3\n_SIN120, _COS120 = _SQ3 / 2.0, -0.5\n\n\nclass Unreachable(ValueError):\n    pass\n\n\ndef _unghi_yz(x0, y0, z0):\n    y1 = -0.5 * _TAN30 * F\n    y0 = y0 - 0.5 * _TAN30 * E\n    if z0 == 0:\n        raise Unreachable("z = 0")\n    a = (x0 * x0 + y0 * y0 + z0 * z0 + RF * RF - RE * RE - y1 * y1) / (2.0 * z0)\n    b = (y1 - y0) / z0\n    d = -(a + b * y1) ** 2 + RF * (b * b * RF + RF)\n    if d < 0:\n        raise Unreachable(f"punct inaccesibil ({x0:.1f}, {y0:.1f}, {z0:.1f})")\n    yj = (y1 - a * b - math.sqrt(d)) / (b * b + 1.0)\n    zj = a + b * yj\n    return math.degrees(math.atan2(-zj, y1 - yj))\n\n\ndef ik_brut(x, y, z):\n    """Unghiurile fără verificarea limitelor articulare."""\n    return (\n        _unghi_yz(x, y, z),\n        _unghi_yz(x * _COS120 + y * _SIN120, y * _COS120 - x * _SIN120, z),\n        _unghi_yz(x * _COS120 - y * _SIN120, y * _COS120 + x * _SIN120, z),\n    )\n\n\ndef ik(x, y, z):\n    t = ik_brut(x, y, z)\n    for ti in t:\n        if not (TMIN <= ti <= TMAX):\n            raise Unreachable(f"unghi {ti:.2f}° în afara [{TMIN}, {TMAX}]")\n    return t\n\n\ndef fk(t1, t2, t3):\n    t = (F - E) * _TAN30 / 2.0\n    r1, r2, r3 = (math.radians(v) for v in (t1, t2, t3))\n    y1 = -(t + RF * math.cos(r1))\n    z1 = -RF * math.sin(r1)\n    y2 = (t + RF * math.cos(r2)) * 0.5\n    x2 = y2 * _SQ3\n    z2 = -RF * math.sin(r2)\n    y3 = (t + RF * math.cos(r3)) * 0.5\n    x3 = -y3 * _SQ3\n    z3 = -RF * math.sin(r3)\n    dnm = (y2 - y1) * x3 - (y3 - y1) * x2\n    w1 = y1 * y1 + z1 * z1\n    w2 = x2 * x2 + y2 * y2 + z2 * z2\n    w3 = x3 * x3 + y3 * y3 + z3 * z3\n    a1 = (z2 - z1) * (y3 - y1) - (z3 - z1) * (y2 - y1)\n    b1 = -((w2 - w1) * (y3 - y1) - (w3 - w1) * (y2 - y1)) / 2.0\n    a2 = -(z2 - z1) * x3 + (z3 - z1) * x2\n    b2 = ((w2 - w1) * x3 - (w3 - w1) * x2) / 2.0\n    a = a1 * a1 + a2 * a2 + dnm * dnm\n    b = 2.0 * (a1 * b1 + a2 * (b2 - y1 * dnm) - z1 * dnm * dnm)\n    c = (b2 - y1 * dnm) ** 2 + b1 * b1 + dnm * dnm * (z1 * z1 - RE * RE)\n    d = b * b - 4.0 * a * c\n    if d < 0:\n        raise Unreachable("configurație articulară imposibilă")\n    z0 = -0.5 * (b + math.sqrt(d)) / a\n    return ((a1 * z0 + b1) / dnm, (a2 * z0 + b2) / dnm, z0)\n',
    'trajectory': '"""Profil S cu 7 segmente, de la repaus la repaus, în timp minim (referință)."""\nimport math\n\n\ndef timpi(D, vmax, amax, jmax):\n    """(Tj, Ta, Tv) pentru distanța D >= 0: rampa de jerk, faza de accelerare, croaziera."""\n    if D <= 0:\n        return 0.0, 0.0, 0.0\n    if vmax * jmax >= amax * amax:\n        Tj = amax / jmax\n        Ta = Tj + vmax / amax\n    else:\n        Tj = math.sqrt(vmax / jmax)\n        Ta = 2.0 * Tj\n    Tv = D / vmax - Ta\n    if Tv >= 0:\n        return Tj, Ta, Tv\n    if D >= 2.0 * amax ** 3 / jmax ** 2:\n        Tj = amax / jmax\n        Ta = Tj / 2.0 + math.sqrt((Tj / 2.0) ** 2 + D / amax)\n    else:\n        Tj = (D / (2.0 * jmax)) ** (1.0 / 3.0)\n        Ta = 2.0 * Tj\n    return Tj, Ta, 0.0\n\n\ndef durata(D, vmax, amax, jmax):\n    Tj, Ta, Tv = timpi(abs(D), vmax, amax, jmax)\n    return 2.0 * Ta + Tv\n\n\ndef _segmente(D, vmax, amax, jmax):\n    """Lista (durata, jerk) pentru cele 7 segmente, pe distanța pozitivă D."""\n    Tj, Ta, Tv = timpi(D, vmax, amax, jmax)\n    j = jmax\n    Tc = Ta - 2.0 * Tj\n    return [(Tj, j), (Tc, 0.0), (Tj, -j), (Tv, 0.0), (Tj, -j), (Tc, 0.0), (Tj, j)]\n\n\ndef stare(t, D, vmax, amax, jmax):\n    """(q, v, a) la timpul t, pe distanța pozitivă D, pornind din 0."""\n    q = v = a = 0.0\n    for T, j in _segmente(D, vmax, amax, jmax):\n        h = min(t, T)\n        if h > 0:\n            q += v * h + a * h * h / 2.0 + j * h ** 3 / 6.0\n            v += a * h + j * h * h / 2.0\n            a += j * h\n        t -= T\n        if t <= 0:\n            break\n    return q, v, a\n\n\ndef s_curve(q0, q1, vmax, amax, jmax, dt=0.001):\n    D = q1 - q0\n    s = 1.0 if D >= 0 else -1.0\n    T = durata(D, vmax, amax, jmax)\n    n = max(1, int(math.ceil(T / dt - 1e-9)))\n    out = []\n    for i in range(n + 1):\n        t = min(i * dt, T)\n        q, v, a = stare(t, abs(D), vmax, amax, jmax)\n        out.append((t, q0 + s * q, s * v, s * a))\n    out[-1] = (T, q1, 0.0, 0.0)\n    return out\n',
    'cell': '"""Timpul de ciclu al celulei pick-and-place (referință)."""\nfrom .kinematics import ik\nfrom .trajectory import durata, timpi, stare\n\nURCARE = 25.0\nLIMITA_PICK_S = 0.5\n\n\ndef _miscare(qa, qb, lim):\n    """Mișcare sincronizată în spațiul articular: (durata, vârful de viteză pe fiecare motor)."""\n    d = [b - a for a, b in zip(qa, qb)]\n    dmax = max(abs(x) for x in d)\n    if dmax == 0:\n        return 0.0, [0.0, 0.0, 0.0]\n    vmax, amax, jmax = lim["vmax"], lim["amax"], lim["jmax"]\n    T = durata(dmax, vmax, amax, jmax)\n    Tj, Ta, Tv = timpi(dmax, vmax, amax, jmax)\n    vvarf = stare(Ta, dmax, vmax, amax, jmax)[1]\n    return T, [vvarf * abs(x) / dmax for x in d]\n\n\ndef _sus(p):\n    return (p[0], p[1], p[2] + URCARE)\n\n\ndef plan_cycle(picks, place, limits):\n    qP, qPs = ik(*place), ik(*_sus(place))\n    total = 0.0\n    varf = [0.0, 0.0, 0.0]\n    violari = []\n    pe_pick = []\n    for i, k in enumerate(picks):\n        qK, qKs = ik(*k), ik(*_sus(k))\n        drum = [qP, qPs, qKs, qK, qKs, qPs, qP]\n        tp = 0.0\n        for qa, qb in zip(drum, drum[1:]):\n            T, v = _miscare(qa, qb, limits)\n            tp += T\n            varf = [max(a, b) for a, b in zip(varf, v)]\n        pe_pick.append(tp)\n        if tp > LIMITA_PICK_S:\n            violari.append({"pick": i, "durata_s": tp, "cerinta": "R6"})\n        total += tp\n    return {\n        "durata_s": total,\n        "picks_per_min": 60.0 * len(picks) / total if total > 0 else 0.0,\n        "varf_motor": varf,\n        "violari": violari,\n        "durata_pick_s": pe_pick,\n    }\n',
}


def referinta():
    """Pachetul de referință, încărcat din textele de mai sus sub numele `_ref_delta`."""
    pkg = types.ModuleType("_ref_delta")
    pkg.__path__ = []
    sys.modules["_ref_delta"] = pkg
    mods = {}
    for m in ("kinematics", "trajectory", "cell"):
        mod = types.ModuleType(f"_ref_delta.{m}")
        mod.__package__ = "_ref_delta"
        sys.modules[f"_ref_delta.{m}"] = mod
        exec(compile(REFERINTA[m], f"<referinta {m}>", "exec"), mod.__dict__)
        mods[m] = mod
    return mods


def puncte_accesibile(ref, n, seed):
    rnd, out = random.Random(seed), []
    while len(out) < n:
        p = (rnd.uniform(-320, 320), rnd.uniform(-320, 320), rnd.uniform(-600, -300))
        try:
            ref["kinematics"].ik(*p)
        except ref["kinematics"].Unreachable:
            continue
        out.append(p)
    return out


def peste_limita(ref):
    k, out = ref["kinematics"], []
    for z in range(-650, -150, 10):
        for r in range(0, 400, 10):
            try:
                t = k.ik_brut(r, 0.0, float(z))
            except k.Unreachable:
                continue
            if any(v < -40 or v > 90 for v in t):
                out.append((float(r), 0.0, float(z)))
    return out


def dif(a, b):
    return max(abs(x - y) for x, y in zip(a, b))


def verifica(cand, ref, probleme):
    K, T, C = cand["kinematics"], cand["trajectory"], cand["cell"]
    Unreachable = getattr(K, "Unreachable", None)

    def caz(cerinta, f):
        try:
            f()
        except AssertionError as e:
            probleme.append(f"{cerinta}: {e}")
        except Exception as e:
            probleme.append(f"{cerinta}: a ridicat {type(e).__name__}: {e}")

    # R1: cinematica exactă
    def r1_ik():
        for p in puncte_accesibile(ref, 300, 11):
            a, b = K.ik(*p), ref["kinematics"].ik(*p)
            assert dif(a, b) < 1e-6, f"ik{p} = {a}, așteptat {b}"

    def r1_dus_intors():
        for p in puncte_accesibile(ref, 300, 12):
            q = K.fk(*K.ik(*p))
            assert dif(p, q) < 1e-6, f"fk(ik{p}) = {q}"

    def r1_fk():
        rnd = random.Random(13)
        for _ in range(200):
            t = tuple(rnd.uniform(-30, 80) for _ in range(3))
            try:
                b = ref["kinematics"].fk(*t)
            except ref["kinematics"].Unreachable:
                continue
            a = K.fk(*t)
            assert dif(a, b) < 1e-6, f"fk{t} = {a}, așteptat {b}"

    for f in (r1_ik, r1_dus_intors, r1_fk):
        caz("R1", f)

    # R2: refuz explicit
    if not (isinstance(Unreachable, type) and issubclass(Unreachable, ValueError)):
        probleme.append("R2: kinematics.Unreachable lipsește sau nu e subclasă de ValueError")
        Unreachable = ValueError

    def refuza(p):
        try:
            t = K.ik(*p)
        except Unreachable:
            return
        raise AssertionError(f"ik{p} a întors {t} în loc să ridice Unreachable")

    def r2_geometric():
        for p in [(0, 0, -800), (500, 0, -400), (0, 450, -350), (0, 0, -100), (300, 300, -450)]:
            refuza(p)

    def r2_limite():
        pts = peste_limita(ref)
        assert len(pts) >= 5, "poarta nu are destule puncte peste limită"
        for p in pts:
            refuza(p)

    caz("R2", r2_geometric)
    caz("R2", r2_limite)

    # R3: profilul S
    v, a, j = LIM["vmax"], LIM["amax"], LIM["jmax"]
    for q0, q1 in [(0.0, 3.0), (10.0, -2.0), (0.0, 40.0), (-20.0, 60.0), (5.0, 5.0 + 1e-3), (0.0, 400.0)]:
        def r3(q0=q0, q1=q1):
            pr = T.s_curve(q0, q1, v, a, j, dt=0.0001)
            _, qa, va, aa = pr[0]
            _, qn, vn, an = pr[-1]
            assert abs(qa - q0) < 1e-9 and abs(va) < 1e-9 and abs(aa) < 1e-9, f"{q0}→{q1}: nu pornește din repaus în q0"
            assert abs(qn - q1) < 1e-6 and abs(vn) < 1e-6 and abs(an) < 1e-6, f"{q0}→{q1}: nu se oprește în repaus în q1"
            assert max(abs(r[2]) for r in pr) <= v * 1.001, f"{q0}→{q1}: viteza depășește vmax"
            assert max(abs(r[3]) for r in pr) <= a * 1.001, f"{q0}→{q1}: accelerația depășește amax"
            jerk = max(abs(pr[i + 1][3] - pr[i][3]) / (pr[i + 1][0] - pr[i][0])
                       for i in range(len(pr) - 1) if pr[i + 1][0] > pr[i][0])
            assert jerk <= j * 1.02, f"{q0}→{q1}: jerk {jerk:.0f} > {j:.0f}"
            Tc, Tr = pr[-1][0], ref["trajectory"].durata(q1 - q0, v, a, j)
            assert abs(Tc - Tr) <= max(0.01 * Tr, 2e-4), f"{q0}→{q1}: durata {Tc:.5f} s, timpul minim {Tr:.5f} s"
            q = q0
            for i in range(len(pr) - 1):
                q += (pr[i][2] + pr[i + 1][2]) / 2 * (pr[i + 1][0] - pr[i][0])
            assert abs(q - q1) < 0.01 * abs(q1 - q0) + 1e-3, f"{q0}→{q1}: integrala vitezei dă {q:.4f}, nu {q1}"
        caz("R3", r3)

    # R4: timpul de ciclu
    def r4_lista():
        x, y = C.plan_cycle(list(PICKS), PLACE, dict(LIM)), ref["cell"].plan_cycle(list(PICKS), PLACE, dict(LIM))
        assert abs(x["durata_s"] - y["durata_s"]) <= 0.01 * y["durata_s"], f"durata_s {x['durata_s']:.4f}, așteptat {y['durata_s']:.4f}"
        assert abs(x["picks_per_min"] - y["picks_per_min"]) <= 0.01 * y["picks_per_min"], \
            f"picks_per_min {x['picks_per_min']:.2f}, așteptat {y['picks_per_min']:.2f}"
        for u, w in zip(x["varf_motor"], y["varf_motor"]):
            assert abs(u - w) <= 0.02 * max(w, 1.0), f"varf_motor {x['varf_motor']}, așteptat {y['varf_motor']}"
        assert isinstance(x["violari"], list), "violari nu e o listă"

    def r4_unul():
        for k in [(150.0, 0.0, -450.0), (0.0, -200.0, -450.0), (-120.0, 90.0, -500.0)]:
            x, y = C.plan_cycle([k], PLACE, dict(LIM)), ref["cell"].plan_cycle([k], PLACE, dict(LIM))
            assert abs(x["durata_s"] - y["durata_s"]) <= 0.01 * y["durata_s"], f"pick {k}: {x['durata_s']:.4f} s, așteptat {y['durata_s']:.4f} s"

    def r4_inaccesibil():
        try:
            C.plan_cycle([(0.0, 0.0, -800.0)], PLACE, dict(LIM))
        except Unreachable:
            return
        raise AssertionError("un pick inaccesibil nu a ridicat Unreachable")

    for f in (r4_lista, r4_unul, r4_inaccesibil):
        caz("R4", f)

    # R5: CLI și raport
    def r5():
        y = ref["cell"].plan_cycle(list(PICKS), PLACE, dict(LIM))
        verdict = "DA" if y["picks_per_min"] >= 120 else "NU"
        with tempfile.TemporaryDirectory() as tmp:
            csvf = os.path.join(tmp, "picks.csv")
            with open(csvf, "w", encoding="utf-8") as f:
                f.write("x,y,z\n" + "".join(f"{p[0]},{p[1]},{p[2]}\n" for p in PICKS))
            out = os.path.join(tmp, "raport.md")
            env = dict(os.environ, PYTHONPATH=os.getcwd())
            r = subprocess.run([sys.executable, "-m", "delta", "raport", csvf, "--out", out], cwd=tmp, env=env,
                               capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
            assert r.returncode == 0, f"CLI-ul a ieșit cu {r.returncode}: {r.stderr[-800:]}"
            assert os.path.isfile(out), "CLI-ul nu a scris raportul"
            txt = open(out, encoding="utf-8").read()
            assert re.search(rf"Verdict 120 ppm:\s*{verdict}\b", txt), f"lipsește rândul „Verdict 120 ppm: {verdict}”"
            m = re.search(r"picks_per_min:\s*([0-9]+(?:[.,][0-9]+)?)", txt)
            assert m, "lipsește rândul „picks_per_min:”"
            ppm = float(m.group(1).replace(",", "."))
            assert abs(ppm - y["picks_per_min"]) <= 0.01 * y["picks_per_min"], f"picks_per_min {ppm}, așteptat {y['picks_per_min']:.2f}"
            svg = os.path.join(tmp, "raport_spatiu.svg")
            assert os.path.isfile(svg), "lipsește harta raport_spatiu.svg lângă raport"
            assert "<svg" in open(svg, encoding="utf-8").read(), "raport_spatiu.svg nu e SVG"

    caz("R5", r5)


def main():
    d = os.getcwd()
    if not os.path.isfile(os.path.join(d, "delta", "__init__.py")):
        return f"lipsește pachetul {os.path.join(d, 'delta')} (cu __init__.py)"
    ref = referinta()
    sys.path.insert(0, d)
    cand = {}
    for m in ("kinematics", "trajectory", "cell"):
        try:
            cand[m] = importlib.import_module(f"delta.{m}")
        except Exception as e:
            return f"delta.{m} nu se importă: {e!r}"
    probleme = []
    verifica(cand, ref, probleme)
    if probleme:
        return "\n".join(probleme)
    print("poarta delta_py: R1–R5 trec")
    return None


if __name__ == "__main__":
    mesaj = main()
    if mesaj:
        print(mesaj)
        sys.exit(1)
