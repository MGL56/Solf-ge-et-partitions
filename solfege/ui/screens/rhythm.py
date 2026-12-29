"""Lecture rythmique : réglages, puis mesures à frapper sur la pulsation du métronome."""
import random
import threading
import time
from datetime import datetime

from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView

from ...core.exercise import SessionSummary
from ...platform.note_input import MIDI, SCREEN
from ...core.i18n import tr, trn
from ...core.rhythm import (
    BEATS_PER_MEASURE, LEVEL_TITLES, RhythmPage, grade, make_measure, tolerance,
)
from .. import theme
from ..countdown import with_countdown
from ..rhythm_view import RhythmView
from ..widgets import Card, RotateButton, Segmented, Stepper, TopBar, app, primary
from .base import label, section

RHYTHM = "rhythm"
MEASURE_COUNTS = [(4, "4"), (8, "8"), (16, "16")]
START_DELAY = 0.4


class TapPad(ButtonBehavior, Label):
    """Grande zone à frapper (le moment du toucher compte, pas le relâchement)."""

    def __init__(self, on_tap, **kw):
        super().__init__(**kw)
        self._on_tap = on_tap
        self.bind(pos=self._draw, size=self._draw)
        self._flash = 0.0

    def _draw(self, *_):
        self.canvas.before.clear()
        with self.canvas.before:
            Color(*(theme.BLUE if self._flash else theme.BLUE_SOFT))
            RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(18)])

    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos) or self.disabled:
            return super().on_touch_down(touch)
        self._on_tap(time.monotonic())
        self._flash = 1.0
        self._draw()
        Clock.schedule_once(self._unflash, 0.08)
        return True

    def _unflash(self, *_):
        self._flash = 0.0
        self._draw()


class RhythmScreen(Screen):
    def __init__(self, **kw):
        super().__init__(**kw)
        self.cfg = dict(app().storage.get("config_rhythm", {"bpm": 70, "level": 1, "measures": 8}))
        root = BoxLayout(orientation="vertical")
        self.topbar = TopBar(title=tr("Lecture rythmique"))
        self.topbar.add_widget(RotateButton())
        root.add_widget(self.topbar)
        self.body = BoxLayout(orientation="vertical")
        root.add_widget(self.body)
        self.add_widget(root)
        self._event = None
        self.page = None

    # ------------------------------------------------------------- réglages
    def on_pre_enter(self, *_):
        if self._event is None:
            self.show_setup()

    def show_setup(self):
        # Une séance guidée a pu changer les réglages le temps d'un exercice.
        self.cfg.update(app().storage.get("config_rhythm", {}), guided=False)
        self.body.clear_widgets()
        scroll = ScrollView(do_scroll_x=False, bar_width=dp(3))
        c = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(12),
                      padding=(dp(16), dp(4), dp(16), dp(24)))
        c.bind(minimum_height=c.setter("height"))
        scroll.add_widget(c)
        c.add_widget(label(tr("Frappez la zone bleue à chaque note, en rythme avec le métronome. "
                              "Un compte à rebours précède chaque page (une mesure en portrait, "
                              "deux en paysage). Les silences ne se frappent pas."), size="13sp", color=theme.MUTED))
        card = Card()
        card.add_widget(section(tr("Figures"), "notes"))
        level = Segmented(options=[(k, v) for k, v in LEVEL_TITLES.items()], value=self.cfg["level"])
        level.bind(value=lambda _w, v: self.cfg.__setitem__("level", v))
        card.add_widget(level)
        card.add_widget(section(tr("Tempo"), "speed"))
        bpm = Stepper(value=self.cfg["bpm"], minimum=40, maximum=140, step=5,
                      fmt=lambda v: f"{int(v)} bpm")
        bpm.bind(value=lambda _w, v: self.cfg.__setitem__("bpm", int(v)))
        card.add_widget(bpm)
        card.add_widget(section(tr("Nombre de mesures"), "list"))
        count = Segmented(options=MEASURE_COUNTS, value=self.cfg["measures"])
        count.bind(value=lambda _w, v: self.cfg.__setitem__("measures", v))
        card.add_widget(count)
        c.add_widget(card)
        self.body.add_widget(scroll)
        footer = BoxLayout(size_hint_y=None, height=dp(66), padding=(dp(16), 0, dp(16), dp(12)))
        footer.add_widget(primary(tr("Commencer"), self.start, height=dp(54), icon="play"))
        self.body.add_widget(footer)

    # ---------------------------------------------------------------- séance
    def start(self, cfg=None):
        if cfg:
            self.cfg.update(cfg)
        a = app()
        if not self.cfg.get("guided"):
            a.storage.set("config_rhythm", {k: v for k, v in self.cfg.items() if k != "guided"})
        threading.Thread(target=a.prepare_sounds, args=([],), daemon=True).start()  # clics
        rng = random.Random()
        n = self.cfg["measures"]
        measures = [make_measure(self.cfg["level"], rng) for _ in range(n)]
        # Deux mesures par page en paysage ; une seule en portrait (croches lisibles).
        self.per_page = 2 if Window.width > Window.height else 1
        self.pages = [RhythmPage(measures[i:i + self.per_page], self.cfg["bpm"])
                      for i in range(0, n, self.per_page)]
        self.page_index = -1
        self.totals = {"notes": 0, "hits": 0, "errors": 0, "offsets": []}
        self.started_at = datetime.now()
        self.started = time.monotonic()
        self._build_run()
        # Clavier MIDI : chaque note jouée vaut une frappe (le micro serait trop lent).
        a.note_input.start(MIDI if a.settings_get("input", SCREEN) == MIDI else SCREEN,
                           on_status=lambda msg: setattr(self.feedback, "text", msg))
        self._next_page()
        self._event = Clock.schedule_interval(self._tick, 1 / 120)

    def _build_run(self):
        self.body.clear_widgets()
        head = BoxLayout(size_hint_y=None, height=dp(48), padding=(dp(16), 0))
        self.status = label("", size="18sp", bold=True, height=dp(48))
        head.add_widget(self.status)
        self.score_label = label("", size="14sp", color=theme.MUTED, halign="right", height=dp(48))
        head.add_widget(self.score_label)
        self.body.add_widget(head)
        self.view = RhythmView(size_hint_y=0.42)
        self.body.add_widget(self.view)
        self.feedback = label("", size="14sp", color=theme.MUTED, halign="center", height=dp(28))
        self.body.add_widget(self.feedback)
        pad_box = BoxLayout(padding=(dp(16), dp(8), dp(16), dp(20)))
        self.pad = TapPad(self._tap, text=tr("Frappez ici"), font_size="20sp", bold=True,
                          color=theme.ACCENT)
        pad_box.add_widget(self.pad)
        # Le chiffre est sur la zone à frapper : la mesure reste lisible pendant le compte.
        area, self.countdown = with_countdown(pad_box, size_hint_y=0.5)
        self.body.add_widget(area)

    def _next_page(self):
        self.page_index += 1
        if self.page_index >= len(self.pages):
            self._finish()
            return
        self.page = self.pages[self.page_index]
        self.view.measures = self.page.measures
        self.view.colors = {}
        self.view.cursor = None
        self.taps = []
        self.t0 = time.monotonic() + START_DELAY
        self.last_beat = -1
        self.expected = self.page.expected_times()
        self.notes = self.page.note_index()
        self.tol = tolerance(self.page.beat_s)

    def _tap(self, now):
        if self.page is None:
            return
        self.taps.append(now - self.t0)

    def _tick(self, _dt):
        page = self.page
        if page is None:
            return
        now = time.monotonic()
        for _ in app().note_input.poll():
            self._tap(now)
        t = now - self.t0
        if t < 0:
            return
        beat = int(t // page.beat_s)
        if beat != self.last_beat and beat < page.total_beats:
            self.last_beat = beat
            played = beat - page.count_in  # négatif pendant le compte à rebours
            if played < 0:
                self.countdown.number = -played
                app().play_countdown()
            else:
                self.countdown.go()
                app().play_click(accent=played % BEATS_PER_MEASURE == 0)
            done = self.page_index * self.per_page + max(0, played) // BEATS_PER_MEASURE + 1
            self.status.text = tr("Mesure {done} / {total}", done=done, total=self.cfg['measures'])
        position = t / page.beat_s - page.count_in
        self.view.cursor = position if 0 <= position < BEATS_PER_MEASURE * len(page.measures) else None
        # Notes passées : jugées au fil de l'eau (juste en vert, ratée en rouge).
        passed = [e for e in self.expected if e + self.tol < t]
        if len(passed) != len(self.view.colors):
            g = grade(passed, [tap for tap in self.taps if tap < t], self.tol)
            self.view.colors = {self.notes[i]: (theme.GOOD if h is not None else theme.BAD)
                                for i, h in enumerate(g.hits)}
        if t > page.total_beats * page.beat_s + self.tol:
            self._end_page()

    def _end_page(self):
        g = grade(self.expected, self.taps, self.tol)
        tot = self.totals
        tot["notes"] += len(self.expected)
        tot["hits"] += g.correct
        tot["errors"] += g.errors
        tot["offsets"] += [abs(h) for h in g.hits if h is not None]
        self.feedback.text = (tr("{n} / {total} notes en rythme", n=g.correct, total=len(self.expected))
                              + (" · " + trn("{n} frappe en trop", "{n} frappes en trop", g.extra)
                                 if g.extra else ""))
        self.feedback.color = theme.GOOD if g.errors == 0 else theme.MUTED
        self.score_label.text = tr("{n} / {total} justes", n=tot['hits'], total=tot['notes'])
        self._next_page()

    def _stop(self):
        app().note_input.stop()
        if self._event is not None:
            self._event.cancel()
            self._event = None
        self.page = None

    def _finish(self):
        self._stop()
        tot = self.totals
        offsets = tot["offsets"]
        summary = SessionSummary(
            mode=RHYTHM, config={**self.cfg, "task": RHYTHM, "mode": RHYTHM},
            duration_s=time.monotonic() - self.started, answered=tot["notes"],
            correct=tot["hits"], errors=tot["errors"], end_reason="count", score=tot["hits"],
            avg_response_ms=sum(offsets) / len(offsets) * 1000 if offsets else None,
        )
        app().finish_exercise(summary, self.started_at)

    def on_leave(self, *_):
        if self._event is not None:  # retour pendant la séance : abandon
            self._stop()
            self.show_setup()
