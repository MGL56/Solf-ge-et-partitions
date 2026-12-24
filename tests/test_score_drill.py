import os
import random

from solfege.core import musicxml
from solfege.core.exercise import COUNT, Exercise, ExerciseConfig
from solfege.core.notes import BASS, TREBLE, Note
from solfege.core.score_drill import available_orders, extract, generator_for

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "sample_piano.musicxml")


def drill():
    return extract(musicxml.load(FIXTURE))


def test_extract_keeps_readable_notes():
    d = drill()
    assert d.notes
    assert set(d.clefs) <= {TREBLE, BASS}
    assert all(abs(n.note.alter) <= 1 for n in d.notes)
    assert 1 <= d.octaves <= 3


def test_random_generator_draws_only_score_notes():
    d = drill()
    gen = generator_for(d, 0, random.Random(0))
    present = {(n.clef, n.note) for n in d.notes}
    assert {item for item in gen.take(100)} <= present


def test_ordered_generator_follows_the_right_hand():
    d = drill()
    line = d.line(1)
    gen = generator_for(d, 1)
    assert gen.take(len(line)) == line
    assert gen.next() == line[0]  # reprend au début


def test_line_keeps_top_note_of_chords():
    from fractions import Fraction
    from solfege.core.score_drill import DrillNote, ScoreDrill

    d = ScoreDrill([DrillNote(TREBLE, Note.parse("C4"), 1, 0, Fraction(0)),
                    DrillNote(TREBLE, Note.parse("E4"), 1, 0, Fraction(0)),
                    DrillNote(BASS, Note.parse("C3"), 2, 0, Fraction(0)),
                    DrillNote(BASS, Note.parse("G2"), 2, 0, Fraction(0)),
                    DrillNote(TREBLE, Note.parse("F#4"), 1, 0, Fraction(1))])
    assert d.line(1) == [(TREBLE, Note.parse("E4")), (TREBLE, Note.parse("F#4"))]
    assert d.line(2) == [(BASS, Note.parse("G2"))]
    assert d.has_alterations


def test_score_alterations_are_kept_by_the_exercise():
    from fractions import Fraction
    from solfege.core.score_drill import DrillNote, ScoreDrill

    d = ScoreDrill([DrillNote(TREBLE, Note.parse("F#4"), 1, 0, Fraction(0))] * 3, key=0)
    cfg = ExerciseConfig(mode=COUNT, note_count=3, page_size=3, score_id=1)
    ex = Exercise(cfg, generator_for(d))
    ex.start(now=0)
    assert ex.uses_alterations and ex.current.note == Note.parse("F#4")


def test_available_orders_lists_hands_with_notes():
    d = drill()
    assert available_orders(d) == [0] + [s for s in (1, 2) if d.line(s)]
    right_only = type(d)([n for n in d.notes if n.staff == 1], d.key)
    assert available_orders(right_only) == [0, 1]
