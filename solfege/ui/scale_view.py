"""Clavier montrant les doigtés : un chiffre par touche à jouer, la note courante en couleur."""
from kivy.core.text import Label as CoreLabel
from kivy.graphics import Color, Ellipse, Rectangle, RoundedRectangle
from kivy.metrics import dp
from kivy.properties import DictProperty, ObjectProperty

from . import theme
from .keyboard import MIDDLE_C, PianoKeyboard


class FingerKeyboard(PianoKeyboard):
    fingers = DictProperty({})  # (degré, altération) → doigt
    current = ObjectProperty(None, allownone=True)

    def __init__(self, **kw):
        super().__init__(**kw)
        self.bind(fingers=self._trigger, current=self._trigger)

    def show(self, fingers):
        """Cadre le clavier sur les touches de ``fingers``, bordé de touches blanches."""
        steps = [s for s, _ in fingers]
        self.set_range(min(steps), max(s + black for s, black in fingers))
        self.fingers = fingers

    def on_touch_down(self, touch):
        return False  # clavier d'affichage : le doigt fait défiler la page

    def _digit(self, key, cx, cy, radius):
        on = key == self.current
        Color(*(theme.ON_ACCENT if on else theme.ACCENT_SOFT))
        Ellipse(pos=(cx - radius, cy - radius), size=(2 * radius, 2 * radius))
        cache_key = (self.fingers[key], round(radius))
        if cache_key not in self._label_cache:
            cl = CoreLabel(text=str(self.fingers[key]), font_size=max(8, int(radius * 1.45)), bold=True)
            cl.refresh()
            self._label_cache[cache_key] = cl.texture
        tex = self._label_cache[cache_key]
        Color(*theme.ACCENT)
        Rectangle(texture=tex, pos=(cx - tex.width / 2, cy - tex.height / 2), size=tex.size)

    def _draw(self, *_):
        self.canvas.clear()
        kw, gap = self._key_width(), dp(2)
        radius = min(dp(12), kw * 0.4)
        with self.canvas:
            Color(*theme.KEY)
            RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(4)] * 2 + [dp(8)] * 2)
            for i in range(self.white_count):
                step = self.first_step + i
                x = self.x + i * kw
                Color(*(theme.ACCENT if (step, 0) == self.current else theme.WHITE))
                RoundedRectangle(pos=(x + gap / 2, self.y + gap), size=(kw - gap, self.height - gap),
                                 radius=[0, 0, dp(5), dp(5)])
                if (step, 0) in self.fingers:
                    self._digit((step, 0), x + kw / 2, self.y + gap + radius + dp(5), radius)
                elif step == MIDDLE_C:
                    Color(*theme.FAINT)
                    Ellipse(pos=(x + kw / 2 - dp(2), self.y + dp(10)), size=(dp(4), dp(4)))
            for step, bx, by, bw, bh in self._black_rects():
                Color(*(theme.ACCENT if (step, 1) == self.current else theme.KEY))
                RoundedRectangle(pos=(bx, by), size=(bw, bh), radius=[0, 0, dp(4), dp(4)])
                if (step, 1) in self.fingers:
                    r = min(radius, bw * 0.46)
                    self._digit((step, 1), bx + bw / 2, by + r + dp(4), r)
