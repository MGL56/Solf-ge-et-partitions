"""Champ de texte libre, avec la correction et les suggestions du clavier d'Android."""
from kivy.clock import Clock
from kivy.uix.textinput import TextInput

from ..core.correction import ENABLED, split
from ..platform import keyboard

_UNSET = object()  # clavier fermé, ou qui ne connaît plus le texte
_PAUSE = 0.6  # secondes sans frappe avant de corriger à nouveau, après une sélection


class TextField(TextInput):
    """Pour les phrases et les titres. Une clé, une adresse ou un jeton restent des ``TextInput``."""

    def __init__(self, **kw):
        self._tail = _UNSET  # texte après le curseur, connu du clavier ; None : sans correction
        self._match = Clock.create_trigger(self._match_keyboard)
        self._resume = Clock.create_trigger(lambda _dt: self._match_keyboard(paused=True), _PAUSE)
        super().__init__(**kw)
        if ENABLED:
            self.bind(focus=self._restart_on_focus, text=self._match, cursor=self._match,
                      selection_text=self._match)

    def _restart_on_focus(self, _field, focused):
        # Ne pas l'appeler _on_focus : c'est la méthode de Kivy qui ouvre le clavier.
        self._tail = _UNSET
        if focused:
            self._match()

    def _match_keyboard(self, *_, paused=False):
        self._resume.cancel()
        if not self.focus:
            return
        parts = split(self.text, self.cursor_index(), bool(self.selection_text))
        before, tail = parts or (None, None)
        if self._tail is None and before and not paused:
            self._resume()  # une lettre tapée pendant le redémarrage manquerait au clavier
        elif tail != self._tail:
            self._tail = tail
            keyboard.set_correction(before)

    def insert_text(self, substring, from_undo=False):
        """La touche Entrée n'écrit rien dans la copie du clavier : on lui redonne le texte."""
        super().insert_text(substring, from_undo)
        if ENABLED and substring == "\n":
            self._tail = _UNSET
            self._match()

    def paste(self):
        """Le clavier ne voit pas ce texte-là : on le lui redonne."""
        super().paste()
        if ENABLED:
            self._tail = _UNSET
            self._match()
