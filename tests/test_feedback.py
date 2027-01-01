import os

from solfege.core.feedback import Remarks


def _add(remarks, screen, text):
    image = remarks.new_image()
    with open(image, "wb") as f:
        f.write(b"png")
    remarks.add(image, screen, text)
    return image


def test_remarks_survive_closing_the_app(tmp_path):
    folder = str(tmp_path / "r")
    remarks = Remarks(folder)
    assert remarks.waiting == 0
    first, second = _add(remarks, "library", " trop petit \n"), _add(remarks, "score", "")
    assert first != second
    again = Remarks(folder)
    assert again.waiting == 2 and [again.path(i) for i in again.items] == [first, second]
    text = again.message("0.6.0 · Android 15")
    assert "1. Écran « library » : trop petit\n" in text and "2. Écran « score »\n" in text
    assert text.endswith("0.6.0 · Android 15")


def test_sent_remarks_can_be_sent_again_then_cleared(tmp_path):
    remarks = Remarks(str(tmp_path / "r"))
    image = _add(remarks, "home", "a")
    remarks.mark_sent(["content://1"])
    again = Remarks(remarks.folder)
    assert again.waiting == 0 and len(again.items) == 1
    assert again.clear() == ["content://1"]
    assert not os.path.exists(image) and Remarks(remarks.folder).items == []


def test_a_damaged_file_or_a_missing_image_is_ignored(tmp_path):
    remarks = Remarks(str(tmp_path))
    image = _add(remarks, "home", "a")
    _add(remarks, "home", "b")
    os.remove(image)
    assert [i["text"] for i in Remarks(str(tmp_path)).items] == ["b"]
    (tmp_path / "remarques.json").write_text("{")
    assert Remarks(str(tmp_path)).items == []
