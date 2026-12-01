"""Profil S de timp minim, repaus la repaus, cu 7 segmente de jerk (+j, 0, -j, 0, -j, 0, +j)."""
import math


def faze(d, vmax, amax, jmax):
    """Duratele (tj, tc, tv) pentru cursa d >= 0: jerk, acceleratie constanta, viteza constanta.

    Regimuri: vmax atins (tv > 0); doar amax atins (tc > 0, tv = 0); doar jerk (tc = tv = 0).
    """
    ap = min(amax, math.sqrt(vmax * jmax))
    tj = ap / jmax
    tv = d / vmax - (tj + vmax / ap)
    if tv >= 0:
        return tj, vmax / ap - tj, tv
    if d >= 2.0 * ap * tj * tj:
        return tj, (math.sqrt(tj * tj + 4.0 * d / ap) - 3.0 * tj) / 2.0, 0.0
    return (d / (2.0 * jmax)) ** (1.0 / 3.0), 0.0, 0.0


def durata(q0, q1, vmax, amax, jmax):
    """Timpul minim T (s) al miscarii q0 -> q1, fara esantionare."""
    tj, tc, tv = faze(abs(q1 - q0), vmax, amax, jmax)
    return 4.0 * tj + 2.0 * tc + tv


def _jumatate(t, tj, tc, jmax, v_croaziera):
    """(p, v, a) pe prima jumatate a profilului (0 <= t <= T/2), cursa pozitiva de la 0."""
    p, v, a = 0.0, 0.0, 0.0
    for jk, dur in ((jmax, tj), (0.0, tc), (-jmax, tj)):
        if t <= dur:
            return (p + v * t + a * t * t / 2.0 + jk * t ** 3 / 6.0, v + a * t + jk * t * t / 2.0, a + jk * t)
        p, v, a = p + v * dur + a * dur * dur / 2.0 + jk * dur ** 3 / 6.0, v + a * dur + jk * dur * dur / 2.0, \
            a + jk * dur
        t -= dur
    return p + v_croaziera * t, v_croaziera, 0.0


def s_curve(q0, q1, vmax, amax, jmax, dt=0.001):
    """Esantioane [(t, q, v, a)]: (0, q0, 0, 0), apoi k*dt cat k*dt < T, ultimul (T, q1, 0, 0)."""
    if not (vmax > 0 and amax > 0 and jmax > 0 and dt > 0):
        raise ValueError("vmax, amax, jmax si dt trebuie sa fie pozitive")
    q0, q1 = float(q0), float(q1)
    d = abs(q1 - q0)
    if d == 0:
        return [(0.0, q0, 0.0, 0.0)]
    sg = 1.0 if q1 > q0 else -1.0
    tj, tc, tv = faze(d, vmax, amax, jmax)
    T = 4.0 * tj + 2.0 * tc + tv
    vc = jmax * tj * (tj + tc)
    out = []
    k = 0
    while k * dt < T:
        t = k * dt
        if t <= T / 2.0:
            p, v, a = _jumatate(t, tj, tc, jmax, vc)
        else:  # simetrie fata de T/2: p(t) = d - p(T - t), v(t) = v(T - t), a(t) = -a(T - t)
            p, v, a = _jumatate(T - t, tj, tc, jmax, vc)
            p, a = d - p, -a
        out.append((t, q0 + sg * p, sg * v, sg * a))
        k += 1
    out.append((T, q1, 0.0, 0.0))
    return out
