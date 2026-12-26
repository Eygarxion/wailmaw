"""Two open voice models, run on this machine with sherpa-onnx.

They are not part of the project. Unpack these two archives into models/ next to this file,
https://github.com/k2-fsa/sherpa-onnx/releases/tag/tts-models has both:
kokoro-multi-lang-v1_0 (Apache 2.0) and sherpa-onnx-pocket-tts-int8-2026-01-26 (Kyutai, CC BY 4.0)
"""

import os
from functools import lru_cache

import numpy as np
import sherpa_onnx
import soundfile as sf
from scipy.signal import resample_poly

HERE = os.path.dirname(os.path.abspath(__file__))
MODELS = os.environ.get('TTS_MODELS') or os.path.join(HERE, 'models')
RATE = 24000
VOICES = (
    'af_alloy af_aoede af_bella af_heart af_jessica af_kore af_nicole af_nova af_river af_sarah af_sky '
    'am_adam am_echo am_eric am_fenrir am_liam am_michael am_onyx am_puck am_santa '
    'bf_alice bf_emma bf_isabella bf_lily bm_daniel bm_fable bm_george bm_lewis'
).split()


def _load(**kind):
    model = sherpa_onnx.OfflineTtsModelConfig(num_threads=2, **kind)
    return sherpa_onnx.OfflineTts(sherpa_onnx.OfflineTtsConfig(model=model))


@lru_cache
def _kokoro():
    d = os.path.join(MODELS, 'kokoro-multi-lang-v1_0')
    at = lambda name: os.path.join(d, name)
    words = at('lexicon-us-en.txt') + ',' + at('lexicon-zh.txt')
    files = dict(model=at('model.onnx'), voices=at('voices.bin'), tokens=at('tokens.txt'), lexicon=words)
    folders = dict(data_dir=at('espeak-ng-data'), dict_dir=at('dict'))
    return _load(kokoro=sherpa_onnx.OfflineTtsKokoroModelConfig(**files, **folders))


@lru_cache
def _pocket():
    d = os.path.join(MODELS, 'sherpa-onnx-pocket-tts-int8-2026-01-26')
    at = lambda name: os.path.join(d, name)
    nets = dict(
        lm_flow=at('lm_flow.int8.onnx'), lm_main=at('lm_main.int8.onnx'), decoder=at('decoder.int8.onnx')
    )
    nets |= dict(encoder=at('encoder.onnx'), text_conditioner=at('text_conditioner.onnx'))
    words = dict(vocab_json=at('vocab.json'), token_scores_json=at('token_scores.json'))
    return _load(pocket=sherpa_onnx.OfflineTtsPocketModelConfig(**nets, **words))


def read(text, voice, speed=1.0):
    a = _kokoro().generate(text, sid=VOICES.index(voice), speed=speed)
    return np.array(a.samples, float)


def imitate(text, example, seed, heat):
    """Says the text with the voice and in the mood of the example (44.1 kHz)."""
    how = sherpa_onnx.GenerationConfig()
    how.reference_audio = resample_poly(example, 80, 147).astype(np.float32)
    how.reference_sample_rate = RATE
    how.extra = {'seed': str(seed), 'temperature': str(heat)}
    return np.array(_pocket().generate(text, how).samples, float)


def keep(name, x):
    loud = np.where(np.abs(x) > 0.01 * np.abs(x).max())[0]
    x = x[max(0, loud[0] - int(0.03 * RATE)) : loud[-1] + int(0.06 * RATE)]
    sf.write(os.path.join(HERE, 'takes', name + '.flac'), x / np.abs(x).max() * 0.8, RATE)
