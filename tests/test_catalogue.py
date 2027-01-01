"""Morceaux livrés avec l'appli, et conversion LilyPond qui les produit."""
import os
import sys
from fractions import Fraction as F

import pytest

from solfege.core import i18n, musicxml
from solfege.core.catalogue import KINDS, LEVELS, Catalogue
from solfege.core.engrave import Engraver
from solfege.core.library import READY, Library
from solfege.core.playback import build_timeline
from solfege.core.storage import Storage

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "tools"))
import ly2xml  # noqa: E402

CATALOGUE = Catalogue(os.path.join(ROOT, "assets", "catalogue"))


def test_catalogue_is_complete():
    ids = [p["id"] for p in CATALOGUE.pieces]
    assert len(ids) == len(set(ids)) >= 150
    assert all(pieces for _level, pieces in CATALOGUE.by_level())
    assert {p["level"] for p in CATALOGUE.pieces} == set(LEVELS)
    assert sum(len(pieces) for _kind, pieces in CATALOGUE.by_kind()) == len(ids)
    assert all(pieces for _kind, pieces in CATALOGUE.by_kind())
    assert {p["kind"] for p in CATALOGUE.pieces} == set(KINDS)
    files = {n[:-4] for n in os.listdir(CATALOGUE.folder) if n.endswith(".mxl")}
    assert files == set(ids)


def found(text):
    return {p["id"] for p in CATALOGUE.search(text)}


def test_search_ignores_accents_case_and_word_order():
    assert found("lettre elise") == found("  ÉLISE, Lettre ") == {"beethoven-lettre-a-elise"}
    assert {p["composer"] for p in CATALOGUE.search("chopin")} == {"Frédéric Chopin (1810-1849)"}
    assert found("valse chopin") == found("valse") & found("chopin") != set()


def test_search_by_kind_easiest_first():
    assert found("noël") >= {p["id"] for p in CATALOGUE.pieces if p["kind"] == "noel"}
    levels = [p["level"] for p in CATALOGUE.search("bach")]
    assert levels == sorted(levels) and len(levels) > 20


def test_search_without_result():
    assert found("") == found(" ? ") == found("zzz") == set()


def test_search_in_another_language():
    i18n.set_language("de")
    try:
        assert "beethoven-lettre-a-elise" in found("fur elise") & found("lettre élise")
        assert "douce-nuit" in found("stille nacht")
    finally:
        i18n.set_language("fr")


@pytest.mark.parametrize("piece", CATALOGUE.pieces, ids=lambda p: p["id"])
def test_piece_reads_and_plays(piece):
    score = musicxml.load(CATALOGUE.path(piece))
    assert score.title == piece["title"]
    assert score.measure_count == piece["measures"]
    part = score.parts[0]
    assert part.staves == 2
    assert all(21 <= n.midi <= 108 for n in score.notes() if not n.rest)
    length = None
    for m in part.measures:
        if m.time:
            length = F(4 * m.time[0], m.time[1])
        assert 0 < m.length <= length  # jamais plus longue que le chiffrage
    timeline = build_timeline(score)
    assert timeline.base_tempo == piece["tempo"]
    assert timeline.duration > 10
    Engraver(score, 60)


def test_open_adds_to_library_once(tmp_path):
    lib = Library(Storage(), str(tmp_path / "scores"))
    piece = CATALOGUE.pieces[0]
    score_id = CATALOGUE.open(lib, piece)
    row = lib.get(score_id)
    assert (row["title"], row["status"], row["tempo"]) == (piece["title"], READY, piece["tempo"])
    assert CATALOGUE.open(lib, piece) == score_id
    assert CATALOGUE.in_library(lib) == {piece["id"]: score_id}
    lib.delete(score_id)
    assert CATALOGUE.in_library(lib) == {}
    assert lib.get(CATALOGUE.open(lib, piece))


def _example(library):
    """Partition d'exemple livrée jusqu'à la version 0.6.0 : elle reste chez ceux qui l'ont."""
    score_id = library.import_musicxml(CATALOGUE.path(CATALOGUE.pieces[5]), "Exemple")
    library.update(score_id, origin="example:partition_piano")
    return score_id


def _titles(library):
    return tuple(sorted(r["title"] for r in rows) for rows in library.split_scores())


def test_provided_scores_stay_apart(tmp_path):
    lib = Library(Storage(), str(tmp_path / "scores"))
    example = _example(lib)
    piece = CATALOGUE.pieces[0]
    opened = CATALOGUE.open(lib, piece)
    lib.import_musicxml(CATALOGUE.path(CATALOGUE.pieces[1]), "Importée")
    lib.duplicate(opened)
    provided = sorted([lib.get(example)["title"], piece["title"]])
    assert _titles(lib) == ([piece["title"] + " (copie)", "Importée"], provided)


def test_import_does_not_replace_deleted_piece(tmp_path):
    lib = Library(Storage(), str(tmp_path / "scores"))
    piece = CATALOGUE.pieces[0]
    lib.delete(CATALOGUE.open(lib, piece))
    lib.import_musicxml(CATALOGUE.path(CATALOGUE.pieces[1]), "Importée")  # reprend le numéro
    assert CATALOGUE.in_library(lib) == {}


def test_scores_opened_before_origin_are_sorted_once(tmp_path):
    path = str(tmp_path / "solfege.db")
    storage = Storage(path)
    lib = Library(storage, str(tmp_path / "scores"))
    example = _example(lib)
    first, second, third = CATALOGUE.pieces[:3]
    kept, edited = CATALOGUE.open(lib, first), CATALOGUE.open(lib, second)
    with open(CATALOGUE.path(third), "rb") as f:
        lib.save_edit(edited, f.read())
    lib.rename(kept, "Mon titre")
    lib.duplicate(example)
    mine = lib.import_musicxml(CATALOGUE.path(first), "Importée")
    storage.set("catalogue_scores", {first["id"]: kept, second["id"]: edited, third["id"]: mine})
    with storage.db:  # base d'avant la colonne
        storage.db.execute("ALTER TABLE scores DROP COLUMN origin")
        storage.db.execute("ALTER TABLE scores DROP COLUMN per_line")
        storage.db.execute("ALTER TABLE scores DROP COLUMN pedal")
    storage.close()

    lib = Library(Storage(path), str(tmp_path / "scores"))
    CATALOGUE.sort_existing(lib)
    assert CATALOGUE.in_library(lib) == {first["id"]: kept, second["id"]: edited}
    assert {r["id"] for r in lib.split_scores()[1]} == {kept, edited}
    lib.update(example, per_line=3, pedal=1)
    copy = lib.duplicate(example)
    assert (lib.get(copy)["per_line"], lib.get(copy)["pedal"]) == (3, 1)
    CATALOGUE.sort_existing(lib)  # au démarrage suivant, une copie reste à l'utilisateur
    assert copy in {r["id"] for r in lib.split_scores()[0]}


# --------------------------------------------------------------- conversion
def _convert(tmp_path, right, left="R1", head=""):
    path = tmp_path / "x.ly"
    path.write_text(head + r"""
\score { \new PianoStaff << \new Staff = "a" { %s } \new Staff = "b" { \clef bass %s } >>
\layout { } }""" % (right, left), encoding="utf-8")
    conv = ly2xml.Converter(str(path))
    return conv, musicxml.parse(ly2xml.to_mxl(conv.tree("t", "c", 100)))


def _right(score):
    return [(n.midi, n.onset, n.duration) for m in score.parts[0].measures for n in m.notes
            if n.staff == 1 and not n.rest]


def test_relative_pitches(tmp_path):
    # accord : la note suivante part de sa première note ; voix : elles s'enchaînent
    _, score = _convert(tmp_path, r"\relative c' { <c e g>4 b' << { c2 } \\ { e,2 } >> }")
    assert [n[0] for n in _right(score)] == [60, 64, 67, 71, 72, 64]


def test_note_names_follow_language(tmp_path):
    _, score = _convert(tmp_path, "b'2 h'2", head='\\include "deutsch.ly"\n')
    assert [n[0] for n in _right(score)] == [70, 71]
    _, score = _convert(tmp_path, "bf'2 cs'2", head='\\include "english.ly"\n')
    assert [n[0] for n in _right(score)] == [70, 61]


def test_tuplets_ties_and_long_notes(tmp_path):
    _, score = _convert(tmp_path, r"\tuplet 3/2 { c'4 d' e' } f'2 ~ | f'1", r"c1*2")
    notes = _right(score)
    assert notes[1][1:] == (F(2, 3), F(2, 3))
    all_ = [n for m in score.parts[0].measures for n in m.notes if not n.rest]
    held = [n for n in all_ if n.midi == 65]
    assert held[0].tie_start and held[1].tie_stop
    assert len([n for n in all_ if n.staff == 2]) == 2  # une note par mesure, liées


def test_repeat_with_endings(tmp_path):
    _, score = _convert(
        tmp_path, r"\repeat volta 2 { c'1 } \alternative { { d'1 } { e'1 } }", "c1*3")
    from solfege.core.playback import measure_order
    assert measure_order(score) == [0, 1, 0, 2]


def test_misplaced_bar_is_reported(tmp_path):
    conv, _ = _convert(tmp_path, "c'2 | c'2", "c1")
    assert conv.problems
