"""Gammes, carnet de travail, révision espacée et séance guidée."""
import os
from datetime import date, datetime, timedelta
from fractions import Fraction

import pytest

from solfege.core import daily, pieces, practice, scales
from solfege.core.engrave import engrave
from solfege.core.exercise import SessionSummary
from solfege.core.library import Library
from solfege.core.musicxml import load
from solfege.core.planning import PracticePlan
from solfege.core.playback import Timeline, build_timeline
from solfege.core.storage import SOLFEGE, Storage

TODAY = date(2026, 12, 22)
EXAMPLE = os.path.join(os.path.dirname(__file__), "..", "assets", "catalogue",
                       "bach-prelude-do-majeur.mxl")


def test_intervals_and_timer():
    assert practice.next_interval(8, practice.HARD) == 1
    assert [practice.next_interval(p, practice.GOOD) for p in (0, 2, 4, 50)] == [2, 4, 8, 60]
    assert practice.next_interval(0, practice.EASY) == 4
    t = practice.PracticeTimer()
    t.start(10)
    t.pause(15)
    assert t.elapsed(100) == 5
    t.start(100)
    assert t.elapsed(102) == 7


@pytest.mark.parametrize("item", scales.ITEMS, ids=lambda i: i.key)
def test_scale_notes_and_fingers(item):
    semitones = {("scale", "major"): [0, 2, 4, 5, 7, 9, 11, 12],
                 ("scale", "minor"): [0, 2, 3, 5, 7, 8, 11, 12],
                 ("arpeggio", "major"): [0, 4, 7, 12],
                 ("arpeggio", "minor"): [0, 3, 7, 12]}[(item.kind, item.mode)]
    all_black = item.kind == "arpeggio" and item.fifths in (6, -6)
    for hand in (scales.RIGHT, scales.LEFT):
        one = item.notes(hand, 1)
        assert [n.note.midi - one[0].note.midi for n in one] == semitones
        for octaves in (1, 2):
            notes = item.notes(hand, octaves)
            assert len(notes) == octaves * (len(semitones) - 1) + 1
            assert all(abs(n.note.alter) <= 1 for n in notes)
            assert all(30 <= n.note.midi <= 89 for n in notes)  # sons embarqués
            for a, b in zip(notes, notes[1:]):
                up, down = (a, b) if hand == scales.RIGHT else (b, a)
                # Vers l'extérieur de la main : doigt suivant, ou passage du pouce.
                assert down.finger > up.finger or down.finger == 1
                assert a.finger != b.finger
            if not all_black:
                assert not any(n.finger == 1 and scales.key_of(n.note)[1] for n in notes)


def test_known_fingerings():
    def fingers(key, hand, octaves=1):
        return "".join(str(n.finger) for n in scales.BY_KEY[key].notes(hand, octaves))
    assert fingers("scale:major:0", "right", 2) == "123123412312345"
    assert fingers("scale:major:0", "left", 2) == "543213214321321"
    assert fingers("scale:major:-1", "right") == "12341234"
    assert fingers("scale:major:5", "left") == "43214321"
    assert fingers("arpeggio:major:0", "left", 2) == "5421421"


def test_keys_and_direction():
    n = scales.BY_KEY["scale:minor:4"].notes("right")[6].note  # si dièse = touche do
    assert scales.key_of(n) == (n.step + 1, 0)
    assert [scales.up_and_down(4, t) for t in range(8)] == [0, 1, 2, 3, 2, 1, 0, 1]


def test_scale_of_the_day():
    log = scales.ScaleLog(Storage())
    first = scales.pick_of_the_day(log.states(), TODAY)
    assert first == scales.ITEMS[0]
    log.add(first.key, "right", 1, 60, practice.GOOD, 60, TODAY)
    assert scales.pick_of_the_day(log.states(), TODAY) == scales.ITEMS[1]
    assert scales.pick_of_the_day(log.states(), TODAY + timedelta(days=2)) == first
    log.add(first.key, "right", 1, 90, practice.HARD, 60, TODAY)
    assert log.best_bpm(first.key) == 60


def test_split_measures():
    assert pieces.split_measures(16, 4) == [(0, 3), (4, 7), (8, 11), (12, 15)]
    assert pieces.split_measures(9, 4) == [(0, 3), (4, 8)]
    assert pieces.split_measures(10, 4) == [(0, 3), (4, 7), (8, 9)]
    assert pieces.split_measures(1, 8) == [(0, 0)]


def test_excerpt_can_be_engraved():
    score = load(EXAMPLE)
    count = score.measure_count
    assert count > 4
    part = pieces.excerpt(score, 2, 4)
    assert part.measure_count == 3
    assert part.parts[0].measures[0].time is not None
    assert part.parts[0].measures[0].number == score.parts[0].measures[2].number
    assert {n.measure for n in part.notes()} <= {0, 1, 2}
    assert engrave(part, 50).systems
    assert score.parts[0].measures[2].notes[0].measure == 2  # l'original est intact
    for i in range(count):
        engrave(pieces.excerpt(score, i, i), 50)


def test_one_hand():
    score = load(EXAMPLE)
    count = score.measure_count
    hands = pieces.hand_measures(score)
    assert set(hands) == {pieces.LEFT, pieces.RIGHT}
    for hand, staff in ((pieces.RIGHT, 1), (pieces.LEFT, 2)):
        assert len(hands[hand]) == count
        part = pieces.excerpt(score, 0, count - 1, hand)
        assert part.parts[0].staves == 1 and {n.staff for n in part.notes()} == {1}
        assert ([n.id for n in part.notes()] == [n.id for n in score.notes() if n.staff == staff])
        assert part.parts[0].measures[0].clefs[1] == score.parts[0].measures[0].clefs[staff]
        for i in range(count):
            one = pieces.excerpt(score, i, i, hand)
            assert (hands[hand][i] == "1") == (one.note_count > 0)
            assert pieces.PassageClock(one).total == score.measure_length(i)
            engrave(one, 50)
    # Une seule portée : pas de travail par main.
    single = pieces.excerpt(score, 0, 3, pieces.LEFT)
    assert pieces.hand_measures(single) == {}


def test_notebook(tmp_path):
    storage = Storage(str(tmp_path / "a.db"))
    lib = Library(storage, str(tmp_path / "scores"))
    sid = lib.import_musicxml(EXAMPLE)
    book = pieces.Notebook(storage)
    L, R, B = pieces.LEFT, pieces.RIGHT, pieces.BOTH
    assert book.next(TODAY) is None
    book.create(sid, 12, 4, 100)
    a, b, c = book.passages(sid)
    assert [t["hand"] for t in book.tracks(sid)] == [B] * 3  # une seule portée
    book.set_hands(sid, {L: "1" * 12, R: "0000" + "1" * 8})  # droite muette au début

    def todo(day=TODAY):
        t = book.next(day)
        return t["id"], t["hand"]

    assert len(book.tracks(sid)) == 9
    assert todo() == (a["id"], L)
    book.record(a["id"], L, 60, practice.GOOD, 120, TODAY)
    assert todo() == (a["id"], B)  # la main droite n'a rien à jouer ici
    book.record(a["id"], B, 100, practice.GOOD, 120, TODAY)
    assert todo() == (b["id"], L)
    left, both = book.track(a["id"], L), book.track(a["id"], B)
    assert (left["status"], both["status"]) == (pieces.LEARNING, pieces.AT_TEMPO)
    assert book.track(b["id"], L)["status"] == pieces.NEW
    rows = {h: [t for t in book.tracks(sid) if t["hand"] == h] for h in (L, R, B)}
    assert pieces.progress(rows[L], 100) == pytest.approx(0.6 / 3)
    assert pieces.progress(rows[B], 100) == pytest.approx(1 / 3)
    assert pieces.progress(rows[R], 100) == 0
    book.record(b["id"], R, 100, practice.GOOD, 60, TODAY)  # le passage muet ne compte pas
    rows = [t for t in book.tracks(sid) if t["hand"] == R]
    assert pieces.progress(rows, 100) == pytest.approx(1 / 2)
    assert not pieces.is_due(left, TODAY + timedelta(days=1))
    assert pieces.is_due(left, TODAY + timedelta(days=2))
    assert todo(TODAY + timedelta(days=2)) == (a["id"], L)
    lib.delete(sid)  # le suivi part avec la partition
    assert book.tracks() == [] and book.pieces() == []
    for table in ("piece_log", "passage_hands"):
        assert storage.db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0


def test_draft_passages(tmp_path):
    """Un morceau pas commencé montre ses passages, et ne commence qu'à la première séance."""
    storage = Storage(str(tmp_path / "a.db"))
    lib = Library(storage, str(tmp_path / "scores"))
    sid = lib.import_musicxml(EXAMPLE)
    score = lib.load(lib.get(sid))
    book = pieces.Notebook(storage)
    draft = pieces.draft_tracks(sid, score)
    assert draft and all(t["id"] < 0 and t["status"] == pieces.NEW for t in draft)
    assert book.pieces() == [] and book.passages() == []
    last = draft[-1]
    for _ in range(2):  # une deuxième séance ne recommence pas le morceau
        pid = book.adopt(last, score)
        book.record(pid, last["hand"], 60, practice.GOOD, 30, TODAY)
    tracks = book.tracks(sid)
    spot = ("first", "last", "hand", "silent")
    assert [[t[k] for k in spot] for t in tracks] == [[t[k] for k in spot] for t in draft]
    assert [t["first"] for t in tracks if t["status"]] == [last["first"]]
    assert book.adopt(tracks[0], score) == tracks[0]["id"]


def test_piece_stats(tmp_path):
    storage = Storage(str(tmp_path / "a.db"))
    sid = Library(storage, str(tmp_path / "scores")).import_musicxml(EXAMPLE)
    book = pieces.Notebook(storage)
    assert book.stats()["sessions"] == 0 and book.stats()["accuracy"] is None
    book.create(sid, 8, 4, 100)
    a, b = (p["id"] for p in book.passages(sid))
    day = [TODAY + timedelta(days=i) for i in range(3)]
    book.record(a, "both", 50, practice.HARD, 60, day[0])
    book.record(b, "both", 60, practice.HARD, 60, day[0], notes=10, good=4)
    book.record(b, "both", 60, practice.HARD, 60, day[1], notes=10, good=6)
    assert [(t["id"], t["hard"]) for t in book.difficult()] == [(b, 2), (a, 1)]
    book.record(a, "both", 100, practice.GOOD, 60, day[2])
    assert [t["id"] for t in book.difficult()] == [b]
    assert book.stats(sid) == {"sessions": 4, "seconds": 240, "last_day": day[2].isoformat(),
                               "accuracy": 0.5, "best_bpm": 100}
    assert book.stats(sid, day[1].isoformat())["accuracy"] == 0.6
    series = book.progress_by_day(sid)
    assert list(series) == [d.isoformat() for d in day]
    assert series[day[0].isoformat()] == pytest.approx(0.55)
    assert series[day[2].isoformat()] == pytest.approx(pieces.progress(book.tracks(sid), 100))
    book.create(sid, 8, 8, 100)  # nouveau découpage : le temps passé reste compté
    assert book.stats(sid)["seconds"] == 240 and book.difficult() == []
    storage.reset()
    assert book.stats()["sessions"] == 0
    book.record(book.passages(sid)[0]["id"], "both", 50, practice.GOOD, 60, TODAY)
    book.remove(sid)
    assert book.stats()["sessions"] == 0


def test_time_by_kind():
    storage = Storage()

    def add(mode, answered=0, correct=0, ms=None, **config):
        storage.save_session(SessionSummary(
            mode=mode, config=config, duration_s=60, answered=answered, correct=correct,
            errors=0, end_reason="count", score=0, avg_response_ms=ms), datetime(2026, 12, 22, 9))

    add("timed", 10, 5, 1000, task="read")
    add("count", 10, 10, 2000, task="read", content="chords")
    add("rhythm", 20, 15, -50, task="rhythm")
    add(practice.SCALE)
    add(practice.PIECE)
    minutes = {k: storage.totals(kind=k)["minutes"] for k in (None, SOLFEGE, *practice.PRACTICE_MODES)}
    assert minutes == {None: 5, SOLFEGE: 3, practice.SCALE: 1, practice.PIECE: 1}
    # Au rythme, l'écart avec le temps n'est pas un temps de réponse.
    assert storage.totals()["avg_ms"] == pytest.approx((5 * 1000 + 10 * 2000) / 15)
    assert storage.daily_series(None, kind=practice.PIECE)[0]["minutes"] == 1
    assert [s["mode"] for s in storage.recent_sessions(kind=practice.PIECE)] == [practice.PIECE]
    assert storage.exercise_stats() == {"read": (10, 0.5), "chords": (10, 1), "rhythm": (20, 0.75)}


def test_status_after_practice():
    assert pieces.next_status(pieces.NEW, 50, 100, practice.EASY) == pieces.LEARNING
    assert pieces.next_status(pieces.LEARNING, 100, 100, practice.HARD) == pieces.LEARNING
    assert pieces.next_status(pieces.LEARNING, 100, 100, practice.GOOD) == pieces.AT_TEMPO
    assert pieces.next_status(pieces.AT_TEMPO, 80, 100, practice.GOOD) == pieces.AT_TEMPO
    assert pieces.next_status(pieces.AT_TEMPO, 100, 100, practice.HARD) == pieces.LEARNING


def test_old_passages_are_migrated(tmp_path):
    path = str(tmp_path / "old.db")
    storage = Storage(path)
    sid = Library(storage, str(tmp_path / "scores")).import_musicxml(EXAMPLE)
    # Tables telles qu'avant le suivi par main.
    storage.db.executescript("""
        DROP TABLE piece_log; DROP TABLE passage_hands; DROP TABLE passage_log;
        DROP TABLE passages; DROP TABLE pieces;
        CREATE TABLE pieces (score_id INTEGER PRIMARY KEY REFERENCES scores(id) ON DELETE CASCADE,
            target_bpm INTEGER NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE passages (id INTEGER PRIMARY KEY,
            score_id INTEGER NOT NULL REFERENCES pieces(score_id) ON DELETE CASCADE,
            first INTEGER NOT NULL, last INTEGER NOT NULL, name TEXT NOT NULL DEFAULT '',
            status INTEGER NOT NULL DEFAULT 0, bpm INTEGER, due TEXT,
            interval_days INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE passage_log (id INTEGER PRIMARY KEY,
            passage_id INTEGER NOT NULL REFERENCES passages(id) ON DELETE CASCADE,
            day TEXT NOT NULL, status INTEGER NOT NULL, bpm INTEGER NOT NULL,
            rating INTEGER NOT NULL, duration_s REAL NOT NULL);""")
    storage.db.execute("INSERT INTO pieces VALUES (?, 90, '2026-12-22')", (sid,))
    storage.db.executemany(
        "INSERT INTO passages VALUES (?, ?, ?, ?, '', ?, ?, ?, ?)",
        [(1, sid, 0, 3, 1, 60, "2026-12-24", 2), (2, sid, 4, 7, 2, 72, "2026-12-25", 3),
         (3, sid, 8, 11, 3, 90, "2026-12-26", 4), (4, sid, 12, 15, 0, None, None, 0)])
    storage.db.execute("INSERT INTO passage_log VALUES (1, 1, '2026-12-22', 1, 60, 1, 30)")
    storage.db.commit()
    storage.close()
    for _ in range(2):  # la seconde ouverture ne change plus rien
        storage = Storage(path)
        book = pieces.Notebook(storage)
        rows = storage.db.execute("SELECT passage_id, hand, status, bpm, due, interval_days "
                                  "FROM passage_hands ORDER BY passage_id, hand")
        assert [tuple(r) for r in rows] == [
            (1, "left", 1, 60, "2026-12-24", 2), (1, "right", 1, 60, "2026-12-24", 2),
            (2, "both", 1, 72, "2026-12-25", 3), (3, "both", 2, 90, "2026-12-26", 4)]
        assert book.stats(sid)["seconds"] == 30  # l'historique suit, sans doublon
        assert len(book.passages(sid)) == 4 and book.piece(sid)["hands"] is None
        storage.close()
    storage = Storage(path)
    book = pieces.Notebook(storage)
    book.add_passage(sid, 16, 19)
    book.record(4, "both", 60, practice.GOOD, 30, TODAY)
    assert book.track(4)["status"] == pieces.LEARNING


def test_daily_session():
    for total in range(5, 95, 5):  # objectifs possibles du planning
        for part, kind in ((daily.SOLFEGE, daily.NOTES), (daily.PIANO, daily.PASSAGE)):
            minutes = daily.split_minutes(total, [kind] * daily.step_count(part, total))
            assert sum(minutes) == total and min(minutes) >= 3


def test_daily_session_lasts_the_planned_time():
    plan = PracticePlan(goal_minutes=10)
    pieces_plan = PracticePlan(goal_minutes=15, since="2026-12-01")
    assert daily.targets(plan, pieces_plan, True) == {daily.SOLFEGE: 10, daily.PIANO: 15}
    # Un seul planning : son objectif couvre le solfège et le piano.
    assert daily.targets(plan, PracticePlan(), True) == {daily.SOLFEGE: 6, daily.PIANO: 4}
    assert daily.targets(plan, PracticePlan(), False) == {daily.SOLFEGE: 10, daily.PIANO: 0}


def test_daily_passages_are_grouped_by_piece_and_hand():
    steps = [(i, {"piece": piece, "hand": hand}) for i, (piece, hand) in enumerate(
        [("Menuet", "left"), ("Menuet", "left"), ("Menuet", "both"), ("Valse", "both")], 2)]
    groups = daily.piece_groups(steps)
    assert [(piece, [(hand, [i for i, _ in rows]) for hand, rows in hands])
            for piece, hands in groups] == [
        ("Menuet", [("left", [2, 3]), ("both", [4])]), ("Valse", [("both", [5])])]
    assert daily.piece_groups([]) == []


def test_metronome_follows_the_time_signature():
    def clicks(time, length, beat):
        clock = pieces.PassageClock(pieces.excerpt(load(EXAMPLE), 0, 1))
        clock.lengths, clock._times = [Fraction(length)] * 2, [time] * 2
        clock.starts = [Fraction(0), Fraction(length)]
        return [float(q) for q, _ in clock.clicks(beat) if q < length]

    assert clicks((3, 4), 3, "half") == [0, 1, 2]  # la blanche n'y tombe pas juste : les temps
    assert clicks((6, 8), 3, "auto") == [0, 1.5]
    assert clicks((6, 8), 3, "quarter") == [0, 1, 2]
    assert clicks((6, 8), 3, "eighth") == [0, 0.5, 1, 1.5, 2, 2.5]
    assert clicks((2, 2), 4, "auto") == [0, 2]


def test_passage_clock():
    score = load(EXAMPLE)
    clock = pieces.PassageClock(pieces.excerpt(score, 4, 7))
    assert clock.total == 16
    assert [(float(q), a) for q, a in clock.clicks()[:2]] == [
        (0, True), (1, False)]
    assert len(clock.clicks()) == 16
    assert clock.clicks("quarter") == clock.clicks()
    assert clock.clicks("off") == []
    assert [float(q) for q, _ in clock.clicks("half")[:3]] == [0, 2, 4]
    assert clock.clicks("eighth")[:2] == [(0, True), (Fraction(1, 2), False)]
    assert sum(accent for _q, accent in clock.clicks("eighth")) == 4
    assert clock.locate(5.5) == (1, 1.5)
    assert pieces._beat((6, 8)) == Fraction(3, 2)
    assert pieces._beat((2, 2)) == 2 and pieces._beat((3, 8)) == Fraction(1, 2)


def test_a_passage_is_heard_without_its_repeats():
    score = load(EXAMPLE)
    score.parts[0].measures[1].repeat_backward = True
    part = pieces.excerpt(score, 0, 2)
    assert build_timeline(part).order == [0, 1, 0, 1, 2]
    assert build_timeline(pieces.played_once(part)).order == [0, 1, 2]
    assert part.parts[0].measures[1].repeat_backward  # toujours dessinée
