"""Teste de acceptare pentru fivebar_kin.py (cinematica mecanismului cu cinci bare).

BLOC DE CONTRACT (pragurile prin care testele acceptă sau resping ceva)
------------------------------------------------------------------------
Geometrie: A1 = (-d/2, 0), A2 = (+d/2, 0); B_i = A_i + l1*(cos q_i, sin q_i);
|P-B1| = |P-B2| = l2. Parametri de bază ai suitei: d=0.20, l1=0.25, l2=0.35.
EPS = 1e-12 (distanțe, absolut). Intersecțiile de cercuri se acceptă/resping DOAR pe
distanțe; în bandă h = sqrt(max(0, h^2)).

Praguri și eșantioane:
  * R1: grilă 15×15 cu capete, x în [-0.25, 0.25], y în [0.05, 0.55].
    Cel puțin 100 de puncte distincte pe mod. Excludere numai la un raport
    serie sau paralel < 1e-6. Eroarea euclidiană la revenire este < 1e-9.
  * R2: referințele se compară cu toleranța absolută 1e-12. Pentru +pi se
    verifică toate punctele eligibile la pas de 5°, cu |P_y| > 1e-9, cel
    puțin 20 de puncte. Banda de normalizare se probează la 0.5e-12 și
    2e-12 de -pi. Pentru cercurile identice se probează și distanța de 5e-13
    față de bază.
  * R3: benzile de distanță se probează la 5e-13 și 1e-9 dincolo de
    frontierele geometrice. La tangență referințele se compară la 1e-12.
    Cu 2**-42 înainte de tangența directei, ambele ramuri rămân distincte.
  * R4: egalitate de frozenset; tol implicit 1e-9. Ipotezele geometrice
    folosesc rapoarte < 1e-12 pentru aliniere și > 0.1 pentru separare.
    Pragul configurabil se alege între rapoartele calculate independent.
  * R5: lungimi zero și negative, ramuri 0 și 2, mod invalid separat pe
    fiecare braț. Se verifică și înghețarea dataclass-ului.

Peste contract: niciun comportament cerut suplimentar. Limitele de număr de
puncte și marjele geometrice verifică eșantionarea și configurațiile testului.
"""
import math
from dataclasses import FrozenInstanceError, is_dataclass

import pytest

import fivebar_kin as fk

EPS = 1e-12
D0, L1_0, L2_0 = 0.20, 0.25, 0.35

MIN_PUNCTE_MOD = 100
SARI_RAPORT = 1e-6
TOL_REVENIRE = 1e-9
TOL_REF = 1e-12
MIN_PUNCTE_PI = 20

MODURI = [(1, 1), (1, -1), (-1, 1), (-1, -1)]


# ----------------------------------------------------------------- ajutătoare
def par(d=D0, l1=L1_0, l2=L2_0):
    return fk.Parametri(d, l1, l2)


def cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1])


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def sgn(v):
    return 1 if v > 0 else -1


def baze(d):
    return (-d / 2.0, 0.0), (d / 2.0, 0.0)


def coate(d, l1, q1, q2):
    a1, a2 = baze(d)
    return ((a1[0] + l1 * math.cos(q1), a1[1] + l1 * math.sin(q1)),
            (a2[0] + l1 * math.cos(q2), a2[1] + l1 * math.sin(q2)))


def intersectie(c0, r0, c1, r1, parte):
    """Intersecția cercurilor (c0, r0), (c1, r1); parte=+1: stânga vectorului c0->c1."""
    dd = dist(c0, c1)
    a = (r0 * r0 - r1 * r1 + dd * dd) / (2.0 * dd)
    h = math.sqrt(max(0.0, r0 * r0 - a * a))
    ux, uy = (c1[0] - c0[0]) / dd, (c1[1] - c0[1]) / dd
    return (c0[0] + a * ux - parte * h * uy, c0[1] + a * uy + parte * h * ux)


def eligibil(d, l1, l2, x, y):
    lo, hi = abs(l1 - l2) - EPS, l1 + l2 + EPS
    return all(lo <= dist((x, y), a) <= hi for a in baze(d))


def rapoarte(d, l1, l2, q1, q2, p):
    """(serie1, serie2, paralela) — formulele din contractul lui singularitati."""
    a1, a2 = baze(d)
    b1, b2 = coate(d, l1, q1, q2)
    s1 = abs(cross(sub(b1, a1), sub(p, b1))) / (l1 * l2)
    s2 = abs(cross(sub(b2, a2), sub(p, b2))) / (l1 * l2)
    pa = abs(cross(sub(p, b1), sub(p, b2))) / (l2 * l2)
    return s1, s2, pa


def unghi_din(c0, c1):
    return math.atan2(c1[1] - c0[1], c1[0] - c0[0])


# ----------------------------------------------------------------------- R1
def test_dus_intors_inversa_apoi_directa():
    p = par()
    a1, a2 = baze(D0)
    n = 15
    xs = [-0.25 + 0.50 * i / (n - 1) for i in range(n)]
    ys = [0.05 + 0.50 * j / (n - 1) for j in range(n)]
    eligibile = [(x, y) for x in xs for y in ys if eligibil(D0, L1_0, L2_0, x, y)]
    assert len(eligibile) >= MIN_PUNCTE_MOD

    verificate = {m: set() for m in MODURI}
    ramuri_vazute = set()
    for (x, y) in eligibile:
        pt = (x, y)
        for mod in MODURI:
            q1, q2 = fk.inversa(x, y, p, mod)
            assert -math.pi < q1 <= math.pi and -math.pi < q2 <= math.pi
            b1, b2 = coate(D0, L1_0, q1, q2)
            s1, s2, pa = rapoarte(D0, L1_0, L2_0, q1, q2, pt)
            if min(s1, s2, pa) < SARI_RAPORT:
                continue
            assert mod[0] * cross(sub(pt, a1), sub(b1, a1)) > 0, (pt, mod)
            assert mod[1] * cross(sub(pt, a2), sub(b2, a2)) > 0, (pt, mod)
            ramura = sgn(cross(sub(b2, b1), sub(pt, b1)))
            px, py = fk.directa(q1, q2, p, ramura)
            assert math.hypot(px - x, py - y) < TOL_REVENIRE, (pt, mod, ramura)
            verificate[mod].add((x, y))
            ramuri_vazute.add(ramura)
    for mod in MODURI:
        assert len(verificate[mod]) >= MIN_PUNCTE_MOD, (mod, len(verificate[mod]))
    assert ramuri_vazute == {1, -1}


# ----------------------------------------------------------------------- R2
def test_referinta_directa_ambele_ramuri():
    p = par()
    # (i) configurația simetrică q1 = pi - q2: P pe axa y, formulă închisă
    for q2 in (0.4, 1.0, 1.4):
        q1 = math.pi - q2
        dd = D0 + 2.0 * L1_0 * math.cos(q2)          # |B1B2|, B2 la dreapta lui B1
        y0 = L1_0 * math.sin(q2)
        h = math.sqrt(L2_0 ** 2 - dd * dd / 4.0)
        sus = fk.directa(q1, q2, p, 1)               # stânga lui B1->B2 (+x) = +y
        jos = fk.directa(q1, q2, p, -1)
        assert abs(sus[0]) < TOL_REF and abs(sus[1] - (y0 + h)) < TOL_REF, (q2, sus)
        assert abs(jos[0]) < TOL_REF and abs(jos[1] - (y0 - h)) < TOL_REF, (q2, jos)
        assert sus != jos
        # ramura implicită este +1
        assert dist(fk.directa(q1, q2, p), sus) < TOL_REF
    # (ii) configurație nesimetrică, construcție geometrică independentă
    q1, q2 = 2.2, 0.9
    b1, b2 = coate(D0, L1_0, q1, q2)
    for ramura in (1, -1):
        pe = intersectie(b1, L2_0, b2, L2_0, ramura)
        px, py = fk.directa(q1, q2, p, ramura)
        assert abs(px - pe[0]) < TOL_REF and abs(py - pe[1]) < TOL_REF, (ramura, (px, py), pe)
        assert ramura * cross(sub(b2, b1), sub((px, py), b1)) > 0
        assert abs(dist((px, py), b1) - L2_0) < TOL_REF
        assert abs(dist((px, py), b2) - L2_0) < TOL_REF


def test_referinta_inversa_doua_moduri():
    p = par()
    a1, a2 = baze(D0)
    # P la 0.4 de A1 pe direcția 60 grade; A2 la verticala lui P
    pt = (a1[0] + 0.4 * math.cos(math.pi / 3), a1[1] + 0.4 * math.sin(math.pi / 3))
    assert eligibil(D0, L1_0, L2_0, *pt)

    def unghi_asteptat(a, mod):
        dd = dist(a, pt)
        phi = unghi_din(a, pt)
        alfa = math.acos((L1_0 ** 2 + dd * dd - L2_0 ** 2) / (2.0 * L1_0 * dd))
        t = phi + mod * alfa
        return math.atan2(math.sin(t), math.cos(t))

    def verifica(mod):
        q1, q2 = fk.inversa(pt[0], pt[1], p, mod)
        e1, e2 = unghi_asteptat(a1, mod[0]), unghi_asteptat(a2, mod[1])
        assert abs(q1 - e1) < TOL_REF, (mod, q1, e1)
        assert abs(q2 - e2) < TOL_REF, (mod, q2, e2)
        b1, b2 = coate(D0, L1_0, q1, q2)
        assert mod[0] * cross(sub(pt, a1), sub(b1, a1)) > 0
        assert mod[1] * cross(sub(pt, a2), sub(b2, a2)) > 0
        return q1, q2

    r_pm = verifica((1, -1))
    verifica((-1, -1))     # schimbă doar cotul brațului 1
    verifica((1, 1))       # schimbă doar cotul brațului 2
    # modul implicit este (+1, -1)
    qd = fk.inversa(pt[0], pt[1], p)
    assert abs(qd[0] - r_pm[0]) < TOL_REF and abs(qd[1] - r_pm[1]) < TOL_REF
    verifica((-1, 1))


def test_referinta_capat_pi_normalizat():
    p = par()
    b1 = (-D0 / 2.0 - L1_0, 0.0)          # q1 = pi
    puncte = 0
    for k in range(0, 360, 5):
        t = math.radians(k)
        pt = (b1[0] + L2_0 * math.cos(t), b1[1] + L2_0 * math.sin(t))
        if abs(pt[1]) <= 1e-9 or not eligibil(D0, L1_0, L2_0, *pt):
            continue
        q1, q2 = fk.inversa(pt[0], pt[1], p, (sgn(pt[1]), -1))
        assert abs(q1 - math.pi) < 1e-12, (k, q1)
        assert -math.pi < q2 <= math.pi
        puncte += 1
    assert puncte >= MIN_PUNCTE_PI, puncte


def test_referinta_banda_de_normalizare_pi():
    p = par()
    a1, _ = baze(D0)
    for abatere in (0.5 * EPS, 2 * EPS):
        unghi = -math.pi + abatere
        b1 = (a1[0] + L1_0 * math.cos(unghi), L1_0 * math.sin(unghi))
        pt = (b1[0], b1[1] - L2_0)
        assert eligibil(D0, L1_0, L2_0, *pt)
        mod1 = sgn(cross(sub(pt, a1), sub(b1, a1)))
        q1, _ = fk.inversa(*pt, p, (mod1, -1))
        if abatere < EPS:
            assert q1 == math.pi
        else:
            assert -math.pi < q1 < 0
            assert abs(q1 - unghi) < TOL_REF


def test_referinta_cercuri_identice():
    d, l1, l2 = 0.20, 0.25, 0.25
    p = par(d, l1, l2)
    a1, a2 = baze(d)
    aproape_a1 = (a1[0] + 5e-13, a1[1])
    for pt, brat, unghi in ((a1, 0, math.pi), (a2, 1, 0.0), (aproape_a1, 0, math.pi)):
        assert fk.in_spatiu_lucru(*pt, p) is True
        for mod in MODURI:
            q = fk.inversa(*pt, p, mod)
            assert abs(q[brat] - unghi) < TOL_REF, (pt, mod, q)
            for cot in coate(d, l1, *q):
                assert abs(dist(pt, cot) - l2) < TOL_REF, (pt, mod, cot)


# ----------------------------------------------------------------------- R3
def test_in_afara_spatiu_lucru_si_inversa():
    p = par()
    a1, a2 = baze(D0)
    lo, hi = abs(L1_0 - L2_0), L1_0 + L2_0
    # (nume, punct)
    afara = [
        ("departe ambele sus", (0.0, 0.7)),
        ("departe ambele jos", (0.0, -0.7)),
        ("departe doar A1", (0.6, 0.0)),
        ("departe doar A2", (-0.6, 0.0)),
        ("aproape doar A1", (-0.10, 0.05)),
        ("aproape doar A2", (0.10, 0.05)),
        ("aproape doar A1 (jos)", (-0.12, -0.04)),
        ("aproape doar A2 (jos)", (0.12, -0.04)),
    ]
    for nume, pt in afara:
        d1, d2 = dist(pt, a1), dist(pt, a2)
        in1 = lo <= d1 <= hi
        in2 = lo <= d2 <= hi
        assert not (in1 and in2), nume          # ipoteza testului: punctul e într-adevăr afară
        assert fk.in_spatiu_lucru(pt[0], pt[1], p) is False, nume
        with pytest.raises(ValueError):
            fk.inversa(pt[0], pt[1], p)
        with pytest.raises(ValueError):
            fk.inversa(pt[0], pt[1], p, (-1, 1))
    # fiecare braț pe rând pică, celălalt e în bandă
    assert lo <= dist((0.6, 0.0), a2) <= hi and dist((0.6, 0.0), a1) > hi
    assert lo <= dist((-0.6, 0.0), a1) <= hi and dist((-0.6, 0.0), a2) > hi
    assert lo <= dist((-0.10, 0.05), a2) <= hi and dist((-0.10, 0.05), a1) < lo
    assert lo <= dist((0.10, 0.05), a1) <= hi and dist((0.10, 0.05), a2) < lo
    # punct interior
    assert fk.in_spatiu_lucru(0.0, 0.3, p) is True
    q = fk.inversa(0.0, 0.3, p)
    assert len(q) == 2


def test_in_afara_banda_eps():
    p = par()
    a1, _ = baze(D0)
    # Dincolo de frontiera exterioară, în banda EPS.
    x = a1[0] + (L1_0 + L2_0) + 5e-13
    assert fk.in_spatiu_lucru(x, 0.0, p) is True
    q1, _ = fk.inversa(x, 0.0, p)
    assert abs(q1) < TOL_REF
    # dincolo de EPS: afară
    x = a1[0] + (L1_0 + L2_0) + 1e-9
    assert fk.in_spatiu_lucru(x, 0.0, p) is False
    with pytest.raises(ValueError):
        fk.inversa(x, 0.0, p)
    # frontiera interioară: |P - A1| = |l1 - l2|, în vecinătatea EPS
    y_in = abs(L1_0 - L2_0) - 5e-13
    assert fk.in_spatiu_lucru(a1[0], y_in, p) is True
    for mod in MODURI:
        q1, _ = fk.inversa(a1[0], y_in, p, mod)
        assert abs(q1 + math.pi / 2) < TOL_REF
    y_out = abs(L1_0 - L2_0) - 1e-9
    assert fk.in_spatiu_lucru(a1[0], y_out, p) is False
    with pytest.raises(ValueError):
        fk.inversa(a1[0], y_out, p)

    # Distanțele la cele două baze ating exact frontierele exterioară și interioară.
    p = par(0.25, 0.25, 0.125)
    assert fk.in_spatiu_lucru(0.25, 0.0, p) is True
    for mod in MODURI:
        q1, q2 = fk.inversa(0.25, 0.0, p, mod)
        assert max(abs(q1), abs(q2)) < TOL_REF


def test_in_afara_directa_coate_prea_departate():
    p = par(0.20, 0.25, 0.20)                     # 2*l2 = 0.4 < 0.7 = |B1B2| la (pi, 0)
    with pytest.raises(ValueError):
        fk.directa(math.pi, 0.0, p)
    with pytest.raises(ValueError):
        fk.directa(math.pi, 0.0, p, -1)
    with pytest.raises(ValueError):
        fk.singularitati(math.pi, 0.0, p)
    # |B1B2| = 2*l2 + 1e-9: respins; |B1B2| = 2*l2 + 5e-13: acceptat, ramurile coincid
    for exces, valid in ((1e-9, False), (5e-13, True)):
        q2 = math.acos(0.4 + 2.0 * exces)
        q1 = math.pi - q2
        b1, b2 = coate(0.20, 0.25, q1, q2)
        assert abs(dist(b1, b2) - (0.4 + exces)) < TOL_REF
        if valid:
            ps = fk.directa(q1, q2, p, 1)
            pj = fk.directa(q1, q2, p, -1)
            mijloc = ((b1[0] + b2[0]) / 2, (b1[1] + b2[1]) / 2)
            assert dist(ps, mijloc) < TOL_REF
            assert dist(pj, mijloc) < TOL_REF
        else:
            with pytest.raises(ValueError):
                fk.directa(q1, q2, p, 1)
            with pytest.raises(ValueError):
                fk.directa(q1, q2, p, -1)
    # În apropierea tangenței, h² e mic, dar pozitiv.
    d = 0.5 - 2**-42
    p = par(d, 0.25, 0.25)
    q = math.pi / 2
    assert fk.directa(q, q, p, 1)[1] > 0.25 > fk.directa(q, q, p, -1)[1]


# ----------------------------------------------------------------------- R4
def _ramura(d, l1, q1, q2, pt):
    b1, b2 = coate(d, l1, q1, q2)
    return sgn(cross(sub(b2, b1), sub(pt, b1)))


def test_singularitate_serie_izolata():
    p = par()
    a1, a2 = baze(D0)
    # brațul 1 întins: P la exact l1 + l2 de A1; brațul 2 regulat
    q1 = 1.0
    ps = (a1[0] + (L1_0 + L2_0) * math.cos(q1), a1[1] + (L1_0 + L2_0) * math.sin(q1))
    for mod2 in (1, -1):
        b2 = intersectie(a2, L1_0, ps, L2_0, mod2)
        q2 = unghi_din(a2, b2)
        s1, s2, pa = rapoarte(D0, L1_0, L2_0, q1, q2, ps)
        assert s1 < 1e-12 and s2 > 0.1 and pa > 0.1, (s1, s2, pa)
        ramura = _ramura(D0, L1_0, q1, q2, ps)
        pd = fk.directa(q1, q2, p, ramura)
        assert dist(pd, ps) < 1e-9
        assert fk.singularitati(q1, q2, p, ramura) == frozenset({"serie"}), mod2
    # brațul 2 întins, brațul 1 regulat (oglindă): detectorul trebuie să vadă ambele brațe
    q2 = math.pi - 1.0
    ps = (a2[0] + (L1_0 + L2_0) * math.cos(q2), a2[1] + (L1_0 + L2_0) * math.sin(q2))
    for mod1 in (1, -1):
        b1 = intersectie(a1, L1_0, ps, L2_0, mod1)
        q1 = unghi_din(a1, b1)
        s1, s2, pa = rapoarte(D0, L1_0, L2_0, q1, q2, ps)
        assert s2 < 1e-12 and s1 > 0.1 and pa > 0.1, (s1, s2, pa)
        ramura = _ramura(D0, L1_0, q1, q2, ps)
        assert dist(fk.directa(q1, q2, p, ramura), ps) < 1e-9
        assert fk.singularitati(q1, q2, p, ramura) == frozenset({"serie"}), mod1


def test_singularitate_paralela_izolata():
    d, l1, l2 = 0.5, 0.25, 0.25
    p = par(d, l1, l2)
    q1 = q2 = math.pi / 2
    pt = (0.0, l1)
    s1, s2, pa = rapoarte(d, l1, l2, q1, q2, pt)
    assert s1 > 0.1 and s2 > 0.1 and pa < 1e-12, (s1, s2, pa)
    for ramura in (1, -1):
        assert dist(fk.directa(q1, q2, p, ramura), pt) < TOL_REF
        etichete = fk.singularitati(q1, q2, p, ramura)
        assert isinstance(etichete, frozenset)
        assert etichete == frozenset({"paralela"}), ramura


    # Cu coatele și ambele brațe coliniare, apar ambele etichete.
    p = par(0.5, 0.25, 0.5)
    for ramura in (1, -1):
        assert fk.singularitati(math.pi, 0.0, p, ramura) == frozenset({"serie", "paralela"})


def test_singularitate_configuratie_regulata():
    p = par()
    q1, q2 = 2.2, 0.9
    b1, b2 = coate(D0, L1_0, q1, q2)
    for ramura in (1, -1):
        pt = intersectie(b1, L2_0, b2, L2_0, ramura)
        assert min(rapoarte(D0, L1_0, L2_0, q1, q2, pt)) > 0.1
        assert fk.singularitati(q1, q2, p, ramura) == frozenset()
    assert fk.singularitati(q1, q2, p) == frozenset()


def test_singularitate_toleranta_si_ramura():
    p = par()
    q1, q2 = 2.2, 0.9
    b1, b2 = coate(D0, L1_0, q1, q2)
    # Tol separă rapoartele serie ale celor două ramuri.
    rapoarte_ramuri = [
        rapoarte(D0, L1_0, L2_0, q1, q2, intersectie(b1, L2_0, b2, L2_0, r))
        for r in (1, -1)
    ]
    serie_sus, serie_jos = (min(s1, s2) for s1, s2, _ in rapoarte_ramuri)
    tol = (serie_sus + serie_jos) / 2
    assert serie_jos < tol < min(serie_sus, rapoarte_ramuri[0][2])
    assert fk.singularitati(q1, q2, p, 1, tol=tol) == frozenset()
    assert fk.singularitati(q1, q2, p, -1, tol=tol) == frozenset({"serie"})


def test_singularitate_coate_suprapuse():
    p = par()
    q1 = math.acos(0.4)
    q2 = math.pi - q1                          # B1 = B2 = (0, l1*sin q1)
    b1, b2 = coate(D0, L1_0, q1, q2)
    assert dist(b1, b2) < 1e-15
    for ramura in (1, -1):
        with pytest.raises(ValueError):
            fk.directa(q1, q2, p, ramura)
        assert fk.singularitati(q1, q2, p, ramura) == frozenset({"paralela"})
    assert fk.singularitati(q1, q2, p) == frozenset({"paralela"})
    with pytest.raises(ValueError):
        fk.singularitati(q1, q2, p, ramura=0)


# ----------------------------------------------------------------------- R5
def test_parametri_validare_lungimi():
    ok = fk.Parametri(0.20, 0.25, 0.35)
    assert (ok.d, ok.l1, ok.l2) == (0.20, 0.25, 0.35)
    for val in (0.0, -0.1):
        with pytest.raises(ValueError):
            fk.Parametri(val, 0.25, 0.35)
        with pytest.raises(ValueError):
            fk.Parametri(0.20, val, 0.35)
        with pytest.raises(ValueError):
            fk.Parametri(0.20, 0.25, val)
    assert is_dataclass(ok)
    with pytest.raises(FrozenInstanceError):
        ok.d = 1.0                               # dataclass înghețat


def test_parametri_ramura_invalida():
    p = par()
    for ramura in (0, 2, -2, 3):
        with pytest.raises(ValueError):
            fk.directa(2.2, 0.9, p, ramura)
        with pytest.raises(ValueError):
            fk.singularitati(2.2, 0.9, p, ramura)
    assert len(fk.directa(2.2, 0.9, p, 1)) == 2
    assert len(fk.directa(2.2, 0.9, p, -1)) == 2


def test_parametri_mod_invalid_pe_fiecare_componenta():
    p = par()
    assert fk.in_spatiu_lucru(0.0, 0.3, p) is True
    for mod in ((0, -1), (1, 0), (2, -1), (1, 2), (0, 0)):
        with pytest.raises(ValueError):
            fk.inversa(0.0, 0.3, p, mod)
    q = fk.inversa(0.0, 0.3, p, (1, -1))
    assert len(q) == 2
