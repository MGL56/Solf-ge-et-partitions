"""Petites courbes des résultats : exercices comparés, sens du progrès et échelle."""
from datetime import datetime, timedelta

import pytest

from solfege.core import trend
from solfege.core.exercise import COUNT, TIMED, ExerciseConfig, SessionSummary
from solfege.core.storage import Storage


def finished(correct=15, end_reason="count", **config):
    cfg = ExerciseConfig(**{"mode": COUNT, **config}).to_dict()
    return SessionSummary(mode=cfg["mode"], config=cfg, duration_s=60, answered=20, correct=correct,
                          errors=20 - correct, end_reason=end_reason, score=20, avg_response_ms=1500)


def history(*summaries):
    storage = Storage()
    for i, summary in enumerate(summaries):
        storage.save_session(summary, datetime(2027, 1, 1) + timedelta(hours=i))
    found = trend.comparable(storage.sessions_of(summaries[-1].mode), summaries[-1])
    return [s["correct"] for s in found]


def test_same_kind_of_exercise_only():
    assert history(finished(10), finished(11, clefs=("bass",)), finished(12, content="chords"),
                   finished(13, task="write"), finished(14, mode=TIMED), finished(16)) == [10, 16]


def test_levels_of_the_course_follow_each_other():
    assert history(finished(10, goal="read_treble_1_0"), finished(12, goal="read_treble_1_1")) == [10, 12]


def test_timed_exercises_of_the_same_length():
    assert history(finished(10, mode=TIMED, duration_s=60), finished(11, mode=TIMED, duration_s=300),
                   finished(12, mode=TIMED, duration_s=60)) == [10, 12]


def test_rhythms_of_the_same_length():
    def rhythm(correct, measures):
        return SessionSummary("rhythm", {"task": "rhythm", "mode": "rhythm", "bpm": 70, "measures": measures},
                              30, 20, correct, 0, "count", correct, 40)
    assert history(rhythm(10, 8), rhythm(11, 4), rhythm(12, 8)) == [10, 12]


def test_stopped_exercises_are_left_out():
    assert history(finished(10), finished(2, "quit"), finished(12)) == [10, 12]
    assert history(finished(10), finished(2, "quit")) == []


def test_last_ones_only():
    assert history(*(finished(n) for n in range(1, 16))) == list(range(6, 16))


@pytest.mark.parametrize("values, better, expected", [
    ([10, 12, 15], trend.UP, 1), ([15, 12, 10], trend.UP, -1),
    ([5, 3, 0], trend.DOWN, 1), ([0, 0, 2], trend.DOWN, -1),
    ([0, 0, 0], trend.DOWN, 0), ([100, 101], trend.UP, 0),
    ([10, 20], 0, 0), ([10], trend.UP, 0), ([None, 10], trend.UP, 0), ([10, 12, None], trend.UP, 0),
])
def test_verdict(values, better, expected):
    assert trend.verdict(values, better) == expected


def test_heights():
    assert trend.heights([0, 5, 10]) == [0, 0.5, 1]
    assert trend.heights([7, 7]) == [0.5, 0.5] and trend.heights([0, 0]) == [0.5, 0.5]
    low, high = trend.heights([99, 100])  # presque pareil : presque plat
    assert 0.4 < low < high < 0.6
