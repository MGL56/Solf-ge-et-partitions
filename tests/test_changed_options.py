"""Résumé des paramètres avancés, affiché quand ils sont repliés."""
from solfege.core.exercise import (
    CHORDS, COUNT, EAR, SCROLL, TEMPO, TIMED, WRITE, ExerciseConfig, changed_options,
)


def test_nothing_at_start():
    for mode in (TIMED, SCROLL, COUNT, TEMPO):
        assert changed_options(ExerciseConfig(mode=mode)) == []


def test_visible_settings_are_not_repeated():
    cfg = ExerciseConfig(mode=TEMPO, clefs=("treble", "bass"), octaves=3, duration_s=600,
                         note_count=100, scroll_npm=90, bpm=120)
    assert changed_options(cfg) == []


def test_reading_options():
    cfg = ExerciseConfig(melodic=True, key=2, accidentals=0.15, page_size=5, adaptive=True)
    assert changed_options(cfg) == ["Groupes de notes", "Ré majeur", "Altérations",
                                    "5 notes par page", "Points faibles"]
    assert changed_options(ExerciseConfig(content=EAR, reference=True)) == [
        "Oreille", "Note de référence"]


def test_only_options_in_use():
    # Accords : ni groupes de notes ni altérations. Défilement : pas de page ni de vies.
    cfg = ExerciseConfig(mode=SCROLL, content=CHORDS, melodic=True, accidentals=0.35,
                         page_size=4, max_errors=1, accelerate=True)
    assert changed_options(cfg) == ["Accords"]
    assert changed_options(ExerciseConfig(task=WRITE, key=3, content=CHORDS)) == []
    assert changed_options(ExerciseConfig(score_id=4, key=3, adaptive=True)) == []


def test_survival():
    cfg = ExerciseConfig(mode=TEMPO, beats_per_note=1, max_errors=1, accelerate=True)
    assert changed_options(cfg) == ["1 temps par note", "1 vie", "Accélération"]
