"""Synthèse de sons courts en Python pur (aucune dépendance).

Les sons sont générés une fois sur l'ordinateur (``tools/gen_sounds.py``) et
embarqués dans ``assets/sounds`` : sur téléphone, les calculer en Python
ralentirait l'interface au lancement des exercices. La génération à la
volée ne sert qu'en secours, pour un son absent du dossier embarqué.

Timbre « piano doux » : quelques partiels avec décroissance exponentielle,
plus rapide pour les aigus, et une attaque de quelques millisecondes.
"""
from __future__ import annotations

import math
import os
import struct
import wave

RATE = 22050


def _write(path: str, samples: list[float]):
    peak = max(1e-9, max(abs(s) for s in samples))
    scale = 0.8 * 32767 / peak
    frames = b"".join(struct.pack("<h", int(s * scale)) for s in samples)
    tmp = path + ".tmp"
    with wave.open(tmp, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(frames)
    os.replace(tmp, path)


def piano_samples(freq: float, duration: float = 0.9) -> list[float]:
    n = int(RATE * duration)
    partials = [(1, 1.0), (2, 0.45), (3, 0.2), (4, 0.1), (5, 0.05)]
    decay = 2.5 + freq / 300
    attack = int(RATE * 0.004)
    out = []
    two_pi_f = 2 * math.pi * freq / RATE
    for i in range(n):
        t = i / RATE
        s = 0.0
        for k, a in partials:
            if freq * k < RATE / 2:
                s += a * math.exp(-decay * k * 0.6 * t) * math.sin(two_pi_f * k * i)
        env = min(1.0, i / attack) if attack else 1.0
        tail = min(1.0, (n - i) / (RATE * 0.05))
        out.append(s * env * tail)
    return out


def error_samples(duration: float = 0.18) -> list[float]:
    n = int(RATE * duration)
    return [
        (math.sin(2 * math.pi * 155 * i / RATE) + 0.6 * math.sin(2 * math.pi * 164 * i / RATE))
        * math.exp(-12 * i / RATE)
        * min(1.0, (n - i) / (RATE * 0.02))
        for i in range(n)
    ]


def click_samples(accent: bool = False) -> list[float]:
    freq = 1800 if accent else 1300
    n = int(RATE * 0.04)
    return [math.sin(2 * math.pi * freq * i / RATE) * math.exp(-90 * i / RATE) for i in range(n)]


def countdown_samples(duration: float = 0.16) -> list[float]:
    """Bip rond du compte à rebours, distinct du clic sec du métronome. Sa hauteur est entre
    deux notes (la5 et la#5) : le micro ne doit pas le prendre pour le piano."""
    n = int(RATE * duration)
    return [math.sin(2 * math.pi * 906 * i / RATE) * min(1.0, i / (RATE * 0.005))
            * min(1.0, (n - i) / (RATE * 0.06)) for i in range(n)]


class SoundCache:
    """Chemins des WAV : dossier embarqué d'abord, sinon génération en cache."""

    def __init__(self, folder: str, bundled: str | None = None):
        self.folder = folder
        self.bundled = bundled
        os.makedirs(folder, exist_ok=True)

    def _get(self, name: str, make) -> str:
        if self.bundled:
            packaged = os.path.join(self.bundled, name)
            if os.path.exists(packaged):
                return packaged
        path = os.path.join(self.folder, name)
        if not os.path.exists(path):
            _write(path, make())
        return path

    def note(self, midi: int) -> str:
        return self._get(f"note_{midi}.wav", lambda: piano_samples(440.0 * 2 ** ((midi - 69) / 12)))

    def error(self) -> str:
        return self._get("error.wav", error_samples)

    def click(self, accent: bool = False) -> str:
        return self._get(f"click_{int(accent)}.wav", lambda: click_samples(accent))

    def countdown(self) -> str:
        return self._get("countdown.wav", countdown_samples)
