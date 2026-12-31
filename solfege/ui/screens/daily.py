"""Séance du jour : les prochaines étapes du parcours, en deux parties (solfège et piano)."""
from datetime import date

from kivy.graphics import Color, Rectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.widget import Widget

from ...core import common_options, daily, theory
from ...core.exercise import NOTES, READ, TIMED, ExerciseConfig
from ...core.i18n import Table, tr
from ...core.levels import PASSAGE, PIANO, SOLFEGE, SPEED
from ...core.levels import NOTES as NOTES_GOAL
from ...core.mastery import note_mastery, weakest
from ...core.notes import Note, note_range
from ...core.pieces import BOTH, HAND_TITLES
from .. import theme
from ..widgets import Card, DoneMark, ModeIcon, app, primary, secondary
from .base import ScrollScreen, label, section
from .journey import describe, icon, launch, open_journey, readable
from .pieces import open_book, passage_title, text_column
from .theory import LessonRow

KEY = "daily_session"
TITLES = Table({SOLFEGE: "Séance de solfège", PIANO: "Séance de piano"})
STEP_ICONS = {daily.NOTES: "count", daily.SPEED: "timed", daily.PASSAGE: "piano"}
STEP_KINDS = {NOTES_GOAL: daily.NOTES, SPEED: daily.SPEED, PASSAGE: daily.PASSAGE}


def _notes_config():
    """Dernière configuration de lecture utilisée (clés, étendue, armure), en adaptatif."""
    stored = app().storage.get(f"config_{TIMED}")
    cfg = ExerciseConfig.from_dict(stored) if stored else ExerciseConfig()
    cfg.mode, cfg.task = TIMED, READ
    common_options.apply(cfg, common_options.load(app().storage))
    cfg.content = NOTES
    cfg.adaptive, cfg.score_id, cfg.path = True, 0, ""
    return cfg


def _step(action):
    """Étape de la séance pour une étape du parcours."""
    if action.kind == PASSAGE:
        p = open_book().track(action.params["passage"], action.params["hand"])
        texts = {"piece": action.title, "hand": p["hand"],
                 "place": passage_title(p, app().load_score(p["score_id"]))}
    else:
        texts = {"title": action.title, "detail": describe(action)}
    return STEP_KINDS[action.kind], {**texts, "icon": icon(action),
                                     "params": {"journey": action.kind, "goal": action.goal,
                                                **action.params}}


def _review():
    """Parcours de solfège terminé : les notes les moins sûres."""
    a = app()
    cfg = _notes_config()
    allowed = {(clef, n.step) for clef in cfg.clefs for n in note_range(clef, cfg.octaves)}
    mastery = note_mastery(a.storage.answer_rows(task=READ))
    names = ", ".join(Note(step).label(a.naming) for _, step in weakest(mastery, 3, allowed))
    return daily.NOTES, {"detail": tr("À revoir : {names}", names=names) if names else tr("Lecture de notes"),
                         "params": {}}


def _update(steps, path):
    """Solfège commencé : les exercices pas encore faits suivent le parcours, qui a pu avancer. Leur
    durée ne change pas."""
    waiting = [s for s in steps if not s["done"] and s["params"].get("journey")]
    actions = path.session(SOLFEGE, len(waiting))
    for step, action in zip(waiting, actions):
        kind, detail = _step(action)
        step.pop("title", None)
        step.update(kind=kind, **detail)
    return steps


def _part(part, minutes, path):
    """Étapes d'une partie : le parcours, puis des révisions s'il est terminé."""
    actions = path.session(part, daily.step_count(part, minutes))
    if part == PIANO:
        return daily.compose(minutes, [_step(x) for x in actions if readable(x)])
    if not actions and path.waits_for_lesson():
        return []  # rien à lire avant la première leçon, proposée juste en dessous
    return daily.compose(minutes, [_step(x) for x in actions] or [_review()])


def todays_session(path=None):
    """Séance du jour. Une partie commencée garde ses durées ; l'autre suit le parcours et les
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
        path = path or open_journey()
        if daily.started(saved, part):
            kept = [s for _, s in daily.part_steps(saved, part)]
            steps += _update(kept, path) if part == SOLFEGE else kept
        else:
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
        state = path.goal(params["goal"])
        action = path.action(state) if state and not state.done else None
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


def part_done(session, part):
    """Partie terminée ; une partie sans étape (pas encore de morceau à apprendre) ne l'est pas."""
    return bool(daily.part_steps(session, part)) and daily.next_step(session, part) is None


def separator(height):
    """Trait fin, en bas d'un espace de hauteur ``height``."""
    line = Widget(size_hint_y=None, height=height)
    with line.canvas:
        Color(*theme.BORDER)
        rect = Rectangle()
    line.bind(pos=lambda w, _: setattr(rect, "pos", (w.x, w.y)),
              size=lambda w, _: setattr(rect, "size", (w.width, dp(1))))
    return line


class DailyScreen(ScrollScreen):
    """La partie choisie sur l'accueil, sans accès à l'autre : le solfège se fait sans piano sous
    la main."""

    title = "Séance du jour"  # remplacé par ``TITLES`` à l'ouverture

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
        self.topbar.title = TITLES[self.part]
        current = daily.next_step(session, self.part)
        if part_done(session, self.part):
            card = Card(bg=theme.GOOD_SOFT, orientation="horizontal", spacing=dp(12))
            card.add_widget(DoneMark(size_hint=(None, None), size=(dp(24), dp(24)),
                                     pos_hint={"center_y": 0.5}))
            card.add_widget(label(tr("Séance terminée, bravo !"), size="18sp", bold=True,
                                  color=theme.GOOD, pos_hint={"center_y": 0.5}))
            c.add_widget(card)
        elif current is not None:
            c.add_widget(label(tr("Aujourd'hui · {n} min", n=daily.part_minutes(session, self.part)),
                               size="15sp", bold=True, color=theme.MUTED))
        steps = daily.part_steps(session, self.part)
        if steps and all("piece" in s for _, s in steps):
            for piece, hands in daily.piece_groups(steps):
                c.add_widget(self._piece_card(piece, hands, current))
        else:  # solfège, ou séance de piano commencée avant les cartes par morceau
            for i, step in steps:
                c.add_widget(self._card(i, step, i == current))
        if self.part == PIANO and not any(s["kind"] == daily.PASSAGE for _, s in steps):
            card = Card()
            card.add_widget(label(tr("Choisissez un morceau à apprendre : la séance comprendra "
                                     "ses passages."), size="14sp", color=theme.MUTED))
            card.add_widget(secondary(tr("Choisir un morceau"), lambda: a.go("library"), height=dp(48),
                                      icon="piano"))
            c.add_widget(card)
        elif not steps:
            card = Card()
            card.add_widget(label(tr("Vos premiers exercices s'ouvriront après la leçon sur la "
                                     "clé de sol ou la clé de fa."), size="14sp", color=theme.MUTED))
            c.add_widget(card)
        if lessons:
            self._add_lessons(lessons)
        if current is not None:
            begun = any(s["done"] for _, s in steps)
            if self.part == PIANO:
                text = tr("Continuer le piano") if begun else tr("Commencer le piano")
            else:
                text = tr("Continuer le solfège") if begun else tr("Commencer le solfège")
            self.set_footer(primary(text, lambda: start_step(current), height=dp(54),
                                    icon="play"))
        elif not steps and lessons:
            first = lessons[0].params["lesson"]
            self.set_footer(primary(tr("Commencer la leçon"), lambda: open_lesson_beside(first),
                                    height=dp(54), icon="play"))
        else:
            self.set_footer(primary(tr("Accueil"), lambda: a.go("home", history=False), height=dp(54),
                                    icon="home"))

    def _add_lessons(self, lessons):
        """Prochaines leçons, sous un trait : elles ne font pas partie de la séance."""
        c = self.content
        c.add_widget(separator(dp(17)))
        head = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(2))
        head.bind(minimum_height=head.setter("height"))
        head.add_widget(section(tr("Leçons à côté de la séance"), "book"))
        head.add_widget(label(tr("Pour comprendre ce que vous lisez. Leur durée ne compte pas dans "
                                 "votre objectif."), size="13sp", color=theme.MUTED))
        c.add_widget(head)
        best = theory.Progress(app().storage).best()
        numbers = {lesson.id: i for i, lesson in enumerate(theory.LESSONS, 1)}
        for action in lessons:
            key = action.params["lesson"]
            c.add_widget(LessonRow(numbers[key], theory.BY_ID[key], best.get(key),
                                   on_open=lambda k=key: open_lesson_beside(k)))

    def _piece_card(self, piece, hands, current):
        """Passages d'un même morceau : son nom et la main ne sont écrits qu'une fois."""
        card = Card()
        rows = [row for _, group in hands for row in group]
        done = all(s["done"] for _, s in rows)
        head = BoxLayout(size_hint_y=None, spacing=dp(12))
        head.bind(minimum_height=head.setter("height"))
        head.add_widget(ModeIcon(kind=STEP_ICONS[daily.PASSAGE], pos_hint={"center_y": 0.5},
                                 color=theme.GOOD if done else None,
                                 tile=theme.GOOD_SOFT if done else None))
        texts = [label(piece, size="18sp", bold=True)]
        if len(hands) == 1:
            texts.append(label(HAND_TITLES[hands[0][0]], size="14sp", color=theme.MUTED))
        head.add_widget(text_column(*texts))
        card.add_widget(head)
        for hand, group in hands:
            card.add_widget(separator(dp(1)))
            if len(hands) > 1:
                card.add_widget(label(HAND_TITLES[hand], size="13sp", bold=True, color=theme.MUTED))
            for index, step in group:
                card.add_widget(self._passage_row(index, step, index == current))
        return card

    @staticmethod
    def _passage_row(index, step, current):
        row = BoxLayout(size_hint_y=None, spacing=dp(12))
        row.bind(minimum_height=row.setter("height"))
        detail = f"{step['minutes']} min"
        if step["params"].get("bpm"):
            detail += f" · {step['params']['bpm']} bpm"
        row.add_widget(text_column(label(step["place"], size="15sp", bold=True),
                                   label(detail, size="13sp", color=theme.MUTED)))
        if step["done"]:
            row.add_widget(DoneMark(size_hint=(None, None), size=(dp(84), dp(36)),
                                    pos_hint={"center_y": 0.5}))
        elif current:
            row.add_widget(label(tr("À suivre"), size="14sp", bold=True, color=theme.ACCENT,
                                 halign="center", height=dp(36), size_hint_x=None, width=dp(84),
                                 pos_hint={"center_y": 0.5}))
        else:
            row.add_widget(secondary(tr("Lancer"), lambda: start_step(index), height=dp(36),
                                     font_size="13sp", size_hint_x=None, width=dp(84),
                                     pos_hint={"center_y": 0.5}))
        return row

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
        side.add_widget(DoneMark() if done else
                        label(f"{step['minutes']} min", size="14sp", bold=True, halign="center",
                              height=dp(24)))
        if not done and not current:
            side.add_widget(secondary(tr("Lancer"), lambda: start_step(index), height=dp(34),
                                      font_size="12sp"))
        card.add_widget(side)
        return card
