"""Mode clair ou sombre : il change pendant que l'appli tourne."""
import ast
from pathlib import Path

import pytest

UI = Path(__file__).resolve().parent.parent / "solfege" / "ui"
FILES = sorted(p for p in UI.rglob("*.py") if p.name != "theme.py")


def frozen_colors(source):
    """Lignes où une couleur du thème est lue à l'import : constante de module ou de classe,
    ou valeur par défaut d'un argument. Elle ne suivrait pas un changement de mode."""
    found = []

    def visit(node, in_function):
        if isinstance(node, (ast.FunctionDef, ast.Lambda)):
            for default in [*node.args.defaults, *filter(None, node.args.kw_defaults)]:
                visit(default, in_function)
            for child in node.body if isinstance(node.body, list) else [node.body]:
                visit(child, True)
            return
        if (not in_function and isinstance(node, ast.Attribute) and node.attr.isupper()
                and isinstance(node.value, ast.Name) and node.value.id == "theme"
                and node.attr not in ("ROOT", "FONTS", "WHITE")):
            found.append(node.lineno)
        for child in ast.iter_child_nodes(node):
            visit(child, in_function)

    visit(ast.parse(source), False)
    return found


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_no_color_is_frozen_at_import(path):
    assert not frozen_colors(path.read_text(encoding="utf-8"))


def test_frozen_colors_are_detected():
    assert frozen_colors("X = {1: theme.INK}") == [1]
    assert frozen_colors("def f(color=theme.INK): pass") == [1]
    assert not frozen_colors("def f(): return theme.INK")
