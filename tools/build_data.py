#!/usr/bin/env python3
"""Everything that is plain JSON: sounds, names, block states, item models, loot, tags, mod info."""

import json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = os.path.join(ROOT, 'src/main/resources')
A = R + '/assets/wailmaw'
D = R + '/data/wailmaw'


def put(path, o):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(o, open(path, 'w', encoding='utf-8'), indent=2, ensure_ascii=False)


DECALS = {'blood_stain': 6, 'blood_pool': 4, 'blood_smear': 4, 'bloody_handprint': 3, 'claw_marks': 3}
PILES = ('gore_pile', 'bone_pile', 'torn_ribcage', 'wailmaw_skull')

# sounds: files are sounds/<event>.ogg or sounds/<event>_<n>.ogg
names = {
    'help': 'A voice calls for help',
    'wail': 'Wailmaw wails',
    'scream': 'Wailmaw screams',
    'chase': 'Wailmaw growls',
    'snarl': 'Wailmaw snarls',
    'idle': 'Something groans',
    'sniff': 'Something sniffs',
    'hurt': 'Wailmaw hurts',
    'death': 'Wailmaw dies',
    'attack': 'Wailmaw attacks',
    'bite': 'Wailmaw bites',
    'smash': 'Wailmaw smashes through',
    'stumble': 'Wailmaw stumbles',
    'dawn': 'Wailmaw sinks away',
    'feed': 'Something feeds',
    'pet_taken': 'An animal cries out outside',
    'step_heavy': 'Heavy footsteps',
    'step_drag': 'A dragging foot',
    'step_run': 'Heavy running',
    'step_claw': 'Claws scrape',
    'bury': 'Earth falls on a grave',
    'gore_place': 'Wet squelch',
    'gore_break': 'Wet squelch',
    'bone_place': 'Bones clack',
    'bone_break': 'Bones snap',
}
far = {
    'help': 72,
    'wail': 72,
    'scream': 80,
    'chase': 48,
    'death': 64,
    'dawn': 48,
    'pet_taken': 96,
    'smash': 40,
    'step_heavy': 32,
    'step_run': 36,
    'stumble': 36,
}
files = sorted(f[:-4] for f in os.listdir(A + '/sounds'))
sounds = {}
for n in names:
    v = [f for f in files if re.fullmatch(re.escape(n) + r'(_\d+)?', f)]
    assert v, n
    sounds[n] = {
        'subtitle': f'subtitles.wailmaw.{n}',
        'sounds': [
            {'name': f'wailmaw:{f}', **({'attenuation_distance': far[n]} if n in far else {})} for f in v
        ],
    }
put(A + '/sounds.json', sounds)

# names
en = {
    'itemGroup.wailmaw': 'Wailmaw',
    'entity.wailmaw.wailmaw': 'Wailmaw',
    'entity.wailmaw.pet_corpse': 'Torn Corpse',
    'item.wailmaw.wailmaw_spawn_egg': 'Wailmaw Spawn Egg',
    'block.wailmaw.blood_stain': 'Blood Stain',
    'block.wailmaw.blood_pool': 'Blood Pool',
    'block.wailmaw.blood_smear': 'Blood Smear',
    'block.wailmaw.bloody_handprint': 'Bloody Handprint',
    'block.wailmaw.claw_marks': 'Claw Marks',
    'block.wailmaw.gore_pile': 'Gore Pile',
    'block.wailmaw.bone_pile': 'Bone Pile',
    'block.wailmaw.torn_ribcage': 'Torn Ribcage',
    'block.wailmaw.wailmaw_skull': 'Wailmaw Skull',
    'message.wailmaw.buried': '%s has been laid to rest.',
    'death.attack.wailmaw_mauled': '%1$s was torn apart by %2$s',
    'commands.wailmaw.arrived': 'Wailmaw is somewhere nearby. Do not look back.',
    'commands.wailmaw.day': 'Wailmaw only comes out at night',
    'commands.wailmaw.no_tree': 'There is no tree nearby for it to hide behind',
    'commands.wailmaw.none': 'There is no Wailmaw nearby',
}
settings = {
    'spawning': 'Arrival',
    'stalking': 'Stalking',
    'chase': 'Chase',
    'pets': 'Pets',
    'effects': 'Effects',
    'nightChance': 'Chance to come',
    'treeSearchRadius': 'Tree search radius',
    'triggerDistance': 'Trigger distance',
    'crySecondsMin': 'Pause between cries (min)',
    'crySecondsMax': 'Pause between cries (max)',
    'cryVolume': 'Cry range',
    'chaseCreativePlayers': 'Chase creative players',
    'runSpeed': 'Run speed',
    'fourLeggedSpeed': 'Speed on all fours',
    'attackDamage': 'Attack damage',
    'breakBlocks': 'Break blocks',
    'dropBrokenBlocks': 'Drop broken blocks',
    'petKillChance': 'Chance to kill a pet',
    'petSearchRadius': 'Pet search radius',
    'leaveBloodStains': 'Leave blood stains',
    'cameraShake': 'Camera shake',
    'hitBloodChance': 'Blood stain chance per hit',
    'title': 'Wailmaw Settings',
    'section.wailmaw.common.toml': 'Settings',
    'section.wailmaw.common.toml.title': 'Wailmaw Settings',
}
for k, name in settings.items():
    en['wailmaw.configuration.' + k] = name
for n, text in names.items():
    en['subtitles.wailmaw.' + n] = text
put(A + '/lang/en_us.json', en)

# decals: one thin quad per face, random picture (and random turn on floors and ceilings)
none = {f: 'false' for f in ('down', 'east', 'north', 'south', 'up', 'west')}
for n, k in DECALS.items():
    for i in range(k):
        t = f'wailmaw:block/{n}_{i}'
        put(
            A + f'/models/block/{n}_{i}.json',
            {
                'render_type': 'minecraft:cutout',
                'ambientocclusion': False,
                'textures': {'particle': t, 'all': t},
                'elements': [
                    {
                        'from': [0, 0, 0.1],
                        'to': [16, 16, 0.1],
                        'faces': {
                            'north': {'uv': [16, 0, 0, 16], 'texture': '#all'},
                            'south': {'uv': [0, 0, 16, 16], 'texture': '#all'},
                        },
                    }
                ],
            },
        )
    m = [f'wailmaw:block/{n}_{i}' for i in range(k)]
    parts = []
    for face, y in (('north', 0), ('east', 90), ('south', 180), ('west', 270)):
        parts.append({'when': {face: 'true'}, 'apply': [{'model': x, **({'y': y} if y else {})} for x in m]})
    for face, x in (('up', 270), ('down', 90)):
        parts.append(
            {
                'when': {face: 'true'},
                'apply': [
                    {'model': q, 'x': x, **({'y': y} if y else {})} for q in m for y in (0, 90, 180, 270)
                ],
            }
        )
    parts.append({'when': none, 'apply': {'model': m[0]}})
    put(A + f'/blockstates/{n}.json', {'multipart': parts})
    put(A + f'/models/item/{n}.json', {'parent': 'minecraft:item/generated', 'textures': {'layer0': m[0]}})
for n in PILES:
    variants = {}
    for f, y in (('north', 0), ('east', 90), ('south', 180), ('west', 270)):
        turn = {'y': y} if y else {}
        if n == 'wailmaw_skull':
            variants[f'facing={f},hanging=false'] = {'model': f'wailmaw:block/{n}', **turn}
            variants[f'facing={f},hanging=true'] = {'model': f'wailmaw:block/{n}_wall', **turn}
        else:
            variants[f'facing={f}'] = {'model': f'wailmaw:block/{n}', **turn}
    put(A + f'/blockstates/{n}.json', {'variants': variants})
    put(A + f'/models/item/{n}.json', {'parent': f'wailmaw:block/{n}'})
put(
    A + '/models/item/wailmaw_spawn_egg.json',
    {'parent': 'minecraft:item/generated', 'textures': {'layer0': 'wailmaw:item/wailmaw_spawn_egg'}},
)

# data
for n in (*DECALS, *PILES):
    put(
        D + f'/loot_table/blocks/{n}.json',
        {
            'type': 'minecraft:block',
            'pools': [
                {
                    'entries': [{'type': 'minecraft:item', 'name': f'wailmaw:{n}'}],
                    'rolls': 1,
                    'conditions': [{'condition': 'minecraft:survives_explosion'}],
                }
            ],
            'random_sequence': f'wailmaw:blocks/{n}',
        },
    )


def drop(name, lo, hi):
    return {
        'entries': [
            {
                'type': 'minecraft:item',
                'name': name,
                'functions': [
                    {
                        'function': 'minecraft:set_count',
                        'count': {'type': 'minecraft:uniform', 'min': lo, 'max': hi},
                    }
                ],
            }
        ],
        'rolls': 1,
    }


put(
    D + '/loot_table/entities/wailmaw.json',
    {
        'type': 'minecraft:entity',
        'pools': [
            {'entries': [{'type': 'minecraft:item', 'name': 'wailmaw:wailmaw_skull'}], 'rolls': 1},
            drop('minecraft:bone', 6, 12),
            drop('minecraft:rotten_flesh', 3, 7),
            drop('minecraft:moss_block', 1, 3),
            drop('minecraft:diamond', 1, 3),
        ],
        'random_sequence': 'wailmaw:entities/wailmaw',
    },
)
put(
    D + '/tags/block/smashable.json',
    {
        'values': [
            '#minecraft:doors',
            '#minecraft:trapdoors',
            '#minecraft:fence_gates',
            '#minecraft:wooden_fences',
            '#minecraft:leaves',
            '#c:glass_blocks',
            '#c:glass_panes',
            '#minecraft:flower_pots',
            'minecraft:lantern',
            'minecraft:soul_lantern',
            'minecraft:bamboo',
            'minecraft:cobweb',
            'minecraft:scaffolding',
        ]
    },
)
put(D + '/../minecraft/tags/entity_type/can_breathe_under_water.json', {'values': ['wailmaw:wailmaw']})
put(
    R + '/pack.mcmeta', {'pack': {'description': 'Wailmaw', 'pack_format': 34, 'supported_formats': [34, 48]}}
)
os.makedirs(R + '/META-INF', exist_ok=True)
open(R + '/META-INF/neoforge.mods.toml', 'w', encoding='utf-8').write('''modLoader="javafml"
loaderVersion="[4,)"
license="All Rights Reserved"

[[mods]]
modId="wailmaw"
version="1.0.0"
displayName="Wailmaw"
credits="Spoken lines made with Kokoro and Pocket TTS by Kyutai (CC BY 4.0)"
logoFile="wailmaw_logo.png"
description=\'\'\'
It watches your home from behind a tree and calls for help with a human voice. Do not go to it.
\'\'\'

[[dependencies.wailmaw]]
modId="neoforge"
type="required"
versionRange="[21.1,)"
ordering="NONE"
side="BOTH"

[[dependencies.wailmaw]]
modId="minecraft"
type="required"
versionRange="[1.21.1]"
ordering="NONE"
side="BOTH"
''')
print('sounds', len(sounds), 'files', sum(len(v['sounds']) for v in sounds.values()), '/', len(files))
