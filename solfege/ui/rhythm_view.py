"""Dessin de mesures rythmiques sur une portée d'une ligne (police Bravura).

Figures : ronde, blanche, noire, croches (ligaturées par deux, sinon avec un crochet),
notes pointées, pause, demi-pause, soupir, demi-soupir. Chaque note peut être colorée
(juste / ratée) et un curseur suit la pulsation.
"""
from fractions import Fraction

from kivy.clock import Clock
from kivy.graphics import Color, Ellipse, Rectangle
from kivy.metrics import dp
from kivy.properties import (
    BooleanProperty, DictProperty, ListProperty, NumericProperty, ObjectProperty,
)
from kivy.uix.widget import Widget

from ..core.rhythm import BEATS_PER_MEASURE
from . import theme
from .staff import glyph

HEAD = {4: "\uE0A2", 2: "\uE0A3", 1: "\uE0A4", Fraction(1, 2): "\uE0A4"}
REST = {4: "\uE4E3", 2: "\uE4E4", 1: "\uE4E5", Fraction(1, 2): "\uE4E6"}
FLAG_8TH_UP = "\uE240"
TIME_DIGIT = 0xE080  # chiffres du chiffrage : 0 à 9
NOTEHEAD_WIDTH = 1.18
STEM = 0.12
STEM_ANCHOR_Y = 0.168
STEM_LENGTH = 3.5
BEAM = 0.5
LINE = 0.13


class RhythmView(Widget):
    measures = ListProperty([])  # [[Figure, …], …]
    colors = DictProperty({})  # (mesure, index) → couleur
    beats = NumericProperty(BEATS_PER_MEASURE)  # noires par mesure
    signature = BooleanProperty(True)  # affiche le chiffrage
    cursor = ObjectProperty(None, allownone=True)  # en noires depuis le début de la 1re mesure

    def __init__(self, **kw):
        super().__init__(**kw)
        self._trigger = Clock.create_trigger(self.redraw, -1)
        self.bind(pos=self._trigger, size=self._trigger, measures=self._trigger,
                  colors=self._trigger, cursor=self._trigger, beats=self._trigger,
                  signature=self._trigger)

    # ------------------------------------------------------------ mise en page
    @property
    def space(self) -> float:
        return max(1.0, min(self.height / 9, dp(16)))

    def _layout(self):
        s = self.space
        left = self.x + 3.4 * s  # chiffrage
        right = self.right - 1.2 * s
        n = max(1, len(self.measures))
        return left, (right - left) / n

    def beat_x(self, beat: float) -> float:
        """Abscisse d'une position (en noires depuis le début de la 1re mesure)."""
        s = self.space
        left, width = self._layout()
        m = min(int(beat // self.beats), max(0, len(self.measures) - 1))
        inner = width - 2.6 * s
        return left + m * width + 1.2 * s + (beat - m * self.beats) / self.beats * inner

    # ----------------------------------------------------------------- dessin
    def redraw(self, *_):
        self.canvas.clear()
        if not self.measures:
            return
        s = self.space
        y = self.center_y + s
        left, width = self._layout()
        with self.canvas:
            Color(*theme.INK)
            Rectangle(pos=(self.x + 0.4 * s, y - LINE * s / 2), size=(self.right - self.x - 0.8 * s, LINE * s))
            for dy, digit in ((1, int(self.beats)), (-1, 4)) if self.signature else ():
                tex, base = glyph(chr(TIME_DIGIT + digit), 4 * s)
                Rectangle(texture=tex, pos=(self.x + 1.2 * s, y + dy * s - base), size=tex.size)
            for m in range(len(self.measures) + 1):
                bx = left + m * width - (0 if m < len(self.measures) else 0.3 * s)
                w = (0.16 if m < len(self.measures) else 0.5) * s
                Rectangle(pos=(bx - w / 2, y - 2 * s), size=(w, 4 * s))

            if self.cursor is not None and self.cursor >= 0:
                cx = self.beat_x(self.cursor)
                Color(*theme.with_alpha(theme.ACCENT, 0.12))
                Rectangle(pos=(cx - 0.6 * s, y - 3 * s), size=(1.2 * s + NOTEHEAD_WIDTH * s, 7.5 * s))
                Color(*theme.with_alpha(theme.ACCENT, 0.7))
                Rectangle(pos=(cx + NOTEHEAD_WIDTH * s / 2 - dp(1), y - 3 * s), size=(dp(2), 7.5 * s))

            for m, measure in enumerate(self.measures):
                self._draw_measure(m, measure, y)

    def _draw_measure(self, m, measure, y):
        s = self.space
        pos = Fraction(0)
        stems = {}
        for i, f in enumerate(measure):
            x = self.beat_x(m * self.beats + float(pos))
            Color(*self.colors.get((m, i), theme.INK))
            if f.rest:
                tex, base = glyph(REST[f.base], 4 * s)
                Rectangle(texture=tex, pos=(x, y - base), size=tex.size)
            else:
                tex, base = glyph(HEAD[f.base], 4 * s)
                Rectangle(texture=tex, pos=(x, y - base), size=tex.size)
                if f.base < 4:  # hampe vers le haut
                    sx = x + (NOTEHEAD_WIDTH - STEM) * s
                    top = y + STEM_LENGTH * s
                    Rectangle(pos=(sx, y + STEM_ANCHOR_Y * s), size=(STEM * s, top - y - STEM_ANCHOR_Y * s))
                    stems[i] = (sx, top, pos)
                if f.dotted:
                    r = 0.2 * s
                    Ellipse(pos=(x + (NOTEHEAD_WIDTH + 0.3) * s, y + 0.25 * s), size=(2 * r, 2 * r))
            pos += f.duration
        # Croches : ligature par deux sur un même temps, sinon crochet.
        done = set()
        for i, f in enumerate(measure):
            if f.rest or f.base != Fraction(1, 2) or i in done:
                continue
            nxt = measure[i + 1] if i + 1 < len(measure) else None
            sx, top, start = stems[i]
            Color(*self.colors.get((m, i), theme.INK))
            if (nxt is not None and not nxt.rest and nxt.base == Fraction(1, 2)
                    and start.denominator == 1):
                ex, _, _ = stems[i + 1]
                Rectangle(pos=(sx, top - BEAM * s), size=(ex - sx + STEM * s, BEAM * s))
                done.add(i + 1)
            else:
                tex, base = glyph(FLAG_8TH_UP, 4 * s)
                Rectangle(texture=tex, pos=(sx, top - base), size=tex.size)
