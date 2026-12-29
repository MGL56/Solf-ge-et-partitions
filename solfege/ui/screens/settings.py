
import os
import threading
from datetime import date, datetime

from kivy.clock import Clock

from ...core import backup, dev_code
from ...core.notes import NAMINGS
from ...platform import files
from .. import theme
from ..answer_input import InputChoice
from ..dev_card import DevCard
from ..widgets import Card, Segmented, SwitchRow, app, confirm, secondary
from .base import ScrollScreen, label, section
from .catalogue import LinkCard
from .exercise import MANUAL, write_delay_setting


class SettingsScreen(ScrollScreen):
    title = "Réglages"
    _busy = False

    def on_pre_enter(self, *_):
        a = app()
        c = self.content
        c.clear_widgets()

        card = Card()
        card.add_widget(section("Apparence"))
        self.look = Segmented(options=[(False, "Clair"), (True, "Sombre")],
                              value=a.settings_get("dark", False))
        self.look.bind(value=self._ask_look)
        card.add_widget(self.look)
        self.look_card = card
        self.look_info = label("Le changement s'appliquera à la prochaine ouverture de l'appli.",
                               size="13sp", color=theme.MUTED)
        self._show_look()
        c.add_widget(card)

        card = Card()
        card.add_widget(section("Nom des notes"))
        naming = Segmented(options=[("latin", " ".join(NAMINGS["latin"][:3]) + "…"),
                                    ("english", " ".join(NAMINGS["english"][:3]) + "…")],
                           value=a.naming)
        naming.bind(value=lambda _w, v: a.settings_set("naming", v))
        card.add_widget(naming)
        for key, title, subtitle in (
            ("sound", "Son", "Joue la note trouvée et signale les erreurs"),
            ("key_labels", "Noms sur le clavier", "Désactivez pour vous entraîner sans aide"),
            ("read_exact_octave", "Lecture : hauteur exacte",
             "Clavier sur toute l'étendue : il faut la bonne touche"),
            ("write_exact_octave", "Écriture : hauteur exacte",
             "Exige la bonne octave (ex. Sol4)"),
        ):
            row = SwitchRow(title, subtitle, active=a.settings_get(key, not key.endswith("exact_octave")))
            row.bind(active=lambda _w, v, key=key: a.settings_set(key, v))
            card.add_widget(row)
        c.add_widget(card)

        card = Card()
        card.add_widget(section("Répondre avec"))
        card.add_widget(InputChoice())
        card.add_widget(secondary("Tester le micro ou le clavier MIDI", lambda: a.go("input_test")))
        c.add_widget(card)

        card = Card()
        card.add_widget(section("Écriture : validation"))
        card.add_widget(label("Temps pour ajuster la note avant qu'elle compte. Touchez la portée pour "
                              "suspendre le délai, touchez la note pour la valider tout de suite. "
                              "Si elle est juste, vous pouvez aussi écrire directement la suivante.",
                              size="13sp", color=theme.MUTED))
        delay = Segmented(options=[(0, "Aucun"), (0.5, "0,5 s"), (0.8, "0,8 s"), (1.2, "1,2 s"),
                                   (MANUAL, "Manuel")],
                          value=write_delay_setting(a))
        delay.bind(value=lambda _w, v: a.settings_set("write_delay", v))
        card.add_widget(delay)
        c.add_widget(card)

        card = Card()
        card.add_widget(section("Données"))
        card.add_widget(label("Vos statistiques et partitions restent sur ce téléphone, et dans sa sauvegarde "
                              "Google si elle est activée. Les PDF et photos importés ne sont envoyés à "
                              "votre serveur de conversion que si vous l'avez choisi.", size="13sp", color=theme.MUTED))
        self.backup_info = label("Une sauvegarde contient vos statistiques, vos réglages et vos "
                                 "partitions. Elle sert à changer de téléphone.",
                                 size="13sp", color=theme.MUTED)
        card.add_widget(self.backup_info)
        card.add_widget(secondary("Enregistrer une sauvegarde", self._save_backup))
        card.add_widget(secondary("Restaurer une sauvegarde", self._pick_backup))
        card.add_widget(secondary("Effacer toutes les statistiques", self._reset, fg=theme.BAD))
        c.add_widget(card)

        dev = dev_code.current()
        if dev:
            c.add_widget(DevCard(dev))

        c.add_widget(LinkCard("Aide et suggestions", "Proposer une idée, signaler un problème, "
                              "questions courantes", lambda: a.go("support")))

        card = Card()
        card.add_widget(section("À propos"))
        card.add_widget(label("Gravure musicale : police Bravura (SMuFL) © Steinberg Media Technologies, "
                              "sous licence SIL Open Font License 1.1.", size="12sp", color=theme.MUTED))
        card.add_widget(label("Lecture des photos : Uses homr (https://github.com/liebharc/homr), "
                              "licensed under AGPL-3.0. Modèles de homr sous licence CC BY-SA 4.0.",
                              size="12sp", color=theme.MUTED))
        c.add_widget(card)

    # ------------------------------------------------------------- apparence
    def _show_look(self):
        self.look_card.remove_widget(self.look_info)
        if app().settings_get("dark", False) != theme.DARK:
            self.look_card.add_widget(self.look_info)

    def _ask_look(self, _w, dark):
        """Les couleurs sont lues au démarrage : le choix est gardé, puis l'appli redémarre."""
        app().settings_set("dark", dark)
        self._show_look()
        if dark != theme.DARK:
            confirm("Mode sombre" if dark else "Mode clair",
                    "L'appli doit redémarrer pour changer de couleurs.",
                    [("Redémarrer", app().restart, True), ("Plus tard", None, False)])

    # ------------------------------------------------------------ sauvegarde
    def _in_background(self, message, work, done):
        """``work`` dans un autre fil, puis ``done(résultat)``, ou l'erreur affichée."""
        if self._busy:
            return
        self._busy = True
        self.backup_info.text = message

        def finish(result, failure):
            self._busy = False
            self.backup_info.text = failure or ""
            if failure is None:
                done(result)

        def run():
            result, failure = None, "Erreur inattendue."
            try:
                result, failure = work(), None
            except backup.BackupError as exc:
                failure = str(exc)
            finally:
                Clock.schedule_once(lambda *_: finish(result, failure), 0)

        threading.Thread(target=run, daemon=True).start()

    def _save_backup(self):
        folder = app().data_dir
        path = os.path.join(folder, "export.zip")

        def saved(_ok, message):
            self.backup_info.text = message or "Sauvegarde annulée."
            if os.path.exists(path):
                os.remove(path)

        self._in_background("Préparation de la sauvegarde…", lambda: backup.create(folder, path),
                            lambda _r: files.save(path, f"clair-de-note-{date.today()}.zip",
                                                  "application/zip", saved))

    def _pick_backup(self):
        if self._busy:
            return
        folder = app().data_dir
        path = os.path.join(folder, "import.zip")

        def check():
            try:
                return backup.prepare_restore(folder, path)
            finally:
                os.remove(path)

        def picked(chosen, _name):
            if chosen:
                self._in_background("Vérification de la sauvegarde…", check, self._confirm_restore)

        files.pick(files.BACKUP, path, picked)

    def _confirm_restore(self, info):
        try:
            when = datetime.fromisoformat(info["date"]).strftime("du %d/%m/%Y ")
        except ValueError:
            when = ""

        def restore():
            backup.confirm_restore(app().data_dir)
            if not app().restart():
                self.backup_info.text = "Fermez l'appli puis rouvrez-la pour finir la restauration."

        def cancel():
            backup.cancel_restore(app().data_dir)
            self.backup_info.text = "Restauration annulée."

        confirm("Remplacer vos données ?",
                f"La sauvegarde {when}contient {info['sessions']} séance(s) et {info['scores']} "
                "partition(s). Elle remplacera toutes les données actuelles de l'appli, qui va "
                "redémarrer.",
                [("Remplacer et redémarrer", restore, True), ("Annuler", cancel, False)])

    def _reset(self):
        confirm("Effacer les statistiques ?",
                "Toutes les séances et réponses enregistrées seront supprimées définitivement.",
                [("Effacer", lambda: app().storage.reset(), True), ("Annuler", None, False)])
