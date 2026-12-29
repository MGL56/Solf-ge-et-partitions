"""Pratique au piano (gammes, passages) : auto-évaluation, révision espacée, minuteur.

L'appli n'écoute pas le piano : on dit soi-même comment ça s'est passé, et cette réponse
fixe la date de la prochaine révision.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

from .i18n import Table, tr, trn

HARD, GOOD, EASY = 0, 1, 2
RATING_TITLES = Table({HARD: "Difficile", GOOD: "Réussi", EASY: "Facile"})
MAX_INTERVAL = 60  # jours

# Séances enregistrées pour le temps de pratique (objectif du jour, statistiques).
SCALE, PIECE = "scale", "piece"
PRACTICE_MODES = (SCALE, PIECE)


def next_interval(previous: int, rating: int) -> int:
    """Jours avant la prochaine révision ; ``previous`` = intervalle précédent (0 au début)."""
    if rating == HARD:
        return 1
    if rating == GOOD:
        return min(MAX_INTERVAL, max(2, previous * 2))
    return min(MAX_INTERVAL, max(4, previous * 3))


def due_date(today: date, interval: int) -> str:
    return (today + timedelta(days=interval)).isoformat()


def due_text(due: Optional[str], today: date) -> str:
    if not due:
        return tr("jamais travaillé")
    days = (date.fromisoformat(due) - today).days
    if days < 0:
        return trn("à revoir depuis {n} jour", "à revoir depuis {n} jours", -days)
    if days == 0:
        return tr("à revoir aujourd'hui")
    if days == 1:
        return tr("à revoir demain")
    return tr("à revoir dans {n} jours", n=days)


class PracticeTimer:
    """Temps passé, pauses exclues. Le temps est injecté (``now`` en secondes)."""

    def __init__(self):
        self._done = 0.0
        self._since: Optional[float] = None

    @property
    def running(self) -> bool:
        return self._since is not None

    def start(self, now: float):
        if self._since is None:
            self._since = now

    def pause(self, now: float):
        if self._since is not None:
            self._done += now - self._since
            self._since = None

    def elapsed(self, now: float) -> float:
        return self._done + (now - self._since if self._since is not None else 0.0)
