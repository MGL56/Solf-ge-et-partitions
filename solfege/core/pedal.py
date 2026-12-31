"""Pédale forte à l'écoute : celle qui est écrite, sinon devinée d'après l'harmonie.

La pédale n'agit que sur le son (``NoteEvent.ring``) : une note relâchée pendant qu'elle est
enfoncée sonne jusqu'à ce qu'elle remonte. La durée écrite, que suit le curseur, ne change pas.

Deviner revient à grouper les temps d'une mesure tant que leurs notes forment un même accord,
et à relever la pédale quand l'accord change. Un temps dont les notes graves ou moyennes se
frottent (gamme, contrepoint) est joué sans pédale : il serait brouillé.
"""
from __future__ import annotations

from bisect import bisect_right
from collections import defaultdict
from fractions import Fraction

from .musicxml import Score

AUTO, OFF, ON = None, 0, 1  # réglage d'un morceau ; AUTO : jamais choisi
PRESS, CHANGE, LIFT = "start", "change", "stop"

CHORDS = tuple(frozenset(c) for c in (
    (0, 4, 7), (0, 3, 7), (0, 3, 6), (0, 4, 8), (0, 4, 7, 10), (0, 4, 7, 11), (0, 3, 7, 10),
    (0, 3, 6, 10), (0, 3, 6, 9)))
HIGH = 60  # à partir du do du milieu, une note étrangère à l'accord se fond dans la résonance
# Part des notes étrangères à l'accord, en durée, supportée…
ON_BEAT = 0.34  # sur un temps, où une appoggiature est courante
LONGER = 0.2  # pour garder la pédale d'un temps au suivant
ALONE = 0.1  # par une mélodie sans accompagnement grave pour la couvrir
SHORT = {"staccato", "staccatissimo", "spiccato"}


def is_written(score: Score) -> bool:
    return any(m.pedals for part in score.parts for m in part.measures)


def is_on(choice, score: Score) -> bool:
    """Pédale à appliquer : le choix fait pour ce morceau, sinon seulement si elle est écrite."""
    return is_written(score) if choice is AUTO else bool(choice)


def _blends(notes: list, foreign: float) -> bool:
    """Ces notes (touche, durée) peuvent-elles résonner ensemble ?"""
    weights: dict = defaultdict(float)
    low = set()
    for midi, length in notes:
        weights[midi % 12] += float(length)
        if midi < HIGH:
            low.add(midi % 12)
    if len(weights) == 2 and low == set(weights) and max(low) - min(low) in (1, 2, 10, 11):
        return False  # deux notes graves voisines : une gamme qui commence, pas un accord
    allowed = (foreign if low else ALONE) * sum(weights.values())
    for root in range(12):
        for chord in CHORDS:
            inside = {(root + i) % 12 for i in chord}
            if low <= inside and sum(w for p, w in weights.items() if p not in inside) <= allowed:
                return True
    return False


def _beat(time: tuple) -> Fraction:
    beats, unit = time
    return Fraction(4 * (3 if unit >= 8 and beats % 3 == 0 else 1), unit)


def _guess(score: Score, index: int, time: tuple) -> list[tuple[Fraction, Fraction]]:
    """Moments d'une mesure où la pédale est enfoncée."""
    length, beat = score.measure_length(index), _beat(time)
    notes = [n for part in score.parts if index < len(part.measures)
             for n in part.measures[index].notes if n.midi is not None and n.duration > 0]
    out: list = []
    group: list = []  # notes de la pédale en cours
    at = Fraction(0)
    while at < length:
        end = min(at + beat, length)
        struck = [n for n in notes if at <= n.onset < end]
        sounding = [n for n in notes if n.onset < end and n.onset + n.duration > at]
        here = [(n.midi, min(n.duration, end - n.onset)) for n in struck]
        # Une note tenue depuis un temps précédent compte dans l'accord de celui-ci.
        held = [(n.midi, min(n.onset + n.duration, end) - at) for n in sounding if n.onset < at]
        dry = not sounding or (struck and all(SHORT & set(n.articulations) for n in struck))
        if dry or not _blends(here + held, ON_BEAT):
            group = []
        elif group and _blends(group + here, LONGER):
            group += here
            out[-1] = (out[-1][0], end)
        else:
            group = here + held
            out.append((at, end))
        at = end
    return out


def _times(score: Score) -> list[tuple]:
    """Chiffrage en vigueur à chaque mesure."""
    out, current = [], (4, 4)
    for index in range(score.measure_count):
        for part in score.parts:
            if index < len(part.measures) and part.measures[index].time:
                current = part.measures[index].time
        out.append(current)
    return out


def spans(score: Score, order: list, starts: list) -> list[tuple[Fraction, Fraction]]:
    """Moments où la pédale est enfoncée, en noires depuis le début de la lecture. ``order`` et
    ``starts`` : mesures dans l'ordre joué et leur début.

    Après la dernière pédale écrite, elle est devinée : l'usage est de ne l'écrire qu'au début
    (« simile »).
    """
    marks: dict = defaultdict(list)
    for part in score.parts:
        for m in part.measures:
            marks[m.index] += m.pedals
    last = max((i for i in marks if marks[i]), default=-1)
    times = _times(score)
    out: list = []
    down = None  # début de la pédale écrite en cours
    previous = None
    for index, start in zip(order, starts):
        if down is not None and (index > last or index != previous + 1):
            out.append((down, start))  # reprise, ou fin des pédales écrites
            down = None
        if index > last:
            out += [(start + a, start + b) for a, b in _guess(score, index, times[index])]
        else:
            # Au même instant, on relève avant d'enfoncer.
            for at, kind in sorted(marks[index], key=lambda m: (m[0], m[1] != LIFT)):
                if down is not None and start + at > down:
                    out.append((down, start + at))
                    down = None
                if kind == LIFT:
                    down = None
                elif down is None:
                    down = start + at
        previous = index
    if down is not None:
        out.append((down, starts[-1] + score.measure_length(order[-1])))
    return out


def hold(events: list, pedal: list, seconds) -> None:
    """Prolonge le son des notes relâchées pendant que la pédale est enfoncée. ``seconds``
    convertit une position en secondes."""
    begins = [a for a, _b in pedal]
    strikes: dict = defaultdict(list)  # touche → débuts de ses notes, dans l'ordre
    for event in sorted(events, key=lambda e: e.start):
        strikes[event.midi].append(event.start)
    for event in events:
        i = bisect_right(begins, event.end_q) - 1
        if i < 0 or not pedal[i][0] < event.end_q < pedal[i][1]:
            continue
        ring = seconds(pedal[i][1])
        again = bisect_right(strikes[event.midi], event.start)
        if again < len(strikes[event.midi]):  # même corde refrappée : le nouveau son remplace l'ancien
            ring = min(ring, strikes[event.midi][again])
        event.ring = max(event.end, ring)
