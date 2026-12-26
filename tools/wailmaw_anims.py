"""All Wailmaw animations. Values are offsets from the resting stance (see wailmaw_model.REST).
Signs: spine/neck/head X- bends forward/down, X+ lifts; jaw X- opens; arm X+ swings forward; feet/hands are IK targets in units (1/16 block).
"""

import math, numpy as np
from kit.anim import K, S, ease, shake, loop_shake, Clip, Rig
from kit.kit import rot, norm, align_y

WALK_T, WALK_S = 2.6, 46.0  # seconds, units travelled per cycle
RUN_T, RUN_S = 0.72, 64.6
QUAD_T, QUAD_S = 0.74, 73.0
CREEP_T, CREEP_S = 1.6, 36.0
V = np.array


def add(c, bone, r):
    v = c.get(bone)
    c[bone] = tuple(V(r, float) + (V(v, float) if v is not None else 0))
    return c


def breathe(c, t, rate=1 / 3.0, a=1.0):
    b = math.sin(2 * math.pi * rate * t)
    add(c, 'chest', (1.7 * b * a, 0, 0))
    add(c, 'spine2', (0.7 * b * a, 0, 0))
    add(c, 'neck1', (-1.2 * b * a, 0, 0))
    add(c, 'clav_L', (0, 0, -1.6 * b * a))
    add(c, 'clav_R', (0, 0, 1.6 * b * a))
    h = (t * 1.25) % 1
    p = math.exp(-(((h - 0.12) / 0.07) ** 2)) + 0.6 * math.exp(-(((h - 0.34) / 0.07) ** 2))
    c['heart'] = {'r': (0, 0, 0), 's': (1 + 0.13 * p, 1 + 0.10 * p, 1 + 0.13 * p)}
    return c


# standing
def idle(t):
    T = 6.0
    u = t / T
    c = {}
    c['hips'] = {
        'p': (S(u, 1.5), -0.5 + 0.35 * S(u, 1, 0.1, 2), S(u, 0.5, 0.2)),
        'r': (0, S(u, 2.0, 0.15), S(u, -1.8)),
    }
    c['spine1'] = (0, 0, S(u, 1.4, 0.02))
    c['spine2'] = (0, S(u, 1.5, 0.1), S(u, 1.2, 0.04))
    c['chest'] = (0, S(u, 2.5, 0.2), 0)
    tw = K(
        [
            (0, (0, 0, 0)),
            (1.95, (0, 0, 0)),
            (2.05, (4, -9, -20)),
            (2.5, (3, -8, -23)),
            (2.62, (5, -10, -17)),
            (3.0, (2, -8, -21)),
            (3.5, (0, 0, 0)),
            (4.55, (0, 0, 0)),
            (4.63, (-5, 12, 9)),
            (4.75, (2, 9, 5)),
            (5.3, (0, 0, 0)),
        ],
        T,
    )(t)
    c['neck1'] = (S(u, 2, 0.3), S(u, 5, 0.05), 0)
    c['neck2'] = (S(u, 1.5, 0.4), S(u, 4), tw[2] * 0.25)
    c['head'] = (S(u, 2.5, 0.1, 2) + tw[0], S(u, 5, -0.05) + tw[1], tw[2])
    j = K(
        [
            (0, 3),
            (1.4, 8),
            (1.95, 6),
            (2.05, -13),
            (2.2, 2),
            (2.35, -9),
            (2.55, 4),
            (3.6, 7),
            (4.55, 5),
            (4.63, -7),
            (4.9, 3),
            (6, 3),
        ],
        T,
    )(t)
    c['jaw'] = (j + loop_shake(u, 60, 3) * 0.8, 0, 0)
    c['cheek'] = (j * 0.5, 0, 0)
    for n, k in (('L', 0), ('R', 1)):
        c['hand_' + n] = {
            'arm': (2.5 * S(u, 1, 0.12 + k * 0.4), 0, 1.6 * S(u, 1, 0.3 + k * 0.2)),
            'elbow': 2 + 2.5 * S(u, 1, 0.2 + k * 0.5),
            'hand': (3 * S(u, 1, k * 0.3), 4 * S(u, 1, 0.1), 0),
        }
        c['fingers_' + n] = {
            'curl': [5 + 7 * loop_shake(u, 14, 10 * k + i) for i in range(4)],
            'spread': 1 + 0.12 * S(u, 1, k * 0.5),
            'thumb': 6 * loop_shake(u, 12, 30 + k),
        }
    c['extra'] = {}
    return breathe(c, t)


def look_around(t):
    T = 4.2
    c = {}
    k = ease(0, 0.7, t) * (1 - ease(3.5, 4.2, t))
    y = K(
        [(0, 0), (0.6, -8), (1.1, -34), (1.75, -38), (1.95, 10), (2.05, 34), (2.9, 40), (3.4, 12), (4.2, 0)]
    )(t)
    sn = max(0, math.sin(2 * math.pi * 5 * t)) * ease(1.1, 1.3, t) * (1 - ease(1.6, 1.75, t)) + max(
        0, math.sin(2 * math.pi * 5 * t)
    ) * ease(2.2, 2.3, t) * (1 - ease(2.8, 2.95, t))
    c['hips'] = {'p': (0, 1.2 * k, 1.5 * k), 'r': (3 * k, y * 0.08, 0)}
    c['spine1'] = (3 * k, y * 0.05, 0)
    c['spine2'] = (5 * k, y * 0.08, 0)
    c['chest'] = (7 * k, y * 0.12, 0)
    c['neck1'] = (9 * k + 2 * sn, y * 0.28, y * 0.05)
    c['neck2'] = (9 * k + 2 * sn, y * 0.28, y * 0.08)
    c['head'] = (10 * k + 4 * sn, y * 0.42, -y * 0.22)
    c['jaw'] = (9 * k - 4 * sn, 0, 0)
    c['cheek'] = (4 * k, 0, 0)
    for n, s in (('L', 0), ('R', 1)):
        c['hand_' + n] = {'arm': (6 * k, 0, 5 * k), 'elbow': 14 * k, 'hand': (-8 * k, 0, 0)}
        c['fingers_' + n] = {
            'curl': [6 * k + 4 * shake(t, 5, i + 9 * s) for i in range(4)],
            'spread': 1 + 0.2 * k,
        }
    return breathe(c, t, 1 / 2.1, 1.2)


# walking: heavy left stomp, dragging right leg
def gait_foot(u, duty, stride, z0, lift, strike, off, drag=0.0):
    """Returns (z, y, pitch) of the ball of the foot. Stance slides back at ground speed, swing matches velocity at both ends."""
    u %= 1
    h = stride * duty / 2
    if u < duty:
        k = u / duty
        return z0 - h + 2 * h * k, 0.0, strike * (1 - ease(0, 0.16, k)) - off * ease(0.66, 1, k)
    k = (u - duty) / (1 - duty)
    m = stride * (1 - duty)
    a, b = z0 + h, z0 - h
    k2, k3 = k * k, k * k * k
    z = (2 * k3 - 3 * k2 + 1) * a + (k3 - 2 * k2 + k) * m + (-2 * k3 + 3 * k2) * b + (k3 - k2) * m
    y = lift * math.sin(math.pi * min(1, k * 1.02)) ** 0.85 if k < 1 else 0
    p = K(
        [
            (0, -off),
            (0.22, -off * 1.35),
            (0.62, -off * (0.25 + 0.6 * drag)),
            (0.9, strike * (1 - drag)),
            (1, strike),
        ]
    )(k)
    return z, max(y, 0), p


def walk(t):
    T = WALK_T
    u = t / T
    c = {}
    zl, yl, pl = gait_foot(u, 0.64, WALK_S, -1.5, 9.5, 13, 36)
    zr, yr, pr = gait_foot(u - 0.53, 0.60, WALK_S, 2.5, 2.4, 4, 30, 0.85)
    kr = ((u - 0.53) % 1 - 0.60) / 0.40
    c['foot_L'] = {'at': (-7.2, 1.2 + yl, zl), 'rot': (pl, 2, 0), 'pole': (-0.30, 0, -1)}
    c['foot_R'] = {
        'at': (8.2 + (3.4 * math.sin(math.pi * kr) if kr > 0 else 0), 1.2 + yr, zr),
        'rot': (pr, 16, 5 * max(0, math.sin(math.pi * kr)) if kr > 0 else 0),
        'toe': max(-pr, 0) * 0.8,
        'pole': (0.55, 0, -1),
    }
    y = K(
        [
            (0, -2.6),
            (0.07, -4.4),
            (0.18, -2.8),
            (0.36, -1.2),
            (0.50, -2.6),
            (0.60, -6.0),
            (0.70, -4.3),
            (0.86, -2.2),
        ],
        1,
    )(u)
    x = K([(0, 0.4), (0.14, -2.0), (0.34, -2.6), (0.53, 0.6), (0.66, 3.4), (0.84, 3.0)], 1)(u)
    roll = K([(0, 1), (0.12, -4), (0.36, -5), (0.53, 2), (0.64, 8), (0.82, 6)], 1)(u)
    yaw = K([(0, -9), (0.28, 0), (0.53, 9), (0.78, 1)], 1)(u)
    nod = K([(0, 0), (0.10, -5), (0.26, 1), (0.53, 0), (0.645, -9), (0.82, -1)], 1)(u)
    c['hips'] = {'p': (x, y, 0.5 + S(u, 0.8, 0.1, 2)), 'r': (-3 + nod * 0.25, yaw, roll)}
    c['spine1'] = (-2 + nod * 0.3, -yaw * 0.4, -roll * 0.55)
    c['spine2'] = (-3 + nod * 0.45, -yaw * 0.6, -roll * 0.55 + S(u, 2, 0.15))
    c['chest'] = (-5 + nod * 0.6, -yaw * 0.8, -roll * 0.15 + S(u, -3, 0.2))
    q = K(
        [
            (0, (0, 0, 0)),
            (0.19, (0, 0, 0)),
            (0.215, (3, 11, 13)),
            (0.25, (-2, 7, 9)),
            (0.33, (0, 0, 0)),
            (0.70, (0, 0, 0)),
            (0.725, (5, -15, -27)),
            (0.80, (4, -13, -24)),
            (0.815, (-3, -8, -16)),
            (0.84, (4, -12, -23)),
            (0.95, (0, 0, 0)),
        ],
        1,
    )(u)
    c['neck1'] = (3 - nod * 0.35, yaw * 0.25, roll * 0.1)
    c['neck2'] = (3 - nod * 0.30 + S(u, 1.5, 0.1, 2), yaw * 0.2, q[2] * 0.25)
    c['head'] = (5 - nod * 0.55 + q[0], yaw * 0.15 + q[1], -roll * 0.35 + q[2])
    jw = 4 + K([(0, 0), (0.08, -6), (0.2, 1), (0.60, 0), (0.67, -11), (0.73, -16), (0.8, -3)], 1)(u)
    c['jaw'] = (jw + loop_shake(u, 30, 5), 0, 0)
    c['cheek'] = (jw * 0.5, 0, 0)
    c['clav_L'] = (0, 0, S(u, 3, 0.55))
    c['clav_R'] = (0, 6, -9 + S(u, 2, 0.1))
    c['hand_L'] = {
        'grav': 0.9,
        'arm': (S(u, 15, -0.27), 0, 3 + S(u, 2, 0.3)),
        'elbow': 6 + S(u, 9, -0.40),
        'hand': (S(u, 9, -0.52), 0, 0),
        'twist': S(u, 6, 0.1),
    }
    c['fingers_L'] = {
        'curl': [8 + S(u, 7, -0.55 - i * 0.04) + 5 * loop_shake(u, 16, i) for i in range(4)],
        'thumb': 8 * loop_shake(u, 13, 8),
    }
    c['hand_R'] = {
        'grav': 1,
        'arm': (-7 + S(u, 6, 0.28), 0, -7 + S(u, 2, 0.1)),
        'elbow': -13 + S(u, 3, 0.2),
        'hand': (-10 + S(u, 8, 0.16), 0, 0),
    }
    c['fingers_R'] = {'curl': [-4 + S(u, 5, 0.1 - i * 0.03) for i in range(4)], 'spread': 1.25}
    return breathe(c, t, 1 / 1.3, 0.8)


# upright sprint
def run_leg(u):
    """Ball of the foot relative to the hip line: (z, y, pitch)."""
    d, h = 0.34, RUN_S * 0.34 / 2
    u %= 1
    if u < d:
        k = u / d
        return -2.5 - h + 2 * h * k, 0.0, 6 * (1 - ease(0, 0.2, k)) - 46 * ease(0.45, 1, k)
    k = (u - d) / (1 - d)
    v = K(
        [
            (0, (-2.5 + h, 0, -46)),
            (0.13, (13.5, 5.5, -78)),
            (0.34, (15.5, 17.5, -92)),
            (0.56, (-1.5, 17.0, -52)),
            (0.76, (-18.5, 11.5, -6)),
            (0.90, (-19.0, 3.8, 9)),
            (1, (-2.5 - h, 0, 6)),
        ]
    )(k)
    return v[0], max(0, v[1]), v[2]


def run(t):
    T = RUN_T
    u = t / T
    c = {}
    zl, yl, pl = run_leg(u)
    zr, yr, pr = run_leg(u - 0.5)
    c['foot_L'] = {'at': (-4.8, 1.2 + yl, zl), 'rot': (pl, -6, 0), 'pole': (-0.22, 0, -1)}
    c['foot_R'] = {'at': (4.8, 1.2 + yr, zr), 'rot': (pr, -6, 0), 'pole': (0.22, 0, -1)}
    b = math.cos(4 * math.pi * (u - 0.17))
    yaw = S(u, 11, 0.32)
    roll = S(u, 5, 0.08)
    c['hips'] = {'p': (S(u, -1.0, 0.08), -4.6 - 2.0 * b, 1.0), 'r': (-15 - 2 * b, yaw, -roll * 0.6)}
    c['spine1'] = (-6 - 1.5 * b, -yaw * 0.5, roll * 0.4)
    c['spine2'] = (-6 - 2 * b, -yaw * 0.8, roll * 0.3)
    c['chest'] = (-7 - 2.5 * b, -yaw * 1.1, roll * 0.4)
    c['neck1'] = (15 + 1.5 * b, yaw * 0.5, 0)
    c['neck2'] = (17 + 1.5 * b, yaw * 0.5, 0)
    c['head'] = (25 + 3 * b, yaw * 0.4 + loop_shake(u, 9, 2) * 2, S(u, 5, 0.4) + loop_shake(u, 8, 5) * 3)
    j = -13 - 7 * b + loop_shake(u, 12, 7) * 4
    c['jaw'] = (j, loop_shake(u, 9, 9) * 2, 0)
    c['cheek'] = (j * 0.5, 0, 0)
    c['tongue1'] = (6 + 5 * b, S(u, 9, 0.2), 0)
    c['tongue2'] = (9 * math.cos(4 * math.pi * (u - 0.3)), S(u, 13, 0.1), 0)
    # right arm claws at the air ahead, left arm flails wider
    a = math.cos(2 * math.pi * (u - 0.06))
    q = math.cos(2 * math.pi * (u - 0.17))
    c['hand_R'] = {
        'arm': (44 + 50 * a, -8, 8 - 6 * a),
        'elbow': 34 - 24 * q,
        'hand': (-10 + 26 * q, 0, 0),
        'twist': 18,
    }
    c['fingers_R'] = {
        'curl': [18 + 24 * math.cos(2 * math.pi * (u - 0.32 - i * 0.02)) for i in range(4)],
        'spread': 1.35,
        'thumb': 14,
    }
    a = math.cos(2 * math.pi * (u - 0.56))
    q = math.cos(2 * math.pi * (u - 0.68))
    c['hand_L'] = {
        'arm': (28 + 48 * a, -10, 20 - 10 * a),
        'elbow': 42 - 26 * q,
        'hand': (-6 + 24 * q, 0, 0),
        'twist': 14,
    }
    c['fingers_L'] = {
        'curl': [16 + 24 * math.cos(2 * math.pi * (u - 0.82 - i * 0.02)) for i in range(4)],
        'spread': 1.35,
        'thumb': 14,
    }
    c['clav_R'] = (0, 10 * math.cos(2 * math.pi * (u - 0.06)), 3)
    c['clav_L'] = (0, -10 * math.cos(2 * math.pi * (u - 0.56)), -3)
    c['antler_L'] = (1.2 * b, 0, 0)
    c['antler_R'] = (1.2 * b, 0, 0)
    return breathe(c, t, 1 / 0.36, 0.3)


# on all fours
def quad_body(c, y=0.0, pitch=0.0, flex=0.0, head=0.0, yaw=0.0, roll=0.0, hz=0.0):
    """Shared four-legged trunk. flex > 0 rounds the back (gathered), < 0 stretches it."""
    c['hips'] = {'p': (0, -8.5 + y, 13.0 + hz), 'r': (-46 + pitch - flex * 0.5, yaw, roll)}
    c['spine1'] = (-7 - flex * 0.35, -yaw * 0.4, -roll * 0.4)
    c['spine2'] = (-6 - flex * 0.35, -yaw * 0.4, -roll * 0.3)
    c['chest'] = (4 - flex * 0.1, -yaw * 0.4, -roll * 0.3)
    c['neck1'] = (26 - pitch * 0.3 + flex * 0.35 + head * 0.3, yaw * 0.2, 0)
    c['neck2'] = (27 - pitch * 0.3 + flex * 0.35 + head * 0.3, yaw * 0.2, 0)
    c['head'] = (19 - pitch * 0.4 + flex * 0.3 + head * 0.4, yaw * 0.2, -roll * 0.3)
    return c


HANDX, HANDZ = 9.0, -31.0


def paw(c, n, z, y, pitch, x=HANDX, toes=None, yaw=0, pole=None):
    """Hand used as a front foot. pitch 90 = palm flat, fingers forward."""
    s = 1 if n == 'R' else -1
    c['hand_' + n] = {
        'at': (s * x, 1.6 + y, z),
        'rot': (pitch, s * yaw, 0),
        'pole': pole or (s * 0.55, 0.25, 0.9),
    }
    f = 84 - pitch if toes is None else toes
    c['fingers_' + n] = {'flat': (f + 6, -14), 'spread': 1.5, 'thumb': -10}


def fore(u, d, S_, z0, lift):
    """Front limb cycle: (z, y, pitch, fingers)."""
    u %= 1
    h = S_ * d / 2
    if u < d:
        k = u / d
        return z0 - h + 2 * h * k, 0.0, 66 - 40 * ease(0.25, 1, k), None
    k = (u - d) / (1 - d)
    v = K(
        [
            (0, (z0 + h, 0, 26, 40)),
            (0.16, (z0 + h + 7, 5, -4, 8)),
            (0.42, (z0 + h - 1, lift, -8, -22)),
            (0.68, (z0 - h - 6, lift * 0.95, 34, -10)),
            (0.88, (z0 - h - 7.5, lift * 0.35, 66, 14)),
            (1, (z0 - h, 0, 66, 18)),
        ]
    )(k)
    return v[0], max(0, v[1]), v[2], v[3]


def hind(u, d, S_, z0, lift):
    u %= 1
    h = S_ * d / 2
    if u < d:
        k = u / d
        return z0 - h + 2 * h * k, 0.0, 8 * (1 - ease(0, 0.2, k)) - 52 * ease(0.4, 1, k)
    k = (u - d) / (1 - d)
    v = K(
        [
            (0, (z0 + h, 0, -52)),
            (0.15, (z0 + h + 8, 6, -88)),
            (0.38, (z0 + h + 2, lift, -84)),
            (0.64, (z0 - 4, lift * 0.9, -36)),
            (0.86, (z0 - h - 6, lift * 0.4, 6)),
            (1, (z0 - h, 0, 8)),
        ]
    )(k)
    return v[0], max(0, v[1]), v[2]


def quad_gallop(t):
    u = t / QUAD_T
    c = {}
    fl = math.cos(2 * math.pi * (u - 0.93))
    st = math.sin(2 * math.pi * (u - 0.05))
    quad_body(
        c,
        y=1.0 + 3.0 * math.cos(2 * math.pi * (u - 0.40)) + 0.8 * math.cos(4 * math.pi * (u - 0.1)),
        pitch=9 * math.sin(2 * math.pi * (u - 0.02)),
        flex=17 * fl,
        head=-3 * st,
        yaw=2.5 * math.cos(2 * math.pi * (u - 0.05)),
        roll=3 * math.sin(2 * math.pi * (u - 0.05)),
        hz=-2.0 * fl,
    )
    for n, ph, x, z0 in (('L', 0.0, 6.6, 5.0), ('R', 0.11, 6.2, 3.0)):
        z, y, p = hind(u - ph, 0.27, QUAD_S, z0, 13)
        s = 1 if n == 'R' else -1
        c['foot_' + n] = {'at': (s * x, 1.2 + y, z), 'rot': (p, -6, 0), 'pole': (s * 0.45, 0.1, -1)}
    for n, ph, x, z0 in (('R', 0.44, 7.6, -30.0), ('L', 0.56, 8.4, -33.0)):
        z, y, p, f = fore(u - ph, 0.25, QUAD_S, z0, 12)
        paw(c, n, z, y, p, x, f)
    j = -14 + 9 * st + loop_shake(u, 10, 3) * 4
    c['jaw'] = (j, loop_shake(u, 8, 9) * 3, 0)
    c['cheek'] = (j * 0.5, 0, 0)
    c['tongue1'] = (8 * st, S(u, 12, 0.3), 0)
    c['tongue2'] = (10 * math.sin(2 * math.pi * (u - 0.2)), S(u, 16, 0.2), 0)
    add(c, 'head', (0, loop_shake(u, 7, 4) * 3, loop_shake(u, 6, 8) * 5))
    return breathe(c, t, 1 / 0.37, 0.2)


def quad_creep(t):
    u = t / CREEP_T
    c = {}
    quad_body(
        c,
        y=-2.6 + 0.7 * math.cos(4 * math.pi * u),
        pitch=-3,
        flex=3 * S(u, 1, 0, 2),
        head=2 * S(u, 1, 0.1, 2),
        yaw=S(u, 5, 0.05),
        roll=S(u, 4, 0.3),
    )
    for n, ph, x in (('L', 0.0, 8.2), ('R', 0.5, 8.2)):
        z, y, p = gait_foot(u - ph, 0.70, CREEP_S, 5.5, 5.5, 6, 34)
        s = 1 if n == 'R' else -1
        c['foot_' + n] = {'at': (s * x, 1.2 + y, z), 'rot': (p, 8, 0), 'pole': (s * 0.8, 0.1, -1)}
    for n, ph in (('L', 0.27), ('R', 0.77)):
        z, y, p, f = fore(u - ph, 0.70, CREEP_S, -31, 7)
        paw(c, n, z, y, p, 10.5, f, pole=((1 if n == 'R' else -1) * 0.8, 0.7, 0.6))
        s = 1 if n == 'R' else -1
        c['clav_' + n] = (
            0,
            s * 10 * math.cos(2 * math.pi * (u - ph)),
            s * 9 * math.sin(2 * math.pi * (u - ph - 0.1)),
        )
    q = K(
        [
            (0, (0, 0)),
            (0.30, (0, 0)),
            (0.33, (14, 20)),
            (0.42, (12, 17)),
            (0.52, (0, 0)),
            (0.78, (0, 0)),
            (0.80, (-10, -16)),
            (0.90, (0, 0)),
        ],
        1,
    )(u)
    add(c, 'head', (0, q[0], q[1]))
    j = 2 + 3 * S(u, 1, 0, 2) + loop_shake(u, 24, 2) * 1.5
    c['jaw'] = (j, 0, 0)
    c['cheek'] = (j * 0.5, 0, 0)
    return breathe(c, t, 1 / 0.8, 0.8)


def quad_idle(t):
    T = 3.2
    u = t / T
    c = {}
    quad_body(
        c,
        y=-3.0 + 0.5 * S(u, 1, 0, 2),
        pitch=-2,
        flex=2 * S(u),
        head=S(u, 3, 0.2),
        yaw=S(u, 2),
        roll=S(u, 1.5, 0.3),
    )
    c['foot_L'] = {'at': (-8.6, 1.2, 2.0), 'rot': (0, 8, 0), 'pole': (-0.8, 0.1, -1)}
    c['foot_R'] = {'at': (8.6, 1.2, 9.5), 'rot': (-12, 8, 0), 'pole': (0.8, 0.1, -1)}
    paw(c, 'R', -35, 0, 58, 10.5)
    paw(c, 'L', -28, 0, 46, 10.5)
    q = K(
        [
            (0, (0, 0)),
            (0.9, (0, 0)),
            (0.96, (-9, -24)),
            (1.5, (-8, -20)),
            (1.58, (4, 6)),
            (1.9, (0, 0)),
            (3.2, (0, 0)),
        ],
        T,
    )(t)
    add(c, 'head', (0, q[0], q[1]))
    j = -2 + 3 * S(u, 1, 0.1, 3) + loop_shake(u, 40, 2) * 1.6
    c['jaw'] = (j, 0, 0)
    c['cheek'] = (j * 0.5, 0, 0)
    return breathe(c, t, 1 / 1.0667, 1.3)


# one-shots that travel between stances
def mix(a, b, k):
    """Blend two control dictionaries (missing values count as rest)."""
    out = {}
    for n in set(a) | set(b):
        x, y = a.get(n), b.get(n)
        if isinstance(x, dict) or isinstance(y, dict):
            x, y = x or {}, y or {}
            d = {}
            for q in set(x) | set(y):
                p, r = x.get(q), y.get(q)
                if p is None or r is None:
                    d[q] = (
                        (p if p is not None else r)
                        if q in ('pole', 'at', 'wrist', 'rot', 'flat', 'spread', 's')
                        else (
                            tuple(
                                np.atleast_1d(V(p if p is not None else r, float))
                                * (1 - k if p is not None else k)
                            )
                            if not np.isscalar(p if p is not None else r)
                            else (p if p is not None else r) * (1 - k if p is not None else k)
                        )
                    )
                elif np.isscalar(p) and np.isscalar(r):
                    d[q] = p * (1 - k) + r * k
                else:
                    d[q] = tuple(
                        V(np.broadcast_to(p, np.shape(r) or np.shape(p)), float) * (1 - k) + V(r, float) * k
                    )
            out[n] = d
        else:
            out[n] = tuple(
                (V(x, float) if x is not None else 0) * (1 - k) + (V(y, float) if y is not None else 0) * k
            )
    return out


RIG = None


def arms_ik(c):
    M = RIG.solve(c)
    m = RIG.m
    W = {}
    for n in m.order:
        o = M.get(n, {})
        L = __import__('kit.kit', fromlist=['x']).mat4(
            o.get('R', RIG.R0[n]), m.bones[n].pivot + V(o.get('p', (0, 0, 0)), float)
        ) @ __import__('kit.kit', fromlist=['x']).mat4(t=-m.bones[n].pivot)
        W[n] = W[m.bones[n].parent] @ L if m.bones[n].parent else L
    from kit.kit import euler

    for n in 'LR':
        h = c.get('hand_' + n, {})
        if 'at' in h or 'wrist' in h:
            continue
        w = (W['hand_' + n] @ np.append(m.bones['hand_' + n].pivot, 1))[:3]
        e = (W['forearm_' + n] @ np.append(m.bones['forearm_' + n].pivot, 1))[:3]
        a = (W['arm_' + n] @ np.append(m.bones['arm_' + n].pivot, 1))[:3]
        mid = (a + w) / 2
        c['hand_' + n] = {
            'at': tuple(w + W['hand_' + n][:3, :3] @ V((0, -5.8, 0))),
            'rot': tuple(euler(W['hand_' + n][:3, :3])),
            'pole': tuple(norm(e - mid)),
        }
    return c


def blend_keys(keys, t):
    """keys: [(time, controls)] eased between neighbours."""
    if t <= keys[0][0]:
        return keys[0][1]
    for (a, x), (b, y) in zip(keys, keys[1:]):
        if t <= b:
            return mix(x, y, ease(a, b, t))
    return keys[-1][1]


def ik(c):
    """Convert a swinging-arm pose (and finger curls) into the IK form used when blending with planted hands."""
    c = arms_ik(dict(c))
    for n in 'LR':
        f = dict(c.get('fingers_' + n, {}))
        if 'flat' not in f:
            cu = float(np.mean(f.pop('curl', 0)))
            tp = float(np.mean(f.pop('tip', cu * 1.1)))
            f['flat'] = (-2.5 - cu, -22.5 - tp)
        f.pop('curl', None)
        f.pop('tip', None)
        f.setdefault('spread', 1.0)
        f.setdefault('thumb', 0.0)
        c['fingers_' + n] = f
        g = dict(c.get('foot_' + n, {}))
        g.setdefault('at', tuple(RIG.rest_ball[n]))
        g.setdefault('rot', (0, 0, 0))
        g.setdefault('pole', ((0.38 if n == 'R' else -0.38), 0, -1))
        c['foot_' + n] = g
    c.pop('extra', None)
    return c


def H(d, palm):
    from kit.kit import euler

    return tuple(euler(align_y(d, 0, palm)))


# stalking. The trunk fills x -8..8, z -24.8..-8.8 in front of it
def _hug(c, n, x, y, z=-6.4, tap=0.0):
    s = 1 if n == 'R' else -1
    c['hand_' + n] = {
        'wrist': (s * x, y, z),
        'rot': H((s * 0.12, 1, -0.10), (0, 0.05, -1)),
        'pole': (s * 0.18, -1, 0.55),
    }
    c['fingers_' + n] = {'flat': (9 + tap, 6 - tap * 0.5), 'spread': 0.8}


def peek(t, low=0.0):
    """Leans out to its right from behind the trunk; one clawed hand curls round the bark. low=1 is the crouched version."""
    T = 7.0
    u = t / T
    c = {}
    d = -17.5 * low
    out = K([(0, 0), (1.4, 0.5), (2.6, 0.35), (3.9, 1.0), (5.2, 1.0), (5.35, 0.35), (6.2, 0), (7, 0)], T)(t)
    tilt = K(
        [(0, 0), (1.2, -3), (2.2, -16), (3.4, -20), (3.9, -21), (5.2, -22), (5.32, 4), (5.6, 2), (7, 0)], T
    )(t)
    q = K([(0, 0), (5.2, 0), (5.3, 9), (5.6, 5), (6.4, 0), (7, 0)], T)(t)
    lean = 1 + 0.10 * out
    c['hips'] = {
        'p': (1.6 + 0.5 * out, -2.4 + d + 0.3 * S(u, 1, 0, 2), 5.2 + 3.0 * low),
        'r': (6 - 15 * low, 0, -5 * lean),
    }
    c['spine1'] = (8 - 4 * low, 0, -6 * lean)
    c['spine2'] = (9 + 3 * low, 0, -6 * lean)
    c['chest'] = (8 + 9 * low, 6, -5 * lean)
    c['neck1'] = (-7 + 2 * low, 0, -5 * lean - tilt * 0.12)
    c['neck2'] = (0, 0, 4)
    c['head'] = (28 - 1.5 * out, 3 + q, 13 + tilt)
    j = 3 + 3 * S(u, 1, 0.1, 3) + (8 * loop_shake(u, 90, 4) if 2.4 < t < 3.2 else 0)
    c['jaw'] = (j, 0, 0)
    c['cheek'] = (j * 0.5, 0, 0)
    y = 43 + d * 0.62
    c['hand_R'] = {
        'wrist': (11.0, y, -15.6),
        'rot': H((-0.13, 0.10, -1), (-1, -0.05, 0)),
        'pole': (0.55, -0.9, 0.4),
    }
    tp = [
        max(0, math.sin(math.pi * min(max((t - 1.0 - 0.16 * i) / 0.22, 0), 1)))
        + max(0, math.sin(math.pi * min(max((t - 4.3 - 0.16 * i) / 0.22, 0), 1)))
        for i in range(4)
    ]
    c['fingers_R'] = {
        'curl': [-2 + 7 * tp[3 - i] for i in range(4)],
        'tip': [62 - 30 * tp[3 - i] for i in range(4)],
        'spread': 1.15,
        'thumb': 16,
    }
    _hug(c, 'L', 2.0, y - 6)
    c['clav_L'] = (0, 0, -14)
    c['clav_R'] = (0, 14, 0)
    c['foot_L'] = {'at': (-3.6, 1.2, 1.0 + 2 * low), 'rot': (0, 6, 0), 'pole': (-0.12, 0, -1)}
    c['foot_R'] = {'at': (4.6, 1.2, 6.5 + 3 * low), 'rot': (-6 - 10 * low, -2, 0), 'pole': (0.2, 0, -1)}
    c['antler_L'] = (55 * low, 0, 0)
    c['antler_R'] = (55 * low, 0, 0)
    return breathe(c, t, 1 / 3.5, 0.7)


def peek_ground(t):
    T = 7.0
    u = t / T
    c = {}
    out = K([(0, 0), (1.4, 0.5), (2.6, 0.35), (3.9, 1.0), (5.2, 1.0), (5.35, 0.35), (6.2, 0), (7, 0)], T)(t)
    tilt = K(
        [(0, 0), (1.2, -4), (2.2, -20), (3.4, -26), (3.9, -28), (5.2, -30), (5.32, 6), (5.6, 3), (7, 0)], T
    )(t)
    q = K([(0, 0), (5.2, 0), (5.3, 9), (5.6, 5), (6.4, 0), (7, 0)], T)(t)
    c['hips'] = {'p': (-1.5 + 0.5 * out, -28.0 + 0.3 * S(u, 1, 0, 2), 8.5), 'r': (-11, 0, -25 - 1.5 * out)}
    c['spine1'] = (-2, 0, -14 - out)
    c['spine2'] = (-3, 0, -13 - out)
    c['chest'] = (-3, 12, -10 - out)
    c['neck1'] = (-5, 0, 0)
    c['neck2'] = (-2, 0, 9)
    c['head'] = {'aim': (37 - 2 * out, -4 + q * 1.4, -30 + tilt * 1.1)}
    j = -4 + 3 * S(u, 1, 0.1, 3) + (8 * loop_shake(u, 90, 4) if 2.4 < t < 3.2 else 0)
    c['jaw'] = (j, 0, 0)
    c['cheek'] = (j * 0.5, 0, 0)
    c['clav_L'] = (0, 0, -16)
    c['clav_R'] = (0, 10, -6)
    tp = [
        max(0, math.sin(math.pi * min(max((t - 1.0 - 0.16 * i) / 0.22, 0), 1)))
        + max(0, math.sin(math.pi * min(max((t - 4.3 - 0.16 * i) / 0.22, 0), 1)))
        for i in range(4)
    ]
    c['hand_R'] = {
        'wrist': (20.0, 5.6, -13.0),
        'rot': H((0.25, -0.38, -1), (0, -1, 0.35)),
        'pole': (1.0, 0.75, 0.5),
    }
    c['fingers_R'] = {
        'curl': [-26 - 9 * tp[3 - i] for i in range(4)],
        'tip': [40 - 20 * tp[3 - i] for i in range(4)],
        'spread': 1.35,
        'thumb': 14,
    }
    _hug(c, 'L', 3.0, 17.0)
    c['foot_L'] = {'at': (-3.4, 1.2, 3.5), 'rot': (0, 6, 0), 'pole': (-0.30, 0.2, -1)}
    c['foot_R'] = {'at': (4.8, 1.2, 9.5), 'rot': (-12, -2, 0), 'pole': (0.45, 0.2, -1)}
    c['antler_L'] = c['antler_R'] = (60, 0, 0)
    return breathe(c, t, 1 / 3.5, 0.7)


def hide(t, low=0.0):
    T = 4.0
    u = t / T
    c = {}
    d = -17.5 * low
    tr = 0.5 * loop_shake(u, 64, 1)
    c['root'] = {'s': (0.70, 1, 0.92)}
    c['hips'] = {'p': (tr * 0.3, -2.6 + d, 5.4 + 3.2 * low), 'r': (5 - 15 * low, 0, tr)}
    c['spine1'] = (8 - 4 * low, 0, 0)
    c['spine2'] = (10 + 3 * low, 0, 0)
    c['chest'] = (9 + 9 * low, 0, -tr)
    c['neck1'] = (12, 0, tr)
    c['neck2'] = (6, 0, 0)
    c['head'] = (-22 + 1.5 * S(u, 1, 0, 2), 0, 3 * S(u))
    j = 9 + loop_shake(u, 48, 6) * 1.5
    c['jaw'] = (j, 0, 0)
    c['cheek'] = (j * 0.5, 0, 0)
    c['antler_L'] = (-16, -8, -30)
    c['antler_R'] = (-14, 6, 24)
    c['clav_L'] = (0, 0, -42)
    c['clav_R'] = (0, 0, 42)
    y = 47 + d * 0.62
    _hug(c, 'L', 3.4, y - 3, -6.0, 3 * loop_shake(u, 20, 3))
    _hug(c, 'R', 3.4, y, -6.0, 3 * loop_shake(u, 20, 4))
    for n, s in (('L', -1), ('R', 1)):
        c['foot_' + n] = {
            'at': (s * 3.0, 1.2, 3.0 + 2 * low),
            'rot': (-4 - 8 * low, -12, 0),
            'pole': (s * 0.12, 0, -1),
        }
    return breathe(c, t, 1.0, 0.9)


def cry(t):
    T = 3.4
    c = {}
    a = ease(0.18, 0.5, t) * (1 - ease(2.05, 2.5, t))
    inh = ease(0, 0.18, t) * (1 - ease(0.22, 0.42, t))
    sob = sum(math.exp(-(((t - x) / 0.085) ** 2)) for x in (2.55, 2.82, 3.06)) * (1 - ease(3.1, 3.4, t))
    vib = math.sin(2 * math.pi * 6.3 * t) * a
    c['spine2'] = (3 * a - 3 * sob, 0, 0)
    c['chest'] = (-4 * inh + 5 * a - 5 * sob + 0.8 * vib, 0, 0)
    c['neck1'] = (6 * a + 2 * inh - 3 * sob + vib, 2 * vib, 0)
    c['neck2'] = (7 * a - 3 * sob + 1.2 * vib, 0, 1.5 * vib)
    c['head'] = (
        13 * a - 7 * sob + 1.6 * vib,
        3 * math.sin(2 * math.pi * 0.9 * t) * a,
        5 * math.sin(2 * math.pi * 0.7 * t) * a + 1.5 * vib,
    )
    j = -7 * inh - (27 + 5 * math.sin(2 * math.pi * 6.3 * t + 1)) * a - 11 * sob
    c['jaw'] = (j, 1.5 * vib, 0)
    c['cheek'] = (j * 0.5, 0, 0)
    c['tongue1'] = (8 * a, 3 * vib, 0)
    c['tongue2'] = (12 * a, 4 * vib, 0)
    c['clav_L'] = (0, 0, 5 * a - 6 * sob)
    c['clav_R'] = (0, 0, -5 * a + 6 * sob)
    return c


# the reveal
def scream(t):
    c0 = ik(idle(0))
    lo = {}
    lo['hips'] = {'p': (0, -9, 3), 'r': (-14, 0, 3)}
    lo['spine1'] = (-7, 0, 0)
    lo['spine2'] = (-9, 0, 0)
    lo['chest'] = (-12, 0, 0)
    lo['neck1'] = (-9, 0, 0)
    lo['neck2'] = (-6, 0, 0)
    lo['head'] = (-14, 0, -10)
    lo['jaw'] = (12, 0, 0)
    lo['cheek'] = (6, 0, 0)
    for n, s in (('L', -1), ('R', 1)):
        lo['hand_' + n] = {
            'wrist': (s * 4.5, 34, -23),
            'rot': H((-s * 0.5, -0.5, -0.6), (-s * 0.4, -0.3, 0.8)),
            'pole': (s, -0.1, 0.4),
        }
        lo['fingers_' + n] = {'flat': (-34, -60), 'spread': 0.8, 'thumb': 20}
        lo['foot_' + n] = {
            'at': (s * 7.0, 1.2, -4 if n == 'L' else 4),
            'rot': (0, 4, 0),
            'pole': (s * 0.4, 0, -1),
        }
    hi = {}
    hi['hips'] = {'p': (0, -1.5, -1), 'r': (6, 0, -2)}
    hi['spine1'] = (7, 0, 0)
    hi['spine2'] = (9, 0, 0)
    hi['chest'] = (13, 0, 0)
    hi['neck1'] = (2, 0, 0)
    hi['neck2'] = (4, 0, 0)
    hi['head'] = (16, 0, 0)
    hi['jaw'] = (-39, 0, 0)
    hi['cheek'] = (-19, 0, 0)
    hi['tongue1'] = (14, 0, 0)
    hi['tongue2'] = (26, 0, 0)
    hi['clav_L'] = (0, 0, -12)
    hi['clav_R'] = (0, 0, 12)
    for n, s in (('L', -1), ('R', 1)):
        hi['hand_' + n] = {
            'wrist': (s * 33, 53 if n == 'L' else 57, -9),
            'rot': H((s * 0.62, 0.55, -0.55), (-s * 0.25, -0.35, -0.9)),
            'pole': (s * 0.2, -0.7, 0.9),
        }
        hi['fingers_' + n] = {'flat': (16, -26), 'spread': 1.8, 'thumb': -16}
        hi['foot_' + n] = {
            'at': (s * 9.0, 1.2, -9 if n == 'L' else 6),
            'rot': (0, 6, 0),
            'pole': (s * 0.45, 0, -1),
        }
    fw = mix(
        hi,
        {
            'hips': {'p': (0, -4, -5), 'r': (-7, 0, 0)},
            'neck1': (4, 0, 0),
            'neck2': (6, 0, 0),
            'head': (20, 0, 0),
            'jaw': (-42, 0, 0),
            'cheek': (-21, 0, 0),
        },
        0.55,
    )
    r0 = ik(run(0))
    c = blend_keys([(0, c0), (0.42, lo), (0.50, lo), (0.68, hi), (1.3, hi), (2.15, fw), (2.7, r0)], t)
    a = ease(0.62, 0.72, t) * (1 - ease(2.05, 2.4, t))
    v = lambda f, k: shake(t, f, k) * a
    add(c, 'head', (3.5 * v(17, 1), 7 * v(11, 2), 9 * v(9, 3)))
    add(c, 'neck1', (1.5 * v(15, 4), 3 * v(9, 5), 0))
    add(c, 'chest', (1.6 * v(16, 6), 2.5 * v(8, 7), 2 * v(12, 8)))
    add(c, 'jaw', (4 * v(21, 9), 3 * v(13, 10), 0))
    add(c, 'tongue2', (9 * v(12, 11), 12 * v(9, 12), 0))
    for n, k in (('L', 20), ('R', 30)):
        h = c['hand_' + n]
        w = (
            V(h['wrist'] if 'wrist' in h else h['at'], float)
            + V([v(12, k), v(14, k + 1), v(11, k + 2)]) * 1.6
        )
        h['wrist' if 'wrist' in h else 'at'] = tuple(w)
    return c


def _wrist(c):
    for n in 'LR':
        h = c['hand_' + n]
        if 'at' in h:
            h = dict(h)
            h['wrist'] = tuple(V(h.pop('at'), float) - rot(*h['rot']) @ V((0, -5.8, 0)))
            c['hand_' + n] = h
    return c


_ik = ik


def ik(c):
    return _wrist(_ik(c))


# falling onto all fours, and back up
def stumble(t):
    a = ik(run(0.06))
    q = ik(quad_gallop(0))
    gi = ik(quad_idle(0))
    trip = mix(a, a, 0)
    trip['hips'] = {'p': (0, -7.5, -1), 'r': (-30, 6, -8)}
    trip['spine1'] = (-10, 0, 0)
    trip['spine2'] = (-10, 0, 4)
    trip['chest'] = (-10, -8, 6)
    trip['neck1'] = (22, 0, 0)
    trip['neck2'] = (20, 0, 0)
    trip['head'] = (26, 0, 14)
    trip['jaw'] = (-20, 0, 0)
    trip['foot_R'] = {'at': (5.5, 1.4, 17), 'rot': (-72, 0, 0), 'pole': (0.3, 0, -1)}
    trip['foot_L'] = {'at': (-6, 4, -8), 'rot': (-10, 0, 0), 'pole': (-0.3, 0, -1)}
    trip['hand_L'] = {
        'wrist': (-15, 40, -33),
        'rot': H((-0.2, -0.3, -1), (0, -1, 0.2)),
        'pole': (-1, 0.3, 0.4),
    }
    trip['hand_R'] = {'wrist': (14, 34, -36), 'rot': H((0.1, -0.5, -1), (0, -1, 0.4)), 'pole': (1, 0.3, 0.4)}
    hit = mix(gi, gi, 0)
    hit['hips'] = {'p': (0, -6.0, 9), 'r': (-60, 0, 5)}
    hit['spine1'] = (-6, 0, 0)
    hit['spine2'] = (-4, 0, 0)
    hit['chest'] = (2, 0, -6)
    hit['neck1'] = (6, 0, 0)
    hit['neck2'] = (4, 0, 0)
    hit['head'] = (-8, 0, -18)
    hit['jaw'] = (10, 0, 0)
    hit['foot_L'] = {'at': (-7.5, 2.2, 14), 'rot': (-58, 0, 0), 'pole': (-0.6, 0.1, -1)}
    hit['foot_R'] = {'at': (6.5, 1.4, 22), 'rot': (-76, 0, 0), 'pole': (0.5, 0.1, -1)}
    for n, z in (('L', -38), ('R', -33)):
        paw(hit, n, z, 0, 70, 12, pole=((1 if n == 'R' else -1) * 1.0, 0.7, 0.4))
    hit = ik(hit)
    low = mix(hit, gi, 0.35)
    low['hips'] = {'p': (0, -13.5, 10), 'r': (-47, 0, -3)}
    low['head'] = (-16, 8, 12)
    c = blend_keys([(0, a), (0.15, trip), (0.36, hit), (0.47, low), (0.80, gi), (1.2, q)], t)
    k = math.exp(-(((t - 0.42) / 0.10) ** 2))
    add(c, 'head', (shake(t, 16, 1) * 8 * k, shake(t, 13, 2) * 10 * k, 0))
    add(c, 'chest', (0, 0, shake(t, 12, 3) * 4 * k))
    return c


def rise(t):
    q = ik(quad_gallop(0))
    a = ik(run(0.0))
    up = mix(q, a, 0.5)
    up['hips'] = {'p': (0, -9, 6), 'r': (-30, 0, 0)}
    up['spine1'] = (-8, 0, 0)
    up['spine2'] = (-8, 0, 0)
    up['chest'] = (-4, 0, 0)
    up['head'] = (30, 0, -10)
    up['jaw'] = (-26, 0, 0)
    up['foot_L'] = {'at': (-6, 1.2, -6), 'rot': (0, 0, 0), 'pole': (-0.5, 0, -1)}
    up['foot_R'] = {'at': (6, 1.2, 10), 'rot': (-46, 0, 0), 'pole': (0.5, 0, -1)}
    for n, s in (('L', -1), ('R', 1)):
        up['hand_' + n] = {
            'wrist': (s * 17, 27, -26),
            'rot': H((s * 0.1, -0.8, -0.6), (0, -0.4, 0.9)),
            'pole': (s, 0.2, 0.6),
        }
    return blend_keys([(0, q), (0.38, up), (0.85, a)], t)


# attacks (upper body only, legs keep running)
UPPER = (
    [
        'spine1',
        'spine2',
        'chest',
        'heart',
        'neck1',
        'neck2',
        'head',
        'jaw',
        'cheek',
        'tongue1',
        'tongue2',
        'clav_L',
        'clav_R',
    ]
    + [p + n for n in 'LR' for p in ('arm_', 'forearm_', 'hand_', 'th_')]
    + ['th_Lb', 'th_Rb']
    + [f'f{i}_{n}{b}' for i in range(1, 5) for n in 'LR' for b in ('', 'b')]
)


def claw(t, side):
    s = 1 if side == 'R' else -1
    o = 'L' if side == 'R' else 'R'
    c = {}
    w = lambda *k: K(list(k))(t)
    yaw = w((0, 0), (0.26, -26), (0.32, -28), (0.44, 30), (0.56, 36), (0.90, 0)) * s
    pit = w((0, -4), (0.26, 8), (0.32, 8), (0.45, -20), (0.58, -22), (0.90, -4))
    c['spine1'] = (pit * 0.25, yaw * 0.25, 0)
    c['spine2'] = (pit * 0.35, yaw * 0.35, -yaw * 0.1)
    c['chest'] = (pit * 0.4, yaw * 0.4, -yaw * 0.2)
    c['neck1'] = (8 - pit * 0.3, -yaw * 0.3, 0)
    c['neck2'] = (8 - pit * 0.3, -yaw * 0.3, 0)
    c['head'] = (20 - pit * 0.5, -yaw * 0.4, w((0, 0), (0.3, 10), (0.46, -14), (0.9, 0)) * s)
    j = w((0, -6), (0.26, 2), (0.42, -30), (0.62, -18), (0.9, -6))
    c['jaw'] = (j, 0, 0)
    c['cheek'] = (j * 0.5, 0, 0)
    c['clav_' + side] = (
        0,
        w((0, 0), (0.28, -16), (0.46, 20), (0.9, 0)) * s,
        w((0, 0), (0.28, 24), (0.46, -6), (0.9, 0)) * s,
    )
    c['hand_' + side] = {
        'arm': (
            w((0, 20), (0.27, 150), (0.33, 154), (0.45, 52), (0.56, 12), (0.9, 20)),
            0,
            w((0, 5), (0.27, 34), (0.33, 32), (0.46, -30), (0.58, -38), (0.9, 5)),
        ),
        'elbow': w((0, 30), (0.27, 82), (0.33, 78), (0.44, 6), (0.6, 22), (0.9, 30)),
        'hand': (w((0, 0), (0.28, 34), (0.40, 10), (0.50, -26), (0.9, 0)), 0, 0),
        'twist': w((0, 0), (0.3, -20), (0.46, 24), (0.9, 0)),
    }
    c['fingers_' + side] = {
        'curl': w((0, 8), (0.28, -14), (0.42, 14), (0.56, 46), (0.9, 8)),
        'spread': w((0, 1), (0.3, 1.7), (0.6, 1.1), (0.9, 1)),
        'thumb': w((0, 0), (0.3, -10), (0.55, 24), (0.9, 0)),
    }
    c['hand_' + o] = {
        'arm': (w((0, 15), (0.3, 34), (0.48, -22), (0.9, 15)), 0, w((0, 6), (0.46, 26), (0.9, 6))),
        'elbow': w((0, 25), (0.3, 50), (0.5, 18), (0.9, 25)),
    }
    c['fingers_' + o] = {'curl': 14, 'spread': 1.3}
    return c


def bite(t):
    c = {}
    w = lambda *k: K(list(k))(t)
    p = w((0, 0), (0.24, 1), (0.30, 1), (0.42, -1), (0.70, -0.85), (0.95, 0))
    sh = ease(0.44, 0.48, t) * (1 - ease(0.72, 0.82, t)) * math.sin(2 * math.pi * 7.5 * t)
    c['spine1'] = (6 * p, 0, 0)
    c['spine2'] = (8 * p, 2 * sh, 0)
    c['chest'] = (10 * p, 5 * sh, 0)
    c['neck1'] = (4 + 20 * p, 7 * sh, 0)
    c['neck2'] = (6 + 16 * p, 9 * sh, 0)
    c['head'] = (22 + w((0, 0), (0.26, 6), (0.42, 18), (0.7, 8), (0.95, 0)), 13 * sh, 16 * sh)
    j = w((0, -4), (0.22, -22), (0.36, -44), (0.42, 10), (0.46, 13), (0.72, 9), (0.95, -4))
    c['jaw'] = (j, 0, 0)
    c['cheek'] = (j * 0.5, 0, 0)
    c['tongue1'] = (w((0, 0), (0.34, 10), (0.44, 0)), 0, 0)
    for n, s in (('L', -1), ('R', 1)):
        c['hand_' + n] = {
            'arm': (
                w((0, 15), (0.26, -18), (0.42, 62), (0.7, 48), (0.95, 15)),
                0,
                w((0, 5), (0.26, 30), (0.44, 2), (0.95, 5)),
            ),
            'elbow': w((0, 25), (0.26, 70), (0.42, 40), (0.95, 25)),
            'hand': (w((0, 0), (0.4, 24), (0.6, -20), (0.95, 0)), 0, 0),
        }
        c['fingers_' + n] = {'curl': w((0, 8), (0.36, -8), (0.5, 44), (0.75, 40), (0.95, 8)), 'spread': 1.3}
    return c


def quad_bite(t):
    c = {}
    w = lambda *k: K(list(k))(t)
    p = w((0, 0), (0.22, 1), (0.28, 1), (0.42, -1), (0.70, -0.8), (0.95, 0))
    sh = ease(0.44, 0.48, t) * (1 - ease(0.72, 0.82, t)) * math.sin(2 * math.pi * 7.5 * t)
    c['neck1'] = (26 + 17 * p, 7 * sh, 0)
    c['neck2'] = (27 + 14 * p, 9 * sh, 0)
    c['head'] = (19 + w((0, 0), (0.26, -4), (0.42, 16), (0.7, 8), (0.95, 0)), 13 * sh, 16 * sh)
    j = w((0, -8), (0.22, -24), (0.36, -46), (0.42, 10), (0.46, 13), (0.72, 9), (0.95, -8))
    c['jaw'] = (j, 0, 0)
    c['cheek'] = (j * 0.5, 0, 0)
    c['tongue1'] = (w((0, 0), (0.34, 10), (0.44, 0)), 0, 0)
    return c


def smash(t):
    c = {}
    w = lambda *k: K(list(k))(t)
    p = w((0, 0), (0.22, 1), (0.28, 1), (0.40, -1), (0.52, -0.9), (0.8, 0))
    c['spine1'] = (7 * p, 0, 0)
    c['spine2'] = (9 * p, 0, 0)
    c['chest'] = (12 * p, 0, 0)
    c['neck1'] = (6 + 4 * p, 0, 0)
    c['neck2'] = (6 + 2 * p, 0, 0)
    c['head'] = (18 - 8 * p, 0, 8 * shake(t, 9, 1))
    j = w((0, -6), (0.25, -14), (0.4, -32), (0.8, -6))
    c['jaw'] = (j, 0, 0)
    c['cheek'] = (j * 0.5, 0, 0)
    c['clav_L'] = (0, 0, -20 * max(p, 0))
    c['clav_R'] = (0, 0, 20 * max(p, 0))
    for n, k in (('L', 0), ('R', 0.03)):
        f = K([(0, 15), (0.22 + k, 142), (0.28 + k, 146), (0.40 + k, 48), (0.54 + k, 26), (0.8, 15)])
        c['hand_' + n] = {
            'arm': (f(t), 0, w((0, 5), (0.25, 18), (0.4, -8), (0.8, 5))),
            'elbow': w((0, 25), (0.24, 72), (0.4, 12), (0.8, 25)),
            'hand': (w((0, 0), (0.25, 30), (0.42, -16), (0.8, 0)), 0, 0),
        }
        c['fingers_' + n] = {'curl': w((0, 8), (0.25, 0), (0.42, 34), (0.8, 8)), 'spread': 1.3}
    return c


def pounce(t):
    g = ik(quad_idle(0))
    lo = mix(g, g, 0)
    lo['hips'] = {'p': (0, -14, 14), 'r': (-40, 0, 0)}
    lo['neck1'] = (16, 0, 0)
    lo['neck2'] = (16, 0, 0)
    lo['head'] = (20, 0, 0)
    lo['jaw'] = (4, 0, 0)
    air = mix(g, g, 0)
    air['hips'] = {'p': (0, 6, 4), 'r': (-24, 0, 0)}
    air['spine1'] = (4, 0, 0)
    air['spine2'] = (5, 0, 0)
    air['chest'] = (8, 0, 0)
    air['neck1'] = (10, 0, 0)
    air['neck2'] = (10, 0, 0)
    air['head'] = (22, 0, 0)
    air['jaw'] = (-40, 0, 0)
    air['cheek'] = (-20, 0, 0)
    for n, s in (('L', -1), ('R', 1)):
        air['hand_' + n] = {
            'wrist': (s * 17, 66, -30),
            'rot': H((s * 0.2, 0.7, -0.7), (0, -0.6, -0.8)),
            'pole': (s, 0.2, 0.5),
        }
        air['fingers_' + n] = {'flat': (14, -22), 'spread': 1.7, 'thumb': -12}
        air['foot_' + n] = {'at': (s * 6, 11, 24), 'rot': (-80, 0, 0), 'pole': (s * 0.4, 0, -1)}
    hit = mix(g, g, 0)
    hit['hips'] = {'p': (0, -3, 6), 'r': (-54, 0, 0)}
    hit['jaw'] = (-30, 0, 0)
    hit['cheek'] = (-15, 0, 0)
    hit['head'] = (6, 0, 0)
    for n, s in (('L', -1), ('R', 1)):
        hit['hand_' + n] = {
            'wrist': (s * 9, 14, -40),
            'rot': H((0, -0.7, -0.6), (0, -0.6, 0.8)),
            'pole': (s, 0.5, 0.3),
        }
        hit['fingers_' + n] = {'flat': (-20, -44), 'spread': 1.4, 'thumb': 14}
        hit['foot_' + n] = {'at': (s * 7, 3, 12), 'rot': (-40, 0, 0), 'pole': (s * 0.6, 0.1, -1)}
    return blend_keys([(0, g), (0.20, lo), (0.26, lo), (0.46, air), (0.62, hit), (1.0, g)], t)


def hurt(t):
    a = math.exp(-t / 0.13) * (1 - math.exp(-t / 0.02)) * 1.25 * (1 - ease(0.35, 0.45, t))
    return {
        'spine2': (4 * a, -3 * a, 2 * a),
        'chest': (6 * a, -6 * a, 4 * a),
        'neck1': (-5 * a, 6 * a, 0),
        'neck2': (-5 * a, 8 * a, 4 * a),
        'head': (12 * a, 12 * a, -16 * a),
        'jaw': (-16 * a, 0, 0),
        'cheek': (-8 * a, 0, 0),
        'clav_L': (0, 0, -8 * a),
        'clav_R': (0, 0, 8 * a),
    }


# endings
def _kneel(c, spread=6.5, z=0.0):
    for n, s in (('L', -1), ('R', 1)):
        c['foot_' + n] = {
            'at': (s * spread, 1.4, 21 + z),
            'rot': (-86, -4, 0),
            'toe': 60,
            'pole': (s * 0.25, -0.25, -1),
        }
    return c


def death(t):
    st = ik(idle(0))
    k1 = mix(st, st, 0)
    k1['hips'] = {'p': (1, -2, 4), 'r': (12, 8, 5)}
    k1['spine1'] = (8, 0, 0)
    k1['spine2'] = (10, 0, 0)
    k1['chest'] = (15, 8, 0)
    k1['neck1'] = (18, 0, 0)
    k1['neck2'] = (14, 0, 0)
    k1['head'] = (30, 0, -14)
    k1['jaw'] = (-38, 0, 0)
    k1['cheek'] = (-19, 0, 0)
    for n, s in (('L', -1), ('R', 1)):
        k1['hand_' + n] = {
            'wrist': (s * 27, 48, 4),
            'rot': H((s * 0.6, 0.1, -0.5), (0, -0.8, -0.4)),
            'pole': (s * 0.4, -0.5, 1),
        }
        k1['fingers_' + n] = {'flat': (10, -24), 'spread': 1.7, 'thumb': -10}
    k1['foot_R'] = {'at': (9.5, 1.2, 13), 'rot': (-18, 6, 0), 'pole': (0.4, 0, -1)}
    kn = _kneel(mix(st, st, 0))
    kn['hips'] = {'p': (0, -17.5, 1), 'r': (-6, 0, -3)}
    kn['spine1'] = (-6, 0, 0)
    kn['spine2'] = (-6, 0, 3)
    kn['chest'] = (-8, 0, 4)
    kn['neck1'] = (-8, 0, 0)
    kn['neck2'] = (-6, 0, 0)
    kn['head'] = (-10, 0, 12)
    kn['jaw'] = (-12, 0, 0)
    kn['hand_L'] = {'wrist': (-6, 36, -20), 'rot': H((0.5, -0.2, 0.2), (0.2, 0, 1)), 'pole': (-1, -0.2, 0.3)}
    kn['hand_R'] = {'wrist': (17, 14, -8), 'rot': H((0.1, -1, -0.2), (-0.3, 0, 1)), 'pole': (1, 0, 0.6)}
    rc = mix(kn, kn, 0)
    rc['hips'] = {'p': (0, -18.0, 0), 'r': (-26, 6, 0)}
    rc['chest'] = (-4, 10, 0)
    rc['neck1'] = (16, 0, 0)
    rc['neck2'] = (16, 0, 0)
    rc['head'] = (34, 0, -8)
    rc['jaw'] = (-30, 0, 0)
    rc['cheek'] = (-15, 0, 0)
    rc['hand_R'] = {'wrist': (13, 38, -44), 'rot': H((0, 0.1, -1), (0, -1, 0)), 'pole': (1, -0.4, 0.3)}
    rc['fingers_R'] = {'flat': (6, -20), 'spread': 1.6, 'thumb': -8}
    rc['hand_L'] = {'wrist': (-15, 5, -22), 'rot': H((-0.1, -0.25, -1), (0, -1, 0.2)), 'pole': (-1, 0.5, 0.5)}
    rc['fingers_L'] = {'flat': (20, -10), 'spread': 1.5}
    dn = mix(rc, rc, 0)
    dn['hips'] = {'p': (0, -30.0, 6), 'r': (-70, 4, 9)}
    dn['spine1'] = (-5, 0, 0)
    dn['spine2'] = (-2, 0, 0)
    dn['chest'] = (6, 6, 5)
    dn['neck1'] = (20, 6, 0)
    dn['neck2'] = (18, 6, 0)
    dn['head'] = (18, 18, 40)
    dn['jaw'] = (-8, 0, 0)
    dn['cheek'] = (-4, 0, 0)
    dn['tongue1'] = (-8, 10, 0)
    dn['tongue2'] = (-14, 16, 0)
    dn['hand_R'] = {'wrist': (15, 3.4, -52), 'rot': H((0.05, -0.16, -1), (0, -1, 0.1)), 'pole': (1, 0.5, 0.1)}
    dn['hand_L'] = {
        'wrist': (-25, 3.2, -22),
        'rot': H((-0.75, -0.12, -0.6), (0, -1, 0.1)),
        'pole': (-0.4, 0.9, 0.5),
    }
    dn['fingers_R'] = {'flat': (4, -20), 'spread': 1.4, 'thumb': 0}
    dn['fingers_L'] = {'flat': (2, -26), 'spread': 1.3, 'thumb': 4}
    dn['foot_L'] = {'at': (-8, 2.0, 40), 'rot': (-88, -10, 0), 'toe': 20, 'pole': (-0.5, -0.6, -0.5)}
    dn['foot_R'] = {'at': (9, 2.0, 36), 'rot': (-88, 12, 0), 'toe': 24, 'pole': (0.8, -0.3, -0.6)}
    bo = mix(dn, dn, 0)
    bo['hips'] = {'p': (0, -29.0, 6), 'r': (-68, 4, 8)}
    bo['head'] = (24, 18, 38)
    bo['chest'] = (9, 6, 5)
    c = blend_keys(
        [
            (0, st),
            (0.34, k1),
            (0.62, k1),
            (1.12, kn),
            (1.45, kn),
            (1.95, rc),
            (2.15, rc),
            (2.62, dn),
            (2.72, bo),
            (2.86, dn),
        ],
        t,
    )
    a = ease(0.2, 0.35, t) * (1 - ease(0.6, 0.9, t))
    add(c, 'head', (6 * shake(t, 14, 1) * a, 8 * shake(t, 11, 2) * a, 0))
    add(c, 'jaw', (5 * shake(t, 18, 3) * a, 0, 0))
    q = math.exp(-(((t - 3.35) / 0.06) ** 2)) + 0.6 * math.exp(-(((t - 3.55) / 0.05) ** 2))
    f = dict(c['fingers_R'])
    f['flat'] = (f['flat'][0] - 26 * q, f['flat'][1] - 34 * q)
    c['fingers_R'] = f
    add(c, 'head', (4 * q, 0, 0))
    add(c, 'jaw', (-8 * q, 0, 0))
    return c


def dawn(t):
    st = ik(idle(0))
    sh = mix(st, st, 0)
    sh['hips'] = {'p': (-1, -5, 5), 'r': (-4, 12, 4)}
    sh['spine1'] = (-4, 4, 3)
    sh['spine2'] = (-6, 5, 3)
    sh['chest'] = (-8, 8, 4)
    sh['neck1'] = (-6, 10, 0)
    sh['neck2'] = (-4, 10, 0)
    sh['head'] = (-8, 18, 14)
    sh['jaw'] = (-20, 0, 0)
    sh['cheek'] = (-10, 0, 0)
    sh['hand_R'] = {'wrist': (6, 66, -28), 'rot': H((-0.85, 0.45, 0.1), (0.1, 0, 1)), 'pole': (1, -0.5, 0.1)}
    sh['fingers_R'] = {'flat': (6, -18), 'spread': 1.5, 'thumb': 0}
    sh['hand_L'] = {'wrist': (-9, 41, -20), 'rot': H((0.7, -0.3, 0), (0.1, 0.1, 1)), 'pole': (-1, -0.2, 0.3)}
    fo = mix(st, st, 0)
    fo['hips'] = {'p': (0, -20, 7), 'r': (-26, 0, 0)}
    fo['spine1'] = (-8, 0, 0)
    fo['spine2'] = (-9, 0, 0)
    fo['chest'] = (-10, 0, 0)
    fo['neck1'] = (-14, 0, 0)
    fo['neck2'] = (-10, 0, 0)
    fo['head'] = (-16, 0, 0)
    fo['jaw'] = (10, 0, 0)
    fo['cheek'] = (5, 0, 0)
    for n, s in (('L', -1), ('R', 1)):
        fo['hand_' + n] = {
            'wrist': (-s * 3, 20, -22),
            'rot': H((-s * 0.6, -0.7, 0.1), (-s * 0.2, 0, 1)),
            'pole': (s, 0.1, -0.3),
        }
        fo['fingers_' + n] = {'flat': (-26, -44), 'spread': 0.8, 'thumb': 14}
        fo['foot_' + n] = {'at': (s * 5.5, 1.2, 4), 'rot': (-14, 4, 0), 'pole': (s * 0.45, 0, -1)}
    c = blend_keys([(0, st), (0.40, sh), (1.0, sh), (1.75, fo), (3.4, fo)], t)
    a = ease(0.3, 0.45, t) * (1 - ease(1.1, 1.6, t))
    add(c, 'head', (4 * shake(t, 13, 1) * a, 5 * shake(t, 10, 2) * a, 0))
    add(c, 'chest', (2 * shake(t, 11, 3) * a, 0, 0))
    k = ease(1.65, 3.4, t)
    tw = 1 - ease(2.6, 3.3, t)
    c['root'] = {
        'p': (
            0.5 * shake(t, 12, 5) * ease(1.7, 1.9, t) * tw,
            -74 * k**1.35,
            0.5 * shake(t, 12, 6) * ease(1.7, 1.9, t) * tw,
        ),
        'r': (0, 14 * k, 0),
        's': (1 - 0.12 * k, 1, 1 - 0.12 * k),
    }
    return c


def feed(t):
    T = 2.8
    u = t / T
    c = {}
    p = K([(0, 0), (0.35, -1), (0.80, -1), (1.05, 0.9), (1.45, 1), (1.9, 0.7), (2.8, 0)], T)(t)
    tw = ease(0.40, 0.5, t) * (1 - ease(0.85, 1.0, t)) * math.sin(2 * math.pi * 4.6 * t)
    ch = ease(1.3, 1.45, t) * (1 - ease(2.5, 2.75, t))
    c['hips'] = {'p': (0, -17 + 1.5 * p, 13), 'r': (-34 + 5 * p, 0, 0)}
    c['spine1'] = (-7 + 3 * p, 0, 0)
    c['spine2'] = (-7 + 4 * p, 0, 0)
    c['chest'] = (-6 + 6 * p, 5 * tw, 0)
    c['neck1'] = (13 + 9 * p, 8 * tw, 0)
    c['neck2'] = (15 + 8 * p, 9 * tw, 0)
    c['head'] = (22 + 10 * p, 14 * tw + 4 * S(u, 1, 0.1) * ch, 20 * tw + 5 * S(u, 1, 0.4) * ch)
    j = (
        K([(0, -10), (0.26, -30), (0.38, 6), (1.0, 8), (1.3, 4)], None)(min(t, 1.3))
        if t < 1.3
        else 4 - 15 * max(0, math.sin(2 * math.pi * 3.0 * (t - 1.3))) * ch - 14 * ease(2.5, 2.8, t)
    )
    c['jaw'] = (j, 0, 0)
    c['cheek'] = (j * 0.5, 0, 0)
    paw(c, 'L', -33, 0, 40, 11, pole=(-1, 0.5, 0.5))
    paw(c, 'R', -31, max(0, 1.6 * p), 30, 10, pole=(1, 0.5, 0.5))
    c['foot_L'] = {'at': (-8.5, 1.2, 3), 'rot': (-4, 8, 0), 'pole': (-0.7, 0.1, -1)}
    c['foot_R'] = {'at': (8.5, 1.2, 9), 'rot': (-20, 8, 0), 'pole': (0.7, 0.1, -1)}
    return breathe(c, t, 1 / 1.4, 0.8)


NECK = ['neck1', 'neck2', 'head', 'jaw', 'cheek', 'tongue1', 'tongue2']
ADD = ['spine2', 'chest', 'neck1', 'neck2', 'head', 'jaw', 'cheek', 'tongue1', 'tongue2', 'clav_L', 'clav_R']


def clips():
    C = Clip
    return [
        C('idle', 6.0, idle, True),
        C('look_around', 4.2, look_around),
        C(
            'walk',
            WALK_T,
            walk,
            True,
            events=[(0.06, 'step_heavy'), (WALK_T * 0.53, 'step_drag'), (WALK_T * 0.62, 'step_soft')],
            stride=WALK_S,
        ),
        C(
            'run',
            RUN_T,
            run,
            True,
            events=[(0.02, 'step_run'), (RUN_T * 0.5 + 0.02, 'step_run')],
            stride=RUN_S,
        ),
        C(
            'quad_gallop',
            QUAD_T,
            quad_gallop,
            True,
            events=[
                (0.01, 'step_quad'),
                (QUAD_T * 0.12, 'step_quad'),
                (QUAD_T * 0.45, 'step_quad'),
                (QUAD_T * 0.57, 'step_quad'),
            ],
            stride=QUAD_S,
        ),
        C(
            'quad_creep',
            CREEP_T,
            quad_creep,
            True,
            events=[
                (0.02, 'step_soft'),
                (CREEP_T * 0.28, 'step_claw'),
                (CREEP_T * 0.52, 'step_soft'),
                (CREEP_T * 0.78, 'step_claw'),
            ],
            stride=CREEP_S,
        ),
        C('quad_idle', 3.2, quad_idle, True),
        C('peek_high', 7.0, lambda t: peek(t, 0), True),
        C('peek_low', 7.0, lambda t: peek(t, 1), True),
        C('peek_ground', 7.0, peek_ground, True),
        C('hide_high', 4.0, lambda t: hide(t, 0), True),
        C('hide_low', 4.0, lambda t: hide(t, 1), True),
        C('cry', 3.4, cry, bones=ADD, additive=True),
        C('scream', 2.7, scream, events=[(0.68, 'scream')]),
        C('stumble', 1.2, stumble, events=[(0.15, 'trip'), (0.38, 'crash')]),
        C('rise', 0.85, rise),
        C('claw_right', 0.9, lambda t: claw(t, 'R'), bones=UPPER, events=[(0.42, 'hit')]),
        C('claw_left', 0.9, lambda t: claw(t, 'L'), bones=UPPER, events=[(0.42, 'hit')]),
        C('bite', 0.95, bite, bones=UPPER, events=[(0.42, 'hit')]),
        C('quad_bite', 0.95, quad_bite, bones=NECK, events=[(0.42, 'hit')]),
        C('smash', 0.8, smash, bones=UPPER, events=[(0.40, 'hit')]),
        C('pounce', 1.0, pounce, events=[(0.58, 'hit')]),
        C('hurt', 0.45, hurt, bones=ADD, additive=True),
        C('death', 3.9, death, events=[(1.1, 'knee'), (2.6, 'fall')]),
        C('dawn', 3.4, dawn, events=[(1.7, 'sink')]),
        C('feed', 2.8, feed, True, events=[(0.38, 'bite'), (1.0, 'rip')]),
    ]
