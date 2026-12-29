"""Modèle des notes, des clés et des positions sur la portée.

Les notes sont repérées par leur *degré diatonique* (``step``) :
``step = octave * 7 + index_lettre`` avec Do=0 … Si=6, en notation
scientifique (Do4 = do central = step 28). Les altérations ne sont pas
gérées : l'exercice porte sur la lecture des notes naturelles.
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Mapping, Sequence

from . import i18n

LETTERS = "CDEFGAB"
SEMITONES = (0, 2, 4, 5, 7, 9, 11)
NAMINGS = {
    "latin": ("Do", "Ré", "Mi", "Fa", "Sol", "La", "Si"),
    "english": ("C", "D", "E", "F", "G", "A", "B"),
    "german": ("C", "D", "E", "F", "G", "A", "H"),
}


def letter_names(naming: str = "latin") -> tuple[str, ...]:
    """Noms des sept notes. « Ré » ne prend un accent qu'en français."""
    names = NAMINGS[naming]
    if naming == "latin" and i18n.language != i18n.FRENCH:
        return tuple(n.replace("é", "e") for n in names)
    return names


def note_name(letter: int, alter: int = 0, naming: str = "latin") -> str:
    """Nom d'une note : « Fa# », « F# », ou « Fis » en allemand (où si bémol est « B »)."""
    if naming == "german" and alter:
        name = NAMINGS[naming][letter]
        if alter > 0:
            return name + "is"
        return {"H": "B", "E": "Es", "A": "As"}.get(name, name + "es")
    return letter_names(naming)[letter] + ACCIDENTAL_SIGNS[alter]


TREBLE = "treble"
BASS = "bass"
CLEFS = (TREBLE, BASS)
CLEF_LABELS = i18n.Table({TREBLE: "Clé de sol", BASS: "Clé de fa"})


# Dans les textes (la police de l'interface n'a pas ♯ ni ♭) : Fa#4, Sib3.
ACCIDENTAL_SIGNS = {1: "#", -1: "b", 0: ""}


@dataclass(frozen=True, order=True)
class Note:
    step: int
    alter: int = 0  # -1 bémol, 0 naturel, +1 dièse

    @classmethod
    def parse(cls, text: str) -> "Note":
        """``Note.parse("E4")`` → mi4 ; ``"F#4"`` → fa dièse 4 ; ``"Bb3"`` → si bémol 3."""
        letter, rest = text[0].upper(), text[1:]
        alter = 0
        if rest[:1] in ("#", "♯"):
            alter, rest = 1, rest[1:]
        elif rest[:1] in ("b", "♭"):
            alter, rest = -1, rest[1:]
        return cls(int(rest) * 7 + LETTERS.index(letter), alter)

    @property
    def letter(self) -> int:
        return self.step % 7

    @property
    def octave(self) -> int:
        return self.step // 7

    @property
    def midi(self) -> int:
        return 12 * (self.octave + 1) + SEMITONES[self.letter] + self.alter

    @property
    def natural(self) -> "Note":
        return Note(self.step)

    @property
    def frequency(self) -> float:
        return 440.0 * 2 ** ((self.midi - 69) / 12)

    def name(self, naming: str = "latin") -> str:
        return note_name(self.letter, self.alter, naming)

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


MELODIC_LEAP = 3  # degrés : jusqu'à la quarte
MELODIC_CLEF_CHANGE = 0.12


def note_key(clef: str, note: Note) -> tuple:
    """``(clef, step)``, ou ``(clef, step, alter)`` pour une note altérée."""
    return (clef, note.step, note.alter) if note.alter else (clef, note.step)


# Orthographe retenue pour chaque touche noire : do#, mib, fa#, sol#, sib (lettre, altération).
_BLACK_KEYS = {1: (0, 1), 3: (2, -1), 6: (3, 1), 8: (4, 1), 10: (6, -1)}


def same_sound(note: Note) -> Note:
    """Orthographe unique d'un son : solb → fa#, mi# → fa (à l'oreille, rien ne les distingue)."""
    octave, pitch = note.midi // 12 - 1, note.midi % 12
    letter, alter = _BLACK_KEYS.get(pitch) or (SEMITONES.index(pitch), 0)
    return Note(octave * 7 + letter, alter)


class NoteGenerator:
    """Tire des notes au hasard dans l'étendue choisie.

    ``weights`` (optionnel) associe ``(clef, step)`` à un poids relatif :
    le mode adaptatif l'utilise pour faire revenir plus souvent les notes
    mal connues. Une note altérée a pour clé ``(clef, step, alter)`` (voir note_key).
    """

    def __init__(
        self,
        clefs: Sequence[str],
        octaves: int,
        rng: random.Random | None = None,
        weights: Mapping[tuple[str, int], float] | None = None,
        pool: Sequence[tuple] | None = None,
        melodic: bool = False,
    ):
        if not clefs:
            raise ValueError("au moins une clé est requise")
        self.rng = rng or random.Random()
        # ``pool`` (clé, degré[, altération]) remplace l'étendue : le parcours n'utilise que certaines notes.
        self.pool: list[tuple[str, Note]] = (
            [(clef, Note(*note)) for clef, *note in pool] if pool else
            [(clef, note) for clef in clefs for note in note_range(clef, octaves)]
        )
        self.weights = [
            max(0.05, (weights or {}).get(note_key(clef, note), 1.0)) for clef, note in self.pool
        ]
        self.has_alterations = any(note.alter for _, note in self.pool)
        self._last: tuple[str, Note] | None = None
        self.melodic = melodic

    def _near(self, item: tuple[str, Note]) -> bool:
        """Mouvement mélodique : même clé, par degré conjoint ou petit saut (≤ quarte)."""
        last = self._last
        if last is None or not self.melodic:
            return True
        return item[0] == last[0] and 0 < abs(item[1].step - last[1].step) <= MELODIC_LEAP

    def next(self) -> tuple[str, Note]:
        others = [(item, w) for item, w in zip(self.pool, self.weights) if item != self._last]
        candidates = [(item, w) for item, w in others if self._near(item)]
        if (self.melodic and self._last is not None and len({c for c, _ in self.pool}) > 1
                and self.rng.random() < MELODIC_CLEF_CHANGE):
            # De temps en temps, la mélodie passe à l'autre portée.
            candidates = [(item, w) for item, w in others if item[0] != self._last[0]]
        candidates = candidates or others or list(zip(self.pool, self.weights))
        items, weights = zip(*candidates)
        choice = self.rng.choices(items, weights=weights, k=1)[0]
        self._last = choice
        return choice

    def take(self, count: int) -> list[tuple[str, Note]]:
        return [self.next() for _ in range(count)]

