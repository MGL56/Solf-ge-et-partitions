import json
import random
from datetime import date, datetime

import pytest

from solfege.core.exercise import (
    COUNT, CORRECT, CURRENT, MISSED, SCROLL, TEMPO, TIMED, Exercise, ExerciseConfig,
)
from solfege.core.notes import (
    BASS, TREBLE, Note, NoteGenerator, ledger_positions, note_range,
    staff_position, stem_up,
)
from solfege.core.mastery import (
    CLEF_SWAP, NEIGHBOR, OCTAVE, confusions, diagnose, error_kind, focus_weights, mastery_weights,
    note_mastery, weak_group, weakest,
)
from solfege.core.planning import (
    DONE, EXTRA, MISSED as P_MISSED, PENDING, REST, PracticePlan, compliance, streak,
    week_statuses,
)
from solfege.core.storage import Storage, average_accuracy


# ------------------------------------------------------------------ notes
def test_note_basics():
    c4 = Note.parse("C4")
    assert c4.midi == 60 and c4.name() == "Do" and c4.name("english") == "C"
    assert Note.parse("A4").frequency == pytest.approx(440.0)
    assert Note.parse("B3").label() == "Si3"


def test_staff_positions():
    assert staff_position(Note.parse("E4"), TREBLE) == 0
    assert staff_position(Note.parse("F5"), TREBLE) == 8
    assert staff_position(Note.parse("C4"), TREBLE) == -2  # do central : 1 ligne sup.
    assert staff_position(Note.parse("G2"), BASS) == 0
    assert staff_position(Note.parse("C4"), BASS) == 10


def test_ranges_and_ledgers():
    treble1 = note_range(TREBLE, 1)
    assert treble1[0] == Note.parse("E4") and treble1[-1] == Note.parse("F5")
    assert len(note_range(BASS, 2)) == 15 and len(note_range(TREBLE, 3)) == 23
    assert ledger_positions(-2) == [-2]
    assert ledger_positions(-3) == [-2]
    assert ledger_positions(13) == [10, 12]
    assert ledger_positions(5) == []
    assert stem_up(3) and not stem_up(4)


def test_generator_no_immediate_repeat_and_weights():
    gen = NoteGenerator([TREBLE, BASS], 1, rng=random.Random(1))
    notes = gen.take(200)
    assert all(a != b for a, b in zip(notes, notes[1:]))
    assert {c for c, _ in notes} == {TREBLE, BASS}
    weights = {(TREBLE, Note.parse("G4").step): 50.0}
    gen = NoteGenerator([TREBLE], 1, rng=random.Random(2), weights=weights)
    picks = gen.take(300)
    assert sum(n == Note.parse("G4") for _, n in picks) > 100


def _rows(clef, step, n, correct, ms=1000, day="2026-12-20", given=None, task="read"):
    return [(clef, step, day, correct, ms if correct else None, None if correct else given, task)] * n


def test_mastery_weights_order():
    rows = _rows(TREBLE, 30, 20, 1) + _rows(TREBLE, 31, 14, 1) + _rows(TREBLE, 31, 6, 0, given=1)
    w = mastery_weights(rows, today=date(2026, 12, 21))
    assert w[(TREBLE, 31)] > 1 > w[(TREBLE, 30)]


def test_mastery_slow_answers_are_not_mastered():
    today = date(2026, 12, 21)
    fast = mastery_weights(_rows(TREBLE, 30, 20, 1, ms=900), today)[(TREBLE, 30)]
    slow = mastery_weights(_rows(TREBLE, 30, 20, 1, ms=5000), today)[(TREBLE, 30)]
    assert slow > 2 * fast
    # L'écriture tolère des réponses plus longues que la lecture.
    write = mastery_weights(_rows(TREBLE, 30, 20, 1, ms=2400, task="write"), today)[(TREBLE, 30)]
    read = mastery_weights(_rows(TREBLE, 30, 20, 1, ms=2400), today)[(TREBLE, 30)]
    assert write < read


def test_mastery_fades_with_time():
    today = date(2026, 12, 21)
    recent = mastery_weights(_rows(TREBLE, 30, 20, 1, day="2026-12-20"), today)[(TREBLE, 30)]
    old = mastery_weights(_rows(TREBLE, 30, 20, 1, day="2026-08-01"), today)[(TREBLE, 30)]
    assert recent < old < 1.6  # une note oubliée revient vers le poids d'une note inconnue


def test_error_kind_clef_swap_and_neighbor():
    fa3 = Note.parse("F3").step  # 4e ligne en clé de fa, qui est un Ré en clé de sol
    assert error_kind(BASS, fa3, 1) == CLEF_SWAP  # Ré : deux degrés plus bas
    sol4 = Note.parse("G4").step  # 2e ligne en clé de sol, qui est un Si en clé de fa
    assert error_kind(TREBLE, sol4, 6) == CLEF_SWAP
    assert error_kind(TREBLE, sol4, 6, task="write") is None
    assert error_kind(TREBLE, sol4, 2, task="write") == CLEF_SWAP
    assert error_kind(TREBLE, sol4, 5) == NEIGHBOR
    assert error_kind(TREBLE, sol4, 0) is None
    assert error_kind(TREBLE, sol4, 4) == OCTAVE  # bonne lettre : seule l'octave est fausse


def test_confusions_and_diagnosis():
    fa3 = Note.parse("F3").step
    rows = (_rows(BASS, fa3, 4, 0, given=1) + _rows(BASS, fa3, 6, 1)
            + _rows(BASS, fa3 + 2, 1, 0, given=5))
    found = confusions(rows)
    assert len(found) == 1
    assert (found[0].note.step, found[0].given, found[0].count, found[0].attempts) == (fa3, 1, 4, 10)
    tips = diagnose(rows)
    assert [t.kind for t in tips] == [CLEF_SWAP]
    assert "clé de sol" in tips[0].message


def test_octave_errors_are_confusions():
    c4 = Note.parse("C4").step
    rows = _rows(TREBLE, c4, 3, 0, given=0) + _rows(TREBLE, c4, 2, 1)
    assert [(c.given, c.count) for c in confusions(rows)] == [(0, 3)]
    assert [t.kind for t in diagnose(rows)] == [OCTAVE]


def test_exact_pitch_reading():
    ex = make(COUNT, note_count=2, page_size=2, exact_octave=True)
    q = ex.current
    wrong = Note(q.note.step + 7)
    assert ex.answer_note(wrong, now=0.5).kind == "wrong"
    assert q.first_wrong == q.note.letter
    assert ex.answer_note(q.note, now=1.0).kind == "correct"


def test_storage_answer_rows(tmp_path):
    st = Storage(str(tmp_path / "db.sqlite"))
    ex = make(COUNT, note_count=2, page_size=2)
    q = ex.current
    ex.answer((q.note.letter + 1) % 7, now=0.5)
    ex.answer(q.note.letter, now=1.0)
    ex.answer(ex.current.note.letter, now=1.8)
    st.save_session(ex.summary(), started_at=datetime(2026, 12, 21, 10))
    rows = st.answer_rows(task="read")
    assert len(rows) == 2
    assert rows[0][2:] == ("2026-12-21", 0, 1000.0, (q.note.letter + 1) % 7, "read", 0, 0)
    assert rows[1][3] == 1


# --------------------------------------------------------------- exercices
def make(mode, **kw):
    cfg = ExerciseConfig(mode=mode, **kw)
    ex = Exercise(cfg, NoteGenerator(cfg.clefs, cfg.octaves, rng=random.Random(0)))
    ex.start(now=0.0)
    return ex


def test_timed_pages_and_end():
    ex = make(TIMED, duration_s=60, page_size=4)
    first_page = list(ex.page)
    assert ex.current is first_page[0] and ex.current.status == CURRENT
    for i in range(4):
        ex.answer(ex.current.note.letter, now=1.0 + i)
    assert ex.page is not first_page and len(ex.page) == 4
    # une erreur ne fait pas avancer
    q = ex.current
    ex.answer((q.note.letter + 1) % 7, now=6.0)
    assert ex.current is q and ex.error_count == 1
    ex.answer(q.note.letter, now=7.0)
    assert q.status == CORRECT and not q.first_try_correct
    ex.update(now=61.0)
    assert ex.finished and ex.end_reason == "time"
    s = ex.summary()
    assert s.answered == 5 and s.correct == 4 and s.errors == 1 and s.duration_s == 60
    assert s.avg_response_ms == pytest.approx(1400.0)  # 4 × 1 s + 3 s


def test_count_mode_ends_after_n_notes():
    ex = make(COUNT, note_count=5, page_size=3)
    t = 0.0
    while not ex.finished:
        t += 0.5
        ex.answer(ex.current.note.letter, now=t)
    assert ex.end_reason == "count" and ex.found_count == 5
    assert ex.summary().duration_s == pytest.approx(2.5)


def test_tempo_timeouts_and_game_over():
    ex = make(TEMPO, bpm=60, beats_per_note=2, max_errors=2, page_size=4)
    assert ex.note_time_limit == 2.0
    ex.answer(ex.current.note.letter, now=1.0)
    assert ex.current is None  # on attend la pulsation suivante
    ex.update(now=2.0)
    assert ex.current is ex.page[1] and ex.slot_start == 2.0
    events = ex.update(now=4.1)  # note 2 présentée à t=2, limite 2 s
    assert [e.kind for e in events] == ["timeout"] and ex.lives == 1
    assert ex.current is ex.page[2] and ex.current.shown_at == 4.0
    ex.answer((ex.current.note.letter + 3) % 7, now=4.5)
    assert ex.finished and ex.end_reason == "gameover"


def test_tempo_acceleration():
    ex = make(TEMPO, bpm=60, page_size=2, accelerate=True, max_errors=5)
    ex.answer(ex.current.note.letter, now=0.5)
    ex.update(now=2.0)
    ex.answer(ex.current.note.letter, now=2.5)
    ex.update(now=4.0)
    assert ex.bpm == 64 and ex.current is ex.page[0] and len(ex.questions) == 4


def test_scroll_spawn_and_miss():
    ex = make(SCROLL, scroll_npm=60, duration_s=30)  # 1 note / s, trajet 5 s
    assert len(ex.questions) == 3
    first = ex.current
    assert ex.scroll_progress(first, now=0.0) == pytest.approx(0.6)
    events = ex.update(now=2.7)  # progression 1,14 > 1 + marge
    assert first.status == MISSED and events[0].kind == "missed"
    assert len(ex.questions) == 6  # spawns à t=0, 1, 2
    assert ex.current is ex.questions[1]


def test_scroll_tempo_changes_on_the_fly():
    ex = make(SCROLL, scroll_npm=60, duration_s=30)
    ex.update(now=1.0)
    places = [ex.scroll_progress(q, now=1.0) for q in ex.questions]
    ex.set_scroll_npm(120, now=1.0)
    assert [ex.scroll_progress(q, now=1.0) for q in ex.questions] == pytest.approx(places)  # sans saut
    assert ex.scroll_progress(ex.questions[-1], now=1.5) == pytest.approx(places[-1] + 0.2)
    ex.update(now=3.0)  # notes défilées : 1 à 60 / min, puis 4 à 120 / min
    beats = [q.beat for q in ex.questions]
    assert beats == list(range(-3, 6))
    assert ex.questions[-1].created_at == pytest.approx(3.0)
    ex.update(now=30.0)
    ex.update(now=40.0)
    config = ex.summary().config
    assert config["scroll_npm"] == 120 and config["scroll_average"] == 118
    assert ExerciseConfig.from_dict(config).scroll_npm == 120  # « Recommencer » garde le tempo


def test_scroll_finishes_the_notes_on_screen():
    ex = make(SCROLL, scroll_npm=60, duration_s=10)
    for i in range(1, 11):
        ex.update(now=float(i))
    left = [q for q in ex.questions if not q.resolved]
    assert not ex.finished and ex.finishing(now=10.0) and left
    count = len(ex.questions)
    assert ex.questions[-1].beat == 9  # la dernière est apparue avant la fin du temps
    ex.update(now=11.0)
    assert len(ex.questions) == count and not ex.finished
    while not ex.finished:
        ex.answer(ex.current.note.letter, now=11.5)
    assert ex.end_reason == "time" and ex.summary().duration_s == 11.5


def test_scroll_ends_when_the_last_note_is_missed():
    ex = make(SCROLL, scroll_npm=60, duration_s=10)
    ex.update(now=60.0)  # appli gelée : la durée s'arrête au passage de la dernière note
    assert ex.finished and ex.questions[-1].beat == 9
    assert ex.summary().duration_s == pytest.approx(9 + 5 * 1.12)


def test_scroll_tempo_untouched_or_out_of_bounds():
    ex = make(SCROLL, scroll_npm=60, duration_s=30)
    assert "scroll_average" not in ex.summary().config
    ex.set_scroll_npm(500, now=0.0)
    assert ex.config.scroll_npm == 120


def test_pause_excludes_time():
    ex = make(TIMED, duration_s=10)
    ex.pause(now=2.0)
    assert ex.answer(0, now=3.0) is None
    ex.resume(now=12.0)
    assert ex.t(now=13.0) == pytest.approx(3.0)
    ex.update(now=15.0)
    assert not ex.finished


# ---------------------------------------------------------------- stockage
def test_storage_roundtrip():
    st = Storage()
    ex = make(COUNT, note_count=4, page_size=4)
    for i in range(4):
        q = ex.current
        if i == 0:
            ex.answer((q.note.letter + 1) % 7, now=0.2)
        ex.answer(q.note.letter, now=1.0 + i)
    st.save_session(ex.summary(), started_at=datetime(2026, 12, 20, 18, 0))
    tot = st.totals()
    assert tot["sessions"] == 1 and tot["answered"] == 4 and tot["correct"] == 3
    series = st.daily_series(days=None)
    assert series[0]["day"] == "2026-12-20" and series[0]["accuracy"] == 0.75
    stats = st.note_stats()
    assert sum(n for _, _, n, _, _ in stats) == 4
    assert average_accuracy(stats) == 0.75 and average_accuracy([]) is None
    st.set("naming", "english")
    assert st.get("naming") == "english" and st.get("missing", 3) == 3
    assert st.best_score(COUNT) == 4
    st.reset()
    assert st.totals()["sessions"] == 0


def test_weak_notes_and_focused_exercise():
    today = date(2026, 12, 20)
    rows = (_rows(TREBLE, 33, 10, 0) + _rows(TREBLE, 30, 10, 0) + _rows(TREBLE, 30, 5, 1)
            + _rows(BASS, 20, 8, 0) + _rows(TREBLE, 32, 20, 1))
    mastery = note_mastery(rows, today)
    assert weakest(mastery) == [(TREBLE, 33), (BASS, 20), (TREBLE, 30)]
    assert weakest(mastery, allowed={(TREBLE, 30), (TREBLE, 32)}) == [(TREBLE, 30)]
    assert weak_group(mastery) == [(TREBLE, 30), (TREBLE, 33)]  # une seule clé, du grave à l'aigu
    assert weak_group(note_mastery(_rows(TREBLE, 32, 20, 1), today)) == []
    # Mi4 (ligne du bas) : pas de voisine sous la portée d'une octave.
    low = Note.parse("E4").step
    assert set(focus_weights([(TREBLE, low)], 1)) == {(TREBLE, low), (TREBLE, low + 1)}
    weights = focus_weights([(TREBLE, 33)], 1)
    assert set(weights) == {(TREBLE, 32), (TREBLE, 33), (TREBLE, 34)}
    assert weights[(TREBLE, 33)] > weights[(TREBLE, 32)]


def test_focus_survives_saving():
    cfg = ExerciseConfig(focus=((TREBLE, 33), (TREBLE, 35)))
    assert ExerciseConfig.from_dict(json.loads(json.dumps(cfg.to_dict()))) == cfg


# ---------------------------------------------------------------- planning
def test_planning_statuses_and_streak():
    plan = PracticePlan(days=[True, False, True, False, True, False, False], goal_minutes=10)
    # semaine du lundi 14/12/2026 ; aujourd'hui mercredi 16/12
    minutes = {"2026-12-07": 12, "2026-12-09": 15, "2026-12-11": 10, "2026-12-14": 11,
               "2026-12-15": 3}
    today = date(2026, 12, 16)
    assert week_statuses(plan, minutes, today) == [DONE, EXTRA, PENDING, REST, PENDING, REST, REST]
    assert streak(plan, minutes, today) == 4
    minutes["2026-12-16"] = 10
    assert streak(plan, minutes, today) == 5
    del minutes["2026-12-09"]
    assert streak(plan, minutes, today) == 3
    assert week_statuses(plan, minutes, date(2026, 12, 18))[4] == PENDING
    assert week_statuses(plan, {"2026-12-07": 12}, date(2026, 12, 18))[0] == P_MISSED
    # Rien n'est manqué avant la première séance.
    assert week_statuses(plan, {}, date(2026, 12, 18)) == [REST] * 4 + [PENDING, REST, REST]
    assert week_statuses(plan, {"2026-12-16": 12}, date(2026, 12, 18))[:3] == [REST, REST, DONE]
    assert compliance(plan, minutes, today, weeks=2) == pytest.approx(4 / 6)


def test_next_reminder():
    plan = PracticePlan(enabled=True, days=[False] * 6 + [True], hour=9, minute=0)
    assert plan.next_reminder(datetime(2026, 12, 21, 10, 0)) == datetime(2026, 12, 27, 9, 0)
    assert plan.days_mask == 64


# ------------------------------------------------------------- packaging
def test_p4a_hook_adds_receiver_once(tmp_path):
    import p4a_hook

    manifest = tmp_path / "src" / "main" / "AndroidManifest.xml"
    manifest.parent.mkdir(parents=True)
    manifest.write_text("<manifest><application></application></manifest>")
    gradle = tmp_path / "build.gradle"
    gradle.write_text("packagingOptions {\n jniLibs {\n useLegacyPackaging = true\n }\n}")

    class Dist:
        dist_dir = str(tmp_path)

    class Toolchain:
        _dist = Dist()

    p4a_hook.after_apk_build(Toolchain())
    p4a_hook.after_apk_build(Toolchain())
    text = manifest.read_text()
    assert text.count("ReminderReceiver") == 1
    assert text.index("ReminderReceiver") < text.index("</application>")
    assert gradle.read_text().count("lib/x86_64/") == 1
    assert (tmp_path / "gradle.properties").read_text().count("jvmargs") == 1


# ---------------------------------------------------------------- écriture
def test_write_any_octave_and_exact():
    from solfege.core.exercise import WRITE

    ex = make(COUNT, note_count=3, page_size=3, task=WRITE)
    q = ex.current
    other_octave = Note(q.note.step + 7)
    assert ex.answer_note(other_octave, now=1.0).kind == "correct"

    ex = make(COUNT, note_count=3, page_size=3, task=WRITE, exact_octave=True)
    q = ex.current
    assert ex.answer_note(Note(q.note.step + 7), now=1.0).kind == "wrong"
    assert ex.current is q and q.first_wrong == q.note.letter
    assert ex.answer_note(q.note, now=2.0).kind == "correct"


def test_accepts_does_not_judge():
    from solfege.core.exercise import WRITE

    ex = make(COUNT, note_count=3, page_size=3, task=WRITE)
    q = ex.current
    assert ex.accepts(q.note) and ex.accepts(Note(q.note.step + 7))
    assert not ex.accepts(Note(q.note.step + 1))
    assert ex.current is q and q.errors == 0 and ex.error_count == 0

    ex = make(COUNT, note_count=3, page_size=3, task=WRITE, exact_octave=True)
    assert ex.accepts(ex.current.note) and not ex.accepts(Note(ex.current.note.step + 7))


def test_write_tempo_wrong_costs_a_life():
    from solfege.core.exercise import WRITE

    ex = make(TEMPO, task=WRITE, max_errors=2, page_size=4)
    q = ex.current
    ex.answer_note(Note(q.note.step + 1), now=0.5)
    assert ex.lives == 1 and q.status == "wrong"


def test_storage_task_column_and_migration(tmp_path):
    import sqlite3
    from solfege.core.exercise import WRITE

    path = tmp_path / "old.db"
    old = sqlite3.connect(path)  # schéma d'avant l'écriture, sans colonne task
    old.executescript(
        "CREATE TABLE answers (id INTEGER PRIMARY KEY, session_id INTEGER, day TEXT, clef TEXT,"
        " step INTEGER, correct INTEGER, response_ms REAL, wrong_given INTEGER);"
        "INSERT INTO answers(session_id, day, clef, step, correct) VALUES (1,'2026-12-01','treble',30,1);"
    )
    old.commit()
    old.close()
    st = Storage(str(path))
    assert st.note_stats(task="read")[0][2] == 1

    ex = make(COUNT, note_count=2, page_size=2, task=WRITE)
    for i in range(2):
        ex.answer_note(ex.current.note, now=1.0 + i)
    st.save_session(ex.summary(), started_at=datetime(2026, 12, 20, 18, 0))
    assert sum(r[2] for r in st.note_stats(task=WRITE)) == 2
    assert sum(r[2] for r in st.note_stats(task="read")) == 1


def test_sound_cache_prefers_bundled(tmp_path):
    from solfege.core.synth import SoundCache

    bundled = tmp_path / "bundled"
    bundled.mkdir()
    (bundled / "note_60.wav").write_bytes(b"RIFF")
    cache = SoundCache(str(tmp_path / "cache"), bundled=str(bundled))
    assert cache.note(60) == str(bundled / "note_60.wav")
    generated = cache.note(61)  # absent du dossier embarqué : généré en secours
    assert generated.startswith(str(tmp_path / "cache")) and (tmp_path / "cache" / "note_61.wav").exists()


def test_bundled_countdown_is_soft():
    import os
    import struct
    import wave

    folder = os.path.join(os.path.dirname(__file__), "..", "assets", "sounds")

    def samples(name):
        with wave.open(os.path.join(folder, name)) as w:
            return struct.unpack(f"<{w.getnframes()}h", w.readframes(w.getnframes()))

    count = samples("countdown.wav")
    peak = max(map(abs, count))
    assert peak < 0.6 * max(map(abs, samples("click_0.wav")))  # plus discret que le métronome
    assert max(map(abs, count[-200:])) < 0.02 * peak  # s'éteint sans coupure


def test_bundled_sounds_cover_all_notes():
    import os
    from solfege.core.notes import CLEFS, note_range

    folder = os.path.join(os.path.dirname(__file__), "..", "assets", "sounds")
    for clef in CLEFS:
        for note in note_range(clef, 3):
            assert os.path.exists(os.path.join(folder, f"note_{note.midi}.wav")), note.label()
