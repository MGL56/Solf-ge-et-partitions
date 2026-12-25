"""Niveau en solfège et niveau au piano.

Un niveau est une courte liste d'objectifs, tous mesurés sur ce que l'appli enregistre déjà :
leçons acquises, notes maîtrisées, passages et morceaux joués au tempo. On passe
au niveau suivant quand tous ses objectifs sont atteints. L'oreille
(trop difficile pour un débutant), les gammes et la lecture rythmique restent des exercices libres,
hors du parcours. Rien n'est verrouillé : le niveau dit
où on en est et quoi faire ensuite.

Un objectif atteint le reste (réglage ``levels``), même si la maîtrise baisse ou si le morceau
est supprimé ensuite : on ne recule pas.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property
from typing import Callable, Iterable, Optional

from . import theory
from .exercise import READ, WRITE
from .library import PIECE as CATALOGUE_PIECE
from .mastery import note_mastery
from .notes import BASS, TREBLE
from .path import (
    TRACKS_BY_OCTAVES, all_notes, is_mastered, level_notes, progress_key, track_for,
)
from .pieces import BOTH, Notebook, progress
from .practice import GOOD

SOLFEGE, PIANO = "solfege", "piano"
SUBJECT_TITLES = {SOLFEGE: "Solfège", PIANO: "Piano"}
TITLES = ("Découverte", "Premiers pas", "Débutant", "Intermédiaire", "Avancé")

# Ce que travaille un objectif.
LESSON, NOTES, PASSAGE, PIECE = "lesson", "notes", "passage", "piece"

DONE_KEY, SEEN_KEY = "levels", "levels_seen"  # objectifs atteints ; niveaux déjà annoncés
IMPORTED_LEVEL = 1  # difficulté inconnue : compte seulement comme un morceau facile


class Facts:
    """Ce que la personne a déjà réussi. Chaque information n'est lue que si on s'en sert."""

    def __init__(self, storage, catalogue: Iterable[dict] = ()):
        self.storage = storage
        self.catalogue = {CATALOGUE_PIECE + p["id"]: p["level"] for p in catalogue}
        self._notes: dict[str, set] = {}

    @cached_property
    def lessons(self) -> set[str]:
        return theory.Progress(self.storage).acquired()

    def notes(self, task: str) -> set[tuple]:
        """Notes maîtrisées maintenant, ou acquises dans « Apprendre les notes »."""
        if task not in self._notes:
            mastery = note_mastery(self.storage.answer_rows(task=task))
            known = {k for k, m in mastery.items() if is_mastered(m)}
            for octaves in TRACKS_BY_OCTAVES:
                saved = self.storage.get(progress_key(task, octaves), {})
                for key, unlocked in saved.items():
                    if unlocked:
                        known.update(level_notes(track_for(key, octaves), unlocked - 1))
            self._notes[task] = known
        return self._notes[task]

    @cached_property
    def passages(self) -> int:
        """Séances sur un passage jugées au moins « réussies »."""
        return self.storage.db.execute("SELECT COUNT(*) FROM piece_log WHERE rating >= ?",
                                       (GOOD,)).fetchone()[0]

    @cached_property
    def together(self) -> int:
        """Même compte, mains ensemble seulement."""
        return self.storage.db.execute(
            "SELECT COUNT(*) FROM piece_log WHERE rating >= ? AND hand = ?",
            (GOOD, BOTH)).fetchone()[0]

    @cached_property
    def pieces(self) -> list[tuple[int, float, int]]:
        """``(difficulté, avancement, partition)`` de chaque morceau du carnet. Un morceau est su
        quand il est au tempo mains ensemble, même sans avoir travaillé les mains séparées."""
        book = Notebook(self.storage)
        origins = {r["id"]: r["origin"] for r in self.storage.db.execute(
            "SELECT id, origin FROM scores")}
        out = []
        for piece in book.pieces():
            tracks = book.tracks(piece["score_id"])
            together = [t for t in tracks if t["hand"] == BOTH]
            target = piece["target_bpm"]
            out.append((self.catalogue.get(origins[piece["score_id"]], IMPORTED_LEVEL),
                        max(progress(tracks, target), progress(together, target)),
                        piece["score_id"]))
        return out

    def best_share(self, level: int) -> float:
        """Avancement du morceau le plus avancé, de difficulté ``level`` ou plus."""
        return max((share for lv, share, _ in self.pieces if lv >= level), default=0.0)

    def piece_to_play(self, level: int) -> Optional[int]:
        """Morceau commencé le plus avancé, sans ceux qui sont déjà sus."""
        return max(((share, score_id) for lv, share, score_id in self.pieces
                    if lv >= level and share < 1), default=(0.0, None))[1]


@dataclass(frozen=True)
class Goal:
    id: str  # enregistré : ne pas changer
    title: str
    hint: str
    total: int
    count: Callable[[Facts], float]  # atteint quand le résultat vaut ``total``
    unit: str = ""  # singulier ; vide : l'avancement s'affiche en pourcentage
    # Ce qu'il faut travailler (voir ``journey.py``), selon ``kind``.
    kind: str = ""
    task: str = READ  # notes
    clefs: tuple[str, ...] = ()  # notes
    octaves: int = 1  # notes
    level: int = 0  # leçons : chapitre ; morceau : difficulté


def _lessons(index: int) -> Goal:
    chapter = theory.CHAPTERS[index]
    ids = {lesson.id for lesson in chapter.lessons}
    return Goal(f"theory{index + 1}", f"Théorie : {chapter.title[0].lower()}{chapter.title[1:]}",
                "Les leçons du chapitre, avec leurs questions.", len(ids),
                lambda f: len(ids & f.lessons), "leçon", LESSON, level=index)


def _notes(goal_id: str, title: str, hint: str, notes: Iterable[tuple], octaves: int,
           clefs: tuple[str, ...], task: str = READ) -> Goal:
    notes = frozenset(notes)
    return Goal(goal_id, title, hint, len(notes), lambda f: len(notes & f.notes(task)), "note",
                NOTES, task=task, clefs=clefs, octaves=octaves)


CLEF_TITLES = {TREBLE: "clé de sol", BASS: "clé de fa"}


def _landmarks(clef: str) -> Goal:
    return _notes(f"landmarks_{clef}", f"Les notes repères en {CLEF_TITLES[clef]}",
                  "Justes et sans hésiter.", level_notes(track_for(clef, 1), 0), 1, (clef,))


def _reading(clef: str, octaves: int, title: str, hint: str) -> Goal:
    return _notes(f"read{octaves}_{clef}", f"{title} en {CLEF_TITLES[clef]}", hint,
                  all_notes(track_for(clef, octaves)), octaves, (clef,))


def _piece(level: int, title: str, hint: str) -> Goal:
    return Goal(f"piece{level}", title, hint, 1, lambda f: f.best_share(level),
                kind=PIECE, level=level)


def _pieces(level: int, total: int, title: str, hint: str) -> Goal:
    return Goal(f"pieces{level}x{total}", title, hint, total,
                lambda f: sum(lv >= level and share >= 1 for lv, share, _ in f.pieces), "morceau",
                PIECE, level=level)


# Objectifs de chaque niveau, dans l'ordre de ``TITLES``. Les morceaux du niveau 2 au piano sont
# les plus faciles de la bibliothèque, et ainsi de suite : mêmes noms que dans ``catalogue.LEVELS``.
GOALS: dict[str, tuple[tuple[Goal, ...], ...]] = {
    SOLFEGE: (
        (_lessons(0), _landmarks(TREBLE), _landmarks(BASS)),
        (_lessons(1),
         _reading(TREBLE, 1, "Toute la portée", "Les lignes et les interlignes, sans hésiter."),
         _reading(BASS, 1, "Toute la portée", "Les lignes et les interlignes, sans hésiter.")),
        (_lessons(2),
         _reading(TREBLE, 2, "Deux octaves", "Avec le do central et une ligne supplémentaire."),
         _reading(BASS, 2, "Deux octaves", "Avec le do central et une ligne supplémentaire.")),
        (_lessons(3),
         _notes("write", "Écrire les notes sur la portée",
                "En clé de sol et en clé de fa, sans hésiter.",
                all_notes(track_for(TREBLE, 1)) + all_notes(track_for(BASS, 1)), 1,
                (TREBLE, BASS), WRITE)),
        (_lessons(4),
         _reading(TREBLE, 3, "Trois octaves", "Jusqu'à trois lignes supplémentaires."),
         _reading(BASS, 3, "Trois octaves", "Jusqu'à trois lignes supplémentaires.")),
    ),
    PIANO: (
        (Goal("passage", "Réussir un premier passage", "Quelques mesures, une main à la fois.",
              1, lambda f: f.passages, "passage", PASSAGE, level=1),
         Goal("together", "Un passage mains ensemble", "À tempo lent pour commencer.",
              1, lambda f: f.together, "passage", PASSAGE, level=1)),
        (_piece(1, "Un morceau facile en entier",
                "Au tempo, « Premiers pas » ou une partition importée."),),
        (_piece(2, "Un morceau « Débutant » en entier", "Au tempo, mains ensemble."),
         _pieces(1, 3, "Trois morceaux à votre répertoire", "Au tempo, de n'importe quel niveau.")),
        (_piece(3, "Un morceau « Intermédiaire » en entier", "Au tempo, mains ensemble."),
         _pieces(2, 2, "Deux morceaux « Débutant »", "Ou plus difficiles, au tempo.")),
        (_piece(4, "Un morceau « Avancé » en entier", "Au tempo, mains ensemble."),
         _pieces(3, 2, "Deux morceaux « Intermédiaire »", "Ou plus difficiles, au tempo.")),
    ),
}


BY_ID = {goal.id: goal for levels in GOALS.values() for goals in levels for goal in goals}
SUBJECT_OF = {goal.id: subject for subject, levels in GOALS.items()
              for goals in levels for goal in goals}


@dataclass(frozen=True)
class GoalState:
    goal: Goal
    count: float
    done: bool
    score_id: Optional[int] = None  # morceau à travailler pour cet objectif

    @property
    def share(self) -> float:
        return 1.0 if self.done else min(1.0, self.count / self.goal.total)

    @property
    def text(self) -> str:
        """Avancement en toutes lettres : « 3 notes sur 9 », « 45 % »."""
        if not self.goal.unit:
            return f"{int(self.share * 100)} %"
        n = self.goal.total if self.done else int(self.count)
        return f"{n} {self.goal.unit}{'s' if n > 1 else ''} sur {self.goal.total}"


@dataclass(frozen=True)
class SubjectState:
    subject: str
    levels: tuple[tuple[GoalState, ...], ...]

    @property
    def passed(self) -> int:
        """Niveaux terminés, à la suite depuis le premier."""
        return next((i for i, goals in enumerate(self.levels) if not all(g.done for g in goals)),
                    len(self.levels))

    @property
    def completed(self) -> bool:
        return self.passed == len(self.levels)

    @property
    def index(self) -> int:
        """Niveau en cours (à partir de 0) ; le dernier quand tout est terminé."""
        return min(self.passed, len(self.levels) - 1)

    @property
    def number(self) -> int:
        return self.index + 1

    @property
    def title(self) -> str:
        return TITLES[self.index]

    @property
    def goals(self) -> tuple[GoalState, ...]:
        return self.levels[self.index]

    @property
    def share(self) -> float:
        """Avancement dans le niveau en cours."""
        return sum(g.share for g in self.goals) / len(self.goals)


def evaluate(storage, catalogue: Iterable[dict] = ()) -> dict[str, SubjectState]:
    """Niveau dans chaque matière. Enregistre les objectifs qui viennent d'être atteints."""
    facts = Facts(storage, catalogue)
    saved = storage.get(DONE_KEY, [])
    known, gained = set(saved), []

    def state(goal: Goal) -> GoalState:
        count = goal.count(facts)
        if goal.id not in known and count >= goal.total:
            gained.append(goal.id)
        score_id = facts.piece_to_play(goal.level) if goal.kind in (PASSAGE, PIECE) else None
        return GoalState(goal, count, goal.id in known or count >= goal.total, score_id)

    out = {subject: SubjectState(subject, tuple(tuple(map(state, goals)) for goals in levels))
           for subject, levels in GOALS.items()}
    if gained:
        storage.set(DONE_KEY, saved + gained)
    return out


def take_news(storage, states: dict[str, SubjectState]) -> list[SubjectState]:
    """Matières où un niveau vient d'être passé, à annoncer une seule fois. À la première
    utilisation, le niveau de départ est noté sans être annoncé."""
    seen = storage.get(SEEN_KEY)
    now = {subject: s.passed for subject, s in states.items()}
    if now != seen:
        storage.set(SEEN_KEY, now)
    return [] if seen is None else [s for k, s in states.items() if s.passed > seen.get(k, 0)]
