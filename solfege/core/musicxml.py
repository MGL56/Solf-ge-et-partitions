"""Lecture de partitions MusicXML (``.musicxml``/``.xml`` ou compressé ``.mxl``).

Python pur (``xml.etree`` + ``zipfile``) : fonctionne sur Android sans
dépendance. On garde ce qu'il faut pour graver et jouer une partition de
piano : notes et accords, silences, voix, portées multiples, liaisons de
prolongation et d'expression, ligatures, triolets, armures, chiffrages,
changements de clé, tempo, nuances, soufflets, accents, pédale, reprises et
cases (1re/2e fois).

Les durées et positions sont des ``Fraction`` en *noires* : aucun arrondi,
même avec des triolets.
"""
from __future__ import annotations

import io
import zipfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Optional

from .i18n import tr

LETTERS = "CDEFGAB"
SEMITONES = (0, 2, 4, 5, 7, 9, 11)

# Clés : (signe, ligne, transposition d'octave) → nom interne.
TREBLE, BASS, ALTO, TENOR, TREBLE_8VB, BASS_8VB, PERCUSSION = (
    "treble", "bass", "alto", "tenor", "treble8vb", "bass8vb", "percussion")
# Degré diatonique (Do4 = 28) de la ligne du bas de chaque clé.
CLEF_BOTTOM_STEP = {
    TREBLE: 30,  # Mi4
    BASS: 18,  # Sol2
    ALTO: 24,  # Fa3
    TENOR: 22,  # Ré3
    TREBLE_8VB: 23,  # Mi3
    BASS_8VB: 11,  # Sol1
    PERCUSSION: 30,
}

TYPE_QUARTERS = {
    "maxima": Fraction(32), "long": Fraction(16), "breve": Fraction(8), "whole": Fraction(4),
    "half": Fraction(2), "quarter": Fraction(1), "eighth": Fraction(1, 2),
    "16th": Fraction(1, 4), "32nd": Fraction(1, 8), "64th": Fraction(1, 16),
    "128th": Fraction(1, 32),
}

ACCIDENTALS = {
    "sharp": 1, "flat": -1, "natural": 0, "double-sharp": 2, "sharp-sharp": 2,
    "flat-flat": -2, "double-flat": -2,
}

DYNAMICS = {"pppp", "ppp", "pp", "p", "mp", "mf", "f", "ff", "fff", "ffff", "fp", "sf", "sfp",
            "sfz", "sffz", "fz", "rf", "rfz"}


class ScoreError(ValueError):
    """Fichier illisible ou qui n'est pas une partition MusicXML."""


@dataclass
class ScoreNote:
    id: int
    measure: int  # index (0…) de la mesure dans la partie
    onset: Fraction  # position dans la mesure, en noires
    duration: Fraction  # durée jouée, en noires
    staff: int = 1
    voice: str = "1"
    rest: bool = False
    step: Optional[int] = None  # degré diatonique écrit (Do4 = 28)
    alter: int = 0
    chord: bool = False  # fait partie de l'accord de la note précédente
    type: Optional[str] = None  # figure : quarter, eighth…
    dots: int = 0
    grace: bool = False
    measure_rest: bool = False
    stem: Optional[str] = None  # up / down / none
    accidental: Optional[int] = None  # altération affichée (−2…2), None = calculée
    tie_start: bool = False
    tie_stop: bool = False
    beams: dict = field(default_factory=dict)  # numéro → begin/continue/end/…hook
    slurs: list = field(default_factory=list)  # [(numéro, start|stop)]
    tuplet: Optional[str] = None  # start / stop
    tuplet_actual: Optional[int] = None  # 3 pour un triolet
    articulations: tuple = ()  # accent, strong-accent, staccato, tenuto…
    clef: str = TREBLE  # clé en vigueur sur la portée de la note
    display_step: Optional[int] = None  # position imposée d'un silence

    @property
    def midi(self) -> Optional[int]:
        if self.rest or self.step is None:
            return None
        octave, letter = divmod(self.step, 7)
        return 12 * (octave + 1) + SEMITONES[letter] + self.alter

    @property
    def position(self) -> Optional[int]:
        """Position sur la portée : 0 = ligne du bas, 8 = ligne du haut."""
        step = self.step if self.step is not None else self.display_step
        if step is None:
            return None
        return step - CLEF_BOTTOM_STEP[self.clef]


@dataclass
class Measure:
    index: int
    number: str = ""
    length: Fraction = Fraction(0)  # durée réelle (anacrouse comprise)
    notes: list = field(default_factory=list)
    time: Optional[tuple] = None  # (temps, unité) si chiffrage affiché ici
    time_symbol: Optional[str] = None  # common / cut
    key: Optional[int] = None  # armure (quintes) si elle change ici
    clefs: dict = field(default_factory=dict)  # portée → clé au début de la mesure
    clef_changes: list = field(default_factory=list)  # [(position, portée, clé)] en cours de mesure
    tempos: list = field(default_factory=list)  # [(position, noires/minute)]
    dynamics: list = field(default_factory=list)  # [(position, portée, nuance)] : pp, ff, sfz…
    wedges: list = field(default_factory=list)  # [(position, portée, sens ou stop, numéro)]
    pedals: list = field(default_factory=list)  # [(position, start, change ou stop)] : pédale forte
    repeat_forward: bool = False
    repeat_backward: bool = False
    repeat_times: int = 2
    endings: tuple = ()  # numéros de case (1re/2e fois) couvrant la mesure
    ending_start: bool = False
    ending_stop: bool = False
    barline: Optional[str] = None  # style de la barre de fin (light-heavy…)


@dataclass
class Part:
    id: str
    name: str = ""
    staves: int = 1
    measures: list = field(default_factory=list)


@dataclass
class Score:
    title: str = ""
    composer: str = ""
    parts: list = field(default_factory=list)

    @property
    def measure_count(self) -> int:
        return max((len(p.measures) for p in self.parts), default=0)

    def measure_length(self, index: int) -> Fraction:
        """Durée d'une mesure, la plus longue de toutes les parties."""
        lengths = [p.measures[index].length for p in self.parts if index < len(p.measures)]
        return max(lengths, default=Fraction(0))

    def notes(self):
        for part in self.parts:
            for m in part.measures:
                yield from m.notes

    @property
    def note_count(self) -> int:
        return sum(1 for n in self.notes() if not n.rest)


# ---------------------------------------------------------------- lecture
def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _strip_namespaces(root: ET.Element):
    for el in root.iter():
        el.tag = _local(el.tag)


def read_bytes(data: bytes) -> ET.Element:
    """Racine XML d'un ``.mxl`` (zip) ou d'un MusicXML non compressé."""
    if data[:2] == b"PK":
        try:
            zf = zipfile.ZipFile(io.BytesIO(data))
        except zipfile.BadZipFile as exc:
            raise ScoreError(tr("Archive .mxl illisible")) from exc
        with zf:
            name = None
            if "META-INF/container.xml" in zf.namelist():
                container = ET.fromstring(zf.read("META-INF/container.xml"))
                _strip_namespaces(container)
                rootfile = container.find(".//rootfile")
                if rootfile is not None:
                    name = rootfile.get("full-path")
            if name is None:
                candidates = [n for n in zf.namelist()
                              if n.endswith((".xml", ".musicxml")) and not n.startswith("META-INF")]
                if not candidates:
                    raise ScoreError(tr("Aucune partition dans l'archive .mxl"))
                name = candidates[0]
            data = zf.read(name)
    try:
        root = ET.fromstring(data)
    except ET.ParseError as exc:
        raise ScoreError(tr("Fichier MusicXML invalide")) from exc
    _strip_namespaces(root)
    if root.tag == "score-timewise":
        raise ScoreError(tr("Format MusicXML « timewise » non pris en charge"))
    if root.tag != "score-partwise":
        raise ScoreError(tr("Ce fichier n'est pas une partition MusicXML"))
    return root


def write_mxl(root: ET.Element) -> bytes:
    """Partition au format ``.mxl`` (compressé)."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("META-INF/container.xml",
                    '<?xml version="1.0" encoding="UTF-8"?>\n<container><rootfiles>'
                    '<rootfile full-path="score.xml"/></rootfiles></container>')
        zf.writestr("score.xml", ET.tostring(root, encoding="utf-8", xml_declaration=True))
    return out.getvalue()


def load(path: str) -> Score:
    with open(path, "rb") as f:
        return parse(f.read())


def parse(data: bytes) -> Score:
    return build(read_bytes(data))


def build(root: ET.Element) -> Score:
    """Partition à partir de l'arbre renvoyé par ``read_bytes``."""
    score = Score()
    score.title = (_text(root, "work/work-title") or _text(root, "movement-title") or "").strip()
    for creator in root.findall("identification/creator"):
        if creator.get("type") in (None, "composer") and creator.text:
            score.composer = creator.text.strip()
            break
    if not score.title:
        for credit in root.findall("credit"):
            if _text(credit, "credit-type") == "title":
                score.title = (_text(credit, "credit-words") or "").strip()
                break

    names = {sp.get("id"): (_text(sp, "part-name") or "").strip()
             for sp in root.findall("part-list/score-part")}
    counter = [0]
    for part_el in root.findall("part"):
        part = Part(id=part_el.get("id", ""), name=names.get(part_el.get("id"), ""))
        _parse_part(part_el, part, counter)
        score.parts.append(part)
    if not score.parts or score.measure_count == 0:
        raise ScoreError(tr("La partition ne contient aucune mesure"))
    return score


def _text(el: ET.Element, path: str) -> Optional[str]:
    found = el.find(path)
    return found.text if found is not None and found.text is not None else None


def _int(el: ET.Element, path: str, default=None):
    value = _text(el, path)
    try:
        return int(float(value)) if value is not None else default
    except ValueError:
        return default


def _clef_name(clef_el: ET.Element) -> str:
    sign = (_text(clef_el, "sign") or "G").upper()
    line = _int(clef_el, "line")
    octave = _int(clef_el, "clef-octave-change", 0)
    if sign == "F":
        return BASS_8VB if octave == -1 else BASS
    if sign == "C":
        return TENOR if line == 4 else ALTO
    if sign in ("PERCUSSION", "TAB", "NONE"):
        return PERCUSSION
    return TREBLE_8VB if octave == -1 else TREBLE


def _parse_part(part_el: ET.Element, part: Part, counter: list):
    divisions = 1
    clefs: dict[int, str] = {}
    open_ending: tuple = ()
    for index, m_el in enumerate(part_el.findall("measure")):
        m = Measure(index=index, number=m_el.get("number", str(index + 1)))
        pos = Fraction(0)
        reached = Fraction(0)
        last_onset = Fraction(0)
        last_duration = Fraction(0)
        started_clefs = dict(clefs)
        for child in m_el:
            tag = child.tag
            if tag == "attributes":
                divisions = _int(child, "divisions", divisions) or divisions
                part.staves = max(part.staves, _int(child, "staves", 1))
                key = child.find("key")
                if key is not None and _text(key, "fifths") is not None:
                    m.key = _int(key, "fifths", 0)
                time = child.find("time")
                if time is not None and _text(time, "beats"):
                    try:
                        beats = int(_text(time, "beats").split("+")[0])
                        m.time = (beats, _int(time, "beat-type", 4))
                        m.time_symbol = time.get("symbol")
                    except ValueError:
                        pass
                for clef_el in child.findall("clef"):
                    staff = int(clef_el.get("number", "1"))
                    name = _clef_name(clef_el)
                    clefs[staff] = name
                    if pos == 0:
                        m.clefs[staff] = name
                    else:
                        m.clef_changes.append((pos, staff, name))
            elif tag == "backup":
                pos -= Fraction(_int(child, "duration", 0), divisions)
                pos = max(pos, Fraction(0))
            elif tag == "forward":
                pos += Fraction(_int(child, "duration", 0), divisions)
                reached = max(reached, pos)
            elif tag == "note":
                note = _parse_note(child, divisions, counter, index, clefs)
                if note.grace:
                    continue  # agréments : ni gravés ni joués (première version)
                if note.chord:
                    note.onset = last_onset
                    note.duration = note.duration or last_duration
                else:
                    note.onset = pos
                    last_onset = pos
                    last_duration = note.duration
                    pos += note.duration
                note.clef = clefs.get(note.staff, TREBLE)
                reached = max(reached, pos)
                m.notes.append(note)
            elif tag == "direction":
                offset = Fraction(_int(child, "offset", 0), divisions)
                at = max(Fraction(0), pos + offset)
                tempo = _direction_tempo(child)
                if tempo:
                    m.tempos.append((at, tempo))
                _parse_dynamics(child, at, m)
                _parse_pedal(child, at, m)
            elif tag == "sound":
                if child.get("tempo"):
                    try:
                        m.tempos.append((pos, float(child.get("tempo"))))
                    except ValueError:
                        pass
            elif tag == "barline":
                _parse_barline(child, m)
        # Cases de reprise : une case couvre de son « start » à son « stop ».
        if m.ending_start:
            open_ending = m.endings
        elif open_ending:
            m.endings = open_ending
        if m.ending_stop:
            open_ending = ()
        if m.ending_start and m.ending_stop:
            open_ending = ()
        for staff, name in started_clefs.items():
            m.clefs.setdefault(staff, name)
        expected = Fraction(m.time[0] * 4, m.time[1]) if m.time else None
        m.length = reached if reached > 0 else (expected or _previous_length(part))
        part.measures.append(m)
    _fill_time_signatures(part)


def _previous_length(part: Part) -> Fraction:
    return part.measures[-1].length if part.measures else Fraction(4)


def _fill_time_signatures(part: Part):
    """Une mesure vide sans chiffrage prend la longueur du chiffrage en vigueur."""
    current = None
    for m in part.measures:
        if m.time:
            current = Fraction(m.time[0] * 4, m.time[1])
        if not m.notes and current:
            m.length = current


def _parse_dynamics(direction: ET.Element, at: Fraction, m: Measure):
    staff = _int(direction, "staff", 1)
    for kind in direction.findall("direction-type"):
        for dynamics in kind.findall("dynamics"):
            m.dynamics += [(at, staff, mark.tag) for mark in dynamics if mark.tag in DYNAMICS]
        for wedge in kind.findall("wedge"):
            if wedge.get("type") in ("crescendo", "diminuendo", "stop"):
                m.wedges.append((at, staff, wedge.get("type"), wedge.get("number", "1")))


def _parse_pedal(direction: ET.Element, at: Fraction, m: Measure):
    marks = [p.get("type") for p in direction.findall("direction-type/pedal")]
    sound = direction.find("sound")
    if not marks and sound is not None:  # pédale jouée sans être dessinée
        marks = [{"yes": "start", "no": "stop"}.get(sound.get("damper-pedal"))]
    m.pedals += [(at, kind) for kind in marks if kind in ("start", "change", "stop")]


def _direction_tempo(direction: ET.Element) -> Optional[float]:
    sound = direction.find("sound")
    if sound is not None and sound.get("tempo"):
        try:
            return float(sound.get("tempo"))
        except ValueError:
            pass
    metro = direction.find("direction-type/metronome")
    if metro is not None:
        unit = _text(metro, "beat-unit")
        per_minute = _text(metro, "per-minute")
        try:
            bpm = float(per_minute)
        except (TypeError, ValueError):
            return None
        quarters = TYPE_QUARTERS.get(unit or "quarter", Fraction(1))
        if metro.find("beat-unit-dot") is not None:
            quarters *= Fraction(3, 2)
        return bpm * float(quarters)
    return None


def _parse_barline(barline: ET.Element, m: Measure):
    location = barline.get("location", "right")
    repeat = barline.find("repeat")
    if repeat is not None:
        if repeat.get("direction") == "forward":
            m.repeat_forward = True
        else:
            m.repeat_backward = True
            try:
                m.repeat_times = max(2, int(repeat.get("times", "2")))
            except ValueError:
                pass
    ending = barline.find("ending")
    if ending is not None:
        numbers = []
        for part in (ending.get("number") or "1").replace(" ", "").split(","):
            if part.isdigit():
                numbers.append(int(part))
        kind = ending.get("type", "start")
        if kind == "start" or location == "left":
            m.endings = tuple(numbers) or (1,)
            m.ending_start = True
        if kind in ("stop", "discontinue"):
            m.ending_stop = True
    style = _text(barline, "bar-style")
    if style and location == "right":
        m.barline = style


def _parse_note(el: ET.Element, divisions: int, counter: list, measure: int,
                clefs: dict) -> ScoreNote:
    counter[0] += 1
    duration = Fraction(_int(el, "duration", 0), divisions)
    note = ScoreNote(id=counter[0], measure=measure, onset=Fraction(0), duration=duration)
    note.grace = el.find("grace") is not None
    note.chord = el.find("chord") is not None
    note.staff = _int(el, "staff", 1)
    note.voice = _text(el, "voice") or "1"
    note.type = _text(el, "type")
    note.dots = len(el.findall("dot"))
    note.stem = _text(el, "stem")
    rest = el.find("rest")
    if rest is not None:
        note.rest = True
        note.measure_rest = rest.get("measure") == "yes"
        dstep, doct = _text(rest, "display-step"), _int(rest, "display-octave")
        if dstep and doct is not None and dstep.upper() in LETTERS:
            note.display_step = doct * 7 + LETTERS.index(dstep.upper())
    else:
        pitch = el.find("pitch")
        if pitch is None:  # note sans hauteur (percussion) : traitée comme un silence
            note.rest = True
        else:
            letter = (_text(pitch, "step") or "C").upper()
            octave = _int(pitch, "octave", 4)
            note.step = octave * 7 + LETTERS.index(letter if letter in LETTERS else "C")
            alter = _text(pitch, "alter")
            try:
                note.alter = int(round(float(alter))) if alter else 0
            except ValueError:
                note.alter = 0
    acc = _text(el, "accidental")
    if acc in ACCIDENTALS:
        note.accidental = ACCIDENTALS[acc]
    if note.type is None and duration > 0:
        note.type = _guess_type(duration)
    if note.measure_rest:
        note.type = "whole"
    for tie in el.findall("tie"):
        if tie.get("type") == "start":
            note.tie_start = True
        elif tie.get("type") == "stop":
            note.tie_stop = True
    for beam in el.findall("beam"):
        note.beams[int(beam.get("number", "1"))] = (beam.text or "").strip()
    notations = el.find("notations")
    if notations is not None:
        for tied in notations.findall("tied"):
            if tied.get("type") == "start":
                note.tie_start = True
            elif tied.get("type") == "stop":
                note.tie_stop = True
        for slur in notations.findall("slur"):
            if slur.get("type") in ("start", "stop"):
                note.slurs.append((slur.get("number", "1"), slur.get("type")))
        note.articulations = tuple(a.tag for a in notations.findall("articulations/*")
                                   if isinstance(a.tag, str))
        tuplet = notations.find("tuplet")
        if tuplet is not None and tuplet.get("type") in ("start", "stop"):
            note.tuplet = tuplet.get("type")
    actual = _int(el, "time-modification/actual-notes")
    if actual:
        note.tuplet_actual = actual
    return note


def _guess_type(duration: Fraction) -> str:
    """Figure la plus proche d'une durée (fichiers sans ``<type>``)."""
    for name, quarters in TYPE_QUARTERS.items():
        if duration >= quarters:
            return name
    return "128th"
