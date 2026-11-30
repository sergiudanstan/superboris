"""Cinematica directă și inversă a unui five-bar plan.

A1 = (-d/2, 0), A2 = (+d/2, 0). Unghiurile sunt în radiani, de la +x, sens
trigonometric. B_i = A_i + l1·(cos q_i, sin q_i). |P − B1| = |P − B2| = l2.
"""
import math
from dataclasses import dataclass

EPS = 1e-12


@dataclass(frozen=True)
class Parametri:
    d: float
    l1: float
    l2: float

    def __post_init__(self):
        if not (self.d > 0 and self.l1 > 0 and self.l2 > 0):
            raise ValueError("d, l1 și l2 trebuie să fie strict pozitive")


def _baze(p):
    return (-p.d / 2.0, 0.0), (p.d / 2.0, 0.0)


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1])


def _dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


def _in_interval(q):
    """Unghi în (−π, π]. La cel mult 1e-12 de −π se întoarce +π."""
    q = math.atan2(math.sin(q), math.cos(q))
    if abs(q + math.pi) <= 1e-12:
        return math.pi
    return q


def _ramura_ok(ramura):
    if ramura not in (1, -1):
        raise ValueError("ramura trebuie să fie +1 sau −1")


def _unghiuri_finite(q1, q2):
    if not (math.isfinite(q1) and math.isfinite(q2)):
        raise ValueError("unghiurile trebuie să fie finite")


def _mod_ok(mod):
    if len(mod) != 2 or mod[0] not in (1, -1) or mod[1] not in (1, -1):
        raise ValueError("fiecare componentă a modului trebuie să fie +1 sau −1")


def _intersectie(c0, r0, c1, r1, parte):
    """Intersecția cercurilor. parte=+1: stânga vectorului c0→c1. La tangență, h = 0."""
    dx, dy = c1[0] - c0[0], c1[1] - c0[1]
    dd = math.hypot(dx, dy)
    a = (r0 * r0 - r1 * r1 + dd * dd) / (2.0 * dd)
    h = math.sqrt(max(0.0, r0 * r0 - a * a))
    ux, uy = dx / dd, dy / dd
    return (c0[0] + a * ux - parte * h * uy, c0[1] + a * uy + parte * h * ux)


def _coate(p, q1, q2):
    a1, a2 = _baze(p)
    return (
        (a1[0] + p.l1 * math.cos(q1), a1[1] + p.l1 * math.sin(q1)),
        (a2[0] + p.l1 * math.cos(q2), a2[1] + p.l1 * math.sin(q2)),
    )


def in_spatiu_lucru(x, y, p):
    """True dacă ambele brațe pot ajunge P, cu banda EPS pe distanțe."""
    lo, hi = abs(p.l1 - p.l2) - EPS, p.l1 + p.l2 + EPS
    return all(lo <= _dist((x, y), a) <= hi for a in _baze(p))


def directa(q1, q2, p, ramura=+1):
    """P = intersecția cercurilor (B1, l2) și (B2, l2). ramura=+1: stânga lui B1→B2."""
    _ramura_ok(ramura)
    _unghiuri_finite(q1, q2)
    b1, b2 = _coate(p, q1, q2)
    dd = _dist(b1, b2)
    if dd > 2.0 * p.l2 + EPS or dd < EPS:
        raise ValueError("coatele nu determină un efector (prea depărtate sau suprapuse)")
    return _intersectie(b1, p.l2, b2, p.l2, ramura)


def _unghi_brat(a, pt, p, mod_i, exterior):
    """Unghiul proximal al unui braț. Cercuri identice: cotul pe axă, spre exterior."""
    dd = _dist(a, pt)
    if dd <= EPS and abs(p.l1 - p.l2) <= EPS:
        return exterior
    phi = math.atan2(pt[1] - a[1], pt[0] - a[0])
    arg = (p.l1 * p.l1 + dd * dd - p.l2 * p.l2) / (2.0 * p.l1 * dd)
    arg = min(1.0, max(-1.0, arg))
    return _in_interval(phi + mod_i * math.acos(arg))


def inversa(x, y, p, mod=(+1, -1)):
    """(q1, q2) pentru modul dat. Implicit (+1, −1): coatele în afară deasupra bazei."""
    _mod_ok(mod)
    if not in_spatiu_lucru(x, y, p):
        raise ValueError("punctul nu este în spațiul de lucru")
    pt = (x, y)
    a1, a2 = _baze(p)
    q1 = _unghi_brat(a1, pt, p, mod[0], math.pi)
    q2 = _unghi_brat(a2, pt, p, mod[1], 0.0)
    return q1, q2


def singularitati(q1, q2, p, ramura=+1, tol=1e-9):
    """Submulțime din {serie, paralela}. Coate suprapuse: {paralela}, fără P."""
    _ramura_ok(ramura)
    _unghiuri_finite(q1, q2)
    a1, a2 = _baze(p)
    b1, b2 = _coate(p, q1, q2)
    if _dist(b1, b2) < EPS:
        return frozenset({"paralela"})
    px, py = directa(q1, q2, p, ramura)
    etichete = set()
    for a, b in ((a1, b1), (a2, b2)):
        if abs(_cross(_sub(b, a), _sub((px, py), b))) / (p.l1 * p.l2) < tol:
            etichete.add("serie")
    if abs(_cross(_sub((px, py), b1), _sub((px, py), b2))) / (p.l2 * p.l2) < tol:
        etichete.add("paralela")
    return frozenset(etichete)
