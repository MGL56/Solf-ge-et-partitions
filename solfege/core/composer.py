"""Écrire une partition à partir de rien : saisie note après note, main par main.

Une ``Composition`` est une suite de notes par main, sans mesures : elles sont découpées à
l'affichage, donc insérer une note ou changer une durée décale simplement la suite. Une note
qui dépasse la mesure est coupée et liée. Les durées se comptent en doubles croches.

``Composer`` tient la saisie en cours (note choisie, endroit où écrire, annulation) ;
``render`` donne la partition MusicXML et la note écrite derrière chaque note gravée.
"""
from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Optional

from . import musicxml
from .i18n import tr
from .keys import key_alters
from .musicxml import LETTERS, SEMITONES, Score

RIGHT, LEFT = 0, 1
TIMES = ((2, 4), (3, 4), (4, 4), (6, 8))
KEYS = (0, 1, 2, -1, -2)  # nombre de quintes
LENGTHS = (16, 8, 4, 2, 1)  # ronde … double croche
FIGURES = {16: "whole", 8: "half", 4: "quarter", 2: "eighth", 1: "16th"}
MIN_STEP, MAX_STEP = 5, 56  # la0 … do8
MIN_TEMPO, MAX_TEMPO = 20, 240
MAX_UNDO = 100
FORMAT = 1

# Durées qui s'écrivent avec une seule figure, de la plus longue à la plus courte.
_SINGLE = tuple(sorted([*LENGTHS, *(n * 3 // 2 for n in LENGTHS if n > 1)], reverse=True))
# Place de chaque lettre (Do … Si) sur la ligne des quintes ; un dièse ajoute 7.
_FIFTHS = (0, 2, 4, -1, 1, 3, 5)


def figure(length: int) -> tuple[int, bool]:
    """``(durée de base, pointée)``."""
    return (length, False) if length in FIGURES else (length * 2 // 3, True)


def midi(note) -> int:
    octave, letter = divmod(note[0], 7)
    return 12 * (octave + 1) + SEMITONES[letter] + note[1]


def spell(step: int, black: bool, fifths: int) -> tuple[int, int]:
    """Note écrite pour une touche du clavier. Une touche noire (celle qui suit ``step``) est
    un dièse ou un bémol selon la tonalité : si bémol en do majeur, fa dièse en sol mineur."""
    if not black:
        return step, 0
    centre = fifths + 2  # milieu de la gamme sur la ligne des quintes
    sharp, flat = _FIFTHS[step % 7] + 7, _FIFTHS[(step + 1) % 7] - 7
    return (step, 1) if abs(sharp - centre) <= abs(flat - centre) else (step + 1, -1)


@dataclass
class Entry:
    """Note, accord ou silence (``notes`` vide)."""

    notes: list  # [(degré, altération)], du grave à l'aigu
    length: int


@dataclass
class Composition:
    title: str = ""
    key: int = 0
    time: tuple = (4, 4)
    tempo: int = 90  # noires par minute
    hands: int = 2
    voices: list = field(default_factory=lambda: [[], []])  # main droite, main gauche

    @property
    def empty(self) -> bool:
        """Rien à jouer : aucune note, ou seulement des silences."""
        return not any(e.notes for voice in self.voices for e in voice)

    @property
    def measure_length(self) -> int:
        return self.time[0] * 16 // self.time[1]

    def to_json(self) -> str:
        return json.dumps({
            "format": FORMAT, "title": self.title, "key": self.key, "time": list(self.time),
            "tempo": self.tempo, "hands": self.hands,
            "voices": [[[e.length, *map(list, e.notes)] for e in v] for v in self.voices]})

    @classmethod
    def from_json(cls, text: str) -> "Composition":
        """Lève ``ValueError`` si le texte n'est pas une composition."""
        try:
            data = json.loads(text)
            voices = [[Entry([(int(s), int(a)) for s, a in notes], int(length))
                       for length, *notes in voice] for voice in data["voices"]]
            out = cls(str(data["title"]), int(data["key"]), tuple(data["time"]),
                      int(data["tempo"]), int(data["hands"]), voices)
            good = (data["format"] == FORMAT and out.key in KEYS and out.time in TIMES
                    and MIN_TEMPO <= out.tempo <= MAX_TEMPO and out.hands in (1, 2)
                    and len(voices) == 2
                    and all(e.length in _SINGLE and all(
                        MIN_STEP <= s <= MAX_STEP and -1 <= a <= 1 for s, a in e.notes)
                        for v in voices for e in v))
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(tr("Composition illisible")) from exc
        if not good:
            raise ValueError(tr("Composition illisible"))
        return out


# ---------------------------------------------------------------- gravure
@dataclass
class _Piece:
    """Morceau d'une note tenant dans une mesure, avec une seule figure."""

    owner: Optional[int]  # rang de la note écrite, None : silence de remplissage
    at: int
    length: int
    notes: list
    tied_from: bool = False
    tied_to: bool = False
    beams: list = field(default_factory=list)  # état des ligatures 1 et 2


@dataclass
class Rendering:
    root: ET.Element
    score: Score
    owners: dict  # note gravée → (main, rang), sans les silences de remplissage
    filler: set  # silences qui complètent une mesure en cours d'écriture
    caret: Optional[tuple]  # (mesure, position en noires) où écrire la suite


def _rests(at: int, end: int, beat: int) -> list[_Piece]:
    """Silences de ``at`` à ``end``, posés sur les temps."""
    out = []
    while at < end:
        sizes = (12, 6, 2, 1) if beat == 6 else LENGTHS
        size = next(s for s in sizes if s <= end - at and at % s == 0)
        out.append(_Piece(None, at, size, []))
        at += size
    return out


def _measures(voice: list, length: int) -> list[list[_Piece]]:
    out: list = []
    at = 0
    for owner, entry in enumerate(voice):
        left = entry.length
        while left:
            index, pos = divmod(at, length)
            if index == len(out):
                out.append([])
            size = next(s for s in _SINGLE if s <= min(left, length - pos))
            sounds = bool(entry.notes)
            out[index].append(_Piece(owner, pos, size, entry.notes,
                                     sounds and left < entry.length, sounds and size < left))
            at += size
            left -= size
    return out


def _beam(pieces: list[_Piece], beat: int):
    """Relie les croches et doubles croches d'un même temps."""
    groups: list = []
    previous = None
    for p in pieces:
        if p.notes and p.length < 4:
            if previous is not None and previous.at // beat == p.at // beat:
                groups[-1].append(p)
            else:
                groups.append([p])
            previous = p
        else:
            previous = None
    for group in groups:
        if len(group) < 2:
            continue
        last = len(group) - 1
        for i, p in enumerate(group):
            p.beams = ["begin" if i == 0 else "end" if i == last else "continue"]
            if p.length > 1:
                continue
            before = i > 0 and group[i - 1].length == 1
            after = i < last and group[i + 1].length == 1
            p.beams.append("continue" if before and after else "end" if before else
                           "begin" if after else "backward hook" if i else "forward hook")


def _sub(parent, tag, text=None, **attrs):
    el = ET.SubElement(parent, tag, attrs)
    if text is not None:
        el.text = str(text)
    return el


def _attributes(measure, comp: Composition):
    attributes = _sub(measure, "attributes")
    _sub(attributes, "divisions", 4)
    _sub(_sub(attributes, "key"), "fifths", comp.key)
    time = _sub(attributes, "time")
    _sub(time, "beats", comp.time[0])
    _sub(time, "beat-type", comp.time[1])
    if comp.hands == 2:
        _sub(attributes, "staves", 2)
    for number, (sign, line) in enumerate((("G", 2), ("F", 4))[:comp.hands], start=1):
        clef = _sub(attributes, "clef", number=str(number))
        _sub(clef, "sign", sign)
        _sub(clef, "line", line)
    direction = _sub(measure, "direction", placement="above")
    metronome = _sub(_sub(direction, "direction-type"), "metronome")
    _sub(metronome, "beat-unit", "quarter")
    _sub(metronome, "per-minute", comp.tempo)
    _sub(direction, "sound", tempo=str(comp.tempo))


def _write_piece(measure, piece: _Piece, hand: int, alters: dict, key: dict, full: bool) -> int:
    """Ajoute la figure à la mesure ; renvoie le nombre de balises ``note`` écrites."""
    base, dotted = figure(piece.length)
    for rank, pitch in enumerate(piece.notes or [None]):
        el = _sub(measure, "note")
        shown = None
        if pitch is None:
            _sub(el, "rest", **({"measure": "yes"} if full else {}))
        else:
            step, alter = pitch
            if rank:
                _sub(el, "chord")
            p = _sub(el, "pitch")
            _sub(p, "step", LETTERS[step % 7])
            if alter:
                _sub(p, "alter", alter)
            _sub(p, "octave", step // 7)
            if not piece.tied_from:
                if alters.get(step, key.get(step % 7, 0)) != alter:
                    shown = {1: "sharp", -1: "flat", 0: "natural"}[alter]
                alters[step] = alter
        _sub(el, "duration", piece.length)
        ties = [kind for kind, on in (("stop", piece.tied_from), ("start", piece.tied_to)) if on]
        for kind in ties:
            _sub(el, "tie", type=kind)
        _sub(el, "voice", 1 + 4 * hand)  # 1 et 5, comme MuseScore
        if not full:
            _sub(el, "type", FIGURES[base])
            if dotted:
                _sub(el, "dot")
        if shown:
            _sub(el, "accidental", shown)
        _sub(el, "staff", hand + 1)
        if not rank:
            for number, state in enumerate(piece.beams, start=1):
                _sub(el, "beam", state, number=str(number))
        if ties:
            notations = _sub(el, "notations")
            for kind in ties:
                _sub(notations, "tied", type=kind)
    return max(1, len(piece.notes))


def render(comp: Composition, caret: Optional[tuple] = None) -> Rendering:
    """Partition complète. ``caret`` : ``(main, durée écrite avant)``, l'endroit où écrire ; une
    mesure vide est ajoutée s'il est après la dernière."""
    length = comp.measure_length
    beat = 6 if comp.time == (6, 8) else 4
    key = key_alters(comp.key)
    hands = [_measures(comp.voices[h], length) for h in range(comp.hands)]
    written = max(len(m) for m in hands)
    count = max(1, written)
    where = None
    if caret is not None:
        index, pos = divmod(caret[1], length)
        where = (index, Fraction(pos, 4))
        count = max(count, index + 1)

    root = ET.Element("score-partwise", version="3.1")
    _sub(_sub(root, "work"), "work-title", comp.title)
    _sub(_sub(_sub(root, "part-list"), "score-part", id="P1"), "part-name", "Piano")
    part = _sub(root, "part", id="P1")
    owners, filler, note_id = {}, set(), 0
    for i in range(count):
        measure = _sub(part, "measure", number=str(i + 1))
        if i == 0:
            _attributes(measure, comp)
        for hand, measures in enumerate(hands):
            if hand:
                _sub(_sub(measure, "backup"), "duration", length)
            pieces = measures[i] if i < len(measures) else []
            _beam(pieces, beat)
            end = pieces[-1].at + pieces[-1].length if pieces else 0
            silent = not pieces
            alters: dict = {}
            for piece in pieces + ([_Piece(None, 0, length, [])] if silent
                                   else _rests(end, length, beat)):
                added = _write_piece(measure, piece, hand, alters, key, silent)
                for _ in range(added):
                    note_id += 1
                    if piece.owner is not None:
                        owners[note_id] = (hand, piece.owner)
                    elif not silent or i >= written:
                        filler.add(note_id)
    style = _sub(measure, "barline", location="right")
    _sub(style, "bar-style", "light-heavy")
    return Rendering(root, musicxml.build(root), owners, filler, where)


# ----------------------------------------------------------------- saisie
class Composer:
    """Saisie en cours. Chaque opération renvoie vrai si la partition a changé."""

    def __init__(self, comp: Composition):
        self.comp = comp
        self.hand = RIGHT
        self.selected: Optional[int] = None  # note choisie pour la corriger
        self.insert_at: Optional[int] = None  # écrire au milieu ; None : à la fin
        self.base = 4
        self.dotted = False
        self.chord = False  # les touches complètent la dernière note
        self._undo: list = []

    # ------------------------------------------------------------- état
    @property
    def voice(self) -> list:
        return self.comp.voices[self.hand]

    @property
    def current(self) -> Optional[Entry]:
        return self.voice[self.selected] if self.selected is not None else None

    @property
    def length(self) -> int:
        return self.base * 3 // 2 if self.dotted else self.base

    @property
    def can_undo(self) -> bool:
        return bool(self._undo)

    def _end(self) -> int:
        return len(self.voice) if self.insert_at is None else self.insert_at

    def _target(self) -> Optional[Entry]:
        """Note choisie, sinon la dernière écrite."""
        if self.selected is not None:
            return self.current
        return self.voice[self._end() - 1] if self._end() else None

    def render(self) -> Rendering:
        """Partition à afficher, avec l'endroit où écrire si aucune note n'est choisie."""
        caret = None
        if self.selected is None:
            caret = self.hand, sum(e.length for e in self.voice[:self._end()])
        return render(self.comp, caret)

    def _keep(self):
        voices = [[Entry(list(e.notes), e.length) for e in v] for v in self.comp.voices]
        self._undo.append((voices, self.hand, self.selected, self.insert_at))
        del self._undo[:-MAX_UNDO]

    def undo(self) -> bool:
        if not self._undo:
            return False
        self.comp.voices, self.hand, self.selected, self.insert_at = self._undo.pop()
        self.chord = False
        self._follow()
        return True

    # ------------------------------------------------------ déplacements
    def _follow(self):
        """Les boutons de durée montrent celle de la note choisie."""
        if self.current:
            self.base, self.dotted = figure(self.current.length)

    def pick(self, hand: int, index: int):
        self.hand, self.selected, self.insert_at, self.chord = hand, index, None, False
        self._follow()

    def go_to_end(self, hand: Optional[int] = None):
        if hand is not None and hand < self.comp.hands:
            self.hand = hand
        self.selected = self.insert_at = None
        self.chord = False

    def insert_before(self):
        self.insert_at, self.selected, self.chord = self.selected, None, False

    # -------------------------------------------------------- opérations
    def _put(self, notes: list):
        self.voice.insert(self._end(), Entry(notes, self.length))
        if self.insert_at is not None:
            self.insert_at += 1

    def press(self, step: int, black: bool) -> list[int]:
        """Touche du clavier ; renvoie les sons à faire entendre."""
        note = spell(step, black, self.comp.key)
        target = self._target() if self.chord else None
        self._keep()
        if target is not None and target.notes:
            same = [n for n in target.notes if midi(n) == midi(note)]
            if not same:
                target.notes = sorted([*target.notes, note], key=lambda n: (n[0], n[1]))
            elif len(target.notes) > 1:  # retoucher une note de l'accord la retire
                target.notes = [n for n in target.notes if n not in same]
            return [midi(n) for n in target.notes]
        if self.current:
            self.current.notes = [note]
        else:
            self._put([note])
        return [midi(note)]

    def rest(self) -> bool:
        self.chord = False
        if self.current and not self.current.notes:
            return False
        self._keep()
        if self.current:
            self.current.notes = []
        else:
            self._put([])
        return True

    def _resize(self) -> bool:
        if self.current is None or self.current.length == self.length:
            return False
        self._keep()
        self.current.length = self.length
        return True

    def set_base(self, base: int) -> bool:
        self.base = base
        if base == 1:  # pas de triple croche : la double croche ne se pointe pas
            self.dotted = False
        return self._resize()

    def toggle_dot(self) -> bool:
        self.dotted = not self.dotted and self.base > 1
        return self._resize()

    def respell(self) -> bool:
        """Écrit autrement la note choisie, ou la dernière : fa dièse devient sol bémol."""
        target = self._target()
        if target is None or not any(alter for _s, alter in target.notes):
            return False
        self._keep()
        out = []
        for step, alter in target.notes:
            other = step + alter
            changed = (other, midi((step, alter)) - midi((other, 0)))
            out.append(changed if alter and abs(changed[1]) == 1 else (step, alter))
        target.notes = sorted(out)
        return True

    def erase(self) -> bool:
        """Efface la note choisie, sinon celle d'avant l'endroit où l'on écrit."""
        index = self.selected if self.selected is not None else self._end() - 1
        if index < 0:
            return False
        self._keep()
        self.chord = False
        del self.voice[index]
        if self.selected is not None:
            self.selected = None
            self.insert_at = index if index < len(self.voice) else None
        elif self.insert_at is not None:
            self.insert_at -= 1
        return True
