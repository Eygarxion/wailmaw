"""Voices from nothing but physics: folds that open and close, and a tube of flesh in front of them (native.c)."""

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.signal import resample_poly

from dsp import SR, bp, wander
from native import call

SECTIONS = 44
VELUM = 22  # where the nose branches off
RATE = 400  # values per second of everything that moves


def shape(*pts):
    """How wide the tube is: (place from the folds 0 to the lips 1, cm2)."""
    x = [p[0] for p in pts]
    y = np.log([p[1] for p in pts])
    return np.exp(PchipInterpolator(x, y)(np.linspace(0, 1, SECTIONS)))


AAH = shape((0, 0.4), (0.05, 0.25), (0.13, 0.5), (0.22, 1.4), (0.4, 1.6), (0.6, 5), (0.8, 9), (1, 11))
EHH = shape((0, 0.4), (0.05, 0.25), (0.13, 0.5), (0.25, 2.2), (0.4, 2.4), (0.6, 3), (0.8, 6), (1, 8))
EEE = shape(
    (0, 0.4), (0.05, 0.3), (0.13, 1.5), (0.25, 4.0), (0.45, 4.2), (0.62, 0.9), (0.8, 0.7), (0.92, 2.5), (1, 4)
)
UHH = shape((0, 0.4), (0.05, 0.3), (0.13, 0.6), (0.25, 1.8), (0.5, 2.0), (0.75, 3), (1, 2.2))
OOH = shape((0, 0.4), (0.05, 0.3), (0.13, 0.6), (0.3, 2.5), (0.55, 1.6), (0.75, 4), (0.93, 2.5), (1, 0.8))
MMM = shape((0, 0.4), (0.05, 0.3), (0.13, 0.6), (0.3, 2.2), (0.55, 2.4), (0.8, 2.5), (0.96, 0.4), (1, 0.001))
# teeth on teeth, the breath hisses through the gaps
SNARL = shape(
    (0, 0.5),
    (0.05, 0.3),
    (0.13, 0.5),
    (0.25, 1.2),
    (0.4, 1.0),
    (0.6, 2.5),
    (0.85, 2.0),
    (0.95, 0.5),
    (1, 1.2),
)


def between(a, b, u):
    return np.exp(np.log(a) * (1 - u) + np.log(b) * u)


def _curve(v, n, log=False):
    if np.isscalar(v):
        return np.full(n, float(v))
    if isinstance(v, np.ndarray):
        return np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(v)), v)
    t = np.arange(n) / RATE
    at = [p[0] for p in v]
    to = [p[1] for p in v]
    return np.exp(np.interp(t, at, np.log(to))) if log else np.interp(t, at, to)


def sing(
    length,
    pitch,
    mouth,
    force=1.0,
    tense=0.7,
    wild=0.0,
    air=0.1,
    wet=0.0,
    flap=0.0,
    flaprate=30.0,
    nose=0.0,
    size=17.0,
    hiss=0.0,
    bright=12000.0,
    chest=0.0,
    chew=0.0,
    shake=0.02,
    sway=0.03,
    moods=0.0,
    gusts=0.0,
    voice=1.0,
    seed=1,
):
    """Everything can be a number, [(seconds, value), ...] or an array over the whole length.

    pitch   Hz                                  size    length of the throat in cm: a woman 14, a man 17, a bear 30
    tense   0 sighs, 1 presses                  wild    0 sings, 0.5 breaks, 1 is no voice any more
    air     breath in the voice                 voice   0 leaves only the breath
    wet     spit
    flap    flesh that flutters above the folds nose    how far it is open
    hiss    noise at the narrowest place        bright  big soft folds make a dull sound, Hz
    chew    the jaw never stands still          shake, sway, moods, gusts   the same for pitch, madness and breath
    """
    n = int(length * RATE) + 2
    get = lambda v, log=False: _curve(v, n, log)
    slow = lambda f, k: wander(n, f, seed + k, RATE)
    tone = get(pitch, True) * (1 + shake * slow(24, 900) + sway * slow(5, 901))
    mad = np.clip(get(wild) + moods * (slow(7, 902) + 0.5 * slow(19, 903)), 0, 1)
    lungs = get(force) * np.exp(gusts * (slow(11, 904) + 0.6 * slow(31, 905)))
    ctl = [tone, lungs, get(tense), mad, get(air), get(wet), get(flap), get(flaprate, True)]
    ctl += [
        get(nose),
        get(size, True) * (1 + 0.25 * chew * slow(3, 906)),
        get(hiss),
        get(bright, True),
        get(voice),
    ]

    mouth = [(0, mouth)] if isinstance(mouth, np.ndarray) else mouth
    wide = np.log(np.stack([m[1] for m in mouth]))
    t = np.arange(n) / RATE
    area = np.stack([np.interp(t, [m[0] for m in mouth], wide[:, i]) for i in range(SECTIONS)], 1)
    front = np.clip(np.linspace(-1, 1, SECTIONS), 0, 1)
    area = np.exp(area + chew * (slow(4.5, 907) + 0.4 * slow(11, 908))[:, None] * (0.3 + 1.7 * front))

    m = int(length * SR * 2)
    out, folds = np.zeros(m), np.zeros(m)
    ctl = np.ascontiguousarray(np.stack(ctl, 1))
    call(
        'throat',
        m,
        SR * 2.0,
        n,
        float(RATE),
        SECTIONS,
        np.ascontiguousarray(area),
        ctl,
        VELUM,
        int(seed),
        out,
        folds,
    )
    y = resample_poly(out, 1, 2)
    return y + chest * bp(resample_poly(folds, 1, 2), 70, 260) if chest else y
