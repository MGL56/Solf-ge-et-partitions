"""Place à laisser au clavier du téléphone, même quand Android ne donne pas sa hauteur."""
from __future__ import annotations

PORTRAIT, LANDSCAPE = 0.42, 0.6  # part de l'écran prise par un clavier, un peu large
MISSES = 3  # lectures de suite avant de croire le clavier fermé
PATIENCE = 0.6  # secondes laissées au clavier pour apparaître


def hidden_by(window_height: int, ime_bottom: int, frame_bottom: int) -> int:
    """Pixels cachés en bas d'une fenêtre qui occupe tout l'écran. ``ime_bottom`` : hauteur du clavier
    selon Android ; ``frame_bottom`` : bas de la zone qu'il dit visible. L'une des deux peut manquer."""
    below = window_height - frame_bottom if frame_bottom > 0 else 0
    if below < window_height * 0.15:  # seulement la barre de navigation
        below = 0
    return max(0, ime_bottom, below)


class KeyboardRoom:
    """Hauteur à libérer pendant qu'on écrit : celle que donne Android, sinon une estimation."""

    def __init__(self):
        self.measured = False
        self.last = 0  # plus grande hauteur vue, dans cette orientation
        self.blinks = 0  # fois où le clavier a semblé fermé alors qu'il était affiché
        self._misses = 0
        self.raw = ""  # ce qu'Android a répondu pendant la dernière saisie
        self._wide = False  # elle a été mesurée en paysage
        self._since = None  # début de l'écriture

    @property
    def writing(self) -> bool:
        return self._since is not None

    def height(self, writing: bool, hidden: int, width: int, height: int, now: float,
               nothing: bool = False) -> int:
        """``hidden`` : mesure d'Android. ``nothing`` : rien à libérer, sans doute possible."""
        if not writing:
            self._since = None
            return max(0, hidden)  # clavier resté affiché, ou en train de se fermer
        if self._since is None:
            self._since = now
        wide = width > height
        if hidden > 0:
            if self._wide != wide:  # téléphone tourné : autre clavier
                self.last = 0
            self.measured, self._wide = True, wide
        elif nothing:
            return 0
        if self.measured and self._wide == wide:
            # Android répond zéro, ou une hauteur trop basse, quand le clavier bouge ou redémarre.
            # Tant qu'on écrit, la barre ne descend donc pas sous le plus haut clavier déjà vu.
            hidden = max(hidden, self.last)
        elif now - self._since >= PATIENCE:
            hidden = int(height * (LANDSCAPE if wide else PORTRAIT))
        if hidden > 0:
            self.last = hidden
        return hidden

    def closed(self, shown: bool, hidden: int) -> bool:
        """Le clavier est-il vraiment fermé ? ``shown`` : réponse de SDL, fausse un instant quand le
        correcteur redémarre le clavier. Y croire désactivait le champ : ce qu'on tapait était perdu."""
        if shown or hidden > 0:
            if not shown and not self._misses:
                self.blinks += 1
            self._misses = 0 if shown else 1
            return False
        self._misses += 1
        return self._misses > MISSES

    def __str__(self):
        text = f"{self.last} px, {'mesuré' if self.measured else 'estimé'}" if self.last else "jamais vu"
        notes = [note for note in (self.raw, self.blinks and f"{self.blinks} fausses fermetures") if note]
        return f"{text} ({', '.join(notes)})" if notes else text
