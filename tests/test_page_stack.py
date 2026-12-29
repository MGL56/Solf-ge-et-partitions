"""Photos réunies avant la lecture d'une partition."""
import os

import pytest

from solfege.core.library import MAX_PHOTOS
from solfege.core.omr_client import OmrError
from solfege.core.page_stack import PageStack, thumbnail

PNG = b"\x89PNG\r\n\x1a\n"


@pytest.fixture
def shots(tmp_path):
    def make(*names):
        paths = []
        for name in names:
            path = tmp_path / name
            path.write_bytes(PNG + name.encode())
            paths.append(str(path))
        return paths
    return make


def names(stack):
    out = []
    for page in stack.pages:
        with open(page, "rb") as f:
            out.append(f.read()[len(PNG):].decode())
    return out


def test_photos_added_in_several_times_make_one_stack(tmp_path, shots):
    stack = PageStack(str(tmp_path / "pages"))
    assert stack.add(shots("a", "b")) == 0
    # Le dossier d'import est réutilisé : mêmes noms de fichiers, autre contenu.
    assert stack.add(shots("c")) == 0
    for path in shots("a", "b", "c"):
        os.remove(path)
    assert names(stack) == ["a", "b", "c"]
    stack.move_up(stack.pages[2])
    stack.move_up(stack.pages[0])  # déjà la première
    assert names(stack) == ["a", "c", "b"]
    stack.remove(stack.pages[0])
    stack.add(shots("d"))  # ne prend pas la place d'une page restante
    assert names(stack) == ["c", "b", "d"]
    stack.clear()
    assert stack.pages == [] and not os.path.exists(stack.folder)


def test_too_many_pages_and_other_files(tmp_path, shots):
    stack = PageStack(str(tmp_path / "pages"))
    stack.add(shots(*(f"p{i}" for i in range(MAX_PHOTOS - 1))))
    assert stack.add(shots("x", "y", "z")) == 2
    assert stack.full and names(stack)[-1] == "x"
    pdf = tmp_path / "a.pdf"
    pdf.write_bytes(b"%PDF-1.4 " + b"x" * 10)
    with pytest.raises(OmrError):
        stack.add([str(pdf)])
    assert len(stack.pages) == MAX_PHOTOS


def test_thumbnail_is_small(tmp_path):
    cv2 = pytest.importorskip("cv2")
    import numpy as np
    page = tmp_path / "photo001"
    page.write_bytes(cv2.imencode(".jpg", np.zeros((3200, 2400, 3), np.uint8))[1].tobytes())
    small = cv2.imread(thumbnail(str(page)))
    assert small.shape[:2] == (240, 180)
    broken = tmp_path / "photo002"
    broken.write_bytes(PNG)
    assert thumbnail(str(broken)) is None
