"""Séance guidée du jour : le temps disponible réparti entre quelques étapes.

Elle a deux parties, solfège et piano, qui se lancent l'une sans l'autre. Leurs étapes sont les
prochaines du parcours (voir ``journey.py``), et des révisions quand il est terminé.

La séance est recomposée tant qu'elle n'est pas commencée, puis figée jusqu'au lendemain
(``session`` est un dictionnaire enregistré tel quel dans les réglages).
"""
from __future__ import annotations

from typing import Iterable, Optional

LESSON, WARMUP, NOTES, RHYTHM, PASSAGE = "lesson", "warmup", "notes", "rhythm", "passage"
SOLFEGE, PIANO = "solfege", "piano"
PARTS = {SOLFEGE: (LESSON, NOTES, RHYTHM), PIANO: (WARMUP, PASSAGE)}
# Durée totale → nombre d'étapes de solfège, puis de piano.
STEP_COUNTS = {10: (2, 1), 15: (2, 2), 20: (3, 2), 30: (4, 2)}
STEP_TITLES = {LESSON: "Leçon", WARMUP: "Échauffement", NOTES: "Notes à renforcer", RHYTHM: "Rythme",
               PASSAGE: "Passage à travailler"}
SHARES = {LESSON: 4, WARMUP: 3, NOTES: 4, RHYTHM: 3, PASSAGE: 5}
DURATIONS = (10, 15, 20, 30)
RHYTHM_PROMOTION = 0.9  # précision à tenir sur deux séances pour monter de niveau


def split_minutes(total: int, kinds: Iterable[str]) -> list[int]:
    """Minutes entières de chaque étape, proportionnelles à ``SHARES`` ; la somme fait ``total``."""
    kinds = list(kinds)
    weight = sum(SHARES[k] for k in kinds)
    exact = [total * SHARES[k] / weight for k in kinds]
    out = [int(v) for v in exact]
    for i in sorted(range(len(kinds)), key=lambda i: out[i] - exact[i])[:total - sum(out)]:
        out[i] += 1
    return out


def compose(day: str, total: int, steps: list[tuple[str, dict]]) -> dict:
    """``steps`` : ``(étape, {"detail": texte, "params": {…}})``, dans l'ordre de la séance.
    Une étape absente (aucun morceau dans le carnet) laisse son temps aux autres."""
    minutes = split_minutes(total, (k for k, _ in steps))
    return {"day": day, "total": total,
            "steps": [{"kind": k, "minutes": m, "done": False, **detail}
                      for (k, detail), m in zip(steps, minutes)]}


def started(session: Optional[dict]) -> bool:
    return bool(session) and any(s["done"] for s in session["steps"])


def part_steps(session: dict, part: str) -> list[tuple[int, dict]]:
    """``(index, étape)`` d'une partie de la séance."""
    return [(i, s) for i, s in enumerate(session["steps"]) if s["kind"] in PARTS[part]]


def part_minutes(session: dict, part: str) -> int:
    return sum(s["minutes"] for _, s in part_steps(session, part))


def next_step(session: dict, part: str) -> Optional[int]:
    return next((i for i, s in part_steps(session, part) if not s["done"]), None)


def rhythm_measures(minutes: int, bpm: int) -> int:
    """Nombre de mesures à 4/4 pour tenir ``minutes`` : chacune a son compte à rebours (3 temps)."""
    return max(4, round(minutes * bpm / 7))


def rhythm_level(level: int, results: list[tuple[int, float]], highest: int = 3) -> int:
    """``results`` : ``(niveau, précision)`` des séances de rythme, la plus récente d'abord."""
    last = [acc for lvl, acc in results if lvl == level][:2]
    if len(last) == 2 and min(last) >= RHYTHM_PROMOTION:
        return min(highest, level + 1)
    return level
