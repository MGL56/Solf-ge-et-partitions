"""Textes à traduire : liste ceux qui manquent, ou ne servent plus, dans solfege/lang/.

    python3 tools/translations.py            # résumé par langue
    python3 tools/translations.py en         # textes manquants en anglais, au format JSON

Les textes sont relevés dans le code (``tr``, ``trn``, ``N_``, ``Table``, ``Options``, titres des
écrans), dans les données des leçons et du parcours, et dans le catalogue.
"""
from __future__ import annotations

import ast
import importlib
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from solfege.core import i18n  # noqa: E402

DIRECT = {"tr": 1, "N_": 1, "trn": 2}  # nombre d'arguments qui sont des textes
CATALOGUE_FIELDS = ("title", "composer", "source", "edition", "arrangement")
DRAWS = 60  # tirages des questions de chaque leçon, pour en voir toutes les variantes


def app_files():
    return [ROOT / "main.py", *(p for p in sorted((ROOT / "solfege").rglob("*.py"))
                                if "vendor" not in p.parts and p.name != "i18n.py")]


def _literals(node):
    """Textes d'une valeur de ``Table`` ou d'``Options`` (les clés n'en sont pas)."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        yield node.value
    elif isinstance(node, ast.Dict):
        for value in node.values:
            yield from _literals(value)
    elif isinstance(node, (ast.Tuple, ast.List)):
        for value in node.elts:
            yield from _literals(value)


def _in_code(path):
    """``(texte, pluriel ou None)`` de chaque appel."""
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            name = node.func.id
            if name in DIRECT:
                args = [_strings(a) for a in node.args[:DIRECT[name]]]
                if name == "trn":
                    yield args[0][0], args[1][0]
                else:
                    yield from ((t, None) for t in args[0])
            elif name == "Table" and node.args:
                yield from ((t, None) for t in _literals(node.args[0]))
            elif name == "Options":
                for option in node.args[0].elts:
                    yield option.elts[1].value, None
        elif isinstance(node, ast.ClassDef) and path.parent.name == "screens":
            for item in node.body:
                if (isinstance(item, ast.Assign) and item.targets[0].id == "title"
                        and isinstance(item.value, ast.Constant)):
                    yield item.value.value, None


def _strings(node):
    """Texte littéral, ou les deux d'un ``a if … else b``."""
    if isinstance(node, ast.Constant):
        return [node.value]
    if isinstance(node, ast.IfExp):
        return _strings(node.body) + _strings(node.orelse)
    return []


class _Seen(dict):
    """Remplace les traductions, pour noter les textes demandés."""

    def __init__(self):
        super().__init__()
        self.asked = set()

    def get(self, key, default=None):
        self.asked.add(key)
        return default


def _in_lessons():
    from solfege.core import theory

    before, fill = i18n._texts, i18n._fill
    i18n._texts, filled = _Seen(), set()

    def noted(text, values):  # un texte déjà complété n'est plus à traduire
        done = fill(text, values)
        if done != text:
            filled.add(done)
        return done

    i18n._fill = noted
    try:
        for lesson in theory.LESSONS:
            for seed in range(DRAWS):
                lesson.questions(random.Random(seed))
        written = {n.value for n in ast.walk(ast.parse(Path(theory.__file__).read_text("utf-8")))
                   if isinstance(n, ast.Constant)}
        return (i18n._texts.asked - filled) & written  # sans ceux assemblés de plusieurs textes
    finally:
        i18n._texts, i18n._fill = before, fill


def keys() -> dict:
    """``{texte français: pluriel, ou None}`` de tout ce qui s'affiche."""
    found = {}
    for path in app_files():
        for one, many in _in_code(path):
            found[one] = many or found.get(one)
    for path in sorted((ROOT / "solfege" / "core").glob("*.py")):
        importlib.import_module(f"solfege.core.{path.stem}")
    from solfege.core import journey, levels  # noqa: F401  (objectifs créés à l'import)
    pieces = json.loads((ROOT / "assets/catalogue/catalogue.json").read_text(encoding="utf-8"))
    pieces = pieces["pieces"] if isinstance(pieces, dict) else pieces
    shown = {p[f] for p in pieces for f in CATALOGUE_FIELDS if isinstance(p.get(f), str)}
    shown |= {json.loads(p.read_text(encoding="utf-8"))["title"]
              for p in (ROOT / "assets/examples").glob("*/example.json")}
    for text in sorted(i18n.sources | _in_lessons() | shown | {"{day}/{month}", i18n.LABELLED}):
        found.setdefault(text, None)
    return {k: v for k, v in found.items() if any(c.isalpha() for c in i18n._NOTE.sub("", k))}


def main():
    wanted = keys()
    if len(sys.argv) > 1:
        texts = i18n.load(sys.argv[1])
        print(json.dumps({k: [k, v] if v else k for k, v in wanted.items() if k not in texts},
                         ensure_ascii=False, indent=1))
        return
    for lang in i18n.LANGUAGES:
        if lang != i18n.FRENCH:
            texts = i18n.load(lang)
            print(f"{lang} : {len(wanted.keys() - texts.keys())} manquants, "
                  f"{len(texts.keys() - wanted.keys())} inutiles, sur {len(wanted)}")


if __name__ == "__main__":
    main()
