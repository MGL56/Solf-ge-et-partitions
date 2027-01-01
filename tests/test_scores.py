"""Partitions : lecture MusicXML, chronologie de lecture, gravure, bibliothèque."""
import io
import json
import os
import threading
import zipfile
from datetime import date
from fractions import Fraction
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from solfege.core import engrave, musicxml, playback
from solfege.core import library as lib
from solfege.core.library import FAILED, QUEUED, READY, UPLOADING, Library, added_on, import_kind
from solfege.core.omr_client import OmrClient, OmrError, normalize_url
from solfege.core.storage import Storage

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "sample_piano.musicxml")


@pytest.fixture
def score():
    return musicxml.load(FIXTURE)


def _wrap(body: str) -> bytes:
    return f"""<?xml version="1.0"?>
<score-partwise version="4.0"><part-list><score-part id="P1"/></part-list>
<part id="P1">{body}</part></score-partwise>""".encode()


# ------------------------------------------------------------- MusicXML
def test_parse_metadata_and_measures(score):
    assert score.title == "Petite pièce" and score.composer == "Anonyme"
    part = score.parts[0]
    assert part.staves == 2 and score.measure_count == 3
    assert [m.length for m in part.measures] == [3, 3, 3]
    m0 = part.measures[0]
    assert m0.key == 1 and m0.time == (3, 4)
    assert m0.clefs == {1: musicxml.TREBLE, 2: musicxml.BASS}
    assert m0.tempos == [(0, 120.0)] and m0.repeat_forward


def test_parse_notes_chords_backup(score):
    notes = score.parts[0].measures[0].notes
    d5, c5, b4, a4, c5_chord, g2, d3 = notes
    assert d5.midi == 74 and d5.onset == 0 and d5.duration == 1
    assert c5.onset == 1 and c5.duration == Fraction(1, 2) and c5.beams == {1: "begin"}
    assert c5_chord.chord and c5_chord.onset == a4.onset == 2
    assert g2.staff == 2 and g2.onset == 0 and g2.clef == musicxml.BASS
    assert g2.position == 0 and d5.position == 6  # sol2 : 1re ligne (fa), ré5 : 4e ligne (sol)


def test_parse_accidentals_tuplets_ties_rests(score):
    m1 = score.parts[0].measures[1]
    e5, fs5, g5, fn5, g5_tied, _bass = m1.notes
    assert fs5.alter == 1 and fs5.midi == 78
    assert e5.duration == Fraction(1, 3) and e5.tuplet == "start" and e5.tuplet_actual == 3
    assert fn5.accidental == 0 and fn5.midi == 77
    assert g5_tied.tie_start
    rest = score.parts[0].measures[2].notes[-1]
    assert rest.rest and rest.measure_rest and rest.duration == 3


def test_parse_endings(score):
    m = score.parts[0].measures
    assert m[1].endings == (1,) and m[1].repeat_backward and m[1].ending_stop
    assert m[2].endings == (2,)


def test_parse_mxl_archive():
    raw = open(FIXTURE, "rb").read()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("META-INF/container.xml",
                    '<container><rootfiles><rootfile full-path="music/score.xml"/></rootfiles></container>')
        zf.writestr("music/score.xml", raw)
    assert musicxml.parse(buf.getvalue()).title == "Petite pièce"


def test_parse_rejects_garbage():
    for data in (b"not xml", b"<html></html>", b"PK\x03\x04broken", _wrap("")):
        with pytest.raises(musicxml.ScoreError):
            musicxml.parse(data)


def test_parse_skips_grace_and_handles_namespaces():
    body = """<measure number="1"><attributes><divisions>2</divisions></attributes>
      <note><grace/><pitch><step>D</step><octave>5</octave></pitch><voice>1</voice><type>eighth</type></note>
      <note><pitch><step>C</step><octave>5</octave></pitch><duration>2</duration><voice>1</voice></note>
    </measure>"""
    s = musicxml.parse(_wrap(body))
    notes = s.parts[0].measures[0].notes
    assert len(notes) == 1 and notes[0].midi == 72 and notes[0].type == "quarter"


# ------------------------------------------------------------ chronologie
def test_measure_order_with_endings(score):
    assert playback.measure_order(score) == [0, 1, 0, 2]


def test_measure_order_simple_repeat_and_endings_variants():
    def build(spec):
        body = ""
        for i, (fwd, back, ending, stop) in enumerate(spec):
            bars = ""
            if fwd:
                bars += '<barline location="left"><repeat direction="forward"/></barline>'
            if ending:
                bars += f'<barline location="left"><ending number="{ending}" type="start"/></barline>'
            bars += ('<attributes><divisions>1</divisions></attributes>'
                     '<note><rest/><duration>4</duration><voice>1</voice></note>')
            if back or stop:
                inner = '<repeat direction="backward"/>' if back else ""
                if stop:
                    inner += f'<ending number="{ending}" type="stop"/>'
                bars += f'<barline location="right">{inner}</barline>'
            body += f'<measure number="{i + 1}">{bars}</measure>'
        return musicxml.parse(_wrap(body))

    # A ‖: B C :‖ D
    s = build([(0, 0, None, 0), (1, 0, None, 0), (0, 1, None, 0), (0, 0, None, 0)])
    assert playback.measure_order(s) == [0, 1, 2, 1, 2, 3]
    # Reprise depuis le début, sans barre de début
    s = build([(0, 0, None, 0), (0, 1, None, 0), (0, 0, None, 0)])
    assert playback.measure_order(s) == [0, 1, 0, 1, 2]


def test_timeline_tempo_ties_and_chords(score):
    tl = playback.build_timeline(score)
    assert tl.base_tempo == 120 and tl.duration == pytest.approx(4 * 3 * 0.5)
    first = [(e.start, e.midi) for e in tl.events if e.start < 0.01]
    assert sorted(m for _, m in first) == [43, 74]
    chord = sorted(e.midi for e in tl.events if abs(e.start - 1.0) < 1e-6)
    assert chord == [50, 69, 72]
    # Triolet : trois croches en une noire
    starts = [e.start for e in tl.events if e.occurrence == 1 and e.midi in (76, 78, 79)][:3]
    assert starts == pytest.approx([1.5, 1.5 + 1 / 6, 1.5 + 2 / 6])
    assert tl.slice_at(1.1).onset == 2 and tl.slice_at(1.1).measure == 0
    assert tl.time_of(2) == pytest.approx(4.5)


def test_timeline_merges_tied_notes():
    body = """<measure number="1"><attributes><divisions>1</divisions></attributes>
      <sound tempo="60"/>
      <note><pitch><step>C</step><octave>4</octave></pitch><duration>2</duration><tie type="start"/><voice>1</voice></note>
      <note><pitch><step>C</step><octave>4</octave></pitch><duration>2</duration><tie type="stop"/><voice>1</voice></note>
    </measure>"""
    tl = playback.build_timeline(musicxml.parse(_wrap(body)))
    assert [(e.start, e.end, e.midi) for e in tl.events] == [(0.0, 4.0, 60)]
    assert tl.sounding(3.5) == {tl.events[0].note_id}


def test_timeline_tempo_change_midway():
    body = """<measure number="1"><attributes><divisions>1</divisions></attributes><sound tempo="60"/>
      <note><pitch><step>C</step><octave>4</octave></pitch><duration>2</duration><voice>1</voice></note>
      <sound tempo="120"/>
      <note><pitch><step>D</step><octave>4</octave></pitch><duration>2</duration><voice>1</voice></note>
    </measure>"""
    tl = playback.build_timeline(musicxml.parse(_wrap(body)))
    assert [(e.start, e.end) for e in tl.events] == [(0.0, 2.0), (2.0, 3.0)]


# ---------------------------------------------------------------- gravure
@pytest.mark.parametrize("width", [30, 55, 120])
def test_engrave_layout(score, width):
    page = engrave.engrave(score, width)
    measures = [m for s in page.systems for m, _x0, _x1 in s.measures]
    assert measures == [0, 1, 2]
    for system in page.systems:
        assert system.x1 <= width + 1e-6 and system.top < system.bottom
        assert len(system.staves) == 2 and system.staves[0].y < system.staves[1].y
    # Chaque note (non silence) a une tête dessinée
    ids = {n.id for n in score.notes() if not n.rest}
    assert ids <= set(page.heads)
    # Curseur et toucher
    si, x = page.locate(1, Fraction(0))
    assert page.hit(x, page.systems[si].staves[0].y) == (1, Fraction(0))


def _even_score(count, notes=8):
    note = ('<note><pitch><step>C</step><octave>5</octave></pitch><duration>1</duration>'
            '<voice>1</voice><type>eighth</type></note>')
    attributes = ('<attributes><divisions>2</divisions><time><beats>4</beats>'
                  '<beat-type>4</beat-type></time></attributes>')
    return musicxml.parse(_wrap("".join(
        f'<measure number="{i + 1}">{attributes if i == 0 else ""}{note * notes}</measure>'
        for i in range(count))))


@pytest.mark.parametrize("width", [45, 50, 55, 60, 90, 120])
def test_engrave_identical_measures_are_spread_evenly(width):
    page = engrave.engrave(_even_score(12), width)
    counts = [len(s.measures) for s in page.systems]
    assert sum(counts) == 12
    assert max(counts[:-1]) - min(counts[:-1]) <= 1
    assert [m for s in page.systems for m, _a, _b in s.measures] == list(range(12))
    assert all(s.x1 <= width for s in page.systems)


def test_engrave_never_squeezes_too_much():
    score = _even_score(9)
    for width in range(30, 130, 7):
        e = engrave.Engraver(score, width)
        usable = e.width - engrave.LEFT - engrave.RIGHT
        for _start, _end, prefix, widths in e._break_lines(usable):
            assert len(widths) == 1 or (usable - prefix) / sum(widths) >= engrave.MIN_STRETCH


@pytest.mark.parametrize("per_line", [1, 2, 3, 4, 8])
def test_engrave_fixed_measures_per_line(per_line):
    page = engrave.engrave(_even_score(10), 55, per_line=per_line)
    counts = [len(s.measures) for s in page.systems]
    assert sum(counts) == 10 and set(counts[:-1]) <= {per_line} and counts[-1] <= per_line
    assert all(s.x1 <= page.width + 1e-6 for s in page.systems)
    assert (page.width == 55) == (per_line <= 2)  # élargie seulement s'il le faut


def test_engrave_fixed_measures_stop_at_the_widest_page():
    page = engrave.engrave(_even_score(8), 50, per_line=8, max_width=110)
    assert page.width == 110
    assert [len(s.measures) for s in page.systems] == [4, 4]
    assert all(s.x1 <= page.width + 1e-6 for s in page.systems)


def test_engrave_last_short_line_is_not_stretched_more():
    page = engrave.engrave(_even_score(7), 100, per_line=4)
    full, short = ([b - a for _m, a, b in s.measures] for s in page.systems)
    assert short[1] == pytest.approx(full[1], rel=0.05)


def test_engrave_pickup_does_not_count():
    body = ('<measure number="0" implicit="yes"><attributes><divisions>1</divisions><time>'
            '<beats>4</beats><beat-type>4</beat-type></time></attributes>'
            '<note><pitch><step>C</step><octave>5</octave></pitch><duration>1</duration>'
            '<voice>1</voice><type>quarter</type></note></measure>')
    body += "".join(f'<measure number="{i}"><note><rest/><duration>4</duration><voice>1</voice>'
                    '</note></measure>' for i in range(1, 7))
    page = engrave.engrave(musicxml.parse(_wrap(body)), 80, per_line=3)
    assert [len(s.measures) for s in page.systems] == [4, 3]


def test_engrave_accidentals(score):
    eng = engrave.Engraver(score, 60)
    notes = score.parts[0].measures[1].notes
    # fa# dans l'armure de sol : pas d'altération ; fa bécarre affiché
    assert notes[1].id not in eng.accidentals
    assert eng.accidentals[notes[3].id] == 0


def test_engrave_beams_and_stems(score):
    page = engrave.engrave(score, 60)
    strips = [i for s in page.systems for i in s.items if isinstance(i, engrave.Strip)]
    beams = [s for s in strips if len(s.points) == 4]
    assert len(beams) == 2  # croches de la mesure 1 et triolet
    assert any(len(s.points) > 4 for s in strips)  # liaison d'expression


def test_engrave_real_world_shapes():
    """Accord de secondes, voix multiples, clé changeante, mesure vide."""
    body = """
    <measure number="1"><attributes><divisions>4</divisions><key><fifths>-3</fifths></key>
      <time symbol="common"><beats>4</beats><beat-type>4</beat-type></time><staves>2</staves>
      <clef number="1"><sign>G</sign><line>2</line></clef><clef number="2"><sign>F</sign><line>4</line></clef></attributes>
      <note><pitch><step>C</step><octave>5</octave></pitch><duration>16</duration><voice>1</voice><type>whole</type><staff>1</staff></note>
      <note><chord/><pitch><step>D</step><octave>5</octave></pitch><duration>16</duration><voice>1</voice><type>whole</type><staff>1</staff></note>
      <backup><duration>16</duration></backup>
      <note><pitch><step>E</step><alter>-1</alter><octave>2</octave></pitch><duration>2</duration><voice>5</voice><type>eighth</type><staff>2</staff></note>
      <note><rest/><duration>14</duration><voice>5</voice><staff>2</staff></note>
      <attributes><clef number="2"><sign>G</sign><line>2</line></clef></attributes>
    </measure>
    <measure number="2"/>"""
    s = musicxml.parse(_wrap(body))
    page = engrave.engrave(s, 40)
    assert page.systems and page.height > 0
    assert s.parts[0].measures[1].length == 4  # mesure vide : longueur du chiffrage


@pytest.mark.parametrize("step, rest_voice, stem", [
    ("E", 5, "down"), ("D", 5, "down"), ("A", 5, "down"), ("E", 6, "up"), ("E", 5, "up")])
def test_engrave_rest_clears_the_other_voice(step, rest_voice, stem):
    """Main gauche de valse : un soupir et deux noires, sur une blanche pointée tenue."""
    def note(what, duration, voice, type_, extra=""):
        return (f"<note>{what}<duration>{duration}</duration><voice>{voice}</voice>"
                f"<type>{type_}</type>{extra}</note>")

    def pitch(name):
        return f"<pitch><step>{name}</step><octave>3</octave></pitch>"

    s = musicxml.parse(_wrap(f"""
    <measure number="1"><attributes><divisions>1</divisions>
      <time><beats>3</beats><beat-type>4</beat-type></time>
      <clef><sign>F</sign><line>4</line></clef></attributes>
      {note("<rest/>", 1, rest_voice, "quarter")}
      {note(pitch("G"), 1, rest_voice, "quarter") * 2}
      <backup><duration>3</duration></backup>
      {note(pitch(step), 3, 11 - rest_voice, "half", f"<dot/><stem>{stem}</stem>")}
    </measure>"""))
    rest = next(n for n in s.notes() if n.rest)
    held = next(n for n in s.notes() if n.type == "half")
    page = engrave.engrave(s, 40)
    system = page.systems[0]
    (_, sign), (_, head) = page.heads[rest.id][0], page.heads[held.id][0]
    over, under = (extent / 2 for extent in engrave.REST_EXTENT["quarter"])
    reach = engrave.STEM_LEN if (stem == "up") == (rest_voice == 5) else 0.5
    if rest_voice == 5:  # voix du haut : le soupir passe au-dessus, sans quitter la page
        assert system.top < sign.y - over and sign.y + under < head.y - reach
    else:
        assert head.y + reach < sign.y - over and sign.y + under < system.bottom


# ------------------------------------------------------------ bibliothèque
class FakeClient:
    def __init__(self, states, fail=None):
        self.states = list(states)
        self.fail = fail
        self.submitted = []
        self.fields = []
        self.deleted = []

    def submit(self, pdf, filename=None, content_type=None, fields=None, on_progress=None):
        if self.fail:
            raise OmrError(self.fail)
        self.submitted.append(filename)
        self.fields.append(fields)
        return "job1"

    def submit_files(self, files, fields=None, on_progress=None):
        self.submitted.append([(os.path.basename(p), name, ctype) for p, name, ctype in files])
        self.fields.append(fields)
        return "job1"

    def status(self, job_id):
        return self.states.pop(0)

    def download(self, job_id, name, dest):
        with open(FIXTURE, "rb") as src, open(dest, "wb") as out:
            out.write(src.read())

    def delete(self, job_id):
        self.deleted.append(job_id)


@pytest.fixture
def library(tmp_path):
    return Library(Storage(":memory:"), str(tmp_path / "scores"))


def _pdf(tmp_path):
    path = tmp_path / "Sonate.pdf"
    path.write_bytes(b"%PDF-1.4 test")
    return str(path)


def test_library_photos_are_sent_in_order(library, tmp_path):
    jpg, png = tmp_path / "page1", tmp_path / "page2"
    jpg.write_bytes(b"\xff\xd8\xff\xe0 photo")
    png.write_bytes(b"\x89PNG\r\n\x1a\n photo")
    sid = library.add_photos([str(jpg), str(png)], "Boogie")
    assert [os.path.basename(p) for p in library.photos(sid)] == ["01.jpg", "02.png"]
    client = FakeClient([{"status": "done", "movements": [{"index": 1, "mxl": "1.mxl"}]}])
    library.convert(sid, client, sleep=lambda _s: None)
    assert client.submitted == [[("01.jpg", "01.jpg", "image/jpeg"),
                                 ("02.png", "02.png", "image/png")]]
    assert library.get(sid)["status"] == READY


def test_library_refuses_other_images(library, tmp_path):
    heic = tmp_path / "IMG.heic"
    heic.write_bytes(b"\0\0\0\x18ftypheic")
    with pytest.raises(OmrError, match="JPEG ou PNG"):
        library.add_photos([str(heic)])
    with pytest.raises(OmrError):
        library.add_photos([])
    assert library.scores() == []


def test_photos_get_a_short_numbered_title(library, tmp_path):
    photo = tmp_path / "1.jpg"
    photo.write_bytes(b"\xff\xd8\xff\xe0 page")
    first, second = (library.add_photos([str(photo)]) for _ in range(2))
    assert [library.get(i)["title"] for i in (first, second)] == ["Partition 1", "Partition 2"]
    library.rename(second, "Clair de lune")
    assert library.next_title() == "Partition 2"


def test_old_dated_titles_are_shortened(library):
    titles = ("Partition photographiée le 24/12 à 18:05", "Partition photographiée le soir",
              "Partition photographiée le 25/12 à 20:10 (copie)", "Valse")
    ids = [library._insert(t, READY) for t in titles]
    for _ in range(2):  # sans effet la deuxième fois
        library.shorten_dated_titles()
        assert [library.get(i)["title"] for i in ids] == [
            "Partition 1", "Partition photographiée le soir", "Partition 2 (copie)", "Valse"]


def test_added_on():
    row = {"created_at": "2026-12-01T20:10:00"}
    assert added_on(row, date(2026, 12, 25)) == "1er décembre"
    assert added_on(row, date(2027, 1, 2)) == "1er décembre 2026"


def test_library_import_musicxml(library, tmp_path):
    sid = library.import_musicxml(FIXTURE)
    row = library.get(sid)
    assert row["status"] == READY and row["title"] == "Petite pièce" and row["measures"] == 3
    assert library.load(row).measure_count == 3
    bad = tmp_path / "bad.xml"
    bad.write_text("<html/>")
    with pytest.raises(musicxml.ScoreError):
        library.import_musicxml(str(bad))
    assert len(library.scores()) == 1


def test_import_musicxml_without_title(library, tmp_path):
    copy = tmp_path / "page01"
    copy.write_text("""<score-partwise><part-list/><part id="P1"><measure number="1"/></part>
                       </score-partwise>""")
    row = library.get(library.import_musicxml(str(copy), filename="Ma valse.musicxml"))
    assert row["title"] == "Ma valse"


def test_import_kind(tmp_path):
    def make(name, data):
        (tmp_path / name).write_bytes(data)
        return str(tmp_path / name)

    pdf, jpg = make("a", b"%PDF-1.7 ..."), make("b", b"\xff\xd8\xff\xe0....")
    png, xml = make("c", b"\x89PNG\r\n\x1a\n...."), make("d", b"<?xml version='1.0'?>")
    heic = make("e", b"\0\0\0\x18ftypheic")
    assert import_kind([pdf]) == "pdf"
    assert import_kind([jpg]) == import_kind([jpg, png]) == "photos"
    assert import_kind([xml]) == import_kind([FIXTURE]) == "score"
    for paths in ([heic], [pdf, jpg], [pdf, pdf], [xml, xml]):
        with pytest.raises(OmrError):
            import_kind(paths)


def test_library_pdf_conversion(library, tmp_path):
    sid = library.add_pdf(_pdf(tmp_path))
    assert library.get(sid)["title"] == "Sonate" and library.pending()
    client = FakeClient([
        {"status": "queued", "position": 2},
        {"status": "running"},
        {"status": "done", "movements": [{"index": 1, "mxl": "1.mxl", "mscz": "1.mscz"},
                                         {"index": 2, "mxl": "2.mxl", "mscz": None}]},
    ])
    seen = []
    library.convert(sid, client, on_change=lambda: seen.append(library.get(sid)["status"]),
                    sleep=lambda _s: None)
    assert seen[:3] == [UPLOADING, QUEUED, QUEUED] and "converting" in seen
    row = library.get(sid)
    assert row["status"] == READY and row["has_mscz"] == 1 and library.mscz_path(row)
    second = [r for r in library.scores() if r["id"] != sid][0]
    assert second["title"] == "Sonate (2)" and second["status"] == READY and not second["has_mscz"]
    assert client.deleted == ["job1"] and not library.pending()


def test_library_shows_current_step(library, tmp_path):
    sid = library.add_pdf(_pdf(tmp_path))
    client = FakeClient([
        {"status": "running"},  # ancien serveur : pas d'étape
        {"status": "running", "step": "prepare"},
        {"status": "running", "step": "recognize", "page": None, "pages": 3},
        {"status": "running", "step": "recognize", "page": 2, "pages": 3},
        {"status": "running", "step": "recognize", "page": 1, "pages": 1},
        {"status": "running", "step": "render"},
        {"status": "done", "movements": [{"index": 1, "mxl": "1.mxl"}]},
    ])
    seen = []
    library.convert(sid, client, sleep=lambda _s: seen.append(library.get(sid)["progress"]))
    assert seen == [None, "Préparation des pages…", "Lecture des notes…",
                    "Lecture des notes, page 2 sur 3…", "Lecture des notes…", "Création du son…"]
    assert library.get(sid)["progress"] is None


def test_library_conversion_failure_and_retry(library, tmp_path):
    sid = library.add_pdf(_pdf(tmp_path))
    library.convert(sid, FakeClient([], fail="Serveur injoignable"), sleep=lambda _s: None)
    row = library.get(sid)
    assert row["status"] == FAILED and row["error"] == "Serveur injoignable"
    library.convert(sid, FakeClient([{"status": "failed", "error": "Aucune partition reconnue"}]),
                    sleep=lambda _s: None)
    assert library.get(sid)["error"] == "Aucune partition reconnue"
    library.delete(sid)
    assert library.get(sid) is None and not os.path.exists(library.folder(sid))


def test_library_rejects_non_pdf(library, tmp_path):
    path = tmp_path / "x.pdf"
    path.write_text("hello")
    with pytest.raises(OmrError):
        library.add_pdf(str(path))


# ------------------------------------------------------------ client HTTP
class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _reply(self, code, payload):
        body = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get("Authorization") != "Bearer secret":
            return self._reply(401, {"detail": "no"})
        if self.path == "/v1/ping":
            return self._reply(200, {"ok": True})
        return self._reply(404, {"detail": "Travail inconnu"})

    def do_POST(self):
        length = int(self.headers["Content-Length"])
        data = self.rfile.read(length)
        ok = b'filename="Sonate.pdf"' in data and b"%PDF-1.4 test" in data
        ctype = self.headers.get("Content-Type", "")
        if ok and ctype.startswith("multipart/form-data; boundary="):
            return self._reply(202, {"id": "abc", "status": "queued"})
        return self._reply(415, {"detail": "Ce fichier n'est pas un PDF"})


@pytest.fixture
def server():
    httpd = HTTPServer(("127.0.0.1", 0), _Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def test_client_against_stub(server, tmp_path):
    client = OmrClient(server, "secret")
    assert client.ping() == {"ok": True}
    assert client.submit(_pdf(tmp_path)) == "abc"
    with pytest.raises(OmrError, match="introuvable"):
        client.status("zzz")
    with pytest.raises(OmrError, match="Jeton"):
        OmrClient(server, "wrong").ping()


def test_upload_progress_is_shown(server, library, tmp_path):
    path = tmp_path / "Sonate.pdf"
    path.write_bytes(b"%PDF-1.4 test" + b"x" * 300_000)
    sid = library.add_pdf(str(path))
    seen = []

    def on_change():
        row = library.get(sid)
        if row["status"] == UPLOADING and row["progress"]:
            seen.append((row["progress"], library.fractions[sid]))

    library.convert(sid, OmrClient(server, "secret"), on_change=on_change, sleep=lambda _s: None)
    assert seen[0] == ("0 %", 0.0) and seen[-1] == ("100 %", 1.0) and 5 < len(seen) <= 21
    assert library.get(sid)["job_id"] is None  # le faux serveur ne connaît pas le travail
    assert library.fractions == {}


def test_silent_server_is_reported_before_sending(library, tmp_path, monkeypatch):
    import socket
    from solfege.core import omr_client
    monkeypatch.setattr(omr_client, "PING_TIMEOUT", 0.3)
    with socket.socket() as silent:  # accepte la connexion mais ne répond jamais
        silent.bind(("127.0.0.1", 0))
        silent.listen()
        sid = library.add_pdf(_pdf(tmp_path))
        library.convert(sid, OmrClient(f"http://127.0.0.1:{silent.getsockname()[1]}", "t"))
    row = library.get(sid)
    assert row["status"] == FAILED and "vérifiez qu'il est allumé" in row["error"]


def test_client_url_validation():
    assert normalize_url("omr.exemple.fr/") == "https://omr.exemple.fr"
    with pytest.raises(OmrError):
        OmrClient("", "t")
    with pytest.raises(OmrError):
        OmrClient("ftp://x", "t")
    with pytest.raises(OmrError, match="injoignable"):
        OmrClient("http://127.0.0.1:9", "t", timeout=2).ping()


# ------------------------------------------------------ synchronisation audio
def test_audio_sync_with_repeats(score):
    from solfege.core.audio_sync import AudioSync, parse_mpos
    tl = playback.build_timeline(score)  # 120 noires/min, mesures de 1,5 s
    mpos = b"""<score><events><event elid="0" position="0"/><event elid="1" position="2000"/>
      <event elid="0" position="4000"/><event elid="2" position="6000"/></events></score>"""
    events = parse_mpos(mpos)
    assert events == [(0, 0.0), (1, 2.0), (0, 4.0), (2, 6.0)]
    sync = AudioSync(tl, events, audio_length=8.5)
    assert sync.to_audio(1.5) == pytest.approx(2.0)  # début de la 2e occurrence
    assert sync.to_audio(3.75) == pytest.approx(5.0)  # milieu de la reprise
    assert sync.to_score(7.0) == pytest.approx(5.25)
    assert sync.to_audio(tl.duration) == pytest.approx(8.0)
    assert sync.tempo_ratio == pytest.approx(0.75)


def test_audio_sync_mismatched_order(score):
    from solfege.core.audio_sync import AudioSync
    tl = playback.build_timeline(score)
    sync = AudioSync(tl, [(0, 0.0), (1, 2.0), (2, 4.0)], audio_length=6.0)  # reprise ignorée
    assert sync.to_audio(0.75) == pytest.approx(1.0)
    assert sync.to_score(3.0) == pytest.approx(2.25)  # milieu de la mesure 2 (1re fois)
    assert sync.to_score(5.0) >= tl.occurrence_start[3] - 1e-6  # mesure 3 : dernière occurrence
    assert AudioSync(tl, [], audio_length=12.0).to_audio(tl.duration / 2) == pytest.approx(6.0)
    from solfege.core.audio_sync import parse_mpos
    assert parse_mpos(b"pas du xml") == []


# --------------------------------------------------- bibliothèque : audio
class AudioClient(FakeClient):
    def download(self, job_id, name, dest):
        if name.endswith((".mxl", ".musicxml")):
            return super().download(job_id, name, dest)
        with open(dest, "wb") as f:
            f.write(b"<score/>" if name.endswith(".mpos") else b"OggS")


def test_library_conversion_fetches_audio(library, tmp_path):
    sid = library.add_pdf(_pdf(tmp_path))
    client = AudioClient([{"status": "done", "movements": [
        {"index": 1, "mxl": "1.mxl", "mscz": None, "ogg": "1.ogg", "mpos": "1.mpos"}]}])
    library.convert(sid, client, sleep=lambda _s: None)
    row = library.get(sid)
    assert row["has_audio"] == 1 and list(library.audio_versions(row)) == [lib.UNKNOWN_TEMPO]
    assert not library.mscz_path(row)


def test_library_render_audio(library):
    sid = library.import_musicxml(FIXTURE)
    assert library.audio_versions(library.get(sid)) == {}
    client = AudioClient([{"status": "running"}, {"status": "done", "movements": [
        {"index": 1, "mxl": "1.musicxml", "mscz": "1.mscz", "ogg": "1.ogg", "mpos": "1.mpos",
         "tempo": 72}]}])
    library.render_audio(sid, client, sleep=lambda _s: None, tempo=72)
    assert client.fields == [{"tempo": 72}]
    assert list(library.audio_versions(library.get(sid))) == [72]
    row = library.get(sid)
    assert row["audio_status"] == READY and row["has_audio"] == 1 and row["has_mscz"] == 1
    assert client.submitted == ["score.musicxml"] and client.deleted == ["job1"]
    assert not library.pending_audio()


def test_library_render_audio_failure(library):
    sid = library.import_musicxml(FIXTURE)
    library.render_audio(sid, AudioClient([{"status": "done", "movements": [
        {"index": 1, "mxl": "1.mxl", "ogg": None, "mpos": None}]}]), sleep=lambda _s: None)
    row = library.get(sid)
    assert row["audio_status"] == FAILED and "audio" in row["audio_error"] and not row["has_audio"]


def test_library_keeps_audio_per_tempo(library):
    sid = library.import_musicxml(FIXTURE)
    for t in range(60, 60 + lib.MAX_AUDIO_VERSIONS + 2):
        library.render_audio(sid, AudioClient([{"status": "done", "movements": [
            {"index": 1, "mxl": "1.mxl", "ogg": "1.ogg", "mpos": "1.mpos", "tempo": t}]}]),
            sleep=lambda _s: None, tempo=t)
        os.utime(library.audio_versions(library.get(sid))[t][0], (t, t))
    versions = library.audio_versions(library.get(sid))
    assert len(versions) == lib.MAX_AUDIO_VERSIONS
    assert max(versions) == 60 + lib.MAX_AUDIO_VERSIONS + 1 and 60 not in versions


def test_storage_migrates_old_scores_table(tmp_path):
    import sqlite3
    path = str(tmp_path / "old.db")
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE scores (id INTEGER PRIMARY KEY, title TEXT NOT NULL, created_at TEXT "
               "NOT NULL, status TEXT NOT NULL, job_id TEXT, error TEXT, progress TEXT, "
               "score_file TEXT, has_mscz INTEGER NOT NULL DEFAULT 0, measures INTEGER, tempo INTEGER)")
    db.commit()
    db.close()
    storage = Storage(path)
    columns = {r["name"] for r in storage.db.execute("PRAGMA table_info(scores)")}
    assert {"has_audio", "audio_status", "audio_job", "audio_error"} <= columns


# ------------------------------------------------------ étirement du son
@pytest.mark.parametrize("speed", [0.5, 1.0, 1.6])
def test_stretch_changes_duration_not_pitch(speed):
    import math
    from array import array

    from solfege.core import stretch
    if not stretch.available:
        pytest.skip("audioop absent")
    rate, freq = 44100, 440
    mono = [int(12000 * math.sin(2 * math.pi * freq * i / rate)) for i in range(rate * 2)]
    pcm = array("h", [v for s in mono for v in (s, s)]).tobytes()
    s = stretch.Stretcher(pcm, rate, 2)
    s.speed = speed
    out = b""
    while True:
        data = s.read()[0]
        if not data:
            break
        out += data
    left = array("h", out)[::2]
    seconds = len(left) / rate
    assert seconds == pytest.approx(2 / speed, abs=0.1)
    crossings = sum(1 for a, b in zip(left, left[1:]) if a < 0 <= b)
    assert crossings / seconds == pytest.approx(freq, rel=0.02)
    assert max(abs(b - a) for a, b in zip(left, left[1:])) < 2000  # pas de claquement


def test_stretch_speed_change_and_seek():
    from solfege.core import stretch
    if not stretch.available:
        pytest.skip("audioop absent")
    s = stretch.Stretcher(bytes(4 * 44100), 44100, 2)
    s.seek(1000)
    data, begin, _speed = s.read()
    assert begin == 1000 and s.position == 1000 + len(data) // 4
    s.speed = 2.0  # pris en compte dès le segment suivant
    data, begin, speed = s.read()
    assert speed == 2.0 and s.position == begin + 2 * (len(data) // 4)


def test_moved_bar_stays_in_the_same_repeat(score):
    """Dans une reprise, la barre déplacée reste dans le tour en cours."""
    timeline = playback.build_timeline(score)
    times = [s.time for s in timeline.slices if (s.measure, s.onset) == (0, 0)]
    assert len(times) == 2
    for t in times:
        assert timeline.nearest(0, Fraction(0), t + 0.5).time == t
    assert timeline.nearest(0, Fraction(1, 7), 0.0) is None
