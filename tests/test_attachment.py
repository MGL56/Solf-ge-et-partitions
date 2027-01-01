import pytest

from solfege.core import attachment


def _write(tmp_path, data):
    path = tmp_path / "choisi"
    path.write_bytes(data)
    return str(path)


def test_a_photo_is_reduced(tmp_path):
    cv2, np = pytest.importorskip("cv2"), pytest.importorskip("numpy")
    data = cv2.imencode(".png", np.full((4000, 3000, 3), 200, np.uint8))[1].tobytes()
    ext, photo = attachment.prepare(_write(tmp_path, data), "a.png")
    assert ext == "jpg" and cv2.imdecode(np.frombuffer(photo, np.uint8), 1).shape[:2] == (1800, 1350)


def test_a_file_leaves_as_it_is(tmp_path):
    path = _write(tmp_path, b"%PDF-1.4")
    assert attachment.prepare(path, "Sonate.PDF") == ("pdf", b"%PDF-1.4")
    assert attachment.prepare(path, "abimee.jpg") == ("bin", b"%PDF-1.4")
    assert attachment.prepare(path, "") == ("bin", b"%PDF-1.4")


def test_android_reads_what_opencv_cannot(tmp_path):
    path = _write(tmp_path, b"\0\0\0\x18ftypheic")
    assert attachment.prepare(path, "a.heic", lambda _path: b"\xff\xd8x") == ("jpg", b"\xff\xd8x")
    assert attachment.prepare(path, "a.heic")[0] == "heic"  # illisible : elle part telle quelle


def test_a_long_name_keeps_its_extension():
    name = attachment.clean_name("mot " * 50 + ".musicxml")
    assert len(name) <= attachment.NAME and attachment.extension(name) == "musicxml"
