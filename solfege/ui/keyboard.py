"""Clavier de piano servant à répondre (touches blanches = notes).

Par défaut une octave (Do à Si) : seule la lettre compte. En lecture « hauteur exacte »,
le clavier couvre toute l'étendue de l'exercice (``first_step`` et ``white_count``) et la
touche appuyée donne la hauteur précise ; les Do portent leur numéro d'octave.
"""
from kivy.clock import Clock
from kivy.core.text import Label as CoreLabel
from kivy.graphics import Color, Rectangle, RoundedRectangle
from kivy.metrics import dp
from kivy.properties import BooleanProperty, DictProperty, ListProperty, NumericProperty
from kivy.uix.widget import Widget

from ..core.notes import NAMINGS
from . import theme

BLACK_AFTER = (0, 1, 3, 4, 5)  # do#, ré#, fa#, sol#, la#
MIDDLE_C = 28  # Do4


class PianoKeyboard(Widget):
    labels = ListProperty(list(NAMINGS["latin"]))  # l'écran met celles de la notation choisie
    show_labels = BooleanProperty(True)
    enabled = BooleanProperty(True)
    chromatic = BooleanProperty(False)  # touches noires actives (sinon : la blanche dessous)
    first_step = NumericProperty(28)  # degré de la 1re touche blanche (Do4)
    white_count = NumericProperty(7)
    _flash = DictProperty({})  # (degré, altération) → couleur

    __events__ = ("on_key",)

    def __init__(self, **kw):
        super().__init__(**kw)
        self._trigger = Clock.create_trigger(self._draw, -1)
        self.bind(pos=self._trigger, size=self._trigger, labels=self._trigger,
                  show_labels=self._trigger, _flash=self._trigger, enabled=self._trigger,
                  first_step=self._trigger, white_count=self._trigger, chromatic=self._trigger)
        self._label_cache = {}

    def on_key(self, step, alter):
        """``step`` : degré de la touche blanche (``step % 7`` = lettre) ; ``alter`` = 1 pour
        la touche noire qui la suit (dièse)."""

    @property
    def multi_octave(self):
        return self.white_count > 7

    def set_range(self, low_step, high_step):
        self.first_step = low_step
        self.white_count = high_step - low_step + 1

    # ------------------------------------------------------------ géométrie
    def _key_width(self):
        return self.width / self.white_count

    def _black_rects(self):
        """``(degré de la blanche dessous, x, y, largeur, hauteur)`` de chaque touche noire."""
        kw = self._key_width()
        bw, bh = kw * 0.58, self.height * 0.6
        for i in range(self.white_count - 1):
            step = self.first_step + i
            if step % 7 in BLACK_AFTER:
                yield (step, self.x + kw * (i + 1) - bw / 2, self.top - bh, bw, bh)

    def flash(self, key, color, duration=0.28):
        """``key`` : ``(degré, altération)`` de la touche."""
        flashes = dict(self._flash)
        flashes[key] = color
        self._flash = flashes

        def clear(*_):
            f = dict(self._flash)
            if f.get(key) == color:
                f.pop(key)
            self._flash = f

        Clock.schedule_once(clear, duration)

    # ---------------------------------------------------------------- dessin
    def _label(self, text):
        # Touches étroites (plusieurs octaves) : le texte peut occuper presque toute la largeur.
        ratio = 0.32 if not self.multi_octave else 0.72 / max(1.6, 0.55 * len(text))
        size = int(min(dp(17), self._key_width() * ratio))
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
            Color(*theme.KEY)
            RoundedRectangle(pos=(self.x, self.y), size=self.size, radius=[dp(4), dp(4), dp(10), dp(10)])
            for i in range(self.white_count):
                step = self.first_step + i
                x = self.x + i * kw + gap / 2
                color = self._flash.get((step, 0), theme.WHITE if self.enabled else (0.93, 0.93, 0.93, 1))
                Color(*color)
                RoundedRectangle(pos=(x, self.y + gap), size=(kw - gap, self.height - gap),
                                 radius=[0, 0, r, r])
                text = self._key_text(step)
                if text:
                    tex = self._label(text)
                    flashed = (step, 0) in self._flash
                    Color(*(theme.ON_ACCENT if flashed else theme.KEY_LABEL))
                    Rectangle(texture=tex, pos=(x + (kw - gap - tex.width) / 2, self.y + dp(12)),
                              size=tex.size)
            for step, bx, by, bw, bh in self._black_rects():
                Color(*self._flash.get((step, 1), theme.KEY))
                RoundedRectangle(pos=(bx, by), size=(bw, bh), radius=[0, 0, dp(5), dp(5)])
                Color(1, 1, 1, 0.12)
                Rectangle(pos=(bx + bw * 0.15, by + dp(6)), size=(bw * 0.7, dp(3)))
            # liseré supérieur (feutre)
            Color(*theme.with_alpha(theme.BAD, 0.85))
            Rectangle(pos=(self.x, self.top - dp(3)), size=(self.width, dp(3)))

    def _key_text(self, step):
        """Une octave : toutes les lettres. Plusieurs : les Do avec leur octave (repères),
        les autres touches seulement si les noms sont affichés."""
        letter = step % 7
        if not self.multi_octave:
            return self.labels[letter] if self.show_labels and self.labels else ""
        if not self.show_labels:  # sans aide : seul le do central est repéré, d'un point
            return "\u2022" if step == MIDDLE_C else ""
        if letter == 0:
            return f"{self.labels[0]}{step // 7}"
        return self.labels[letter] if self._key_width() > dp(30) else ""

    # ---------------------------------------------------------------- toucher
    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return super().on_touch_down(touch)
        if not self.enabled:
            return True
        if self.chromatic:
            for step, bx, by, bw, bh in self._black_rects():
                if bx <= touch.x <= bx + bw and touch.y >= by:
                    self.dispatch("on_key", step, 1)
                    return True
        # Sans altérations, un appui sur une touche noire compte pour la touche blanche
        # sous le doigt (sinon le haut du clavier, entre deux touches, ne répondait pas).
        index = min(self.white_count - 1, max(0, int((touch.x - self.x) / self._key_width())))
        self.dispatch("on_key", self.first_step + index, 0)
        return True


class PianoOverview(Widget):
    """Piano entier en miniature : la partie que montre le clavier y est encadrée. Toucher ou
    glisser la déplace, d'octave en octave."""

    LOW, HIGH = 5, 56  # la0 … do8
    first_step = NumericProperty(28)
    white_count = NumericProperty(8)

    __events__ = ("on_move",)

    def __init__(self, **kw):
        super().__init__(**kw)
        self._trigger = Clock.create_trigger(self._draw, -1)
        self.bind(pos=self._trigger, size=self._trigger, first_step=self._trigger,
                  white_count=self._trigger)

    def on_move(self, first_step):
        """``first_step`` : do à placer à gauche du clavier."""

    def _draw(self, *_):
        self.canvas.clear()
        kw = self.width / (self.HIGH - self.LOW + 1)
        shown = range(int(self.first_step), int(self.first_step + self.white_count))
        frame = dp(2.5)
        y, h = self.y + frame, self.height - 2 * frame
        left = self.x + (shown[0] - self.LOW) * kw
        with self.canvas:
            Color(*theme.ACCENT)
            RoundedRectangle(pos=(left - frame, self.y), radius=[dp(4)],
                             size=(kw * len(shown) + 2 * frame, self.height))
            for step in range(self.LOW, self.HIGH + 1):
                Color(*(theme.WHITE if step in shown else theme.GREY_SOFT))
                Rectangle(pos=(self.x + (step - self.LOW) * kw + 0.5, y), size=(kw - 1, h))
            for step in range(self.LOW, self.HIGH):
                if step % 7 in BLACK_AFTER:
                    Color(*(theme.KEY if step in shown and step + 1 in shown else theme.FAINT))
                    Rectangle(pos=(self.x + (step - self.LOW + 0.7) * kw, y + h * 0.42),
                              size=(kw * 0.6, h * 0.58))

    def _move(self, touch):
        step = self.LOW + (touch.x - self.x) / self.width * (self.HIGH - self.LOW + 1)
        first = 7 * round((step - self.white_count / 2) / 7)
        first = max(7, min(self.HIGH + 1 - self.white_count, first))
        if first != self.first_step:
            self.dispatch("on_move", first)

    def on_touch_down(self, touch):
        if self.disabled or not self.collide_point(*touch.pos):
            return super().on_touch_down(touch)
        touch.grab(self)
        self._move(touch)
        return True

    def on_touch_move(self, touch):
        if touch.grab_current is not self:
            return super().on_touch_move(touch)
        self._move(touch)
        return True

    def on_touch_up(self, touch):
        if touch.grab_current is not self:
            return super().on_touch_up(touch)
        touch.ungrab(self)
        return True
