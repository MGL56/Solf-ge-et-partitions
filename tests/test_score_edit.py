"""Correction d'une partition : notes, accords, liaisons, ligatures, enregistrement."""
import os

import pytest

from solfege.core import musicxml
from solfege.core.engrave import engrave
from solfege.core.library import READY, Library
from solfege.core.score_edit import ScoreEditor
from solfege.core.storage import Storage

ROOT = os.path.join(os.path.dirname(__file__), "..")
FIXTURE = os.path.join(ROOT, "tests", "fixtures", "sample_piano.musicxml")
EXAMPLE = os.path.join(ROOT, "assets", "catalogue", "bach-prelude-do-majeur.mxl")


@pytest.fixture
def ed():
    with open(FIXTURE, "rb") as f:
        return ScoreEditor(f.read())


def notes(ed, measure):
    return ed.score.parts[0].measures[measure].notes


def reload(ed):
    return musicxml.parse(ed.to_mxl())


def test_move_follows_key_and_survives_reload(ed):
    e5 = notes(ed, 1)[0]
    picked = ed.move(e5.id, 1)  # mi → fa : dièse à l'armure (sol majeur)
    assert ed.note(picked).midi == 78
    assert reload(ed).parts[0].measures[1].notes[0].midi == 78
    assert ed.undo() and notes(ed, 1)[0].midi == 76 and not ed.can_undo


def test_move_skips_step_taken_in_chord(ed):
    a4, c5 = notes(ed, 0)[3:5]
    first = ed.move(a4.id, 1)
    assert ed.note(first).step == a4.step + 1
    second = ed.move(first, 1)  # do5 est déjà dans l'accord
    assert ed.note(second).step == c5.step + 1


def test_alteration_applies_to_rest_of_measure():
    def n(extra=""):
        return (f'<note><pitch><step>F</step><octave>4</octave></pitch><duration>1</duration>'
                f'<voice>1</voice><type>quarter</type>{extra}</note>')
    data = ('<score-partwise><part-list><score-part id="P1"/></part-list><part id="P1">'
            '<measure number="1"><attributes><divisions>1</divisions></attributes>'
            + n() + n() + n("<accidental>natural</accidental>") + n()
            + '</measure></part></score-partwise>').encode()
    ed = ScoreEditor(data)
    ed.set_alter(1, 1)
    assert [x.alter for x in notes(ed, 0)] == [1, 1, 0, 0]
    assert ed.set_alter(1, 1) is None  # déjà dièse : rien à annuler en plus
    ed.undo()
    assert [x.alter for x in notes(ed, 0)] == [0, 0, 0, 0]


def test_tied_notes_move_together():
    def n(kind):
        return (f'<note><pitch><step>G</step><octave>4</octave></pitch><duration>4</duration>'
                f'<tie type="{kind}"/><voice>1</voice><type>whole</type>'
                f'<notations><tied type="{kind}"/></notations></note>')
    data = ('<score-partwise><part-list><score-part id="P1"/></part-list><part id="P1">'
            '<measure number="1"><attributes><divisions>1</divisions></attributes>' + n("start")
            + '</measure><measure number="2">' + n("stop")
            + '</measure></part></score-partwise>').encode()
    ed = ScoreEditor(data)
    ed.move(2, 1)
    assert [notes(ed, i)[0].midi for i in (0, 1)] == [69, 69]
    ed.undo()
    assert [notes(ed, i)[0].midi for i in (0, 1)] == [67, 67]
    ed.delete(1)
    assert notes(ed, 0)[0].rest and not notes(ed, 1)[0].tie_stop


def test_delete_single_note_leaves_rest_and_closes_beam(ed):
    e5 = notes(ed, 1)[0]
    ed.delete(e5.id)
    rest, fs5, g5 = notes(ed, 1)[:3]
    assert rest.rest and rest.duration == e5.duration and rest.tuplet == "start"
    assert fs5.beams == {1: "begin"} and g5.beams == {1: "end"}
    assert ed.score.parts[0].measures[1].length == 3
    ed.delete(fs5.id)
    assert notes(ed, 1)[2].beams == {}


def test_delete_chord_main_note_keeps_the_other(ed):
    a4 = notes(ed, 0)[3]
    picked = ed.delete(a4.id)
    c5 = ed.note(picked)
    assert c5.midi == 72 and not c5.chord and c5.onset == 2
    assert ed.score.parts[0].measures[0].length == 3


def test_delete_drops_both_ends_of_slur(ed):
    ed.delete(notes(ed, 2)[0].id)
    assert all(not n.slurs for n in notes(ed, 2))


def test_add_to_chord_and_rest_to_note(ed):
    d5 = notes(ed, 0)[0]
    added = ed.note(ed.add_to_chord(d5.id))
    assert added.chord and added.onset == 0 and added.midi == 78  # fa dièse de l'armure
    assert ed.score.parts[0].measures[0].length == 3
    whole = notes(ed, 2)[-1]
    new = ed.note(ed.rest_to_note(whole.id))
    assert not new.rest and new.duration == 3 and (new.type, new.dots) == ("half", 1)
    assert new.position == 4


@pytest.mark.parametrize("path", [FIXTURE, EXAMPLE])
def test_every_operation_on_every_note(path):
    """Chaque opération garde la durée des mesures, se relit, se grave et s'annule."""
    with open(path, "rb") as f:
        ed = ScoreEditor(f.read())
    lengths = [m.length for p in ed.score.parts for m in p.measures]
    before = ed.to_mxl()
    ids = [n.id for n in ed.score.notes()]
    for note_id in ids[::max(1, len(ids) // 40)]:
        for op, args in (("move", (1,)), ("move", (-1,)), ("set_alter", (1,)), ("delete", ()),
                         ("set_alter", (-1,)), ("add_to_chord", ()), ("rest_to_note", ())):
            picked = getattr(ed, op)(note_id, *args)
            if picked is None:
                continue
            assert ed.note(picked) is not None
            assert [m.length for p in ed.score.parts for m in p.measures] == lengths
            again = reload(ed)
            assert list(again.notes()) == list(ed.score.notes())
            engrave(again, 60)
            ed.undo()
    assert musicxml.read_bytes(ed.to_mxl()) is not None
    assert list(musicxml.parse(before).notes()) == list(ed.score.notes())


def test_page_finds_notes_and_rests(ed):
    page = engrave(ed.score, 60)
    for n in ed.score.notes():
        _si, g = page.heads[n.id][0]
        assert page.note_at(g.x + (0 if g.align == "center" else 0.6), g.y) == n.id
    assert page.note_at(-50, -50) is None


# --------------------------------------------------------- bibliothèque
@pytest.fixture
def library(tmp_path):
    lib = Library(Storage(":memory:"), str(tmp_path / "scores"))
    sid = lib.import_musicxml(EXAMPLE)
    for name in ("score.mscz", "score.ogg", "score.mpos"):  # rendus par MuseScore
        with open(os.path.join(lib.folder(sid), name), "wb") as f:
            f.write(b"x")
    lib.update(sid, has_mscz=1, has_audio=1, audio_status=READY)
    return lib


def edited(library, score_id):
    with open(library.score_path(library.get(score_id)), "rb") as f:
        ed = ScoreEditor(f.read())
    note = next(n for n in ed.score.notes() if not n.rest)
    ed.move(note.id, 1)
    return ed


def first_midi(library, score_id):
    return next(n for n in library.load(library.get(score_id)).notes() if not n.rest).midi


def test_save_then_restore_brings_back_audio(library):
    sid = library.scores()[0]["id"]
    midi, version = first_midi(library, sid), library.version(sid)
    library.save_edit(sid, edited(library, sid).to_mxl())
    row = library.get(sid)
    assert first_midi(library, sid) != midi and library.version(sid) != version
    assert not row["has_audio"] and not library.audio_versions(row) and not library.mscz_path(row)
    library.save_edit(sid, edited(library, sid).to_mxl())  # l'origine reste la première version
    library.restore_original(sid)
    row = library.get(sid)
    assert first_midi(library, sid) == midi and not library.is_edited(sid)
    assert row["has_audio"] and library.audio_versions(row) and library.mscz_path(row)
    assert row["audio_status"] == READY


def test_copy_is_independent(library):
    sid = library.scores()[0]["id"]
    midi = first_midi(library, sid)
    cid = library.duplicate(sid)
    assert library.get(cid)["title"].endswith("(copie)") and library.audio_versions(library.get(cid))
    library.save_edit(cid, edited(library, cid).to_mxl())
    assert first_midi(library, sid) == midi != first_midi(library, cid)
    library.delete(cid)
    assert first_midi(library, sid) == midi and library.audio_versions(library.get(sid))


def test_audio_rendered_during_an_edit_is_redone(library):
    sid = library.scores()[0]["id"]
    library.save_edit(sid, edited(library, sid).to_mxl())

    class Client:
        submitted = []
        deleted = []

        def submit(self, path, **_kw):
            with open(path, "rb") as f:
                self.submitted.append(f.read())
            return f"job{len(self.submitted)}"

        def status(self, _job):
            if len(self.submitted) == 1:
                library.save_edit(sid, edited(library, sid).to_mxl())
            return {"status": "done", "movements": [{"ogg": "1.ogg", "mpos": "1.mpos"}]}

        def download(self, job, _name, dest):
            with open(dest, "w") as f:
                f.write(job)

        def delete(self, job):
            self.deleted.append(job)

    library.render_audio(sid, Client(), sleep=lambda _s: None, tempo=90)
    assert len(Client.submitted) == 2 and Client.deleted == ["job1", "job2"]
    ogg, _mpos = library.audio_versions(library.get(sid))[90]
    with open(ogg) as f:
        assert f.read() == "job2"
