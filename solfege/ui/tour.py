"""Visite guidée : éclaire une partie de l'écran, assombrit le reste et l'explique.

Le contenu est dans ``core/tour.py``. Un écran visité a une méthode ``tour_targets`` qui
renvoie ``{nom: widget ou liste de widgets}`` ; une étape dont la partie est absente est sautée.
"""
import math
import random

from kivy.animation import Animation
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import (
    Color, InstructionGroup, Line, Quad, Rectangle, RoundedRectangle, StencilPop, StencilPush, StencilUnUse, StencilUse,
)
from kivy.metrics import dp
from kivy.properties import ListProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.modalview import ModalView
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget

from ..core.theory import fill
from ..core.tour import TOURS, SeenTours
from . import theme
from .screens.base import label
from .widgets import AppButton, Card, app, primary, secondary

DIM = (0.05, 0.06, 0.09, 0.72)
MARGIN = dp(6)  # entre la partie éclairée et le bord de l'ombre
GAP = dp(12)  # entre la partie éclairée et la bulle
RADIUS = dp(16)
GLOW = theme.hexc("#FFD36B")  # halo et étincelles du contour
PULSE_S = 1.8  # une respiration du halo ; lente, pour ne pas gêner la lecture
SPARKS = 9
SPARK_S = 1.5  # durée de vie d'une étincelle
LOW_WINDOW = dp(480)  # téléphone en paysage


def seen_tours():
    a = app()
    return SeenTours(a.settings_get, a.settings_set)


def _as_list(target):
    if target is None:
        return []
    return list(target) if isinstance(target, (list, tuple)) else [target]


def _scroller(widget):
    parent = widget.parent
    while parent is not None and parent is not parent.parent:
        if isinstance(parent, ScrollView):
            return parent
        parent = parent.parent
    return None


def _on_border(box, along):
    """Point du contour d'un rectangle ; ``along`` va de 0 à 1 et en fait le tour."""
    x, y, w, h = box
    d = along * 2 * (w + h)
    for length, start, (dx, dy) in ((w, (x, y), (1, 0)), (h, (x + w, y), (0, 1)),
                                    (w, (x + w, y + h), (-1, 0)), (h, (x, y + h), (0, -1))):
        if d <= length:
            break
        d -= length
    d = min(d, length)
    return start[0] + dx * d, start[1] + dy * d


def _window_box(widget):
    x, y = widget.to_window(*widget.pos)
    return x, y, x + widget.width, y + widget.height


class TourOverlay(Widget):
    """Couvre toute la fenêtre pendant la visite et retient les appuis."""

    hole = ListProperty([0, 0, 0, 0])  # partie éclairée : x, y, largeur, hauteur

    def __init__(self, screen, steps, on_end, **kw):
        super().__init__(size_hint=(None, None), size=Window.size, **kw)
        self.screen = screen
        self.on_end = on_end
        targets = screen.tour_targets()
        self.steps = [s for s in steps if not s.target or _as_list(targets.get(s.target))]
        self.index = 0
        self.card = Card(size_hint=(None, None), spacing=dp(8))
        self.add_widget(self.card)
        self._settle = Clock.create_trigger(self._place, 0)
        self._shine = InstructionGroup()
        self._shine_event = None
        self.bind(hole=self._draw, size=self._draw)
        self.card.bind(height=self._settle)
        Window.bind(size=self._resized)

    def open(self):
        Window.add_widget(self)
        self._show()
        self._shine_event = Clock.schedule_interval(self._draw_shine, 1 / 30)

    # -------------------------------------------------------------- étapes
    def _show(self):
        step = self.steps[self.index]
        last = self.index == len(self.steps) - 1
        card = self.card
        card.clear_widgets()
        # En paysage, tout tient sur la ligne des boutons : la bulle reste basse.
        self.low = Window.height < LOW_WINDOW
        head = BoxLayout(size_hint_y=None, height=dp(24))
        row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        top = row if self.low else head
        top.add_widget(label(f"{self.index + 1} sur {len(self.steps)}", size="13sp", bold=True,
                             color=theme.ACCENT, height=top.height))
        if not last:
            skip = AppButton(text="Passer", font_size="14sp", size_hint=(None, None),
                             size=(dp(84), dp(40)), pos_hint={"center_y": 0.5},
                             bg=(0, 0, 0, 0), fg=theme.MUTED)
            skip.bind(on_release=lambda *_: self.close(skipped=True))
            top.add_widget(skip)
        if not self.low:
            card.add_widget(head)
        card.add_widget(label(fill(step.title), size="18sp", bold=True))
        card.add_widget(label(fill(step.text), size="15sp", color=theme.INK))
        if self.index:
            row.add_widget(secondary("Précédent", self.previous, height=dp(48)))
        row.add_widget(primary("Terminer" if last else "Suivant", self.next, height=dp(48)))
        card.add_widget(row)
        self._reveal()
        self._settle()

    def next(self):
        if self.index == len(self.steps) - 1:
            self.close()
            return
        self.index += 1
        self._show()

    def previous(self):
        if self.index:
            self.index -= 1
            self._show()

    def close(self, skipped=False):
        Window.unbind(size=self._resized)
        Animation.cancel_all(self)
        self._settle.cancel()
        self._shine_event.cancel()
        Window.remove_widget(self)
        self.on_end(skipped)

    # ----------------------------------------------------------- placement
    def _targets(self):
        name = self.steps[self.index].target
        return _as_list(self.screen.tour_targets().get(name)) if name else []

    def _reveal(self):
        """Fait défiler l'écran jusqu'à la partie expliquée, placée en haut si elle est cachée
        (toujours en paysage, où la bulle a besoin de la place)."""
        targets = self._targets()
        scroll = _scroller(targets[0]) if targets else None
        if scroll is None:
            return
        spare = scroll.children[0].height - scroll.height
        if spare <= 0:
            return
        boxes = [_window_box(w) for w in targets]
        low, high = min(b[1] for b in boxes), max(b[3] for b in boxes)
        _, bottom, _, top = _window_box(scroll)
        if self.low or low < bottom or high > top:
            move = (top - 2 * MARGIN - high) / spare
            scroll.scroll_y = min(1, max(0, scroll.scroll_y - move))

    def _target_box(self):
        """Rectangle de la partie éclairée, limité à ce que l'écran en montre."""
        targets = self._targets()
        if not targets:
            return None
        boxes = [_window_box(w) for w in targets]
        x1, y1 = min(b[0] for b in boxes) - MARGIN, min(b[1] for b in boxes) - MARGIN
        x2, y2 = max(b[2] for b in boxes) + MARGIN, max(b[3] for b in boxes) + MARGIN
        scroll = _scroller(targets[0])
        if scroll is not None:
            _, bottom, _, top = _window_box(scroll)
            y1, y2 = max(y1, bottom), min(y2, top)
        x1, y1 = max(x1, dp(2)), max(y1, dp(2))
        x2, y2 = min(x2, self.width - dp(2)), min(y2, self.height - dp(2))
        return [x1, y1, max(0, x2 - x1), max(0, y2 - y1)]

    def _resized(self, *_):
        self.size = Window.size
        # Le contenu et les marges du système se replacent un peu après la rotation.
        for delay in (0, 0.4):
            Clock.schedule_once(self._replace, delay)

    def _replace(self, *_):
        if self.parent is not None:
            self._show()

    def _place(self, *_):
        card = self.card
        left, low, right, high = app().safe_area()
        card.width = min(dp(560 if self.low else 420), right - left - 2 * GAP)
        box = self._target_box()
        if box is None:
            card.center = (left + right) / 2, (low + high) / 2
            box = [card.center_x, card.center_y, 0, 0]
        else:
            x, y, w, h = box
            card.x = min(max(x + w / 2 - card.width / 2, left + GAP), right - GAP - card.width)
            below, above = y - low, high - (y + h)
            need = card.height + 2 * GAP
            if below >= need:
                card.top = y - GAP
            elif above >= need:
                card.y = y + h + GAP
            elif left + GAP + card.width + GAP <= x:  # paysage : à côté
                card.pos = x - GAP - card.width, max(low + GAP, min(y, high - need + GAP))
            else:  # la partie occupe presque tout l'écran : bulle par-dessus, au plus loin
                card.y = low + GAP if below >= above else high - GAP - card.height
        Animation.cancel_all(self, "hole")
        if self.hole[2]:
            Animation(hole=box, duration=0.2, transition="out_quad").start(self)
        else:
            self.hole = box

    # -------------------------------------------------------------- dessin
    def _draw(self, *_):
        x, y, w, h = self.hole
        radius = [min(RADIUS, w / 2, h / 2)]
        self.canvas.before.clear()
        with self.canvas.before:
            if w <= 0 or h <= 0:
                Color(*DIM)
                Rectangle(pos=self.pos, size=self.size)
                return
            StencilPush()
            RoundedRectangle(pos=(x, y), size=(w, h), radius=radius)
            StencilUse(op="greater")  # partout sauf dans la partie éclairée
            Color(*DIM)
            Rectangle(pos=self.pos, size=self.size)
            StencilUnUse()
            RoundedRectangle(pos=(x, y), size=(w, h), radius=radius)
            StencilPop()
            Color(*theme.WHITE)
            Line(rounded_rectangle=(x, y, w, h, radius[0]), width=dp(1.2))
        self.canvas.before.add(self._shine)
        self._draw_shine()

    def _draw_shine(self, *_):
        """Contour qui scintille : un halo qui respire, et des étincelles qui s'y allument."""
        x, y, w, h = self.hole
        group = self._shine
        group.clear()
        if w <= 0 or h <= 0:
            return
        now = Clock.get_time()
        pulse = 0.5 - 0.5 * math.cos(2 * math.pi * now / PULSE_S)
        radius = min(RADIUS, w / 2, h / 2)
        for width, alpha in ((7, 0.10), (4.5, 0.16), (2.5, 0.28), (1.3, 0.9)):
            group.add(Color(*GLOW[:3], alpha * (0.25 + 0.75 * pulse)))
            group.add(Line(rounded_rectangle=(x, y, w, h, radius), width=dp(width)))
        for i in range(SPARKS):
            life, age = divmod(now / SPARK_S + i / SPARKS, 1)
            # Même tirage pendant toute la vie de l'étincelle, un autre pour la suivante.
            draw = random.Random(int(life) * SPARKS + i)
            cx, cy = _on_border(self.hole, (i + draw.random()) / SPARKS)
            light = math.sin(math.pi * age)
            long, thin = dp(draw.uniform(5, 9)) * light, dp(1.4) * light
            group.add(Color(1, 1, 1, light))
            group.add(Quad(points=[cx - long, cy, cx, cy - thin, cx + long, cy, cx, cy + thin]))
            group.add(Quad(points=[cx, cy - long, cx + thin, cy, cx, cy + long, cx - thin, cy]))

    # -------------------------------------------------------------- appuis
    def on_touch_down(self, touch):
        super().on_touch_down(touch)
        return True

    def on_touch_move(self, touch):
        super().on_touch_move(touch)
        return True

    def on_touch_up(self, touch):
        super().on_touch_up(touch)
        return True


class TourGuide:
    """Lance la visite d'un écran à sa première ouverture."""

    def __init__(self, sm):
        self.sm = sm
        self.overlay = None
        self._watch = None
        sm.bind(current=self._opened)

    def _opened(self, _sm, name):
        if self._watch:
            self._watch.cancel()
        self._watch = Clock.schedule_interval(self._try, 0.3) if seen_tours().pending(name) else None

    def start_when_ready(self):
        """Écran déjà affiché (ouverture de l'appli)."""
        self._opened(self.sm, self.sm.current)

    def _try(self, *_):
        """Attend la fin de la transition et la fermeture des fenêtres ouvertes."""
        if (self.overlay or self.sm.transition.is_active
                or any(isinstance(w, ModalView) for w in Window.children)):
            return True
        self.start(self.sm.current)
        return False

    def start(self, name):
        screen = self.sm.get_screen(name)
        if self.overlay or not hasattr(screen, "tour_targets"):
            return

        def end(skipped):
            self.overlay = None
            if skipped:
                seen_tours().skip_all()
            else:
                seen_tours().finish(name)

        overlay = TourOverlay(screen, TOURS[name], end)
        if overlay.steps:
            self.overlay = overlay
            overlay.open()

    def back(self) -> bool:
        """Bouton retour pendant la visite : étape précédente, ou fin de la visite."""
        if self.overlay is None:
            return False
        if self.overlay.index:
            self.overlay.previous()
        else:
            self.overlay.close(skipped=True)
        return True
