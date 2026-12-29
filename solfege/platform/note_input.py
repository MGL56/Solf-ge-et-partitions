"""Répondre en jouant sur un vrai instrument : clavier MIDI ou micro (Android).

``NoteInput.poll()`` renvoie les notes jouées depuis le dernier appel (numéros MIDI).
Côté Java : ``MidiInput`` (clavier USB ou Bluetooth) et ``MicInput`` (détection de hauteur
YIN). Sur ordinateur, rien n'est disponible : on répond à l'écran.
"""
from __future__ import annotations

from typing import Callable, Optional

from kivy.clock import Clock
from kivy.logger import Logger
from kivy.utils import platform

from ..core.i18n import Table, tr

IS_ANDROID = platform == "android"
SCREEN, MIDI, MIC = "screen", "midi", "mic"
SOURCES = Table({SCREEN: "Écran", MIDI: "Clavier MIDI", MIC: "Micro"})
PACKAGE = "org.solfege.pianonotes"


def _activity():
    from jnius import autoclass  # type: ignore

    return autoclass("org.kivy.android.PythonActivity").mActivity


def midi_to_key(midi: int) -> tuple[int, int]:
    """Numéro MIDI → touche ``(degré de la blanche, 0)`` ou noire ``(degré dessous, 1)``."""
    letters = {0: (0, 0), 1: (0, 1), 2: (1, 0), 3: (1, 1), 4: (2, 0), 5: (3, 0), 6: (3, 1),
               7: (4, 0), 8: (4, 1), 9: (5, 0), 10: (5, 1), 11: (6, 0)}
    letter, alter = letters[midi % 12]
    return (midi // 12 - 1) * 7 + letter, alter


class NoteInput:
    def __init__(self):
        self.source = SCREEN
        self._java = None
        self._mic_on = False  # micro réellement ouvert (permission accordée)
        self._suspended = False
        self._wanted: Optional[list[int]] = None  # notes guettées au micro (None : toutes)

    @property
    def available(self) -> bool:
        return IS_ANDROID

    def start(self, source: str, on_status: Optional[Callable[[str], None]] = None):
        """Démarre la source ; ``on_status`` reçoit un message à afficher (ou "")."""
        self.stop()
        self.source = source
        say = on_status or (lambda _msg: None)
        if source == SCREEN:
            return
        if not IS_ANDROID:
            say(tr("Clavier MIDI et micro : sur le téléphone seulement."))
            self.source = SCREEN
            return
        try:
            from jnius import autoclass  # type: ignore

            if source == MIDI:
                self._java = autoclass(f"{PACKAGE}.MidiInput")
                activity = _activity()
                if not self._java.available(activity):
                    say(tr("Ce téléphone ne gère pas le MIDI."))
                    self.source, self._java = SCREEN, None
                    return
                self._java.start(activity)
                Clock.schedule_once(lambda *_: say(self.status()), 1.0)
            else:
                self._java = autoclass(f"{PACKAGE}.MicInput")
                self._with_mic_permission(lambda ok: self._start_mic(ok, say))
        except Exception as exc:  # pyjnius, classe absente…
            Logger.warning(f"Entrée {source} : {exc}")
            say(tr("Entrée indisponible."))
            self.source, self._java = SCREEN, None

    def _with_mic_permission(self, then: Callable[[bool], None]):
        from android.permissions import Permission, check_permission, request_permissions  # type: ignore

        if check_permission(Permission.RECORD_AUDIO):
            then(True)
            return

        def done(_perms, grants):
            Clock.schedule_once(lambda *_: then(bool(grants and grants[0])), 0)

        request_permissions([Permission.RECORD_AUDIO], done)

    def request_mic_permission(self, on_answer: Callable[[bool, str], None]):
        """Demande l'accès au micro (au moment du choix, pas en plein exercice).
        ``on_answer`` reçoit la réponse et le message à afficher."""
        if not IS_ANDROID:
            on_answer(False, tr("Micro : sur le téléphone seulement."))
            return
        self._with_mic_permission(lambda ok: on_answer(
            ok, tr("Micro autorisé : jouez sur votre piano près du téléphone.") if ok else
            tr("Micro refusé : autorisez-le dans les réglages d'Android.")))

    def _start_mic(self, granted: bool, say):
        if self.source != MIC or self._java is None:
            return
        if not granted:
            say(tr("Micro refusé : autorisez-le dans les réglages d'Android."))
            self.source, self._java = SCREEN, None
            return
        self._open_mic()
        if self._mic_on:
            say(tr("Micro : jouez la note sur votre piano."))
        else:
            say(tr("Micro indisponible."))
            self.source, self._java = SCREEN, None

    def _open_mic(self):
        self._mic_on = self._java.start()
        if self._mic_on and self._wanted is not None:  # l'ouverture du micro les oublie
            self._java.listenFor(self._wanted)

    def status(self) -> str:
        if self.source == MIDI and self._java is not None:
            name = self._java.deviceName()
            return tr("Clavier MIDI : {name}", name=name) if name else tr("Branchez un clavier MIDI (USB).")
        if self.source == MIC and self._java is not None:
            return tr("Micro : jouez la note sur votre piano.")
        return ""

    def poll(self) -> list[int]:
        if self._java is None:
            return []
        notes = []
        for _ in range(16):
            n = self._java.poll()
            if n < 0:
                break
            notes.append(n)
        return notes

    def poll_timed(self) -> list[tuple[int, float]]:
        """Comme ``poll``, avec l'instant de chaque attaque (horloge ``time.monotonic``)."""
        out = []
        while self._java is not None and len(out) < 32:
            n = self._java.poll()
            if n < 0:
                break
            # System.nanoTime et time.monotonic lisent la même horloge sur Android.
            out.append((n, self._java.pollTime() / 1e9))
        return out

    def listen_for(self, notes: list[int]):
        """Micro : notes à guetter (accords compris), les autres ne sont plus signalées. Sans
        effet en MIDI, où toutes les notes arrivent."""
        self._wanted = list(notes)
        if self._mic_on:
            self._java.listenFor(self._wanted)

    def stop(self):
        if self._java is not None:
            try:
                self._java.stop()
            except Exception as exc:  # appareil déjà parti
                Logger.warning(f"Entrée : arrêt ({exc})")
        self._java = self._wanted = None
        self._mic_on = self._suspended = False
        self.source = SCREEN

    def suspend(self):
        """Appli en arrière-plan : le micro est coupé (rien à faire en MIDI)."""
        if self._mic_on:
            self._java.stop()
            self._mic_on, self._suspended = False, True

    def resume(self):
        if self._suspended:
            self._suspended = False
            self._open_mic()

    def level(self) -> float:
        """Niveau sonore entendu par le micro, de 0 à 1."""
        return self._java.level() if self._mic_on else 0.0
