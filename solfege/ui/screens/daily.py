"""Séance du jour : des étapes choisies d'après le niveau et le suivi, enchaînées une à une."""
from datetime import date

from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout

from ...core import daily, theory
from ...core.exercise import NOTES, READ, TIMED, ExerciseConfig
from ...core.mastery import note_mastery, weakest
from ...core.notes import Note, note_range
from ...core.path import track_for
from ...core.pieces import BOTH, HAND_TITLES
from ...core.rhythm import LEVEL_TITLES
from ...core.scales import ScaleLog, pick_of_the_day
from .. import theme
from ..widgets import Card, ModeIcon, Segmented, app, primary, secondary
from .base import ScrollScreen, label
from .path import current_state, path_config, path_octaves, update_progress
from .pieces import open_book, passage_title

KEY = "daily_session"
LEVELS = [(daily.BEGINNER, "Je débute"), (daily.READER, "Je lis les notes")]
ICONS = {daily.LESSON: "book", daily.WARMUP: "scales", daily.NOTES: "count", daily.RHYTHM: "rhythm",
         daily.PASSAGE: "piano"}


def _notes_config():
    """Dernière configuration de lecture utilisée (clés, étendue, armure), en adaptatif."""
    stored = app().storage.get(f"config_{TIMED}")
    cfg = ExerciseConfig.from_dict(stored) if stored else ExerciseConfig()
    cfg.mode, cfg.task, cfg.content = TIMED, READ, NOTES
    cfg.adaptive, cfg.score_id, cfg.path = True, 0, ""
    return cfg


def _path_config(mastery):
    """Niveau en cours du parcours par notes repères, ou ``None`` s'il est terminé."""
    octaves = path_octaves(READ)
    update_progress(READ, octaves)
    state = current_state(mastery, octaves)
    return state and path_config(state.track.key, state.current, READ, octaves)


def _level():
    return app().settings_get("daily_level", daily.BEGINNER)


def _details(total):
    """Contenu de chaque étape, d'après le niveau et le suivi."""
    a = app()
    beginner = _level() == daily.BEGINNER
    naming = a.naming
    out = {}
    scale_states = ScaleLog(a.storage).states()
    item = pick_of_the_day(scale_states, date.today())
    out[daily.WARMUP] = {"detail": item.title(naming), "params": {"key": item.key}}

    cfg = _notes_config()
    allowed = {(clef, n.step) for clef in cfg.clefs for n in note_range(clef, cfg.octaves)}
    mastery = note_mastery(a.storage.answer_rows(task=READ))
    names = ", ".join(Note(step).label(naming) for _, step in weakest(mastery, 3, allowed))
    out[daily.NOTES] = {"detail": f"À revoir : {names}" if names else "Lecture de notes",
                        "params": {}}
    path = _path_config(mastery) if beginner else None
    if path:
        track = track_for(path.path, path.octaves)
        out[daily.NOTES] = {
            "title": "Apprendre les notes",
            "detail": f"{track.title} · niveau {path.level + 1} : "
                      f"{track.levels[path.level].title.lower()}",
            "params": {"path": True}}

    rhythm = a.storage.get("config_rhythm", {"bpm": 70, "level": 1})
    results = [(s["config"].get("level"), s["correct"] / s["answered"])
               for s in a.storage.recent_sessions(100) if s["mode"] == "rhythm" and s["answered"]]
    level = daily.rhythm_level(rhythm["level"], results)
    out[daily.RHYTHM] = {"detail": f"{LEVEL_TITLES[level]} · {rhythm['bpm']} bpm",
                         "params": {"level": level, "bpm": rhythm["bpm"]}}

    if beginner:
        acquired = theory.Progress(a.storage).acquired()
        lessons = [x for x in theory.LESSONS if x.id not in acquired]
        following = iter(lessons)
        steps = []
        for kind in daily.beginner_steps(total, len(lessons), acquired, bool(results),
                                         bool(scale_states)):
            if kind == daily.LESSON:
                lesson = next(following)
                step = {"detail": lesson.title, "params": {"lesson": lesson.id}}
            elif path and any(k == daily.NOTES for k, _ in steps) and kind == daily.NOTES:
                step = {**out[kind], "detail": "La suite du parcours"}
            else:
                step = out[kind]
            steps.append((kind, step))
    else:
        steps = list(out.items())

    book = open_book()
    p = book.next()
    score = a.load_score(p["score_id"]) if p else None
    if score is not None:
        title = book.piece(p["score_id"])["title"]
        steps.append((daily.PASSAGE, {"detail": f"{title} · {passage_title(p, score)} · "
                                        f"{HAND_TITLES[p['hand']].lower()}",
                              "params": {"passage": p["id"], "hand": p["hand"]}}))
    return steps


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
    if step["kind"] == daily.LESSON:
        a.open_lesson(params["lesson"])
    elif step["kind"] == daily.WARMUP:
        a.open_scale(params["key"], minutes)
    elif step["kind"] == daily.NOTES:
        # Le niveau a pu avancer depuis la composition de la séance.
        cfg = _path_config(note_mastery(a.storage.answer_rows(task=READ))) if "path" in params else None
        cfg = cfg or _notes_config()
        cfg.mode = TIMED
        cfg.duration_s = minutes * 60
        a.start_exercise(cfg)
    elif step["kind"] == daily.RHYTHM:
        a.open_rhythm({**params, "measures": daily.rhythm_measures(minutes, params["bpm"]),
                       "guided": True})
    elif not a.open_passage(params["passage"], params.get("hand", BOTH), minutes):
        # Passage supprimé depuis le début de la séance : on prend le suivant du carnet.
        p = open_book().next()
        if p is None or not a.open_passage(p["id"], p["hand"], minutes):
            mark_done(index)
            a.daily_index = None
            a.sm.get_screen("daily").refresh()


class DailyScreen(ScrollScreen):
    title = "Séance du jour"

    def on_pre_enter(self, *_):
        app().daily_index = None
        self.refresh()

    def refresh(self):
        a = app()
        session = current_session()
        started = session is not None
        if not started:
            total = a.settings_get("daily_minutes", 15)
            session = daily.compose(date.today().isoformat(), total, _details(total))
            a.storage.set(KEY, session)
        c = self.content
        c.clear_widgets()
        current = daily.next_step(session)
        if not started:
            choice = Segmented(options=[(d, f"{d} min") for d in daily.DURATIONS],
                               value=session["total"])
            choice.bind(value=self._set_duration)
            c.add_widget(choice)
            level = Segmented(options=LEVELS, value=_level())
            level.bind(value=self._set_level)
            c.add_widget(level)
        elif current is None:
            card = Card(bg=theme.GOOD_SOFT)
            card.add_widget(label("Séance terminée, bravo !", size="18sp", bold=True,
                                  color=theme.GOOD, halign="center"))
            c.add_widget(card)
        for i, step in enumerate(session["steps"]):
            c.add_widget(self._card(i, step, i == current))
        if not any(s["kind"] == daily.PASSAGE for s in session["steps"]):
            card = Card()
            card.add_widget(label("Choisissez un morceau à apprendre : la séance comprendra "
                                  "aussi un de ses passages.", size="13sp", color=theme.MUTED))
            card.add_widget(secondary("Apprendre un morceau", lambda: a.go("pieces"), height=dp(44)))
            c.add_widget(card)
        if current is None:
            self.set_footer(primary("Accueil", lambda: a.go("home", history=False), height=dp(54)))
        else:
            self.set_footer(primary("Continuer" if started else "Commencer",
                                    lambda: start_step(current), height=dp(54)))

    def _set_duration(self, _w, value):
        app().settings_set("daily_minutes", value)
        self.refresh()

    def _set_level(self, _w, value):
        app().settings_set("daily_level", value)
        self.refresh()

    def _card(self, index, step, current):
        card = Card(orientation="horizontal", spacing=dp(12))
        done = step["done"]
        card.add_widget(ModeIcon(kind=ICONS[step["kind"]], pos_hint={"center_y": 0.5},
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
