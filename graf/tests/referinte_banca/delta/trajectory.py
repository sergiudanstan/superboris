"""Profil S cu 7 segmente, de la repaus la repaus, în timp minim (referință)."""
import math


def timpi(D, vmax, amax, jmax):
    """(Tj, Ta, Tv) pentru distanța D >= 0: rampa de jerk, faza de accelerare, croaziera."""
    if D <= 0:
        return 0.0, 0.0, 0.0
    if vmax * jmax >= amax * amax:
        Tj = amax / jmax
        Ta = Tj + vmax / amax
    else:
        Tj = math.sqrt(vmax / jmax)
        Ta = 2.0 * Tj
    Tv = D / vmax - Ta
    if Tv >= 0:
        return Tj, Ta, Tv
    if D >= 2.0 * amax ** 3 / jmax ** 2:
        Tj = amax / jmax
        Ta = Tj / 2.0 + math.sqrt((Tj / 2.0) ** 2 + D / amax)
    else:
        Tj = (D / (2.0 * jmax)) ** (1.0 / 3.0)
        Ta = 2.0 * Tj
    return Tj, Ta, 0.0


def durata(D, vmax, amax, jmax):
    Tj, Ta, Tv = timpi(abs(D), vmax, amax, jmax)
    return 2.0 * Ta + Tv


def _segmente(D, vmax, amax, jmax):
    """Lista (durata, jerk) pentru cele 7 segmente, pe distanța pozitivă D."""
    Tj, Ta, Tv = timpi(D, vmax, amax, jmax)
    j = jmax
    Tc = Ta - 2.0 * Tj
    return [(Tj, j), (Tc, 0.0), (Tj, -j), (Tv, 0.0), (Tj, -j), (Tc, 0.0), (Tj, j)]


def stare(t, D, vmax, amax, jmax):
    """(q, v, a) la timpul t, pe distanța pozitivă D, pornind din 0."""
    q = v = a = 0.0
    for T, j in _segmente(D, vmax, amax, jmax):
        h = min(t, T)
        if h > 0:
            q += v * h + a * h * h / 2.0 + j * h ** 3 / 6.0
            v += a * h + j * h * h / 2.0
            a += j * h
        t -= T
        if t <= 0:
            break
    return q, v, a


def s_curve(q0, q1, vmax, amax, jmax, dt=0.001):
    D = q1 - q0
    s = 1.0 if D >= 0 else -1.0
    T = durata(D, vmax, amax, jmax)
    n = max(1, int(math.ceil(T / dt - 1e-9)))
    out = []
    for i in range(n + 1):
        t = min(i * dt, T)
        q, v, a = stare(t, abs(D), vmax, amax, jmax)
        out.append((t, q0 + s * q, s * v, s * a))
    out[-1] = (T, q1, 0.0, 0.0)
    return out
