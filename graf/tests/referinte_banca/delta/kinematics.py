"""Cinematica robotului delta (soluția de referință a porții ascunse)."""
import math

F, E, RF, RE = 200.0, 60.0, 180.0, 420.0
TMIN, TMAX = -40.0, 90.0

_SQ3 = math.sqrt(3.0)
_TAN30 = 1.0 / _SQ3
_SIN120, _COS120 = _SQ3 / 2.0, -0.5


class Unreachable(ValueError):
    pass


def _unghi_yz(x0, y0, z0):
    y1 = -0.5 * _TAN30 * F
    y0 = y0 - 0.5 * _TAN30 * E
    if z0 == 0:
        raise Unreachable("z = 0")
    a = (x0 * x0 + y0 * y0 + z0 * z0 + RF * RF - RE * RE - y1 * y1) / (2.0 * z0)
    b = (y1 - y0) / z0
    d = -(a + b * y1) ** 2 + RF * (b * b * RF + RF)
    if d < 0:
        raise Unreachable(f"punct inaccesibil ({x0:.1f}, {y0:.1f}, {z0:.1f})")
    yj = (y1 - a * b - math.sqrt(d)) / (b * b + 1.0)
    zj = a + b * yj
    return math.degrees(math.atan2(-zj, y1 - yj))


def ik_brut(x, y, z):
    """Unghiurile fără verificarea limitelor articulare."""
    return (
        _unghi_yz(x, y, z),
        _unghi_yz(x * _COS120 + y * _SIN120, y * _COS120 - x * _SIN120, z),
        _unghi_yz(x * _COS120 - y * _SIN120, y * _COS120 + x * _SIN120, z),
    )


def ik(x, y, z):
    t = ik_brut(x, y, z)
    for ti in t:
        if not (TMIN <= ti <= TMAX):
            raise Unreachable(f"unghi {ti:.2f}° în afara [{TMIN}, {TMAX}]")
    return t


def fk(t1, t2, t3):
    t = (F - E) * _TAN30 / 2.0
    r1, r2, r3 = (math.radians(v) for v in (t1, t2, t3))
    y1 = -(t + RF * math.cos(r1))
    z1 = -RF * math.sin(r1)
    y2 = (t + RF * math.cos(r2)) * 0.5
    x2 = y2 * _SQ3
    z2 = -RF * math.sin(r2)
    y3 = (t + RF * math.cos(r3)) * 0.5
    x3 = -y3 * _SQ3
    z3 = -RF * math.sin(r3)
    dnm = (y2 - y1) * x3 - (y3 - y1) * x2
    w1 = y1 * y1 + z1 * z1
    w2 = x2 * x2 + y2 * y2 + z2 * z2
    w3 = x3 * x3 + y3 * y3 + z3 * z3
    a1 = (z2 - z1) * (y3 - y1) - (z3 - z1) * (y2 - y1)
    b1 = -((w2 - w1) * (y3 - y1) - (w3 - w1) * (y2 - y1)) / 2.0
    a2 = -(z2 - z1) * x3 + (z3 - z1) * x2
    b2 = ((w2 - w1) * x3 - (w3 - w1) * x2) / 2.0
    a = a1 * a1 + a2 * a2 + dnm * dnm
    b = 2.0 * (a1 * b1 + a2 * (b2 - y1 * dnm) - z1 * dnm * dnm)
    c = (b2 - y1 * dnm) ** 2 + b1 * b1 + dnm * dnm * (z1 * z1 - RE * RE)
    d = b * b - 4.0 * a * c
    if d < 0:
        raise Unreachable("configurație articulară imposibilă")
    z0 = -0.5 * (b + math.sqrt(d)) / a
    return ((a1 * z0 + b1) / dnm, (a2 * z0 + b2) / dnm, z0)
