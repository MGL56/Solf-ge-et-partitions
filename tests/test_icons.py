"""Chaque icône demandée par un écran existe dans ``MODE_ICONS``."""
import ast
from pathlib import Path

UI = Path(__file__).resolve().parents[1] / "solfege" / "ui"


def _tree(path):
    return ast.parse(path.read_text(encoding="utf-8"))


def _known():
    for node in _tree(UI / "widgets.py").body:
        if isinstance(node, ast.Assign) and node.targets[0].id == "MODE_ICONS":
            return {key.value for key in node.value.keys}


def _strings(node):
    """Textes possibles d'une valeur : ``"a"`` ou ``"a" if … else "b"``."""
    if isinstance(node, ast.IfExp):
        return _strings(node.body) + _strings(node.orelse)
    return [node.value] if isinstance(node, ast.Constant) and node.value else []


def _asked(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = getattr(node.func, "id", "")
            if name in ("section", "StatTile") and len(node.args) > 1:
                yield from _strings(node.args[-1])
            if name in ("primary", "secondary", "SwitchRow", "FoldPanel"):
                for kw in node.keywords:
                    if kw.arg == "icon":
                        yield from _strings(kw.value)
        elif isinstance(node, ast.Tuple) and len(node.elts) == 4:  # action de ``confirm``
            if isinstance(node.elts[2], ast.Constant) and isinstance(node.elts[2].value, bool):
                yield from _strings(node.elts[3])


def test_every_icon_exists():
    known = _known()
    asked = {(path.name, icon) for path in UI.rglob("*.py") for icon in _asked(_tree(path))}
    assert len(asked) > 50
    assert not {pair for pair in asked if pair[1] not in known}
