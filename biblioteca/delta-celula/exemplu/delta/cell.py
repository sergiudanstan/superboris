"""Ciclul celulei: 6 miscari sincronizate, repaus la repaus, pe fiecare pick."""
from .kinematics import Unreachable, ik
from .trajectory import durata, faze

CURSA_MM = 25.0       # cursa verticala deasupra pick-ului si a place-ului (sarcina)
LIMITA_PICK_S = 0.5   # R6: fiecare pick sub 0,5 s


def traseu(pick, place, cursa=CURSA_MM):
    """Unghiurile celor 7 puncte: place, deasupra place, deasupra pick, pick, deasupra pick, deasupra place, place."""
    x, y, z = pick
    px, py, pz = place
    q_place = ik(px, py, pz)
    q_sus_place = ik(px, py, pz + cursa)
    q_sus_pick = ik(x, y, z + cursa)
    q_pick = ik(x, y, z)
    return [q_place, q_sus_place, q_sus_pick, q_pick, q_sus_pick, q_sus_place, q_place]


def durata_miscare(qa, qb, limits):
    """Miscare sincronizata qa -> qb: (T, viteza de varf pe fiecare axa).

    T = timpul minim al axei cu cursa cea mai mare; axa i urmeaza d_i/d_max din profilul ei.
    """
    vmax, amax, jmax = limits["vmax"], limits["amax"], limits["jmax"]
    d = [abs(b - a) for a, b in zip(qa, qb)]
    dmax = max(d)
    if dmax == 0:
        return 0.0, [0.0] * len(d)
    tj, tc, _ = faze(dmax, vmax, amax, jmax)
    varf = min(vmax, jmax * tj * (tj + tc))
    return durata(0.0, dmax, vmax, amax, jmax), [di / dmax * varf for di in d]


def plan_cycle(picks, place, limits, cursa=CURSA_MM):
    """Durata ciclului pe toata lista de pick-uri, in ordinea primita (nu se filtreaza nimic)."""
    if not picks:
        raise ValueError("lista de pick-uri e goala")
    varf_motor = [0.0, 0.0, 0.0]
    durate_pick, durate_miscari, violari = [], [], []
    for i, pick in enumerate(picks, 1):
        try:
            puncte = traseu(pick, place, cursa)
        except Unreachable as exc:
            raise Unreachable("pick %d %r: %s" % (i, tuple(pick), exc)) from None
        miscari = []
        for qa, qb in zip(puncte, puncte[1:]):
            T, varf = durata_miscare(qa, qb, limits)
            miscari.append(T)
            varf_motor = [max(m, v) for m, v in zip(varf_motor, varf)]
        dp = sum(miscari)
        durate_miscari.append(miscari)
        durate_pick.append(dp)
        if dp >= LIMITA_PICK_S:
            violari.append({"pick": i, "durata_s": dp, "regula": "R6"})
    total = sum(durate_pick)
    return {
        "durata_s": total,
        "picks_per_min": 60.0 * len(picks) / total,
        "varf_motor": varf_motor,
        "violari": violari,
        "durate_pick": durate_pick,
        "durate_miscari": durate_miscari,
    }
