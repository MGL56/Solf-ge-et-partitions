"""Séance guidée du jour : quatre étapes choisies d'après le suivi, enchaînées une à une."""
from datetime import date

from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout

from ...core import daily
from ...core.exercise import NOTES, READ, TIMED, ExerciseConfig
from ...core.mastery import note_mastery
from ...core.notes import Note, note_range
from ...core.pieces import BOTH, HAND_TITLES
from ...core.rhythm import LEVEL_TITLES
from ...core.scales import ScaleLog, pick_of_the_day
from .. import theme
from ..widgets import Card, ModeIcon, Segmented, app, primary, secondary
from .base import ScrollScreen, label
from .pieces import open_book, passage_title

KEY = "daily_session"
WEAK = 0.25  # taux d'erreur au-delà duquel une note est citée « à revoir »
ICONS = {daily.WARMUP: "path", daily.NOTES: "count", daily.RHYTHM: "tempo", daily.PASSAGE: "score"}


def _notes_config():
    """Dernière configuration de lecture utilisée (clés, étendue, armure), en adaptatif."""
    stored = app().storage.get(f"config_{TIMED}")
    cfg = ExerciseConfig.from_dict(stored) if stored else ExerciseConfig()
    cfg.mode, cfg.task, cfg.content = TIMED, READ, NOTES
    cfg.adaptive, cfg.score_id, cfg.path = True, 0, ""
    return cfg


def _details():
    """Contenu de chaque étape, d'après le suivi."""
    a = app()
    naming = a.naming
    out = {}
    item = pick_of_the_day(ScaleLog(a.storage).states(), date.today())
    out[daily.WARMUP] = {"detail": item.title(naming), "params": {"key": item.key}}

    cfg = _notes_config()
    allowed = {(clef, n.step) for clef in cfg.clefs for n in note_range(clef, cfg.octaves)}
    mastery = note_mastery(a.storage.answer_rows(task=READ))
    weak = sorted(((-m.error_rate, k) for k, m in mastery.items()
                   if k in allowed and m.error_rate > WEAK))[:3]
    names = ", ".join(Note(step).label(naming) for _, (_, step) in weak)
    out[daily.NOTES] = {"detail": f"À revoir : {names}" if names else "Lecture de notes",
                        "params": {}}

    rhythm = a.storage.get("config_rhythm", {"bpm": 70, "level": 1})
    results = [(s["config"].get("level"), s["correct"] / s["answered"])
               for s in a.storage.recent_sessions(100) if s["mode"] == "rhythm" and s["answered"]]
    level = daily.rhythm_level(rhythm["level"], results)
    out[daily.RHYTHM] = {"detail": f"{LEVEL_TITLES[level]} · {rhythm['bpm']} bpm",
                         "params": {"level": level, "bpm": rhythm["bpm"]}}

    book = open_book()
    p = book.next()
    score = a.load_score(p["score_id"]) if p else None
    if score is not None:
        title = book.piece(p["score_id"])["title"]
        out[daily.PASSAGE] = {"detail": f"{title} · {passage_title(p, score)} · "
                                        f"{HAND_TITLES[p['hand']].lower()}",
                              "params": {"passage": p["id"], "hand": p["hand"]}}
    return out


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
    if step["kind"] == daily.WARMUP:
        a.open_scale(params["key"], minutes)
    elif step["kind"] == daily.NOTES:
        cfg = _notes_config()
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
            a.sm.get_screen("daily").refresh()
            return
    a.daily_index = index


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
            session = daily.compose(date.today().isoformat(), total, _details())
            a.storage.set(KEY, session)
        c = self.content
        c.clear_widgets()
        current = daily.next_step(session)
        if not started:
            choice = Segmented(options=[(d, f"{d} min") for d in daily.DURATIONS],
                               value=session["total"])
            choice.bind(value=self._set_duration)
            c.add_widget(choice)
        elif current is None:
            card = Card(bg=theme.GOOD_SOFT)
            card.add_widget(label("Séance terminée, bravo !", size="18sp", bold=True,
                                  color=theme.GOOD, halign="center"))
            c.add_widget(card)
        for i, step in enumerate(session["steps"]):
            c.add_widget(self._card(i, step, i == current))
        if not any(s["kind"] == daily.PASSAGE for s in session["steps"]):
            card = Card()
            card.add_widget(label("Choisissez une partition à travailler : la séance comprendra "
                                  "aussi un passage à travailler.", size="13sp", color=theme.MUTED))
            card.add_widget(secondary("Travailler une partition", lambda: a.go("pieces"), height=dp(44)))
            c.add_widget(card)
        if current is None:
            self.set_footer(primary("Accueil", lambda: a.go("home", history=False), height=dp(54)))
        else:
            self.set_footer(primary("Continuer" if started else "Commencer",
                                    lambda: start_step(current), height=dp(54)))

    def _set_duration(self, _w, value):
        app().settings_set("daily_minutes", value)
        self.refresh()

    def _card(self, index, step, current):
        card = Card(orientation="horizontal", spacing=dp(12))
        done = step["done"]
        card.add_widget(ModeIcon(kind=ICONS[step["kind"]], pos_hint={"center_y": 0.5},
                                 color=theme.GOOD if done else theme.ACCENT,
                                 tile=theme.GOOD_SOFT if done else theme.ACCENT_SOFT))
        texts = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(4),
                          pos_hint={"center_y": 0.5})
        texts.bind(minimum_height=texts.setter("height"))
        texts.add_widget(label(daily.STEP_TITLES[step["kind"]], size="16sp", bold=True))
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
