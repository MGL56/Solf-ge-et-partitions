"""Discussions avec Claude, en plein écran par-dessus l'appli : la liste, avec un nouveau message en bas,
puis les messages de chacune."""
from datetime import datetime

from kivy.clock import Clock
from kivy.graphics import (Color, Rectangle, RoundedRectangle, StencilPop, StencilPush, StencilUnUse,
                           StencilUse)
from kivy.graphics.transformation import Matrix
from kivy.core.window import Window
from kivy.metrics import dp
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
from .text_field import TextField
from .widgets import AppButton, Card, ModeIcon, app, confirm, primary, secondary

STATUS = Table({SENT: "Envoyé", WORKING: "Claude y travaille", REPLIED: "Claude a répondu",
                DONE: "Terminé"})
STATUS_COLORS = {SENT: ("GREY", "GREY_SOFT"), WORKING: ("BLUE", "BLUE_SOFT"),
                 REPLIED: ("OCHRE", "OCHRE_SOFT"), DONE: ("GOOD", "GOOD_SOFT")}
SYNC = 10  # secondes entre deux lectures, discussions ouvertes


def when(stamp: str) -> str:
    """Heure locale d'un message, avec le jour s'il n'est pas d'aujourd'hui."""
    moment = datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone()
    return moment.strftime("%H:%M" if moment.date() == datetime.now().date() else "%d/%m %H:%M")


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
            self._back = RoundedRectangle(radius=[dp(10)])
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
    """État d'une discussion. Pas un bouton : toucher l'état ouvre aussi la discussion."""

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


class TalkRow(ButtonBehavior, Card):
    def __init__(self, talk, unread, **kw):
        super().__init__(**kw)
        row = BoxLayout(size_hint_y=None, height=dp(24), spacing=dp(8))
        title = Label(text=talk["title"], color=theme.INK, bold=True, font_size="15sp", halign="left",
                      valign="middle", shorten=True, shorten_from="right")
        title.bind(size=lambda w, s: setattr(w, "text_size", s))
        row.add_widget(title)
        time = Label(text=when(talk["updated"]), color=theme.MUTED, font_size="12sp", size_hint_x=None,
                     width=dp(76), halign="right", valign="middle")
        time.bind(size=lambda w, s: setattr(w, "text_size", s))
        row.add_widget(time)
        self.add_widget(row)
        color, soft = (getattr(theme, name) for name in STATUS_COLORS[talk["status"]])
        self.add_widget(Pill(STATUS[talk["status"]] + (" •" if unread else ""), color, soft))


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


def bubble(message, attached, chosen=None, on_choose=None):
    """Message de Claude à gauche, les siens à droite. ``on_choose(rang)`` : ses boutons sont actifs."""
    claude = message["claude"]
    line = BoxLayout(size_hint_y=None, padding=(0, 0, dp(36), 0) if claude else (dp(36), 0, 0, 0))
    line.bind(minimum_height=line.setter("height"))
    card = Card(bg=theme.CARD if claude else theme.ACCENT_SOFT, spacing=dp(6))
    edge = [0, 0]  # retrait du texte : les captures, elles, vont presque au bord
    paths = [path for path, name in attached if not name]
    if attached and claude:
        strip = PictureStrip(dp(260))  # une maquette doit se voir en entier, sans l'ouvrir
        strip.show(attached)
        card.add_widget(strip)
    elif attached:
        card.padding = dp(6), dp(6), dp(6), dp(10)
        edge = [dp(8), 0]
        if paths:
            card.add_widget(PictureGrid(paths))
        for path, name in attached:
            if name:
                card.add_widget(FileTile(path, name))
    if message["text"]:
        # Réponses de Claude dans une police proche de celle de son appli ; elle paraît plus petite.
        look = dict(size="16sp", font_name=theme.READING) if claude else dict(size="15sp")
        card.add_widget(label(message["text"], padding=edge, **look))
    for index, (text, effect) in enumerate(message.get("choices") or []):
        choose = (lambda i=index: on_choose(i)) if on_choose else None
        card.add_widget(ChoiceRow(text, effect, choose, index == chosen, index == 0))
    card.add_widget(label(("Claude · " if claude else "") + when(message["time"]) if message["time"] else tr("Envoi…"), size="12sp",
                          color=theme.MUTED, padding=edge))
    line.add_widget(card)
    return line


class ReplyBar(BoxLayout):
    """Message en préparation : captures et fichiers joints, « + », texte, envoi."""

    def __init__(self, tool, number, on_send, **kw):
        super().__init__(orientation="vertical", size_hint_y=None, spacing=dp(8), **kw)
        self.bind(minimum_height=self.setter("height"))
        self.tool = tool
        self.draft = tool.reply_draft(number) if number else tool.draft
        self.strip = PictureStrip(height=dp(84), on_remove=self._remove)
        row = BoxLayout(size_hint_y=None, spacing=dp(8))
        row.bind(minimum_height=row.setter("height"))
        add = self.add = secondary("", lambda: tool.pick(self), icon="add")
        add.bind(pos=self.show_count, size=self.show_count)
        self.send = primary("", on_send, icon="send")
        for button in (add, self.send):
            button.size_hint = None, None
            button.size = dp(48), dp(48)
        hint = tr("Répondre à Claude") if number else tr("Nouveau message")
        self.field = TextField(text=self.draft.text, hint_text=hint,
                               hint_text_color=theme.FAINT, size_hint_y=None, height=dp(48),
                               font_size="16sp", padding=(dp(12), dp(13)), background_normal="",
                               background_active="", background_disabled_normal="",
                               background_color=theme.CARD, foreground_color=theme.INK,
                               disabled_foreground_color=theme.MUTED, cursor_color=theme.ACCENT)
        # Grandit avec le texte, jusqu'à cinq lignes environ.
        self.field.bind(minimum_height=lambda w, h: setattr(w, "height", min(max(h, dp(48)), dp(124))))
        for widget in (add, self.field, self.send):
            row.add_widget(widget)
        self.add_widget(row)
        self.row = row
        self.native = None  # fenêtre de saisie d'Android, ouverte par-dessus
        self.on_send = on_send
        self.show_pictures()

    def on_touch_down(self, touch):
        if self.field.collide_point(*self.field.parent.to_widget(*touch.pos)) and not self.field.disabled \
                and native_text.available():
            self.write()
            return True
        return super().on_touch_down(touch)

    def write(self):
        """Écrit dans un vrai champ d'Android, qui se place lui-même au-dessus du clavier."""
        if self.native is not None:
            return

        def closed(text, send):
            self.native = None
            self.row.opacity = 1
            self.field.text = text
            if self.parent is None:  # page quittée entre-temps
                self.keep()
            elif send:
                self.on_send()
            else:
                self.keep()

        def failed():
            self.native = None
            self.row.opacity = 1
            self.field.focus = True

        self.row.opacity = 0  # la fenêtre d'Android prend sa place
        self.native = native_text.NativeText(
            self.field.text, self.field.hint_text, tr("Envoyer"),
            (theme.CARD, theme.INK, theme.FAINT, theme.ACCENT), int(dp(12)), closed, failed)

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
        if count:
            with self.canvas.after:
                draw_badge(count, self.add.right - dp(16), self.add.top - dp(16), theme.ACCENT)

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
            native.on_close = lambda _text, _send: None
            native.on_failure = lambda: None
            native.close()

    def room(self, bottom):
        """Place à laisser sous la page pour que la fenêtre d'Android recouvre juste la barre vide."""
        top = self.native.top() if self.native is not None else None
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
        bar = BoxLayout(size_hint_y=None, height=dp(56), padding=(dp(4), 0, dp(12), 0), spacing=dp(4))
        back = AppButton(text="‹", font_size="30sp", size_hint=(None, None), size=(dp(48), dp(48)),
                         pos_hint={"center_y": 0.5}, bg=(0, 0, 0, 0), fg=theme.INK)
        back.bind(on_release=lambda *_: self.back())
        bar.add_widget(back)
        self.title = Label(color=theme.INK, font_size="19sp", bold=True, halign="left", valign="middle",
                           shorten=True, shorten_from="right")
        self.title.bind(size=lambda w, s: setattr(w, "text_size", s))
        bar.add_widget(self.title)
        root.add_widget(bar)
        self.update_box = BoxLayout(orientation="vertical", size_hint_y=None, height=0, spacing=dp(4),
                                    padding=(dp(16), 0))
        self.update_box.bind(minimum_height=self.update_box.setter("height"))
        root.add_widget(self.update_box)
        self.note = label("", size="13sp", color=theme.MUTED, halign="center")
        self.scroll = ScrollView(do_scroll_x=False, bar_width=dp(3))
        self.content = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(10),
                                 padding=(dp(16), dp(4), dp(16), dp(16)))
        self.content.bind(minimum_height=self.content.setter("height"))
        self.scroll.add_widget(self.content)
        root.add_widget(self.scroll)
        self.footer = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(8),
                                padding=(dp(16), dp(6), dp(16), dp(12)))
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
        padding = [left, top, right, max(bottom, hidden)]
        if max(abs(new - old) for new, old in zip(padding, self.root_box.padding)) > 1:  # arrondis
            self.root_box.padding = padding
            self._show_link(hidden <= bottom)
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
        self.footer.clear_widgets()
        self.link_button = None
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
        self.refresh()
        self.sync()

    def not_sent(self):
        """Ce qui n'est pas parti est revenu dans les messages en préparation."""
        if self.reply is not None:
            self.reply.drop()
        self.reply = None  # déjà gardé, avant leur retour
        self.show(self.number if (self.number or 0) > 0 else None)

    def _show_list(self, talks):
        self.title.text = tr("Discussions avec Claude")
        self._set_note("" if talks.items else tr("Vos messages et les réponses de Claude seront ici."))
        for talk in talks.items:
            row = TalkRow(talk, talks.is_unread(talk))
            row.bind(on_release=lambda _w, n=talk["number"]: self.show(n))
            self.content.add_widget(row)
        self.scroll.scroll_y = 1

    def _show_talk(self, talks, talk):
        pending = self._pending
        self.title.text = talk["title"] if talk else pending[0].title if pending else tr("Discussions avec Claude")
        self._set_note(STATUS[talk["status"]] if talk else "" if pending else tr("Chargement…"))
        for message in talk["messages"] if talk else []:
            choose = None
            if not pending and talks.can_choose(self.number, message):
                def choose(index, message=message):
                    self._choose(message, index)
            self.content.add_widget(bubble(message, talks.attached(self.number, message),
                                           talks.chosen(self.number, message), choose))
        for parcel in pending:
            self.content.add_widget(bubble(parcel.shown(), parcel.draft.attached()))
        self._show_link(True)

    def _show_link(self, visible):
        """Bouton vers le fil Claude, caché quand le clavier prend la place."""
        link = self.tool.talks.link(self.number) if visible and self.number is not None else ""
        if self.link_button is not None:
            self.footer.remove_widget(self.link_button)
            self.link_button = None
        if link:
            self.link_button = secondary(tr("Ouvrir dans l'appli Claude"),
                                         lambda: dev_mode.open_page(link), icon="next")
            self.footer.add_widget(self.link_button)
