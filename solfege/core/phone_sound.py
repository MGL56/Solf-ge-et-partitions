"""Son d'une partition fabriqué sur l'appareil, sans serveur.

Les notes de ``assets/piano`` (piano de MuseScore, une touche sur trois) sont
mélangées aux instants donnés par la chronologie, dans un fichier WAV que lit
``platform.media``. Python 3.14, sur Android, n'a ni ``audioop`` ni numpy : pour
rester rapide, un morceau de son est vu comme un seul grand entier dont chaque
tranche de 32 bits est un échantillon. Additionner deux de ces entiers mélange
donc des milliers d'échantillons d'un coup, en C.
"""
from __future__ import annotations

import os
import sys
import tempfile
import wave
from array import array
from collections import OrderedDict, defaultdict
from itertools import repeat
from operator import add, itemgetter, mul
from typing import Callable, Optional

from .playback import Timeline

LOWEST, HIGHEST = 21, 108  # les 88 touches
SAMPLED = range(LOWEST + 1, HIGHEST, 3)  # chacune sert aussi à ses deux voisines
UNDAMPED = 90  # au-dessus, un piano n'a pas d'étouffoir : la note s'éteint seule
RELEASE = 0.12  # secondes : la note s'éteint quand la touche est relâchée
BLOCK = 0.5  # secondes mélangées à la fois
TAIL = 1.5  # secondes de résonance gardées après la dernière mesure
SHIFT = 8  # bits de précision ajoutés à chaque échantillon avant le mélange
PEAK = 0.9
MAX_GAIN = 1.0  # un morceau peu chargé n'est pas amplifié : même niveau que les exercices
VERSION = 2  # change quand la même partition doit sonner autrement (2 : nuances)
KEPT_FILES = 6  # environ 5 Mo par minute de musique


class Cancelled(Exception):
    """Rendu abandonné (écran quitté, autre tempo demandé)."""


def _read_wav(path: str) -> tuple[array, int]:
    with wave.open(path, "rb") as w:
        if w.getnchannels() != 1 or w.getsampwidth() != 2:
            raise ValueError(f"{path} : WAV mono 16 bits attendu")
        data, rate = array("h", w.readframes(w.getnframes())), w.getframerate()
    if sys.byteorder == "big":
        data.byteswap()
    return data, rate


def _shift(samples: array, semitones: int) -> array:
    """Transpose d'un demi-ton ou deux, par interpolation linéaire."""
    ratio = 2 ** (semitones / 12)
    count = int((len(samples) - 1) / ratio)
    places = [i * ratio for i in range(count)]
    index = list(map(int, places))
    right = [p - i for p, i in zip(places, index)]
    left = [1.0 - r for r in right]
    first = itemgetter(*index)(samples)
    second = itemgetter(*index)(samples[1:])
    return array("h", map(int, map(add, map(mul, first, left), map(mul, second, right))))


class Piano:
    """Notes du piano, lues une fois puis gardées le temps d'un rendu."""

    def __init__(self, folder: str):
        self.folder = folder
        self.rate = _read_wav(self._path(SAMPLED[0]))[1]
        self._notes: dict[int, array] = {}
        self._cut: OrderedDict = OrderedDict()

    def _path(self, midi: int) -> str:
        return os.path.join(self.folder, f"note_{midi}.wav")

    def note(self, midi: int) -> array:
        midi = max(LOWEST, min(HIGHEST, midi))
        if midi not in self._notes:
            source = min(SAMPLED, key=lambda m: abs(m - midi))
            samples, rate = _read_wav(self._path(source))
            if rate != self.rate:
                raise ValueError("notes de fréquences différentes")
            self._notes[midi] = _shift(samples, midi - source) if midi != source else samples
        return self._notes[midi]

    def held(self, midi: int, seconds: float, volume: float = 1.0) -> bytes:
        """Note tenue ``seconds`` puis étouffée, en échantillons de 32 bits."""
        samples = self.note(midi)
        frames = int(seconds * self.rate)
        release = int(RELEASE * self.rate)
        if midi >= UNDAMPED or frames >= len(samples):
            frames = len(samples)
        level = round(volume * (1 << SHIFT))
        key = (midi, frames, level)
        if key in self._cut:
            self._cut.move_to_end(key)
            return self._cut[key]
        out = array("i", map(mul, samples[:frames], repeat(level)))
        tail = samples[frames:frames + release]
        fade = [(1 - i / release) ** 2 * level for i in range(len(tail))]
        out.extend(map(int, map(mul, tail, fade)))
        if sys.byteorder == "big":
            out.byteswap()
        self._cut[key] = data = out.tobytes()
        if len(self._cut) > 64:
            self._cut.popitem(last=False)
        return data


def _mix(pieces: list, frames: int) -> int:
    """Somme de morceaux ``(décalage en trames, octets 32 bits)``, en un seul entier.

    Une tranche négative ajoute une retenue d'une unité à la suivante : sans effet
    audible, les échantillons étant multipliés par ``1 << SHIFT``.
    """
    total = 0
    for offset, data in pieces:
        total += int.from_bytes(data, "little") << (32 * offset)
    return total & ((1 << (32 * frames)) - 1)


def _peak(data: bytes) -> int:
    values = array("i", data)
    if sys.byteorder == "big":
        values.byteswap()
    return max(max(values), -min(values))


def _top_halves(data: bytes) -> bytes:
    """16 bits de poids fort de chaque tranche de 32 (division par 65536)."""
    return array("H", data)[1::2].tobytes()  # simple découpage : vaut aussi en gros-boutiste


def _notes(timeline: Timeline, stretch: float) -> list[tuple[float, int, float, float]]:
    """``(début, touche, durée, volume)``, en secondes de l'audio ; une note écrite dans deux
    voix à la fois n'est jouée qu'une fois."""
    longest: dict = {}
    loudest: dict = {}
    for event in timeline.events:
        key = (event.start, event.midi)
        longest[key] = max(longest.get(key, 0.0), (event.ring or event.end) - event.start)
        loudest[key] = max(loudest.get(key, 0.0), event.volume)
    return [(start * stretch, midi, length * stretch, loudest[start, midi])
            for (start, midi), length in sorted(longest.items())]


def render(timeline: Timeline, tempo: float, piano: Piano, path: str,
           should_stop: Callable[[], bool] = lambda: False):
    """Écrit dans ``path`` (WAV) la partition jouée à ``tempo`` noires/minute au départ."""
    rate = piano.rate
    stretch = timeline.base_tempo / tempo
    frames = int((timeline.duration * stretch + TAIL) * rate)
    size = int(BLOCK * rate)
    blocks = defaultdict(list)  # numéro du bloc → notes qui y commencent
    for start, midi, length, volume in _notes(timeline, stretch):
        first = int(start * rate)
        blocks[first // size].append((first, midi, length, volume))
    playing: list = []  # (trame de départ, échantillons)
    peak = 1
    tmp = f"{path}.tmp"
    try:
        with tempfile.TemporaryFile(dir=os.path.dirname(path) or ".") as raw:
            for number in range((frames + size - 1) // size):
                if should_stop():
                    raise Cancelled
                begin = number * size
                playing += [(first, piano.held(midi, length, volume))
                            for first, midi, length, volume in blocks.pop(number, ())]
                pieces = []
                for first, data in playing:
                    skip = max(0, begin - first)
                    room = begin + size - max(first, begin)
                    pieces.append((max(0, first - begin), data[4 * skip:4 * (skip + room)]))
                block = _mix(pieces, size).to_bytes(4 * size, "little")
                peak = max(peak, _peak(block))
                raw.write(block)
                playing = [(first, data) for first, data in playing
                           if first + len(data) // 4 > begin + size]
            # Volume : le passage le plus fort ne doit pas saturer.
            gain = int(min(MAX_GAIN, PEAK * 32767 * (1 << SHIFT) / peak) * (1 << (16 - SHIFT)))
            raw.seek(0)
            with wave.open(tmp, "wb") as out:
                out.setnchannels(1)
                out.setsampwidth(2)
                out.setframerate(rate)
                left = frames
                while left > 0:
                    if should_stop():
                        raise Cancelled
                    block = raw.read(4 * size)
                    scaled = int.from_bytes(block, "little") * gain
                    scaled &= (1 << (8 * len(block))) - 1
                    data = _top_halves(scaled.to_bytes(len(block), "little"))
                    out.writeframesraw(data[:2 * left])
                    left -= size
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def measure_starts(timeline: Timeline, tempo: float) -> list[tuple[int, float]]:
    """Début de chaque mesure dans l'audio de ``render``, comme ``audio_sync.parse_mpos``."""
    stretch = timeline.base_tempo / tempo
    return [(measure, start * stretch)
            for measure, start in zip(timeline.order, timeline.occurrence_start)]


class PhoneSounds:
    """Fichiers déjà fabriqués. Le nom contient la date de la partition : une partition
    corrigée n'est jamais jouée avec son ancien son. Les plus anciens sont effacés."""

    def __init__(self, folder: str, piano_folder: str):
        self.folder = folder
        self.piano_folder = piano_folder

    def path(self, score_id: int, version: tuple, tempo: int, pedal: bool = False) -> str:
        name = f"{score_id}-{version[1]}-{int(tempo)}{'-ped' if pedal else ''}-v{VERSION}.wav"
        return os.path.join(self.folder, name)

    def find(self, score_id: int, version: tuple, tempo: int, pedal: bool = False) -> Optional[str]:
        path = self.path(score_id, version, tempo, pedal)
        return path if os.path.exists(path) else None

    def make(self, score_id: int, version: tuple, tempo: int, timeline: Timeline,
             should_stop: Callable[[], bool] = lambda: False, pedal: bool = False) -> str:
        """``pedal`` : la chronologie a été construite avec la pédale."""
        os.makedirs(self.folder, exist_ok=True)
        for name in os.listdir(self.folder):
            if name.endswith(".tmp"):  # appli fermée pendant une fabrication
                os.remove(os.path.join(self.folder, name))
        path = self.path(score_id, version, tempo, pedal)
        render(timeline, tempo, Piano(self.piano_folder), path, should_stop)
        self._prune(path)
        return path

    def _prune(self, keep: str):
        paths = [os.path.join(self.folder, n) for n in os.listdir(self.folder)
                 if n.endswith(".wav")]
        paths.sort(key=os.path.getmtime, reverse=True)
        for path in paths[KEPT_FILES:]:
            if path != keep:
                try:
                    os.remove(path)
                except OSError:
                    pass
