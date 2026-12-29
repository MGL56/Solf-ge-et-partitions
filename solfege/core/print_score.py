"""Partition à imprimer : pages A4 en noir sur blanc, dans un document HTML autonome.

La gravure est celle de l'écran (``engrave``), refaite à la largeur du papier puis coupée en
pages entre deux systèmes. Chaque page est un dessin SVG. Les signes de musique y sont des
contours (``assets/print_glyphs.json``, voir ``tools/print_glyphs.py``) : aucune police à charger
avant d'imprimer.
"""
from __future__ import annotations

import json
import os
from dataclasses import replace
from html import escape

from . import i18n
from .engrave import Glyph, Rect, Strip, Text, engrave
from .musicxml import Score

GLYPHS_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))), "assets", "print_glyphs.json")
READY_TITLE = "partition-prete"  # titre du document, lu pour savoir que la page est chargée

WIDTH, HEIGHT = 210, 297  # A4, en millimètres
MARGIN = 12
FOOTER = 6  # place du numéro de page
SPACE = 1.75  # interligne : portée de 7 mm, taille courante des partitions de piano
MAX_GAP = 5.0  # interlignes ajoutés au plus entre deux systèmes pour remplir la page

STYLE = """@page { size: A4; margin: 0 }
html, body { margin: 0; padding: 0; background: #fff }
svg { display: block; width: 100vw; height: 99.5vh; break-after: page; break-inside: avoid }
svg:last-of-type { break-after: auto }
text { font-family: serif }"""


def _num(value: float) -> str:
    return f"{value:.3f}".rstrip("0").rstrip(".")


def paginate(page, room: float) -> list[list[tuple]]:
    """Répartit les systèmes en pages de ``room`` interlignes : ``[(système, décalage)]``."""
    pages: list[list] = []
    top = 0.0
    for system in page.systems:
        if not pages or system.bottom - top > room:
            top = system.top if pages else 0.0  # la première page garde le titre
            pages.append([])
        pages[-1].append((system, -top))
    for content in pages[:-1]:
        if len(content) > 1:
            last, shift = content[-1]
            gap = min(MAX_GAP, (room - last.bottom - shift) / (len(content) - 1))
            content[:] = [(s, dy + k * gap) for k, (s, dy) in enumerate(content)]
    return pages


class _Drawing:
    def __init__(self):
        with open(GLYPHS_FILE, encoding="utf-8") as f:
            self.glyphs = json.load(f)
        self.used: set[str] = set()

    def item(self, item) -> str:
        if isinstance(item, Rect):
            return (f'<rect x="{_num(item.x)}" y="{_num(item.y)}" width="{_num(item.w)}" '
                    f'height="{_num(item.h)}"/>')
        if isinstance(item, Strip):  # bande de triangles : un bord à l'aller, l'autre au retour
            outline = item.points[::2] + item.points[1::2][::-1]
            return '<path d="M' + "L".join(f"{_num(x)} {_num(y)}" for x, y in outline) + 'Z"/>'
        if isinstance(item, Text):
            anchor = {"left": "start", "center": "middle", "right": "end"}[item.align]
            style = ' font-weight="bold"' if item.bold else ""
            style += ' font-style="italic"' if item.italic else ""
            return (f'<text x="{_num(item.x)}" y="{_num(item.y + 0.35 * item.size)}" '
                    f'font-size="{_num(item.size)}" text-anchor="{anchor}"{style}>'
                    f"{escape(item.text)}</text>")
        return self._glyph(item)

    def _glyph(self, item: Glyph) -> str:
        keys = [f"{ord(char):04X}" for char in item.char]
        x = item.x
        if item.align != "left":
            width = sum(self.glyphs[key][0] for key in keys) * item.scale
            x -= width / 2 if item.align == "center" else width
        out = []
        for key in keys:
            self.used.add(key)
            scale = f" scale({_num(item.scale)})" if item.scale != 1 else ""
            out.append(f'<use href="#g{key}" transform="translate({_num(x)} {_num(item.y)})'
                       f'{scale}"/>')
            x += self.glyphs[key][0] * item.scale
        return "".join(out)

    def defs(self) -> str:
        return "<defs>" + "".join(f'<path id="g{key}" d="{self.glyphs[key][1]}"/>'
                                  for key in sorted(self.used)) + "</defs>"


def _fit(text: Text, width: float) -> Text:
    """Rapetisse un titre trop long pour tenir sur une ligne."""
    needed = 0.6 * text.size * len(text.text)
    return replace(text, size=text.size * width / needed) if needed > width else text


def to_html(score: Score, title: str) -> str:
    """Document à imprimer, une page de papier par dessin."""
    score = replace(score, title=title)
    space = SPACE
    height = HEIGHT - 2 * MARGIN - FOOTER
    layout = engrave(score, (WIDTH - 2 * MARGIN) / space)
    tallest = max((s.bottom - (s.top if k else 0) for k, s in enumerate(layout.systems)),
                  default=0)
    if tallest * space > height:  # beaucoup de portées : plus petit, pour ne rien couper
        # Plus petit, les lignes portent plus de mesures et peuvent être un peu plus hautes.
        space = 0.9 * height / tallest
        layout = engrave(score, (WIDTH - 2 * MARGIN) / space)
    pages = paginate(layout, height / space)

    drawing = _Drawing()
    bodies = []
    for number, content in enumerate(pages, start=1):
        parts = []
        if number == 1:
            parts += [drawing.item(_fit(text, layout.width)) for text in layout.header]
        for system, shift in content:
            items = "".join(drawing.item(item) for item in system.items)
            parts.append(f'<g transform="translate(0 {_num(shift)})">{items}</g>')
        footer = ""
        if len(pages) > 1:
            footer = (f'<text x="{WIDTH / 2}" y="{HEIGHT - MARGIN}" font-size="3" '
                      f'text-anchor="middle">{number} / {len(pages)}</text>')
        bodies.append(f'<g transform="translate({MARGIN} {MARGIN}) scale({_num(space)})">'
                      f'{"".join(parts)}</g>{footer}')
    defs = drawing.defs()
    svgs = "\n".join(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" fill="#000">'
        f'{defs if k == 0 else ""}{body}</svg>' for k, body in enumerate(bodies))
    return (f'<!DOCTYPE html>\n<html lang="{i18n.language}"><head><meta charset="utf-8">'
            f"<title>{READY_TITLE}</title><style>{STYLE}</style></head>\n<body>{svgs}</body></html>")
