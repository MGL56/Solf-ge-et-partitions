import importlib.util
import os

import pytest

from solfege.core import remark_post
from solfege.platform import github_key

spec = importlib.util.spec_from_file_location(
    "remarques", os.path.join(os.path.dirname(__file__), "..", "tools", "remarques.py"))
reader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reader)


@pytest.fixture
def calls(monkeypatch):
    calls = []

    def call(method, url, key, data):
        calls.append((method, url.removeprefix(remark_post.API), data))
        return {"number": 7}

    monkeypatch.setattr(remark_post, "_call", call)
    monkeypatch.setattr(remark_post, "shrink", lambda png: ("png", png))
    return calls


def test_the_reader_finds_the_captures_again(calls):
    first, second = os.urandom(150_000), b"petite"
    remark_post.post("k", "2 remarques", "texte", [first, second])
    assert calls[0] == ("POST", "", {"title": remark_post.SENDING, "body": "texte"})
    assert calls[-1] == ("PATCH", "/7", {"title": "2 remarques"})
    bodies = [data["body"] for _, url, data in calls[1:-1] if url == "/7/comments"]
    assert len(bodies) == 5 and max(map(len, bodies)) < 65536
    assert reader.images(reversed(bodies)) == {1: ("png", first), 2: ("png", second)}
    assert list(reader.images(bodies[1:])) == [2]  # morceau manquant : capture ignorée


def test_a_remark_is_taken_only_once(monkeypatch, capsys):
    issue = {"state": "open", "title": "1 remarque", "labels": []}
    sent = []

    def gh(*args):
        if "POST" in args:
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
    assert reader.SENDING == remark_post.SENDING
    assert not reader.waiting({"title": remark_post.SENDING, "labels": []})
    assert reader.waiting({"title": "1 remarque", "labels": []})


def test_an_unreadable_capture_is_sent_as_it_is():
    assert remark_post.shrink(b"abc") == ("png", b"abc")


def test_a_pasted_key_is_cleaned():
    assert github_key.clean(" github_pat_11AB_c\n2 ") == "github_pat_11AB_c2"
    assert github_key.clean("https://github.com") == ""
