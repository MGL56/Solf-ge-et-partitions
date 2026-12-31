"""Métronome : appelle ``on_tick(n)`` à chaque subdivision et joue le clic des pulsations."""
import time

from kivy.clock import Clock

from ..core.pieces import COUNT_S
from .widgets import app


class Metronome:
    def __init__(self, on_tick=None):
        self.on_tick = on_tick
        self.bpm = 60
        self.beats = 4  # pulsations par mesure (la première est accentuée)
        self.division = 1  # notes par pulsation
        self.count_in = 0  # chiffres du compte à rebours : une seconde chacun, avec leur propre son
        self._event = None

    @property
    def running(self):
        return self._event is not None

    def start(self):
        self.stop()
        self._tick = 0
        self._next = time.monotonic() + 0.3
        self._event = Clock.schedule_interval(self._update, 1 / 120)

    def stop(self):
        if self._event is not None:
            self._event.cancel()
            self._event = None

    def _update(self, _dt):
        now = time.monotonic()
        if now < self._next:
            return
        counting = self._tick < self.count_in * self.division
        interval = (COUNT_S if counting else 60.0 / self.bpm) / self.division
        self._next += interval
        if self._next < now:  # appli figée un moment : on repart d'ici, sans rafale de clics
            self._next = now + interval
        tick = self._tick
        self._tick += 1
        beat, part = divmod(tick, self.division)
        if part == 0:
            if beat < self.count_in:
                app().play_countdown()
            else:
                app().play_click(accent=(beat - self.count_in) % self.beats == 0)
        if self.on_tick:
            self.on_tick(tick)
