"""Correspondance entre le temps d'un fichier audio rendu par MuseScore et la
chronologie de la partition (pour placer le curseur).

MuseScore exporte (``mscore -o x.mpos``) l'instant de début de chaque mesure
dans l'ordre de lecture, reprises déroulées. On en tire une fonction affine
par morceaux, mesure par mesure, dans les deux sens.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from bisect import bisect_right

from .playback import Timeline


def parse_mpos(data: bytes) -> list[tuple[int, float]]:
    """[(index de mesure, secondes)] dans l'ordre de lecture."""
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        return []
    out = []
    for event in root.iter("event"):
        try:
            out.append((int(event.get("elid")), float(event.get("position")) / 1000.0))
        except (TypeError, ValueError):
            continue
    return out


class AudioSync:
    def __init__(self, timeline: Timeline, events: list[tuple[int, float]], audio_length: float):
        self.audio_length = audio_length
        order = timeline.order
        starts = timeline.occurrence_start + [timeline.duration]
        # Chaque mesure de l'audio est appariée à une occurrence de la chronologie :
        # la même si les ordres coïncident, sinon la prochaine de même numéro.
        pairs: list[tuple[float, float]] = [(0.0, 0.0)]
        occ = 0
        for j, (m, seconds) in enumerate(events):
            while occ < len(order) and order[occ] != m:
                occ += 1
            if occ >= len(order):
                break
            audio_end = events[j + 1][1] if j + 1 < len(events) else None
            pairs.append((starts[occ], seconds))
            if audio_end is not None:
                pairs.append((starts[occ + 1], audio_end))
            occ += 1
        # Points strictement croissants (fonction inversible). Une reprise que
        # MuseScore ne joue pas donne deux points au même instant audio : on garde
        # les deux, décalés d'un rien, et le curseur saute la reprise.
        self.score_points, self.audio_points = [], []
        for t, a in pairs:
            if self.score_points:
                if t <= self.score_points[-1] or a < self.audio_points[-1]:
                    continue
                a = max(a, self.audio_points[-1] + 1e-6)
            self.score_points.append(t)
            self.audio_points.append(a)
        # Fin de la partition ↔ fin de la musique, au rythme de la dernière mesure.
        last_score, last_audio = self.score_points[-1], self.audio_points[-1]
        if timeline.duration > last_score:
            if len(self.score_points) > 1:
                ratio = ((last_audio - self.audio_points[-2])
                         / (last_score - self.score_points[-2]))
            else:
                ratio = audio_length / timeline.duration if timeline.duration else 1.0
            end = last_audio + (timeline.duration - last_score) * ratio
            if audio_length > last_audio:
                end = min(end, audio_length)
            self.score_points.append(timeline.duration)
            self.audio_points.append(max(end, last_audio + 1e-6))

    @staticmethod
    def _interp(xs, ys, x):
        if x <= xs[0]:
            return ys[0]
        if x >= xs[-1]:
            return ys[-1]
        i = bisect_right(xs, x) - 1
        span = xs[i + 1] - xs[i]
        k = (x - xs[i]) / span if span else 0.0
        return ys[i] + k * (ys[i + 1] - ys[i])

    def to_audio(self, score_seconds: float) -> float:
        return self._interp(self.score_points, self.audio_points, score_seconds)

    def to_score(self, audio_seconds: float) -> float:
        return self._interp(self.audio_points, self.score_points, audio_seconds)

    @property
    def tempo_ratio(self) -> float:
        """Vitesse de l'audio par rapport au tempo écrit de la chronologie."""
        span = self.audio_points[-1] - self.audio_points[0]
        return (self.score_points[-1] - self.score_points[0]) / span if span else 1.0
