"""« Mon parcours » : la prochaine chose à travailler, en solfège et au piano.

Les objectifs viennent de ``levels.py`` ; ce module choisit l'exercice qui y mène et règle
l'allure sur les résultats :

- vite et juste : le niveau est acquis en une fois, et les chronos sur ces notes sont sautés s'ils
  demandent moins vite ;
- juste, mais en hésitant : le niveau est acquis à la deuxième fois ;
- avec des erreurs : un exercice court sur les notes ratées passe d'abord.

Au piano, l'appli ne mesure pas la vitesse : le tempo proposé et le passage aux mains ensemble
suivent la réponse « Facile », « Réussi » ou « Difficile ». Aucune étape n'est attachée à une date.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Iterable, Optional

from . import course, levels, theory
from .course import LESSON, NOTES, SPEED
from .exercise import READ, SCROLL, TIMED
from .exercise import NOTES as NOTES_CONTENT
from .i18n import tr, trn
from .levels import PASSAGE, PIANO, SOLFEGE, GoalState
from .mastery import SPEED_TARGETS
from .path import level_notes, progress_key, saved_levels, track_for
from .pieces import AT_TEMPO, BOTH, LEFT, RIGHT, Notebook, is_due, next_track
from .practice import EASY, GOOD, HARD

KEY = "journey"  # réglage : notes à reprendre, séances justes de suite, niveaux sautés
FAST, STEADY, SHAKY = "fast", "steady", "shaky"
FAST_ACCURACY, STEADY_ACCURACY = 0.95, 0.85
FAST_SHARE = 0.2  # où placer « vite » entre une réponse fluide et une réponse lente
MIN_ANSWERS = 12  # en dessous, la séance ne dit rien
SESSION_NOTES, REDO_NOTES = 20, 12
MAX_REDO = 3  # notes ratées reprises ensemble
EASY_STREAK = 2  # réponses « Facile » de suite pour jouer tout de suite mains ensemble
TEMPO_CHANGE = {EASY: 1.2, GOOD: 1.1, HARD: 0.85}
STEADY_TIMES = 2  # séances justes mais lentes pour acquérir un niveau
SKIP_DAYS = 7
SPEED_S = {TIMED: 60, SCROLL: 90}
SLOW_S = 120  # chrono sur des intervalles ou des accords : plus long, les réponses le sont aussi
START_SPEED = 0.6  # défilement : part de la vitesse visée, au début
CHOOSE = "choose"  # aucun morceau à travailler : il faut en choisir un


@dataclass(frozen=True)
class Action:
    """Exercice à lancer. ``params`` : voir ``launch`` dans ``ui/screens/journey.py``."""
    kind: str
    goal: str
    title: str
    detail: str
    params: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Outcome:
    """Effet d'un exercice sur le parcours."""
    goal: str
    verdict: str
    text: str
    skipped: bool = False
    title: str = ""  # à la place du titre habituel


def judge(accuracy: float, avg_ms: Optional[float], task: str = READ) -> str:
    fluent, slow = SPEED_TARGETS.get(task, SPEED_TARGETS[READ])
    quick = avg_ms is not None and avg_ms <= fluent + FAST_SHARE * (slow - fluent)
    if accuracy >= FAST_ACCURACY and quick:
        return FAST
    return STEADY if accuracy >= STEADY_ACCURACY else SHAKY


def next_tempo(bpm: int, rating: int, target: Optional[int] = None) -> int:
    """Tempo proposé d'après la dernière réponse, sans dépasser le tempo visé."""
    new = max(30, round(bpm * TEMPO_CHANGE[rating]))
    return new if target is None else min(new, max(target, bpm if rating != HARD else 0))


class Journey:
    def __init__(self, storage, catalogue: Iterable[dict] = (), today: Optional[date] = None):
        self.storage = storage
        self.today = today or date.today()
        self.states = levels.evaluate(storage, catalogue)
        self._goals = {g.goal.id: g for s in self.states.values() for goals in s.levels for g in goals}
        self.lessons = theory.Progress(storage).acquired()

    # -------------------------------------------------------------- réglage
    def _data(self) -> dict:
        return {"redo": {}, "steady": {}, "skips": [], **self.storage.get(KEY, {})}

    def skips(self) -> int:
        """Niveaux de solfège sautés ces derniers jours."""
        since = (self.today - timedelta(days=SKIP_DAYS - 1)).isoformat()
        return sum(day >= since for day in self._data()["skips"])

    # ------------------------------------------------------ prochaine étape
    def _ready(self, state: GoalState) -> bool:
        """Faux tant qu'une leçon qui explique l'exercice n'est ni acquise ni passée ; sauf si la
        personne lit déjà une partie des notes de la portée."""
        goal = state.goal
        if goal.id not in course.BY_ID or goal.kind == NOTES and goal.octaves == 1 and state.count:
            return True
        passed = self.states[SOLFEGE].skipped
        return all(x in self.lessons or course.RANK[f"lesson_{x}"] in passed for x in goal.needs)

    def open_goals(self, subject: str) -> list[GoalState]:
        """Objectifs à travailler, dans l'ordre : ceux du niveau en cours (le moins avancé en
        premier), puis ceux des niveaux suivants."""
        state = self.states[subject]
        out = []
        for index, goals in enumerate(state.levels):
            if index < state.index or index in state.skipped:
                continue
            left = [g for g in goals if not g.done]
            out += sorted((g for g in left if self._ready(g)), key=lambda g: g.share)
        return out

    def goal(self, goal_id: str) -> Optional[GoalState]:
        return self._goals.get(goal_id)

    def next(self, subject: str) -> Optional[Action]:
        """Prochaine étape, ou ``None`` si tout est acquis."""
        actions = (self.action(g) for g in self.open_goals(subject))
        return next((a for a in actions if a), None)

    def action(self, state: GoalState, test: bool = False) -> Optional[Action]:
        """Exercice pour avancer vers cet objectif. ``test`` : tout l'objectif d'un coup."""
        kind = state.goal.kind
        if kind == LESSON:
            return self.lesson(state, test)
        if kind == NOTES:
            return self._notes(state, test)
        if kind == SPEED:
            return self._speed(state)
        return self._piece(state)

    @staticmethod
    def lesson(state: GoalState, test: bool = False) -> Action:
        goal = state.goal
        return Action(LESSON, goal.id, goal.title, goal.hint, {"lesson": goal.lesson, "quiz": test})

    def can_test(self, action: Optional[Action]) -> bool:
        """Peut-on montrer qu'on sait déjà, sans passer par tous les niveaux ?"""
        if action is None:
            return False
        if action.kind == LESSON:
            return True
        return action.kind == NOTES and action.params["level"] < action.params["last"]

    def _notes(self, state: GoalState, test: bool) -> Action:
        goal = state.goal
        track = track_for(goal.track, goal.octaves)
        step = goal.last_step if test else goal.step
        params = {"track": track.key, "task": goal.task, "octaves": track.octaves, "level": step,
                  "last": goal.last_step, "count": max(SESSION_NOTES, 2 * len(level_notes(track, step)))}
        detail = goal.hint
        redo = self._data()["redo"].get(goal.id)
        if test:
            detail = tr("Toutes les notes de cette clé, en une fois.")
        elif redo:
            params.update(focus=redo, count=REDO_NOTES)
            detail = tr("Un exercice court sur les notes ratées la dernière fois.")
        return Action(NOTES, goal.id, goal.title, detail, params)

    # ------------------------------------------------------------- rapidité
    def _speed(self, state: GoalState) -> Action:
        goal = state.goal
        params = {"mode": goal.mode, "clefs": list(goal.clefs), "octaves": goal.octaves,
                  "track": goal.track, "level": goal.step, "content": goal.content,
                  "key": goal.key, "accidentals": goal.accidentals}
        detail = goal.hint
        if goal.mode == SCROLL:
            params["npm"] = npm = self._scroll_speed(goal)
            detail = tr("{npm} notes par minute · objectif {total}", npm=npm, total=goal.total)
        if goal.mode in SPEED_S:
            params["seconds"] = SPEED_S[goal.mode] if goal.content == NOTES_CONTENT else SLOW_S
        return Action(SPEED, goal.id, goal.title, detail, params)

    def _scroll_speed(self, goal) -> int:
        """Vitesse de défilement réglée sur la dernière séance, sans dépasser l'objectif ; celle
        choisie à la main pendant l'exercice est gardée telle quelle."""
        rows = levels.Facts(self.storage).speed_sessions(goal)
        if rows and "scroll_average" in rows[-1]["config"]:
            return rows[-1]["config"]["scroll_npm"]
        rows = [s for s in rows if s["answered"] >= levels.min_answers(goal)]
        if not rows:
            return max(10, 5 * round(goal.total * START_SPEED / 5))
        accuracy = rows[-1]["correct"] / rows[-1]["answered"]
        change = (10 if accuracy >= FAST_ACCURACY else 5 if accuracy >= levels.SCROLL_ACCURACY
                  else 0 if accuracy >= 0.7 else -5)
        last = rows[-1]["config"].get("scroll_npm", 30)
        # Au-dessus de l'objectif, c'est un choix à la main : on n'y ramène pas.
        return min(max(goal.total, last), max(10, last + change))

    def _speed_outcome(self, goal) -> Outcome:
        state = self._goals[goal.id]
        if state.done:
            return Outcome(goal.id, FAST, tr("{result}. Vous passez à la suite.", result=state.text),
                           title=self._success(goal))
        if goal.mode == SCROLL:
            text = tr("Prochaine vitesse : {npm} notes par minute.", npm=self._scroll_speed(goal))
        else:
            text = tr("Recommencez pour vous rapprocher de l'objectif.")
        return Outcome(goal.id, STEADY if state.share >= 0.6 else SHAKY,
                       tr("Votre meilleur résultat : {result}.", result=state.text) + f" {text}", title=tr("Pas encore"))

    # ---------------------------------------------------------------- piano
    def _piece(self, state: GoalState) -> Action:
        goal = state.goal
        book = Notebook(self.storage)
        track = None
        if state.score_id is not None:
            tracks = book.tracks(state.score_id)
            # Les révisions échues d'abord, puis ce qui n'est pas encore au tempo.
            track = next_track([t for t in tracks
                                if t["status"] != AT_TEMPO or is_due(t, self.today)], self.today)
        if track is None:
            return Action(CHOOSE, goal.id, goal.title, tr("Choisissez d'abord un morceau à apprendre."),
                          {"level": goal.level})
        return self.passage(track, goal.id)

    def passage(self, track: dict, goal: str = "") -> Action:
        """Passage à travailler : mains ensemble tout de suite si les derniers étaient faciles, et
        tempo réglé sur la dernière réponse."""
        book = Notebook(self.storage)
        piece = book.piece(track["score_id"])
        rows = [dict(r) for r in self.storage.db.execute(
            "SELECT passage_id, hand, rating, bpm FROM piece_log WHERE score_id = ? ORDER BY id",
            (track["score_id"],))]
        if track["hand"] in (LEFT, RIGHT) and not track["due"] and _easy_streak(
                [r["rating"] for r in rows]):
            track = book.track(track["id"], BOTH) or track
        last = next((r for r in reversed(rows)
                     if r["passage_id"] == track["id"] and r["hand"] == track["hand"]), None)
        params = {"passage": track["id"], "hand": track["hand"]}
        if last:
            params["bpm"] = next_tempo(last["bpm"], last["rating"], piece["target_bpm"])
        return Action(PASSAGE, goal, piece["title"], "", params)

    # ------------------------------------------------------ après un exercice
    def record(self, summary) -> Optional[Outcome]:
        """Tient compte d'un exercice de solfège lancé par le parcours."""
        config = summary.config
        goal = levels.BY_ID.get(config.get("goal"))
        if goal is not None and goal.kind == SPEED:
            return self._speed_outcome(goal)
        if goal is None or summary.answered < MIN_ANSWERS:
            return None
        task = config["task"]
        verdict = judge(summary.accuracy, summary.avg_response_ms, task)
        data = self._data()
        if config.get("focus"):
            outcome = self._after_redo(goal, verdict, data)
        else:
            outcome = self._after_step(goal, config, task, verdict, summary, data)
        self.storage.set(KEY, data)
        return outcome

    @staticmethod
    def _after_redo(goal, verdict: str, data: dict) -> Outcome:
        if verdict == SHAKY:
            return Outcome(goal.id, verdict, tr("Encore un petit exercice sur ces notes avant de "
                                                "continuer."))
        data["redo"].pop(goal.id, None)
        return Outcome(goal.id, verdict, tr("Ces notes reviennent : vous reprenez le parcours."))

    def _after_step(self, goal, config: dict, task: str, verdict: str, summary, data: dict) -> Outcome:
        name, octaves, step = config["path"], config["octaves"], config["level"]
        test = step > goal.step
        if verdict == SHAKY or test and verdict != FAST:
            data["steady"].pop(goal.id, None)
            if test:
                return Outcome(goal.id, verdict, tr("Pas encore : le parcours continue niveau par niveau."))
            if task != READ:
                return Outcome(goal.id, verdict, tr("Refaites le niveau à votre rythme, la justesse d'abord."))
            missed: dict[tuple, int] = {}
            for q in summary.questions:
                if not q.first_try_correct:
                    note = q.clef, q.note.step
                    missed[note] = missed.get(note, 0) + 1
            data["redo"][goal.id] = [list(n) for n in sorted(missed, key=lambda n: -missed[n])[:MAX_REDO]]
            return Outcome(goal.id, verdict, tr("Un exercice court sur les notes ratées vient d'abord."))
        if verdict == STEADY and not self._goals[goal.id].done:
            times = data["steady"].get(goal.id, 0) + 1
            if times < STEADY_TIMES:
                data["steady"][goal.id] = times
                return Outcome(goal.id, verdict, tr("Encore une fois comme ça, et le niveau est acquis."))
        data["steady"].pop(goal.id, None)
        data["redo"].pop(goal.id, None)
        unlocked = saved_levels(self.storage, task, octaves)
        if step + 1 > unlocked.get(name, 0):
            unlocked[name] = step + 1
            self.storage.set(progress_key(task, octaves), unlocked)
        skipped = self._skip_slower(goal, step, summary.avg_response_ms) if verdict == FAST else 0
        if skipped:
            data["skips"] = [*data["skips"], *[self.today.isoformat()] * skipped][-50:]
        if test:
            text = tr("Test réussi : vous passez directement à la suite.")
        elif skipped:
            text = trn("Vous répondez déjà vite : vous sautez {n} chrono.",
                       "Vous répondez déjà vite : vous sautez {n} chronos.", skipped)
        else:
            text = tr("Vous passez à la suite.")
        return Outcome(goal.id, verdict, text, skipped=skipped > 0, title=self._success(goal))

    @staticmethod
    def _success(goal) -> str:
        return tr("Niveau {n} réussi !", n=course.RANK[goal.id] + 1)

    def _skip_slower(self, goal, step: int, avg_ms: float) -> int:
        """Passe les chronos sur les notes qui viennent d'être lues, s'ils demandent moins vite.
        Renvoie leur nombre."""
        if goal.task != READ:
            return 0
        state = self.states[SOLFEGE]
        # Un chrono sur toute l'étendue n'a pas de piste : il faut en connaître toutes les notes.
        slower = {i for i, level in enumerate(course.LEVELS)
                  if level.kind == SPEED and level.mode == TIMED and level.content == NOTES_CONTENT
                  and not level.key and not level.accidentals and level.clefs == goal.clefs
                  and level.octaves == goal.octaves and level.total <= 60000 / avg_ms
                  and (level.step if level.track else goal.last_step) <= step
                  and i not in state.skipped and not self._goals[level.id].done}
        levels.add_skipped(self.storage, state, slower)
        return len(slower)

    # ------------------------------------------------------- séance du jour
    def session(self, subject: str, count: int) -> list[Action]:
        """Jusqu'à ``count`` exercices différents à enchaîner aujourd'hui (sans choix de morceau).
        Les leçons n'en font pas partie : voir ``lessons_beside``."""
        if subject == PIANO:
            return self._passages(count)
        drills = [g for g in self.open_goals(subject) if g.goal.kind != LESSON]
        return [self.action(g) for g in drills[:count]]

    def lessons_beside(self, count: int) -> list[Action]:
        """Prochaines leçons, proposées à côté de la séance du jour sans en faire partie."""
        return [self.lesson(g) for g in self.open_goals(SOLFEGE) if g.goal.kind == LESSON][:count]

    def waits_for_lesson(self) -> bool:
        """Vrai tant qu'aucun exercice de solfège n'est ouvert : il faut d'abord une leçon."""
        state = self.states[SOLFEGE]
        drills = [g for goals in state.levels[state.index:] for g in goals
                  if g.goal.kind != LESSON and not g.done]
        return bool(drills) and not any(self._ready(g) for g in drills)

    def _passages(self, count: int) -> list[Action]:
        """Passages choisis par le carnet, tous morceaux confondus : les révisions échues
        comptent autant que les nouveautés."""
        tracks, out = Notebook(self.storage).tracks(), []
        while len(out) < count:
            track = next_track(tracks, self.today)
            if track is None or (out and track["due"] and not is_due(track, self.today)):
                break  # rien d'autre à revoir aujourd'hui
            out.append(self.passage(track))
            tracks = [t for t in tracks if t["id"] != track["id"]]
        return out


def _easy_streak(ratings: list[int]) -> bool:
    return len(ratings) >= EASY_STREAK and all(r == EASY for r in ratings[-EASY_STREAK:])
