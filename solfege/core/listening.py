"""Jeu au piano comparé à la partition : bonne note, au bon moment.

Les positions sont en noires depuis le début de l'extrait, comme ``PassageClock``.
"""
from __future__ import annotations

from bisect import bisect_left, bisect_right
from dataclasses import dataclass, field
from statistics import median
from typing import Optional

from .i18n import tr, trn
from .musicxml import Score

GOOD, EARLY, LATE, MISSED = "good", "early", "late", "missed"
DEFAULT_DELAY = 0.05  # s : retard du clic et de l'image, avant toute mesure
MIN_MEASURED = 8  # notes nécessaires pour ajuster ce retard


def rhythm_tolerance(beat_s: float) -> float:
    """Écart accepté (s) entre la note jouée et la note écrite."""
    return min(0.18, 0.3 * beat_s)


def match_window(beat_s: float) -> float:
    """Écart (s) jusqu'auquel une bonne note est reconnue, mais hors rythme."""
    return max(rhythm_tolerance(beat_s), min(0.5, 0.5 * beat_s))


@dataclass
class ExpectedNote:
    q: float
    midi: int
    ids: list = field(default_factory=list)  # têtes à colorer (notes liées, unisson)
    result: Optional[str] = None


class PlayJudge:
    def __init__(self, score: Score, starts: list, order: Optional[list[int]] = None,
                 first: float = 0.0):
        """``starts`` : position du début de chaque mesure jouée ; ``order`` : ces mesures, si des
        reprises changent l'ordre écrit (voir ``PassageClock``). ``first`` : position d'où l'on
        part ; rien n'est attendu avant."""
        self._first = first
        self.notes: list[ExpectedNote] = []
        self.optional: list[tuple[float, int]] = []  # ornements, notes tenues depuis avant
        self.offsets: list[float] = []  # écarts (s) des notes reconnues, retard non déduit
        self.heard = self.extra = 0
        self._judged = 0  # les notes d'avant ce rang ont toutes un résultat
        by_key, tied, measures = {}, {}, {}
        for n in score.notes():
            if not n.rest and n.midi is not None:
                measures.setdefault(n.measure, []).append(n)
        played = range(len(starts)) if order is None else order
        rows = sorted(((float(start + n.onset), n) for start, m in zip(starts, played)
                       for n in measures.get(m, ())), key=lambda r: r[0])
        for q, n in rows:
            tie = (n.staff, n.midi)
            if n.grace:
                self.optional.append((q, n.midi))
                continue
            if n.tie_stop:
                if tie in tied:
                    tied[tie].ids.append(n.id)
                else:
                    self.optional.append((q, n.midi))
                if not n.tie_start:
                    tied.pop(tie, None)
                continue
            note = by_key.get((q, n.midi))
            if note is None:
                note = by_key[(q, n.midi)] = ExpectedNote(q, n.midi)
                self.notes.append(note)
            note.ids.append(n.id)
            if n.tie_start:
                tied[tie] = note
        before = bisect_left([n.q for n in self.notes], first - 1e-6)
        self.optional += [(n.q, n.midi) for n in self.notes[:before]]
        del self.notes[:before]
        self._at = [n.q for n in self.notes]

    def hear(self, q: float, midi: int, bpm: float, delay: float = 0.0):
        """Note jouée à la position ``q`` ; ``delay`` (s) est déduit de son retard."""
        second = bpm / 60  # noires par seconde
        window = match_window(1 / second) * second
        q -= delay * second
        self.heard += 1
        free = [n for n in self.notes
                if n.result is None and n.midi == midi and abs(n.q - q) <= window]
        if not free:
            known = [(n.q, n.midi) for n in self.notes if n.result is None] + self.optional
            if q >= self._first - window and not any(m == midi and abs(at - q) <= window for at, m in known):
                self.extra += 1
            return
        note = min(free, key=lambda n: abs(n.q - q))
        gap = (q - note.q) / second
        self.offsets.append(gap + delay)
        if abs(gap) <= rhythm_tolerance(1 / second):
            note.result = GOOD
        else:
            note.result = LATE if gap > 0 else EARLY

    def advance(self, q: float, bpm: float, lag: float = 0.0):
        """Les notes passées sans avoir été entendues sont manquées. ``lag`` (s) : temps que
        met une note jouée à être signalée."""
        limit = q - (match_window(60 / bpm) + lag) * bpm / 60
        while self._judged < len(self.notes) and self._at[self._judged] < limit:
            note = self.notes[self._judged]
            if note.result is None:
                note.result = MISSED
            self._judged += 1

    def wanted(self, q: float, bpm: float, lag: float = 0.0) -> list[int]:
        """Notes à guetter autour de la position ``q``."""
        window = match_window(60 / bpm)
        first, last = q - (window + lag) * bpm / 60, q + window * bpm / 60
        near = self.notes[bisect_left(self._at, first):bisect_right(self._at, last)]
        return sorted({n.midi for n in near})

    def marks(self) -> dict[int, bool]:
        """Tête de note → juste ou non, pour les notes déjà jugées. À une reprise, le dernier
        passage l'emporte."""
        return {i: n.result == GOOD for n in self.notes if n.result for i in n.ids}

    def count(self, *results: str) -> int:
        return sum(1 for n in self.notes if n.result in results)

    def summary(self) -> str:
        """Bilan en une phrase."""
        good = self.count(GOOD)
        early, late, missed = (self.count(r) for r in (EARLY, LATE, MISSED))
        parts = [trn("{n} / {total} note juste", "{n} / {total} notes justes", good,
                     total=len(self.notes))]
        if early:
            parts.append(tr("{n} en avance", n=early))
        if late:
            parts.append(tr("{n} en retard", n=late))
        if missed:
            parts.append(trn("{n} non entendue", "{n} non entendues", missed))
        if self.extra:
            parts.append(tr("{n} en trop", n=self.extra))
        return " · ".join(parts)

    def next_delay(self, delay: float) -> float:
        """Retard (s) ajusté d'après ce passage : le clic et l'image arrivent toujours un peu
        tard, d'une durée propre au téléphone."""
        if len(self.offsets) < MIN_MEASURED:
            return delay
        return min(0.2, max(-0.05, (delay + median(self.offsets)) / 2))
