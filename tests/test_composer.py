"""Écriture d'une partition dans l'appli : saisie, découpage en mesures, enregistrement."""
import os
from fractions import Fraction

import pytest

from solfege.core import backup, musicxml
from solfege.core.composer import (
    KEYS, LEFT, RIGHT, TIMES, Composer, Composition, Entry, render, spell,
)
from solfege.core.engrave import engrave
from solfege.core.library import READY, Library
from solfege.core.pieces import Notebook
from solfege.core.playback import build_timeline
from solfege.core.storage import Storage

DO, RE, MI, FA, SOL = 28, 29, 30, 31, 32


def write(composer, *keys):
    for key in keys:
        composer.press(key, False)


def staff_notes(score, staff=1):
    return [n for n in score.notes() if n.staff == staff]


def test_measures_fill_up_and_long_notes_are_tied():
    c = Composer(Composition(time=(3, 4)))
    write(c, DO, RE)
    c.set_base(8)
    write(c, MI)
    score = render(c.comp).score
    assert [m.length for m in score.parts[0].measures] == [3, 3]
    first = staff_notes(score)
    assert [(n.measure, n.step, n.duration, n.tie_start, n.tie_stop) for n in first[:4]] == [
        (0, DO, 1, False, False), (0, RE, 1, False, False),
        (0, MI, 1, True, False), (1, MI, 1, False, True)]
    assert all(n.rest for n in first[4:])
    assert all(n.measure_rest for n in staff_notes(score, 2))


@pytest.mark.parametrize("time", TIMES)
@pytest.mark.parametrize("length", [24, 16, 12, 8, 6, 4, 3, 2, 1])
def test_every_measure_is_complete(time, length):
    comp = Composition(time=time, voices=[[Entry([(DO, 0)], length)] * 5, [Entry([], 1)]])
    score = render(comp).score
    expected = Fraction(time[0] * 4, time[1])
    for staff in (1, 2):
        for m in score.parts[0].measures:
            assert sum(n.duration for n in m.notes if n.staff == staff) == expected
    played = sum(n.duration for n in staff_notes(score) if not n.rest)
    assert played == Fraction(5 * length, 4)
    types = {n.type: musicxml.TYPE_QUARTERS[n.type] for n in score.notes()}
    for n in score.notes():
        if not n.measure_rest:
            assert n.duration == types[n.type] * (Fraction(3, 2) if n.dots else 1)


def test_beams_follow_the_beat():
    c = Composer(Composition())
    c.set_base(2)
    write(c, DO, RE, MI)
    c.toggle_dot()
    c.erase()
    write(c, MI)
    c.set_base(1)
    write(c, FA)
    notes = [n for n in staff_notes(render(c.comp).score) if not n.rest]
    assert [n.beams for n in notes] == [
        {1: "begin"}, {1: "end"}, {1: "begin"}, {1: "end", 2: "backward hook"}]


def test_black_keys_are_spelled_from_the_key():
    assert spell(FA, True, 0) == (FA, 1)
    assert spell(33, True, 0) == (34, -1)  # si bémol
    assert spell(FA, True, -2) == (FA, 1)  # sensible de sol mineur
    assert spell(29, True, -2) == (30, -1)  # mi bémol, dans l'armure
    for key in KEYS:
        for step in (28, 29, 31, 32, 33):
            assert spell(step, True, key)[1] in (1, -1)


def test_respell_keeps_the_sound():
    c = Composer(Composition())
    before = c.press(FA, True)
    assert c.respell() and c.voice[0].notes == [(SOL, -1)]
    assert [n.midi for n in staff_notes(render(c.comp).score) if not n.rest] == before
    assert c.respell() and c.voice[0].notes == [(FA, 1)]
    write(c, DO)
    assert not c.respell()


def test_accidentals_are_shown_once_per_measure():
    c = Composer(Composition(key=1))
    c.press(FA, True)
    write(c, FA, FA)
    assert [n.accidental for n in staff_notes(render(c.comp).score) if not n.rest] == [
        None, 0, None]


def test_chord_adds_then_removes_notes():
    c = Composer(Composition())
    write(c, DO)
    c.chord = True
    write(c, SOL, MI)
    assert c.voice[0].notes == [(DO, 0), (MI, 0), (SOL, 0)]
    write(c, MI)
    assert c.voice[0].notes == [(DO, 0), (SOL, 0)]
    notes = staff_notes(render(c.comp).score)
    assert [n.chord for n in notes[:2]] == [False, True] and notes[1].onset == 0


def test_correct_insert_erase_and_undo():
    c = Composer(Composition())
    write(c, DO, RE, MI)
    c.pick(RIGHT, 1)
    c.press(SOL, False)
    c.set_base(8)
    assert c.voice[1] == Entry([(SOL, 0)], 8)
    c.insert_before()
    c.set_base(2)
    write(c, FA)
    assert [e.notes[0][0] for e in c.voice] == [DO, FA, SOL, MI]
    assert c.render().caret == (0, Fraction(3, 2))
    c.erase()
    assert [e.notes[0][0] for e in c.voice] == [DO, SOL, MI]
    for _ in range(4):
        assert c.undo()
    assert [e.notes[0][0] for e in c.voice] == [DO, RE, MI] and c.current.length == 4
    while c.undo():
        pass
    assert c.comp.empty and not c.erase()


def test_rendering_links_notes_and_caret():
    c = Composer(Composition(time=(2, 4)))
    write(c, DO, RE)
    r = c.render()
    assert r.caret == (1, 0) and r.score.measure_count == 2  # mesure vide où écrire
    assert sorted(r.owners.values()) == [(RIGHT, 0), (RIGHT, 1)]
    page = engrave(r.score, 50)
    assert page.locate(*r.caret) and (1, 0) in page.systems[0].slices
    c.go_to_end(LEFT)
    write(c, 21)
    assert (LEFT, 0) in c.render().owners.values()
    c.go_to_end(RIGHT)
    assert render(c.comp).score.measure_count == 1


def test_json_round_trip_and_bad_files():
    c = Composer(Composition(title="Été", key=-1, time=(6, 8), tempo=72))
    c.press(FA, True)
    c.rest()
    assert Composition.from_json(c.comp.to_json()) == c.comp
    good = c.comp.to_json()
    for bad in ("", "[]", "{}", good.replace("[6, 8]", "[7, 8]"), good.replace("72", "0"),
                good.replace("[31, 1]", "[99, 1]")):
        with pytest.raises(ValueError):
            Composition.from_json(bad)


@pytest.fixture
def library(tmp_path):
    storage = Storage(str(tmp_path / "solfege.db"))
    yield Library(storage, str(tmp_path / "scores"))
    storage.close()


def test_library_saves_and_reopens(library, tmp_path):
    c = Composer(Composition(title="Ma valse", time=(3, 4), tempo=120))
    write(c, DO, MI, SOL)
    score_id = library.save_composition(c.comp)
    row = library.get(score_id)
    assert (row["status"], row["measures"], row["job_id"]) == (READY, 1, None)
    assert library.pending() == [] and library.is_composed(score_id)
    assert build_timeline(library.load(row)).duration == pytest.approx(1.5)
    library.rename(score_id, "Valse")
    comp = library.composition(score_id)
    assert comp.title == "Valse" and comp.voices == c.comp.voices
    version = library.version(score_id)
    again = Composer(comp)
    write(again, DO)
    assert library.save_composition(comp, score_id) == score_id
    assert library.get(score_id)["measures"] == 2 and library.version(score_id) != version
    assert len(library.scores()) == 1
    copy_id = library.duplicate(score_id)
    assert library.composition(copy_id).title == "Valse (copie)"

    archive, other = str(tmp_path / "s.zip"), str(tmp_path / "autre")
    backup.create(str(tmp_path), archive)
    backup.prepare_restore(other, archive)
    assert os.path.isfile(os.path.join(other, "restore", "scores", str(score_id),
                                       "composition.json"))


def test_passages_follow_the_number_of_measures(library):
    c = Composer(Composition())
    write(c, DO)
    score_id = library.save_composition(c.comp)
    book = Notebook(library.storage)
    book.create(score_id, 4, 4, 90)

    def passages():
        return [(p["first"], p["last"]) for p in book.passages(score_id)]

    book.resize(score_id, 4, 10)
    assert passages() == [(0, 3), (4, 7), (8, 9)]
    book.resize(score_id, 10, 6)
    assert passages() == [(0, 3), (4, 5)]
