"""Procedural pixel painter: turns baked per-texel data into a hand-painted looking texture."""

import numpy as np
from PIL import Image
from . import kit

PAL = {
    'bone': [
        (34, 25, 18),
        (66, 52, 40),
        (102, 86, 69),
        (140, 122, 101),
        (174, 158, 135),
        (203, 190, 168),
        (226, 216, 197),
    ],
    'ribs': [
        (26, 18, 12),
        (54, 42, 31),
        (88, 73, 57),
        (123, 107, 86),
        (154, 138, 114),
        (181, 166, 141),
        (204, 191, 167),
    ],
    'bark': [
        (23, 17, 12),
        (47, 36, 26),
        (74, 59, 43),
        (102, 84, 63),
        (130, 110, 84),
        (156, 135, 106),
        (180, 160, 130),
    ],
    'root': [
        (20, 13, 11),
        (43, 31, 25),
        (68, 51, 41),
        (95, 74, 59),
        (122, 98, 79),
        (147, 122, 100),
        (170, 146, 122),
    ],
    'branch': [
        (22, 16, 13),
        (46, 34, 27),
        (73, 56, 44),
        (101, 80, 63),
        (128, 104, 83),
        (152, 128, 104),
        (173, 150, 125),
    ],
    'moss': [
        (25, 25, 14),
        (48, 48, 26),
        (75, 74, 40),
        (102, 100, 55),
        (128, 125, 73),
        (152, 148, 95),
        (174, 169, 120),
    ],
    'flesh': [
        (20, 7, 6),
        (44, 16, 13),
        (73, 28, 22),
        (103, 44, 35),
        (131, 64, 51),
        (156, 88, 70),
        (178, 112, 92),
    ],
    'gore': [
        (24, 3, 3),
        (54, 6, 6),
        (92, 12, 10),
        (130, 20, 16),
        (160, 38, 30),
        (186, 68, 54),
        (206, 104, 86),
    ],
    'dried': [
        (20, 6, 5),
        (40, 12, 9),
        (62, 20, 15),
        (84, 30, 23),
        (104, 44, 34),
        (124, 62, 48),
        (142, 82, 66),
    ],
    'sinew': [
        (38, 28, 20),
        (68, 53, 39),
        (100, 82, 61),
        (131, 111, 85),
        (159, 139, 110),
        (184, 165, 135),
        (204, 188, 160),
    ],
    'claw': [
        (8, 6, 5),
        (20, 16, 13),
        (36, 29, 24),
        (56, 46, 38),
        (80, 67, 56),
        (106, 91, 77),
        (132, 116, 100),
    ],
    'tooth': [
        (58, 40, 26),
        (104, 82, 58),
        (150, 128, 98),
        (190, 172, 142),
        (214, 201, 176),
        (230, 221, 202),
        (241, 235, 221),
    ],
    'dark': [(5, 3, 3), (10, 7, 6), (17, 11, 9), (26, 17, 13), (38, 25, 19), (52, 35, 27), (66, 46, 36)],
    'eye': [
        (150, 150, 140),
        (190, 190, 180),
        (220, 220, 210),
        (238, 238, 230),
        (250, 250, 244),
        (255, 255, 252),
        (255, 255, 255),
    ],
    'fur': [
        (30, 28, 27),
        (60, 57, 54),
        (96, 92, 88),
        (134, 129, 124),
        (170, 165, 159),
        (200, 196, 190),
        (224, 221, 216),
    ],
}
PAL = {k: np.array(v, float) for k, v in PAL.items()}
BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16.0 - 0.47


def _hash(ix, iy, iz):
    h = (
        ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263 + iz.astype(np.int64) * 2147483647
    ) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0


def noise(p):
    i = np.floor(p).astype(np.int64)
    f = p - i
    f = f * f * (3 - 2 * f)
    r = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (
                    (f[:, 0] if dx else 1 - f[:, 0])
                    * (f[:, 1] if dy else 1 - f[:, 1])
                    * (f[:, 2] if dz else 1 - f[:, 2])
                )
                r = r + w * _hash(i[:, 0] + dx, i[:, 1] + dy, i[:, 2] + dz)
    return r


def fbm(p, o=3):
    a, s, t = 0.5, 0.0, 0.0
    for k in range(o):
        s = s + a * noise(p * (2.03**k) + 17.3 * k)
        t += a
        a *= 0.5
    return s / t


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def ramp(pal, v, q=11, dither=None):
    v = np.clip(v, 0, 1)
    if q:
        v = np.clip(np.floor(v * q + 0.5 + (dither if dither is not None else 0)) / q, 0, 1)
    x = v * (len(pal) - 1)
    i = np.minimum(x.astype(int), len(pal) - 2)
    f = (x - i)[:, None]
    return pal[i] * (1 - f) + pal[i + 1] * f


def paint(m, pose=None, ao_dist=9.0, rays=72, hook=None, seed=0, drop_hidden=True, ignore=('moss_flat',)):
    T = kit.texels(m, pose)
    ao, inside = kit.bake_ao(m, T, pose, rays, ao_dist, ignore)
    ci = T['cube']
    cubes = m.cubes
    n = len(ci)
    H, W = m.th * m.density, m.tw * m.density
    A = np.full((H, W), np.nan)
    own = np.full((H, W), -1)
    fid = np.unique(
        np.concatenate([ci[:, None], np.round(T['nl']).astype(int)], 1), axis=0, return_inverse=True
    )[1].ravel()
    A[T['py'], T['px']] = np.where(inside, np.nan, ao)
    own[T['py'], T['px']] = fid
    for _ in range(3):
        s_, c_ = np.zeros_like(A), np.zeros_like(A)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            B = np.roll(A, (dy, dx), (0, 1))
            ok = ~np.isnan(B) & (np.roll(own, (dy, dx), (0, 1)) == own)
            s_[ok] += B[ok]
            c_[ok] += 1
        f = np.isnan(A) & (own >= 0) & (c_ > 0)
        A[f] = s_[f] / c_[f] * 0.93
    ao = np.nan_to_num(A[T['py'], T['px']], nan=0.35)
    mats = np.array([q.mat for q in cubes])[ci]
    sd = np.array([q.seed for q in cubes], float)[ci]
    s0 = np.array([q.s0 for q in cubes])[ci]
    t0 = np.array([q.t[0] for q in cubes])[ci]
    t1 = np.array([q.t[1] for q in cubes])[ci]
    lv = np.array([q.lv for q in cubes])[ci]
    hy = np.array([q.size[1] for q in cubes])[ci]
    pl, pb, pw, nw = T['pl'], T['pb'], T['pw'], T['nw']
    tt = t0 + (t1 - t0) * np.clip(
        0.5 - pl[:, 1] / np.maximum(hy, 1e-6), 0, 1
    )  # position along the part (tips = 1)
    fu, fv = T['fuv'][:, 0], T['fuv'][:, 1]
    a, b = T['fsz'][:, 0], T['fsz'][:, 1]
    edge = np.minimum(np.minimum(fu * a, (1 - fu) * a), np.minimum(fv * b, (1 - fv) * b))
    big = np.minimum(a, b) > 1.4
    dith = BAYER[T['py'] % 4, T['px'] % 4] * 0.55
    grain = np.stack(
        [pl[:, 0] * 1.05 + sd * 7.31, (pl[:, 1] + s0) * 0.16 + sd * 0.77, pl[:, 2] * 1.05 + sd * 3.17], 1
    )
    long_ = fbm(grain, 3)
    fine = noise(np.stack([pl[:, 0] * 2.3 + sd * 5, (pl[:, 1] + s0) * 0.45, pl[:, 2] * 2.3 + sd * 9], 1))
    lump = fbm(pb * 0.21 + seed * 5.1, 3)
    pit = noise(pb * 1.7 + 40)
    crack = np.abs(
        fbm(np.stack([pb[:, 0] * 0.33, pb[:, 1] * 0.27, pb[:, 2] * 0.17], 1) + 90.0 + seed, 2) - 0.5
    )
    rgb = np.zeros((n, 3))
    alpha = np.full(n, 255.0)
    v = np.zeros(n)
    open_ = np.clip(ao, 0, 1)
    shade = 0.36 + 0.64 * open_**0.8
    top = 0.93 + 0.10 * nw[:, 1]
    hi = np.where(big & (edge < 0.55 / m.density * 1.01), np.where(nw[:, 1] > -0.4, 0.055, -0.03), 0.0)
    for k in np.unique(mats):
        s = mats == k
        base = k.split('_')[0]
        pal = PAL.get(base, PAL['bark'])
        if base in ('bark', 'root', 'branch'):
            x = 0.66 + lv[s] + 0.46 * (long_[s] - 0.5) + 0.15 * (fine[s] - 0.5) + 0.20 * (lump[s] - 0.5)
            x = np.where(np.abs(long_[s] - 0.44) < 0.016, x - 0.20, x)  # long dark fissures
            x = x + hi[s] * 1.1
            if base == 'branch':
                x = x + 0.05 - 0.30 * smooth(0.45, 1.0, tt[s])  # antler tips go dark
            else:
                x = x - 0.34 * smooth(0.55, 1.0, tt[s])
        elif base in ('bone', 'ribs'):
            x = (
                0.86
                + lv[s]
                + 0.30 * (lump[s] - 0.5)
                + 0.10 * (pit[s] - 0.5)
                + 0.08 * (long_[s] - 0.5)
                + hi[s]
            )
            x = np.where(crack[s] < 0.008, x - 0.22, x)
            x = np.where(pit[s] > 0.93, x - 0.10, x)
            x = x - 0.16 * smooth(0.5, 1.0, tt[s])
        elif base == 'moss':
            x = (
                0.56
                + 0.62 * (noise(pb[s] * 1.45) - 0.5)
                + 0.42 * (noise(pb[s] * 0.6 + 7) - 0.5)
                + 0.06 * nw[s, 1]
            )
        elif base in ('sinew',):
            x = 0.70 + lv[s] + 0.42 * (fine[s] - 0.5) + 0.36 * (long_[s] - 0.5) + hi[s]
        elif base in ('flesh', 'gore'):
            x = 0.50 + 0.55 * (long_[s] - 0.5) + 0.40 * (noise(pb[s] * 1.2) - 0.5) + hi[s] * 0.7
        elif base == 'claw':
            x = 0.66 - 0.52 * tt[s] + 0.26 * (long_[s] - 0.5) + hi[s] * 0.8
        elif base == 'tooth':
            x = 0.92 - 0.40 * (1 - tt[s]) ** 2 + 0.12 * (fine[s] - 0.5) + hi[s] * 0.6
        elif base == 'dark':
            x = 0.42 + 0.5 * (long_[s] - 0.5)
        elif base == 'eye':
            x = np.full(s.sum(), 1.0)
        elif base == 'fur':
            x = 0.62 + 0.45 * (fine[s] - 0.5) + 0.3 * (lump[s] - 0.5)
        else:
            x = 0.6 + 0.3 * (long_[s] - 0.5)
        if base != 'eye':
            x = x * shade[s] * top[s]
        v[s] = x
        rgb[s] = ramp(pal, x, 12, dith[s])
    # old bone is stained brown where dirt collects
    s = np.isin(mats, ('bone', 'ribs', 'tooth'))
    st = np.clip((1 - open_) * 0.9 + (lump - 0.56) * 1.5, 0, 0.75) * s
    rgb = rgb * (1 - st[:, None] * 0.55) + ramp(PAL['root'], v * 0.95, 12, dith) * (st[:, None] * 0.55)
    ctx = dict(
        m=m,
        T=T,
        ao=open_,
        inside=inside,
        mats=mats,
        v=v,
        rgb=rgb,
        alpha=alpha,
        dith=dith,
        tt=tt,
        shade=shade,
        top=top,
        lump=lump,
        noise=noise,
        fbm=fbm,
        sd=sd,
        edge=edge,
    )
    if hook:
        hook(ctx)
    img = np.zeros((H, W, 4), np.uint8)
    img[T['py'], T['px'], :3] = np.clip(ctx['rgb'] + 0.5, 0, 255)
    img[T['py'], T['px'], 3] = np.clip(ctx['alpha'], 0, 255)
    glow = np.zeros_like(img)
    g = np.array([q.glow for q in cubes])[ci]
    glow[T['py'][g], T['px'][g], :3] = np.clip(ctx['rgb'][g], 0, 255)
    glow[T['py'][g], T['px'][g], 3] = 255
    m.tex, m.glow = img, glow
    return img, glow, ctx


def hidden_faces(m, pose=None):
    drop = 0
    by = {}
    for i, q in enumerate(m.cubes):
        by.setdefault(q.bone, []).append(q)
    for q in m.cubes:
        others = [o for o in by[q.bone] if o is not q and not o.flat and o.mat != 'moss_flat']
        for f in kit.FACES:
            c = q.corners(f)
            pts = [
                c[0] * (1 - u) * (1 - w) + c[1] * u * (1 - w) + c[3] * (1 - u) * w + c[2] * u * w
                for u in (0.02, 0.25, 0.5, 0.75, 0.98)
                for w in (0.02, 0.25, 0.5, 0.75, 0.98)
            ]
            P = np.array(pts) @ q.r.T + q.c + (q.r @ np.array(kit.Cube.NRM[f])) * 0.02
            cov = np.zeros(len(P), bool)
            for o in others:
                L = (P - o.c) @ o.r
                cov |= np.all(np.abs(L) < o.size / 2 - 0.01, 1)
                if cov.all():
                    break
            if cov.all():
                q.skip.add(f)
                drop += 1
    return drop
