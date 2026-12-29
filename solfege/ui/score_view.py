"""Affichage d'une partition gravée (``core.engrave``) avec curseur de lecture.

Le dessin de la partition est fait une fois par mise en page ; le curseur et
les notes en cours de lecture sont redessinés à part (``canvas.after``),
ce qui reste léger pendant la lecture.
"""
from __future__ import annotations

import time
from bisect import bisect_right
from fractions import Fraction
from statistics import mode

from kivy.clock import Clock
from kivy.core.text import Label as CoreLabel
from kivy.graphics import Color, Ellipse, InstructionGroup, Mesh, Rectangle
from kivy.metrics import dp
from kivy.properties import BooleanProperty, NumericProperty, ObjectProperty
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


# Taille des notes selon le nombre de mesures par ligne choisi (1 : taille en automatique).
MIN_ZOOM, MAX_ZOOM = 0.45, 1.75


class ScoreView(Widget):
    """Partition sur toute la largeur ; la hauteur suit la mise en page."""

    score = ObjectProperty(None, allownone=True)
    per_line = NumericProperty(0)  # mesures par ligne (0 : selon la place)
    page = ObjectProperty(None, allownone=True)

    picking = BooleanProperty(False)  # toucher choisit une note (correction) au lieu d'un instant

    __events__ = ("on_seek", "on_pick")

    def __init__(self, **kw):
        kw.setdefault("size_hint_y", None)
        super().__init__(**kw)
        self.space = dp(7)
        self._layout_width = None
        self._cursor = None  # (mesure, position)
        self._bar_end = None  # barre continue : longueur de la mesure du curseur
        self._lit: set = set()
        self._marks: dict = {}  # note jugée → couleur
        self._marks_group = None
        self._touch = None
        self._selected = None  # note choisie pour la corriger
        self.picked_y = 0  # hauteur du dernier appui, en mode correction
        self._trigger = Clock.create_trigger(self.relayout, 0.05)
        self.bind(width=self._trigger, score=self._trigger, per_line=self._trigger)
        self.bind(pos=lambda *_: self._draw())

    # ------------------------------------------------------------ mise en page
    def relayout(self, *_):
        if self.score is None or self.width < 50:
            return
        self.space = dp(7)
        self.page = self.engrave(self.width / self.space)
        if self.per_line:  # la taille des notes suit le nombre de mesures
            self.space = self.width / self.page.width
        self.height = self.page.height * self.space
        self._draw()

    def engrave(self, width):
        if not self.per_line:
            return engrave(self.score, width)
        return engrave(self.score, width / MAX_ZOOM, per_line=int(self.per_line),
                       max_width=width / MIN_ZOOM)

    @property
    def usual_count(self):
        """Nombre de mesures le plus fréquent des lignes affichées."""
        counts = [len(s.measures) for s in self.page.systems] if self.page else []
        return mode(counts[:-1] or counts or [1])  # la dernière ligne peut être courte

    @property
    def full(self):
        """Des lignes ont été coupées : les notes ne peuvent pas être plus petites."""
        return bool(self.per_line and self.page) and any(
            len(s.measures) < self.per_line for s in self.page.systems[:-1])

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
        self._marks_group = InstructionGroup()
        self.canvas.add(self._marks_group)
        self._add_marks(self._marks)
        self._draw_overlay()

    def _xy(self, x, y):
        return self.x + x * self.space, self.top - y * self.space

    def _add(self, group, item, color=None):
        s = self.space
        if isinstance(item, Rect):
            x, top = self._xy(item.x, item.y)
            w, h = item.w * s, item.h * s
            if min(w, h) < 1.05:  # moins d'un pixel : le trait disparaîtrait par endroits
                x, top = x - max(0, 1.05 - w) / 2, top + max(0, 1.05 - h) / 2
                w, h = max(w, 1.05), max(h, 1.05)
            group.add(Rectangle(pos=(x, top - h), size=(w, h)))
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
        self._bar_end = None
        self._move(measure, onset, lit_ids)

    def set_bar(self, measure, onset, length, lit_ids=()):
        """Barre qui avance en continu : ``onset`` peut tomber entre deux notes d'une mesure
        de ``length`` noires."""
        self._bar_end = float(length)
        self._move(measure, onset, lit_ids)

    def select(self, note_id, redraw=True):
        """Entoure une note. ``redraw=False`` quand la partition va être regravée."""
        self._selected = note_id
        if redraw:
            self._draw_overlay()

    def set_marks(self, marks):
        """Colore des têtes de notes : ``{note: couleur}``. Elles le restent jusqu'au prochain
        appel ; seules les nouvelles sont dessinées."""
        new = {i: c for i, c in marks.items() if self._marks.get(i) != c}
        if len(marks) < len(self._marks) and self._marks_group is not None:
            self._marks_group.clear()
            new = marks
        self._marks = dict(marks)
        if new and self._marks_group is not None and self.page is not None:
            self._add_marks(new)

    def _add_marks(self, marks):
        for note_id, color in marks.items():
            self._marks_group.add(Color(*color))
            for _si, g in self.page.heads.get(note_id, ()):
                self._add(self._marks_group, g)

    def _draw_selection(self):
        s = self.space
        group = InstructionGroup()
        for _si, g in self.page.heads.get(self._selected, ()):
            x, y = self._xy(g.x if g.align == "center" else g.x + 0.6, g.y)
            group.add(Color(*theme.with_alpha(theme.ACCENT, 0.2)))
            group.add(Ellipse(pos=(x - 1.6 * s, y - 1.6 * s), size=(3.2 * s, 3.2 * s)))
            group.add(Color(*theme.ACCENT))
            self._add(group, g)
        self.canvas.after.add(group)

    def _move(self, measure, onset, lit_ids):
        cursor = (measure, onset) if measure is not None else None
        lit = set(lit_ids)
        if cursor == self._cursor and lit == self._lit:
            return
        self._cursor, self._lit = cursor, lit
        self._draw_overlay()

    def _locate(self):
        """(système, x) du curseur."""
        if self._bar_end is None:
            return self.page.locate(*self._cursor)
        measure, onset = self._cursor
        first = self.page.locate(measure, Fraction(0))
        if first is None:
            return None
        si, x0 = first
        system = self.page.systems[si]
        points = {0.0: x0}
        for (m, at), x in system.slices.items():
            if m == measure:
                points[float(at)] = x
        # Fin de la mesure : la première note de la suivante, ou la barre en fin de ligne.
        after = self.page.locate(measure + 1, Fraction(0))
        points[self._bar_end] = (after[1] if after and after[0] == si else
                                 next(x1 for m, _x0, x1 in system.measures if m == measure))
        times = sorted(points)
        i = max(0, min(len(times) - 2, bisect_right(times, onset) - 1))
        t0, t1 = times[i], times[i + 1]
        share = min(1.0, max(0.0, (onset - t0) / (t1 - t0)))
        return si, points[t0] + share * (points[t1] - points[t0])

    def cursor_bounds(self):
        """(bas, haut) en pixels du système qui porte le curseur, ou None."""
        if self.page is None or self._cursor is None:
            return None
        found = self._locate()
        if found is None:
            return None
        system = self.page.systems[found[0]]
        return self.top - system.bottom * self.space, self.top - system.top * self.space

    def _draw_overlay(self):
        self.canvas.after.clear()
        if self.page is None:
            return
        if self._selected is not None:
            self._draw_selection()
        if self._cursor is None:
            return
        s = self.space
        found = self._locate()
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
            if self.picking:
                self.picked_y = touch.y
                self.dispatch("on_pick", self.page.note_at(x, y))
                return True
            hit = self.page.hit(x, y)
            if hit:
                self.dispatch("on_seek", hit[0], hit[1])
                return True
        return super().on_touch_up(touch)

    def on_seek(self, measure: int, onset: Fraction):
        pass

    def on_pick(self, note_id):
        pass
