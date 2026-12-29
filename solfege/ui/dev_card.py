"""Carte « Mode test » des Réglages : essayer une branche GitHub sans refaire d'APK."""
import threading
from datetime import datetime

from kivy.clock import Clock
from kivy.logger import Logger

from ..core import dev_code
from ..platform import dev_mode
from . import theme
from .screens.base import label, section
from .widgets import Card, app, confirm, primary, secondary


class DevCard(Card):
    def __init__(self, dev, **kw):
        super().__init__(**kw)
        self.dev = dev
        self.busy = False
        self.branch = app().settings_get("dev_branch", dev_code.MAIN)
        self.branch_label = app().settings_get("dev_branch_label", self.branch)
        self.add_widget(section("Mode test", "branch"))
        self.info = label(self._describe(), size="13sp", color=theme.MUTED)
        self.add_widget(self.info)
        self.branch_button = secondary(f"Branche : {self.branch_label}", self._pick_branch,
                                       shorten=True, shorten_from="right", icon="branch")
        self.branch_button.bind(size=lambda w, s: setattr(w, "text_size", (s[0] * 0.92, None)))
        self.add_widget(self.branch_button)
        self.add_widget(primary("Mettre à jour", self._update, icon="update"))
        if dev.state.get("dir"):
            self.add_widget(secondary("Revenir au code de l'APK", self._remove, icon="history"))
        self.add_widget(secondary("Compiler un nouvel APK sur GitHub",
                                  lambda: dev_mode.open_page(dev_code.APK_PAGE), icon="package"))

    def _describe(self):
        def when(data):
            return datetime.fromtimestamp(data.get("time", 0)).strftime("%d/%m à %H:%M")

        state, build = self.dev.state, self.dev.apk_build()
        text = "APK installé : " + (
            f"compilé le {when(build)}, {build['branch']} ({build['sha'][:7]})." if build
            else "date de compilation inconnue.")
        if state.get("dir"):
            text += (f"\nCode utilisé : téléchargé le {when(state)}, "
                     f"{state.get('label') or state.get('branch')} "
                     f"({state.get('sha', '')[:7]}).")
        else:
            text += "\nCode utilisé : celui de l'APK."
        if state.get("error"):
            text += f"\n\nLe dernier code téléchargé a planté :\n{state['error'][-600:]}"
        return text

    # ------------------------------------------------------------- en arrière-plan
    def _run(self, message, work, done):
        if self.busy:
            return
        self.busy = True
        self.info.text = message

        def finish(result, failure):
            self.busy = False
            self.info.text = failure or self._describe()
            if failure is None:
                done(result)

        def run():
            result = failure = None
            try:
                result = work()
            except dev_code.DevCodeError as exc:
                failure = str(exc)
            except Exception as exc:
                Logger.exception("Mode test : échec")
                failure = f"Erreur inattendue ({exc})."
            Clock.schedule_once(lambda *_: finish(result, failure), 0)

        threading.Thread(target=run, daemon=True).start()

    # -------------------------------------------------------------------- actions
    def _pick_branch(self):
        def choose(branch):
            self.branch, self.branch_label = branch
            app().settings_set("dev_branch", branch.name)
            app().settings_set("dev_branch_label", branch.label)
            self.branch_button.text = f"Branche : {branch.label}"

        def show(found):
            confirm("Branche à tester", "",
                    [(b.label, lambda b=b: choose(b), b.name == self.branch) for b in found]
                    + [("Annuler", None, False)])

        self._run("Lecture des branches…", dev_code.branches, show)

    def _update(self):
        branch, name = self.branch, self.branch_label

        def fetch():
            return dev_code.unpack(dev_code.download(branch))

        def fetched(result):
            sha, files = result
            if self.dev.state.get("sha") == sha:
                self.info.text = f"Déjà à jour ({name}, {sha[:7]})."
            elif self.dev.needs_apk(files):
                confirm("Nouvel APK nécessaire",
                        "Cette version change aussi le code Java, les permissions ou les "
                        "bibliothèques. Sans nouvel APK, cette partie ne marchera pas.",
                        [("Compiler l'APK sur GitHub",
                          lambda: dev_mode.open_page(dev_code.APK_PAGE), True, "package"),
                         ("Mettre à jour quand même", lambda: self._install(branch, sha, files, name),
                          False, "update"),
                         ("Annuler", None, False)])
            else:
                self._install(branch, sha, files, name)

        self._run("Téléchargement (environ 10 Mo)…", fetch, fetched)

    def _install(self, branch, sha, files, name):
        self._run("Installation…", lambda: self.dev.install(branch, sha, files, name),
                  lambda _r: self._restart("Mise à jour prête"))

    def _remove(self):
        if not self.busy:
            self.dev.remove()
            self._restart("Retour au code de l'APK")

    def _restart(self, title):
        def restart():
            if not dev_mode.restart():
                self.info.text = "Fermez l'appli puis rouvrez-la pour appliquer le changement."

        confirm(title, "L'appli doit redémarrer. Vos données sont conservées.",
                [("Redémarrer", restart, True, "again"), ("Plus tard", None, False)])
