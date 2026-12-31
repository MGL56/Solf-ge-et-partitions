"""Pédale à l'écoute : écrite dans la partition, sinon devinée."""
from pathlib import Path

import pytest

from solfege.core import musicxml, pedal, playback
from solfege.core.phone_sound import PhoneSounds, _notes

CATALOGUE = Path(__file__).resolve().parent.parent / "assets" / "catalogue"


def _note(step, octave, duration=1, extra="", alter=0):
    return (f"<note><pitch><step>{step}</step><alter>{alter}</alter><octave>{octave}</octave></pitch>"
            f"<duration>{duration}</duration>{extra}</note>")


def _mark(kind):
    return f'<direction><direction-type><pedal type="{kind}"/></direction-type></direction>'


def _score(*measures, beats=4):
    """Mesures à la noire, 60 noires par minute."""
    head = (f"<attributes><divisions>1</divisions><time><beats>{beats}</beats>"
            '<beat-type>4</beat-type></time></attributes><sound tempo="60"/>')
    body = "".join(f'<measure number="{i + 1}">{head if i == 0 else ""}{m}</measure>'
                   for i, m in enumerate(measures))
    return musicxml.parse(
        ('<score-partwise><part-list><score-part id="P1"><part-name/></score-part></part-list>'
         f'<part id="P1">{body}</part></score-partwise>').encode())


def _rings(score, on=True):
    return [e.ring for e in playback.build_timeline(score, on).events]


ARPEGGIO = _note("C", 3) + _note("E", 3) + _note("G", 3) + _note("E", 4)


def test_written_pedal_is_followed():
    score = _score(_mark("start") + _note("C", 3) + _note("D", 3) + _mark("stop")
                   + _note("E", 3) + _note("F", 3))
    assert pedal.is_written(score)
    # Ré finit quand la pédale remonte : rien à prolonger. Mi et Fa sont joués sans pédale.
    assert _rings(score) == [2.0, None, None, None]


def test_pedal_change_lets_go_of_the_previous_notes():
    score = _score(_mark("start") + _note("C", 3) + _note("E", 3) + _mark("change")
                   + _note("D", 3) + _note("F", 3) + _mark("stop"))
    assert _rings(score) == [2.0, None, 4.0, None]


def test_pedal_that_only_the_playback_shows():
    down, up = ('<direction><direction-type><words/></direction-type>'
                f'<sound damper-pedal="{v}"/></direction>' for v in ("yes", "no"))
    score = _score(down + _note("C", 3) + _note("E", 3) + up + _note("G", 3, 2))
    assert _rings(score) == [2.0, None, None]


def test_after_the_last_written_pedal_it_is_guessed():
    score = _score(_mark("start") + ARPEGGIO, ARPEGGIO)
    assert _rings(score)[:2] == [4.0, 4.0] and _rings(score)[4:6] == [8.0, 8.0]


def test_written_pedal_does_not_ring_through_a_repeat():
    back = '<barline location="right"><repeat direction="backward"/></barline>'
    score = _score(_mark("start") + ARPEGGIO + back,
                   _note("D", 3, 3) + _mark("stop") + _note("D", 3))
    order = playback.measure_order(score)
    assert order == [0, 0, 1]
    assert pedal.spans(score, order, [0, 4, 8]) == [(0, 4), (4, 11)]


def test_guess_holds_one_chord_and_changes_with_the_harmony():
    other = _note("F", 2) + _note("A", 2) + _note("G", 3) + _note("B", 3)
    score = _score(ARPEGGIO, other)
    assert not pedal.is_written(score)
    assert pedal.spans(score, [0, 1], [0, 4]) == [(0, 4), (4, 6), (6, 8)]


def test_guess_avoids_scales_silences_and_staccato():
    scale = "".join(_note(s, 3) for s in "CDEF")
    dot = "<notations><articulations><staccato/></articulations></notations>"
    rest = "<note><rest/><duration>4</duration></note>"
    # Chaque note de la gamme a au plus sa propre pédale ou celle d'un même accord.
    score = _score(scale, rest, _note("C", 3, 1, dot) + _note("E", 3, 3, dot))
    guessed = pedal.spans(score, [0, 1, 2], [0, 4, 8])
    assert not any(a < 1 < b or a < 2 < b or a < 3 < b for a, b in guessed)
    assert all(b <= 4 or a >= 9 for a, b in guessed)


def test_a_string_struck_again_stops_ringing():
    score = _score(_note("C", 3) + _note("E", 3) + _note("C", 3) + _note("E", 3))
    assert _rings(score) == [2.0, 3.0, 4.0, None]


@pytest.mark.parametrize("choice, written, on", [
    (pedal.AUTO, True, True), (pedal.AUTO, False, False),
    (pedal.ON, False, True), (pedal.OFF, True, False)])
def test_choice_of_a_piece(choice, written, on):
    score = _score((_mark("start") if written else "") + ARPEGGIO)
    assert pedal.is_on(choice, score) is on


def test_only_the_sound_changes(tmp_path):
    score = musicxml.load(str(CATALOGUE / "bach-prelude-do-majeur.mxl"))
    dry, wet = playback.build_timeline(score), playback.build_timeline(score, True)
    assert [(e.start, e.end) for e in dry.events] == [(e.start, e.end) for e in wet.events]
    assert dry.duration == wet.duration and not any(e.ring for e in dry.events)
    assert all(e.ring is None or e.ring >= e.end for e in wet.events)
    longer = [b[2] - a[2] for a, b in zip(_notes(dry, 1.0), _notes(wet, 1.0))]
    assert min(longer) >= 0 and sum(d > 0 for d in longer) > len(longer) / 2
    sounds = PhoneSounds(str(tmp_path), "")
    assert sounds.path(1, (0, 5), 60) != sounds.path(1, (0, 5), 60, True)
