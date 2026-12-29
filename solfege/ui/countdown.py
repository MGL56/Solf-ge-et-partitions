"""Compte à rebours « 3, 2, 1, Go ! » affiché en très gros par-dessus la musique."""
from kivy.animation import Animation
from kivy.graphics import Color, Ellipse
from kivy.metrics import dp
from kivy.properties import NumericProperty
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label

from . import theme

GO = -1


class Countdown(Label):
    """``number`` : chiffre affiché ; ``GO`` = « Go ! », 0 = caché. Laisse passer les touchers."""

    number = NumericProperty(0)

    def __init__(self, **kw):
        super().__init__(bold=True, color=theme.ON_ACCENT, opacity=0,
                         pos_hint={"center_x": 0.5, "center_y": 0.5}, **kw)
        self.bind(pos=self._draw, size=self._draw)

    def _draw(self, *_):
        side = min(dp(190), self.width, self.height)
        self.font_size = side * (0.4 if self.number == GO else 0.68)
        self.canvas.before.clear()
        with self.canvas.before:
            Color(*theme.ACCENT[:3], 0.88)
            Ellipse(pos=(self.center_x - side / 2, self.center_y - side / 2), size=(side, side))

    def on_number(self, _w, number):
        Animation.cancel_all(self, "opacity")
        if not number:
            self.opacity = 0
            return
        self.text = "Go !" if number == GO else str(number)
        self._draw()
        self.opacity = 1
        if number == GO:  # la première note se joue maintenant : vite effacé
            Animation(opacity=0, d=0.6, t="in_quad").start(self)
            return
        # S'efface un peu avant le chiffre suivant : chaque temps se voit.
        Animation(opacity=0.55, d=0.45, t="in_quad").start(self)

    def go(self):
        """Fin du compte : « Go ! » sur la première note. Sans effet s'il est déjà fini."""
        if self.number > 0:
            self.number = GO


def with_countdown(widget, **kw):
    """``(boîte, compte à rebours)`` : ``widget`` et le chiffre superposé."""
    box = FloatLayout(**kw)
    widget.size_hint = (1, 1)
    widget.pos_hint = {"x": 0, "y": 0}
    countdown = Countdown()
    box.add_widget(widget)
    box.add_widget(countdown)
    return box, countdown
