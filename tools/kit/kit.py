"""Small model toolkit: bones + cubes, UV packing, posing, preview rendering and exporters.

Coordinates are Blockbench coordinates: Y up, the model faces north (-Z), +X is the creature's RIGHT side.
One unit is 1/16 block. Rotations are degrees, applied X, then Y, then Z (matrix Rz*Ry*Rx), like Blockbench.
Cube and bone positions are given for the un-rotated skeleton; bone rotations then pose it.
"""

import ctypes, json, math, os, base64, io, shutil, subprocess, uuid as _uuid
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))


def _native():
    lib = os.path.join(HERE, 'native.dll' if os.name == 'nt' else 'native.so')
    src = os.path.join(HERE, 'native.c')
    if not os.path.exists(lib) or os.path.getmtime(lib) < os.path.getmtime(src):
        cc = next((c for c in ('gcc', 'clang', 'cc') if shutil.which(c)), None)
        if not cc:
            raise SystemExit('tools/kit needs a C compiler (gcc or clang) once, to build native.c')
        subprocess.run(
            [
                cc,
                '-O3',
                '-ffast-math',
                '-shared',
                *([] if os.name == 'nt' else ['-fPIC']),
                '-o',
                lib,
                src,
                '-lm',
            ],
            check=True,
        )
    return ctypes.CDLL(lib)


_lib = _native()
FP = ctypes.POINTER(ctypes.c_float)
IP = ctypes.POINTER(ctypes.c_int)
BP = ctypes.POINTER(ctypes.c_uint8)


def _f(a):
    return a.ctypes.data_as(FP)


def _i(a):
    return a.ctypes.data_as(IP)


def _b(a):
    return a.ctypes.data_as(BP)


FACES = ('north', 'east', 'south', 'west', 'up', 'down')


# maths
def rot(rx, ry, rz):
    x, y, z = (math.radians(v) for v in (rx, ry, rz))
    cx, sx, cy, sy, cz, sz = math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z)
    return np.array(
        [
            [cz * cy, cz * sy * sx - sz * cx, cz * sy * cx + sz * sx],
            [sz * cy, sz * sy * sx + cz * cx, sz * sy * cx - cz * sx],
            [-sy, cy * sx, cy * cx],
        ]
    )


def euler(m):
    """Inverse of rot()."""
    sy = -float(np.clip(m[2, 0], -1, 1))
    y = math.asin(sy)
    if abs(sy) < 0.99999:
        x = math.atan2(m[2, 1], m[2, 2])
        z = math.atan2(m[1, 0], m[0, 0])
    else:
        x = math.atan2(-m[1, 2], m[1, 1])
        z = 0.0
    return np.degrees([x, y, z])


def norm(v):
    v = np.asarray(v, float)
    n = np.linalg.norm(v)
    return v / n if n > 1e-9 else v


def align_y(d, roll=0.0, hint=(0, 0, 1)):
    """Rotation matrix whose local -Y axis points along d (limb convention), local Z near hint."""
    y = -norm(d)
    h = np.asarray(hint, float)
    if abs(np.dot(y, norm(h))) > 0.97:
        h = np.array([1.0, 0, 0.2])
    x = norm(np.cross(y, h))
    z = np.cross(x, y)
    m = np.stack([x, y, z], 1)
    return m @ rot(0, roll, 0)


def mat4(r=None, t=None):
    m = np.eye(4)
    if r is not None:
        m[:3, :3] = r
    if t is not None:
        m[:3, 3] = t
    return m


def two_bone(m, MP, upper, lower, end, target, pole, leg=False):
    """World-space two-bone IK. Returns local rotation matrices for upper and lower, plus the lower bone's world rotation."""
    a, b, c = (m.bones[n].pivot for n in (upper, lower, end))
    A = MP[:3, :3] @ a + MP[:3, 3]
    RP = MP[:3, :3]
    l1, l2 = np.linalg.norm(b - a), np.linalg.norm(c - b)
    D = np.asarray(target, float) - A
    d = np.linalg.norm(D)
    D = D / max(d, 1e-6)
    d = min(max(d, abs(l1 - l2) + 0.05), (l1 + l2) * 0.9985)
    pole = np.asarray(pole, float)
    pole = pole - D * np.dot(pole, D)
    pole = norm(pole)
    ca = np.clip((l1 * l1 + d * d - l2 * l2) / (2 * l1 * d), -1, 1)
    sa = math.sqrt(1 - ca * ca)
    dU = D * ca + pole * sa
    K = A + dU * l1
    dL = norm(A + D * d - K)
    x = (
        norm(np.cross(D, pole)) if leg else norm(np.cross(pole, D))
    )  # hinge axis: elbows open forwards, knees backwards

    def fr(dd):
        y = -dd
        z = np.cross(x, y)
        return np.stack([x, y, z], 1)

    U, L = fr(dU), fr(dL)
    return RP.T @ U, U.T @ L, L


# model
class Bone:
    def __init__(s, name, parent, pivot, rotation=(0, 0, 0)):
        s.name, s.parent, s.pivot, s.rot = name, parent, np.array(pivot, float), np.array(rotation, float)


class Cube:
    _n = 0

    def __init__(s, bone, center, size, r=None, mat='bark', seed=None, **kw):
        Cube._n += 1
        s.bone, s.c, s.size = bone, np.array(center, float), np.array(size, float)
        s.r = np.eye(3) if r is None else np.array(r, float)
        s.mat = mat
        s.seed = Cube._n if seed is None else seed
        s.name = kw.pop('name', mat)
        s.faces = {}
        s.kw = kw
        s.s0 = kw.get('s0', 0.0)
        s.t = kw.get('t', (0.0, 0.0))
        s.skip = set(kw.get('skip', ()))
        s.glow = kw.get('glow', False)
        s.flat = kw.get('flat', False)
        s.lv = kw.get('lv', 0.0)

    def corners(s, face):
        h = s.size / 2
        x0, y0, z0 = -h
        x1, y1, z1 = h
        c = {
            'north': [(x1, y1, z0), (x0, y1, z0), (x0, y0, z0), (x1, y0, z0)],
            'south': [(x0, y1, z1), (x1, y1, z1), (x1, y0, z1), (x0, y0, z1)],
            'east': [(x1, y1, z1), (x1, y1, z0), (x1, y0, z0), (x1, y0, z1)],
            'west': [(x0, y1, z0), (x0, y1, z1), (x0, y0, z1), (x0, y0, z0)],
            'up': [(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)],
            'down': [(x0, y0, z1), (x1, y0, z1), (x1, y0, z0), (x0, y0, z0)],
        }[face]
        return np.array(c)

    NRM = {
        'north': (0, 0, -1),
        'south': (0, 0, 1),
        'east': (1, 0, 0),
        'west': (-1, 0, 0),
        'up': (0, 1, 0),
        'down': (0, -1, 0),
    }

    def face_dims(s, face):
        x, y, z = s.size
        return {
            'north': (x, y),
            'south': (x, y),
            'east': (z, y),
            'west': (z, y),
            'up': (x, z),
            'down': (x, z),
        }[face]


class Model:
    def __init__(s, name, density=2):
        s.name, s.density = name, density
        s.bones, s.order, s.cubes = {}, [], []
        s.tex = None
        s.glow = None
        s.tw = s.th = 0

    # building
    def bone(s, name, parent, pivot, rotation=(0, 0, 0)):
        s.bones[name] = Bone(name, parent, pivot, rotation)
        s.order.append(name)
        return name

    def box(s, bone, center, size, r=None, mat='bark', local=True, **kw):
        c = np.array(center, float)
        if local:
            c = c + s.bones[bone].pivot
        q = Cube(bone, c, size, r, mat, **kw)
        s.cubes.append(q)
        return q

    # posing: pose maps bone -> dict(r=(x,y,z) added to the rest rotation, p=(x,y,z), s=(x,y,z))
    def matrices(s, pose=None):
        out = {}
        for n in s.order:
            b = s.bones[n]
            p = (pose or {}).get(n, {})
            r = b.rot + np.asarray(p.get('r', (0, 0, 0)), float)
            t = b.pivot + np.asarray(p.get('p', (0, 0, 0)), float)
            m = mat4(rot(*r), t)
            if 's' in p:
                m = m @ np.diag([*np.broadcast_to(np.asarray(p['s'], float), 3), 1.0])
            m = m @ mat4(t=-b.pivot)
            out[n] = out[b.parent] @ m if b.parent else m
        return out

    def mesh(s, pose=None, bones=None):
        M = s.matrices(pose)
        P, U, N, F = [], [], [], []
        for q in s.cubes:
            if bones and q.bone not in bones:
                continue
            m = M[q.bone]
            mr = m[:3, :3] @ q.r
            c = m[:3, :3] @ q.c + m[:3, 3]
            for f, uv in q.faces.items():
                P.append(q.corners(f) @ mr.T + c)
                n = mr @ np.array(Cube.NRM[f])
                N.append(n / (np.linalg.norm(n) + 1e-9))
                u0, v0, u1, v1 = uv
                U.append([(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
                F.append(1 if q.glow else 0)
        return (
            np.array(P, np.float32),
            np.array(U, np.float32) * s.density,
            np.array(N, np.float32),
            np.array(F, np.int32),
        )

    # uv packing (units; the PNG is density times larger)
    def pack(s, width=256, height=256):
        d = s.density
        rects = []
        for q in s.cubes:
            for f in FACES:
                if f in q.skip:
                    continue
                if q.flat and f not in ('north',) and min(q.size) < 0.02:
                    if q.size[2] < 0.02 and f != 'north':
                        continue
                    if q.size[0] < 0.02 and f != 'east':
                        continue
                    if q.size[1] < 0.02 and f != 'up':
                        continue
                a, b = q.face_dims(f)
                if a < 0.02 or b < 0.02:
                    continue
                rects.append((max(1, round(a * d)), max(1, round(b * d)), q, f))
        rects.sort(key=lambda r: (-r[1], -r[0]))
        W, H = width * d, height * d
        sky = [(0, 0, W)]  # skyline segments x, y, w
        used = 0
        for w, h, q, f in rects:
            best = None
            for i in range(len(sky)):
                x, y, _ = sky[i]
                if x + w > W:
                    continue
                yy, rem, j = 0, w, i
                while rem > 0:
                    if j >= len(sky):
                        break
                    yy = max(yy, sky[j][1])
                    rem -= sky[j][2]
                    j += 1
                if rem > 0 or yy + h > H:
                    continue
                if best is None or (yy + h, x) < best[:2]:
                    best = (yy + h, x, yy, i)
            if best is None:
                raise RuntimeError(
                    'texture atlas full (%d rects, used %.0f%%)' % (len(rects), 100 * used / (W * H))
                )
            top, x, y, i = best
            new = (x, top, w)
            out = []
            for sx, sy, sw in sky:
                if sx + sw <= x or sx >= x + w:
                    out.append((sx, sy, sw))
                    continue
                if sx < x:
                    out.append((sx, sy, x - sx))
                if sx + sw > x + w:
                    out.append((x + w, sy, sx + sw - x - w))
            out.append(new)
            out.sort()
            m = []
            for seg in out:
                if m and m[-1][1] == seg[1] and m[-1][0] + m[-1][2] == seg[0]:
                    m[-1] = (m[-1][0], seg[1], m[-1][2] + seg[2])
                else:
                    m.append(seg)
            sky = m
            used += w * h
            q.faces[f] = (x / d, y / d, (x + w) / d, (y + h) / d)
        s.tw, s.th = width, height
        return len(rects), used / (W * H), max(y for _, y, _ in sky) / d

    # exporters
    @staticmethod
    def _r(v, n=4):
        return [round(float(x), n) + 0.0 for x in v]

    def geo(s, identifier, bounds=(6, 6, 2)):
        bones = []
        for n in s.order:
            b = s.bones[n]
            o = {'name': n}
            if b.parent:
                o['parent'] = b.parent
            o['pivot'] = s._r([-b.pivot[0], b.pivot[1], b.pivot[2]])
            if np.any(np.abs(b.rot) > 1e-6):
                o['rotation'] = s._r([-b.rot[0], -b.rot[1], b.rot[2]])
            cs = []
            for q in s.cubes:
                if q.bone != n:
                    continue
                f = q.c - q.size / 2
                e = euler(q.r)
                c = {'origin': s._r([-(f[0] + q.size[0]), f[1], f[2]]), 'size': s._r(q.size)}
                if np.any(np.abs(e) > 1e-4):
                    c['pivot'] = s._r([-q.c[0], q.c[1], q.c[2]])
                    c['rotation'] = s._r([-e[0], -e[1], e[2]])
                uv = {}
                for k, (u0, v0, u1, v1) in q.faces.items():
                    if k in ('up', 'down'):
                        uv[k] = {'uv': s._r([u1, v1]), 'uv_size': s._r([u0 - u1, v0 - v1])}
                    else:
                        uv[k] = {'uv': s._r([u0, v0]), 'uv_size': s._r([u1 - u0, v1 - v0])}
                c['uv'] = uv
                cs.append(c)
            if cs:
                o['cubes'] = cs
            bones.append(o)
        return {
            'format_version': '1.12.0',
            'minecraft:geometry': [
                {
                    'description': {
                        'identifier': identifier,
                        'texture_width': s.tw,
                        'texture_height': s.th,
                        'visible_bounds_width': bounds[0],
                        'visible_bounds_height': bounds[1],
                        'visible_bounds_offset': [0, bounds[2], 0],
                    },
                    'bones': bones,
                }
            ],
        }

    def bbmodel(s, identifier, textures, animations=None):
        ns = _uuid.UUID('6f1f2f0e-6a6a-4d1a-9f0a-77616c6d6177')
        uid = lambda *a: str(_uuid.uuid5(ns, s.name + '/' + '/'.join(map(str, a))))
        elements, kids = [], {n: [] for n in s.order}
        for i, q in enumerate(s.cubes):
            f, t, e = q.c - q.size / 2, q.c + q.size / 2, euler(q.r)
            faces = {
                k: (
                    {'uv': s._r(q.faces[k]), 'texture': 0}
                    if k in q.faces
                    else {'uv': [0, 0, 0, 0], 'texture': None}
                )
                for k in FACES
            }
            elements.append(
                {
                    'name': q.name,
                    'box_uv': False,
                    'rescale': False,
                    'locked': False,
                    'render_order': 'default',
                    'allow_mirror_modeling': True,
                    'from': s._r(f),
                    'to': s._r(t),
                    'autouv': 0,
                    'color': sum(map(ord, q.mat)) % 8,
                    'rotation': s._r(e),
                    'origin': s._r(q.c),
                    'faces': faces,
                    'type': 'cube',
                    'uuid': uid('c', i),
                }
            )
            kids[q.bone].append(uid('c', i))

        def node(n):
            b = s.bones[n]
            return {
                'name': n,
                'origin': s._r(b.pivot),
                'rotation': s._r(b.rot),
                'color': 0,
                'uuid': uid('b', n),
                'export': True,
                'mirror_uv': False,
                'isOpen': b.parent is None,
                'locked': False,
                'visibility': True,
                'autouv': 0,
                'children': [node(c) for c in s.order if s.bones[c].parent == n] + kids[n],
            }

        tx = []
        for i, (name, img) in enumerate(textures):
            buf = io.BytesIO()
            img.save(buf, 'PNG')
            tx.append(
                {
                    'path': '',
                    'name': name,
                    'folder': 'entity',
                    'namespace': '',
                    'id': str(i),
                    'width': img.width,
                    'height': img.height,
                    'uv_width': s.tw,
                    'uv_height': s.th,
                    'particle': False,
                    'use_as_default': i == 0,
                    'layers_enabled': False,
                    'render_mode': 'default',
                    'render_sides': 'auto',
                    'visible': True,
                    'internal': True,
                    'saved': False,
                    'uuid': uid('t', i),
                    'source': 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode(),
                }
            )
        out = {
            'meta': {'format_version': '4.10', 'model_format': 'bedrock', 'box_uv': False},
            'name': s.name,
            'model_identifier': identifier.replace('geometry.', ''),
            'visible_box': [6, 6, 2],
            'variable_placeholders': '',
            'variable_placeholder_buttons': [],
            'timeline_setups': [],
            'unhandled_root_fields': {},
            'resolution': {'width': s.tw, 'height': s.th},
            'elements': elements,
            'outliner': [node(n) for n in s.order if s.bones[n].parent is None],
            'textures': tx,
        }
        if animations:
            out['animations'] = [a.bbmodel(s, uid) for a in animations]
        return out


# preview
def look(eye, target, fov=35, aspect=1.0):
    eye, target = np.array(eye, float), np.array(target, float)
    f = norm(target - eye)
    r = norm(np.cross(f, (0, 1, 0)))
    u = np.cross(r, f)
    v = np.eye(4)
    v[0, :3], v[1, :3], v[2, :3] = r, u, -f
    v[:3, 3] = -v[:3, :3] @ eye
    t = 1 / math.tan(math.radians(fov) / 2)
    p = np.zeros((4, 4))
    p[0, 0] = t / aspect
    p[1, 1] = t
    p[2, 2] = -1
    p[2, 3] = -1
    p[3, 2] = -1
    return (p @ v).astype(np.float32)


def orbit(yaw, pitch, dist, target=(0, 38, 0)):
    """yaw 0 looks at the creature's face; positive yaw walks towards its LEFT side (-X)."""
    y, p = math.radians(yaw), math.radians(pitch)
    d = np.array([-math.sin(y) * math.cos(p), math.sin(p), -math.cos(y) * math.cos(p)])
    return np.array(target, float) + d * dist


def render(
    meshes, mvp, w, h, ss=2, bg=(0.62, 0.66, 0.70), ambient=0.4, diffuse=0.6, tint=(1, 1, 1), fog=None
):
    W, H = w * ss, h * ss
    img = np.empty((H, W, 3), np.float32)
    img[:] = bg
    z = np.full((H, W), 1e9, np.float32)
    fc = np.array(fog[0] if fog else (0, 0, 0), np.float32)
    fs, fe = (fog[1], fog[2]) if fog else (1e8, 2e8)
    ti = np.array(tint, np.float32)
    mvp = np.ascontiguousarray(mvp, np.float32)
    for (P, U, N, F), tex in meshes:
        if len(P) == 0:
            continue
        P = np.ascontiguousarray(P, np.float32)
        U = np.ascontiguousarray(U, np.float32)
        N = np.ascontiguousarray(N, np.float32)
        F = np.ascontiguousarray(F, np.int32)
        tex = np.ascontiguousarray(tex, np.uint8)
        _lib.raster(
            len(P),
            _f(P),
            _f(U),
            _f(N),
            _i(F),
            _f(ti),
            tex.shape[1],
            tex.shape[0],
            _b(tex),
            _f(mvp),
            W,
            H,
            _f(img),
            _f(z),
            ctypes.c_float(ambient),
            ctypes.c_float(diffuse),
            _f(fc),
            ctypes.c_float(fs),
            ctypes.c_float(fe),
        )
    a = np.clip(img, 0, 1).reshape(h, ss, w, ss, 3).mean((1, 3))
    return Image.fromarray((a * 255 + 0.5).astype(np.uint8))


def ground(size=160, tile=16, y=0.0, c0=(74, 96, 58), c1=(66, 86, 52)):
    P, U, N, F = [], [], [], []
    n = int(size / tile)
    for i in range(-n, n):
        for j in range(-n, n):
            x, z = i * tile, j * tile
            P.append([(x, y, z), (x + tile, y, z), (x + tile, y, z + tile), (x, y, z + tile)])
            k = (i + j) & 1
            U.append([(k, 0), (k + 0.99, 0), (k + 0.99, 0.99), (k, 0.99)])
            N.append((0, 1, 0))
            F.append(0)
    tex = np.array([[(*c0, 255), (*c1, 255)]], np.uint8)
    return (
        np.array(P, np.float32),
        np.array(U, np.float32),
        np.array(N, np.float32),
        np.array(F, np.int32),
    ), tex


def boxmesh(lo, hi, color):
    q = Cube('x', (np.array(lo, float) + np.array(hi, float)) / 2, np.array(hi, float) - np.array(lo, float))
    P, U, N, F = [], [], [], []
    for f in FACES:
        P.append(q.corners(f) + q.c)
        U.append([(0.5, 0.5)] * 4)
        N.append(Cube.NRM[f])
        F.append(0)
    return (
        np.array(P, np.float32),
        np.array(U, np.float32),
        np.array(N, np.float32),
        np.array(F, np.int32),
    ), np.array([[(*color, 255)]], np.uint8)


def sheet(images, cols, pad=4, bg=(30, 32, 36)):
    w, h = images[0].size
    rows = (len(images) + cols - 1) // cols
    out = Image.new('RGB', (cols * (w + pad) + pad, rows * (h + pad) + pad), bg)
    for i, im in enumerate(images):
        out.paste(im, (pad + (i % cols) * (w + pad), pad + (i // cols) * (h + pad)))
    return out


# ambient occlusion
def hemi(n=64):
    i = np.arange(n) + 0.5
    r = np.sqrt(i / n)
    a = math.pi * (1 + 5**0.5) * i
    return np.stack([r * np.cos(a), r * np.sin(a), np.sqrt(1 - i / n)], 1).astype(np.float32)


def texels(m, pose=None):
    d = m.density
    M = m.matrices(pose)
    out = {k: [] for k in ('px', 'py', 'pw', 'nw', 'pl', 'pb', 'nl', 'cube', 'fuv', 'fsz')}
    for ci, q in enumerate(m.cubes):
        mb = M[q.bone]
        for f, (u0, v0, u1, v1) in q.faces.items():
            w, h = round((u1 - u0) * d), round((v1 - v0) * d)
            a, b = q.face_dims(f)
            i, j = np.meshgrid(np.arange(w), np.arange(h))
            i, j = i.ravel(), j.ravel()
            fu, fv = (i + 0.5) / w, (j + 0.5) / h
            c = q.corners(f)
            L = c[0] + fu[:, None] * (c[1] - c[0]) + fv[:, None] * (c[3] - c[0])
            B = L @ q.r.T + q.c
            nl = np.array(Cube.NRM[f], float)
            nw = mb[:3, :3] @ q.r @ nl
            out['px'].append(i + round(u0 * d))
            out['py'].append(j + round(v0 * d))
            out['pl'].append(L)
            out['pb'].append(B)
            out['pw'].append(B @ mb[:3, :3].T + mb[:3, 3])
            k = len(i)
            out['nw'].append(np.broadcast_to(nw, (k, 3)))
            out['nl'].append(np.broadcast_to(nl, (k, 3)))
            out['cube'].append(np.full(k, ci, np.int32))
            out['fuv'].append(np.stack([fu, fv], 1))
            out['fsz'].append(np.broadcast_to((a, b), (k, 2)))
    return {k: np.concatenate(v) for k, v in out.items()}


def bake_ao(m, T, pose=None, rays=64, dist=9.0, ignore=()):
    M = m.matrices(pose)
    B, R, idx = [], [], {}
    for ci, q in enumerate(m.cubes):
        if q.flat or q.mat in ignore:
            continue
        mb = M[q.bone]
        r = mb[:3, :3] @ q.r
        c = mb[:3, :3] @ q.c + mb[:3, 3]
        idx[ci] = len(B)
        B.append(np.concatenate([c, r.T.ravel(), q.size / 2]))
        R.append(np.linalg.norm(q.size / 2))
    own = np.array([idx.get(int(c), -1) for c in range(len(m.cubes))], np.int32)[T['cube']]
    n = len(own)
    ao = np.zeros(n, np.float32)
    ins = np.zeros(n, np.uint8)
    own = np.ascontiguousarray(own, np.int32)
    p = np.ascontiguousarray(T['pw'], np.float32)
    nn = np.ascontiguousarray(T['nw'], np.float32)
    B = np.ascontiguousarray(np.array(B), np.float32)
    R = np.array(R, np.float32)
    D = hemi(rays)
    _lib.bake_ao(
        n, _f(p), _f(nn), _i(own), len(B), _f(B), _f(R), len(D), _f(D), ctypes.c_float(dist), _f(ao), _b(ins)
    )
    return ao, ins.astype(bool)
