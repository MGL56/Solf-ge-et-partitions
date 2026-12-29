"""Cours de théorie : contenu des leçons, questions et suivi."""
import random
import re

import pytest

from solfege.core import theory
from solfege.core.exercise import Exercise, ExerciseConfig
from solfege.core.notes import NoteGenerator
from solfege.core.storage import Storage


def blocks(lesson):
    return [b for part in lesson.parts for b in part.blocks]


def test_names_follow_the_notation():
    assert theory.fill("{F#} puis {C4}, {Bb}") == "Fa# puis Do4, Sib"
    assert theory.fill("{F#} puis {C4}, {Bb}", "english") == "F# puis C4, Bb"


@pytest.mark.parametrize("lesson", theory.LESSONS, ids=lambda lesson: lesson.id)
def test_lesson_content(lesson):
    assert "{" not in lesson.title + lesson.summary  # affichés tels quels, aussi sur l'accueil
    assert len(lesson.title) <= 30 and len(lesson.summary) <= 45
    for b in blocks(lesson):
        if isinstance(b, (theory.Text, theory.Tip)):
            assert not re.search(r"[{}]", theory.fill(b.text))
        elif isinstance(b, theory.Staff):
            assert b.labels is None or len(b.labels) == len(b.notes)
            for _, notes in b.columns():  # seule la note du bas peut être altérée
                assert not any(n.alter for n in notes[1:])
        elif isinstance(b, theory.Keys):
            low, high = theory.Note.parse(b.low).step, theory.Note.parse(b.high).step
            assert all(low <= theory.key_of(n)[0] <= high for n in b.notes())
        elif isinstance(b, theory.Rhythm):
            for measure in b.measures():  # mesures complètes
                assert sum(f.duration for f in measure) == b.beats
        # Sons fournis avec l'appli : midi 30 à 90.
        if isinstance(b, (theory.Staff, theory.Keys)):
            assert all(30 <= m <= 90 for group in b.sounds() for m in group)


@pytest.mark.parametrize("lesson", theory.LESSONS, ids=lambda lesson: lesson.id)
def test_questions(lesson):
    for seed in range(60):
        for sound in (True, False):
            questions = lesson.questions(random.Random(seed), sound)
            assert len(questions) == theory.QUESTIONS
            assert sound or not any(q.sounds for q in questions)
            for q in questions:
                assert not re.search(r"[{}]", theory.fill(q.prompt + q.explain + q.solution))
                assert q.explain
                if q.key:
                    assert not q.choices
                    white, black = theory.key_of(q.key)
                    assert q.right_key(white + 7, black) and not q.right_key(white, 1 - black)
                else:
                    assert 2 <= len(q.choices) <= 4
                    assert len(set(q.choices)) == len(q.choices)


def test_signature_questions_name_the_right_key():
    from solfege.core.keys import MINOR, tonic as key_tonic
    for fifths, tonic in theory.MAJOR_TONICS.items():
        assert theory.fill(f"{{{tonic}}}") == key_tonic(fifths)
    for fifths, tonic in theory.MINOR_TONICS.items():
        assert theory.fill(f"{{{tonic}}}") == key_tonic(fifths, MINOR)
    for fifths in theory.MAJOR_TONICS:
        midis = [n.midi for n in theory.major_scale(fifths)]
        assert [b - a for a, b in zip(midis, midis[1:])] == [2, 2, 1, 2, 2, 2, 1]


def test_ties_and_counts():
    r = theory.Rhythm("1 1 2~ | 1 .5 .5 r1")
    assert [float(p) for p, _, _ in r.onsets()] == [0, 1, 2, 5, 5.5]  # la note liée ne sonne pas
    assert [t for _, t in r.count_marks()][:4] == ["1", "et", "2", "et"]


def test_practice_configs_are_playable():
    for lesson in theory.LESSONS:
        assert lesson.practice
        if lesson.practice.kind == "exercise":
            cfg = ExerciseConfig(**lesson.practice.params)
            ex = Exercise(cfg, NoteGenerator(cfg.clefs, cfg.octaves))
            ex.start(now=0.0)
            assert ex.questions


def test_progress_keeps_the_best_result():
    progress = theory.Progress(Storage())
    first, second = theory.LESSONS[:2]
    assert progress.next_lesson() is first and progress.done_count() == 0
    progress.record(first.id, 3)
    assert not progress.done(first.id)
    progress.record(first.id, 5)
    progress.record(first.id, 1)
    assert progress.best()[first.id] == 5
    assert progress.next_lesson() is second and progress.done_count() == 1
    assert theory.after(first) is second and theory.after(theory.LESSONS[-1]) is None
