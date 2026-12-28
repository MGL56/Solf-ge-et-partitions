"""Séance du jour : les prochaines étapes du parcours, en deux parties (solfège et piano)."""
from datetime import date

from kivy.graphics import Color, Rectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.widget import Widget

from ...core import daily, theory
from ...core.exercise import NOTES, READ, TIMED, ExerciseConfig
from ...core.levels import PASSAGE, PIANO, SOLFEGE, SPEED, SUBJECT_TITLES
from ...core.levels import NOTES as NOTES_GOAL
from ...core.mastery import note_mastery, weakest
from ...core.notes import Note, note_range
from ...core.pieces import BOTH
from ...core.practice import PIECE
from ...core.storage import SOLFEGE as SOLFEGE_PLAN
from .. import theme
from ..widgets import Card, ModeIcon, Segmented, app, primary, secondary
from .base import ScrollScreen, label, section
from .journey import describe, icon, launch, open_journey, readable
from .pieces import open_book
from .theory import LessonRow

KEY = "daily_session"
STEP_ICONS = {daily.NOTES: "count", daily.SPEED: "timed", daily.PASSAGE: "piano"}
STEP_KINDS = {NOTES_GOAL: daily.NOTES, SPEED: daily.SPEED, PASSAGE: daily.PASSAGE}


def _notes_config():
    """Dernière configuration de lecture utilisée (clés, étendue, armure), en adaptatif."""
    stored = app().storage.get(f"config_{TIMED}")
    cfg = ExerciseConfig.from_dict(stored) if stored else ExerciseConfig()
    cfg.mode, cfg.task, cfg.content = TIMED, READ, NOTES
    cfg.adaptive, cfg.score_id, cfg.path = True, 0, ""
    return cfg


def _step(action):
    """Étape de la séance pour une étape du parcours."""
    title = ({"title": action.title} if action.kind in (NOTES_GOAL, SPEED) else {})
    detail = describe(action)
    if action.kind == PASSAGE:
        detail = f"{action.title} · {detail}"
    return STEP_KINDS[action.kind], {**title, "detail": detail, "icon": icon(action),
                                     "params": {"journey": action.kind, "goal": action.goal,
                                                **action.params}}


def _review():
    """Parcours de solfège terminé : les notes les moins sûres."""
    a = app()
    cfg = _notes_config()
    allowed = {(clef, n.step) for clef in cfg.clefs for n in note_range(clef, cfg.octaves)}
    mastery = note_mastery(a.storage.answer_rows(task=READ))
    names = ", ".join(Note(step).label(a.naming) for _, step in weakest(mastery, 3, allowed))
    return daily.NOTES, {"detail": f"À revoir : {names}" if names else "Lecture de notes",
                         "params": {}}


def _part(part, minutes, path):
    """Étapes d'une partie : le parcours, puis des révisions s'il est terminé."""
    actions = path.session(part, daily.step_count(part, minutes))
    if part == PIANO:
        return daily.compose(minutes, [_step(x) for x in actions if readable(x)])
    if not actions and path.waits_for_lesson():
        return []  # rien à lire avant la première leçon, proposée juste en dessous
    return daily.compose(minutes, [_step(x) for x in actions] or [_review()])


def todays_session(path=None):
    """Séance du jour. Une partie commencée ne change plus ; l'autre suit le parcours et les
    objectifs du planning."""
    a = app()
    today = date.today().isoformat()
    saved = a.storage.get(KEY)
    if not saved or saved["day"] != today:
        saved = {"day": today, "steps": []}
    has_pieces = any(a.load_score(p["score_id"]) for p in open_book().pieces())
    minutes = daily.targets(a.plan, a.piece_plan, has_pieces)
    steps = []
    for part in daily.PARTS:
        if daily.started(saved, part):
            steps += [s for _, s in daily.part_steps(saved, part)]
        else:
            path = path or open_journey()
            steps += _part(part, minutes[part], path)
    session = {"day": today, "steps": steps}
    a.storage.set(KEY, session)
    return session


def mark_done(index):
    session = app().storage.get(KEY)
    if session and index < len(session["steps"]):
        session["steps"][index]["done"] = True
        app().storage.set(KEY, session)


def start_step(index):
    a = app()
    step = a.storage.get(KEY)["steps"][index]
    params, minutes = step["params"], step["minutes"]
    a.daily_index = index
    kind = params.get("journey")
    if kind == PASSAGE or step["kind"] == daily.PASSAGE:
        if not a.open_passage(params["passage"], params.get("hand", BOTH), minutes,
                              params.get("bpm")):
            # Passage supprimé depuis le début de la séance : on prend le suivant du carnet.
            p = open_book().next()
            if p is None or not a.open_passage(p["id"], p["hand"], minutes):
                mark_done(index)
                a.daily_index = None
                a.sm.get_screen("daily").refresh()
    elif kind:
        # Le parcours a pu avancer depuis la composition de la séance.
        path = open_journey()
        state = next(g for subject in path.states.values() for goals in subject.levels
                     for g in goals if g.goal.id == params["goal"])
        action = path.action(state) if not state.done else None
        launch(kind, action.params if action else params, params["goal"], minutes)
    else:
        cfg = _notes_config()
        cfg.duration_s = minutes * 60
        a.start_exercise(cfg)


def open_lesson_beside(lesson_id):
    """Leçon proposée sous les exercices : on revient ensuite à la séance."""
    a = app()
    a.daily_index = daily.BESIDE  # avant l'ouverture : la leçon s'affiche autrement
    a.open_lesson(lesson_id)


def part_label(session, part):
    title = SUBJECT_TITLES[part]
    if not daily.part_steps(session, part):  # pas encore de morceau à apprendre
        return title
    if daily.next_step(session, part) is None:
        return f"{title} · fait"
    return f"{title} · {daily.part_minutes(session, part)} min"


class DailyScreen(ScrollScreen):
    """Une partie à la fois : le solfège se fait sans piano sous la main."""

    title = "Séance du jour"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.part = SOLFEGE

    def open(self, part):
        self.part = part

    def on_pre_enter(self, *_):
        app().daily_index = None
        self.refresh()

    def refresh(self):
        a = app()
        path = open_journey()
        session = todays_session(path)
        lessons = path.lessons_beside(daily.LESSONS_BESIDE) if self.part == SOLFEGE else []
        c = self.content
        c.clear_widgets()
        parts = Segmented(options=[(p, part_label(session, p)) for p in daily.PARTS],
                          value=self.part)
        parts.bind(value=self._set_part)
        c.add_widget(parts)
        current = daily.next_step(session, self.part)
        if current is None and daily.part_steps(session, self.part):
            card = Card(bg=theme.GOOD_SOFT)
            card.add_widget(label(f"{SUBJECT_TITLES[self.part]} : séance terminée, bravo !",
                                  size="18sp", bold=True, color=theme.GOOD, halign="center"))
            c.add_widget(card)
        steps = daily.part_steps(session, self.part)
        for i, step in steps:
            c.add_widget(self._card(i, step, i == current))
        if self.part == PIANO and not any(s["kind"] == daily.PASSAGE for _, s in steps):
            card = Card()
            card.add_widget(label("Choisissez un morceau à apprendre : la séance comprendra "
                                  "ses passages.", size="14sp", color=theme.MUTED))
            card.add_widget(secondary("Apprendre un morceau", lambda: a.go("pieces"), height=dp(48)))
            c.add_widget(card)
        elif not steps:
            card = Card()
            card.add_widget(label("Vos premiers exercices s'ouvriront après la leçon sur la "
                                  "clé de sol ou la clé de fa.", size="14sp", color=theme.MUTED))
            c.add_widget(card)
        elif not daily.started(session, self.part):
            c.add_widget(secondary("Changer la durée dans le planning", self._open_plan,
                                   height=dp(46), font_size="13sp"))
        if lessons:
            self._add_lessons(lessons)
        other = next(p for p in daily.PARTS if p != self.part)
        name = SUBJECT_TITLES[self.part].lower()
        if current is not None:
            verb = "Continuer" if any(s["done"] for _, s in steps) else "Commencer"
            self.set_footer(primary(f"{verb} le {name}", lambda: start_step(current), height=dp(54)))
        elif not steps and lessons:
            first = lessons[0].params["lesson"]
            self.set_footer(primary("Commencer la leçon", lambda: open_lesson_beside(first),
                                    height=dp(54)))
        elif daily.next_step(session, other) is not None:
            buttons = BoxLayout(spacing=dp(8), size_hint_y=None, height=dp(54))
            buttons.add_widget(secondary("Accueil", lambda: a.go("home", history=False),
                                         height=dp(54)))
            buttons.add_widget(primary(part_label(session, other),
                                       lambda: self._set_part(None, other), height=dp(54)))
            self.set_footer(buttons)
        else:
            self.set_footer(primary("Accueil", lambda: a.go("home", history=False), height=dp(54)))

    def _add_lessons(self, lessons):
        """Prochaines leçons, sous un trait : elles ne font pas partie de la séance."""
        c = self.content
        line = Widget(size_hint_y=None, height=dp(17))
        with line.canvas:
            Color(*theme.BORDER)
            rect = Rectangle()
        line.bind(pos=lambda w, _: setattr(rect, "pos", (w.x, w.y)),
                  size=lambda w, _: setattr(rect, "size", (w.width, dp(1))))
        c.add_widget(line)
        head = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(2))
        head.bind(minimum_height=head.setter("height"))
        head.add_widget(section("Leçons à côté de la séance"))
        head.add_widget(label("Pour comprendre ce que vous lisez. Leur durée ne compte pas dans "
                              "votre objectif.", size="13sp", color=theme.MUTED))
        c.add_widget(head)
        best = theory.Progress(app().storage).best()
        numbers = {lesson.id: i for i, lesson in enumerate(theory.LESSONS, 1)}
        for action in lessons:
            key = action.params["lesson"]
            c.add_widget(LessonRow(numbers[key], theory.BY_ID[key], best.get(key),
                                   on_open=lambda k=key: open_lesson_beside(k)))

    def _set_part(self, _w, value):
        self.part = value
        self.refresh()

    def _open_plan(self):
        a = app()
        a.sm.get_screen("plan").tab.value = (
            PIECE if self.part == PIANO and a.piece_plan.since else SOLFEGE_PLAN)
        a.go("plan")

    def _card(self, index, step, current):
        card = Card(orientation="horizontal", spacing=dp(12))
        done = step["done"]
        card.add_widget(ModeIcon(kind=step.get("icon", STEP_ICONS[step["kind"]]), pos_hint={"center_y": 0.5},
                                 color=theme.GOOD if done else None,
                                 tile=theme.GOOD_SOFT if done else None))
        texts = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(4),
                          pos_hint={"center_y": 0.5})
        texts.bind(minimum_height=texts.setter("height"))
        texts.add_widget(label(step.get("title", daily.STEP_TITLES[step["kind"]]), size="16sp", bold=True))
        texts.add_widget(label(step["detail"], size="13sp", color=theme.MUTED))
        card.add_widget(texts)
        side = BoxLayout(orientation="vertical", size_hint=(None, None), size=(dp(76), dp(24) if done or current else dp(58)),
                         pos_hint={"center_y": 0.5})
        side.add_widget(label("Fait" if done else f"{step['minutes']} min", size="14sp", bold=True,
                              color=theme.GOOD if done else theme.INK, halign="center", height=dp(24)))
        if not done and not current:
            side.add_widget(secondary("Lancer", lambda: start_step(index), height=dp(34),
                                      font_size="12sp"))
        card.add_widget(side)
        return card
