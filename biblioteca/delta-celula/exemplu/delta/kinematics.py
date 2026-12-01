"""Cinematica robotului delta rotativ (3 brate), mm si grade.

Conventii: f, e sunt LATURILE triunghiurilor echilaterale ale bazei si platformei (raze inscrise f/(2*sqrt3),
e/(2*sqrt3)); bratul 1 pivoteaza spre -y, bratele 2 si 3 sunt bratul 1 rotit cu +120 si +240 grade in jurul lui z;
theta = 0 orizontal, theta > 0 in jos (z cotului = -rf*sin(theta)); cotul spre exterior; limite -40..+90 grade.
"""
import math

F, E, RF, RE = 200.0, 60.0, 180.0, 420.0
THETA_MIN, THETA_MAX = -40.0, 90.0

_TAN30 = 1.0 / math.sqrt(3.0)
_SQRT3 = math.sqrt(3.0)
_COS120, _SIN120 = -0.5, math.sqrt(3.0) / 2.0


class Unreachable(ValueError):
    """Punct inaccesibil, unghi in afara limitelor sau configuratie imposibila."""


def _unghi_yz(x0, y0, z0):
    """Unghiul bratului din planul y-z (bratul 1), pentru punctul platformei (x0, y0, z0)."""
    y1 = -0.5 * _TAN30 * F
    y0 -= 0.5 * _TAN30 * E
    a = (x0 * x0 + y0 * y0 + z0 * z0 + RF * RF - RE * RE - y1 * y1) / (2.0 * z0)
    b = (y1 - y0) / z0
    d = -(a + b * y1) ** 2 + RF * (b * b * RF + RF)
    if d < 0:
        raise Unreachable("bratul nu ajunge la punct (discriminant %.6g < 0)" % d)
    yj = (y1 - a * b - math.sqrt(d)) / (b * b + 1.0)
    zj = a + b * yj
    return math.degrees(math.atan2(-zj, y1 - yj))


def ik(x, y, z):
    """Cinematica inversa: (x, y, z) mm -> (t1, t2, t3) grade; ridica Unreachable."""
    if not z < 0:
        raise Unreachable("punctul (%g, %g, %g) nu e sub baza" % (x, y, z))
    try:
        t = (_unghi_yz(x, y, z),
             _unghi_yz(x * _COS120 + y * _SIN120, y * _COS120 - x * _SIN120, z),
             _unghi_yz(x * _COS120 - y * _SIN120, y * _COS120 + x * _SIN120, z))
    except Unreachable as exc:
        raise Unreachable("punctul (%g, %g, %g) e inaccesibil: %s" % (x, y, z, exc)) from None
    for i, th in enumerate(t, 1):
        if not THETA_MIN <= th <= THETA_MAX:
            raise Unreachable("punctul (%g, %g, %g) cere theta%d = %.3f grade, in afara limitelor [%g, %g]"
                              % (x, y, z, i, th, THETA_MIN, THETA_MAX))
    return t


def fk(t1, t2, t3):
    """Cinematica directa: (t1, t2, t3) grade -> (x, y, z) mm; ridica Unreachable pe configuratie imposibila."""
    t = (F - E) * _TAN30 / 2.0
    r1, r2, r3 = math.radians(t1), math.radians(t2), math.radians(t3)
    y1 = -(t + RF * math.cos(r1))
    z1 = -RF * math.sin(r1)
    y2 = (t + RF * math.cos(r2)) * 0.5
    x2 = y2 * _SQRT3
    z2 = -RF * math.sin(r2)
    y3 = (t + RF * math.cos(r3)) * 0.5
    x3 = -y3 * _SQRT3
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
    if d < 0 or dnm == 0:
        raise Unreachable("configuratia (%g, %g, %g) grade e imposibila" % (t1, t2, t3))
    z0 = -0.5 * (b + math.sqrt(d)) / a
    return ((a1 * z0 + b1) / dnm, (a2 * z0 + b2) / dnm, z0)
