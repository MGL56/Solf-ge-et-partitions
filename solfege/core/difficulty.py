"""Niveau d'une partition, estimé d'après ses notes.

Les critères et leur poids sont un choix, réglé pour retrouver au mieux le classement des
morceaux fournis (``assets/catalogue/``) : 179 sur 193, et jamais plus d'un niveau d'écart. Le
tempo ne compte pas, car une partition photographiée n'en donne souvent aucun.
"""
from __future__ import annotations

from math import log2
from typing import Optional

from .i18n import Table
from .musicxml import Score

NAMES = Table({1: "Premiers pas", 2: "Débutant", 3: "Intermédiaire", 4: "Avancé"})
UNKNOWN = 0  # partition sans note, ou illisible

# Points ajoutés au plus par chaque critère, au-dessus de ``BASE``.
BASE = 0.85
WEIGHTS = {
    "density": 1.2,  # notes jouées par temps
    "range": 1.0,  # distance entre la note la plus grave et la plus aiguë
    "length": 0.7,  # nombre de mesures
    "accidentals": 0.7,  # altérations hors de l'armure
    "stretch": 0.5,  # écarts et accords larges dans une main
    "key": 0.5,  # dièses ou bémols à la clé
}
WIDE = 9  # demi-tons entre les notes d'un accord : une sixte ou plus
SHARPS = (3, 0, 4, 1, 5, 2, 6)  # ordre des dièses, en degrés (do = 0)


def _in_key(step: int, fifths: int) -> int:
    """Altération que l'armure donne à une note : 1, 0 ou -1."""
    if fifths >= 0:
        return int(step % 7 in SHARPS[:fifths])
    return -int(step % 7 in SHARPS[::-1][:-fifths])


def _share(value: float, most: float) -> float:
    return min(1.0, max(0.0, value / most))


def criteria(score: Score) -> Optional[dict[str, float]]:
    """Chaque critère de 0 (facile) à 1 (difficile), ou ``None`` sans aucune note."""
    chords: dict[tuple, list[int]] = {}  # (partie, portée, instant) → notes jouées
    foreign = fifths_sum = 0
    start = 0
    fifths = [0] * len(score.parts)
    for i in range(score.measure_count):
        for p, part in enumerate(score.parts):
            if i >= len(part.measures):
                continue
            measure = part.measures[i]
            if measure.key is not None:
                fifths[p] = measure.key
            for n in measure.notes:
                if n.midi is None or n.tie_stop or n.grace:
                    continue
                chords.setdefault((p, n.staff, start + n.onset), []).append(n.midi)
                foreign += n.alter != _in_key(n.step, fifths[p])
        fifths_sum += max(map(abs, fifths))
        start += score.measure_length(i)
    if not chords or not start:
        return None
    notes = [m for chord in chords.values() for m in chord]
    wide = sum(max(c) - min(c) >= WIDE for c in chords.values())
    return {
        "density": _share(len(notes) / float(start), 6),
        "range": _share(max(notes) - min(notes) - 16, 48),
        "length": _share(log2(score.measure_count / 16), 3),
        "accidentals": _share(foreign / len(notes), 0.15),
        "stretch": _share(wide / len(chords), 0.4),
        "key": _share(fifths_sum / score.measure_count, 5),
    }


def level(score: Score) -> int:
    """Niveau de 1 à 4 (voir ``NAMES``), ou ``UNKNOWN``."""
    found = criteria(score)
    if found is None:
        return UNKNOWN
    points = BASE + sum(WEIGHTS[name] * share for name, share in found.items())
    return min(max(NAMES), max(min(NAMES), round(points)))
