"""Niveaux et parcours adaptatif : ``core/levels.py`` et ``core/journey.py``."""
from datetime import date

import pytest

from solfege.core import daily, journey, levels, theory
from solfege.core.catalogue import LEVELS
from solfege.core.exercise import (
    COUNT, CORRECT, READ, SCROLL, TEMPO, TIMED, Question, SessionSummary,
)
from solfege.core.journey import FAST, SHAKY, STEADY, Journey
from solfege.core.levels import PIANO, SOLFEGE
from solfege.core.notes import BASS, TREBLE, Note
from solfege.core.path import level_notes, saved_levels, track_for
from solfege.core.pieces import BOTH, LEFT, RIGHT, Notebook
from solfege.core.practice import EASY, GOOD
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


def goal_state(storage, goal_id, path=None):
    path = path or Journey(storage, CATALOGUE, today=TODAY)
    return next(g for s in path.states.values() for goals in s.levels for g in goals
                if g.goal.id == goal_id)


def goal_action(storage, goal_id, test=False):
    path = Journey(storage, CATALOGUE, today=TODAY)
    return path.action(goal_state(storage, goal_id, path), test=test)


def play(storage, goal_id, **kw):
    action = goal_action(storage, goal_id, test=kw.pop("test", False))
    return Journey(storage, CATALOGUE, today=TODAY).record(summary(action.params, goal_id, **kw))


def race(storage, goal_id, score, accuracy=1.0, answered=40, seconds=60, **changes):
    """Exercice de rapidité lancé par le parcours, enregistré puis pris en compte."""
    p = goal_action(storage, goal_id).params
    config = {"task": READ, "clefs": p["clefs"], "octaves": p["octaves"], "goal": goal_id,
              "path": "treble" if p["landmarks"] else "", "bpm": 60, "beats_per_note": 2,
              "scroll_npm": p.get("npm", 30), **changes}
    result = SessionSummary(mode=p["mode"], config=config, duration_s=seconds, answered=answered,
                            correct=round(answered * accuracy), errors=0, end_reason="time",
                            score=score, avg_response_ms=1000.0, questions=[])
    storage.save_session(result)
    return Journey(storage, CATALOGUE, today=TODAY).record(result)


# --------------------------------------------------------------------- niveaux
def test_goals_are_well_formed():
    ids = [g.id for lv in levels.GOALS.values() for goals in lv for g in goals]
    assert len(ids) == len(set(ids))
    for lv in levels.GOALS.values():
        assert len(lv) == len(levels.TITLES)
    # Au piano, chaque niveau porte le nom des morceaux de la bibliothèque qu'il demande.
    for level, title in LEVELS.items():
        assert title.startswith(levels.TITLES[level])
    assert set(journey.NEEDS.values()) <= set(theory.BY_ID)


def test_new_user_starts_at_level_one(storage):
    for state in levels.evaluate(storage).values():
        assert (state.number, state.title, state.share) == (1, "Découverte", 0)


def test_goal_stays_done_and_level_is_announced_once(storage):
    states = levels.evaluate(storage)
    assert levels.take_news(storage, states) == []  # niveau de départ : rien à annoncer
    learn(storage, "keyboard", "treble", "bass", "ledger")
    storage.set("path_read_1", {TREBLE: 1, BASS: 1})
    assert levels.evaluate(storage)[SOLFEGE].number == 1  # reste la rapidité
    race(storage, "speed1", 20)
    states = levels.evaluate(storage)
    assert states[SOLFEGE].number == 2
    assert [s.subject for s in levels.take_news(storage, states)] == [SOLFEGE]
    assert levels.take_news(storage, states) == []
    storage.set("path_read_1", {})  # la maîtrise baisse : on ne recule pas
    assert levels.evaluate(storage)[SOLFEGE].number == 2


def test_level_already_announced_is_kept_when_goals_are_added(storage):
    storage.set(levels.SEEN_KEY, {SOLFEGE: 1, PIANO: 0})  # atteint avant les étapes de rapidité
    states = levels.evaluate(storage)
    assert states[SOLFEGE].number == 2 and states[PIANO].number == 1
    levels.go_back(storage, states[SOLFEGE])
    assert levels.evaluate(storage)[SOLFEGE].number == 1


def test_skip_a_level_and_come_back(storage):
    for expected in (2, 3):
        levels.skip_level(storage, levels.evaluate(storage)[SOLFEGE])
        state = levels.evaluate(storage)[SOLFEGE]
        assert state.number == expected and state.last_skipped == expected - 2
    assert not any(g.done for goals in state.levels for g in goals)  # passé n'est pas réussi
    assert levels.evaluate(storage)[PIANO].number == 1
    # Les notes des niveaux passés sont supposées connues.
    assert goal_action(storage, "read2_treble").params["level"] > 0
    levels.go_back(storage, state)
    state = levels.evaluate(storage)[SOLFEGE]
    assert state.number == 2 and state.last_skipped == 0
    for _ in range(9):
        levels.skip_level(storage, levels.evaluate(storage)[SOLFEGE])
    state = levels.evaluate(storage)[SOLFEGE]
    assert state.number == len(state.levels) and not state.completed  # le dernier ne se passe pas


def test_notes_learned_with_another_range_count(storage):
    storage.set("path_read", {TREBLE: 7})  # parcours à 2 octaves terminé
    done = {g.goal.id for goals in levels.evaluate(storage)[SOLFEGE].levels for g in goals if g.done}
    assert done == {"landmarks_treble", "read1_treble", "read2_treble"}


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


def test_repertoire_goal(storage):
    for _ in range(3):
        book, score, passage = piece(storage, "catalogue:facile")
        book.record(passage, BOTH, 80, GOOD, 60, TODAY)
        # Un morceau su n'est plus proposé pour cet objectif : il en faut un autre.
        assert goal_action(storage, "piece2").kind == journey.CHOOSE
    assert {"passage", "together", "piece1", "pieces1x3"} == _done(storage)
    assert levels.evaluate(storage, CATALOGUE)[PIANO].number == 3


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


def test_only_lessons_notes_speed_and_passages():
    """L'oreille, les gammes et le rythme restent des exercices libres."""
    assert {goal.kind for goal in levels.BY_ID.values()} == {
        levels.LESSON, levels.NOTES, levels.SPEED, levels.PASSAGE, levels.PIECE}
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
        elif action.kind == levels.SPEED:
            race(storage, action.goal, 60, answered=60)
        else:
            path.record(summary(action.params, action.goal))
    assert path.states[SOLFEGE].completed and turn < 60


# -------------------------------------------------------------------- rapidité
def test_speed_comes_after_the_notes(storage):
    learn(storage, "keyboard", "treble")
    ids = [g.goal.id for g in Journey(storage, today=TODAY).open_goals(SOLFEGE)]
    assert "landmarks_treble" in ids and "speed1" not in ids
    storage.set("path_read_1", {TREBLE: 1})
    path = Journey(storage, today=TODAY)
    assert "speed1" in [g.goal.id for g in path.open_goals(SOLFEGE)]
    assert levels.SPEED in [a.kind for a in path.session(SOLFEGE, 3)]


def test_speed_is_open_after_skipped_levels(storage):
    def speeds():
        path = Journey(storage, today=TODAY)
        return {g.goal.id for g in path.open_goals(SOLFEGE) if g.goal.kind == levels.SPEED}

    learn(storage, "keyboard", "treble", "bass")
    assert speeds() == set()
    for _ in range(3):
        levels.skip_level(storage, levels.evaluate(storage)[SOLFEGE])
    assert speeds() == {"speed4_scroll", "speed4_tempo"}


def test_chrono_goal(storage):
    assert race(storage, "speed1", 40, accuracy=0.5).verdict != FAST  # vite mais faux
    assert race(storage, "speed1", 20, seconds=20).verdict != FAST  # trop court pour compter
    assert not goal_state(storage, "speed1").done
    assert race(storage, "speed1", 20, answered=20).title == "Objectif atteint"
    # Une étape sur quelques notes ne vaut pas toute la portée.
    race(storage, "speed2_treble", 40, path="treble")
    assert not goal_state(storage, "speed2_treble").done


def test_scroll_speed_follows_the_results(storage):
    def npm():
        return goal_action(storage, "speed4_scroll").params["npm"]

    assert goal_action(storage, "speed4_scroll").params["mode"] == SCROLL
    start = npm()
    assert start == 20
    race(storage, "speed4_scroll", 30)
    assert npm() == start + 10  # vite et juste : on accélère davantage
    race(storage, "speed4_scroll", 30, accuracy=0.5)
    assert npm() == start + 5
    race(storage, "speed4_scroll", 30, scroll_npm=35)
    assert goal_state(storage, "speed4_scroll").done and npm() == 35


def test_scroll_speed_chosen_by_hand(storage):
    def npm():
        return goal_action(storage, "speed4_scroll").params["npm"]

    # Accéléré à la fin seulement : tempo gardé, mais l'objectif (35) n'est pas atteint.
    race(storage, "speed4_scroll", 30, scroll_npm=45, scroll_average=24)
    assert not goal_state(storage, "speed4_scroll").done and npm() == 45
    race(storage, "speed4_scroll", 30, accuracy=0.75)  # sans y toucher, il reste au-dessus de l'objectif
    assert npm() == 45
    race(storage, "speed4_scroll", 5, answered=5, scroll_npm=25, scroll_average=30)  # séance écourtée
    assert npm() == 25


def test_survival_goal(storage):
    assert goal_action(storage, "speed3_tempo").params["mode"] == TEMPO
    assert race(storage, "speed3_tempo", 25, beats_per_note=4).verdict != FAST  # trop lent
    assert race(storage, "speed3_tempo", 25).verdict == FAST
    assert goal_action(storage, "speed3_timed").params["mode"] == TIMED


# ----------------------------------------------------------------------- piano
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
def test_lessons_stay_beside_the_session(storage):
    def beside(path):
        return [a.params["lesson"] for a in path.lessons_beside(2)]

    path = Journey(storage, today=TODAY)
    # Tout début : la clé de sol n'est pas encore expliquée, donc aucun exercice.
    assert path.session(SOLFEGE, 3) == [] and path.waits_for_lesson()
    assert beside(path) == ["keyboard", "treble"]
    learn(storage, "keyboard", "treble")
    path = Journey(storage, today=TODAY)
    assert {a.kind for a in path.session(SOLFEGE, 3)} == {levels.NOTES}
    assert beside(path)[0] == "bass" and not path.waits_for_lesson()


def test_finished_course_no_longer_waits_for_a_lesson(storage):
    learn(storage, *theory.BY_ID)
    path = Journey(storage, today=TODAY)
    assert path.lessons_beside(2) == [] and not path.waits_for_lesson()


def test_piano_session_takes_passages_from_the_notebook(storage):
    def session(count):
        return [a.params["passage"] for a in Journey(storage, today=TODAY).session(PIANO, count)]

    assert session(3) == []  # aucun morceau : la partie piano est vide
    book, _score, first = piece(storage, None, measures=8)
    second = book.passages()[1]["id"]
    assert session(1) == [first] and session(3) == [first, second]
    book.record(first, LEFT, 50, GOOD, 60, date(2026, 12, 20))  # révision échue : elle passe devant
    assert session(1) == [first]
    book.record(first, LEFT, 50, GOOD, 60, TODAY)
    assert session(2) == [first, second]  # la main droite, jamais travaillée


def test_session_parts():
    def steps(*kinds):
        return [(k, {"detail": "", "params": {}}) for k in kinds]

    session = {"day": "2026-12-25",
               "steps": daily.compose(10, steps(daily.NOTES, daily.NOTES, daily.SPEED))
               + daily.compose(15, steps(daily.PASSAGE, daily.PASSAGE))}
    assert daily.part_minutes(session, daily.SOLFEGE) == 10
    assert daily.part_minutes(session, daily.PIANO) == 15
    session["steps"][3]["done"] = True  # le piano seul
    assert daily.started(session, daily.PIANO) and not daily.started(session, daily.SOLFEGE)
    assert daily.next_step(session, daily.SOLFEGE) == 0 and daily.next_step(session, daily.PIANO) == 4
    assert daily.compose(0, []) == []
