"""Chronologie de lecture d'une partition : reprises, tempo, notes liées.

Le résultat ne dépend pas de Kivy : une liste d'événements datés en
secondes (au tempo écrit). Le curseur s'y place, et ``AudioSync`` la met en
correspondance avec l'audio rendu par MuseScore.
"""
from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Optional

from . import pedal as damper
from .dynamics import volumes
from .musicxml import Score

DEFAULT_TEMPO = 90.0  # noires par minute quand la partition n'indique rien
MAX_EXPANSION = 8  # garde-fou contre des reprises incohérentes (OMR)


def measure_order(score: Score) -> list[int]:
    """Ordre de lecture des mesures, reprises et cases de 1re/2e fois déroulées.

    D.C., D.S. et coda ne sont pas pris en compte.
    """
    ref = max(score.parts, key=lambda p: len(p.measures))
    measures = ref.measures
    n = len(measures)
    order: list[int] = []
    i = 0
    section_start = 0
    pass_no = 1
    done: dict[int, int] = {}
    jumped = False
    while i < n and len(order) < n * MAX_EXPANSION:
        m = measures[i]
        if m.repeat_forward and not jumped:
            section_start = i
            pass_no = 1
        jumped = False
        if m.endings and pass_no not in m.endings:
            i += 1
            continue
        order.append(i)
        if m.repeat_backward:
            count = done.get(i, 0)
            if count < m.repeat_times - 1:
                done[i] = count + 1
                pass_no += 1
                i = section_start
                jumped = True
                continue
            done[i] = 0
            section_start = i + 1
            if not m.endings:
                pass_no = 1
        elif m.ending_stop and m.endings and max(m.endings) == pass_no:
            # Dernière case terminée : la suite repart en 1re fois.
            pass_no = 1
            section_start = i + 1
        i += 1
    return order


@dataclass
class NoteEvent:
    start: float  # secondes (tempo écrit)
    end: float
    midi: int
    note_id: int
    occurrence: int  # rang de la mesure dans l'ordre de lecture
    end_q: Fraction = field(default=Fraction(0), repr=False)
    volume: float = 1.0  # nuances et accents ; 1 = son d'origine
    ring: Optional[float] = None  # fin du son si la pédale le prolonge après ``end``


@dataclass
class Slice:
    """Instant où au moins une note commence : sert au curseur."""

    time: float
    occurrence: int
    measure: int
    onset: Fraction


@dataclass
class Timeline:
    events: list = field(default_factory=list)  # triés par début
    slices: list = field(default_factory=list)
    order: list = field(default_factory=list)  # index de mesure par occurrence
    occurrence_start: list = field(default_factory=list)  # secondes
    duration: float = 0.0
    base_tempo: float = DEFAULT_TEMPO
    _starts: list = field(default_factory=list, repr=False)
    _slice_times: list = field(default_factory=list, repr=False)
    _longest: float = 0.0

    def index(self):
        """À appeler après avoir rempli ``events`` et ``slices``."""
        self._starts = [e.start for e in self.events]
        self._slice_times = [s.time for s in self.slices]
        self._longest = max((e.end - e.start for e in self.events), default=0.0)

    def slice_at(self, t: float) -> Optional[Slice]:
        if not self.slices:
            return None
        i = bisect_right(self._slice_times, t + 1e-6) - 1
        return self.slices[max(0, i)]

    def sounding(self, t: float) -> set:
        """Identifiants des notes qui sonnent à l'instant ``t``."""
        out = set()
        i = bisect_right(self._starts, t + 1e-6) - 1
        while i >= 0 and self.events[i].start >= t - self._longest - 1e-6:
            if self.events[i].end > t:
                out.add(self.events[i].note_id)
            i -= 1
        return out

    def time_of(self, measure: int, onset: Fraction = Fraction(0)) -> float:
        """Premier passage dans la mesure ``measure`` (à la position ``onset``)."""
        for s in self.slices:
            if s.measure == measure and s.onset >= onset:
                return s.time
        for occ, m in enumerate(self.order):
            if m == measure:
                return self.occurrence_start[occ]
        return 0.0

    def nearest(self, measure: int, onset: Fraction, t: float) -> Optional[Slice]:
        """Passage à la position ``onset`` de ``measure`` le plus proche de l'instant ``t`` : dans
        une reprise, on reste dans le tour en cours."""
        return min((s for s in self.slices if s.measure == measure and s.onset == onset),
                   key=lambda s: abs(s.time - t), default=None)


class _TempoMap:
    """Convertit une position (noires depuis le début) en secondes."""

    def __init__(self, changes: list[tuple[Fraction, float]], base: float):
        self.points: list[tuple[Fraction, float, float]] = [(Fraction(0), 0.0, base)]
        for q, bpm in sorted(changes):
            if bpm <= 0:
                continue
            q0, t0, bpm0 = self.points[-1]
            t = t0 + float(q - q0) * 60.0 / bpm0
            if q == q0:
                self.points[-1] = (q0, t0, bpm)
            else:
                self.points.append((q, t, bpm))

    def seconds(self, q: Fraction) -> float:
        lo = 0
        for i, (pq, _t, _b) in enumerate(self.points):
            if pq <= q:
                lo = i
            else:
                break
        pq, pt, bpm = self.points[lo]
        return pt + float(q - pq) * 60.0 / bpm


def build_timeline(score: Score, pedal: bool = False) -> Timeline:
    """``pedal`` : les notes résonnent avec la pédale, écrite ou devinée."""
    order = measure_order(score)
    lengths = [score.measure_length(i) for i in range(score.measure_count)]
    starts_q: list[Fraction] = []
    q = Fraction(0)
    for m in order:
        starts_q.append(q)
        q += lengths[m]
    total_q = q

    tempo_changes = []
    for occ, m in enumerate(order):
        for part in score.parts:
            if m < len(part.measures):
                for offset, bpm in part.measures[m].tempos:
                    tempo_changes.append((starts_q[occ] + offset, bpm))
    base = next((bpm for q0, bpm in sorted(tempo_changes) if q0 == 0), None)
    if base is None:
        base = min(tempo_changes)[1] if tempo_changes else DEFAULT_TEMPO
    tmap = _TempoMap(tempo_changes, base)

    timeline = Timeline(order=order, base_tempo=base)
    timeline.occurrence_start = [tmap.seconds(s) for s in starts_q]
    timeline.duration = tmap.seconds(total_q)

    # Notes liées : la note qui commence la liaison sonne jusqu'à la fin de la dernière.
    volume = volumes(score)
    by_key: dict = {}
    slice_keys = set()
    for occ, m in enumerate(order):
        for part_index, part in enumerate(score.parts):
            if m >= len(part.measures):
                continue
            for note in part.measures[m].notes:
                begin_q = starts_q[occ] + note.onset
                end_q = begin_q + note.duration
                slice_keys.add((occ, note.onset))
                if note.rest or note.midi is None:
                    continue
                key = (part_index, note.staff, note.midi)
                if note.tie_stop and key in by_key:
                    event = by_key[key]
                    if event.end_q == begin_q:
                        event.end_q = end_q
                        if not note.tie_start:
                            del by_key[key]
                        continue
                event = NoteEvent(start=tmap.seconds(begin_q), end=0.0, midi=note.midi,
                                  note_id=note.id, occurrence=occ, end_q=end_q,
                                  volume=volume.get(note.id, 1.0))
                timeline.events.append(event)
                if note.tie_start:
                    by_key[key] = event
                else:
                    by_key.pop(key, None)
    for event in timeline.events:
        event.end = tmap.seconds(event.end_q)
    if pedal and order:
        damper.hold(timeline.events, damper.spans(score, order, starts_q), tmap.seconds)
    timeline.events.sort(key=lambda e: (e.start, e.midi))
    timeline.slices = sorted(
        (Slice(time=tmap.seconds(starts_q[occ] + onset), occurrence=occ,
               measure=order[occ], onset=onset)
         for occ, onset in slice_keys),
        key=lambda s: s.time,
    )
    timeline.index()
    return timeline
