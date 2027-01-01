"""Point d'entrée : application de lecture de notes au piano (Kivy)."""
import gc
import os
import sys
import threading
from datetime import date

# Mode test (Réglages) : si un code plus récent a été téléchargé, c'est lui qui s'exécute.
if (__name__ == "__main__" and "ANDROID_ARGUMENT" in os.environ
        and "SOLFEGE_CODE_DIR" not in os.environ):
    try:
        import launcher
    except ImportError:  # version Play Store : pas de mode test
        pass
    else:
        launcher.run()

# Linux de bureau : le pilote audio SDL par défaut (pulseaudio, souvent servi
# par pipewire-pulse) bloque le chargement des sons dès qu'une fenêtre est
# ouverte. On privilégie pipewire puis alsa. À faire avant d'importer Kivy.
# Sans effet sur Android, qui utilise son propre lecteur audio.
if sys.platform.startswith("linux") and "ANDROID_ARGUMENT" not in os.environ:
    os.environ.setdefault("SDL_AUDIODRIVER", "pipewire,alsa")

from kivy.app import App
from kivy.core.audio import SoundLoader
from kivy.core.window import Window
from kivy.logger import Logger
from kivy.clock import Clock
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.screenmanager import FadeTransition, ScreenManager

from solfege.core import backup, crash, edition, i18n, library, planning, support, theory
from solfege.core.catalogue import Catalogue
from solfege.core.crash import CrashLog
from solfege.core.exercise import SessionSummary
from solfege.core.i18n import lower_first, tr
from solfege.core.journey import Journey
from solfege.core.library import Library
from solfege.core.musicxml import ScoreError
from solfege.core.omr_client import OmrClient, OmrError
from solfege.core.planning import PracticePlan
from solfege.core.practice import PIECE
from solfege.core.storage import Storage
from solfege.core.synth import SoundCache
from solfege.platform import (crash_report, dev_mode, device, display, keyboard, native_text, page_reading, reminders,
                              sounds)
from solfege.platform.note_input import MIC, NoteInput
from solfege.ui import theme

theme.register_fonts()

from solfege.ui.screens.compose import ComposeScreen, ComposeSetupScreen  # noqa: E402
from solfege.ui.screens.daily import DailyScreen, mark_done  # noqa: E402
from solfege.ui.screens.exercise import ExerciseScreen  # noqa: E402
from solfege.ui.screens.exercise_options import ExerciseOptionsScreen  # noqa: E402
from solfege.ui.screens.exercises import ExercisesScreen  # noqa: E402
from solfege.ui.feedback import FeedbackTool  # noqa: E402
from solfege.ui.screens.help import HelpScreen  # noqa: E402
from solfege.ui.screens.home import HomeScreen  # noqa: E402
from solfege.ui.screens.input_test import InputTestScreen  # noqa: E402
from solfege.ui.screens.catalogue import (  # noqa: E402
    CatalogueScreen,
    CatalogueShelfScreen,
    CatalogueSourcesScreen,
)
from solfege.ui.screens.journey import JourneyScreen  # noqa: E402
from solfege.ui.screens.language import LanguageScreen  # noqa: E402
from solfege.ui.screens.library import LibraryScreen  # noqa: E402
from solfege.core.composer import Composition  # noqa: E402
from solfege.core.path import answers_task  # noqa: E402
from solfege.ui.screens.path import PathScreen, update_progress  # noqa: E402
from solfege.ui.screens.passage import PassageScreen  # noqa: E402
from solfege.ui.screens.pieces import PieceSettingsScreen  # noqa: E402
from solfege.ui.screens.plan import PlanScreen  # noqa: E402
from solfege.ui.screens.results import ResultsScreen  # noqa: E402
from solfege.ui.screens.rhythm import RhythmScreen  # noqa: E402
from solfege.ui.screens.scales import ScalePlayScreen, ScalesScreen  # noqa: E402
from solfege.ui.screens.score import ScoreScreen  # noqa: E402
from solfege.ui.screens.settings import SettingsScreen  # noqa: E402
from solfege.ui.screens.setup import SetupScreen  # noqa: E402
from solfege.ui.screens.stats import StatsScreen  # noqa: E402
from solfege.ui.screens.support import SupportScreen  # noqa: E402
from solfege.ui.screens.theory import LessonScreen, QuizScreen, TheoryScreen  # noqa: E402
from solfege.ui.tour import TourGuide  # noqa: E402
from solfege.ui.widgets import back_in_window, confirm  # noqa: E402

# Écrans où l'icône « tourner l'écran » garde l'orientation choisie.
ROTATED_SCREENS = {"setup", "exercise", "results", "rhythm", "scale_play", "passage"}


class PianoNotesApp(App):
    title = "Pianauta"

    def build(self):
        Window.bind(on_keyboard=self._on_keyboard)
        data_dir = os.environ.get("SOLFEGE_DATA_DIR", self.user_data_dir)
        os.makedirs(data_dir, exist_ok=True)
        self.data_dir = data_dir
        self.sm = None
        self.crashes = CrashLog(data_dir, self._crash_context)
        self.crashes.install()
        self._backup_lock = threading.Lock()
        try:  # avant d'ouvrir la base, que la restauration remplace
            backup.restore_at_startup(data_dir)
        except (backup.BackupError, OSError) as exc:
            Logger.warning(f"Sauvegarde : restauration impossible ({exc})")
        self.storage = Storage(os.path.join(data_dir, "solfege.db"))
        theme.apply(self.settings_get("dark", False))
        self._apply_language()
        self.library = Library(self.storage, os.path.join(data_dir, "scores"))
        self.catalogue = Catalogue(os.path.join(theme.ROOT, "assets", "catalogue"))
        self.note_input = NoteInput()  # clavier MIDI ou micro (Android)
        try:
            self.catalogue.sort_existing(self.library)
            self.library.shorten_dated_titles()
        except OSError:
            pass
        self._conversions = set()
        self._readings = 0  # lectures de photos en cours sur le téléphone
        self._stopping = False
        self.sounds = SoundCache(os.path.join(data_dir, "sounds"),
                                 bundled=os.path.join(theme.ROOT, "assets", "sounds"))
        self._sound_objects = {}
        self._sound_lock = threading.Lock()
        self._sound_pool = sounds.create_player()  # Android : faible latence
        self.plan = PracticePlan.from_dict(self.storage.get("plan"))
        self.piece_plan = PracticePlan.from_dict(self.storage.get("piece_plan"))
        self.history = []
        self.daily_index = None  # étape de la séance guidée en cours, ou daily.BESIDE
        self._score_cache = (None, None)

        # Conteneur décalé des barres système (Android 15+ : affichage edge-to-edge).
        self.root_box = BoxLayout()
        self.feedback = None if edition.play_store() else FeedbackTool()
        self.updates = None
        self._create_screens("home" if self.settings_get(i18n.SETTING) else "language")
        Window.bind(size=lambda *_: Clock.schedule_once(self._apply_insets, 0.25))
        return self.root_box

    def _create_screens(self, first="home"):
        Window.clearcolor = theme.PAPER
        # Sans clearcolor, le fond est noir pendant le changement d'écran, visible si l'écran
        # suivant est long à préparer (partition).
        self.sm = ScreenManager(transition=FadeTransition(duration=0.12, clearcolor=theme.PAPER))
        self.sm.bind(current=self._keep_rotation)
        screens = (HomeScreen(name="home"), ExercisesScreen(name="exercises"),
                   SetupScreen(name="setup"), ExerciseOptionsScreen(name="exercise_options"),
                   ExerciseScreen(name="exercise"), ResultsScreen(name="results"),
                   StatsScreen(name="stats"), PlanScreen(name="plan"),
                   SettingsScreen(name="settings"), HelpScreen(name="help"),
                   SupportScreen(name="support"),
                   CatalogueScreen(name="catalogue"),
                   CatalogueShelfScreen(name="catalogue_shelf"),
                   CatalogueSourcesScreen(name="catalogue_sources"),
                   LibraryScreen(name="library"), ScoreScreen(name="score"),
                   ComposeSetupScreen(name="compose_setup"), ComposeScreen(name="compose"),
                   JourneyScreen(name="journey"), PathScreen(name="path"), RhythmScreen(name="rhythm"),
                   ScalesScreen(name="scales"), ScalePlayScreen(name="scale_play"),
                   PieceSettingsScreen(name="piece_settings"),
                   PassageScreen(name="passage"), DailyScreen(name="daily"),
                   InputTestScreen(name="input_test"), TheoryScreen(name="theory"),
                   LessonScreen(name="lesson"), QuizScreen(name="quiz"))
        if first == "language":
            screens = (LanguageScreen(name="language"), *screens)
        for screen in sorted(screens, key=lambda s: s.name != first):  # le premier est affiché
            self.sm.add_widget(screen)
        self.tours = TourGuide(self.sm)
        self.root_box.clear_widgets()
        self.root_box.add_widget(self.sm)
        if self.feedback is not None:
            self.feedback.apply()  # dessiné aux nouvelles couleurs

    def set_dark(self, dark):
        """Clair ou sombre, tout de suite. Les écrans sont recréés avec les nouvelles couleurs. Rien
        n'est perdu : on ne vient à Réglages que de l'accueil, aucun exercice n'est en cours."""
        if dark == theme.DARK:
            return
        self.settings_set("dark", dark)
        theme.apply(dark)
        display.match_system_icons(dark)
        self._recreate_screens()

    def _recreate_screens(self):
        """Refait les écrans et réaffiche celui où l'on est, au même endroit."""
        current = self.sm.current_screen
        scroll = getattr(current, "scroll", None)
        self._create_screens(first=current.name)
        if scroll:
            self.sm.current_screen.scroll.scroll_y = scroll.scroll_y

    # --------------------------------------------------------------- langue
    def _apply_language(self):
        """Langue choisie, ou celle du téléphone tant qu'aucune ne l'est."""
        i18n.set_language(self.settings_get(i18n.SETTING)
                          or i18n.device_language(device.language()))
        i18n.set_naming(self.naming)

    def set_language(self, code):
        """Change la langue tout de suite, comme ``set_dark``."""
        if code != self.settings_get(i18n.SETTING):
            self._save_language(code)
            self._recreate_screens()

    def choose_language(self, code):
        """Premier lancement : la langue choisie, l'accueil s'ouvre, puis sa visite guidée."""
        self._save_language(code)
        self._create_screens()
        Clock.schedule_once(lambda *_: self.tours.start_when_ready(), 0.6)

    def _save_language(self, code):
        self.settings_set(i18n.SETTING, code)
        self._apply_language()
        reminders.apply_plan(self.plan)  # le texte des rappels est préparé d'avance
        reminders.apply_piece_plan(self.piece_plan)

    def _apply_insets(self, *_):
        left, top, right, bottom = display.system_insets()
        self.root_box.padding = [left, top, right, bottom]

    def hide_system_bars(self, hidden):
        """Plein écran : masque les barres d'Android et donne leur place à l'interface."""
        display.hide_system_bars(hidden)
        for delay in (0.1, 0.5):  # les marges changent avec l'animation des barres
            Clock.schedule_once(self._apply_insets, delay)

    def safe_area(self):
        """Zone de la fenêtre hors barres système : gauche, bas, droite, haut."""
        left, top, right, bottom = self.root_box.padding
        return left, bottom, Window.width - right, Window.height - top

    def on_start(self):
        if self.plan.enabled or (self.piece_plan.since and self.piece_plan.enabled):
            reminders.request_notification_permission()
        reminders.apply_plan(self.plan)  # resynchronise après installation/mise à jour
        reminders.apply_piece_plan(self.piece_plan)
        # Conversions interrompues par la fermeture de l'appli : on reprend le suivi.
        self.library.fail_interrupted()
        if self.reads_on_phone():
            self.library.forget_server()
        for row in self.library.pending():
            self._convert_on_server(row["id"])
        for row in self.library.pending_audio():
            self.start_audio_render(row["id"])
        threading.Thread(target=self._fill_levels, daemon=True).start()
        display.match_system_icons(theme.DARK)
        keyboard.prepare()
        keyboard.stay_open(Window)
        # Les marges ne sont connues qu'une fois la fenêtre Android affichée.
        for delay in (0, 0.5, 1.5):
            Clock.schedule_once(self._apply_insets, delay)
        Clock.schedule_once(self._confirm_dev_code, 1)
        dev = edition.dev_code()
        if dev:
            from solfege.ui.dev_card import UpdateWatch  # absent de la version Play Store

            self.updates = UpdateWatch(dev)
        Clock.schedule_once(self._tune_memory, 2)
        Clock.schedule_once(self._offer_crash_report, 1)
        # Après les marges et un éventuel rapport d'erreur.
        Clock.schedule_once(lambda *_: self.tours.start_when_ready(), 1.6)

    @staticmethod
    def _tune_memory(_dt):
        """Le ramasse-miettes de Python fige l'écran en parcourant une partition et tout ce qui a
        été chargé au démarrage : ce dernier est mis de côté, et il passe moins souvent."""
        gc.collect()
        gc.freeze()
        gc.set_threshold(10000, 10, 10)

    # ------------------------------------------------------------ plantages
    def _crash_context(self) -> str:
        return f"{self._version()} · écran {self.sm.current if self.sm else 'démarrage'}"

    @staticmethod
    def _version() -> str:
        """Version de l'appli, téléphone et code du mode test, pour les messages reçus."""
        parts = [crash_report.device()]
        dev = edition.dev_code()
        if dev and "SOLFEGE_CODE_DIR" in os.environ:
            parts.append(f"mode test {dev.state.get('branch')} {dev.state.get('sha', '')[:7]}")
            if native_text.state():
                parts.append(native_text.state())
            parts.append(f"clavier {keyboard.room}")  # sa place ne se vérifie que sur un téléphone
        return " · ".join(parts)

    def _offer_crash_report(self, *_):
        report = self.crashes.pending()
        if not report:
            return

        def send():
            if crash_report.share(tr("Pianauta : rapport d'erreur"), crash.as_text(report)):
                self.crashes.clear()

        confirm(tr("L'appli a eu un problème"),
                tr("Voulez-vous envoyer le rapport d'erreur ? Il contient la version de l'appli, le "
                   "modèle du téléphone et l'erreur, mais ni vos statistiques ni vos partitions."),
                [(tr("Envoyer le rapport"), send, True, "send"),
                 (tr("Ne pas envoyer"), self.crashes.clear, False)])

    def write_to_support(self, topic) -> bool:
        """Prépare un message sur ``topic`` (voir ``core/support.py``). Faux si rien ne s'ouvre."""
        try:
            version = self._version()
        except Exception as exc:  # le message compte plus que la version
            Logger.warning(f"Aide : version inconnue ({exc})")
            version = "Version inconnue"
        return crash_report.share(f"{self.title} : {lower_first(topic.subject)}",
                                  support.message(topic, version))

    # ----------------------------------------------------------- sauvegarde
    def refresh_backup(self):
        """Sauvegarde reprise par Google (voir ``core/backup.py``)."""
        with self._backup_lock:
            try:
                backup.refresh_auto(self.data_dir)
            except (backup.BackupError, OSError) as exc:
                Logger.warning(f"Sauvegarde : {exc}")

    def restart(self) -> bool:
        return dev_mode.restart()

    def _confirm_dev_code(self, *_):
        """Mode test : l'appli s'affiche, le code téléchargé peut être gardé."""
        dev = edition.dev_code()
        if dev and "SOLFEGE_CODE_DIR" in os.environ:
            try:
                dev.confirm()
            except OSError as exc:
                Logger.warning(f"Mode test : {exc}")

    def on_pause(self):
        self._confirm_dev_code()
        self.note_input.suspend()
        if self.sm.current == "score":
            player = self.sm.get_screen("score").player
            if player:
                player.pause()
        screen = self.sm.get_screen("exercise")
        if self.sm.current == "exercise" and screen.exercise is not None:
            screen.ask_pause()
        if hasattr(self.sm.current_screen, "app_paused"):
            self.sm.current_screen.app_paused()
        threading.Thread(target=self.refresh_backup).start()
        return True

    def on_resume(self):
        self.note_input.resume()
        if hasattr(self.sm.current_screen, "app_resumed"):
            self.sm.current_screen.app_resumed()

    def on_stop(self):
        self._stopping = True
        self.storage.close()
        self.refresh_backup()

    # ------------------------------------------------------------ réglages
    def settings_get(self, key, default=None):
        return self.storage.get(f"setting_{key}", default)

    def settings_set(self, key, value):
        self.storage.set(f"setting_{key}", value)
        if key == "naming":
            i18n.set_naming(value)

    @property
    def naming(self):
        """Notation choisie, sinon la plus courante dans la langue de l'appli."""
        return self.settings_get("naming") or i18n.NAMINGS[i18n.language]

    def save_plan(self, plan):
        self.plan = plan
        self.storage.set("plan", plan.to_dict())
        reminders.apply_plan(plan)

    def save_piece_plan(self, plan):
        self.piece_plan = plan
        self.storage.set("piece_plan", plan.to_dict())
        reminders.apply_piece_plan(plan)

    def solfege_minutes(self):
        """Minutes par jour comptées dans le planning du solfège."""
        st = self.storage
        return planning.solfege_minutes(st.minutes_by_day(), st.minutes_by_day(PIECE),
                                        self.piece_plan.since)

    # ---------------------------------------------------------- navigation
    def _keep_rotation(self, _sm, name):
        """L'orientation choisie avec l'icône vaut pour les exercices, pas pour le reste."""
        if name not in ROTATED_SCREENS:
            display.release_rotation()

    def go(self, name, history=True):
        if history and self.sm.current != name:
            self.history.append(self.sm.current)
        if not history:
            self.history = [] if name == "home" else self.history
        self.sm.current = name

    def go_back(self):
        if self.sm.current == "exercise":
            self.sm.get_screen("exercise").ask_pause()
            return
        if hasattr(self.sm.current_screen, "ask_leave") and self.sm.current_screen.ask_leave():
            return
        self._pop()

    def _pop(self):
        target = self.history.pop() if self.history else "home"
        if target in ("exercise", "results"):
            self.back_to_hub()
            return
        self.sm.current = target

    def exercise_hub(self) -> str:
        """Écran où revenir après un exercice : la rubrique dont on vient, sinon l'accueil."""
        return next((s for s in ("journey", "theory", "exercises") if s in self.history), "home")

    def replay_home_tour(self):
        """Visite de l'accueil, relancée depuis l'aide."""
        self.go("home", history=False)
        Clock.schedule_once(lambda *_: self.tours.start("home"), 0.4)

    def open_journey(self, subject):
        self.sm.get_screen("journey").open(subject)
        self.go("journey")

    def back_to_journey(self):
        self.history = ["home"]
        self.sm.current = "journey"

    def back_to_hub(self):
        hub = self.exercise_hub()
        self.history = [] if hub == "home" else ["home"]
        self.sm.current = hub

    def _on_keyboard(self, _window, key, *_):
        if key == 27:  # bouton retour Android / Échap
            if self.tours.back():
                return True
            if back_in_window():
                return True
            if self.sm.current in ("home", "language"):
                return False  # quitte l'application
            self.go_back()
            return True
        return False

    def open_rhythm(self, cfg=None, history=True):
        """Lecture rythmique : réglages, ou séance relancée directement avec ``cfg``."""
        screen = self.sm.get_screen("rhythm")
        self.go("rhythm", history=history)
        if cfg:
            screen.start(cfg)

    def open_path(self, task="read"):
        self.sm.get_screen("path").open(task)
        self.go("path")

    def lesson_of_the_day(self):
        """Première leçon de théorie pas encore acquise, ou ``None`` si elles le sont toutes."""
        lesson = theory.Progress(self.storage).next_lesson()
        return lesson and {"id": lesson.id, "title": lesson.title, "summary": lesson.summary}

    def open_lesson(self, lesson_id):
        """Leçon de théorie. D'une leçon à la suivante, le retour ramène là d'où l'on vient :
        séance du jour, parcours, liste des leçons, sinon l'accueil (notion du jour)."""
        self.sm.get_screen("lesson").open(theory.BY_ID[lesson_id])
        visited = (*self.history, self.sm.current)
        hub = next((s for s in ("journey", "theory") if s in visited), None)
        if self.daily_index is not None:
            hub = "daily"
        self.history = ["home", hub] if hub else ["home"]
        self.sm.current = "lesson"

    def open_quiz_of(self, lesson_id):
        """Questions d'une leçon sans la relire, pour montrer qu'on la connaît déjà."""
        lesson = theory.BY_ID[lesson_id]
        self.sm.get_screen("lesson").open(lesson)  # « Relire la leçon » et retour
        self.open_quiz(lesson)

    def open_quiz(self, lesson):
        self.sm.get_screen("quiz").open(lesson)
        self.go("quiz")

    def open_scale(self, key, minutes=0):
        self.sm.get_screen("scale_play").open(key, minutes)
        self.go("scale_play")

    def open_library(self, score_id):
        """Rubrique « Morceaux », ce morceau déplié."""
        self.sm.get_screen("library").open(score_id)
        self.go("library")

    def open_piece_settings(self, score_id):
        self.sm.get_screen("piece_settings").open(score_id)
        self.go("piece_settings")

    def open_passage(self, passage_id, hand="both", minutes=0, bpm=None, draft=None):
        """``draft`` : passage d'un morceau pas encore commencé."""
        if not self.sm.get_screen("passage").open(passage_id, hand, minutes, bpm, draft):
            return False
        self.go("passage")
        return True

    def open_daily(self, part):
        self.sm.get_screen("daily").open(part)
        self.go("daily")

    def back_to_daily(self):
        self.history = ["home"]
        self.sm.current = "daily"

    def leave_exercise(self):
        """Exercice abandonné : retour à la séance guidée si elle est en cours."""
        if self.daily_index is not None:
            self.back_to_daily()
        else:
            self.back_to_hub()

    def leave_practice(self):
        if self.daily_index is not None:
            self.back_to_daily()
        else:
            self._pop()

    def finish_practice(self, mode, title, duration_s, started_at):
        """Gamme ou passage travaillé au piano : compte, puis revient à l'écran précédent."""
        self.record_practice(mode, title, duration_s, started_at)
        self.leave_practice()

    def record_practice(self, mode, title, duration_s, started_at):
        """Ajoute une séance au piano au temps de pratique."""
        self._save_session(SessionSummary(
            mode=mode, config={"task": mode, "mode": mode, "title": title}, duration_s=duration_s,
            answered=0, correct=0, errors=0, end_reason="count", score=0,
            avg_response_ms=None), started_at)

    def open_setup(self, mode, task="read"):
        self.sm.get_screen("setup").open(mode, task)
        self.go("setup")

    def start_exercise(self, config, history=True):
        self.sm.get_screen("exercise").start(config)
        self.go("exercise", history=history)

    def finish_exercise(self, summary, started_at):
        if summary.answered == 0:
            self.leave_exercise()
            return
        task = summary.config.get("task", "read")
        best_before = (self.storage.best_score(summary.mode, task=task)
                       if summary.mode == "tempo" else None)
        reached_now = self._save_session(summary, started_at)
        unlocked = (update_progress(answers_task(summary.config), summary.config["octaves"])
                    if summary.config.get("path") else [])
        outcome = Journey(self.storage, self.catalogue.pieces).record(summary)
        self.sm.get_screen("results").open(summary, best_before, reached_now, unlocked, outcome)
        self.sm.current = "results"

    def _save_session(self, summary, started_at) -> bool:
        """Enregistre la séance ; vrai si l'objectif du jour vient d'être atteint."""
        today = date.today().isoformat()
        # Un morceau compte pour son propre planning, s'il y en a un.
        pieces = summary.mode == PIECE and bool(self.piece_plan.since)

        def minutes():
            done = self.storage.minutes_by_day(PIECE) if pieces else self.solfege_minutes()
            return done.get(today, 0.0)

        before = minutes()
        self.storage.save_session(summary, started_at)
        if self.daily_index is not None and summary.end_reason != "quit":
            mark_done(self.daily_index)
        after = minutes()
        goal = (self.piece_plan if pieces else self.plan).goal_minutes
        if after >= goal:
            reminders.mark_goal_reached(date.today(), pieces)
        return before < goal <= after

    # ---------------------------------------------------------- partitions
    def omr_configured(self) -> bool:
        return bool(not edition.play_store() and self.settings_get("omr_url", "").strip() and
                    self.settings_get("omr_token", "").strip())

    def omr_client(self) -> OmrClient:
        return OmrClient(self.settings_get("omr_url", ""), self.settings_get("omr_token", ""))

    def open_score(self, score_id):
        self.sm.get_screen("score").open(score_id)
        self.go("score")

    def new_composition(self):
        """Écrire une partition : réglages, puis saisie des notes."""
        self.sm.get_screen("compose_setup").open(Composition())
        self.go("compose_setup")

    def continue_composition(self, score_id):
        try:
            comp = self.library.composition(score_id)
        except (OSError, ValueError) as exc:
            confirm(tr("Ouverture impossible"), str(exc), [("OK", None, True)])
            return
        self.sm.get_screen("compose").open(comp, score_id)
        self.go("compose")

    def load_score(self, score_id):
        """Partition lue depuis la bibliothèque (la dernière est gardée), ``None`` si illisible."""
        row = self.library.get(score_id)
        if row is None:
            return None
        version = self.library.version(score_id)  # change si la partition est corrigée
        if version is None or self._score_cache[0] != version:
            try:
                self._score_cache = (version, self.library.load(row))
            except (ScoreError, OSError) as exc:
                Logger.warning(f"Partitions: lecture impossible ({exc})")
                return None
        return self._score_cache[1]

    def reads_on_phone(self) -> bool:
        """Photos et PDF lus sur le téléphone, ou envoyés au serveur (réglage)."""
        if edition.play_store():
            return True
        return self.settings_get("reader", "phone") == "phone" and page_reading.available()

    def uses_server(self) -> bool:
        """Serveur configuré et choisi : sinon il n'est jamais contacté, même pour le son."""
        return self.omr_configured() and not self.reads_on_phone()

    @property
    def page_reader(self):
        return page_reading.reader(self.data_dir)

    def start_conversion(self, score_id):
        """Convertit des photos ou un PDF dans un fil séparé."""
        if self.reads_on_phone():
            self._read_on_phone(score_id)
        else:
            self._convert_on_server(score_id)

    def _convert_on_server(self, score_id):
        self._background(("pdf", score_id), score_id, self.library.convert,
                         lambda msg: dict(status=library.FAILED, error=msg))

    def _read_on_phone(self, score_id):
        reader = self.page_reader
        self.library.update(score_id, status=library.CONVERTING, job_id=library.ON_PHONE,
                            error=None, progress=None)

        def read(sid, _client, **kw):
            Clock.schedule_once(lambda *_: self._reading(+1), 0)
            try:
                self.library.read_here(sid, reader, page_reading.pdf_pages, **kw)
            finally:
                Clock.schedule_once(lambda *_: self._reading(-1), 0)

        self._background(("pdf", score_id), score_id, read,
                         lambda msg: dict(status=library.FAILED, job_id=None, error=msg),
                         server=False)

    def _reading(self, change):
        self._readings += change
        page_reading.keep_screen_on(self._readings > 0)

    def start_audio_render(self, score_id, tempo=None):
        """Demande au serveur l'audio MuseScore d'une partition (fil séparé)."""
        if ("audio", score_id) in self._conversions:
            return False
        fields = dict(audio_status=library.AUDIO_PENDING, audio_error=None)
        if tempo:
            fields["audio_tempo"] = int(tempo)
        self.library.update(score_id, **fields)
        self._background(("audio", score_id), score_id,
                         lambda sid, client, **kw: self.library.render_audio(sid, client, tempo=tempo, **kw),
                         lambda msg: dict(audio_status=library.FAILED, audio_error=msg))
        return True

    def audio_rendering(self, score_id) -> bool:
        return ("audio", score_id) in self._conversions

    def _background(self, key, score_id, task, failure, server=True):
        if key in self._conversions:
            return
        self._conversions.add(key)
        try:
            client = self.omr_client() if server else None  # réglages : fil principal (SQLite)
        except OmrError as exc:
            self.library.update(score_id, **failure(str(exc)))
            self._conversions.discard(key)
            self._library_changed()
            return

        def run():
            try:
                task(score_id, client, on_change=self._library_changed,
                     should_stop=lambda: self._stopping)
            except Exception as exc:  # ne jamais laisser un travail « en cours » à tort
                Logger.exception(f"Partitions: travail {key} interrompu")
                self.library.update(score_id, **failure(tr("Erreur inattendue ({exc})", exc=exc)))
                self._library_changed()
            finally:
                self.library.close_thread_connection()
                self._conversions.discard(key)
                if not server:
                    page_reading.release_thread()

        threading.Thread(target=run, daemon=True).start()

    def _fill_levels(self):
        """Niveau des partitions importées avant ce calcul (fil séparé)."""
        try:
            if self.library.fill_levels(lambda: self._stopping):
                self._library_changed()
        except Exception as exc:  # le niveau n'est qu'une indication
            Logger.warning(f"Partitions: niveaux non calculés ({exc})")
        finally:
            self.library.close_thread_connection()

    def _library_changed(self):
        def refresh(*_):
            if self.sm.current == "library":
                self.sm.get_screen("library").refresh()
            elif self.sm.current == "score":
                self.sm.get_screen("score").library_changed()
        Clock.schedule_once(refresh, 0)

    def init_audio(self):
        """Charge un son Kivy : initialise SDL_mixer avant de le piloter directement."""
        if getattr(self, "_audio_ready", False):
            return
        self._audio_ready = True
        try:
            SoundLoader.load(self.sounds.click(False))
        except Exception as exc:
            Logger.warning(f"Sons: initialisation audio impossible ({exc})")

    # ---------------------------------------------------------------- sons
    def prepare_sounds(self, midis):
        jobs = [self.sounds.error, self.sounds.countdown,
                lambda: self.sounds.click(True), lambda: self.sounds.click(False)]
        jobs += [lambda m=m: self.sounds.note(m) for m in sorted(set(midis))]
        paths = []
        try:
            for job in jobs:
                with self._sound_lock:
                    paths.append(job())
        except OSError as exc:
            Logger.warning(f"Sons: génération impossible ({exc})")
        # Chargement sur le fil principal : le premier appui sur une touche ne
        # doit pas attendre la lecture du fichier.
        Clock.schedule_once(lambda *_: self._preload(paths), 0)

    def _preload(self, paths):
        if not self.settings_get("sound", True):
            return
        if self._sound_pool is not None:
            for path in paths:
                self._sound_pool.load(path)
            return
        for path in paths:
            if path not in self._sound_objects:
                try:
                    self._sound_objects[path] = SoundLoader.load(path)
                except Exception as exc:
                    Logger.warning(f"Sons: chargement impossible ({exc})")
                    return

    def _play(self, path_getter):
        if not self.settings_get("sound", True):
            return
        try:
            with self._sound_lock:
                path = path_getter()
            if self._sound_pool is not None:
                self._sound_pool.play(path)
                return
            sound = self._sound_objects.get(path)
            if sound is None:
                sound = SoundLoader.load(path)
                self._sound_objects[path] = sound
            if sound:
                sound.stop()
                sound.play()
        except Exception as exc:  # le son ne doit jamais bloquer l'exercice
            Logger.warning(f"Sons: lecture impossible ({exc})")

    def play_note(self, midi):
        self._play(lambda: self.sounds.note(midi))

    def play_error(self):
        if self.note_input.source == MIC:
            return  # le micro l'entendrait
        self._play(self.sounds.error)

    def play_click(self, accent=False):
        self._play(lambda: self.sounds.click(accent))

    def play_countdown(self):
        self._play(self.sounds.countdown)


if __name__ == "__main__":
    PianoNotesApp().run()
