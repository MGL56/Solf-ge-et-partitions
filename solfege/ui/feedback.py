"""Bouton pour écrire à Claude, par-dessus tous les écrans : un appui ouvre les discussions (``talks.py``),
un appui long ajoute l'écran à la réserve de captures (``captures.py``). Réservé au mode test."""
import os
import shutil
import threading
import time

from kivy.clock import Clock
from kivy.core.text import Label as CoreLabel
from kivy.core.window import Window
from kivy.graphics import ClearBuffers, ClearColor, Color, Ellipse, Fbo, Rectangle
from kivy.logger import Logger
from kivy.metrics import dp, sp
from kivy.uix.widget import Widget

from ..core import attachment, remark_post
from ..core.feedback import Draft
from ..core.i18n import tr
from ..core.outbox import Outbox
from ..core.talks import Talks, chosen_mark
from ..platform import dev_mode, files, github_key, share
from . import theme
from .captures import CapturesView, Notice, draw_badge
from .screens.base import section
from .talks import TalksView
from .widgets import Card, SwitchRow, app, ask_text, confirm, draw_mode_icon, secondary

SETTING = "feedback_button"
PLACE = "feedback_place"  # [part de la largeur, part de la hauteur]
HOLD = 0.5  # secondes d'appui pour capturer
SLOW_SYNC = 30  # secondes entre deux lectures, quand une réponse est attendue
IDLE_SYNC = 120  # sinon : Claude peut poser une question sans attendre de message


class FeedbackButton(Widget):
    """Pastille : un appui ouvre les discussions, un appui long capture, la faire glisser la range ailleurs."""

    def __init__(self, tool, **kw):
        super().__init__(size_hint=(None, None), size=(dp(46), dp(46)), **kw)
        self.tool = tool
        self._moved = self._held = False
        self._hold = Clock.create_trigger(self._long_press, HOLD)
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
            # Pas ``center`` : il n'est pas encore à jour quand ``pos`` change.
            draw_mode_icon("idea", self.x + self.width / 2, self.y + self.height / 2, dp(26), theme.ON_ACCENT)
            if count:
                draw_badge(count, self.x - dp(4), self.top - dp(16), theme.BAD)

    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return False
        touch.grab(self)
        self._moved = self._held = False
        self._hold()
        return True

    def _long_press(self, _dt):
        self._held = True
        self.tool.capture()

    def on_touch_move(self, touch):
        if touch.grab_current is not self:
            return False
        if not self._held and abs(touch.x - touch.ox) + abs(touch.y - touch.oy) > dp(12):
            self._moved = True
            self._hold.cancel()
        if self._moved:
            self.center = (min(max(touch.x, self.width / 2), Window.width - self.width / 2),
                           min(max(touch.y, self.height / 2), Window.height - self.height / 2))
        return True

    def on_touch_up(self, touch):
        if touch.grab_current is not self:
            return False
        touch.ungrab(self)
        self._hold.cancel()
        if self._moved:
            app().settings_set(PLACE, [self.x / (Window.width - self.width),
                                       self.y / (Window.height - self.height)])
        elif not self._held:
            self.tool.tap()
        return True

    def stop(self):
        self._hold.cancel()
        Window.unbind(size=self.place)
        Window.remove_widget(self)


class FeedbackTool:
    def __init__(self):
        self.draft = Draft(os.path.join(app().data_dir, "remarques"))
        self.talks = Talks(os.path.join(app().data_dir, "discussions"))
        self.button = None
        self.view = None  # discussions affichées
        self.store = Draft(os.path.join(app().data_dir, "captures"))  # réserve, à joindre aux messages
        self.picker = None  # réserve affichée
        self.outbox = Outbox(os.path.join(app().data_dir, "envois"))
        try:
            self.outbox.recover(self._draft_of)
        except OSError as exc:
            Logger.warning(f"Remarque : envoi interrompu, pas repris ({exc})")
        self._watch = None
        self._syncing = False
        self._changes = 0  # discussions terminées ou supprimées ici
        self._last_sync = 0

    def apply(self):
        """Montre ou retire le bouton, selon le réglage."""
        self._hide()
        if self._watch is not None:
            self._watch.cancel()
            self._watch = None
        if app().settings_get(SETTING, False):
            self.button = FeedbackButton(self)
            Window.add_widget(self.button)
            self._watch = Clock.schedule_interval(self._tick, 0.5)

    def _hide(self):
        if self.button is not None:
            self.button.stop()
            self.button = None

    def _tick(self, _dt):
        """Une fenêtre ouverte après lui le recouvrirait : on veut aussi pouvoir la capturer."""
        if self.button is not None and self.view is None and Window.children[0] is not self.button:
            Window.remove_widget(self.button)
            Window.add_widget(self.button)
        wait = SLOW_SYNC if self.talks.pending else IDLE_SYNC
        if self.view is None and time.monotonic() - self._last_sync > wait:
            self.sync()

    def redraw(self):
        if self.button is not None:
            self.button.draw()

    # ------------------------------------------------------------- capture
    def reply_draft(self, number):
        """Réponse en préparation dans une discussion, à part du nouveau message."""
        return Draft(os.path.join(app().data_dir, "reponses", str(number)), number)

    def _draft_of(self, number):
        """Message en préparation : réponse à ``number``, ou nouveau message."""
        return self.draft if number is None else self.reply_draft(number)

    def capture(self):
        """Ajoute l'écran à la réserve, sans la pastille ni le message de la capture d'avant."""
        view, a = self.view, app()
        screen = a.sm.current
        if view is not None:
            screen = "liste des discussions" if view.number is None else "discussion"
        floating = self.button is not None and self.button.parent is not None
        Notice.clear()
        if floating:
            Window.remove_widget(self.button)
        try:
            image = self.store.new_image()
            take_picture(image)
            self.store.add(image, screen, a._version())
        except OSError as exc:
            Logger.warning(f"Remarque : capture impossible ({exc})")
            Notice.show(tr("La capture n'a pas pu être enregistrée."))
            return
        finally:
            if floating:
                Window.add_widget(self.button)
        Notice.show(tr("Capture gardée ({count})", count=len(self.store.images)), flash=True)
        self.store_changed()
        if self.picker is not None:
            self.picker.refresh()

    def store_changed(self):
        """Le nombre de captures en réserve est affiché sur le « + » du message."""
        if self.view is not None and self.view.reply is not None:
            self.view.reply.show_count()

    def pick(self, bar):
        """Choisit des captures, des photos ou des fichiers à joindre au message de ``bar``."""
        if self.picker is not None:
            return

        def current():
            """La barre a pu être remplacée pendant le choix."""
            return self.view.reply if self.view is not None and self.view.reply is not None else bar

        def join(indexes):
            for moved, index in enumerate(indexes):  # chaque départ décale les suivantes
                self.store.move(index - moved, current().draft)
            current().show_pictures()

        def pick(kind):
            files.pick_attachments(kind, folder, picked)

        def picked(paths, names, message):
            if not paths:
                if message:
                    Notice.show(message)
                return
            Notice.show(tr("Un instant…"))
            threading.Thread(target=prepare, args=(paths, names), daemon=True).start()

        def prepare(paths, names):
            """Hors du fil principal : réduire une photo prend du temps."""
            found, refused = [], 0
            for path, name in zip(paths, names):
                try:
                    if os.path.getsize(path) > attachment.HUGE:
                        raise OSError("trop lourd")
                    found.append((*attachment.prepare(path, name or "", files.decode_photo), name))
                except Exception as exc:
                    Logger.warning(f"Pièce jointe refusée ({exc})")
                    refused += 1
            shutil.rmtree(folder, ignore_errors=True)
            Clock.schedule_once(lambda *_: attach(found, refused), 0)
            files.release_thread()

        def attach(found, refused):
            draft = current().draft
            Notice.clear()
            try:
                for ext, data, name in found:
                    if draft.size + len(data) > attachment.LIMIT:
                        refused += 1
                    else:
                        draft.attach(ext, data, name)
            except OSError as exc:
                Logger.warning(f"Pièce jointe non gardée ({exc})")
                refused += 1
            current().show_pictures()
            if refused:
                Notice.show(tr("Trop lourd ou illisible : 3 Mo au plus par message."))
            elif self.picker is not None:
                self.picker.finish()

        def closed(*_):
            self.picker = None

        folder = os.path.join(app().data_dir, "a-joindre")
        self.picker = CapturesView(self.store, join, self.store_changed, pick)
        self.picker.bind(on_dismiss=closed)
        self.picker.open()

    # --------------------------------------------------------- discussions
    def tap(self):
        if self.view is None:
            self.open_talks()

    def open_talks(self, number=None):
        if self.view is not None:
            return
        share.forget(self.draft.shared)
        self.draft.shared = []
        if self.button is not None:  # elle cacherait des messages : l'en-tête a la même ampoule
            Window.remove_widget(self.button)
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
        changes = self._changes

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
            if failure is None and changes == self._changes:  # sinon demandé avant : déjà dépassé
                self.talks.update(issues)
                # Un message en train de partir est peut-être déjà dans la réponse de GitHub : il
                # s'afficherait en double. Tout sera relu une fois l'envoi fini.
                if number is not None and not self.outbox.of(number):
                    self.talks.add_comments(number, comments)
            self.redraw()
            if then:
                then(failure)

        threading.Thread(target=run, daemon=True).start()

    def finish(self, number, delete=False):
        """Termine une discussion, ou la supprime, sur GitHub puis sur le téléphone."""
        key = github_key.read()

        def run():
            updated, failure = "", None
            try:
                updated = remark_post.finish(key, number, delete)
            except remark_post.PostError as exc:
                failure = str(exc)
            except Exception as exc:
                Logger.exception("Discussions : échec du changement")
                failure = tr("Erreur inattendue ({exc}).", exc=exc)
            Clock.schedule_once(lambda *_: done(updated, failure), 0)

        def done(updated, failure):
            if failure is not None:
                confirm(tr("Discussion non supprimée") if delete else tr("Discussion non terminée"), failure,
                        [(tr("Fermer"), None, True)])
                return
            self._changes += 1
            if delete:
                self.talks.delete(number)
            else:
                self.talks.finish(number, updated)
            self.redraw()
            if self.view is not None:
                self.view.finished(number, delete)
            if delete:  # après la page, qui garde le message commencé en se fermant
                self.reply_draft(number).clear()

        threading.Thread(target=run, daemon=True).start()

    # --------------------------------------------------------------- envoi
    @property
    def sending(self):
        return bool(self.outbox.parcels)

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
        """Envoie en arrière-plan, après les messages déjà en route. Il s'affiche aussitôt dans sa
        discussion, et la barre de saisie est libre pour la suite."""
        draft = draft or self.draft
        new = draft.talk is None
        parcel = self.outbox.add(draft, app()._version())
        if self.view is not None and self.view.reply is not None and self.view.reply.draft is draft:
            self.view.reply.empty()
        self.redraw()
        if new and self.view is not None:
            self.view.show(parcel.page)
        elif new:
            self.open_talks(parcel.page)
        elif self.view is not None:
            self.view.refresh()
        if len(self.outbox.parcels) == 1:
            self._send_next(key)

    def _send_next(self, key):
        parcel = self.outbox.parcels[0]
        attached, talk = parcel.draft.attached(), parcel.page if parcel.page > 0 else None

        def finish(failure, number):
            if failure is None:
                self._sent(parcel, number, attached)
                if self.sending:
                    self._send_next(key)
            else:
                self._not_sent(parcel.page, failure)

        def run():
            failure, number = None, talk
            try:
                images = remark_post.read(parcel.draft)
                if number is None:
                    number = remark_post.post(key, parcel.title, parcel.body, images)
                else:
                    remark_post.reply(key, number, parcel.body, images)
            except remark_post.PostError as exc:
                failure = str(exc)
            except Exception as exc:
                Logger.exception("Remarque : échec de l'envoi")
                failure = tr("Erreur inattendue ({exc}).", exc=exc)
            Clock.schedule_once(lambda *_: finish(failure, number), 0)

        threading.Thread(target=run, daemon=True).start()

    def _sent(self, parcel, number, attached):
        page = parcel.page
        try:
            if page > 0 or self.talks.get(number) is None:  # sinon déjà lue sur GitHub, à peine créée
                self.talks.add_sent(number, parcel.title, parcel.body, [path for path, _name in attached],
                                    [name for _path, name in attached])
        except OSError as exc:  # il sera relu sur GitHub
            Logger.warning(f"Discussions : message envoyé, mais pas gardé ({exc})")
        self.outbox.sent(number)
        if page != number:  # réponse commencée pendant la création de la discussion
            shown = self.view is not None and self.view.number == page
            draft = self.view.reply.draft if shown else self.reply_draft(page)
            draft.rename(self.reply_draft(number).folder, number)
        self.redraw()
        if self.view is not None:
            self.view.sent(page, number)
        else:
            self.sync(number)

    def _not_sent(self, page, failure):
        """Rien n'est perdu : ce qui attendait revient dans la barre de saisie."""
        if self.view is not None:
            self.view.keep_reply()
        if page < 0:  # la suite écrite dans une discussion qui n'existe pas
            self.draft.absorb(self.reply_draft(page))
        self.outbox.give_back(self._draft_of)
        self.redraw()
        if self.view is not None:
            self.view.not_sent()
        if page > 0:
            confirm(tr("Message non envoyé"), failure, [(tr("Fermer"), None, True)])
        else:
            confirm(tr("Message non envoyé"), failure,
                    [(tr("Réessayer"), self.send, True, "again"),
                     (tr("Partager avec l'appli Claude"), self._share, False, "send"),
                     (tr("Fermer"), None, False)])

    def _share(self):
        """Ouvre l'appli Claude avec le message. Faux si rien n'est parti."""
        draft = self.draft
        if draft.empty:
            return False
        if any(name for _path, name in draft.attached()):
            confirm(tr("Message non envoyé"), tr("Un fichier ne part qu'avec une clé GitHub."),
                    [(tr("Fermer"), None, True)])
            return True  # déjà expliqué, et rien n'est perdu
        for n, item in enumerate(draft.images, 1):  # le texte reste avec l'image, où qu'elle arrive
            if not item.get("titled"):
                write_on(draft.path(item), f"{n}. {item['name'] or item['screen']}"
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
        row = SwitchRow(tr("Bouton pour écrire à Claude"),
                        tr("Un appui ouvre les discussions, un appui long capture l'écran"),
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
