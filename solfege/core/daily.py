"""Séance guidée du jour : le temps prévu par le planning, réparti entre quelques étapes.

Elle a deux parties, solfège et piano, qui se lancent l'une sans l'autre. Leurs étapes sont les
prochains exercices du parcours (voir ``journey.py``), et des révisions quand il est terminé. Les
leçons de théorie sont proposées à côté : elles n'ont pas de durée et ne valident aucune étape.

Une partie est recomposée tant qu'elle n'est pas commencée, puis figée jusqu'au lendemain
(``session`` est un dictionnaire enregistré tel quel dans les réglages).
"""
from __future__ import annotations

from itertools import groupby
from typing import Iterable, Optional

from .i18n import Table

NOTES, SPEED, PASSAGE = "notes", "speed", "passage"
SOLFEGE, PIANO = "solfege", "piano"
PARTS = {SOLFEGE: (NOTES, SPEED), PIANO: (PASSAGE,)}
STEP_MINUTES = {SOLFEGE: 3.5, PIANO: 5}  # durée visée d'une étape
MAX_STEPS = {SOLFEGE: 6, PIANO: 4}
PIANO_SHARE = 0.4  # part du piano quand un seul objectif couvre les deux
STEP_TITLES = Table({NOTES: "Notes à renforcer", SPEED: "Rapidité", PASSAGE: "Passage à travailler"})
SHARES = {NOTES: 4, SPEED: 2, PASSAGE: 5}
BESIDE = -1  # à la place de l'indice d'une étape : leçon ouverte depuis la séance
LESSONS_BESIDE = 2  # leçons proposées sous les exercices


def targets(plan, piece_plan, has_pieces: bool) -> dict[str, int]:
    """Durée de chaque partie : son objectif dans le planning. Sans planning des morceaux,
    l'objectif compte aussi le temps passé au piano : il est partagé."""
    goal = plan.goal_minutes
    if piece_plan.since:
        return {SOLFEGE: goal, PIANO: piece_plan.goal_minutes}
    piano = round(goal * PIANO_SHARE) if has_pieces else 0
    return {SOLFEGE: goal - piano, PIANO: piano}


def step_count(part: str, minutes: int) -> int:
    return min(MAX_STEPS[part], max(1, round(minutes / STEP_MINUTES[part])))


def split_minutes(total: int, kinds: Iterable[str]) -> list[int]:
    """Minutes entières de chaque étape, proportionnelles à ``SHARES`` ; la somme fait ``total``."""
    kinds = list(kinds)
    weight = sum(SHARES[k] for k in kinds)
    exact = [total * SHARES[k] / weight for k in kinds]
    out = [int(v) for v in exact]
    for i in sorted(range(len(kinds)), key=lambda i: out[i] - exact[i])[:total - sum(out)]:
        out[i] += 1
    return out


def compose(minutes: int, steps: list[tuple[str, dict]]) -> list[dict]:
    """Étapes d'une partie, qui durent ``minutes`` en tout. ``steps`` : ``(étape, {"detail":
    texte, "params": {…}})``, dans l'ordre."""
    return [{"kind": k, "minutes": m, "done": False, **detail}
            for (k, detail), m in zip(steps, split_minutes(minutes, (k for k, _ in steps)))]


def started(session: dict, part: str) -> bool:
    return any(s["done"] for _, s in part_steps(session, part))


def part_steps(session: dict, part: str) -> list[tuple[int, dict]]:
    """``(index, étape)`` d'une partie de la séance."""
    return [(i, s) for i, s in enumerate(session["steps"]) if s["kind"] in PARTS[part]]


def part_minutes(session: dict, part: str) -> int:
    return sum(s["minutes"] for _, s in part_steps(session, part))


def next_step(session: dict, part: str) -> Optional[int]:
    return next((i for i, s in part_steps(session, part) if not s["done"]), None)


def piece_groups(steps: list[tuple[int, dict]]) -> list[tuple[str, list]]:
    """Passages qui se suivent, réunis par morceau puis par main, sans changer leur ordre :
    ``[(morceau, [(main, [(index, étape), …]), …]), …]``."""
    return [(piece, [(hand, list(rows)) for hand, rows in groupby(group, lambda x: x[1]["hand"])])
            for piece, group in groupby(steps, lambda x: x[1]["piece"])]
