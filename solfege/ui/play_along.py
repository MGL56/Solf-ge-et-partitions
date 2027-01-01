"""Jouer au piano avec la partition : une barre avance au tempo et les notes jouées sont jugées.
Commun à un passage (``PassageScreen``) et à tout un morceau (``ScoreScreen``)."""
import time
from math import ceil

from kivy.animation import Animation
from kivy.clock import Clock
from kivy.metrics import dp

from ..core.i18n import N_, tr
from ..core.listening import DEFAULT_DELAY, PlayJudge, match_window
from ..core.pieces import COUNT_IN, COUNT_S
from ..platform.note_input import MIC, MIDI, SCREEN
from . import theme
from .widgets import app

LISTEN_LAG = {MIC: 0.35, MIDI: 0.05}  # s entre la note jouée et son signalement


class PlayAlong:
    """L'écran fournit ``view``, ``clock``, ``tempo``, ``scroll``, ``content`` (ce qui défile),
    ``start_button``, ``_say``, ``_show_info``, ``_stop_listening`` et ``show_stopped`` ; avec
    ``COUNTDOWN``, aussi ``countdown``.

    Pendant que la barre avance, le piano est écouté (micro ou MIDI) : chaque note passe en vert
    si elle est juste et en rythme, en rouge sinon."""

    COUNTDOWN = True
    FOLLOW_TOP = False  # la ligne jouée monte en haut, pour lire d'avance la suivante
    DONE = N_("Passage terminé : recommencez, ou touchez « J'ai terminé ».")

    def __init__(self, **kw):
        self._run = None  # avancée de la barre
        self._start_q = 0.0  # position (en noires) d'où part la barre
        self._judge = None  # notes jouées comparées à la partition
        self._played = [0, 0]  # notes écoutées pendant la séance, dont justes
        self._asking = False  # permission du micro demandée
        self.source = MIC  # entrée écoutée pendant que la barre avance
        super().__init__(**kw)

    def _show_loading(self, _view, loading):
        """« Commencer » attend la partition."""
        self.start_button.disabled_color = self.start_button.color
        self.start_button.disabled = loading
        self.start_button.opacity = 0.4 if loading else 1

    # --------------------------------------------------------------- barre
    def toggle_run(self):
        if self._run is not None:
            self.stop_run()
            return
        self.stop_run()
        self.view.set_marks({})
        source = self.source
        if source == SCREEN or not app().note_input.available:
            self._start_bar()
            return
        # Le micro peut demander une permission : la barre part après la réponse.
        self._asking = True
        app().note_input.start(source, on_status=self._input_ready)
        if source == MIDI:
            self._input_ready("")

    def _input_ready(self, message):
        """Entrée prête, ou refusée : ``note_input.source`` est alors ``SCREEN``."""
        a = app()
        if not self._asking:  # message tardif : clavier branché ou non
            if self._run is not None and self._q < 0 and message:
                self._say(message, theme.ACCENT)
            return
        self._asking = False
        if a.sm.current != self.name:
            a.note_input.stop()
            return
        if a.note_input.source == SCREEN:
            self._say(message or tr("Entrée indisponible."), theme.WARN)
            return
        self._judge = self._new_judge()
        self._delay = a.settings_get("play_delay", DEFAULT_DELAY)
        self._wanted = None
        self._start_bar()

    def _new_judge(self):
        return PlayJudge(self.view.score, self.clock.starts, self.clock.order, self._start_q)

    def _clicks_left(self):
        return [c for c in self.clock.clicks if c[0] >= self._start_q - 1e-6]

    def _move_run(self):
        """La barre, déplacée à ``_start_q`` pendant qu'elle avance, repart de là."""
        self._q = self._start_q
        self._clicks = self._clicks_left()
        self._time = time.monotonic()
        self._follow_bounds = None
        self.view.set_marks({})
        if self._judge is not None:
            app().note_input.poll_timed()  # notes jouées avant le déplacement : oubliées
            self._judge = self._new_judge()
            self._wanted = None

    def _start_bar(self):
        self.start_button.mode = "stop"
        # Secondes avant la première note (0,3 s de marge avant le 3).
        self._wait = COUNT_IN * COUNT_S + 0.3 if self.COUNTDOWN else 0.0
        self._q = self._start_q - self._wait * self.tempo.value / 60
        self._clicks = self._clicks_left()
        self._time = time.monotonic()
        self._follow_bounds = None
        self._run = Clock.schedule_interval(self._advance, 0)

    def stop_run(self):
        """Arrête la barre et l'écoute."""
        if self._run is not None:
            self._run.cancel()
            self._run = None
            app().note_input.stop()
            self._judge = None
        self._stop_listening()
        self.show_stopped()
        if getattr(self, "passage", None):
            self.view.set_playhead(None, None, ())
            self._show_info()

    def _advance(self, _dt):
        now = time.monotonic()
        # Le tempo peut changer en cours de route : on avance de proche en proche.
        # (Appli figée un instant : la barre attend au lieu de sauter.)
        dt = min(0.25, now - self._time)
        self._time = now
        if self.view.dragging:  # le doigt tient la barre
            return
        if self._wait > 0:
            self._wait -= dt
            self._q = -self._wait * self.tempo.value / 60
        else:
            self._q += dt * self.tempo.value / 60
        due = [c for c in self._clicks if c[0] <= self._q]
        if due:
            del self._clicks[:len(due)]
            # Au micro, pas de clic : il serait entendu avec le piano.
            if self._judge is None or app().note_input.source != MIC:
                app().play_click(accent=due[-1][1])
        tail = self._hear() if self._judge else 0
        if self._q >= self.clock.total + tail:
            self._end_run()
            return
        if self._q < 0:
            number = ceil(self._wait / COUNT_S)
            if number <= COUNT_IN and number != self.countdown.number:
                self.countdown.number = number
                app().play_countdown()
            self._bar(0, 0.0)
            return
        if self.COUNTDOWN:
            self.countdown.go()
        self.played = True
        if due:
            self._say(tr("À vous · {n} bpm", n=int(self.tempo.value)), theme.ACCENT)
        self._bar(*self.clock.locate(self._q))

    def _hear(self):
        """Juge les notes jouées depuis la dernière image. Renvoie le temps (en noires) à
        attendre après la fin pour entendre les dernières."""
        inp, judge, bpm = app().note_input, self._judge, self.tempo.value
        lag = LISTEN_LAG.get(inp.source, 0)
        for midi, at in inp.poll_timed():
            judge.hear(self._q - (self._time - at) * bpm / 60, midi, bpm, self._delay)
        judge.advance(self._q, bpm, lag)
        wanted = judge.wanted(self._q, bpm, lag)
        if wanted != self._wanted:
            self._wanted = wanted
            inp.listen_for(wanted)
        if judge.heard:  # rien entendu du tout : entrée muette plutôt que tout faux
            self.view.set_marks({i: theme.GOOD if ok else theme.BAD
                                 for i, ok in judge.marks().items()})
        return (match_window(60 / bpm) + lag) * bpm / 60 + 0.01

    def _end_run(self):
        judge = self._judge
        source = app().note_input.source
        self.stop_run()
        if judge is None or not judge.notes:
            self._say(tr(self.DONE), theme.GOOD)
        elif not judge.heard:
            self._say(tr("Aucune note entendue :") + " " + (
                tr("rapprochez le téléphone du piano.") if source == MIC else
                tr("vérifiez que le piano est branché au téléphone.")), theme.WARN)
        else:
            app().settings_set("play_delay", judge.next_delay(self._delay))
            good = judge.count("good")
            self._played[0] += len(judge.notes)
            self._played[1] += good
            perfect = good == len(judge.notes) and not judge.extra
            self._say(judge.summary(), theme.GOOD if perfect else theme.INK)

    def _bar(self, measure, onset, lit=()):
        self.view.set_bar(measure, onset, self.clock.lengths[measure], lit)
        self._follow_bar()

    def _follow_bar(self):
        """Fait défiler la page quand la barre passe à une ligne qui n'est pas visible."""
        bounds = self.view.cursor_bounds()
        if bounds is None or bounds == self._follow_bounds:
            return
        self._follow_bounds = bounds
        self._show_line(bounds, self.FOLLOW_TOP)

    def _show_line(self, bounds, always=False):
        """``always`` : remonte la ligne en haut même si elle est déjà visible."""
        room = self.content.height - self.scroll.height
        if room <= 0:
            return
        bottom, top = (y - self.content.y for y in bounds)
        visible = room * self.scroll.scroll_y
        if always or bottom < visible or top > visible + self.scroll.height:
            target = (top + dp(16) - self.scroll.height) / room
            Animation.cancel_all(self.scroll, "scroll_y")
            Animation(scroll_y=max(0.0, min(1.0, target)), d=0.3, t="out_quad").start(self.scroll)
