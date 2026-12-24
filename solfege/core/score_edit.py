"""Correction d'une partition MusicXML, note par note.

On modifie directement l'arbre XML du fichier d'origine : tout ce que l'appli ne
connaît pas (paroles, nuances, mise en page…) est conservé. Une note est désignée
par l'identifiant que lui donne ``musicxml`` : son rang dans le fichier. Une
suppression décale donc les suivants ; chaque opération renvoie l'identifiant de la
note à sélectionner ensuite.
"""
from __future__ import annotations

import copy
import io
import xml.etree.ElementTree as ET
import zipfile
from fractions import Fraction
from typing import Optional

from . import musicxml
from .keys import key_alters
from .musicxml import CLEF_BOTTOM_STEP, LETTERS, TYPE_QUARTERS, Score, ScoreNote

MIN_STEP, MAX_STEP = 5, 56  # la0 … do8, l'étendue du piano
MAX_UNDO = 100

# Balises d'une note qui n'ont plus de sens sur un silence.
_PITCHED_ONLY = ("chord", "tie", "accidental", "stem", "notehead", "beam", "lyric")
# Ligature d'une note devenue première ou dernière de son groupe.
_AS_FIRST = {"continue": "begin", "end": "forward hook"}
_AS_LAST = {"continue": "end", "begin": "backward hook"}


def _figure(duration: Fraction) -> Optional[tuple[str, int]]:
    """(figure, points) d'une durée exacte, ou None."""
    for name, quarters in TYPE_QUARTERS.items():
        for dots, ratio in enumerate((Fraction(1), Fraction(3, 2), Fraction(7, 4))):
            if quarters * ratio == duration:
                return name, dots
    return None


class ScoreEditor:
    def __init__(self, data: bytes):
        self.root = musicxml.read_bytes(data)
        self._undo: list = []  # [[(partie, rang, mesure avant), …], …]
        self._step: dict = {}
        self._refresh()

    # ----------------------------------------------------------------- état
    def _refresh(self):
        self.score: Score = musicxml.build(self.root)
        self._els, self._where = [], []
        for part_el in self.root.findall("part"):
            for index, measure in enumerate(part_el.findall("measure")):
                for el in measure.findall("note"):
                    self._els.append(el)
                    self._where.append((part_el, index, measure))
        self._notes = {}
        self._parts = {}
        for part in self.score.parts:
            for m in part.measures:
                for n in m.notes:
                    self._notes[n.id] = n
                    self._parts[n.id] = part

    def note(self, note_id: Optional[int]) -> Optional[ScoreNote]:
        return self._notes.get(note_id)

    @property
    def can_undo(self) -> bool:
        return bool(self._undo)

    def to_mxl(self) -> bytes:
        """Partition corrigée, au format ``.mxl``."""
        xml = ET.tostring(self.root, encoding="utf-8", xml_declaration=True)
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("META-INF/container.xml",
                        '<?xml version="1.0" encoding="UTF-8"?>\n<container><rootfiles>'
                        '<rootfile full-path="score.xml"/></rootfiles></container>')
            zf.writestr("score.xml", xml)
        return out.getvalue()

    # ----------------------------------------------------------- annulation
    def _touch(self, note_id: int):
        """Garde la mesure de la note telle qu'elle était avant l'opération."""
        part_el, index, measure = self._where[note_id - 1]
        if id(measure) not in self._step:
            self._step[id(measure)] = (part_el, index, copy.deepcopy(measure))

    def _commit(self, el: Optional[ET.Element]) -> Optional[int]:
        self._undo.append(list(self._step.values()))
        del self._undo[:-MAX_UNDO]
        self._step = {}
        self._refresh()
        return next((i for i, e in enumerate(self._els, start=1) if e is el), None)

    def undo(self) -> bool:
        if not self._undo:
            return False
        for part_el, index, before in self._undo.pop():
            current = part_el.findall("measure")[index]
            part_el[list(part_el).index(current)] = before
        self._refresh()
        return True

    # ------------------------------------------------------------- voisinage
    def _chord(self, note: ScoreNote) -> list[ScoreNote]:
        """Notes de l'accord (celle-ci comprise), dans l'ordre du fichier."""
        out = []
        for n in self._parts[note.id].measures[note.measure].notes:
            if not n.chord:
                if any(o.id == note.id for o in out):
                    break
                out = []
            out.append(n)
        return out

    def _tied(self, note: ScoreNote, forward: bool) -> Optional[ScoreNote]:
        """Note reliée à celle-ci par une liaison de prolongation."""
        if not (note.tie_start if forward else note.tie_stop):
            return None
        measures = self._parts[note.id].measures
        near = measures[note.measure:note.measure + 2] if forward else \
            measures[max(0, note.measure - 1):note.measure + 1]

        def joins(a, b):  # b commence quand a finit
            end = a.onset + a.duration
            if a.measure == b.measure:
                return b.onset == end
            return b.onset == 0 and end >= measures[a.measure].length

        for m in near:
            for n in m.notes:
                if n.id == note.id or n.rest or n.step != note.step or n.staff != note.staff:
                    continue
                if forward and n.tie_stop and joins(note, n):
                    return n
                if not forward and n.tie_start and joins(n, note):
                    return n
        return None

    def _tie_chain(self, note: ScoreNote) -> list[ScoreNote]:
        """La note et toutes celles qui la prolongent : elles gardent la même hauteur."""
        chain = [note]
        for forward in (False, True):
            current = self._tied(note, forward)
            while current is not None and all(current.id != n.id for n in chain):
                chain.append(current)
                current = self._tied(current, forward)
        return chain

    def _alter_in_force(self, note: ScoreNote, step: int) -> int:
        """Altération qui s'applique à ``step`` juste avant la note : mesure, puis armure."""
        part = self._parts[note.id]
        before = [n for n in part.measures[note.measure].notes
                  if n.step == step and n.staff == note.staff and n.id != note.id
                  and (n.onset, n.id) < (note.onset, note.id)]
        if before:
            return max(before, key=lambda n: (n.onset, n.id)).alter
        fifths = 0
        for m in part.measures[:note.measure + 1]:
            fifths = m.key if m.key is not None else fifths
        return key_alters(fifths).get(step % 7, 0)

    # ------------------------------------------------------------ opérations
    def _set_pitch(self, note: ScoreNote, step: int, alter: int):
        self._touch(note.id)
        el = self._els[note.id - 1]
        pitch = el.find("pitch")
        for child in list(pitch):
            pitch.remove(child)
        octave, letter = divmod(step, 7)
        ET.SubElement(pitch, "step").text = LETTERS[letter]
        if alter:
            ET.SubElement(pitch, "alter").text = str(alter)
        ET.SubElement(pitch, "octave").text = str(octave)
        for acc in el.findall("accidental"):  # recalculée à l'affichage
            el.remove(acc)

    def _free_stem(self, note: ScoreNote):
        """Laisse recalculer le sens de la hampe, sauf ligature ou voix multiples."""
        chord = self._chord(note)
        voices = {n.voice for n in self._parts[note.id].measures[note.measure].notes
                  if n.staff == note.staff}
        if len(voices) > 1 or any(n.beams for n in chord):
            return
        for n in chord:
            el = self._els[n.id - 1]
            for stem in el.findall("stem"):
                if stem.text in ("up", "down"):
                    el.remove(stem)

    def move(self, note_id: int, direction: int) -> Optional[int]:
        """Monte (+1) ou descend (−1) la note d'un degré. Elle prend l'altération en
        vigueur à sa nouvelle place. Un degré déjà occupé dans l'accord est sauté."""
        note = self.note(note_id)
        if note is None or note.rest:
            return None
        taken = {n.step for n in self._chord(note)}
        step = note.step + direction
        while step in taken:
            step += direction
        if not MIN_STEP <= step <= MAX_STEP:
            return None
        el = self._els[note_id - 1]
        chain = self._tie_chain(note)
        alter = self._alter_in_force(min(chain, key=lambda n: n.id), step)
        for n in chain:
            self._set_pitch(n, step, alter)
            self._free_stem(n)
        return self._commit(el)

    def set_alter(self, note_id: int, alter: int) -> Optional[int]:
        """Dièse (1), bémol (−1) ou bécarre (0). Comme sur le papier, le signe vaut aussi
        pour les mêmes notes de la suite de la mesure qui n'ont pas leur propre signe."""
        note = self.note(note_id)
        if note is None or note.rest or note.alter == alter:
            return None
        el = self._els[note_id - 1]
        targets = {n.id: n for n in self._tie_chain(note)}
        for start in list(targets.values()):
            later = [n for n in self._parts[start.id].measures[start.measure].notes
                     if not n.rest and n.step == start.step and n.staff == start.staff
                     and (n.onset, n.id) > (start.onset, start.id)]
            for n in sorted(later, key=lambda n: (n.onset, n.id)):
                if n.accidental is not None or n.alter != note.alter:
                    break
                targets.update({t.id: t for t in self._tie_chain(n)})
        for n in targets.values():
            self._set_pitch(n, n.step, alter)
        return self._commit(el)

    def add_to_chord(self, note_id: int) -> Optional[int]:
        """Ajoute une note une tierce au-dessus de l'accord ; renvoie la nouvelle note."""
        note = self.note(note_id)
        if note is None or note.rest:
            return None
        chord = self._chord(note)
        step = max(n.step for n in chord) + 2
        if step > MAX_STEP:
            return None
        self._touch(note_id)
        last = self._els[chord[-1].id - 1]
        new = copy.deepcopy(self._els[chord[0].id - 1])
        for tag in ("chord", "tie", "accidental", "beam", "notations", "lyric"):
            for child in new.findall(tag):
                new.remove(child)
        new.insert(0, ET.Element("chord"))
        pitch = new.find("pitch")
        for child in list(pitch):
            pitch.remove(child)
        alter = self._alter_in_force(note, step)
        ET.SubElement(pitch, "step").text = LETTERS[step % 7]
        if alter:
            ET.SubElement(pitch, "alter").text = str(alter)
        ET.SubElement(pitch, "octave").text = str(step // 7)
        measure = self._where[note_id - 1][2]
        measure.insert(list(measure).index(last) + 1, new)
        self._free_stem(note)
        return self._commit(new)

    def rest_to_note(self, note_id: int) -> Optional[int]:
        """Remplace un silence par une note de même durée, au milieu de la portée."""
        note = self.note(note_id)
        el = self._els[note_id - 1] if note else None
        if note is None or not note.rest or el.find("rest") is None:
            return None
        figure = None
        if note.measure_rest or el.find("type") is None:
            figure = _figure(note.duration)
            if figure is None:
                return None
        self._touch(note_id)
        rest = el.find("rest")
        at = list(el).index(rest)
        el.remove(rest)
        pitch = ET.Element("pitch")
        step = CLEF_BOTTOM_STEP[note.clef] + 4
        alter = self._alter_in_force(note, step)
        ET.SubElement(pitch, "step").text = LETTERS[step % 7]
        if alter:
            ET.SubElement(pitch, "alter").text = str(alter)
        ET.SubElement(pitch, "octave").text = str(step // 7)
        el.insert(at, pitch)
        if figure:
            for tag in ("type", "dot"):
                for child in el.findall(tag):
                    el.remove(child)
            # Ordre imposé : … duration, tie, voice, type, dot …
            at = max(i for i, c in enumerate(el) if c.tag in ("duration", "voice")) + 1
            kind = ET.Element("type")
            kind.text = figure[0]
            for k, child in enumerate([kind] + [ET.Element("dot") for _ in range(figure[1])]):
                el.insert(at + k, child)
        return self._commit(el)

    def delete(self, note_id: int) -> Optional[int]:
        """Supprime une note. Seule à cet instant, elle devient un silence de même durée :
        la mesure reste juste. Renvoie le silence, ou une autre note de l'accord."""
        note = self.note(note_id)
        if note is None or note.rest:
            return None
        self._touch(note_id)
        el = self._els[note_id - 1]
        for forward, kind in ((True, "stop"), (False, "start")):
            other = self._tied(note, forward)
            if other is not None:
                self._touch(other.id)
                self._remove_tie(self._els[other.id - 1], kind)
        chord = self._chord(note)
        measure = self._where[note_id - 1][2]
        if len(chord) == 1:
            self._drop_slurs(note)
            self._drop_from_beam(note)
            self._make_rest(el)
            return self._commit(el)
        others = [n for n in chord if n.id != note_id]
        first = self._els[others[0].id - 1]
        if not note.chord:  # la suivante devient la note principale de l'accord
            for mark in first.findall("chord"):
                first.remove(mark)
            self._inherit(el, first)
        measure.remove(el)
        return self._commit(first)

    @staticmethod
    def _remove_tie(el: ET.Element, kind: str):
        for tie in el.findall("tie"):
            if tie.get("type") == kind:
                el.remove(tie)
        for notations in el.findall("notations"):
            for tied in notations.findall("tied"):
                if tied.get("type") == kind:
                    notations.remove(tied)
            if not len(notations):
                el.remove(notations)

    @staticmethod
    def _inherit(old: ET.Element, new: ET.Element):
        """Ligatures, liaisons d'expression et triolet sont portés par la note principale."""
        if new.find("beam") is None:
            beams = old.findall("beam")
            before = [i for i, c in enumerate(new) if c.tag not in ("notations", "lyric", "play")]
            for k, beam in enumerate(beams):
                new.insert(before[-1] + 1 + k, beam)
        source = old.find("notations")
        kept = [c for c in source if c.tag != "tied"] if source is not None else []
        if not kept:
            return
        target = new.find("notations")
        if target is None:
            target = ET.Element("notations")
            after = [i for i, c in enumerate(new) if c.tag in ("lyric", "play")]
            new.insert(after[0] if after else len(new), target)
        present = {c.tag for c in target}
        target.extend(c for c in kept if c.tag not in present)

    @staticmethod
    def _make_rest(el: ET.Element):
        at = list(el).index(el.find("pitch"))
        el[at] = ET.Element("rest")
        for tag in _PITCHED_ONLY:
            for child in el.findall(tag):
                el.remove(child)
        for notations in el.findall("notations"):
            for child in list(notations):
                if child.tag != "tuplet":
                    notations.remove(child)
            if not len(notations):
                el.remove(notations)

    def _drop_slurs(self, note: ScoreNote):
        """Retire l'autre bout des liaisons d'expression de la note."""
        same_part = sorted((n for n in self._notes.values()
                            if self._parts[n.id] is self._parts[note.id]), key=lambda n: n.id)
        for number, kind in note.slurs:
            wanted = "stop" if kind == "start" else "start"
            side = [n for n in same_part if (n.id > note.id) == (kind == "start")
                    and n.id != note.id and (number, wanted) in n.slurs]
            if not side:
                continue
            other = side[0] if kind == "start" else side[-1]
            self._touch(other.id)
            el = self._els[other.id - 1]
            for notations in el.findall("notations"):
                for slur in notations.findall("slur"):
                    if slur.get("number", "1") == number and slur.get("type") == wanted:
                        notations.remove(slur)
                if not len(notations):
                    el.remove(notations)

    def _drop_from_beam(self, note: ScoreNote):
        """Referme la ligature sans cette note."""
        if 1 not in note.beams:
            return
        group: list = []
        for n in self._parts[note.id].measures[note.measure].notes:
            if n.voice != note.voice or n.staff != note.staff or 1 not in n.beams or n.chord:
                continue
            if n.beams[1] == "begin":
                if any(g.id == note.id for g in group):
                    break
                group = []
            group.append(n)
        rest = [n for n in group if n.id != note.id]
        if len(rest) < 2:
            for n in rest:
                for member in self._chord(n):
                    el = self._els[member.id - 1]
                    for beam in el.findall("beam"):
                        el.remove(beam)
            return
        for edge, names, was in ((rest[0], _AS_FIRST, group[0]), (rest[-1], _AS_LAST, group[-1])):
            if was.id != note.id:
                continue
            for member in self._chord(edge):
                for beam in self._els[member.id - 1].findall("beam"):
                    text = (beam.text or "").strip()
                    beam.text = names.get(text, text)
