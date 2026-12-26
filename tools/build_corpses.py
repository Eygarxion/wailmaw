#!/usr/bin/env python3
"""Torn pets. The hide is cut out of the vanilla boxes texel by texel (so every coat variant works), wounds, ribs and guts are our own."""

import json, math, os, random, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from PIL import Image
from kit import kit, paint
from kit.kit import Model, Cube, rot, align_y, norm, FACES
import wailmaw_model as W

RES = os.path.join(os.path.dirname(HERE), 'src/main/resources/assets/wailmaw')
paint.PAL['gut'] = np.array(
    [
        (40, 12, 12),
        (78, 28, 27),
        (116, 52, 47),
        (150, 80, 70),
        (178, 108, 94),
        (201, 137, 120),
        (222, 170, 152),
    ],
    float,
)
paint.PAL['liver'] = np.array(
    [(14, 2, 4), (32, 4, 7), (54, 8, 11), (78, 13, 15), (104, 22, 21), (134, 40, 34), (176, 84, 72)], float
)
paint.PAL['tongue'] = np.array(
    [
        (50, 14, 16),
        (92, 32, 34),
        (134, 58, 58),
        (166, 84, 82),
        (190, 108, 104),
        (208, 132, 126),
        (224, 158, 150),
    ],
    float,
)
LIE = rot(0, 0, -90)  # left side up, belly towards -X


def greedy(mask):
    """Covers the true cells with few rectangles (i0, j0, i1, j1)."""
    m = mask.copy()
    out = []
    H, Wd = m.shape
    for j in range(H):
        for i in range(Wd):
            if not m[j, i]:
                continue
            w = 1
            while i + w < Wd and m[j, i + w]:
                w += 1
            h = 1
            while j + h < H and m[j + h, i : i + w].all():
                h += 1
            m[j : j + h, i : i + w] = False
            out.append((i, j, i + w, j + h))
    return out


class V:
    def __init__(s, u, v, lo, size, off=(0, 0, 0), r=(0, 0, 0), mirror=False, crop=None):
        s.u, s.v, s.size, s.mirror, s.crop = u, v, np.array(size, float), mirror, crop
        lo = np.array(lo, float)
        c = lo + s.size / 2
        F = np.array([-1, -1, 1])
        s.r = rot(-r[0], -r[1], r[2])
        s.c = np.array([-off[0], 24 - off[1], off[2]]) + s.r @ (c * F)

    def uv(s, f):
        u, v, (w, h, d) = s.u, s.v, s.size
        if s.mirror and f in ('east', 'west'):
            f = 'west' if f == 'east' else 'east'
        r = {
            'up': (u + d + w, v + d, u + d, v),
            'down': (u + d + 2 * w, v, u + d + w, v + d),
            'north': (u + d, v + d, u + d + w, v + d + h),
            'east': (u, v + d, u + d, v + d + h),
            'west': (u + d + w, v + d, u + 2 * d + w, v + d + h),
            'south': (u + 2 * d + w, v + d, u + 2 * d + 2 * w, v + d + h),
        }[f]
        return (r[2], r[1], r[0], r[3]) if s.mirror else r


class Corpse:
    def __init__(s, kind, tw, th, sub=2, gore_size=128, seed=1, fine=1.0):
        s.fine = fine
        s.kind, s.tw, s.th, s.sub = kind, tw, th, sub
        s.fur = Model('corpse_' + kind, 1)
        s.blood = Model('corpse_' + kind + '_blood', 1)
        s.gore = Model('corpse_' + kind + '_gore', 2)
        s.gs = gore_size
        for m in (s.fur, s.blood):
            m.bone('root', None, (0, 0, 0))
            m.tw, m.th = tw, th
        s.gore.bone('root', None, (0, 0, 0))
        s.soak = np.zeros((th * 2, tw * 2))
        s.P = {}
        s.R = random.Random(seed)
        s.seed = seed
        s.bites = []
        W.R.seed(seed)

    def j(s, a):
        return s.R.uniform(-a, a)

    # pieces: rigid parts of the animal, given by a joint in the standing pose, where it ends up, and an extra turn
    def piece(s, name, joint, place, r=(0, 0, 0), base=LIE, parent=None):
        A = rot(*r)
        if parent:
            pa, pt = s.P[parent]
            s.P[name] = (pa @ A if base is None else A @ base, None)
            q = pa @ np.array(joint, float) + pt if place is None else np.array(place, float)
            s.P[name] = (s.P[name][0], q - s.P[name][0] @ np.array(joint, float))
        else:
            R = A @ base
            s.P[name] = (R, np.array(place, float) - R @ np.array(joint, float))
        return name

    def at(s, piece, p):
        R, t = s.P[piece]
        return R @ np.array(p, float) + t

    def bite(s, c, r, k=1.0):
        s.bites.append((np.array(c, float), r, k))

    def wound(s, p):
        """Signed distance to the bitten away volume (standing pose), ragged."""
        d = np.full(len(p), 99.0)
        for c, r, k in s.bites:
            d = np.minimum(d, np.linalg.norm((p - c) * np.array([1, 1, 1]), axis=1) - r)
        return (
            d
            + (paint.noise(p * 0.95 + s.seed * 3.1) - 0.5) * 1.25
            + (paint.noise(p * 2.1 + s.seed) - 0.5) * 0.55
        )

    def hide(
        s, piece, b, keep=None, t=0.42, lining=True, soak=0.0, faces=FACES, cut=None, holes=(), slim=0.0
    ):
        """Skin of one vanilla box. keep(p) -> bool on texel centres in the standing pose; cut = (axis, lo, hi) keeps a slice of the box."""
        R, T = s.P[piece]
        k = s.sub
        q0 = Cube('root', (0, 0, 0), b.size)
        for f in FACES:
            if f not in faces:
                continue
            a, bb = q0.face_dims(f)
            n, m = max(1, round(a * k)), max(1, round(bb * k))
            co = q0.corners(f)
            nl = np.array(Cube.NRM[f], float)
            U = b.uv(f)
            i, jj = np.meshgrid(np.arange(n), np.arange(m))
            L = (
                co[0]
                + ((i.ravel() + 0.5) / n)[:, None] * (co[1] - co[0])
                + ((jj.ravel() + 0.5) / m)[:, None] * (co[3] - co[0])
            )
            S = L @ b.r.T + b.c

            def inside(S):
                o = np.ones(len(S), bool)
                if cut:
                    o &= (S[:, cut[0]] > cut[1]) & (S[:, cut[0]] < cut[2])
                return o

            def left(S):
                o = inside(S) & (s.wound(S) > 0)
                if keep is not None:
                    o &= keep(S)
                for c, r in holes:
                    o &= np.linalg.norm(S - np.array(c, float), axis=1) > r
                return o

            slab = inside(S)
            on = left(S).reshape(m, n)
            if not on.any():
                continue
            pad = np.pad(on, 1)

            def tile(model, i0, j0, i1, j1, out, thick, uvs, inner, rim=True, mat='fur', inset=0):
                rims = []
                sh = [0.0] * 4
                if uvs and rim:  # thickness of the hide along the tear
                    du, dv = np.round((co[1] - co[0]) / max(a, 1e-6)), np.round(
                        (co[3] - co[0]) / max(bb, 1e-6)
                    )
                    for w, (d, rect, border, nb) in enumerate(
                        (
                            (-du, (i0, j0, i0 + 1, j1), i0 == 0, lambda: on[j0:j1, i0 - 1]),
                            (du, (i1 - 1, j0, i1, j1), i1 == n, lambda: on[j0:j1, i1]),
                            (-dv, (i0, j0, i1, j0 + 1), j0 == 0, lambda: on[j0 - 1, i0:i1]),
                            (dv, (i0, j1 - 1, i1, j1), j1 == m, lambda: on[j1, i0:i1]),
                        )
                    ):
                        g = [h for h in FACES if np.allclose(Cube.NRM[h], d)][0]
                        if border:  # round the corner: only needed where the neighbouring side is gone
                            if g in faces:
                                x, y = np.meshgrid(
                                    np.arange(rect[0], rect[2]) + 0.5, np.arange(rect[1], rect[3]) + 0.5
                                )
                                E = (
                                    co[0]
                                    + (x.ravel() / n)[:, None] * (co[1] - co[0])
                                    + (y.ravel() / m)[:, None] * (co[3] - co[0])
                                    + np.array(d) * 0.5 / k
                                    - nl * 0.5 / k
                                )
                                if left(E @ b.r.T + b.c).all():
                                    continue
                            sh[w] = 0.035  # a hair inside, so it never fights with that side
                        elif nb().all():
                            continue
                        rims.append((g, rect))
                ins = max(inset, slim)
                e = (
                    lambda x, N, L: min(max(x * L / N, ins), L - ins) / L
                )  # keep the lining inside the hide at the box borders
                a0, a1, b0, b1 = (
                    e(i0, n, a) + sh[0] / a,
                    e(i1, n, a) - sh[1] / a,
                    e(j0, m, bb) + sh[2] / bb,
                    e(j1, m, bb) - sh[3] / bb,
                )
                cc = (
                    co[0]
                    + ((a0 + a1) / 2) * (co[1] - co[0])
                    + ((b0 + b1) / 2) * (co[3] - co[0])
                    + nl * (out - slim - thick / 2)
                )
                sz = np.abs((co[1] - co[0]) * (a1 - a0) + (co[3] - co[0]) * (b1 - b0)) + np.abs(nl) * thick
                q = Cube('root', R @ (b.r @ cc + b.c) + T, sz, R @ b.r, mat)
                model.cubes.append(q)
                if uvs:
                    u = lambda x: U[0] + (U[2] - U[0]) * x / n
                    v = lambda y: U[1] + (U[3] - U[1]) * y / m
                    q.faces[f] = (u(i0), v(j0), u(i1), v(j1))
                    for g, rect in rims:
                        q.faces[g] = (u(rect[0]), v(rect[1]), u(rect[2]), v(rect[3]))
                return q

            for r in greedy(on):
                tile(s.fur, *r, 0, t, True, False, rim=not lining)
            if lining:  # raw flesh right under the hide, and one ragged texel of it past the tear
                ring = pad[:-2, 1:-1] | pad[2:, 1:-1] | pad[1:-1, :-2] | pad[1:-1, 2:]
                low = ring & ~on & (paint.noise(S * 1.9 + 31).reshape(m, n) > 0.34) & slab.reshape(m, n)
                du, dv = co[1] - co[0], co[3] - co[0]
                for mask, out, thick, ins in ((on, -0.03, t + 0.42, 0.06), (low, -t + 0.02, 0.5, 0.44)):
                    for r in greedy(mask):
                        q = tile(s.gore, *r, out, thick, False, False, mat='flesh', inset=ins + slim)
                        i0, j0, i1, j1 = r
                        if mask is on:
                            q.skip.add(f)
                        for d, full in (
                            (-du, i0 > 0 and mask[j0:j1, i0 - 1].all()),
                            (du, i1 < n and mask[j0:j1, i1].all()),
                            (-dv, j0 > 0 and mask[j0 - 1, i0:i1].all()),
                            (dv, j1 < m and mask[j1, i0:i1].all()),
                        ):
                            if full:
                                q.skip.add(
                                    [h for h in FACES if np.dot(Cube.NRM[h], d) > 0.9 * np.linalg.norm(d)][0]
                                )
            # blood on the hide: round the wounds, where it lies on the ground, and some spray
            i, jj = np.meshgrid(np.arange(n * 2 // k), np.arange(m * 2 // k))
            nn, mm = n * 2 // k, m * 2 // k
            L = (
                co[0]
                + ((i.ravel() + 0.5) / nn)[:, None] * (co[1] - co[0])
                + ((jj.ravel() + 0.5) / mm)[:, None] * (co[3] - co[0])
            )
            S = L @ b.r.T + b.c
            Cc = S @ R.T + T
            d = np.full(len(S), 99.0)
            for c, r, kk in s.bites:
                d = np.minimum(d, (np.linalg.norm(S - c, axis=1) - r) / kk)
            for c, r in holes:
                d = np.minimum(d, np.linalg.norm(S - np.array(c, float), axis=1) - r)
            nz = paint.noise(Cc * 1.15 + s.seed * 7)
            fine = paint.noise(Cc * 2.6 + 5)
            e = s.fine
            amt = np.maximum(
                paint.smooth(2.3 * e, 0.2 * e, d + (nz - 0.5) * 2.8 * e),
                0.95 * paint.smooth(1.1 * e, 0.1 * e, Cc[:, 1] + (nz - 0.5) * 1.5 * e),
            )
            amt = np.maximum(amt, soak * (nz > 0.60))
            amt = np.maximum(amt, 0.8 * ((fine > 0.915) & (d < 7)))
            amt = np.where(amt < 0.22, 0, amt).reshape(mm, nn)
            uu = np.floor((U[0] + (U[2] - U[0]) * (i + 0.5) / nn) * 2).astype(int)
            vv = np.floor((U[1] + (U[3] - U[1]) * (jj + 0.5) / mm) * 2).astype(int)
            ok = (uu >= 0) & (vv >= 0) & (uu < s.tw * 2) & (vv < s.th * 2)
            np.maximum.at(s.soak, (vv[ok], uu[ok]), amt[ok])
            red = (
                amt.reshape(m, 2 // k if k < 2 else 1, n, 2 // k if k < 2 else 1).max((1, 3))
                if k < 2
                else amt
            ) > 0
            for r in greedy(red & on):
                tile(s.blood, *r, 0.03, 0.03, True, False, rim=False)

    # wounds and bones, in the standing pose of a piece
    def box(s, piece, c, size, r=None, mat='gore', **k):
        R, t = s.P[piece]
        q = Cube('root', R @ np.array(c, float) + t, size, R @ (np.eye(3) if r is None else r), mat, **k)
        s.gore.cubes.append(q)
        return q

    def tube(s, piece, pts, radii, mat, **k):
        W.chain(
            s.gore, 'root', [s.at(piece, p) if piece else np.array(p, float) for p in pts], radii, mat, **k
        )

    def rib(s, piece, x, y, z, w, h, side, reach=1.0, r=0.34, lean=0.18, mat='ribs'):
        n = 7
        T = np.linspace(0.12, 2.75, n + 1)[: max(2, round(n * reach)) + 1]
        pts = [
            (
                x + side * (0.35 + w * math.sin(t)),
                y - h * (1 - math.cos(t)) / 2,
                z + lean * h * (1 - math.cos(t)) / 2,
            )
            for t in T
        ]
        s.tube(
            piece,
            pts,
            [r * (1.05 - 0.35 * i / n) for i in range(len(pts))],
            mat,
            t=(0, 0.35 if reach >= 1 else 0.8),
            jit=6,
        )
        if reach < 1:
            s.tube(
                piece,
                [pts[-1], np.array(pts[-1]) + norm(np.array(pts[-1]) - pts[-2]) * 0.45],
                [r * 0.62, 0.10],
                mat,
                t=(0.7, 0.9),
                over=0,
            )

    def spine(s, pts, r=0.55, step=1.25, mat='bone'):
        P = [np.array(p, float) for p in pts]
        L = np.cumsum([0] + [np.linalg.norm(P[i + 1] - P[i]) for i in range(len(P) - 1)])
        n = max(2, int(L[-1] / step))
        at = lambda d: np.array([np.interp(d, L, [p[k] for p in P]) for k in range(3)])
        for i in range(n):
            d = (i + 0.5) * L[-1] / n
            c = at(d)
            f = norm(at(min(L[-1], d + 0.3)) - at(max(0, d - 0.3)))
            A = align_y(f, s.j(12), (0, 1, 0))
            s.gore.cubes.append(Cube('root', c, (r * 2, step * 0.74, r * 1.9), A, mat))
            s.gore.cubes.append(Cube('root', c, (r * 1.25, step * 1.02, r * 1.2), A, 'sinew', lv=-0.25))
            s.gore.cubes.append(
                Cube(
                    'root',
                    c + A @ np.array([0, 0, r * 1.35]),
                    (r * 0.5, step * 0.42, r * 1.3),
                    A @ rot(s.j(8), 0, 0),
                    mat,
                )
            )
            [
                s.gore.cubes.append(
                    Cube(
                        'root',
                        c + A @ np.array([q * r * 1.35, 0, 0.1]),
                        (r * 1.1, step * 0.36, r * 0.55),
                        A @ rot(0, 0, q * 14),
                        mat,
                    )
                )
                for q in (1, -1)
            ]

    def meat(s, c, size, n=7, mat='gore', r=None):
        c, size = np.array(c, float), np.array(size, float)
        for i in range(n):
            o = np.array([s.j(0.5), s.j(0.45), s.j(0.5)]) * size * 0.8
            z = size * np.array([s.R.uniform(0.42, 0.72), s.R.uniform(0.42, 0.72), s.R.uniform(0.42, 0.72)])
            s.gore.cubes.append(
                Cube(
                    'root',
                    c + o,
                    z,
                    (np.eye(3) if r is None else r) @ rot(s.j(28), s.j(40), s.j(28)),
                    mat if s.R.random() < 0.7 else 'flesh',
                )
            )

    def gut(s, pts, r=0.62, mat='gut'):
        P = [np.array(p, float) for p in pts]
        out = []
        for i in range(len(P) - 1):  # Catmull-Rom
            p0, p1, p2, p3 = P[max(0, i - 1)], P[i], P[i + 1], P[min(len(P) - 1, i + 2)]
            for t in (0, 0.25, 0.5, 0.75):
                out.append(
                    0.5
                    * (
                        (2 * p1)
                        + (-p0 + p2) * t
                        + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                        + (-p0 + 3 * p1 - 3 * p2 + p3) * t**3
                    )
                )
        out.append(P[-1])
        W.chain(
            s.gore,
            'root',
            out,
            [r * (1 + 0.22 * math.sin(i * 1.9 + s.seed)) for i in range(len(out))],
            mat,
            over=0.55,
            t=(0, 0),
            jit=22,
        )

    def stump(s, piece, c, axis, r, bone=0.8, l=1.6):
        R, t = s.P[piece]
        A = align_y(-np.array(axis, float))
        c = np.array(c, float)
        s.box(piece, c, (r * 1.72, 0.5, r * 1.72), A, 'gore')
        s.box(piece, c + np.array(axis) * 0.25, (r * 1.15, 0.5, r * 1.15), A, 'flesh')
        for q in range(5):
            a = q * 1.26 + s.j(0.4)
            o = A @ np.array([math.cos(a) * r * 0.72, 0, math.sin(a) * r * 0.72])
            s.box(
                piece,
                c + o + np.array(axis) * 0.35,
                (0.42, 0.9 + s.j(0.3), 0.42),
                A @ rot(s.j(25), 0, s.j(25)),
                'flesh',
            )
        s.tube(piece, [c, c + np.array(axis) * l], [bone * 0.5, bone * 0.44], 'bone', t=(0, 0.2))
        s.tube(
            piece,
            [
                c + np.array(axis) * l * 0.95 + A @ np.array([0.12, 0, 0]),
                c + np.array(axis) * (l + 0.55) + A @ np.array([0.2, 0, 0]),
            ],
            [bone * 0.30, 0.09],
            'bone',
            t=(0.6, 0.9),
            over=0,
        )

    def pool(s, c, size, seed=0, y=0.06):
        q = Cube(
            'root',
            (c[0], y, c[1]),
            (round(size[0] * 1.25), 0.01, round(size[1] * 1.25)),
            None,
            'pool',
            flat=True,
        )
        q.pool = seed
        s.gore.cubes.append(q)

    def tuft(s, c, u, v):
        a = s.j(180)
        q = Cube('root', c, (1.2, 0.16, 0.8), rot(s.j(20), a, s.j(20)), 'fur')
        q.faces = {'up': (u, v, u + 1, v + 1), 'down': (u, v, u + 1, v + 1)}
        s.fur.cubes.append(q)

    def limb(s, name, parent, joint, r1, knee, r2, box, soak=0.0, axis=1, wound=None, top=99):
        j, k = np.array(joint, float), np.array(knee, float)
        s.piece(name, j, None, r1, None, parent=parent)
        s.piece(name + '2', k, None, r2, None, parent=name)
        B = s.bites
        s.bites = [(np.array(c, float), r, q) for c, r, q in (wound or [])]
        s.hide(name, box, cut=(axis, k[axis] - 0.15, top), soak=soak)
        s.hide(name + '2', box, cut=(axis, -99, k[axis] + 0.15), soak=soak, slim=0.045)
        s.bites = B
        R, t = s.P[name]
        s.gore.cubes.append(
            Cube(
                'root',
                R @ k + t,
                np.abs(box.r @ box.size) * np.where(np.arange(3) == axis, 0, 0.74)
                + np.where(np.arange(3) == axis, 1.2, 0),
                R,
                'flesh',
            )
        )

    def paint(s):
        g = s.gore
        occl = [Cube('root', q.c, q.size, q.r, 'fur') for q in s.fur.cubes]
        n = len(g.cubes)
        g.cubes += [Cube('root', (0, -2, 0), (90, 4, 90), None, 'fur')]
        paint.hidden_faces(g)
        g.cubes.pop()
        for q in g.cubes:
            if q.mat == 'pool':
                q.skip |= set(FACES) - {'up'}
        info = g.pack(s.gs, s.gs)
        g.cubes += occl

        def hook(c):
            T, rgb = c['T'], c['rgb']
            m, pb = c['mats'], T['pb']
            k = np.isin(m, ('ribs', 'bone'))
            b = c['noise'](pb * 0.9 + s.seed * 2)
            wet = k & (b > 0.60)
            rgb[wet] = paint.ramp(paint.PAL['gore'], c['v'][wet] * 0.55, 12, c['dith'][wet])
            k = np.isin(m, ('gore', 'flesh', 'liver'))
            rgb[k] *= 0.95
            k = k & (T['nw'][:, 1] > 0.1) & (c['noise'](pb * 2.6 + 9) > 0.83) & (c['ao'] > 0.45)
            rgb[k] = rgb[k] * 0.55 + np.array([228, 150, 138]) * 0.45  # wet glints
            k = m == 'gut'
            v = c['noise'](pb * 1.7 + 3)
            q = k & (v > 0.70)
            rgb[q] = rgb[q] * np.array([0.66, 0.40, 0.40])
            q = k & (T['nw'][:, 1] > 0.5) & (c['noise'](pb * 2.9) > 0.80)
            rgb[q] = rgb[q] * 0.6 + np.array([240, 214, 204]) * 0.4
            q = k & (c['noise'](pb * 1.1 + 50) > 0.66)
            rgb[q] = rgb[q] * np.array([0.80, 0.24, 0.22])
            for ci in np.unique(T['cube'][m == 'pool']):
                q = T['cube'] == ci
                cu = c['m'].cubes[ci]
                x, z = (T['fuv'][q, 0] - 0.5) * 2, (T['fuv'][q, 1] - 0.5) * 2
                fr = max(0.16, 3.4 / min(cu.size[0], cu.size[2]))
                w = np.stack([pb[q, 0] * fr, pb[q, 2] * fr, np.full(q.sum(), cu.pool * 3.7 + s.seed)], 1)
                h = 1 - np.sqrt(x * x + z * z) / 0.74 + (paint.fbm(w, 3) - 0.5) * 1.15
                fi = paint.noise(np.stack([pb[q, 0] * 0.5, pb[q, 2] * 0.5, np.full(q.sum(), 5.0)], 1))
                c['alpha'][q] = np.where(h > 0.10, 255, 0)
                lv = np.where(h < 0.17, 0.20, 0.42 + 0.22 * np.clip(h, 0, 1) + 0.18 * (fi - 0.5))
                rgb[q] = paint.ramp(paint.PAL['gore'], lv, 12, None)
                s2 = q.copy()
                s2[q] = (h > 0.3) & (
                    paint.noise(np.stack([pb[q, 0] * 1.3, pb[q, 2] * 1.3, np.full(q.sum(), 9.0)], 1)) > 0.84
                )
                rgb[s2] = np.array([150, 34, 28])
            for mat, f in (('pool', 0.64), ('gore', 0.78), ('flesh', 0.86), ('liver', 0.82), ('gut', 0.88)):
                rgb[
                    m == mat
                ] *= f  # 1.21.1 lights everything that faces up very brightly; blood should stay dark

        img, _, _ = paint.paint(g, hook=hook, ao_dist=4.5, seed=s.seed, ignore=('moss_flat', 'pool'))
        g.cubes = g.cubes[:n]
        yy, xx = np.mgrid[0 : s.th * 2, 0 : s.tw * 2]
        nz = paint.noise(np.stack([xx.ravel() * 0.55, yy.ravel() * 0.55, np.full(xx.size, 2.0)], 1)).reshape(
            xx.shape
        )
        f2 = paint.noise(np.stack([xx.ravel() * 1.4, yy.ravel() * 1.4, np.full(xx.size, 8.0)], 1)).reshape(
            xx.shape
        )
        a = s.soak
        bl = np.zeros((*xx.shape, 4), np.uint8)
        lv = np.clip(0.18 + 0.22 * a + 0.26 * (nz - 0.5) + 0.16 * (f2 - 0.5), 0, 1)
        bl[..., :3] = paint.ramp(paint.PAL['gore'], lv.ravel(), 10).reshape(*xx.shape, 3)
        bl[..., :3] = bl[..., :3] * 0.84
        bl[..., 3] = np.where(a > 0, np.clip(95 + 165 * a, 0, 242), 0)
        s.blood_img = bl
        return info

    def save(s):
        info = s.paint()
        os.makedirs(os.path.join(RES, 'wailmaw/geo'), exist_ok=True)
        b = (4, 2, 0.5)
        for m, n in (
            (s.fur, 'corpse_' + s.kind),
            (s.blood, 'corpse_' + s.kind + '_blood'),
            (s.gore, 'corpse_' + s.kind + '_gore'),
        ):
            json.dump(
                m.geo('geometry.wailmaw.' + n, b),
                open(os.path.join(RES, 'wailmaw/geo', n + '.geo.json'), 'w'),
                separators=(',', ':'),
            )
        Image.fromarray(s.gore.tex).save(os.path.join(RES, 'textures/entity', f'corpse_{s.kind}_gore.png'))
        Image.fromarray(s.blood_img).save(os.path.join(RES, 'textures/entity', f'corpse_{s.kind}_blood.png'))
        q = lambda m: sum(len(c.faces) for c in m.cubes)
        print(
            s.kind,
            'hide',
            len(s.fur.cubes),
            'gore',
            len(s.gore.cubes),
            'faces',
            q(s.fur),
            q(s.blood),
            q(s.gore),
            'atlas %.2f h %.0f' % (info[1], info[2]),
        )


# wolf
def wolf():
    c = Corpse('wolf', 64, 32, 2, 128, 4)
    X = 90
    mane = V(21, 0, (-3, -3, -3), (8, 6, 7), (-1, 14, -3), (X, 0, 0))
    body = V(18, 14, (-3, -2, -3), (6, 9, 6), (0, 14, 2), (X, 0, 0))
    head = V(0, 0, (-2, -3, -2), (6, 6, 4), (-1, 13.5, -7))
    ear1 = V(16, 14, (-2, -5, 0), (2, 2, 1), (-1, 13.5, -7))
    ear2 = V(16, 14, (2, -5, 0), (2, 2, 1), (-1, 13.5, -7))
    snout = V(0, 10, (-0.5, 0, -5), (3, 3, 4), (-1, 13.5, -7))
    leg = lambda x, z, m=False: V(0, 18, (0, 0, -1), (2, 8, 2), (x, 16, z), mirror=m)
    tail = V(9, 18, (0, 0, -1), (2, 8, 2), (-1, 12, 8), (36, 0, 0))
    # where the pieces lie
    c.piece('chest', (0, 10.5, -3), (0, 3.9, -4.6), (0, 7, -5))
    c.piece('head', (0, 10.6, -5.6), None, (2, 34, 6), parent='chest')
    c.piece('hind', (0, 10, 7), (1.9, 3.0, 9.6), (4, -27, 7))
    c.piece('jaw', (0, 8.6, -8.6), None, (0, 0, 0), None, parent='head')
    R, t = c.P['jaw']
    Rj = R @ rot(30, 0, 0)
    jn = np.array([0, 8.6, -8.8])
    c.P['jaw'] = (Rj, c.at('head', jn) - Rj @ jn)
    c.piece('off', (1.5, 4, 7), (-9.8, 1.0, 14.4), (0, 62, 0))
    # what was bitten away: the belly and left flank, the middle, a piece of the neck
    for p, r in (
        ((-2.6, 7.6, 1.2), 2.5),
        ((-3.2, 9.2, 3.2), 2.6),
        ((-1.0, 7.0, 3.6), 3.0),
        ((-2.4, 11.0, 4.4), 2.0),
        ((1.6, 8.0, 4.4), 2.6),
        ((0, 9.5, 5.2), 2.6),
        ((-4.0, 8.2, -0.6), 1.9),
        ((2.6, 11.4, 5.4), 1.7),
        ((-3.9, 13.8, -5.6), 1.4),
    ):
        c.bite(p, r)
    arc = [
        ((-4, 10.4 + 1.9 * math.sin(a), -2.9 + 1.9 * math.cos(a)), 0.42) for a in np.linspace(-0.3, 3.6, 8)
    ]
    c.hide('chest', mane, holes=arc)
    c.hide('chest', body, cut=(2, 0, 4.4))
    c.hide('hind', body, cut=(2, 4.7, 9.1))
    nob = lambda *a: None
    B = c.bites
    c.bites = [((0, 10.6, -4.6), 1.4, 1)]
    c.bites = [(np.array(p, float), r, k) for p, r, k in c.bites]
    c.hide('head', head, keep=lambda p: np.ones(len(p), bool))
    c.hide('head', ear1, lining=False)
    c.hide('head', ear2, keep=lambda p: p[:, 1] + 0.6 * np.sin(p[:, 0] * 5) < 17.3, lining=False)
    c.bites = [(np.array((0, 9, -12.5)), 0.6, 1.4)]
    c.hide('head', snout, cut=(1, 8.55, 11))
    c.hide('jaw', snout, cut=(1, 7, 8.45), slim=0.05)
    c.bites = [(np.array((-1.5, 9.2, -4.0)), 1.0, 1)]
    c.limb(
        'fl',
        'chest',
        (-1.5, 8, -4),
        (-14, 0, 20),
        (-1.5, 4.2, -4),
        (46, 0, 16),
        leg(0.5, -4),
        wound=[((-1.5, 8.8, -3.6), 1.0, 0.8)],
    )
    c.limb('fr', 'chest', (1.5, 8, -4), (-34, 0, -4), (1.5, 4, -4), (22, 0, 0), leg(-2.5, -4, True))
    c.limb(
        'hl',
        'hind',
        (-1.5, 8, 7),
        (22, 0, 26),
        (-1.5, 4.4, 7),
        (-44, 0, -6),
        leg(0.5, 7),
        wound=[((-1.5, 9.0, 6.0), 1.0, 0.8)],
    )
    c.bites = [(np.array((1.5, 8.4, 7)), 0.9, 1.0)]
    c.hide('off', leg(-2.5, 7, True))
    c.bites = []
    c.limb('tail', 'hind', (0, 12, 8), (24, 0, 10), (0, 8.4, 10.6), (-38, 0, 8), tail)
    c.bites = B
    # inside of the mouth
    c.box('head', (0, 8.72, -9.4), (2.3, 0.3, 3.6), None, 'flesh')
    c.box('jaw', (0, 8.42, -9.6), (2.3, 0.3, 3.4), None, 'flesh')
    c.box('head', (0, 8.6, -7.9), (2.2, 1.6, 0.5), None, 'dark')
    for i in range(5):
        for q in (1, -1):
            c.box(
                'head',
                (q * 1.22, 8.3 - (0.25 if i == 0 else 0), -11.7 + i * 0.75),
                (0.32, 0.75 + (0.5 if i == 0 else 0), 0.34),
                None,
                'tooth',
                t=(1, 1),
            )
            c.box(
                'jaw',
                (q * 1.12, 8.66 + (0.2 if i == 0 else 0), -11.4 + i * 0.75),
                (0.3, 0.65 + (0.4 if i == 0 else 0), 0.32),
                None,
                'tooth',
                t=(1, 1),
            )
    c.tube(
        'jaw',
        [(0, 8.7, -9), (0.3, 8.95, -10.6), (1.1, 9.0, -12.0), (2.2, 8.6, -12.9), (2.9, 7.9, -13.2)],
        [0.62, 0.66, 0.62, 0.54, 0.36],
        'tongue',
        aspect=0.45,
        t=(0, 0),
    )
    # chest cavity, ribs, spine, guts
    A = lambda p: c.at('chest', p)
    H = lambda p: c.at('hind', p)
    c.box('chest', (0.2, 10.2, -0.9), (6.6, 5.6, 1.5), None, 'dark')
    c.box('chest', (1.6, 9.6, 0.8), (3.6, 4.4, 3.4), rot(4, 8, 5), 'gore')
    c.box('chest', (0.2, 9.8, 0.3), (4.4, 3.6, 1.6), rot(10, -14, 8), 'liver')
    c.meat(A((-0.4, 9.2, 0.8)), (2.6, 1.6, 2.4), 6)
    for i, z in enumerate((-0.3, 0.95, 2.2, 3.45, 4.6)):
        c.rib('chest', 0, 12.0, z, 2.55 - 0.12 * i, 4.7 - 0.3 * i, -1, (1, 1, 0.72, 0.86, 0.5)[i])
        c.rib('chest', 0, 12.0, z, 2.55 - 0.12 * i, 4.7 - 0.3 * i, 1, (1, 1, 1, 0.8, 0.62)[i])
    c.spine(
        [
            A((0, 12.1, -0.8)),
            A((0, 12.1, 2.2)),
            A((0, 12.0, 4.7)),
            (A((0, 12, 4.7)) + H((0, 12, 5.2))) / 2 + np.array([0.5, -0.5, 0]),
            H((0, 12, 5.2)),
            H((0, 12, 6.2)),
        ]
    )
    c.box('hind', (0, 10, 6.4), (5.2, 5.2, 1.4), None, 'dark')
    c.meat(H((0, 10, 5.6)), (4.4, 4.2, 1.6), 9)
    c.box('hind', (0.9, 10.2, 5.4), (1.6, 1.7, 1.2), rot(0, 0, 20), 'bone')
    a, h = A((-0.6, 8.6, 3.0)), H((-0.4, 9.0, 5.4))
    c.gut(
        [
            a,
            a + np.array([-2.0, -0.9, 0.4]),
            (-6.6, 1.0, 1.4),
            (-8.8, 0.75, -0.6),
            (-10.4, 0.7, 1.4),
            (-9.0, 0.8, 3.6),
            (-6.4, 0.9, 3.2),
            (-5.6, 1.5, 5.2),
            (-7.4, 0.8, 6.8),
            (-5.0, 0.8, 8.0),
            (-3.0, 1.3, 7.0),
            h,
        ]
    )
    c.gut([a + np.array([0.4, -0.4, -0.8]), (-5.0, 0.8, -1.6), (-7.2, 0.7, -3.2), (-9.2, 0.65, -2.4)], 0.52)
    c.box('chest', (-1.2, 8.2, 2.0), (1.7, 1.9, 2.3), rot(20, 25, 10), 'liver')
    c.meat((-6.2, 0.7, 1.0), (2.6, 1.0, 2.2), 4, 'liver')
    for k in range(5):
        p, q = A((s_(c, 2.2), 11 + c.j(1), 4.3)), H((s_(c, 2.2), 10.6 + c.j(1.4), 5.1))
        m = (p + q) / 2 - np.array([0, 0.7 + c.R.random(), 0])
        c.tube(
            None,
            [p, m, q] if k % 2 else [p, (p + m) / 2 - np.array([0, 0.3, 0])],
            [0.24, 0.14, 0.2] if k % 2 else [0.24, 0.10],
            'flesh',
            over=0.1,
        )
    # torn off leg
    c.stump('off', (1.5, 8.0, 7), (0, 1, 0), 1.0, 0.85, 1.9)
    c.box('hind', (1.6, 7.3, 7), (2.0, 0.7, 2.2), None, 'gore')
    c.meat(H((1.6, 7.0, 7)), (1.6, 0.9, 1.8), 5)
    c.box('hind', (1.6, 6.8, 7), (0.9, 0.9, 0.9), rot(20, 30, 10), 'bone')
    # neck bite and the missing ear
    c.box('chest', (-3.3, 13.0, -4.9), (1.2, 1.6, 1.8), None, 'gore')
    c.box('head', (-2, 13.45, -6.5), (1.7, 0.5, 0.9), None, 'gore')
    c.pool((-3.5, 3.0), (27, 26), 1)
    c.pool((-9.6, 15.0), (10, 9), 2, 0.10)
    for p in (
        (-6.5, 0.2, 10.5),
        (5.6, 0.2, 3.2),
        (4.8, 0.2, 5.0),
        (-11.8, 0.2, 5.6),
        (6.6, 0.2, 12.6),
        (-3.5, 0.2, -9.5),
    ):
        c.tuft(p, 24 + c.R.randrange(4), 21 + c.R.randrange(6))
    c.save()
    return c


def s_(c, a):
    return c.j(a)


# cat: bitten in half, the front half tried to crawl away
def cat():
    c = Corpse('cat', 64, 32, 2, 128, 9)
    I = np.eye(3)
    body = V(20, 0, (-2, 3, -8), (4, 16, 6), (0, 12, -10), (90, 0, 0))
    head = V(0, 0, (-2.5, -2, -3), (5, 4, 5), (0, 15, -9))
    nose = V(0, 24, (-1.5, 0, -4), (3, 2, 2), (0, 15, -9))
    ear1 = V(0, 10, (-2, -3, 0), (1, 1, 2), (0, 15, -9))
    ear2 = V(6, 10, (1, -3, 0), (1, 1, 2), (0, 15, -9))
    fore = lambda x: V(40, 0, (-1, 0, 0), (2, 10, 2), (x, 14.1, -5))
    hind = lambda x: V(8, 13, (-1, 0, 1), (2, 6, 2), (x, 18, 5))
    t1 = V(0, 15, (-0.5, 0, 0), (1, 8, 1), (0, 14, 8))
    t2 = V(4, 15, (-0.5, 0, 0), (1, 8, 1), (0, 22, 8))
    c.piece('front', (0, 4, -3), (1.2, 0.15, -6.2), (3, 14, -5), I)
    c.piece('head', (0, 8, -7.4), (0.1, 2.1, -10.6), (-5, 33, 17), I)
    c.piece('back', (0, 7, 6), (-2.6, 2.0, 11.4), (0, -46, 5))
    for p, r in (
        ((0, 7, 1.0), 2.4),
        ((-2.0, 9.0, 1.4), 2.3),
        ((2.0, 8.6, 0.4), 2.1),
        ((0, 4.6, 1.6), 2.2),
        ((-2.2, 5.0, 1.0), 1.7),
        ((0, 10.4, 1.8), 1.9),
        ((2.2, 5.6, 2.4), 1.7),
        ((-2.6, 9.8, -3.8), 1.5),
    ):
        c.bite(p, r)
    arc = [((-1.2 + 2.0 * math.cos(a), 10, -4.0 + 1.7 * math.sin(a)), 0.42) for a in np.linspace(0.2, 3.3, 6)]
    c.hide('front', body, cut=(2, -8, 0.9), holes=arc)
    c.hide('back', body, cut=(2, 2.2, 9.5))
    B = c.bites
    c.bites = [(np.array((1.4, 10.6, -9.4)), 0.9, 0.8)]
    c.hide('head', head, lining=False)
    c.hide('head', nose, lining=False)
    c.hide('head', ear1, lining=False)
    c.hide('head', ear2, lining=False, keep=lambda p: p[:, 2] < -8.3)
    c.bites = B
    c.limb(
        'fl', 'front', (-1.5, 6.6, -5.4), (72, 0, -12), (-1.5, 3.2, -4.2), (24, 0, -14), fore(1.5), top=7.6
    )
    c.limb(
        'fr',
        'front',
        (1.5, 6.6, -5.4),
        (58, 0, 26),
        (1.5, 3.4, -4.2),
        (40, 0, 16),
        fore(-1.5),
        wound=[((1.9, 5.6, -3.2), 0.9, 0.7)],
        top=7.6,
    )
    c.limb('hl', 'back', (-1.1, 5.4, 7), (30, 0, 24), (-1.1, 3.0, 7), (-52, 0, 0), hind(1.1))
    c.limb('hr', 'back', (1.1, 5.4, 7), (-24, 0, -4), (1.1, 3.0, 7), (-20, 0, 0), hind(-1.1))
    c.piece('t1', (0, 10, 8.4), None, (62, 0, 24), None, parent='back')
    c.piece('t2', (0, 2.2, 8.4), None, (-34, 0, 26), None, parent='t1')
    c.bites = []
    c.hide('t1', t1, lining=False)
    c.hide('t2', t2, lining=False, slim=0.02)
    c.bites = B
    F = lambda p: c.at('front', p)
    K = lambda p: c.at('back', p)
    c.box('front', (0, 7, -1.9), (3.3, 5.2, 1.2), None, 'dark')
    c.meat(F((0, 6.8, -0.9)), (2.8, 4.0, 1.4), 9)
    c.box('back', (0, 7, 3.8), (3.3, 5.2, 1.2), None, 'dark')
    c.meat(K((0, 7, 3.0)), (2.8, 4.2, 1.4), 9)
    c.meat(F((-1.6, 9.2, -3.8)), (1.0, 1.1, 1.5), 4)
    for i, z in enumerate((-2.0, -1.0, 0.0, 1.0)):
        c.rib('front', 0, 9.3, z, 1.65 - 0.1 * i, 4.3 - 0.4 * i, -1, (1, 1, 0.8, 0.5)[i], 0.25)
        c.rib('front', 0, 9.3, z, 1.65 - 0.1 * i, 4.3 - 0.4 * i, 1, (1, 0.9, 0.62, 0.7)[i], 0.25)
    c.spine(
        [F((0, 9.3, -1.6)), F((0, 9.2, 1.6)), F((0.3, 8.2, 4.2)), F((0.9, 6.0, 6.6)), F((1.1, 4.9, 8.2))],
        0.42,
        0.98,
    )
    c.spine([K((0, 9.3, 3.8)), K((0, 9.2, 2.0)), K((0, 8.8, 0.8))], 0.42, 0.98)
    f, k = F((-0.3, 5.4, -0.4)), K((-0.3, 6.6, 2.8))
    c.gut(
        [
            f,
            (-0.6, 0.8, -2.2),
            (-2.8, 0.6, -0.6),
            (-1.4, 0.6, 1.6),
            (1.6, 0.6, 1.4),
            (3.6, 0.55, 3.0),
            (2.2, 0.6, 5.0),
            (-0.4, 0.6, 4.0),
            (-2.4, 0.6, 5.4),
            (-1.6, 0.8, 7.4),
            k,
        ],
        0.46,
    )
    c.gut([F((0.6, 5.2, -0.4)), (2.8, 0.6, -1.6), (4.6, 0.5, -0.4), (5.0, 0.45, 1.6)], 0.38)
    c.meat((0.4, 0.6, 2.8), (2.0, 0.8, 1.6), 4, 'liver')
    c.meat((-3.6, 0.5, 2.4), (1.2, 0.7, 1.2), 3, 'liver')
    c.box('head', (1.5, 10.8, -8.4), (0.9, 0.5, 1.2), None, 'gore')
    c.pool((-0.6, 2.6), (15, 22), 3)
    c.pool((-3.0, 11.6), (13, 11), 4, 0.10)
    c.pool((0.4, -8.6), (9, 9), 5, 0.08)
    for p in ((4.8, 0.2, 6.4), (-5.4, 0.2, 3.6), (4.6, 0.2, -4.8), (2.8, 0.2, 11.0)):
        c.tuft(p, 42 + c.R.randrange(3), 8 + c.R.randrange(8))
    c.save()
    return c


# horse
def horse():
    c = Corpse('horse', 64, 64, 1, 256, 6)
    N = (30, 0, 0)
    no = (0, 4, -12)
    body = V(0, 32, (-5, -8, -17), (10, 10, 22), (0, 11, 5))
    neck = V(0, 35, (-2.05, -6, -2), (4, 12, 7), no, N)
    head = V(0, 13, (-3, -11, -2), (6, 5, 7), no, N)
    mane = V(56, 36, (-1, -11, 5.01), (2, 16, 2), no, N)
    mouth = V(0, 25, (-2, -11, -7), (4, 5, 5), no, N)
    ears = [V(19, 16, (x, -13, 4), (2, 3, 1), no, N) for x in (0.55, -2.55)]
    leg = lambda x, z, zz, m: V(48, 21, (-3 if m else -1, -1.01, zz), (4, 11, 4), (x, 14, z), mirror=m)
    tail = V(42, 36, (-1.5, 0, 0), (3, 14, 4), (0, 6, 7), (30, 0, 0))
    c.piece('chest', (0, 16, -6), (4, 4.9, -7.0), (0, 5, -4))
    c.piece('neck', (0, 18, -11.4), None, (-14, 0, 6), None, parent='chest')
    c.piece('hind', (0, 16, 5), (6.6, 4.7, 9.4), (0, -19, 5))
    c.piece('off', (2, 5, 8), (-20.5, 2.0, 17.6), (0, 56, 0))
    for p, r in (
        ((-4.0, 11.5, -2.5), 4.4),
        ((-5.0, 14.5, 1.0), 4.4),
        ((-1.0, 11.0, 2.0), 5.0),
        ((-4.0, 17.0, 2.6), 3.6),
        ((3.0, 12.0, 2.4), 4.2),
        ((0, 16, 3.4), 3.8),
        ((3.6, 18.4, 3.6), 2.8),
        ((-5.2, 12.0, -6.0), 2.7),
        ((-5.0, 20.4, -9.6), 2.4),
    ):
        c.bite(p, r)
    arc = [
        ((-2.2, 23.4 + 2.7 * math.sin(a), -13.4 + 2.4 * math.cos(a)), 0.6) for a in np.linspace(0.3, 3.5, 6)
    ]
    c.hide('chest', body, cut=(2, -13, 2.0), t=0.6)
    c.hide('hind', body, cut=(2, 2.8, 11), t=0.6)
    B = c.bites
    c.bites = [(np.array((-2.6, 21.6, -11.0)), 1.9, 1.0)]
    c.hide('neck', neck, holes=arc, t=0.6)
    c.bites = [(np.array((-1, 18.4, -26)), 1.0, 1.6)]
    c.hide('neck', head, lining=False)
    [c.hide('neck', e, lining=False) for e in ears]
    c.hide('neck', mane, lining=False)
    c.hide('neck', mouth, lining=False)
    c.bites = B
    c.limb(
        'fl',
        'chest',
        (-3, 11, -9.5),
        (-30, 0, 18),
        (-3, 5.4, -9.5),
        (64, 0, 12),
        leg(4, -10, -1.9, True),
        wound=[((-3.6, 11.6, -8), 1.9, 0.8)],
    )
    c.limb('fr', 'chest', (3, 11, -9.5), (20, 0, -4), (3, 5.4, -9.5), (30, 0, 0), leg(-4, -10, -1.9, False))
    c.limb(
        'hl',
        'hind',
        (-3, 11, 8),
        (26, 0, 20),
        (-3, 5.6, 8),
        (-58, 0, 8),
        leg(4, 7, -1, True),
        wound=[((-3.4, 11.6, 6.6), 1.8, 0.8)],
    )
    c.bites = [(np.array((3, 10.6, 8)), 1.4, 1.0)]
    c.hide('off', leg(-4, 7, -1, False), t=0.6)
    c.bites = []
    c.limb('tail', 'hind', (0, 18, 7), (22, 0, 8), (0, 12, 13), (-30, 0, 10), tail)
    c.bites = B
    A = lambda p: c.at('chest', p)
    H = lambda p: c.at('hind', p)
    c.box('chest', (0.4, 16, -4.6), (8.6, 8.6, 2.4), None, 'dark')
    c.box('chest', (2.6, 15, -1.6), (4.6, 7.4, 5.4), rot(4, 6, 4), 'gore')
    c.meat(A((-0.6, 14, -2.2)), (5.0, 3.0, 4.0), 9)
    c.box('chest', (-0.4, 14.8, -2.6), (5.0, 4.8, 3.0), rot(12, -14, 8), 'liver')
    for i, z in enumerate((-4.6, -2.5, -0.4, 1.7, 3.6)):
        c.rib('chest', 0, 19.6, z, 4.35 - 0.18 * i, 8.4 - 0.5 * i, -1, (1, 0.95, 1, 0.66, 0.5)[i], 0.56, 0.22)
        c.rib('chest', 0, 19.6, z, 4.35 - 0.18 * i, 8.4 - 0.5 * i, 1, (1, 1, 0.9, 0.85, 0.6)[i], 0.56, 0.22)
    c.spine(
        [
            A((0, 19.8, -5)),
            A((0, 19.8, 0)),
            A((0, 19.6, 3.4)),
            (A((0, 19.4, 4.0)) + H((0, 19.4, 3.0))) / 2 + np.array([1.0, -0.9, 0]),
            H((0, 19.6, 3.2)),
            H((0, 19.6, 5.6)),
        ],
        0.95,
        2.0,
    )
    c.box('hind', (0, 16, 6.0), (8.6, 8.6, 2.4), None, 'dark')
    c.meat(H((0, 16, 4.4)), (7.4, 7.2, 2.8), 14)
    c.box('hind', (1.6, 16.4, 4.2), (2.6, 2.8, 1.8), rot(0, 0, 20), 'bone')
    a, h = A((-1.2, 13, 0.6)), H((-0.6, 13.6, 4.0))
    c.gut(
        [
            a,
            a + np.array([-3.2, -1.6, 0.6]),
            (-9.6, 1.5, 0),
            (-13.4, 1.15, -3.2),
            (-16.6, 1.1, -0.4),
            (-15.0, 1.2, 3.6),
            (-10.6, 1.4, 3.4),
            (-8.6, 2.2, 6.4),
            (-11.8, 1.3, 9.4),
            (-8.4, 1.3, 11.8),
            (-4.8, 2.0, 9.6),
            h,
        ],
        1.02,
    )
    c.gut(
        [
            a + np.array([0.6, -0.6, -1.4]),
            (-7.6, 1.3, -3.6),
            (-11.0, 1.1, -7.0),
            (-14.4, 1.0, -6.4),
            (-15.8, 0.95, -9.2),
        ],
        0.88,
    )
    c.meat((-10.4, 1.0, 0.8), (4.6, 1.8, 3.8), 6, 'liver')
    c.box('chest', (-2.4, 12.6, -1.4), (3.0, 3.2, 3.8), rot(20, 25, 10), 'liver')
    for k in range(6):
        p, q = A((c.j(3.6), 17.5 + c.j(1.6), 1.8)), H((c.j(3.6), 17 + c.j(2), 3.0))
        m = (p + q) / 2 - np.array([0, 1.0 + 1.4 * c.R.random(), 0])
        c.tube(
            None,
            [p, m, q] if k % 2 else [p, (p + m) / 2 - np.array([0, 0.5, 0])],
            [0.40, 0.24, 0.34] if k % 2 else [0.4, 0.16],
            'flesh',
            over=0.1,
        )
    c.stump('off', (3, 10.6, 8), (0, 1, 0), 1.9, 1.45, 3.4)
    c.box('hind', (3, 10.4, 8), (4.0, 1.2, 4.2), None, 'gore')
    c.meat(H((3, 9.8, 8)), (3.0, 1.6, 3.4), 7)
    c.box('hind', (3, 9.4, 8), (1.6, 1.6, 1.6), rot(20, 30, 10), 'bone')
    c.box('neck', (-1.5, 21.6, -11.0), (1.4, 2.8, 2.6), rot(-30, 0, 0), 'gore')
    c.box('chest', (-4.0, 20.0, -9.6), (1.4, 2.2, 2.8), None, 'gore')
    # tongue, hanging to the ground
    R = V(0, 25, (-2, -11, -7), (4, 5, 5), no, N)
    m0 = R.r @ np.array([0, -1.7, -2.0]) + R.c
    c.tube(
        'neck',
        [
            m0,
            m0 + R.r @ np.array([0.4, -0.5, -1.2]),
            m0 + R.r @ np.array([1.8, -0.9, -1.6]),
            m0 + R.r @ np.array([3.2, -1.2, -1.4]),
        ],
        [0.8, 0.85, 0.75, 0.5],
        'tongue',
        aspect=0.45,
        t=(0, 0),
    )
    c.pool((-4, 3), (46, 42), 6)
    c.pool((-20, 18), (17, 14), 7, 0.10)
    c.pool((1, -21), (13, 12), 8, 0.08)
    c.save()
    return c


# parrot: on its back, one wing pulled off
def parrot():
    c = Corpse('parrot', 32, 32, 2, 64, 3, 0.34)
    BK = rot(90, 0, 0)
    body = V(2, 8, (-1.5, 0, -1.5), (3, 6, 3), (0, 16.5, -3))
    tail = V(22, 1, (-1.5, -1, -1), (3, 4, 1), (0, 22, -1))
    wing = V(19, 8, (-0.5, 0, -1.5), (1, 5, 3), (0, 16.9, -2.8))
    hd = V(2, 2, (-1, -1.5, -1), (2, 3, 2), (0, 15.7, -2.8))
    top = V(10, 0, (-1, -0.5, -2), (2, 1, 4), (0, 13.7, -3.8))
    b1 = V(11, 7, (-0.5, -1, -0.5), (1, 2, 1), (0, 15.2, -4.3))
    b2 = V(16, 7, (-0.5, 0, -0.5), (1, 2, 1), (0, 13.95, -5.2))
    lg = V(14, 18, (-0.5, 0, -0.5), (1, 2, 1), (0, 22, -3))
    c.piece('body', (0, 4.5, -3), (0, 1.55, 0), (0, 0, 6), BK)
    c.piece('head', (0, 7.3, -2.8), None, (16, 38, 0), None, parent='body')
    c.piece('tail', (0, 2, -1.5), None, (-14, 0, 10), None, parent='body')
    c.piece('wl', (0, 7.1, -2.8), (-1.6, 0.75, 2.0), (0, 0, 0), rot(0, 0, 90) @ rot(0, 0, 0))
    R = rot(0, 18, 0) @ rot(0, 0, 0) @ np.stack([(0, 1, 0), (1, 0, 0), (0, 0, -1)], 1).astype(float)
    c.P['wl'] = (R, np.array([-1.5, 0.85, 1.7]) - R @ np.array([0, 7.1, -2.8]))
    R = rot(6, 128, 5) @ np.stack([(0, 1, 0), (1, 0, 0), (0, 0, -1)], 1).astype(float)
    c.P['wr'] = (R, np.array([4.6, 0.62, -2.6]) - R @ np.array([0, 7.1, -2.8]))
    c.piece('l1', (0, 2, -3), c.at('body', (-0.8, 2.0, -3.8)), (20, 0, 14), BK)
    c.piece('l2', (0, 2, -3), c.at('body', (0.8, 2.0, -3.8)), (-34, 0, -20), BK)
    for p, r in (
        ((0, 4.6, -4.9), 1.35),
        ((0.7, 3.6, -4.7), 1.15),
        ((-0.6, 5.6, -4.7), 0.95),
        ((1.7, 6.4, -3.4), 1.0),
    ):
        c.bite(p, r)
    c.hide('body', body, t=0.3)
    B = c.bites
    c.bites = [(np.array((1.0, 7.2, -2.2)), 0.5, 0.8)]
    [c.hide('head', q, lining=False) for q in (hd, top, b1, b2)]
    c.bites = []
    c.hide('tail', tail, lining=False)
    c.hide('wl', wing, lining=False)
    c.bites = [(np.array((0, 7.2, -2.6)), 0.7, 0.9)]
    c.hide('wr', wing, lining=False)
    c.bites = []
    c.hide('l1', lg, lining=False)
    c.hide('l2', lg, lining=False)
    c.bites = B
    P = lambda p: c.at('body', p)
    c.box('body', (0, 4.6, -2.7), (2.2, 4.4, 1.3), None, 'dark')
    c.meat(P((0, 4.2, -3.5)), (1.6, 2.4, 0.8), 6)
    for i, y in enumerate((6.2, 5.4, 4.6, 3.8)):
        for q in (1, -1):
            T = np.linspace(0.2, 2.5, 5)[: (5, 4, 3, 4)[i]]
            c.tube(
                'body',
                [(q * 1.15 * math.sin(t), y, -2.6 - 1.25 * (1 - math.cos(t))) for t in T],
                [0.13] * len(T),
                'ribs',
                t=(0, 0.3),
            )
    c.gut(
        [
            P((0.2, 3.6, -3.9)),
            (0.9, 1.9, -1.3),
            (1.9, 0.5, -1.6),
            (2.6, 0.32, -0.4),
            (3.4, 0.3, -1.4),
            (2.5, 0.3, -2.6),
        ],
        0.27,
    )
    c.stump('wr', (0, 7.0, -2.8), (0, 1, 0), 0.5, 0.42, 0.9)
    c.box('body', (1.5, 6.4, -3.2), (0.5, 1.2, 1.2), None, 'gore')
    c.tube('body', [(1.5, 6.4, -3.1), (2.3, 6.7, -3.4)], [0.17, 0.12], 'bone', t=(0, 0.4))
    for k in range(11):  # loose feathers in the bird's own colours
        a = c.R.uniform(0, 6.28)
        d = c.R.uniform(3.2, 8.5)
        q = Cube(
            'root',
            (math.cos(a) * d + 0.6, 0.10 + 0.03 * k / 11, math.sin(a) * d - 0.4),
            (0.62, 0.05, 1.9),
            rot(c.j(7), c.j(180), c.j(7)),
            'fur',
        )
        u = 19 + c.R.randrange(8)
        v = 11 + c.R.randrange(3)
        q.faces = {'up': (u, v, u + 1, v + 2), 'down': (u, v, u + 1, v + 2)}
        c.fur.cubes.append(q)
    c.pool((0.6, -0.2), (11, 9.5), 9)
    c.pool((4.6, -2.8), (4.5, 4.2), 10, 0.09)
    c.save()
    return c


# anything else that can be owned
def generic():
    c = Corpse('generic', 16, 16, 1, 128, 12)
    c.piece('a', (0, 6, 0), (0, 3.0, 0), (0, 14, 6))
    A = lambda p: c.at('a', p)
    c.bite((0, 6, 0), 5)
    for i in range(6):
        z = -4.6 + i * 1.75
        c.rib(
            'a',
            0,
            9.0,
            z,
            2.9 - 0.12 * abs(i - 2),
            6.0 - 0.35 * abs(i - 2),
            -1,
            (1, 1, 0.7, 1, 0.8, 0.55)[i],
            0.4,
        )
        c.rib(
            'a',
            0,
            9.0,
            z,
            2.9 - 0.12 * abs(i - 2),
            6.0 - 0.35 * abs(i - 2),
            1,
            (1, 1, 1, 0.8, 1, 0.6)[i],
            0.4,
        )
    c.spine([A((0, 9.1, -8)), A((0, 9.3, -4)), A((0, 9.3, 3)), A((0, 8.8, 7.5))], 0.66, 1.45)
    c.box('a', (1.2, 6.2, -1.4), (3.6, 4.6, 6.0), rot(4, 8, 5), 'gore')
    c.box('a', (0.2, 5.6, 1.6), (3.0, 3.2, 3.6), rot(12, -16, 10), 'liver')
    c.meat(A((0, 5.6, -3.2)), (3.6, 3.2, 3.0), 9)
    c.meat(A((0.4, 6.4, 5.2)), (3.4, 3.4, 2.4), 9)
    a = A((-0.8, 4.6, 0))
    c.gut(
        [
            a,
            a + np.array([-1.8, -0.9, 0.2]),
            (-6.4, 0.8, -1.4),
            (-8.6, 0.7, 0.6),
            (-7.2, 0.75, 3.0),
            (-4.6, 0.9, 2.4),
            (-4.2, 0.8, 4.8),
            (-6.2, 0.7, 6.2),
            (-3.4, 0.7, 7.6),
        ],
        0.60,
    )
    c.meat((-5.6, 0.6, 0.8), (2.4, 0.9, 2.0), 4, 'liver')
    for p, d, l in (((-7.5, 0.9, -5.0), (1, 0.02, -0.5), 6.0), ((4.6, 0.8, 6.0), (0.7, 0.02, 1), 5.2)):
        pts = W.curve(p, d, l, (0, 0, 0), 2)
        c.tube(None, pts, [0.55, 0.44, 0.55], 'bone', t=(0, 0))
        [
            c.gore.cubes.append(
                Cube(
                    'root',
                    np.array(q) + np.array([k * 0.5 * d[2], 0.08, -k * 0.5 * d[0]]),
                    (1.2, 1.1, 1.2),
                    rot(c.j(20), c.j(40), c.j(20)),
                    'bone',
                )
            )
            for q in (pts[0], pts[-1])
            for k in (1, -1)
        ]
    c.pool((-1.5, 0.5), (23, 23), 11)
    c.save()
    return c


ALL = {'wolf': wolf, 'cat': cat, 'horse': horse, 'parrot': parrot, 'generic': generic}
if __name__ == '__main__':
    for k in sys.argv[1:] or ALL:
        ALL[k]()
