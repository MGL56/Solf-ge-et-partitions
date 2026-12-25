"""Séance du jour : les prochaines étapes du parcours, en deux parties (solfège et piano)."""
from datetime import date

from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout

from ...core import daily
from ...core.exercise import NOTES, READ, TIMED, ExerciseConfig
from ...core.levels import LESSON, PASSAGE, PIANO, RHYTHM, SCALES, SOLFEGE, SUBJECT_TITLES
from ...core.levels import NOTES as NOTES_GOAL
from ...core.mastery import note_mastery, weakest
from ...core.notes import Note, note_range
from ...core.pieces import BOTH
from ...core.rhythm import LEVEL_TITLES
from ...core.scales import ScaleLog, pick_of_the_day
from .. import theme
from ..widgets import Card, ModeIcon, Segmented, app, primary, secondary
from .base import ScrollScreen, label
from .journey import ICONS, describe, launch, open_journey
from .pieces import open_book

KEY = "daily_session"
STEP_ICONS = {daily.LESSON: "book", daily.WARMUP: "scales", daily.NOTES: "count",
              daily.RHYTHM: "rhythm", daily.PASSAGE: "piano"}
STEP_KINDS = {LESSON: daily.LESSON, NOTES_GOAL: daily.NOTES,
              RHYTHM: daily.RHYTHM, SCALES: daily.WARMUP, PASSAGE: daily.PASSAGE}


def _notes_config():
    """Dernière configuration de lecture utilisée (clés, étendue, armure), en adaptatif."""
    stored = app().storage.get(f"config_{TIMED}")
    cfg = ExerciseConfig.from_dict(stored) if stored else ExerciseConfig()
    cfg.mode, cfg.task, cfg.content = TIMED, READ, NOTES
    cfg.adaptive, cfg.score_id, cfg.path = True, 0, ""
    return cfg


def _step(action):
    """Étape de la séance pour une étape du parcours."""
    title = ({"title": action.title} if action.kind == NOTES_GOAL else {})
    detail = describe(action)
    if action.kind in (PASSAGE, SCALES):
        detail = f"{action.title} · {detail}"
    elif action.kind in (LESSON, RHYTHM):
        detail = action.title
    return STEP_KINDS[action.kind], {**title, "detail": detail, "icon": ICONS[action.kind],
                                     "params": {"journey": action.kind, "goal": action.goal,
                                                **action.params}}


def _solfege_reviews():
    """Parcours de solfège terminé : les notes les moins sûres, puis du rythme."""
    a = app()
    cfg = _notes_config()
    allowed = {(clef, n.step) for clef in cfg.clefs for n in note_range(clef, cfg.octaves)}
    mastery = note_mastery(a.storage.answer_rows(task=READ))
    names = ", ".join(Note(step).label(a.naming) for _, step in weakest(mastery, 3, allowed))
    rhythm = a.storage.get("config_rhythm", {"bpm": 70, "level": 1})
    results = [(s["config"].get("level"), s["correct"] / s["answered"])
               for s in a.storage.recent_sessions(100) if s["mode"] == "rhythm" and s["answered"]]
    level = daily.rhythm_level(rhythm["level"], results)
    return [(daily.NOTES, {"detail": f"À revoir : {names}" if names else "Lecture de notes",
                           "params": {}}),
            (daily.RHYTHM, {"detail": f"{LEVEL_TITLES[level]} · {rhythm['bpm']} bpm",
                            "params": {"level": level, "bpm": rhythm["bpm"]}})]


def _details(total, path):
    """Contenu de chaque étape : le parcours, puis des révisions s'il est terminé."""
    a = app()
    solfege, piano = daily.STEP_COUNTS[total]
    steps = [_step(x) for x in path.session(SOLFEGE, solfege)]
    if len(steps) < 2:
        kinds = {k for k, _ in steps}
        steps += [x for x in _solfege_reviews() if x[0] not in kinds][:2 - len(steps)]
    # Le carnet choisit le passage : les révisions échues comptent, tous morceaux confondus.
    p = open_book().next()
    passage = path.passage(p) if p and a.load_score(p["score_id"]) else None
    if passage is None or piano > 1:
        scale = next((x for x in path.session(PIANO, 2) if x.kind == SCALES), None)
        if scale:
            steps.append(_step(scale))
        else:
            item = pick_of_the_day(ScaleLog(a.storage).states(), date.today())
            steps.append((daily.WARMUP, {"detail": item.title(a.naming),
                                         "params": {"key": item.key}}))
    if passage:
        steps.append(_step(passage))
    return steps


def todays_session(path=None):
    """Séance du jour : celle qui est commencée, sinon composée d'après l'état du parcours."""
    session = current_session()
    if session is None:
        total = app().settings_get("daily_minutes", 15)
        session = daily.compose(date.today().isoformat(), total, _details(total, path or open_journey()))
        app().storage.set(KEY, session)
    return session


def current_session():
    """Séance du jour enregistrée, ou ``None`` si elle n'a pas commencé."""
    session = app().storage.get(KEY)
    if daily.started(session) and session["day"] == date.today().isoformat():
        return session
    return None


def mark_done(index):
    session = app().storage.get(KEY)
    if session and index < len(session["steps"]):
        session["steps"][index]["done"] = True
        app().storage.set(KEY, session)


def start_step(index):
    a = app()
    step = a.storage.get(KEY)["steps"][index]
    params, minutes = step["params"], step["minutes"]
    a.daily_index = index  # avant l'ouverture : une leçon s'affiche autrement dans la séance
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
        action = path.action(state) if kind != LESSON and not state.done else None
        launch(kind, action.params if action else params, params["goal"], minutes)
    elif step["kind"] == daily.LESSON:
        a.open_lesson(params["lesson"])
    elif step["kind"] == daily.WARMUP:
        a.open_scale(params["key"], minutes)
    elif step["kind"] == daily.RHYTHM:
        a.open_rhythm({**params, "measures": daily.rhythm_measures(minutes, params["bpm"]),
                       "guided": True, "goal": ""})
    else:
        cfg = _notes_config()
        cfg.duration_s = minutes * 60
        a.start_exercise(cfg)


def part_label(session, part):
    title = SUBJECT_TITLES[part]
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
        session = todays_session()
        started = daily.started(session)
        c = self.content
        c.clear_widgets()
        parts = Segmented(options=[(p, part_label(session, p)) for p in daily.PARTS],
                          value=self.part)
        parts.bind(value=self._set_part)
        c.add_widget(parts)
        current = daily.next_step(session, self.part)
        if not started:
            c.add_widget(label("Durée totale, solfège et piano", size="13sp", color=theme.MUTED))
            choice = Segmented(options=[(d, f"{d} min") for d in daily.DURATIONS],
                               value=session["total"])
            choice.bind(value=self._set_duration)
            c.add_widget(choice)
        elif current is None:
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
                                  "aussi un de ses passages.", size="13sp", color=theme.MUTED))
            card.add_widget(secondary("Apprendre un morceau", lambda: a.go("pieces"), height=dp(44)))
            c.add_widget(card)
        other = next(p for p in daily.PARTS if p != self.part)
        name = SUBJECT_TITLES[self.part].lower()
        if current is not None:
            verb = "Continuer" if any(s["done"] for _, s in steps) else "Commencer"
            self.set_footer(primary(f"{verb} le {name}", lambda: start_step(current), height=dp(54)))
        elif daily.next_step(session, other) is not None:
            buttons = BoxLayout(spacing=dp(8), size_hint_y=None, height=dp(54))
            buttons.add_widget(secondary("Accueil", lambda: a.go("home", history=False),
                                         height=dp(54)))
            buttons.add_widget(primary(part_label(session, other),
                                       lambda: self._set_part(None, other), height=dp(54)))
            self.set_footer(buttons)
        else:
            self.set_footer(primary("Accueil", lambda: a.go("home", history=False), height=dp(54)))

    def _set_part(self, _w, value):
        self.part = value
        self.refresh()

    def _set_duration(self, _w, value):
        app().settings_set("daily_minutes", value)
        self.refresh()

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
