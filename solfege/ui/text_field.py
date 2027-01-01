"""Champ de texte libre, avec la correction et les suggestions du clavier d'Android."""
from kivy.clock import Clock
from kivy.uix.textinput import TextInput

from ..core.correction import can_correct
from ..platform import keyboard


class TextField(TextInput):
    """Pour les phrases et les titres. Une clé, une adresse ou un jeton restent des ``TextInput``."""

    def __init__(self, **kw):
        self._correcting = None  # None : clavier fermé, ou pas encore réglé
        self._match = Clock.create_trigger(self._match_keyboard)
        super().__init__(**kw)
        self.bind(focus=self._restart_on_focus, text=self._match, cursor=self._match,
                  selection_text=self._match)

    def _restart_on_focus(self, _field, focused):
        # Ne pas l'appeler _on_focus : c'est la méthode de Kivy qui ouvre le clavier.
        self._correcting = None
        if focused:
            self._match()

    def _match_keyboard(self, *_):
        if not self.focus:
            return
        on = can_correct(bool(self._correcting), len(self.text), self.cursor_index(),
                         bool(self.selection_text))
        if on != self._correcting:
            self._correcting = on
            keyboard.set_correction(on, self.multiline)

    def paste(self):
        """Le clavier ne voit pas ce texte-là : il ne peut plus corriger."""
        super().paste()
        if self._correcting and self.text:
            self._correcting = False
            keyboard.set_correction(False)
