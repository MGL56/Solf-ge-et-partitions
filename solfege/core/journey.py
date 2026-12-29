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

from . import levels, theory
from .exercise import READ, SCROLL, TIMED
from .i18n import tr
from .levels import LESSON, NOTES, PASSAGE, PIANO, SOLFEGE, SPEED, GoalState
from .mastery import SPEED_TARGETS
from .notes import BASS, TREBLE
from .path import level_notes, new_notes, progress_key, saved_levels, track_for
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
SPEED_READY = 0.5  # part des notes à savoir avant la rapidité
SPEED_S = {TIMED: 60, SCROLL: 90}
START_SPEED = 0.6  # défilement : part de la vitesse visée, au début
CHOOSE = "choose"  # aucun morceau à travailler : il faut en choisir un

# Leçon à connaître avant de lire dans une clé.
NEEDS = {TREBLE: "treble", BASS: "bass"}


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
        return {"ahead": {}, "redo": {}, "skips": [], **self.storage.get(KEY, {})}

    def skips(self) -> int:
        """Étapes de solfège sautées ces derniers jours."""
        since = (self.today - timedelta(days=SKIP_DAYS - 1)).isoformat()
        return sum(day >= since for day in self._data()["skips"])

    # ------------------------------------------------------ prochaine étape
    def _ready(self, state: GoalState) -> bool:
        """Faux tant que la leçon qui explique l'exercice n'est pas acquise, ou que les notes ne
        sont pas encore connues pour la rapidité ; sauf si la personne en sait déjà une partie."""
        if state.count > 0:
            return True
        subject = self.states[levels.SUBJECT_OF[state.goal.id]]
        # La rapidité s'ouvre quand la moitié des notes sont sues. Ce qui est dans un niveau terminé
        # ou passé est supposé connu.
        ahead = {g.goal.id for goals in subject.levels[subject.passed:] for g in goals
                 if g.share < SPEED_READY}
        if ahead.intersection(state.goal.after):
            return False
        lessons = {NEEDS[clef] for clef in state.goal.clefs}
        # Ces leçons sont au niveau 1 : une fois passé, la personne sait lire les clés.
        return lessons <= self.lessons or subject.passed > 0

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
        if kind == SPEED:
            return self._speed(state)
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
        level = last if test else min(last, self._level(goal, track, unlocked, data))
        params = {"track": track.key, "task": goal.task, "octaves": track.octaves, "level": level,
                  "last": last, "count": max(SESSION_NOTES, 2 * len(level_notes(track, level)))}
        redo = data["redo"].get(goal.id)
        if redo and not test:
            params.update(focus=redo, count=REDO_NOTES)
            detail = tr("Un exercice court sur les notes ratées la dernière fois.")
        elif test:
            detail = tr("Toutes les notes de l'objectif, en une fois.")
        elif last == 0:
            detail = goal.hint
        else:
            detail = tr("Étape {level} sur {last} : {title}", level=level + 1, last=last + 1, title=track.levels[level].title)
        return Action(NOTES, goal.id, goal.title, detail, params)

    def _level(self, goal, track, unlocked: dict, data: dict) -> int:
        """Étape à travailler : la suivante, plus loin si on avance vite ou si des niveaux ont été
        passés (leurs notes sont supposées connues)."""
        state = self.states[levels.SUBJECT_OF[goal.id]]
        known = {note for index in state.skipped if index < state.index
                 for g in state.levels[index] if g.goal.kind == NOTES and g.goal.task == goal.task
                 for clef in g.goal.clefs
                 for note in level_notes(track_for(clef, g.goal.octaves), 0 if g.goal.id.startswith(
                     "landmarks") else len(track_for(clef, g.goal.octaves).levels) - 1)}
        start = 0
        if known.intersection(level_notes(track, len(track.levels) - 1)):
            start = next((i for i in range(len(track.levels))
                          if known.isdisjoint(new_notes(track, i))), 0)
        ahead = data["ahead"].get(_track_key(goal.task, goal.octaves, track.key), 0)
        return max(unlocked.get(track.key, 0), ahead, start)

    # ------------------------------------------------------------- rapidité
    def _speed(self, state: GoalState) -> Action:
        goal = state.goal
        params = {"mode": goal.mode, "clefs": list(goal.clefs), "octaves": goal.octaves,
                  "landmarks": goal.landmarks}
        if goal.mode == TIMED:
            detail = tr("Chrono · objectif {total} notes par minute", total=goal.total)
        elif goal.mode == SCROLL:
            params["npm"] = npm = self._scroll_speed(goal)
            detail = tr("{npm} notes par minute · objectif {total}", npm=npm, total=goal.total)
        else:
            detail = tr("Trois vies · objectif {total} notes", total=goal.total)
        if goal.mode in SPEED_S:
            params["seconds"] = SPEED_S[goal.mode]
        return Action(SPEED, goal.id, goal.title, detail, params)

    def _scroll_speed(self, goal) -> int:
        """Vitesse de défilement réglée sur la dernière séance, sans dépasser l'objectif ; celle
        choisie à la main pendant l'exercice est gardée telle quelle."""
        rows = levels.Facts(self.storage).speed_sessions(goal)
        if rows and "scroll_average" in rows[-1]["config"]:
            return rows[-1]["config"]["scroll_npm"]
        rows = [s for s in rows if s["answered"] >= levels.MIN_SPEED_ANSWERS]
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
                           title=tr("Objectif atteint"))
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
        name, octaves, level = config["path"], config["octaves"], config["level"]
        track = track_for(name, octaves)
        key = _track_key(task, octaves, name)
        unlocked = saved_levels(self.storage, task, octaves)
        expected = self._level(goal, track, unlocked, data)
        if verdict == FAST:
            data["redo"].pop(goal.id, None)
            if level + 1 > unlocked.get(name, 0):
                unlocked[name] = level + 1
                self.storage.set(progress_key(task, octaves), unlocked)
            if level > expected:
                return Outcome(goal.id, verdict, tr("Test réussi : vous passez directement à la suite."))
            # La dernière étape réunit toutes les notes : elle n'est jamais sautée.
            if not goal.id.startswith("landmarks") and level + 2 < len(track.levels):
                data["ahead"][key] = level + 2
                data["skips"] = [*data["skips"], self.today.isoformat()][-50:]
                return Outcome(goal.id, verdict, tr(
                    "Vous sautez une étape : les notes de « {title} » arriveront avec les "
                    "suivantes.", title=track.levels[level + 1].title),
                               skipped=True)
            return Outcome(goal.id, verdict, tr("Étape acquise en une seule fois."))
        if level > expected:
            return Outcome(goal.id, verdict, tr("Pas encore : le parcours reprend étape par étape."))
        if verdict == STEADY:
            if unlocked.get(name, 0) > level:
                return Outcome(goal.id, verdict, tr("Étape acquise."))
            return Outcome(goal.id, verdict, tr("C'est juste. Refaites l'étape pour répondre sans "
                                                "hésiter."))
        data["ahead"].pop(key, None)  # trop vite : on revient à l'étape sautée
        if task == READ:
            missed: dict[tuple, int] = {}
            for q in summary.questions:
                if not q.first_try_correct:
                    note = q.clef, q.note.step
                    missed[note] = missed.get(note, 0) + 1
            data["redo"][goal.id] = [list(n) for n in sorted(missed, key=lambda n: -missed[n])[:MAX_REDO]]
            return Outcome(goal.id, verdict, tr("Un exercice court sur les notes ratées vient d'abord."))
        return Outcome(goal.id, verdict, tr("Refaites l'étape à votre rythme, la justesse d'abord."))

    # ------------------------------------------------------- séance du jour
    def session(self, subject: str, count: int) -> list[Action]:
        """Jusqu'à ``count`` exercices différents à enchaîner aujourd'hui (sans choix de morceau).
        Les leçons n'en font pas partie : voir ``lessons_beside``."""
        if subject == PIANO:
            return self._passages(count)
        goals = self.open_goals(subject)
        queues = {kind: [self.action(g) for g in goals if g.goal.kind == kind]
                  for kind in (NOTES, SPEED)}
        # Le plus utile d'abord entre les notes et la rapidité, puis chacun son tour.
        turns = list(dict.fromkeys(g.goal.kind for g in goals if g.goal.kind in queues))
        out: list[Action] = []
        while len(out) < count and any(queues.values()):
            for kind in turns:
                if queues[kind] and len(out) < count:
                    out.append(queues[kind].pop(0))
        return out

    def lessons_beside(self, count: int) -> list[Action]:
        """Prochaines leçons, proposées à côté de la séance du jour sans en faire partie."""
        lessons = (self.lesson(g, n) for g in self.open_goals(SOLFEGE) if g.goal.kind == LESSON
                   for n in range(g.goal.total))
        return [a for a in lessons if a][:count]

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


def _track_key(task: str, octaves: int, track: str) -> str:
    return f"{task}:{octaves}:{track}"


def _easy_streak(ratings: list[int]) -> bool:
    return len(ratings) >= EASY_STREAK and all(r == EASY for r in ratings[-EASY_STREAK:])
