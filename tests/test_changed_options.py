"""Réglages communs aux exercices, et rappel de ce qui a été changé."""
import json

import pytest

from solfege.core import common_options as common
from solfege.core.exercise import (
    CHORDS, COUNT, EAR, SCROLL, TEMPO, TIMED, WRITE, ExerciseConfig, changed_options,
)
from solfege.core.storage import Storage


@pytest.fixture
def storage(tmp_path):
    s = Storage(str(tmp_path / "t.db"))
    yield s
    s.close()


def test_nothing_at_start():
    for mode in (TIMED, SCROLL, COUNT, TEMPO):
        assert changed_options(ExerciseConfig(mode=mode)) == []
        assert common.changed(ExerciseConfig(mode=mode)) == []


def test_visible_settings_are_not_repeated():
    cfg = ExerciseConfig(mode=TEMPO, clefs=("treble", "bass"), octaves=3, duration_s=600,
                         note_count=100, scroll_npm=90, bpm=120)
    assert changed_options(cfg) == common.changed(cfg) == []


def test_reading_options():
    cfg = ExerciseConfig(melodic=True, key=2, accidentals=0.15, page_size=5, adaptive=True)
    assert common.changed(cfg) == ["Groupes de notes", "Ré majeur", "Altérations",
                                   "5 notes par page", "Points faibles"]
    assert common.changed(ExerciseConfig(content=EAR, reference=True)) == [
        "Oreille", "Note de référence"]


def test_only_options_in_use():
    # Accords : ni groupes de notes ni altérations. Défilement : pas de page.
    cfg = ExerciseConfig(mode=SCROLL, content=CHORDS, melodic=True, accidentals=0.35, page_size=4,
                         max_errors=1, accelerate=True)
    assert common.changed(cfg) == ["Accords"]
    assert changed_options(cfg) == []
    assert common.changed(ExerciseConfig(score_id=4, key=3, adaptive=True)) == ["D'une partition"]


def test_survival():
    cfg = ExerciseConfig(mode=TEMPO, beats_per_note=1, max_errors=1, accelerate=True)
    assert changed_options(cfg) == ["1 temps par note", "1 vie", "Accélération"]


def test_shared_by_every_exercise(storage):
    options = common.load(storage)
    options.update(key=2, content=CHORDS, page_size=5)
    common.save(storage, options)
    for mode in (TIMED, SCROLL, COUNT, TEMPO):
        cfg = common.apply(ExerciseConfig(mode=mode, octaves=2), common.load(storage))
        assert (cfg.key, cfg.content, cfg.page_size, cfg.octaves) == (2, CHORDS, 5, 2)


def test_writing_ignores_reading_options():
    options = {**{n: getattr(ExerciseConfig(), n) for n in common.OPTIONS},
               "key": 3, "content": CHORDS, "score_id": 7, "page_size": 4, "adaptive": True}
    cfg = common.apply(ExerciseConfig(task=WRITE), options)
    assert (cfg.key, cfg.content, cfg.score_id) == (0, "notes", 0)
    assert (cfg.page_size, cfg.adaptive) == (4, True)


def _played(storage, mode, **config):
    storage.db.execute(
        "INSERT INTO sessions(started_at, day, mode, config, duration_s, answered, correct, errors, "
        "score, end_reason) VALUES ('2026-12-01T10:00:00', '2026-12-01', ?, ?, 60, 1, 1, 0, 1, 'time')",
        (mode, json.dumps({"mode": mode, **config})))


def test_first_time_keeps_the_last_exercise_settings(storage):
    storage.set("config_timed", ExerciseConfig(key=1, page_size=4).to_dict())
    storage.set("config_count", ExerciseConfig(mode=COUNT, key=-2, page_size=10).to_dict())
    _played(storage, TIMED)
    _played(storage, COUNT)
    _played(storage, TIMED, path="notes")  # parcours : pas les réglages de l'utilisateur
    options = common.load(storage)
    assert (options["key"], options["page_size"]) == (-2, 10)
    # Ensuite, les anciens réglages ne comptent plus.
    storage.set("config_count", ExerciseConfig(mode=COUNT, key=5).to_dict())
    assert common.load(storage) == options


def test_first_time_after_writing_keeps_reading_settings(storage):
    storage.set("config_timed", ExerciseConfig(key=1, page_size=4).to_dict())
    storage.set("config_write_timed", ExerciseConfig(task=WRITE, page_size=5).to_dict())
    _played(storage, TIMED, task=WRITE)
    options = common.load(storage)
    assert (options["key"], options["page_size"]) == (1, 5)
