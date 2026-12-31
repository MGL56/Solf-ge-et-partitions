"""Fabrique le son des partitions en tâche de fond (voir ``core.phone_sound``)."""
from __future__ import annotations

import os
import threading
from typing import Callable, Optional

from kivy.clock import Clock
from kivy.logger import Logger
from kivy.utils import platform

from ..core.phone_sound import Cancelled, PhoneSounds
from ..core.playback import Timeline


def _folder(data_dir: str) -> str:
    """Dossier de cache : sur Android, il n'entre pas dans la sauvegarde Google, dont la
    taille est limitée et qui doit garder les statistiques."""
    if platform == "android":
        try:
            from jnius import autoclass  # type: ignore

            activity = autoclass("org.kivy.android.PythonActivity").mActivity
            return os.path.join(activity.getCacheDir().getAbsolutePath(), "phone_audio")
        except Exception as exc:  # JavaException comprise
            Logger.warning(f"Son: dossier de cache introuvable ({exc})")
    return os.path.join(data_dir, "phone_audio")


class PhoneRenderer:
    """Une fabrication à la fois : une nouvelle demande abandonne la précédente."""

    def __init__(self, data_dir: str, piano_folder: str):
        self.sounds = PhoneSounds(_folder(data_dir), piano_folder)
        self._job = None
        self._wanted = self._on_done = None
        self._lock = threading.Lock()

    def find(self, score_id: int, version: tuple, tempo: int, pedal: bool = False) -> Optional[str]:
        return self.sounds.find(score_id, version, tempo, pedal)

    def request(self, score_id: int, version: tuple, tempo: int, timeline: Timeline,
                on_done: Callable[[Optional[str]], None], pedal: bool = False):
        """``on_done(chemin)`` est appelé sur le fil principal, avec None en cas d'échec ;
        il ne l'est pas si la demande est abandonnée."""
        self._on_done = on_done
        wanted = (score_id, version, tempo, pedal)
        if self._job is not None and wanted == self._wanted:
            return  # déjà en cours : seul le destinataire change
        self._wanted = wanted
        job = self._job = object()

        def finish(path):
            if self._job is job:
                self._job = None
                self._on_done(path)

        def run():
            try:
                with self._lock:
                    path = self.sounds.make(score_id, version, tempo, timeline,
                                            should_stop=lambda: self._job is not job, pedal=pedal)
            except Cancelled:
                return
            except Exception as exc:  # stockage plein, note illisible…
                Logger.exception(f"Son: fabrication impossible ({exc})")
                path = None
            Clock.schedule_once(lambda *_: finish(path), 0)

        threading.Thread(target=run, daemon=True).start()


_renderer: Optional[PhoneRenderer] = None


def renderer(data_dir: str, root: str) -> PhoneRenderer:
    global _renderer
    if _renderer is None:
        _renderer = PhoneRenderer(data_dir, os.path.join(root, "assets", "piano"))
    return _renderer
