from datetime import date

from solfege.core.mastery import note_mastery
from solfege.core.exercise import EAR, Exercise, ExerciseConfig
from solfege.core.notes import (
    BASS, TREBLE, Note, NoteGenerator, OCTAVE_HALF_SPAN, note_range, same_sound,
)
from solfege.core.storage import Storage
from solfege.core.path import (
    EAR_TRACK, GRAND, TRACKS, TRACKS_BY_KEY, advance, answers_task, describe_position, landmark_hint, level_notes,
    level_progress, new_notes, practice_weights, track_states,
)

TODAY = date(2026, 12, 21)


def answers(notes, n=8, correct=1, ms=900):
    return [(clef, step, "2026-12-20", correct, ms if correct else None, None, "read")
            for clef, step in notes for _ in range(n)]


def test_clef_tracks_cover_two_octaves_once():
    for key in (TREBLE, BASS):
        track = TRACKS_BY_KEY[key]
        notes = level_notes(track, len(track.levels) - 1)
        assert len(notes) == len(set(notes))
        assert sorted(s for _, s in notes) == [n.step for n in note_range(key, track.octaves)]
    assert OCTAVE_HALF_SPAN[TRACKS_BY_KEY[TREBLE].octaves] == 7


def test_level_notes_accumulate():
    track = TRACKS_BY_KEY[TREBLE]
    assert level_notes(track, 0) == [(TREBLE, Note.parse(n).step) for n in ("C4", "G4", "C5")]
    assert len(level_notes(track, 1)) == 5
    assert new_notes(track, 1) == [(TREBLE, Note.parse("F4").step), (TREBLE, Note.parse("A4").step)]


def test_grand_track_last_level_is_everything():
    grand = TRACKS_BY_KEY[GRAND]
    assert len(level_notes(grand, len(grand.levels) - 1)) == 30
    assert new_notes(grand, len(grand.levels) - 1) == []


def test_advance_requires_fast_and_accurate_answers():
    track = TRACKS_BY_KEY[TREBLE]
    first = level_notes(track, 0)
    assert advance(track, 0, note_mastery([], TODAY)) == 0
    slow = note_mastery(answers(first, ms=5000), TODAY)
    assert level_progress(track, 0, slow) == 0
    assert advance(track, 0, slow) == 0
    good = note_mastery(answers(first), TODAY)
    assert advance(track, 0, good) == 1  # le niveau 2 a de nouvelles notes jamais vues
    everything = note_mastery(answers(level_notes(track, len(track.levels) - 1)), TODAY)
    assert advance(track, 0, everything) == len(track.levels)


def test_new_notes_come_more_often():
    track = TRACKS_BY_KEY[TREBLE]
    mastery = note_mastery(answers(level_notes(track, 0)), TODAY)
    w = practice_weights(track, 1, mastery)
    assert w[(TREBLE, Note.parse("F4").step)] > 5 * w[(TREBLE, Note.parse("G4").step)]
    gen = NoteGenerator([TREBLE], 2, weights=w, pool=level_notes(track, 1))
    assert {n.step for _, n in gen.take(200)} == {s for _, s in level_notes(track, 1)}


def test_grand_track_unlocks_after_both_clefs():
    states = {s.track.key: s for s in track_states({})}
    assert not states[GRAND].available and states[TREBLE].available
    done = {t.key: len(t.levels) for t in TRACKS if t.key != GRAND}
    states = {s.track.key: s for s in track_states(done)}
    assert states[GRAND].available and states[TREBLE].completed


def test_describe_position():
    assert describe_position(2) == "2e ligne"
    assert describe_position(5) == "3e interligne"
    assert describe_position(0) == "1re ligne"
    assert describe_position(-1) == "juste sous la portée"
    assert describe_position(-2) == "1re ligne supplémentaire en dessous"
    assert describe_position(-3) == "sous la 1re ligne supplémentaire"
    assert describe_position(9) == "juste au-dessus de la portée"
    assert describe_position(10) == "1re ligne supplémentaire au-dessus"
    assert describe_position(11) == "au-dessus de la 1re ligne supplémentaire"


def test_landmark_hint_does_not_give_the_answer():
    assert landmark_hint(TREBLE, Note.parse("B4")) == "Repère : Do5 (3e interligne) · une seconde en dessous"
    assert landmark_hint(TREBLE, Note.parse("A4")) == "Repère : Sol4 (2e ligne) · une seconde au-dessus"
    assert landmark_hint(BASS, Note.parse("D3")) == "Repère : Do3 (2e interligne) · une seconde au-dessus"
    assert landmark_hint(BASS, Note.parse("D2")) == ("Repère : Do2 (2e ligne supplémentaire en dessous)"
                                                    " · une seconde au-dessus")
    assert landmark_hint(TREBLE, Note.parse("G4")) == "C'est un repère : 2e ligne."


def test_ear_track_builds_the_scale_and_is_separate():
    assert EAR_TRACK not in TRACKS and TRACKS_BY_KEY["ear"] is EAR_TRACK
    notes = level_notes(EAR_TRACK, len(EAR_TRACK.levels) - 1)
    assert sorted(Note(*n).midi for _, *n in notes) == list(range(60, 73))  # Do4 à Do5, 12 sons
    assert all(same_sound(Note(*n)) == Note(*n) for _, *n in notes)
    assert [s.track.key for s in track_states({"ear": 2}, "ear")] == ["ear"]
    assert track_states({"ear": 2}, "ear")[0].current == 2


def test_ear_leaves_time_to_listen():
    first = level_notes(EAR_TRACK, 0)
    rows = [(*row[:6], "ear") for row in answers(first, ms=3400)]
    assert advance(EAR_TRACK, 0, note_mastery(rows, TODAY)) == 1
    slow = [(*row[:6], "ear") for row in answers(first, ms=9000)]
    assert advance(EAR_TRACK, 0, note_mastery(slow, TODAY)) == 0


def test_answers_task():
    assert answers_task({"task": "read", "content": "ear"}) == "ear"
    assert answers_task({"task": "write", "content": "notes"}) == "write"
    assert answers_task({}) == "read"


def test_same_sound():
    for text, expected in (("Gb4", "F#4"), ("E#4", "F4"), ("Cb5", "B4"), ("B#3", "C4"),
                           ("D#4", "Eb4"), ("G4", "G4")):
        assert same_sound(Note.parse(text)) == Note.parse(expected)


def test_ear_mastery_separates_altered_notes_but_reading_does_not():
    def rows(task):
        return [(TREBLE, Note.parse(t).step, "2026-12-20", ok, 900, None, task, Note.parse(t).alter, 0)
                for t, ok in (("F4", 1), ("F#4", 0), ("Gb4", 0)) for _ in range(8)]
    fa = Note.parse("F4").step
    ear = note_mastery(rows("ear"), TODAY)
    assert set(ear) == {(TREBLE, fa), (TREBLE, fa, 1)}
    assert ear[(TREBLE, fa)].accuracy == 1 and ear[(TREBLE, fa, 1)].accuracy == 0
    assert set(note_mastery(rows("read"), TODAY)) == {(TREBLE, fa), (TREBLE, fa + 1)}


def test_ear_path_from_exercise_to_unlocking(tmp_path):
    st = Storage(str(tmp_path / "db.sqlite"))
    level = 4  # premier niveau avec des touches noires
    cfg = ExerciseConfig(mode="count", octaves=2, note_count=400, content=EAR, path="ear", level=level)
    gen = NoteGenerator(cfg.clefs, 2, weights=practice_weights(EAR_TRACK, level, {}),
                        pool=level_notes(EAR_TRACK, level))
    ex = Exercise(cfg, gen)
    assert ex.uses_alterations  # active les touches noires du clavier
    ex.start(now=0.0)
    now = 0.0
    while not ex.finished:
        now += 1.0
        q = ex.current
        white = same_sound(q.note)
        # Le clavier envoie la touche noire comme un dièse de la touche blanche précédente.
        step, alter = (white.step - 1, 1) if white.alter < 0 else (white.step, white.alter)
        ex.answer_key(step, alter, now=now)
    st.save_session(ex.summary())
    mastery = note_mastery(st.answer_rows(task=EAR))
    assert any(n.alter == 1 for _, n in gen.pool) and any(n.alter == -1 for _, n in gen.pool)
    assert advance(EAR_TRACK, level, mastery) == level + 1
