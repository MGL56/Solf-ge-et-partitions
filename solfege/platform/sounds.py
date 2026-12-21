"""Sons courts à faible latence sur Android (SoundPool).

Sur Android, ``SoundLoader`` de Kivy passe par un ``MediaPlayer`` par son :
chaque lecture fait ``stop()`` puis ``prepare()`` (synchrone) sur le fil
principal, ce qui gèle l'interface à chaque appui, et Android limite le nombre
de ``MediaPlayer`` ouverts (une partie des notes préchargées ne joue jamais).
``SoundPool`` est fait pour ça : fichiers décodés en mémoire, ``play()`` non
bloquant, plusieurs notes peuvent se superposer comme sur un vrai piano.
"""
from kivy.logger import Logger
from kivy.utils import platform

IS_ANDROID = platform == "android"
MAX_STREAMS = 8


class SoundPoolPlayer:
    """À utiliser depuis le fil principal uniquement (appels JNI)."""

    def __init__(self):
        from jnius import autoclass  # type: ignore

        attrs_cls = autoclass("android.media.AudioAttributes")
        attrs = (autoclass("android.media.AudioAttributes$Builder")()
                 .setUsage(attrs_cls.USAGE_GAME)
                 .setContentType(attrs_cls.CONTENT_TYPE_MUSIC)
                 .build())
        self._pool = (autoclass("android.media.SoundPool$Builder")()
                      .setMaxStreams(MAX_STREAMS)
                      .setAudioAttributes(attrs)
                      .build())
        self._ids = {}  # chemin → identifiant SoundPool

    def load(self, path):
        """Chargement asynchrone (décodage en tâche de fond côté Android)."""
        if path not in self._ids:
            sound_id = self._pool.load(path, 1)
            if sound_id:
                self._ids[path] = sound_id
            else:
                Logger.warning(f"Sons: SoundPool ne peut pas charger {path}")

    def play(self, path):
        self.load(path)
        sound_id = self._ids.get(path)
        if sound_id:
            # Renvoie 0 si le son n'est pas encore décodé (seulement juste
            # après le lancement, les sons sont préchargés au début de l'exercice).
            self._pool.play(sound_id, 1.0, 1.0, 1, 0, 1.0)


def create_player():
    """Lecteur SoundPool sur Android, None ailleurs (on garde SoundLoader)."""
    if not IS_ANDROID:
        return None
    try:
        return SoundPoolPlayer()
    except Exception as exc:
        Logger.warning(f"Sons: SoundPool indisponible ({exc}), repli sur Kivy")
        return None
