"""Étirement temporel sans changement de hauteur (WSOLA), au fil de l'eau.

Sert sur ordinateur à appliquer tout de suite un nouveau tempo ; sur Android,
``MediaPlayer`` le fait lui-même. Les calculs lourds passent par ``audioop``
(module C, absent à partir de Python 3.13 : ``available`` vaut alors False).
"""
from __future__ import annotations

import warnings
from array import array

try:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        import audioop
except ImportError:
    audioop = None

available = audioop is not None

SEGMENT = 0.060  # secondes
OVERLAP = 0.010
SEARCH = 0.015


class Stretcher:
    """Lit du PCM 16 bits entrelacé à la vitesse ``speed``, modifiable à tout
    moment. Les positions sont en trames du son d'origine."""

    def __init__(self, pcm: bytes, rate: int, channels: int):
        self.pcm = pcm
        self.channels = channels
        self.width = 2 * channels
        self.frames = len(pcm) // self.width
        self.mono = audioop.tomono(pcm, 2, 0.5, 0.5) if channels == 2 else pcm
        self.segment = int(rate * SEGMENT)
        self.overlap = int(rate * OVERLAP)
        self.search = int(rate * SEARCH)
        self.speed = 1.0
        self.seek(0)

    def seek(self, frame: int):
        self.position = float(max(0, min(frame, self.frames)))
        self._next = None  # suite naturelle du dernier segment

    def _best_start(self, target: int) -> int:
        """Départ proche de ``target`` qui prolonge le mieux ce qui vient d'être joué."""
        first = max(0, target - self.search)
        reference = self.mono[2 * self._next:2 * (self._next + self.overlap)]
        window = self.mono[2 * first:2 * (target + self.search + self.overlap)]
        if len(reference) < 2 * self.overlap or len(window) < len(reference):
            return target
        return first + audioop.findfit(window, reference)[0]

    def read(self) -> tuple[bytes, float, float]:
        """(PCM, position de départ, vitesse) du segment suivant ; PCM vide à la fin."""
        begin, speed = self.position, self.speed
        start = int(begin)
        if start >= self.frames:
            return b"", begin, speed
        hop = self.segment - self.overlap
        if self._next is None or abs(speed - 1.0) < 1e-3:
            # Vitesse normale : on enchaîne sans retouche.
            if self._next is not None and abs(self._next - start) <= self.search:
                start = self._next
        else:
            start = self._best_start(start)
        w = self.width
        data = self.pcm[start * w:(start + hop) * w]
        if self._next is not None and start != self._next:
            data = self._crossfade(data)
        self._next = start + hop
        self.position = begin + hop * speed
        return data, begin, speed

    def _crossfade(self, data: bytes) -> bytes:
        w = self.width
        old = array("h", self.pcm[self._next * w:(self._next + self.overlap) * w])
        new = array("h", data[:self.overlap * w])
        n = min(len(old), len(new))
        for i in range(n):
            k = (i // self.channels + 1) / (self.overlap + 1)
            new[i] = int(old[i] + (new[i] - old[i]) * k)
        return new.tobytes() + data[self.overlap * w:]
