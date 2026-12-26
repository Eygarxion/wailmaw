Everything here is made by the scripts in this folder. There are no recordings in it and no sounds of the game.

- Voices: a model of vocal folds and a throat in front of them (`throat.py`, `native.c`). The numbers in `throats.json`
  come from a search that kept the throats an audio tagger takes for real screams and roars.
- Wood, leaves, bones, cloth, feet: `matter.py`.
- The spoken lines in `takes/` come from two open voice models (`say.py`) and are changed a lot afterwards (`speech.py`):
  [Kokoro](https://huggingface.co/hexgrad/Kokoro-82M), Apache 2.0, and
  [Pocket TTS](https://github.com/kyutai-labs/pocket-tts) by Kyutai, CC BY 4.0.
