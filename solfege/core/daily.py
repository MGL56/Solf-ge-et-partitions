"""Séance guidée du jour : le temps disponible réparti entre quelques étapes.

Elle a deux parties, solfège et piano, qui se lancent l'une sans l'autre. Leurs étapes sont les
prochaines du parcours (voir ``journey.py``), et des révisions quand il est terminé.

La séance est recomposée tant qu'elle n'est pas commencée, puis figée jusqu'au lendemain
(``session`` est un dictionnaire enregistré tel quel dans les réglages).
"""
from __future__ import annotations

from typing import Iterable, Optional

LESSON, NOTES, SPEED, PASSAGE = "lesson", "notes", "speed", "passage"
SOLFEGE, PIANO = "solfege", "piano"
PARTS = {SOLFEGE: (LESSON, NOTES, SPEED), PIANO: (PASSAGE,)}
# Durée totale → nombre d'étapes de solfège, puis de piano.
STEP_COUNTS = {10: (2, 1), 15: (3, 1), 20: (3, 2), 30: (4, 3)}
STEP_TITLES = {LESSON: "Leçon", NOTES: "Notes à renforcer", SPEED: "Rapidité",
               PASSAGE: "Passage à travailler"}
SHARES = {LESSON: 4, NOTES: 4, SPEED: 2, PASSAGE: 5}
DURATIONS = (10, 15, 20, 30)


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
