"""Composants d'interface réutilisables (cartes, boutons, sélecteurs…)."""
import os
from time import time

from kivy.animation import Animation
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, Rectangle, RoundedRectangle
from kivy.lang import Builder
from kivy.metrics import dp, sp
from kivy.properties import (
    BooleanProperty, ColorProperty, DictProperty, ListProperty, NumericProperty, ObjectProperty,
    StringProperty,
)
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

from ..core.i18n import N_, Table, tr
from ..platform import display
from . import theme
from .text_field import TextField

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
        id: title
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
    bg = ColorProperty()

    def __init__(self, **kw):
        kw.setdefault("bg", theme.CARD)
        super().__init__(**kw)


class AppButton(ButtonBehavior, Label):
    bg = ColorProperty()
    fg = ColorProperty()
    border_color = ColorProperty((0, 0, 0, 0))
    radius = NumericProperty(dp(12))
    _shade = ColorProperty()

    def __init__(self, **kw):
        kw.setdefault("bg", theme.ACCENT)
        kw.setdefault("fg", theme.ON_ACCENT)
        super().__init__(**kw)
        if self.text and self.size_hint_x is None and ("width" in kw or "size" in kw):
            self._widen()
        self.bind(bg=self._update_shade, state=self._update_shade)
        self._update_shade()

    def _widen(self):
        """Largeur fixe, choisie pour le texte français : s'élargit si une traduction est plus longue."""
        from kivy.core.text import Label as CoreLabel

        text = CoreLabel(font_size=self.font_size, bold=self.bold, font_name=self.font_name)
        icon = dp(28) if getattr(self, "icon", "") else 0
        self.width = max(self.width, text.get_extents(self.text)[0] + dp(16) + icon)

    def _update_shade(self, *_):
        r, g, b, a = self.bg
        if self.state == "down":
            k = 0.88 if (r + g + b) > 0.3 or a == 0 else 1.25
            self._shade = (min(1, r * k), min(1, g * k), min(1, b * k), a if a else 0.08)
        else:
            self._shade = (r, g, b, a)


def fit_words(lbl, margin=0):
    """Réduit le texte de ``lbl`` quand un mot est plus large que lui, plutôt que de le couper."""
    from kivy.core.text import Label as CoreLabel

    largest = lbl.font_size

    def fit(*_):
        room, size = lbl.width - lbl.padding[0] - lbl.padding[2] - margin, largest
        if room <= dp(16):  # pas encore placé
            return
        while size > sp(10) and any(
                CoreLabel(font_size=size, bold=lbl.bold, font_name=lbl.font_name)
                .get_extents(word)[0] > room for word in lbl.text.split()):
            size -= sp(1)
        lbl.font_size = size

    lbl.bind(width=fit)
    return lbl


def primary(text, on_release=None, icon="", **kw):
    """Bouton de couleur. ``icon`` : une clé de ``MODE_ICONS``, dessinée à gauche du texte."""
    b = IconButton(text=text, icon=icon, **kw) if icon else AppButton(text=text, **kw)
    if "height" not in kw:  # texte sur plusieurs lignes : le bouton grandit
        b.bind(texture_size=lambda w, s: setattr(w, "height", max(dp(48), s[1] + dp(16))))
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
FLAG = "flag_"  # suivi du code de la langue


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


def draw_check(cx, cy, size, disc, mark):
    """Coche dans un disque de diamètre ``size``."""
    from kivy.graphics import Ellipse, Line

    k = size / 32  # dessin prévu pour un disque de 32
    Color(*disc)
    Ellipse(pos=(cx - size / 2, cy - size / 2), size=(size, size))
    Color(*mark)
    Line(points=[cx - 7 * k, cy, cx - 2 * k, cy - 5 * k,
                 cx + 7 * k, cy + 6 * k],
         width=dp(1.3), joint="round", cap="round")


class DoneMark(Widget):
    """Coche verte d'un exercice terminé, au milieu de la place donnée."""

    def __init__(self, **kw):
        super().__init__(**kw)
        self.bind(pos=self._draw, size=self._draw)

    def _draw(self, *_):
        self.canvas.clear()
        with self.canvas:
            draw_check(self.center_x, self.center_y, dp(24), theme.GOOD, theme.ON_ACCENT)


class IconButton(AppButton):
    """Bouton avec une icône à gauche du texte (``icon`` : une clé de ``MODE_ICONS``, dans la
    couleur du texte) et une coche à droite quand ``checked`` est vrai. ``above`` place l'icône
    au-dessus du texte."""

    icon = StringProperty("")
    above = BooleanProperty(False)
    checked = BooleanProperty(False)

    def __init__(self, **kw):
        super().__init__(**kw)
        self.bind(**dict.fromkeys(("pos", "size", "bg", "fg", "text", "font_size", "icon",
                                   "checked", "above"), self._draw_marks))
        self._draw_marks()

    def _draw_marks(self, *_):
        from kivy.core.text import Label as CoreLabel

        self.canvas.after.clear()
        if self.icon and self.above:  # 24 dp de haut, 3 dp au-dessus du texte
            self.padding = (0, dp(27), 0, 0)
            text_h = CoreLabel(font_size=self.font_size, bold=self.bold,
                               font_name=self.font_name).get_extents(self.text)[1]
            with self.canvas.after:
                draw_mode_icon(self.icon, self.center_x, self.center_y + (text_h + dp(3)) / 2,
                               dp(26), self.fg)
            return
        # Les marges décalent le texte pour que l'ensemble icône + texte + coche soit centré.
        left, right = dp(28) if self.icon else 0, dp(26) if self.checked else 0
        self.padding = (left, 0, right, 0)
        text_w = CoreLabel(font_size=self.font_size, bold=self.bold,
                           font_name=self.font_name).get_extents(self.text)[0]
        # Sur plusieurs lignes, ou raccourci, le texte prend toute la largeur.
        half = min(text_w, max(0, self.width - dp(12) - left - right)) / 2
        cx = self.center_x + (left - right) / 2  # milieu du texte
        with self.canvas.after:
            if self.icon:  # 20 dp de large, séparée du texte par 8 dp
                draw_mode_icon(self.icon, cx - half - dp(18) if self.text else self.center_x,
                               self.center_y, dp(22), self.fg)
            if self.checked:  # 18 dp de large, séparée du texte par 8 dp
                # Sur un bouton de couleur, le vert se verrait mal : la coche prend la couleur
                # du texte.
                plain = self.bg == list(theme.CARD)
                draw_check(cx + half + dp(17), self.center_y, dp(18),
                           theme.GOOD if plain else self.fg, theme.ON_ACCENT if plain else self.bg)


class RunButton(IconButton):
    """Lance ou arrête un passage. ``mode`` : ``start`` (« Commencer »), ``stop``
    (« Arrêter ») ou ``replay`` (flèche en boucle, passage déjà joué)."""

    TITLES = Table({"start": "Commencer", "stop": "Arrêter", "replay": ""})
    ICONS = {"start": "play", "stop": "stop", "replay": ""}
    mode = StringProperty("start")

    def __init__(self, on_release, **kw):
        super().__init__(text=self.TITLES["start"], icon=self.ICONS["start"], **kw)
        self.bind(on_release=lambda *_: on_release())

    def on_mode(self, *_):
        self.icon = self.ICONS[self.mode]
        self.text = self.TITLES[self.mode]
        self._draw_marks()

    def _draw_marks(self, *_):
        from kivy.graphics import Line, Triangle

        super()._draw_marks()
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
    cx -= dp(1)  # le trait du bas dépasse à droite : sans cela, le dessin paraît décalé
    def pt(along, across):  # repère du crayon : pointe en bas à gauche, axe à 45°
        k = 0.7071
        return (cx - dp(6) + dp(along - across) * k, cy - dp(5) + dp(along + across) * k)

    lw = dp(ICON_STROKE)
    body = [pt(0, 0), pt(4.5, 2.4), pt(17, 2.4), pt(17, -2.4), pt(4.5, -2.4)]
    Line(points=[v for p in body for v in p], width=lw, close=True, joint="round")
    Line(points=[cx - dp(1), cy - dp(8), cx + dp(8), cy - dp(8)], width=lw, cap="round")


def draw_printer(Line, cx, cy):
    """Imprimante au trait : la feuille qui entre, le boîtier, la feuille qui sort."""
    def line(*points, **kw):
        Line(points=[v for x, y in points for v in (cx + dp(x), cy + dp(y))],
             width=dp(ICON_STROKE), joint="round", cap="round", **kw)

    line((-5, 4), (-5, 9), (5, 9), (5, 4))
    line((-5, -4), (-9, -4), (-9, 4), (9, 4), (9, -4), (5, -4))
    line((-5, -1), (5, -1), (5, -9), (-5, -9), close=True)


class TopBar(BoxLayout):
    title = StringProperty("")
    title_size = NumericProperty("19sp")
    title_tap = ObjectProperty(None, allownone=True)  # appelé quand on touche le titre
    field = None  # saisie en cours (``edit_title``)

    def edit_title(self, on_ok):
        """Remplace le titre par un champ, sur toute la largeur. ``on_ok(texte)`` si le nom change."""
        if self.field:
            return
        title = self.ids.title.__self__
        # Le titre et les boutons à sa droite, dans l'ordre d'affichage.
        hidden = self.children[self.children.index(title)::-1]

        def done(text):
            self.field = None
            self.remove_widget(field)
            for w in hidden:
                self.add_widget(w)
            if text:
                on_ok(text)

        field = self.field = NameField(self.title, done, pos_hint={"center_y": 0.5})
        for w in hidden:
            self.remove_widget(w)
        self.add_widget(field)

    def on_touch_up(self, touch):
        title = self.ids.title
        if self.title_tap and not self.field and title.collide_point(*touch.opos) and title.collide_point(*touch.pos):
            self.title_tap()
            return True
        return super().on_touch_up(touch)


def draw_glyph(char, cx, cy, size, color):
    """Dessine un signe de la police Icons, centré."""
    from kivy.core.text import Label as CoreLabel

    text = CoreLabel(text=char, font_name="Icons", font_size=size)
    text.refresh()
    tex = text.texture
    Color(*color)
    Rectangle(texture=tex, size=tex.size,
              pos=(round(cx - tex.width / 2), round(cy - tex.height / 2)))


class Segmented(BoxLayout):
    """Sélecteur à choix unique (ou multiple avec ``multi=True``).

    Les valeurs ``read`` et ``write`` (Lecture / Écriture) reçoivent une icône. ``icons`` en
    donne une aux autres : ``{valeur: clé de MODE_ICONS}``, au-dessus du texte avec
    ``above=True`` (boutons plus hauts).
    """

    options = ListProperty([])  # [(valeur, libellé), …]
    value = ObjectProperty(None)
    values = ListProperty([])  # mode multiple
    multi = BooleanProperty(False)
    icons = DictProperty({})
    above = BooleanProperty(False)

    def __init__(self, **kw):
        kw.setdefault("spacing", dp(6))
        kw.setdefault("size_hint_y", None)
        kw.setdefault("height", dp(62) if kw.get("above") else dp(42))
        super().__init__(**kw)
        self._trigger_fit = Clock.create_trigger(self._fit_text, -1)
        self.bind(options=self._build, value=self._refresh, values=self._refresh)
        self._build()

    def _fit_text(self, *_):
        """Réduit le texte, le même pour tous, si un mot ou une ligne dépasse d'un bouton."""
        from kivy.core.text import Label as CoreLabel

        def fits(b, size):
            width = b.width - dp(12)
            kw = dict(font_size=size, bold=b.bold, font_name=b.font_name)
            words = CoreLabel(**kw)
            if any(words.get_extents(w)[0] > width - b.padding[0] - b.padding[2]
                   for w in b.text.split()):
                return False
            lines = CoreLabel(text=b.text, text_size=(width, None), padding=b.padding, **kw)
            lines.refresh()
            return lines.texture.height <= b.height - dp(2)

        texts = [b for b in self._buttons if b.text]
        size, smallest = sp(14), dp(10)
        while size > smallest and not all(fits(b, size) for b in texts):
            size = max(smallest, size - dp(1))
        for b in texts:
            b.font_size = size

    def _build(self, *_):
        self.clear_widgets()
        self._buttons = []
        for val, label in self.options:
            kw = dict(text=label, font_size="14sp", radius=dp(10), height=self.height)
            if val in TaskButton.ICONS:
                b = TaskButton(icon=val, **kw)
            elif val in self.icons:
                b = IconButton(icon=self.icons[val], above=self.above, **kw)
            else:
                b = AppButton(**kw)
            b.bind(on_release=lambda _b, v=val: self._select(v))
            b.value = val
            b.bind(size=self._trigger_fit)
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
            b.fg = theme.ON_ACCENT if on else theme.INK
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
        self.label.bind(width=self._fit_text)
        self._refresh()

    def _refresh(self, *_):
        self.label.text = self.fmt(self.value)
        self._fit_text()

    def _fit_text(self, *_):
        """Réduit le texte s'il touche les boutons (écran étroit)."""
        from kivy.core.text import Label as CoreLabel

        size, smallest = sp(17), sp(11)
        width = CoreLabel(font_size=size, bold=True,
                          font_name=self.label.font_name).get_extents(self.label.text)[0]
        if width > self.label.width > 0:
            size = max(smallest, int(size * self.label.width / width))
        self.label.font_size = size

    def increment(self):
        v = self.value + self.step
        self.value = self.minimum if (v > self.maximum and self.wrap) else min(self.maximum, v)

    def decrement(self):
        v = self.value - self.step
        self.value = self.maximum if (v < self.minimum and self.wrap) else max(self.minimum, v)


class WheelPicker(Widget):
    """Molette sans fin : on fait défiler les valeurs, celle du milieu est choisie.

    Glisser fait tourner (avec élan au lâcher), toucher une valeur l'amène au milieu."""

    options = ListProperty([])  # libellés
    rows = NumericProperty(5)  # valeurs visibles, nombre impair
    _at = NumericProperty(0)  # position, en lignes ; un entier quand la molette est arrêtée

    def __init__(self, index=0, **kw):
        kw.setdefault("size_hint_y", None)
        kw.setdefault("height", kw.get("rows", 5) * dp(44))
        super().__init__(**kw)
        self._textures = {}
        self._speed = self._moved = self._last = 0
        self._at = index
        self.bind(pos=self._draw, size=self._draw, _at=self._draw, options=self._draw)
        self._draw()

    @property
    def index(self):
        return round(self._at) % len(self.options)

    @property
    def row_height(self):
        return self.height / self.rows

    def _texture(self, text):
        if text not in self._textures:
            from kivy.core.text import Label as CoreLabel
            label = CoreLabel(text=text, font_size=sp(26), bold=True)
            label.refresh()
            self._textures[text] = label.texture
        return self._textures[text]

    def _draw(self, *_):
        self.canvas.clear()
        if not self.options:
            return
        middle, half = round(self._at), int(self.rows) // 2 + 1
        with self.canvas:
            for row in range(middle - half, middle + half + 1):
                gap = row - self._at
                far = abs(gap) / (self.rows / 2)  # 0 au milieu, 1 au bord : le texte s'efface
                if far >= 1:
                    continue
                tex = self._texture(self.options[row % len(self.options)])
                near = max(0, 1 - abs(gap))
                color = [m + (a - m) * near for m, a in zip(theme.MUTED, theme.ACCENT)]
                Color(*color[:3], 1 - far ** 1.5)
                k = 1 - 0.35 * far
                w, h = tex.width * k, tex.height * k
                Rectangle(texture=tex, size=(w, h),
                          pos=(self.center_x - w / 2,
                               self.center_y - gap * self.row_height - h / 2))

    def _turn_to(self, row, duration=0.2):
        Animation.cancel_all(self, "_at")
        Animation(_at=round(row), d=duration, t="out_cubic").start(self)

    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return False
        if touch.is_mouse_scrolling:
            self._turn_to(round(self._at) + (1 if touch.button == "scrollup" else -1), 0.1)
            return True
        Animation.cancel_all(self, "_at")
        touch.grab(self)
        self._speed, self._moved, self._last = 0, 0, touch.time_update
        return True

    def on_touch_move(self, touch):
        if touch.grab_current is not self:
            return False
        rows = touch.dy / self.row_height
        elapsed = max(1e-3, touch.time_update - self._last)
        self._speed = 0.6 * rows / elapsed + 0.4 * self._speed
        self._last = touch.time_update
        self._moved = max(self._moved, abs(touch.y - touch.oy))
        self._at += rows
        return True

    def on_touch_up(self, touch):
        if touch.grab_current is not self:
            return False
        touch.ungrab(self)
        if self._moved < dp(8):  # simple appui
            self._turn_to(self._at + (self.center_y - touch.y) / self.row_height)
        elif time() - self._last > 0.1:  # doigt arrêté avant de lâcher
            self._turn_to(self._at)
        else:
            glide = max(-10, min(10, self._speed * 0.2))
            self._turn_to(self._at + glide, 0.25 + 0.05 * abs(glide))
        return True


def pick_time(title, hour, minute, on_ok, step=5):
    """Fenêtre avec deux molettes, heures et minutes. ``on_ok(heure, minute)`` à la validation."""
    view = ModalView(size_hint=(0.88, None), overlay_color=(0, 0, 0, 0.45),
                     background_color=(0, 0, 0, 0))
    card = Card()
    card.add_widget(Label(text=title, color=theme.INK, bold=True, font_size="18sp",
                          size_hint_y=None, height=dp(30)))
    rows = 5 if Window.height > dp(440) else 3  # téléphone couché
    hours = WheelPicker(rows=rows, options=[f"{h:02d}" for h in range(24)], index=hour)
    minutes = WheelPicker(rows=rows, options=[f"{m:02d}" for m in range(0, 60, step)],
                          index=min(round(minute / step), 60 // step - 1))
    wheels = BoxLayout(size_hint=(None, None), size=(dp(220), hours.height),
                       pos_hint={"center_x": 0.5})
    wheels.add_widget(hours)
    wheels.add_widget(Label(text=":", color=theme.ACCENT, bold=True, font_size="26sp",
                            size_hint_x=None, width=dp(12)))
    wheels.add_widget(minutes)
    with wheels.canvas.before:  # bande derrière l'heure choisie
        Color(*theme.ACCENT_SOFT)
        band = RoundedRectangle(radius=[dp(12)])

    def place(*_):
        band.size = (wheels.width, hours.row_height)
        band.pos = (wheels.x, wheels.center_y - hours.row_height / 2)

    wheels.bind(pos=place, size=place)
    card.add_widget(wheels)

    def ok():
        view.dismiss()
        on_ok(hours.index, minutes.index * step)

    buttons = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(10))
    buttons.add_widget(secondary(tr("Annuler"), view.dismiss))
    buttons.add_widget(primary(tr("Valider"), ok, icon="check"))
    card.add_widget(buttons)
    card.bind(minimum_height=lambda _w, h: setattr(view, "height", h))
    view.height = card.minimum_height
    view.add_widget(card)
    view.wheels = hours, minutes
    view.open()
    return view


class TimeField(AppButton):
    """Heure affichée en grand ; la toucher ouvre les molettes. ``on_pick(heure, minute)``."""

    hour = NumericProperty(0)
    minute = NumericProperty(0)

    __events__ = ("on_pick",)

    def __init__(self, title="", **kw):
        super().__init__(bg=theme.CARD, fg=theme.INK, border_color=theme.BORDER,
                         font_size="22sp", height=dp(52), **kw)
        self.title = title
        self.bind(hour=self._show, minute=self._show, pos=self._draw_chevron,
                  size=self._draw_chevron)
        self._show()

    def _show(self, *_):
        self.text = f"{int(self.hour):02d}:{int(self.minute):02d}"

    def _draw_chevron(self, *_):
        from kivy.graphics import Line
        x, y = self.right - dp(24), self.center_y
        self.canvas.after.clear()
        with self.canvas.after:
            Color(*theme.MUTED)
            Line(points=[x - dp(6), y + dp(3), x, y - dp(3), x + dp(6), y + dp(3)],
                 width=dp(1.1), cap="round", joint="round")

    def on_release(self):
        def picked(hour, minute):
            self.hour, self.minute = hour, minute
            self.dispatch("on_pick", hour, minute)
        pick_time(self.title, int(self.hour), int(self.minute), picked)

    def on_pick(self, hour, minute):
        pass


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
    """Libellé (+ sous-titre) à gauche, interrupteur à droite. ``icon`` : devant le libellé."""

    active = BooleanProperty(False)

    def __init__(self, title, subtitle="", active=False, icon="", **kw):
        kw.setdefault("size_hint_y", None)
        kw.setdefault("spacing", dp(12))
        super().__init__(**kw)
        if icon:
            self.add_widget(PlainIcon(kind=icon, pos_hint={"center_y": 0.5}))
        texts = BoxLayout(orientation="vertical", size_hint_y=None, pos_hint={"center_y": 0.5})
        texts.bind(minimum_height=texts.setter("height"))
        lines = [(title, theme.INK, "15sp", "middle", dp(28) if subtitle else dp(44))]
        if subtitle:
            lines.append((subtitle, theme.MUTED, "12sp", "top", dp(28)))
        for text, color, size, valign, least in lines:
            texts.add_widget(self._line(text, color, size, valign, least))
        texts.bind(height=lambda _w, h: setattr(self, "height", h))
        self.height = texts.minimum_height
        self.add_widget(texts)
        self.switch = PillSwitch(active=active, pos_hint={"center_y": 0.5})
        self.switch.bind(active=lambda _w, v: setattr(self, "active", v))
        self.active = active
        self.bind(active=lambda _w, v: setattr(self.switch, "active", v))
        self.add_widget(self.switch)

    @staticmethod
    def _line(text, color, size, valign, least):
        """Texte sur autant de lignes qu'il faut, d'une hauteur d'au moins ``least``."""
        lbl = Label(text=text, color=color, font_size=size, halign="left", valign=valign,
                    size_hint_y=None, height=least)

        def fit(*_):
            lbl.text_size = (lbl.width, None)
            lbl.texture_update()
            lbl.height = max(least, lbl.texture_size[1])
            lbl.text_size = lbl.size

        lbl.bind(width=fit)
        return lbl


class LevelBar(Widget):
    value = NumericProperty(0)  # 0 → 1
    color = ColorProperty()
    track = ColorProperty()

    def __init__(self, **kw):
        kw.setdefault("color", theme.ACCENT)
        kw.setdefault("track", theme.BORDER)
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


class BusyBar(LevelBar):
    """Barre d'attente : un segment va et vient tant que la durée est inconnue."""

    PART, PERIOD = 0.3, 1.8  # largeur du segment, secondes d'un aller-retour

    def __init__(self, **kw):
        self._event = None
        super().__init__(**kw)
        self.bind(parent=self._watch)

    def _watch(self, _w, parent):
        if parent is None and self._event is not None:
            self._event.cancel()
            self._event = None
        elif parent is not None and self._event is None:
            self._event = Clock.schedule_interval(self._draw, 1 / 30)

    def _draw(self, *_):
        self.canvas.clear()
        r = self.height / 2
        # Heure commune : le mouvement continue quand la liste est reconstruite.
        phase = Clock.get_boottime() / self.PERIOD % 1.0
        place = 1 - abs(2 * phase - 1)
        with self.canvas:
            Color(*self.track)
            RoundedRectangle(pos=self.pos, size=self.size, radius=[r])
            Color(*self.color)
            RoundedRectangle(pos=(self.x + place * self.width * (1 - self.PART), self.y),
                             size=(self.width * self.PART, self.height), radius=[r])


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


def draw_half_dot(cx, cy, d, side, fill, border):
    """Moitié gauche (``side`` 0) ou droite (1) d'une pastille, avec un jour entre les deux."""
    way = 1 if side else -1
    start = 0 if side else 180
    edge = dp(1.6)
    cx += way * dp(1)
    r = d / 2
    Color(*border)
    Ellipse(pos=(cx - r, cy - r), size=(d, d), angle_start=start, angle_end=start + 180)
    # Remplissage en retrait du bord, y compris le long de la coupe
    cx += way * edge
    w, h = r - 2 * edge, r - edge
    Color(*fill)
    Ellipse(pos=(cx - w, cy - h), size=(2 * w, 2 * h), angle_start=start, angle_end=start + 180)


class HalvesLegend(Widget):
    """Légende des pastilles en deux moitiés : à gauche ``left``, à droite ``right``."""

    def __init__(self, left, right, **kw):
        kw.setdefault("size_hint_y", None)
        kw.setdefault("height", dp(16))
        super().__init__(**kw)
        self.texts = (left, right)
        self.bind(pos=self._draw, size=self._draw)

    def _draw(self, *_):
        from kivy.core.text import Label as CoreLabel
        from kivy.graphics import Rectangle

        d = dp(12)
        self.canvas.clear()
        with self.canvas:
            for side, text in enumerate(self.texts):
                draw_half_dot(self.center_x, self.center_y, d, side, theme.MUTED, theme.MUTED)
                cl = CoreLabel(text=text, font_size=dp(12))
                cl.refresh()
                tex = cl.texture
                x = self.center_x + (d / 2 + dp(6) if side else -d / 2 - dp(6) - tex.width)
                Color(*theme.MUTED)
                Rectangle(texture=tex, pos=(x, self.center_y - tex.height / 2), size=tex.size)


class DotRow(Widget):
    """Rangée de pastilles (jours de la semaine, vies…)."""

    # [(couleur_remplissage, couleur_bord, libellé), …]. Pastille en deux moitiés : un couple de
    # couleurs (gauche, droite) à la place de chacune des deux.
    dots = ListProperty([])
    label_color = ColorProperty()
    dot_size = NumericProperty(dp(26))

    def __init__(self, **kw):
        kw.setdefault("label_color", theme.MUTED)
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
                if isinstance(fill[0], (tuple, list)):
                    for side in (0, 1):
                        draw_half_dot(cx, cy, d, side, fill[side], border[side])
                else:
                    Color(*border)
                    Ellipse(pos=(cx - d / 2, cy - d / 2), size=(d, d))
                    Color(*fill)
                    Ellipse(pos=(cx - d / 2 + dp(2), cy - d / 2 + dp(2)),
                            size=(d - dp(4), d - dp(4)))
                if label:
                    cl = CoreLabel(text=label, font_size=dp(11))
                    cl.refresh()
                    Color(*self.label_color)
                    tex = cl.texture
                    from kivy.graphics import Rectangle

                    Rectangle(texture=tex, pos=(cx - tex.width / 2, self.y), size=tex.size)


class StatTile(Card):
    """Chiffre et légende. ``icon`` : en haut à droite. ``footer`` : sous la légende (courbe)."""

    def __init__(self, value="", label="", icon="", footer=None, **kw):
        super().__init__(**kw)
        self.icon = icon
        # Une fois la case en place : pendant le placement, ``right`` peut être en retard.
        draw = Clock.create_trigger(self._draw_icon, -1)
        self.bind(pos=draw, size=draw)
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
        if footer:
            self.add_widget(footer)

    def _draw_icon(self, *_):
        self.canvas.after.clear()
        if self.icon:
            with self.canvas.after:
                draw_mode_icon(self.icon, self.right - dp(24), self.top - dp(26), dp(24),
                               theme.BLUE)

    def set(self, value, label=None):
        self.value_label.text = value
        if label is not None:
            self.caption.text = label


def back_in_window() -> bool:
    """Bouton retour quand une fenêtre est ouverte : la ferme si elle a un choix sans effet
    (``on_back``). Vrai dans tous les cas, sinon Android mettrait l'appli en arrière-plan."""
    from kivy.core.window import Window

    view = next((w for w in Window.children if isinstance(w, ModalView)), None)
    if view is None:
        return False
    on_back = getattr(view, "on_back", None)
    if on_back:
        on_back()
    return True


def confirm(title, message, actions):
    """Fenêtre modale simple. ``actions`` = [(libellé, callback, principal?), …], avec si besoin
    une icône (clé de ``MODE_ICONS``) en quatrième."""
    view = ModalView(size_hint=(0.88, None), auto_dismiss=False,
                     overlay_color=(0, 0, 0, 0.45), background_color=(0, 0, 0, 0))
    card = Card()
    card.add_widget(Label(text=title, color=theme.INK, bold=True, font_size="18sp",
                          size_hint_y=None, height=dp(30)))
    if message:
        msg = Label(text=message, color=theme.MUTED, font_size="14sp", size_hint_y=None,
                    halign="center")
        msg.bind(width=lambda w, v: setattr(w, "text_size", (v, None)),
                 texture_size=lambda w, s: setattr(w, "height", s[1]))
        card.add_widget(msg)
    if any(cb is None for _label, cb, *_rest in actions):
        view.on_back = view.dismiss
    for label, cb, main, *icon in actions:
        maker = primary if main else secondary

        def run(cb=cb):
            view.dismiss()
            if cb:
                cb()

        card.add_widget(maker(label, run, icon=icon[0] if icon else ""))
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


NAME_HINT = N_("Exemple : Petite valse")  # en filigrane tant que le nom est vide


def required_star():
    """Étoile d'un champ obligatoire, à mettre dans un texte avec ``markup``."""
    return f" [color={theme.markup(theme.BAD)}]*[/color]"


class RequiredNote(Label):
    """Rappel sous un champ obligatoire laissé vide ; disparaît dès qu'on y écrit."""

    def __init__(self, field, message, **kw):
        super().__init__(color=theme.BAD, font_size="13sp", size_hint_y=None, height=0,
                         halign="left", valign="middle", **kw)
        self.bind(size=lambda w, s: setattr(w, "text_size", s))
        self.field, self.message = field, message
        field.bind(text=lambda *_: self._show(False))

    def _show(self, visible):
        self.text = self.message if visible else ""
        self.height = dp(20) if visible else 0

    def check(self) -> str:
        """Texte du champ ; vide, affiche le rappel et y replace le curseur."""
        text = self.field.text.strip()
        self._show(not text)
        if not text:
            self.field.focus = True
        return text


def ask_text(title, message, initial, on_ok, ok_label=None, cancel_label=None,
             on_cancel=None, hint="", missing=None, correct=True):
    """Fenêtre de saisie d'un texte obligatoire (nom d'une partition…). ``on_ok(texte)`` reçoit
    le texte sans espaces superflus ; tant qu'il est vide, la fenêtre reste ouverte et affiche
    ``missing``. ``hint`` : exemple montré en filigrane.
    ``on_cancel`` est appelé si l'on annule. ``correct`` : faux pour une clé, que le clavier ne doit
    pas corriger."""
    ok_label = ok_label or tr("Valider")
    cancel_label = cancel_label or tr("Annuler")
    missing = missing or tr("Ce champ est obligatoire.")
    view = ModalView(size_hint=(0.9, None), auto_dismiss=False, overlay_color=(0, 0, 0, 0.45),
                     background_color=(0, 0, 0, 0), pos_hint={"top": 0.92})
    card = Card()
    card.add_widget(Label(text=title + required_star(), markup=True, color=theme.INK, bold=True,
                          font_size="18sp", size_hint_y=None, height=dp(30)))
    if message:
        msg = Label(text=message, color=theme.MUTED, font_size="14sp", size_hint_y=None,
                    halign="center")
        msg.bind(width=lambda w, v: setattr(w, "text_size", (v, None)),
                 texture_size=lambda w, s: setattr(w, "height", s[1]))
        card.add_widget(msg)
    field_class = TextField if correct else TextInput
    field = field_class(text=initial, hint_text=hint, hint_text_color=theme.FAINT, multiline=False,
                        write_tab=False, size_hint_y=None, height=dp(46), font_size="16sp",
                        padding=(dp(10), dp(12)), background_color=theme.PAPER,
                        foreground_color=theme.INK, cursor_color=theme.ACCENT)
    card.add_widget(field)
    note = RequiredNote(field, missing)
    card.add_widget(note)

    def ok(*_):
        text = note.check()
        if not text:
            return
        view.dismiss()
        on_ok(text)

    def cancel(*_):
        view.dismiss()
        if on_cancel:
            on_cancel()

    field.bind(on_text_validate=ok)
    card.add_widget(primary(ok_label, ok, icon="check"))
    if cancel_label:
        card.add_widget(secondary(cancel_label, cancel))
        view.on_back = cancel
    view.add_widget(card)
    card.bind(minimum_height=lambda w, h: setattr(view, "height", h))
    view.open()

    def focus(*_):
        field.focus = True
        field.select_all()

    Clock.schedule_once(focus, 0.15)
    return view


class NameField(TextField):
    """Nom modifiable sur place. Entrée ou un toucher ailleurs valide ; retour (Échap) annule.
    ``on_done`` reçoit une seule fois le nouveau nom, ou ``None`` s'il est vide ou inchangé."""

    def __init__(self, name, on_done, **kw):
        super().__init__(text=name, multiline=False, write_tab=False, size_hint_y=None,
                         height=dp(40), font_size="16sp", padding=(dp(10), dp(9)),
                         background_color=theme.PAPER, foreground_color=theme.INK,
                         cursor_color=theme.ACCENT, **kw)
        self._name, self._on_done = name, on_done
        self._outside = None  # toucher qui a validé : il ne doit rien déclencher d'autre
        self.bind(on_text_validate=lambda *_: self.finish(),
                  focus=lambda _w, on: on or self.finish())
        Window.bind(on_touch_down=self._window_down, on_touch_move=self._window_move,
                    on_touch_up=self._window_up)
        Clock.schedule_once(self._start, 0.15)

    def _start(self, *_):
        if self._on_done:
            self.focus = True
            self.select_all()

    def finish(self, save=True):
        on_done, self._on_done = self._on_done, None
        if not on_done:
            return
        self.focus = False
        if self._outside is None:
            self._unbind_window()
        text = self.text.strip()
        on_done(text if save and text and text != self._name else None)

    def _unbind_window(self):
        Window.unbind(on_touch_down=self._window_down, on_touch_move=self._window_move,
                      on_touch_up=self._window_up)

    def _window_down(self, _window, touch):
        if self._on_done and not self.collide_point(*self.to_widget(*touch.pos)):
            self._outside = touch.uid
            self.finish()
            return True

    def _window_move(self, _window, touch):
        return touch.uid == self._outside

    def _window_up(self, _window, touch):
        if touch.uid == self._outside:
            self._unbind_window()
            return True

    def keyboard_on_key_down(self, window, keycode, text, modifiers):
        if keycode[1] == "escape":
            self.finish(save=False)
            return True
        return super().keyboard_on_key_down(window, keycode, text, modifiers)


def app():
    return App.get_running_app()


class RotateButton(ButtonBehavior, Widget):
    """Icône « tourner l'écran » : signale le mode paysage et, touchée, bascule."""

    glyphs = ("\uedf2", "\uedf3")

    def __init__(self, **kw):
        kw.setdefault("size_hint", (None, None))
        kw.setdefault("size", (dp(44), dp(44)))
        kw.setdefault("pos_hint", {"center_y": 0.5})
        super().__init__(**kw)
        self.bind(pos=self._draw, size=self._draw, state=self._draw)
        self._draw()

    def on_release(self):
        display.rotate(Window.width <= Window.height)

    def _draw(self, *_):
        self.canvas.clear()
        with self.canvas:
            if self.state == "down":
                Color(*theme.ACCENT_SOFT)
                Ellipse(pos=(self.center_x - dp(20), self.center_y - dp(20)), size=(dp(40), dp(40)))
            for char, alpha in zip(self.glyphs, (0.25, 1)):
                draw_glyph(char, *self.center, dp(28), theme.with_alpha(theme.ACCENT, alpha))


class GearButton(ButtonBehavior, Widget):
    """Petit engrenage dessiné (la police Roboto n'a pas le symbole ⚙)."""

    color = ColorProperty()
    teeth = 8

    def __init__(self, **kw):
        kw.setdefault("color", theme.INK)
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
    color = ColorProperty()

    def __init__(self, **kw):
        kw.setdefault("color", theme.INK)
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
            Color(*(theme.ON_ACCENT if self.active else self.color))
            draw_pencil(Line, cx, cy)


class ChevronButton(ButtonBehavior, Widget):
    """Chevron dessiné : vers le bas (``up=False``) ou vers le haut."""

    up = BooleanProperty(False)
    color = ColorProperty()

    def __init__(self, **kw):
        kw.setdefault("color", theme.MUTED)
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


class FullscreenButton(ButtonBehavior, Widget):
    """Quatre coins : vers l'extérieur, ou vers l'intérieur une fois en plein écran (``active``)."""

    active = BooleanProperty(False)
    color = ColorProperty()

    def __init__(self, **kw):
        kw.setdefault("color", theme.MUTED)
        kw.setdefault("size_hint", (None, None))
        kw.setdefault("size", (dp(44), dp(36)))
        kw.setdefault("pos_hint", {"center_y": 0.5})
        super().__init__(**kw)
        self.bind(pos=self._draw, size=self._draw, active=self._draw, color=self._draw,
                  state=self._draw)
        self._draw()

    def _draw(self, *_):
        from kivy.graphics import Line
        self.canvas.clear()
        cx, cy = self.center
        # Distance au centre de l'angle de chaque coin et du bout de ses branches.
        corner, end = (dp(3), dp(8)) if self.active else (dp(8), dp(3))
        with self.canvas:
            if self.state == "down":
                Color(*theme.with_alpha(theme.INK, 0.08))
                RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(10)])
            Color(*self.color)
            for sx in (-1, 1):
                for sy in (-1, 1):
                    Line(points=[cx + sx * end, cy + sy * corner, cx + sx * corner,
                                 cy + sy * corner, cx + sx * corner, cy + sy * end],
                         width=dp(1.6), joint="round", cap="round")


class FoldRow(ButtonBehavior, BoxLayout):
    """Ligne à toucher d'un ``FoldPanel`` : icône facultative, titre, résumé et chevron."""

    summary = StringProperty("")

    def __init__(self, title, icon="", **kw):
        super().__init__(spacing=dp(12), padding=dp(16), size_hint_y=None, **kw)
        self.bind(minimum_height=self.setter("height"))
        if icon:
            self.add_widget(PlainIcon(kind=icon, pos_hint={"center_y": 0.5}))
        self.texts = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(4),
                               pos_hint={"center_y": 0.5})
        self.texts.bind(minimum_height=self.texts.setter("height"))
        self.texts.add_widget(self._line(title, color=theme.INK, font_size="15sp", bold=True))
        self.summary_label = self._line("", color=theme.MUTED, font_size="12sp")
        self.add_widget(self.texts)
        self.chevron = ChevronButton(up=False)
        self.chevron.bind(on_release=lambda *_: self.dispatch("on_release"))  # il garde l'appui
        self.add_widget(self.chevron)

    @staticmethod
    def _line(text, **kw):
        line = Label(text=text, halign="left", size_hint_y=None, **kw)
        line.bind(width=lambda w, v: setattr(w, "text_size", (v, None)),
                  texture_size=lambda w, s: setattr(w, "height", s[1]))
        return line

    def on_summary(self, _w, text):
        self.summary_label.text = text
        if bool(text) != (self.summary_label.parent is not None):
            (self.texts.add_widget if text else self.texts.remove_widget)(self.summary_label)


def _hidden_height(scroll):
    return max(0, scroll.children[0].height - scroll.height)


def _scroll_offset(scroll):
    """Hauteur de page cachée au-dessus de l'écran."""
    return (1 - scroll.scroll_y) * _hidden_height(scroll)


def scroll_page(scroll, offset):
    """Défile pour cacher ``offset`` de la page en haut, sans que l'élan en cours ne l'annule."""
    hidden = _hidden_height(scroll)
    effect = scroll.effect_y
    effect.velocity = 0  # sinon la page continue seule sur sa lancée
    scroll.scroll_y = 1 - min(1, max(0, offset) / hidden) if hidden else 1
    effect.value = effect.max * scroll.scroll_y


def keep_place(scroll, anchor, change, then=None):
    """Applique ``change`` à la page sans que le haut de ``anchor`` ne bouge à l'écran."""
    content = scroll.children[0]
    place = content.top - anchor.top - _scroll_offset(scroll)

    def hold(*_):
        scroll_page(scroll, content.top - anchor.top - place)

    def end(*_):
        content.unbind(height=hold)
        anchor.unbind(pos=hold)
        hold()
        if then:
            then()
    content.bind(height=hold)
    anchor.bind(pos=hold)  # placé après la page : sinon, deux images montreraient un saut
    change()
    # Les textes donnent leur hauteur avant l'image suivante.
    Clock.schedule_once(lambda *_: Clock.schedule_once(end, 0), 0)


class FoldPanel(Card):
    """Partie repliable d'un écran défilant : une ligne à toucher, puis son contenu.

    Dépliée, elle forme un seul cadre teinté : on voit où elle commence et où elle finit. La page glisse pour montrer le contenu et, en
    repliant, revient d'abord à sa place : rien ne saute. ``fill(body)`` remplit le contenu,
    ``summary()`` donne le texte affiché quand il est replié.
    """

    MARGIN = dp(8)
    _offset = NumericProperty(0)  # hauteur de page cachée au-dessus de l'écran

    def __init__(self, title, scroll, fill, summary, icon="", **kw):
        super().__init__(padding=0, spacing=0, **kw)
        self.scroll, self.fill, self.summary = scroll, fill, summary
        self.opened = False
        self._anim = None
        self.row = FoldRow(title, icon=icon)
        self.row.bind(on_release=lambda *_: self.toggle(), state=self._paint)
        self.add_widget(self.row)
        self.body = BoxLayout(orientation="vertical", size_hint_y=None, spacing=self.MARGIN,
                              padding=(self.MARGIN, 0, self.MARGIN, self.MARGIN))
        self.body.bind(minimum_height=self.body.setter("height"))

    # ----------------------------------------------------------- affichage
    def _paint(self, *_):
        lit = self.opened or self.row.state == "down"
        self.bg = theme.BLUE_SOFT if lit else theme.CARD

    def refresh(self):
        """Met à jour le résumé, ou le contenu s'il est déplié."""
        self.row.summary = "" if self.opened else self.summary()
        self.row.chevron.up = self.opened
        self._paint()
        self.body.clear_widgets()
        if not self.opened:
            if self.body.parent:
                self.remove_widget(self.body)
            return
        self.fill(self.body)
        if not self.body.parent:
            self.add_widget(self.body)

    def fold(self):
        """Replie tout de suite, sans mouvement (ouverture de l'écran)."""
        if self._anim:
            self._anim.cancel(self)
            self._anim = None
        self.opened = False
        self.refresh()

    def toggle(self):
        if self._anim:
            return
        if self.opened:
            # La page revient d'abord là où elle sera une fois plus courte.
            shorter = self._hidden() - self.body.height
            self._glide(max(0, min(self._now(), shorter, self._above())), self._close)
        else:
            self.keep_place(self._open, self._show_body)

    def _open(self):
        self.opened = True
        self.refresh()

    def _close(self):
        self.keep_place(self.fold)

    def _show_body(self):
        """Fait monter la page juste assez pour voir le contenu, sans perdre la ligne du titre."""
        above = self._above()
        need = above + self.height + self.MARGIN - self.scroll.height
        self._glide(min(self._hidden(), max(self._now(), min(need, above - self.MARGIN))))

    # ----------------------------------------------------------- défilement
    def _hidden(self):
        return _hidden_height(self.scroll)

    def _above(self):
        return self.scroll.children[0].top - self.top

    def _now(self):
        return _scroll_offset(self.scroll)

    def on__offset(self, _w, offset):
        if self._anim:
            scroll_page(self.scroll, offset)

    def _glide(self, offset, then=None):
        def done(*_):
            self._anim = None
            if then:
                then()
        if abs(offset - self._now()) < 1:
            done()
            return
        self._anim = None
        self._offset = self._now()
        self._anim = Animation(_offset=offset, d=0.2, t="out_quad")
        self._anim.bind(on_complete=done)
        self._anim.start(self)

    def keep_place(self, change, then=None):
        keep_place(self.scroll, self, change, then)


# Icônes de la police Icons (Phosphor Duotone) : aplat clair, trait, couleur
# (nom dans le thème ; la pastille prend sa version « _SOFT »).
MODE_ICONS = {
    "timed": ("\ue492", "\ue493", "BLUE"),  # chronomètre
    "scroll": ("\ue526", "\ue527", "BLUE"),  # flèche vers la gauche
    "count": ("\ue47c", "\ue47d", "BLUE"),  # cible
    "tempo": ("\ue2a8", "\ue2a9", "BLUE"),  # cœur : les vies
    "path": ("\uecbe", "\uecbf", "BLUE"),  # marches
    "notes": ("\ue340", "\ue341", "BLUE"),  # croches
    "rhythm": ("\uec8e", "\uec8f", "BLUE"),  # métronome
    "ear": ("\ue70c", "\ue70d", "BLUE"),  # oreille
    "piano": ("\ue9c8", "\ue9c9", "PLUM"),  # touches
    "scales": ("\ue298", "\ue299", "PLUM"),  # main : les doigtés
    "book": ("\ue0e6", "\ue0e7", "OCHRE"),  # livre ouvert
    "score": ("\ue6aa", "\ue6ab", "PLUM"),  # partition
    "stats": ("\ue156", "\ue157", "BLUE"),  # courbe qui monte
    "plan": ("\ue006", "\ue007", "PLUM"),  # réveil
    "settings": ("\ue272", "\ue273", "OCHRE"),  # engrenage
    "help": ("\ue63a", "\ue63b", "BLUE"),  # bouée
    "idea": ("\ue2dc", "\ue2dd", "OCHRE"),  # ampoule
    "problem": ("\ue4e2", "\ue4e3", "PLUM"),  # point d'exclamation
    "photo": ("\ue10e", "\ue10f", "PLUM"),  # appareil photo
    "import": ("\ueb7c", "\ueb7d", "PLUM"),  # note de musique et « + »
    "file": ("\ue61e", "\ue61f", "PLUM"),  # fichier à importer
    "phone": ("\ue1e0", "\ue1e1", "BLUE"),  # répondre à l'écran
    "mic": ("\ue326", "\ue327", "BLUE"),  # répondre au micro
    "cable": ("\ue956", "\ue957", "BLUE"),  # signe USB : clavier MIDI
    "random": ("\ue423", "\ue423", "BLUE"),  # au hasard : flèches croisées, sans aplat
    "note": ("\uf702", "\uf703", "BLUE"),  # une note
    "interval": ("\uf704", "\uf705", "BLUE"),  # deux notes superposées
    "chord": ("\uf706", "\uf707", "BLUE"),  # trois notes superposées
    "write": ("", "", "PLUM"),  # crayon, dessiné (absent de la police)
    "print": ("", "", "PLUM"),  # imprimante, dessinée elle aussi
    "treble": ("", "", "BLUE"),  # clé de sol, clé de fa et les deux : police de gravure
    "bass": ("", "", "BLUE"),
    "clefs": ("", "", "BLUE"),
    "sharp": ("", "", "BLUE"),  # dièse et bémol, même police
    "flat": ("", "", "BLUE"),
    "half": ("", "", "BLUE"),  # blanche, noire et croche, même police
    "quarter": ("", "", "BLUE"),
    "eighth": ("", "", "BLUE"),
    "question": ("\ue3e8", "\ue3eb", "BLUE"),  # point d'interrogation
    # Actions
    "play": ("\ue3d0", "\ue3d1", "BLUE"),  # commencer, continuer
    "stop": ("\ue46c", "\ue46d", "BLUE"),
    "again": ("\ue038", "\ue039", "BLUE"),  # recommencer, réessayer
    "sound": ("\ue44a", "\ue44b", "BLUE"),  # haut-parleur : écouter
    "check": ("\ue183", "\ue183", "BLUE"),  # terminer, valider ; sans aplat
    "add": ("\ue3d6", "\ue3d7", "BLUE"),
    "delete": ("\ue4a6", "\ue4a7", "BLUE"),  # corbeille
    "save": ("\ue248", "\ue249", "BLUE"),  # disquette
    "home": ("\ue2c2", "\ue2c3", "BLUE"),
    "next": ("\ue06c", "\ue06d", "BLUE"),
    "back": ("\ue058", "\ue059", "BLUE"),
    "copy": ("\ue1ca", "\ue1cb", "BLUE"),
    "export": ("\ueaf0", "\ueaf1", "BLUE"),
    "split": ("\ueae0", "\ueae1", "BLUE"),  # ciseaux : découper en passages
    "leave": ("\ue42a", "\ue42b", "BLUE"),  # quitter
    "send": ("\ue398", "\ue399", "BLUE"),
    "update": ("\ue1ac", "\ue1ad", "BLUE"),  # nuage et flèche
    "branch": ("\ue278", "\ue279", "BLUE"),
    "package": ("\ue390", "\ue391", "BLUE"),  # APK
    "server": ("\ue2a0", "\ue2a1", "BLUE"),
    "connect": ("\ueb5a", "\ueb5b", "BLUE"),  # prises branchées : tester
    # Rubriques et réglages
    "sun": ("\ue472", "\ue473", "BLUE"),
    "moon": ("\ue330", "\ue331", "BLUE"),
    "look": ("\ue6c8", "\ue6c9", "BLUE"),  # palette
    "names": ("\ue6ee", "\ue6ef", "BLUE"),  # lettres
    "height": ("\ueb04", "\ueb05", "BLUE"),  # flèche verticale : hauteur, étendue
    "data": ("\ue1de", "\ue1df", "BLUE"),
    "info": ("\ue2ce", "\ue2cf", "BLUE"),
    "options": ("\ue434", "\ue435", "BLUE"),  # curseurs
    "clock": ("\ue19a", "\ue19b", "BLUE"),
    "history": ("\ue1a0", "\ue1a1", "BLUE"),
    "wait": ("\ue2b2", "\ue2b3", "BLUE"),  # sablier
    "speed": ("\ue628", "\ue629", "BLUE"),  # compteur : tempo
    "faster": ("\ue2de", "\ue2df", "BLUE"),  # éclair
    "bell": ("\ue0ce", "\ue0cf", "BLUE"),
    "bell_again": ("\ue5e8", "\ue5e9", "BLUE"),  # relance
    "days": ("\ue10a", "\ue10b", "BLUE"),
    "days_done": ("\ue712", "\ue713", "BLUE"),
    "quiz": ("\ue742", "\ue743", "BLUE"),  # copie notée
    "lesson": ("\ue62c", "\ue62d", "BLUE"),
    "list": ("\ue2f6", "\ue2f7", "BLUE"),
    "eye": ("\ue220", "\ue221", "BLUE"),
    "error": ("\ue4f8", "\ue4f9", "BLUE"),  # croix dans un disque
    "easy": ("\ue436", "\ue437", "BLUE"),  # visages : note d'un passage
    "medium": ("\ue43a", "\ue43b", "BLUE"),
    "hard": ("\ue43e", "\ue43f", "BLUE"),
}

# Icône des onglets et boutons « Solfège », « Piano » et « Morceaux ».
SUBJECT_ICONS = {"solfege": "notes", "piano": "piano", "piece": "piano"}


# Clés, altérations et figures de note : signe de la police de gravure, son milieu (en corps, depuis la ligne de
# base) et son corps pour une icône de côté 1.
MUSIC_SIGNS = {"treble": ("\ue050", 0.22, 0.5), "bass": ("\ue062", -0.187, 0.66),
               "sharp": ("\ue262", 0, 1.1), "flat": ("\ue260", 0.13, 1.1),
               "half": ("\ue1d3", 0.37, 0.95), "quarter": ("\ue1d5", 0.37, 0.95),
               "eighth": ("\ue1d7", 0.37, 0.95)}


def _draw_sign(kind, cx, cy, size):
    from .score_view import glyph_texture

    char, middle, body = MUSIC_SIGNS[kind]
    px = size * body
    tex, base = glyph_texture(char, px)
    Rectangle(texture=tex, size=tex.size,
              pos=(round(cx - tex.width / 2), round(cy - middle * px - base)))


def draw_flag(lang, cx, cy, width):
    """Drapeau d'une langue (``tools/gen_flags.py``), deux tiers aussi haut que large."""
    Color(1, 1, 1, 1)
    Rectangle(source=os.path.join(theme.ROOT, "assets", "flags", f"{lang}.png"),
              pos=(cx - width / 2, cy - width / 3), size=(width, width * 2 / 3))


def draw_mode_icon(kind, cx, cy, size, color):
    """Icône à deux tons de la police Icons, ou dessinée, sans pastille. ``flag_fr`` : drapeau."""
    if kind.startswith(FLAG):
        draw_flag(kind[len(FLAG):], cx, cy, size * 1.15)
        return
    drawn = {"write": draw_pencil, "print": draw_printer}.get(kind)
    if drawn or kind in MUSIC_SIGNS or kind == "clefs":
        from kivy.graphics import Line

        Color(*color)
        if drawn:
            drawn(Line, cx, cy)
        elif kind == "clefs":
            _draw_sign("treble", cx - size * 0.24, cy, size)
            _draw_sign("bass", cx + size * 0.24, cy, size)
        else:
            _draw_sign(kind, cx, cy, size)
        return
    fill, stroke, _color = MODE_ICONS[kind]
    for char, alpha in ((fill, 0.28), (stroke, 1)):
        draw_glyph(char, cx, cy, size, theme.with_alpha(color, alpha))


class PlainIcon(Widget):
    """Icône sans pastille, devant le titre d'une ligne. ``kind`` : une clé de ``MODE_ICONS``."""

    def __init__(self, kind, **kw):
        super().__init__(size_hint=(None, None), size=(dp(24), dp(24)), **kw)
        self.kind = kind
        self.bind(pos=self._draw, size=self._draw)
        self._draw()

    def _draw(self, *_):
        self.canvas.clear()
        with self.canvas:
            draw_mode_icon(self.kind, *self.center, self.width, theme.BLUE)


class ModeIcon(Widget):
    """Icône à deux tons sur une pastille arrondie. ``kind`` : une clé de ``MODE_ICONS``.

    ``color`` et ``tile`` remplacent les couleurs de l'icône (étape terminée, par exemple).
    """

    kind = StringProperty("")
    color = ColorProperty(None, allownone=True)
    tile = ColorProperty(None, allownone=True)

    def __init__(self, **kw):
        kw.setdefault("size_hint", (None, None))
        kw.setdefault("size", (dp(44), dp(44)))
        super().__init__(**kw)
        self.bind(pos=self._draw, size=self._draw, kind=self._draw, color=self._draw,
                  tile=self._draw)
        self._draw()

    def _draw(self, *_):
        self.canvas.clear()
        if self.kind not in MODE_ICONS:
            return
        *_glyphs, name = MODE_ICONS[self.kind]
        color = self.color or theme.named(name)
        with self.canvas:
            Color(*(self.tile or theme.named(f"{name}_SOFT")))
            RoundedRectangle(pos=self.pos, size=self.size, radius=[self.width * 0.27])
            draw_mode_icon(self.kind, *self.center, self.width * 0.64, color)
