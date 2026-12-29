"""Rendu de portée « qualité gravure » avec la police SMuFL Bravura.

Toutes les cotes sont exprimées en *interlignes* (staff spaces) et
reprennent les ``engravingDefaults`` publiés avec Bravura : épaisseur des
lignes, des hampes, débord des lignes supplémentaires, ancrages des hampes.
Le corps de la police vaut 4 interlignes (convention SMuFL), ce qui place
les glyphes exactement sur les lignes.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from kivy.clock import Clock
from kivy.core.text import Label as CoreLabel
from kivy.graphics import Color, Line, Rectangle, RoundedRectangle
from kivy.metrics import dp
from kivy.properties import (
    BooleanProperty, ListProperty, NumericProperty, ObjectProperty, OptionProperty,
)
from kivy.uix.widget import Widget

from ..core.keys import signature_positions
from ..core.notes import (
    BASS, CLEF_ANCHOR_POSITION, MIDDLE_LINE, TOP_LINE, TREBLE, Note, ledger_positions,
    staff_position, stem_up,
)
from . import theme

GLYPHS = {
    TREBLE: "\uE050",  # gClef
    BASS: "\uE062",  # fClef
    "brace": "\uE000",
    "notehead": "\uE0A4",  # noteheadBlack
}
ACCIDENTAL_GLYPHS = {1: "\uE262", -1: "\uE260", 0: "\uE261"}  # dièse, bémol, bécarre
ACCIDENTAL_WIDTH = {1: 1.0, -1: 0.9, 0: 0.7}
KEY_SIGN_STEP = 1.0  # espacement des signes de l'armure (interlignes)
ACCIDENTAL_ROOM = 1.0

# engravingDefaults de Bravura (en interlignes)
STAFF_LINE = 0.13
LEDGER_LINE = 0.16
LEDGER_EXTENSION = 0.4
STEM = 0.12
THIN_BARLINE = 0.16
THICK_BARLINE = 0.5
BARLINE_SEPARATION = 0.4
NOTEHEAD_WIDTH = 1.18
STEM_ANCHOR_Y = 0.168  # stemUpSE / stemDownNW
STEM_LENGTH = 3.5

CLEF_X = 0.9  # position de la clé après le début des lignes
CLEF_AREA = 4.6  # début de la zone de notes
LEFT_MARGIN = 0.4
RIGHT_MARGIN = 0.4
BRACE_AREA = 1.6  # place réservée à l'accolade du système de piano
LABEL_ROW = 2.0  # hauteur réservée aux noms de notes sous la portée

_glyph_cache: dict = {}
_text_cache: dict = {}


def glyph(char: str, px: float):
    """Texture blanche (teintée au dessin) + décalage de la ligne de base."""
    key = (char, int(round(px)))
    if key not in _glyph_cache:
        label = CoreLabel(text=char, font_name="Bravura", font_size=key[1])
        label.refresh()
        tex = label.texture
        baseline_from_bottom = tex.height - label.get_ascent()
        _glyph_cache[key] = (tex, baseline_from_bottom)
        if len(_glyph_cache) > 64:
            _glyph_cache.pop(next(iter(_glyph_cache)))
    return _glyph_cache[key]


def text_texture(text: str, px: float, bold: bool = False):
    key = (text, int(round(px)), bold)
    if key not in _text_cache:
        label = CoreLabel(text=text, font_size=key[1], bold=bold)
        label.refresh()
        _text_cache[key] = label.texture
        if len(_text_cache) > 256:
            _text_cache.pop(next(iter(_text_cache)))
    return _text_cache[key]


@dataclass
class StaffItem:
    clef: str
    position: int  # 0 = ligne du bas de la clé concernée
    x: float  # en interlignes depuis le début des lignes de portée
    color: tuple = field(default_factory=lambda: theme.INK)
    label: Optional[str] = None
    label_color: tuple = field(default_factory=lambda: theme.MUTED)
    alpha: float = 1.0
    show_head: bool = True  # False : seulement le nom sous la portée (écriture)
    accidental: Optional[int] = None  # signe à dessiner devant la note (1 ♯, -1 ♭, 0 ♮)
    chord: tuple = ()  # positions des autres notes (intervalle, accord), même hampe
    head_colors: tuple = ()  # couleur de chaque tête (note puis ``chord``), sinon ``color``


class StaffView(Widget):
    """Portée simple (clé de sol ou de fa) ou système de piano (``grand``)."""

    mode = OptionProperty(TREBLE, options=(TREBLE, BASS, "grand"))
    # Positions extrêmes à faire tenir (relatives à chaque portée).
    pos_range = ListProperty([0, 8])
    min_width_spaces = NumericProperty(24)
    max_space = NumericProperty(dp(18))
    items = ListProperty([])
    show_labels = BooleanProperty(True)
    final_barline = BooleanProperty(False)
    key_fifths = NumericProperty(0)  # armure dessinée après la clé
    accidental_room = BooleanProperty(False)  # réserve la place d'une altération (1re note)
    hit_line = ObjectProperty(None, allownone=True)  # x (interlignes) de la ligne de lecture
    highlight = ObjectProperty(None, allownone=True)  # x (interlignes) de la colonne à écrire
    clip_left = BooleanProperty(False)  # masque les notes qui passent sur la clé
    # Anneau de validation automatique (écriture) : (clef, position, x, fraction
    # restante entre 0 et 1), dessiné à part pour ne pas tout redessiner à 60 i/s.
    ring = ObjectProperty(None, allownone=True)

    def __init__(self, **kw):
        super().__init__(**kw)
        self._trigger = Clock.create_trigger(self.redraw, -1)
        for prop in ("pos", "size", "mode", "pos_range", "items", "show_labels",
                     "final_barline", "hit_line", "highlight", "min_width_spaces", "max_space",
                     "key_fifths"):
            self.bind(**{prop: self._trigger})
        self._ring_trigger = Clock.create_trigger(self.redraw_ring, -1)
        self.bind(ring=self._ring_trigger, pos=self._ring_trigger, size=self._ring_trigger)
        self.space = dp(10)
        self.staff_bottom = {}
        self._trigger()

    # ------------------------------------------------------------ mise en page
    @property
    def staff_left(self) -> float:
        return LEFT_MARGIN + (BRACE_AREA if self.mode == "grand" else 0)

    @property
    def key_width(self) -> float:
        n = abs(int(self.key_fifths))
        return n * KEY_SIGN_STEP + 0.6 if n else 0.0

    @property
    def content_left(self) -> float:
        """Début de la zone des notes, en interlignes depuis le début des lignes."""
        return CLEF_AREA + self.key_width

    @property
    def content_width(self) -> float:
        self.compute_layout()  # la largeur dépend de l'interligne courant
        return self.width / self.space - self.staff_left - self.content_left - RIGHT_MARGIN - 1.2

    def slot_x(self, index: int, count: int) -> float:
        width = self.content_width - (1.4 if self.final_barline else 0)
        room = ACCIDENTAL_ROOM if self.accidental_room else 0.0
        step = (width - room) / max(1, count)
        return self.content_left + room + step * (index + 0.5) - NOTEHEAD_WIDTH / 2

    def _vertical_layout(self):
        low, high = self.pos_range
        above = max((high - TOP_LINE) / 2, 1.4) + 0.9  # au-dessus de la ligne du haut
        below = max(-low / 2, 1.6) + 0.9  # sous la ligne du bas
        if self.show_labels:
            below += LABEL_ROW
        if self.mode == "grand":
            gap = max(-low / 2, (high - TOP_LINE) / 2, 3.0) + 2.0
            total = below + 4 + gap + 4 + above
            return total, below, {BASS: 0.0, TREBLE: 4 + gap}
        return total_single(above, below), below, {self.mode: 0.0}

    def compute_layout(self):
        total, below, offsets = self._vertical_layout()
        width_needed = self.staff_left + self.content_left + self.min_width_spaces + RIGHT_MARGIN
        self.space = max(1.0, min(self.height / total, self.width / width_needed, self.max_space))
        base = self.y + (self.height - total * self.space) / 2 + below * self.space
        self.staff_bottom = {clef: base + off * self.space for clef, off in offsets.items()}
        self.label_y = base - below * self.space + 0.4 * self.space

    def position_at(self, y: float) -> tuple[str, int]:
        """Ligne ou interligne le plus proche d'une ordonnée (écriture de notes).

        Limité à l'étendue ``pos_range`` ; sur un système de piano, choisit la
        portée dont la position candidate est la plus proche.
        """
        self.compute_layout()
        low, high = self.pos_range
        best = None
        for clef, bottom in self.staff_bottom.items():
            pos = round((y - bottom) / (self.space / 2))
            pos = max(low, min(high, pos))
            dist = abs(bottom + pos * self.space / 2 - y)
            if best is None or dist < best[0]:
                best = (dist, clef, pos)
        return best[1], best[2]

    def x_px(self, x_spaces: float) -> float:
        return self.x + (self.staff_left + x_spaces) * self.space

    # ------------------------------------------------------------------ dessin
    def redraw(self, *_):
        self.compute_layout()
        s = self.space
        self.canvas.clear()
        left = self.x + self.staff_left * s
        right = self.right - RIGHT_MARGIN * s
        clefs = [TREBLE, BASS] if self.mode == "grand" else [self.mode]
        with self.canvas:
            Color(*theme.INK)
            for clef in clefs:
                bottom = self.staff_bottom[clef]
                for line in range(5):
                    y = bottom + line * s
                    Rectangle(pos=(left, y - STAFF_LINE * s / 2), size=(right - left, STAFF_LINE * s))
                tex, base = glyph(GLYPHS[clef], 4 * s)
                anchor_y = bottom + CLEF_ANCHOR_POSITION[clef] / 2 * s
                Rectangle(texture=tex, pos=(left + CLEF_X * s, anchor_y - base), size=tex.size)
                fifths = int(self.key_fifths)
                if fifths:
                    tex, base = glyph(ACCIDENTAL_GLYPHS[1 if fifths > 0 else -1], 4 * s)
                    for k, p in enumerate(signature_positions(fifths, clef)):
                        kx = left + (CLEF_AREA - 0.3 + k * KEY_SIGN_STEP) * s
                        Rectangle(texture=tex, pos=(kx, bottom + p / 2 * s - base), size=tex.size)

            if self.mode == "grand":
                top = self.staff_bottom[TREBLE] + 4 * s
                bot = self.staff_bottom[BASS]
                Rectangle(pos=(left - THIN_BARLINE * s / 2, bot), size=(THIN_BARLINE * s, top - bot))
                tex, base = glyph(GLYPHS["brace"], top - bot)
                Rectangle(texture=tex, pos=(left - 0.35 * s - tex.width, bot - base), size=tex.size)

            if self.final_barline:
                top = self.staff_bottom[clefs[0]] + 4 * s
                bot = self.staff_bottom[clefs[-1]]
                Rectangle(pos=(right - THICK_BARLINE * s, bot), size=(THICK_BARLINE * s, top - bot))
                thin_x = right - (THICK_BARLINE + BARLINE_SEPARATION + THIN_BARLINE) * s
                Rectangle(pos=(thin_x, bot), size=(THIN_BARLINE * s, top - bot))

            if self.hit_line is not None:
                top = self.staff_bottom[clefs[0]] + 6.5 * s
                bot = self.staff_bottom[clefs[-1]] - 2.5 * s
                x = self.x_px(self.hit_line)
                Color(*theme.with_alpha(theme.ACCENT, 0.10))
                Rectangle(pos=(x - 0.9 * s, bot), size=(NOTEHEAD_WIDTH * s + 1.8 * s, top - bot))
                Color(*theme.with_alpha(theme.ACCENT, 0.55))
                Rectangle(pos=(x + NOTEHEAD_WIDTH * s / 2 - dp(1), bot), size=(dp(2), top - bot))

            if self.highlight is not None:
                top = self.staff_bottom[clefs[0]] + 4 * s
                bot = self.staff_bottom[clefs[-1]]
                pad = 1.6 * s
                x = self.x_px(self.highlight)
                Color(*theme.with_alpha(theme.ACCENT, 0.08))
                Rectangle(pos=(x - 0.7 * s, bot - pad), size=(NOTEHEAD_WIDTH * s + 1.4 * s, top - bot + 2 * pad))

            for item in self.items:
                self._draw_note(item)

    def redraw_ring(self, *_):
        self.canvas.after.clear()
        if self.ring is None:
            return
        clef, position, x, frac = self.ring
        self.compute_layout()
        bottom = self.staff_bottom.get(clef)
        if bottom is None:
            return
        s = self.space
        cx = self.x_px(x) + NOTEHEAD_WIDTH * s / 2
        cy = bottom + position / 2 * s
        r = 1.25 * s
        with self.canvas.after:
            Color(*theme.with_alpha(theme.ACCENT, 0.18))
            Line(circle=(cx, cy, r), width=dp(1.5))
            if frac > 0:
                Color(*theme.with_alpha(theme.ACCENT, 0.9))
                Line(circle=(cx, cy, r, 0, 360 * min(1.0, frac)), width=dp(2))

    def _draw_note(self, item: StaffItem):
        s = self.space
        alpha = item.alpha
        if self.clip_left:
            fade_end = self.content_left - 0.6
            if item.x < fade_end - 1.5:
                return
            if item.x < fade_end:
                alpha *= max(0.0, (item.x - (fade_end - 1.5)) / 1.5)
        if alpha <= 0:
            return
        bottom = self.staff_bottom.get(item.clef)
        if bottom is None:
            return
        x = self.x_px(item.x)
        y = bottom + item.position / 2 * s
        color = item.color
        if not item.show_head:
            self._draw_label(item, x, alpha)
            return

        positions = [item.position, *item.chord]
        colors = list(item.head_colors) or [color] * len(positions)
        Color(*color[:3], alpha)
        ledgers = set(ledger_positions(min(positions))) | set(ledger_positions(max(positions)))
        seconds = any(abs(a - b) == 1 for a in positions for b in positions)
        ext = LEDGER_EXTENSION + (NOTEHEAD_WIDTH - STEM if seconds else 0)
        for lp in sorted(ledgers):
            ly = bottom + lp / 2 * s
            Rectangle(pos=(x - ext * s, ly - LEDGER_LINE * s / 2),
                      size=((NOTEHEAD_WIDTH + LEDGER_EXTENSION + ext) * s, LEDGER_LINE * s))

        # Sens de la hampe : selon la note la plus éloignée de la ligne du milieu.
        far = max(positions, key=lambda p: (abs(p - MIDDLE_LINE), -p))
        up = stem_up(far) if len(positions) > 1 else stem_up(item.position)
        # Secondes : la tête d'une note voisine passe de l'autre côté de la hampe.
        shift = (NOTEHEAD_WIDTH - STEM) * s
        order = sorted(range(len(positions)), key=lambda i: positions[i], reverse=not up)
        offsets = {}
        prev = None
        for i in order:
            p = positions[i]
            displaced = prev is not None and abs(p - positions[prev]) == 1 and not offsets[prev]
            offsets[i] = (shift if up else -shift) if displaced else 0.0
            prev = i
        tex, base = glyph(GLYPHS["notehead"], 4 * s)
        for i, p in enumerate(positions):
            Color(*colors[i][:3], alpha)
            Rectangle(texture=tex, pos=(x + offsets[i], bottom + p / 2 * s - base), size=tex.size)
        Color(*color[:3], alpha)
        if item.accidental is not None:
            atex, abase = glyph(ACCIDENTAL_GLYPHS[item.accidental], 4 * s)
            ax = x - (0.25 + ACCIDENTAL_WIDTH[item.accidental]) * s + min(0.0, *offsets.values())
            Rectangle(texture=atex, pos=(ax, y - abase), size=atex.size)

        # Hampe : longueur 3,5 interlignes depuis la note extrême, prolongée jusqu'à la
        # ligne du milieu pour les notes éloignées de la portée.
        lo, hi = min(positions), max(positions)
        start, end = (lo, hi) if up else (hi, lo)
        to_middle = abs(MIDDLE_LINE - end) / 2
        length = max(STEM_LENGTH, to_middle) * s
        y0 = bottom + start / 2 * s
        y1 = bottom + end / 2 * s
        if up:
            sx = x + (NOTEHEAD_WIDTH - STEM) * s
            Rectangle(pos=(sx, y0 + STEM_ANCHOR_Y * s), size=(STEM * s, y1 - y0 + length - STEM_ANCHOR_Y * s))
        else:
            Rectangle(pos=(x, y1 - length), size=(STEM * s, y0 - y1 + length - STEM_ANCHOR_Y * s))

        self._draw_label(item, x, alpha)

    def _draw_label(self, item: StaffItem, x: float, alpha: float):
        s = self.space
        if item.label and self.show_labels:
            ltex = text_texture(item.label, min(1.35 * s, dp(15)), bold=True)
            Color(*item.label_color[:3], alpha)
            cx = x + NOTEHEAD_WIDTH * s / 2
            Rectangle(texture=ltex, pos=(cx - ltex.width / 2, self.label_y), size=ltex.size)


def total_single(above: float, below: float) -> float:
    return below + 4 + above


class NoteColumns(Widget):
    """Petite portée d'une carte de l'accueil : les notes ``(clé, degré)``, toutes de la même clé,
    en bleu et sans hampe, chacune dans une colonne claire avec son nom dessous."""

    NAME_ROW = dp(22)
    GAP = dp(6)
    HEAD_SCALE = 1.25  # têtes plus grosses que la gravure, pour se voir en petit

    def __init__(self, notes, naming, **kw):
        super().__init__(**kw)
        self.clef = notes[0][0]
        self.places = [staff_position(Note(step), self.clef) for _, step in notes]
        self.names = [Note(step).name(naming) for _, step in notes]
        self._trigger = Clock.create_trigger(self._draw, -1)
        self.bind(pos=self._trigger, size=self._trigger)
        self._trigger()

    def _draw(self, *_):
        self.canvas.clear()
        low, high = min(-1, *self.places), max(TOP_LINE + 1, *self.places)
        spaces = (high - low) / 2 + 1.2
        s = max(1.0, min(dp(9.5), (self.height - self.NAME_ROW - self.GAP) / spaces))
        column = spaces * s + self.NAME_ROW + self.GAP
        foot = self.y + (self.height - column) / 2
        bottom = foot + self.NAME_ROW + self.GAP / 2 + (0.6 - low / 2) * s
        notes_x = self.x + 3.9 * s  # après la clé
        slot = (self.right - notes_x) / len(self.places)
        width = min(dp(40), slot - self.GAP)
        centres = [notes_x + slot * (i + 0.5) for i in range(len(self.places))]
        with self.canvas:
            Color(*theme.BLUE_SOFT)
            for cx in centres:
                RoundedRectangle(pos=(cx - width / 2, foot), size=(width, column), radius=[dp(10)])
            Color(*theme.FAINT)
            for line in range(5):
                Rectangle(pos=(self.x, bottom + line * s - dp(0.5)), size=(self.width, dp(1)))
            Color(*theme.INK)
            tex, base = glyph(GLYPHS[self.clef], 4 * s)
            anchor_y = bottom + CLEF_ANCHOR_POSITION[self.clef] / 2 * s
            Rectangle(texture=tex, pos=(self.x + 0.4 * s, anchor_y - base), size=tex.size)
            Color(*theme.BLUE)
            tex, base = glyph(GLYPHS["notehead"], 4 * s * self.HEAD_SCALE)
            head = NOTEHEAD_WIDTH * s * self.HEAD_SCALE
            for cx, place, name in zip(centres, self.places, self.names):
                for p in ledger_positions(place):
                    Rectangle(pos=(cx - head * 0.85, bottom + p / 2 * s - dp(0.75)),
                              size=(head * 1.7, dp(1.5)))
                Rectangle(texture=tex, pos=(cx - head / 2, bottom + place / 2 * s - base),
                          size=tex.size)
                text = text_texture(name, dp(14), bold=True)
                Rectangle(texture=text, size=text.size,
                          pos=(round(cx - text.width / 2),
                               round(foot + (self.NAME_ROW - text.height) / 2)))
