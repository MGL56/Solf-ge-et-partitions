"""Niveaux et parcours adaptatif : ``core/levels.py`` et ``core/journey.py``."""
from datetime import date

import pytest

from solfege.core import daily, journey, levels, scales, theory
from solfege.core.catalogue import LEVELS
from solfege.core.exercise import COUNT, CORRECT, READ, Question, SessionSummary
from solfege.core.journey import FAST, SHAKY, STEADY, Journey
from solfege.core.levels import PIANO, SOLFEGE
from solfege.core.notes import BASS, TREBLE, Note
from solfege.core.path import level_notes, saved_levels, track_for
from solfege.core.pieces import BOTH, LEFT, RIGHT, Notebook
from solfege.core.practice import EASY, GOOD, HARD
from solfege.core.scales import ScaleLog
from solfege.core.storage import Storage

TODAY = date(2026, 12, 25)
CATALOGUE = [{"id": "facile", "level": 1}, {"id": "moyen", "level": 2}]


@pytest.fixture
def storage():
    return Storage()


def learn(storage, *lessons):
    for lesson in lessons:
        theory.Progress(storage).record(lesson, 5)


def summary(params, goal, accuracy=1.0, ms=1000.0, answered=20, mode=COUNT):
    """Résultat d'un exercice de notes lancé avec ``params``."""
    task = params["task"]
    track = track_for(params["track"], params["octaves"])
    notes = level_notes(track, params["level"])
    correct = round(answered * accuracy)
    questions = []
    for i in range(answered):
        clef, step = notes[i % len(notes)]
        questions.append(Question(id=i, clef=clef, note=Note(step), created_at=0,
                                  status=CORRECT, errors=int(i >= correct)))
    config = {"task": task, "path": track.key, "octaves": track.octaves,
              "level": params["level"], "goal": goal}
    if params.get("focus"):
        config.update(path="", focus=params["focus"])
    return SessionSummary(mode=mode, config=config, duration_s=60, answered=answered,
                          correct=correct, errors=answered - correct, end_reason="count",
                          score=correct, avg_response_ms=ms, questions=questions)


def goal_action(storage, goal_id, test=False):
    path = Journey(storage, CATALOGUE, today=TODAY)
    state = next(g for s in path.states.values() for goals in s.levels for g in goals
                 if g.goal.id == goal_id)
    return path.action(state, test=test)


def play(storage, goal_id, **kw):
    action = goal_action(storage, goal_id, test=kw.pop("test", False))
    return Journey(storage, CATALOGUE, today=TODAY).record(summary(action.params, goal_id, **kw))


# --------------------------------------------------------------------- niveaux
def test_goals_are_well_formed():
    ids = [g.id for lv in levels.GOALS.values() for goals in lv for g in goals]
    assert len(ids) == len(set(ids))
    for lv in levels.GOALS.values():
        assert len(lv) == len(levels.TITLES)
    # Au piano, chaque niveau porte le nom des morceaux de la bibliothèque qu'il demande.
    for level, title in LEVELS.items():
        assert title.startswith(levels.TITLES[level])
    assert set(journey.NEEDS.values()) | {"bass"} <= set(theory.BY_ID)


def test_new_user_starts_at_level_one(storage):
    for state in levels.evaluate(storage).values():
        assert (state.number, state.title, state.share) == (1, "Découverte", 0)


def test_goal_stays_done_and_level_is_announced_once(storage):
    states = levels.evaluate(storage)
    assert levels.take_news(storage, states) == []  # niveau de départ : rien à annoncer
    learn(storage, "keyboard", "treble", "bass", "ledger")
    storage.set("path_read_1", {TREBLE: 1, BASS: 1})
    states = levels.evaluate(storage)
    assert states[SOLFEGE].number == 2
    assert [s.subject for s in levels.take_news(storage, states)] == [SOLFEGE]
    assert levels.take_news(storage, states) == []
    storage.set("path_read_1", {})  # la maîtrise baisse : on ne recule pas
    assert levels.evaluate(storage)[SOLFEGE].number == 2


def test_notes_learned_with_another_range_count(storage):
    storage.set("path_read", {TREBLE: 7})  # parcours à 2 octaves terminé
    done = {g.goal.id for goals in levels.evaluate(storage)[SOLFEGE].levels for g in goals if g.done}
    assert done == {"landmarks_treble", "read1_treble", "read2_treble"}


def test_rhythm_goal(storage):
    def session(correct, level=1):
        storage.save_session(SessionSummary(
            mode="rhythm", config={"task": "rhythm", "level": level}, duration_s=60, answered=20,
            correct=correct, errors=0, end_reason="count", score=0, avg_response_ms=30))

    def count(goal):
        return next(g.count for goals in levels.evaluate(storage)[SOLFEGE].levels for g in goals
                    if g.goal.id == goal)

    session(12)
    assert count("rhythm1") == 0
    session(18)
    assert count("rhythm1") == 1
    session(20, level=2)  # très bonne séance, plus difficile : suffit seule
    assert (count("rhythm1"), count("rhythm2"), count("rhythm3")) == (3, 2, 0)


def piece(storage, origin, measures=4):
    with storage.db:
        score_id = storage.db.execute(
            "INSERT INTO scores(title, created_at, status, origin) VALUES ('Air', '', 'ready', ?)",
            (origin,)).lastrowid
    book = Notebook(storage)
    book.create(score_id, measures, 4, 80)
    book.set_hands(score_id, {LEFT: "1" * measures, RIGHT: "1" * measures})
    return book, score_id, book.passages(score_id)[0]["id"]


@pytest.mark.parametrize("origin, reached", [("catalogue:moyen", ["piece1", "piece2"]),
                                             ("catalogue:facile", ["piece1"]), (None, ["piece1"])])
def test_piece_goals(storage, origin, reached):
    book, _score, passage = piece(storage, origin)
    book.record(passage, BOTH, 80, GOOD, 60, TODAY)  # sans travailler les mains séparées
    states = levels.evaluate(storage, CATALOGUE)
    assert [g.goal.id for goals in states[PIANO].levels for g in goals
            if g.done and g.goal.id.startswith("piece")] == reached


# ------------------------------------------------------------- allure du parcours
def test_judge():
    assert journey.judge(0.95, 1900) == FAST
    assert journey.judge(1, 2500) == STEADY and journey.judge(1, None) == STEADY
    assert journey.judge(0.5, 500) == SHAKY  # répondre vite au hasard ne fait pas avancer


def test_fast_and_right_skips_a_step(storage):
    storage.set("path_read_1", {TREBLE: 1})
    outcome = play(storage, "read1_treble")
    assert outcome.verdict == FAST and outcome.skipped
    # L'étape suivante n'est pas donnée pour acquise : ses notes arrivent avec celles d'après.
    assert saved_levels(storage, READ, 1)[TREBLE] == 2
    assert goal_action(storage, "read1_treble").params["level"] == 3
    assert Journey(storage, today=TODAY).skips() == 1
    assert not play(storage, "read1_treble").skipped  # la dernière étape n'est jamais sautée
    play(storage, "read1_treble")
    assert "read1_treble" in _done(storage)


def _done(storage):
    return {g.goal.id for s in levels.evaluate(storage, CATALOGUE).values()
            for goals in s.levels for g in goals if g.done}


def test_right_but_slow_stays(storage):
    before = goal_action(storage, "read1_treble").params
    assert play(storage, "read1_treble", ms=3500).verdict == STEADY
    assert goal_action(storage, "read1_treble").params == before


def test_mistakes_bring_a_short_exercise_first(storage):
    storage.set("path_read_1", {TREBLE: 1})
    play(storage, "read1_treble")
    assert play(storage, "read1_treble", accuracy=0.6).verdict == SHAKY
    params = goal_action(storage, "read1_treble").params
    assert 1 <= len(params["focus"]) <= journey.MAX_REDO
    assert params["level"] == 2  # l'étape sautée revient
    assert play(storage, "read1_treble", accuracy=0.5).verdict == SHAKY
    assert "focus" in goal_action(storage, "read1_treble").params
    play(storage, "read1_treble", ms=3000)
    assert "focus" not in goal_action(storage, "read1_treble").params


@pytest.mark.parametrize("accuracy, done", [(1, True), (0.7, False)])
def test_placement_test(storage, accuracy, done):
    play(storage, "read2_bass", test=True, accuracy=accuracy)
    assert ("read2_bass" in _done(storage)) == done
    assert "focus" not in goal_action(storage, "read2_bass").params


def test_short_session_changes_nothing(storage):
    assert play(storage, "read1_treble", answered=5) is None
    assert goal_action(storage, "read1_treble").params["level"] == 0


def test_ear_is_left_out():
    """Trop difficile pour un débutant : seulement dans « Exercices de solfège »."""
    assert all(goal.task != "ear" for goal in levels.BY_ID.values())


def test_whole_solfege_course_can_be_finished(storage):
    """Toujours vite et juste : on arrive au bout, sans boucle ni étape sans exercice."""
    for turn in range(200):
        path = Journey(storage, today=TODAY)
        action = path.next(SOLFEGE)
        if action is None:
            break
        if action.kind == levels.LESSON:
            learn(storage, action.params["lesson"])
        elif action.kind == levels.RHYTHM:
            storage.save_session(SessionSummary(
                mode="rhythm", config={"task": "rhythm", "level": action.params["level"]},
                duration_s=60, answered=20, correct=20, errors=0, end_reason="count", score=20,
                avg_response_ms=30))
        else:
            path.record(summary(action.params, action.goal))
    assert path.states[SOLFEGE].completed and turn < 60


# ----------------------------------------------------------------------- piano
def test_scale_follows_the_answers(storage):
    log = ScaleLog(storage)
    first = goal_action(storage, "scale_c_both").params
    assert (first["hands"], first["bpm"]) == (scales.RIGHT, 60)
    log.add(first["key"], scales.RIGHT, 1, 60, HARD, 60, TODAY)
    assert goal_action(storage, "scale_c_both").params["bpm"] == 51
    log.add(first["key"], scales.RIGHT, 1, 60, GOOD, 60, TODAY)
    assert goal_action(storage, "scale_c_both").params["hands"] == scales.LEFT
    for _ in range(2):  # facile deux fois : mains ensemble sans attendre la gauche
        log.add(first["key"], scales.RIGHT, 1, 60, EASY, 60, TODAY)
    assert goal_action(storage, "scale_c_both").params["hands"] == scales.BOTH


def test_passage_follows_the_answers(storage):
    assert goal_action(storage, "passage").kind == journey.CHOOSE
    book, _score, passage = piece(storage, "catalogue:facile", measures=12)
    assert goal_action(storage, "piece1").params == {"passage": passage, "hand": LEFT}
    second = book.passages()[1]["id"]
    book.record(passage, LEFT, 50, EASY, 60, TODAY)
    book.record(passage, RIGHT, 50, EASY, 60, TODAY)
    book.record(passage, BOTH, 50, EASY, 60, TODAY)
    assert goal_action(storage, "piece1").params == {"passage": second, "hand": BOTH}
    assert journey.next_tempo(76, EASY, 80) == 80
    assert goal_action(storage, "piece2").kind == journey.CHOOSE  # trop facile pour ce niveau


# -------------------------------------------------------------- séance du jour
def test_session_alternates_lessons_and_exercises(storage):
    path = Journey(storage, today=TODAY)
    # Tout début : la clé de sol n'est pas encore expliquée, donc que des leçons.
    assert {a.kind for a in path.session(SOLFEGE, 3)} == {levels.LESSON}
    learn(storage, "keyboard", "treble")
    kinds = [a.kind for a in Journey(storage, today=TODAY).session(SOLFEGE, 3)]
    assert kinds == [levels.LESSON, levels.NOTES, levels.LESSON]
    assert [a.kind for a in Journey(storage, today=TODAY).session(PIANO, 2)] == [levels.SCALES]


def test_session_parts():
    steps = [(k, {"detail": "", "params": {}}) for k in
             (daily.LESSON, daily.NOTES, daily.WARMUP, daily.PASSAGE)]
    session = daily.compose("2026-12-25", 15, steps)
    solfege, piano = (daily.part_minutes(session, p) for p in (daily.SOLFEGE, daily.PIANO))
    assert solfege + piano == 15 and min(solfege, piano) >= 6
    session["steps"][2]["done"] = True  # le piano seul
    assert daily.next_step(session, daily.SOLFEGE) == 0 and daily.next_step(session, daily.PIANO) == 3
    assert set(daily.STEP_COUNTS) == set(daily.DURATIONS)
