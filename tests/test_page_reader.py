"""Lecture des photos sur l'appareil : modèles, bibliothèque, et homr lui-même s'il est là."""
import hashlib
import io
import os
import shutil
import subprocess
import sys
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import pytest

from solfege.core import page_reader
from solfege.core.library import FAILED, ON_PHONE, READY, Library
from solfege.core.page_reader import Model, Models, ReaderError, Stopped
from solfege.core.storage import Storage

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "sample_piano.musicxml")
PNG = b"\x89PNG\r\n\x1a\n" + b"x" * 20


@pytest.fixture
def library(tmp_path):
    storage = Storage(str(tmp_path / "test.db"))
    yield Library(storage, str(tmp_path / "scores"))
    storage.close()


@pytest.fixture
def photo(tmp_path):
    path = tmp_path / "page.png"
    path.write_bytes(PNG)
    return str(path)


class FakeReader:
    def __init__(self, error=None):
        self.error = error
        self.pages = None

    def read(self, pages, target, on_step, should_stop):
        self.pages = [os.path.basename(p) for p in pages]
        assert all(os.path.exists(p) for p in pages)
        on_step("Analyse de la page…", None)
        on_step("Lecture des notes…", 0.5)
        if self.error:
            raise self.error
        shutil.copyfile(FIXTURE, target)


def no_pdf(_pdf, _folder):
    raise AssertionError("pas de PDF attendu")


# ------------------------------------------------------------ bibliothèque
def test_photos_are_read_in_order(library, photo):
    sid = library.add_photos([photo, photo], "Menuet")
    reader, seen = FakeReader(), []
    library.read_here(sid, reader, no_pdf, on_change=lambda: seen.append(
        (library.get(sid)["progress"], library.fractions.get(sid))))
    row = library.get(sid)
    assert reader.pages == ["01.png", "02.png"]
    assert (row["status"], row["job_id"], row["title"]) == (READY, None, "Menuet")
    assert row["measures"] == library.load(row).measure_count > 0
    assert ("Lecture des notes…", 0.5) in seen
    assert sid not in library.fractions
    assert not os.path.exists(os.path.join(library.folder(sid), "lecture"))


def test_pdf_pages_are_read(library, tmp_path):
    pdf = tmp_path / "a.pdf"
    pdf.write_bytes(b"%PDF-1.4")
    sid = library.add_pdf(str(pdf))

    def pages(source, folder):
        assert source.endswith("source.pdf")
        path = os.path.join(folder, "01.png")
        with open(path, "wb") as f:
            f.write(PNG)
        return [path]

    library.read_here(sid, FakeReader(), pages)
    assert library.get(sid)["status"] == READY


def test_failure_can_be_retried(library, photo):
    sid = library.add_photos([photo])
    library.read_here(sid, FakeReader(ReaderError("Aucune partition reconnue.")), no_pdf)
    row = library.get(sid)
    assert (row["status"], row["error"], row["job_id"]) == (
        FAILED, "Aucune partition reconnue.", None)
    library.read_here(sid, FakeReader(), no_pdf)
    assert library.get(sid)["status"] == READY


def test_interrupted_reading_does_not_restart(library, photo):
    sid = library.add_photos([photo])
    library.read_here(sid, FakeReader(Stopped()), no_pdf)  # appli fermée
    assert library.get(sid)["job_id"] == ON_PHONE
    library.fail_interrupted()
    row = library.get(sid)
    assert row["status"] == FAILED and "interrompue" in row["error"] and row["job_id"] is None
    assert library.pending() == []


def test_server_is_forgotten_when_the_phone_reads(library, photo):
    old, waiting, other = (library.add_photos([photo]) for _ in range(3))
    library.update(old, status=FAILED, error="Serveur injoignable (délai dépassé)")
    library.update(waiting, status="queued", job_id="a" * 32)
    library.update(other, status=FAILED, error="Aucune partition reconnue.")
    done = library.import_musicxml(FIXTURE)
    library.update(done, audio_status=FAILED, audio_error="Serveur injoignable", audio_tempo=90)
    library.forget_server()
    for sid in (old, waiting):
        row = library.get(sid)
        assert row["status"] == FAILED and "Réessayer" in row["error"] and row["job_id"] is None
        assert "serveur" not in row["error"].lower()
    assert library.get(other)["error"] == "Aucune partition reconnue."
    row = library.get(done)
    assert (row["status"], row["audio_status"], row["audio_error"]) == (READY, None, None)
    assert library.pending() == library.pending_audio() == []


# ----------------------------------------------------------------- modèles
CONTENT = os.urandom(600_000)


def _zip(name):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr(name, CONTENT)
    return out.getvalue()


@pytest.fixture
def server(monkeypatch):
    """Faux dépôt de modèles : coupe la première connexion à mi-chemin."""
    data = _zip("petit.onnx")
    ranges = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            ranges.append(self.headers.get("Range"))
            start = int(ranges[-1][6:-1]) if ranges[-1] else 0
            self.send_response(206 if start else 200)
            self.send_header("Content-Length", str(len(data) - start))
            self.end_headers()
            self.wfile.write(data[start:] if start else data[:len(data) // 2])

        def log_message(self, *_):
            pass

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    Thread(target=httpd.serve_forever, daemon=True).start()
    monkeypatch.setattr(page_reader, "URL", f"http://127.0.0.1:{httpd.server_port}/")
    monkeypatch.setattr(page_reader, "MODELS", (
        Model("petit", len(data), hashlib.sha256(CONTENT).hexdigest()),))
    yield ranges
    httpd.shutdown()
    httpd.server_close()


def test_download_resumes(server, tmp_path):
    models, parts = Models(str(tmp_path / "reader")), []
    with pytest.raises(ReaderError, match="reprendra"):
        models.download()
    assert not models.ready()
    models.download(parts.append)
    assert models.ready() and parts[-1] == 1.0
    assert server[0] is None and int(server[1][6:-1]) > 0  # n'a demandé que la suite
    assert os.listdir(models.folder) == ["petit.onnx"]


def test_damaged_download_is_refused(server, tmp_path, monkeypatch):
    monkeypatch.setattr(page_reader, "MODELS",
                        (page_reader.MODELS[0]._replace(sha256="0" * 64),))
    models = Models(str(tmp_path))
    for message in ("reprendra", "abîmé"):
        with pytest.raises(ReaderError, match=message):
            models.download()
    assert os.listdir(models.folder) == []


# -------------------------------------------------------------------- homr
def test_homr_loads_and_refuses_a_blank_page(tmp_path):
    """Demande numpy, OpenCV, onnxruntime et les modèles (dossier SOLFEGE_READER)."""
    folder = os.environ.get("SOLFEGE_READER")
    if not folder:
        pytest.skip("modèles de homr absents")
    np, cv2 = pytest.importorskip("numpy"), pytest.importorskip("cv2")
    pytest.importorskip("onnxruntime")
    page = str(tmp_path / "blanche.png")
    cv2.imwrite(page, np.full((900, 700, 3), 255, np.uint8))
    with pytest.raises(ReaderError, match="Aucune partition"):
        page_reader.PageReader(Models(folder)).read([page], str(tmp_path / "score.musicxml"))


def test_homr_loads_with_only_what_the_apk_contains():
    """Dans l'APK, cv2 est un module seul (pas de cv2.typing), et Python n'a pas lzma."""
    pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    code = """
import sys, types
ort = types.ModuleType("onnxruntime")
ort.InferenceSession = ort.OrtValue = object
sys.modules["onnxruntime"] = ort
absent = "cv2.typing", "lzma", "PIL", "requests", "rapidocr", "pypdfium2", "typing_extensions"
import cv2
sys.modules.update(dict.fromkeys(absent))  # None : l'import échoue
from solfege.core.page_reader import Models, PageReader
PageReader(Models("absent"))._load()
"""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    run = subprocess.run([sys.executable, "-c", code], cwd=root, capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
