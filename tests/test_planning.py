"""Planning des morceaux, à côté de celui du solfège."""
from datetime import date, datetime, timedelta

import pytest

from solfege.core.exercise import SessionSummary
from solfege.core.pieces import LEFT, RIGHT, Notebook, passages_per_session, programme
from solfege.core.planning import (
    DONE, EXTRA, MISSED, PARTIAL, PENDING, REST, PracticePlan, compliance, merge_statuses, next_days,
    solfege_minutes, week_statuses,
)
from solfege.core.practice import GOOD, PIECE
from solfege.core.storage import Storage

MONDAY = date(2026, 12, 14)
THURSDAY = MONDAY + timedelta(days=3)


def _plan(**kw):
    return PracticePlan(days=[True] * 5 + [False] * 2, goal_minutes=10, **kw)


def test_plan_starts_the_day_it_is_created():
    plan = _plan(since="2026-12-15")
    assert week_statuses(plan, {}, THURSDAY) == [REST, MISSED, MISSED, PENDING, PENDING, REST, REST]
    assert compliance(plan, {"2026-12-16": 12}, THURSDAY) == 0.5
    assert PracticePlan.from_dict(plan.to_dict()) == plan


def test_old_plan_without_since_still_loads():
    assert PracticePlan.from_dict({"goal_minutes": 20}).since == ""


def test_piece_time_leaves_solfege_only_from_creation():
    total = {"2026-12-14": 15, "2026-12-15": 15, "2026-12-16": 8}
    pieces = {"2026-12-14": 5, "2026-12-15": 5, "2026-12-16": 8}
    assert solfege_minutes(total, pieces, "") == total
    assert solfege_minutes(total, pieces, "2026-12-15") == {"2026-12-14": 15, "2026-12-15": 10}


def test_merged_statuses():
    for a, b, both in ((DONE, REST, DONE), (REST, MISSED, MISSED), (DONE, PENDING, PENDING),
                       (DONE, MISSED, PARTIAL), (MISSED, MISSED, MISSED), (EXTRA, DONE, DONE),
                       (PARTIAL, PENDING, PARTIAL)):
        assert merge_statuses(a, b) == merge_statuses(b, a) == both


def test_next_days_skip_today_once_done():
    plan = _plan()
    friday, monday = THURSDAY + timedelta(days=1), MONDAY + timedelta(days=7)
    assert next_days(plan, {}, THURSDAY, 3) == [THURSDAY, friday, monday]
    assert next_days(plan, {THURSDAY.isoformat(): 10}, THURSDAY, 2) == [friday, monday]
    assert next_days(PracticePlan(days=[False] * 7), {}, THURSDAY, 3) == []


def test_minutes_by_kind():
    st = Storage()
    for mode, seconds in ((PIECE, 300), ("timed", 120)):
        st.save_session(SessionSummary(
            mode=mode, config={"task": mode, "mode": mode}, duration_s=seconds, answered=0, correct=0,
            errors=0, end_reason="count", score=0, avg_response_ms=None), datetime(2026, 12, 17, 19))
    assert st.minutes_by_day() == {"2026-12-17": 7}
    assert st.minutes_by_day(PIECE) == {"2026-12-17": 5}


@pytest.fixture
def book():
    st = Storage()
    with st.db:
        st.db.execute("INSERT INTO scores(id, title, status, created_at) "
                      "VALUES (1, 'Menuet', 'ready', '2026-12-01')")
    book = Notebook(st)
    book.create(1, 8, 4, 100)
    book.set_hands(1, {RIGHT: "1" * 8, LEFT: "1" * 8})
    return book


def test_programme_follows_the_suggested_passage(book):
    first = book.passages(1)[0]["id"]
    days = [THURSDAY, THURSDAY + timedelta(days=2)]
    rows = programme(book.tracks(), days, 2)
    assert [d for d, _ in rows] == days
    assert [(t["id"], t["hand"]) for t in rows[0][1]] == [(first, LEFT), (first, RIGHT)]
    # Deux jours après une réussite, les mêmes passages sont à revoir.
    assert [(t["id"], t["hand"]) for t in rows[1][1]] == [(first, LEFT), (first, RIGHT)]
    assert book.next(THURSDAY)["hand"] == LEFT  # rien n'est enregistré


def test_programme_adds_nothing_when_all_is_known(book):
    for t in book.tracks():
        book.record(t["id"], t["hand"], 100, GOOD, 60, THURSDAY)
    rows = programme(book.tracks(), [THURSDAY + timedelta(days=1)], 3)
    assert len(rows[0][1]) == 1  # une révision anticipée plutôt qu'une séance vide


def test_programme_without_piece():
    assert programme([], [THURSDAY], 2) == [(THURSDAY, [])]


def test_passages_per_session():
    assert [passages_per_session(m) for m in (5, 10, 15, 20, 30)] == [1, 1, 2, 3, 4]
