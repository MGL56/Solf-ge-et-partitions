"""Jouer un passage : le lecteur de la partition entière (``ScoreScreen``), réduit à quelques mesures
et à une main. S'y ajoutent le compte à rebours, le tempo atteint et le bilan de la séance."""
import time
from datetime import date, datetime

from kivy.core.window import Window

from ...core import pedal as damper
from ...core import practice
from ...core.i18n import N_, lower_first, tr
from ...core.pieces import (
    AT_TEMPO, BOTH, HAND_SHORT, HAND_TITLES, START_RATIO, STATUS_TITLES, Notebook, PassageClock,
    excerpt, next_status, played_once, written_tempo,
)
from ...core.playback import build_timeline
from ...core.practice import PracticeTimer
from .. import theme
from ..practice import ask_save, modal
from ..widgets import RotateButton, Segmented, app, primary, secondary
from .base import label
from .pieces import RATING_ICONS, open_book, passage_title
from .score import ScoreScreen


class PassageScreen(ScoreScreen):
    """La séance dure tant que l'écran est affiché, et se note en la quittant."""

    COUNTDOWN = True
    DONE = N_("Passage terminé : recommencez, ou touchez « J'ai terminé ».")

    def __init__(self, **kw):
        self.passage = None
        self.minutes = 0  # durée prévue par la séance guidée (0 : libre)
        super().__init__(**kw)
        self.topbar.title_tap = None
        self.topbar.remove_widget(self.pencil)
        self.topbar.remove_widget(self.menu_button)
        self.topbar.add_widget(RotateButton())
        self.actions.add_widget(secondary(tr("J'ai terminé"), self.ask_finish, size_hint_x=0.9,
                                          icon="check"), index=1)

    def tour_targets(self):
        return {}

    def open(self, passage_id, hand=BOTH, minutes=0, bpm=None, draft=None):
        """Renvoie faux si le passage n'existe plus ou si la partition est illisible. ``bpm`` :
        tempo conseillé par le parcours. ``draft`` : passage d'un morceau pas commencé, à la
        place de ``passage_id`` ; le morceau ne commence qu'à l'enregistrement de la séance."""
        a = app()
        book = open_book()
        p = draft or book.track(passage_id, hand)
        whole = a.load_score(p["score_id"]) if p else None
        if whole is None or p["first"] >= whole.measure_count:
            return False
        self._reset()
        self.passage, self.whole = p, whole
        self.row = a.library.get(p["score_id"])
        self.passage_name = passage_title(p, whole)
        self.minutes = minutes
        self.timer, self.started_at = PracticeTimer(), datetime.now()
        self._played = [0, 0]
        piece = book.piece(p["score_id"])
        self.piece_title = piece["title"] if piece else self.row["title"]
        self.target = piece["target_bpm"] if piece else written_tempo(whole)
        self.tempo_wanted = bpm or p["bpm"] or max(20, round(self.target * START_RATIO))
        last = min(p["last"], whole.measure_count - 1)
        self._show_score(excerpt(whole, p["first"], last, hand))
        self._show_time()
        return True

    # ------------------------------------------- ce qui diffère du morceau entier
    def _pedal_on(self):
        return damper.is_on(self.row["pedal"], self.whole)

    def _make_timeline(self, pedal):
        return build_timeline(played_once(self.score), pedal)

    def _make_clock(self):
        return PassageClock(self.score)

    def _first_tempo(self):
        return self.tempo_wanted

    def _keep_tempo(self, value):
        """Le tempo d'un passage se retient à la fin de la séance."""

    def _server_fits(self):
        return False  # le serveur ne rend que le morceau entier

    def _sound_version(self):
        version = app().library.version(self.passage["score_id"])
        p = self.passage
        return version and (version[0], f"{version[1]}-{p['first']}-{p['last']}-{p['hand']}")

    def _count_time(self, playing):
        """Le temps compte depuis l'ouverture de l'écran, pas seulement quand la barre avance."""

    def _save_time(self):
        self.stop_run()

    def _show_message(self, text):
        """Sans autre message, le tempo à atteindre."""
        if not text and self.passage and self._run is None and not self.collapsed:
            p = self.passage
            text = tr("Tempo visé : {n} bpm", n=self.target)
            if p["bpm"]:
                text += " · " + tr("dernière fois : {n}", n=p["bpm"])
        super()._show_message(text)

    # ------------------------------------------------------------- séance
    @property
    def elapsed(self):
        return self.timer.elapsed(time.monotonic())

    def on_enter(self, *_):
        super().on_enter()
        Window.allow_screensaver = False  # les mains sont sur le piano, pas sur l'écran
        self.timer.start(time.monotonic())

    def on_leave(self, *_):
        super().on_leave()
        Window.allow_screensaver = True
        self.timer.pause(time.monotonic())
        self._release()

    def app_paused(self):
        super().app_paused()
        self.timer.pause(time.monotonic())

    def app_resumed(self):
        super().app_resumed()
        self.timer.start(time.monotonic())

    def _update_ui(self):
        super()._update_ui()
        self._show_time()

    def _show_time(self):
        seconds = int(self.elapsed)
        text = f"{seconds // 60}:{seconds % 60:02d}"
        hand = HAND_TITLES[self.passage["hand"]]
        if self.minutes:
            text, hand = f"{text} / {self.minutes}:00", HAND_SHORT[self.passage["hand"]]
        self.topbar.title = f"{self.passage_name}\n{hand} · {text}"

    def ask_leave(self):
        if self.fullscreen:
            self._set_fullscreen(False)
            return True
        self.stop_run()
        self._stop_listening()
        return ask_save(self)

    def ask_finish(self):
        self.stop_run()
        self._stop_listening()
        p = self.passage
        bpm = int(self.tempo.value)
        view, card = modal(tr("Comment était-ce ?"))
        rating = Segmented(options=list(practice.RATING_TITLES.items()), value=practice.GOOD,
                           icons=RATING_ICONS, above=True)
        review = label("", size="14sp", color=theme.MUTED, halign="center")

        def show_review(_w, r):
            today = date.today()
            due = practice.due_date(today, practice.next_interval(p["interval_days"], r))
            status = next_status(p["status"], bpm, self.target, r)
            review.text = f"{STATUS_TITLES[status]} · {practice.due_text(due, today)}"
            review.color = theme.GOOD if status == AT_TEMPO else theme.MUTED

        rating.bind(value=show_review)
        show_review(rating, rating.value)

        def save():
            view.dismiss()
            notes, good = self._played
            book = Notebook(app().storage)
            book.record(book.adopt(p, self.whole), p["hand"], bpm, rating.value, self.elapsed,
                        notes=notes, good=good)
            app().finish_practice(
                practice.PIECE,
                f"{self.piece_title} · {self.passage_name} · {lower_first(HAND_TITLES[p['hand']])}",
                self.elapsed, self.started_at)

        card.add_widget(rating)
        card.add_widget(review)
        card.add_widget(label(tr("Tempo atteint : {bpm} bpm (visé : {target})", bpm=bpm, target=self.target), size="13sp",
                              color=theme.MUTED, halign="center"))
        card.add_widget(primary(tr("Enregistrer"), save, icon="save"))
        card.add_widget(secondary(tr("Continuer à jouer"), view.dismiss, icon="play"))
        view.open()
