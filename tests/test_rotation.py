from solfege.core.rotation import HOLD, TurnWatcher, held_landscape


def test_held_landscape():
    assert held_landscape(0.3, 9.7) is False  # debout
    assert held_landscape(9.7, 0.3) is True
    assert held_landscape(-9.7, 0.3) is True  # couché de l'autre côté
    assert held_landscape(0.5, 0.8) is None  # posé à plat
    assert held_landscape(6.9, 6.9) is None  # en diagonale


def test_held_landscape_on_tablet():
    assert held_landscape(0.3, 9.7, natural_landscape=True) is True
    assert held_landscape(9.7, 0.3, natural_landscape=True) is False


def test_automatic_rotation_resumes_once_turned():
    watch = TurnWatcher(landscape=True)
    assert not watch.feed(0, 9.8, 0)  # encore debout : le paysage reste imposé
    assert not watch.feed(0, 9.8, 60)
    assert not watch.feed(9.8, 0, 61)
    assert watch.feed(9.8, 0, 61 + HOLD)


def test_brief_or_flat_position_does_not_count():
    watch = TurnWatcher(landscape=True)
    assert not watch.feed(9.8, 0, 0)
    assert not watch.feed(0, 0.2, 0.1)  # reposé à plat
    assert not watch.feed(9.8, 0, HOLD)
    assert watch.feed(9.8, 0, 2 * HOLD)
