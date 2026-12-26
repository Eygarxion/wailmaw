"""Building blocks for the sounds. Mono is a float array, stereo has a second axis of two. 44.1 kHz throughout."""

import numpy as np
from scipy.signal import butter, fftconvolve, lfilter, sosfilt

from native import call

SR = 44100


def rng(seed):
    return np.random.default_rng(seed)


def white(n, seed):
    return rng(seed).standard_normal(n)


def secs(t):
    return int(round(t * SR))


# filters


def _run(sos, x):
    return sosfilt(sos, x, axis=0)


def lp(x, f, order=2):
    return _run(butter(order, min(f, SR * 0.49), 'low', fs=SR, output='sos'), x)


def hp(x, f, order=2):
    return _run(butter(order, f, 'high', fs=SR, output='sos'), x)


def bp(x, lo, hi, order=2):
    return _run(butter(order, [lo, min(hi, SR * 0.49)], 'band', fs=SR, output='sos'), x)


def peak(x, f, gain, q=1.0):
    """One band of an equaliser, gain in dB."""
    a = 10 ** (gain / 40)
    w = 2 * np.pi * f / SR
    k = np.sin(w) / (2 * q)
    b = [1 + k * a, -2 * np.cos(w), 1 - k * a]
    c = [1 + k / a, -2 * np.cos(w), 1 - k / a]
    return lfilter(np.array(b) / c[0], np.array(c) / c[0], x, axis=0)


def ring(x, freqs, decays, gains):
    out = np.zeros(len(x))
    arrays = [np.ascontiguousarray(v, float) for v in (freqs, decays, gains)]
    call('modes', len(x), float(SR), np.ascontiguousarray(x, float), len(arrays[0]), *arrays, out)
    return out


# time and level


def env(n, *pts):
    """Straight lines between (seconds, value)."""
    return np.interp(np.arange(n) / SR, [p[0] for p in pts], [p[1] for p in pts])


def curve(n, *pts):
    """The same for frequencies: straight on a logarithmic scale."""
    return np.exp(env(n, *[(t, np.log(v)) for t, v in pts]))


def fit(x, n):
    x = x[:n]
    return np.concatenate([x, np.zeros((n - len(x), *x.shape[1:]))])


def fade(x, a=0.004, b=0.03):
    e = np.ones(len(x))
    i, j = min(secs(a), len(x)), min(secs(b), len(x))
    if i:
        e[:i] = np.sin(np.linspace(0, np.pi / 2, i)) ** 2
    if j:
        e[-j:] *= np.cos(np.linspace(0, np.pi / 2, j)) ** 2
    return x * (e if x.ndim == 1 else e[:, None])


def put(buf, x, t, g=1.0):
    i = secs(t)
    if i < 0:
        x, i = x[-i:], 0
    k = min(len(x), len(buf) - i)
    if k > 0:
        buf[i : i + k] += x[:k] * g
    return buf


def unit(x, top=1.0):
    return x / max(1e-9, np.abs(x).max()) * top


def wander(n, f, seed, rate=SR):
    """Slow random movement between -1 and 1, about f turns a second."""
    k = int(n / rate * f) + 4
    p = rng(seed).uniform(-1, 1, k)
    x = np.arange(n) / rate * f + 1
    i = x.astype(int)
    u = x - i
    u = u * u * (3 - 2 * u)
    return p[i % k] * (1 - u) + p[(i + 1) % k] * u


# pitch


def speed(x, rate):
    """Plays x faster or slower, like tape. rate is a number or one value per output sample."""
    if np.isscalar(rate):
        rate = np.full(int(len(x) / rate), float(rate))
    at = np.cumsum(rate) - rate[0]
    at = at[at < len(x) - 2]
    i = at.astype(int)
    u = at - i
    im, ip = np.maximum(i - 1, 0), np.minimum(i + 2, len(x) - 1)
    a, b, c, d = x[im], x[i], x[i + 1], x[ip]
    return b + 0.5 * u * (c - a + u * (2 * a - 5 * b + 4 * c - d + u * (3 * (b - c) + d - a)))


def semis(st):
    return 2 ** (st / 12)


def moving(x, shape, size=1024, seed=None):
    """Runs x through a filter that never stands still. shape(frequencies, sample) gives its gain at that moment."""
    hop = size // 4
    win = np.hanning(size)
    f = np.fft.rfftfreq(size, 1 / SR)
    src = np.pad(x, size)
    out = np.zeros(len(src) + size)
    for i in range(0, len(src) - size, hop):
        at = min(len(x) - 1, max(0, i - size // 2))
        out[i : i + size] += np.fft.irfft(np.fft.rfft(src[i : i + size] * win) * shape(f, at)) * win
    return out[size : size + len(x)] / 1.5


# dirt


def squash(x, ratio=0.5, attack=0.004, release=0.09):
    """Compressor: ratio 1 leaves everything as it is, 0 makes it all equally loud."""
    a = np.abs(x) if x.ndim == 1 else np.abs(x).max(1)
    k = np.exp(-1 / (release * SR))
    e = lfilter([1 - k], [1, -k], np.maximum(a, np.roll(a, -secs(attack))))
    g = np.maximum(e, 0.02 * e.max()) ** (ratio - 1)
    return unit(x * (g if x.ndim == 1 else g[:, None]))


# space


def wide(x, cents=14, ms=9):
    a = speed(x, semis(cents / 100))
    b = speed(x, semis(-cents / 100))
    n = max(len(a), len(b)) + secs(ms / 1000)
    left, right = fit(a, n), put(np.zeros(n), b, ms / 1000)
    mid = fit(x, n)
    return np.stack([0.75 * mid + 0.6 * left, 0.75 * mid + 0.6 * right], 1)


def forest(x, wet=0.35, far=0.0, seed=7):
    """Echoes from trunks, highs swallowed by leaves. far: 0 next to you, 1 far off"""
    g = rng(seed)
    n = secs(1.5)
    t = np.arange(n) / SR
    tail = lp(g.standard_normal(n), 2400) * np.exp(-t * 6.9 / 1.25) * np.clip(t / 0.06, 0, 1) * 0.22
    for _ in range(46):
        d = 0.012 + min(g.exponential(0.1), 0.45)
        k = secs(0.004)
        blur = lp(g.standard_normal(k * 3), g.uniform(1400, 5200), 1) * np.hanning(k * 3)
        put(tail, blur, d, 1.1 * (0.02 / d) ** 0.55 * g.uniform(0.3, 1))
    for d in (0.41, 0.66):
        k = secs(0.03)
        put(tail, lp(g.standard_normal(k), 1500) * np.hanning(k), d, 0.5 * far)
    tail = hp(tail, 170)
    tail /= np.sqrt((tail**2).sum())
    wash = fftconvolve(x, tail)
    y = np.zeros(len(wash))
    y[: len(x)] = x * (1 - 0.45 * wet)
    y += wash * wet * (1 + far)
    return lp(y, 15000 * (0.32**far), 1)


# output


def loudness(x):
    """Roughly LUFS: what the ear makes of it, measured over the loudest 0.4 s."""
    y = hp(peak(x if x.ndim == 2 else x[:, None], 2500, 4, 0.5), 60)
    p = np.square(y).sum(1) * (1 if y.shape[1] == 2 else 2)
    k = min(len(p), secs(0.4))
    c = np.cumsum(np.concatenate([[0], p]))
    return 10 * np.log10(max((c[k:] - c[:-k]).max() / k, 1e-9)) - 3.7


def limit(x, top=0.9, look=0.003, release=0.06):
    a = np.abs(x) if x.ndim == 1 else np.abs(x).max(1)
    k = secs(look)
    ahead = np.lib.stride_tricks.sliding_window_view(np.pad(a, (0, k)), k + 1).max(1)
    g = np.empty(len(a))
    call(
        'follow', len(a), np.minimum(1, top / np.maximum(ahead, 1e-9)), float(np.exp(-1 / (release * SR))), g
    )
    g = np.convolve(np.pad(g, (k - 1, 0), 'edge'), np.ones(k) / k, 'valid')
    return x * (g if x.ndim == 1 else g[:, None])


def master(x, lufs, top=0.88):
    x = hp(x, 28)
    for _ in range(3):
        x = limit(x * 10 ** ((lufs - loudness(x)) / 20), top)
    return x
