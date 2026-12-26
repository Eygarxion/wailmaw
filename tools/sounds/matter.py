"""Things that are not alive: wood, bone, leaves, cloth, mud and what happens to them."""

import numpy as np
from scipy.signal import resample_poly

from dsp import SR, bp, curve, env, hp, lp, moving, put, ring, rng, secs, unit, wander, white


def hit(length, contact, seed=1, grit=0.3):
    """The push itself. contact: how many seconds it lasts, long is soft."""
    n = secs(length)
    k = max(3, secs(contact))
    x = np.zeros(n)
    x[:k] = np.sin(np.linspace(0, np.pi, k)) ** 1.5 / k * 40
    k2 = min(n, k * 3)
    x[:k2] += grit * white(k2, seed) * np.exp(-np.arange(k2) / k) / np.sqrt(k)
    return x


def plank(x, size=1.0, seed=0, count=26, lo=160, hi=5200, decay=1.0, dark=0.75):
    g = rng(seed + 40)
    f = np.sort(np.exp(g.uniform(np.log(lo), np.log(hi), count))) / size
    t = decay * 0.055 * (f / 200) ** -0.62 * g.uniform(0.6, 1.4, count)
    return ring(x, f, t, (f / f[0]) ** -dark * g.uniform(0.4, 1.5, count))


def hinge(length, rate, seed=1, size=1.0, wobble=0.03, jitter=0.006, dark=0.35, level=None, decay=0.5):
    """Wood on wood that sticks and slips. rate: slips per second over time, hundreds sing, a few dozen crack."""
    n = secs(length)
    r = curve(n, *rate) * (1 + wobble * wander(n, 7, seed) + 0.4 * wobble * wander(n, 29, seed + 1))
    g = rng(seed)
    over = 4
    phase = np.cumsum(np.repeat(r, over)) / (SR * over)
    k = int(phase[-1])
    when = np.arange(1, k + 1) + g.normal(0, jitter, k) + 0.3 * np.cumsum(g.normal(0, jitter, k))
    at = np.interp(when, phase, np.arange(n * over))
    i = at.astype(int)
    a = 1 + 0.14 * g.standard_normal(k)
    y = np.zeros(n * over + 2)
    np.add.at(y, i, a * (1 - at + i))
    np.add.at(y, i + 1, a * (at - i))
    x = resample_poly(y[: n * over], 1, over)
    wood = unit(plank(x, size, seed, 18, 260, 6500, decay, dark))
    x = unit(hp(lp(x, 7000, 1), 300))
    dust = bp(white(n, seed + 2), 1500, 7000) * np.abs(x)
    if level is None:
        level = [(0, 0), (length * 0.25, 1), (length * 0.6, 0.7), (length, 0)]
    return hp(wood + 0.5 * x + 0.05 * dust, 150) * env(n, *level) * (1 + 0.35 * wander(n, 11, seed + 5))


def debris(n, rate, lo, hi, decay=(0.0003, 0.002), seed=1, spread=2.2, tone=0.5):
    """Many small things that break. rate: how many a second, a number or one value per sample."""
    g = rng(seed)
    y = np.zeros(n + secs(0.2))
    for i in np.where(g.random(n) < np.asarray(rate) / SR)[0]:
        d = np.exp(g.uniform(np.log(decay[0]), np.log(decay[1])))
        k = min(secs(d * 7) + 8, secs(0.2))
        u = np.arange(k) / SR
        f = np.exp(g.uniform(np.log(lo), np.log(hi)))
        s = tone * np.sin(2 * np.pi * f * u + g.uniform(0, 6)) + (1 - tone) * g.standard_normal(k)
        y[i : i + k] += s * np.exp(-u / d) * np.minimum(1, u / 0.00008) * g.uniform(0.12, 1) ** spread * 2
    return y[:n]


def leaves(n, rate, seed=1):
    rate = np.asarray(rate) * np.clip(1 + 1.6 * wander(n, 38, seed + 7), 0, 3)
    small = debris(n, rate, 2200, 9500, (0.0002, 0.0012), seed, 2.6, 0.25)
    stalks = debris(n, rate * 0.12, 800, 3200, (0.0008, 0.004), seed + 1, 2.4, 0.6)
    return hp(lp(small, 6500, 1) + 0.8 * stalks, 700)


def soil(n, level, seed=1):
    x = bp(white(n, seed), 90, 520, 1) + 0.2 * bp(white(n, seed + 1), 520, 1800, 1)
    return lp(x * level * (0.4 + 0.6 * np.abs(wander(n, 70, seed + 2))), 2600, 1)


def thump(f=62, length=0.5, seed=1, body=0.09, weight=1.0, soft=0.014):
    n = secs(length)
    u = np.arange(n) / SR
    p = 2 * np.pi * np.cumsum(f * (0.72 + 0.7 * np.exp(-u / 0.03))) / SR
    rise = 1 - np.exp(-((u / soft) ** 2) * 3)
    y = 0.55 * weight * np.sin(p) * np.exp(-u / body) * rise
    x = white(n, seed)
    y += 9.0 * bp(x, 95, 330, 1) * np.exp(-u / (body * 0.55)) * rise
    y += 2.6 * bp(x, 330, 750, 1) * np.exp(-u / (body * 0.4)) * rise
    return lp(y, 1100, 1)


def snap(size=1.0, seed=1, pieces=3, dry=1.0):
    g = rng(seed)
    y = np.zeros(secs(0.45))
    t = 0.0
    for i in range(pieces):
        x = hit(0.12, g.uniform(0.00012, 0.0004), seed + i, 0.8)
        n = len(x)
        splinters = env(n, (0, 6000 * dry), (0.012, 300), (0.05, 0))
        w = unit(plank(x, size * g.uniform(0.8, 1.25), seed + 5 * i, 16, 420, 7000, 0.35, 0.25))
        w += 0.5 * unit(debris(n, splinters, 1500, 9000, (0.0002, 0.001), seed + 9 + i))
        put(y, w, t, 1.0 if i == 0 else g.uniform(0.2, 0.75))
        t += g.exponential(0.022) + 0.004
    return y


def cut(length, speed, widths=(1.6, 1.1, 0.9, 0.7), seed=1):
    """Thin things go through the air: every edge sings at a pitch that follows its speed. speed 6 is a fast claw."""
    n = secs(length)
    v = np.clip(speed, 1e-3, None)
    g = rng(seed)
    y = np.zeros(n)
    for w in widths:

        def edge(f, i):
            top = 330 * v[i] / w + 40
            body = np.exp(-0.5 * (np.log2((f + 1) / top) / 0.55) ** 2)
            hiss = 0.18 * (f > top) * (top / np.maximum(f, 1)) ** 0.9
            return (body + hiss) / np.sqrt(top)

        y += moving(g.standard_normal(n), edge, 1024) * v**2.6 * g.uniform(0.6, 1)
    return unit(y)


def bubbles(n, rate, small=0.8, big=6.0, seed=1):
    """Air that is pressed through something wet. small, big: mm"""
    g = rng(seed)
    y = np.zeros(n + secs(0.3))
    for i in np.where(g.random(n) < np.asarray(rate) / SR)[0]:
        r = np.exp(g.uniform(np.log(small), np.log(big)))
        f = 1480 / r
        d = min(0.05, 0.8 / f + 0.04 * r / np.sqrt(f))
        k = min(secs(d * 5), secs(0.3))
        u = np.arange(k) / SR
        tone = np.sin(2 * np.pi * np.cumsum(f * (1 + g.uniform(0, 0.3) * u / d)) / SR)
        y[i : i + k] += tone * np.exp(-u / d) * np.minimum(1, u / 0.0004) * r**0.7 * g.uniform(0.2, 1)
    return y[:n]


def squelch(length, seed=1, lo=200, hi=1400, film=0.85):
    """Flesh or mud that lets go. film: how sticky it is."""
    n = secs(length)
    top = np.exp(np.log(lo) + np.log(hi / lo) * (0.5 + 0.5 * wander(n, 8.5, seed + 1)))

    def hollow(f, i):
        c = top[i]
        low = 1 / (1 + ((f - c) / (0.38 * c)) ** 2)
        high = 0.5 / (1 + ((f - 2.3 * c) / (0.6 * c)) ** 2)
        return (low + high) / np.sqrt(c)

    gate = np.clip(wander(n, 26, seed + 2) + 0.25, 0, 1) ** 1.5
    y = unit(moving(white(n, seed), hollow)) * (0.12 + gate)
    y += film * unit(debris(n, 700 * (0.1 + gate), 950, 6500, (0.0006, 0.0022), seed + 3, 2.4, 0.75))
    y += 0.75 * unit(bubbles(n, 110 * (0.3 + gate), 1.2, 5, seed + 4))
    return unit(y) * np.sin(np.pi * np.linspace(0, 1, n) ** 0.6) ** 0.7


def cloth(n, level, seed=1):
    move = np.clip(0.35 + wander(n, 9, seed) + 0.5 * wander(n, 27, seed + 1), 0, 2)
    soft = bp(white(n, seed + 2), 300, 2600, 1) + 0.45 * bp(white(n, seed + 3), 2600, 8000, 1)
    folds = debris(n, 140 * move, 500, 4200, (0.0008, 0.004), seed + 4, 2.5, 0.15)
    return (unit(soft * move) + 0.35 * unit(folds)) * level


def tap(size=1.0, seed=1, soft=0.4):
    x = hit(0.2, 0.0005, seed, 0.5)
    n = len(x)
    u = np.arange(n) / SR
    y = unit(plank(x, size, seed, 14, 300, 4200, 0.45, 0.6))
    return y + soft * unit(bp(white(n, seed + 1), 90, 500, 1) * np.exp(-u / 0.018))
