import os

import pytest

from solfege.core.feedback import Draft
from solfege.core.outbox import Outbox


class Phone:
    """Les dossiers de l'appli : nouveau message, réponses, envois."""

    def __init__(self, root):
        self.root = str(root)
        self.new = Draft(os.path.join(self.root, "remarques"))
        self.outbox = Outbox(os.path.join(self.root, "envois"))

    def draft_of(self, number):
        return self.new if number is None else Draft(os.path.join(self.root, "reponses", str(number)), number)

    def write(self, text, number=None, pictures=()):
        draft = self.draft_of(number)
        draft.text = text
        for content in pictures:
            path = draft.new_image()
            with open(path, "wb") as f:
                f.write(content)
            draft.add(path, "home", "1")
        draft.save()
        return draft


@pytest.fixture
def phone(tmp_path):
    return Phone(tmp_path)


def read(draft):
    contents = []
    for path in draft.paths():
        with open(path, "rb") as f:
            contents.append(f.read())
    return draft.text, contents


def test_the_bar_is_free_while_a_message_leaves(phone):
    parcel = phone.outbox.add(phone.write("un", pictures=[b"a"]), "1")
    assert phone.new.empty and read(parcel.draft) == ("un", [b"a"])
    assert parcel.page < 0 and "un" in parcel.body and parcel.title == "un"
    other = phone.outbox.add(phone.write("autre discussion"), "1")
    assert other.page != parcel.page


def test_what_follows_a_new_talk_goes_into_it(phone):
    first = phone.outbox.add(phone.write("un"), "1")
    second = phone.outbox.add(phone.write("deux", first.page), "1")
    other = phone.outbox.add(phone.write("trois"), "1")
    phone.outbox.sent(23)
    assert phone.outbox.parcels == [second, other]
    assert second.page == 23 and other.page < 0
    assert not os.path.exists(first.draft.folder)


def test_a_failure_gives_everything_back_in_order(phone):
    first = phone.outbox.add(phone.write("un", pictures=[b"a"]), "1")
    phone.outbox.add(phone.write("deux", first.page, [b"b"]), "1")
    phone.outbox.add(phone.write("réponse", 7), "1")
    phone.write("trois", pictures=[b"c"])
    phone.outbox.give_back(phone.draft_of)
    assert read(phone.new) == ("un\n\ndeux\n\ntrois", [b"a", b"b", b"c"])
    assert read(phone.draft_of(7)) == ("réponse", [])
    assert not phone.outbox.parcels and not os.listdir(phone.outbox.folder)
    assert read(Phone(phone.root).new)[1] == [b"a", b"b", b"c"]  # aussi sur le disque


def test_a_button_of_claude_is_not_written_back(phone):
    draft = phone.draft_of(7)
    draft.text, draft.mark = "Oui", "<!-- choisi 1 0 -->"
    parcel = phone.outbox.add(draft, "1")
    assert parcel.body.endswith(draft.mark or "<!-- choisi 1 0 -->")
    phone.outbox.give_back(phone.draft_of)
    assert phone.draft_of(7).empty


def test_closing_the_app_loses_nothing(phone):
    first = phone.outbox.add(phone.write("un", pictures=[b"a"]), "1")
    phone.outbox.add(phone.write("deux", first.page), "1")
    phone.outbox.add(phone.write("réponse", 7), "1")
    again = Phone(phone.root)
    again.outbox.recover(again.draft_of)
    assert read(again.new) == ("un\n\ndeux", [b"a"])
    assert read(again.draft_of(7)) == ("réponse", [])


def test_a_started_reply_follows_the_real_number(phone):
    draft = phone.write("suite", -1, [b"a"])
    draft.rename(phone.draft_of(23).folder, 23)
    assert read(phone.draft_of(23)) == ("suite", [b"a"]) and phone.draft_of(-1).empty
