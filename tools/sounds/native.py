"""Compiles native.c on the first run and hands its functions numpy arrays."""

import ctypes
import hashlib
import os
import subprocess
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def _load():
    src = os.path.join(HERE, 'native.c')
    with open(src, 'rb') as f:
        key = hashlib.sha1(f.read()).hexdigest()[:12]
    lib = os.path.join(tempfile.gettempdir(), f'sounds_{key}.so')
    if not os.path.exists(lib):
        flags = ['-O3', '-march=native', '-ffast-math', '-shared', '-fPIC']
        subprocess.check_call(['gcc', *flags, '-o', lib, src, '-lm'])
    return ctypes.CDLL(lib)


_lib = _load()


def _arg(v):
    if isinstance(v, np.ndarray):
        assert v.dtype == float and v.flags.c_contiguous
        return v.ctypes.data_as(ctypes.POINTER(ctypes.c_double))
    return ctypes.c_double(v) if isinstance(v, float) else ctypes.c_long(v)


def call(name, *args):
    getattr(_lib, name)(*[_arg(a) for a in args])
