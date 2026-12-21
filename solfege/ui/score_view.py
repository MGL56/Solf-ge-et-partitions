"""Affichage d'une partition gravée (``core.engrave``) avec curseur de lecture.

Le dessin de la partition est fait une fois par mise en page ; le curseur et
les notes en cours de lecture sont redessinés à part (``canvas.after``),
ce qui reste léger pendant la lecture.
"""
from __future__ import annotations

import time
from fractions import Fraction

from kivy.clock import Clock
from kivy.core.text import Label as CoreLabel
from kivy.graphics import Color, InstructionGroup, Mesh, Rectangle
from kivy.metrics import dp
from kivy.properties import NumericProperty, ObjectProperty
from kivy.uix.widget import Widget

from ..core.engrave import Glyph, Page, Rect, Strip, Text, engrave
from . import theme

_glyphs: dict = {}
_texts: dict = {}


def glyph_texture(char: str, px: float):
    key = (char, int(round(px)))
    if key not in _glyphs:
        label = CoreLabel(text=char, font_name="Bravura", font_size=max(1, key[1]))
        label.refresh()
        tex = label.texture
        _glyphs[key] = (tex, tex.height - label.get_ascent())
        if len(_glyphs) > 400:
            _glyphs.pop(next(iter(_glyphs)))
    return _glyphs[key]


def text_texture(text: str, px: float, bold=False, italic=False):
    key = (text, int(round(px)), bold, italic)
    if key not in _texts:
        label = CoreLabel(text=text, font_size=max(1, key[1]), bold=bold, italic=italic)
        label.refresh()
        _texts[key] = label.texture
        if len(_texts) > 300:
            _texts.pop(next(iter(_texts)))
    return _texts[key]


class ScoreView(Widget):
    """Partition sur toute la largeur ; la hauteur suit la mise en page."""

    score = ObjectProperty(None, allownone=True)
    zoom = NumericProperty(1.0)
    page = ObjectProperty(None, allownone=True)

    __events__ = ("on_seek",)

    def __init__(self, **kw):
        kw.setdefault("size_hint_y", None)
        super().__init__(**kw)
        self.space = dp(7)
        self._layout_width = None
        self._cursor = None  # (mesure, position)
        self._lit: set = set()
        self._touch = None
        self._trigger = Clock.create_trigger(self.relayout, 0.05)
        self.bind(width=self._trigger, score=self._trigger, zoom=self._trigger)
        self.bind(pos=lambda *_: self._draw())

    # ------------------------------------------------------------ mise en page
    def relayout(self, *_):
        if self.score is None or self.width < 50:
            return
        self.space = dp(7) * self.zoom
        width_spaces = self.width / self.space
        self.page = engrave(self.score, width_spaces)
        self.height = self.page.height * self.space
        self._draw()

    def _draw(self):
        self.canvas.clear()
        if self.page is None:
            return
        with self.canvas:
            Color(*theme.CARD)
            Rectangle(pos=self.pos, size=self.size)
        group = InstructionGroup()
        group.add(Color(*theme.INK))
        for item in self.page.header:
            self._add(group, item)
        for system in self.page.systems:
            for item in system.items:
                self._add(group, item)
        self.canvas.add(group)
        self._draw_overlay()

    def _xy(self, x, y):
        return self.x + x * self.space, self.top - y * self.space

    def _add(self, group, item, color=None):
        s = self.space
        if isinstance(item, Rect):
            x, top = self._xy(item.x, item.y)
            group.add(Rectangle(pos=(x, top - item.h * s), size=(item.w * s, item.h * s)))
        elif isinstance(item, Glyph):
            tex, base = glyph_texture(item.char, 4 * s * item.scale)
            x, y = self._xy(item.x, item.y)
            if item.align == "center":
                x -= tex.width / 2
            elif item.align == "right":
                x -= tex.width
            group.add(Rectangle(texture=tex, pos=(x, y - base), size=tex.size))
        elif isinstance(item, Strip):
            verts = []
            for px, py in item.points:
                X, Y = self._xy(px, py)
                verts += [X, Y, 0, 0]
            group.add(Mesh(vertices=verts, indices=list(range(len(item.points))),
                           mode="triangle_strip"))
        elif isinstance(item, Text):
            tex = text_texture(item.text, item.size * s, item.bold, item.italic)
            x, y = self._xy(item.x, item.y)
            if item.align == "center":
                x -= tex.width / 2
            elif item.align == "right":
                x -= tex.width
            group.add(Rectangle(texture=tex, pos=(x, y - tex.height / 2), size=tex.size))

    # --------------------------------------------------------------- lecture
    def set_playhead(self, measure, onset, lit_ids):
        """Place le curseur ; ``lit_ids`` = notes en train de sonner."""
        cursor = (measure, onset) if measure is not None else None
        lit = set(lit_ids)
        if cursor == self._cursor and lit == self._lit:
            return
        self._cursor, self._lit = cursor, lit
        self._draw_overlay()

    def cursor_bounds(self):
        """(bas, haut) en pixels du système qui porte le curseur, ou None."""
        if self.page is None or self._cursor is None:
            return None
        found = self.page.locate(*self._cursor)
        if found is None:
            return None
        system = self.page.systems[found[0]]
        return self.top - system.bottom * self.space, self.top - system.top * self.space

    def _draw_overlay(self):
        self.canvas.after.clear()
        if self.page is None or self._cursor is None:
            return
        s = self.space
        found = self.page.locate(*self._cursor)
        group = InstructionGroup()
        if found:
            si, x = found
            system = self.page.systems[si]
            X, top = self._xy(x, system.staff_top - 2.0)
            _, bottom = self._xy(x, system.staff_bottom + 2.0)
            group.add(Color(*theme.with_alpha(theme.ACCENT, 0.13)))
            group.add(Rectangle(pos=(X - 1.1 * s, bottom), size=(2.2 * s, top - bottom)))
            group.add(Color(*theme.with_alpha(theme.ACCENT, 0.6)))
            group.add(Rectangle(pos=(X - dp(1), bottom), size=(dp(2), top - bottom)))
        group.add(Color(*theme.ACCENT))
        for note_id in self._lit:
            for _si, g in self.page.heads.get(note_id, ()):
                self._add(group, g)
        self.canvas.after.add(group)

    # ---------------------------------------------------------------- toucher
    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            self._touch = (touch.uid, touch.pos, time.monotonic())
        return super().on_touch_down(touch)

    def on_touch_up(self, touch):
        start = self._touch
        self._touch = None
        if (start and start[0] == touch.uid and self.page is not None
                and self.collide_point(*touch.pos)
                and abs(touch.x - start[1][0]) < dp(12) and abs(touch.y - start[1][1]) < dp(12)
                and time.monotonic() - start[2] < 0.5):
            x = (touch.x - self.x) / self.space
            y = (self.top - touch.y) / self.space
            hit = self.page.hit(x, y)
            if hit:
                self.dispatch("on_seek", hit[0], hit[1])
                return True
        return super().on_touch_up(touch)

    def on_seek(self, measure: int, onset: Fraction):
        pass
