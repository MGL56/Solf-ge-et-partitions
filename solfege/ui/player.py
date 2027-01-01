"""Lecteur de partition : fichier audio fabriqué sur l'appareil ou rendu par MuseScore
sur le serveur, joué par ``platform.media`` (Kivy ne sait ni avancer, ni donner la position
d'un son, ni changer sa vitesse). Le curseur suit grâce à ``AudioSync``.
"""
from __future__ import annotations

from kivy.clock import Clock
from kivy.event import EventDispatcher
from kivy.logger import Logger
from kivy.properties import BooleanProperty, NumericProperty

from ..core.audio_sync import AudioSync
from ..core.phone_sound import measure_starts
from ..core.playback import Timeline
from ..platform.media import MAX_SPEED, MIN_SPEED, open_media
from ..platform.phone_render import renderer
from . import theme
from .widgets import app


def phone_renderer():
    return renderer(app().data_dir, theme.ROOT)


def phone_player(timeline: Timeline, path: str, tempo: int):
    """Lecteur du son fabriqué sur l'appareil à ``tempo``, ou None s'il est illisible."""
    player = AudioTrackPlayer(timeline, path, measure_starts(timeline, tempo), app().init_audio)
    player.prepare()
    if not player.ready:
        player.release()
        return None
    player.audio_tempo = tempo
    return player


class AudioTrackPlayer(EventDispatcher):
    """Audio d'une partition. ``position`` est en secondes de la chronologie
    (tempo écrit) ; le tempo d'écoute est celui du rendu multiplié par ``speed``."""

    playing = BooleanProperty(False)
    position = NumericProperty(0.0)
    ready = BooleanProperty(False)

    __events__ = ("on_end",)

    def __init__(self, timeline: Timeline, audio_path: str, sync_events, warmup, **kw):
        super().__init__(**kw)
        self.timeline = timeline
        self._event = None
        self.audio_path = audio_path
        self.sync_events = sync_events
        self.warmup = warmup  # charge un son Kivy : initialise SDL_mixer
        self.sync = None
        self.speed = 1.0
        self._media = None
        self._tail = False  # résonance finale, jouée à vitesse normale

    def prepare(self):
        if self.ready:
            return
        self._media = open_media(self.audio_path, self.warmup)
        if self._media is None:
            return
        self.sync = AudioSync(self.timeline, self.sync_events,
                              self._media.length or self.timeline.duration)
        self.ready = True

    @property
    def tempo_ratio(self) -> float:
        return self.sync.tempo_ratio if self.sync else 1.0

    @property
    def can_stretch(self) -> bool:
        return self._media is not None and self._media.can_stretch

    def set_speed(self, speed: float):
        """Change la vitesse tout de suite, même en cours de lecture."""
        if not self.can_stretch:
            return
        speed = max(MIN_SPEED, min(MAX_SPEED, speed))
        try:
            self._media.set_speed(speed)
        except Exception as exc:  # vitesse refusée par l'appareil
            Logger.warning(f"Lecteur: vitesse {speed:.2f} refusée ({exc})")
            self._media.set_speed(self.speed)
            return
        self.speed = speed

    def clock(self, position=None):
        """Temps d'écoute (écoulé, total) à ``position``, par défaut celle de la lecture."""
        if not self.sync:
            return 0.0, 0.0
        position = self.position if position is None else position
        return (self.sync.to_audio(position) / self.speed,
                self.sync.audio_points[-1] / self.speed)

    def play(self):
        if self.playing:
            return
        self.prepare()
        if not self.ready:
            return
        if self.position >= self.timeline.duration - 1e-3:
            self.position = 0.0
        self._leave_tail()
        self._media.play(self.sync.to_audio(self.position))
        self.playing = True
        self._event = Clock.schedule_interval(self._tick, 0)

    def pause(self):
        self._stop_clock()
        if self._media and self.playing:
            self._media.pause()
        self.playing = False

    def seek(self, seconds: float):
        self.position = max(0.0, min(seconds, self.timeline.duration))
        if self.ready:
            self._leave_tail()
            self._media.seek(self.sync.to_audio(self.position))

    def release(self):
        self.pause()
        if self._media:
            self._media.release()
        self._media = None
        self.ready = False

    def _tick(self, _dt):
        if self._media.ended():
            self.position = self.timeline.duration
            self._stop_clock()
            self.playing = False
            self.dispatch("on_end")
            return
        audio = self._media.position()
        self.position = self.sync.to_score(audio)
        if not self._tail and self.speed != 1.0 and audio >= self.sync.audio_points[-1]:
            self._tail = True
            self._media.set_speed(1.0)

    def _leave_tail(self):
        if self._tail:
            self._tail = False
            self._media.set_speed(self.speed)

    def toggle(self):
        if self.playing:
            self.pause()
        else:
            self.play()

    def on_end(self):
        pass

    def _stop_clock(self):
        if self._event is not None:
            self._event.cancel()
            self._event = None
