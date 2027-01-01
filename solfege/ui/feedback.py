"""Bouton de remarque, par-dessus tous les écrans : il capture l'écran, on note ce qui ne va pas, et
toutes les remarques partent ensemble vers Claude. Réservé au mode test."""
import os
import threading

from kivy.clock import Clock
from kivy.core.text import Label as CoreLabel
from kivy.core.window import Window
from kivy.graphics import ClearBuffers, ClearColor, Color, Ellipse, Fbo, Rectangle
from kivy.logger import Logger
from kivy.metrics import dp, sp
from kivy.uix.image import Image
from kivy.uix.widget import Widget

from ..core import remark_post
from ..core.feedback import Remarks
from ..core.i18n import tr, trn
from ..platform import dev_mode, github_key, share
from . import theme
from .practice import modal
from .screens.base import label, section
from .text_field import TextField
from .widgets import Card, SwitchRow, app, ask_text, confirm, draw_mode_icon, primary, secondary

SETTING = "feedback_button"
PLACE = "feedback_place"  # [part de la largeur, part de la hauteur]


class FeedbackButton(Widget):
    """Pastille que l'on touche, ou que l'on fait glisser pour la ranger ailleurs."""

    def __init__(self, tool, **kw):
        super().__init__(size_hint=(None, None), size=(dp(46), dp(46)), **kw)
        self.tool = tool
        self._moved = False
        self.bind(pos=self.draw)
        Window.bind(size=self.place)
        self.place()

    def place(self, *_):
        x, y = app().settings_get(PLACE) or (1, 0.4)
        self.pos = x * (Window.width - self.width), y * (Window.height - self.height)
        self.draw()

    def draw(self, *_):
        self.canvas.clear()
        count = "…" if self.tool.sending else self.tool.remarks.waiting
        with self.canvas:
            Color(*theme.OCHRE[:3], 0.9)
            Ellipse(pos=self.pos, size=self.size)
            draw_mode_icon("idea", self.center_x, self.center_y, dp(26), theme.ON_ACCENT)
            if count:
                text = CoreLabel(text=str(count), font_size=dp(12), bold=True)
                text.refresh()
                side = dp(20)
                x, y = self.x - dp(4), self.top - side + dp(4)
                Color(*theme.BAD)
                Ellipse(pos=(x, y), size=(side, side))
                Color(*theme.ON_ACCENT)
                w, h = text.texture.size
                Rectangle(texture=text.texture, pos=(x + (side - w) / 2, y + (side - h) / 2), size=(w, h))

    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return False
        touch.grab(self)
        self._moved = False
        return True

    def on_touch_move(self, touch):
        if touch.grab_current is not self:
            return False
        if abs(touch.x - touch.ox) + abs(touch.y - touch.oy) > dp(12):
            self._moved = True
        if self._moved:
            self.center = (min(max(touch.x, self.width / 2), Window.width - self.width / 2),
                           min(max(touch.y, self.height / 2), Window.height - self.height / 2))
        return True

    def on_touch_up(self, touch):
        if touch.grab_current is not self:
            return False
        touch.ungrab(self)
        if self._moved:
            app().settings_set(PLACE, [self.x / (Window.width - self.width),
                                       self.y / (Window.height - self.height)])
        else:
            self.tool.capture()
        return True


class FeedbackTool:
    def __init__(self):
        self.remarks = Remarks(os.path.join(app().data_dir, "remarques"))
        self.button = None
        self.sending = False
        self._watch = None

    def apply(self):
        """Montre ou retire le bouton, selon le réglage."""
        self._hide()
        if self._watch is not None:
            self._watch.cancel()
            self._watch = None
        if app().settings_get(SETTING, False):
            self._show()
            self._watch = Clock.schedule_interval(self._stay_on_top, 0.5)

    def _show(self):
        if self.button is None:
            self.button = FeedbackButton(self)
            Window.add_widget(self.button)

    def _hide(self):
        if self.button is not None:
            Window.unbind(size=self.button.place)
            Window.remove_widget(self.button)
            self.button = None

    def _stay_on_top(self, _dt):
        """Une fenêtre ouverte après lui le recouvrirait : on veut aussi pouvoir la capturer."""
        if self.button is not None and Window.children[0] is not self.button:
            Window.remove_widget(self.button)
            Window.add_widget(self.button)

    # ------------------------------------------------------------- capture
    def capture(self):
        if self.sending:
            return
        if self.remarks.sent:
            share.forget(self.remarks.clear())
        self._hide()
        Clock.schedule_once(self._shoot, 0)

    def _shoot(self, _dt):
        image = self.remarks.new_image()
        try:
            take_picture(image)
        except OSError as exc:
            Logger.warning(f"Remarque : capture impossible ({exc})")
            self._show()
            return
        self._ask(image)

    def _ask(self, image):
        remarks, screen = self.remarks, app().sm.current
        number = len(remarks.items) + 1
        view, card = modal(tr("Remarque n° {n}", n=number))
        view.pos_hint = {"center_x": 0.5, "top": 0.97}  # le clavier d'Android prend le bas
        view.auto_dismiss = False
        card.add_widget(Image(source=image, nocache=True, size_hint_y=None, height=dp(150)))
        field = TextField(hint_text=tr("Ce qui ne va pas, ou ce que vous voudriez"),
                          hint_text_color=theme.FAINT, size_hint_y=None, height=dp(88),
                          font_size="16sp", padding=(dp(10), dp(10)), background_normal="",
                          background_active="", background_color=theme.PAPER,
                          foreground_color=theme.INK, cursor_color=theme.ACCENT)
        card.add_widget(field)

        def add():
            write_on(image, f"{number}. {screen}" + (f" : {field.text.strip()}" if field.text.strip() else ""))
            remarks.add(image, screen, field.text)

        def keep():
            add()
            view.dismiss()

        def send():
            if field.text.strip() or not remarks.items:
                add()
            view.dismiss()
            self.send()

        card.add_widget(primary(tr("Garder et continuer"), keep, icon="save"))
        card.add_widget(secondary(tr("Tout envoyer à Claude"), send, icon="send"))
        if remarks.items:
            kept = len(remarks.items)
            card.add_widget(label(trn("{n} remarque déjà gardée", "{n} remarques déjà gardées", kept),
                                  size="13sp", color=theme.MUTED, halign="center"))
        card.add_widget(secondary(tr("Annuler"), view.dismiss))
        view.bind(on_dismiss=lambda *_: self._show())
        view.open()

    # --------------------------------------------------------------- envoi
    def send(self):
        """Dépose les remarques sur GitHub si l'appli a une clé, sinon les partage."""
        key = github_key.read()
        if key and self.remarks.items:
            self._post(key)
        elif not self._share():
            confirm(tr("Remarques"), tr("L'envoi n'a pas pu s'ouvrir."), [(tr("Fermer"), None, False)])

    def _post(self, key):
        if self.sending:
            return
        remarks, count = self.remarks, len(self.remarks.items)
        version = app()._version()
        title = trn("{n} remarque", "{n} remarques", count) + f" · {version}"
        message, paths = remarks.message(version), [remarks.path(i) for i in remarks.items]
        self._set_sending(True)

        def finish(failure):
            if failure is None:
                remarks.mark_sent()
            self._set_sending(False)
            if failure is None:
                confirm(tr("Remarques envoyées"), tr("Claude s'en occupe, sans rien d'autre à faire."),
                        [(tr("Continuer"), None, True)])
            else:
                confirm(tr("Remarques non envoyées"), failure,
                        [(tr("Réessayer"), self.send, True, "again"),
                         (tr("Partager avec l'appli Claude"), self._share, False, "send"),
                         (tr("Fermer"), None, False)])

        def run():
            failure = None
            try:
                images = []
                for path in paths:
                    with open(path, "rb") as f:
                        images.append(f.read())
                remark_post.post(key, title, message, images)
            except remark_post.PostError as exc:
                failure = str(exc)
            except Exception as exc:
                Logger.exception("Remarque : échec de l'envoi")
                failure = tr("Erreur inattendue ({exc}).", exc=exc)
            Clock.schedule_once(lambda *_: finish(failure), 0)

        threading.Thread(target=run, daemon=True).start()

    def _set_sending(self, sending):
        self.sending = sending
        if self.button is not None:
            self.button.draw()

    def _share(self):
        """Ouvre l'appli Claude avec toutes les remarques. Faux si rien n'est parti."""
        remarks = self.remarks
        if not remarks.items:
            return False
        share.forget(remarks.shared)
        remarks.shared = []
        images = [(remarks.path(i), f"remarque-{n}.png") for n, i in enumerate(remarks.items, 1)]
        shared = share.send_to_claude(images, remarks.message(app()._version()))
        if shared is not None:
            remarks.mark_sent(shared)
        if self.button is not None:
            self.button.draw()
        return shared is not None


def take_picture(path):
    """Enregistre l'écran dans ``path``, en le redessinant dans une image à part.

    ``Window.screenshot`` relit l'écran lui-même, en RGB : sur téléphone, l'image sort noire."""
    fbo = Fbo(size=Window.size, with_stencilbuffer=True)
    with fbo:
        ClearColor(*Window.clearcolor)
        ClearBuffers(clear_stencil=True)
    layers = [w.canvas for w in reversed(Window.children)]  # du fond vers le dessus
    for layer in layers:
        Window.canvas.remove(layer)
        fbo.add(layer)
    try:
        fbo.draw()
        fbo.texture.save(path, flipped=True)
    finally:
        for layer in layers:
            fbo.remove(layer)
            Window.canvas.add(layer)


def write_on(path, text):
    """Écrit ``text`` au-dessus de la capture : il reste avec elle, où qu'elle arrive."""
    from kivy.core.image import Image as CoreImage

    shot = CoreImage(path, nocache=True).texture
    width, margin = shot.width, int(dp(10))
    line = CoreLabel(text=text, font_size=sp(16), bold=True, color=(0, 0, 0, 1),
                     text_size=(width - 2 * margin, None))
    line.refresh()
    top = line.texture.height + 2 * margin
    fbo = Fbo(size=(width, shot.height + top))
    with fbo:
        Color(1, 1, 1, 1)
        Rectangle(pos=(0, 0), size=fbo.size)
        Rectangle(texture=shot, pos=(0, 0), size=shot.size)
        Color(0, 0, 0, 1)
        Rectangle(texture=line.texture, pos=(margin, shot.height + margin), size=line.texture.size)
    fbo.draw()
    fbo.texture.save(path, flipped=True)


class FeedbackCard(Card):
    """Réglages : affiche le bouton, et renvoie les dernières remarques."""

    def __init__(self, tool, **kw):
        super().__init__(**kw)
        self.tool = tool
        self.add_widget(section(tr("Remarques"), "idea"))
        row = SwitchRow(tr("Bouton de remarque"), tr("Capture l'écran, à envoyer à Claude"), icon="idea",
                        active=bool(app().settings_get(SETTING, False)))
        row.bind(active=self._switch)
        self.add_widget(row)
        if tool.remarks.items:
            self.add_widget(label(trn("{n} remarque gardée", "{n} remarques gardées", len(tool.remarks.items)),
                                  size="13sp", color=theme.MUTED))
            self.add_widget(secondary(tr("Tout envoyer à Claude"), self._send, icon="send"))
            self.add_widget(secondary(tr("Effacer les remarques"), self._clear, icon="delete"))
        self.key_button = secondary(self._key_label(), self._edit_key, icon="connect")
        self.add_widget(self.key_button)

    @staticmethod
    def _key_label():
        return tr("Changer la clé GitHub") if github_key.read() else tr("Ajouter une clé GitHub")

    def _edit_key(self):
        def save(text):
            key = github_key.clean(text)
            try:
                if not key:
                    raise OSError(tr("Ce n'est pas une clé GitHub."))
                github_key.save(key)
            except OSError as exc:
                confirm(tr("Clé GitHub"), str(exc), [(tr("Recommencer"), enter, True, "again"),
                                                    (tr("Fermer"), None, False)])
                return
            self.key_button.text = self._key_label()
            confirm(tr("Clé GitHub"), tr("Clé enregistrée sur ce téléphone."), [(tr("Continuer"), None, True)])

        def enter():
            ask_text(tr("Clé GitHub"), tr("Collez ici la clé créée sur GitHub."), "", save,
                     ok_label=tr("Enregistrer"), hint="github_pat_…", correct=False)

        confirm(tr("Clé GitHub"),
                tr("Elle envoie les remarques sans quitter l'appli. Sur GitHub, choisissez « Only select "
                   "repositories », puis Pianauta-remarques et Solf-ge-et-partitions. Le reste est déjà "
                   "rempli."),
                [(tr("Créer la clé sur GitHub"), lambda: dev_mode.open_page(github_key.PAGE), True, "connect"),
                 (tr("Coller la clé"), enter, False, "write"),
                 (tr("Annuler"), None, False)])

    def _switch(self, _w, active):
        app().settings_set(SETTING, active)
        self.tool.apply()

    def _send(self):
        self.tool.send()

    def _clear(self):
        share.forget(self.tool.remarks.clear())
        self.tool.apply()
        app().sm.current_screen.on_pre_enter()
