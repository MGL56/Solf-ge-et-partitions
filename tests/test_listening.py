"""Notes jouées comparées à la partition."""
import os

import pytest

from solfege.core import listening, pieces
from solfege.core.listening import EARLY, GOOD, LATE, MISSED, PlayJudge
from solfege.core.musicxml import load
from solfege.core.playback import measure_order

XML = """<score-partwise><part-list><score-part id="P1"><part-name/></score-part></part-list>
<part id="P1"><measure number="1"><attributes><divisions>2</divisions>
<time><beats>4</beats><beat-type>4</beat-type></time></attributes>{}</measure></part>
</score-partwise>"""


def note(step, duration=2, extra="", chord=False, octave=4):
    return (f"<note>{'<chord/>' if chord else ''}<pitch><step>{step}</step><octave>{octave}"
            f"</octave></pitch><duration>{duration}</duration>{extra}</note>")


@pytest.fixture
def judge(tmp_path):
    def make(*notes):
        path = os.path.join(tmp_path, "s.musicxml")
        with open(path, "w") as f:
            f.write(XML.format("".join(notes)))
        score = load(path)
        return PlayJudge(score, pieces.PassageClock(score).starts)
    return make


def results(j):
    return [n.result for n in j.notes]


def test_right_notes_in_rhythm(judge):
    j = judge(note("C"), note("E", chord=True), note("D"), note("C"))
    for q, midi in ((0.05, 60), (-0.05, 64), (1.1, 62), (2.0, 60)):
        j.hear(q, midi, 60)
    assert results(j) == [GOOD] * 4 and j.extra == 0
    assert set(j.marks().values()) == {True}
    assert j.summary() == "4 / 4 notes justes"


def test_mistakes(judge):
    j = judge(note("C"), note("D"), note("E"), note("F"))
    j.hear(0.3, 60, 60)  # en retard
    j.hear(0.7, 62, 60)  # en avance
    j.hear(2.0, 61, 60)  # fausse note
    j.hear(3.0, 65, 60)
    j.advance(2.6, 60, lag=0.2)
    assert results(j)[2] is None  # peut encore être signalée
    j.advance(2.8, 60, lag=0.2)
    assert results(j) == [LATE, EARLY, MISSED, GOOD] and j.extra == 1
    assert list(j.marks().values()) == [False, False, False, True]
    assert j.summary() == ("1 / 4 note juste · 1 en avance · 1 en retard · 1 non entendue · "
                           "1 en trop")


def test_tolerance_is_in_seconds(judge):
    j = judge(note("C"), note("D"))
    j.hear(0.25, 60, 120)  # 125 ms
    j.hear(1.4, 62, 120)  # 200 ms
    assert results(j) == [GOOD, LATE]


def test_ties_and_repeated_notes(judge):
    j = judge(note("C", extra='<tie type="start"/>'), note("C", extra='<tie type="stop"/>'),
              note("C"), note("C"))
    assert [n.q for n in j.notes] == [0, 2, 3] and len(j.notes[0].ids) == 2
    for q in (0, 2, 3):
        j.hear(q, 60, 60)
    assert results(j) == [GOOD] * 3


def test_wanted_notes(judge):
    j = judge(note("C"), note("D"), note("E"), note("F"))
    assert j.wanted(-2, 60) == []
    assert j.wanted(1, 60) == [62]
    assert j.wanted(1.5, 60, lag=0.3) == [62, 64]


def test_delay_is_learned(judge):
    j = judge(*[note("C", 1) for _ in range(8)])
    for i in range(7):
        j.hear(i / 2 + 0.1, 60, 60, delay=0.05)
    assert j.next_delay(0.05) == 0.05  # trop peu de notes
    j.hear(3.6, 60, 60, delay=0.05)
    assert j.next_delay(0.05) == pytest.approx(0.075)
    assert results(j) == [GOOD] * 8


def test_whole_example_played_perfectly():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    score = load(os.path.join(root, "tests", "fixtures", "sample_piano.musicxml"))
    clock = pieces.PassageClock(score)
    j = PlayJudge(score, clock.starts)
    assert j.notes
    for n in j.notes:
        j.hear(n.q, n.midi, 90)
    j.advance(float(clock.total) + 5, 90)
    assert j.count(GOOD) == len(j.notes) and j.extra == 0
    assert listening.match_window(1.0) > listening.rhythm_tolerance(1.0)


def test_whole_piece_with_repeats(tmp_path):
    """Morceau joué en entier : les reprises sont dans l'horloge et dans les notes attendues."""
    path = os.path.join(tmp_path, "r.musicxml")
    repeat = '<barline location="right"><repeat direction="backward"/></barline>'
    with open(path, "w") as f:
        f.write(XML.format(note("C", 8) + repeat + '</measure><measure number="2">' + note("D", 8)))
    score = load(path)
    clock = pieces.PassageClock(score, measure_order(score))
    assert clock.order == [0, 0, 1] and clock.total == 12
    assert [clock.locate(q)[0] for q in (0, 5, 9)] == [0, 0, 1]
    assert sum(accent for _q, accent in clock.clicks()) == 3
    j = PlayJudge(score, clock.starts, clock.order)
    first, second = (n.id for n in score.notes())
    assert [n.q for n in j.notes] == [0, 4, 8]
    j.hear(0, 60, 60)
    j.advance(3, 60)
    assert j.marks() == {first: True}
    j.advance(7, 60)  # reprise pas jouée : la même tête passe au rouge
    assert j.marks() == {first: False}
    j.hear(8, 62, 60)
    assert j.marks() == {first: False, second: True}
    assert results(j) == [GOOD, MISSED, GOOD]


def test_start_from_where_the_bar_was_moved():
    """Barre déplacée : rien n'est attendu avant elle, et une note d'avant n'est pas en trop."""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    score = load(os.path.join(root, "tests", "fixtures", "sample_piano.musicxml"))
    clock = pieces.PassageClock(score)
    first = float(clock.starts[1])
    whole = PlayJudge(score, clock.starts)
    j = PlayJudge(score, clock.starts, clock.order, first)
    assert [n.q for n in j.notes] == [n.q for n in whole.notes if n.q >= first]
    assert 0 < len(j.notes) < len(whole.notes)
    before = [n for n in whole.notes if n.q < first][-1]
    j.hear(before.q, before.midi, 90)
    assert j.extra == 0
    j.advance(first, 90)
    assert j.count(MISSED) == 0
