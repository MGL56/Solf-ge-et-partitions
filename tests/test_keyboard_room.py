"""Place laissée au clavier : le champ de réponse doit toujours rester au-dessus."""
from solfege.core.keyboard_room import MISSES, PATIENCE, KeyboardRoom, hidden_by

W, H = 1080, 2424  # Pixel 9a


def test_either_measure_is_enough():
    assert hidden_by(H, 900, H - 63) == 900
    assert hidden_by(H, 0, H - 900) == 900
    assert hidden_by(H, 0, H - 63) == hidden_by(H, 0, 0) == 0  # barre de navigation, ou rien


def test_without_any_measure_the_room_is_estimated():
    room = KeyboardRoom()
    assert room.height(True, 0, W, H, 10) == 0
    assert room.height(True, 0, W, H, 10 + 2 * PATIENCE) > H * 0.4
    assert room.height(True, 0, H, W, 12) > W * 0.5  # en paysage
    assert room.height(False, 0, W, H, 13) == 0
    assert room.height(True, 0, W, H, 14) == 0  # nouvelle attente
    assert "estimé" in str(room)


def test_the_room_stays_while_writing():
    room = KeyboardRoom()
    assert room.height(True, 900, W, H, 10) == 900
    assert room.height(True, 0, W, H, 11) == 900  # Android répond zéro, clavier ouvert
    assert room.height(False, 0, W, H, 12) == 0
    assert room.height(True, 0, W, H, 13) == 900  # dès le début, sans attendre la mesure
    assert str(room) == "900 px, mesuré"
    assert room.height(True, 0, H, W, 14) < W * 0.7  # téléphone tourné : autre clavier


def test_a_keyboard_still_shown_keeps_its_room():
    """Le champ n'est plus actif, mais le clavier est encore là : la barre ne passe pas dessous."""
    room = KeyboardRoom()
    assert room.height(True, 984, W, H, 10) == 984
    assert room.height(False, 984, W, H, 11) == 984
    assert room.height(False, 0, W, H, 12) == 0


def test_a_keyboard_on_the_move_does_not_lower_the_bar():
    """Relevé sur le Pixel : 429 px lus pendant que le clavier de 894 px se ferme, puis zéro."""
    room = KeyboardRoom()
    heights = [room.height(True, ime, W, H, 10 + i) for i, ime in enumerate((300, 894, 429, 0, 0, 746))]
    assert heights == [300, 894, 894, 894, 894, 894]


def test_a_plugged_keyboard_takes_no_room():
    assert KeyboardRoom().height(True, 0, W, H, 10, True) == 0
    room = KeyboardRoom()
    room.height(True, 0, W, H, 10)
    assert room.height(True, 0, W, H, 20, True) == 0


def test_a_restart_of_the_keyboard_does_not_close_it():
    room = KeyboardRoom()
    assert not any(room.closed(False, 984) for _ in range(10))  # affiché, quoi qu'en dise SDL
    assert not room.closed(True, 984) and not room.closed(False, 984)
    assert room.blinks == 2 and "2 fausses fermetures" in str(room)


def test_a_keyboard_put_away_is_closed():
    room = KeyboardRoom()
    assert [room.closed(False, 0) for _ in range(MISSES + 1)] == [False] * MISSES + [True]
