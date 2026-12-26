"""The Wailmaw: skeleton, geometry and texture details. Run build.py to regenerate everything."""

import numpy as np, random, math
from kit import kit, paint
from kit.kit import Model, rot, align_y, norm

R = random.Random(4127)


def j(a):
    return R.uniform(-a, a)


def chain(
    m,
    bone,
    pts,
    radii,
    mat='bark',
    aspect=1.0,
    hint=(0, 0, 1),
    roll=0.0,
    over=0.35,
    t=(0, 1),
    seed=None,
    jit=0.0,
    **kw,
):
    pts = [np.array(p, float) for p in pts]
    L = [np.linalg.norm(pts[i + 1] - pts[i]) for i in range(len(pts) - 1)]
    tot = sum(L)
    s = 0
    seed = R.randrange(1, 9999) if seed is None else seed
    for i, l in enumerate(L):
        d = (pts[i + 1] - pts[i]) / l
        r0, r1 = radii[i], radii[i + 1]
        r = (r0 + r1) / 2
        e = over * r
        c = (pts[i] + pts[i + 1]) / 2
        m.box(
            bone,
            c,
            (2 * r, l + 2 * e, 2 * r * aspect),
            align_y(d, roll + (j(jit) if jit else 0), hint),
            mat,
            seed=seed,
            s0=s,
            t=(t[0] + (t[1] - t[0]) * s / tot, t[0] + (t[1] - t[0]) * (s + l) / tot),
            **kw,
        )
        s += l


def curve(p, d, length, bend=(0, 0, 0), n=3):
    p = np.array(p, float)
    d = norm(d)
    out = [p]
    for i in range(n):
        d = norm(d + np.array(bend, float) / n)
        out.append(out[-1] + d * length / n)
    return out


def taper(r0, r1, n, pw=1.0):
    return [r0 + (r1 - r0) * (i / n) ** pw for i in range(n + 1)]


def spike(m, bone, pts, radii, mat, t, **kw):
    chain(m, bone, pts, radii, mat, t=t, **kw)
    a, b = np.array(pts[-2], float), np.array(pts[-1], float)
    d = b - a
    l = np.linalg.norm(d)
    chain(
        m,
        bone,
        [b - d * 0.12, b + d / l * min(1.5, l * 0.55)],
        [radii[-1] * 0.62, 0.13],
        mat,
        t=(t[1], t[1]),
        over=0,
        jit=20,
    )


def thorn(m, bone, p, d, length, r0=0.7, bend=(0, 0, 0), n=3, mat='branch', r1=0.24):
    spike(m, bone, curve(p, d, length * 0.9, bend, n), taper(r0, r1, n), mat, (0.1, 1), jit=20, over=0.2)


def limb(m, bone, length, prof, mat='bark', ox=0, oz=0, top=0.0):
    """Stacked, slightly twisted core segments. prof: (t, half width, half depth, dx, dz)."""
    sd = R.randrange(1, 9999)
    for (t0, w0, d0, x0, z0), (t1, w1, d1, x1, z1) in zip(prof, prof[1:]):
        a, b = np.array([ox + x0, top - t0 * length, oz + z0]), np.array(
            [ox + x1, top - t1 * length, oz + z1]
        )
        l = np.linalg.norm(b - a)
        m.box(
            bone,
            (a + b) / 2,
            (w0 + w1, l + 0.7, d0 + d1),
            align_y(b - a, j(9)),
            mat,
            seed=sd,
            s0=t0 * length,
            name='core',
            lv=-0.20,
        )


def fibres(
    m,
    bone,
    length,
    prof,
    n,
    r=0.55,
    mat='bark',
    twist=50,
    segs=3,
    t0=0.04,
    t1=0.96,
    ox=0,
    oz=0,
    top=0.0,
    phase=0,
    sink=0.35,
):
    T = [p[0] for p in prof]
    f = lambda t, k: float(np.interp(t, T, [p[k] for p in prof]))
    for i in range(n):
        a0 = phase + 360 * i / n + j(16)
        tw = twist * (0.6 + R.random() * 0.8) * (1 if R.random() < 0.72 else -1)
        u0 = t0 + R.random() * 0.10
        u1 = t1 - R.random() * 0.12
        pts = []
        for k in range(segs + 1):
            t = u0 + (u1 - u0) * k / segs
            a = math.radians(a0 + tw * k / segs)
            w, d = f(t, 1) - sink * r, f(t, 2) - sink * r
            pts.append((ox + f(t, 3) + math.sin(a) * w, top - t * length, oz + f(t, 4) + math.cos(a) * d))
        rr = r * (0.8 + R.random() * 0.5)
        mid = np.array(pts[len(pts) // 2])
        hint = (mid[0] - ox, 0, mid[2] - oz)
        chain(
            m,
            bone,
            pts,
            taper(rr, rr * 0.72, segs),
            mat if isinstance(mat, str) else R.choice(mat),
            hint=hint,
            aspect=0.9,
            t=(0, 0.30),
            lv=0.07 + j(0.05),
        )


def moss_lump(m, bone, c, size, n=3, spread=0.5):
    c = np.array(c, float)
    size = np.array(size, float)
    m.box(bone, c, size, rot(j(10), j(20), j(10)), 'moss')
    for _ in range(n):
        o = np.array([j(spread), j(spread) * 0.5 + 0.2, j(spread)]) * size
        s = size * (0.42 + 0.35 * R.random())
        m.box(bone, c + o, s, rot(j(22), j(40), j(22)), 'moss')


def fringe(m, bone, p, w, h, yaw=0, tilt=0):
    """A flat, ragged hanging sheet of moss or roots (alpha cut-out)."""
    r = rot(tilt, yaw, 0)
    m.box(
        bone,
        np.array(p, float) + r @ np.array([0, -h / 2, 0]),
        (w, h, 0),
        r,
        'moss_flat',
        flat=True,
        name='moss_fringe',
    )


def build():
    m = Model('wailmaw', 2)
    # skeleton
    B = m.bone
    B('root', None, (0, 0, 0))
    B('hips', 'root', (0, 38, 0), (-2, 0, 0))
    B('spine1', 'hips', (0, 41.5, 0.8), (-4, 0, 0))
    B('spine2', 'spine1', (0, 47, 0.8), (-9, 0, 0))
    B('chest', 'spine2', (0, 52.5, 0.8), (-14, 0, 0))
    B('heart', 'chest', (-0.8, 57.5, -1.6))
    B('neck1', 'chest', (0, 64, -0.4), (-22, 0, 0))
    B('neck2', 'neck1', (0, 69.4, -0.4), (-14, 0, 0))
    B('head', 'neck2', (0, 74.6, -0.4), (27, 0, 0))
    B('cheek', 'head', (0, 72.4, -2.0), (-7, 0, 0))
    B('jaw', 'head', (0, 72.4, -2.0), (-15, 0, 0))
    B('tongue1', 'jaw', (0, 69.9, -6.4), (3, 0, 0))
    B('tongue2', 'tongue1', (0, 69.9, -11.6), (-4, 0, 0))
    for s, n in ((1, 'R'), (-1, 'L')):
        B('antler_' + n, 'head', (s * 2.5, 79.4, -2.4))
        B('eye_' + n, 'head', (s * 3.85, 75.75, -7.9))
    for s, n in ((1, 'R'), (-1, 'L')):
        B('clav_' + n, 'chest', (s * 1.2, 63, -4.2), (0, s * 2, 0))
        B('arm_' + n, 'clav_' + n, (s * 10.4, 62.6, 0.2))
        B('forearm_' + n, 'arm_' + n, (s * 10.4, 47.1, 0.2))
        B('hand_' + n, 'forearm_' + n, (s * 10.4, 28.8, 0.2))
        x = s * 10.4
        for i, (dx, l, sp) in enumerate(((-2.1, 5.3, -17), (-0.72, 6.1, -5), (0.72, 5.9, 7), (2.1, 4.9, 20))):
            k = f'f{i+1}_{n}'
            B(k, 'hand_' + n, (x + s * dx, 23.0, 0.2), ((-4, 5, -2, -9)[i], 0, s * sp))
            B(k + 'b', k, (x + s * dx, 23.0 - l, 0.2), ((-24, -15, -22, -30)[i], 0, -s * sp * 0.5))
        B('th_' + n, 'hand_' + n, (x - s * 1.9, 26.7, 0.0), (8, 0, -s * 46))
        B('th_' + n + 'b', 'th_' + n, (x - s * 1.9, 22.6, 0.0), (-16, 0, s * 38))
        B('thigh_' + n, 'hips', (s * 4.3, 37, 0.4))
        B('shin_' + n, 'thigh_' + n, (s * 4.3, 19.4, 0.4))
        B('foot_' + n, 'shin_' + n, (s * 4.3, 1.0, 0.4))
        B('toes_' + n, 'foot_' + n, (s * 4.3, -1.3, -3.8))
    # hanging strands get their own bones so the game can swing them
    B('moss_L1', 'arm_L', (-9.6, 57.4, 0.8))
    B('moss_L2', 'forearm_L', (-11.6, 45.4, 1.9))
    B('moss_R1', 'forearm_R', (11.7, 45.0, 1.9))
    B('moss_N', 'neck1', (0, 67, -2.8))
    B('moss_T', 'thigh_R', (6.6, 29, 1.0))
    B('moss_B', 'chest', (-2.6, 56.5, 5.4))
    B('moss_A', 'antler_L', (-6.4, 81.6, 8.2))
    B('moss_C', 'chest', (-9.4, 63.5, 3.0))

    # pelvis and waist
    b = 'hips'
    m.box(b, (0, 0.6, 0.7), (5.2, 6.8, 4.4), rot(0, 4, 0), 'bark')
    m.box(b, (0, -2.7, -0.3), (3.8, 3.6, 3.9), rot(-6, 0, 3), 'bark')
    m.box(b, (0, 2.6, 3.0), (4.0, 5.6, 1.7), rot(8, 0, 0), 'bone')
    for s in (1, -1):
        pts = [
            (1.5, 1.4, 3.0),
            (4.4, 3.7, 2.6),
            (6.7, 5.3, 0.6),
            (6.9, 4.9, -1.9),
            (5.2, 1.9, -3.4),
            (2.6, -0.9, -3.9),
            (0.2, -2.3, -3.6),
        ]
        chain(
            m,
            b,
            [(s * x, y + (0.3 if s < 0 else 0), z) for x, y, z in pts],
            [0.8, 0.95, 1.12, 1.0, 0.72, 0.66, 0.8],
            'bone',
            aspect=0.8,
            hint=(0, 0, 1),
            t=(0, 0.35),
            jit=6,
        )
        for q in range(4):
            chain(
                m,
                b,
                [
                    (s * (1.2 + q * 1.5), 3.4 + q * 0.5, -2.0 + q * 0.3),
                    (s * (1.6 + q * 1.0), 0.4, -2.9 + q * 0.3),
                    (s * (0.8 + q * 0.8), -3.2, -2.3 + q * 0.2),
                ],
                [0.42, 0.5, 0.36],
                ('bark', 'sinew', 'bark', 'bark')[q],
                jit=12,
                lv=0.03,
            )
        m.box(b, (s * 4.1, 2.2, 0.4), (3.4, 5.0, 1.2), rot(4, s * 18, -s * 28), 'bark')
        m.box(b, (s * 3.2, -1.2, -1.2), (2.6, 4.8, 2.4), rot(-10, 0, s * 16), 'bark')
    W = [(0, 2.35, 1.9, 0, 0), (0.5, 2.15, 1.75, 0.2, 0), (1, 2.45, 2.0, 0, 0)]
    for b, h in (('spine1', 6.0), ('spine2', 6.2)):
        limb(m, b, h, W, top=h - 0.3)
        fibres(m, b, h, W, 6, 0.62, ('bark', 'bark', 'sinew'), 38, 2, 0, 1, top=h - 0.2)
        for y in (0.9, 3.7):
            m.box(b, (0, y, 2.5), (2.7, 1.9, 2.0), rot(6, 0, j(4)), 'bone')
        thorn(m, b, (0, 1.2, 3.2), (j(0.1), -0.15, 1), 2.6, 0.6, (0, 0.5, 0))
        thorn(m, b, (0, 4.0, 3.2), (j(0.1), 0.1, 1), 2.9, 0.65, (0, 0.6, 0))
    for s in (1, -1):
        chain(
            m,
            'spine1',
            [(s * 3.3, 5.6, -1.6), (s * 1.7, 2.6, -2.2), (s * 0.5, -2.2, -2.3)],
            [0.42, 0.5, 0.4],
            'sinew',
        )

    # rib cage
    b = 'chest'
    zc = -1.3
    Y = [11.0, 8.9, 6.75, 4.6, 2.45, 0.3, -1.8]
    A = [4.7, 6.3, 7.25, 7.75, 7.8, 7.3, 6.2]
    D = [3.7, 4.7, 5.35, 5.6, 5.5, 5.0, 4.1]
    E = [12, 11, 12, 15, 24, 42, 66]
    dr = [1.6, 2.3, 2.9, 3.3, 3.5, 3.1, 2.2]
    ri = [0.4, 0.7, 1.0, 1.4, 2.0, 1.2, 0]
    for s in (1, -1):
        for i in range(7):
            n = 6
            pts = []
            end = E[i] + (34 if (s > 0 and i == 3) else 0)  # one rib on the right side is snapped off
            for k in range(n + 1):
                p = k / n
                th = math.radians(168 - (168 - end) * p)
                y = Y[i] - dr[i] * min(1, p * 1.3) + ri[i] * max(0, (p - 0.72) / 0.28)
                pts.append((s * A[i] * math.sin(th), y, zc - D[i] * math.cos(th)))
            sd = R.randrange(1, 9999)
            L = 0
            for k in range(n):
                a, c = np.array(pts[k]), np.array(pts[k + 1])
                mid = (a + c) / 2
                l = np.linalg.norm(c - a)
                out = (mid[0], 0, (mid[2] - zc) * 1.7)
                tall = 1.62 - 0.16 * abs(k - 3) * 0.6
                m.box(
                    b, mid, (tall, l + 0.55, 1.05), align_y(c - a, 0, out), 'ribs', seed=sd, s0=L, name='rib'
                )
                L += l
            if s > 0 and i == 3:
                thorn(
                    m,
                    b,
                    pts[-1],
                    np.array(pts[-1]) - np.array(pts[-2]),
                    1.6,
                    0.62,
                    (0, -0.3, 0),
                    2,
                    'ribs',
                    0.2,
                )
    chain(
        m,
        b,
        [(0, 10.4, zc - 3.7), (0.1, 6.4, zc - 5.3), (0, 2.6, zc - 5.9), (0, 0.6, zc - 5.7)],
        [1.5, 1.35, 1.2, 0.9],
        'ribs',
        aspect=0.5,
        hint=(0, 0, -1),
    )
    chain(
        m,
        b,
        [(0, 0.8, zc - 5.7), (0.2, -1.6, zc - 5.2), (0.1, -3.4, zc - 4.4)],
        [0.75, 0.5, 0.25],
        'ribs',
        aspect=0.7,
        t=(0.2, 1),
    )
    m.box(b, (0, 4.6, 2.5), (10.6, 14.5, 1.2), None, 'dark', name='inner_wall')
    m.box(b, (0, 11.4, -0.2), (6.4, 2.6, 6.6), None, 'dark')
    for s, x in ((1, 2.6), (-1, 3.2), (1, 0.4)):
        chain(
            m,
            b,
            [(s * x, 11, 0.6), (s * x * 0.6 + 0.5, 6, -0.8), (s * x * 0.9, 1, 0.4), (s * 0.8, -3.0, 0.4)],
            [0.5, 0.62, 0.5, 0.42],
            'flesh',
            jit=15,
        )
    h = 'heart'
    m.box(h, (0, 0, 0), (3.2, 4.0, 2.9), rot(12, 20, 14), 'flesh')
    m.box(h, (0.7, 1.7, -0.3), (1.9, 2.0, 1.9), rot(-8, 30, 30), 'flesh')
    m.box(h, (-0.5, -1.7, -0.2), (1.8, 1.8, 1.7), rot(10, 10, -20), 'flesh')
    chain(m, h, [(0.6, 2.4, 0), (1.2, 4.0, 0.6), (0.4, 5.6, 1.2)], [0.5, 0.42, 0.4], 'flesh')
    # back: spine, shoulder blades, bark slabs
    for i in range(6):
        y = -1.6 + i * 2.35
        m.box(b, (0, y, 4.0), (2.7, 1.8, 2.3), rot(4, 0, j(5)), 'bone')
    for s in (1, -1):
        m.box(b, (s * 4.2, 7.6, 4.0), (6.6, 8.6, 1.7), rot(6, s * 17, s * 9), 'bark')
        m.box(b, (s * 4.0, 2.0, 4.0), (5.4, 5.6, 1.4), rot(-4, s * 20, -s * 10), 'bark')
        m.box(b, (s * 5.6, 9.2, 4.6), (3.6, 6.4, 1.1), rot(12, s * 24, s * 22), 'bark')
        fibres(
            m,
            b,
            11,
            [(0, 2.6, 1.0, 0, 0), (1, 2.0, 0.8, 0, 0)],
            4,
            0.55,
            'bark',
            30,
            3,
            ox=s * 4.2,
            oz=4.5,
            top=11.5,
        )
        chain(
            m,
            b,
            [(s * 0.8, 13.4, 1.6), (s * 4.6, 12.9, 1.4), (s * 8.2, 11.6, 0.8), (s * 10.2, 10.6, 0.4)],
            [2.7, 2.6, 2.3, 1.9],
            'bark',
            aspect=1.1,
            jit=8,
        )
        for k in range(3):
            chain(
                m,
                b,
                [
                    (s * 0.6, 14.0 - k * 0.5, 0.2 + k * 1.5),
                    (s * 5.0, 14.3 - k * 0.7, 0.4 + k * 1.2),
                    (s * 9.6, 11.8 - k * 0.6, 0.2 + k * 0.8),
                ],
                [0.7, 0.8, 0.55],
                R.choice(('bark', 'sinew')),
                jit=10,
            )
    m.box(b, (0, 11.8, 1.2), (6.6, 4.8, 6.0), rot(-8, 0, 0), 'bark')
    # spine thorns, growing larger towards the hump
    for y, l, sx in (
        (-1, 2.6, 0.2),
        (1.6, 3.2, -0.3),
        (4.0, 3.6, 0.2),
        (6.4, 4.4, -0.2),
        (8.8, 5.0, 0.3),
        (11.0, 5.2, -0.1),
        (12.8, 4.6, 0.25),
    ):
        thorn(m, b, (sx, y, 4.8), (sx * 0.5 + j(0.12), 0.35 + y * 0.03, 1), l, 0.78, (0, 0.55, -0.1))
    for x, y, z, l in (
        (-3.4, 13.4, 2.6, 3.8),
        (3.2, 13.2, 2.8, 3.4),
        (-6.8, 12.4, 2.6, 3.4),
        (6.6, 12.0, 2.4, 3.0),
        (-8.8, 11.6, 2.0, 2.6),
        (5.2, 9.6, 5.2, 3.0),
        (-5.4, 7.4, 5.4, 3.0),
    ):
        thorn(m, b, (x, y, z), (x * 0.05, 0.9, 0.75), l, 0.6, (0, 0.2, 0.2))
    # the dead branches on its left shoulder blade, and a broken stump on the right
    main = curve((-5.6, 12.0, 3.4), (-0.30, 0.82, 0.62), 16, (-0.35, 0.75, -0.55), 6)
    spike(m, b, main, taper(1.15, 0.36, 6), 'branch', (0, 0.9), jit=14, over=0.25)
    for i, d, l, r in (
        (1, (0.35, 1, -0.15), 5.2, 0.62),
        (2, (-0.75, 0.45, 0.75), 6.6, 0.66),
        (3, (0.55, 0.9, 0.1), 4.6, 0.5),
        (4, (-0.8, 0.5, 0.2), 4.2, 0.45),
    ):
        thorn(m, b, main[i], d, l, r, (0, 0.5, -0.1), 3)
    low = curve((-8.0, 10.2, 3.6), (-0.75, 0.15, 0.75), 8, (0.0, 0.9, 0.1), 4)
    chain(m, b, low, taper(0.9, 0.3, 4), 'branch', t=(0, 1), jit=14)
    thorn(m, b, low[2], (-0.5, -0.2, 1), 3.0, 0.42, (0, 0.4, 0), 2)
    stump = curve((5.0, 12.2, 3.6), (0.25, 0.85, 0.6), 5.5, (0.1, 0.1, -0.2), 2)
    chain(m, b, stump, [1.15, 1.0, 0.85], 'branch', t=(0, 0.3))
    thorn(m, b, stump[1], (0.8, 0.5, 0.4), 3.6, 0.5, (0, 0.5, 0))
    thorn(m, b, stump[2], (-0.1, 1, 0.1), 1.6, 0.5, (0, 0, 0), 2)
    # moss: heavy on the left shoulder and hump
    for c, z in (
        ((-7.6, 13.0, 0.8), (5.0, 2.6, 4.8)),
        ((-4.0, 14.4, 1.6), (4.4, 1.9, 4.2)),
        ((-9.2, 11.6, 1.6), (3.0, 3.0, 3.6)),
        ((3.4, 14.0, 1.8), (2.4, 1.0, 2.2)),
        ((-4.6, 9.6, 5.0), (2.6, 2.6, 1.2)),
    ):
        moss_lump(m, b, c, z)
    for p, w, h, y in (
        ((-9.4, 11.6, -1.6), 4.0, 4.6, 10),
        ((-6.4, 12.6, -2.0), 3.6, 3.4, -8),
        ((-10.4, 11.0, 1.0), 4.0, 4.4, 84),
    ):
        fringe(m, b, p, w, h, y, 6)

    # neck
    N = [(0, 2.5, 2.6, 0, 0.2), (0.5, 2.15, 2.3, 0, 0), (1, 2.1, 2.2, 0, 0)]
    for b, h, r in (('neck1', 6.4, 0.62), ('neck2', 6.2, 0.56)):
        limb(m, b, h, N, top=h - 0.4)
        fibres(m, b, h, N, 7, r, ('bark', 'sinew', 'bark', 'flesh'), 26, 2, 0, 1, top=h - 0.3)
        for y in (1.2, 3.9):
            m.box(b, (0, y, 2.7), (2.2, 1.7, 1.7), rot(8, 0, j(5)), 'bone')
    for s in (1, -1):
        chain(
            m,
            'neck1',
            [(s * 3.4, -1.2, -2.8), (s * 2.5, 2.8, -3.0), (s * 2.2, 5.6, -2.5)],
            [0.44, 0.5, 0.42],
            'sinew',
        )
        chain(
            m,
            'neck2',
            [(s * 2.2, 0, -2.4), (s * 2.3, 3, -2.0), (s * 2.7, 5.4, -1.2)],
            [0.42, 0.46, 0.5],
            'sinew',
        )
        chain(
            m,
            'neck1',
            [(s * 1.0, -1.6, -3.4), (s * 1.1, 2.4, -3.3), (s * 0.9, 5.6, -2.6)],
            [0.36, 0.42, 0.36],
            'sinew',
        )
    for b, y, l, x in (
        ('neck1', 0.4, 4.4, 0.3),
        ('neck1', 2.6, 4.8, -0.3),
        ('neck1', 4.8, 4.2, 0.2),
        ('neck2', 1.6, 4.0, -0.2),
        ('neck2', 3.8, 3.2, 0.3),
    ):
        thorn(m, b, (x, y, 3.0), (x * 0.6, 0.25, 1), l, 0.7, (0, 0.6, -0.1))
    for x, y, d, l in (
        (2.0, 3.0, (0.9, 0.3, 0.5), 2.8),
        (-2.0, 1.8, (-0.9, 0.4, 0.5), 3.0),
        (-1.9, 4.6, (-0.9, 0.3, 0.6), 2.4),
    ):
        thorn(m, 'neck1', (x, y, 1.0), d, l, 0.45, (0, 0.5, 0))
    moss_lump(m, 'neck1', (-1.4, 2.0, 2.2), (2.8, 3.8, 1.8), 2)
    moss_lump(m, 'neck2', (0.6, 2.2, 2.0), (2.4, 2.6, 1.4), 1)

    # skull (local origin at the back of the head, snout towards -Z)
    b = 'head'
    m.box(b, (0, 1.5, -3.0), (8.0, 6.8, 6.8), None, 'bone', name='cranium')
    m.box(b, (0, 5.1, -3.6), (6.2, 1.3, 6.4), rot(-4, 0, 0), 'bone', name='cranium')
    m.box(b, (0, 5.9, -3.6), (3.0, 0.9, 5.4), rot(-5, 0, 0), 'bone', name='crest')
    m.box(b, (0, 1.0, 1.0), (6.2, 5.2, 1.8), None, 'bone', name='occiput')
    m.box(b, (0, 3.5, -7.9), (6.6, 3.0, 5.0), rot(-13, 0, 0), 'bone', name='forehead')
    m.box(b, (0, 0.8, -7.6), (4.4, 4.6, 5.0), None, 'dark', name='socket')
    for s in (1, -1):
        n_ = norm((s * 0.85, 0.03, -0.52))
        up = np.array([0, 1.0, 0])
        e2 = norm(np.cross(up, n_))
        up = np.cross(n_, e2)
        C = np.array([s * 3.85, 1.15, -7.5])
        fr = np.stack([e2, up, n_], 1)
        m.box(b, C - n_ * 0.95, (4.6, 4.6, 1.1), fr, 'dark', name='socket')
        for k in range(10):  # bony rim, thicker towards the brow
            a_ = math.radians(36 * k + 18)
            rad = 2.55
            p_ = C + rad * (math.cos(a_) * e2 + math.sin(a_) * up)
            tn = -math.sin(a_) * e2 + math.cos(a_) * up
            th = 1.05 + 0.35 * max(0, math.sin(a_))
            m.box(
                b,
                p_ + n_ * 0.05,
                (th, 1.95, 1.7),
                np.stack([np.cross(tn, n_), tn, n_], 1),
                'bone',
                name='orbit',
                seed=77,
            )
        m.box(
            'eye_' + ('R' if s > 0 else 'L'), n_ * 0.12, (0.74, 0.74, 0.74), fr, 'eye', glow=True, name='eye'
        )
        m.box(b, (s * 3.3, 4.0, -7.4), (2.0, 1.3, 5.6), rot(-9, s * 20, -s * 10), 'bone', name='brow')
        m.box(b, (s * 3.6, -1.75, -6.6), (1.8, 1.5, 6.4), rot(3, s * 15, 0), 'bone', name='zygoma')
        m.box(b, (s * 4.1, -1.7, -3.0), (1.3, 1.5, 4.6), rot(-6, -s * 3, 0), 'bone', name='arch')
        m.box(b, (s * 3.5, -1.9, -0.9), (1.9, 2.8, 2.6), None, 'bone', name='hinge')
    m.box(b, (0, 1.95, -12.6), (5.0, 3.4, 6.6), rot(-10, 0, 0), 'bone', name='nasal')
    m.box(b, (0, 1.05, -16.8), (4.1, 2.6, 3.6), rot(-12, 0, 0), 'bone', name='nasal')
    m.box(b, (0, 2.95, -13.2), (2.4, 1.0, 8.2), rot(-11, 0, 0), 'bone', name='nasal_ridge')
    m.box(b, (0, -0.95, -11.7), (5.9, 3.3, 6.8), rot(0, 0, 0), 'bone', name='maxilla')
    m.box(b, (0, -1.15, -16.6), (4.9, 2.7, 4.6), None, 'bone', name='maxilla')
    m.box(b, (0, -1.75, -19.3), (4.3, 1.6, 1.8), rot(6, 0, 0), 'bone', name='premaxilla')
    m.box(b, (0, 0.45, -18.6), (3.4, 2.4, 1.6), None, 'dark', name='nostril')
    m.box(b, (0, 1.95, -18.5), (2.0, 0.9, 2.4), rot(-20, 0, 0), 'bone', name='nasal_tip')
    m.box(b, (0, 0.4, -19.35), (0.7, 2.3, 0.6), rot(-6, 0, 0), 'bone', name='septum')
    for s in (1, -1):
        m.box(b, (s * 1.95, 0.1, -18.9), (0.8, 2.4, 1.7), rot(-8, 0, -s * 7), 'bone', name='nostril_rim')

    # upper teeth
    def tooth(bn, p, l, w, d, tilt=0, lean=0, up=1):
        r = rot(tilt, 0, lean)
        p = np.array(p, float)
        y = r @ np.array([0, -up, 0])
        sd = R.randrange(1, 9999)
        m.box(
            bn,
            p + y * l * 0.32,
            (w, l * 0.72, d),
            r,
            'tooth',
            seed=sd,
            t=(0, 0.7) if up > 0 else (0.7, 0),
            name='tooth',
        )
        m.box(
            bn,
            p + y * l * 0.80,
            (w * 0.62, l * 0.44, d * 0.62),
            r,
            'tooth',
            seed=sd,
            t=(0.7, 1) if up > 0 else (1, 0.7),
            name='tooth',
        )

    for i in range(6):
        x = -1.9 + i * 0.76
        tooth(b, (x, -2.4, -19.75 + abs(x) * 0.22), 1.9 + j(0.3), 0.7, 0.75, j(6), x * 2.5)
    for s in (1, -1):
        tooth(b, (s * 2.25, -2.3, -18.2), 3.3, 0.95, 0.95, 6, s * 5)
        for i in range(7):
            tooth(
                b,
                (s * (2.5 + i * 0.06), -2.45, -16.6 + i * 1.42),
                1.4 + R.random() * 1.0,
                0.72,
                0.85,
                j(8),
                s * 4,
            )
    # bark and roots gripping the back of the skull, from which the antlers grow
    for s in (1, -1):
        m.box(b, (s * 3.0, 4.2, -1.0), (2.9, 3.6, 3.8), rot(8, s * 14, s * 12), 'branch')
        m.box(b, (s * 3.9, 1.8, -0.2), (1.2, 4.4, 2.6), rot(-6, s * 6, -s * 4), 'branch')
        chain(
            m,
            b,
            [(s * 2.8, 5.4, -3.4), (s * 2.9, 4.9, -5.8), (s * 3.5, 3.9, -7.6)],
            [0.62, 0.5, 0.3],
            'branch',
            t=(0, 0.8),
        )
        chain(
            m,
            b,
            [(s * 4.3, 3.0, -1.8), (s * 4.5, 0.8, -3.0), (s * 4.4, -0.9, -3.6)],
            [0.55, 0.5, 0.3],
            'branch',
            t=(0, 0.8),
        )
    m.box(b, (0, 4.4, 0.6), (5.2, 2.6, 2.6), rot(10, 0, 0), 'branch')
    thorn(m, b, (1.2, 5.6, 0.4), (0.2, 0.8, 0.6), 2.8, 0.5)
    thorn(m, b, (-0.9, 5.4, 1.2), (-0.2, 0.5, 1), 3.2, 0.55)
    # antlers are laid out in the resting-head frame (snout 38 degrees down) and turned into head space
    H = rot(36, 0, 0)

    def ant(bn, base, start, d, length, bend, n, r0, r1, tines):
        pts = curve(start, H @ norm(d), length, H @ np.array(bend, float), n)
        spike(m, bn, pts, taper(r0, r1, n, 0.85), 'branch', (0, 0.8), jit=12, over=0.22)
        for at, dd, l, r, bd, sub in tines:
            i = int(at)
            p = pts[i] + (pts[min(i + 1, n)] - pts[i]) * (at - i)
            q = curve(p, H @ norm(dd), l, H @ np.array(bd, float), 3)
            spike(m, bn, q, taper(r, 0.24, 3), 'branch', (0.25, 1), jit=14, over=0.2)
            for k, sd, sl in sub:
                thorn(m, bn, q[k], H @ norm(sd), sl, r * 0.66, H @ np.array((0, 0.5, 0)), 2)

    # its right antler: upright, forked, with a low side branch
    ant(
        'antler_R',
        b,
        (0.1, -0.2, 0.2),
        (0.50, 0.92, 0.10),
        17.5,
        (0.10, 1.0, -0.75),
        7,
        1.18,
        0.40,
        [
            (
                0.5,
                (0.80, 0.10, -0.70),
                7.2,
                0.56,
                (0, 1.2, 0.2),
                [(1, (0.9, 0.2, 0.3), 3.0), (2, (0.2, 0.9, -0.6), 2.4)],
            ),
            (
                2.2,
                (-0.45, 1, 0.35),
                7.4,
                0.58,
                (0.2, 0.5, -0.5),
                [(1, (-0.8, 0.5, 0.5), 2.8), (2, (0.4, 0.9, 0.2), 2.6)],
            ),
            (
                3.6,
                (0.95, 0.55, 0.15),
                6.0,
                0.50,
                (-0.2, 1.1, 0),
                [(1, (0.9, -0.1, 0.4), 2.4), (2, (0.5, 0.7, -0.6), 2.0)],
            ),
            (5.0, (-0.70, 0.75, -0.25), 4.2, 0.40, (0.2, 0.7, 0), []),
            (5.8, (0.7, 0.8, 0.1), 3.0, 0.32, (0, 0.4, 0), []),
        ],
    )
    # its left antler: long, swept back
    ant(
        'antler_L',
        b,
        (-0.1, -0.2, 0.2),
        (-0.55, 0.55, 0.45),
        25.5,
        (-0.15, 0.95, 1.05),
        9,
        1.36,
        0.40,
        [
            (0.8, (-0.15, 1, -0.45), 7.0, 0.60, (0, 0.3, 0.3), [(2, (0.7, 0.7, -0.3), 2.6)]),
            (
                2.4,
                (0.20, 1, -0.20),
                9.6,
                0.66,
                (-0.2, 0.5, 0.5),
                [(1, (0.80, 0.65, 0.1), 3.8), (2, (-0.7, 0.75, -0.3), 3.4)],
            ),
            (
                3.6,
                (-0.85, -0.05, 0.50),
                8.2,
                0.60,
                (0.1, 1.1, 0.3),
                [(1, (-0.5, -0.35, 0.8), 3.4), (2, (-0.9, 0.3, -0.3), 3.0)],
            ),
            (
                5.4,
                (0.35, 0.55, 0.9),
                6.4,
                0.50,
                (-0.2, 0.8, 0),
                [(1, (0.8, 0.2, 0.5), 2.6), (2, (0, 0.3, 1), 2.4)],
            ),
            (6.6, (-0.85, 0.55, -0.2), 5.0, 0.44, (0.2, 0.8, 0), [(2, (-0.9, 0.1, 0.5), 2.0)]),
            (7.8, (0.5, 0.8, 0.1), 3.4, 0.34, (0, 0.4, 0), []),
        ],
    )
    # jaw
    b = 'jaw'
    for s in (1, -1):
        m.box(b, (s * 3.45, -1.5, -0.3), (1.3, 5.0, 3.6), rot(10, 0, -s * 3), 'bone', name='ramus')
        m.box(b, (s * 3.5, -3.6, -1.6), (1.4, 2.8, 4.0), rot(-6, s * 3, 0), 'bone', name='ramus')
        chain(
            m,
            b,
            [(s * 3.35, -3.7, -2.6), (s * 2.95, -4.0, -7.4), (s * 2.2, -3.8, -12.0), (s * 1.35, -3.5, -15.8)],
            [0.72, 0.68, 0.64, 0.62],
            'bone',
            aspect=1.75,
            hint=(0, 1, 0),
            t=(0, 0.15),
            name='mandible',
        )
        for i in range(8):
            z = -4.8 - i * 1.36
            tooth(
                b,
                (s * (3.2 + z * 0.062 - 0.2), -3.0 - 0.05 * i, z),
                1.3 + R.random() * 1.1,
                0.66,
                0.8,
                j(9),
                -s * 5,
                -1,
            )
        tooth(b, (s * 1.75, -2.9, -15.5), 2.9, 0.85, 0.85, -8, s * 4, -1)
    m.box(b, (0, -3.55, -16.0), (3.3, 1.8, 2.2), rot(-8, 0, 0), 'bone', name='chin')
    for i in range(5):
        x = -1.3 + i * 0.65
        tooth(b, (x, -2.8, -16.75 + abs(x) * 0.25), 1.6 + j(0.25), 0.6, 0.65, -10 + j(6), -x * 3, -1)
    m.box(b, (0, -3.7, -7.6), (4.9, 0.5, 11.4), rot(1, 0, 0), 'dark', name='mouth_floor')
    m.box('tongue1', (0, 0, -2.6), (2.3, 0.85, 5.8), None, 'flesh', name='tongue')
    m.box('tongue2', (0, 0, -2.6), (1.75, 0.65, 5.6), None, 'flesh', name='tongue')
    m.box('tongue2', (0, -0.05, -5.6), (1.1, 0.5, 1.6), None, 'flesh', name='tongue')
    b = 'cheek'
    for s in (1, -1):
        for z, l, r in ((-2.6, 4.4, 0.5), (-3.9, 4.0, 0.42), (-5.1, 3.5, 0.36), (-6.4, 2.9, 0.3)):
            m.box(
                b,
                (s * (3.35 + z * 0.04), -1.9, z),
                (r * 1.1, l, r * 2.1),
                rot(j(8), 0, j(5)),
                'flesh',
                name='cheek',
            )
        m.box(b, (s * 3.2, -1.6, -2.4), (0.8, 3.4, 3.0), None, 'flesh', name='cheek')
    m.box(b, (0, -1.6, -1.4), (5.6, 3.2, 2.2), None, 'dark', name='throat')

    # arms
    for s, n in ((1, 'R'), (-1, 'L')):
        b = 'clav_' + n
        chain(
            m,
            b,
            [(0, 0, -0.4), (s * 4.2, 0.9, -0.2), (s * 8.6, 0.4, 2.4)],
            [0.72, 0.62, 0.78],
            'bone',
            jit=8,
            t=(0, 0.5),
        )
        b = 'arm_' + n
        L = 15.5
        P = [
            (0, 2.2, 2.3, 0, 0),
            (0.22, 2.15, 2.2, s * 0.25, 0),
            (0.55, 1.75, 1.8, 0, 0.1),
            (0.85, 1.6, 1.65, 0, 0),
            (1, 1.75, 1.8, 0, 0),
        ]
        limb(m, b, L, P)
        fibres(m, b, L, P, 6, 0.66, ('bark', 'bark', 'bark', 'sinew'), 58, 4, phase=s * 20)
        m.box(b, (s * 0.2, 0.1, 0), (4.9, 4.6, 5.0), rot(12, 20, s * 14), 'bark')
        m.box(b, (s * 1.2, -1.2, 0.2), (3.6, 5.2, 4.2), rot(-6, -16, s * 10), 'bark')
        for k in range(4):
            chain(
                m,
                b,
                [
                    (s * (1.0 + j(0.8)), 2.0, -1.6 + k * 1.1),
                    (s * (2.7 + j(0.3)), -0.6, -1.8 + k * 1.2),
                    (s * (1.9 + j(0.3)), -4.8 - j(1), -1.2 + k * 0.8),
                ],
                [0.6, 0.66, 0.4],
                'bark',
                jit=12,
            )
        if s < 0:
            moss_lump(m, b, (-1.4, 1.5, 0.3), (4.4, 2.8, 4.8), 4, 0.5)
            moss_lump(m, b, (-2.3, -1.4, 0.6), (1.8, 2.6, 2.6), 2)
        else:
            moss_lump(m, b, (1.4, 2.0, 1.0), (3.0, 1.6, 3.2), 2)
        thorn(m, b, (s * 1.8, -7.0, 0.6), (s * 0.9, 0.5, 0.3), 2.8, 0.5, (0, 0.5, 0))
        thorn(m, b, (s * 0.4, -10.5, 1.6), (s * 0.2, 0.3, 1), 2.6, 0.5, (0, 0.6, 0))
        m.box(b, (s * 1.6, -12.6, 0.9), (1.2, 4.6, 2.0), rot(-6, s * 30, s * 12), 'bark')
        b = 'forearm_' + n
        L = 18.3
        m.box(b, (0, 0.3, 0.1), (3.1, 3.0, 3.1), rot(0, 28, s * 6), 'bark', lv=-0.08)
        chain(
            m,
            b,
            [(s * 0.6, -1, -0.7), (s * 1.2, -6.5, -1.0), (s * 1.0, -12.5, -0.8), (s * 0.5, -18, -0.2)],
            [1.15, 1.25, 1.0, 0.95],
            'bark',
            jit=10,
            lv=-0.05,
        )
        chain(
            m,
            b,
            [(-s * 0.6, -0.8, 1.0), (-s * 1.3, -6.0, 1.5), (-s * 1.1, -12, 1.1), (-s * 0.3, -18, 0.3)],
            [1.05, 1.15, 0.92, 0.9],
            'bark',
            jit=10,
            lv=-0.05,
        )
        F = [(0, 1.9, 2.0, 0, 0), (0.35, 2.2, 2.2, 0, 0), (0.7, 1.8, 1.8, 0, 0), (1, 1.3, 1.3, 0, 0)]
        fibres(m, b, L, F, 8, 0.5, ('bark', 'sinew', 'bark', 'root'), 80, 5, sink=0.2, t0=-0.04)
        fibres(m, b, L * 0.55, F, 5, 0.62, ('bark', 'bark', 'sinew'), 40, 3, sink=0.1, t0=-0.06, phase=33)
        thorn(m, b, (s * 0.5, 0.8, 1.3), (s * 0.55, 0.85, 0.75), 6.6, 1.05, (s * 0.1, 0.9, -0.6), 4)
        thorn(m, b, (s * 1.6, -5.6, 0.6), (s * 0.95, 0.55, 0.35), 4.2, 0.72, (0, 0.9, 0), 3)
        thorn(m, b, (s * 1.2, -10.8, 1.2), (s * 0.5, 0.5, 0.85), 3.4, 0.58, (0, 0.7, 0))
        thorn(m, b, (-s * 1.2, -8.0, 1.2), (-s * 0.6, 0.4, 0.8), 2.6, 0.48, (0, 0.6, 0))
        thorn(m, b, (s * 1.3, -14, -0.3), (s * 0.9, 0.6, -0.1), 2.2, 0.42)
        if s < 0:
            moss_lump(m, b, (-1.6, -2.4, 0.8), (1.8, 2.6, 2.2), 2)
        # hand: palm facing back, thumb towards the body
        b = 'hand_' + n
        m.box(b, (0, -0.3, 0), (2.6, 2.6, 2.3), rot(0, 18, 0), 'bark')
        m.box(b, (0, -2.7, 0.15), (3.1, 4.2, 1.15), None, 'bark', lv=-0.18)
        for i, dx in enumerate((-2.1, -0.72, 0.72, 2.1)):
            chain(
                m,
                b,
                [(s * dx * 0.35, -0.2, -0.35), (s * dx * 0.72, -3.0, -0.6), (s * dx, -5.8, 0)],
                [0.56, 0.55, 0.64],
                R.choice(('bark', 'sinew')),
                jit=8,
                lv=0.05,
            )
            k = f'f{i+1}_{n}'
            l = (5.3, 6.1, 5.9, 4.9)[i]
            r = (0.62, 0.66, 0.64, 0.57)[i]
            m.box(k, (0, -0.05, 0), (r * 2.5, 1.5, r * 2.5), rot(j(10), j(20), 0), 'bark', lv=0.06)
            chain(
                m,
                k,
                [(0, -0.3, 0), (0, -l * 0.5, -0.22), (0, -l, 0)],
                [r, r * 0.82, r * 0.9],
                'bark',
                t=(0, 0.2),
                jit=6,
            )
            q = k + 'b'
            g = (4.4, 5.0, 4.8, 4.0)[i]
            m.box(q, (0, 0, 0), (r * 2.35, 1.35, r * 2.35), rot(j(12), j(25), 0), 'bark', lv=0.06)
            chain(
                m,
                q,
                [(0, -0.2, 0), (0, -g * 0.55, -0.1), (0, -g, 0.12)],
                [r * 0.84, r * 0.72, r * 0.76],
                'bark',
                t=(0.2, 0.5),
                jit=6,
            )
            c = curve((0, -g + 0.2, 0.05), (0, -1, -0.05), (5.8, 6.7, 6.3, 5.4)[i], (0, -0.1, 1.35), 5)
            spike(
                m,
                q,
                c,
                [r * 0.82, r * 0.76, r * 0.64, r * 0.48, r * 0.32, 0.13],
                'claw',
                (0, 1),
                aspect=1.15,
                over=0.2,
                name='claw',
            )
        k = 'th_' + n
        m.box(k, (0, -0.1, 0), (1.7, 1.6, 1.7), rot(0, 15, 0), 'bark', lv=0.05)
        chain(m, k, [(0, 0, 0), (0, -2.0, -0.1), (0, -4.1, 0)], [0.68, 0.6, 0.64], 'bark', t=(0, 0.3))
        m.box(k + 'b', (0, 0, 0), (1.5, 1.3, 1.5), rot(5, 25, 0), 'bark', lv=0.05)
        chain(m, k + 'b', [(0, -0.1, 0), (0, -2.2, 0)], [0.58, 0.56], 'bark', t=(0.3, 0.5))
        spike(
            m,
            k + 'b',
            curve((0, -2.0, 0), (0, -1, 0), 5.2, (s * 0.25, -0.1, 1.0), 4),
            [0.58, 0.52, 0.42, 0.3, 0.14],
            'claw',
            (0, 1),
            over=0.2,
            name='claw',
        )

    # legs
    for s, n in ((1, 'R'), (-1, 'L')):
        b = 'thigh_' + n
        L = 17.6
        P = [
            (0, 2.4, 2.7, 0, 0),
            (0.2, 2.6, 2.75, s * 0.25, 0.1),
            (0.5, 2.0, 2.2, 0, 0.1),
            (0.8, 1.7, 1.85, 0, 0),
            (1, 1.95, 2.05, 0, 0),
        ]
        limb(m, b, L, P, top=0.8)
        fibres(m, b, L, P, 9, 0.66, ('bark', 'bark', 'bark', 'sinew'), 46, 4, phase=s * 10, top=0.8)
        m.box(b, (s * 2.35, -3.6, -0.4), (0.9, 8.2, 2.3), rot(0, s * 12, s * 9), 'bark', name='shard')
        m.box(b, (s * 2.9, -0.4, -0.9), (0.8, 5.0, 1.4), rot(-6, s * 20, s * 15), 'bark', name='shard')
        m.box(b, (s * 2.3, -8.2, 0.9), (0.85, 5.4, 1.6), rot(12, -s * 10, s * 20), 'bark', name='shard')
        thorn(m, b, (s * 2.4, -9.4, 0), (s * 0.95, 0.6, 0.1), 3.2, 0.62, (0, 0.5, 0))
        thorn(m, b, (s * 1.4, -13, 1.6), (s * 0.4, 0.3, 1), 2.6, 0.5, (0, 0.5, 0))
        if s > 0:
            moss_lump(m, b, (1.9, -7.8, -1.6), (2.2, 2.8, 2.0), 3)
        m.box(b, (0, -17.0, -0.1), (3.6, 3.4, 3.8), rot(0, 8, 0), 'bark')
        b = 'shin_' + n
        L = 18.4
        m.box(b, (0, 0.2, -1.95), (2.9, 3.1, 1.4), rot(6, 0, 0), 'bone', name='kneecap')
        m.box(b, (0, 0.2, -2.2), (2.0, 3.9, 1.2), rot(6, 0, 0), 'bone', name='kneecap')
        m.box(b, (0, 0.2, -2.2), (3.6, 2.0, 1.1), rot(6, 0, 0), 'bone', name='kneecap')
        m.box(b, (0, 0.1, -2.65), (1.9, 2.1, 0.9), rot(6, 0, 0), 'bone', name='kneecap')
        m.box(b, (0, -0.6, 0.2), (3.3, 3.4, 3.2), rot(0, -14, 0), 'root', lv=-0.08)
        chain(
            m,
            b,
            [(-s * 0.4, -1, -0.7), (-s * 0.6, -6.5, -1.1), (-s * 0.3, -13, -0.6), (0, -18.5, 0)],
            [1.4, 1.22, 1.05, 1.15],
            'root',
            jit=8,
        )
        chain(
            m,
            b,
            [(s * 0.9, -1, 1.0), (s * 2.1, -5.5, 2.7), (s * 1.8, -11.5, 2.2), (s * 0.4, -17.8, 0.5)],
            [1.0, 1.08, 0.92, 0.9],
            'root',
            jit=10,
        )
        chain(
            m,
            b,
            [(-s * 1.1, -2, 1.2), (-s * 1.9, -8.0, 1.0), (-s * 1.1, -13.5, 0.8), (-s * 0.3, -18, 0.4)],
            [0.7, 0.75, 0.62, 0.6],
            'root',
            jit=10,
        )
        F = [(0, 1.9, 2.0, 0, 0), (0.4, 2.1, 2.2, 0, 0.3), (0.8, 1.6, 1.6, 0, 0.1), (1, 1.4, 1.4, 0, 0)]
        fibres(m, b, L, F, 6, 0.4, ('root', 'root', 'bark'), 80, 5, sink=0.15)
        thorn(m, b, (s * 2.2, -7.0, 1.6), (s * 0.8, -0.1, 0.6), 2.8, 0.5, (0, 0.8, 0))
        chain(
            m,
            b,
            [(s * 1.6, -10.5, 2.2), (s * 2.6, -13.2, 3.0), (s * 2.9, -16.0, 2.8)],
            [0.42, 0.34, 0.16],
            'root',
            t=(0.2, 1),
        )
        b = 'foot_' + n
        m.box(b, (0, -0.6, 0.1), (3.3, 3.2, 3.5), rot(0, 10, 0), 'root')
        m.box(b, (0, -1.9, -1.4), (4.2, 1.9, 3.8), rot(-14, 0, 0), 'root')
        for dx, tx, l in ((-1.55, -4.5, 9.8), (0.05, 0.35, 11.4), (1.6, 4.9, 9.4)):
            chain(
                m,
                b,
                [(s * dx * 0.45, 0.4, -0.9), (s * dx * 0.85, -1.3, -2.8), (s * dx * 1.25, -2.35, -4.4)],
                [1.15, 1.2, 1.12],
                'root',
                jit=8,
            )
            q = 'toes_' + n
            e = np.array([s * tx, -0.95, -l + 3.8])
            a = np.array([s * dx * 1.25, -0.15, -0.2])
            mid = a + (e - a) * 0.45 + np.array([0, 0.75, 0])
            pre = a + (e - a) * 0.78 + np.array([0, 0.30, 0])
            chain(m, q, [a, mid, pre], [1.12, 0.98, 0.74], 'root', t=(0, 0.55), jit=8)
            spike(
                m,
                q,
                [pre, e, e + (e - pre) * 0.42 + np.array([0, -0.12, 0])],
                [0.70, 0.48, 0.24],
                'claw',
                (0, 1),
                over=0.25,
                name='claw',
            )
        chain(
            m,
            b,
            [(0, -0.6, 1.2), (s * 0.5, -2.2, 3.6), (s * 0.9, -3.0, 6.2), (s * 1.1, -3.25, 8.2)],
            [1.1, 0.95, 0.62, 0.2],
            'root',
            t=(0, 1),
            jit=8,
        )
        chain(
            m,
            b,
            [(s * 1.0, -0.8, 0.2), (s * 3.4, -2.4, 0.4), (s * 5.6, -3.05, 0.2), (s * 7.2, -3.2, -0.4)],
            [0.9, 0.78, 0.52, 0.18],
            'root',
            t=(0, 1),
            jit=8,
        )
        chain(
            m,
            b,
            [(-s * 1.0, -1.2, 0.6), (-s * 2.8, -2.7, 1.6), (-s * 4.2, -3.2, 2.2)],
            [0.7, 0.5, 0.18],
            'root',
            t=(0, 1),
        )

    # hanging moss
    for bn, items in {
        'moss_L1': [(0, 0, 0, 4.4, 9.0, 60), (0.5, 0.4, 1.0, 3.4, 7.0, -20), (-0.6, 0.5, -1.2, 3.0, 6.0, 5)],
        'moss_L2': [(0, 0, 0, 3.0, 8.5, 40), (0.3, 0.3, -0.8, 2.4, 6.0, -35)],
        'moss_R1': [(0, 0, 0, 3.0, 9.0, -50), (0.2, 0, -0.6, 2.4, 6.5, 30)],
        'moss_N': [(0, 0, 0, 5.0, 8.5, 0), (0.8, 0.6, 1.2, 4.0, 7.0, 55), (-1.0, 0.8, 1.6, 3.6, 6.0, -50)],
        'moss_T': [(0, 0, 0, 2.8, 9.0, 80), (-0.4, 0.2, -0.7, 2.2, 6.5, 20)],
        'moss_B': [(0, 0, 0, 6.4, 8.5, 0), (5.4, 1.0, 0, 5.0, 7.0, 10), (2.8, 0.4, 0.5, 4.4, 9.5, -8)],
        'moss_A': [(0, 0, 0, 2.6, 7.5, 70), (0.2, 0, 0.4, 2.2, 5.5, -10)],
        'moss_C': [(0, 0, 0, 5.0, 7.5, 30), (1.0, 0.6, 1.4, 4.0, 6.0, 80)],
    }.items():
        for x, y, z, w, h, yw in items:
            fringe(m, bn, (x, y, z), w, h, yw)
    rest_pose(m)
    return m


# resting stance, solved with IK so it matches the reference picture
REST = dict(
    ankle_L=(-8.6, 3.5, -7.5),
    ankle_R=(9.6, 3.5, 6.0),
    wrist_L=(-19.5, 30.5, -4.5),
    wrist_R=(16.5, 31.0, -14.5),
)


def rest_pose(m):
    def put(name, r):
        m.bones[name].rot = kit.euler(r)

    for s, n in ((1, 'R'), (-1, 'L')):
        M = m.matrices()
        u, l, w = kit.two_bone(
            m, M['hips'], 'thigh_' + n, 'shin_' + n, 'foot_' + n, REST['ankle_' + n], (s * 0.38, 0, -1), True
        )
        put('thigh_' + n, u)
        put('shin_' + n, l)
        put('foot_' + n, w.T @ rot(0, -s * (16 if s > 0 else 12), 0))
        u, l, w = kit.two_bone(
            m, M['clav_' + n], 'arm_' + n, 'forearm_' + n, 'hand_' + n, REST['wrist_' + n], (s * 0.75, 0, 0.8)
        )
        put('arm_' + n, u)
        put('forearm_' + n, l)
        put('hand_' + n, w.T @ align_y((s * 0.05, -1, -0.12), 0, (-s * 0.55, 0, 0.8)))
    M = m.matrices()
    for b in [b for b in m.order if b.startswith('moss_')]:
        put(b, M[m.bones[b].parent][:3, :3].T)  # strands hang straight down


# texture details painted by 3D position
def details(c):
    m, T, rgb, dith = c['m'], c['T'], c['rgb'], c['dith']
    names = np.array([q.name for q in m.cubes])[T['cube']]
    bones = np.array([q.bone for q in m.cubes])[T['cube']]
    mats = c['mats']
    pb, pw, nw = T['pb'], T['pw'], T['nw']
    noise, P = c['noise'], paint.PAL

    def blend(mask, pal, v, k=1.0):
        k = np.broadcast_to(k, len(rgb))[mask][:, None]
        vv = np.broadcast_to(v, len(rgb))[mask]
        rgb[mask] = rgb[mask] * (1 - k) + paint.ramp(P[pal], vv, 12, dith[mask]) * k

    # skull: everything in head space, origin at the head pivot
    hp = m.bones['head'].pivot
    h = pb - hp
    sk = (bones == 'head') & (mats == 'bone')
    ax = np.abs(h[:, 0])
    hollow = (
        sk
        & ((((h[:, 2] + 12.3) / 2.7) ** 2 + ((h[:, 1] - 1.0 - (h[:, 2] + 12.3) * 0.12) / 1.05) ** 2) < 1)
        & (ax > 2.2)
    )
    blend(hollow, 'root', 0.34 * c['shade'])
    slit = sk & ((((h[:, 2] + 15.6) / 1.3) ** 2 + ((h[:, 1] + 0.55) / 0.5) ** 2) < 1) & (ax > 2.0)
    blend(slit, 'dark', 0.5)
    for x0, z0, x1, z1, w in (
        (-1.6, -0.6, -0.5, -4.6, 0.34),
        (-0.5, -4.6, -1.5, -7.6, 0.34),
        (-1.5, -7.6, -0.7, -11.0, 0.28),
        (-0.5, -4.6, 1.2, -6.8, 0.28),
        (1.6, -1.4, 2.5, -4.0, 0.28),
        (-1.5, -7.6, -2.7, -8.8, 0.26),
        (0.9, -9.6, 1.3, -13.4, 0.24),
    ):  # forehead cracks
        d = np.array([x1 - x0, z1 - z0])
        L = np.hypot(*d)
        d = d / L
        q = np.stack([h[:, 0] - x0, h[:, 2] - z0], 1)
        t = q @ d
        dist = np.abs(q @ np.array([-d[1], d[0]]) + 0.35 * (noise(h * 1.4 + 3) - 0.5))
        blend(
            sk & (dist < w) & (t > -0.2) & (t < L + 0.2) & (nw[:, 1] > 0.1) & (h[:, 1] > 1.2),
            'root',
            0.30,
            0.75,
        )
    suture = sk & (ax < 0.27) & (h[:, 1] > 1.6) & (h[:, 2] < -9) & (nw[:, 1] > 0.1)
    blend(suture, 'root', 0.45, 0.7)
    # brown staining: gums, around sockets, back of the skull; pinkish snout like the reference
    g = np.clip(1 - np.abs(h[:, 1] + 2.3) / 1.3, 0, 1) * (h[:, 2] < -6)
    blend(sk & (g > 0), 'flesh', 0.62 * c['shade'], g * 0.55)
    sn = paint.smooth(-13, -19, h[:, 2]) * 0.30
    blend(sk, 'flesh', np.clip(c['v'] * 0.95, 0, 1), sn)
    e = np.sqrt((h[:, 1] - 1.15) ** 2 + (h[:, 2] + 7.5) ** 2 + (ax - 3.85) ** 2)
    ring = np.clip(1 - (e - 2.0) / 1.3, 0, 1)
    blend(sk, 'root', c['v'] * 0.55, ring * 0.8)
    bk = paint.smooth(-2.4, 1.0, h[:, 2] + 1.6 * (noise(h * 0.8) - 0.5))
    blend(sk, 'branch', c['v'] * 0.75, bk * 0.75)
    jb = (bones == 'jaw') & (mats == 'bone')
    jl = pb - m.bones['jaw'].pivot
    gj = np.clip(1 - np.abs(jl[:, 1] + 2.7) / 1.0, 0, 1) * (jl[:, 2] < -3)
    blend(jb, 'flesh', 0.60 * c['shade'], gj * 0.55)
    blend(jb, 'branch', c['v'] * 0.7, paint.smooth(-3.5, 1.5, jl[:, 2]) * 0.55)
    # pelvis and clavicles are dirtier than the ribs
    for bn, k in (
        ('hips', 0.86),
        ('clav_L', 0.55),
        ('clav_R', 0.5),
        ('spine1', 0.6),
        ('spine2', 0.6),
        ('neck1', 0.5),
        ('neck2', 0.5),
        ('shin_L', 0),
        ('shin_R', 0),
    ):
        blend((bones == bn) & (mats == 'bone'), 'bark', c['v'] * 0.98, k)
    kn = np.isin(bones, ('shin_L', 'shin_R')) & (mats == 'bone')
    blend(kn, 'sinew', c['v'] * 0.98, 0.62)
    # old blood: mouth, claws, forearms
    bl = noise(pb * 0.9 + 11)
    mouth = (
        np.isin(bones, ('jaw', 'head'))
        & (h[:, 2] < -9)
        & (np.isin(mats, ('bone', 'tooth')))
        & (h[:, 1] < -1.0 + 2.6 * (bl - 0.5))
    )
    blend(mouth & (bl > 0.60), 'dried', c['v'] * 0.75, 0.6)
    tip = (
        np.array([b.startswith(('f1', 'f2', 'f3', 'f4', 'th_')) for b in bones])
        & (bl > 0.60)
        & (np.isin(mats, ('claw', 'bark')))
        & (c['tt'] > 0.12)
    )
    blend(tip, 'dried', c['v'] * 0.8, 0.55)
    # moss creeping over upward facing bark on the hump and left arm
    up = np.clip(nw[:, 1], 0, 1)
    side = np.where(pw[:, 0] < 0, 1.0, 0.45)
    mz = np.isin(bones, ('chest', 'arm_L', 'arm_R', 'neck1', 'clav_L')) & np.isin(
        mats, ('bark', 'branch', 'sinew')
    )
    k = up * side * 1.25 + (noise(pb * 0.42 + 5) - 0.5) * 1.3
    blend(mz & (k > 0.42), 'moss', 0.52 * c['shade'] + 0.45 * (noise(pb * 1.4) - 0.5), 0.92)
    lg = np.isin(
        bones, ('thigh_L', 'thigh_R', 'forearm_L', 'forearm_R', 'shin_L', 'shin_R', 'hips')
    ) & np.isin(mats, ('bark', 'root'))
    k2 = noise(pb * 0.36 + 23) + up * 0.22
    blend(lg & (k2 > 0.80), 'moss', 0.46 * c['shade'] + 0.4 * (noise(pb * 1.4) - 0.5), 0.8)
    # damp earth on the feet
    ft = np.array([b.startswith(('foot', 'toes', 'shin')) for b in bones])
    blend(ft, 'dark', 0.9 * c['shade'], paint.smooth(7, 0, pw[:, 1] + 3 * (noise(pb * 0.7) - 0.5)) * 0.42)
    # ragged alpha for the flat sheets
    f = mats == 'moss_flat'
    fu, fv = T['fuv'][:, 0], T['fuv'][:, 1]
    col = np.floor(fu * T['fsz'][:, 0] * 2)
    ln = paint._hash(col, c['sd'].astype(int), col * 0 + 3)
    gap = paint._hash(col, c['sd'].astype(int), col * 0 + 9)
    keep = (fv < 0.30 + 0.72 * ln) & ((gap > 0.24) | (fv < 0.22))
    v = 0.55 - 0.30 * fv + 0.35 * (paint._hash(col, np.floor(fv * 9), c['sd'].astype(int)) - 0.5)
    rgb[f] = paint.ramp(P['moss'], v[f], 12, dith[f])
    rt = f & (gap > 0.72)
    rgb[rt] = paint.ramp(P['root'], v[rt] + 0.1, 12, dith[rt])
    c['alpha'][f & ~keep] = 0
