"""Après un appui sur « tourner l'écran » : quand rendre la main à la rotation automatique ?

L'orientation demandée est imposée tant que le téléphone n'a pas été tourné dans ce sens. Dès
qu'il l'est, l'écran peut de nouveau suivre le téléphone sans rebasculer aussitôt.
"""
from typing import Optional

MIN_TILT = 5.0  # m/s² dans le plan de l'écran : en dessous, le téléphone est posé à plat
DOMINANCE = 2.0  # rapport entre les axes : loin de la diagonale, le sens ne fait pas de doute
HOLD = 0.6  # secondes dans le bon sens, le temps qu'Android s'en aperçoive aussi


def held_landscape(x: float, y: float, natural_landscape: bool = False) -> Optional[bool]:
    """Sens dans lequel l'appareil est tenu, d'après l'accéléromètre ; ``None`` si indécis.

    ``natural_landscape`` : appareil dont la position normale est le paysage (tablettes).
    """
    ax, ay = abs(x), abs(y)
    if max(ax, ay) < MIN_TILT or max(ax, ay) < DOMINANCE * min(ax, ay):
        return None
    return (ax > ay) != natural_landscape


class TurnWatcher:
    """Surveille que l'appareil soit tenu dans le sens demandé pendant ``HOLD`` secondes."""

    def __init__(self, landscape: bool, natural_landscape: bool = False):
        self.landscape = landscape
        self.natural_landscape = natural_landscape
        self._since = None

    def feed(self, x: float, y: float, now: float) -> bool:
        """Ajoute une mesure ; vrai quand la rotation automatique peut reprendre."""
        if held_landscape(x, y, self.natural_landscape) != self.landscape:
            self._since = None
            return False
        if self._since is None:
            self._since = now
        return now - self._since >= HOLD
