"""Correction du clavier : sa copie du texte doit rester celle du champ, jusqu'au curseur."""
import ast
from importlib.util import find_spec
from pathlib import Path

from solfege.core.correction import SUGGESTIONS, split


def test_the_keyboard_gets_the_text_before_the_cursor():
    assert split("", 0, False) == ("", "")
    assert split("bonjour", 7, False) == ("bonjour", "")
    assert split("bonjour", 3, False) == ("bon", "jour")


def test_writing_or_erasing_leaves_the_rest_alone_but_moving_does_not():
    tail = split("un mot ici", 6, False)[1]
    assert split("un mots ici", 7, False)[1] == split("un  ici", 3, False)[1] == tail
    assert split("un mot ici", 2, False)[1] != tail


def test_a_selection_is_never_corrected():
    assert split("bonjour", 7, True) is None


def test_the_keyboard_never_replaces_a_word_by_itself():
    auto_correct, multi_line = 0x8000, 0x20000  # android.text.InputType
    assert not SUGGESTIONS & (auto_correct | multi_line)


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
    assert ours & theirs == {"__init__", "insert_text", "paste"}
