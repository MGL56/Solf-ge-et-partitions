"""Suivi d'exemple pour les captures d'écran (``tools/screenshots.py --demo``).

Remplit une base neuve avec quatre semaines de séances inventées, un morceau en cours
d'apprentissage et quelques leçons acquises, puis prépare les écrans qui demandent une
action (exercice en cours, résultats, passage joué). Tirages figés : deux lancements
donnent les mêmes captures, à la date près.
"""
from __future__ import annotations

import random
from datetime import date, datetime, time, timedelta

from solfege.core import exercise as ex
from solfege.core import levels, theory, tour
from solfege.core.i18n import tr
from solfege.core.listening import PlayJudge
from solfege.core.notes import BASS, TREBLE, NoteGenerator
from solfege.core.pieces import BOTH, LEFT, RIGHT, Notebook, hand_measures, written_tempo
from solfege.core.planning import PracticePlan
from solfege.core.practice import EASY, GOOD, HARD, PIECE, SCALE

PIECES = ("petzold-menuet-sol-majeur", "ode-a-la-joie", "satie-gymnopedie-1")  # le 1er s'apprend
WAIT = object()  # renvoyé par une action préparée trop tôt : à refaire un peu plus tard
HARD_STEPS = {TREBLE: (36, 37), BASS: (19, 20)}  # notes souvent ratées


def _play(config, rng, skill, answers):
    """Séance simulée : ``skill`` de 0 à 1 (justesse et vitesse)."""
    now = [0.0]
    run = ex.Exercise(config, NoteGenerator(config.clefs, config.octaves, rng=rng),
                      clock=lambda: now[0])
    run.start()
    for _ in range(answers):
        q = run.current
        if q is None or run.finished:
            break
        hard = q.note.step in HARD_STEPS[q.clef]
        now[0] += rng.uniform(0.7, 1.4) * (2.6 - 1.5 * skill) * (1.4 if hard else 1)
        if rng.random() > skill - (0.3 if hard else 0):
            run.answer_key(q.note.step + rng.choice((-3, -2, -1, -1, 1, 1, 2)), 0)
            now[0] += 0.8
        run.answer_key(q.note.step, 0)
    return run.summary()


def _practise(app, mode, title, day, minutes):
    """Temps passé au piano (morceau ou gamme), sans réponses à compter."""
    app.storage.save_session(ex.SessionSummary(
        mode=mode, config={"task": mode, "mode": mode, "title": title}, duration_s=minutes * 60,
        answered=0, correct=0, errors=0, end_reason="count", score=0, avg_response_ms=None),
        datetime.combine(day, time(18, 50)))


def fill(app):
    """Remplit la base de l'appli ; à appeler une fois, au démarrage."""
    rng = random.Random(12)
    today = date.today()
    app.plan = PracticePlan(enabled=True, days=[True] * 6 + [False], goal_minutes=10)
    app.storage.set("plan", app.plan.to_dict())
    app.piece_plan = PracticePlan(enabled=True, days=[(today.weekday() - i) % 7 in (0, 1, 3, 5) for i in range(7)],
                                  hour=19, minute=0, goal_minutes=15,
                                  since=(today - timedelta(days=16)).isoformat())
    app.storage.set("piece_plan", app.piece_plan.to_dict())
    for back in range(27, 0, -1):
        day = today - timedelta(days=back)
        if day.weekday() == 6 or back in (12, 19):
            continue
        skill = 0.70 + 0.24 * (27 - back) / 27 + rng.uniform(-0.03, 0.03)
        start = datetime.combine(day, time(18, 35))
        for clefs, mode in (((TREBLE,), ex.TIMED), ((BASS,), ex.COUNT)):
            config = ex.ExerciseConfig(mode=mode, clefs=clefs, octaves=2, duration_s=900,
                                       note_count=250)
            app.storage.save_session(_play(config, rng, skill, rng.randint(210, 240)), start)
            start += timedelta(minutes=5)
        if back % 3 == 0:
            _practise(app, SCALE, "Gamme de Sol majeur", day, rng.randint(3, 5))
    app.demo_scores = []
    pieces = {p["id"]: p for _, group in app.catalogue.by_level() for p in group}
    for key in PIECES:
        app.demo_scores.append(app.catalogue.open(app.library, pieces[key]))
    for key in ("schumann-reverie", "beethoven-lettre-a-elise"):  # comme importées par l'utilisateur
        app.library.import_musicxml(app.catalogue.path(pieces[key]))
    book = Notebook(app.storage)
    score_id = app.demo_scores[0]
    score = app.load_score(score_id)
    target = written_tempo(score)
    book.create(score_id, score.measure_count, 4, target)
    book.set_hands(score_id, hand_measures(score))
    passages = book.passages(score_id)
    # (jour, passage, main, part du tempo visé, évaluation, notes justes)
    for back, i, hand, ratio, rating, right in (
            (16, 0, RIGHT, 0.6, GOOD, 0.72), (15, 0, LEFT, 0.6, GOOD, 0.75),
            (13, 0, RIGHT, 0.8, GOOD, 0.81), (11, 0, LEFT, 0.8, GOOD, 0.84),
            (9, 0, RIGHT, 1, EASY, 0.94), (8, 0, LEFT, 1, EASY, 0.95),
            (8, 1, RIGHT, 0.6, GOOD, 0.78), (6, 1, LEFT, 0.6, HARD, 0.61),
            (5, 0, BOTH, 0.7, GOOD, 0.83), (4, 1, RIGHT, 0.8, GOOD, 0.88),
            (3, 1, LEFT, 0.7, GOOD, 0.80), (2, 2, RIGHT, 0.6, GOOD, 0.79),
            (1, 2, LEFT, 0.6, HARD, 0.58)):
        day = today - timedelta(days=back)
        minutes = rng.randint(15, 19)
        book.record(passages[i]["id"], hand, round(target * ratio), rating, minutes * 60, day,
                    notes=60, good=round(60 * right))
        _practise(app, PIECE, score.title or "Menuet", day, minutes)
    app.demo_passage = passages[1]["id"]
    progress = theory.Progress(app.storage)
    for lesson in list(theory.BY_ID.values())[:4]:
        progress.record(lesson.id, 5)
    # Ni visite guidée ni annonce de niveau par-dessus les captures.
    tour.SeenTours(app.settings_get, app.settings_set).skip_all()
    if app.tours.overlay:
        app.tours.overlay.close()
    levels.take_news(app.storage, levels.evaluate(app.storage, app.catalogue.pieces))


# --------------------------------------------------------------------- écrans préparés
EXERCISES = {
    "chrono": dict(mode=ex.TIMED),
    "defile": dict(mode=ex.SCROLL, clefs=(BASS,)),
    "survie": dict(mode=ex.TEMPO, clefs=(TREBLE, BASS), page_size=5),
    "ecriture": dict(mode=ex.TIMED, task=ex.WRITE, page_size=4),
    "accords": dict(mode=ex.TIMED, content=ex.CHORDS, page_size=5),
}


def show(app, screen, arg):
    """Ouvre un écran préparé. Renvoie l'action à faire juste avant la capture (ou ``None``),
    ou ``False`` si l'écran n'est pas géré ici."""
    if screen == "exercise":
        app.start_exercise(ex.ExerciseConfig(**EXERCISES[arg]))
        run = app.sm.get_screen("exercise")
        run.exercise.generator.rng.seed(5)
        return lambda: _answer(run, arg)
    if screen == "setup":
        app.open_setup(arg or ex.TIMED)
    elif screen == "home":
        app.go("home")
        app.sm.get_screen("home").refresh()  # déjà affiché avant le suivi d'exemple
    elif screen == "tour":  # visite guidée de l'accueil, à l'étape N
        show(app, "home", "")
        app.tours.start("home")
        app.tours.overlay._change(int(arg or 0))
    elif screen == "opened":  # Morceaux, une carte dépliée : le morceau en cours, ou « new »
        app.go("library")
        library = app.sm.get_screen("library")
        return lambda: library._toggle(app.library.split_scores()[0][0]["id"] if arg == "new"
                                       else app.demo_scores[0])
    elif screen == "results":
        config = ex.ExerciseConfig(mode=ex.COUNT, page_size=8, note_count=45)
        rng, now = random.Random(4), datetime.now()
        for back in range(7, -1, -1):  # les exercices d'avant donnent les courbes
            summary = _play(config, rng, 0.85 - 0.03 * back + rng.uniform(-0.05, 0.05), 60)
            app.storage.save_session(summary, now - timedelta(days=back))
        app.sm.get_screen("results").open(summary)
        app.sm.current = "results"
    elif screen == "stats":
        app.go("stats")
        stats = app.sm.get_screen("stats")
        tab, _, position = arg.partition(":")
        stats.tab.value = tab or "solfege"
        return lambda: setattr(stats.scroll, "scroll_y", 1 - float(position or 0))
    elif screen == "plan":
        app.go("plan")
        plan = app.sm.get_screen("plan")
        tab, _, position = arg.partition(":")
        plan.tab.value = tab or "solfege"
        return lambda: setattr(plan.scroll, "scroll_y", 1 - float(position or 0))
    elif screen == "lesson":
        app.open_lesson(arg)
    elif screen == "score":
        app.open_score(app.demo_scores[int(arg or 1) - 1])
    elif screen == "daily":
        app.open_daily(arg or "solfege")
        app.sm.get_screen("daily").refresh()  # peut-être déjà affichée, sur l'autre partie
    elif screen == "piece_settings":
        app.open_piece_settings(app.demo_scores[0])
    elif screen == "passage":
        app.open_passage(app.demo_passage, BOTH)
        return lambda: _played(app.sm.get_screen("passage"))
    elif screen == "play":  # morceau entier
        app.open_score(app.demo_scores[0])
        return lambda: _played(app.sm.get_screen("score"))
    else:
        return False


def _answer(run, kind):
    """Quelques bonnes réponses, puis une erreur au chrono. En survie, une note à la fois :
    la suivante n'arrive qu'à la pulsation."""
    from solfege.core.notes import staff_position

    wanted = {"defile": 1, "survie": 2}.get(kind, 3)
    while run.exercise.current is not None and sum(
            q.resolved for q in run.exercise.questions) < wanted:
        q = run.exercise.current
        if run.writing:
            run.place(q.clef, staff_position(q.note, q.clef))
        else:
            for note in q.notes:
                run.on_answer(note.step)
    if run.exercise.current is None:
        return WAIT
    if kind == "chrono":
        run.on_answer(run.exercise.current.note.step + 1)
    return None


def _played(screen):
    """Passage à moitié joué : notes justes en vert, une en rouge, barre au milieu."""
    screen._ui_event.cancel()  # remettrait la barre au début
    judge = PlayJudge(screen.view.score, screen.clock.starts, screen.clock.order)
    q = float(screen.clock.starts[2]) + 1
    bpm = screen.tempo.value
    past = [n for n in judge.notes if n.q < q]
    for i, note in enumerate(past):
        if i != 5:  # une note oubliée
            judge.hear(note.q, note.midi, bpm)
    judge.advance(q, bpm)
    from solfege.ui import theme
    screen.view.set_marks({i: theme.GOOD if ok else theme.BAD for i, ok in judge.marks().items()})
    screen.start_button.mode = "stop"
    screen._say(tr("À vous · {n} bpm", n=int(bpm)), theme.ACCENT)
    screen._follow_bounds = None
    screen._bar(*screen.clock.locate(q))
