"""Discussions avec Claude, en plein écran par-dessus l'appli : la liste, avec un nouveau message en bas,
puis les messages de chacune."""
import os
from datetime import datetime, timedelta

from kivy.clock import Clock
from kivy.graphics import (Color, Ellipse, Line, Rectangle, RoundedRectangle, StencilPop, StencilPush, StencilUnUse,
                           StencilUse)
from kivy.graphics.transformation import Matrix
from kivy.core.text import Label as CoreLabel
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView
from kivy.uix.scatter import Scatter
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget

from ..core.attachment import size_text
from ..core.i18n import Table, tr
from ..core.talks import DONE, REPLIED, SENT, WORKING
from ..platform import dev_mode, keyboard, native_text
from . import theme
from .captures import draw_badge
from .screens.base import label
from .screens.library import DotsButton
from .screens.pieces import choose as choose_action
from .text_field import TextField
from .widgets import MODE_ICONS, Card, ModeIcon, app, confirm, draw_mode_icon, primary, secondary

STATUS = Table({SENT: "Envoyé", WORKING: "Claude y travaille", REPLIED: "Claude a répondu",
                DONE: "Terminé"})
STATUS_LOOK = {SENT: ("send", "GREY", "GREY_SOFT"), WORKING: ("wait", "BLUE", "BLUE_SOFT"),
               REPLIED: ("idea", "OCHRE", "OCHRE_SOFT"), DONE: ("check", "GOOD", "GOOD_SOFT")}
SIDE = 42  # dp : boutons ronds et première ligne de la barre de saisie
SYNC = 10  # secondes entre deux lectures, discussions ouvertes


def _local(stamp: str) -> datetime:
    return datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone()


def hour(stamp: str) -> str:
    return _local(stamp).strftime("%H:%M")


def day(stamp: str) -> str:
    """Jour d'un message : « Aujourd'hui », « Hier », sinon la date."""
    date, today = _local(stamp).date(), datetime.now().date()
    if date == today:
        return tr("Aujourd'hui")
    if date == today - timedelta(days=1):
        return tr("Hier")
    return date.strftime("%d/%m" if date.year == today.year else "%d/%m/%Y")


def when(stamp: str) -> str:
    """Dans la liste : l'heure aujourd'hui, le jour avant."""
    return hour(stamp) if _local(stamp).date() == datetime.now().date() else day(stamp)


def shown_title(talk) -> str:
    """Titre donné par Claude. Avant lui, c'est le début du premier message, déjà affiché dessous."""
    first = " ".join(talk["messages"][0]["text"].split()) if talk["messages"] else ""
    start = " ".join(talk["title"].split()).rstrip("….")
    return tr("Nouvelle discussion") if start and first.startswith(start) else talk["title"]


def round_button(icon, action, fg, bg=(0, 0, 0, 0), side=40):
    """Icône dans un disque, sans texte."""
    button = primary("", action, icon=icon, size_hint=(None, None), height=dp(side), width=dp(side),
                     bg=bg, fg=fg)
    button.radius = dp(side) / 2
    return button


class Zoom(Widget):
    """Image en grand : deux doigts l'agrandissent, un doigt la déplace, un double appui bascule."""

    def __init__(self, source, **kw):
        super().__init__(**kw)
        self.sheet = Scatter(do_rotation=False, scale_min=1, scale_max=6, auto_bring_to_front=False,
                             size_hint=(None, None))
        self.picture = Image(source=source, nocache=True)
        self.sheet.add_widget(self.picture)
        self.add_widget(self.sheet)
        with self.canvas.before:
            StencilPush()
            self._mask = Rectangle()
            StencilUse()
        with self.canvas.after:
            StencilUnUse()
            self._unmask = Rectangle()
            StencilPop()
        self.bind(pos=self._reset, size=self._reset)
        self.sheet.bind(transform=self._keep_inside)

    def _reset(self, *_):
        for shape in (self._mask, self._unmask):
            shape.pos, shape.size = self.pos, self.size
        self.sheet.size = self.picture.size = self.size
        self.sheet.scale = 1
        self.sheet.pos = self.pos

    def _keep_inside(self, *_):
        """Ne laisse pas l'image quitter l'écran."""
        (x, y), (width, height) = self.sheet.bbox
        place = (min(self.x, max(x, self.right - width)), min(self.y, max(y, self.top - height)))
        if max(abs(place[0] - x), abs(place[1] - y)) > 0.5:
            self.sheet.pos = place

    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return False
        if touch.is_double_tap:
            bigger = self.sheet.scale < 1.5
            self._reset()
            if bigger:
                self.sheet.apply_transform(Matrix().scale(2.5, 2.5, 1), anchor=self.sheet.to_local(*touch.pos))
            return True
        return super().on_touch_down(touch)


def enlarge(source, on_remove=None):
    """Montre une capture en plein écran. ``on_remove`` : bouton pour la retirer du message."""
    view = ModalView(size_hint=(1, 1), background_color=(0, 0, 0, 0), overlay_color=(0, 0, 0, 0.9))
    root = BoxLayout(orientation="vertical", padding=app().root_box.padding, spacing=dp(8))
    root.add_widget(Zoom(source))
    row = BoxLayout(size_hint_y=None, height=dp(56), padding=(dp(12), 0, dp(12), dp(8)), spacing=dp(8))
    if on_remove:
        def remove():
            view.dismiss()
            on_remove()
        row.add_widget(secondary(tr("Retirer"), remove, icon="delete", size_hint_y=1, height=dp(48)))
    row.add_widget(secondary(tr("Fermer"), view.dismiss, size_hint_y=1, height=dp(48)))
    root.add_widget(row)
    view.add_widget(root)
    view.open()


class Picture(ButtonBehavior, Image):
    """Capture réduite : la toucher l'agrandit."""

    def __init__(self, path, on_remove=None, **kw):
        super().__init__(source=path, nocache=True, size_hint=(None, None), **kw)
        self.on_remove = on_remove
        self._fit()
        self.bind(height=self._fit)
        with self.canvas.before:  # sans bord, une page de discussion se confond avec le fond
            Color(*theme.MUTED[:3], 0.5)
            self._edge = Rectangle()  # pas un trait : il dépasserait de la bande de captures
        self.bind(pos=self._outline, size=self._outline)
        self._outline()

    def _fit(self, *_):
        self.width = self.height * (self.image_ratio or 0.5)

    def _outline(self, *_):
        edge = dp(1)
        self._edge.pos = self.x - edge, self.y - edge
        self._edge.size = self.width + 2 * edge, self.height + 2 * edge

    def on_release(self):
        enlarge(self.source, self.on_remove)


class FileTile(ButtonBehavior, BoxLayout):
    """Fichier joint : son nom et sa taille. ``on_remove`` : le toucher propose de le retirer."""

    def __init__(self, path, name, on_remove=None, **kw):
        super().__init__(size_hint_y=None, padding=(dp(10), dp(6)), spacing=dp(8), **{"height": dp(56), **kw})
        self.name, self.on_remove = name, on_remove
        with self.canvas.before:
            Color(*theme.CARD)
            self._back = RoundedRectangle(radius=[dp(14)])
        self.bind(pos=self._place, size=self._place)
        self.add_widget(ModeIcon(kind="file", size_hint=(None, None), size=(dp(36), dp(36)), pos_hint={"center_y": 0.5}))
        texts = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(40), pos_hint={"center_y": 0.5})
        for text, size, color in ((name, "14sp", theme.INK), (size_text(path), "12sp", theme.MUTED)):
            line = Label(text=text, font_size=size, color=color, halign="left", valign="middle", shorten=True,
                         shorten_from="center")
            line.bind(size=lambda w, s: setattr(w, "text_size", s))
            texts.add_widget(line)
        self.add_widget(texts)

    def _place(self, *_):
        self._back.pos, self._back.size = self.pos, self.size

    def on_release(self):
        if self.on_remove:
            confirm(tr("Fichier joint"), self.name, [(tr("Retirer"), self.on_remove, False, "delete"),
                                                     (tr("Fermer"), None, True)])


class PictureStrip(ScrollView):
    """Captures et fichiers côte à côte."""

    def __init__(self, height, on_remove=None, **kw):
        super().__init__(size_hint_y=None, height=height, do_scroll_y=False, bar_width=dp(3), **kw)
        self.on_remove = on_remove
        self.row = BoxLayout(size_hint_x=None, spacing=dp(8), padding=(0, dp(1)))
        self.row.bind(minimum_width=self.row.setter("width"))
        self.add_widget(self.row)

    def show(self, attached):
        """``attached`` : ``(chemin, nom)``, le nom vide pour une image."""
        self.row.clear_widgets()
        for index, (path, name) in enumerate(attached):
            remove = (lambda i=index: self.on_remove(i)) if self.on_remove else None
            look = dict(height=self.height - dp(2))
            self.row.add_widget(FileTile(path, name, remove, size_hint_x=None, width=dp(210), **look) if name
                                else Picture(path, remove, **look))


class Tile(ButtonBehavior, Widget):
    """Capture dans une bulle : elle remplit sa case, le bas coupé s'il dépasse. La toucher l'agrandit."""

    def __init__(self, path, **kw):
        super().__init__(**kw)
        self.source = path
        self.texture = Image(source=path, nocache=True).texture
        self.bind(pos=self._draw, size=self._draw)

    def _draw(self, *_):
        self.canvas.clear()
        texture = self.texture
        if texture is None or not self.width or not self.height:
            return
        width = min(texture.width, texture.height * self.width / self.height)
        height = min(texture.height, texture.width * self.height / self.width)
        shown = texture.get_region((texture.width - width) / 2, texture.height - height, width, height)
        with self.canvas:
            Color(*theme.MUTED[:3], 0.35)  # sans bord, une page claire se confond avec la bulle
            RoundedRectangle(pos=(self.x - dp(1), self.y - dp(1)), radius=[dp(11)],
                             size=(self.width + dp(2), self.height + dp(2)))
            # Des coins ronds par découpe : un ``RoundedRectangle`` déforme un morceau de texture.
            StencilPush()
            RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(10)])
            StencilUse()
            Color(1, 1, 1, 1)
            Rectangle(pos=self.pos, size=self.size, texture=shown)
            StencilUnUse()
            RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(10)])
            StencilPop()

    def on_release(self):
        enlarge(self.source)


class PictureGrid(BoxLayout):
    """Captures d'un message, sur toute la largeur de sa bulle : deux par ligne, une seule en grand."""

    def __init__(self, paths, **kw):
        super().__init__(orientation="vertical", size_hint_y=None, spacing=dp(6), padding=dp(1), **kw)
        self.bind(minimum_height=self.setter("height"))
        for start in range(0, len(paths), 2):
            row = BoxLayout(size_hint_y=None, spacing=dp(6))
            row.bind(width=lambda w, width: setattr(w, "height", width * (1.2 if len(paths) == 1 else 0.6)))
            for path in paths[start:start + 2]:
                row.add_widget(Tile(path))
            self.add_widget(row)


class Pill(Label):
    """Petit texte sur une pastille arrondie."""

    def __init__(self, text, color, soft, **kw):
        super().__init__(text=text, color=color, font_size="12sp", bold=True, size_hint=(None, None),
                         height=dp(26), **kw)
        self.bind(texture_size=lambda w, s: setattr(w, "width", s[0] + dp(20)))
        with self.canvas.before:
            Color(*soft)
            self._back = RoundedRectangle(radius=[dp(13)])
        self.bind(pos=self._place, size=self._place)

    def _place(self, *_):
        self._back.pos, self._back.size = self.pos, self.size


def one_line(text, size, color, halign="left", **kw):
    """Texte sur une ligne, coupé à droite s'il est trop long."""
    line = Label(text=text, font_size=size, color=color, halign=halign, valign="middle", shorten=True,
                 shorten_from="right", **kw)
    line.bind(size=lambda w, s: setattr(w, "text_size", s))
    return line


class TalkRow(ButtonBehavior, BoxLayout):
    """Discussion dans la liste : son état en icône, son titre, puis son dernier message et son menu."""

    def __init__(self, talk, unread, on_menu, last=False, **kw):
        super().__init__(size_hint_y=None, height=dp(72), padding=(dp(12), dp(12)), spacing=dp(12), **kw)
        self.icon, color, soft = STATUS_LOOK[talk["status"]]
        self.color, self.soft = theme.named(color), theme.named(soft)
        self.last = last
        self.mark = Widget(size_hint=(None, None), size=(dp(44), dp(44)), pos_hint={"center_y": 0.5})
        self.add_widget(self.mark)
        texts = BoxLayout(orientation="vertical", spacing=dp(2))
        top = BoxLayout(spacing=dp(8))
        top.add_widget(one_line(shown_title(talk) if talk["status"] != SENT else talk["title"], "16sp",
                                theme.INK, bold=True))
        top.add_widget(one_line(when(talk["updated"]), "12sp", theme.ACCENT if unread else theme.MUTED,
                                halign="right", bold=unread, size_hint_x=None, width=dp(72)))
        texts.add_widget(top)
        bottom = BoxLayout(spacing=dp(8))
        message = talk["messages"][-1] if talk["messages"] else {"claude": False, "text": ""}
        text = " ".join(message["text"].split())
        answer = talk["status"] == REPLIED and message["claude"] and text and not unread
        if not answer:  # une réponse pas encore ouverte n'est pas encore lue non plus par l'appli
            state = Label(text=STATUS[talk["status"]], font_size="13sp", bold=True, color=self.color,
                          size_hint_x=None)
            state.bind(texture_size=lambda w, s: setattr(w, "width", s[0]))
            bottom.add_widget(state)
            text = "" if unread or talk["status"] == REPLIED or text.startswith(talk["title"].rstrip("…")) else text
        bottom.add_widget(one_line(text, "13sp", theme.MUTED))
        self.dot = Widget(size_hint_x=None, width=dp(10)) if unread else None
        if unread:
            bottom.add_widget(self.dot)
        menu = DotsButton(width=dp(36))
        menu.bind(on_release=lambda *_: on_menu())
        bottom.add_widget(menu)
        texts.add_widget(bottom)
        self.add_widget(texts)
        self._redraw = Clock.create_trigger(self._draw, -1)
        for widget in filter(None, (self, self.mark, self.dot)):
            widget.bind(pos=self._redraw, size=self._redraw)
        self.bind(state=self._redraw)

    def _draw(self, *_):
        self.canvas.before.clear()
        with self.canvas.before:
            if self.state == "down":
                Color(*theme.GREY_SOFT)
                RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(16)])
            elif not self.last:
                Color(*theme.BORDER)
                Rectangle(pos=(self.x + dp(68), self.y), size=(self.width - dp(80), dp(1)))
            Color(*self.soft)
            Ellipse(pos=self.mark.pos, size=self.mark.size)
            draw_mode_icon(self.icon, *self.mark.center, dp(24), self.color)
            if self.dot is not None:
                Color(*theme.ACCENT)
                Ellipse(pos=(self.dot.x, self.dot.center_y - dp(5)), size=(dp(10), dp(10)))


class ChoiceRow(ButtonBehavior, Card):
    """Choix proposé par Claude : son nom, puis ce qui se passe si on le touche."""

    def __init__(self, text, effect, on_choose=None, chosen=False, first=False, **kw):
        look = theme.GOOD_SOFT if chosen else theme.ACCENT_SOFT if on_choose and first else theme.PAPER
        super().__init__(bg=look, spacing=dp(2), padding=(dp(12), dp(10)), **kw)
        open_ = on_choose is not None
        color = theme.GOOD if chosen else theme.ACCENT if open_ else theme.MUTED
        self.add_widget(label(text, size="15sp", bold=True, color=color))
        if effect:
            self.add_widget(label(effect, size="13sp", color=theme.MUTED))
        if chosen:
            self.add_widget(Pill(tr("Choisi"), theme.GOOD, theme.CARD))
        self.active = open_  # pas ``disabled`` : il effacerait presque le texte
        if open_:
            self.bind(on_release=lambda *_: on_choose(),
                      state=lambda _w, state: setattr(self, "opacity", 0.6 if state == "down" else 1))


class Bubble(BoxLayout):
    """Fond d'un message : coins ronds, sauf celui du côté de son auteur. Blanc et cerné pour Claude."""

    def __init__(self, claude=False, **kw):
        super().__init__(orientation="vertical", size_hint=(None, None), spacing=dp(2), **kw)
        self.bind(minimum_height=self.setter("height"))
        with self.canvas.before:
            radius = [dp(20), dp(20), dp(20), dp(6)] if claude else [dp(20), dp(20), dp(6), dp(20)]
            Color(*(theme.BORDER if claude else theme.ACCENT_SOFT))
            self._edge = RoundedRectangle(radius=radius)
            Color(*(theme.CARD if claude else theme.ACCENT_SOFT))
            self._back = RoundedRectangle(radius=radius)
        self.bind(pos=self._place, size=self._place)

    def _place(self, *_):
        edge = dp(0.5)
        self._edge.pos, self._edge.size = self.pos, self.size
        self._back.pos = self.x + edge, self.y + edge
        self._back.size = self.width - 2 * edge, self.height - 2 * edge


def _fit(line, card, lines, limit):
    """Largeur de la bulle : celle de son texte, sans dépasser ``limit`` de la ligne. ``lines`` : textes
    à faire tenir ; vide, la bulle prend toute la place permise."""
    def fit(*_):
        room = line.width * limit
        if lines:
            widest = max(CoreLabel(text=part, font_size=look.font_size, font_name=look.font_name)
                         .get_extents(part)[0] for look in lines for part in look.text.splitlines() or [""])
            room = min(room, widest + card.padding[0] + card.padding[2] + dp(2))
        card.width = room

    line.bind(width=fit)
    card.bind(height=line.setter("height"))
    line.add_widget(card)
    return line


def _own_bubble(message, attached, sent):
    """Son message, à droite, pas plus large que son texte. ``sent`` : pas encore lu par Claude."""
    line = AnchorLayout(anchor_x="right", size_hint_y=None)
    edge = dp(6) if attached else dp(14)
    card = Bubble(padding=(edge, edge if attached else dp(9), edge, dp(7)))
    if attached:
        card.spacing = dp(5)
    inner = [dp(8), 0] if attached else [0, 0]
    paths = [path for path, name in attached if not name]
    if paths:
        card.add_widget(PictureGrid(paths))
    for path, name in attached:
        if name:
            card.add_widget(FileTile(path, name))
    text = label(message["text"], size="16sp", padding=inner) if message["text"] else None
    if text:
        card.add_widget(text)
    state = tr("Envoi…") if not message["time"] else hour(message["time"])
    if sent and message["time"]:
        state += " · " + STATUS[SENT]
    time = label(state, size="11sp", color=theme.MUTED, halign="right", padding=inner)
    card.add_widget(time)

    return _fit(line, card, [] if attached else [w for w in (text, time) if w], 0.84)


def _claude_message(message, attached, chosen, on_choose):
    """Message de Claude, à gauche, dans une police proche de celle de son appli."""
    line = AnchorLayout(anchor_x="left", size_hint_y=None)
    card = Bubble(claude=True, padding=(dp(14), dp(11), dp(14), dp(8)))
    card.spacing = dp(6)
    if attached:
        strip = PictureStrip(dp(260))  # une maquette doit se voir en entier, sans l'ouvrir
        strip.show(attached)
        card.add_widget(strip)
    text = label(message["text"], size="16sp", font_name=theme.READING, line_height=1.05) if message["text"] else None
    if text:
        card.add_widget(text)
    choices = message.get("choices") or []
    for index, (name, effect) in enumerate(choices):
        choose = (lambda i=index: on_choose(i)) if on_choose else None
        card.add_widget(ChoiceRow(name, effect, choose, index == chosen, index == 0))
    time = label("Claude · " + hour(message["time"]), size="11sp", color=theme.MUTED)
    card.add_widget(time)
    return _fit(line, card, [] if attached or choices else [w for w in (text, time) if w], 0.9)


def bubble(message, attached, chosen=None, on_choose=None, sent=False):
    """Message de Claude à gauche, les siens à droite. ``on_choose(rang)`` : ses boutons sont actifs."""
    return _claude_message(message, attached, chosen, on_choose) if message["claude"] \
        else _own_bubble(message, attached, sent)


class Typing(BoxLayout):
    """« Claude y travaille », avec trois points qui s'animent."""

    def __init__(self, **kw):
        super().__init__(size_hint_y=None, height=dp(32), padding=(dp(4), 0), spacing=dp(10), **kw)
        self.dots = Widget(size_hint_x=None, width=dp(30))
        self.add_widget(self.dots)
        self.add_widget(one_line(STATUS[WORKING], "13sp", theme.MUTED))
        self._clock = None
        self.bind(parent=self._run)
        self.dots.bind(pos=self._draw, size=self._draw)

    def _run(self, *_):
        if self._clock is not None:
            self._clock.cancel()
        self._clock = Clock.schedule_interval(self._draw, 0.3) if self.parent is not None else None

    def _draw(self, *_):
        active = int(Clock.get_boottime() / 0.3) % 4
        self.dots.canvas.clear()
        with self.dots.canvas:
            for index in range(3):
                Color(*theme.BLUE[:3], 1 if index == active else 0.35)
                Ellipse(pos=(self.dots.x + index * dp(10), self.dots.center_y - dp(3.5)), size=(dp(7), dp(7)))


def centered(widget, height):
    line = AnchorLayout(size_hint_y=None, height=height)
    line.add_widget(widget)
    return line


class Composer(BoxLayout):
    """Barre de saisie arrondie : « + », texte, envoi."""

    def __init__(self, **kw):
        super().__init__(size_hint_y=None, padding=dp(5), spacing=dp(2), **kw)
        self.bind(minimum_height=self.setter("height"), pos=self._draw, size=self._draw)

    def _draw(self, *_):
        self.canvas.before.clear()
        radius = dp(SIDE + 10) / 2
        with self.canvas.before:
            Color(*theme.CARD)
            RoundedRectangle(pos=self.pos, size=self.size, radius=[radius])
            Color(*theme.BORDER)
            Line(rounded_rectangle=(*self.pos, *self.size, radius), width=dp(0.5))


class ReplyBar(BoxLayout):
    """Message en préparation : captures et fichiers joints, « + », texte, envoi."""

    def __init__(self, tool, number, on_send, **kw):
        super().__init__(orientation="vertical", size_hint_y=None, spacing=dp(8), **kw)
        self.bind(minimum_height=self.setter("height"))
        self.tool = tool
        self.draft = tool.reply_draft(number) if number else tool.draft
        self.strip = PictureStrip(height=dp(84), on_remove=self._remove)
        row = Composer()
        add = self.add = round_button("add", self.join, theme.MUTED, side=SIDE)
        add.bind(pos=self.show_count, size=self.show_count)
        self.send = round_button("send", on_send, theme.ON_ACCENT, theme.ACCENT, side=SIDE)
        hint = tr("Répondre à Claude") if number else tr("Nouveau message")
        self.field = TextField(text=self.draft.text, hint_text=hint,
                               hint_text_color=theme.FAINT, size_hint_y=None, height=dp(SIDE),
                               font_size="16sp", padding=(dp(8), dp(10)), background_normal="",
                               background_active="", background_disabled_normal="",
                               background_color=(0, 0, 0, 0), foreground_color=theme.INK,
                               disabled_foreground_color=theme.MUTED, cursor_color=theme.ACCENT)
        # Grandit avec le texte, jusqu'à cinq lignes environ.
        self.field.bind(minimum_height=lambda w, h: setattr(w, "height", min(max(h, dp(SIDE)), dp(124))))
        for widget in (add, self.field, self.send):
            row.add_widget(widget)
        self.add_widget(row)
        self.row = row
        self.native = None  # fenêtre de saisie d'Android, ouverte par-dessus
        self._last_top = None
        self.on_send = on_send
        self.show_pictures()

    def on_touch_down(self, touch):
        if self.field.collide_point(*self.field.parent.to_widget(*touch.pos)) and not self.field.disabled \
                and native_text.available():
            self.write()
            return True
        return super().on_touch_down(touch)

    def join(self):
        """Joindre des captures, une photo ou un fichier."""
        self.tool.pick(self)

    def write(self):
        """Écrit dans un vrai champ d'Android, qui se place lui-même au-dessus du clavier."""
        if self.native is not None:
            return

        def closed(text, action):
            self.native = None
            self._show_row(True)
            self.field.text = text
            if self.parent is None:  # page quittée entre-temps
                self.keep()
            elif action == native_text.SEND:
                self.on_send()
            else:
                self.keep()
                if action == native_text.JOIN:
                    self.join()

        def failed():
            self.native = None
            self._show_row(True)
            self.field.focus = True

        self._show_row(False)  # la fenêtre d'Android prend sa place, avec le même dessin
        look = native_text.Look(
            page=theme.PAPER, field=theme.CARD, border=theme.BORDER, ink=theme.INK, faint=theme.FAINT,
            accent=theme.ACCENT, on_accent=theme.ON_ACCENT, join=self.add.fg,
            font=os.path.join(theme.FONTS, "Icons.otf"), join_icon=MODE_ICONS["add"][1],
            send_icon=MODE_ICONS["send"][1], dp=dp(1), side=SIDE)
        self.native = native_text.NativeText(self.field.text, self.field.hint_text,
                                             (tr("Joindre au message"), tr("Envoyer")), look, closed, failed)

    def _show_row(self, shown):
        self.row.opacity = 1 if shown else 0
        self.show_count()

    def show_pictures(self):
        attached = self.draft.attached()
        self.strip.show(attached)
        if attached and self.strip.parent is None:
            self.add_widget(self.strip, index=1)
        elif not attached and self.strip.parent is not None:
            self.remove_widget(self.strip)

        self.show_count()

    def show_count(self, *_):
        """Nombre de captures en réserve, sur le « + »."""
        self.canvas.after.clear()
        count = len(self.tool.store.images)
        self.add.fg = theme.ACCENT if count else theme.MUTED
        if count and self.native is None and self.row.opacity:  # sinon il dépasserait de la fenêtre d'Android
            with self.canvas.after:
                draw_badge(count, self.add.right - dp(16), self.add.top - dp(18), theme.ACCENT)

    def _remove(self, index):
        """Une capture retirée retourne dans la réserve ; le reste est encore sur le téléphone."""
        if self.draft.images[index]["name"]:
            self.draft.remove(index)
        else:
            self.draft.move(index, self.tool.store)
        self.show_pictures()

    def keep(self):
        """Garde le message commencé."""
        if self.native is not None:
            self.field.text = self.native.text()
        self.draft.text = self.field.text
        if self.draft.empty:
            self.draft.clear()
        else:
            self.draft.save()

    def close(self):
        """La page est quittée : la fenêtre d'Android la suit, et son texte est gardé."""
        if self.native is not None:
            self.native.close()

    def drop(self):
        """La barre va être remplacée : ferme la fenêtre d'Android sans reprendre son texte, déjà gardé."""
        native, self.native = self.native, None
        if native is not None:
            native.on_close = lambda _text, _action: None
            native.on_failure = lambda: None
            native.close()

    def room(self, bottom):
        """Place à laisser sous la page pour que la fenêtre d'Android recouvre juste la barre vide.
        ``None`` : pas encore connue."""
        top = self.native.top() if self.native is not None else None
        settled, self._last_top = top == self._last_top, top
        if not settled:  # elle est encore en train de se placer
            return None
        return bottom if top is None else max(bottom, int(Window.height - top - self.row.height - dp(12)))

    def empty(self):
        """Le message est en route : il s'affiche au-dessus, et la barre attend le suivant."""
        self.field.focus = False
        self.field.text = ""
        self.show_pictures()


class TalksView(ModalView):
    def __init__(self, tool, number=None, **kw):
        super().__init__(size_hint=(1, 1), background="", background_color=theme.PAPER,
                         overlay_color=(0, 0, 0, 0), auto_dismiss=False, **kw)
        self.tool = tool
        self.number = None  # discussion affichée (négatif : en création), sinon la liste
        self.failure = None
        self._update_shown = "", False
        self._shown = None
        self.reply = None  # message en préparation : réponse, ou nouveau message sous la liste
        root = BoxLayout(orientation="vertical", padding=app().root_box.padding)
        bar = BoxLayout(size_hint_y=None, height=dp(56), padding=(dp(4), 0, dp(4), 0), spacing=dp(4))
        back = round_button("back", self.back, theme.INK, side=48)
        # Remplace ici la pastille, qui cachait les messages.
        capture = round_button("idea", tool.capture, theme.OCHRE, side=48)
        self.title = one_line("", "18sp", theme.INK, bold=True)
        for widget in (back, self.title, capture):
            if widget is not self.title:
                widget.pos_hint = {"center_y": 0.5}
            bar.add_widget(widget)
        self.bar = bar
        self.menu = DotsButton()
        self.menu.bind(on_release=lambda *_: self._menu(self.number))
        root.add_widget(bar)
        self.update_box = BoxLayout(orientation="vertical", size_hint_y=None, height=0, spacing=dp(4),
                                    padding=(dp(16), 0))
        self.update_box.bind(minimum_height=self.update_box.setter("height"))
        root.add_widget(self.update_box)
        self.note = label("", size="13sp", color=theme.MUTED, halign="center")
        self.scroll = ScrollView(do_scroll_x=False, bar_width=dp(3), always_overscroll=False)
        self.content = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(10),
                                 padding=(dp(16), dp(4), dp(16), dp(16)))
        self.content.bind(minimum_height=self.content.setter("height"))
        self.scroll.add_widget(self.content)
        root.add_widget(self.scroll)
        self.footer = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(8),
                                padding=(dp(12), dp(6), dp(12), dp(10)))
        self.footer.bind(minimum_height=self.footer.setter("height"))
        root.add_widget(self.footer)
        self.root_box = root
        self.add_widget(root)
        self._clock = Clock.schedule_interval(lambda _dt: self.sync(), SYNC)
        self._keyboard_clock = Clock.schedule_interval(self._clear_keyboard, 0.1)
        self._update_clock = Clock.schedule_interval(self._show_update, 0.5)
        self.bind(on_dismiss=self._closed)
        self.show(number)
        self._show_update()

    def _closed(self, *_):
        self._clock.cancel()
        self._keyboard_clock.cancel()
        self._update_clock.cancel()
        self.keep_reply()
        if self.reply is not None:
            self.reply.close()

    @property
    def _pending(self):
        """Messages de cette discussion en cours d'envoi."""
        return self.tool.outbox.of(self.number)

    def keep_reply(self):
        if self.reply is not None:
            self.reply.keep()

    def _show_update(self, *_):
        """Mode test : bouton pour installer la nouvelle version, puis l'avancement."""
        watch = app().updates
        status = watch.status if watch else ""
        ready = bool(watch and watch.sha and not watch.updater.busy)
        if (status, ready) == self._update_shown:
            return
        self._update_shown = status, ready
        self.update_box.clear_widgets()
        if status:
            self.update_box.add_widget(label(status, size="13sp", color=theme.MUTED, halign="center"))
        if ready:
            self.update_box.add_widget(primary(tr("Mettre à jour l'appli"), watch.update, icon="update"))

    def _clear_keyboard(self, _dt):
        """Remonte la page au-dessus du clavier, et montre les derniers messages."""
        left, top, right, bottom = app().root_box.padding
        typing = self.reply is not None and self.reply.field.focus
        if self.reply is not None and self.reply.native is not None:
            hidden = self.reply.room(bottom)
        else:
            hidden = keyboard.covered(typing, Window.width, Window.height)
        if self.content.height <= self.scroll.height and self.scroll.scroll_y != 1:
            self.scroll.scroll_y = 1  # un changement de taille peut pousser un texte court hors de l'écran
        if hidden is None:
            return
        padding = [left, top, right, max(bottom, hidden)]
        if max(abs(new - old) for new, old in zip(padding, self.root_box.padding)) > 1:  # arrondis
            self.root_box.padding = padding
            Clock.schedule_once(self._to_last, 0.05)

    def _handle_keyboard(self, _window, key, *_):
        """Bouton retour d'Android : de la discussion à la liste, puis à l'appli."""
        if key != 27:
            return False
        self.back()
        return True

    def back(self):
        if self.number is None:
            self.dismiss()
        else:
            self.show(None)

    def show(self, number):
        self.keep_reply()
        if self.reply is not None:
            self.reply.close()
        self.number, self._shown = number, None
        self._show_menu()
        self.footer.clear_widgets()
        self.reply = ReplyBar(self.tool, number, self._send)
        self.footer.add_widget(self.reply)
        self.refresh()
        self.sync()

    def sync(self):
        number = self.number

        def done(failure):
            self.failure = failure
            if self.number == number and self._window is not None:
                self.refresh()
            elif self._window is not None:  # autre page ouverte pendant la lecture
                self.sync()

        self.tool.sync(number if (number or 0) > 0 else None, done)

    def refresh(self):
        """Redessine seulement si quelque chose a changé, pour ne pas bouger sous le doigt."""
        talks = self.tool.talks
        talk = talks.get(self.number)
        if talk:
            talks.mark_seen(self.number)
            self.tool.redraw()  # le nombre sur la pastille
        state = (self.failure, [(t["number"], t["updated"], t["title"]) for t in talks.items],
                 talk and (len(talk["messages"]), talk["status"], talk["messages"][0]["captures"]),
                 [p.draft.folder for p in self._pending])
        if repr(state) == self._shown:
            return
        bottom = self._shown is None or self.scroll.scroll_y < 0.05 or self.content.height <= self.scroll.height
        self._shown = repr(state)
        self.content.clear_widgets()
        if self.number is None:
            self._show_list(talks)
        else:
            self._show_talk(talks, talk)
            if bottom:
                Clock.schedule_once(self._to_last, 0.1)
        if self.failure:
            self._set_note(self.failure)

    def _to_last(self, _dt):
        """Dernier message, sauf si tout tient à l'écran. La liste, elle, commence par le plus récent."""
        self.scroll.scroll_y = 0 if self.number is not None and self.content.height > self.scroll.height else 1

    def _set_note(self, text):
        """Ligne sous le titre, sans place perdue quand elle est vide."""
        self.note.text = text
        if text and self.note.parent is None:
            self.root_box.add_widget(self.note, index=2)
        elif not text and self.note.parent is not None:
            self.root_box.remove_widget(self.note)

    def _send(self):
        bar = self.reply
        bar.keep()
        if bar.draft.empty:
            return
        if self.number is None:
            self.tool.send()
        else:
            self.tool.send_reply(bar.draft)
            self._to_end()

    def _choose(self, message, index):
        if not self._pending:
            self.tool.send_choice(self.number, message, index)
            self._to_end()

    def _to_end(self):
        """Montre le message qui vient de partir."""
        self._shown = None
        self.refresh()

    def sent(self, page, number):
        """Un message de ``page`` est arrivé dans la discussion ``number``. La barre ne bouge pas : la
        suite est peut-être en train de s'écrire."""
        if self.number == page:
            self.number = number
            self._show_menu()
        self.refresh()
        self.sync()

    def _show_menu(self):
        """Menu en haut d'une discussion. Pas dans la liste, ni avant que la discussion soit créée."""
        wanted = (self.number or 0) > 0
        if wanted and self.menu.parent is None:
            self.bar.add_widget(self.menu, index=1)
        elif not wanted and self.menu.parent is not None:
            self.bar.remove_widget(self.menu)

    def _menu(self, number):
        talk = self.tool.talks.get(number)
        if talk is None or self.tool.outbox.of(number):  # un message en route la rouvrirait
            return
        choices = [("delete", tr("Supprimer"), tr("La retirer de l'appli, avec ses captures"),
                    lambda: self._ask_delete(talk))]
        if talk["status"] != DONE:
            choices.insert(0, ("check", tr("Terminer"), tr("Un nouveau message la rouvrira"),
                               lambda: self.tool.finish(number)))
        choose_action(shown_title(talk), choices)

    def _ask_delete(self, talk):
        confirm(tr("Supprimer la discussion ?"),
                tr("« {title} » disparaîtra de l'appli. Une copie restera sur GitHub.", title=shown_title(talk)),
                [(tr("Supprimer"), lambda: self.tool.finish(talk["number"], delete=True), True, "delete"),
                 (tr("Annuler"), None, False)])

    def finished(self, number, deleted):
        """La discussion vient d'être terminée ou supprimée."""
        if deleted and self.number == number:
            self.show(None)
        else:
            self.refresh()

    def not_sent(self):
        """Ce qui n'est pas parti est revenu dans les messages en préparation."""
        if self.reply is not None:
            self.reply.drop()
        self.reply = None  # déjà gardé, avant leur retour
        self.show(self.number if (self.number or 0) > 0 else None)

    def _show_list(self, talks):
        self.title.text = tr("Discussions avec Claude")
        self._set_note("" if talks.items else tr("Vos messages et les réponses de Claude seront ici."))
        self.content.spacing, self.content.padding = 0, (dp(4), 0, dp(4), dp(12))
        for done, group in talks.groups:
            self.content.add_widget(one_line(f"{tr('Terminées') if done else tr('En cours')} · {len(group)}", "14sp",
                                             theme.MUTED, bold=True, size_hint_y=None, height=dp(40),
                                             padding=(dp(12), 0)))
            for talk in group:
                row = TalkRow(talk, talks.is_unread(talk), lambda n=talk["number"]: self._menu(n), talk is group[-1])
                row.bind(on_release=lambda _w, n=talk["number"]: self.show(n))
                self.content.add_widget(row)
        self.scroll.scroll_y = 1

    def _show_talk(self, talks, talk):
        pending = self._pending
        self.content.spacing, self.content.padding = dp(10), (dp(14), dp(4), dp(14), dp(12))
        self.title.text = shown_title(talk) if talk else tr("Nouvelle discussion") if pending \
            else tr("Discussions avec Claude")
        self._set_note("" if talk or pending else tr("Chargement…"))
        # Une discussion ouverte par Claude commence par un message vide : sa question est le suivant.
        messages = [m for m in talk["messages"] if not m["claude"] or m["text"] or m["captures"]] if talk else []
        date = None
        for message in messages:
            if day(message["time"]) != date:
                date = day(message["time"])
                self.content.add_widget(centered(Pill(date, theme.MUTED, theme.GREY_SOFT), dp(34)))
            choose = None
            if not pending and talks.can_choose(self.number, message):
                def choose(index, message=message):
                    self._choose(message, index)
            self.content.add_widget(bubble(message, talks.attached(self.number, message),
                                           talks.chosen(self.number, message), choose,
                                           talk["status"] == SENT and message is messages[-1]))
        for parcel in pending:
            self.content.add_widget(bubble(parcel.shown(), parcel.draft.attached()))
        if talk and talk["status"] == WORKING:
            self.content.add_widget(Typing())
        elif talk and talk["status"] == DONE and not pending:
            self.content.add_widget(centered(Pill(STATUS[DONE], theme.GOOD, theme.GOOD_SOFT), dp(34)))
        link = talks.link(self.number)
        if link:
            button = secondary(tr("Ouvrir dans l'appli Claude"), lambda: dev_mode.open_page(link),
                               icon="next", height=dp(40), font_size="13sp", size_hint=(None, None), width=dp(236))
            button.radius = dp(20)
            self.content.add_widget(centered(button, dp(48)))
