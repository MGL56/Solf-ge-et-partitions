"""Clavier de piano d'une octave servant à répondre (touches blanches = notes)."""
from kivy.clock import Clock
from kivy.core.text import Label as CoreLabel
from kivy.logger import Logger
from kivy.graphics import Color, Rectangle, RoundedRectangle
from kivy.metrics import dp
from kivy.properties import BooleanProperty, DictProperty, ListProperty
from kivy.uix.widget import Widget

from . import theme

BLACK_AFTER = (0, 1, 3, 4, 5)  # do#, ré#, fa#, sol#, la#


class PianoKeyboard(Widget):
    labels = ListProperty(["Do", "Ré", "Mi", "Fa", "Sol", "La", "Si"])
    show_labels = BooleanProperty(True)
    enabled = BooleanProperty(True)
    _flash = DictProperty({})  # index → couleur

    __events__ = ("on_key",)

    def __init__(self, **kw):
        super().__init__(**kw)
        self._trigger = Clock.create_trigger(self._draw, -1)
        self.bind(pos=self._trigger, size=self._trigger, labels=self._trigger,
                  show_labels=self._trigger, _flash=self._trigger, enabled=self._trigger)
        self._label_cache = {}

    def on_key(self, letter):
        pass

    # ------------------------------------------------------------ géométrie
    def _key_width(self):
        return self.width / 7

    def _black_rects(self):
        kw = self._key_width()
        bw, bh = kw * 0.58, self.height * 0.6
        for i in BLACK_AFTER:
            yield (self.x + kw * (i + 1) - bw / 2, self.top - bh, bw, bh)

    def flash(self, letter, color, duration=0.28):
        flashes = dict(self._flash)
        flashes[letter] = color
        self._flash = flashes

        def clear(*_):
            f = dict(self._flash)
            if f.get(letter) == color:
                f.pop(letter)
            self._flash = f

        Clock.schedule_once(clear, duration)

    # ---------------------------------------------------------------- dessin
    def _label(self, text):
        size = int(min(dp(17), self._key_width() * 0.32))
        key = (text, size)
        if key not in self._label_cache:
            cl = CoreLabel(text=text, font_size=size, bold=True)
            cl.refresh()
            self._label_cache[key] = cl.texture
        return self._label_cache[key]

    def _draw(self, *_):
        self.canvas.clear()
        kw = self._key_width()
        gap = dp(2.5)
        r = dp(7)
        with self.canvas:
            Color(*theme.INK)
            RoundedRectangle(pos=(self.x, self.y), size=self.size, radius=[dp(4), dp(4), dp(10), dp(10)])
            for i in range(7):
                x = self.x + i * kw + gap / 2
                color = self._flash.get(i, theme.WHITE if self.enabled else (0.93, 0.93, 0.93, 1))
                Color(*color)
                RoundedRectangle(pos=(x, self.y + gap), size=(kw - gap, self.height - gap),
                                 radius=[0, 0, r, r])
                if self.show_labels and self.labels:
                    tex = self._label(self.labels[i])
                    flashed = i in self._flash
                    Color(*(theme.WHITE if flashed else theme.MUTED))
                    Rectangle(texture=tex, pos=(x + (kw - gap - tex.width) / 2, self.y + dp(12)),
                              size=tex.size)
            for bx, by, bw, bh in self._black_rects():
                Color(*theme.INK)
                RoundedRectangle(pos=(bx, by), size=(bw, bh), radius=[0, 0, dp(5), dp(5)])
                Color(1, 1, 1, 0.12)
                Rectangle(pos=(bx + bw * 0.15, by + dp(6)), size=(bw * 0.7, dp(3)))
            # liseré supérieur (feutre)
            Color(*theme.with_alpha(theme.BAD, 0.85))
            Rectangle(pos=(self.x, self.top - dp(3)), size=(self.width, dp(3)))

    # ---------------------------------------------------------------- toucher
    def on_touch_down(self, touch):
        # DIAGNOSTIC temporaire (appuis perdus sur téléphone) : adb logcat -s python
        Logger.info(f"Clavier: down {touch.device} id={touch.uid} pos={tuple(round(v) for v in touch.pos)} "
                    f"widget={tuple(round(v) for v in self.pos)}+{tuple(round(v) for v in self.size)} "
                    f"collide={self.collide_point(*touch.pos)} enabled={self.enabled}")
        if not self.collide_point(*touch.pos):
            return super().on_touch_down(touch)
        if not self.enabled:
            return True
        # Pas d'altérations dans cet exercice : un appui sur une touche noire
        # compte pour la touche blanche sous le doigt (sinon le haut du
        # clavier, entre deux touches, ne répondait pas).
        letter = min(6, max(0, int((touch.x - self.x) / self._key_width())))
        self.dispatch("on_key", letter)
        return True
