"""« Mon parcours » : la prochaine chose à travailler, en solfège et au piano.

Les objectifs viennent de ``levels.py`` ; ce module choisit l'exercice qui y mène et règle
l'allure sur les résultats :

- vite et juste : l'étape est acquise en une fois, et l'exercice suivant réunit les notes de deux
  étapes ;
- juste, mais en hésitant : on refait la même étape, jusqu'à ce que ses notes soient maîtrisées ;
- avec des erreurs : un exercice court sur les notes ratées passe d'abord.

Au piano, l'appli ne mesure pas la vitesse : le tempo proposé et le passage aux mains ensemble
suivent la réponse « Facile », « Réussi » ou « Difficile ». Aucune étape n'est attachée à une date.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Iterable, Optional

from . import levels, scales, theory
from .daily import RHYTHM_PROMOTION
from .exercise import READ
from .levels import LESSON, NOTES, PASSAGE, PIANO, RHYTHM, SCALES, GoalState
from .mastery import SPEED_TARGETS
from .notes import BASS
from .path import level_notes, progress_key, saved_levels, track_for
from .pieces import AT_TEMPO, BOTH, LEFT, RIGHT, Notebook, is_due, next_track
from .practice import EASY, GOOD, HARD

KEY = "journey"  # réglage : étapes d'avance, notes à reprendre, étapes sautées
FAST, STEADY, SHAKY = "fast", "steady", "shaky"
FAST_ACCURACY, STEADY_ACCURACY = 0.95, 0.85
FAST_SHARE = 0.2  # où placer « vite » entre une réponse fluide et une réponse lente
MIN_ANSWERS = 12  # en dessous, la séance ne dit rien
SESSION_NOTES, REDO_NOTES = 20, 12
MAX_REDO = 3  # notes ratées reprises ensemble
EASY_STREAK = 2  # réponses « Facile » de suite pour jouer tout de suite mains ensemble
TEMPO_CHANGE = {EASY: 1.2, GOOD: 1.1, HARD: 0.85}
SKIP_DAYS = 7
CHOOSE = "choose"  # aucun morceau à travailler : il faut en choisir un

# Leçon à connaître avant de commencer un exercice.
NEEDS = {NOTES: "treble", RHYTHM: "values"}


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
    def __init__(self, storage, catalogue: Iterable[dict] = (), today: Optional[date] = None,
                 naming: str = "latin"):
        self.naming = naming
        self.storage = storage
        self.today = today or date.today()
        self.states = levels.evaluate(storage, catalogue)
        self.lessons = theory.Progress(storage).acquired()

    # -------------------------------------------------------------- réglage
    def _data(self) -> dict:
        return {"ahead": {}, "redo": {}, "skips": [], **self.storage.get(KEY, {})}

    def skips(self) -> int:
        """Étapes de solfège sautées ces derniers jours."""
        since = (self.today - timedelta(days=SKIP_DAYS - 1)).isoformat()
        return sum(day >= since for day in self._data()["skips"])

    # ------------------------------------------------------ prochaine étape
    def _ready(self, state: GoalState) -> bool:
        """Faux tant que la leçon qui explique l'exercice n'est pas acquise, sauf si la personne
        en sait déjà une partie."""
        lesson = NEEDS.get(state.goal.kind)
        if state.goal.kind == NOTES and state.goal.clefs == (BASS,):
            lesson = "bass"
        return lesson is None or lesson in self.lessons or state.count > 0

    def open_goals(self, subject: str) -> list[GoalState]:
        """Objectifs à travailler, le plus utile d'abord : ceux du niveau en cours, en alternant
        (le moins avancé en premier), puis ceux des niveaux suivants."""
        state = self.states[subject]
        out = []
        for goals in state.levels[state.index:]:
            left = [g for g in goals if not g.done]
            out += sorted((g for g in left if self._ready(g)), key=lambda g: g.share)
        return out

    def next(self, subject: str) -> Optional[Action]:
        """Prochaine étape, ou ``None`` si tout est acquis."""
        actions = (self.action(g) for g in self.open_goals(subject))
        return next((a for a in actions if a), None)

    def action(self, state: GoalState, test: bool = False) -> Optional[Action]:
        """Exercice pour avancer vers cet objectif. ``test`` : tout l'objectif d'un coup."""
        kind = state.goal.kind
        if kind == LESSON:
            return self.lesson(state, test=test)
        if kind == NOTES:
            return self._notes(state, test)
        if kind == RHYTHM:
            return Action(RHYTHM, state.goal.id, state.goal.title, state.goal.hint,
                          {"level": state.goal.level})
        if kind == SCALES:
            return self._scale(state)
        return self._piece(state)

    def lesson(self, state: GoalState, after: int = 0, test: bool = False) -> Optional[Action]:
        """Prochaine leçon du chapitre ; ``after`` : la suivante, celle d'après…"""
        chapter = theory.CHAPTERS[state.goal.level]
        left = [x for x in chapter.lessons if x.id not in self.lessons]
        if after >= len(left):
            return None
        lesson = left[after]
        return Action(LESSON, state.goal.id, lesson.title, lesson.summary,
                      {"lesson": lesson.id, "quiz": test})

    def can_test(self, action: Optional[Action]) -> bool:
        """Peut-on montrer qu'on sait déjà, sans passer par toutes les étapes ?"""
        if action is None:
            return False
        if action.kind == LESSON:
            return True
        return action.kind == NOTES and action.params["level"] < action.params["last"]

    def _notes(self, state: GoalState, test: bool) -> Action:
        goal, data = state.goal, self._data()
        unlocked = saved_levels(self.storage, goal.task, goal.octaves)
        tracks = [track_for(clef, goal.octaves) for clef in goal.clefs]
        ends = {t.key: 1 if goal.id.startswith("landmarks") else len(t.levels) for t in tracks}
        # Première clé pas encore terminée.
        track = next((t for t in tracks if unlocked.get(t.key, 0) < ends[t.key]), tracks[-1])
        last = ends[track.key] - 1
        ahead = data["ahead"].get(_track_key(goal.task, goal.octaves, track.key), 0)
        level = last if test else min(last, max(unlocked.get(track.key, 0), ahead))
        params = {"track": track.key, "task": goal.task, "octaves": track.octaves, "level": level,
                  "last": last, "count": max(SESSION_NOTES, 2 * len(level_notes(track, level)))}
        redo = data["redo"].get(goal.id)
        if redo and not test:
            params.update(focus=redo, count=REDO_NOTES)
            detail = "Un exercice court sur les notes ratées la dernière fois."
        elif test:
            detail = "Toutes les notes de l'objectif, en une fois."
        elif last == 0:
            detail = goal.hint
        else:
            detail = f"Étape {level + 1} sur {last + 1} : {track.levels[level].title}"
        return Action(NOTES, goal.id, goal.title, detail, params)

    # ---------------------------------------------------------------- piano
    def _scale(self, state: GoalState) -> Optional[Action]:
        goal = state.goal
        rows = [dict(r) for r in self.storage.db.execute("SELECT * FROM scale_log ORDER BY id")]
        good = [r for r in rows if r["rating"] >= GOOD]
        passed = {r["item"] for r in good
                  if (not goal.together or r["hands"] == scales.BOTH) and r["octaves"] >= goal.octaves}
        item = next((i for i in scales.ITEMS if i.kind == goal.scale and i.key not in passed
                     and goal.key in ("", i.key)), None)
        if item is None:
            return None
        hands = scales.RIGHT
        if goal.together:
            known = {r["hands"] for r in good if r["item"] == item.key}
            easy = _easy_streak([r["rating"] for r in rows])
            missing = [h for h in (scales.RIGHT, scales.LEFT) if h not in known]
            hands = scales.BOTH if easy or scales.BOTH in known or not missing else missing[0]
        last = next((r for r in reversed(rows) if r["item"] == item.key and r["hands"] == hands), None)
        bpm = next_tempo(last["bpm"], last["rating"]) if last else 60
        octaves = f"{goal.octaves} octave{'s' if goal.octaves > 1 else ''}"
        return Action(SCALES, goal.id, item.title(self.naming),
                      f"{scales.HAND_TITLES[hands]} · {octaves} · {bpm} bpm",
                      {"key": item.key, "hands": hands, "octaves": goal.octaves, "bpm": bpm})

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
            return Action(CHOOSE, goal.id, goal.title, "Choisissez d'abord un morceau à apprendre.",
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
        if goal is None or summary.answered < MIN_ANSWERS:
            return None
        if goal.kind == RHYTHM:
            return _rhythm_outcome(goal, summary.accuracy)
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
            return Outcome(goal.id, verdict, "Encore un petit exercice sur ces notes avant de "
                                             "continuer.")
        data["redo"].pop(goal.id, None)
        return Outcome(goal.id, verdict, "Ces notes reviennent : vous reprenez le parcours.")

    def _after_step(self, goal, config: dict, task: str, verdict: str, summary, data: dict) -> Outcome:
        name, octaves, level = config["path"], config["octaves"], config["level"]
        track = track_for(name, octaves)
        key = _track_key(task, octaves, name)
        unlocked = saved_levels(self.storage, task, octaves)
        expected = max(unlocked.get(name, 0), data["ahead"].get(key, 0))
        if verdict == FAST:
            data["redo"].pop(goal.id, None)
            if level + 1 > unlocked.get(name, 0):
                unlocked[name] = level + 1
                self.storage.set(progress_key(task, octaves), unlocked)
            if level > expected:
                return Outcome(goal.id, verdict, "Test réussi : vous passez directement à la suite.")
            # La dernière étape réunit toutes les notes : elle n'est jamais sautée.
            if not goal.id.startswith("landmarks") and level + 2 < len(track.levels):
                data["ahead"][key] = level + 2
                data["skips"] = [*data["skips"], self.today.isoformat()][-50:]
                return Outcome(goal.id, verdict, f"Vous sautez une étape : les notes de « "
                               f"{track.levels[level + 1].title} » arriveront avec les suivantes.",
                               skipped=True)
            return Outcome(goal.id, verdict, "Étape acquise en une seule fois.")
        if level > expected:
            return Outcome(goal.id, verdict, "Pas encore : le parcours reprend étape par étape.")
        if verdict == STEADY:
            if unlocked.get(name, 0) > level:
                return Outcome(goal.id, verdict, "Étape acquise.")
            return Outcome(goal.id, verdict, "C'est juste. Refaites l'étape pour répondre sans "
                                             "hésiter.")
        data["ahead"].pop(key, None)  # trop vite : on revient à l'étape sautée
        if task == READ:
            missed: dict[tuple, int] = {}
            for q in summary.questions:
                if not q.first_try_correct:
                    note = q.clef, q.note.step
                    missed[note] = missed.get(note, 0) + 1
            data["redo"][goal.id] = [list(n) for n in sorted(missed, key=lambda n: -missed[n])[:MAX_REDO]]
            return Outcome(goal.id, verdict, "Un exercice court sur les notes ratées vient d'abord.")
        return Outcome(goal.id, verdict, "Refaites l'étape à votre rythme, la justesse d'abord.")

    # ------------------------------------------------------- séance du jour
    def session(self, subject: str, count: int) -> list[Action]:
        """Jusqu'à ``count`` étapes différentes à enchaîner aujourd'hui (sans choix de morceau)."""
        goals = self.open_goals(subject)
        actions = [a for a in map(self.action, goals) if a and a.kind != CHOOSE]
        if subject == PIANO:  # une gamme, un passage
            actions = _one_of_each(actions)
            # Une seule étape : le morceau d'abord. Deux : la gamme échauffe.
            actions.sort(key=lambda a: (a.kind == PASSAGE) == (count > 1))
            return actions[:count]
        lesson_goals = [g for g in goals if g.goal.kind == LESSON]
        lessons = [a for g in lesson_goals
                   for a in (self.lesson(g, n) for n in range(g.goal.total)) if a]
        others = _one_of_each([a for a in actions if a.kind != LESSON])
        # Leçon et exercice en alternance : comprendre, puis s'entraîner.
        out: list[Action] = []
        while len(out) < count and (lessons or others):
            source = lessons if lessons and (len(out) % 2 == 0 or not others) else others
            out.append(source.pop(0))
        return out


def _track_key(task: str, octaves: int, track: str) -> str:
    return f"{task}:{octaves}:{track}"


def _easy_streak(ratings: list[int]) -> bool:
    return len(ratings) >= EASY_STREAK and all(r == EASY for r in ratings[-EASY_STREAK:])


def _one_of_each(actions: list[Action]) -> list[Action]:
    seen, out = set(), []
    for a in actions:
        if a.kind not in seen:
            seen.add(a.kind)
            out.append(a)
    return out


def _rhythm_outcome(goal, accuracy: float) -> Outcome:
    if accuracy >= levels.RHYTHM_FAST:
        return Outcome(goal.id, FAST, "Une seule séance suffit : rythmes acquis.")
    if accuracy >= RHYTHM_PROMOTION:
        return Outcome(goal.id, STEADY, "Bonne séance. Il en faut deux comme celle-ci.")
    return Outcome(goal.id, SHAKY, "Refaites la séance : comptez à voix haute avant de frapper.")
