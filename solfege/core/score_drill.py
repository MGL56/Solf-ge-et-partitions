"""Exercices de lecture tirés d'une partition importée.

Deux façons de s'entraîner sur le morceau que l'on travaille :

* **au hasard** : les notes du morceau (avec leurs altérations), tirées en proportion de
  leur fréquence dans la partition ;
* **dans l'ordre** : les notes d'une portée (main droite ou main gauche) dans l'ordre de
  la partition, page après page, comme un déchiffrage. Pour un accord, on lit la note
  du dessus (main droite) ou du dessous (main gauche).

Seules les clés de sol et de fa sont gardées, ainsi que les altérations simples.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Optional

from .i18n import Table
from .musicxml import Score
from .notes import BASS, OCTAVE_HALF_SPAN, TREBLE, MIDDLE_LINE, Note, staff_position

RIGHT_HAND, LEFT_HAND = 1, 2  # numéro de portée dans une partie de piano


@dataclass
class DrillNote:
    clef: str
    note: Note
    staff: int
    measure: int
    onset: object = None  # position dans la mesure (regroupe les notes d'un accord)


@dataclass
class ScoreDrill:
    notes: list = field(default_factory=list)  # DrillNote, dans l'ordre de la partition
    key: int = 0  # armure du début du morceau

    @property
    def clefs(self) -> tuple[str, ...]:
        present = {n.clef for n in self.notes}
        return tuple(c for c in (TREBLE, BASS) if c in present)

    @property
    def octaves(self) -> int:
        """Étendue de portée (1 à 3 octaves) qui contient toutes les notes gardées."""
        far = max((abs(staff_position(n.note, n.clef) - MIDDLE_LINE) for n in self.notes), default=0)
        return next((k for k in (1, 2, 3) if OCTAVE_HALF_SPAN[k] >= far), 3)

    @property
    def has_alterations(self) -> bool:
        return self.key != 0 or any(n.note.alter for n in self.notes)

    def weights(self) -> dict[tuple[str, Note], float]:
        """Fréquence de chaque note, aplatie (racine) pour que les notes rares sortent aussi."""
        counts: dict[tuple[str, Note], int] = {}
        for n in self.notes:
            counts[(n.clef, n.note)] = counts.get((n.clef, n.note), 0) + 1
        return {k: math.sqrt(v) for k, v in counts.items()}

    def line(self, staff: int) -> list[tuple[str, Note]]:
        """Notes d'une portée dans l'ordre ; accord → note du dessus (portée 1) ou du dessous."""
        groups: dict[tuple, list[DrillNote]] = {}
        order = []
        for n in self.notes:
            if n.staff != staff:
                continue
            k = (n.measure, n.onset)
            if k not in groups:
                groups[k] = []
                order.append(k)
            groups[k].append(n)
        pick = max if staff == RIGHT_HAND else min
        out = []
        for k in order:
            chosen = pick(groups[k], key=lambda n: n.note.step)
            out.append((chosen.clef, chosen.note))
        return out


def extract(score: Score, max_octaves: int = 3) -> ScoreDrill:
    """Notes lisibles de la 1re partie (le piano) : sans silences, notes d'agrément ni
    notes liées (on ne relit pas la fin d'une liaison)."""
    drill = ScoreDrill()
    if not score.parts:
        return drill
    part = score.parts[0]
    for m in part.measures:
        if m.key is not None and m.index == 0:
            drill.key = m.key
        for sn in m.notes:
            if sn.rest or sn.grace or sn.tie_stop or sn.step is None:
                continue
            if sn.clef not in (TREBLE, BASS) or abs(sn.alter) > 1:
                continue
            note = Note(sn.step, sn.alter)
            far = abs(staff_position(note, sn.clef) - MIDDLE_LINE)
            if far > OCTAVE_HALF_SPAN[max_octaves]:
                continue
            drill.notes.append(DrillNote(sn.clef, note, sn.staff, m.index, sn.onset))
    return drill


class ScoreGenerator:
    """Générateur de notes tirées d'une partition, à la place de :class:`NoteGenerator`.

    ``sequence`` : les notes sont données dans l'ordre (et reprennent au début) ;
    sinon tirées au hasard selon ``weights``. ``pool`` contient les notes distinctes
    (pour l'étendue du clavier et le préchargement des sons).
    """

    def __init__(self, weights: dict, sequence: Optional[list] = None,
                 rng: Optional[random.Random] = None, start: int = 0):
        self.rng = rng or random.Random()
        self.sequence = sequence
        self.pool = sorted(weights, key=lambda cn: (cn[0], cn[1].step, cn[1].alter))
        self._weights = [weights[k] for k in self.pool]
        self._index = start
        self._last = None
        self.melodic = False
        self.has_alterations = any(n.alter for _, n in self.pool)

    def next(self) -> tuple[str, Note]:
        if self.sequence:
            item = self.sequence[self._index % len(self.sequence)]
            self._index += 1
            return item
        candidates = [(k, w) for k, w in zip(self.pool, self._weights) if k != self._last]
        candidates = candidates or list(zip(self.pool, self._weights))
        items, weights = zip(*candidates)
        self._last = self.rng.choices(items, weights=weights, k=1)[0]
        return self._last

    def take(self, count: int) -> list[tuple[str, Note]]:
        return [self.next() for _ in range(count)]


ORDER_TITLES = Table({0: "Au hasard", 1: "Main droite", 2: "Main gauche"})


def available_orders(drill: ScoreDrill) -> list[int]:
    """Façons de lire ce morceau : au hasard, puis chaque main qui a des notes, dans l'ordre."""
    return [0] + [staff for staff in (1, 2) if drill.line(staff)]


def generator_for(drill: ScoreDrill, order: int = 0, rng: Optional[random.Random] = None
                  ) -> ScoreGenerator:
    """``order`` : 0 = au hasard, 1 = main droite dans l'ordre, 2 = main gauche dans l'ordre."""
    weights = drill.weights()
    if order:
        line = drill.line(order)
        return ScoreGenerator({k: weights[k] for k in set(line)} or weights, line or None, rng)
    return ScoreGenerator(weights, None, rng)
