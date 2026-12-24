"""Séance guidée du jour : le temps disponible réparti entre quatre étapes.

La séance est recomposée tant qu'elle n'est pas commencée, puis figée jusqu'au lendemain
(``session`` est un dictionnaire enregistré tel quel dans les réglages).
"""
from __future__ import annotations

from typing import Iterable, Optional

WARMUP, NOTES, RHYTHM, PASSAGE = "warmup", "notes", "rhythm", "passage"
STEP_TITLES = {WARMUP: "Échauffement", NOTES: "Notes à renforcer", RHYTHM: "Rythme",
               PASSAGE: "Passage à travailler"}
SHARES = {WARMUP: 3, NOTES: 4, RHYTHM: 3, PASSAGE: 5}
DURATIONS = (10, 15, 20, 30)
RHYTHM_PROMOTION = 0.9  # précision à tenir sur deux séances pour monter de niveau


def split_minutes(total: int, kinds: Iterable[str]) -> dict[str, int]:
    """Minutes entières par étape, proportionnelles à ``SHARES`` ; la somme fait ``total``."""
    kinds = list(kinds)
    weight = sum(SHARES[k] for k in kinds)
    exact = {k: total * SHARES[k] / weight for k in kinds}
    out = {k: int(v) for k, v in exact.items()}
    for k in sorted(kinds, key=lambda k: out[k] - exact[k])[:total - sum(out.values())]:
        out[k] += 1
    return out


def compose(day: str, total: int, details: dict[str, dict]) -> dict:
    """``details`` : étape → ``{"detail": texte, "params": {…}}``, dans l'ordre de la séance.
    Une étape absente (aucun morceau dans le carnet) laisse son temps aux autres."""
    minutes = split_minutes(total, details)
    return {"day": day, "total": total,
            "steps": [{"kind": k, "minutes": minutes[k], "done": False, **details[k]}
                      for k in details]}


def started(session: Optional[dict]) -> bool:
    return bool(session) and any(s["done"] for s in session["steps"])


def next_step(session: dict) -> Optional[int]:
    return next((i for i, s in enumerate(session["steps"]) if not s["done"]), None)


def rhythm_measures(minutes: int, bpm: int) -> int:
    """Nombre de mesures à 4/4 pour tenir ``minutes`` : chacune a son compte à rebours (3 temps)."""
    return max(4, round(minutes * bpm / 7))


def rhythm_level(level: int, results: list[tuple[int, float]], highest: int = 3) -> int:
    """``results`` : ``(niveau, précision)`` des séances de rythme, la plus récente d'abord."""
    last = [acc for lvl, acc in results if lvl == level][:2]
    if len(last) == 2 and min(last) >= RHYTHM_PROMOTION:
        return min(highest, level + 1)
    return level
