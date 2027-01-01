"""Carte « Mode test » des Réglages : essayer une branche GitHub sans refaire d'APK."""
import threading
from datetime import datetime

from kivy.clock import Clock
from kivy.logger import Logger

from ..core.i18n import short_date, tr
from ..core import dev_code
from ..platform import dev_mode
from . import theme
from .screens.base import label, section
from .widgets import Card, app, ask_text, confirm, primary, secondary


class DevCard(Card):
    def __init__(self, dev, **kw):
        super().__init__(**kw)
        self.dev = dev
        self.busy = False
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
        self.key_button = secondary(self._key_label(), self._edit_key, icon="connect")
        self.add_widget(self.key_button)

    def _key_label(self):
        return tr("Changer la clé d'accès GitHub") if self.dev.key else tr("Ajouter une clé d'accès GitHub")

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
                failure = tr("Erreur inattendue ({exc}).", exc=exc)
            Clock.schedule_once(lambda *_: finish(result, failure), 0)

        threading.Thread(target=run, daemon=True).start()

    # -------------------------------------------------------------------- actions
    def _edit_key(self):
        def save(key):
            try:
                self.dev.set_key(key)
            except (dev_code.DevCodeError, OSError) as exc:
                self.info.text = str(exc)
                return
            self.key_button.text = self._key_label()
            self.info.text = tr("Clé enregistrée sur ce téléphone.")

        def enter():
            ask_text(tr("Clé d'accès GitHub"), tr("Collez ici la clé créée sur GitHub."), "", save,
                     ok_label=tr("Enregistrer"), hint="github_pat_…")

        confirm(tr("Clé d'accès GitHub"),
                tr("Elle sert à télécharger le code quand le dépôt est privé. Sur GitHub, limitez-la à ce "
                   "dépôt, en lecture seule : Contents et Pull requests. Elle reste sur ce téléphone, hors "
                   "des sauvegardes."),
                [(tr("Coller la clé"), enter, True, "write"),
                 (tr("Créer une clé sur GitHub"), lambda: dev_mode.open_page(dev_code.KEY_PAGE), False, "connect"),
                 (tr("Annuler"), None, False)])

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

        key = self.dev.key
        self._run(tr("Lecture des branches…"), lambda: dev_code.branches(key), show)

    def _update(self):
        branch, name = self.branch, self.branch_label

        def fetch():
            return dev_code.unpack(dev_code.download(branch, self.dev.key))

        def fetched(result):
            sha, files = result
            if self.dev.state.get("sha") == sha:
                self.info.text = tr("Déjà à jour ({name}, {sha}).", name=name, sha=sha[:7])
            elif self.dev.needs_apk(files):
                confirm(tr("Nouvel APK nécessaire"),
                        tr("Cette version change aussi le code Java, les permissions ou les "
                           "bibliothèques. Sans nouvel APK, cette partie ne marchera pas."),
                        [(tr("Compiler l'APK sur GitHub"),
                          lambda: dev_mode.open_page(dev_code.APK_PAGE), True, "package"),
                         (tr("Mettre à jour quand même"), lambda: self._install(branch, sha, files, name),
                          False, "update"),
                         (tr("Annuler"), None, False)])
            else:
                self._install(branch, sha, files, name)

        self._run(tr("Téléchargement (environ 10 Mo)…"), fetch, fetched)

    def _install(self, branch, sha, files, name):
        self._run(tr("Installation…"), lambda: self.dev.install(branch, sha, files, name),
                  lambda _r: self._restart(tr("Mise à jour prête")))

    def _remove(self):
        if not self.busy:
            self.dev.remove()
            self._restart(tr("Retour au code de l'APK"))

    def _restart(self, title):
        def restart():
            if not dev_mode.restart():
                self.info.text = tr("Fermez l'appli puis rouvrez-la pour appliquer le changement.")

        confirm(title, tr("L'appli doit redémarrer. Vos données sont conservées."),
                [(tr("Redémarrer"), restart, True, "again"), (tr("Plus tard"), None, False)])
