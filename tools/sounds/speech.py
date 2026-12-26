"""Spoken lines, taken apart into pitch, timbre and breath, so they can be changed separately."""

import os

import numpy as np
import pyworld as pw
import soundfile as sf
from scipy.signal import resample_poly

from dsp import SR, wander

TAKES = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'takes')


class Speech:
    def __init__(self, x, sr):
        x = np.ascontiguousarray(x, float)
        self.sr = sr
        f0, t = pw.harvest(x, sr, f0_floor=65, f0_ceil=700)
        self.f0 = pw.stonemask(x, f0, t, sr)
        self.sp = pw.cheaptrick(x, self.f0, t, sr)
        self.ap = pw.d4c(x, self.f0, t, sr)
        self.n = len(self.f0)
        self.voiced = self.f0 > 0
        loud = np.log(self.sp[:, 5:250].mean(1) + 1e-12)
        lo, hi = np.percentile(loud, 15), np.percentile(loud, 97)
        self.level = np.clip((loud - lo) / (hi - lo + 1e-9), 0, 1)

    @classmethod
    def take(cls, name):
        return cls(*sf.read(os.path.join(TAKES, name + '.flac')))

    def vowels(self):
        """How much every frame is part of a held vowel, and the frames of each of them."""
        s = np.log(self.sp[:, 4:240] + 1e-12)
        moving = np.abs(np.diff(s, axis=0, prepend=s[:1])).mean(1)
        still = 1 / (1 + 5 * np.convolve(moving, np.ones(7) / 7, 'same'))
        w = np.convolve(self.voiced * self.level**1.5 * still**2, np.ones(5) / 5, 'same')
        w /= w.max() + 1e-9
        i = np.where((w > 0.3) & self.voiced)[0]
        groups = np.split(i, np.where(np.diff(i) > 5)[0] + 1)
        return w, [g for g in groups if len(g) > 5]

    def stretch(self, hold, last):
        """Holds the vowels longer, the last one most, and leaves the consonants alone. Gives source frames."""
        w, groups = self.vowels()
        rate = np.ones(self.n)
        for g in groups:
            rate[g] += (last if g is groups[-1] else hold) * w[g]
        rate = np.convolve(np.pad(rate, 2, 'edge'), np.ones(5) / 5, 'valid')
        return np.interp(np.arange(int(rate.sum())), np.cumsum(rate) - rate[0], np.arange(self.n))

    def tune(self, at):
        """The melody in Hz at these source frames, without gaps."""
        v = np.where(self.voiced)[0]
        f = np.interp(np.arange(self.n), v, np.log(self.f0[v]))
        f = np.convolve(np.pad(f, 4, 'edge'), np.ones(9) / 9, 'valid')
        return np.exp(np.interp(at, np.arange(self.n), f))

    def say(self, at=None, pitch=None, mouth=1.0, throat=1.0, bright=0.0, breath=0.0, gain=None):
        """at: source frame for every 5 ms. pitch in Hz, 0 whispers. mouth > 1 is wide open, throat < 1 a bigger body.

        Everything but at can be a number or one value per frame.
        """
        at = np.arange(self.n - 1.0) if at is None else at
        n = len(at)
        column = lambda v: np.broadcast_to(np.asarray(v, float).reshape(-1, 1), (n, 1))
        pitch = self.tune(at) if pitch is None else np.broadcast_to(np.asarray(pitch, float), n)
        i = np.clip(at.astype(int), 0, self.n - 2)
        u = (at - i)[:, None]
        sp = np.log(self.sp + 1e-14)
        sp = sp[i] * (1 - u) + sp[i + 1] * u
        ap = self.ap[i] * (1 - u) + self.ap[i + 1] * u
        bins = np.arange(sp.shape[1])
        f = bins * self.sr / 2 / bins[-1]
        k = column(throat) * (1 + (column(mouth) - 1) * np.exp(-((f / 1300) ** 2)))
        src = np.clip(bins / k, 0, bins[-1] - 0.001)
        j = src.astype(int)
        v = src - j
        row = np.arange(n)[:, None]
        sp = sp[row, j] * (1 - v) + sp[row, j + 1] * v
        ap = ap[row, j] * (1 - v) + ap[row, j + 1] * v
        sp = sp + column(bright) * 0.76 * np.log10(np.clip(f / 500, 1, 8))
        if gain is not None:
            sp = sp + 2 * np.log(np.clip(column(gain), 1e-4, None))
        ap = np.clip(ap + column(breath) * (f / 6000) ** 0.5, 1e-4, 0.9999)
        tone = np.where(self.voiced[np.clip(np.round(at).astype(int), 0, self.n - 1)], pitch, 0.0)
        c = np.ascontiguousarray
        return resample_poly(pw.synthesize(c(tone, float), c(np.exp(sp)), c(ap), self.sr, 5.0), SR, self.sr)


def shouted(x, sr, up, hold=0.7, last=1.2, spread=1.3, seed=1):
    """Turns a calm voice into one that is afraid: up semitones higher, wider melody, open mouth."""
    s = Speech(x, sr)
    at = s.stretch(hold, last)
    n = len(at)
    middle = np.median(s.f0[s.voiced])
    tune = middle * (s.tune(at) / middle) ** spread * 2 ** (up / 12)
    trembling = np.sin(2 * np.pi * 5.6 * np.arange(n) * 0.005) * np.clip(np.linspace(-0.3, 1.4, n), 0, 1)
    tune *= 1 + 0.018 * trembling + 0.01 * wander(n, 28, seed, 200) + 0.02 * wander(n, 5, seed + 1, 200)
    y = s.say(at, tune, 1.18, 1.03, 6)
    return np.tanh(2 * y / np.abs(y).max()) * 0.8
