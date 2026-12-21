"""Composants d'interface réutilisables (cartes, boutons, sélecteurs…)."""
from kivy.animation import Animation
from kivy.app import App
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


def app():
    return App.get_running_app()
