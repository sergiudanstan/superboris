"""Timpul de ciclu al celulei pick-and-place (referință)."""
from .kinematics import ik
from .trajectory import durata, timpi, stare

URCARE = 25.0
LIMITA_PICK_S = 0.5


def _miscare(qa, qb, lim):
    """Mișcare sincronizată în spațiul articular: (durata, vârful de viteză pe fiecare motor)."""
    d = [b - a for a, b in zip(qa, qb)]
    dmax = max(abs(x) for x in d)
    if dmax == 0:
        return 0.0, [0.0, 0.0, 0.0]
    vmax, amax, jmax = lim["vmax"], lim["amax"], lim["jmax"]
    T = durata(dmax, vmax, amax, jmax)
    Tj, Ta, Tv = timpi(dmax, vmax, amax, jmax)
    vvarf = stare(Ta, dmax, vmax, amax, jmax)[1]
    return T, [vvarf * abs(x) / dmax for x in d]


def _sus(p):
    return (p[0], p[1], p[2] + URCARE)


def plan_cycle(picks, place, limits):
    qP, qPs = ik(*place), ik(*_sus(place))
    total = 0.0
    varf = [0.0, 0.0, 0.0]
    violari = []
    pe_pick = []
    for i, k in enumerate(picks):
        qK, qKs = ik(*k), ik(*_sus(k))
        drum = [qP, qPs, qKs, qK, qKs, qPs, qP]
        tp = 0.0
        for qa, qb in zip(drum, drum[1:]):
            T, v = _miscare(qa, qb, limits)
            tp += T
            varf = [max(a, b) for a, b in zip(varf, v)]
        pe_pick.append(tp)
        if tp > LIMITA_PICK_S:
            violari.append({"pick": i, "durata_s": tp, "cerinta": "R6"})
        total += tp
    return {
        "durata_s": total,
        "picks_per_min": 60.0 * len(picks) / total if total > 0 else 0.0,
        "varf_motor": varf,
        "violari": violari,
        "durata_pick_s": pe_pick,
    }
