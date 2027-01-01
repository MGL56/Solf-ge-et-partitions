import importlib.util
import os

import pytest

from solfege.core import remark_post, talks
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
    monkeypatch.setattr(remark_post, "shrink", lambda png: ("png", png))
    return calls


def test_the_reader_finds_the_captures_again(calls):
    first, second = os.urandom(150_000), b"petite"
    assert remark_post.post("k", "Titre", "texte", [first, second]) == 7
    assert calls[0] == ("POST", "", {"title": talks.SENDING, "body": "texte\n\n<!-- captures 1,2 -->"})
    assert calls[-1] == ("PATCH", "/7", {"title": "Titre"})
    bodies = [data["body"] for _, url, data in calls[1:-1] if url == "/7/comments"]
    assert len(bodies) == 5 and max(map(len, bodies)) < 65536
    assert talks.images(reversed(bodies)) == {1: ("png", first), 2: ("png", second)}
    assert list(talks.images(bodies[1:])) == [2]  # morceau manquant : capture ignorée


def test_a_reply_wakes_claude_by_changing_the_issue(calls, monkeypatch):
    bodies = iter(["texte", "texte\n\n<!-- envoi 2 -->"])
    call = remark_post._call
    monkeypatch.setattr(remark_post, "_call", lambda m, u, k, d=None:
                        {"body": next(bodies)} if m == "GET" else call(m, u, k, d))
    remark_post.reply("k", 7, "encore", [b"a"])
    capture, message, wake = calls
    number = int(capture[2]["body"].split()[1])
    assert number >= talks.FIRST_REPLY
    assert message == ("POST", "/7/comments", {"body": f"encore\n\n<!-- captures {number} -->"})
    assert wake == ("PATCH", "/7", {"body": "texte\n\n<!-- envoi 2 -->", "labels": [], "state": "open"})
    remark_post.reply("k", 7, "fin", [])
    assert calls[-1][2]["body"] == "texte\n\n<!-- envoi 3 -->"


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
