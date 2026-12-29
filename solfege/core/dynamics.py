"""Volume de chaque note d'une partition : nuances, soufflets et accents."""
from __future__ import annotations

from bisect import bisect_right
from fractions import Fraction
from typing import NamedTuple

from .musicxml import Part, Score

# Volumes dans l'ordre : un soufflet sans nuance d'arrivée monte ou descend d'un cran.
LEVELS = {"ppp": 0.25, "pp": 0.35, "p": 0.5, "mp": 0.65, "mf": 0.8, "f": 1.0, "ff": 1.25,
          "fff": 1.5}
STEPS = tuple(LEVELS.values())
ALIASES = {"pppp": "ppp", "ffff": "fff", "fp": "p", "sfp": "p"}
START = LEVELS["mf"]  # avant la première nuance
SUDDEN = {"sf", "sfz", "sffz", "fz", "rf", "rfz", "sfp", "fp"}  # appuient une seule note
ACCENTS = {"accent": 1.25, "strong-accent": 1.4}
SUDDEN_GAIN = 1.4
NEAR = Fraction(1)  # nuance d'arrivée d'un soufflet : une noire après sa fin au plus


class Span(NamedTuple):
    """Soufflet, d'un instant à l'autre, chacun donné par (mesure, position)."""

    kind: str  # crescendo / diminuendo
    staff: int
    start: tuple
    end: tuple


def spans(part: Part) -> list[Span]:
    """Soufflets d'une partie. Un début ou une fin sans son pendant est ignoré."""
    out, open_ = [], {}
    for m in part.measures:
        for at, staff, kind, number in sorted(m.wedges, key=lambda w: (w[0], w[2] != "stop")):
            key = (staff, number)
            if kind != "stop":
                open_[key] = (kind, (m.index, at))
            elif key in open_:
                kind, start = open_.pop(key)
                if start < (m.index, at):
                    out.append(Span(kind, staff, start, (m.index, at)))
    return sorted(out, key=lambda s: s.start)


def _next_step(level: float, direction: int) -> float:
    """Un cran de plus ou de moins sur l'échelle des nuances."""
    beyond = [v for v in STEPS if (v - level) * direction > 1e-6]
    return (min if direction > 0 else max)(beyond, default=level)


class _Curve:
    """Volume d'une portée au fil du morceau, par points reliés."""

    def __init__(self, part: Part, staff: int, starts: list):
        def when(point):
            return starts[point[0]] + point[1]

        marks: dict = {}  # instant → (portée, volume) ; la nuance de la portée l'emporte
        self.sudden = set()
        for m in part.measures:
            own = {at for at, st, _mark in m.dynamics if st == staff}
            for at, st, mark in m.dynamics:
                if st != staff and at in own:
                    continue
                name = ALIASES.get(mark, mark)
                if name in LEVELS:
                    marks[when((m.index, at))] = LEVELS[name]
                if mark in SUDDEN:
                    self.sudden.add(when((m.index, at)))
        wedges = [(when(s.start), when(s.end), 1 if s.kind == "crescendo" else -1)
                  for s in spans(part)]
        self.times, self.values = [Fraction(0)], [START]  # points ; volume constant après
        self.ramps = [None]  # (fin, volume d'arrivée) si un soufflet part de ce point
        events = [(t, 0, v) for t, v in marks.items()] + [(a, 1, (b, d)) for a, b, d in wedges]
        for t, what, value in sorted(events, key=lambda e: e[:2]):
            level = self.at(t)
            if what == 0:
                self._add(t, value, None)
                continue
            end, direction = value
            target = next((marks[k] for k in sorted(marks) if t < k <= end + NEAR), None)
            if target is None or (target - level) * direction <= 0:
                target = _next_step(level, direction)
            self._add(t, level, (end, target))

    def _add(self, t, value, ramp):
        self.times.append(t)
        self.values.append(value)
        self.ramps.append(ramp)

    def at(self, t) -> float:
        i = bisect_right(self.times, t) - 1
        value, ramp = self.values[i], self.ramps[i]
        if ramp is None:
            return value
        end, target = ramp
        if t >= end:
            return target
        return value + (target - value) * float((t - self.times[i]) / (end - self.times[i]))


def volumes(score: Score) -> dict[int, float]:
    """Volume (1 = son d'origine) des notes qui en changent, par identifiant. Une partition
    sans nuance ni accent n'en a aucune : elle sonne comme avant."""
    out: dict = {}
    for part in score.parts:
        marked = any(m.dynamics or m.wedges for m in part.measures)
        starts, now = [], Fraction(0)
        for m in part.measures:
            starts.append(now)
            now += m.length
        curves: dict[int, _Curve] = {}
        for m in part.measures:
            accents: dict = {}  # l'accent est écrit sur une note, et vaut pour tout l'accord
            for note in m.notes:
                chord = (note.staff, note.voice, note.onset)
                accents[chord] = max([accents.get(chord, 1.0)] + [
                    ACCENTS[a] for a in note.articulations if a in ACCENTS])
            for note in m.notes:
                if note.rest:
                    continue
                volume = 1.0
                if marked:
                    if note.staff not in curves:
                        curves[note.staff] = _Curve(part, note.staff, starts)
                    curve, t = curves[note.staff], starts[m.index] + note.onset
                    volume = curve.at(t)
                    if t in curve.sudden:
                        volume *= SUDDEN_GAIN
                volume *= accents[note.staff, note.voice, note.onset]
                if volume != 1.0:
                    out[note.id] = round(volume, 2)
    return out
