"""Intervalles, accords et groupes de notes (mouvement mélodique)."""
import random

from solfege.core.exercise import (
    CHORDS, CORRECT, COUNT, INTERVALS, TEMPO, WRONG, Exercise, ExerciseConfig,
)
from solfege.core.notes import BASS, TREBLE, NoteGenerator, note_range
from solfege.core.storage import Storage


def make(content, seed=0, **kw):
    kw.setdefault("note_count", 30)
    kw.setdefault("page_size", 5)
    cfg = ExerciseConfig(mode=kw.pop("mode", COUNT), content=content, **kw)
    ex = Exercise(cfg, NoteGenerator(cfg.clefs, cfg.octaves, rng=random.Random(seed)))
    ex.start(now=0.0)
    return ex


def test_intervals_stay_in_range_and_are_named():
    ex = make(INTERVALS, octaves=1)
    steps = {n.step for n in note_range(TREBLE, 1)}
    for q in ex.questions:
        assert len(q.others) == 1 and q.others[0].step > q.note.step
        assert {q.note.step, q.others[0].step} <= steps
        assert 2 <= q.interval <= 8
    q = ex.current
    wrong = 2 if q.interval != 2 else 3
    assert ex.answer_interval(wrong, now=0.5).kind == "wrong"
    assert q.first_wrong == wrong
    assert ex.answer_interval(q.interval, now=1.0).kind == "correct"
    assert q.status == CORRECT and not q.first_try_correct


def test_chord_needs_every_note_in_any_order():
    ex = make(CHORDS, seed=4, octaves=2)
    q = ex.current
    assert [n.step - q.note.step for n in q.notes] == [0, 2, 4]  # tierces superposées
    top, mid, root = q.notes[2], q.notes[1], q.notes[0]
    assert ex.answer_key(top.step, 0, now=0.2).kind == "partial"
    assert ex.answer_key(top.step, 0, now=0.3).kind == "repeat"  # déjà jouée : sans effet
    outside = (root.step + 1) if (root.step + 1) % 7 != mid.step % 7 else root.step + 3
    assert ex.answer_key(outside, 0, now=0.4).kind == "wrong"
    assert ex.answer_key(root.step + 7, 0, now=0.5).kind == "partial"  # autre octave : accepté
    assert ex.answer_key(mid.step, 0, now=0.6).kind == "correct"
    assert q.errors == 1 and q.status == CORRECT


def test_chord_wrong_note_in_tempo_moves_on():
    ex = make(CHORDS, mode=TEMPO, max_errors=3)
    q = ex.current
    bad = next(s for s in range(28, 35) if all((s - n.step) % 7 for n in q.notes))
    ex.answer_key(bad, 0, now=0.2)
    assert q.status == WRONG and ex.lives == 2


def test_melodic_groups_move_by_small_steps():
    gen = NoteGenerator([TREBLE], 2, rng=random.Random(1), melodic=True)
    picks = gen.take(200)
    leaps = [abs(b.step - a.step) for (_, a), (_, b) in zip(picks, picks[1:])]
    assert all(0 < d <= 3 for d in leaps)


def test_melodic_groups_sometimes_change_staff():
    gen = NoteGenerator([TREBLE, BASS], 1, rng=random.Random(2), melodic=True)
    picks = gen.take(300)
    changes = sum(a[0] != b[0] for a, b in zip(picks, picks[1:]))
    assert 5 < changes < 100
    same = [abs(b[1].step - a[1].step) for a, b in zip(picks, picks[1:]) if a[0] == b[0]]
    assert sum(d <= 3 for d in same) / len(same) > 0.95


def test_interval_and_chord_answers_are_stored_apart(tmp_path):
    st = Storage(str(tmp_path / "db.sqlite"))
    ex = make(INTERVALS, note_count=2, page_size=2)
    for _ in range(2):
        ex.answer_interval(ex.current.interval, now=1.0)
    st.save_session(ex.summary())
    assert st.answer_rows(task="read") == []
    assert len(st.answer_rows(task=INTERVALS)) == 2


def test_ear_answers_are_stored_apart(tmp_path):
    from solfege.core.exercise import EAR
    st = Storage(str(tmp_path / "db.sqlite"))
    ex = make(EAR, note_count=2, page_size=2)
    for _ in range(2):
        q = ex.current
        assert not q.others  # une seule note, comme la lecture
        ex.answer_key(q.note.step, q.note.alter, now=1.0)
    st.save_session(ex.summary())
    assert len(st.answer_rows(task=EAR)) == 2 and st.answer_rows(task="read") == []


def test_midi_numbers_map_to_keys():
    from solfege.platform.note_input import midi_to_key
    from solfege.core.notes import Note
    for text in ("C4", "A0", "B3", "E5"):
        n = Note.parse(text)
        assert midi_to_key(n.midi) == (n.step, 0)
    assert midi_to_key(61) == (Note.parse("C4").step, 1)  # do#4 = touche noire après do4
    step, alter = midi_to_key(70)
    assert Note(step, alter).midi == 70


def test_interval_can_be_played_on_a_piano():
    ex = make(INTERVALS, note_count=2, page_size=2)
    q = ex.current
    low, high = q.notes
    outside = next(s for s in range(low.step + 1, low.step + 7)
                   if s % 7 not in (low.step % 7, high.step % 7))
    assert ex.answer_key(outside, now=0.5).kind == "wrong"
    assert 2 <= q.first_wrong <= 8  # une taille, comme avec les boutons
    assert ex.answer_key(high.step, high.alter, now=1.0).kind == "partial"
    assert ex.answer_key(low.step, low.alter, now=1.1).kind == "correct"
    assert q.status == "correct" and q.interval and ex.current is not q


def test_mic_keeps_the_expected_notes_when_it_reopens():
    from solfege.platform.note_input import MIC, NoteInput

    class FakeMic:
        wanted = "toutes"

        def start(self):
            self.wanted = "toutes"  # comme MicInput : tout est oublié à l'ouverture
            return True

        def listenFor(self, notes):
            self.wanted = notes

        def stop(self):
            pass

    inp, mic = NoteInput(), FakeMic()
    inp.source, inp._java = MIC, mic
    inp.listen_for([60, 64])  # permission pas encore donnée
    inp._start_mic(True, lambda _msg: None)
    assert mic.wanted == [60, 64]
    inp.suspend()
    inp.resume()
    assert mic.wanted == [60, 64]
    inp.stop()
    inp.source, inp._java = MIC, mic
    inp._start_mic(True, lambda _msg: None)
    assert mic.wanted == "toutes"  # exercice suivant : rien de l'ancien
