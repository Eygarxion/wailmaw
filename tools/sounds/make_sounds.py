#!/usr/bin/env python3
"""Every sound of the Wailmaw, made from scratch: throats, wood, leaves and bone are physical models.

make_sounds.py [name ...] writes only the sounds whose names start like that.
The spoken lines in takes/ come from say.py.
"""

import json
import os
import sys

import numpy as np
import soundfile as sf

from dsp import *
from matter import *
from speech import Speech
from throat import AAH, EEE, EHH, MMM, OOH, SNARL, UHH, between, sing

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get('OUT') or os.path.join(HERE, '../../src/main/resources/assets/wailmaw/sounds')

SOUNDS = {}


def sound(lufs, takes=1):
    """Marks a function that makes a sound: how loud it ends up, and how many versions of it there are."""

    def mark(f):
        SOUNDS[f.__name__.rstrip('_')] = (f, lufs, takes)
        return f

    return mark


# ---- its voices


def beast(length, pitch, mouth, force, seed, size=34, **how):
    usual = dict(tense=0.95, wild=0.8, air=0.25, wet=0.12, flap=0.85, flaprate=38, hiss=0.2, bright=1500)
    usual |= dict(chest=0.1, chew=0.35, shake=0.08, sway=0.1, moods=0.3, gusts=0.38)
    return unit(sing(length, pitch, mouth, force, size=size, seed=seed, **(usual | how)))


def stolen(length, pitch, mouth, force, seed, size=17, **how):
    usual = dict(tense=0.9, wild=0.6, air=0.4, wet=0.1, flap=0.6, flaprate=70)
    usual |= dict(chew=0.15, moods=0.3, gusts=0.15)
    return unit(sing(length, pitch, mouth, force, size=size, seed=seed, **(usual | how)))


OPEN = (SNARL, UHH, OOH, EHH, AAH)

with open(os.path.join(HERE, 'throats.json')) as f:
    THROATS = json.load(f)


def opened(v):
    """0 shows the teeth, 4 is as wide as it goes."""
    i = min(int(v), 3)
    return between(OPEN[i], OPEN[i + 1], v - i)


def together(t, share=1.0, own=1.0):
    """Its own throat and a stolen one do the same thing at the same time. t: one of the throats.json"""
    length, top = t['length'], t['pitch']
    up = length * t['rise']
    wide = max(up + 0.02, length * t['opens'])
    late = max(wide, length * 0.6) + 0.001
    pitch = [(0, top * t['start']), (up, top), (late, top * 0.88), (length, top * t['fall'])]
    mouth = [(at, opened(v)) for at, v in zip((0, up, wide, length), t['mouth'])]
    force = [(0, 0.1), (t['attack'], 1), (max(length * t['hold'], t['attack'] + 0.02), 0.9), (length, 0)]
    y = own * beast(length, pitch, mouth, force, t['seed'], **t['own'])
    if t['share'] * share > 0:
        above = [(at, f * t['above']) for at, f in pitch]
        y += (
            t['share']
            * share
            * stolen(length, above, mouth, force, t['seed'] + 31, bright=6000, **t['stolen'])
        )
    return unit(y)


def breath(length, seed, size=24, start=EHH, end=OOH, sharp=0.7):
    force = [(0, 0.03), (length * sharp, 1), (length * 0.95, 0.8), (length, 0)]
    how = dict(
        voice=0,
        air=7,
        hiss=0.95,
        flap=0.2,
        flaprate=[(0, 24), (length, 44)],
        wet=0.18,
        gusts=0.14,
        bright=5200,
    )
    return unit(sing(length, 120, [(0, start), (length, end)], force, size=size, seed=seed, **how))


def sigh(length, seed, size=22):
    force = [(0, 0), (length * 0.16, 1), (length * 0.6, 0.5), (length, 0)]
    how = dict(voice=0.06, tense=0.4, wild=0.8, air=6, hiss=1.2, flap=0.2, wet=0.18, gusts=0.15, bright=4600)
    how['flaprate'] = [(0, 26), (length, 14)]
    return unit(
        sing(length, [(0, 80), (length, 48)], [(0, EHH), (length, UHH)], force, size=size, seed=seed, **how)
    )


def timber(length, rate, seed, size=2.8):
    n = secs(length)
    groan = unit(hinge(length, rate, seed, size, 0.08, 0.02, 0.6, decay=0.09))
    fibres = debris(
        n, 260 * np.abs(lp(np.abs(groan), 18)) * 4, 600, 5200, (0.0004, 0.003), seed + 8, 2.6, 0.4
    )
    return groan + 0.4 * unit(fibres)


def teeth(size=1.0, seed=1):
    x = unit(plank(hit(0.12, 0.0002, seed, 0.5), 0.45 * size, seed, 12, 420, 5200, 0.4, 0.35))
    return x + 0.35 * unit(plank(hit(0.12, 0.0006, seed + 1), size, seed + 2, 8, 200, 1400, 0.5, 0.6))


def line(name, throat=1.0, slow=1.0, **how):
    s = Speech.take(name)
    at = np.linspace(0, s.n - 1.001, int(s.n * slow))
    return unit(s.say(at, throat=throat, **how))


# what it calls, the vowel the line ends on, how long the throat of that person is
CALLS = (
    ('somebody', EEE, 14.5),
    ('please', EEE, 17),
    ('anybody', EHH, 17),
    ('over_here', EHH, 17.5),
    ('dont_leave', EHH, 17),
    ('it_hurts', UHH, 14.5),
    ('where', AAH, 17),
    ('no', EEE, 14.5),
)


@sound(-12, 8)
def help_(i):
    name, vowel, size = CALLS[i]
    seed = 10 + 11 * i
    s = Speech.take(name)
    at = s.stretch(0.2, 2.3)
    n = len(at)
    t = np.arange(n) * 0.005
    length = t[-1]
    # not before the last word can be understood
    ending = s.vowels()[1][-1]
    turn = t[np.searchsorted(at, ending[0] + 0.4 * len(ending))]
    k = np.clip((t - turn) / (length - turn), 0, 1)
    tune = (
        s.tune(at)
        * 1.06
        * (1 + 0.015 * np.sin(2 * np.pi * 5.4 * t + i) * np.clip(t / length * 2 - 0.4, 0, 1))
    )
    tune *= (1 + 0.09 * k * np.sin(2 * np.pi * 3.1 * t)) * 2 ** (-5 * k**2 / 12)
    human = unit(s.say(at, tune, 1.1, 1 - 0.34 * k**1.4, 4, 0.02 + 0.3 * k, 1 - 0.7 * k))
    y = np.zeros(len(human) + secs(1.1))
    put(y, human, 0)

    # the same note goes on in a throat that grows
    a = length - turn + 0.75
    later = np.arange(0, a, 0.005)
    note = np.interp(later, t[t >= turn] - turn, tune[t >= turn]) * 2 ** (
        -7 * np.clip(later - (a - 0.75), 0, 1) / 12 * 1.4
    )
    mouth = [(0, vowel), (a * 0.5, vowel), (a * 0.8, OOH), (a, SNARL)]
    force = [(0, 0), (a * 0.35, 0.8), (a * 0.65, 1), (a, 0)]
    mad = [(0, 0.1), (a * 0.45, 0.6), (a, 1)]
    put(y, stolen(a, note, mouth, force, seed, [(0, size), (a, 33)], wild=mad, air=0.6), turn, 0.5)
    late = [(0, 0), (a * 0.3, 0.2), (a * 0.7, 1), (a, 0)]
    put(y, beast(a, note * 0.29, mouth, late, seed + 1, 33), turn, 0.5)
    return forest(squash(y, 0.75), 0.32, 0.45)


@sound(-11, 6)
def chase(i):
    t = THROATS['chase'][i]
    seed = t['seed']
    y = np.zeros(secs(3.2))
    if i == 1:
        # twice, the second time it means it
        put(y, together(THROATS['snarl'][4]), 0, 0.75)
        put(y, breath(0.3, seed + 2), 0.55, 0.14)
        put(y, together(t), 0.84)
    elif i == 2:
        put(y, together(t), 0)
        put(y, breath(0.55, seed + 4), 1.2, 0.2)
    elif i == 4:
        # running: out, in, out, in, out
        for k, at in enumerate((0, 0.62)):
            put(y, together(THROATS['snarl'][(5, 1)[k]]), at, 0.55 + 0.1 * k)
            put(y, breath(0.22, seed + 20 + k, 28), at + 0.4, 0.14)
        put(y, together(t), 1.24)
    else:
        put(y, breath(0.42, seed + 3), 0, 0.13)
        put(y, together(t), 0.34)
        put(
            y,
            timber(t['length'], [(0, 80), (t['length'] * 0.5, 150), (t['length'], 70)], seed + 7),
            0.34,
            0.06,
        )
    return forest(y, 0.22)


@sound(-11.5, 4)
def snarl(i):
    t = THROATS['snarl'][i]
    y = np.zeros(secs(t['length'] + 0.25))
    put(y, together(t), 0)
    put(y, teeth(1.2, t['seed']), t['length'] - 0.06, 0.2)
    return forest(y, 0.15)


@sound(-12, 4)
def hurt(i):
    t = THROATS['hurt'][i]
    y = np.zeros(secs(t['length'] + 0.3))
    put(y, together(t, 1.3), 0.015)
    # there is wood under the skin
    put(y, unit(snap(1.5, t['seed'] + 2, 3)), 0, 0.28)
    return forest(y, 0.18)


@sound(-18, 5)
def idle(i):
    y = np.zeros(secs(2.7))
    seed = 60 + 7 * i
    g = rng(seed)
    if i == 0:
        # it hums what it heard somebody hum
        force = [(0, 0), (0.25, 0.8), (1.2, 0.7), (1.9, 0)]
        pitch = [(0, 128), (0.5, 164), (1.1, 139), (1.9, 92)]
        put(
            y,
            stolen(
                1.9,
                pitch,
                [(0, MMM), (0.7, OOH), (1.9, MMM)],
                force,
                seed,
                19,
                nose=0.7,
                flap=0.15,
                tense=0.5,
                wild=0.12,
            ),
            0.2,
        )
        put(y, breath(0.8, seed + 1, 30, UHH, OOH), 1.8, 0.2)
    if i == 1:
        force = [(0, 0), (0.5, 0.7), (1.6, 1), (2.4, 0)]
        pitch = [(0, 44), (1.2, 62), (2.4, 38)]
        put(y, beast(2.4, pitch, between(SNARL, MMM, 0.35), force, seed, flaprate=21, nose=0.6), 0.1)
    if i == 2:
        # single slaps of folds that are much too big
        force = [(0, 0), (0.1, 1), (1.6, 0.8), (2.0, 0)]
        pitch = [(0, 26), (0.7, 13), (1.2, 19), (2.0, 9)]
        put(
            y,
            beast(
                2.0,
                pitch,
                [(0, UHH), (1.0, EHH), (2.0, UHH)],
                force,
                seed,
                24,
                flap=0,
                tense=1,
                bright=4200,
                wet=0.15,
                air=0.6,
            ),
            0.2,
        )
    if i == 3:
        # in, and out again after a while
        put(y, breath(0.95, seed, 26), 0.05, 0.5)
        put(y, sigh(1.4, seed + 1, 26), 1.2)
    if i == 4:
        pitch = [(0, 80), (0.6, 118), (1.5, 60)]
        mouth = [(0, MMM), (0.6, OOH), (1.5, MMM)]
        put(y, beast(1.5, pitch, mouth, [(0, 0), (0.3, 1), (1.5, 0)], seed, nose=0.8, flaprate=24), 0.35)
    # it can not keep its joints still
    for t in np.cumsum(g.uniform(0.15, 0.9, 3)):
        put(
            y,
            unit(snap(g.uniform(1.0, 1.8), seed + int(t * 100), int(g.integers(1, 4)))),
            t,
            g.uniform(0.05, 0.2),
        )
    return forest(y, 0.3, 0.25)


@sound(-18.5, 3)
def sniff(i):
    y = np.zeros(secs(2.2))
    t = 0.05
    for k, length in enumerate(((0.2, 0.18, 0.24), (0.13, 0.12, 0.14, 0.3), (0.24, 0.3))[i]):
        put(y, breath(length, 90 + 10 * i + k), t, 0.55 + 0.1 * k)
        t += length + (0.07, 0.05, 0.08)[i]
    put(y, sigh((1.0, 0.9, 1.1)[i], 110 + i, (22, 18, 25)[i]), t + 0.05, 0.9)
    return forest(y, 0.1)


@sound(-9, 2)
def scream_(i):
    y = np.zeros(secs(3.9))
    at, length = 0.66, 2.1
    seed = (80, 91)[i]
    put(y, breath(0.62, seed, 32, OOH, AAH, 0.85), 0, 0.17)
    put(y, unit(snap(1.6, seed + 1, 4)), 0.5, 0.2)
    force = [(0, 0), (0.03, 1), (1.43, 0.95), (1.85, 0.5), (length, 0)]
    mouth = [(0, UHH), (0.09, AAH), (1.47, AAH), (length, EHH)]
    mad = [(0, 0.2), (0.4, 0.6), (1.6, 0.8), (length, 1)]
    for top, size, k, level in (
        (1120, 14, 33, (1.0, 0.35)[i]),
        ((560, 600)[i], (17, 16.5)[i], seed, (0.4, 1.0)[i]),
    ):
        pitch = [(0, top * 0.54), (0.07, top), (0.6, top * 1.15), (1.3, top), (length, top * 0.5)]
        put(y, stolen(length, pitch, mouth, force, k, size, wild=mad), at, level)
    t = THROATS['scream'][i]
    put(y, together(t | dict(rise=0.05, opens=0.25, start=0.6), 0), at, 0.25)
    put(y, together(t, 0.5), at + (1.05, 1.15)[i], 0.62)
    return forest(squash(y, 0.8), 0.2)


@sound(-12, 3)
def wail(i):
    length = (3.0, 2.8, 3.2)[i]
    top, size, seed = ((560, 17, 80), (1120, 14, 33), (950, 14, 33))[i]
    turn = length * 0.6
    t = np.linspace(0, length, int(length * 200))
    # the third one can not stop sobbing
    sobs = (
        (0, 0, 0.8)[i] * (0.5 + 0.5 * np.sin(2 * np.pi * 4.2 * t)) ** 3 * np.clip(t / length * 2 - 0.4, 0, 1)
    )
    force = np.interp(t, [0, 0.08, length * 0.7, length * 0.9, length], [0, 1, 0.9, 0.4, 0]) * (1 - sobs)
    pitch = [(0, 0.5), (0.2, 1), (length * 0.35, 1.12), (length * 0.65, 0.95), (length, 0.42)]
    pitch = [(at, top * v) for at, v in pitch]
    mouth = [(0, UHH), (0.25, AAH), (length * 0.65, AAH), (length, OOH)]
    mad = [(0, 0.1), (length * 0.25, 0.45), (length * 0.8, 0.75), (length, 1)]
    grow = [(0, size), (turn, size), (length, size * 1.6)]
    y = np.zeros(secs(length + 1.4))
    put(y, stolen(length, pitch, mouth, force, seed, grow, wild=mad, flap=0.5), 0)
    put(y, together(THROATS['chase'][(5, 3, 0)[i]], 0), turn - (0.3, 0, 0.2)[i], (0.6, 0.55, 0.5)[i])
    return forest(y, 0.4, 0.65)


@sound(-10.5)
def death(i):
    y = np.zeros(secs(5.0))
    length = 2.2
    pitch = [(0, 330), (0.12, 610), (0.7, 560), (1.3, 380), (length, 140)]
    mouth = [(0, UHH), (0.1, AAH), (1.4, EHH), (length, UHH)]
    force = [(0, 0), (0.04, 1), (1.2, 0.8), (length, 0)]
    put(y, stolen(length, pitch, mouth, force, 300, 17, wild=[(0, 0.3), (length, 1)]), 0.1, 1)
    put(
        y,
        stolen(1.5, [(0, 800), (0.1, 1240), (1.5, 500)], mouth, [(0, 0), (0.05, 1), (1.5, 0)], 301, 14),
        0.12,
        0.45,
    )
    put(y, beast(length, [(p, v * 0.33) for p, v in pitch], mouth, force, 302, 33, bright=2000), 0.1, 0.9)
    put(y, unit(thump(64, 0.5, 303)), 1.1, 0.7)
    put(y, unit(snap(1.6, 304, 4)), 1.12, 0.5)
    put(y, timber(1.4, [(0, 90), (0.6, 40), (1.4, 14)], 305, 3.0), 1.3, 0.35)
    put(y, unit(thump(50, 0.7, 306, 0.12)), 2.6, 1.1)
    put(y, unit(snap(2.2, 307, 7)), 2.61, 0.8)
    n = secs(0.8)
    put(y, unit(leaves(n, env(n, (0, 1500), (0.1, 500), (0.8, 0)), 308)), 2.62, 0.35)
    put(
        y,
        beast(
            1.1,
            [(0, 52), (1.1, 22)],
            [(0, OOH), (1.1, UHH)],
            [(0, 0), (0.15, 0.8), (1.1, 0)],
            309,
            28,
            flap=0.3,
        ),
        2.8,
        0.3,
    )
    out = forest(y, 0.25)
    last_words = line('last', 1.0, 1.15, breath=0.35)
    return put(out, forest(last_words, 0.4, 0.3), 3.75, 0.16)


# ---- what it does to the world


def forest_step(seed, f, length, weight, crunch, quick=1.0, soft=0.03):
    g = rng(seed)
    y = np.zeros(secs(length))
    n = secs(0.42 / quick)
    e = lambda *p: env(n, *[(t / quick, v) for t, v in p])
    put(y, thump(f, 0.6, seed, 0.085, weight, soft), 0.01)
    leaf = e((0, 0), (0.05, 520), (0.1, 420), (0.16, 110), (0.25, 460), (0.42, 0)) * crunch
    put(y, unit(leaves(n, leaf, seed + 3)), 0, 0.35)
    put(y, unit(soil(n, e((0, 0), (0.03, 1), (0.1, 0.5), (0.22, 0.6), (0.42, 0)), seed + 4)), 0, 0.9)
    for t in (g.uniform(0.03, 0.08), g.uniform(0.18, 0.3)):
        put(y, unit(snap(g.uniform(0.9, 1.6), seed + int(t * 1000), 2)), t / quick, g.uniform(0.04, 0.12))
    return y


@sound(-14.5, 4)
def step_heavy(i):
    y = forest_step(400 + 7 * i, 50 + 4 * i, 1.0, 1.1, 1.0, soft=0.045)
    put(y, timber(0.42, [(0, 80), (0.2, 150), (0.42, 70)], 430 + i, 2.4), 0.12, 0.05)
    return forest(y, 0.1)


@sound(-19, 3)
def step_drag(i):
    n = secs(0.95)
    y = np.zeros(secs(1.2))
    pull = np.sin(np.pi * np.clip(np.arange(n) / n, 0, 1) ** (0.8, 1.1, 0.95)[i]) ** 1.4
    pull = pull * (0.65 + 0.35 * wander(n, 6, 440 + i))
    put(y, unit(leaves(n, 700 * pull, 441 + i)), 0, 0.3)
    put(y, unit(soil(n, pull, 445 + i)), 0, 0.9)
    put(y, unit(debris(n, 45 * pull, 500, 2400, (0.002, 0.008), 449 + i, 2.4, 0.7)), 0, 0.3)
    put(y, thump(72, 0.3, 453 + i, 0.05), 0.8, 0.4)
    return forest(y, 0.18)


@sound(-14, 5)
def step_run(i):
    y = forest_step(460 + 7 * i, 60 + 5 * i, 0.6, 1.0, 1.4, 1.7)
    return forest(y, 0.09)


def claws(seed, count=4):
    g = rng(seed)
    y = np.zeros(secs(0.3))
    for k in range(count):
        put(
            y,
            tap(g.uniform(0.7, 1.1), seed + k, 0.15),
            0.006 + 0.013 * k + g.uniform(0, 0.006),
            g.uniform(0.4, 1),
        )
    return y


@sound(-17, 4)
def step_claw(i):
    y = forest_step(500 + 7 * i, 78 + 6 * i, 0.55, 0.6, 1.1, 1.9)
    put(y, claws(520 + 5 * i), 0.004, 0.35)
    return forest(y, 0.09)


@sound(-13, 3)
def attack(i):
    length = (0.5, 0.44, 0.56)[i]
    n = secs(length)
    y = np.zeros(secs(length + 0.2))
    v = 6.4 * np.exp(-0.5 * ((np.linspace(0, 1, n) - 0.5) / 0.17) ** 2)
    put(y, cut(length, v, (1.9, 1.4, 1.1, 0.8, 0.6), 530 + i), 0, 1)
    put(y, cut(length, v * 0.6, (4.5, 3.2), 540 + i), 0, 0.7)
    put(y, timber(0.24, [(0, 60), (0.24, 120)], 545 + i, 2.2), 0.03, 0.12)
    return forest(y, 0.12)


@sound(-12.5, 3)
def bite(i):
    y = np.zeros(secs(0.75))
    seed = 550 + 9 * i
    put(y, teeth(1.5, seed), 0.012, 1.0)
    put(y, teeth(1.0, seed + 1), 0.024, 0.6)
    put(y, unit(snap(0.8, seed + 2, (3, 2, 4)[i], 0.7)), 0.03, 0.55)
    put(y, squelch(0.35, seed + 3, 200, 1400), 0.03, 0.4)
    put(y, thump(105, 0.2, seed + 4, 0.04), 0, 0.5)
    return forest(y, 0.08)


@sound(-11, 3)
def smash(i):
    seed = 580 + 13 * i
    g = rng(seed)
    n = secs(1.2)
    y = np.zeros(n)
    put(y, thump(66, 0.5, seed, 0.09, 1.0, 0.006), 0, 0.8)
    put(y, unit(snap(2.2, seed + 1, 8)), 0, 1.0)
    put(y, unit(snap(1.3, seed + 2, 7)), g.uniform(0.03, 0.07), 0.8)
    fall = env(n, (0, 2400), (0.07, 700), (0.35, 90), (0.8, 22), (1.2, 0))
    put(y, unit(debris(n, fall, 420, 5200, (0.001, 0.009), seed + 3, 2.4, 0.6)), 0.01, 0.6)
    for _ in range(4):
        put(
            y,
            tap(g.uniform(1.2, 2.4), seed + int(g.integers(99)), 0.3),
            g.uniform(0.25, 0.85),
            g.uniform(0.05, 0.22),
        )
    return forest(y, 0.14)


@sound(-12)
def stumble(i):
    y = np.zeros(secs(1.6))
    put(y, unit(snap(1.6, 620, 5)), 0.14, 0.7)
    put(y, together(THROATS['snarl'][5]), 0.13, 0.5)
    put(y, thump(52, 0.7, 622, 0.12, 1.3), 0.38, 1.2)
    put(y, thump(70, 0.4, 623), 0.5, 0.7)
    put(y, unit(snap(2.0, 624, 6)), 0.39, 0.6)
    n = secs(0.95)
    put(y, unit(leaves(n, env(n, (0, 0), (0.03, 1500), (0.25, 700), (0.95, 0)), 625)), 0.39, 0.55)
    put(y, unit(soil(n, env(n, (0, 0), (0.03, 1), (0.95, 0)), 626)), 0.39, 0.6)
    return forest(y, 0.18)


@sound(-13)
def dawn(i):
    length = 4.0
    n = secs(length)
    y = np.zeros(n)
    pitch = [(0, 120), (0.4, 320), (1.0, 250), (1.8, 90)]
    mouth = [(0, UHH), (0.4, AAH), (1.2, OOH), (1.8, MMM)]
    force = [(0, 0), (0.15, 1), (1.1, 0.8), (1.8, 0)]
    put(y, stolen(1.8, pitch, mouth, force, 630, [(0, 18), (1.8, 32)], wild=[(0, 0.3), (1.8, 1)]), 0.2, 0.45)
    put(y, beast(1.9, [(p, v * 0.34) for p, v in pitch], mouth, force, 631, 34), 0.2, 0.6)
    sink = env(n, (0, 0), (1.3, 0.1), (2.1, 1), (3.2, 0.9), (4.0, 0))
    deep = lp(white(n, 632), 130) * (1 + 0.5 * wander(n, 11, 633))
    y += 0.5 * unit(deep) * sink + 0.5 * unit(soil(n, sink, 634))
    y += 0.4 * unit(leaves(n, 900 * sink, 635))
    for k in range(6):
        rate = [(0, 24 + 5 * k), (0.5, 80 + 9 * k), (0.9, 30)]
        put(y, timber(0.9, rate, 640 + k, 3.2 - 0.25 * k), 1.1 + 0.4 * k, 0.35)
        put(y, unit(snap(2.4 - 0.2 * k, 650 + k, 2)), 1.5 + 0.36 * k, 0.3)
    return forest(fade(y, 0.02, 0.4), 0.25)


@sound(-15.5, 3)
def feed(i):
    seed = 660 + 17 * i
    g = rng(seed)
    y = np.zeros(secs(1.6))
    put(y, squelch(0.62, seed, 190, 1400), 0.02, 0.9)
    put(y, unit(snap(1.2, seed + 1, 4, 0.8)), 0.09, 0.45)
    put(y, squelch(0.7, seed + 2, 220, 1100), 0.66, 1.0)
    put(y, unit(snap(1.1, seed + 3, 3, 0.8)), 0.66 + g.uniform(0.03, 0.12), 0.3)
    for k in range(3):
        put(
            y,
            teeth(g.uniform(0.9, 1.3), seed + 5 + k),
            0.72 + 0.2 * k + g.uniform(0, 0.04),
            g.uniform(0.06, 0.14),
        )
    low = [(0, 0), (0.3, 1), (0.9, 0.7), (1.2, 0)]
    put(y, beast(1.2, [(0, 52), (0.6, 74), (1.2, 46)], MMM, low, seed + 20, nose=0.8, flaprate=22), 0.2, 0.2)
    return forest(y, 0.06)


@sound(-14)
def pet_taken(i):
    y = np.zeros(secs(5.4))
    for k in range(3):
        put(y, forest_step(700 + k, 52, 1.0, 1.1, 0.8), 0.15 + 0.55 * k, 0.5 + 0.12 * k)
    put(y, timber(0.7, [(0, 80), (0.4, 160), (0.7, 90)], 710), 1.1, 0.1)
    # a small throat, afraid
    for t, a, f, g in ((1.9, 0.17, 1130, 0.6), (2.12, 0.14, 1240, 0.7), (2.32, 0.42, 1480, 1.0)):
        pitch = [(0, f * 0.7), (a * 0.25, f), (a, f * 0.45)]
        force = [(0, 0), (a * 0.2, 1), (a * 0.7, 0.7), (a, 0)]
        mouth = [(0, UHH), (a * 0.3, AAH), (a, OOH)]
        put(y, stolen(a, pitch, mouth, force, 720 + int(t * 9), 9, wild=0.12, flap=0.15), t, 0.55 * g)
    put(y, thump(58, 0.5, 730, 0.1), 2.28, 0.8)
    put(y, teeth(1.5, 731), 2.62, 0.6)
    put(y, unit(snap(0.9, 732, 5)), 2.66, 0.5)
    put(y, squelch(0.6, 733, 160, 1000, 0.3), 2.75, 0.3)
    put(y, squelch(0.6, 734, 160, 900, 0.3), 3.6, 0.27)
    put(y, unit(snap(0.8, 735, 3)), 3.72, 0.2)
    put(y, beast(1.2, [(0, 50), (0.6, 72), (1.2, 42)], OOH, [(0, 0), (0.3, 1), (1.2, 0)], 736), 4.05, 0.35)
    return forest(lp(y, 2400), 0.3, 0.2)


@sound(-17, 2)
def gore_place(i):
    y = np.zeros(secs(0.6))
    put(y, squelch(0.42, 740 + i, 170, 1000), 0, 0.9)
    put(y, thump(88, 0.25, 742 + i, 0.05), 0.01, 0.5)
    return y


@sound(-17, 2)
def gore_break(i):
    y = np.zeros(secs(0.6))
    put(y, squelch(0.34, 750 + i, 220, 1500), 0, 0.9)
    put(y, unit(snap(0.7, 752 + i, 3, 0.6)), 0.03, 0.3)
    return y


def bones(seed, count, spread):
    g = rng(seed)
    y = np.zeros(secs(0.5))
    t = 0.0
    for k in range(count):
        size = g.uniform(0.35, 0.75)
        x = unit(plank(hit(0.15, 0.00025, seed + k, 0.5), size, seed + 3 * k, 14, 380, 6000, 0.5, 0.4))
        put(y, x, t, 1.0 if k == 0 else g.uniform(0.3, 0.8))
        t += g.exponential(spread) + 0.008
    return y


@sound(-18, 2)
def bone_place(i):
    return bones(770 + 9 * i, 4, 0.03)


@sound(-18, 2)
def bone_break(i):
    y = bones(790 + 9 * i, 5, 0.04)
    put(y, unit(snap(0.7, 795 + i, 5, 1.4)), 0, 0.9)
    return y


@sound(-18)
def bury(i):
    n = secs(0.6)
    y = np.zeros(secs(0.8))
    # the blade goes in, then it all slides off
    put(y, unit(soil(n, env(n, (0, 0), (0.07, 0.6), (0.14, 0.2), (0.24, 1), (0.6, 0)), 760)), 0, 0.7)
    grains = env(n, (0, 0), (0.06, 2200), (0.14, 300), (0.24, 3000), (0.42, 900), (0.6, 0))
    put(y, unit(debris(n, grains, 500, 4200, (0.0005, 0.0025), 761, 2.6, 0.35)), 0, 0.8)
    put(y, unit(leaves(n, grains * 0.2, 762)), 0, 0.3)
    return forest(y, 0.06)


# ----


def save(name, x):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name + '.ogg')
    for _ in range(3):
        # the encoder overshoots on hard transients and the game would clip that
        sf.write(path, x.astype(np.float32), SR, format='OGG', subtype='VORBIS')
        top = np.abs(sf.read(path)[0]).max()
        if top <= 0.97:
            break
        x = x * 0.95 / top


def end(x, quiet=0.0012):
    loud = np.where(np.abs(x) > quiet)[0]
    return fade(x[: min(len(x), loud[-1] + secs(0.05))], 0.002, 0.04)


if __name__ == '__main__':
    wanted = tuple(sys.argv[1:])
    for name, (make, lufs, takes) in SOUNDS.items():
        if wanted and not name.startswith(wanted):
            continue
        for i in range(takes):
            save(name if takes == 1 else f'{name}_{i + 1}', end(master(make(i), lufs)))
        print(name, takes, flush=True)
