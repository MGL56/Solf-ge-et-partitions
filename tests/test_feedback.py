import json
import os

from solfege.core.feedback import DETAILS, FILE, Draft


def _add(draft, screen, version="0.6.0"):
    image = draft.new_image()
    with open(image, "wb") as f:
        f.write(b"png")
    draft.add(image, screen, version)
    return image


def test_a_message_survives_closing_the_app(tmp_path):
    draft = Draft(str(tmp_path / "r"))
    assert draft.empty
    first, second = _add(draft, "library", "a1"), _add(draft, "score", "b2")
    draft.text, draft.talk = " trop petit \n", 4
    draft.save()
    again = Draft(draft.folder)
    assert again.paths() == [first, second] and again.talk == 4 and not again.empty
    text = again.message("0.6.0")
    assert text.startswith(f"trop petit\n\n{DETAILS}\n")
    # Chaque capture garde la version où elle a été prise.
    assert "Capture 1 : écran « library », a1\nCapture 2 : écran « score », b2" in text


def test_a_removed_capture_does_not_come_back(tmp_path):
    draft = Draft(str(tmp_path / "r"))
    first, second = _add(draft, "home"), _add(draft, "home")
    draft.remove(0)
    assert not os.path.exists(first) and Draft(draft.folder).paths() == [second]
    assert draft.new_image().endswith("3.png")


def test_clearing_keeps_the_gallery_copies_to_delete(tmp_path):
    draft = Draft(str(tmp_path / "r"))
    image = _add(draft, "home")
    draft.clear(["content://1"])
    assert draft.empty and not os.path.exists(image)
    assert Draft(draft.folder).shared == ["content://1"]


def test_a_reply_stays_in_its_conversation_once_sent(tmp_path):
    draft = Draft(str(tmp_path / "r"), 7)
    _add(draft, "home")
    draft.clear()
    assert draft.talk == 7


def test_the_title_is_the_start_of_the_text(tmp_path):
    draft = Draft(str(tmp_path / "r"))
    _add(draft, "score")
    assert draft.title() == "Écran « score »"
    draft.text = "mot " * 40 + "\nsuite"
    assert len(draft.title()) <= 60 and draft.title().endswith("…")


def test_remarks_kept_before_the_update_are_found_again(tmp_path):
    (tmp_path / "1.png").write_bytes(b"png")
    old = {"items": [{"image": "1.png", "screen": "home", "text": "a"}], "sent": False, "shared": []}
    (tmp_path / FILE).write_text(json.dumps(old))
    draft = Draft(str(tmp_path))
    assert draft.text == "a" and draft.images[0]["screen"] == "home"
    (tmp_path / FILE).write_text(json.dumps({**old, "sent": True}))
    assert Draft(str(tmp_path)).empty


def test_a_damaged_file_is_ignored(tmp_path):
    (tmp_path / FILE).write_text("{")
    assert Draft(str(tmp_path)).empty


def test_captures_wait_in_a_store_until_they_join_a_message(tmp_path):
    store, draft = Draft(str(tmp_path / "captures")), Draft(str(tmp_path / "r"))
    for screen in ("home", "score", "theory"):
        _add(store, screen)
    _add(draft, "library")
    store.move(1, draft)
    store, draft = Draft(store.folder), Draft(draft.folder)  # gardé après une fermeture
    assert [i["screen"] for i in store.images] == ["home", "theory"]
    assert [i["screen"] for i in draft.images] == ["library", "score"]
    assert all(os.path.exists(p) for p in store.paths() + draft.paths())
    draft.move(0, store)  # retirée du message : elle retourne dans la réserve
    assert [i["screen"] for i in store.images] == ["home", "theory", "library"]
    assert len(set(store.paths())) == 3
    draft.clear()  # message envoyé
    assert len(Draft(store.folder).images) == 3


def test_a_file_stays_with_its_message(tmp_path):
    draft = Draft(str(tmp_path / "r"))
    _add(draft, "home")
    draft.attach("pdf", b"%PDF", "Sonate.pdf")
    draft = Draft(draft.folder)  # gardé après une fermeture
    assert [os.path.basename(p) for p in draft.paths()] == ["1.png", "2.pdf"]
    assert [name for _path, name in draft.attached()] == ["", "Sonate.pdf"] and draft.size == 4
    other = Draft(str(tmp_path / "o"))
    other.absorb(draft)  # envoi échoué
    assert [name for _path, name in other.attached()] == ["", "Sonate.pdf"]
    assert "Pièce jointe 2 : « Sonate.pdf »" in other.message("1")
    other.remove(0)
    assert other.title() == "Sonate.pdf"
