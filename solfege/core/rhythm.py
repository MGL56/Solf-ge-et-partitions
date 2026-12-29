"""Lecture rythmique : mesures à 4/4 à frapper en rythme, sur la pulsation du métronome.

Chaque mesure est une suite de figures (durée en noires, note ou silence). On frappe à
chaque début de note ; une frappe compte si elle tombe assez près du temps attendu.
Les frappes en trop et les notes oubliées sont des erreurs.

Niveaux :

1. ronde, blanche, noire, soupir ;
2. + croches par deux, demi-pause ;
3. + noire pointée et croche, demi-soupir et croche, blanche pointée.
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from fractions import Fraction
from typing import Optional, Sequence

from .i18n import Table

BEATS_PER_MEASURE = 4
F = Fraction


@dataclass(frozen=True)
class Figure:
    duration: Fraction  # en noires
    rest: bool = False

    @property
    def dotted(self) -> bool:
        return self.duration in (F(3, 2), F(3))

    @property
    def base(self) -> Fraction:
        """Durée sans le point (blanche pointée → blanche)."""
        return self.duration * F(2, 3) if self.dotted else self.duration


def _cell(*items) -> tuple[Figure, ...]:
    return tuple(Figure(F(d), r) for d, r in items)


# (cellule, durée, niveau minimal, positions de départ permises en noires)
CELLS = [
    (_cell((1, False)), 1, 1, None),
    (_cell((1, True)), 1, 1, None),
    (_cell((2, False)), 2, 1, (0, 2)),
    (_cell((4, False)), 4, 1, (0,)),
    (_cell((F(1, 2), False), (F(1, 2), False)), 1, 2, None),
    (_cell((2, True)), 2, 2, (0, 2)),
    (_cell((F(3, 2), False), (F(1, 2), False)), 2, 3, (0, 2)),
    (_cell((F(1, 2), True), (F(1, 2), False)), 1, 3, None),
    (_cell((3, False)), 3, 3, (0,)),
]
LEVEL_TITLES = Table({1: "Noires et blanches", 2: "Avec croches", 3: "Avec points"})
CELL_WEIGHTS = {1: 3.0, 2: 1.5, 4: 0.6, 3: 0.8}  # par durée de cellule


def make_measure(level: int, rng: Optional[random.Random] = None) -> list[Figure]:
    """Une mesure à 4/4 avec au moins deux notes."""
    rng = rng or random.Random()
    while True:
        figures: list[Figure] = []
        pos = 0
        while pos < BEATS_PER_MEASURE:
            fits = [(cell, length, lvl) for cell, length, lvl, starts in CELLS
                    if lvl <= level and pos + length <= BEATS_PER_MEASURE
                    and (starts is None or pos in starts)]
            # Les figures propres au niveau choisi sortent plus souvent.
            weights = [CELL_WEIGHTS[length] * (2 if lvl == level > 1 else 1)
                       for _, length, lvl in fits]
            cell, length, _ = rng.choices(fits, weights=weights, k=1)[0]
            figures.extend(cell)
            pos += length
        if sum(1 for f in figures if not f.rest) >= 2:
            return figures


def onsets(measure: Sequence[Figure]) -> list[Fraction]:
    """Position (en noires depuis le début de la mesure) de chaque note."""
    out, pos = [], F(0)
    for f in measure:
        if not f.rest:
            out.append(pos)
        pos += f.duration
    return out


@dataclass
class Grade:
    hits: list  # pour chaque note attendue : écart (s) de la frappe, ou None si oubliée
    extra: int  # frappes qui ne correspondent à aucune note

    @property
    def correct(self) -> int:
        return sum(1 for h in self.hits if h is not None)

    @property
    def errors(self) -> int:
        return len(self.hits) - self.correct + self.extra


def tolerance(beat_s: float) -> float:
    """Écart accepté : 150 ms au plus, un quart de temps aux tempos rapides."""
    return min(0.15, 0.25 * beat_s)


def grade(expected: Sequence[float], taps: Sequence[float], tol: float) -> Grade:
    """Associe chaque note attendue à la frappe libre la plus proche dans la tolérance."""
    free = sorted(taps)
    used = [False] * len(free)
    hits = []
    for t in expected:
        best = None
        for i, tap in enumerate(free):
            if used[i] or abs(tap - t) > tol:
                continue
            if best is None or abs(tap - t) < abs(free[best] - t):
                best = i
        if best is None:
            hits.append(None)
        else:
            used[best] = True
            hits.append(free[best] - t)
    return Grade(hits, used.count(False))


COUNT_IN = 3  # compte à rebours : 3, 2, 1


@dataclass
class RhythmPage:
    """Une page : un compte à rebours puis ``measures`` à frapper."""
    measures: list  # [[Figure, …], …]
    bpm: int

    @property
    def beat_s(self) -> float:
        return 60.0 / self.bpm

    @property
    def count_in(self) -> int:
        return COUNT_IN

    @property
    def total_beats(self) -> int:
        return self.count_in + BEATS_PER_MEASURE * len(self.measures)

    def expected_times(self) -> list[float]:
        """Temps (s, depuis le début de la page) de chaque note, mesure après mesure."""
        out = []
        for m, measure in enumerate(self.measures):
            start = self.count_in + m * BEATS_PER_MEASURE
            out.extend(float(start + o) * self.beat_s for o in onsets(measure))
        return out

    def note_index(self) -> list[tuple[int, int]]:
        """(mesure, index de la figure) de chaque note, dans l'ordre de ``expected_times``."""
        return [(m, i) for m, measure in enumerate(self.measures)
                for i, f in enumerate(measure) if not f.rest]
