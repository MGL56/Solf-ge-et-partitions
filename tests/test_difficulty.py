"""Niveau estimé d'une partition."""
import json
import os

from solfege.core import difficulty, musicxml
from solfege.core.library import READY, Library
from solfege.core.storage import Storage

ROOT = os.path.dirname(os.path.dirname(__file__))
CATALOGUE = os.path.join(ROOT, "assets", "catalogue")
FIXTURE = os.path.join(ROOT, "tests", "fixtures", "sample_piano.musicxml")


def test_levels_match_the_provided_pieces():
    with open(os.path.join(CATALOGUE, "catalogue.json"), encoding="utf-8") as f:
        pieces = json.load(f)
    gaps = [abs(difficulty.level(musicxml.load(os.path.join(CATALOGUE, p["id"] + ".mxl")))
                - p["level"]) for p in pieces]
    assert max(gaps) <= 1
    assert gaps.count(0) >= 0.8 * len(gaps)


def test_score_without_notes_has_no_level():
    assert difficulty.level(musicxml.Score()) == difficulty.UNKNOWN


def test_key_signature_is_not_an_accidental():
    assert [difficulty._in_key(step, 2) for step in range(7)] == [1, 0, 0, 1, 0, 0, 0]
    assert [difficulty._in_key(step, -2) for step in range(7)] == [0, 0, -1, 0, 0, 0, -1]


def test_level_is_saved_and_filled_for_older_scores(tmp_path):
    library = Library(Storage(":memory:"), str(tmp_path / "scores"))
    sid = library.import_musicxml(FIXTURE)
    level = library.get(sid)["level"]
    assert level in difficulty.NAMES
    library.update(sid, level=None)  # partition d'avant ce calcul
    broken = library._insert("Fichier perdu", READY)
    assert library.fill_levels()
    assert library.get(sid)["level"] == level
    assert library.get(broken)["level"] == difficulty.UNKNOWN
    assert not library.fill_levels()
