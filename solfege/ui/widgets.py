"""Composants d'interface réutilisables (cartes, boutons, sélecteurs…)."""
from kivy.animation import Animation
from kivy.app import App
from kivy.clock import Clock
from kivy.graphics import Color, Ellipse, RoundedRectangle
from kivy.lang import Builder
from kivy.metrics import dp
from kivy.properties import (
    BooleanProperty, ColorProperty, ListProperty, NumericProperty, ObjectProperty,
    StringProperty,
)
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView
from kivy.uix.widget import Widget

from . import theme

Builder.load_string(
    """
#:import theme solfege.ui.theme
#:import dp kivy.metrics.dp

<Text@Label>:
    color: theme.INK
    font_size: '15sp'
    text_size: self.width, None
    size_hint_y: None
    height: self.texture_size[1]
    halign: 'left'

<Muted@Text>:
    color: theme.MUTED
    font_size: '13sp'

<SectionTitle@Label>:
    color: theme.MUTED
    bold: True
    font_size: '12sp'
    text_size: self.width, None
    size_hint_y: None
    height: dp(28)
    valign: 'bottom'
    halign: 'left'

<Card>:
    orientation: 'vertical'
    padding: dp(16)
    spacing: dp(10)
    size_hint_y: None
    height: self.minimum_height
    canvas.before:
        Color:
            rgba: theme.BORDER
        RoundedRectangle:
            pos: self.x - 1, self.y - 1
            size: self.width + 2, self.height + 2
            radius: [dp(15)]
        Color:
            rgba: self.bg
        RoundedRectangle:
            pos: self.pos
            size: self.size
            radius: [dp(14)]

<AppButton>:
    color: self.fg
    font_size: '15sp'
    bold: True
    size_hint_y: None
    height: dp(48)
    halign: 'center'
    valign: 'middle'
    text_size: self.width - dp(12), None
    canvas.before:
        Color:
            rgba: self.border_color if self.border_color[3] else self.bg
        RoundedRectangle:
            pos: self.pos
            size: self.size
            radius: [self.radius]
        Color:
            rgba: self._shade
        RoundedRectangle:
            pos: (self.x + 1, self.y + 1) if self.border_color[3] else self.pos
            size: (self.width - 2, self.height - 2) if self.border_color[3] else self.size
            radius: [self.radius]

<TopBar>:
    size_hint_y: None
    height: dp(56)
    padding: dp(4), 0, dp(12), 0
    spacing: dp(4)
    AppButton:
        text: '\u2039'
        font_size: '30sp'
        size_hint: None, None
        size: dp(48), dp(48)
        pos_hint: {'center_y': .5}
        bg: 0, 0, 0, 0
        fg: theme.INK
        on_release: app.go_back()
    Label:
        text: root.title
        color: theme.INK
        font_size: '19sp'
        bold: True
        text_size: self.size
        halign: 'left'
        valign: 'middle'
"""
)


class Card(BoxLayout):
    bg = ColorProperty(theme.CARD)


class AppButton(ButtonBehavior, Label):
    bg = ColorProperty(theme.ACCENT)
    fg = ColorProperty(theme.WHITE)
    border_color = ColorProperty((0, 0, 0, 0))
    radius = NumericProperty(dp(12))
    _shade = ColorProperty(theme.ACCENT)

    def __init__(self, **kw):
        super().__init__(**kw)
        self.bind(bg=self._update_shade, state=self._update_shade)
        self._update_shade()

    def _update_shade(self, *_):
        r, g, b, a = self.bg
        if self.state == "down":
            k = 0.88 if (r + g + b) > 0.3 or a == 0 else 1.25
            self._shade = (min(1, r * k), min(1, g * k), min(1, b * k), a if a else 0.08)
        else:
            self._shade = (r, g, b, a)


def primary(text, on_release=None, **kw):
    b = AppButton(text=text, **kw)
    if on_release:
        b.bind(on_release=lambda *_: on_release())
    return b


def secondary(text, on_release=None, **kw):
    kw.setdefault("bg", theme.CARD)
    kw.setdefault("fg", theme.INK)
    kw.setdefault("border_color", theme.BORDER)
    return primary(text, on_release, **kw)


class TopBar(BoxLayout):
    title = StringProperty("")


class Segmented(BoxLayout):
    """Sélecteur à choix unique (ou multiple avec ``multi=True``)."""

    options = ListProperty([])  # [(valeur, libellé), …]
    value = ObjectProperty(None)
    values = ListProperty([])  # mode multiple
    multi = BooleanProperty(False)

    def __init__(self, **kw):
        kw.setdefault("spacing", dp(6))
        kw.setdefault("size_hint_y", None)
        kw.setdefault("height", dp(42))
        super().__init__(**kw)
        self.bind(options=self._build, value=self._refresh, values=self._refresh)
        self._build()

    def _build(self, *_):
        self.clear_widgets()
        self._buttons = []
        for val, label in self.options:
            b = AppButton(text=label, font_size="14sp", radius=dp(10), height=self.height)
            b.bind(on_release=lambda _b, v=val: self._select(v))
            b.value = val
            self._buttons.append(b)
            self.add_widget(b)
        self._refresh()

    def _select(self, val):
        if self.multi:
            vals = list(self.values)
            if val in vals:
                vals.remove(val)
            else:
                vals.append(val)
            self.values = vals
        else:
            self.value = val

    def _refresh(self, *_):
        for b in self._buttons:
            on = b.value in self.values if self.multi else b.value == self.value
            b.bg = theme.ACCENT if on else theme.CARD
            b.fg = theme.WHITE if on else theme.INK
            b.border_color = (0, 0, 0, 0) if on else theme.BORDER


class Stepper(BoxLayout):
    value = NumericProperty(0)
    minimum = NumericProperty(0)
    maximum = NumericProperty(100)
    step = NumericProperty(1)
    fmt = ObjectProperty(lambda v: str(int(v)))
    wrap = BooleanProperty(False)

    def __init__(self, **kw):
        kw.setdefault("size_hint_y", None)
        kw.setdefault("height", dp(42))
        kw.setdefault("spacing", dp(6))
        super().__init__(**kw)
        minus = secondary("\u2212", self.decrement, size_hint_x=None, width=dp(48), height=self.height)
        plus = secondary("+", self.increment, size_hint_x=None, width=dp(48), height=self.height)
        self.label = Label(color=theme.INK, font_size="17sp", bold=True)
        self.add_widget(minus)
        self.add_widget(self.label)
        self.add_widget(plus)
        self.bind(value=self._refresh, fmt=self._refresh)
        self._refresh()

    def _refresh(self, *_):
        self.label.text = self.fmt(self.value)

    def increment(self):
        v = self.value + self.step
        self.value = self.minimum if (v > self.maximum and self.wrap) else min(self.maximum, v)

    def decrement(self):
        v = self.value - self.step
        self.value = self.maximum if (v < self.minimum and self.wrap) else max(self.minimum, v)


class PillSwitch(ButtonBehavior, Widget):
    active = BooleanProperty(False)
    _knob = NumericProperty(0)

    def __init__(self, **kw):
        kw.setdefault("size_hint", (None, None))
        kw.setdefault("size", (dp(52), dp(30)))
        super().__init__(**kw)
        self._knob = 1 if self.active else 0
        self.bind(pos=self._draw, size=self._draw, _knob=self._draw)
        self.bind(active=lambda *_: Animation(_knob=1 if self.active else 0, d=0.15).start(self))
        self._draw()

    def on_release(self):
        self.active = not self.active

    def _draw(self, *_):
        self.canvas.clear()
        k = self._knob
        track = [theme.FAINT[i] * (1 - k) + theme.ACCENT[i] * k for i in range(3)] + [1]
        r = self.height / 2
        with self.canvas:
            Color(*track)
            RoundedRectangle(pos=self.pos, size=self.size, radius=[r])
            Color(1, 1, 1, 1)
            d = self.height - dp(6)
            x = self.x + dp(3) + k * (self.width - d - dp(6))
            Ellipse(pos=(x, self.y + dp(3)), size=(d, d))


class SwitchRow(BoxLayout):
    """Libellé (+ sous-titre) à gauche, interrupteur à droite."""

    active = BooleanProperty(False)

    def __init__(self, title, subtitle="", active=False, **kw):
        kw.setdefault("size_hint_y", None)
        kw.setdefault("height", dp(56) if subtitle else dp(44))
        super().__init__(**kw)
        texts = BoxLayout(orientation="vertical")
        t = Label(text=title, color=theme.INK, font_size="15sp", halign="left", valign="middle")
        t.bind(size=lambda w, s: setattr(w, "text_size", s))
        texts.add_widget(t)
        if subtitle:
            st = Label(text=subtitle, color=theme.MUTED, font_size="12sp", halign="left", valign="top")
            st.bind(size=lambda w, s: setattr(w, "text_size", s))
            texts.add_widget(st)
        self.add_widget(texts)
        self.switch = PillSwitch(active=active, pos_hint={"center_y": 0.5})
        self.switch.bind(active=lambda _w, v: setattr(self, "active", v))
        self.active = active
        self.bind(active=lambda _w, v: setattr(self.switch, "active", v))
        self.add_widget(self.switch)


class LevelBar(Widget):
    value = NumericProperty(0)  # 0 → 1
    color = ColorProperty(theme.ACCENT)
    track = ColorProperty(theme.BORDER)

    def __init__(self, **kw):
        kw.setdefault("size_hint_y", None)
        kw.setdefault("height", dp(8))
        super().__init__(**kw)
        self.bind(pos=self._draw, size=self._draw, value=self._draw, color=self._draw)
        self._draw()

    def _draw(self, *_):
        self.canvas.clear()
        r = self.height / 2
        with self.canvas:
            Color(*self.track)
            RoundedRectangle(pos=self.pos, size=self.size, radius=[r])
            v = max(0.0, min(1.0, self.value))
            if v > 0:
                Color(*self.color)
                RoundedRectangle(pos=self.pos, size=(max(self.height, self.width * v), self.height), radius=[r])


class DotRow(Widget):
    """Rangée de pastilles (jours de la semaine, vies…)."""

    dots = ListProperty([])  # [(couleur_remplissage, couleur_bord, libellé), …]
    label_color = ColorProperty(theme.MUTED)
    dot_size = NumericProperty(dp(26))

    def __init__(self, **kw):
        kw.setdefault("size_hint_y", None)
        kw.setdefault("height", dp(46))
        super().__init__(**kw)
        self.bind(pos=self._draw, size=self._draw, dots=self._draw)

    def _draw(self, *_):
        from kivy.core.text import Label as CoreLabel

        self.canvas.clear()
        n = len(self.dots)
        if not n:
            return
        slot = self.width / n
        d = min(self.dot_size, slot * 0.7)
        with self.canvas:
            for i, (fill, border, label) in enumerate(self.dots):
                cx = self.x + slot * (i + 0.5)
                cy = self.top - d / 2 - dp(2)
                Color(*border)
                Ellipse(pos=(cx - d / 2, cy - d / 2), size=(d, d))
                Color(*fill)
                Ellipse(pos=(cx - d / 2 + dp(2), cy - d / 2 + dp(2)), size=(d - dp(4), d - dp(4)))
                if label:
                    cl = CoreLabel(text=label, font_size=dp(11))
                    cl.refresh()
                    Color(*self.label_color)
                    tex = cl.texture
                    from kivy.graphics import Rectangle

                    Rectangle(texture=tex, pos=(cx - tex.width / 2, self.y), size=tex.size)


class StatTile(Card):
    def __init__(self, value="", label="", **kw):
        super().__init__(**kw)
        self.padding = (dp(14), dp(12))
        self.spacing = dp(2)
        self.value_label = Label(text=value, color=theme.INK, font_size="22sp", bold=True,
                                 size_hint_y=None, height=dp(30), halign="left", valign="middle")
        self.value_label.bind(size=lambda w, s: setattr(w, "text_size", s))
        self.caption = Label(text=label, color=theme.MUTED, font_size="12sp",
                             size_hint_y=None, height=dp(18), halign="left", valign="middle")
        self.caption.bind(size=lambda w, s: setattr(w, "text_size", s))
        self.add_widget(self.value_label)
        self.add_widget(self.caption)

    def set(self, value, label=None):
        self.value_label.text = value
        if label is not None:
            self.caption.text = label


def confirm(title, message, actions):
    """Fenêtre modale simple. ``actions`` = [(libellé, callback, principal?), …]."""
    view = ModalView(size_hint=(0.88, None), auto_dismiss=False,
                     overlay_color=(0, 0, 0, 0.45), background_color=(0, 0, 0, 0))
    card = Card()
    card.add_widget(Label(text=title, color=theme.INK, bold=True, font_size="18sp",
                          size_hint_y=None, height=dp(30)))
    msg = Label(text=message, color=theme.MUTED, font_size="14sp", size_hint_y=None, halign="center")
    msg.bind(width=lambda w, v: setattr(w, "text_size", (v, None)),
             texture_size=lambda w, s: setattr(w, "height", s[1]))
    card.add_widget(msg)
    for label, cb, main in actions:
        maker = primary if main else secondary

        def run(cb=cb):
            view.dismiss()
            if cb:
                cb()

        card.add_widget(maker(label, run))
    view.add_widget(card)
    card.bind(minimum_height=lambda w, h: setattr(view, "height", h))
    view.open()
    return view


def ask_text(title, message, initial, on_ok, ok_label="Valider", cancel_label="Annuler",
             on_cancel=None):
    """Fenêtre de saisie d'un texte (nom d'une partition…). ``on_ok(texte)`` reçoit
    le texte sans espaces superflus ; tant qu'il est vide, la fenêtre reste ouverte.
    ``on_cancel`` est appelé si l'on annule."""
    from kivy.uix.textinput import TextInput

    view = ModalView(size_hint=(0.9, None), auto_dismiss=False, overlay_color=(0, 0, 0, 0.45),
                     background_color=(0, 0, 0, 0), pos_hint={"top": 0.92})
    card = Card()
    card.add_widget(Label(text=title, color=theme.INK, bold=True, font_size="18sp",
                          size_hint_y=None, height=dp(30)))
    if message:
        msg = Label(text=message, color=theme.MUTED, font_size="14sp", size_hint_y=None,
                    halign="center")
        msg.bind(width=lambda w, v: setattr(w, "text_size", (v, None)),
                 texture_size=lambda w, s: setattr(w, "height", s[1]))
        card.add_widget(msg)
    field = TextInput(text=initial, multiline=False, write_tab=False, size_hint_y=None,
                      height=dp(46), font_size="16sp", padding=(dp(10), dp(12)),
                      background_color=theme.PAPER, foreground_color=theme.INK,
                      cursor_color=theme.ACCENT)
    card.add_widget(field)

    def ok(*_):
        text = field.text.strip()
        if not text:
            field.focus = True
            return
        view.dismiss()
        on_ok(text)

    def cancel(*_):
        view.dismiss()
        if on_cancel:
            on_cancel()

    field.bind(on_text_validate=ok)
    card.add_widget(primary(ok_label, ok))
    if cancel_label:
        card.add_widget(secondary(cancel_label, cancel))
    view.add_widget(card)
    card.bind(minimum_height=lambda w, h: setattr(view, "height", h))
    view.open()

    def focus(*_):
        field.focus = True
        field.select_all()

    Clock.schedule_once(focus, 0.15)
    return view


def app():
    return App.get_running_app()


class GearButton(ButtonBehavior, Widget):
    """Petit engrenage dessiné (la police Roboto n'a pas le symbole ⚙)."""

    color = ColorProperty(theme.INK)
    teeth = 8

    def __init__(self, **kw):
        kw.setdefault("size_hint", (None, None))
        kw.setdefault("size", (dp(44), dp(44)))
        kw.setdefault("pos_hint", {"center_y": 0.5})
        super().__init__(**kw)
        self.bind(pos=self._draw, size=self._draw, color=self._draw, state=self._draw)
        self._draw()

    def _draw(self, *_):
        import math
        from kivy.graphics import Line
        self.canvas.clear()
        cx, cy = self.center
        r = dp(6.5)
        with self.canvas:
            if self.state == "down":
                Color(*theme.with_alpha(self.color, 0.08))
                Ellipse(pos=(cx - dp(20), cy - dp(20)), size=(dp(40), dp(40)))
            Color(*self.color)
            Line(circle=(cx, cy, r), width=dp(2.2))
            for i in range(self.teeth):
                angle = 2 * math.pi * i / self.teeth
                dx, dy = math.cos(angle), math.sin(angle)
                Line(points=[cx + dx * (r + dp(1)), cy + dy * (r + dp(1)),
                             cx + dx * (r + dp(4.5)), cy + dy * (r + dp(4.5))],
                     width=dp(2.1), cap="square")


class ChevronButton(ButtonBehavior, Widget):
    """Chevron dessiné : vers le bas (``up=False``) ou vers le haut."""

    up = BooleanProperty(False)
    color = ColorProperty(theme.MUTED)

    def __init__(self, **kw):
        kw.setdefault("size_hint", (None, None))
        kw.setdefault("size", (dp(44), dp(36)))
        kw.setdefault("pos_hint", {"center_y": 0.5})
        super().__init__(**kw)
        self.bind(pos=self._draw, size=self._draw, up=self._draw, color=self._draw,
                  state=self._draw)
        self._draw()

    def _draw(self, *_):
        from kivy.graphics import Line
        self.canvas.clear()
        cx, cy = self.center
        w, h = dp(8), dp(4.5)
        tip, base = (cy + h, cy - h) if self.up else (cy - h, cy + h)
        with self.canvas:
            if self.state == "down":
                Color(*theme.with_alpha(theme.INK, 0.08))
                RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(10)])
            Color(*self.color)
            Line(points=[cx - w, base, cx, tip, cx + w, base], width=dp(2), joint="round",
                 cap="round")


class ModeIcon(Widget):
    """Petite icône dessinée sur une pastille arrondie (types d'exercice, partitions, aide).

    ``kind`` : ``timed`` (sablier), ``scroll`` (notes qui défilent), ``count`` (liste de
    notes), ``tempo`` (métronome), ``score`` (partition) ou ``help`` (point d'interrogation).
    """

    kind = StringProperty("")
    color = ColorProperty(theme.ACCENT)
    tile = ColorProperty(theme.ACCENT_SOFT)

    def __init__(self, **kw):
        kw.setdefault("size_hint", (None, None))
        kw.setdefault("size", (dp(44), dp(44)))
        super().__init__(**kw)
        self.bind(pos=self._draw, size=self._draw, kind=self._draw, color=self._draw,
                  tile=self._draw)
        self._draw()

    def _draw(self, *_):
        from kivy.graphics import Line

        self.canvas.clear()
        with self.canvas:
            Color(*self.tile)
            RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(12)])
            Color(*self.color)
            draw = getattr(self, f"_draw_{self.kind}", None)
            if draw:
                draw(Line, *self.center, dp(1.8))

    def _head(self, x, y, r=dp(3.2)):
        Ellipse(pos=(x - r * 1.2, y - r), size=(r * 2.4, r * 2))

    def _draw_timed(self, Line, cx, cy, lw):  # sablier
        from kivy.graphics import Triangle

        w, h = dp(7), dp(10)
        Line(points=[cx - w - dp(2), cy + h, cx + w + dp(2), cy + h], width=lw, cap="round")
        Line(points=[cx - w - dp(2), cy - h, cx + w + dp(2), cy - h], width=lw, cap="round")
        Line(points=[cx - w, cy + h, cx, cy, cx + w, cy + h], width=lw, joint="round")
        Line(points=[cx - w, cy - h, cx, cy, cx + w, cy - h], width=lw, joint="round")
        Triangle(points=[cx - w * 0.55, cy - h + dp(1.5), cx + w * 0.55, cy - h + dp(1.5),
                         cx, cy - h * 0.35])

    def _draw_scroll(self, Line, cx, cy, lw):  # notes qui défilent vers la gauche
        for i, dy in enumerate((dp(-1), dp(5), dp(1))):
            self._head(cx - dp(7) + i * dp(7), cy + dy)
        y = cy - dp(8)
        Line(points=[cx + dp(10), y, cx - dp(10), y], width=lw, cap="round")
        Line(points=[cx - dp(6), y + dp(4), cx - dp(10), y, cx - dp(6), y - dp(4)],
             width=lw, cap="round", joint="round")

    def _draw_count(self, Line, cx, cy, lw):  # liste de notes à trouver
        for i in range(3):
            y = cy + dp(7) - i * dp(7)
            self._head(cx - dp(6), y, dp(2.6))
            Line(points=[cx - dp(1), y, cx + dp(10), y], width=lw, cap="round")

    def _draw_tempo(self, Line, cx, cy, lw):  # métronome
        w, h = dp(8), dp(10)
        Line(points=[cx - w, cy - h, cx + w, cy - h, cx + w * 0.4, cy + h, cx - w * 0.4, cy + h],
             width=lw, close=True, joint="round")
        Line(points=[cx, cy - h * 0.55, cx + dp(7), cy + h * 0.9], width=lw, cap="round")
        Ellipse(pos=(cx + dp(1.6), cy + dp(0.5)), size=(dp(4.5), dp(4.5)))

    def _draw_score(self, Line, cx, cy, lw):  # page de partition
        w, h, f = dp(8.5), dp(11), dp(4)
        Line(points=[cx - w, cy - h, cx + w, cy - h, cx + w, cy + h - f, cx + w - f, cy + h,
                     cx - w, cy + h], width=lw, close=True, joint="round")
        for i in range(3):
            y = cy + dp(4) - i * dp(4)
            Line(points=[cx - w + dp(3.5), y, cx + w - dp(3.5), y], width=dp(1))
        self._head(cx + dp(1), cy - dp(6), dp(2.4))

    def _draw_help(self, Line, cx, cy, lw):  # point d'interrogation
        from kivy.core.text import Label as CoreLabel
        from kivy.graphics import Rectangle

        Line(circle=(cx, cy, dp(11)), width=lw)
        cl = CoreLabel(text="?", font_size=dp(15), bold=True)
        cl.refresh()
        tex = cl.texture
        Rectangle(texture=tex, pos=(cx - tex.width / 2, cy - tex.height / 2), size=tex.size)
