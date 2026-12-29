"""Niveau en solfège et niveau au piano.

Un niveau est une courte liste d'objectifs, tous mesurés sur ce que l'appli enregistre déjà :
leçons acquises, notes maîtrisées, passages et morceaux joués au tempo. On passe
au niveau suivant quand tous ses objectifs sont atteints. L'oreille
(trop difficile pour un débutant), les gammes et la lecture rythmique restent des exercices libres,
hors du parcours. Un niveau trop simple peut être passé sans le faire, et repris plus tard. Rien n'est verrouillé : le niveau dit
où on en est et quoi faire ensuite.

Un objectif atteint le reste (réglage ``levels``), même si la maîtrise baisse ou si le morceau
est supprimé ensuite : on ne recule pas.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property
from typing import Callable, Iterable, Optional

from . import theory
from .exercise import NOTES as NOTES_CONTENT, READ, SCROLL, TEMPO, TIMED, WRITE
from .i18n import Table, tr, translated, trn
from .library import PIECE as CATALOGUE_PIECE
from .mastery import note_mastery
from .notes import BASS, TREBLE
from .path import (
    TRACKS_BY_OCTAVES, all_notes, is_mastered, level_notes, progress_key, track_for,
)
from .pieces import BOTH, Notebook, progress
from .practice import GOOD

SOLFEGE, PIANO = "solfege", "piano"
SUBJECT_TITLES = Table({SOLFEGE: "Solfège", PIANO: "Piano"})
TITLES = Table(enumerate(("Découverte", "Premiers pas", "Débutant", "Intermédiaire", "Avancé")))

# Ce que travaille un objectif.
LESSON, NOTES, SPEED, PASSAGE, PIECE = "lesson", "notes", "speed", "passage", "piece"

# Réglages : objectifs atteints, niveaux déjà annoncés, niveaux passés sans les faire.
DONE_KEY, SEEN_KEY, SKIPPED_KEY = "levels", "levels_seen", "levels_skipped"

# Rapidité : ce qu'une séance doit valoir pour compter.
MIN_SPEED_ANSWERS, MIN_CHRONO_S = 12, 45
CHRONO_ACCURACY, SCROLL_ACCURACY = 0.85, 0.9
SURVIVAL_NPM = 30  # au moins une note toutes les deux secondes au départ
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
    def _speed_sessions(self) -> list[dict]:
        """Séances de lecture chronométrées, défilantes ou de survie, notes à renforcer exclues."""
        return [s for s in self.storage.sessions_of(TIMED, SCROLL, TEMPO)
                if s["config"].get("task", READ) == READ and not s["config"].get("focus")
                and s["config"].get("content", NOTES_CONTENT) == NOTES_CONTENT
                and not s["config"].get("score_id")]

    def speed_sessions(self, goal: Goal) -> list[dict]:
        """Séances du même exercice que ``goal``, ou sur plus de notes, dans l'ordre."""
        out = []
        for s in self._speed_sessions:
            cfg = s["config"]
            if (s["mode"] == goal.mode and set(goal.clefs) <= set(cfg.get("clefs", ()))
                    and cfg.get("octaves", 1) >= goal.octaves
                    # Une étape de « Apprendre les notes » n'a pas toute la portée.
                    and (goal.landmarks or not cfg.get("path"))):
                out.append(s)
        return out

    def speed(self, goal: Goal) -> int:
        """Meilleur résultat : notes justes par minute, vitesse de défilement tenue, ou notes
        trouvées en survie."""
        best = 0
        for s in self.speed_sessions(goal):
            answered, cfg = s["answered"], s["config"]
            if goal.mode == TEMPO:
                if cfg.get("bpm", 60) / cfg.get("beats_per_note", 2) >= SURVIVAL_NPM:
                    best = max(best, s["score"])
            elif answered >= MIN_SPEED_ANSWERS:
                accuracy = s["correct"] / answered
                if goal.mode == SCROLL and accuracy >= SCROLL_ACCURACY:
                    best = max(best, cfg.get("scroll_average", cfg.get("scroll_npm", 0)))
                elif (goal.mode == TIMED and accuracy >= CHRONO_ACCURACY
                      and s["duration_s"] >= MIN_CHRONO_S):
                    best = max(best, round(s["correct"] / (s["duration_s"] / 60)))
        return best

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


@translated("title", "hint")
@dataclass(frozen=True)
class Goal:
    id: str  # enregistré : ne pas changer
    title: str
    hint: str
    total: int
    count: Callable[[Facts], float]  # atteint quand le résultat vaut ``total``
    unit: str = ""  # voir ``progress_text`` ; vide : l'avancement s'affiche en pourcentage
    # Ce qu'il faut travailler (voir ``journey.py``), selon ``kind``.
    kind: str = ""
    task: str = READ  # notes
    clefs: tuple[str, ...] = ()  # notes, rapidité
    octaves: int = 1  # notes, rapidité
    mode: str = ""  # rapidité : TIMED, SCROLL ou TEMPO (survie)
    landmarks: bool = False  # rapidité : les notes repères suffisent
    after: tuple[str, ...] = ()  # objectifs à bien entamer avant celui-ci
    level: int = 0  # leçons : chapitre ; morceau : difficulté


def _lessons(index: int) -> Goal:
    chapter = theory.CHAPTERS[index]
    ids = {lesson.id for lesson in chapter.lessons}
    return Goal(f"theory{index + 1}", f"Théorie : {chapter.title[0].lower()}{chapter.title[1:]}",
                "Les leçons du chapitre, avec leurs questions.", len(ids),
                lambda f: len(ids & f.lessons), LESSON, LESSON, level=index)


def _notes(goal_id: str, title: str, hint: str, notes: Iterable[tuple], octaves: int,
           clefs: tuple[str, ...], task: str = READ) -> Goal:
    notes = frozenset(notes)
    return Goal(goal_id, title, hint, len(notes), lambda f: len(notes & f.notes(task)), NOTES,
                NOTES, task=task, clefs=clefs, octaves=octaves)


CLEF_TITLES = Table({TREBLE: "clé de sol", BASS: "clé de fa"})


def _landmarks(clef: str) -> Goal:
    return _notes(f"landmarks_{clef}", f"Les notes repères en {CLEF_TITLES[clef]}",
                  "Justes et sans hésiter.", level_notes(track_for(clef, 1), 0), 1, (clef,))


def _reading(clef: str, octaves: int, title: str, hint: str) -> Goal:
    return _notes(f"read{octaves}_{clef}", f"{title} en {CLEF_TITLES[clef]}", hint,
                  all_notes(track_for(clef, octaves)), octaves, (clef,))


SPEED_HINTS = {
    TIMED: "Une minute de lecture, sans trop d'erreurs.",
    SCROLL: "Les notes défilent : trouvez-les avant la ligne.",
    TEMPO: "Trois vies, et le tempo accélère.",
}


def _speed(goal_id: str, title: str, mode: str, clefs: tuple[str, ...], octaves: int, target: int,
           after: tuple[str, ...], landmarks: bool = False) -> Goal:
    goal = Goal(goal_id, title, SPEED_HINTS[mode], target, lambda f: f.speed(goal),
                NOTES if mode == TEMPO else SPEED, SPEED, clefs=clefs,
                octaves=octaves, mode=mode, landmarks=landmarks, after=after)
    return goal


def _piece(level: int, title: str, hint: str) -> Goal:
    return Goal(f"piece{level}", title, hint, 1, lambda f: f.best_share(level),
                kind=PIECE, level=level)


def _pieces(level: int, total: int, title: str, hint: str) -> Goal:
    return Goal(f"pieces{level}x{total}", title, hint, total,
                lambda f: sum(lv >= level and share >= 1 for lv, share, _ in f.pieces), PIECE,
                PIECE, level=level)


# Objectifs de chaque niveau, dans l'ordre de ``TITLES``. Les morceaux du niveau 2 au piano sont
# les plus faciles de la bibliothèque, et ainsi de suite : mêmes noms que dans ``catalogue.LEVELS``.
GOALS: dict[str, tuple[tuple[Goal, ...], ...]] = {
    SOLFEGE: (
        (_lessons(0), _landmarks(TREBLE), _landmarks(BASS),
         _speed("speed1", "Chrono : les notes repères", TIMED, (TREBLE,), 1, 15,
                ("landmarks_treble",), landmarks=True)),
        (_lessons(1),
         _reading(TREBLE, 1, "Toute la portée", "Les lignes et les interlignes, sans hésiter."),
         _reading(BASS, 1, "Toute la portée", "Les lignes et les interlignes, sans hésiter."),
         _speed("speed2_treble", "Chrono en clé de sol", TIMED, (TREBLE,), 1, 20,
                ("read1_treble",)),
         _speed("speed2_bass", "Défilement en clé de fa", SCROLL, (BASS,), 1, 20,
                ("read1_bass",))),
        (_lessons(2),
         _reading(TREBLE, 2, "Deux octaves", "Avec le do central et une ligne supplémentaire."),
         _reading(BASS, 2, "Deux octaves", "Avec le do central et une ligne supplémentaire."),
         _speed("speed3_timed", "Chrono dans les deux clés", TIMED, (TREBLE, BASS), 2, 25,
                ("read2_treble", "read2_bass")),
         _speed("speed3_tempo", "Survie dans les deux clés", TEMPO, (TREBLE, BASS), 2, 20,
                ("read2_treble", "read2_bass"))),
        (_lessons(3),
         _notes("write", "Écrire les notes sur la portée",
                "En clé de sol et en clé de fa, sans hésiter.",
                all_notes(track_for(TREBLE, 1)) + all_notes(track_for(BASS, 1)), 1,
                (TREBLE, BASS), WRITE),
         _speed("speed4_scroll", "Défilement dans les deux clés", SCROLL, (TREBLE, BASS), 2, 35,
                ("read2_treble", "read2_bass")),
         _speed("speed4_tempo", "Survie, plus longtemps", TEMPO, (TREBLE, BASS), 2, 40,
                ("read2_treble", "read2_bass"))),
        (_lessons(4),
         _reading(TREBLE, 3, "Trois octaves", "Jusqu'à trois lignes supplémentaires."),
         _reading(BASS, 3, "Trois octaves", "Jusqu'à trois lignes supplémentaires."),
         _speed("speed5_timed", "Chrono sur trois octaves", TIMED, (TREBLE, BASS), 3, 35,
                ("read3_treble", "read3_bass")),
         _speed("speed5_scroll", "Défilement sur trois octaves", SCROLL, (TREBLE, BASS), 3, 45,
                ("read3_treble", "read3_bass"))),
    ),
    PIANO: (
        (Goal("passage", "Réussir un premier passage", "Quelques mesures, une main à la fois.",
              1, lambda f: f.passages, PASSAGE, PASSAGE, level=1),
         Goal("together", "Un passage mains ensemble", "À tempo lent pour commencer.",
              1, lambda f: f.together, PASSAGE, PASSAGE, level=1)),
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


def progress_text(unit: str, n: int, total: int) -> str:
    """« 3 notes sur 9 ». ``unit`` : celle d'un objectif."""
    if unit == LESSON:
        return trn("{n} leçon sur {total}", "{n} leçons sur {total}", n, total=total)
    if unit == NOTES:
        return trn("{n} note sur {total}", "{n} notes sur {total}", n, total=total)
    if unit == SPEED:
        return trn("{n} note par minute sur {total}", "{n} notes par minute sur {total}", n,
                   total=total)
    if unit == PASSAGE:
        return trn("{n} passage sur {total}", "{n} passages sur {total}", n, total=total)
    return trn("{n} morceau sur {total}", "{n} morceaux sur {total}", n, total=total)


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
            return tr("{n} %", n=int(self.share * 100))
        n = self.goal.total if self.done else int(self.count)
        return progress_text(self.goal.unit, n, self.goal.total)


@dataclass(frozen=True)
class SubjectState:
    subject: str
    levels: tuple[tuple[GoalState, ...], ...]
    skipped: frozenset = frozenset()  # niveaux passés sans les faire

    def _finished(self, index: int) -> bool:
        return all(g.done for g in self.levels[index])

    @property
    def passed(self) -> int:
        """Niveaux terminés ou passés, à la suite depuis le premier."""
        return next((i for i in range(len(self.levels))
                     if i not in self.skipped and not self._finished(i)), len(self.levels))

    @property
    def last_skipped(self) -> Optional[int]:
        """Dernier niveau passé sans avoir été terminé : celui où l'on peut revenir."""
        return max((i for i in self.skipped if i < self.passed and not self._finished(i)),
                   default=None)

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

    skipped = storage.get(SKIPPED_KEY, {})
    seen = storage.get(SEEN_KEY) or {}

    def passed_over(subject: str) -> frozenset:
        # Sans choix de la personne, un niveau déjà annoncé le reste quand on lui ajoute des étapes.
        return frozenset(skipped.get(subject, range(seen.get(subject, 0))))

    out = {subject: SubjectState(subject, tuple(tuple(map(state, goals)) for goals in levels),
                                 passed_over(subject))
           for subject, levels in GOALS.items()}
    if gained:
        storage.set(DONE_KEY, saved + gained)
    return out


def skip_level(storage, state: SubjectState):
    """Passe le niveau en cours sans le faire. Le dernier ne se passe pas."""
    if state.number < len(state.levels):
        _set_skipped(storage, state.subject, state.skipped | {state.index})


def go_back(storage, state: SubjectState):
    """Revient au dernier niveau passé sans être fait. Ce qui y était déjà acquis le reste."""
    if state.last_skipped is not None:
        _set_skipped(storage, state.subject, state.skipped - {state.last_skipped})


def _set_skipped(storage, subject: str, indexes: Iterable[int]):
    storage.set(SKIPPED_KEY, {**storage.get(SKIPPED_KEY, {}), subject: sorted(indexes)})


def take_news(storage, states: dict[str, SubjectState]) -> list[SubjectState]:
    """Matières où un niveau vient d'être passé, à annoncer une seule fois. À la première
    utilisation, le niveau de départ est noté sans être annoncé."""
    seen = storage.get(SEEN_KEY)
    now = {subject: s.passed for subject, s in states.items()}
    if now != seen:
        storage.set(SEEN_KEY, now)
    return [] if seen is None else [s for k, s in states.items() if s.passed > seen.get(k, 0)]
