"""Séance guidée du jour : le temps disponible réparti entre quelques étapes.

Un débutant commence par une leçon de théorie et le parcours par notes repères ; le rythme et
les gammes s'ajoutent quand les leçons correspondantes sont acquises (``beginner_steps``).

La séance est recomposée tant qu'elle n'est pas commencée, puis figée jusqu'au lendemain
(``session`` est un dictionnaire enregistré tel quel dans les réglages).
"""
from __future__ import annotations

from typing import Collection, Iterable, Optional

LESSON, WARMUP, NOTES, RHYTHM, PASSAGE = "lesson", "warmup", "notes", "rhythm", "passage"
BEGINNER, READER = "beginner", "reader"  # la personne débute, ou lit déjà les notes
STEP_TITLES = {LESSON: "Leçon", WARMUP: "Échauffement", NOTES: "Notes à renforcer", RHYTHM: "Rythme",
               PASSAGE: "Passage à travailler"}
SHARES = {LESSON: 4, WARMUP: 3, NOTES: 4, RHYTHM: 3, PASSAGE: 5}
DURATIONS = (10, 15, 20, 30)
RHYTHM_PROMOTION = 0.9  # précision à tenir sur deux séances pour monter de niveau


RHYTHM_LESSON, SCALE_LESSON = "values", "major"  # leçons à acquérir avant l'étape
SHORT, LONG = 10, 20  # minutes : trop peu pour cinq étapes ; assez pour deux leçons et deux exercices


def beginner_steps(total: int, lessons: int, acquired: Collection[str], rhythm: bool = False,
                   scales: bool = False) -> list[str]:
    """Étapes d'un débutant, dans l'ordre, sans le passage. ``lessons`` : leçons qu'il reste à
    apprendre ; ``rhythm`` et ``scales`` : déjà pratiqués, donc gardés sans attendre la leçon."""
    rhythm = rhythm or RHYTHM_LESSON in acquired
    scales = scales or SCALE_LESSON in acquired
    if not rhythm and not scales and lessons >= 2:
        # Tout début : peu d'exercices possibles, donc deux leçons plutôt que de longues
        # minutes sur les trois mêmes notes.
        if total >= LONG:
            return [LESSON, NOTES, LESSON, NOTES]
        if total > SHORT:
            return [LESSON, LESSON, NOTES]
    steps = [LESSON] if lessons else []
    if scales and not (lessons and total <= SHORT):
        steps.append(WARMUP)
    steps.append(NOTES)
    if rhythm:
        steps.append(RHYTHM)
    return steps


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
