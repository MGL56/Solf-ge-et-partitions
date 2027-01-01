"""Mode test : essayer une branche GitHub sans refaire d'APK. Carte des Réglages, et proposition des
nouvelles versions dans l'appli."""
import threading
import time
from datetime import datetime

from kivy.clock import Clock
from kivy.core.window import Window
from kivy.logger import Logger
from kivy.uix.modalview import ModalView

from ..core.i18n import short_date, tr
from ..core import dev_code
from ..platform import dev_mode, github_key
from . import theme
from .practice import modal
from .screens.base import label, section
from .tour import TourOverlay
from .widgets import Card, app, confirm, primary, secondary

CHECK = 120  # secondes entre deux recherches d'une nouvelle version
OFFERED = "dev_offered"  # dernière version proposée sur l'accueil


class Updater:
    """Téléchargement et installation en arrière-plan. ``say(texte)`` affiche où il en est, ``""`` à la fin."""

    def __init__(self, dev, say):
        self.dev, self.say = dev, say
        self.busy = False

    def run(self, message, work, done):
        if self.busy:
            return
        self.busy = True
        self.say(message)

        def finish(result, failure):
            self.busy = False
            self.say(failure or "")
            if failure is None:
                done(result)

        def background():
            result = failure = None
            try:
                result = work()
            except dev_code.DevCodeError as exc:
                failure = str(exc)
            except Exception as exc:
                Logger.exception("Mode test : échec")
                failure = tr("Erreur inattendue ({exc}).", exc=exc)
            Clock.schedule_once(lambda *_: finish(result, failure), 0)

        threading.Thread(target=background, daemon=True).start()

    def update(self, branch, name, ready):
        """Télécharge et installe ``branch``, puis appelle ``ready()``."""
        key = github_key.read()

        def fetch():
            return dev_code.unpack(dev_code.download(branch, key))

        def fetched(result):
            sha, files = result
            if self.dev.state.get("sha") == sha:
                self.say(tr("Déjà à jour ({name}, {sha}).", name=name, sha=sha[:7]))
            elif self.dev.needs_apk(files):
                confirm(tr("Nouvel APK nécessaire"),
                        tr("Cette version change aussi le code Java, les permissions ou les "
                           "bibliothèques. Sans nouvel APK, cette partie ne marchera pas."),
                        [(tr("Compiler l'APK sur GitHub"),
                          lambda: dev_mode.open_page(dev_code.APK_PAGE), True, "package"),
                         (tr("Mettre à jour quand même"), lambda: self._install(branch, sha, files, name, ready),
                          False, "update"),
                         (tr("Annuler"), None, False)])
            else:
                self._install(branch, sha, files, name, ready)

        self.run(tr("Téléchargement (environ 10 Mo)…"), fetch, fetched)

    def _install(self, branch, sha, files, name, ready):
        self.run(tr("Installation…"), lambda: self.dev.install(branch, sha, files, name),
                 lambda _r: ready())


class UpdateWatch:
    """Propose le nouveau code de la branche utilisée, sans passer par les Réglages : dans une fenêtre
    sur l'accueil, une fois par version, et par un bouton dans les discussions avec Claude."""

    def __init__(self, dev):
        self.dev = dev
        self.sha = ""  # nouvelle version à proposer
        self.status = ""  # mise à jour en cours, ou son échec
        self.updater = Updater(dev, self._say)
        self._asking = False
        self._last = None
        Clock.schedule_interval(self._tick, 2)

    def _say(self, text):
        self.status = text

    def _tick(self, _dt):
        a = app()
        talking = a.feedback is not None and a.feedback.view is not None
        if a.sm.current != "home" and not talking:
            return
        if self._last is None or time.monotonic() - self._last > CHECK:
            self._check()
        if self.sha and not talking and a.settings_get(OFFERED) != self.sha and not self.updater.busy and not any(
                isinstance(w, (ModalView, TourOverlay)) for w in Window.children):
            self._offer()

    def _check(self):
        branch, sha = self.dev.running()
        if self._asking or self.updater.busy or not sha or branch != app().settings_get("dev_branch", dev_code.MAIN):
            return
        self._asking, self._last = True, time.monotonic()
        key = github_key.read()

        def found(latest):
            self._asking = False
            if latest is not None:
                self.sha = "" if latest == sha else latest

        def run():
            latest = None
            try:
                latest = dev_code.latest(branch, key)
            except Exception as exc:  # sans réseau, par exemple : on réessaiera
                Logger.info(f"Mode test : nouvelle version inconnue ({exc})")
            Clock.schedule_once(lambda *_: found(latest), 0)

        threading.Thread(target=run, daemon=True).start()

    def _offer(self):
        app().settings_set(OFFERED, self.sha)
        confirm(tr("Nouvelle version à tester"), tr("L'appli redémarre ensuite. Vos données sont conservées."),
                [(tr("Mettre à jour"), self._update_here, True, "update"), (tr("Plus tard"), None, False)])

    def _update_here(self):
        """Avancement dans une fenêtre, depuis l'accueil."""
        view, card = modal(tr("Mise à jour"))
        view.auto_dismiss = False
        info = label(tr("Téléchargement (environ 10 Mo)…"), color=theme.MUTED, halign="center")
        card.add_widget(info)

        def follow(_dt):
            if self.status:
                info.text = self.status
            if not self.updater.busy:
                clock.cancel()
                if self.status:
                    card.add_widget(secondary(tr("Fermer"), view.dismiss))
                else:  # un nouvel APK est nécessaire : une autre fenêtre prend la suite
                    view.dismiss()

        self.update()
        clock = Clock.schedule_interval(follow, 0.2)
        view.open()

    def update(self):
        """Télécharge, installe et redémarre."""
        branch = app().settings_get("dev_branch", dev_code.MAIN)
        self.updater.update(branch, app().settings_get("dev_branch_label", branch), self._restart)

    def _restart(self, *_):
        feedback = app().feedback
        if feedback is not None and feedback.sending:  # un message part : il serait perdu
            Clock.schedule_once(self._restart, 0.5)
            return
        if feedback is not None and feedback.view is not None:
            feedback.view.keep_reply()
        self.sha = ""
        if not dev_mode.restart():
            self.status = tr("Fermez l'appli puis rouvrez-la pour appliquer le changement.")


class DevCard(Card):
    def __init__(self, dev, **kw):
        super().__init__(**kw)
        self.dev = dev
        self.updater = Updater(dev, self._say)
        self.branch = app().settings_get("dev_branch", dev_code.MAIN)
        self.branch_label = app().settings_get("dev_branch_label", self.branch)
        self.add_widget(section(tr("Mode test"), "branch"))
        self.info = label(self._describe(), size="13sp", color=theme.MUTED)
        self.add_widget(self.info)
        self.branch_button = secondary(tr("Branche : {name}", name=self.branch_label), self._pick_branch,
                                       shorten=True, shorten_from="right", icon="branch")
        self.branch_button.bind(size=lambda w, s: setattr(w, "text_size", (s[0] * 0.92, None)))
        self.add_widget(self.branch_button)
        self.add_widget(primary(tr("Mettre à jour"), self._update, icon="update"))
        if dev.state.get("dir"):
            self.add_widget(secondary(tr("Revenir au code de l'APK"), self._remove, icon="history"))
        self.add_widget(secondary(tr("Compiler un nouvel APK sur GitHub"),
                                  lambda: dev_mode.open_page(dev_code.APK_PAGE), icon="package"))

    def _say(self, text):
        self.info.text = text or self._describe()

    def _describe(self):
        def when(data):
            when = datetime.fromtimestamp(data.get("time", 0))
            return tr("{date} à {time}", date=short_date(when), time=f"{when:%H:%M}")

        state, build = self.dev.state, self.dev.apk_build()
        text = tr("APK installé :") + " " + (
            tr("compilé le {when}, {branch} ({sha}).", when=when(build), branch=build['branch'], sha=build['sha'][:7]) if build
            else tr("date de compilation inconnue."))
        if state.get("dir"):
            text += ("\n" + tr("Code utilisé : téléchargé le {when}, {branch} ({sha}).", when=when(state),
                               branch=state.get("label") or state.get("branch"),
                               sha=state.get("sha", "")[:7]))
        else:
            text += "\n" + tr("Code utilisé : celui de l'APK.")
        if state.get("error"):
            text += "\n\n" + tr("Le dernier code téléchargé a planté :") + "\n" + tr(state["error"][-600:])
        return text

    # -------------------------------------------------------------------- actions
    def _pick_branch(self):
        def choose(branch):
            self.branch, self.branch_label = branch
            app().settings_set("dev_branch", branch.name)
            app().settings_set("dev_branch_label", branch.label)
            self.branch_button.text = tr("Branche : {name}", name=branch.label)

        def show(found):
            confirm(tr("Branche à tester"), "",
                    [(b.label, lambda b=b: choose(b), b.name == self.branch) for b in found]
                    + [(tr("Annuler"), None, False)])

        key = github_key.read()
        self.updater.run(tr("Lecture des branches…"), lambda: dev_code.branches(key), show)

    def _update(self):
        self.updater.update(self.branch, self.branch_label, lambda: self._restart(tr("Mise à jour prête")))

    def _remove(self):
        if not self.updater.busy:
            self.dev.remove()
            self._restart(tr("Retour au code de l'APK"))

    def _restart(self, title):
        def restart():
            if not dev_mode.restart():
                self.info.text = tr("Fermez l'appli puis rouvrez-la pour appliquer le changement.")

        confirm(title, tr("L'appli doit redémarrer. Vos données sont conservées."),
                [(tr("Redémarrer"), restart, True, "again"), (tr("Plus tard"), None, False)])
