"""Teste de acceptare pentru pachetul `delta/` (celula delta pick-and-place, 120 ppm).

Rulare din radacina: python3 -m unittest -q test_delta      (doar biblioteca standard)

`delta` se importa numai in interiorul testelor: fara implementare, fiecare test pica pe modulul lipsa.

BLOC DE CONTRACT (fiecare prag prin care testele accepta sau resping ceva)
--------------------------------------------------------------------------
Geometrie: f=200, e=60 sunt LATURI (raze inscrise f/(2*sqrt3)=57.735, e/(2*sqrt3)=17.321), rf=180, re=420;
bratul 1 spre -y, bratele 2, 3 la +120, +240 grade; theta>0 = brat in jos; cotul spre exterior; limite -40..+90.
  ik(0,0,-420)        = (18.443581,)*3                        tol 1e-5 grade
  ik(0,0,-395)        = (11.324956,)*3                        tol 1e-5 grade
  ik(239.6,87.2,-450) = (67.558238, 10.796128, 75.484367)     tol 1e-5 grade (asimetria fixeaza ordinea bratelor)
  fk(*ik(p)) == p     tol 1e-6 mm,  grila x,y in {-150,-75,0,75,150}, z in {-470,-440,-410,-380} + cele 20 de pick-uri
  ik(*fk(t)) == t     tol 1e-6 grade, grila t_i in {-39.5,-20,0,25,50,75,89.5} (343 combinatii, inclusiv langa limite)
  Unreachable(ValueError) pentru (0,0,-200), (400,0,-450), (0,0,-700) [geometric], (0,0,-250) [theta ~ -52],
  (0,330,-420) [theta1 ~ 98.7]; ik nu returneaza nimic in aceste cazuri.
s_curve(q0,q1,800,20000,1e6), dt implicit 0.001:
  T: d=10 -> 0.068399, d=30 -> 0.1, d=100 -> 0.185            tol 1e-6 s (T exact, nu rotunjit la dt)
  primul esantion (0.0, q0, 0.0, 0.0)                         tol 1e-12
  ultimul esantion (T, q1, 0.0, 0.0)                          tol 1e-9
  esantioanele intermediare la k*dt (tol 1e-9), toate < T, fara gol: ultimul intermediar + dt >= T - 1e-9
  |v| <= vmax*(1+1e-9), |a| <= amax*(1+1e-9), |da/dt| <= jmax*(1+1e-6) (perechi cu dt > 1e-9), q monoton (1e-12)
  d negativ: oglinda exacta a lui d pozitiv (t egal, q oglindit, v si a cu semn schimbat)  tol 1e-9
plan_cycle(picks din picks.csv, (0,0,-420), limits):
  durata_s = 8.89167 (tol 1e-3);  picks_per_min = 134.958 (tol 0.05) si = 60*n/durata_s (rel 1e-9)
  varf_motor: lista de 3, fiecare in (799, 800*(1+1e-9)]
  violari: exact pick-urile 18, 19, 20 (1-based), {"pick", "durata_s", "regula": "R6"}, durata 0.51390 (tol 2e-4)
  durata pick 1 = 0.4272, pick 5 = 0.3972, pick 18 = 0.5139 (tol 1e-3, calculate ca plan_cycle pe lista de un pick)
  pick inaccesibil in lista -> Unreachable
CLI `python -m delta raport picks.csv --out r.md` (cwd = director temporar, PYTHONPATH = folderul acestui fisier,
timeout 120 s): exit 0; liniile intregi exacte `Verdict 120 ppm: DA` si `picks_per_min: 134.96`; "strangulare" si
"jmax" sau "jerk" (fara diferenta de majuscule); r_spatiu.svg langa r.md, XML valid cu radacina <svg>.
CSV cu pick inaccesibil: exit nenul, fara "Traceback" pe stdout/stderr (testul importa intai `delta`, ca sa nu
treaca pe gol fara implementare).

PESTE CONTRACT (fixat de teste, derivat din sarcina, nu scris literal in contractul nodului)
--------------------------------------------------------------------------------------------
  P1 durata_s pe lista intreaga = suma duratelor pick-urilor rulate separat (rel 1e-6), independenta de ordine;
     indexul din violari e pozitia in lista primita (lista inversata -> pick-urile 1, 2, 3).
  P2 varf_motor pe un singur pick (239.6, 87.2, -450) = [680.345 (tol 0.5), 253.963 (tol 1.0), (799, 800]]:
     miscarea sincronizata scaleaza viteza axelor lente cu d_i/d_max (o miscare nesincronizata da 800 pe axa 1).
  P3 consistenta (t, q, v, a): dq ~ (v_k+v_k+1)/2*dt (tol jmax*dt^3/6 + 1e-9), dv ~ (a_k+a_k+1)/2*dt
     (tol jmax*dt^2/2 + 1e-9); regimurile atinse: d=100 atinge vmax (rel 1e-6), d=30 atinge amax (rel 1e-6) fara vmax,
     d=10 nu atinge amax.
  P4 s_curve(q0,q0,...) (d=0): toate esantioanele sunt (0.0, q0, 0.0, 0.0), cel putin unul.
  P5 s_curve(0,10,...,dt=0.01): esantioane la 0, 0.01, ..., 0.06 si ultimul la T=0.068399 (parametrul dt e folosit).
  P6 CLI pe 5 copii ale pick-ului 18 -> `Verdict 120 ppm: NU`, picks_per_min ~ 116.76 (tol 0.01) (verdictul nu e fix).
  P7 CLI cu --out raport_x.md -> raport_x_spatiu.svg (numele SVG vine din numele raportului).
  P8 CLI cu pick inaccesibil: daca exista r.md, nu contine o linie "Verdict 120 ppm: ...".
"""
import csv
import itertools
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.abspath(__file__))
CSV_PATH = os.path.join(ROOT, "picks.csv")
LIMITS = {"vmax": 800.0, "amax": 20000.0, "jmax": 1000000.0}
PLACE = (0.0, 0.0, -420.0)
VMAX, AMAX, JMAX = LIMITS["vmax"], LIMITS["amax"], LIMITS["jmax"]


def _kin():
    from delta import kinematics
    return kinematics


def _traj():
    from delta import trajectory
    return trajectory


def _cell():
    from delta import cell
    return cell


def _picks():
    with open(CSV_PATH, newline="") as f:
        return [(float(r["x"]), float(r["y"]), float(r["z"])) for r in csv.DictReader(f)]


def _run_cli(tmp, csv_name, out_name):
    env = dict(os.environ)
    env["PYTHONPATH"] = ROOT
    return subprocess.run([sys.executable, "-m", "delta", "raport", csv_name, "--out", out_name],
                          cwd=tmp, env=env, capture_output=True, text=True, timeout=120)


def _write_csv(path, rows):
    with open(path, "w", newline="") as f:
        f.write("x,y,z\n")
        for x, y, z in rows:
            f.write("%r,%r,%r\n" % (x, y, z))


# --------------------------------------------------------------------------- R1, R2: cinematica
class TestKinematics(unittest.TestCase):
    def assertTripleAlmost(self, got, exp, tol, msg=""):
        self.assertEqual(len(got), 3, msg)
        for g, e in zip(got, exp):
            self.assertLessEqual(abs(g - e), tol, "%s: %r != %r" % (msg, tuple(got), tuple(exp)))

    def test_ik_place(self):
        k = _kin()
        self.assertTripleAlmost(k.ik(0.0, 0.0, -420.0), (18.443581,) * 3, 1e-5, "ik(0,0,-420)")

    def test_ik_above_place(self):
        k = _kin()
        self.assertTripleAlmost(k.ik(0.0, 0.0, -395.0), (11.324956,) * 3, 1e-5, "ik(0,0,-395)")

    def test_ik_asymmetric_fixes_arm_order(self):
        k = _kin()
        self.assertTripleAlmost(k.ik(239.6, 87.2, -450.0), (67.558238, 10.796128, 75.484367), 1e-5,
                                "ik(239.6,87.2,-450)")

    def test_fk_of_ik_grid(self):
        k = _kin()
        xs = (-150.0, -75.0, 0.0, 75.0, 150.0)
        pts = list(itertools.product(xs, xs, (-470.0, -440.0, -410.0, -380.0))) + _picks()
        for p in pts:
            q = k.ik(*p)
            back = k.fk(*q)
            self.assertTripleAlmost(back, p, 1e-6, "fk(ik(%r))" % (p,))

    def test_ik_of_fk_angle_grid(self):
        k = _kin()
        vals = (-39.5, -20.0, 0.0, 25.0, 50.0, 75.0, 89.5)
        for t in itertools.product(vals, repeat=3):
            p = k.fk(*t)
            self.assertTripleAlmost(k.ik(*p), t, 1e-6, "ik(fk(%r))" % (t,))

    def test_unreachable_is_valueerror(self):
        k = _kin()
        self.assertTrue(issubclass(k.Unreachable, ValueError))

    def test_ik_rejects_geometrically_unreachable(self):
        k = _kin()
        for p in ((0.0, 0.0, -200.0), (400.0, 0.0, -450.0), (0.0, 0.0, -700.0)):
            with self.assertRaises(k.Unreachable, msg="ik%r trebuia sa ridice Unreachable" % (p,)):
                k.ik(*p)

    def test_ik_rejects_joint_limits(self):
        k = _kin()
        for p in ((0.0, 0.0, -250.0), (0.0, 330.0, -420.0)):
            with self.assertRaises(k.Unreachable, msg="ik%r incalca limitele -40..90" % (p,)):
                k.ik(*p)


# --------------------------------------------------------------------------- R3: profil S
class TestSCurve(unittest.TestCase):
    T_REF = {10.0: 0.068399, 30.0: 0.1, 100.0: 0.185}

    def check_profile(self, q0, q1, samples, dt=0.001):
        n = len(samples)
        self.assertGreaterEqual(n, 2)
        for s in samples:
            self.assertEqual(len(s), 4)
        t0, qa, va, aa = samples[0]
        for g, e in zip((t0, qa, va, aa), (0.0, q0, 0.0, 0.0)):
            self.assertLessEqual(abs(g - e), 1e-12, "primul esantion %r" % (samples[0],))
        T, qb, vb, ab = samples[-1]
        self.assertLessEqual(abs(qb - q1), 1e-9, "ultimul q %r" % (samples[-1],))
        self.assertLessEqual(abs(vb), 1e-9, "ultimul v %r" % (samples[-1],))
        self.assertLessEqual(abs(ab), 1e-9, "ultimul a %r" % (samples[-1],))
        # esantioanele intermediare la k*dt, toate < T, fara gol inainte de T
        for kk, s in enumerate(samples[:-1]):
            self.assertLessEqual(abs(s[0] - kk * dt), 1e-9, "esantionul %d la t=%r, nu la k*dt" % (kk, s[0]))
            self.assertLess(s[0], T + 1e-12)
        self.assertGreaterEqual(samples[-2][0] + dt, T - 1e-9, "lipsesc esantioane inainte de T")
        sg = 1.0 if q1 >= q0 else -1.0
        for (ta, qa, va, aa), (tb, qb2, vb2, ab2) in zip(samples, samples[1:]):
            self.assertGreaterEqual(tb, ta)
            self.assertLessEqual(abs(va), VMAX * (1 + 1e-9), "|v| > vmax la t=%r" % ta)
            self.assertLessEqual(abs(aa), AMAX * (1 + 1e-9), "|a| > amax la t=%r" % ta)
            self.assertGreaterEqual(sg * (qb2 - qa), -1e-12, "q nemonoton la t=%r" % ta)
            h = tb - ta
            if h > 1e-9:
                self.assertLessEqual(abs(ab2 - aa) / h, JMAX * (1 + 1e-6), "|da/dt| > jmax la t=%r" % ta)
                self.assertLessEqual(abs((qb2 - qa) - (va + vb2) / 2 * h), JMAX * h ** 3 / 6 + 1e-9,
                                     "q si v inconsistente la t=%r" % ta)
                self.assertLessEqual(abs((vb2 - va) - (aa + ab2) / 2 * h), JMAX * h ** 2 / 2 + 1e-9,
                                     "v si a inconsistente la t=%r" % ta)
        return T

    def test_T_exact_three_regimes(self):
        tr = _traj()
        for d, Tref in self.T_REF.items():
            s = tr.s_curve(0.0, d, VMAX, AMAX, JMAX)
            T = self.check_profile(0.0, d, s)
            self.assertLessEqual(abs(T - Tref), 1e-6, "delta=%g: T=%r, astept %r" % (d, T, Tref))

    def test_negative_and_offset(self):
        tr = _traj()
        for d, Tref in self.T_REF.items():
            for q0 in (0.0, 5.0, -12.5):
                s = tr.s_curve(q0, q0 - d, VMAX, AMAX, JMAX)
                T = self.check_profile(q0, q0 - d, s)
                self.assertLessEqual(abs(T - Tref), 1e-6, "delta=-%g q0=%g: T=%r" % (d, q0, T))

    def test_negative_is_mirror(self):
        tr = _traj()
        for d in self.T_REF:
            pos = tr.s_curve(0.0, d, VMAX, AMAX, JMAX)
            neg = tr.s_curve(0.0, -d, VMAX, AMAX, JMAX)
            self.assertEqual(len(pos), len(neg))
            for (t1, q1, v1, a1), (t2, q2, v2, a2) in zip(pos, neg):
                self.assertLessEqual(abs(t1 - t2), 1e-9)
                self.assertLessEqual(abs(q1 + q2), 1e-9)
                self.assertLessEqual(abs(v1 + v2), 1e-9)
                self.assertLessEqual(abs(a1 + a2), 1e-9)

    def test_regimes_reached(self):
        tr = _traj()
        s100 = tr.s_curve(0.0, 100.0, VMAX, AMAX, JMAX)
        self.assertGreaterEqual(max(abs(s[2]) for s in s100), VMAX * (1 - 1e-6), "d=100 trebuie sa atinga vmax")
        s30 = tr.s_curve(0.0, 30.0, VMAX, AMAX, JMAX)
        self.assertGreaterEqual(max(abs(s[3]) for s in s30), AMAX * (1 - 1e-6), "d=30 trebuie sa atinga amax")
        self.assertLess(max(abs(s[2]) for s in s30), VMAX * (1 - 1e-6), "d=30 nu atinge vmax")
        s10 = tr.s_curve(0.0, 10.0, VMAX, AMAX, JMAX)
        self.assertLess(max(abs(s[3]) for s in s10), AMAX * (1 - 1e-6), "d=10 e regim pur de jerk")

    def test_dt_parameter(self):
        tr = _traj()
        s = tr.s_curve(0.0, 10.0, VMAX, AMAX, JMAX, dt=0.01)
        T = self.check_profile(0.0, 10.0, s, dt=0.01)
        self.assertEqual(len(s), 8)
        self.assertLessEqual(abs(T - 0.068399), 1e-6)

    def test_zero_move(self):
        tr = _traj()
        s = tr.s_curve(7.0, 7.0, VMAX, AMAX, JMAX)
        self.assertGreaterEqual(len(s), 1)
        for smp in s:
            for g, e in zip(smp, (0.0, 7.0, 0.0, 0.0)):
                self.assertLessEqual(abs(g - e), 1e-12, "d=0: %r" % (smp,))


# --------------------------------------------------------------------------- R4, R6, R7: ciclul
class TestPlanCycle(unittest.TestCase):
    def plan(self, picks):
        return _cell().plan_cycle(list(picks), PLACE, dict(LIMITS))

    def test_cycle_totals(self):
        picks = _picks()
        self.assertEqual(len(picks), 20)
        r = self.plan(picks)
        self.assertLessEqual(abs(r["durata_s"] - 8.89167), 1e-3, "durata_s=%r" % r["durata_s"])
        self.assertLessEqual(abs(r["picks_per_min"] - 134.958), 0.05, "picks_per_min=%r" % r["picks_per_min"])
        self.assertLessEqual(abs(r["picks_per_min"] - 60.0 * 20 / r["durata_s"]), 1e-9 * r["picks_per_min"],
                             "picks_per_min trebuie sa fie 60*n/durata_s pe toata lista")

    def test_motor_peak_within_vmax(self):
        r = self.plan(_picks())
        vm = list(r["varf_motor"])
        self.assertEqual(len(vm), 3)
        for v in vm:
            self.assertGreater(v, 799.0, "varf_motor=%r" % vm)
            self.assertLessEqual(v, 800.0 * (1 + 1e-9), "varf_motor=%r depaseste vmax" % vm)

    def test_violations_exact(self):
        r = self.plan(_picks())
        viol = r["violari"]
        self.assertIsInstance(viol, list)
        self.assertEqual([v["pick"] for v in viol], [18, 19, 20], "violari=%r" % viol)
        for v in viol:
            self.assertEqual(v["regula"], "R6")
            self.assertLessEqual(abs(v["durata_s"] - 0.51390), 2e-4, "violare %r" % v)

    def test_single_pick_durations(self):
        picks = _picks()
        for idx, exp in ((1, 0.4272), (5, 0.3972), (18, 0.5139)):
            d = self.plan([picks[idx - 1]])["durata_s"]
            self.assertLessEqual(abs(d - exp), 1e-3, "pick %d: %r, astept %r" % (idx, d, exp))

    def test_total_is_sum_of_picks_and_order_independent(self):
        picks = _picks()
        full = self.plan(picks)
        s = sum(self.plan([p])["durata_s"] for p in picks)
        self.assertLessEqual(abs(full["durata_s"] - s), 1e-6 * s, "durata_s nu e suma pick-urilor")
        rev = self.plan(picks[::-1])
        self.assertLessEqual(abs(rev["durata_s"] - full["durata_s"]), 1e-6 * s)
        self.assertEqual([v["pick"] for v in rev["violari"]], [1, 2, 3], "index 1-based pe lista primita")

    def test_single_far_pick_violation_and_sync_peaks(self):
        r = self.plan([(239.6, 87.2, -450.0)])
        self.assertEqual([(v["pick"], v["regula"]) for v in r["violari"]], [(1, "R6")])
        vm = list(r["varf_motor"])
        self.assertEqual(len(vm), 3)
        self.assertLessEqual(abs(vm[0] - 680.345), 0.5, "axa 1 trebuie scalata sincron: %r" % vm)
        self.assertLessEqual(abs(vm[1] - 253.963), 1.0, "axa 2: %r" % vm)
        self.assertGreater(vm[2], 799.0, "axa 3 (cea lenta) atinge vmax: %r" % vm)
        self.assertLessEqual(vm[2], 800.0 * (1 + 1e-9))

    def test_unreachable_pick_raises(self):
        k = _kin()
        for bad in ((400.0, 0.0, -450.0), (0.0, 330.0, -420.0)):
            with self.assertRaises(k.Unreachable, msg="pick %r" % (bad,)):
                self.plan(_picks() + [bad])


# --------------------------------------------------------------------------- R5: CLI si raport
class TestCLI(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_report_on_picks(self):
        shutil.copy(CSV_PATH, os.path.join(self.tmp, "picks.csv"))
        c = _run_cli(self.tmp, "picks.csv", "r.md")
        self.assertEqual(c.returncode, 0, "stdout:\n%s\nstderr:\n%s" % (c.stdout, c.stderr))
        with open(os.path.join(self.tmp, "r.md"), encoding="utf-8") as f:
            txt = f.read()
        lines = txt.splitlines()
        self.assertIn("Verdict 120 ppm: DA", lines)
        self.assertIn("picks_per_min: 134.96", lines)
        low = txt.lower()
        self.assertIn("strangulare", low)
        self.assertTrue("jmax" in low or "jerk" in low, "raportul nu numeste jmax/jerk")
        svg = os.path.join(self.tmp, "r_spatiu.svg")
        self.assertTrue(os.path.isfile(svg), "lipseste r_spatiu.svg langa r.md")
        root = ET.parse(svg).getroot()
        self.assertEqual(root.tag.rsplit("}", 1)[-1], "svg")

    def test_report_verdict_nu(self):
        _write_csv(os.path.join(self.tmp, "far.csv"), [(239.6, 87.2, -450.0)] * 5)
        c = _run_cli(self.tmp, "far.csv", "r.md")
        self.assertEqual(c.returncode, 0, c.stderr)
        with open(os.path.join(self.tmp, "r.md"), encoding="utf-8") as f:
            lines = f.read().splitlines()
        self.assertIn("Verdict 120 ppm: NU", lines)
        ppm = [ln for ln in lines if ln.startswith("picks_per_min: ")]
        self.assertEqual(len(ppm), 1, "o singura linie picks_per_min")
        self.assertLessEqual(abs(float(ppm[0].split(":", 1)[1]) - 116.76), 0.01, ppm[0])

    def test_svg_name_follows_report(self):
        shutil.copy(CSV_PATH, os.path.join(self.tmp, "picks.csv"))
        c = _run_cli(self.tmp, "picks.csv", "raport_x.md")
        self.assertEqual(c.returncode, 0, c.stderr)
        svg = os.path.join(self.tmp, "raport_x_spatiu.svg")
        self.assertTrue(os.path.isfile(svg), "lipseste raport_x_spatiu.svg; am: %r" % os.listdir(self.tmp))
        self.assertEqual(ET.parse(svg).getroot().tag.rsplit("}", 1)[-1], "svg")

    def test_unreachable_csv_fails_cleanly(self):
        _cell()  # fara implementare testul pica aici, nu trece pe gol prin exitul nenul al lui `python -m delta`
        _write_csv(os.path.join(self.tmp, "bad.csv"), _picks() + [(400.0, 0.0, -450.0)])
        c = _run_cli(self.tmp, "bad.csv", "r.md")
        self.assertNotEqual(c.returncode, 0, "CLI trebuia sa iasa nenul pe pick inaccesibil")
        self.assertNotIn("Traceback", c.stdout + c.stderr)
        out = os.path.join(self.tmp, "r.md")
        if os.path.exists(out):
            with open(out, encoding="utf-8") as f:
                self.assertFalse(any(ln.startswith("Verdict 120 ppm") for ln in f.read().splitlines()),
                                 "raport cu verdict scris desi un pick e inaccesibil")


if __name__ == "__main__":
    unittest.main()
