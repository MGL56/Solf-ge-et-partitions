"""Base des écrans de travail au piano : minuteur, métronome, écran maintenu allumé."""
import time
from datetime import datetime

from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView

from ..core.i18n import tr
from ..core.pieces import COUNT_IN
from ..core.practice import PracticeTimer
from . import theme
from .countdown import with_countdown
from .metronome import Metronome
from .widgets import Card, RotateButton, RunButton, Stepper, TopBar, app, confirm, secondary
from .screens.base import fmt_duration, label

MIN_SAVED = 15  # secondes : en dessous, on quitte sans demander d'enregistrer


def modal(title):
    """Fenêtre avec une carte à remplir ; renvoie ``(fenêtre, carte)``."""
    view = ModalView(size_hint=(0.92, None), overlay_color=(0, 0, 0, 0.45),
                     background_color=(0, 0, 0, 0))
    card = Card()
    card.add_widget(label(title, size="18sp", bold=True, halign="center"))
    view.add_widget(card)
    card.bind(minimum_height=lambda _w, h: setattr(view, "height", h))
    return view, card


def ask_save(screen):
    """Retour demandé pendant une séance. Renvoie vrai si une question est posée avant de quitter."""
    if screen.elapsed < MIN_SAVED:
        return False
    confirm(tr("Quitter ?"), tr("Vous avez joué {duration}.", duration=fmt_duration(screen.elapsed)), [
        (tr("Noter ma séance"), screen.ask_finish, True, "save"),
        (tr("Quitter sans enregistrer"), lambda: app().leave_practice(), False, "leave"),
        (tr("Continuer"), None, False, "play")])
    return True


class PracticeScreen(Screen):
    """Les écrans dérivés remplissent ``content`` et définissent ``ask_finish`` et ``on_tick``."""

    def __init__(self, **kw):
        super().__init__(**kw)
        self.timer = PracticeTimer()
        self.metronome = Metronome(self.on_tick)
        self.metronome.count_in = COUNT_IN
        self.played = False  # déjà joué : « Commencer » devient « rejouer »
        self.minutes = 0  # durée prévue par la séance guidée (0 = libre)
        self.started_at = datetime.now()
        self._clock = None

        root = BoxLayout(orientation="vertical")
        self.topbar = TopBar(title="")
        self.time_label = Label(color=theme.MUTED, font_size="15sp", bold=True, size_hint_x=None,
                                width=dp(84), halign="right", valign="middle")
        self.time_label.bind(size=lambda w, s: setattr(w, "text_size", s))
        self.topbar.add_widget(self.time_label)
        self.topbar.add_widget(RotateButton())
        root.add_widget(self.topbar)
        # always_overscroll : l'effet ressort laissait parfois un vide au-dessus d'un contenu
        # plus court que l'écran.
        self.scroll = ScrollView(do_scroll_x=False, bar_width=dp(3), always_overscroll=False)
        self.content = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(10),
                                 padding=(dp(12), dp(4), dp(12), dp(16)))
        self.content.bind(minimum_height=self.content.setter("height"))
        self.scroll.add_widget(self.content)
        area, self.countdown = with_countdown(self.scroll)
        root.add_widget(area)
        footer = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(126),
                           padding=(dp(12), dp(6), dp(12), dp(12)), spacing=dp(8))
        row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        self.tempo = Stepper(minimum=20, maximum=240, step=4, value=60, height=dp(48),
                             fmt=lambda v: f"{int(v)} bpm")
        self.tempo.bind(value=lambda _w, v: setattr(self.metronome, "bpm", int(v)))
        row.add_widget(self.tempo)
        self.tempo_row = row
        footer.add_widget(row)
        actions = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        actions.add_widget(secondary(tr("J'ai terminé"), self.ask_finish, size_hint_x=0.75,
                                     icon="check"))
        self.start_button = RunButton(self.toggle_run)
        actions.add_widget(self.start_button)
        footer.add_widget(actions)
        root.add_widget(footer)
        self.add_widget(root)

        self.footer = footer
        Window.bind(size=self._arrange)
        self._arrange()

    def _arrange(self, *_):
        """En paysage, tout sur une ligne : la hauteur va à la musique."""
        wide = Window.width > Window.height
        self.footer.orientation = "horizontal" if wide else "vertical"
        self.footer.height = dp(68) if wide else dp(126)

    # ------------------------------------------------------------ minuteur
    def begin(self, title, minutes=0):
        """Nouvelle séance (le minuteur démarre à l'affichage de l'écran)."""
        self.played = False
        self.stop_run()
        self.topbar.title = title
        self.minutes = minutes
        self.timer = PracticeTimer()
        self.started_at = datetime.now()
        self.scroll.scroll_y = 1

    @property
    def elapsed(self):
        return self.timer.elapsed(time.monotonic())

    def on_enter(self, *_):
        Window.allow_screensaver = False  # les mains sont sur le piano, pas sur l'écran
        self.timer.start(time.monotonic())
        self._show_time()
        if self._clock is None:
            self._clock = Clock.schedule_interval(self._show_time, 0.5)

    def on_leave(self, *_):
        Window.allow_screensaver = True
        self.app_paused()
        if self._clock is not None:
            self._clock.cancel()
            self._clock = None

    def app_paused(self):
        """Appli en arrière-plan : ce temps ne compte pas."""
        self.stop_run()
        self.timer.pause(time.monotonic())

    def app_resumed(self):
        self.timer.start(time.monotonic())

    def _show_time(self, *_):
        seconds = int(self.elapsed)
        text = f"{seconds // 60}:{seconds % 60:02d}"
        if self.minutes:
            text += f" / {self.minutes}:00"
        self.time_label.text = text
        reached = self.minutes and seconds >= self.minutes * 60
        self.time_label.color = theme.GOOD if reached else theme.MUTED

    # -------------------------------------------------------------- travail
    def toggle_run(self):
        if self.metronome.running:
            self.stop_run()
        else:
            self.metronome.bpm = int(self.tempo.value)
            self.metronome.start()
            self.start_button.mode = "stop"

    def stop_run(self):
        self.metronome.stop()
        self.show_stopped()

    def show_stopped(self):
        self.countdown.number = 0
        self.start_button.mode = "replay" if self.played else "start"

    def on_tick(self, tick):
        pass

    # ----------------------------------------------------------------- fin
    def ask_finish(self):
        raise NotImplementedError

    def save(self, mode, title):
        """Compte le temps de travail et revient à l'écran précédent."""
        app().finish_practice(mode, title, self.elapsed, self.started_at)

    def ask_leave(self):
        """Retour demandé. Renvoie vrai si une question est posée avant de quitter."""
        self.stop_run()
        return ask_save(self)
