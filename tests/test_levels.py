"""Niveaux et parcours adaptatif : ``core/levels.py`` et ``core/journey.py``."""
from datetime import date

import pytest

from solfege.core import course, daily, journey, levels, theory
from solfege.core.catalogue import LEVELS
from solfege.core.exercise import (
    COUNT, CORRECT, INTERVALS, READ, SCROLL, TEMPO, WRITE, Question, SessionSummary,
)
from solfege.core.journey import FAST, SHAKY, STEADY, Journey
from solfege.core.levels import PIANO, SOLFEGE
from solfege.core.notes import TREBLE, Note
from solfege.core.path import level_notes, track_for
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
              "path": p["track"], "level": p["level"], "content": p["content"], "key": p["key"],
              "accidentals": p["accidentals"], "bpm": 60, "beats_per_note": 2,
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
    assert len(levels.GOALS[PIANO]) == len(levels.TITLES)
    # Au piano, chaque niveau porte le nom des morceaux de la bibliothèque qu'il demande.
    for level, title in LEVELS.items():
        assert title.startswith(levels.TITLES[level])


def test_new_user_starts_at_level_one(storage):
    states = levels.evaluate(storage)
    assert [(s.number, s.title, s.share) for s in states.values()] == [
        (1, "Premières notes en clé de sol", 0), (1, "Découverte", 0)]


def test_solfege_course():
    """100 niveaux, dix par partie ; chacun ne demande que ce qui a déjà été vu."""
    assert len(course.LEVELS) == len(course.BY_ID) == 100 == len(course.PARTS) * course.PART_SIZE
    assert {x.lesson for x in course.LEVELS if x.lesson} == set(theory.BY_ID)
    lessons, notes = set(), {READ: set(), WRITE: set()}
    for level in course.LEVELS:
        assert set(level.needs) <= lessons, level.id
        assert level.title and level.hint
        lessons.add(level.lesson)
        if level.kind == levels.NOTES:
            new = set(level.notes) - notes[level.task]
            assert 1 <= len(new) <= 2 and set(course.NEW_NOTES[level.id]) == new, level.id
            notes[level.task].update(level.notes)
        elif level.kind == levels.SPEED:
            tracks = [level.track] if level.track else level.clefs
            wanted = {n for t in tracks for track in [track_for(t, level.octaves)]
                      for n in level_notes(track, level.step if level.track else len(track.levels) - 1)}
            # Au loin, les deux clés sont apprises avant d'être réunies.
            assert wanted <= notes[READ], level.id


def number(storage):
    return levels.evaluate(storage)[SOLFEGE].number


def test_level_stays_done_and_only_a_new_part_is_announced(storage):
    states = levels.evaluate(storage)
    assert levels.take_news(storage, states) == []  # niveau de départ : rien à annoncer
    learn(storage, "keyboard", "treble")
    storage.set("path_read_1", {TREBLE: 5})
    states = levels.evaluate(storage)
    assert states[SOLFEGE].number == 5 and states[SOLFEGE].share == 0.4
    assert levels.take_news(storage, states) == []  # même partie
    for goal in ("timed_treble_1_step_1_10", "timed_treble_1_step_2_12", "timed_treble_1_15"):
        race(storage, goal, 20)
    states = levels.evaluate(storage)
    assert (states[SOLFEGE].number, states[SOLFEGE].title) == (11, "Premières notes en clé de fa")
    assert [s.subject for s in levels.take_news(storage, states)] == [SOLFEGE]
    assert levels.take_news(storage, states) == []
    storage.set("path_read_1", {})  # la maîtrise baisse : on ne recule pas
    assert number(storage) == 11


def test_the_five_former_levels_are_converted(storage):
    storage.set(levels.DONE_KEY, ["theory1", "landmarks_treble", "landmarks_bass", "speed1",
                                  "read1_treble", "passage"])
    storage.set(levels.SEEN_KEY, {SOLFEGE: 1, PIANO: 0})
    states = levels.evaluate(storage, CATALOGUE)
    done = {g.goal.id for goals in states[SOLFEGE].levels for g in goals if g.done}
    assert {"lesson_ledger", "read_bass_1_0", "read_treble_1_4"} <= done
    assert "read_treble_2_0" not in done
    assert states[SOLFEGE].number == 5  # le premier chrono, qui n'existait pas
    assert levels.take_news(storage, states) == []  # le nouveau numéro ne s'annonce pas
    assert states[PIANO].number == 1 and states[PIANO].goals[0].done
    levels.go_to(storage, states[SOLFEGE], 0)
    assert number(storage) == 5  # converti une seule fois


def test_former_levels_passed_without_doing_them(storage):
    storage.set(levels.SKIPPED_KEY, {SOLFEGE: [0, 1, 2]})
    state = levels.evaluate(storage)[SOLFEGE]
    assert not any(g.done for goals in state.levels for g in goals)
    assert state.number == 52  # l'écriture était au niveau suivant


def test_skip_a_level_and_come_back(storage):
    for expected in (2, 3):
        levels.skip_level(storage, levels.evaluate(storage)[SOLFEGE])
        state = levels.evaluate(storage)[SOLFEGE]
        assert state.number == expected and state.last_skipped == expected - 2
    assert not any(g.done for goals in state.levels for g in goals)  # passé n'est pas réussi
    assert levels.evaluate(storage)[PIANO].number == 1
    levels.go_back(storage, state)
    state = levels.evaluate(storage)[SOLFEGE]
    assert state.number == 2 and state.last_skipped == 0
    levels.go_to(storage, state, 41)
    assert goal_action(storage, "read_treble_2_6").params["level"] == 6
    assert number(storage) == 42
    levels.go_to(storage, state, 3)
    assert number(storage) == 4
    levels.go_to(storage, state, 99)
    levels.skip_level(storage, levels.evaluate(storage)[SOLFEGE])
    state = levels.evaluate(storage)[SOLFEGE]
    assert state.number == 100 and not state.completed  # le dernier ne se passe pas


def test_notes_learned_with_another_range_count(storage):
    storage.set("path_read", {TREBLE: 7})  # parcours à 2 octaves terminé
    done = _done(storage)
    assert done == {x.id for x in course.LEVELS if x.kind == levels.NOTES and x.task == READ
                    and x.clefs == (TREBLE,) and x.octaves < 3}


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


def test_fast_and_right_skips_the_slower_chronos(storage):
    learn(storage, "keyboard", "treble")
    first = play(storage, "read_treble_1_0")
    assert first.verdict == FAST and first.title == "Niveau 3 réussi !" and not first.skipped
    assert play(storage, "read_treble_1_1").skipped  # une note par seconde, le chrono en demande 10
    assert number(storage) == 6
    assert Journey(storage, today=TODAY).skips() == 1
    assert "timed_treble_1_step_1_10" not in _done(storage)
    play(storage, "read_treble_1_4", ms=1800)  # toutes les notes : les deux chronos qui restent
    assert number(storage) == 11 and Journey(storage, today=TODAY).skips() == 3


def _done(storage):
    return {g.goal.id for s in levels.evaluate(storage, CATALOGUE).values()
            for goals in s.levels for g in goals if g.done}


def test_right_but_slow_takes_two_sessions(storage):
    goal = "read_treble_1_1"
    first = play(storage, goal, ms=3500)
    assert first.verdict == STEADY and goal not in _done(storage)
    play(storage, goal, accuracy=0.5)  # des erreurs entre les deux : on recommence à compter
    play(storage, goal, ms=3000)  # l'exercice court
    assert goal not in _done(storage)
    play(storage, goal, ms=3500)
    assert play(storage, goal, ms=3500).title == "Niveau 4 réussi !"
    assert goal in _done(storage) and not Journey(storage, today=TODAY).skips()


def test_mistakes_bring_a_short_exercise_first(storage):
    goal = "read_treble_1_2"
    assert play(storage, goal, accuracy=0.6).verdict == SHAKY
    params = goal_action(storage, goal).params
    assert 1 <= len(params["focus"]) <= journey.MAX_REDO
    assert play(storage, goal, accuracy=0.5).verdict == SHAKY
    assert "focus" in goal_action(storage, goal).params
    play(storage, goal, ms=3000)
    assert "focus" not in goal_action(storage, goal).params


@pytest.mark.parametrize("accuracy, done", [(1, True), (0.7, False)])
def test_placement_test(storage, accuracy, done):
    play(storage, "read_bass_1_0", test=True, accuracy=accuracy)
    assert ("read_bass_1_4" in _done(storage)) == done
    assert "focus" not in goal_action(storage, "read_bass_1_0").params


def test_short_session_changes_nothing(storage):
    assert play(storage, "read_treble_1_0", answered=5) is None
    assert number(storage) == 1


def test_only_lessons_notes_speed_and_passages():
    """L'oreille, les gammes et le rythme restent des exercices libres."""
    assert {goal.kind for goal in levels.BY_ID.values()} == {
        levels.LESSON, levels.NOTES, levels.SPEED, levels.PASSAGE, levels.PIECE}
    assert all(level.task != "ear" for level in course.LEVELS)


@pytest.mark.parametrize("ms, turns", [(1000, 100), (3500, 140)])
def test_whole_solfege_course_can_be_finished(storage, ms, turns):
    """Toujours juste, vite ou non : on arrive au bout, sans boucle ni niveau sans exercice."""
    for turn in range(300):
        path = Journey(storage, today=TODAY)
        action = path.next(SOLFEGE)
        if action is None:
            break
        if action.kind == levels.LESSON:
            learn(storage, action.params["lesson"])
        elif action.kind == levels.SPEED:
            race(storage, action.goal, 60, answered=60)
        else:
            path.record(summary(action.params, action.goal, ms=ms))
    assert path.states[SOLFEGE].completed and turn < turns


# -------------------------------------------------------------------- rapidité
def test_exercises_wait_for_their_lesson(storage):
    def ready():
        return {g.goal.id for g in Journey(storage, today=TODAY).open_goals(SOLFEGE)
                if g.goal.kind != levels.LESSON}

    assert ready() == set()
    learn(storage, "treble")
    assert "read_treble_1_0" in ready() and "read_bass_1_0" not in ready()
    levels.go_to(storage, levels.evaluate(storage)[SOLFEGE], 71)  # leçons passées
    assert "timed_treble_1_content_intervals_8" in ready()
    assert "timed_treble_1_content_chords_5" not in ready()  # leçon au niveau 76


def test_chrono_goal(storage):
    goal = "timed_treble_1_step_1_10"
    assert race(storage, goal, 40, accuracy=0.5).verdict != FAST  # vite mais faux
    assert race(storage, goal, 20, seconds=20).verdict != FAST  # trop court pour compter
    assert not goal_state(storage, goal).done
    assert race(storage, goal, 10, answered=10).title == "Niveau 5 réussi !"
    # Quelques notes ne valent pas toute la portée, mais toute la portée vaut quelques notes.
    race(storage, "timed_treble_1_15", 40, path="treble")
    assert not goal_state(storage, "timed_treble_1_15").done
    race(storage, "timed_grand_1_15", 40)
    assert goal_state(storage, "timed_treble_1_step_2_12").done
    assert goal_state(storage, "timed_bass_1_15").done


def test_chrono_on_other_contents(storage):
    race(storage, "timed_grand_2_25", 40)  # notes seules : ni altérées, ni superposées
    for goal in ("timed_grand_1_key_1_15", "timed_grand_1_accidentals_0.25_15",
                 "timed_grand_1_content_intervals_10"):
        assert not goal_state(storage, goal).done
        assert race(storage, goal, 40).verdict == FAST
    assert not goal_state(storage, "timed_grand_1_key_-1_15").done
    params = goal_action(storage, "timed_treble_1_content_intervals_8").params
    assert params["content"] == INTERVALS and params["seconds"] == 120


def test_scroll_speed_follows_the_results(storage):
    goal = "scroll_grand_2_35"

    def npm():
        return goal_action(storage, goal).params["npm"]

    assert goal_action(storage, goal).params["mode"] == SCROLL
    start = npm()
    assert start == 20
    race(storage, goal, 30)
    assert npm() == start + 10  # vite et juste : on accélère davantage
    race(storage, goal, 30, accuracy=0.5)
    assert npm() == start + 5
    race(storage, goal, 30, scroll_npm=35)
    assert goal_state(storage, goal).done and npm() == 35


def test_scroll_speed_chosen_by_hand(storage):
    goal = "scroll_grand_2_35"

    def npm():
        return goal_action(storage, goal).params["npm"]

    # Accéléré à la fin seulement : tempo gardé, mais l'objectif (35) n'est pas atteint.
    race(storage, goal, 30, scroll_npm=45, scroll_average=24)
    assert not goal_state(storage, goal).done and npm() == 45
    race(storage, goal, 30, accuracy=0.75)  # sans y toucher, il reste au-dessus de l'objectif
    assert npm() == 45
    race(storage, goal, 5, answered=5, scroll_npm=25, scroll_average=30)  # séance écourtée
    assert npm() == 25


def test_survival_goal(storage):
    goal = "tempo_grand_2_20"
    assert goal_action(storage, goal).params["mode"] == TEMPO
    assert race(storage, goal, 25, beats_per_note=4).verdict != FAST  # trop lent
    assert race(storage, goal, 25).verdict == FAST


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
    assert [a.goal for a in path.session(SOLFEGE, 3)] == [
        "read_treble_1_0", "read_treble_1_1", "timed_treble_1_step_1_10"]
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
