"""Animation authoring: spline channels, a control rig with IK, baking to sparse keyframes, exporters."""

import math, numpy as np
from . import kit
from .kit import rot, euler, norm


# channels
class K:
    """Keyframed channel. K([(t, value), ...]) with cubic easing through the keys; loop=True closes the cycle over `period`."""

    def __init__(s, keys, period=None, tension=0.0):
        s.t = np.array([k[0] for k in keys], float)
        s.v = np.array([np.atleast_1d(np.array(k[1], float)) for k in keys])
        s.p = period
        s.c = 1 - tension
        if period:
            s.t = np.concatenate([s.t - period, s.t, s.t + period])
            s.v = np.concatenate([s.v] * 3)
        n = len(s.t)
        d = np.zeros_like(s.v)
        for i in range(n):
            a, b = max(i - 1, 0), min(i + 1, n - 1)
            if b == a or (not period and i in (0, n - 1)):
                continue
            sl = (s.v[b] - s.v[a]) / (s.t[b] - s.t[a])
            l = (s.v[i] - s.v[a]) / max(s.t[i] - s.t[a], 1e-9)
            r = (s.v[b] - s.v[i]) / max(s.t[b] - s.t[i], 1e-9)
            lim = 3 * np.minimum(np.abs(l), np.abs(r))
            d[i] = np.where(l * r <= 0, 0, np.clip(sl, -lim, lim)) * s.c  # monotone: no overshoot
        s.d = d

    def __call__(s, t):
        if s.p:
            t = t % s.p
        t = min(max(t, s.t[0]), s.t[-1])
        i = int(np.searchsorted(s.t, t, 'right')) - 1
        i = min(max(i, 0), len(s.t) - 2)
        h = s.t[i + 1] - s.t[i]
        u = (t - s.t[i]) / h
        u2, u3 = u * u, u * u * u
        r = (
            (2 * u3 - 3 * u2 + 1) * s.v[i]
            + (u3 - 2 * u2 + u) * h * s.d[i]
            + (-2 * u3 + 3 * u2) * s.v[i + 1]
            + (u3 - u2) * h * s.d[i + 1]
        )
        return float(r[0]) if len(r) == 1 else r


def S(u, a=1.0, ph=0.0, n=1):
    return a * math.sin(2 * math.pi * (n * u + ph))


def ease(a, b, x):
    x = min(max((x - a) / (b - a), 0), 1)
    return x * x * (3 - 2 * x)


def shake(t, f, seed=0):
    x = t * f
    i = math.floor(x)
    g = x - i
    g = g * g * (3 - 2 * g)
    h = lambda n: (math.sin((n + seed * 57.31) * 127.1 + seed * 311.7) * 43758.5453) % 1 * 2 - 1
    return h(i) * (1 - g) + h(i + 1) * g


def loop_shake(u, n, seed=0):
    x = (u % 1) * n
    i = math.floor(x)
    g = x - i
    g = g * g * (3 - 2 * g)
    h = lambda k: (math.sin(((k % n) + seed * 57.31) * 127.1 + seed * 311.7) * 43758.5453) % 1 * 2 - 1
    return h(i) * (1 - g) + h(i + 1) * g


# rig
class Rig:
    FK = (
        'spine1',
        'spine2',
        'chest',
        'neck1',
        'neck2',
        'head',
        'jaw',
        'cheek',
        'tongue1',
        'tongue2',
        'antler_L',
        'antler_R',
        'heart',
    )

    def __init__(s, m):
        s.m = m
        s.rest = m.matrices()
        s.R0 = {n: rot(*m.bones[n].rot) for n in m.order}
        s.rest_foot = {n: s.rest['foot_' + n][:3, :3].copy() for n in 'LR'}
        s.ball = {}
        s.knuck = {}
        for n in 'LR':
            f = m.bones['foot_' + n].pivot
            s.ball[n] = m.bones['toes_' + n].pivot - f
            h = m.bones['hand_' + n].pivot
            s.knuck[n] = np.array([0, -5.8, 0.0])
        s.rest_ball = {n: (s.rest['foot_' + n] @ np.append(m.bones['toes_' + n].pivot, 1))[:3] for n in 'LR'}
        s.rest_hand = {n: s.rest['hand_' + n][:3, :3].copy() for n in 'LR'}
        s.rest_wrist = {n: (s.rest['hand_' + n] @ np.append(m.bones['hand_' + n].pivot, 1))[:3] for n in 'LR'}

    def solve(s, c):
        """c: control values. Returns bone -> dict(R=local rotation matrix, p=offset, s=scale)."""
        m = s.m
        out = {}
        W = {}

        def world(n):
            b = m.bones[n]
            o = out.get(n, {})
            L = kit.mat4(o.get('R', s.R0[n]), b.pivot + np.asarray(o.get('p', (0, 0, 0)), float))
            if 's' in o:
                L = L @ np.diag([*np.broadcast_to(np.asarray(o['s'], float), 3), 1.0])
            L = L @ kit.mat4(t=-b.pivot)
            W[n] = W[b.parent] @ L if b.parent else L
            return W[n]

        for n in ('root', 'hips'):
            o = {}
            if n in c:
                v = c[n]
                o['R'] = rot(*v.get('r', (0, 0, 0))) @ s.R0[n]
                o['p'] = np.asarray(v.get('p', (0, 0, 0)), float)
                if 's' in v:
                    o['s'] = v['s']
            out[n] = o
            world(n)
        for n in s.FK:
            v = c.get(n)
            if v is not None:
                if isinstance(v, dict) and 'aim' in v:
                    out[n] = {
                        'R': W[m.bones[n].parent][:3, :3].T @ rot(*v['aim']) @ s.rest[n][:3, :3]
                    }  # orientation in the world, whatever the body does
                elif isinstance(v, dict):
                    out[n] = {
                        'R': rot(*v.get('r', (0, 0, 0))) @ s.R0[n],
                        **{k: v[k] for k in ('p', 's') if k in v},
                    }
                else:
                    out[n] = {'R': rot(*v) @ s.R0[n]}
            world(n)
        for sd, n in ((1, 'R'), (-1, 'L')):
            v = c.get('clav_' + n)
            out['clav_' + n] = {'R': rot(*v) @ s.R0['clav_' + n]} if v is not None else {}
            world('clav_' + n)
            # arm: either IK (knuckle or wrist target) or swinging relative to the chest
            a = c.get('hand_' + n, {})
            if 'at' in a or 'wrist' in a:
                H = rot(*a['rot']) if 'rot' in a else s.rest_hand[n]
                if a.get('chest'):
                    H = W['chest'][:3, :3] @ s.rest['chest'][:3, :3].T @ H
                w = (
                    np.asarray(a['wrist'], float)
                    if 'wrist' in a
                    else np.asarray(a['at'], float) - H @ s.knuck[n]
                )
                if a.get('chest'):
                    w = (W['chest'] @ np.linalg.inv(s.rest['chest']) @ np.append(w, 1))[:3]
                u, l, lw = kit.two_bone(
                    m,
                    W['clav_' + n],
                    'arm_' + n,
                    'forearm_' + n,
                    'hand_' + n,
                    w,
                    a.get('pole', (sd * 0.75, 0, 0.8)),
                )
                out['arm_' + n] = {'R': u}
                tw = a.get('twist', 0)
                out['forearm_' + n] = {'R': l @ rot(0, tw, 0)}
                out['hand_' + n] = {'R': rot(0, tw, 0).T @ lw.T @ H}
            else:
                sw = list(a.get('arm', (0, 0, 0)))
                sw[0] -= a.get('grav', 0) * sum(
                    (c.get(b, {}).get('r', (0, 0, 0)) if isinstance(c.get(b), dict) else c.get(b, (0, 0, 0)))[
                        0
                    ]
                    for b in ('hips', 'spine1', 'spine2', 'chest')
                )
                fl = a.get('elbow', 0)
                tw = a.get('twist', 0)
                hd = a.get('hand', (0, 0, 0))
                out['arm_' + n] = {'R': rot(sw[0], sw[1] * sd, sw[2] * sd) @ s.R0['arm_' + n]}
                e = m.bones['forearm_' + n].rot
                out['forearm_' + n] = {'R': rot(e[0] + fl, e[1], e[2]) @ rot(0, tw * sd, 0)}
                out['hand_' + n] = {'R': s.R0['hand_' + n] @ rot(hd[0], hd[1] * sd, hd[2] * sd)}
            for b in ('arm_', 'forearm_', 'hand_'):
                world(b + n)
            f = c.get('fingers_' + n, {})
            cu = np.broadcast_to(np.asarray(f.get('curl', 0), float), 4)
            sp = f.get('spread', 1.0)
            c2 = np.broadcast_to(np.asarray(f.get('tip', cu * 1.1), float), 4)
            fx = f.get('flat')
            for i in range(4):
                k = f'f{i+1}_{n}'
                r0 = m.bones[k].rot
                r1 = m.bones[k + 'b'].rot
                if fx is not None:
                    out[k] = {'R': rot(fx[0] + (-4, 3, 0, -5)[i], 0, r0[2] * sp)}
                    out[k + 'b'] = {'R': rot(fx[1] + (-3, 2, 0, -4)[i], 0, r1[2] * sp)}
                else:
                    out[k] = {'R': rot(r0[0] - cu[i], r0[1], r0[2] * sp)}
                    out[k + 'b'] = {'R': rot(r1[0] - c2[i], r1[1], r1[2] * sp)}
            t = f.get('thumb', 0)
            r0 = m.bones['th_' + n].rot
            r1 = m.bones['th_' + n + 'b'].rot
            out['th_' + n] = {'R': rot(r0[0] - t * 0.4, 0, r0[2] + sd * t * 0.8)}
            out['th_' + n + 'b'] = {'R': rot(r1[0] - t * 0.5, 0, r1[2] + sd * t * 0.3)}
            # leg: target is the ball of the foot, pitch lifts the heel around it
            g = c.get('foot_' + n, {})
            b0 = s.rest_ball[n]
            bp = np.asarray(g.get('at', b0), float)
            r = g.get('rot', (0, 0, 0))
            F = rot(0, s_yaw(s.rest_foot[n]) + r[1] * sd, 0) @ rot(r[0], 0, r[2] * sd)
            ank = bp - F @ s.ball[n]
            u, l, lw = kit.two_bone(
                m,
                W['hips'],
                'thigh_' + n,
                'shin_' + n,
                'foot_' + n,
                ank,
                g.get('pole', (sd * 0.38, 0, -1)),
                True,
            )
            out['thigh_' + n] = {'R': u}
            out['shin_' + n] = {'R': l}
            world('thigh_' + n)
            sw = world('shin_' + n)
            out['foot_' + n] = {'R': lw.T @ F}
            out['toes_' + n] = {'R': rot(g.get('toe', max(-r[0], 0) if r[0] < 0 else 0), 0, 0)}
            world('foot_' + n)
        for b, v in c.get('extra', {}).items():
            out[b] = {'R': rot(*v) @ s.R0[b]}
        return out


def s_yaw(R):
    return math.degrees(math.atan2(R[0, 2], R[2, 2]))


# clips
def unwrap(e, prev):
    if prev is None:
        return e
    best = None
    for c in (e, np.array([e[0] + 180, 180 - e[1], e[2] + 180])):
        c = prev + ((c - prev + 180) % 360 - 180)
        d = np.abs(c - prev).sum()
        if best is None or d < best[0]:
            best = (d, c)
    return best[1]


class Clip:
    def __init__(s, name, length, fn, loop=False, fps=30, events=(), bones=None, stride=None, additive=False):
        s.name, s.length, s.fn, s.loop, s.fps, s.events, s.bones, s.stride, s.additive = (
            name,
            length,
            fn,
            loop,
            fps,
            list(events),
            bones,
            stride,
            additive,
        )

    def bake(s, rig, tol=0.12, ptol=0.02):
        m = rig.m
        n = max(2, int(round(s.length * s.fps)))
        ts = [s.length * i / n for i in range(n + 1)]
        s.ts = ts
        raw = {}
        s.poses = []
        prev = {}
        for i, t in enumerate(ts):
            o = rig.solve(s.fn(t % s.length if s.loop and i == n else t))
            P = {}
            for b in m.order:
                v = o.get(b, {})
                if s.bones and b not in s.bones:
                    continue
                e = unwrap(euler(v['R']) if 'R' in v else m.bones[b].rot.copy(), prev.get(b, m.bones[b].rot))
                prev[b] = e
                P[b] = {
                    'r': e - m.bones[b].rot,
                    'p': np.asarray(v.get('p', (0, 0, 0)), float),
                    's': np.broadcast_to(np.asarray(v.get('s', 1), float), 3),
                }
            s.poses.append(P)
        s.tracks = {}
        for b in m.order:
            if b not in s.poses[0]:
                continue
            tr = {}
            for ch, tl, d0 in (('r', tol, 0), ('p', ptol, 0), ('s', 0.002, 1)):
                v = np.array([p[b][ch] for p in s.poses])
                if np.abs(v - d0).max() < tl:
                    continue
                keep = reduce_keys(np.array(ts), v, tl)
                tr[ch] = [(ts[k], v[k]) for k in keep]
            if tr:
                s.tracks[b] = tr
        return s

    def pose_at(s, t):
        """Linear interpolation of the baked frames, like the game does."""
        x = (t % s.length if s.loop else min(max(t, 0), s.length)) / s.length * (len(s.poses) - 1)
        i = min(int(x), len(s.poses) - 2)
        f = x - i
        A, B = s.poses[i], s.poses[i + 1]
        return {b: {c: A[b][c] * (1 - f) + B[b][c] * f for c in 'rps'} for b in A}

    # Bedrock animation json; x and y signs are flipped on export
    def bedrock(s):
        R = lambda v: [round(float(x), 3) + 0.0 for x in v]
        o = {'animation_length': round(s.length, 4)}
        if s.loop:
            o = {'loop': True, **o}
        elif s.name in ('death',):
            o = {'loop': 'hold_on_last_frame', **o}
        B = {}
        for b, tr in s.tracks.items():
            q = {}
            for ch, nm in (('r', 'rotation'), ('p', 'position'), ('s', 'scale')):
                if ch not in tr:
                    continue
                f = (
                    (lambda v: (-v[0], -v[1], v[2]))
                    if ch == 'r'
                    else (lambda v: (-v[0], v[1], v[2])) if ch == 'p' else (lambda v: v)
                )
                q[nm] = {('%.4f' % t).rstrip('0').rstrip('.') if t else '0.0': R(f(v)) for t, v in tr[ch]}
            B[b] = q
        o['bones'] = B
        if s.events:
            o['timeline'] = {('%.4f' % t).rstrip('0').rstrip('.') if t else '0.0': [e] for t, e in s.events}
        return o

    def bbmodel(s, m, uid):
        an = {}
        for b, tr in s.tracks.items():
            kf = []
            for ch, nm in (('r', 'rotation'), ('p', 'position'), ('s', 'scale')):
                for t, v in tr.get(ch, ()):
                    v = (-v[0], -v[1], v[2]) if ch == 'r' else (-v[0], v[1], v[2]) if ch == 'p' else v
                    kf.append(
                        {
                            'channel': nm,
                            'data_points': [
                                {
                                    'x': str(round(float(v[0]), 3)),
                                    'y': str(round(float(v[1]), 3)),
                                    'z': str(round(float(v[2]), 3)),
                                }
                            ],
                            'uuid': uid('k', s.name, b, ch, t),
                            'time': round(t, 4),
                            'color': -1,
                            'interpolation': 'linear',
                        }
                    )
            an[uid('b', b)] = {'name': b, 'type': 'bone', 'keyframes': kf}
        return {
            'uuid': uid('a', s.name),
            'name': 'animation.%s.%s' % (m.name, s.name),
            'loop': 'loop' if s.loop else 'hold' if s.name == 'death' else 'once',
            'override': False,
            'length': round(s.length, 4),
            'snapping': 30,
            'selected': False,
            'anim_time_update': '',
            'blend_weight': '',
            'start_delay': '',
            'loop_delay': '',
            'animators': an,
        }


def reduce_keys(t, v, tol):
    keep = {0, len(t) - 1}
    st = [(0, len(t) - 1)]
    while st:
        a, b = st.pop()
        if b - a < 2:
            continue
        u = ((t[a + 1 : b] - t[a]) / (t[b] - t[a]))[:, None]
        e = np.abs(v[a + 1 : b] - (v[a] * (1 - u) + v[b] * u)).max(1)
        k = int(e.argmax())
        if e[k] > tol:
            keep.add(a + 1 + k)
            st += [(a, a + 1 + k), (a + 1 + k, b)]
    return sorted(keep)
