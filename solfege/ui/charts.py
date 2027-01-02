"""Graphiques simples (courbe, barres) dessinés au canvas Kivy.

Une seule série par graphique (pas de légende nécessaire), grille et axes
discrets, étiquette directe sur la dernière valeur, et une info-bulle au
toucher sur le point / la barre le plus proche.
"""
from kivy.clock import Clock
from kivy.core.text import Label as CoreLabel
from kivy.graphics import Color, Ellipse, Line, Mesh, Rectangle, RoundedRectangle
from kivy.metrics import dp
from kivy.properties import ListProperty, NumericProperty, ObjectProperty, StringProperty
from kivy.uix.widget import Widget

from ..core import trend
from ..core.i18n import tr
from . import theme


def _tex(text, size=11, bold=False):
    cl = CoreLabel(text=text, font_size=dp(size), bold=bold)
    cl.refresh()
    return cl.texture


class _Chart(Widget):
    # [(étiquette x, valeur ou None, libellé info-bulle), …]
    data = ListProperty([])
    fmt = ObjectProperty(lambda v: f"{v:.0f}")
    y_min = ObjectProperty(None, allownone=True)
    y_max = ObjectProperty(None, allownone=True)
    goal = ObjectProperty(None, allownone=True)
    goal_label = StringProperty("")
    color = ListProperty()
    empty_text = StringProperty("")
    selected = NumericProperty(-1)

    PAD_L, PAD_R, PAD_T, PAD_B = dp(40), dp(36), dp(14), dp(24)

    def __init__(self, **kw):
        kw.setdefault("color", list(theme.ACCENT))
        kw.setdefault("size_hint_y", None)
        kw.setdefault("height", dp(170))
        super().__init__(**kw)
        self._trigger = Clock.create_trigger(self._draw, -1)
        self.bind(pos=self._trigger, size=self._trigger, data=self._reset, selected=self._trigger)

    def _reset(self, *_):
        self.selected = -1
        self._trigger()

    def _plot_rect(self):
        return (self.x + self.PAD_L, self.y + self.PAD_B,
                self.width - self.PAD_L - self.PAD_R, self.height - self.PAD_T - self.PAD_B)

    def _scale(self):
        values = [v for _, v, _ in self.data if v is not None]
        if self.goal is not None:
            values.append(self.goal)
        lo = self.y_min if self.y_min is not None else min(values)
        hi = self.y_max if self.y_max is not None else max(values)
        if hi - lo < 1e-9:
            hi = lo + 1
        return lo, hi

    def _x_of(self, i):
        px, _, pw, _ = self._plot_rect()
        n = len(self.data)
        return px + pw * (i + 0.5) / n

    def _y_of(self, v, lo, hi):
        _, py, _, ph = self._plot_rect()
        return py + ph * (v - lo) / (hi - lo)

    def _draw_frame(self, lo, hi):
        px, py, pw, ph = self._plot_rect()
        for k in range(4):
            v = lo + (hi - lo) * k / 3
            y = self._y_of(v, lo, hi)
            Color(*theme.with_alpha(theme.BORDER, 1 if k == 0 else 0.7))
            Rectangle(pos=(px, y), size=(pw, dp(1)))
            tex = _tex(self.fmt(v), 10)
            Color(*theme.MUTED)
            Rectangle(texture=tex, pos=(px - tex.width - dp(6), y - tex.height / 2), size=tex.size)
        n = len(self.data)
        idx = sorted({0, n // 2, n - 1}) if n > 2 else range(n)
        for i in idx:
            tex = _tex(self.data[i][0], 10)
            Color(*theme.MUTED)
            Rectangle(texture=tex, pos=(self._x_of(i) - tex.width / 2, self.y + dp(4)), size=tex.size)
        if self.goal is not None:
            y = self._y_of(self.goal, lo, hi)
            Color(*theme.MUTED)
            x = px
            while x < px + pw:  # tirets
                Rectangle(pos=(x, y), size=(min(dp(5), px + pw - x), dp(1)))
                x += dp(9)
            if self.goal_label:
                tex = _tex(self.goal_label, 10)
                Rectangle(texture=tex, pos=(px + pw + dp(4), y - tex.height / 2), size=tex.size)

    def _draw_tooltip(self, x, y, text):
        tex = _tex(text, 11, bold=True)
        w, h = tex.width + dp(14), tex.height + dp(8)
        tx = min(max(self.x, x - w / 2), self.right - w)
        ty = min(y + dp(12), self.top - h)
        Color(*theme.INK)
        RoundedRectangle(pos=(tx, ty), size=(w, h), radius=[dp(6)])
        Color(*theme.CARD)
        Rectangle(texture=tex, pos=(tx + dp(7), ty + dp(4)), size=tex.size)

    def _draw_empty(self):
        tex = _tex(self.empty_text or tr("Pas encore de données"), 13)
        Color(*theme.MUTED)
        Rectangle(texture=tex, pos=(self.center_x - tex.width / 2, self.center_y - tex.height / 2),
                  size=tex.size)

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos) and self.data:
            self._select_at(touch.x)
            touch.grab(self)
            return False  # laisse le ScrollView défiler
        return super().on_touch_down(touch)

    def on_touch_move(self, touch):
        if touch.grab_current is self:
            self._select_at(touch.x)
        return super().on_touch_move(touch)

    def on_touch_up(self, touch):
        if touch.grab_current is self:
            touch.ungrab(self)
        return super().on_touch_up(touch)

    def _select_at(self, x):
        n = len(self.data)
        px, _, pw, _ = self._plot_rect()
        i = int((x - px) / pw * n)
        self.selected = min(n - 1, max(0, i))


class LineChart(_Chart):
    def _draw(self, *_):
        self.canvas.clear()
        with self.canvas:
            if not any(v is not None for _, v, _ in self.data):
                self._draw_empty()
                return
            lo, hi = self._scale()
            self._draw_frame(lo, hi)
            pts = [(self._x_of(i), self._y_of(v, lo, hi), i)
                   for i, (_, v, _) in enumerate(self.data) if v is not None]
            Color(*self.color)
            if len(pts) > 1:
                Line(points=[c for p in pts for c in p[:2]], width=dp(1.1), joint="round", cap="round")
            r = dp(4) if len(pts) <= 31 else dp(2.5)
            for x, y, i in pts:
                Color(*theme.CARD)
                Ellipse(pos=(x - r - dp(2), y - r - dp(2)), size=(2 * r + dp(4), 2 * r + dp(4)))
                Color(*self.color)
                Ellipse(pos=(x - r, y - r), size=(2 * r, 2 * r))
            # étiquette directe de la dernière valeur
            x, y, i = pts[-1]
            tex = _tex(self.fmt(self.data[i][1]), 11, bold=True)
            Color(*theme.INK)
            Rectangle(texture=tex, pos=(x + dp(7), y - tex.height / 2), size=tex.size)
            if 0 <= self.selected < len(self.data) and self.data[self.selected][1] is not None:
                _, v, tip = self.data[self.selected]
                x, y = self._x_of(self.selected), self._y_of(v, lo, hi)
                _, py, _, ph = self._plot_rect()
                Color(*theme.with_alpha(theme.INK, 0.35))
                Rectangle(pos=(x, py), size=(dp(1), ph))
                self._draw_tooltip(x, y, tip)


class BarChart(_Chart):
    def _draw(self, *_):
        self.canvas.clear()
        with self.canvas:
            if not any(v for _, v, _ in self.data):
                self._draw_empty()
                return
            lo, hi = self._scale()
            lo = 0
            self._draw_frame(lo, hi)
            _, py, pw, _ = self._plot_rect()
            n = len(self.data)
            slot = pw / n
            bw = max(dp(2), min(dp(22), slot - dp(2)))
            for i, (_, v, _) in enumerate(self.data):
                if not v:
                    continue
                x = self._x_of(i) - bw / 2
                h = self._y_of(v, lo, hi) - py
                Color(*self.color if i == self.selected or self.selected < 0
                      else theme.with_alpha(self.color, 0.45))
                rad = min(dp(4), bw / 2, h)
                RoundedRectangle(pos=(x, py), size=(bw, h), radius=[rad, rad, 0, 0])
            if 0 <= self.selected < n and self.data[self.selected][1]:
                _, v, tip = self.data[self.selected]
                self._draw_tooltip(self._x_of(self.selected), self._y_of(v, lo, hi), tip)


class Sparkline(Widget):
    """Petite courbe sans axes : la tendance d'un chiffre, du plus ancien au plus récent (le gros
    point). ``better`` : sens dans lequel il s'améliore (voir ``trend``), pour la couleur."""

    def __init__(self, values, better=0, **kw):
        kw.setdefault("size_hint_y", None)
        kw.setdefault("height", dp(26))
        super().__init__(**kw)
        self.values = list(values)
        self.color = {1: theme.GOOD, 0: theme.BLUE, -1: theme.WARN}[trend.verdict(self.values, better)]
        self._trigger = Clock.create_trigger(self._draw, -1)
        self.bind(pos=self._trigger, size=self._trigger)

    def _draw(self, *_):
        self.canvas.clear()
        known = [(i, v) for i, v in enumerate(self.values) if v is not None]
        if len(known) < 2:
            return
        r = dp(3)
        step = (self.width - 2 * r) / (len(self.values) - 1)
        points = [(self.x + r + i * step, self.y + r + h * (self.height - 2 * r))
                  for (i, _), h in zip(known, trend.heights([v for _, v in known]))]
        with self.canvas:
            Color(*theme.with_alpha(self.color, 0.14))  # sous la courbe
            vertices = [c for x, y in points for c in (x, y, 0, 0, x, self.y, 0, 0)]
            Mesh(vertices=vertices, indices=list(range(2 * len(points))), mode="triangle_strip")
            Color(*self.color)
            Line(points=[c for p in points for c in p], width=dp(1.1), joint="round", cap="round")
            x, y = points[-1]
            Ellipse(pos=(x - r, y - r), size=(2 * r, 2 * r))
