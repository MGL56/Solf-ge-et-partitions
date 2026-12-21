"""Génère les sons embarqués dans assets/sounds (à relancer si synth.py change).

    .venv/bin/python tools/gen_sounds.py
"""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

from solfege.core.notes import CLEFS, note_range  # noqa: E402
from solfege.core.synth import SoundCache  # noqa: E402

out = os.path.join(ROOT, "assets", "sounds")
cache = SoundCache(out)
midis = sorted({n.midi for clef in CLEFS for n in note_range(clef, 3)})
for midi in midis:
    cache.note(midi)
cache.error()
cache.click(True)
cache.click(False)
print(f"{len(midis)} notes + 3 effets dans {out}")
