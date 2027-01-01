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


def test_an_unreadable_capture_is_sent_as_it_is():
    assert remark_post.shrink(b"abc") == ("png", b"abc")


def test_a_pasted_key_is_cleaned():
    assert github_key.clean(" github_pat_11AB_c\n2 ") == "github_pat_11AB_c2"
    assert github_key.clean("https://github.com") == ""
