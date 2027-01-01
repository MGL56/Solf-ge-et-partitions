"""Affichage d'une partition gravée (``core.engrave``) avec curseur de lecture.

Le dessin de la partition est fait une fois par mise en page ; le curseur et
les notes en cours de lecture sont redessinés à part (``canvas.after``),
ce qui reste léger pendant la lecture. Une longue partition est mise en page à part, pour que
l'écran réponde pendant ce temps (``ScoreView.show``).
"""
from __future__ import annotations

import threading
import time
from bisect import bisect_right
from fractions import Fraction
from statistics import mode

from kivy.animation import Animation
from kivy.clock import Clock
from kivy.core.text import Label as CoreLabel
from kivy.graphics import Color, Ellipse, InstructionGroup, Mesh, Rectangle
from kivy.metrics import dp
from kivy.properties import BooleanProperty, NumericProperty, ObjectProperty
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget

from ..core.engrave import Glyph, Rect, Strip, Text, engrave
from ..core.i18n import tr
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
LONG = 16  # mesures au-delà desquelles la mise en page se voit
DRAW_S = 0.012  # temps de dessin par image


class ScoreView(Widget):
    """Partition sur toute la largeur ; la hauteur suit la mise en page."""

    # Comparée par identité : parcourir deux longues partitions pour les comparer se voit.
    score = ObjectProperty(None, allownone=True, comparator=lambda a, b: a is b)
    per_line = NumericProperty(0)  # mesures par ligne (0 : selon la place)
    page = ObjectProperty(None, allownone=True)

    picking = BooleanProperty(False)  # toucher choisit une note (correction) au lieu d'un instant

    loading = BooleanProperty(False)  # mise en page en cours (voir ``show``)

    movable = BooleanProperty(False)  # la barre se déplace avec le doigt, par sa poignée ou son trait
    dragging = BooleanProperty(False)  # elle est en train d'être déplacée

    # ``on_seek`` : instant touché ; ``on_drop`` : instant le plus proche de la barre lâchée
    __events__ = ("on_seek", "on_pick", "on_drop")

    def __init__(self, **kw):
        kw.setdefault("size_hint_y", None)
        super().__init__(**kw)
        self._paper = InstructionGroup()  # la partition, sous le message d'attente
        self.canvas.add(self._paper)
        self.space = dp(7)
        self._cursor = None  # (mesure, position)
        self._bar_end = None  # barre continue : longueur de la mesure du curseur
        self._lit: set = set()
        self._marks: dict = {}  # note jugée → couleur
        self._marks_group = None
        self._touch = None
        self._held = None  # doigt posé sur la barre : (position, instant, écart avec la barre)
        self._finger = None  # ce doigt, en coordonnées de la fenêtre
        self._from = 0.0  # sa hauteur au départ
        self._dragged = None  # (système, x) de la barre déplacée
        self._selected = None  # note choisie pour la corriger
        self.picked_y = 0  # hauteur du dernier appui, en mode correction
        self._job = None  # mise en page demandée en dernier
        self._drawing = None  # suite du dessin, aux images suivantes
        self._shown_for = None  # largeur et mesures par ligne de ``page``
        self._wait = None  # message d'attente
        self._trigger = Clock.create_trigger(self.relayout, 0.05)
        self.bind(width=self._trigger, score=self._trigger, per_line=self._trigger)
        self.bind(pos=lambda *_: self._draw())
        self.bind(pos=self._place_wait, size=self._place_wait)

    # ------------------------------------------------------------ mise en page
    def clear(self):
        """Plus de partition."""
        self._let_go()
        self._job = self.score = self.page = None
        self.loading = False
        self.height = 0
        self._draw()

    def show(self, score):
        """Affiche une autre partition. Longue, elle est mise en page sans figer l'écran, qui
        montre l'attente ; ``loading`` redevient faux quand elle est prête."""
        if score is self.score and self.page is not None and not self.loading \
                and self._shown_for == (self.width, self.per_line):
            return  # déjà prête
        self._let_go()
        self.page = None
        self._marks = {}
        self._cursor = self._selected = None
        self._lit = set()
        self.loading = score.measure_count > LONG
        self.height = dp(96) if self.loading else 0
        self._draw()
        self.score = score
        self._trigger()

    def relayout(self, *_):
        if self.score is None or self.width < 50:
            return
        if not self.loading:
            self._job = None
            self._set_page(self.engrave(self.width / dp(7)))
            return
        job = self._job = object()

        def work():
            try:
                page, error = self.engrave(self.width / dp(7)), None
            except Exception as exc:  # relancée à l'écran, comme sans fil à part
                page, error = None, exc
            Clock.schedule_once(lambda *_: done(page, error), 0)

        def done(page, error):
            if job is not self._job:  # autre partition ou autre largeur entre-temps
                return
            self._job = None
            self.loading = False
            if error is not None:
                raise error
            self._set_page(page, gradual=True)

        threading.Thread(target=work, daemon=True).start()

    def _set_page(self, page, gradual=False):
        self._let_go()
        self.page = page
        self._shown_for = (self.width, self.per_line)
        # La taille des notes suit le nombre de mesures, s'il est choisi.
        self.space = self.width / page.width if self.per_line else dp(7)
        self.height = page.height * self.space
        self._draw(gradual)

    def on_loading(self, *_):
        """Message d'attente, sauf si la mise en page est trop courte pour qu'on le lise."""
        from .widgets import BusyBar  # ``widgets`` se sert aussi de ce module

        if self._wait is not None:
            self._wait[0].cancel()
            for w in self._wait[1:]:
                self.remove_widget(w)
            self._wait = None
        if self.loading:
            text = Label(text=tr("Chargement de la partition…"), font_size="14sp", color=theme.MUTED)
            bar = BusyBar(height=dp(6))

            def appear(*_):
                self.add_widget(text)
                self.add_widget(bar)

            self._wait = (Clock.schedule_once(appear, 0.1), text, bar)
            self._place_wait()

    def _place_wait(self, *_):
        if self._wait is None:
            return
        _event, text, bar = self._wait
        top = self.y + self.height  # ``top`` et ``center_x`` peuvent encore dater d'avant
        text.size = (self.width, dp(24))
        text.pos = (self.x, top - dp(46))
        bar.size_hint = (None, None)
        bar.size = (min(self.width - dp(64), dp(240)), dp(6))
        bar.pos = (self.x + (self.width - bar.width) / 2, top - dp(66))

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

    def _draw(self, gradual=False):
        """``gradual`` : les premières lignes tout de suite, la suite aux images suivantes."""
        if self._drawing is not None:
            self._drawing.cancel()
            self._drawing = None
            gradual = True
        self._paper.clear()
        self.canvas.after.clear()
        if self.page is None:
            return
        self._paper.add(Color(*theme.CARD))
        self._paper.add(Rectangle(pos=self.pos, size=self.size))
        group = InstructionGroup()
        group.add(Color(*theme.INK))
        self._paper.add(group)
        self._marks_group = InstructionGroup()
        self._paper.add(self._marks_group)
        for item in self.page.header:
            self._add(group, item)
        systems = iter(self.page.systems)

        def more(*_):
            """Dessine des lignes ; faux quand il n'en reste plus."""
            start = time.perf_counter()
            for system in systems:
                for item in system.items:
                    self._add(group, item)
                if gradual and time.perf_counter() - start > DRAW_S:
                    return True
            self._drawing = None
            return False

        if more():
            self._drawing = Clock.schedule_interval(more, 0)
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
        if self._dragged is not None:
            return self._dragged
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
            if self.movable:  # poignée
                r = dp(9) if self.dragging else dp(6)
                group.add(Color(*theme.ACCENT))
                group.add(Ellipse(pos=(X - r, top - r), size=(2 * r, 2 * r)))
        group.add(Color(*theme.ACCENT))
        for note_id in self._lit:
            for _si, g in self.page.heads.get(note_id, ()):
                self._add(group, g)
        self.canvas.after.add(group)

    # ------------------------------------------------------- déplacer la barre
    def take_bar(self, touch):
        """Le doigt se pose-t-il sur la barre ? Elle le suit alors jusqu'au lâcher."""
        if not self.movable or self.picking or self._held or self.page is None \
                or self._cursor is None or "button" in touch.profile and touch.button != "left":
            return False
        found = self._locate()
        if found is None:
            return False
        system = self.page.systems[found[0]]
        x, top = self._xy(found[1], system.staff_top - 2.0)
        _, bottom = self._xy(found[1], system.staff_bottom + 2.0)
        if abs(touch.x - x) > dp(22) or not bottom <= touch.y <= top + dp(18):
            return False
        self._held = (touch.pos, time.monotonic(), x - touch.x)
        self._from = self.to_window(*touch.pos)[1]
        touch.grab(self)
        return True

    def follow_finger(self):
        """Place la barre sous le doigt, même si la page a défilé entre-temps."""
        x, y = self.to_widget(*self._finger)
        x = (x + self._held[2] - self.x) / self.space
        si = self.page.system_at((self.top - y) / self.space)
        system = self.page.systems[si]
        if system.slices:
            x = max(min(system.slices.values()), min(system.measures[-1][2], x))
        self._dragged = si, x
        target = self._drop_target()
        self._lit = {n.id for n in self._notes_at.get(target, ())}
        self._draw_overlay()

    def _drop_target(self):
        si, x = self._dragged
        slices = self.page.systems[si].slices
        return min(slices, key=lambda k: abs(slices[k] - x)) if slices else None

    def _let_go(self):
        self._held = self._dragged = None
        self.dragging = False

    def on_touch_move(self, touch):
        if touch.grab_current is not self:
            return super().on_touch_move(touch)
        if self._held is None:  # partition changée entre-temps
            return True
        x, y = self._held[0]
        if not self.dragging:
            if abs(touch.x - x) < dp(6) and abs(touch.y - y) < dp(6):
                return True
            self._notes_at = {}
            for note in self.score.notes():
                self._notes_at.setdefault((note.measure, note.onset), []).append(note)
            self.dragging = True
        self._finger = self.to_window(*touch.pos)
        self.follow_finger()
        return True

    def _release_bar(self, touch):
        touch.ungrab(self)
        if self._held is None:
            return
        start, at, _gap = self._held
        target = self._drop_target() if self.dragging else None
        self._let_go()
        if target is not None:
            # Sans attendre l'écran : la barre ne repasse pas par son ancienne place.
            self.set_playhead(*target, self._lit)
            self._draw_overlay()
            self.dispatch("on_drop", *target)
        elif time.monotonic() - at < 0.5:
            self._tap(touch)

    def on_drop(self, measure: int, onset: Fraction):
        pass

    # ---------------------------------------------------------------- toucher
    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            self._touch = (touch.uid, touch.pos, time.monotonic())
        return super().on_touch_down(touch)

    def on_touch_up(self, touch):
        if touch.grab_current is self:
            self._release_bar(touch)
            return True
        start = self._touch
        self._touch = None
        if (start and start[0] == touch.uid and self.page is not None
                and self.collide_point(*touch.pos)
                and abs(touch.x - start[1][0]) < dp(12) and abs(touch.y - start[1][1]) < dp(12)
                and time.monotonic() - start[2] < 0.5 and self._tap(touch)):
            return True
        return super().on_touch_up(touch)

    def _tap(self, touch):
        x = (touch.x - self.x) / self.space
        y = (self.top - touch.y) / self.space
        if self.picking:
            self.picked_y = touch.y
            self.dispatch("on_pick", self.page.note_at(x, y))
            return True
        hit = self.page.hit(x, y)
        if hit:
            self.dispatch("on_seek", hit[0], hit[1])
        return bool(hit)

    def on_seek(self, measure: int, onset: Fraction):
        pass

    def on_pick(self, note_id):
        pass


class ScoreScroll(ScrollView):
    """Page qui défile, sauf si le doigt se pose sur la barre de ``view`` : il la déplace alors, et
    la page défile quand il approche du haut ou du bas."""

    EDGE = 56  # dp : bande, en haut et en bas, où la page se met à défiler
    SPEED = 420  # dp par seconde, tout au bord

    def __init__(self, view, **kw):
        super().__init__(**kw)
        self.view = view
        self._edge_event = None
        self.add_widget(view)
        view.bind(dragging=self._dragging)

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            touch.push()
            touch.apply_transform_2d(self.to_local)
            taken = self.view.take_bar(touch)
            touch.pop()
            if taken:
                return True
        return super().on_touch_down(touch)

    def _dragging(self, _view, dragging):
        if self._edge_event is not None:
            self._edge_event.cancel()
            self._edge_event = None
        if dragging:
            Animation.cancel_all(self, "scroll_y")
            self._edge_event = Clock.schedule_interval(self._scroll_at_edge, 0)

    def _scroll_at_edge(self, dt):
        view, room = self.view, self.view.height - self.height
        if room <= 0 or view._finger is None:
            return
        y = self.parent.to_widget(*view._finger)[1] - self.y  # sans le défilement
        edge = min(dp(self.EDGE), self.height / 4)
        push = max(0.0, y - self.height + edge) - max(0.0, edge - y)  # > 0 : vers le haut
        if (view._finger[1] - view._from) * push <= dp(16) * abs(push):
            push = 0  # barre prise près du bord : il faut aller vers lui
        if push:
            step = max(-1.0, min(1.0, push / edge)) * dp(self.SPEED) * min(dt, 0.1)
            self.scroll_y = max(0.0, min(1.0, self.scroll_y + step / room))
        view.follow_finger()
