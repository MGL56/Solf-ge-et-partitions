"""Aide et suggestions : le message préparé arrive entier dans la messagerie."""
from urllib.parse import parse_qs, urlsplit

from solfege.core import support


def test_mailto_keeps_accents_signs_and_line_breaks():
    url = support.mailto("contact+appli@exemple.fr", "Idée : 50 % & plus", "Été ?\nA+B = C#")
    parts = urlsplit(url)
    fields = parse_qs(parts.query, strict_parsing=True)
    assert parts.scheme == "mailto" and parts.path == "contact%2Bappli@exemple.fr"
    assert not parts.fragment
    assert "+" not in parts.query  # une messagerie afficherait des « + » à la place des espaces
    assert fields == {"subject": ["Idée : 50 % & plus"], "body": ["Été ?\r\nA+B = C#"]}


def test_message_leaves_room_to_write_before_the_device():
    for topic in support.TOPICS:
        text = support.message(topic, "0.6.0 · Android 15 · Google Pixel 8")
        assert text.startswith(topic.prompt + "\n\n")
        assert "\n---\n0.6.0 · Android 15 · Google Pixel 8\n" in text
