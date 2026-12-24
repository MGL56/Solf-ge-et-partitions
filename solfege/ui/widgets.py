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
        font_size: root.title_size
        max_lines: 2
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


# Icônes au trait : une seule épaisseur partout. Kivy attend la demi-épaisseur (``width``),
# le trait visible fait donc le double.
ICON_STROKE = 0.8  # dp


class TaskButton(AppButton):
    """Bouton avec une petite icône au trait, de la couleur du texte, à sa gauche.

    ``icon`` : ``read`` (touches de piano) ou ``write`` (crayon sur une ligne de portée).
    """

    ICONS = ("read", "write")
    icon = StringProperty("")

    def __init__(self, **kw):
        # La marge gauche décale le texte pour que l'ensemble icône + texte soit centré.
        kw.setdefault("padding", (dp(28), 0, 0, 0))
        super().__init__(**kw)
        self.bind(pos=self._draw_icon, size=self._draw_icon, fg=self._draw_icon,
                  text=self._draw_icon, font_size=self._draw_icon, icon=self._draw_icon)
        self._draw_icon()

    def _draw_icon(self, *_):
        from kivy.core.text import Label as CoreLabel
        from kivy.graphics import Line

        text_w = CoreLabel(font_size=self.font_size, bold=self.bold,
                           font_name=self.font_name).get_extents(self.text)[0]
        # Icône de 20 dp de large, séparée du texte par 8 dp.
        cx = self.center_x + dp(14) - text_w / 2 - dp(18)
        self.canvas.after.clear()
        with self.canvas.after:
            Color(*self.fg)
            getattr(self, f"_draw_{self.icon}")(Line, cx, self.center_y)

    def _draw_read(self, Line, cx, cy):  # trois touches blanches, deux noires
        w, h, lw = dp(9), dp(7.5), dp(ICON_STROKE)
        Line(rounded_rectangle=(cx - w, cy - h, 2 * w, 2 * h, dp(2.5)), width=lw)
        for dx in (-dp(3), dp(3)):
            Line(points=[cx + dx, cy - h, cx + dx, cy], width=lw)
            RoundedRectangle(pos=(cx + dx - dp(1.5), cy - dp(0.5)), size=(dp(3), h + dp(0.5)),
                             radius=[dp(0.8)])

    def _draw_write(self, Line, cx, cy):
        draw_pencil(Line, cx, cy)


class RunButton(AppButton):
    """Lance ou arrête un passage. ``mode`` : ``start`` (« Commencer »), ``stop``
    (« Arrêter ») ou ``replay`` (flèche en boucle, passage déjà joué)."""

    TITLES = {"start": "Commencer", "stop": "Arrêter", "replay": ""}
    mode = StringProperty("start")

    def __init__(self, on_release, **kw):
        super().__init__(text=self.TITLES["start"], **kw)
        self.bind(on_release=lambda *_: on_release())
        self.bind(pos=self._draw_loop, size=self._draw_loop, mode=self._draw_loop)

    def _draw_loop(self, *_):
        from kivy.graphics import Line, Triangle

        self.text = self.TITLES[self.mode]
        self.canvas.after.clear()
        if self.mode != "replay":
            return
        cx, cy, r = self.center_x, self.center_y, dp(10)
        with self.canvas.after:
            Color(*self.fg)
            Line(circle=(cx, cy, r, 65, 360), width=dp(1.2), cap="round")
            Triangle(points=[cx - dp(1), cy + r - dp(5), cx - dp(1), cy + r + dp(5),
                             cx + dp(6), cy + r])


def draw_pencil(Line, cx, cy):
    """Crayon incliné sur une ligne, au trait."""
    def pt(along, across):  # repère du crayon : pointe en bas à gauche, axe à 45°
        k = 0.7071
        return (cx - dp(6) + dp(along - across) * k, cy - dp(5) + dp(along + across) * k)

    lw = dp(ICON_STROKE)
    body = [pt(0, 0), pt(4.5, 2.4), pt(17, 2.4), pt(17, -2.4), pt(4.5, -2.4)]
    Line(points=[v for p in body for v in p], width=lw, close=True, joint="round")
    Line(points=[cx - dp(1), cy - dp(8), cx + dp(8), cy - dp(8)], width=lw, cap="round")


class TopBar(BoxLayout):
    title = StringProperty("")
    title_size = NumericProperty("19sp")


class Segmented(BoxLayout):
    """Sélecteur à choix unique (ou multiple avec ``multi=True``).

    Les valeurs ``read`` et ``write`` (Lecture / Écriture) reçoivent une icône.
    """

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
            kw = dict(text=label, font_size="14sp", radius=dp(10), height=self.height)
            b = TaskButton(icon=val, **kw) if val in TaskButton.ICONS else AppButton(**kw)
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


class SeekBar(Widget):
    """Progression d'un lecteur audio : toucher ou glisser pour se déplacer.
    ``on_seek(valeur)`` est envoyé au lâcher, entre 0 et 1."""

    value = NumericProperty(0)
    dragging = BooleanProperty(False)

    __events__ = ("on_seek",)

    def __init__(self, **kw):
        super().__init__(**kw)
        self.bind(pos=self._draw, size=self._draw, value=self._draw, dragging=self._draw)
        self._draw()

    def _draw(self, *_):
        self.canvas.clear()
        margin, h = dp(8), dp(4)
        x0, width = self.x + margin, max(1, self.width - 2 * margin)
        x = x0 + width * max(0.0, min(1.0, self.value))
        r = dp(9) if self.dragging else dp(7)
        with self.canvas:
            Color(*theme.BORDER)
            RoundedRectangle(pos=(x0, self.center_y - h / 2), size=(width, h), radius=[h / 2])
            Color(*theme.ACCENT)
            RoundedRectangle(pos=(x0, self.center_y - h / 2), size=(max(h, x - x0), h),
                             radius=[h / 2])
            Ellipse(pos=(x - r, self.center_y - r), size=(2 * r, 2 * r))

    def _move(self, touch):
        margin = dp(8)
        self.value = max(0.0, min(1.0, (touch.x - self.x - margin)
                                  / max(1, self.width - 2 * margin)))

    def on_touch_down(self, touch):
        if self.dragging or not self.collide_point(*touch.pos):
            return super().on_touch_down(touch)
        touch.grab(self)
        self.dragging = True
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
        self._move(touch)
        self.dragging = False
        self.dispatch("on_seek", self.value)
        return True

    def on_seek(self, value):
        pass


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
    # Trop haute pour l'écran (menu long en paysage), la fenêtre défile.
    from kivy.core.window import Window
    from kivy.uix.scrollview import ScrollView
    card.size_hint_y = None
    scroll = ScrollView(do_scroll_x=False, bar_width=dp(3))
    scroll.add_widget(card)
    view.add_widget(scroll)

    def fit(*_):
        card.height = card.minimum_height
        view.height = min(card.height, Window.height * 0.94)

    card.bind(minimum_height=fit)
    fit()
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


class PencilButton(ButtonBehavior, Widget):
    """Crayon : passe en mode correction. ``active`` : mode en cours."""

    active = BooleanProperty(False)

    def __init__(self, **kw):
        kw.setdefault("size_hint", (None, None))
        kw.setdefault("size", (dp(44), dp(44)))
        kw.setdefault("pos_hint", {"center_y": 0.5})
        super().__init__(**kw)
        self.bind(pos=self._draw, size=self._draw, active=self._draw, state=self._draw)
        self._draw()

    def _draw(self, *_):
        from kivy.graphics import Line
        self.canvas.clear()
        cx, cy = self.center
        with self.canvas:
            if self.active or self.state == "down":
                Color(*(theme.ACCENT if self.active else theme.with_alpha(theme.INK, 0.08)))
                Ellipse(pos=(cx - dp(18), cy - dp(18)), size=(dp(36), dp(36)))
            Color(*(theme.WHITE if self.active else theme.INK))
            draw_pencil(Line, cx, cy)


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
    notes), ``tempo`` (métronome), ``score`` (partition), ``path`` (parcours), ``help``
    (point d'interrogation), ``piano`` (touches), ``notes`` (croches), ``book`` (livre
    ouvert), ``stats`` (histogramme), ``plan`` (calendrier) ou
    ``settings`` (curseurs de réglage).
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
                draw(Line, *self.center, dp(ICON_STROKE))

    def _dot(self, x, y, r=dp(1.8)):
        Ellipse(pos=(x - r, y - r), size=(r * 2, r * 2))

    def _draw_timed(self, Line, cx, cy, lw):  # sablier
        w, h = dp(6), dp(9)
        for y in (cy - h, cy + h):
            Line(points=[cx - w - dp(2), y, cx + w + dp(2), y], width=lw, cap="round")
        for d in (-h, h):
            Line(points=[cx - w, cy + d, cx, cy, cx + w, cy + d], width=lw, joint="round")

    def _draw_scroll(self, Line, cx, cy, lw):  # notes qui défilent vers la gauche
        for dx, dy in ((-7, 2), (0, 7), (7, 4)):
            self._dot(cx + dp(dx), cy + dp(dy))
        y = cy - dp(6)
        Line(points=[cx + dp(9), y, cx - dp(9), y], width=lw, cap="round")
        Line(points=[cx - dp(5.5), y + dp(3.5), cx - dp(9), y, cx - dp(5.5), y - dp(3.5)],
             width=lw, cap="round", joint="round")

    def _draw_count(self, Line, cx, cy, lw):  # liste de notes à trouver
        for dy in (dp(6.5), 0, -dp(6.5)):
            self._dot(cx - dp(8), cy + dy, dp(1.6))
            Line(points=[cx - dp(2.5), cy + dy, cx + dp(9), cy + dy], width=lw, cap="round")

    def _draw_tempo(self, Line, cx, cy, lw):  # métronome
        w, h = dp(7.5), dp(9)
        Line(points=[cx - w, cy - h, cx + w, cy - h, cx + w * 0.4, cy + h, cx - w * 0.4, cy + h],
             width=lw, close=True, joint="round")
        Line(points=[cx, cy - dp(4), cx + dp(8), cy + dp(6)], width=lw, cap="round")

    def _draw_score(self, Line, cx, cy, lw):  # page portant une note
        w, h, f = dp(7.5), dp(10), dp(4.5)
        Line(points=[cx - w, cy - h, cx + w, cy - h, cx + w, cy + h - f, cx + w - f, cy + h,
                     cx - w, cy + h], width=lw, close=True, joint="round")
        self._dot(cx - dp(1), cy - dp(4), dp(2.2))
        Line(points=[cx + dp(1), cy - dp(4), cx + dp(1), cy + dp(4)], width=lw, cap="round")

    def _draw_path(self, Line, cx, cy, lw):  # marches montantes vers une note
        s = dp(6)
        x0, y0 = cx - 1.5 * s, cy - dp(8)
        Line(points=[x0, y0, x0 + s, y0, x0 + s, y0 + s, x0 + 2 * s, y0 + s, x0 + 2 * s,
                     y0 + 2 * s, x0 + 3 * s, y0 + 2 * s], width=lw, cap="round", joint="round")
        self._dot(x0 + 2.5 * s, y0 + 2 * s + dp(4.5))

    def _draw_piano(self, Line, cx, cy, lw):  # trois touches blanches, deux noires
        w, h = dp(10), dp(8.5)
        Line(rounded_rectangle=(cx - w, cy - h, 2 * w, 2 * h, dp(2.5)), width=lw)
        for dx in (-w / 3, w / 3):
            Line(points=[cx + dx, cy - h, cx + dx, cy - dp(1)], width=lw)
            Line(points=[cx + dx, cy + dp(1), cx + dx, cy + h - dp(1.5)], width=dp(2))

    def _draw_notes(self, Line, cx, cy, lw):  # deux croches reliées
        x0, x1, y0, y1 = cx - dp(4), cx + dp(8), cy - dp(6.5), cy - dp(4.5)
        for x, y in ((x0, y0), (x1, y1)):
            self._dot(x - dp(2.4), y, dp(3))
        Line(points=[x0, y0, x0, cy + dp(6), x1, cy + dp(8.5), x1, y1], width=lw,
             cap="round", joint="round")

    def _draw_book(self, Line, cx, cy, lw):  # livre ouvert
        w, h = dp(10), dp(7)
        for d in (-w, w):
            Line(points=[cx, cy - h, cx + d, cy - h + dp(2.5), cx + d, cy + h + dp(1), cx,
                         cy + h - dp(1.5)], width=lw, cap="round", joint="round")
        Line(points=[cx, cy - h, cx, cy + h - dp(1.5)], width=lw, cap="round")

    def _draw_stats(self, Line, cx, cy, lw):  # trois barres
        base = cy - dp(8)
        for dx, h in ((-7, 6), (0, 11), (7, 16)):
            Line(points=[cx + dp(dx), base, cx + dp(dx), base + dp(h)], width=lw, cap="round")

    def _draw_plan(self, Line, cx, cy, lw):  # calendrier, un jour marqué
        w, h = dp(9), dp(8.5)
        cy -= dp(1)
        Line(rounded_rectangle=(cx - w, cy - h, 2 * w, 2 * h, dp(3)), width=lw)
        Line(points=[cx - w, cy + dp(3.5), cx + w, cy + dp(3.5)], width=lw)
        for dx in (-dp(4.5), dp(4.5)):
            Line(points=[cx + dx, cy + h - dp(2), cx + dx, cy + h + dp(2)], width=lw, cap="round")
        self._dot(cx + dp(4), cy - dp(3.5), dp(1.6))

    def _draw_settings(self, Line, cx, cy, lw):  # deux curseurs de réglage
        r, w = dp(2.8), dp(9)
        for dy, dx in ((4.5, 3.5), (-4.5, -3.5)):
            y, x = cy + dp(dy), cx + dp(dx)
            Line(points=[cx - w, y, x - r, y], width=lw, cap="round")
            Line(points=[x + r, y, cx + w, y], width=lw, cap="round")
            Line(circle=(x, y, r), width=lw)

    def _draw_help(self, Line, cx, cy, lw):  # point d'interrogation
        Line(circle=(cx, cy, dp(10)), width=lw)
        # Boucle du « ? » : de la gauche au bas en passant par le haut, puis la hampe.
        r, y = dp(3), cy + dp(2.2)
        Line(circle=(cx, y, r, -80, 150), width=lw, cap="round")
        Line(points=[cx + r * 0.5, y - r * 0.866, cx, y - r * 1.25, cx, y - r * 1.6],
             width=lw, cap="round", joint="round")
        self._dot(cx, cy - dp(5.4), dp(1.1))
