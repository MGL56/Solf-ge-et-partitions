"""Lecteur de partition : fichier audio rendu par MuseScore sur le serveur,
piloté directement dans SDL_mixer (Kivy ne sait ni avancer ni donner la
position d'un son). Le curseur suit grâce à ``AudioSync``.
"""
from __future__ import annotations

import ctypes
import time

from kivy.clock import Clock
from kivy.event import EventDispatcher
from kivy.logger import Logger
from kivy.properties import BooleanProperty, NumericProperty

from ..core.audio_sync import AudioSync
from ..core.playback import Timeline

_mixer = None


def _find_mixer():
    with open("/proc/self/maps") as maps:
        paths = {line.split()[-1] for line in maps if "SDL2_mixer" in line}
    for path in sorted(paths):
        return ctypes.CDLL(path)
    return None


def mixer():
    """Bibliothèque SDL_mixer déjà chargée par Kivy (Linux et Android), ou None."""
    global _mixer
    if _mixer is None:
        try:
            lib = _find_mixer()
        except OSError:
            lib = None
        if lib is None:
            Logger.warning("Lecteur: SDL_mixer introuvable")
        _mixer = lib or False
    return _mixer or None


class AudioTrackPlayer(EventDispatcher):
    """Audio rendu par MuseScore. ``position`` est en secondes de la chronologie
    (tempo écrit) ; le tempo d'écoute est celui du rendu."""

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
        self._lib = None
        self._music = None
        self._started = False
        self._audio_pos = 0.0
        self._last = 0.0
        self._has_get_position = False

    def prepare(self):
        if self.ready:
            return
        self.warmup()
        lib = mixer()
        if lib is None:
            return
        lib.Mix_LoadMUS.restype = ctypes.c_void_p
        lib.Mix_LoadMUS.argtypes = [ctypes.c_char_p]
        lib.Mix_PlayMusic.argtypes = [ctypes.c_void_p, ctypes.c_int]
        lib.Mix_FreeMusic.argtypes = [ctypes.c_void_p]
        lib.Mix_SetMusicPosition.argtypes = [ctypes.c_double]
        try:
            lib.Mix_GetMusicPosition.argtypes = [ctypes.c_void_p]
            lib.Mix_GetMusicPosition.restype = ctypes.c_double
            lib.Mix_MusicDuration.argtypes = [ctypes.c_void_p]
            lib.Mix_MusicDuration.restype = ctypes.c_double
            self._has_get_position = True
        except AttributeError:  # SDL_mixer < 2.6
            self._has_get_position = False
        music = lib.Mix_LoadMUS(self.audio_path.encode("utf-8"))
        if not music:
            Logger.warning("Lecteur: audio MuseScore illisible")
            return
        self._lib, self._music = lib, music
        length = lib.Mix_MusicDuration(music) if self._has_get_position else 0.0
        if length <= 0:
            length = self.timeline.duration
        self.sync = AudioSync(self.timeline, self.sync_events, length)
        self.ready = True

    @property
    def tempo_ratio(self) -> float:
        return self.sync.tempo_ratio if self.sync else 1.0

    def clock(self):
        if not self.sync:
            return 0.0, 0.0
        return self.sync.to_audio(self.position), self.sync.audio_points[-1]

    def play(self):
        if self.playing:
            return
        self.prepare()
        if not self.ready:
            return
        lib = self._lib
        if self.position >= self.timeline.duration - 1e-3:
            self.position = 0.0
        target = self.sync.to_audio(self.position)
        lib.Mix_VolumeMusic(100)
        if self._started and lib.Mix_PausedMusic():
            lib.Mix_ResumeMusic()
        else:
            lib.Mix_PlayMusic(self._music, 0)
        lib.Mix_SetMusicPosition(ctypes.c_double(target))
        self._started = True
        self._audio_pos = target
        self._last = time.perf_counter()
        self.playing = True
        self._start_clock()

    def pause(self):
        self._stop_clock()
        if self._lib and self._started and self.playing:
            self._lib.Mix_PauseMusic()
        self.playing = False

    def seek(self, seconds: float):
        self.position = max(0.0, min(seconds, self.timeline.duration))
        if not self.sync:
            return
        self._audio_pos = self.sync.to_audio(self.position)
        self._last = time.perf_counter()
        if self._lib and self._started:
            self._lib.Mix_SetMusicPosition(ctypes.c_double(self._audio_pos))

    def release(self):
        self.pause()
        if self._lib and self._music:
            self._lib.Mix_HaltMusic()
            self._lib.Mix_FreeMusic(self._music)
        self._music = None
        self._started = False
        self.ready = False

    def _tick(self, _dt):
        lib = self._lib
        now = time.perf_counter()
        if self._has_get_position:
            self._audio_pos = lib.Mix_GetMusicPosition(self._music)
        else:
            self._audio_pos += now - self._last
        self._last = now
        self.position = self.sync.to_score(self._audio_pos)
        if not lib.Mix_PlayingMusic():
            self.position = self.timeline.duration
            self._stop_clock()
            self.playing = False
            self._started = False
            self.dispatch("on_end")


    def toggle(self):
        if self.playing:
            self.pause()
        else:
            self.play()

    def on_end(self):
        pass

    def _start_clock(self):
        self._event = Clock.schedule_interval(self._tick, 0)

    def _stop_clock(self):
        if self._event is not None:
            self._event.cancel()
            self._event = None
