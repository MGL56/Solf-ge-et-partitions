"""Planning des morceaux, à côté de celui du solfège."""
from datetime import date, datetime, timedelta

from solfege.core.exercise import SessionSummary
from solfege.core.planning import (
    DONE, EXTRA, MISSED, PARTIAL, PENDING, REST, PracticePlan, compliance,
    solfege_minutes, week_halves, week_statuses,
)
from solfege.core.practice import PIECE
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


def test_week_halves_with_piece_plan():
    """Chaque moitié suit son planning ; avant sa création, le temps n'est compté qu'une fois."""
    pieces = PracticePlan(days=[True] * 7, goal_minutes=10, since="2026-12-15")
    total = {"2026-12-14": 12, "2026-12-15": 20, "2026-12-16": 12}
    played = {"2026-12-14": 12, "2026-12-15": 5, "2026-12-16": 12}
    assert week_halves(_plan(), pieces, total, played, THURSDAY) == [
        (REST, DONE), (DONE, PARTIAL), (MISSED, DONE), (PENDING, PENDING), (PENDING, PENDING),
        (REST, PENDING), (REST, PENDING)]


def test_week_halves_without_piece_plan():
    """Objectif commun : l'état du jour va à ce qui a été travaillé, au solfège sinon."""
    total = {"2026-12-14": 12, "2026-12-15": 12, "2026-12-16": 4}
    played = {"2026-12-14": 12, "2026-12-15": 6}
    assert week_halves(_plan(), PracticePlan(), total, played, THURSDAY) == [
        (REST, DONE), (DONE, DONE), (PARTIAL, REST), (PENDING, REST), (PENDING, REST),
        (REST, REST), (REST, REST)]


def test_minutes_by_kind():
    st = Storage()
    for mode, seconds in ((PIECE, 300), ("timed", 120)):
        st.save_session(SessionSummary(
            mode=mode, config={"task": mode, "mode": mode}, duration_s=seconds, answered=0, correct=0,
            errors=0, end_reason="count", score=0, avg_response_ms=None), datetime(2026, 12, 17, 19))
    assert st.minutes_by_day() == {"2026-12-17": 7}
    assert st.minutes_by_day(PIECE) == {"2026-12-17": 5}
