"""Bouton pour écrire à Claude, par-dessus tous les écrans : il capture l'écran et ouvre les discussions
(``talks.py``), où la capture attend d'être envoyée. Réservé au mode test."""
import os
import threading
import time

from kivy.clock import Clock
from kivy.core.text import Label as CoreLabel
from kivy.core.window import Window
from kivy.graphics import ClearBuffers, ClearColor, Color, Ellipse, Fbo, Rectangle
from kivy.logger import Logger
from kivy.metrics import dp, sp
from kivy.uix.widget import Widget

from ..core import remark_post
from ..core.feedback import Draft
from ..core.i18n import tr
from ..core.talks import Talks, chosen_mark
from ..platform import dev_mode, github_key, share
from . import theme
from .screens.base import section
from .talks import NEW, TalksView
from .widgets import Card, SwitchRow, app, ask_text, confirm, draw_mode_icon, secondary

SETTING = "feedback_button"
PLACE = "feedback_place"  # [part de la largeur, part de la hauteur]
SLOW_SYNC = 30  # secondes entre deux lectures, quand une réponse est attendue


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
        # Le point : un message attend d'être envoyé. Le nombre : des réponses à lire.
        count = "…" if self.tool.sending else self.tool.talks.unread or ("•" if not self.tool.draft.empty else "")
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
        self.draft = Draft(os.path.join(app().data_dir, "remarques"))
        self.talks = Talks(os.path.join(app().data_dir, "discussions"))
        self.button = None
        self.view = None  # discussions affichées
        self.target = None  # discussion (ou NEW) qui attend la prochaine capture
        self.fresh = False  # dernière capture du nouveau message : peut-être prise juste pour venir lire
        self.sending = False
        self.outgoing = None  # message en cours d'envoi : (discussion ou NEW, titre, message, captures)
        self._watch = None
        self._syncing = False
        self._last_sync = 0

    def apply(self):
        """Montre ou retire le bouton, selon le réglage."""
        self._hide()
        if self._watch is not None:
            self._watch.cancel()
            self._watch = None
        if app().settings_get(SETTING, False):
            self._show()
            self._watch = Clock.schedule_interval(self._tick, 0.5)

    def _show(self):
        if self.button is None and app().settings_get(SETTING, False):
            self.button = FeedbackButton(self)
            Window.add_widget(self.button)

    def _hide(self):
        if self.button is not None:
            Window.unbind(size=self.button.place)
            Window.remove_widget(self.button)
            self.button = None

    def _tick(self, _dt):
        """Une fenêtre ouverte après lui le recouvrirait : on veut aussi pouvoir la capturer."""
        if self.button is not None and Window.children[0] is not self.button:
            Window.remove_widget(self.button)
            Window.add_widget(self.button)
        if self.view is None and self.talks.pending and time.monotonic() - self._last_sync > SLOW_SYNC:
            self.sync()

    def redraw(self):
        if self.button is not None:
            self.button.draw()

    # ------------------------------------------------------------- capture
    def reply_draft(self, number):
        """Réponse en préparation dans une discussion, à part du nouveau message."""
        return Draft(os.path.join(app().data_dir, "reponses", str(number)), number)

    def capture(self):
        if self.sending:
            return
        share.forget(self.draft.shared)
        self.draft.shared = []
        self._hide()
        Clock.schedule_once(self._shoot, 0)

    def _shoot(self, _dt):
        """La capture va au message de la page ouverte, sinon au nouveau message, sous la liste."""
        target, view, a = self.target, self.view, app()
        reply = view.reply if view is not None else None
        screen = a.sm.current
        if reply is not None:
            draft, screen = reply.draft, "discussion" if view.number else "liste des discussions"
        else:
            draft = self.reply_draft(target) if target else self.draft
        image = draft.new_image()
        try:
            take_picture(image)
        except OSError as exc:
            Logger.warning(f"Remarque : capture impossible ({exc})")
            return
        finally:
            self._show()
        draft.add(image, screen, a._version())
        if reply is not None:
            self.fresh = False
            reply.show_pictures()
        else:
            self.fresh = target is None
            self.open_talks(target or None)

    def settle(self, text):
        """Le nouveau message est quitté : sans texte, la capture faite en venant n'est pas gardée."""
        if self.fresh and not text.strip():
            self.draft.remove(len(self.draft.images) - 1)
        self.fresh = False

    # --------------------------------------------------------- discussions
    def open_talks(self, number=None):
        if self.view is not None:
            return
        self.target = None
        self.view = TalksView(self, number)

        def closed(*_):
            self.view = None
            self.redraw()

        self.view.bind(on_dismiss=closed)
        self.view.open()

    def sync(self, number=None, then=None):
        """Relit les discussions, et les messages de ``number``. ``then(erreur)`` ensuite."""
        key = github_key.read()
        if self._syncing or not key:
            return
        self._syncing, self._last_sync = True, time.monotonic()
        since = (self.talks.get(number) or {}).get("since", "")

        def run():
            issues, comments, failure = [], [], None
            try:
                issues = remark_post.fetch_talks(key)
                if number is not None:
                    comments = remark_post.fetch_comments(key, number, since)
            except remark_post.PostError as exc:
                failure = str(exc)
            except Exception as exc:
                Logger.exception("Discussions : échec de la lecture")
                failure = tr("Erreur inattendue ({exc}).", exc=exc)
            Clock.schedule_once(lambda *_: finish(issues, comments, failure), 0)

        def finish(issues, comments, failure):
            self._syncing = False
            if failure is None:
                self.talks.update(issues)
                if number is not None:
                    self.talks.add_comments(number, comments)
            self.redraw()
            if then:
                then(failure)

        threading.Thread(target=run, daemon=True).start()

    # --------------------------------------------------------------- envoi
    def send(self):
        """Dépose le message sur GitHub si l'appli a une clé, sinon le partage."""
        if self.view is not None:  # après un échec, le message a pu être modifié
            self.view.keep_reply()
        key = github_key.read()
        if key and not self.draft.empty:
            self._post(key)
        elif not self._share():
            confirm(tr("Message à Claude"), tr("L'envoi n'a pas pu s'ouvrir."), [(tr("Fermer"), None, False)])

    def send_reply(self, draft):
        """Envoie une réponse depuis sa discussion."""
        self._post(github_key.read(), draft)

    def send_choice(self, number, message, index):
        """Répond en touchant un bouton de Claude. La réponse en préparation reste à part."""
        draft = Draft(os.path.join(app().data_dir, "reponses", f"{number}-choix"), number)
        draft.text, draft.mark = message["choices"][index][0], chosen_mark(message["id"], index)
        self._post(github_key.read(), draft)

    def _post(self, key, draft=None):
        """Envoie en arrière-plan : le message s'affiche aussitôt dans sa discussion."""
        if self.sending:
            return
        draft = draft or self.draft
        title, message, paths, talk = draft.title(), draft.message(app()._version()), draft.paths(), draft.talk
        page = NEW if talk is None else talk
        self.outgoing = page, title, {"claude": False, "text": draft.text.strip(), "time": ""}, paths
        self._set_sending(True)
        if talk is None and self.view is not None:
            self.view.show(NEW)
        elif talk is None:
            self.open_talks(NEW)

        def finish(failure, number):
            self.outgoing = None
            if failure is None:
                try:
                    self.talks.add_sent(number, title, message, paths)
                except OSError as exc:  # il sera relu sur GitHub
                    Logger.warning(f"Discussions : message envoyé, mais pas gardé ({exc})")
                draft.clear()
            self._set_sending(False)
            if self.view is not None:
                self.view.sent(page, number, failure)
            elif failure is None:
                self.sync(number)
            if failure and talk is not None:
                confirm(tr("Message non envoyé"), failure, [(tr("Fermer"), None, True)])
            elif failure:
                confirm(tr("Message non envoyé"), failure,
                        [(tr("Réessayer"), self.send, True, "again"),
                         (tr("Partager avec l'appli Claude"), self._share, False, "send"),
                         (tr("Fermer"), None, False)])

        def run():
            failure, number = None, talk
            try:
                images = []
                for path in paths:
                    with open(path, "rb") as f:
                        images.append(f.read())
                if number is None:
                    number = remark_post.post(key, title, message, images)
                else:
                    remark_post.reply(key, number, message, images)
            except remark_post.PostError as exc:
                failure = str(exc)
            except Exception as exc:
                Logger.exception("Remarque : échec de l'envoi")
                failure = tr("Erreur inattendue ({exc}).", exc=exc)
            Clock.schedule_once(lambda *_: finish(failure, number), 0)

        threading.Thread(target=run, daemon=True).start()

    def _set_sending(self, sending):
        self.sending = sending
        self.redraw()

    def _share(self):
        """Ouvre l'appli Claude avec le message. Faux si rien n'est parti."""
        draft = self.draft
        if draft.empty:
            return False
        for n, item in enumerate(draft.images, 1):  # le texte reste avec l'image, où qu'elle arrive
            if not item.get("titled"):
                write_on(draft.path(item), f"{n}. {item['screen']}"
                         + (f" : {draft.text.strip()}" if n == 1 and draft.text.strip() else ""))
                item["titled"] = True
        images = [(path, f"remarque-{n}.png") for n, path in enumerate(draft.paths(), 1)]
        shared = share.send_to_claude(images, draft.message(app()._version()))
        if shared is not None:
            draft.clear(shared)
            if self.view is not None and self.view.number is None:
                self.view.reply = None  # parti : rien à garder
                self.view.dismiss()
        self.redraw()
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
    """Réglages : affiche le bouton, et ouvre les discussions."""

    def __init__(self, tool, **kw):
        super().__init__(**kw)
        self.tool = tool
        self.add_widget(section(tr("Discuter avec Claude"), "idea"))
        row = SwitchRow(tr("Bouton pour écrire à Claude"), tr("Sur tous les écrans, avec une capture"),
                        icon="idea", active=bool(app().settings_get(SETTING, False)))
        row.bind(active=self._switch)
        self.add_widget(row)
        self.add_widget(secondary(tr("Mes discussions"), tool.open_talks, icon="list"))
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
                tr("Elle envoie vos messages et lit les réponses sans quitter l'appli. Sur GitHub, choisissez « Only select "
                   "repositories », puis Pianauta-remarques et Solf-ge-et-partitions. Le reste est déjà "
                   "rempli."),
                [(tr("Créer la clé sur GitHub"), lambda: dev_mode.open_page(github_key.PAGE), True, "connect"),
                 (tr("Coller la clé"), enter, False, "write"),
                 (tr("Annuler"), None, False)])

    def _switch(self, _w, active):
        app().settings_set(SETTING, active)
        self.tool.apply()
