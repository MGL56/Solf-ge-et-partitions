"""Correction du clavier : seulement quand sa copie du texte est celle du champ."""
import ast
from importlib.util import find_spec
from pathlib import Path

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


def _methods(path):
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    return {f.name for c in tree.body if isinstance(c, ast.ClassDef)
            for f in c.body if isinstance(f, ast.FunctionDef)}


def test_the_field_hides_no_kivy_method():
    """Une méthode nommée comme celle de Kivy empêchait le clavier de s'ouvrir.

    Les sources sont lues sans être importées : Kivy ouvrirait une fenêtre."""
    kivy = Path(find_spec("kivy").origin).parent / "uix"
    theirs = _methods(kivy / "textinput.py") | _methods(kivy / "behaviors" / "focus.py")
    assert "_on_focus" in theirs
    ours = _methods(Path(__file__).parents[1] / "solfege" / "ui" / "text_field.py")
    assert ours & theirs == {"__init__", "paste"}
