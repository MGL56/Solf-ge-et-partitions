import random
from fractions import Fraction as F

from solfege.core.rhythm import (
    BEATS_PER_MEASURE, Figure, RhythmPage, grade, make_measure, onsets, tolerance,
)


def test_measures_fill_four_beats_with_level_figures():
    rng = random.Random(0)
    for level in (1, 2, 3):
        for _ in range(200):
            m = make_measure(level, rng)
            assert sum(f.duration for f in m) == BEATS_PER_MEASURE
            assert sum(not f.rest for f in m) >= 2
            if level == 1:
                assert all(f.duration >= 1 for f in m)
    durations = {f.duration for _ in range(300) for f in make_measure(3, rng)}
    assert F(3, 2) in durations and F(1, 2) in durations


def test_onsets_skip_rests():
    m = [Figure(F(1)), Figure(F(1), True), Figure(F(1, 2)), Figure(F(1, 2)), Figure(F(1))]
    assert onsets(m) == [0, 2, F(5, 2), 3]


def test_figure_dots():
    assert Figure(F(3, 2)).dotted and Figure(F(3, 2)).base == 1
    assert Figure(F(3)).base == 2 and not Figure(F(2)).dotted


def test_grade_matches_nearest_tap_within_tolerance():
    g = grade([1.0, 2.0, 3.0], [1.05, 2.4, 3.0, 3.1], 0.15)
    assert abs(g.hits[0] - 0.05) < 1e-9
    assert g.hits[1] is None and g.hits[2] == 0.0
    assert g.extra == 2 and g.correct == 2 and g.errors == 3


def test_page_times_after_count_in():
    m = [Figure(F(2)), Figure(F(1)), Figure(F(1))]
    page = RhythmPage([m, m], bpm=120)
    assert page.beat_s == 0.5 and page.total_beats == 11
    assert page.expected_times() == [1.5, 2.5, 3.0, 3.5, 4.5, 5.0]
    assert page.note_index()[3] == (1, 0)
    assert tolerance(0.5) == 0.125 and tolerance(1.0) == 0.15
