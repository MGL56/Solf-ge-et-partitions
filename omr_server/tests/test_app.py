"""Tests de l'API (conversion simulée : homr n'est pas appelé).

    task server:test
"""
import os
import sys
import time

import pytest

os.environ["OMR_TESTING"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app as omr  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

TOKEN = "x" * 32
AUTH = {"Authorization": f"Bearer {TOKEN}"}
PDF = b"%PDF-1.4\n%fake\n"


def fake_convert(job):
    (job / "1.mxl").write_bytes(b"PK mxl")
    (job / "1.mscz").write_bytes(b"PK mscz")
    return [{"index": 1, "mxl": "1.mxl", "mscz": "1.mscz"}]


def failing_convert(job):
    raise omr.ConversionError("Aucune partition reconnue dans ce PDF")


@pytest.fixture
def make_client(tmp_path, monkeypatch):
    monkeypatch.setattr(omr, "DATA", tmp_path)
    monkeypatch.setattr(omr, "TOKEN", TOKEN)

    def make(convert=fake_convert):
        application = omr.create_app(convert, start_worker=False)
        return TestClient(application), application.state.worker
    return make


def test_token_required(make_client, monkeypatch):
    client, _ = make_client()
    assert client.get("/health").json() == {"ok": True}
    assert client.get("/v1/ping").status_code == 401
    assert client.get("/v1/ping", headers={"Authorization": "Bearer nope"}).status_code == 401
    assert client.get("/v1/ping", headers=AUTH).json()["ok"]
    monkeypatch.setattr(omr, "TOKEN", "short")
    with pytest.raises(RuntimeError):
        omr.create_app(fake_convert, start_worker=False)


def test_job_lifecycle(make_client):
    client, worker = make_client()
    r = client.post("/v1/jobs", headers=AUTH, files={"file": ("Sonate.pdf", PDF, "application/pdf")})
    assert r.status_code == 202
    job_id = r.json()["id"]
    status = client.get(f"/v1/jobs/{job_id}", headers=AUTH).json()
    assert status["status"] == "queued" and status["name"] == "Sonate" and status["position"] == 1
    worker.process(worker.queue.get())
    status = client.get(f"/v1/jobs/{job_id}", headers=AUTH).json()
    assert status["status"] == "done" and status["movements"][0]["mscz"] == "1.mscz"
    r = client.get(f"/v1/jobs/{job_id}/files/1.mscz", headers=AUTH)
    assert r.status_code == 200 and r.content == b"PK mscz"
    for bad in ("status.json", "input.pdf", "..%2Fstatus.json", "1.txt"):
        assert client.get(f"/v1/jobs/{job_id}/files/{bad}", headers=AUTH).status_code == 404
    assert client.delete(f"/v1/jobs/{job_id}", headers=AUTH).status_code == 204
    assert client.get(f"/v1/jobs/{job_id}", headers=AUTH).status_code == 404


def test_rejects_bad_uploads(make_client, monkeypatch, tmp_path):
    client, _ = make_client()
    r = client.post("/v1/jobs", headers=AUTH, files={"file": ("a.pdf", b"hello", "application/pdf")})
    assert r.status_code == 415
    monkeypatch.setattr(omr, "MAX_UPLOAD", 10)
    r = client.post("/v1/jobs", headers=AUTH, files={"file": ("a.pdf", PDF * 3, "application/pdf")})
    assert r.status_code == 413
    assert list((tmp_path / "jobs").iterdir()) == []  # rien ne reste sur le disque
    assert client.get("/v1/jobs/../../etc", headers=AUTH).status_code == 404


def test_failed_conversion(make_client):
    client, worker = make_client(failing_convert)
    job_id = client.post("/v1/jobs", headers=AUTH,
                         files={"file": ("a.pdf", PDF, "application/pdf")}).json()["id"]
    worker.process(worker.queue.get())
    status = client.get(f"/v1/jobs/{job_id}", headers=AUTH).json()
    assert status["status"] == "failed" and "Aucune partition" in status["error"]


def test_cleanup_keeps_running_jobs(make_client, tmp_path):
    client, worker = make_client()
    ids = [client.post("/v1/jobs", headers=AUTH,
                       files={"file": ("a.pdf", PDF, "application/pdf")}).json()["id"] for _ in range(2)]
    worker.process(ids[0])
    omr.cleanup(now=time.time() + 10 * 24 * 3600)
    remaining = {p.name for p in (tmp_path / "jobs").iterdir()}
    assert remaining == {ids[1]}  # le travail terminé est effacé, celui en file est gardé


def test_restart_requeues_unfinished_jobs(make_client, tmp_path):
    client, _ = make_client()
    job_id = client.post("/v1/jobs", headers=AUTH,
                         files={"file": ("a.pdf", PDF, "application/pdf")}).json()["id"]
    omr._write_status(job_id, status="running")
    worker = omr.Worker(fake_convert)
    worker.start()
    for _ in range(50):
        if omr._read_status(job_id)["status"] == "done":
            break
        time.sleep(0.05)
    assert omr._read_status(job_id)["status"] == "done"


def test_musicxml_upload_accepted(make_client, tmp_path):
    client, worker = make_client()
    xml = b'<?xml version="1.0"?><score-partwise version="4.0"></score-partwise>'
    r = client.post("/v1/jobs", headers=AUTH, files={"file": ("a.musicxml", xml, "application/xml")})
    assert r.status_code == 202
    assert (tmp_path / "jobs" / r.json()["id"] / "input.musicxml").exists()
    r = client.post("/v1/jobs", headers=AUTH, files={"file": ("a.mxl", b"PK\x03\x04zip", "application/zip")})
    assert (tmp_path / "jobs" / r.json()["id"] / "input.mxl").exists()


def test_audio_files_served(make_client):
    def with_audio(job):
        for ext in ("mxl", "ogg", "mpos"):
            (job / f"1.{ext}").write_bytes(b"x")
        return [{"index": 1, "mxl": "1.mxl", "mscz": None, "ogg": "1.ogg", "mpos": "1.mpos"}]

    client, worker = make_client(with_audio)
    job_id = client.post("/v1/jobs", headers=AUTH,
                         files={"file": ("a.pdf", PDF, "application/pdf")}).json()["id"]
    worker.process(worker.queue.get())
    r = client.get(f"/v1/jobs/{job_id}/files/1.ogg", headers=AUTH)
    assert r.status_code == 200 and r.headers["content-type"] == "audio/ogg"
    assert client.get(f"/v1/jobs/{job_id}/files/1.mpos", headers=AUTH).status_code == 200


def test_set_tempo_scales_existing_marks():
    import xml.etree.ElementTree as ET
    root = ET.fromstring(
        "<score-partwise><part id='P1'><measure number='1'>"
        "<direction><direction-type><metronome><beat-unit>quarter</beat-unit>"
        "<per-minute>120</per-minute></metronome></direction-type><sound tempo='120'/></direction>"
        "<note/></measure><measure number='2'><sound tempo='60'/><note/></measure></part></score-partwise>")
    assert omr.first_tempo(root) == 120
    omr.set_tempo(root, 90)
    assert [s.get("tempo") for s in root.iter("sound")] == ["90", "45"]
    assert root.find(".//per-minute").text == "90"


def test_set_tempo_inserts_mark_when_missing():
    import xml.etree.ElementTree as ET
    root = ET.fromstring("<score-partwise><part id='P1'><measure number='1'>"
                         "<attributes/><note/></measure></part></score-partwise>")
    assert omr.first_tempo(root) is None
    omr.set_tempo(root, 72)
    measure = root.find("part/measure")
    assert [c.tag for c in measure] == ["attributes", "direction", "note"]
    assert omr.first_tempo(root) == 72


def test_tempo_parameter_validated_and_stored(make_client, tmp_path):
    client, _ = make_client()
    files = {"file": ("a.pdf", PDF, "application/pdf")}
    assert client.post("/v1/jobs", headers=AUTH, files=files, data={"tempo": "5"}).status_code == 422
    job_id = client.post("/v1/jobs", headers=AUTH, files=files, data={"tempo": "72"}).json()["id"]
    assert omr._job_tempo(tmp_path / "jobs" / job_id) == 72


JPEG = b"\xff\xd8\xff\xe0" + b"\0" * 64
PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 64


def test_photos_upload_accepted(make_client, tmp_path):
    client, worker = make_client()
    r = client.post("/v1/jobs", headers=AUTH, files=[
        ("file", ("p1.jpg", JPEG, "image/jpeg")), ("file", ("p2.png", PNG, "image/png"))])
    assert r.status_code == 202
    job = tmp_path / "jobs" / r.json()["id"]
    assert [p.name for p in omr._photos(job)] == ["photo01.jpg", "photo02.png"]
    assert omr._read_status(job.name)["pages"] == 2


def test_photos_cannot_be_mixed_or_too_many(make_client, tmp_path, monkeypatch):
    client, _ = make_client()
    r = client.post("/v1/jobs", headers=AUTH, files=[
        ("file", ("p1.jpg", JPEG, "image/jpeg")), ("file", ("a.pdf", PDF, "application/pdf"))])
    assert r.status_code == 415
    monkeypatch.setattr(omr, "MAX_PHOTOS", 2)
    r = client.post("/v1/jobs", headers=AUTH,
                    files=[("file", (f"p{i}.jpg", JPEG, "image/jpeg")) for i in range(3)])
    assert r.status_code == 413
    assert list((tmp_path / "jobs").iterdir()) == []


def test_running_job_reports_step_and_page(make_client, tmp_path):
    client, _ = make_client()
    job_id = client.post("/v1/jobs", headers=AUTH,
                         files={"file": ("a.pdf", PDF, "application/pdf")}).json()["id"]
    omr._write_status(job_id, status="running", step="recognize")
    status = client.get(f"/v1/jobs/{job_id}", headers=AUTH).json()
    assert (status["step"], status["page"], status["pages"]) == ("recognize", None, None)
    (tmp_path / "jobs" / job_id / "log.txt").write_text("$ python read_pages.py\nPage 1/3\nPage 2/3\n")
    status = client.get(f"/v1/jobs/{job_id}", headers=AUTH).json()
    assert (status["page"], status["pages"]) == (2, 3)


# ------------------------------------------------------- lecture des pages
@pytest.fixture
def job(tmp_path, monkeypatch):
    """Travail avec deux photos, et un faux lecteur : ``job.reads(code Python)``."""
    monkeypatch.setattr(omr, "DATA", tmp_path)
    monkeypatch.setattr(omr, "MSCORE", "true")
    folder = tmp_path / "jobs" / ("a" * 32)
    folder.mkdir(parents=True)
    for name in ("photo01.jpg", "photo02.png"):
        (folder / name).write_bytes(PNG)

    def reads(code):
        monkeypatch.setattr(omr, "READER", [sys.executable, "-c", "import os, sys; "
                                            "os.chdir(sys.argv[1]); " + code])
        return omr.convert(folder)
    return reads


def test_pages_make_one_score(job, tmp_path):
    movements = job("open('score.mxl', 'w').write('x')")
    assert [m["mxl"] for m in movements] == ["1.mxl"]
    assert (tmp_path / "jobs" / ("a" * 32) / "1.mxl").read_text() == "x"


def test_score_without_musescore(job, monkeypatch):
    monkeypatch.setattr(omr, "MSCORE", "/absent/mscore")
    movement, = job("open('score.mxl', 'w').write('x')")
    assert (movement["mxl"], movement["mscz"], movement["ogg"]) == ("1.mxl", None, None)


@pytest.mark.parametrize("code, message", [
    ("open('error.txt', 'w').write('Aucune partition reconnue.'); sys.exit(1)", "Aucune partition"),
    ("os.kill(os.getpid(), 9)", "Mémoire insuffisante"),
    ("sys.exit(3)", "échoué"),
    ("pass", "échoué"),
])
def test_failed_reading_is_explained(job, code, message):
    with pytest.raises(omr.ConversionError, match=message):
        job(code)


class FakeReader:
    def read(self, pages, target, on_step):
        self.pages = [os.path.basename(p) for p in pages]
        for part in (None, 0.3, 0.5, 0.99):
            on_step("Lecture…", part)
        with open(target, "w") as f:
            f.write("<score-partwise/>")


def test_photos_are_read_in_order(tmp_path, capsys):
    import read_pages
    for name in ("photo02.png", "photo01.jpg", "upload.txt"):
        (tmp_path / name).write_bytes(PNG)
    reader = FakeReader()
    read_pages.read(tmp_path, reader)
    assert reader.pages == ["photo01.jpg", "photo02.png"]
    assert capsys.readouterr().out == "Page 1/2\nPage 2/2\n"
    assert omr._read_musicxml(tmp_path / "score.mxl").tag == "score-partwise"


def test_pdf_pages_become_images(tmp_path):
    cv2 = pytest.importorskip("cv2")
    pypdfium2 = pytest.importorskip("pypdfium2")
    import read_pages
    with pypdfium2.PdfDocument.new() as pdf:
        for _ in range(2):
            pdf.new_page(595, 842)
        pdf.save(tmp_path / "input.pdf")
    reader = FakeReader()
    read_pages.read(tmp_path, reader)
    assert reader.pages == ["001.png", "002.png"]
    assert cv2.imread(str(tmp_path / "lecture" / "001.png")).shape[1] == read_pages.PDF_WIDTH
    (tmp_path / "input.pdf").write_bytes(PDF)
    with pytest.raises(read_pages.ReaderError):
        read_pages.read(tmp_path, reader)
