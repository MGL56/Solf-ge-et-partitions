"""Armures et altérations (dièses, bémols, bécarres).

Une tonalité est repérée par son nombre de quintes (``fifths``) : +2 = deux dièses
(Ré majeur), -3 = trois bémols (Mi bémol majeur).

Règle de la mesure : une altération accidentelle vaut pour toute la suite de la mesure,
à la même hauteur et sur la même portée. Une page d'exercice est une mesure : une note
sans signe peut donc être altérée par une note précédente. En défilement continu, chaque
note porte son propre signe dès qu'elle diffère de l'armure.
"""
from __future__ import annotations

import random
from typing import Optional, Sequence

from .notes import Note

# Positions sur la portée en clé de sol (0 = 1re ligne) : fa#, do#, sol#… / sib, mib…
SHARP_POS = (8, 5, 9, 6, 3, 7, 4)
FLAT_POS = (4, 7, 3, 6, 2, 5, 1)
KEY_SHIFT_BASS = -2  # même dessin, deux degrés plus bas en clé de fa
SHARP_ORDER = (3, 0, 4, 1, 5, 2, 6)  # fa do sol ré la mi si (index dans C D E F G A B)
FLAT_ORDER = (6, 2, 5, 1, 4, 0, 3)

# Tonalités majeures (et relatives mineures) par nombre de quintes. Textes de l'interface :
# « # » et « b », la police des textes n'ayant pas les signes ♯ et ♭.
MAJOR = {-7: "Dob", -6: "Solb", -5: "Réb", -4: "Lab", -3: "Mib", -2: "Sib", -1: "Fa",
         0: "Do", 1: "Sol", 2: "Ré", 3: "La", 4: "Mi", 5: "Si", 6: "Fa#", 7: "Do#"}
MINOR = {-7: "Lab", -6: "Mib", -5: "Sib", -4: "Fa", -3: "Do", -2: "Sol", -1: "Ré",
         0: "La", 1: "Mi", 2: "Si", 3: "Fa#", 4: "Do#", 5: "Sol#", 6: "Ré#", 7: "La#"}


def key_alters(fifths: int) -> dict[int, int]:
    """Altération de chaque lettre (0 = Do … 6 = Si) dans l'armure."""
    out = {}
    if fifths > 0:
        for letter in SHARP_ORDER[:fifths]:
            out[letter] = 1
    elif fifths < 0:
        for letter in FLAT_ORDER[:-fifths]:
            out[letter] = -1
    return out


def key_short_name(fifths: int) -> str:
    """« Ré majeur · 2 dièses » (pour un sélecteur)."""
    if fifths == 0:
        return "Do majeur · sans armure"
    n = abs(fifths)
    return f"{MAJOR[fifths]} majeur · {n} {'dièse' if fifths > 0 else 'bémol'}{'s' if n > 1 else ''}"


def signature_positions(fifths: int, clef: str) -> list[int]:
    """Positions des signes de l'armure sur la portée de ``clef``."""
    positions = SHARP_POS if fifths > 0 else FLAT_POS
    shift = KEY_SHIFT_BASS if clef == "bass" else 0
    return [p + shift for p in positions[: abs(fifths)]]


def displayed_accidentals(notes: Sequence[tuple[str, Note]], fifths: int,
                          measure: bool = True) -> list[Optional[int]]:
    """Signe à dessiner devant chaque note (1 ♯, -1 ♭, 0 ♮) ou ``None``."""
    base = key_alters(fifths)
    current: dict[tuple[str, int], int] = {}
    out = []
    for clef, note in notes:
        k = (clef, note.step)
        expected = current.get(k, base.get(note.letter, 0)) if measure else base.get(note.letter, 0)
        out.append(note.alter if note.alter != expected else None)
        if measure:
            current[k] = note.alter
    return out


# Altérations « rares » évitées : mi#, si#, dob, fab (sauf si l'armure les impose).
_UNUSUAL = {(2, 1), (6, 1), (0, -1), (3, -1)}


def alter_note(note: Note, fifths: int, rate: float, rng: random.Random) -> Note:
    """Applique l'armure, puis, avec la probabilité ``rate``, une altération accidentelle."""
    base = key_alters(fifths).get(note.letter, 0)
    alter = base
    if rate > 0 and rng.random() < rate:
        choices = [a for a in (-1, 0, 1) if a != base and (note.letter, a) not in _UNUSUAL]
        if choices:
            alter = rng.choice(choices)
    return Note(note.step, alter)
