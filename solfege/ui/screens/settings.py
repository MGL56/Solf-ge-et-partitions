
import os
import threading
from datetime import date, datetime

from kivy.clock import Clock

from ...core import backup, edition, i18n
from ...core.i18n import decimal, note_names, short_date, tr
from ...core.notes import letter_names
from ...platform import files
from ...platform.dev_mode import open_page
from .. import theme
from ..answer_input import InputChoice
from ..widgets import FLAG, Card, Segmented, SwitchRow, app, confirm, secondary
from .base import ScrollScreen, label, section
from .exercise import MANUAL, write_delay_setting
from .stats import DEFAULT_PERIOD, PERIOD_SETTING, PERIODS


def naming_options(chosen):
    """Notations proposées. L'allemande (si = H) ne l'est qu'en allemand, ou si elle est choisie."""
    def sample(naming, last=False):
        names = letter_names(naming)
        return f"{names[0]} {names[1]} … {names[6]}" if last else " ".join(names[:3]) + "…"

    german = i18n.language == "de" or chosen == "german"
    names = ("german", "english", "latin") if german else ("latin", "english")
    return [(n, sample(n, last=german and n != "latin")) for n in names]


class SettingsScreen(ScrollScreen):
    title = "Réglages"
    _busy = False

    def on_pre_enter(self, *_):
        a = app()
        c = self.content
        c.clear_widgets()

        card = Card()
        card.add_widget(section(tr("Langue")))
        self.language = Segmented(options=list(i18n.LANGUAGES.items()), value=i18n.language,
                                  icons={code: FLAG + code for code in i18n.LANGUAGES}, above=True)
        self.language.bind(value=lambda _w, code: Clock.schedule_once(
            lambda *_: a.set_language(code), 0))  # après l'appui : cet écran est recréé
        card.add_widget(self.language)
        c.add_widget(card)

        card = Card()
        card.add_widget(section(tr("Apparence"), "look"))
        look = Segmented(options=[(False, tr("Clair")), (True, tr("Sombre"))], value=theme.DARK,
                         icons={False: "sun", True: "moon"})
        # Après l'appui : cet écran est recréé avec les autres.
        look.bind(value=lambda _w, dark: Clock.schedule_once(lambda *_: a.set_dark(dark), 0))
        card.add_widget(look)
        c.add_widget(card)

        card = Card()
        card.add_widget(section(tr("Nom des notes"), "names"))
        naming = Segmented(options=naming_options(a.naming), value=a.naming)
        naming.bind(value=lambda _w, v: a.settings_set("naming", v))
        card.add_widget(naming)
        for icon, key, title, subtitle in (
            ("sound", "sound", tr("Son"), tr("Joue la note trouvée et signale les erreurs")),
            ("names", "key_labels", tr("Noms sur le clavier"), tr("Désactivez pour vous entraîner sans aide")),
            ("height", "read_exact_octave", tr("Lecture : hauteur exacte"),
             tr("Clavier sur toute l'étendue : il faut la bonne touche")),
            ("write", "write_exact_octave", tr("Écriture : hauteur exacte"),
             note_names(tr("Exige la bonne octave (ex. {G4})"))),
        ):
            row = SwitchRow(title, subtitle, icon=icon,
                            active=a.settings_get(key, not key.endswith("exact_octave")))
            row.bind(active=lambda _w, v, key=key: a.settings_set(key, v))
            card.add_widget(row)
        c.add_widget(card)

        card = Card()
        card.add_widget(section(tr("Répondre avec"), "piano"))
        card.add_widget(InputChoice())
        card.add_widget(secondary(tr("Tester le micro ou le clavier MIDI"), lambda: a.go("input_test"),
                                  icon="connect"))
        c.add_widget(card)

        card = Card()
        card.add_widget(section(tr("Écriture : validation"), "write"))
        card.add_widget(label(tr("Temps pour ajuster la note avant qu'elle compte. Touchez la portée pour "
                                 "suspendre le délai, touchez la note pour la valider tout de suite. "
                                 "Si elle est juste, vous pouvez aussi écrire directement la suivante."),
                              size="13sp", color=theme.MUTED))
        delay = Segmented(options=[(0, tr("Aucun")), *((s, tr("{n} s", n=decimal(s))) for s in (0.5, 0.8, 1.2)),
                                   (MANUAL, tr("Manuel"))],
                          value=write_delay_setting(a))
        delay.bind(value=lambda _w, v: a.settings_set("write_delay", v))
        card.add_widget(delay)
        c.add_widget(card)

        card = Card()
        card.add_widget(section(tr("Statistiques"), "stats"))
        card.add_widget(label(tr("Période affichée dans Progrès."), size="13sp", color=theme.MUTED))
        period = Segmented(options=PERIODS, value=a.settings_get(PERIOD_SETTING, DEFAULT_PERIOD))
        period.bind(value=lambda _w, v: a.settings_set(PERIOD_SETTING, v))
        card.add_widget(period)
        c.add_widget(card)

        card = Card()
        card.add_widget(section(tr("Données"), "data"))
        card.add_widget(label(tr("Vos statistiques et partitions restent sur ce téléphone, et dans sa sauvegarde "
                                 "Google si elle est activée. Le son du micro est analysé sur le téléphone : il "
                                 "n'est ni enregistré, ni envoyé."), size="13sp", color=theme.MUTED))
        if not edition.play_store():
            card.add_widget(label(tr("Les PDF et photos importés ne sont envoyés à votre serveur de conversion que "
                                     "si vous l'avez choisi."), size="13sp", color=theme.MUTED))
        self.backup_info = label(tr("Une sauvegarde contient vos statistiques, vos réglages et vos "
                                    "partitions. Elle sert à changer de téléphone."),
                                 size="13sp", color=theme.MUTED)
        card.add_widget(self.backup_info)
        card.add_widget(secondary(tr("Enregistrer une sauvegarde"), self._save_backup, icon="save"))
        card.add_widget(secondary(tr("Restaurer une sauvegarde"), self._pick_backup, icon="history"))
        card.add_widget(secondary(tr("Effacer toutes les statistiques"), self._reset, fg=theme.BAD,
                                  icon="delete"))
        card.add_widget(secondary(tr("Politique de confidentialité"), self._open_privacy, icon="info"))
        c.add_widget(card)

        dev = edition.dev_code()
        if dev:
            from ..dev_card import DevCard  # absent de la version Play Store

            c.add_widget(DevCard(dev))
        if a.feedback is not None:
            from ..feedback import FeedbackCard

            c.add_widget(FeedbackCard(a.feedback))

        card = Card()
        card.add_widget(section(tr("À propos"), "info"))
        card.add_widget(label(tr("Gravure musicale : police Bravura (SMuFL) © Steinberg Media Technologies, "
                                 "sous licence SIL Open Font License 1.1."), size="12sp", color=theme.MUTED))
        card.add_widget(label(tr("Lecture des photos : Uses homr (https://github.com/liebharc/homr), "
                                 "licensed under AGPL-3.0. Modèles de homr sous licence CC BY-SA 4.0."),
                              size="12sp", color=theme.MUTED))
        c.add_widget(card)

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
            result, failure = None, tr("Erreur inattendue.")
            try:
                result, failure = work(), None
            except backup.BackupError as exc:
                failure = str(exc)
            finally:
                Clock.schedule_once(lambda *_: finish(result, failure), 0)

        threading.Thread(target=run, daemon=True).start()

    def _open_privacy(self):
        url = edition.privacy_url(i18n.language)
        if not open_page(url):
            self.backup_info.text = url

    def _save_backup(self):
        folder = app().data_dir
        path = os.path.join(folder, "export.zip")

        def saved(_ok, message):
            self.backup_info.text = message or tr("Sauvegarde annulée.")
            if os.path.exists(path):
                os.remove(path)

        self._in_background(tr("Préparation de la sauvegarde…"), lambda: backup.create(folder, path),
                            lambda _r: files.save(path, f"pianauta-{date.today()}.zip",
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
                self._in_background(tr("Vérification de la sauvegarde…"), check, self._confirm_restore)

        files.pick(files.BACKUP, path, picked)

    def _confirm_restore(self, info):
        try:
            day = datetime.fromisoformat(info["date"])
            text = tr("La sauvegarde du {date} contient {sessions} séance(s) et {scores} partition(s).",
                      date=f"{short_date(day)}{'' if short_date(day).endswith('.') else '/'}{day.year}",
                      sessions=info["sessions"], scores=info["scores"])
        except ValueError:
            text = tr("La sauvegarde contient {sessions} séance(s) et {scores} partition(s).",
                      sessions=info["sessions"], scores=info["scores"])

        def restore():
            backup.confirm_restore(app().data_dir)
            if not app().restart():
                self.backup_info.text = tr("Fermez l'appli puis rouvrez-la pour finir la restauration.")

        def cancel():
            backup.cancel_restore(app().data_dir)
            self.backup_info.text = tr("Restauration annulée.")

        confirm(tr("Remplacer vos données ?"),
                text + " " + tr("Elle remplacera toutes les données actuelles de l'appli, qui va "
                                "redémarrer."),
                [(tr("Remplacer et redémarrer"), restore, True, "history"), (tr("Annuler"), cancel, False)])

    def _reset(self):
        confirm(tr("Effacer les statistiques ?"),
                tr("Toutes les séances et réponses enregistrées seront supprimées définitivement."),
                [(tr("Effacer"), lambda: app().storage.reset(), True, "delete"), (tr("Annuler"), None, False)])
