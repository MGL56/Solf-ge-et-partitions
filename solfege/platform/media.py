"""Lecture d'un fichier audio, avec vitesse réglable en cours de lecture.

Trois moteurs, du préféré au secours :

* ``AndroidMedia`` : ``MediaPlayer``, qui étire le son sans changer sa hauteur ;
* ``StretchMedia`` : ordinateur, étirement par ``core.stretch`` envoyé à SDL ;
* ``MixerMedia`` : SDL_mixer, vitesse fixe (``can_stretch`` faux).

SDL n'accepte qu'une sortie audio ouverte sur Android et Kivy l'occupe déjà :
``StretchMedia`` ne peut donc pas y servir.

Interface commune, en secondes du fichier : ``length``, ``position()``,
``play(at)``, ``pause()``, ``seek(at)``, ``set_speed(v)``, ``ended()``, ``release()``.
"""
from __future__ import annotations

import ctypes
import threading
import time
from collections import deque

from kivy.logger import Logger
from kivy.utils import platform

from ..core import stretch

IS_ANDROID = platform == "android"
MIN_SPEED, MAX_SPEED = 0.2, 5.0


class MediaError(Exception):
    pass


def _loaded_library(name):
    """Bibliothèque déjà chargée par Kivy (Linux et Android)."""
    try:
        with open("/proc/self/maps") as maps:
            paths = {line.split()[-1] for line in maps if name in line}
        for path in sorted(paths):
            return ctypes.CDLL(path)
    except OSError:
        pass
    raise MediaError(f"{name} introuvable")


def open_media(path: str, warmup):
    """Meilleur moteur disponible pour ``path``, ou None. ``warmup`` charge un
    son Kivy, ce qui initialise SDL_mixer."""
    for engine in ((AndroidMedia, MixerMedia) if IS_ANDROID else (StretchMedia, MixerMedia)):
        try:
            if engine is not AndroidMedia:
                warmup()
            return engine(path)
        except Exception as exc:  # JavaException comprise
            Logger.warning(f"Lecteur: {engine.__name__} indisponible ({exc})")
    return None


class AndroidMedia:
    can_stretch = True

    def __init__(self, path):
        from jnius import autoclass  # type: ignore

        self._params = autoclass("android.media.PlaybackParams")
        self._speed = 1.0
        self._player = autoclass("android.media.MediaPlayer")()
        try:
            self._player.setDataSource(path)
            self._player.prepare()
            self.length = self._player.getDuration() / 1000.0
        except Exception:
            self._player.release()
            raise

    def position(self):
        return self._player.getCurrentPosition() / 1000.0

    def _apply_speed(self):
        params = self._params()
        params.setSpeed(self._speed)
        params.setPitch(1.0)
        self._player.setPlaybackParams(params)

    def set_speed(self, speed):
        self._speed = float(speed)
        # Sur un lecteur en pause, setPlaybackParams relancerait la lecture :
        # la vitesse sera alors appliquée par play().
        if self._player.isPlaying():
            self._apply_speed()

    def play(self, at):
        self.seek(at)
        self._player.start()
        try:
            self._apply_speed()
        except Exception as exc:  # vitesse refusée : on joue quand même
            Logger.warning(f"Lecteur: vitesse {self._speed:.2f} refusée ({exc})")

    def pause(self):
        if self._player.isPlaying():
            self._player.pause()

    def seek(self, at):
        self._player.seekTo(int(at * 1000))

    def ended(self):
        return not self._player.isPlaying()

    def release(self):
        self._player.release()


class _Chunk(ctypes.Structure):  # Mix_Chunk
    _fields_ = [("allocated", ctypes.c_int), ("abuf", ctypes.c_void_p),
                ("alen", ctypes.c_uint32), ("volume", ctypes.c_uint8)]


class _AudioSpec(ctypes.Structure):  # SDL_AudioSpec
    _fields_ = [("freq", ctypes.c_int), ("format", ctypes.c_uint16),
                ("channels", ctypes.c_uint8), ("silence", ctypes.c_uint8),
                ("samples", ctypes.c_uint16), ("padding", ctypes.c_uint16),
                ("size", ctypes.c_uint32), ("callback", ctypes.c_void_p),
                ("userdata", ctypes.c_void_p)]


AUDIO_S16LSB = 0x8010


class StretchMedia:
    can_stretch = True
    BUFFER = 0.2  # secondes d'avance : délai maximal d'un changement de vitesse

    def __init__(self, path):
        if not stretch.available:
            raise MediaError("module audioop absent")
        mix, sdl = _loaded_library("SDL2_mixer"), _loaded_library("libSDL2-2")
        sdl.SDL_RWFromFile.restype = ctypes.c_void_p
        sdl.SDL_RWFromFile.argtypes = [ctypes.c_char_p, ctypes.c_char_p]
        sdl.SDL_OpenAudioDevice.argtypes = [ctypes.c_char_p, ctypes.c_int,
                                            ctypes.POINTER(_AudioSpec), ctypes.c_void_p,
                                            ctypes.c_int]
        sdl.SDL_QueueAudio.argtypes = [ctypes.c_uint32, ctypes.c_char_p, ctypes.c_uint32]
        sdl.SDL_GetQueuedAudioSize.restype = ctypes.c_uint32
        mix.Mix_LoadWAV_RW.restype = ctypes.POINTER(_Chunk)
        mix.Mix_LoadWAV_RW.argtypes = [ctypes.c_void_p, ctypes.c_int]
        mix.Mix_FreeChunk.argtypes = [ctypes.POINTER(_Chunk)]

        rate, fmt, channels = ctypes.c_int(), ctypes.c_uint16(), ctypes.c_int()
        if not mix.Mix_QuerySpec(ctypes.byref(rate), ctypes.byref(fmt), ctypes.byref(channels)):
            raise MediaError("SDL_mixer non initialisé")
        if fmt.value != AUDIO_S16LSB or channels.value not in (1, 2):
            raise MediaError("format de sortie non géré")
        stream = sdl.SDL_RWFromFile(path.encode("utf-8"), b"rb")
        chunk = mix.Mix_LoadWAV_RW(stream, 1) if stream else None
        if not chunk:
            raise MediaError("fichier illisible")
        pcm = ctypes.string_at(chunk.contents.abuf, chunk.contents.alen)
        mix.Mix_FreeChunk(chunk)

        self._sdl, self._rate = sdl, rate.value
        self._source = stretch.Stretcher(pcm, self._rate, channels.value)
        self._width = self._source.width
        self.length = self._source.frames / self._rate
        spec = _AudioSpec(freq=self._rate, format=fmt.value, channels=channels.value, samples=1024)
        self._device = sdl.SDL_OpenAudioDevice(None, 0, ctypes.byref(spec), None, 0)
        if not self._device:
            raise MediaError("sortie audio indisponible")
        self._lock = threading.Lock()
        self._pushed = 0  # trames envoyées depuis le dernier déplacement
        self._sent = deque()  # (trames envoyées avant, position d'origine, vitesse)
        self._playing = False
        self._finished = False
        self._closed = False
        self._thread = threading.Thread(target=self._feed, daemon=True)
        self._thread.start()

    def _queued(self):
        return self._sdl.SDL_GetQueuedAudioSize(self._device) // self._width

    def _feed(self):
        while not self._closed:
            with self._lock:
                while self._playing and not self._finished \
                        and self._queued() < self.BUFFER * self._rate:
                    data, begin, speed = self._source.read()
                    if not data:
                        self._finished = True
                        break
                    self._sent.append((self._pushed, begin, speed))
                    self._sdl.SDL_QueueAudio(self._device, data, len(data))
                    self._pushed += len(data) // self._width
            time.sleep(0.02)

    def position(self):
        with self._lock:
            if not self._sent:
                return self._source.position / self._rate
            heard = self._pushed - self._queued()
            while len(self._sent) > 1 and self._sent[1][0] <= heard:
                self._sent.popleft()
            before, begin, speed = self._sent[0]
            return min(self.length, (begin + (heard - before) * speed) / self._rate)

    def set_speed(self, speed):
        with self._lock:
            self._source.speed = float(speed)

    def play(self, at):
        self.seek(at)
        self._playing = True
        self._sdl.SDL_PauseAudioDevice(self._device, 0)

    def pause(self):
        self._playing = False
        self._sdl.SDL_PauseAudioDevice(self._device, 1)

    def seek(self, at):
        with self._lock:
            self._sdl.SDL_ClearQueuedAudio(self._device)
            self._source.seek(int(at * self._rate))
            self._sent.clear()
            self._pushed = 0
            self._finished = False

    def ended(self):
        return self._finished and self._queued() == 0

    def release(self):
        self._closed = True
        self._thread.join()
        self._sdl.SDL_CloseAudioDevice(self._device)


class MixerMedia:
    can_stretch = False

    def __init__(self, path):
        lib = _loaded_library("SDL2_mixer")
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
        self._music = lib.Mix_LoadMUS(path.encode("utf-8"))
        if not self._music:
            raise MediaError("fichier illisible")
        self._lib = lib
        self.length = lib.Mix_MusicDuration(self._music) if self._has_get_position else 0.0
        self._started = False
        self._pos = 0.0
        self._last = None  # horloge de secours (SDL_mixer < 2.6), None en pause

    def position(self):
        if self._has_get_position and self._started:
            return self._lib.Mix_GetMusicPosition(self._music)
        now = time.perf_counter()
        if self._last is not None:
            self._pos += now - self._last
            self._last = now
        return self._pos

    def set_speed(self, speed):
        pass

    def play(self, at):
        self._lib.Mix_VolumeMusic(100)
        if self._started and self._lib.Mix_PausedMusic():
            self._lib.Mix_ResumeMusic()
        else:
            self._lib.Mix_PlayMusic(self._music, 0)
        self._started = True
        self.seek(at)
        self._last = time.perf_counter()

    def pause(self):
        self.position()
        self._last = None
        if self._started:
            self._lib.Mix_PauseMusic()

    def seek(self, at):
        self._pos = at
        if self._started:
            self._lib.Mix_SetMusicPosition(at)

    def ended(self):
        if self._lib.Mix_PlayingMusic():
            return False
        self._started = False
        return True

    def release(self):
        self._lib.Mix_HaltMusic()
        self._lib.Mix_FreeMusic(self._music)
