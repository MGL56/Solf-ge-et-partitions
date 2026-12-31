"""Mise en page (gravure) d'une partition pour l'écran du téléphone.

On ne reprend pas la mise en page du PDF : la partition est recomposée pour
la largeur de l'écran (systèmes plus courts, défilement vertical).

Le résultat est une *liste d'affichage* en interlignes (staff spaces), sans
Kivy, donc testable : glyphes Bravura (SMuFL), rectangles, bandes de
triangles (ligatures, liaisons) et textes. Coordonnées : x vers la droite,
y vers le **bas** depuis le haut de la page. Une position de portée ``p``
(0 = ligne du bas, 8 = ligne du haut) est à ``y = ligne_du_bas - p / 2``.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Optional

from .dynamics import spans
from .keys import FLAT_POS, SHARP_POS, key_alters  # noqa: F401 (key_alters réexporté)
from .musicxml import (
    ALTO, BASS, BASS_8VB, PERCUSSION, TENOR, TREBLE, TREBLE_8VB, Score, ScoreNote,
)

# ------------------------------------------------------------------ glyphes
CLEF_GLYPH = {TREBLE: "\uE050", TREBLE_8VB: "\uE052", BASS: "\uE062", BASS_8VB: "\uE064",
              ALTO: "\uE05C", TENOR: "\uE05C", PERCUSSION: "\uE069"}
CLEF_ANCHOR = {TREBLE: 2, TREBLE_8VB: 2, BASS: 6, BASS_8VB: 6, ALTO: 4, TENOR: 6, PERCUSSION: 4}
CLEF_WIDTH = 2.8
HEAD = {"breve": "\uE0A0", "whole": "\uE0A2", "half": "\uE0A3"}
HEAD_BLACK = "\uE0A4"
HEAD_WIDTH = {"breve": 2.0, "whole": 1.69}
BLACK_WIDTH = 1.18
REST = {"breve": "\uE4E2", "whole": "\uE4E3", "half": "\uE4E4", "quarter": "\uE4E5",
        "eighth": "\uE4E6", "16th": "\uE4E7", "32nd": "\uE4E8", "64th": "\uE4E9",
        "128th": "\uE4EA"}
REST_WIDTH = {"whole": 1.13, "half": 1.13, "quarter": 1.08, "eighth": 1.0, "16th": 1.28}
# Hauteur du signe au-dessus et en dessous de son origine, en positions de portée.
REST_EXTENT = {"breve": (2, 0), "whole": (0.1, 1.1), "half": (1.1, 0), "quarter": (3, 3),
               "eighth": (1.4, 2), "16th": (1.5, 4), "32nd": (3.4, 4), "64th": (3.5, 6),
               "128th": (5.5, 6)}
REST_CLEARANCE = 0.5  # entre un silence et la note d'une autre voix, en positions
FLAG_LEVEL = {"eighth": 1, "16th": 2, "32nd": 3, "64th": 4, "128th": 5}
FLAG_UP = {1: "\uE240", 2: "\uE242", 3: "\uE244", 4: "\uE246", 5: "\uE248"}
FLAG_DOWN = {1: "\uE241", 2: "\uE243", 3: "\uE245", 4: "\uE247", 5: "\uE249"}
ACC_GLYPH = {1: "\uE262", -1: "\uE260", 0: "\uE261", 2: "\uE263", -2: "\uE264"}
ACC_WIDTH = {1: 1.0, -1: 0.9, 0: 0.7, 2: 1.0, -2: 1.65}
DOT = "\uE1E7"
DYNAMIC = {"pppp": "\uE529", "ppp": "\uE52A", "pp": "\uE52B", "p": "\uE520", "mp": "\uE52C",
           "mf": "\uE52D", "f": "\uE522", "ff": "\uE52F", "fff": "\uE530", "ffff": "\uE531",
           "fp": "\uE534", "fz": "\uE535", "sf": "\uE536", "sfp": "\uE537", "sfz": "\uE539",
           "sffz": "\uE53B", "rf": "\uE53C", "rfz": "\uE53D"}
DYNAMIC_WIDTH = {"pppp": 5.7, "ppp": 4.3, "pp": 2.9, "p": 1.5, "mp": 3.3, "mf": 3.2, "f": 1.5,
                 "ff": 2.4, "fff": 3.3, "ffff": 4.3, "fp": 2.5, "fz": 2.0, "sf": 2.4, "sfp": 3.4,
                 "sfz": 2.9, "sffz": 3.9, "rf": 2.5, "rfz": 3.0}
# Signe au-dessus de la note, signe en dessous. Celui du dessous pend à partir de son origine.
ARTICULATIONS = {"staccato": ("\uE4A2", "\uE4A3"), "staccatissimo": ("\uE4A6", "\uE4A7"),
                 "tenuto": ("\uE4A4", "\uE4A5"), "accent": ("\uE4A0", "\uE4A1"),
                 "strong-accent": ("\uE4AC", "\uE4AD")}  # du plus près au plus loin de la note
ARTICULATION_HEIGHT = {"staccato": 0.35, "staccatissimo": 1.2, "tenuto": 0.2, "accent": 1.0,
                       "strong-accent": 1.1}
BRACE = "\uE000"
TIME_DIGITS = "\uE080\uE081\uE082\uE083\uE084\uE085\uE086\uE087\uE088\uE089"
TIME_COMMON, TIME_CUT = "\uE08A", "\uE08B"

# Cotes de gravure de Bravura (interlignes)
STAFF_LINE = 0.13
LEDGER = 0.16
LEDGER_EXT = 0.4
STEM = 0.12
STEM_ANCHOR = 0.168
STEM_LEN = 3.5
BEAM = 0.5
BEAM_GAP = 0.25
THIN = 0.16
THICK = 0.5
BAR_SEP = 0.4
TIE_MID = 0.22
REPEAT_WIDTH = 1.9  # barre de reprise de début (épaisse, fine, points)

# Armures : positions sur la portée en clé de sol (voir keys.py), décalées selon la clé.
KEY_SHIFT = {TREBLE: 0, TREBLE_8VB: 0, BASS: -2, BASS_8VB: -2, ALTO: -1, TENOR: 1,
             PERCUSSION: 0}

DYNAMICS_ROOM = 2.6  # hauteur réservée sous une portée qui a des nuances
WEDGE_OPEN = 0.6  # demi-ouverture d'un soufflet
WEDGE_LINE = 0.16

LEFT = 2.2  # marge gauche de page (place pour l'accolade)
RIGHT = 0.6
MEASURE_PAD_LEFT = 1.2
MEASURE_PAD_RIGHT = 0.6
MIN_STRETCH = 0.88  # serrage accepté pour faire tenir une mesure de plus


# ------------------------------------------------------------ primitives
@dataclass
class Glyph:
    char: str
    x: float
    y: float  # ligne de base
    scale: float = 1.0
    align: str = "left"  # left / center / right : position de x sur le glyphe
    note_id: Optional[int] = None


@dataclass
class Rect:
    x: float
    y: float  # haut
    w: float
    h: float


@dataclass
class Strip:
    """Bande de triangles (ligatures, liaisons) : points (x, y) alternés."""

    points: list


@dataclass
class Text:
    text: str
    x: float
    y: float  # centre vertical
    size: float = 1.4  # hauteur en interlignes
    bold: bool = False
    align: str = "left"  # left / center / right
    italic: bool = False


@dataclass
class StaffRef:
    part: int
    staff: int
    y: float  # ligne du bas


@dataclass
class System:
    top: float
    bottom: float
    staves: list = field(default_factory=list)  # [StaffRef]
    measures: list = field(default_factory=list)  # [(index, x0, x1)]
    slices: dict = field(default_factory=dict)  # (mesure, position) → x du centre des têtes
    items: list = field(default_factory=list)
    x0: float = 0.0  # début des lignes
    x1: float = 0.0

    @property
    def staff_top(self) -> float:
        return self.staves[0].y - 4

    @property
    def staff_bottom(self) -> float:
        return self.staves[-1].y


@dataclass
class Page:
    width: float
    height: float = 0.0
    header: list = field(default_factory=list)
    systems: list = field(default_factory=list)
    heads: dict = field(default_factory=dict)  # note_id → [(système, Glyph)], silences compris

    def system_at(self, y: float) -> Optional[int]:
        best = None
        for i, s in enumerate(self.systems):
            d = 0 if s.top <= y <= s.bottom else min(abs(y - s.top), abs(y - s.bottom))
            if best is None or d < best[0]:
                best = (d, i)
        return best[1] if best else None

    def locate(self, measure: int, onset: Fraction) -> Optional[tuple[int, float]]:
        """(système, x) d'une position de la partition, pour le curseur."""
        for i, s in enumerate(self.systems):
            if (measure, onset) in s.slices:
                return i, s.slices[(measure, onset)]
        for i, s in enumerate(self.systems):
            for index, x0, _x1 in s.measures:
                if index == measure:
                    return i, x0 + MEASURE_PAD_LEFT
        return None

    def hit(self, x: float, y: float) -> Optional[tuple[int, Fraction]]:
        """Position (mesure, instant) la plus proche d'un point touché."""
        i = self.system_at(y)
        if i is None:
            return None
        slices = self.systems[i].slices
        if not slices:
            return None
        return min(slices, key=lambda k: abs(slices[k] - x))

    def note_at(self, x: float, y: float, reach: float = 3.0) -> Optional[int]:
        """Note ou silence le plus proche d'un point, à ``reach`` interlignes au plus."""
        best = None
        for note_id, glyphs in self.heads.items():
            for _si, g in glyphs:
                cx = g.x if g.align == "center" else g.x + BLACK_WIDTH / 2
                d = math.hypot(cx - x, g.y - y)
                if d <= reach and (best is None or d < best[0]):
                    best = (d, note_id)
        return best[1] if best else None


# ----------------------------------------------------------- utilitaires
def spacing(gap: Fraction) -> float:
    """Espace après une note selon la durée jusqu'à la suivante."""
    q = max(float(gap), 1 / 16)
    return 1.35 + 2.1 * q ** 0.6


def key_width(fifths: int) -> float:
    return abs(fifths) * 1.0 + (0.8 if fifths else 0)


def time_width(time) -> float:
    if not time:
        return 0.0
    digits = max(len(str(time[0])), len(str(time[1])))
    return 1.9 * digits + 1.0


def head_char(note: ScoreNote) -> str:
    return HEAD.get(note.type or "quarter", HEAD_BLACK)


def head_width(note: ScoreNote) -> float:
    return HEAD_WIDTH.get(note.type or "quarter", BLACK_WIDTH)


def has_stem(note: ScoreNote) -> bool:
    return (note.type not in ("whole", "breve", "long", "maxima")) and note.stem != "none"


@dataclass
class Chord:
    notes: list  # ScoreNote, du grave à l'aigu (par position)
    part: int
    staff: int
    voice: str
    onset: Fraction
    measure: int
    up: bool = True
    x: float = 0.0  # bord gauche des têtes (colonne principale)
    stem_x: float = 0.0
    stem_end: Optional[float] = None
    beam_group: Optional[int] = None

    @property
    def main(self) -> ScoreNote:
        return self.notes[0]

    @property
    def low(self) -> int:
        return self.notes[0].position

    @property
    def high(self) -> int:
        return self.notes[-1].position

    @property
    def flag_level(self) -> int:
        return FLAG_LEVEL.get(self.main.type or "", 0)


# --------------------------------------------------------------- graveur
class Engraver:
    def __init__(self, score: Score, width: float, show_title: bool = True, per_line: int = 0,
                 max_width: float = math.inf):
        self.score = score
        self.width = max(width, 24.0)
        self.per_line = per_line  # mesures par ligne (0 : selon la place)
        self.max_width = max_width  # largeur à ne pas dépasser pour les faire tenir
        self.show_title = show_title
        self.n = score.measure_count
        self.staves = [(pi, st) for pi, part in enumerate(score.parts)
                       for st in range(1, part.staves + 1)]
        self._prepare_measures()

    # -------------------------------------------------- analyse des mesures
    def _prepare_measures(self):
        score = self.score
        self.state = []  # par mesure : clés, armure, chiffrage en vigueur au début
        clefs = {}
        keys = {}
        time = None
        for i in range(self.n):
            changes = {"clefs": {}, "key": {}, "time": None}
            for pi, part in enumerate(score.parts):
                if i >= len(part.measures):
                    continue
                m = part.measures[i]
                for staff, clef in m.clefs.items():
                    if clefs.get((pi, staff)) != clef:
                        changes["clefs"][(pi, staff)] = clef
                    clefs[(pi, staff)] = clef
                if m.key is not None and keys.get(pi) != m.key:
                    changes["key"][pi] = m.key
                    keys[pi] = m.key
                if m.time and m.time != time:
                    changes["time"] = (m.time, m.time_symbol)
                    time = m.time
                for _pos, staff, clef in m.clef_changes:
                    clefs[(pi, staff)] = clef
            self.state.append({"clefs": dict(clefs), "keys": dict(keys), "time": time,
                               "changes": changes})
        for pi, part in enumerate(score.parts):
            for st in range(1, part.staves + 1):
                for s in self.state:
                    s["clefs"].setdefault((pi, st), TREBLE if st == 1 else BASS)

        self.wedges = [(pi, span) for pi, part in enumerate(score.parts) for span in spans(part)]

        # Accords, ligatures et altérations affichées
        self.chords: list[list[Chord]] = []
        self.accidentals: dict[int, int] = {}
        for i in range(self.n):
            self.chords.append(self._measure_chords(i))
        self.beams: list[list[Chord]] = []
        for i in range(self.n):
            self._beam_groups(self.chords[i])

        # Colonnes horizontales de chaque mesure
        self.columns = []  # par mesure : [(position, avant, après)]
        self.natural = []  # largeur naturelle de la mesure
        for i in range(self.n):
            cols = self._measure_columns(i)
            self.columns.append(cols)
            width = MEASURE_PAD_LEFT + sum(pre + post for _o, pre, post in cols) + MEASURE_PAD_RIGHT
            self.natural.append(max(width, 4.0))

    def _measure_chords(self, i: int) -> list[Chord]:
        chords: list[Chord] = []
        for pi, part in enumerate(self.score.parts):
            if i >= len(part.measures):
                continue
            m = part.measures[i]
            fifths = self.state[i]["keys"].get(pi, 0)
            base = key_alters(fifths)
            current: dict = {}
            groups: dict = {}
            order = []
            for note in m.notes:
                if not note.rest and note.step is not None:
                    k = (note.staff, note.step)
                    expected = current.get(k, base.get(note.step % 7, 0))
                    shown = note.accidental
                    if shown is None and note.alter != expected and not note.tie_stop:
                        shown = note.alter
                    if shown is not None:
                        self.accidentals[note.id] = shown
                    current[k] = note.alter
                key = (note.staff, note.voice, note.onset, note.rest)
                if key not in groups:
                    groups[key] = []
                    order.append(key)
                groups[key].append(note)
            for key in order:
                notes = groups[key]
                staff, voice, onset, rest = key
                if rest:
                    for note in notes:
                        chords.append(Chord([note], pi, staff, voice, onset, i))
                    continue
                notes.sort(key=lambda n: n.position)
                chord = Chord(notes, pi, staff, voice, onset, i)
                stems = [n.stem for n in notes if n.stem in ("up", "down")]
                if stems:
                    chord.up = stems[0] == "up"
                else:
                    chord.up = (chord.high - 4) <= (4 - chord.low)
                chords.append(chord)
        return chords

    def _beam_groups(self, chords: list[Chord]):
        open_groups: dict = {}
        for chord in chords:
            if chord.main.rest:
                continue
            state = chord.main.beams.get(1)
            if not state:
                continue
            key = (chord.part, chord.staff, chord.voice)
            if state == "begin":
                open_groups[key] = [chord]
            elif key in open_groups:
                open_groups[key].append(chord)
                if state == "end":
                    group = open_groups.pop(key)
                    if len(group) > 1:
                        self._register_beam(group)
        for group in open_groups.values():
            if len(group) > 1:
                self._register_beam(group)

    def _register_beam(self, group: list[Chord]):
        index = len(self.beams)
        explicit = [c.main.stem for c in group if c.main.stem in ("up", "down")]
        if explicit:
            up = explicit[0] == "up"
        else:
            high = max(c.high for c in group)
            low = min(c.low for c in group)
            up = (high - 4) <= (4 - low)
        for c in group:
            c.up = up
            c.beam_group = index
        self.beams.append(group)

    def _measure_columns(self, i: int):
        length = self.score.measure_length(i)
        onsets = sorted({c.onset for c in self.chords[i]})
        cols = []
        for j, onset in enumerate(onsets):
            nxt = onsets[j + 1] if j + 1 < len(onsets) else max(length, onset + Fraction(1, 4))
            chords = [c for c in self.chords[i] if c.onset == onset]
            pre = 0.0
            acc_count = max((sum(1 for n in c.notes if n.id in self.accidentals)
                             for c in chords), default=0)
            if acc_count:
                pre += 1.2 + 0.6 * min(acc_count - 1, 2)
            post = spacing(nxt - onset)
            if any(c.main.dots for c in chords):
                post += 0.5 * max(c.main.dots for c in chords)
            if any(self._has_seconds(c) for c in chords):
                post += BLACK_WIDTH
            widest = max((head_width(c.main) for c in chords), default=BLACK_WIDTH)
            post = max(post, widest + 0.8)
            cols.append((onset, pre, post))
        if not cols:
            cols.append((Fraction(0), 0.0, max(spacing(length), 3.0)))
        return cols

    @staticmethod
    def _has_seconds(chord: Chord) -> bool:
        pos = [n.position for n in chord.notes if n.position is not None]
        return any(b - a == 1 for a, b in zip(pos, pos[1:]))

    def _measure_extra(self, i: int, first_in_system: bool) -> float:
        """Largeur ajoutée en début de mesure par les changements (clé, armure, chiffrage)."""
        ch = self.state[i]["changes"]
        extra = 0.0
        if ch["clefs"] and not first_in_system and i > 0:
            extra += CLEF_WIDTH * 0.8 + 0.6
        if ch["key"] and not first_in_system and i > 0:
            extra += max(key_width(f) for f in ch["key"].values())
        if ch["time"]:
            extra += time_width(ch["time"][0])
        m = _first_measure(self.score, i)
        if m and m.repeat_forward:
            extra += REPEAT_WIDTH
        return extra

    def _prefix_width(self, i: int) -> float:
        keys = self.state[i]["keys"]
        kw = max((key_width(f) for f in keys.values()), default=0.0)
        return 0.8 + CLEF_WIDTH + 0.6 + kw

    # ------------------------------------------------------------ systèmes
    def _break_lines(self, usable: float) -> list[tuple]:
        """Coupe la partition en lignes [(début, fin, préfixe, largeurs)].

        On compare toutes les coupures possibles et on garde celles dont l'espacement
        s'éloigne le moins du naturel et change le moins d'une ligne à la suivante.
        Remplir les lignes une à une laisserait des mesures seules, très étirées, à côté
        de lignes semblables de deux mesures."""
        options: list[list] = []  # par début : [(fin, préfixe, largeurs, log de l'étirement)]
        for i in range(self.n):
            prefix = self._prefix_width(i)
            widths: list[float] = []
            found = []
            for j in range(i, self.n):
                widths = widths + [self.natural[j] + self._measure_extra(j, j == i)]
                stretch = (usable - prefix) / sum(widths)
                if len(widths) > 1 and stretch < MIN_STRETCH:
                    break
                if j == self.n - 1:  # la dernière ligne peut rester courte
                    stretch = min(stretch, 1.0)
                found.append((j + 1, prefix, widths, math.log(max(stretch, 0.05))))
            options.append(found)
        # best[i][k] : (coût de i à la fin si la ligne commençant en i est options[i][k], suite)
        best: list[list] = [[] for _ in range(self.n)]
        for i in reversed(range(self.n)):
            for end, _prefix, _widths, log in options[i]:
                cost, follow = log * log, None
                if end < self.n:
                    after, follow = min(
                        (best[end][k][0] + (log - o[3]) ** 2, k)
                        for k, o in enumerate(options[end]))
                    cost += after
                best[i].append((cost, follow))
        lines = []
        i, k = 0, min(range(len(best[0])), key=lambda k: best[0][k][0]) if self.n else None
        while k is not None:
            end, prefix, widths, _log = options[i][k]
            lines.append((i, end, prefix, widths))
            i, k = end, best[i][k][1]
        return lines

    def _has_pickup(self) -> bool:
        """La partition commence par une levée (mesure incomplète)."""
        time = self.state[0]["time"] if self.n > 1 else None
        return bool(time) and self.score.measure_length(0) < Fraction(4 * time[0], time[1])

    def _fixed_lines(self) -> list[tuple]:
        """Lignes de ``per_line`` mesures, la levée en plus sur la première.

        Élargit la page (donc rétrécit les notes à l'écran) si une ligne ne tient pas ; au-delà
        de ``max_width``, coupe en deux les lignes encore trop chargées."""
        def make(start, end):
            widths = [self.natural[i] + self._measure_extra(i, i == start)
                      for i in range(start, end)]
            return start, end, self._prefix_width(start), widths

        def needed(line):
            return LEFT + line[2] + sum(line[3]) * MIN_STRETCH + RIGHT

        def fit(line):
            start, end = line[:2]
            if end - start == 1 or needed(line) <= self.width + 1e-6:
                return [line]
            middle = (start + end + 1) // 2
            return fit(make(start, middle)) + fit(make(middle, end))

        first = self.per_line + (1 if self._has_pickup() else 0)
        starts = [0, *range(first, self.n, self.per_line)] if self.n else []
        lines = [make(a, b) for a, b in zip(starts, [*starts[1:], self.n])]
        widest = max(map(needed, lines), default=0.0)
        self.width = max(self.width, min(widest, self.max_width))
        return [part for line in lines for part in fit(line)]

    def layout(self) -> Page:
        lines = self._fixed_lines() if self.per_line else None
        page = Page(width=self.width)
        y = 1.0
        if self.show_title and (self.score.title or self.score.composer):
            if self.score.title:
                page.header.append(Text(self.score.title, self.width / 2, y + 1.2, size=2.2,
                                        bold=True, align="center"))
                y += 3.2
            if self.score.composer:
                page.header.append(Text(self.score.composer, self.width - RIGHT, y + 0.6,
                                        size=1.4, align="right"))
                y += 1.8
        usable = self.width - LEFT - RIGHT
        if lines is None:
            lines = self._break_lines(usable)
        previous = math.inf
        for k, (start, end, prefix, widths) in enumerate(lines):
            last = k == len(lines) - 1
            natural = sum(widths)
            stretch = (usable - prefix) / natural if natural else 1.0
            if last and stretch > 1.0 and (prefix + natural) < 0.75 * usable:
                stretch = 1.0
            if last and self.per_line and end - start < self.per_line:
                stretch = min(stretch, previous)  # pas plus étirée que les lignes complètes
            previous = stretch
            system = self._system(start, end, prefix, widths, stretch, y)
            page.systems.append(system)
            y = system.bottom + 2.0
        self._ties_and_slurs(page)
        page.height = y + 1.0
        for si, system in enumerate(page.systems):
            for item in system.items:
                if isinstance(item, Glyph) and item.note_id is not None:
                    page.heads.setdefault(item.note_id, []).append((si, item))
        return page

    def _vertical(self, start: int, end: int, y: float) -> list[StaffRef]:
        """Espacement vertical selon l'encombrement des notes du système."""
        above: dict = {}
        below: dict = {}
        for i in range(start, end):
            for c in self.chords[i]:
                key = (c.part, c.staff)
                if c.main.rest:
                    kind, pos = self._rest_place(c)
                    over, under = REST_EXTENT.get(kind, REST_EXTENT["quarter"])
                    above[key] = max(above.get(key, 8), pos + over)
                    below[key] = min(below.get(key, 0), pos - under)
                    continue
                if c.high is None:
                    continue
                top = c.high + (7 if c.up and has_stem(c.main) else 0)
                bot = c.low - (7 if not c.up and has_stem(c.main) else 0)
                above[key] = max(above.get(key, 8), top)
                below[key] = min(below.get(key, 0), bot)
                if c.main.tuplet and not c.up:  # chiffre du triolet
                    below[key] = min(below[key], bot - 3)
                top, bot = max(top, 8), min(bot, 0)
                for name in self._articulations(c):
                    room = 2 * ARTICULATION_HEIGHT[name] + 0.8
                    if self._articulated_above(c, name):
                        top += room
                        above[key] = max(above[key], top)
                    else:
                        bot -= room
                        below[key] = min(below[key], bot)
        marked = self._marked_staves(start, end)
        self._dynamics_y = {}
        refs = []
        prev_key = None
        for key in self.staves:
            room_above = max(0.0, (above.get(key, 8) - 8) / 2) + 2.0
            if prev_key is None:
                if start == 0 or any(self.score.parts[p].measures[i].endings
                                     for i in range(start, end) for p in range(len(self.score.parts))
                                     if i < len(self.score.parts[p].measures)):
                    room_above = max(room_above, 3.5)
                y += room_above + 4
            else:
                room_below = max(0.0, -below.get(prev_key, 0) / 2) + 1.0
                if prev_key in marked:
                    self._dynamics_y[prev_key] = y + room_below + DYNAMICS_ROOM / 2 - 0.4
                    room_below += DYNAMICS_ROOM
                gap = max(room_below + room_above, 6.0 if key[0] == prev_key[0] else 7.5)
                y += gap + 4
            refs.append(StaffRef(part=key[0], staff=key[1], y=y))
            prev_key = key
        self._last_below = max(0.0, -below.get(prev_key, 0) / 2) + 1.5
        if prev_key in marked:
            self._dynamics_y[prev_key] = y + self._last_below + DYNAMICS_ROOM / 2 - 0.9
            self._last_below += DYNAMICS_ROOM
        return refs

    def _marked_staves(self, start: int, end: int) -> set:
        """Portées qui ont une nuance ou un soufflet entre ces mesures."""
        marked = {(pi, staff) for pi, part in enumerate(self.score.parts)
                  for m in part.measures[start:end] for _at, staff, _mark in m.dynamics}
        for pi, span in self.wedges:
            if span.start[0] < end and span.end > (start, Fraction(0)):
                marked.add((pi, span.staff))
        return marked

    def _system(self, start, end, prefix, widths, stretch, y_top) -> System:
        refs = self._vertical(start, end, y_top)
        system = System(top=y_top, bottom=refs[-1].y + self._last_below, staves=refs)
        items = system.items
        x0 = LEFT
        x1 = LEFT + prefix + sum(widths) * stretch
        system.x0, system.x1 = x0, x1
        ystaff = {(r.part, r.staff): r.y for r in refs}

        # Lignes de portée, accolades, barre de début de système
        for r in refs:
            for line in range(5):
                items.append(Rect(x0, r.y - line - STAFF_LINE / 2, x1 - x0, STAFF_LINE))
        top, bottom = refs[0].y - 4, refs[-1].y
        if len(refs) > 1:
            items.append(Rect(x0 - THIN / 2, top, THIN, bottom - top))
        for pi, part in enumerate(self.score.parts):
            if part.staves > 1:
                ptop = ystaff[(pi, 1)] - 4
                pbot = ystaff[(pi, part.staves)]
                items.append(Glyph(BRACE, x0 - 0.3, pbot, scale=(pbot - ptop) / 4, align="right"))
        if start > 0:
            items.append(Text(self.score.parts[0].measures[start].number
                              if start < len(self.score.parts[0].measures) else str(start + 1),
                              x0, top - 1.6, size=1.1, italic=True))

        # Clés et armures de début de système
        st = self.state[start]
        for r in refs:
            clef = st["clefs"].get((r.part, r.staff), TREBLE)
            items.append(Glyph(CLEF_GLYPH[clef], x0 + 0.8, r.y - CLEF_ANCHOR[clef] / 2))
            self._key_signature(items, st["keys"].get(r.part, 0), clef,
                                x0 + 0.8 + CLEF_WIDTH + 0.6, r.y)

        x = x0 + prefix
        for k, i in enumerate(range(start, end)):
            w = widths[k] * stretch
            self._measure(system, i, x, w, stretch, ystaff, first=(k == 0))
            system.measures.append((i, x, x + w))
            x += w
        self._beams_and_stems(system, start, end, ystaff)
        for i in range(start, end):
            for chord in self.chords[i]:
                if not chord.main.rest and (chord.part, chord.staff) in ystaff:
                    self._articulate(items, chord)
        self._dynamics(system, start, end)
        return system

    # ----------------------------------------------------- nuances et accents
    @staticmethod
    def _articulations(chord: Chord) -> list[str]:
        """Signes de l'accord, du plus près au plus loin des notes."""
        present = {a for n in chord.notes for a in n.articulations}
        return [name for name in ARTICULATIONS if name in present]

    def _articulated_above(self, chord: Chord, name: str) -> bool:
        """Côté des têtes, sauf si une autre voix y passe ; l'accent fort est au-dessus."""
        voices = {c.voice for c in self.chords[chord.measure] if not c.main.rest
                  and (c.part, c.staff) == (chord.part, chord.staff)}
        if len(voices) > 1:
            return chord.up
        return name == "strong-accent" or not chord.up

    def _articulate(self, items, chord: Chord):
        names = self._articulations(chord)
        if not names:
            return
        yb = chord._yb
        x = chord.x + head_width(chord.main) / 2
        tops = [yb - chord.high / 2 - 0.5, yb - 4]
        bottoms = [yb - chord.low / 2 + 0.5, yb]
        if chord.stem_end is not None:
            (tops if chord.up else bottoms).append(chord.stem_end)
        top, bottom = min(tops), max(bottoms)
        for name in names:
            height = ARTICULATION_HEIGHT[name] + 0.35
            above, below = ARTICULATIONS[name]
            if self._articulated_above(chord, name):
                items.append(Glyph(above, x, top - 0.35, align="center"))
                top -= height
            else:
                items.append(Glyph(below, x, bottom + 0.35, align="center"))
                bottom += height

    def _dynamics(self, system: System, start: int, end: int):
        def x_at(measure, at):
            """Abscisse d'un instant : entre deux notes, au prorata."""
            x0, x1 = next((a, b) for i, a, b in system.measures if i == measure)
            points = sorted((o, x) for (i, o), x in system.slices.items() if i == measure)
            points = points or [(Fraction(0), x0 + MEASURE_PAD_LEFT)]
            points.append((max(self.score.measure_length(measure), points[-1][0] + 1), x1))
            for (a, xa), (b, xb) in zip(points, points[1:]):
                if at <= b:
                    return xa + (xb - xa) * max(0.0, float((at - a) / (b - a)))
            return x1

        taken: dict = {}  # portée → [(gauche, droite)] des nuances en lettres
        for pi, part in enumerate(self.score.parts):
            for m in part.measures[start:end]:
                for at, staff, mark in m.dynamics:
                    y = self._dynamics_y.get((pi, staff))
                    if y is None:
                        continue
                    half = DYNAMIC_WIDTH[mark] / 2
                    x = x_at(m.index, at)
                    system.items.append(Glyph(DYNAMIC[mark], x, y + 0.5, align="center"))
                    taken.setdefault((pi, staff), []).append((x - half, x + half))
        for pi, span in self.wedges:
            y = self._dynamics_y.get((pi, span.staff))
            before, after = span.start[0] < start, span.end[0] >= end
            if y is None or span.start[0] >= end or span.end <= (start, Fraction(0)):
                continue
            xa = system.measures[0][1] if before else x_at(*span.start) - BLACK_WIDTH / 2
            xb = system.x1 - 0.4 if after else x_at(*span.end) - BLACK_WIDTH / 2 - 0.2
            for left, right in taken.get((pi, span.staff), ()):  # à côté des lettres, pas dessus
                if left <= xa + 0.7 < right:
                    xa = right + 0.3
                elif xa < left < xb + 0.7:
                    xb = left - 0.3
            if xb - xa < 1.0:
                xb = xa + 1.0
            # Un soufflet coupé en fin de ligne reste entrouvert, puis reprend plus loin.
            small, wide = (WEDGE_OPEN / 2 if before else 0.0), WEDGE_OPEN
            if after:
                wide = WEDGE_OPEN * 0.7
            if span.kind == "diminuendo":
                small, wide = (WEDGE_OPEN * 0.7 if before else WEDGE_OPEN,
                               WEDGE_OPEN / 2 if after else 0.0)
            for side in (-1, 1):
                ya, yb = y + side * small, y + side * wide
                system.items.append(Strip([(xa, ya - WEDGE_LINE / 2), (xa, ya + WEDGE_LINE / 2),
                                           (xb, yb - WEDGE_LINE / 2), (xb, yb + WEDGE_LINE / 2)]))

    def _key_signature(self, items, fifths: int, clef: str, x: float, ybot: float):
        if not fifths:
            return
        positions = SHARP_POS if fifths > 0 else FLAT_POS
        char = ACC_GLYPH[1 if fifths > 0 else -1]
        shift = KEY_SHIFT.get(clef, 0)
        for k in range(abs(fifths)):
            items.append(Glyph(char, x + k * 1.0, ybot - (positions[k] + shift) / 2))

    def _measure(self, system: System, i: int, x: float, w: float, stretch: float,
                 ystaff: dict, first: bool):
        items = system.items
        st = self.state[i]
        ch = st["changes"]
        cursor = x
        if ch["clefs"] and not first and i > 0:
            for (pi, staff), clef in ch["clefs"].items():
                if (pi, staff) in ystaff:
                    items.append(Glyph(CLEF_GLYPH[clef], cursor + 0.3,
                                       ystaff[(pi, staff)] - CLEF_ANCHOR[clef] / 2, scale=0.8))
            cursor += (CLEF_WIDTH * 0.8 + 0.6) * stretch
        if ch["key"] and not first and i > 0:
            for (pi, staff), yb in ystaff.items():
                if pi in ch["key"]:
                    self._key_signature(items, ch["key"][pi], st["clefs"].get((pi, staff)),
                                        cursor + 0.4, yb)
            cursor += max(key_width(f) for f in ch["key"].values()) * stretch
        if ch["time"]:
            (beats, unit), symbol = ch["time"]
            tw = time_width((beats, unit))
            cx = cursor + tw / 2
            for yb in ystaff.values():
                if symbol in ("common", "cut") and (beats, unit) in ((4, 4), (2, 2)):
                    items.append(Glyph(TIME_COMMON if symbol == "common" else TIME_CUT,
                                       cx, yb - 2, align="center"))
                else:
                    items.append(Glyph(_digits(beats), cx, yb - 3, align="center"))
                    items.append(Glyph(_digits(unit), cx, yb - 1, align="center"))
            cursor += tw * stretch
        m = _first_measure(self.score, i)
        if m and m.repeat_forward:
            top, bottom = system.staves[0].y - 4, system.staves[-1].y
            bx = cursor + 0.2 if cursor > x else cursor
            items.append(Rect(bx, top, THICK, bottom - top))
            items.append(Rect(bx + THICK + BAR_SEP, top, THIN, bottom - top))
            for r in system.staves:
                for p in (3, 5):
                    items.append(Glyph(DOT, bx + THICK + BAR_SEP + THIN + 0.3, r.y - p / 2))
            cursor += REPEAT_WIDTH * stretch

        # Colonnes
        col_x = {}
        cx = cursor + MEASURE_PAD_LEFT * stretch
        for onset, pre, post in self.columns[i]:
            cx += pre * stretch
            col_x[onset] = cx
            cx += post * stretch

        for chord in self.chords[i]:
            yb = ystaff.get((chord.part, chord.staff))
            if yb is None:
                continue
            hx = col_x.get(chord.onset, cursor + MEASURE_PAD_LEFT)
            system.slices[(i, chord.onset)] = hx + BLACK_WIDTH / 2
            if chord.main.rest:
                self._rest(items, chord, hx, yb, x, x + w)
            else:
                self._chord(items, chord, hx, yb)

        self._barline(system, i, x, x + w, ystaff)
        self._endings(system, i, x, x + w)

    def _whole_measure(self, chord: Chord) -> bool:
        note, length = chord.main, self.score.measure_length(chord.measure)
        return note.measure_rest or (note.onset == 0 and note.duration >= length and length > 0)

    def _rest_place(self, chord: Chord) -> tuple[str, int]:
        """Figure d'un silence et sa position sur la portée.

        À plusieurs voix, il est au-dessus (ou en dessous) du milieu, et s'écarte encore des
        notes que les autres voix jouent au même moment."""
        note = chord.main
        kind = "whole" if self._whole_measure(chord) else (note.type or "quarter")
        if note.position is not None:
            # la pause est suspendue à la ligne au-dessus
            return kind, note.position + (2 if kind == "whole" else 0)
        pos = 6 if kind == "whole" else 4
        others = [c for c in self.chords[chord.measure] if c.voice != chord.voice
                  and (c.part, c.staff) == (chord.part, chord.staff)]
        if not others:
            return kind, pos
        upper = _voice_rank(chord.voice) % 2 == 1
        pos += 4 if upper else -4
        if self._whole_measure(chord):  # au milieu de la mesure, pas au-dessus d'une note
            return kind, pos
        over, under = REST_EXTENT.get(kind, REST_EXTENT["quarter"])
        for c in others:
            if c.main.rest or c.onset != chord.onset:
                continue
            stem = 7 if has_stem(c.main) and c.up == upper else 1  # hampe, ou demi-tête
            # Par pas de 2, pour garder le signe calé sur les lignes.
            if upper:
                need = c.high + stem + REST_CLEARANCE + under
                pos += 2 * max(0, math.ceil((need - pos) / 2))
            else:
                need = c.low - stem - REST_CLEARANCE - over
                pos -= 2 * max(0, math.ceil((pos - need) / 2))
        return kind, pos

    def _rest(self, items, chord: Chord, hx, yb, mx0, mx1):
        note = chord.main
        kind, pos = self._rest_place(chord)
        y = yb - pos / 2
        if self._whole_measure(chord):
            items.append(Glyph(REST["whole"], (mx0 + mx1) / 2, y, align="center",
                               note_id=note.id))
            return
        items.append(Glyph(REST.get(kind, REST["quarter"]), hx + 0.05, y, note_id=note.id))
        dot_y = y + (0.5 if kind == "whole" else -0.5)  # dans l'interligne du signe
        for d in range(note.dots):
            items.append(Glyph(DOT, hx + REST_WIDTH.get(kind, 1.1) + 0.3 + d * 0.5, dot_y))

    def _chord(self, items, chord: Chord, hx, yb):
        chord._yb = yb
        chord.x = hx
        notes = chord.notes
        hw = head_width(chord.main)
        # Secondes : têtes décalées de l'autre côté de la hampe.
        side = {}
        if chord.up:
            prev = None
            for n in notes:
                side[n.id] = 1 if (prev is not None and n.position - prev[0] == 1 and not prev[1]) else 0
                prev = (n.position, side[n.id])
        else:
            prev = None
            for n in reversed(notes):
                side[n.id] = -1 if (prev is not None and prev[0] - n.position == 1 and not prev[1]) else 0
                prev = (n.position, side[n.id])
        displaced_right = any(v == 1 for v in side.values())

        for n in notes:
            y = yb - n.position / 2
            nx = hx + side[n.id] * (hw - STEM)
            for lp in _ledgers(n.position):
                items.append(Rect(nx - LEDGER_EXT, yb - lp / 2 - LEDGER / 2,
                                  head_width(n) + 2 * LEDGER_EXT, LEDGER))
            items.append(Glyph(head_char(n), nx, y, note_id=n.id))
            dot_x = hx + hw + 0.35 + (hw if displaced_right else 0)
            dot_y = y - (0.5 if n.position % 2 == 0 else 0)
            for d in range(n.dots):
                items.append(Glyph(DOT, dot_x + d * 0.5, dot_y))

        # Altérations, en colonnes quand elles sont proches.
        columns: list[list[int]] = []
        left_edge = hx + min(side.values(), default=0) * (hw - STEM)
        for n in reversed(notes):
            acc = self.accidentals.get(n.id)
            if acc is None:
                continue
            col = 0
            while col < len(columns) and any(abs(p - n.position) < 6 for p in columns[col]):
                col += 1
            if col == len(columns):
                columns.append([])
            columns[col].append(n.position)
            ax = left_edge - 0.25 - ACC_WIDTH[acc] - col * 1.1
            items.append(Glyph(ACC_GLYPH[acc], ax, yb - n.position / 2))

        if not has_stem(chord.main):
            return
        chord.stem_x = hx + (hw - STEM if chord.up else 0)
        if chord.beam_group is not None:
            return
        if chord.up:
            y_from = yb - chord.low / 2 - STEM_ANCHOR
            tip = yb - chord.high / 2 - STEM_LEN
            tip = min(tip, yb - 2)  # au moins jusqu'à la ligne du milieu
        else:
            y_from = yb - chord.high / 2 + STEM_ANCHOR
            tip = yb - chord.low / 2 + STEM_LEN
            tip = max(tip, yb - 2)
        level = chord.flag_level
        if level > 2:  # crochets multiples : hampe allongée
            tip += (-1 if chord.up else 1) * 0.75 * (level - 2)
        items.append(Rect(chord.stem_x, min(y_from, tip), STEM, abs(tip - y_from)))
        chord.stem_end = tip
        if level:
            glyph = (FLAG_UP if chord.up else FLAG_DOWN)[min(level, 5)]
            items.append(Glyph(glyph, chord.stem_x, tip))

    def _beams_and_stems(self, system: System, start: int, end: int, ystaff: dict):
        items = system.items
        done = set()
        for i in range(start, end):
            for chord in self.chords[i]:
                g = chord.beam_group
                if g is None or g in done:
                    continue
                group = [c for c in self.beams[g]
                         if hasattr(c, "_yb") and start <= c.measure < end]
                done.add(g)
                if len(group) < 2:
                    for c in group:  # ligature coupée : hampe simple
                        self._lonely_stem(items, c)
                    continue
                self._beam(items, group)
        self._tuplets(system, start, end)

    def _lonely_stem(self, items, c: Chord):
        yb = c._yb
        if c.up:
            y_from, tip = yb - c.low / 2 - STEM_ANCHOR, yb - c.high / 2 - STEM_LEN
        else:
            y_from, tip = yb - c.high / 2 + STEM_ANCHOR, yb - c.low / 2 + STEM_LEN
        items.append(Rect(c.stem_x, min(y_from, tip), STEM, abs(tip - y_from)))
        c.stem_end = tip

    def _beam(self, items, group: list[Chord]):
        up = group[0].up
        sign = -1 if up else 1  # vers le haut = y décroissant
        levels = max(max(c.flag_level, 1) for c in group)
        min_len = 2.6 + (levels - 1) * (BEAM + BEAM_GAP)

        def outer(c):  # note à l'extrémité de la hampe
            return c._yb - (c.high if up else c.low) / 2

        def inner(c):
            return c._yb - (c.low if up else c.high) / 2

        xs = [c.stem_x + (STEM if up else 0) for c in group]
        first, last = group[0], group[-1]
        y_first = outer(first) + sign * STEM_LEN
        y_last = outer(last) + sign * STEM_LEN
        dx = xs[-1] - xs[0]
        rise = max(-1.0, min(1.0, y_last - y_first))
        if len(group) > 2:
            inner_tips = [outer(c) + sign * STEM_LEN for c in group[1:-1]]
            if up and min(inner_tips) < min(y_first, y_last) or (
                    not up and max(inner_tips) > max(y_first, y_last)):
                rise = 0.0  # note intérieure extrême : ligature horizontale
        slope = rise / dx if dx else 0.0

        def beam_y(xx, offset):
            return y_first + offset + slope * (xx - xs[0])

        # Décalage pour que chaque hampe garde une longueur minimale.
        offset = 0.0
        for c, xx in zip(group, xs):
            need = outer(c) + sign * min_len
            diff = beam_y(xx, offset) - need
            if up and diff > 0:
                offset -= diff
            elif not up and diff < 0:
                offset -= diff
        # Ligature près de la ligne du milieu au minimum
        for c, xx in zip(group, xs):
            c.stem_end = beam_y(xx, offset)
            y_from = inner(c) - sign * STEM_ANCHOR
            items.append(Rect(c.stem_x, min(y_from, c.stem_end), STEM, abs(c.stem_end - y_from)))

        thick_dir = -sign  # épaisseur vers les têtes

        def segment(xa, xb, level):
            off = offset - sign * (level - 1) * (BEAM + BEAM_GAP)
            ya, yb_ = beam_y(xa, off), beam_y(xb, off)
            items.append(Strip([(xa, ya), (xa, ya + thick_dir * BEAM),
                                (xb, yb_), (xb, yb_ + thick_dir * BEAM)]))

        segment(xs[0], xs[-1] + (0 if up else STEM), 1)
        for level in range(2, levels + 1):
            for k, c in enumerate(group):
                state = c.main.beams.get(level)
                if state in ("begin", "continue") and k + 1 < len(group):
                    nxt = group[k + 1].main.beams.get(level)
                    if nxt in ("continue", "end"):
                        segment(xs[k], xs[k + 1] + (0 if up else STEM), level)
                elif state == "forward hook" and k + 1 < len(group):
                    segment(xs[k], xs[k] + min(1.1, (xs[k + 1] - xs[k]) / 2), level)
                elif state == "backward hook" and k > 0:
                    segment(xs[k] - min(1.1, (xs[k] - xs[k - 1]) / 2), xs[k] + (0 if up else STEM),
                            level)

    def _tuplets(self, system: System, start: int, end: int):
        for i in range(start, end):
            open_: dict = {}
            for chord in self.chords[i]:
                if not hasattr(chord, "_yb") and not chord.main.rest:
                    continue
                key = (chord.part, chord.staff, chord.voice)
                if chord.main.tuplet == "start":
                    open_[key] = [chord]
                elif key in open_:
                    open_[key].append(chord)
                    if chord.main.tuplet == "stop":
                        group = open_.pop(key)
                        self._tuplet_number(system, group)

    def _tuplet_number(self, system: System, group: list[Chord]):
        notes = [c for c in group if not c.main.rest and hasattr(c, "_yb")]
        actual = group[0].main.tuplet_actual or 3
        if not notes:
            return
        up = notes[0].up
        xs = [c.stem_x for c in notes]
        cx = (min(xs) + max(xs)) / 2 + BLACK_WIDTH / 2 - (0 if up else BLACK_WIDTH / 2)
        if all(c.stem_end is not None for c in notes):
            ys = [c.stem_end for c in notes]
            y = (min(ys) - 1.0) if up else (max(ys) + 1.0)
        else:
            yb = notes[0]._yb
            y = (yb - max(c.high for c in notes) / 2 - 1.5) if up else (yb - min(c.low for c in notes) / 2 + 1.5)
        system.items.append(Text(str(actual), cx, y, size=1.4, italic=True, bold=True,
                                 align="center"))

    def _barline(self, system: System, i: int, mx0: float, mx1: float, ystaff: dict):
        items = system.items
        refs = system.staves
        top, bottom = refs[0].y - 4, refs[-1].y
        m = _first_measure(self.score, i)
        final = i == self.n - 1
        style = m.barline if m else None
        if m and m.repeat_backward:
            for r in refs:
                for p in (3, 5):
                    items.append(Glyph(DOT, mx1 - THICK - BAR_SEP - THIN - 0.75, r.y - p / 2))
            style = "light-heavy"
        if style == "light-heavy" or (final and style is None):
            items.append(Rect(mx1 - THICK, top, THICK, bottom - top))
            items.append(Rect(mx1 - THICK - BAR_SEP - THIN, top, THIN, bottom - top))
        elif style == "light-light":
            items.append(Rect(mx1 - THIN, top, THIN, bottom - top))
            items.append(Rect(mx1 - 2 * THIN - BAR_SEP, top, THIN, bottom - top))
        elif style != "none":
            # Une barre par partie (du haut de sa 1re portée au bas de la dernière)
            for pi, part in enumerate(self.score.parts):
                ys = [ystaff[(pi, s)] for s in range(1, part.staves + 1) if (pi, s) in ystaff]
                if ys:
                    items.append(Rect(mx1 - THIN, min(ys) - 4, THIN, max(ys) - min(ys) + 4))

    def _endings(self, system: System, i: int, mx0: float, mx1: float):
        m = _first_measure(self.score, i)
        if not m or not m.endings:
            return
        top = system.staves[0].y - 4
        y = top - 2.6
        items = system.items
        items.append(Rect(mx0, y, mx1 - mx0 - 0.3, THIN))
        if m.ending_start:
            items.append(Rect(mx0, y, THIN, 1.6))
            label = ", ".join(str(n) for n in m.endings) + "."
            items.append(Text(label, mx0 + 0.5, y + 0.9, size=1.3, bold=True))
        if m.ending_stop and max(m.endings) == 1:
            items.append(Rect(mx1 - 0.3 - THIN, y, THIN, 1.6))

    # ------------------------------------------------- liaisons et liens
    def _ties_and_slurs(self, page: Page):
        where: dict[int, tuple] = {}
        for si, system in enumerate(page.systems):
            for item in system.items:
                if isinstance(item, Glyph) and item.note_id is not None:
                    where[item.note_id] = (si, item)
        chords_by_note = {}
        for i in range(self.n):
            for c in self.chords[i]:
                for n in c.notes:
                    chords_by_note[n.id] = (n, c)

        # Liaisons de prolongation : vers la note suivante de même hauteur.
        pending: dict = {}
        for i in range(self.n):
            for c in sorted(self.chords[i], key=lambda c: c.onset):
                if c.main.rest:
                    continue
                for n in c.notes:
                    key = (c.part, c.staff, n.midi)
                    if n.tie_stop and key in pending:
                        self._curve(page, where, pending.pop(key), (n, c), tie=True)
                    if n.tie_start:
                        pending[key] = (n, c)

        # Liaisons d'expression
        open_slurs: dict = {}
        for i in range(self.n):
            for c in self.chords[i]:
                if c.main.rest:
                    continue
                for n in c.notes:
                    for number, kind in n.slurs:
                        key = (c.part, number)
                        if kind == "start":
                            open_slurs[key] = (n, c)
                        elif key in open_slurs:
                            self._curve(page, where, open_slurs.pop(key), (n, c), tie=False)

    def _curve(self, page: Page, where: dict, a, b, tie: bool):
        (na, ca), (nb, cb) = a, b
        if na.id not in where or nb.id not in where:
            return
        sa, ga = where[na.id]
        sb, gb = where[nb.id]
        above = not ca.up
        if not tie:
            above = not ca.up if ca.up == cb.up else True
        sign = -1 if above else 1
        if tie:
            off = 0.55
            ya, yb = ga.y + sign * off, gb.y + sign * off
            xa, xb = ga.x + head_width(na) + 0.15, gb.x - 0.15
        else:
            ya = (ca.stem_end if (ca.up == above and ca.stem_end is not None) else ga.y) + sign * 0.9
            yb = (cb.stem_end if (cb.up == above and cb.stem_end is not None) else gb.y) + sign * 0.9
            xa, xb = ga.x + head_width(na) / 2, gb.x + head_width(nb) / 2
        if sa == sb:
            page.systems[sa].items.append(_arc(xa, ya, xb, yb, sign))
        else:
            s1, s2 = page.systems[sa], page.systems[sb]
            page.systems[sa].items.append(_arc(xa, ya, s1.x1 - 0.2, ya, sign))
            start = s2.measures[0][1] if s2.measures else s2.x0
            page.systems[sb].items.append(_arc(start - 0.8, yb, xb, yb, sign))


def _first_measure(score: Score, i: int):
    for part in score.parts:
        if i < len(part.measures):
            return part.measures[i]
    return None


def _voice_rank(voice: str) -> int:
    try:
        return int(voice)
    except ValueError:
        return 1


def _digits(value: int) -> str:
    return "".join(TIME_DIGITS[int(d)] for d in str(value))


def _ledgers(position: Optional[int]) -> list[int]:
    if position is None:
        return []
    if position <= -2:
        return list(range(-2, position - 1, -2))
    if position >= 10:
        return list(range(10, position + 1, 2))
    return []


def _arc(xa: float, ya: float, xb: float, yb: float, sign: int, segments: int = 14) -> Strip:
    """Liaison : arc plein, plus épais au milieu (bande de triangles)."""
    length = max(0.5, math.hypot(xb - xa, yb - ya))
    height = min(0.6 + 0.12 * length, 2.2) * sign
    pts = []
    c1 = (xa + (xb - xa) * 0.25, ya + (yb - ya) * 0.25 + height)
    c2 = (xa + (xb - xa) * 0.75, ya + (yb - ya) * 0.75 + height)
    for k in range(segments + 1):
        t = k / segments
        mt = 1 - t
        x = mt ** 3 * xa + 3 * mt * mt * t * c1[0] + 3 * mt * t * t * c2[0] + t ** 3 * xb
        y = mt ** 3 * ya + 3 * mt * mt * t * c1[1] + 3 * mt * t * t * c2[1] + t ** 3 * yb
        thick = 0.04 + TIE_MID * math.sin(math.pi * t)
        pts.append((x, y))
        pts.append((x, y - sign * thick))
    return Strip(pts)


def engrave(score: Score, width: float, show_title: bool = True, per_line: int = 0,
            max_width: float = math.inf) -> Page:
    """Avec ``per_line``, la page peut être plus large que demandé : voir ``_fixed_lines``."""
    return Engraver(score, width, show_title, per_line, max_width).layout()
