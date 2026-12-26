#!/usr/bin/env python3
"""Makes the spoken lines in takes/ (models: see tts.py). Every run sounds a little different.

Nobody shouts in a voice model. So one of its readers says a few words, shouted() turns that into somebody
who is afraid, and the second model says the real line the way that person would.
"""

from speech import shouted
from tts import RATE, imitate, keep, read

EXAMPLE = 'No! Help! Somebody help me! Oh my God, please! Please!'

# name, reader, how many semitones up, seed, line
LINES = (
    ('somebody', 'af_bella', 11, 1, 'Help! Somebody help me!'),
    ('please', 'am_liam', 16, 1, 'Please! Please help me!'),
    ('anybody', 'am_michael', 16, 2, 'Hello? Is anybody there?'),
    ('over_here', 'am_michael', 16, 2, "Over here! I'm over here!"),
    ('dont_leave', 'am_liam', 16, 2, "Don't leave me out here!"),
    ('it_hurts', 'af_sarah', 11, 1, 'Help me! It hurts!'),
    ('where', 'am_eric', 12, 1, 'Where are you? Come back!'),
    ('no', 'af_heart', 10, 2, 'No! No, please!'),
)

if __name__ == '__main__':
    for name, reader, up, seed, text in LINES:
        keep(name, imitate(text, shouted(read(EXAMPLE, reader), RATE, up), seed, 0.8))
        print(name, flush=True)
    keep('last', read('Help me.', 'af_heart', 0.8))
