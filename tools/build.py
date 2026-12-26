#!/usr/bin/env python3
"""Regenerates the Wailmaw model, texture, animations and the Blockbench project.
python3 build.py            the creature (needs numpy, pillow and a C compiler for kit/native.c)
python3 build_corpses.py    the torn pets
python3 build_blocks.py     stains, piles and the skull
python3 build_data.py       names, sounds.json, block states, loot, tags
python3 sounds/make_sounds.py   all sounds, from the recorded takes"""

import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from PIL import Image
from kit import paint, anim
import wailmaw_model as W, wailmaw_anims as A

RES = os.path.join(ROOT, 'src/main/resources/assets/wailmaw')
BB = os.path.join(ROOT, 'blockbench')


def dump(path, obj, compact=True):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(
        obj,
        open(path, 'w', encoding='utf-8'),
        separators=(',', ':') if compact else None,
        indent=None if compact else 1,
    )
    print('%8.1f KB  %s' % (os.path.getsize(path) / 1024, os.path.relpath(path, ROOT)))


def main():
    m = W.build()
    paint.hidden_faces(m)
    m.pack(256, 256)
    img, glow, _ = paint.paint(m, hook=W.details)
    rig = anim.Rig(m)
    A.RIG = rig
    clips = [c.bake(rig) for c in A.clips()]
    os.makedirs(os.path.join(RES, 'textures/entity'), exist_ok=True)
    os.makedirs(BB, exist_ok=True)
    Image.fromarray(img).save(os.path.join(RES, 'textures/entity/wailmaw.png'))
    Image.fromarray(glow).save(os.path.join(RES, 'textures/entity/wailmaw_glow.png'))
    dump(os.path.join(RES, 'wailmaw/geo/wailmaw.geo.json'), m.geo('geometry.wailmaw'))
    an = {
        'format_version': '1.8.0',
        'animations': {'animation.wailmaw.' + c.name: c.bedrock() for c in clips},
    }
    dump(os.path.join(RES, 'wailmaw/animations/wailmaw.animation.json'), an)
    dump(
        os.path.join(BB, 'wailmaw.bbmodel'),
        m.bbmodel('geometry.wailmaw', [('wailmaw.png', Image.fromarray(img))], clips),
    )
    print(
        len(m.cubes),
        'cubes',
        len(m.bones),
        'bones',
        sum(len(q.faces) for q in m.cubes),
        'faces;',
        len(clips),
        'animations,',
        sum(len(k) for c in clips for t in c.tracks.values() for k in t.values()),
        'keys',
    )


if __name__ == '__main__':
    main()
