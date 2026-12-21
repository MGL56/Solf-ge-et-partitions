"""Modèle des notes, des clés et des positions sur la portée.

Les notes sont repérées par leur *degré diatonique* (``step``) :
``step = octave * 7 + index_lettre`` avec Do=0 … Si=6, en notation
scientifique (Do4 = do central = step 28). Les altérations ne sont pas
gérées : l'exercice porte sur la lecture des notes naturelles.
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Iterable, Mapping, Sequence

LETTERS = "CDEFGAB"
SEMITONES = (0, 2, 4, 5, 7, 9, 11)
NAMINGS = {
    "latin": ("Do", "Ré", "Mi", "Fa", "Sol", "La", "Si"),
    "english": ("C", "D", "E", "F", "G", "A", "B"),
}

TREBLE = "treble"
BASS = "bass"
CLEFS = (TREBLE, BASS)
CLEF_LABELS = {TREBLE: "Clé de sol", BASS: "Clé de fa"}


@dataclass(frozen=True, order=True)
class Note:
    step: int

    @classmethod
    def parse(cls, text: str) -> "Note":
        """``Note.parse("E4")`` → mi4."""
        letter, octave = text[0].upper(), int(text[1:])
        return cls(octave * 7 + LETTERS.index(letter))

    @property
    def letter(self) -> int:
        return self.step % 7

    @property
    def octave(self) -> int:
        return self.step // 7

    @property
    def midi(self) -> int:
        return 12 * (self.octave + 1) + SEMITONES[self.letter]

    @property
    def frequency(self) -> float:
        return 440.0 * 2 ** ((self.midi - 69) / 12)

    def name(self, naming: str = "latin") -> str:
        return NAMINGS[naming][self.letter]

    def label(self, naming: str = "latin") -> str:
        return f"{self.name(naming)}{self.octave}"


# Note posée sur la 1re ligne (ligne du bas) de chaque clé.
BOTTOM_LINE = {TREBLE: Note.parse("E4").step, BASS: Note.parse("G2").step}
# Ligne d'ancrage du glyphe de clé (sol sur la 2e ligne, fa sur la 4e).
CLEF_ANCHOR_POSITION = {TREBLE: 2, BASS: 6}
MIDDLE_LINE = 4
TOP_LINE = 8

# Demi-étendue (en degrés) autour de la ligne du milieu pour 1, 2 ou 3 octaves.
#  1 octave  → uniquement la portée (9 notes)
#  2 octaves → jusqu'à 2 lignes supplémentaires (15 notes)
#  3 octaves → jusqu'à 4 lignes supplémentaires (23 notes)
OCTAVE_HALF_SPAN = {1: 4, 2: 7, 3: 11}


def staff_position(note: Note, clef: str) -> int:
    """0 = ligne du bas, 1 = 1er interligne, …, 8 = ligne du haut."""
    return note.step - BOTTOM_LINE[clef]


def note_at(clef: str, position: int) -> Note:
    return Note(BOTTOM_LINE[clef] + position)


def position_range(octaves: int) -> tuple[int, int]:
    half = OCTAVE_HALF_SPAN[octaves]
    return MIDDLE_LINE - half, MIDDLE_LINE + half


def note_range(clef: str, octaves: int) -> list[Note]:
    low, high = position_range(octaves)
    return [note_at(clef, p) for p in range(low, high + 1)]


def ledger_positions(position: int) -> list[int]:
    """Positions des lignes supplémentaires nécessaires pour une note."""
    if position < 0:
        return list(range(-2, position - 1, -2))
    if position > TOP_LINE:
        return list(range(TOP_LINE + 2, position + 1, 2))
    return []


def stem_up(position: int) -> bool:
    """Convention de gravure : hampe en haut sous la ligne du milieu."""
    return position < MIDDLE_LINE


class NoteGenerator:
    """Tire des notes au hasard dans l'étendue choisie.

    ``weights`` (optionnel) associe ``(clef, step)`` à un poids relatif :
    le mode adaptatif l'utilise pour faire revenir plus souvent les notes
    mal connues.
    """

    def __init__(
        self,
        clefs: Sequence[str],
        octaves: int,
        rng: random.Random | None = None,
        weights: Mapping[tuple[str, int], float] | None = None,
    ):
        if not clefs:
            raise ValueError("au moins une clé est requise")
        self.rng = rng or random.Random()
        self.pool: list[tuple[str, Note]] = [
            (clef, note) for clef in clefs for note in note_range(clef, octaves)
        ]
        self.weights = [
            max(0.05, (weights or {}).get((clef, note.step), 1.0)) for clef, note in self.pool
        ]
        self._last: tuple[str, Note] | None = None

    def next(self) -> tuple[str, Note]:
        candidates = [
            (item, w) for item, w in zip(self.pool, self.weights) if item != self._last
        ] or list(zip(self.pool, self.weights))
        items, weights = zip(*candidates)
        choice = self.rng.choices(items, weights=weights, k=1)[0]
        self._last = choice
        return choice

    def take(self, count: int) -> list[tuple[str, Note]]:
        return [self.next() for _ in range(count)]


def adaptive_weights(
    stats: Iterable[tuple[str, int, int, float]], prior: int = 3
) -> dict[tuple[str, int], float]:
    """Poids à partir de ``(clef, step, tentatives, précision)``.

    Lissage bayésien : une note jamais vue garde le poids 1, une note toujours ratée tend
    vers 6,4 et une note parfaitement maîtrisée vers 0,4.
    """
    weights = {}
    for clef, step, attempts, accuracy in stats:
        errors = attempts * (1 - accuracy)
        error_rate = (errors + prior * 0.2) / (attempts + prior)
        weights[(clef, step)] = 0.4 + 6 * error_rate
    return weights
