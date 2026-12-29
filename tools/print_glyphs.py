"""Contours des signes de musique pour l'impression : écrit ``assets/print_glyphs.json``.

Reprend de Bravura tous les signes cités dans ``solfege/core/engrave.py``. À relancer si la
gravure en utilise de nouveaux (``tests/test_print_score.py`` le signale) :

    uv run --with fonttools tools/print_glyphs.py
"""
import json
import os

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    with open(os.path.join(ROOT, "solfege", "core", "engrave.py"), encoding="utf-8") as f:
        source = f.read()
    codes = sorted({int(part[:4], 16) for part in source.split("\\u")[1:]})
    font = TTFont(os.path.join(ROOT, "assets", "fonts", "Bravura.otf"))
    names, shapes = font.getBestCmap(), font.getGlyphSet()
    unit = 4 / font["head"].unitsPerEm  # un corps = 4 interlignes
    glyphs = {}
    for code in codes:
        shape = shapes[names[code]]
        pen = SVGPathPen(shapes, ntos=lambda v: f"{v:.3f}".rstrip("0").rstrip("."))
        shape.draw(TransformPen(pen, (unit, 0, 0, -unit, 0, 0)))  # y vers le bas
        glyphs[f"{code:04X}"] = [round(shape.width * unit, 3), pen.getCommands()]
    out = os.path.join(ROOT, "assets", "print_glyphs.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(glyphs, f, indent=0)
        f.write("\n")
    print(f"{len(glyphs)} signes, {os.path.getsize(out) // 1024} Ko")


if __name__ == "__main__":
    main()
