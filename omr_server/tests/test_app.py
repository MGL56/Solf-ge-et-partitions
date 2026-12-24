"""Tests de l'API (conversion simulée : Audiveris n'est pas appelé).

    docker run --rm --user root -v "$PWD":/srv/src -w /srv/src omr-server \
        sh -c "/srv/venv/bin/pip install -q pytest httpx && /srv/venv/bin/python -m pytest -q tests"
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


def _staves_photo(path, angle, bend):
    """Page synthétique : portées inclinées et courbées, barres de mesure."""
    import cv2
    import numpy as np
    w, h = 2400, 3200
    page = np.full((h, w), 255, np.uint8)
    for top in range(500, 2900, 480):
        for line in range(5):
            y = top + line * 24
            xs = np.arange(200, 2200)
            ys = y + bend * ((xs - 1200) / 1000) ** 2
            page[ys.astype(int), xs] = 0
            page[ys.astype(int) + 1, xs] = 0
        for x in range(200, 2201, 400):
            yb = top + bend * ((x - 1200) / 1000) ** 2
            page[int(yb):int(yb) + 97, x:x + 3] = 0
    m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    page = cv2.warpAffine(page, m, (w, h), borderValue=255)
    gradient = np.linspace(0.75, 1.0, w)[None, :]  # éclairage inégal
    cv2.imwrite(str(path), (page * gradient).astype(np.uint8))


def test_photo_preparation_straightens_staves(tmp_path):
    pytest.importorskip("cv2")
    import numpy as np
    import photo
    src = tmp_path / "photo.png"
    _staves_photo(src, angle=4.0, bend=12)
    page = photo.prepare(src)
    assert set(np.unique(page)) <= {0, 255}
    ink = page < 128
    # Lignes de portée horizontales : des rangées presque entièrement noires.
    rows = ink.sum(axis=1) / ink.shape[1]
    assert (rows > 0.5).sum() >= 50  # 6 portées × 5 lignes, sur ~2 px chacune
    photo.photos_to_pdf([src, src], tmp_path / "out.pdf", tmp_path)
    assert (tmp_path / "out.pdf").read_bytes().startswith(b"%PDF-")


def test_photo_without_staves_is_refused(tmp_path):
    pytest.importorskip("cv2")
    import cv2
    import numpy as np
    import photo
    src = tmp_path / "blank.jpg"
    cv2.imwrite(str(src), np.full((800, 600), 230, np.uint8))
    with pytest.raises(photo.PhotoError):
        photo.prepare(src)


def test_running_job_reports_step_and_page(make_client, tmp_path):
    client, _ = make_client()
    job_id = client.post("/v1/jobs", headers=AUTH,
                         files={"file": ("a.pdf", PDF, "application/pdf")}).json()["id"]
    omr._write_status(job_id, status="running", step="recognize", pages=3)
    status = client.get(f"/v1/jobs/{job_id}", headers=AUTH).json()
    assert (status["step"], status["page"], status["pages"]) == ("recognize", None, 3)
    (tmp_path / "jobs" / job_id / "log.txt").write_text(
        "Loaded image #1 2481x3508\nLoaded image #2 2481x3508\n")
    assert client.get(f"/v1/jobs/{job_id}", headers=AUTH).json()["page"] == 2


def _staves_pdf(path, interline):
    """PDF A4 à 300 dpi : portées droites à l'interligne donné."""
    import cv2
    import img2pdf
    import numpy as np
    page = np.full((3508, 2480), 255, np.uint8)
    for top in range(400, 3000, 500):
        for line in range(5):
            y = top + line * interline
            page[y:y + 3, 200:2280] = 0
    png = path.with_suffix(".png")
    cv2.imwrite(str(png), page)
    path.write_bytes(img2pdf.convert(
        [str(png)], layout_fun=img2pdf.get_fixed_dpi_layout_fun((300, 300))))


def test_pdf_with_large_staves_is_shrunk(tmp_path):
    pytest.importorskip("pypdfium2")
    import photo
    import pypdfium2
    big, small, out = tmp_path / "big.pdf", tmp_path / "small.pdf", tmp_path / "out.pdf"
    _staves_pdf(small, 20)
    assert not photo.shrink_pdf(small, out, tmp_path) and not out.exists()
    _staves_pdf(big, 30)
    assert photo.shrink_pdf(big, out, tmp_path)
    with pypdfium2.PdfDocument(out) as pdf:
        assert len(pdf) == 1
        page = pdf[0].render(scale=300 / 72, grayscale=True).to_numpy()
    assert photo._page_interline(page.reshape(page.shape[:2])) == pytest.approx(20, abs=0.5)


def test_unreadable_pdf_is_left_to_audiveris(tmp_path):
    (tmp_path / "input.pdf").write_bytes(PDF)
    assert omr._shrink_pdf(tmp_path) == tmp_path / "input.pdf"
