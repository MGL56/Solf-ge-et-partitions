"""Correction du clavier : seulement quand sa copie du texte est celle du champ."""
from solfege.core.correction import can_correct


def test_an_empty_field_is_corrected():
    assert can_correct(False, 0, 0, False)
    assert can_correct(True, 0, 0, False)


def test_writing_at_the_end_keeps_the_correction():
    assert can_correct(True, 7, 7, False)


def test_moving_the_cursor_or_selecting_stops_it():
    assert not can_correct(True, 7, 3, False)
    assert not can_correct(True, 7, 7, True)


def test_text_already_there_is_never_corrected():
    assert not can_correct(False, 7, 7, False)
