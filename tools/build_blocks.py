#!/usr/bin/env python3
"""Decoration: blood decals, claw marks, gore and bone piles, and the skull trophy (cut out of the creature's own model)."""

import json, math, os, random, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from PIL import Image
from kit import kit, paint
from kit.kit import Model, rot, align_y, euler, norm
import wailmaw_model as W

RES = os.path.join(os.path.dirname(HERE), 'src/main/resources/assets/wailmaw')


def jdump(path, o):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(o, open(path, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)


def save(img, *p):
    f = os.path.join(RES, 'textures', *p)
    os.makedirs(os.path.dirname(f), exist_ok=True)
    img.save(f)


# decals (32 x 32)
N = 32
BLOOD = np.array([(34, 3, 5), (54, 4, 6), (76, 6, 8), (98, 9, 10), (122, 15, 14), (150, 30, 26)], float)


def field(seed, scale):
    y, x = np.mgrid[0:N, 0:N]
    return paint.fbm(
        np.stack([x.ravel() / scale, y.ravel() / scale, np.full(N * N, seed * 7.7)], 1), 3
    ).reshape(N, N)


def shade(mask, height, seed):
    v = np.clip(0.25 + 0.9 * height + 0.35 * (field(seed + 50, 5) - 0.5), 0, 1)
    i = np.clip((v * 4.4).astype(int), 0, 4)
    img = np.zeros((N, N, 4), np.uint8)
    img[..., :3] = BLOOD[i]
    pad = np.pad(mask, 1)
    inner = pad[:-2, 1:-1] & pad[2:, 1:-1] & pad[1:-1, :-2] & pad[1:-1, 2:]
    img[mask & ~inner, :3] = BLOOD[0]
    g = mask & inner & (field(seed + 90, 2.2) > 0.70) & (height > 0.35)
    img[g, :3] = BLOOD[5]
    img[..., 3] = np.where(mask, 255, 0)
    return Image.fromarray(img)


def rough(h, seed, scale, k):
    return h + (field(seed, scale) - 0.5) * k * np.clip(1.25 + h, 0, 1)


def blobs(items):
    y, x = np.mgrid[0:N, 0:N] + 0.5
    h = np.full((N, N), -9.0)
    for cx, cy, rx, ry, a in items:
        c, s = math.cos(a), math.sin(a)
        u, v = (x - cx) * c + (y - cy) * s, -(x - cx) * s + (y - cy) * c
        h = np.maximum(h, 1 - np.sqrt((u / rx) ** 2 + (v / ry) ** 2))
    return h


def stain(seed):
    r = random.Random(seed)
    cx, cy = 16 + r.uniform(-2, 2), 16 + r.uniform(-2, 2)
    it = [(cx, cy, r.uniform(4.5, 6.5), r.uniform(4, 6), r.uniform(0, 3))]
    for _ in range(r.randint(9, 13)):  # rays with a drop at the end
        a = r.uniform(0, 2 * math.pi)
        d = r.uniform(6, 14)
        it.append(
            (cx + math.cos(a) * d * 0.55, cy + math.sin(a) * d * 0.55, d * 0.42, r.uniform(0.7, 1.3), a)
        )
        q = r.uniform(0.9, 1.9)
        it.append((cx + math.cos(a) * d, cy + math.sin(a) * d, q * 1.3, q, a))
    for _ in range(r.randint(7, 12)):
        a = r.uniform(0, 2 * math.pi)
        d = r.uniform(8, 15.5)
        q = r.uniform(0.6, 1.2)
        it.append((cx + math.cos(a) * d, cy + math.sin(a) * d, q, q, 0))
    h = rough(blobs(it), seed, 4, 0.55)
    return shade(h > 0.06, h, seed)


def pool(seed):
    r = random.Random(seed)
    it = [(16 + r.uniform(-1, 1), 16 + r.uniform(-1, 1), 12.5, 11, r.uniform(0, 3))] + [
        (
            16 + math.cos(a) * r.uniform(6, 9),
            16 + math.sin(a) * r.uniform(6, 9),
            r.uniform(3.5, 6),
            r.uniform(3, 5),
            a,
        )
        for a in (r.uniform(0, 6.28) for _ in range(6))
    ]
    h = rough(blobs(it), seed, 6, 0.55)
    y, x = np.mgrid[0:N, 0:N]
    e = np.minimum(np.minimum(x, N - 1 - x), np.minimum(y, N - 1 - y))
    m = (h > 0.10) & (e >= (field(seed + 9, 3) > 0.5) * 1)
    return shade(m, h * 0.75, seed)


def smear(seed):
    r = random.Random(seed)
    y, x = np.mgrid[0:N, 0:N]
    p = np.stack([x.ravel() / 2.0, y.ravel() / 17.0, np.full(N * N, seed * 3.3)], 1)
    st = paint.fbm(p, 2).reshape(N, N)
    cx = 16 + 3 * np.sin(y / 11 + seed)
    w = 9.5 + 2 * np.sin(y / 7.0 + seed * 2)
    band = 1 - np.abs(x - cx) / w
    h = band * 0.9 + (st - 0.5) * 1.5 - 0.10
    return shade(h > 0.16, np.clip(h, 0, 0.8) * 0.8, seed)


def handprint(seed):
    r = random.Random(seed)
    it = [(16, 20, 4.6, 5.0, 0), (13.5, 23, 2.6, 2.6, 0)]
    sx = 1 if seed % 2 else -1
    for i, (dx, l) in enumerate(((-4.2, 8), (-1.5, 10), (1.3, 9.6), (4.0, 7.2))):
        a = dx * 0.045
        it.append((16 + dx + a * l * 0.8, 14 - l * 0.42, l * 0.52, 1.25, math.pi / 2 - a))
        it.append((16 + dx + a * l * 1.5, 14 - l * 0.86, 1.5, 1.4, 0))
    it.append((16 + sx * 7.0, 19.0, 3.8, 1.3, -sx * 0.8))
    h = rough(blobs(it), seed, 2.2, 0.42)
    m = h > 0.05
    for _ in range(4):
        q = r.randrange(11, 22)
        s = r.randrange(20, 25)
        m[s : min(N, s + r.randrange(3, 8)), q] = True  # drips
    return shade(m, h * 0.9, seed)


def claws(seed):
    r = random.Random(seed)
    y, x = np.mgrid[0:N, 0:N] + 0.5
    img = np.zeros((N, N, 4), np.uint8)
    for k in range(4):
        x0 = 5.5 + k * 6.2 + r.uniform(-0.6, 0.6)
        sl = 0.16 + r.uniform(-0.03, 0.05)
        t0, t1 = r.uniform(1, 5) + abs(k - 1.5), N - r.uniform(1, 6) - abs(k - 1.6)
        u = (y - t0) / (t1 - t0)
        d = x - (x0 + sl * (y - 16) + 0.7 * np.sin(y * 0.5 + k))
        w = 1.75 * np.sin(np.pi * np.clip(u, 0, 1)) ** 0.6
        m = (u > 0) & (u < 1)
        img[m & (np.abs(d) < w + 0.9) & (d > 0)] = (150, 118, 80, 255)
        img[m & (np.abs(d) < w)] = (30, 20, 13, 255)
        img[m & (np.abs(d + 0.35) < w * 0.45)] = (14, 9, 6, 255)
        b = m & (np.abs(d) < w) & (field(seed + k, 3) > 0.56)
        img[b] = (84, 10, 10, 255)
    return Image.fromarray(img)


# small 3D blocks
# Minecraft 1.21.1 only turns block model boxes in steps of 22.5 degrees, so these are written as OBJ files (NeoForge reads them).
CORNERS = {
    'north': ((1, 1, 0), (1, 0, 0), (0, 0, 0), (0, 1, 0)),
    'south': ((0, 1, 1), (0, 0, 1), (1, 0, 1), (1, 1, 1)),
    'east': ((1, 1, 1), (1, 0, 1), (1, 0, 0), (1, 1, 0)),
    'west': ((0, 1, 0), (0, 0, 0), (0, 0, 1), (0, 1, 1)),
    'up': ((0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0)),
    'down': ((0, 0, 1), (0, 0, 0), (1, 0, 0), (1, 0, 1)),
}  # top left, bottom left, bottom right, top right as seen from outside
NORMAL = {
    'north': (0, 0, -1),
    'south': (0, 0, 1),
    'east': (1, 0, 0),
    'west': (-1, 0, 0),
    'up': (0, 1, 0),
    'down': (0, -1, 0),
}


def to_block(m, name, tex, scale=1.0, offset=(8, 0, 8), display=None):
    pool = {'v': {}, 'vt': {}, 'vn': {}}
    faces = []

    def ref(kind, *v):
        t = ' '.join(f'{x:.5f}'.rstrip('0').rstrip('.') if abs(x) > 5e-6 else '0' for x in v)
        return pool[kind].setdefault(t, len(pool[kind]) + 1)

    for q in m.cubes:
        c = q.c * scale + np.array(offset, float)
        h = q.size * scale / 2
        for f, (u0, v0, u1, v1) in q.faces.items():
            n = ref('vn', *(q.r @ np.array(NORMAL[f], float)))
            uv = ((u0, v0), (u0, v1), (u1, v1), (u1, v0))
            faces.append(
                'f '
                + ' '.join(
                    f"{ref('v', *((c+q.r@((np.array(k)*2-1)*h))/16))}/{ref('vt', uv[i][0]/m.tw, 1-uv[i][1]/m.th)}/{n}"
                    for i, k in enumerate(CORNERS[f])
                )
            )
    base = os.path.join(RES, 'models/block', name)
    os.makedirs(os.path.dirname(base), exist_ok=True)
    open(base + '.obj', 'w', newline='\n').write(
        '\n'.join(
            [
                f'mtllib {name}.mtl',
                f'o {name}',
                *(f'{k} {t}' for k in pool for t in pool[k]),
                'usemtl all',
                *faces,
                '',
            ]
        )
    )
    open(base + '.mtl', 'w', newline='\n').write('newmtl all\nKd 1 1 1\nmap_Kd #all\n')
    d = (
        display
        if display is not None
        else {
            'gui': {'rotation': [30, 225, 0], 'translation': [0, 3, 0], 'scale': [0.8, 0.8, 0.8]},
            'ground': {'translation': [0, 3, 0], 'scale': [0.4, 0.4, 0.4]},
            'fixed': {'translation': [0, 2, 0], 'scale': [0.7, 0.7, 0.7]},
            'thirdperson_righthand': {
                'rotation': [75, 45, 0],
                'translation': [0, 2.5, 0],
                'scale': [0.42, 0.42, 0.42],
            },
            'firstperson_righthand': {'rotation': [0, 45, 0], 'scale': [0.45, 0.45, 0.45]},
        }
    )
    jdump(
        base + '.json',
        {
            'loader': 'neoforge:obj',
            'model': f'wailmaw:models/block/{name}.obj',
            'flip_v': True,
            'automatic_culling': False,
            'render_type': 'minecraft:cutout',
            'ambientocclusion': False,
            'textures': {'particle': tex, 'all': tex},
            'display': d,
        },
    )
    return len(faces)


def finish(m, name, size=64, hook=None, **k):
    paint.hidden_faces(m)
    info = m.pack(size, size)
    img, _, _ = paint.paint(m, hook=hook, ao_dist=5, seed=len(name))
    save(Image.fromarray(img), 'block', name + '.png')
    print(name, len(m.cubes), 'cubes', info[1:], to_block(m, name, 'wailmaw:block/' + name, **k))
    return m


def new(name):
    m = Model(name, 2)
    m.bone('root', None, (0, 0, 0))
    return m


def wetten(c):
    T, rgb = c['T'], c['rgb']
    b = c['noise'](T['pb'] * 0.8 + 4)
    k = (b > 0.56) & np.isin(c['mats'], ('bone', 'ribs'))
    rgb[k] = paint.ramp(paint.PAL['gore'], c['v'][k] * 0.62, 12, c['dith'][k])
    g = (c['mats'] == 'gore') & (c['noise'](T['pb'] * 2.1) > 0.80) & (T['nw'][:, 1] > 0.2)
    rgb[g] = paint.PAL['gore'][6] * 0.95
    k = np.isin(c['mats'], ('gore', 'flesh'))
    rgb[k] *= 0.74
    k = np.isin(c['mats'], ('bone', 'ribs'))
    rgb[k] *= 0.88  # blocks are lit more brightly than the corpses


def gore_pile():
    m = new('gore_pile')
    R = random.Random(5)
    j = lambda a: R.uniform(-a, a)
    for x, y, z, a, b, c in (
        (0, 1.2, 0, 7, 2.6, 6),
        (-2.6, 1.0, 2.4, 4.6, 2.2, 4.2),
        (3.0, 1.0, -2.0, 4.4, 2.2, 4.6),
        (1.4, 2.6, 1.0, 4.4, 2.2, 3.8),
        (-1.6, 2.4, -1.6, 3.8, 2.0, 3.4),
        (4.2, 0.7, 2.6, 2.8, 1.4, 2.6),
        (-4.6, 0.7, -2.6, 2.6, 1.4, 2.4),
    ):
        m.box('root', (x, y, z), (a, b, c), rot(j(14), j(60), j(14)), 'gore')
    for s in range(3):  # loops of gut
        a0 = s * 2.1
        pts = [
            (
                math.cos(a0 + k * 0.75) * (2.4 + s * 0.7),
                2.4 + 1.0 * math.sin(k * 1.1 + s),
                math.sin(a0 + k * 0.75) * (2.2 + s * 0.6),
            )
            for k in range(6)
        ]
        W.chain(m, 'root', pts, [0.72] * 6, 'flesh', jit=20)
    for p, d, l in (
        ((-3, 2.2, 0.5), (-0.6, 0.9, 0.3), 5.0),
        ((2.4, 2.4, -1.4), (0.5, 1, -0.5), 4.4),
        ((0.4, 3.0, 2.0), (0.1, 0.8, 0.9), 3.8),
    ):
        pts = W.curve(p, d, l, (0, -0.4, 0), 3)
        W.chain(m, 'root', pts, [0.55, 0.45, 0.45, 0.5], 'bone', t=(0, 0.1))
        m.box('root', pts[-1], (1.4, 1.1, 1.3), rot(j(30), j(40), j(30)), 'bone')
    finish(m, 'gore_pile', 64, wetten)


def bone_pile():
    m = new('bone_pile')
    R = random.Random(11)
    j = lambda a: R.uniform(-a, a)

    def bone(p, d, l, r=0.6):
        pts = W.curve(p, d, l, (0, 0, 0), 2)
        W.chain(m, 'root', pts, [r, r * 0.8, r], 'bone', t=(0, 0))
        [
            m.box(
                'root',
                np.array(q) + np.array([s * 0.55 * abs(d[2]) + 0.0, 0.1, s * 0.55 * abs(d[0])]),
                (r * 2.1, r * 2.0, r * 2.1),
                rot(j(20), j(40), j(20)),
                'bone',
            )
            for q in (pts[0], pts[-1])
            for s in (1, -1)
        ]

    bone((-5, 0.8, -3), (1, 0.03, 0.5), 10)
    bone((-4, 1.0, 4), (1, 0.10, -0.6), 9.5)
    bone((3, 0.8, 5), (-0.3, 0.02, -1), 9, 0.55)
    bone((-1, 2.0, -4.5), (0.35, 0.05, 1), 9, 0.5)
    bone((-5.5, 0.7, 0.5), (0.7, 0, 0.8), 6, 0.45)
    for i in range(3):
        pts = [
            (
                -1.5 + i * 2.2 + math.sin(a) * 0.6,
                0.4 + 4.2 * math.sin(a),
                -2.2 + 4.4 * (1 - math.cos(a)) * 0.5 + i * 0.3,
            )
            for a in (0, 0.5, 1.05, 1.6, 2.15, 2.7)
        ]
        W.chain(m, 'root', pts, [0.5, 0.5, 0.46, 0.42, 0.36, 0.28], 'ribs', t=(0, 0.3))
    s = np.array([3.4, 1.9, 0.2])
    r = rot(-8, 38, 10)  # a small skull
    for c, z in (
        ((0, 0, 0), (3.4, 2.8, 3.2)),
        ((0, -0.4, -2.4), (2.2, 1.7, 2.4)),
        ((0, -1.3, -1.6), (1.9, 0.6, 3.6)),
    ):
        m.box('root', s + r @ np.array(c), z, r, 'bone')
    for x in (-1, 1):
        m.box('root', s + r @ np.array([x * 0.95, 0.15, -1.55]), (0.95, 0.95, 0.4), r, 'dark')
    finish(m, 'bone_pile', 64)


def ribcage():
    m = new('torn_ribcage')
    R = random.Random(21)
    j = lambda a: R.uniform(-a, a)
    z0 = 7
    for i in range(7):
        m.box('root', (j(0.2), 1.3 + 0.06 * i, z0 - i * 2.3), (2.4, 2.0, 1.9), rot(j(6), j(6), j(8)), 'bone')
        W.thorn(m, 'root', (0, 0.6, z0 - i * 2.3), (0, -1, 0.1), 0.1, 0.1) if False else None
    for i in range(6):
        for s in (1, -1):
            if (i, s) in ((2, 1), (4, -1)):
                n = 3
            else:
                n = 6
            a = 5.6 - abs(i - 2.2) * 0.55
            h = 9.2 - abs(i - 2.4) * 0.7
            pts = [
                (
                    s * (0.9 + a * math.sin(t * 1.0)),
                    1.6 + h * (1 - math.cos(t)) / 2 * 1.05,
                    z0 - 1 - i * 2.3 - 1.1 * math.sin(t),
                )
                for t in np.linspace(0.1, 2.55, 7)[: n + 1]
            ]
            W.chain(
                m, 'root', pts, [0.62, 0.62, 0.6, 0.56, 0.5, 0.44, 0.36][: n + 1], 'ribs', t=(0, 0.35), jit=6
            )
    for x, y, z, a, b, c in (
        (0, 1.0, 1, 5, 1.6, 11),
        (2.4, 2.2, 3.4, 2.6, 2.0, 3.6),
        (-2.6, 2.4, -1.6, 2.4, 2.4, 4.2),
        (-1.0, 2.2, 4.4, 3.4, 1.4, 3.0),
    ):
        m.box('root', (x, y, z), (a, b, c), rot(j(8), j(25), j(12)), 'gore')
    for q in range(5):
        x = j(4)
        m.box('root', (x, 4.2 + j(2), j(5)), (0.5, 3.4, 0.5), rot(j(30), 0, j(30)), 'flesh')
    finish(m, 'torn_ribcage', 64, wetten)


def skull():
    src = W.build()
    paint.hidden_faces(src)
    src.pack(256, 256)
    paint.paint(src, hook=W.details)
    names = {'head', 'jaw', 'antler_L', 'antler_R', 'eye_L', 'eye_R', 'cheek'}
    piv = src.bones['head'].pivot
    S = 0.60
    for b in src.bones.values():
        b.rot = np.zeros(3)
    src.bones['jaw'].rot = np.array([-3.0, 0, 0])
    src.bones['antler_L'].rot = np.array([0, 0, 0])
    src.bones['cheek'].rot = np.array([-1.5, 0, 0])
    M = src.matrices()
    m = new('wailmaw_skull')
    for q in src.cubes:
        if q.bone not in names or q.mat in ('flesh', 'moss_flat') or q.glow or not q.faces:
            continue
        mb = M[q.bone]
        c = mb[:3, :3] @ q.c + mb[:3, 3] - piv
        n = kit.Cube('root', rot(9, 0, 0) @ c * S, q.size * S, rot(9, 0, 0) @ mb[:3, :3] @ q.r, q.mat)
        n.name = q.name
        n.src = dict(q.faces)
        m.cubes.append(n)
    P = np.concatenate(
        [
            (n.corners(f) @ n.r.T + n.c)
            for n in m.cubes
            if n.name in ('mandible', 'chin', 'ramus', 'cranium', 'nasal')
            for f in ('down', 'up')
        ]
    )
    lo, hi = P.min(0), P.max(0)
    sh = np.array([0, -lo[1] + 0.05, -(lo[2] + hi[2]) / 2 + 1.0])
    rects = []
    for n in m.cubes:
        n.c = n.c + sh
        for f, (u0, v0, u1, v1) in n.src.items():
            rects.append((round((u1 - u0) * 2), round((v1 - v0) * 2), n, f))
    rects.sort(key=lambda r: (-r[1], -r[0]))
    Wd = 256
    x = y = hgt = 0
    img = np.zeros((256, 256, 4), np.uint8)
    for w, h, n, f in rects:
        if x + w > Wd:
            x = 0
            y += hgt
            hgt = 0
        u0, v0 = round(n.src[f][0] * 2), round(n.src[f][1] * 2)
        img[y : y + h, x : x + w] = src.tex[v0 : v0 + h, u0 : u0 + w]
        n.faces[f] = (x / 2, y / 2, (x + w) / 2, (y + h) / 2)
        x += w
        hgt = max(hgt, h)
    H = 128 if y + hgt <= 128 else 256
    m.tw, m.th = 128, H / 2
    save(Image.fromarray(img[:H]), 'block', 'wailmaw_skull.png')
    disp = {
        'gui': {'rotation': [18, 215, 0], 'translation': [-0.5, -1.5, 0], 'scale': [0.62, 0.62, 0.62]},
        'ground': {'translation': [0, 3, 0], 'scale': [0.5, 0.5, 0.5]},
        'fixed': {'rotation': [0, 180, 0], 'translation': [0, 0, 0], 'scale': [0.8, 0.8, 0.8]},
        'head': {'translation': [0, 12, 0], 'scale': [1.15, 1.15, 1.15]},
        'thirdperson_righthand': {
            'rotation': [45, 45, 0],
            'translation': [0, 3, 0],
            'scale': [0.45, 0.45, 0.45],
        },
        'firstperson_righthand': {
            'rotation': [0, 215, 0],
            'translation': [0, 2, 0],
            'scale': [0.5, 0.5, 0.5],
        },
    }
    print(
        'skull',
        to_block(m, 'wailmaw_skull', 'wailmaw:block/wailmaw_skull', display=disp),
        'faces, texture',
        (Wd, H),
    )
    # the same skull hung on a wall: back of the head against it, snout tipped down a little
    tip = rot(-14, 0, 0)
    for n in m.cubes:
        n.c = tip @ n.c
        n.r = tip @ n.r
    P = np.concatenate(
        [
            (n.corners(f) @ n.r.T + n.c)
            for n in m.cubes
            if n.name in ('cranium', 'nasal')
            for f in ('down', 'up')
        ]
    )
    lo, hi = P.min(0), P.max(0)
    for n in m.cubes:
        n.c = n.c + np.array([0, 9 - (lo[1] + hi[1]) / 2, 7.9 - hi[2]])
    to_block(m, 'wailmaw_skull_wall', 'wailmaw:block/wailmaw_skull', display={})
    m.tex = img[:H]
    return m


def egg():
    im = Image.new('RGBA', (16, 16))
    px = im.load()
    rows = [
        '................',
        '....b......b....',
        '...bb..bb..bb...',
        '....bb.bbb.b....',
        '.....bWWWWb.....',
        '....WWWWWWWw....',
        '....WKKWKKWw....',
        '....WKoWoKWw....',
        '....WWWWWWww....',
        '.....WWWWww.....',
        '.....WKWKww.....',
        '.....wWWWww.....',
        '.....RtRtRt.....',
        '......wwww......',
        '................',
        '................',
    ]
    col = {
        'b': (94, 72, 56),
        'W': (214, 201, 176),
        'w': (160, 142, 118),
        'K': (24, 16, 12),
        'o': (255, 255, 250),
        'R': (92, 22, 18),
        't': (232, 224, 204),
    }
    for y, r in enumerate(rows):
        for x, ch in enumerate(r):
            if ch in col:
                px[x, y] = (*col[ch], 255)
    save(im, 'item', 'wailmaw_spawn_egg.png')


DECALS = {
    'blood_stain': (stain, 6, 100),
    'blood_pool': (pool, 4, 200),
    'blood_smear': (smear, 4, 300),
    'bloody_handprint': (handprint, 3, 400),
    'claw_marks': (claws, 3, 500),
}


def main():
    for n, (fn, k, s) in DECALS.items():
        for i in range(k):
            save(fn(s + i), 'block', f'{n}_{i}.png')
    gore_pile()
    bone_pile()
    ribcage()
    skull()
    egg()


if __name__ == '__main__':
    main()
