import importlib.util
import os

import pytest

from solfege.core import remark_post, talks
from solfege.core.feedback import Draft
from solfege.platform import github_key

spec = importlib.util.spec_from_file_location(
    "remarques", os.path.join(os.path.dirname(__file__), "..", "tools", "remarques.py"))
reader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reader)


@pytest.fixture
def calls(monkeypatch):
    calls = []

    def call(method, url, key, data=None):
        calls.append((method, url.removeprefix(remark_post.API), data))
        return {"number": 7}

    monkeypatch.setattr(remark_post, "_call", call)
    return calls


def test_the_reader_finds_the_captures_again(calls):
    first, second = os.urandom(150_000), b"petite"
    assert remark_post.post("k", "Titre", "texte", [("png", first, ""), ("png", second, "")]) == 7
    assert calls[0] == ("POST", "", {"title": talks.SENDING, "body": "texte\n\n<!-- captures 1,2 -->"})
    assert calls[-1] == ("PATCH", "/7", {"title": "Titre"})
    bodies = [data["body"] for _, url, data in calls[1:-1] if url == "/7/comments"]
    assert len(bodies) == 5 and max(map(len, bodies)) < 65536
    assert talks.images(reversed(bodies)) == {1: ("png", first), 2: ("png", second)}
    assert list(talks.images(bodies[1:])) == [2]  # morceau manquant : capture ignorée


def test_claude_receives_files_with_their_names(calls, monkeypatch, tmp_path, capsys):
    """De la barre de saisie au dossier que lit Claude, en passant par les commentaires GitHub."""
    monkeypatch.setattr(remark_post, "shrink", lambda png: ("jpg", b"reduite"))
    draft = Draft(str(tmp_path / "r"))
    shot = draft.new_image()
    with open(shot, "wb") as f:
        f.write(b"png")
    draft.add(shot, "home", "1")
    draft.attach("pdf", b"%PDF-1", "Sonate --> 1.pdf")
    draft.attach("jpg", b"photo", "IMG_1.jpg")
    assert [name for _, name in draft.attached()] == ["", "Sonate --> 1.pdf", ""]
    remark_post.post("k", "t", draft.message("1"), remark_post.read(draft))
    found = [{"id": i, "body": data["body"], "created_at": "", "user": {"login": "MGL56"}}
             for i, (_, url, data) in enumerate(calls[1:-1])]
    monkeypatch.setattr(reader, "pages", lambda _path: found)
    reader.show({"number": 7, "title": "t", "milestone": None, "state": "open", "user": {"login": "MGL56"}, "created_at": "",
                 "body": calls[0][2]["body"]}, str(tmp_path / "out"))
    assert (tmp_path / "out/7/2.pdf").read_bytes() == b"%PDF-1"
    assert (tmp_path / "out/7/1.jpg").read_bytes() == b"reduite"
    assert (tmp_path / "out/7/3.jpg").read_bytes() == b"photo"
    assert "fichier « Sonate --> 1.pdf » : " in capsys.readouterr().out


def test_a_reply_wakes_claude_by_changing_the_issue(calls, monkeypatch):
    bodies = iter(["texte", "texte\n\n<!-- envoi 2 -->"])
    call = remark_post._call
    monkeypatch.setattr(remark_post, "_call", lambda m, u, k, d=None:
                        {"body": next(bodies)} if m == "GET" else call(m, u, k, d))
    remark_post.reply("k", 7, "encore", [("png", b"a", "")])
    capture, message, wake = calls
    number = int(capture[2]["body"].split()[1])
    assert number >= talks.FIRST_REPLY
    assert message == ("POST", "/7/comments", {"body": f"encore\n\n<!-- captures {number} -->"})
    assert wake == ("PATCH", "/7", {"body": "texte\n\n<!-- envoi 2 -->", "labels": [], "state": "open"})
    remark_post.reply("k", 7, "fin", [])
    assert calls[-1][2]["body"] == "texte\n\n<!-- envoi 3 -->"


def test_finishing_or_deleting_does_not_wake_claude(monkeypatch):
    calls = []
    monkeypatch.setattr(remark_post, "_call", lambda *a: calls.append(a) or {"updated_at": "t"})
    assert remark_post.finish("k", 7) == "t"
    remark_post.finish("k", 7, delete=True)
    assert [c[3] for c in calls] == [{"state": "closed"}, {"state": "closed", "labels": [talks.DELETED]}]


def test_claude_does_not_answer_in_a_deleted_conversation(monkeypatch):
    sent = []

    def gh(*args):
        sent.extend(a for a in args if a == "-X")
        return {"labels": [{"name": talks.DELETED}]}

    monkeypatch.setattr(reader, "gh", gh)
    monkeypatch.setattr("sys.argv", ["remarques.py", "--reply", "7", "Voilà"])
    with pytest.raises(SystemExit):
        reader.main()
    assert not sent


def test_a_remark_is_taken_only_once(monkeypatch, capsys):
    issue = {"state": "open", "title": "1 remarque", "labels": []}
    sent = []

    def gh(*args):
        if "PUT" in args:
            sent.append(args)
            issue["labels"] = [{"name": reader.TAKEN}]
        return issue

    monkeypatch.setattr(reader, "gh", gh)
    monkeypatch.setattr("sys.argv", ["remarques.py", "--take", "7"])
    reader.main()
    with pytest.raises(SystemExit):
        reader.main()
    assert len(sent) == 1


def test_an_unfinished_sending_waits():
    assert not reader.waiting({"title": talks.SENDING, "labels": []})
    assert not reader.waiting({"title": "a", "labels": [{"name": talks.ANSWERED}]})
    assert reader.waiting({"title": "1 remarque", "labels": []})


def test_an_unreadable_capture_is_sent_as_it_is():
    assert remark_post.shrink(b"abc") == ("png", b"abc")


def test_a_pasted_key_is_cleaned():
    assert github_key.clean(" github_pat_11AB_c\n2 ") == "github_pat_11AB_c2"
    assert github_key.clean("https://github.com") == ""


def test_claude_sends_pictures_and_choices(monkeypatch, tmp_path, capsys):
    shot = tmp_path / "a.png"
    shot.write_bytes(b"\x89PNG" + os.urandom(100_000))
    monkeypatch.setitem(__import__("sys").modules, "cv2", None)  # sans OpenCV : envoyée telle quelle
    sent = []

    def gh(*args):
        if "POST" in args:
            sent.append(args[-1].removeprefix("body="))
        return [] if "per_page" in args[0] else {
            "body": "Bonjour", "created_at": "", "labels": [], "milestone": {"title": "a"}}

    monkeypatch.setattr(reader, "gh", gh)
    monkeypatch.setattr("sys.argv", ["remarques.py", "--reply", "7", "Voilà", "--image", str(shot),
                                     "--choice", "Oui", "a", "--choice", "Non", "b"])
    reader.main()
    message = talks.read_message(sent[-1], "")
    assert message["text"] == "Voilà" and message["choices"] == [["Oui", "a"], ["Non", "b"]]
    assert talks.images(sent[:-1]) == {message["captures"][0]: ("png", shot.read_bytes())}


@pytest.mark.parametrize("change, ok", [
    ({}, True), ({"performed_via_github_app": {"slug": "claude"}}, False),
    ({"updated_at": "plus tard"}, False), ({"user": {"login": "autre"}}, False)])
def test_only_the_phone_can_press_a_button(change, ok):
    def written(number, body, **more):
        return {"id": number, "body": body, "user": {"login": "MGL56"}, "created_at": "t", "updated_at": "t",
                "performed_via_github_app": None, **more}

    asked = written(1, "<!-- claude -->\nOn y va ?" + talks.choices_mark([["Fusionner", "PR 1"], ["Non", ""]]))
    answer = written(2, "Fusionner\n" + talks.chosen_mark(1, 0), **change)
    assert reader.pressed(answer, [asked, answer]).startswith("CHOIX VÉRIFIÉ") == ok
    assert reader.pressed(written(3, "Fusionner"), [asked]) == ""
    asked["updated_at"] = "plus tard"  # question réécrite après coup
    assert "NON" in reader.pressed(answer, [asked, answer])


def test_claude_asks_in_a_new_conversation(monkeypatch, capsys):
    sent = []

    def gh(*args):
        if "-X" in args:
            sent.append(args)
        return [] if "per_page" in args[0] else {
            "number": 9, "body": "<!-- claude -->", "created_at": "", "labels": [], "milestone": None}

    monkeypatch.setattr(reader, "gh", gh)
    monkeypatch.setattr("sys.argv", ["remarques.py", "--open", "Fusion du zoom", "On y va ?",
                                     "--choice", "Fusionner", "a", "--choice", "Attendre", "b"])
    reader.main()
    opened, asked, _label = sent
    assert "title=Fusion du zoom" in opened and f"labels[]={talks.ANSWERED}" in opened
    assert asked[2].endswith("/9/comments")
    assert talks.read_message(asked[-1].removeprefix("body="), "")["choices"] == [["Fusionner", "a"], ["Attendre", "b"]]
    assert "sans titre" not in capsys.readouterr().out
