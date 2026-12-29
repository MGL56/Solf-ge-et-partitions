"""Nuances, soufflets et accents : lecture, volume, gravure, et recherche sur l'image."""
import pytest

from solfege.core import engrave, hairpins, musicxml, playback
from solfege.core.dynamics import LEVELS, START, SUDDEN_GAIN, spans, volumes
from solfege.core.pieces import LEFT, excerpt


def _note(step="C", octave=4, staff=1, extra=""):
    return (f"<note><pitch><step>{step}</step><octave>{octave}</octave></pitch>"
            f"<duration>1</duration><voice>{staff}</voice><type>quarter</type>"
            f"<staff>{staff}</staff>{extra}</note>")


def _mark(inner, staff=1, offset=0):
    return (f"<direction><direction-type>{inner}</direction-type><offset>{offset}</offset>"
            f"<staff>{staff}</staff></direction>")


def _dyn(name, **kw):
    return _mark(f"<dynamics><{name}/></dynamics>", **kw)


def _wedge(kind, **kw):
    return _mark(f'<wedge type="{kind}"/>', **kw)


def _xml(*measures):
    head = ("<attributes><divisions>1</divisions><time><beats>4</beats><beat-type>4</beat-type>"
            "</time><staves>2</staves><clef number=\"1\"><sign>G</sign><line>2</line></clef>"
            "<clef number=\"2\"><sign>F</sign><line>4</line></clef></attributes>")
    body = "".join(f'<measure number="{i + 1}">{head if i == 0 else ""}{m}</measure>'
                   for i, m in enumerate(measures))
    return ('<score-partwise><part-list><score-part id="P1"><part-name/></score-part></part-list>'
            f'<part id="P1">{body}</part></score-partwise>')


def _score(*measures):
    return musicxml.parse(_xml(*measures).encode())


FOUR = _note() * 4
LOW = "<backup><duration>4</duration></backup>" + _note("C", 3, 2) * 4
ACCENT = "<notations><articulations><accent/></articulations></notations>"


def _volumes(score):
    """Volume de chaque note, dans l'ordre du fichier."""
    found = volumes(score)
    return [found.get(n.id, 1.0) for n in score.notes()]


# ----------------------------------------------------------------- volume
def test_score_without_marks_sounds_as_before():
    assert volumes(_score(FOUR + LOW)) == {}


def test_letters_apply_to_both_hands_until_the_next_one():
    score = _score(FOUR + LOW, _dyn("pp") + FOUR + LOW, FOUR + LOW)
    assert _volumes(score) == [START] * 8 + [LEVELS["pp"]] * 16


def test_each_hand_keeps_its_own_letter():
    score = _score(_dyn("p") + _dyn("f", staff=2) + FOUR + LOW)
    assert _volumes(score) == [LEVELS["p"]] * 4 + [LEVELS["f"]] * 4


def test_hairpin_goes_to_the_next_letter():
    score = _score(_dyn("p") + _wedge("crescendo") + _wedge("stop", offset=4) + FOUR,
                   _dyn("f") + FOUR)
    got = _volumes(score)
    assert got[0] == LEVELS["p"] and got[4:] == [LEVELS["f"]] * 4
    assert got[:5] == sorted(set(got[:5]))  # monte à chaque note


def test_hairpin_without_letter_moves_one_step():
    score = _score(_dyn("mf") + _wedge("diminuendo") + _wedge("stop", offset=2) + FOUR)
    got = _volumes(score)
    assert got[0] == LEVELS["mf"] > got[1] > got[2] == got[3] == LEVELS["mp"]


def test_accents_and_sforzando_touch_one_chord():
    chord = _note("E").replace("<note>", "<note><chord/>")
    score = _score(_note(extra=ACCENT) + chord + _note() * 3)
    assert _volumes(score) == [1.25, 1.25, 1.0, 1.0, 1.0]
    score = _score(_dyn("p") + _dyn("sfz", offset=1) + FOUR)
    assert _volumes(score) == [0.5, 0.5 * SUDDEN_GAIN, 0.5, 0.5]


def test_repeat_starts_again_at_the_written_level():
    end = '<barline location="right"><repeat direction="backward"/></barline>'
    score = _score(_dyn("p") + FOUR, _dyn("f") + FOUR + end)
    events = playback.build_timeline(score).events
    assert [e.volume for e in events[::4]] == [0.5, 1.0, 0.5, 1.0]


def test_unfinished_hairpin_is_ignored():
    score = _score(_dyn("p") + _wedge("crescendo") + FOUR, _wedge("stop", staff=2) + FOUR)
    assert spans(score.parts[0]) == []
    assert _volumes(score) == [0.5] * 8


def test_one_hand_keeps_the_marks_between_the_staves():
    part = excerpt(_score(_dyn("p") + _wedge("crescendo") + _wedge("stop", offset=4) + FOUR + LOW),
                   0, 0, LEFT).parts[0]
    assert part.measures[0].dynamics == [(0, 1, "p")]
    assert len(spans(part)) == 1


# ---------------------------------------------------------------- gravure
def _signs(score, width=60):
    page = engrave.engrave(score, width)
    return page, [(s, g) for s in page.systems for g in s.items if isinstance(g, engrave.Glyph)]


def test_marks_are_drawn_between_the_staves():
    page, signs = _signs(_score(_dyn("ff") + _note(extra=ACCENT) + _note() * 3 + LOW))
    system, letters = next((s, g) for s, g in signs if g.char == engrave.DYNAMIC["ff"])
    upper, lower = (r.y for r in system.staves)
    assert upper < letters.y - 1 and letters.y < lower - 4
    assert sum(g.char == engrave.ARTICULATIONS["accent"][1] for _s, g in signs) == 1


def test_hairpin_is_cut_between_lines():
    measures = [FOUR + LOW] * 8
    measures[0] = _wedge("crescendo") + measures[0]
    measures[7] = _wedge("stop") + measures[7]
    page = engrave.engrave(_score(*measures), 40)
    plain = engrave.engrave(_score(*[FOUR + LOW] * 8), 40)
    assert len(page.systems) == len(plain.systems) > 1
    for system, without in zip(page.systems, plain.systems):
        strips = [sum(isinstance(i, engrave.Strip) for i in s.items) for s in (system, without)]
        has_part = system.measures[0][0] < 7
        assert strips[0] - strips[1] == (2 if has_part else 0)


# ------------------------------------------------------- recherche sur l'image
UNIT = 16
TOP = 100  # première ligne de la portée du haut
LINES = [TOP + UNIT * i for i in range(5)] + [TOP + 144 + UNIT * i for i in range(5)]
MIDDLE = TOP + 104


@pytest.fixture
def page():
    np, cv2 = pytest.importorskip("numpy"), pytest.importorskip("cv2")
    image = np.full((420, 1300), 235, np.uint8)
    for y in LINES:
        cv2.line(image, (50, y), (1250, y), 30, 2)
    for x in (50, 650, 1250):
        cv2.line(image, (x, LINES[0]), (x, LINES[-1]), 30, 2)
    return image


def _draw(image, x0, x1, start, end, y=MIDDLE):
    import cv2

    for side in (-1, 1):
        cv2.line(image, (x0, y + side * start), (x1, y + side * end), 30, 2, cv2.LINE_AA)


def _find(image):
    return hairpins.find(image, [([50, 1250], [[y, y] for y in LINES])])


def test_hairpins_are_found_even_across_a_barline(page):
    _draw(page, 500, 800, 0, 10)
    _draw(page, 900, 1100, 10, 0)
    found = _find(page)
    assert [(h.kind, h.staff) for h in found] == [("crescendo", 0), ("diminuendo", 0)]
    assert [h.left for h in found] == pytest.approx([500, 900], abs=10)
    assert [h.right for h in found] == pytest.approx([800, 1100], abs=10)


def test_crescendo_joined_to_a_diminuendo(page):
    _draw(page, 200, 398, 0, 10)
    _draw(page, 402, 600, 10, 0)
    assert [h.kind for h in _find(page)] == ["crescendo", "diminuendo"]


def test_other_lines_are_not_hairpins(page):
    import cv2

    _draw(page, 200, 400, 8, 8)  # traits parallèles
    _draw(page, 450, 474, 7, 0)  # accent
    cv2.ellipse(page, (900, MIDDLE + 10), (150, 30), 0, 180, 360, 30, 2, cv2.LINE_AA)  # liaison
    cv2.ellipse(page, (900, MIDDLE + 14), (150, 20), 0, 180, 360, 30, 2, cv2.LINE_AA)
    assert _find(page) == []


# ----------------------------------------------------------- ajout au fichier
def _placed(*measures):
    """Mesures de quatre noires avec, comme dans les fichiers de homr, la place des notes."""
    out = []
    for xs in measures:
        out.append("".join(_note(extra=f"<!-- imgpos: {x}, 130 -->") for x in xs))
    return _xml(*out)


def _write(tmp_path, xml, *found, systems=1):
    path = str(tmp_path / "page.musicxml")
    with open(path, "w", encoding="utf-8") as f:
        f.write(xml)
    page = hairpins.Page.__new__(hairpins.Page)
    page.parts, page.hairpins = 1, [(0, h) for h in found]
    page.middles = [[(0, 130 + 400 * k), (1200, 130 + 400 * k)] for k in range(systems)]
    assert page.write(path) == len(found) - (systems - 1)
    return spans(musicxml.load(path).parts[0])


def _pin(kind, left, right, system=0):
    return hairpins.Hairpin(kind, system, left, right, 200, 0, UNIT)


def test_hairpin_is_attached_to_the_notes_above_it(tmp_path):
    xml = _placed((100, 200, 300, 400), (500, 600, 700, 800))
    # La deuxième commence après une nuance écrite sous la note, et finit avant la barre.
    got = _write(tmp_path, xml, _pin("crescendo", 195, 395), _pin("diminuendo", 540, 870))
    assert [(s.kind, s.start, s.end) for s in got] == [
        ("crescendo", (0, 1), (0, 3)), ("diminuendo", (1, 0), (1, 4))]


def test_wrong_positions_are_smoothed(tmp_path):
    xml = _placed((100, 310, 290, 400), (500, 600, 700, 800))  # deux notes échangées
    (span,) = _write(tmp_path, xml, _pin("crescendo", 95, 495))
    assert (span.start, span.end) == ((0, 0), (0, 4))


def test_hairpin_continued_on_the_next_line_is_one(tmp_path):
    xml = _placed((100, 200, 300, 400), (100, 200, 300, 400))
    first, second = xml.split('<measure number="2">')
    xml = first + '<measure number="2">' + second.replace(", 130 -->", ", 530 -->")
    (span,) = _write(tmp_path, xml, _pin("crescendo", 295, 480), _pin("crescendo", 95, 200, 1),
                     systems=2)
    assert (span.start, span.end) == ((0, 2), (1, 1))
