import random

from solfege.core.exercise import COUNT, Exercise, ExerciseConfig, spell
from solfege.core.keys import (
    alter_note, displayed_accidentals, key_alters, key_short_name, signature_positions,
)
from solfege.core.mastery import ACCIDENTAL, OCTAVE, diagnose, error_kind
from solfege.core.notes import BASS, TREBLE, Note, NoteGenerator


def test_note_alterations():
    fs4 = Note.parse("F#4")
    assert (fs4.step, fs4.alter, fs4.midi) == (Note.parse("F4").step, 1, 66)
    assert Note.parse("Bb3").midi == 58 and Note.parse("B3").alter == 0
    assert fs4.label() == "Fa#4" and Note.parse("Eb5").name("english") == "Eb"
    assert Note.parse("C4") == Note(28)  # compatibilité : une note sans altération


def test_key_signatures():
    assert key_alters(2) == {3: 1, 0: 1}  # fa♯, do♯
    assert key_alters(-1) == {6: -1}  # si♭
    assert signature_positions(1, TREBLE) == [8]  # fa♯ sur la 5e ligne
    assert signature_positions(1, BASS) == [6]  # fa♯ sur la 4e ligne en clé de fa
    assert signature_positions(-2, TREBLE) == [4, 7]
    assert key_short_name(2) == "Ré majeur · 2 dièses"
    assert key_short_name(-1) == "Fa majeur · 1 bémol" and key_short_name(-3).startswith("Mib")


def test_displayed_accidentals_follow_the_measure_rule():
    f4, fs4, c5 = Note.parse("F4"), Note.parse("F#4"), Note.parse("C5")
    page = [(TREBLE, fs4), (TREBLE, fs4), (TREBLE, f4), (TREBLE, c5), (BASS, Note.parse("F#3"))]
    assert displayed_accidentals(page, 0) == [1, None, 0, None, 1]
    # En sol majeur, le fa♯ est dans l'armure : c'est le fa naturel qui porte un signe.
    assert displayed_accidentals(page, 1) == [None, None, 0, None, None]
    # Défilement continu : pas de mesure, chaque note est comparée à l'armure.
    assert displayed_accidentals([(TREBLE, fs4), (TREBLE, fs4)], 0, measure=False) == [1, 1]


def test_alter_note_applies_key_and_avoids_rare_spellings():
    rng = random.Random(1)
    assert alter_note(Note.parse("F4"), 1, 0, rng) == Note.parse("F#4")
    seen = {alter_note(Note.parse("E4"), 0, 1.0, rng).alter for _ in range(50)}
    assert seen == {-1}  # mi♭ seulement : pas de mi♯


def test_spell_black_key_towards_target():
    black = Note.parse("F#4")  # touche noire entre fa et sol
    assert spell(black, Note.parse("F4")) == Note.parse("F#4")
    assert spell(black, Note.parse("G4")) == Note.parse("Gb4")
    assert spell(Note.parse("C4"), Note.parse("G4")) == Note.parse("C4")


def make_altered(**kw):
    cfg = ExerciseConfig(mode=COUNT, note_count=40, page_size=5, **kw)
    ex = Exercise(cfg, NoteGenerator(cfg.clefs, cfg.octaves, rng=random.Random(3)))
    ex.start(now=0.0)
    return ex


def test_answer_key_with_key_signature():
    ex = make_altered(key=2)  # fa♯ et do♯
    assert ex.uses_alterations
    for _ in range(30):
        q = ex.current
        if q.note.letter in (0, 3):
            assert q.note.alter == 1
            ev = ex.answer_key(q.note.step, 0, now=1.0)  # armure oubliée
            assert ev.kind == "wrong" and q.first_wrong == q.note.letter and q.first_wrong_alter == 0
            assert error_kind(q.clef, q.note.step, q.first_wrong, alter=1, given_alter=0) == ACCIDENTAL
            # Une touche noire vaut pour le dièse comme pour le bémol : ici fa♯ = sol♭.
            assert ex.answer_key(q.note.step, 1, now=2.0).kind == "correct"
            return
        ex.answer_key(q.note.step, q.note.alter, now=1.0)  # en ré majeur : seulement des dièses
    raise AssertionError("aucun fa ni do tiré")


def test_answer_key_flat_on_black_key_below():
    ex = make_altered(key=-1)  # si♭
    for _ in range(40):
        q = ex.current
        if q.note.letter == 6:
            # si♭ = touche noire au-dessus du la
            assert ex.answer_key(q.note.step - 1, 1, now=1.0).kind == "correct"
            return
        ex.answer_key(q.note.step, 0, now=1.0)
    raise AssertionError("aucun si tiré")


def test_accidental_diagnosis():
    f4 = Note.parse("F4").step
    rows = [(TREBLE, f4, "2026-12-20", 0, None, 3, "read", 1, 0)] * 3
    assert [t.kind for t in diagnose(rows)] == [ACCIDENTAL]
    assert error_kind(TREBLE, f4, 3, alter=1, given_alter=1) == OCTAVE
