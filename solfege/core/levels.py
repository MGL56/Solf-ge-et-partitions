"""Niveau en solfège et niveau au piano.

Un niveau est une courte liste d'objectifs, tous mesurés sur ce que l'appli enregistre déjà :
leçons acquises, notes maîtrisées, rythmes réussis, gammes et morceaux joués au tempo. On passe
au niveau suivant quand tous ses objectifs sont atteints. L'oreille n'en fait pas partie : c'est
trop difficile pour un débutant. Rien n'est verrouillé : le niveau dit
où on en est et quoi faire ensuite.

Un objectif atteint le reste (réglage ``levels``), même si la maîtrise baisse ou si le morceau
est supprimé ensuite : on ne recule pas.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property
from typing import Callable, Iterable, Optional

from . import scales, theory
from .daily import RHYTHM_PROMOTION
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
LESSON, NOTES, RHYTHM = "lesson", "notes", "rhythm"
SCALES, PASSAGE, PIECE = "scales", "passage", "piece"

DONE_KEY, SEEN_KEY = "levels", "levels_seen"  # objectifs atteints ; niveaux déjà annoncés
RHYTHM_SESSIONS = 2
RHYTHM_FAST = 0.95  # une seule séance suffit
MIN_RHYTHM_NOTES = 8  # une séance plus courte ne prouve rien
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
    def rhythms(self) -> list[tuple[int, int]]:
        """``(difficulté, séances)`` pour chaque séance de rythme réussie : une très bonne séance
        en vaut deux."""
        return [(s["config"].get("level", 1),
                 RHYTHM_SESSIONS if s["correct"] / s["answered"] >= RHYTHM_FAST else 1) for s in self.storage.sessions_of(RHYTHM)
                if s["answered"] >= MIN_RHYTHM_NOTES
                and s["correct"] / s["answered"] >= RHYTHM_PROMOTION]

    @cached_property
    def scales(self) -> list[dict]:
        """Gammes et arpèges jugés au moins « réussis »."""
        return [dict(r) for r in self.storage.db.execute(
            "SELECT DISTINCT item, hands, octaves FROM scale_log WHERE rating >= ?", (GOOD,))]

    @cached_property
    def passages(self) -> int:
        """Séances sur un passage jugées au moins « réussies »."""
        return self.storage.db.execute("SELECT COUNT(*) FROM piece_log WHERE rating >= ?",
                                       (GOOD,)).fetchone()[0]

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

    def best_piece(self, level: int) -> tuple[float, Optional[int]]:
        """``(avancement, partition)`` du morceau le plus avancé, de difficulté ``level`` ou plus."""
        return max(((share, score_id) for lv, share, score_id in self.pieces if lv >= level),
                   default=(0.0, None))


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
    octaves: int = 1  # notes, gammes
    level: int = 0  # leçons : chapitre ; rythme et morceau : difficulté
    scale: str = ""  # gammes : ``scales.SCALE`` ou ``scales.ARPEGGIO``
    together: bool = False  # gammes : mains ensemble
    key: str = ""  # gammes : une seule tonalité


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


def _rhythm(level: int, title: str) -> Goal:
    return Goal(f"rhythm{level}", title,
                f"{RHYTHM_SESSIONS} séances avec {RHYTHM_PROMOTION * 100:.0f} % de notes en rythme, "
                f"ou une seule avec {RHYTHM_FAST * 100:.0f} %.",
                RHYTHM_SESSIONS, lambda f: sum(n for lv, n in f.rhythms if lv >= level), "séance",
                RHYTHM, level=level)


def _scales(goal_id: str, title: str, hint: str, total: int, kind: str, together: bool = False,
            octaves: int = 1, key: str = "") -> Goal:
    def count(f):
        return len({s["item"] for s in f.scales
                    if s["item"].startswith(kind + ":") and key in ("", s["item"])
                    and (not together or s["hands"] == scales.BOTH) and s["octaves"] >= octaves})

    return Goal(goal_id, title, hint, total, count,
                "gamme" if kind == scales.SCALE else "arpège", SCALES,
                scale=kind, together=together, octaves=octaves, key=key)


def _piece(level: int, title: str, hint: str) -> Goal:
    return Goal(f"piece{level}", title, hint, 1, lambda f: f.best_piece(level)[0],
                kind=PIECE, level=level)


C_MAJOR = f"{scales.SCALE}:{scales.MAJOR}:0"

# Objectifs de chaque niveau, dans l'ordre de ``TITLES``. Les morceaux du niveau 2 au piano sont
# les plus faciles de la bibliothèque, et ainsi de suite : mêmes noms que dans ``catalogue.LEVELS``.
GOALS: dict[str, tuple[tuple[Goal, ...], ...]] = {
    SOLFEGE: (
        (_lessons(0), _landmarks(TREBLE), _landmarks(BASS)),
        (_lessons(1),
         _reading(TREBLE, 1, "Toute la portée", "Les lignes et les interlignes, sans hésiter."),
         _reading(BASS, 1, "Toute la portée", "Les lignes et les interlignes, sans hésiter."),
         _rhythm(1, "Rythme : noires et blanches")),
        (_lessons(2),
         _reading(TREBLE, 2, "Deux octaves", "Avec le do central et une ligne supplémentaire."),
         _reading(BASS, 2, "Deux octaves", "Avec le do central et une ligne supplémentaire."),
         _rhythm(2, "Rythme : les croches")),
        (_lessons(3),
         _notes("write", "Écrire les notes sur la portée",
                "En clé de sol et en clé de fa, sans hésiter.",
                all_notes(track_for(TREBLE, 1)) + all_notes(track_for(BASS, 1)), 1,
                (TREBLE, BASS), WRITE),
         _rhythm(3, "Rythme : les notes pointées")),
        (_lessons(4),
         _reading(TREBLE, 3, "Trois octaves", "Jusqu'à trois lignes supplémentaires."),
         _reading(BASS, 3, "Trois octaves", "Jusqu'à trois lignes supplémentaires.")),
    ),
    PIANO: (
        (_scales("scale_c", "La gamme de Do majeur", "À une main, sur une octave.", 1,
                 scales.SCALE, key=C_MAJOR),
         Goal("passage", "Réussir un premier passage", "Quelques mesures, une main à la fois.",
              1, lambda f: f.passages, "passage", PASSAGE, level=1)),
        (_piece(1, "Un morceau facile en entier",
                "Au tempo, « Premiers pas » ou une partition importée."),
         _scales("scales3", "Trois gammes différentes", "Une main à la fois, ou ensemble.", 3,
                 scales.SCALE),
         _scales("scale_c_both", "Do majeur mains ensemble", "Sur une octave.", 1,
                 scales.SCALE, together=True, key=C_MAJOR)),
        (_piece(2, "Un morceau « Débutant » en entier", "Au tempo, mains ensemble."),
         _scales("scales4_both", "Quatre gammes mains ensemble", "Sur une octave.", 4,
                 scales.SCALE, together=True),
         _scales("arpeggios2", "Deux arpèges", "Une main à la fois, ou ensemble.", 2,
                 scales.ARPEGGIO)),
        (_piece(3, "Un morceau « Intermédiaire » en entier", "Au tempo, mains ensemble."),
         _scales("scales8_both", "Huit gammes mains ensemble", "Sur deux octaves.", 8,
                 scales.SCALE, together=True, octaves=2),
         _scales("arpeggios4_both", "Quatre arpèges mains ensemble", "Sur une octave.", 4,
                 scales.ARPEGGIO, together=True)),
        (_piece(4, "Un morceau « Avancé » en entier", "Au tempo, mains ensemble."),
         _scales("scales14_both", "Quatorze gammes mains ensemble", "Sur deux octaves.", 14,
                 scales.SCALE, together=True, octaves=2),
         _scales("arpeggios8_both", "Huit arpèges mains ensemble", "Sur deux octaves.", 8,
                 scales.ARPEGGIO, together=True, octaves=2)),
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
    score_id: Optional[int] = None  # morceau le plus avancé pour cet objectif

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
        score_id = (facts.best_piece(goal.level)[1] if goal.kind in (PASSAGE, PIECE) else None)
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
