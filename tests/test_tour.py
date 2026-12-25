"""Visites guidées : contenu et mémoire des visites déjà vues."""
from solfege.core.tour import HOME, TOURS, SeenTours


def seen_tours():
    settings = {}
    return SeenTours(settings.get, settings.__setitem__)


def test_each_tour_is_shown_once():
    seen = seen_tours()
    assert all(seen.pending(name) for name in TOURS)
    seen.finish(HOME)
    seen.finish(HOME)
    assert not seen.pending(HOME)
    assert seen.pending("library")


def test_screens_without_tour_are_never_pending():
    assert not seen_tours().pending("settings")


def test_skipping_stops_every_tour():
    seen = seen_tours()
    seen.skip_all()
    assert not any(seen.pending(name) for name in TOURS)


def test_replaying_screens_leaves_the_home_tour_alone():
    seen = seen_tours()
    seen.skip_all()
    seen.replay_screens()
    assert not seen.pending(HOME)
    assert all(seen.pending(name) for name in TOURS if name != HOME)


def test_steps_are_short_and_name_distinct_parts():
    for steps in TOURS.values():
        targets = [s.target for s in steps]
        assert len(set(targets)) == len(targets)
        assert all(s.title and len(s.text) <= 180 for s in steps)
