"""Point d'entrée : application de lecture de notes au piano (Kivy)."""
import os
import sys
import threading
from datetime import date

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

from solfege.core.planning import PracticePlan
from solfege.core.storage import Storage
from solfege.core.synth import SoundCache
from solfege.platform import display, reminders
from solfege.ui import theme

theme.register_fonts()

from solfege.ui.screens.exercise import ExerciseScreen  # noqa: E402
from solfege.ui.screens.help import HelpScreen  # noqa: E402
from solfege.ui.screens.home import HomeScreen  # noqa: E402
from solfege.ui.screens.plan import PlanScreen  # noqa: E402
from solfege.ui.screens.results import ResultsScreen  # noqa: E402
from solfege.ui.screens.settings import SettingsScreen  # noqa: E402
from solfege.ui.screens.setup import SetupScreen  # noqa: E402
from solfege.ui.screens.stats import StatsScreen  # noqa: E402


class PianoNotesApp(App):
    title = "Lecture de notes"

    def build(self):
        Window.clearcolor = theme.PAPER
        Window.bind(on_keyboard=self._on_keyboard)
        data_dir = os.environ.get("SOLFEGE_DATA_DIR", self.user_data_dir)
        os.makedirs(data_dir, exist_ok=True)
        self.storage = Storage(os.path.join(data_dir, "solfege.db"))
        self.sounds = SoundCache(os.path.join(data_dir, "sounds"),
                                 bundled=os.path.join(theme.ROOT, "assets", "sounds"))
        self._sound_objects = {}
        self._sound_lock = threading.Lock()
        self.plan = PracticePlan.from_dict(self.storage.get("plan"))
        self.history = []

        self.sm = ScreenManager(transition=FadeTransition(duration=0.12))
        for screen in (HomeScreen(name="home"), SetupScreen(name="setup"),
                       ExerciseScreen(name="exercise"), ResultsScreen(name="results"),
                       StatsScreen(name="stats"), PlanScreen(name="plan"),
                       SettingsScreen(name="settings"), HelpScreen(name="help")):
            self.sm.add_widget(screen)
        # Conteneur décalé des barres système (Android 15+ : affichage edge-to-edge).
        self.root_box = BoxLayout()
        self.root_box.add_widget(self.sm)
        Window.bind(size=lambda *_: Clock.schedule_once(self._apply_insets, 0.25))
        return self.root_box

    def _apply_insets(self, *_):
        left, top, right, bottom = display.system_insets()
        self.root_box.padding = [left, top, right, bottom]

    def on_start(self):
        if self.plan.enabled:
            reminders.request_notification_permission()
        reminders.apply_plan(self.plan)  # resynchronise après installation/mise à jour
        display.use_dark_system_icons()
        # Les marges ne sont connues qu'une fois la fenêtre Android affichée.
        for delay in (0, 0.5, 1.5):
            Clock.schedule_once(self._apply_insets, delay)

    def on_pause(self):
        screen = self.sm.get_screen("exercise")
        if self.sm.current == "exercise" and screen.exercise is not None:
            screen.ask_pause()
        return True

    def on_stop(self):
        self.storage.close()

    # ------------------------------------------------------------ réglages
    def settings_get(self, key, default=None):
        return self.storage.get(f"setting_{key}", default)

    def settings_set(self, key, value):
        self.storage.set(f"setting_{key}", value)

    @property
    def naming(self):
        return self.settings_get("naming", "latin")

    def save_plan(self, plan):
        self.plan = plan
        self.storage.set("plan", plan.to_dict())
        reminders.apply_plan(plan)

    # ---------------------------------------------------------- navigation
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
        target = self.history.pop() if self.history else "home"
        if target in ("exercise", "results"):
            target = "home"
            self.history = []
        self.sm.current = target

    def _on_keyboard(self, _window, key, *_):
        if key == 27:  # bouton retour Android / Échap
            if self.sm.current == "home":
                return False  # quitte l'application
            self.go_back()
            return True
        return False

    def open_setup(self, mode, task="read"):
        self.sm.get_screen("setup").open(mode, task)
        self.go("setup")

    def start_exercise(self, config, history=True):
        self.sm.get_screen("exercise").start(config)
        self.go("exercise", history=history)

    def finish_exercise(self, summary, started_at):
        if summary.answered == 0:
            self.go("home", history=False)
            return
        task = summary.config.get("task", "read")
        best_before = (self.storage.best_score(summary.mode, task=task)
                       if summary.mode == "tempo" else None)
        today = date.today().isoformat()
        before = self.storage.minutes_by_day().get(today, 0.0)
        self.storage.save_session(summary, started_at)
        after = self.storage.minutes_by_day().get(today, 0.0)
        goal = self.plan.goal_minutes
        reached_now = before < goal <= after
        if after >= goal:
            reminders.mark_goal_reached(date.today())
        self.sm.get_screen("results").open(summary, best_before, reached_now)
        self.sm.current = "results"

    # ---------------------------------------------------------------- sons
    def prepare_sounds(self, midis):
        jobs = [self.sounds.error, lambda: self.sounds.click(True), lambda: self.sounds.click(False)]
        jobs += [lambda m=m: self.sounds.note(m) for m in sorted(set(midis))]
        try:
            for job in jobs:
                with self._sound_lock:
                    job()
        except OSError as exc:
            Logger.warning(f"Sons: génération impossible ({exc})")

    def _play(self, path_getter):
        if not self.settings_get("sound", True):
            return
        try:
            with self._sound_lock:
                path = path_getter()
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
        self._play(self.sounds.error)

    def play_click(self, accent=False):
        self._play(lambda: self.sounds.click(accent))


if __name__ == "__main__":
    PianoNotesApp().run()
