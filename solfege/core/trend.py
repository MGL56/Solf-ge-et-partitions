"""Évolution d'un résultat d'un exercice à l'autre, pour les petites courbes des résultats.

Seuls des exercices comparables sont mis bout à bout : même type, mêmes clés et, au chrono ou au
rythme, même longueur. Un exercice arrêté en route n'a pas de sens à côté des autres : il est laissé
de côté.
"""
from __future__ import annotations

from typing import Iterable, Optional

from .exercise import NOTES, READ, SCROLL, TIMED, SessionSummary

RHYTHM = "rhythm"
POINTS = 10  # exercices montrés au plus, celui qui vient de finir compris
STEADY = 0.05  # écart avec l'habitude, en part de celle-ci, en dessous duquel rien n'a changé
UP, DOWN = 1, -1  # sens dans lequel un résultat s'améliore (0 : ni bien ni mal)


def _family(mode: str, config: dict) -> tuple:
    return (mode, config.get("task", READ), config.get("content", NOTES),
            tuple(config.get("clefs", ())), bool(config.get("melodic")),
            config.get("duration_s") if mode in (TIMED, SCROLL) else None,
            config.get("measures") if mode == RHYTHM else None)


def comparable(sessions: Iterable[dict], summary: SessionSummary) -> list[dict]:
    """Derniers exercices du même type que ``summary``, dans l'ordre, lui compris (``sessions`` :
    voir ``Storage.sessions_of``, une fois la séance enregistrée). Vide s'il a été arrêté."""
    if summary.end_reason == "quit":
        return []
    family = _family(summary.mode, summary.config)
    return [s for s in sessions if s["end_reason"] != "quit" and s["answered"]
            and _family(s["mode"], s["config"]) == family][-POINTS:]


def verdict(values: list[Optional[float]], better: int) -> int:
    """Le dernier résultat face à la moyenne des précédents : 1 mieux, -1 moins bien, 0 pareil."""
    known = [v for v in values if v is not None]
    if not better or len(known) < 2 or values[-1] is None:
        return 0
    usual = sum(known[:-1]) / (len(known) - 1)
    change = known[-1] - usual
    if abs(change) <= STEADY * abs(usual):
        return 0
    return better if change > 0 else -better


def heights(values: list[float]) -> list[float]:
    """Hauteur de chaque point, de 0 à 1. Une petite variation reste petite : l'échelle couvre au
    moins un cinquième de la plus grande valeur, et une suite constante passe au milieu."""
    lo, hi = min(values), max(values)
    span = max(hi - lo, 0.2 * abs(hi)) or 1
    return [0.5 + (v - (lo + hi) / 2) / span for v in values]
